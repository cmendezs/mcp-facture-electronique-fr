"""A confirmation token only executes the tool call it was issued for."""

from __future__ import annotations

import base64
import json
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from fastmcp import Client
from mcp_einvoicing_core.confirmation import ConfirmationGate, ConfirmationStore

from mcp_facture_electronique_fr.server import mcp

_TOOLS = "mcp_facture_electronique_fr.tools"
_DIRECTORY = f"{_TOOLS}.directory_tools.get_directory_client"
_FLOW = f"{_TOOLS}.flow_tools.get_flow_client"
_WEBHOOK = f"{_TOOLS}.webhook_tools.get_flow_client"
_EREPORTING = f"{_TOOLS}.ereporting_tools._get_flow_client"


def _b64(text: str) -> str:
    return base64.b64encode(text.encode()).decode()


# Each argument maps to (confirmed value, altered value).
_REPORT_HEADER = {
    "transmission_id": ("TX-001", "TX-002"),
    "issue_datetime": ("20250115T120000+0100", "20250116T120000+0100"),
    "type_code": ("380", "381"),
    "sender_id": ("123456789", "987654321"),
    "sender_id_scheme": ("SIREN", "SIRET"),
    "sender_name": ("Sender", "Other sender"),
    "sender_role_code": ("CS", "PDP"),
    "issuer_id": ("732829320", "123456789"),
    "issuer_id_scheme": ("SIREN", "SIRET"),
    "issuer_name": ("Issuer", "Other issuer"),
    "issuer_role_code": ("MOA", "OD"),
    "period_start": ("2025-01-01", "2025-02-01"),
    "period_end": ("2025-01-31", "2025-02-28"),
    "invoices_json": ("[]", "[{}]"),
    "processing_rule": ("B2C", "B2BInt"),
    "transmission_name": ("January", "February"),
    "tracking_id": ("TRK-1", "TRK-2"),
}

# tool name -> (client patch target, client method, arguments)
_CASES: dict[str, tuple[str, str, dict[str, tuple[Any, Any]]]] = {
    "create_routing_code": (
        _DIRECTORY,
        "create_routing_code",
        {
            "siret": ("73282932000074", "55208131766522"),
            "identifiant_routage": ("SERVICE-A", "SERVICE-B"),
            "type_identifiant_routage": ("0224", "0225"),
            "libelle_code_routage": ("Label", "Other label"),
            "nature_etablissement": ("Privé", "Public"),
            "etat_administratif": ("A", "F"),
            "gestion_engagement_juridique": (False, True),
        },
    ),
    "replace_routing_code": (
        _DIRECTORY,
        "replace_routing_code",
        {
            "id_instance": ("401", "402"),
            "type_identifiant_routage": ("0224", "0225"),
            "libelle_code_routage": ("Label", "Other label"),
            "etat_administratif": ("A", "F"),
        },
    ),
    "create_directory_line": (
        _DIRECTORY,
        "create_directory_line",
        {
            "siren": ("732829320", "552081317"),
            "matricule_plateforme": ("0145", "0146"),
            "date_debut_effet": ("2026-08-01", "2026-09-01"),
            "siret": ("73282932000074", "55208131766522"),
            "identifiant_routage": ("SERVICE-A", "SERVICE-B"),
            "suffixe_adressage": ("A", "B"),
            "date_fin_effet": ("2027-08-01", "2027-09-01"),
        },
    ),
    "replace_directory_line": (
        _DIRECTORY,
        "replace_directory_line",
        {
            "id_instance": ("401", "402"),
            "matricule_plateforme": ("0145", "0146"),
            "date_fin_effet": ("2027-08-01", "2027-09-01"),
        },
    ),
    "delete_directory_line": (
        _DIRECTORY,
        "delete_directory_line",
        {"id_instance": ("401", "402")},
    ),
    "submit_transaction_report": (
        _EREPORTING,
        "submit_flow",
        {
            **_REPORT_HEADER,
            "flow_type": (
                "AggregatedCustomerTransactionReport",
                "IndividualCustomerTransactionReport",
            ),
        },
    ),
    "submit_payment_report": (
        _EREPORTING,
        "submit_flow",
        {
            **_REPORT_HEADER,
            "flow_type": ("UnitaryCustomerPaymentReport", "AggregatedCustomerPaymentReport"),
        },
    ),
    "submit_flow": (
        _FLOW,
        "submit_flow",
        {
            "file_base64": (_b64("<Invoice/>"), _b64("<CreditNote/>")),
            "file_name": ("invoice.xml", "other.xml"),
            "flow_syntax": ("CII", "UBL"),
            "processing_rule": ("B2B", "B2C"),
            "flow_type": ("Invoice", "CreditNote"),
            "tracking_id": ("TRK-1", "TRK-2"),
        },
    ),
    "submit_lifecycle_status": (
        _FLOW,
        "submit_lifecycle_status",
        {
            "referenced_flow_id": ("FLOW-1", "FLOW-2"),
            "status_code": ("Approved", "Refused"),
            "invoice_id": ("F-1", "F-2"),
            "invoice_issue_date": ("2025-01-15", "2025-01-16"),
            "issuer_party_id": ("123456789", "987654321"),
            "issuer_party_name": ("Issuer", "Other issuer"),
            "issuer_role_code": ("BY", "SE"),
            "recipient_party_id": ("732829320", "552081317"),
            "recipient_party_name": ("Recipient", "Other recipient"),
            "recipient_role_code": ("SE", "BY"),
            "party_id_scheme": ("0002", "0009"),
            "recipient_uri": ("a@example.test", "b@example.test"),
            "invoice_type_code": ("380", "381"),
            "receipt_datetime": ("20250115120000", "20250116120000"),
            "reason": ("One", "Two"),
            "reason_code": ("A", "B"),
            "payment_date": ("2025-02-01", "2025-02-02"),
            "payment_amount": ("1.00", "2.00"),
            "currency": ("EUR", "USD"),
            "requested_action_code": ("CNF", "NOA"),
            "requested_action": ("One", "Two"),
            "included_note": ("One", "Two"),
        },
    ),
    "create_webhook": (
        _WEBHOOK,
        "create_webhook",
        {
            "callback_url": ("https://a.example.test/hook", "https://b.example.test/hook"),
            "flow_type": ("CustomerInvoice", "SupplierInvoice"),
            "flow_direction": ("In", "Out"),
            "processing_rule": ("B2B", "B2C"),
            "ack_status": ("Ok", "Error"),
            "auth_type": ("BASIC", "OAUTH2"),
            "auth_user_id": ("user", "other"),
            "auth_user_password": ("test-password-a", "test-password-b"),
            "auth_token_url": ("https://a.example.test/token", "https://b.example.test/token"),
            "auth_client_id": ("client-a", "client-b"),
            "auth_client_secret": ("test-secret-a", "test-secret-b"),
            "signature_algo": ("HS256", "RS256"),
            "signature_key": ("a2V5LWE=", "a2V5LWI="),
        },
    ),
    "delete_webhook": (_WEBHOOK, "delete_webhook", {"webhook_uid": ("uid-1", "uid-2")}),
}


