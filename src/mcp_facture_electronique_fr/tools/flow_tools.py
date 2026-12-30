"""
MCP tools for the Flow Service XP Z12-013 (Annex A v1.2.0).

These tools are exposed via FastMCP and allow Claude to submit,
search, and retrieve flows (invoices, e-reportings, statuses) from
the Approved Platform.
"""

from __future__ import annotations

import base64
import binascii
import logging
from typing import Annotated, Literal

import httpx
from fastmcp import FastMCP
from mcp_einvoicing_core.base_server import assert_not_read_only
from mcp_einvoicing_core.confirmation import ConfirmationGate
from mcp_einvoicing_core.exceptions import EInvoicingError, UnsafePathError
from pydantic import Field

from mcp_facture_electronique_fr.clients.flow_client import FlowClient, LifecycleStatusCode

# Normalised values XP Z12-013 Annex A §FlowInfo.processingRule
ProcessingRule = Literal[
    "B2B",  # domestic invoice between French taxable entities
    "B2BInt",  # international invoice / e-reporting
    "B2C",  # invoice to non-taxable entity / B2C e-reporting
    "OutOfScope",  # outside reform scope
    "ArchiveOnly",  # archiving without routing
    "NotApplicable",  # lifecycle status (CDAR)
    "B2G",  # invoice to a public-sector entity (v1.2.0)
    "B2GInt",  # international invoice to a public-sector entity (v1.2.0)
    "B2GOutOfScope",  # public-sector transaction outside reform scope (v1.2.0)
]

logger = logging.getLogger(__name__)

_TERMINAL_STATUSES: frozenset[str] = frozenset({"Refused", "Cancelled"})

# Client instantiated once and shared across tools
_flow_client: FlowClient | None = None


def get_flow_client() -> FlowClient:
    global _flow_client
    if _flow_client is None:
        _flow_client = FlowClient()
    return _flow_client


async def _check_flow_not_terminal(flow_id: str, client: FlowClient) -> None:
    """Raise ValueError if the flow is already in a terminal state."""
    try:
        metadata = await client.get_flow(flow_id=flow_id, doc_type="Metadata")
    except UnsafePathError:
        raise
    except (EInvoicingError, httpx.HTTPError):
        return  # cannot determine state; let the AP handle it
    if isinstance(metadata, dict):
        status = metadata.get("status", "")
        if status in _TERMINAL_STATUSES:
            raise ValueError(
                f"Flow {flow_id!r} is already in terminal state {status!r}. "
                "Lifecycle status resubmission is not possible."
            )


