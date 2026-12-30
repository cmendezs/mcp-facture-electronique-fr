"""French wire-format serialisers and parsers — NF XP Z12-012 v1.4 (June 2026) / EN 16931.

Extends the core EN 16931 UBL 2.1 and CII serialisers/parsers with:

    FRUBLSerializer   — FRInvoice → UBL 2.1 XML (NF XP Z12-012 profile)
    FRUBLParser       — UBL 2.1 XML → FRInvoice
    FRCIISerializer   — FRInvoice → CII XML (Factur-X payload)
    FRCIIParser       — CII XML → FRInvoice

The BT-24 element (GuidelineSpecifiedDocumentContextParameter/ID) carries the
profile URN as text and no schemeID attribute: Factur-X 1.09.2 (BT-24 row of the
profile tables) states that no identification scheme is to be used, and the
EN 16931 CII rules CII-DT-005 and BR-CL-11 reject the attribute.

Profile URNs verified against NF XP Z12-012 v1.3 §4.4.2. Also cited against v1.4
(June 2026) [Unverified against v1.4].
"""

from __future__ import annotations

from mcp_einvoicing_core.wire_formats import (
    EN16931CIIParser,
    EN16931CIISerializer,
    EN16931UBLParser,
    EN16931UBLSerializer,
)

from mcp_facture_electronique_fr.models import FRInvoice

# ---------------------------------------------------------------------------
# UBL 2.1
# ---------------------------------------------------------------------------


class FRUBLSerializer(EN16931UBLSerializer):
    """Serialise a FRInvoice to UBL 2.1 XML (NF XP Z12-012 v1.4, June 2026).

    The base class handles the full EN 16931 field set including PartyTaxScheme
    emission when vat_id is set (auto-synced from FRParty.tva_intra).
    """

    def serialize(self, invoice: FRInvoice) -> bytes:  # type: ignore[override]
        return super().serialize(invoice)


class FRUBLParser(EN16931UBLParser):
    """Parse UBL 2.1 XML into a FRInvoice.

    Overrides parse() to return FRInvoice.  SIRET/SIREN extraction from
    PartyLegalEntity will be added once FR-SIRET-1 is resolved in core.
    """

    def parse(self, xml_bytes: bytes) -> FRInvoice:  # type: ignore[override]
        base = super().parse(xml_bytes)
        return FRInvoice(**base.model_dump())


# ---------------------------------------------------------------------------
# CII (Cross Industry Invoice) — Factur-X payload
# ---------------------------------------------------------------------------


class FRCIISerializer(EN16931CIISerializer):
    """Serialise a FRInvoice to CII XML (Factur-X payload).

    The base class writes invoice.profile as the text of
    GuidelineSpecifiedDocumentContextParameter/ID (BT-24), without attributes.
    """

    def serialize(self, invoice: FRInvoice) -> bytes:  # type: ignore[override]
        return super().serialize(invoice)


class FRCIIParser(EN16931CIIParser):
    """Parse CII XML (Factur-X payload) into a FRInvoice.

    Overrides parse() to return FRInvoice.  SIRET/SIREN extraction will be
    added once FR-SIRET-1 is resolved in core.
    """

    def parse(self, xml_bytes: bytes) -> FRInvoice:  # type: ignore[override]
        base = super().parse(xml_bytes)
        return FRInvoice(**base.model_dump())