@pytest.fixture(autouse=True)
def _fresh_gate(monkeypatch):
    monkeypatch.setattr("mcp_einvoicing_core.confirmation._HITL_DISABLED", False)
    monkeypatch.setattr(ConfirmationGate, "_default", ConfirmationGate(ConfirmationStore()))
    monkeypatch.setattr(f"{_TOOLS}.flow_tools._check_flow_not_terminal", AsyncMock())


def _confirmed_args(tool: str) -> dict[str, Any]:
    return {name: pair[0] for name, pair in _CASES[tool][2].items()}


async def _call(client: Client, tool: str, args: dict[str, Any]) -> dict:
    result = await client.call_tool(tool, args)
    return json.loads(result.content[0].text)


@pytest.mark.parametrize("tool", list(_CASES))
async def test_token_rejected_when_any_argument_changes(tool):
    target, method, arguments = _CASES[tool]
    backend = AsyncMock()
    getattr(backend, method).return_value = {"ok": True}

    with patch(target, return_value=backend):
        async with Client(mcp) as client:
            schema = next(t for t in await client.list_tools() if t.name == tool).inputSchema
            # A new tool argument must be added here, and to the handler's payload.
            assert set(arguments) == set(schema["properties"]) - {"confirmation_token"}

            args = _confirmed_args(tool)
            token = (await _call(client, tool, args))["token"]

            for name, (_, altered) in arguments.items():
                response = await _call(
                    client, tool, {**args, name: altered, "confirmation_token": token}
                )
                assert response.get("status") == "awaiting_confirmation", name
                assert response["token"] != token, name
            getattr(backend, method).assert_not_awaited()

            response = await _call(client, tool, {**args, "confirmation_token": token})
            assert response == {"ok": True}
            getattr(backend, method).assert_awaited_once()


@pytest.mark.parametrize(
    ("issuer", "other"),
    [
        ("submit_transaction_report", "submit_payment_report"),
        ("delete_webhook", "delete_directory_line"),
        ("create_routing_code", "submit_flow"),
    ],
)
async def test_token_rejected_for_another_tool(issuer, other):
    target, method, _ = _CASES[other]
    backend = AsyncMock()

    with patch(target, return_value=backend):
        async with Client(mcp) as client:
            token = (await _call(client, issuer, _confirmed_args(issuer)))["token"]
            response = await _call(
                client, other, {**_confirmed_args(other), "confirmation_token": token}
            )

    assert response["status"] == "awaiting_confirmation"
    getattr(backend, method).assert_not_awaited()