def register_flow_tools(mcp: FastMCP) -> None:
    """Registers the 5 Flow Service tools on the FastMCP instance."""

    @mcp.tool()
    async def submit_flow(
        file_base64: Annotated[
            str,
            Field(
                description=(
                    "File content encoded in base64. "
                    "Accepted formats: Factur-X (PDF/A-3 with embedded XML), UBL 2.1 (XML), UN/CEFACT CII D22B (XML). "
                    "Maximum file size is defined by the Approved Platform (typically a few MB)."
                )
            ),
        ],
        file_name: Annotated[
            str,
            Field(
                description=(
                    "File name with extension (e.g. 'invoice_2024_001.xml', 'invoice_2024_001.pdf'). "
                    "The AP uses the extension to detect the format when flow_syntax is ambiguous."
                )
            ),
        ],
        flow_syntax: Annotated[
            str,
            Field(
                description=(
                    "Syntax/format of the submitted file (required). Common values: "
                    "FacturX — PDF/A-3 with embedded Factur-X XML; "
                    "UBL — UBL 2.1 XML invoice or credit note; "
                    "CII — UN/CEFACT CII D22B XML invoice; "
                    "CDAR — XML lifecycle status document; "
                    "EReporting — B2B or B2C e-reporting flow."
                )
            ),
        ],
        processing_rule: Annotated[
            ProcessingRule,
            Field(
                description=(
                    "Processing rule that determines routing and PPF transmission obligations. "
                    "B2B: domestic invoice between French VAT-registered entities (routed + reported to PPF). "
                    "B2BInt: international invoice or cross-border e-reporting. "
                    "B2C: invoice to a non-taxable entity or B2C e-reporting. "
                    "B2G: invoice to a public-sector entity (v1.2.0). "
                    "B2GInt: international invoice to a public-sector entity (v1.2.0). "
                    "B2GOutOfScope: public-sector transaction outside reform scope (v1.2.0). "
                    "OutOfScope: transaction outside the reform scope (archived only). "
                    "ArchiveOnly: archiving without routing to recipient. "
                    "NotApplicable: used for lifecycle status (CDAR) flows."
                )
            ),
        ],
        flow_type: Annotated[
            str,
            Field(
                description=(
                    "Business type of the submitted flow. Common values: "
                    "Invoice, CreditNote, DebitNote, EReportingB2B, EReportingB2C, LifecycleStatus. "
                    "Refer to your Approved Platform's documentation for the exhaustive list."
                )
            ),
        ],
        tracking_id: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "Sender-assigned tracking identifier (free-form, maxLength 36). "
                    "Recommended: use the invoice number or an internal UUID. "
                    "Allows retrieving this specific flow later via search_flows(tracking_id=...)."
                ),
            ),
        ] = None,
        confirmation_token: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "Confirmation token returned by a previous call to this tool. "
                    "Required to actually submit; omit on the first call to receive "
                    "a summary and token for user approval."
                ),
            ),
        ] = None,
    ) -> dict:
        """
        Submit an electronic invoice, e-reporting, or lifecycle status to the Approved Platform.

        Scope: Compatible Solution (CS) mode, no payload validation. See README "Scope" section.

        This is the primary action for sending B2B invoices (Factur-X, UBL, CII),
        B2BInt/B2C e-reportings, or CDAR lifecycle status messages.

        HUMAN-IN-THE-LOOP: This tool requires explicit user confirmation.
        Call without confirmation_token first; show the returned summary to the user;
        then call again with the provided token to execute the submission.

        BEHAVIOR:
        - Submission is asynchronous: the AP returns a flowId and an initial status (typically 'Deposited'),
          not the final delivery status. Poll get_flow(flow_id) or search_flows to track processing.
        - Returns an error dict (with 'error' key) if the base64 encoding is invalid.
        - The AP may reject the flow synchronously (e.g. malformed XML, unknown recipient, quota exceeded);
          in that case the response contains an error code and message.
        - If processing_rule is B2B, the recipient must be registered in the PPF directory with an active
          directory line; verify with get_directory_line before submitting.

        RESPONSE on success: includes flowId (AP-assigned identifier), trackingId (echoed back),
        status (initial processing status), and submittedAt timestamp.

        USAGE GUIDELINES:
        - Always call get_directory_line (or search_directory_line) first to confirm the recipient is
          reachable and to identify their Approved Platform before submitting a B2B invoice.
        - Set a meaningful tracking_id (invoice number or UUID) to simplify later retrieval via search_flows.
        - After submission, use get_flow(flow_id, doc_type='Metadata') to monitor the flow status.
        - For lifecycle statuses on received invoices (Refused, Approved, etc.), prefer submit_lifecycle_status
          which provides structured status fields and handles mandatory PPF transmissions.
        - Call healthcheck_flow before a batch submission to confirm the AP is available.
        """
        assert_not_read_only("FR_READ_ONLY")
        gate = ConfirmationGate.get_default()
        action = "submit_flow"
        payload = {
            "file_base64": file_base64,
            "file_name": file_name,
            "flow_syntax": flow_syntax,
            "processing_rule": processing_rule,
            "flow_type": flow_type,
            "tracking_id": tracking_id,
        }
        if not gate.is_confirmed(confirmation_token, action=action, payload=payload):
            ref = tracking_id or file_name
            return gate.pending_response(
                action=action,
                summary=(
                    f"Submit {flow_type} ({flow_syntax}) to the Approved Platform "
                    f"[rule={processing_rule}, ref={ref!r}]. "
                    "This will transmit the invoice to the PPF and cannot be undone."
                ),
                token=confirmation_token,
                payload=payload,
            )

        try:
            file_content = base64.b64decode(file_base64)
        except (binascii.Error, TypeError) as e:
            return {"error": f"base64 decode failed: {e}"}

        client = get_flow_client()
        result = await client.submit_flow(
            file_content=file_content,
            file_name=file_name,
            flow_syntax=flow_syntax,
            processing_rule=processing_rule,
            flow_type=flow_type,
            tracking_id=tracking_id,
        )
        gate.consume(confirmation_token)
        return result

    @mcp.tool()
    async def search_flows(
        processing_rule: Annotated[
            ProcessingRule | None,
            Field(
                default=None,
                description=(
                    "Filter by processing rule: B2B, B2BInt, B2C, "
                    "OutOfScope, ArchiveOnly, NotApplicable."
                ),
            ),
        ] = None,
        flow_type: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "Filter by flow type: Invoice, CreditNote, "
                    "EReportingB2B, EReportingB2C, LifecycleStatus, etc."
                ),
            ),
        ] = None,
        status: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "Filter by flow status. Examples: Deposited, Processing, "
                    "Delivered, Rejected, Approved, Refused. "
                    "Refer to the AP documentation for the complete list."
                ),
            ),
        ] = None,
        updated_after: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "Pagination: only return flows updated after this date/time "
                    "(ISO 8601 format, e.g. 2024-09-01T00:00:00Z). "
                    "Use the 'nextUpdatedAfter' value from the previous response to paginate."
                ),
            ),
        ] = None,
        tracking_id: Annotated[
            str | None,
            Field(
                default=None,
                description="Filter by trackingId (sender free-form identifier, maxLength 36).",
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(
                default=50,
                ge=1,
                le=500,
                description="Maximum number of flows to return (1-500, default 50).",
            ),
        ] = 50,
    ) -> dict:
        """
        Search flows (invoices, statuses, e-reportings) in the Approved Platform
        by criteria: flow type, status, processingRule, period, trackingId.
        Pagination via updatedAfter: use the 'nextUpdatedAfter' field from the response
        as the updated_after parameter value to get the next page.
        """
        client = get_flow_client()
        return await client.search_flows(
            processing_rule=processing_rule,
            flow_type=flow_type,
            status=status,
            updated_after=updated_after,
            tracking_id=tracking_id,
            limit=limit,
        )

    @mcp.tool()
    async def get_flow(
        flow_id: Annotated[
            str,
            Field(
                description=(
                    "Flow identifier assigned by the Approved Platform "
                    "(returned by submit_flow or search_flows, maxLength 36)."
                )
            ),
        ],
        doc_type: Annotated[
            str,
            Field(
                default="Metadata",
                description=(
                    "Document type to retrieve: "
                    "Metadata (default, returns the flow's JSON metadata — recommended), "
                    "Original (original submitted document, returned as base64), "
                    "Converted (document converted by the AP, returned as base64), "
                    "ReadableView (human-readable PDF representation, returned as base64)."
                ),
            ),
        ] = "Metadata",
    ) -> dict:
        """
        Retrieve a flow by its identifier. docType allows choosing between
        JSON metadata (Metadata), the original document (Original), the converted
        document (Converted), or the readable representation (ReadableView).
        By default, returns the JSON metadata (status, dates, identifiers).
        """
        client = get_flow_client()
        result = await client.get_flow(flow_id=flow_id, doc_type=doc_type)

        if isinstance(result, bytes):
            # Encode as base64 for JSON serialisation
            return {
                "flowId": flow_id,
                "docType": doc_type,
                "contentBase64": base64.b64encode(result).decode(),
            }
        return result

    @mcp.tool()
    async def submit_lifecycle_status(
        referenced_flow_id: Annotated[
            str,
            Field(
                description=(
                    "Identifier of the invoice flow to which this status applies "
                    "(flowId returned upon receipt, maxLength 36). Used only for the "
                    "platform's own flow tracking (flowInfo.trackingId) — not part of "
                    "the CDAR document content."
                )
            ),
        ],
        status_code: Annotated[
            LifecycleStatusCode,
            Field(
                description=(
                    "Lifecycle status code to emit. Values defined in XP Z12-014 v1.4 (June 2026): "
                    "Refused (transmitted to PPF), "
                    "Approved, "
                    "PartiallyApproved, "
                    "Disputed, "
                    "Suspended, "
                    "Cashed (transmitted to PPF), "
                    "PaymentTransmitted, "
                    "Cancelled. "
                    "Refused and Cashed are mandatory transmissions to PPF."
                )
            ),
        ],
        invoice_id: Annotated[
            str,
            Field(description="BT-1 invoice number of the referenced invoice (CDAR MDT-87)."),
        ],
        invoice_issue_date: Annotated[
            str,
            Field(description="BT-2 invoice date, ISO 8601 (YYYY-MM-DD) (CDAR MDT-100)."),
        ],
        issuer_party_id: Annotated[
            str,
            Field(
                description=(
                    "GlobalID (e.g. SIREN) of the party emitting this status — you or "
                    "the counterparty, whichever this MCP server acts on behalf of "
                    "(CDAR MDT-38)."
                )
            ),
        ],
        issuer_party_name: Annotated[
            str, Field(description="Name of the emitting party (CDAR MDT-39).")
        ],
        issuer_role_code: Annotated[
            Literal["SE", "BY"],
            Field(
                description="Role of the emitting party: SE (seller) or BY (buyer) (CDAR MDT-40)."
            ),
        ],
        recipient_party_id: Annotated[
            str,
            Field(description="GlobalID of the counterparty receiving this status (CDAR MDT-57)."),
        ],
        recipient_party_name: Annotated[
            str, Field(description="Name of the counterparty (CDAR MDT-58).")
        ],
        recipient_role_code: Annotated[
            Literal["SE", "BY"],
            Field(
                description="Role of the counterparty — opposite of issuer_role_code (CDAR MDT-59)."
            ),
        ],
        party_id_scheme: Annotated[
            str,
            Field(
                default="0002",
                description=(
                    "schemeID attribute shared by both party GlobalIDs (default '0002' "
                    "= SIRENE, per every bundled AFNOR worked example)."
                ),
            ),
        ] = "0002",
        recipient_uri: Annotated[
            str | None,
            Field(
                default=None,
                description="Counterparty's electronic address on the CEF network, if known (CDAR MDT-73).",
            ),
        ] = None,
        invoice_type_code: Annotated[
            str,
            Field(
                default="380",
                description="BT-3 invoice type code (CDAR MDT-91, default '380' = Invoice).",
            ),
        ] = "380",
        receipt_datetime: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "Original receipt timestamp of the referenced invoice, ISO 8601 "
                    "(CDAR MDT-95). Defaults to the current time if omitted — supply "
                    "the real value when known for an accurate audit trail."
                ),
            ),
        ] = None,
        reason: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "Status reason (CDAR MDT-114), mandatory per XP Z12-014 Annex A for "
                    "Refused, Disputed, PartiallyApproved, and Suspended. Free text."
                ),
            ),
        ] = None,
        reason_code: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "Coded reason (CDAR MDT-113) from the per-status motif list in "
                    "XP Z12-014 Annex A 'Tableau des motifs de STATUTS' (e.g. TX_TVA_ERR, "
                    "DOUBLON). Not validated against that list."
                ),
            ),
        ] = None,
        payment_date: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "Payment date (ISO 8601 format: YYYY-MM-DD). "
                    "Provided for Cashed and PaymentTransmitted statuses."
                ),
            ),
        ] = None,
        payment_amount: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "Payment amount (decimal string, e.g. '1250.00'). "
                    "Provided for Cashed and PaymentTransmitted statuses."
                ),
            ),
        ] = None,
        currency: Annotated[
            str,
            Field(
                default="EUR",
                description="ISO 4217 currency code for payment_amount (default EUR).",
            ),
        ] = "EUR",
        requested_action_code: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "Coded requested action (CDAR MDT-121), e.g. 'CNF' ('Créer un Avoir "
                    "total') per the bundled En_litige worked example. Typically used "
                    "with Disputed."
                ),
            ),
        ] = None,
        requested_action: Annotated[
            str | None,
            Field(default=None, description="Free-text requested action (CDAR MDT-122)."),
        ] = None,
        included_note: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "Free-text note (CDAR IncludedNote/Content) per the bundled "
                    "Rejetee worked example."
                ),
            ),
        ] = None,
        confirmation_token: Annotated[
            str | None,
            Field(
                default=None,
                description=(
                    "Confirmation token from a previous call. "
                    "Omit on the first call; supply on the second call to execute."
                ),
            ),
        ] = None,
    ) -> dict:
        """
        Emit a processing status on a received invoice: Refused, Approved,
        PartiallyApproved, Disputed, Suspended, Cashed, PaymentTransmitted,
        Cancelled. Refused and Cashed are mandatory transmissions to PPF.
        Reason is mandatory for Refused, Disputed, PartiallyApproved, and Suspended.

        Builds a real CDAR (CrossDomainAcknowledgementAndResponse, XP Z12-014 v1.4)
        document — see mcp_facture_electronique_fr.clients.flow_client for the
        MDT-* field mapping this depends on.

        HUMAN-IN-THE-LOOP: Requires user confirmation. Call without confirmation_token
        first, show the summary to the user, then call again with the token.
        """
        assert_not_read_only("FR_READ_ONLY")
        client = get_flow_client()
        try:
            await _check_flow_not_terminal(referenced_flow_id, client)
        except ValueError as exc:
            return {"error": str(exc)}

        gate = ConfirmationGate.get_default()
        action = "submit_lifecycle_status"
        payload = {
            "referenced_flow_id": referenced_flow_id,
            "status_code": status_code,
            "invoice_id": invoice_id,
            "invoice_issue_date": invoice_issue_date,
            "issuer_party_id": issuer_party_id,
            "issuer_party_name": issuer_party_name,
            "issuer_role_code": issuer_role_code,
            "recipient_party_id": recipient_party_id,
            "recipient_party_name": recipient_party_name,
            "recipient_role_code": recipient_role_code,
            "party_id_scheme": party_id_scheme,
            "recipient_uri": recipient_uri,
            "invoice_type_code": invoice_type_code,
            "receipt_datetime": receipt_datetime,
            "reason": reason,
            "reason_code": reason_code,
            "payment_date": payment_date,
            "payment_amount": payment_amount,
            "currency": currency,
            "requested_action_code": requested_action_code,
            "requested_action": requested_action,
            "included_note": included_note,
        }
        if not gate.is_confirmed(confirmation_token, action=action, payload=payload):
            reason_note = f", reason={reason!r}" if reason else ""
            return gate.pending_response(
                action=action,
                summary=(
                    f"Emit lifecycle status {status_code!r} on invoice {invoice_id!r} "
                    f"(flow {referenced_flow_id!r}){reason_note}. "
                    "Refused and Cashed statuses are transmitted to PPF and cannot be retracted."
                ),
                token=confirmation_token,
                payload=payload,
            )

        result = await client.submit_lifecycle_status(
            referenced_flow_id=referenced_flow_id,
            status_code=status_code,
            invoice_id=invoice_id,
            invoice_issue_date=invoice_issue_date,
            issuer_party_id=issuer_party_id,
            issuer_party_name=issuer_party_name,
            issuer_role_code=issuer_role_code,
            recipient_party_id=recipient_party_id,
            recipient_party_name=recipient_party_name,
            recipient_role_code=recipient_role_code,
            party_id_scheme=party_id_scheme,
            recipient_uri=recipient_uri,
            invoice_type_code=invoice_type_code,
            receipt_datetime=receipt_datetime,
            reason=reason,
            reason_code=reason_code,
            payment_date=payment_date,
            payment_amount=payment_amount,
            currency=currency,
            requested_action_code=requested_action_code,
            requested_action=requested_action,
            included_note=included_note,
        )
        gate.consume(confirmation_token)
        return result

    @mcp.tool()
    async def healthcheck_flow() -> dict:
        """
        Check the availability of the Approved Platform's Flow Service.
        Returns the operational status of the service (ok/degraded/unavailable).
        Use before an invoice submission session to ensure the AP is reachable.
        """
        client = get_flow_client()
        return await client.healthcheck()
