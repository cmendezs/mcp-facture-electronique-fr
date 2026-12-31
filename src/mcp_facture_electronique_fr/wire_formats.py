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

from typing import Any

from lxml import etree
from mcp_einvoicing_core.en16931 import EN16931Invoice, EN16931Party
from mcp_einvoicing_core.models import TaxIdentifier
from mcp_einvoicing_core.wire_formats import (
    EN16931CIIParser,
    EN16931CIISerializer,
    EN16931UBLParser,
    EN16931UBLSerializer,
)

from mcp_facture_electronique_fr.models import FRInvoice, FRParty
from mcp_facture_electronique_fr.models.invoice import SIREN_SCHEME_ID, SIRET_SCHEME_ID


def _wire_party(party: EN16931Party) -> EN16931Party:
    return party.with_wire_identifiers() if isinstance(party, FRParty) else party


def _read_french_identifiers(party: dict[str, Any]) -> None:
    """Move a SIREN and a SIRET from the EN 16931 fields of a parsed party.

    A value that FRParty would refuse, or one of several 0009 identifiers,
    stays where it was read.
    """
    legal_id = party.get("legal_registration_id")
    if (
        legal_id
        and party.get("legal_registration_id_scheme") == SIREN_SCHEME_ID
        and TaxIdentifier.validate_fr_siren(legal_id)[0]
        and len(legal_id) == 9
    ):
        party["siren"] = legal_id
        party["legal_registration_id"] = None
        party["legal_registration_id_scheme"] = None

    sirets = [i for i in party["identifiers"] if i["scheme_id"] == SIRET_SCHEME_ID]
    if (
        len(sirets) == 1
        and not sirets[0]["scheme_name"]
        and len(sirets[0]["id"]) == 14
        and TaxIdentifier.validate_fr_siret(sirets[0]["id"])[0]
    ):
        party["siret"] = sirets[0]["id"]
        party["identifiers"].remove(sirets[0])


def _to_fr_invoice(parsed: EN16931Invoice) -> FRInvoice:
    data = parsed.model_dump()
    for role in ("seller", "buyer"):
        _read_french_identifiers(data[role])
    return FRInvoice(**data)


# ---------------------------------------------------------------------------
# UBL 2.1
# ---------------------------------------------------------------------------


class FRUBLSerializer(EN16931UBLSerializer):
    """Serialise a FRInvoice to UBL 2.1 XML (NF XP Z12-012 v1.4, June 2026).

    The base class handles the full EN 16931 field set including PartyTaxScheme
    emission when vat_id is set (auto-synced from FRParty.tva_intra).
    FRParty.siren and FRParty.siret are written as described on FRParty.
    """

    def serialize(self, invoice: FRInvoice) -> bytes:  # type: ignore[override]
        return super().serialize(invoice)

    def _build_party(self, parent: etree._Element, wrapper: str, party: EN16931Party) -> None:
        super()._build_party(parent, wrapper, _wire_party(party))


class FRUBLParser(EN16931UBLParser):
    """Parse UBL 2.1 XML into a FRInvoice.

    Overrides parse() to return FRInvoice, with FRParty.siren and FRParty.siret
    read from BT-30 / BT-47 (scheme 0002) and BT-29 / BT-46 (scheme 0009).
    """

    def parse(self, xml_bytes: bytes) -> FRInvoice:  # type: ignore[override]
        return _to_fr_invoice(super().parse(xml_bytes))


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

    def _build_party_cii(self, parent: etree._Element, tag: str, party: EN16931Party) -> None:
        super()._build_party_cii(parent, tag, _wire_party(party))


class FRCIIParser(EN16931CIIParser):
    """Parse CII XML (Factur-X payload) into a FRInvoice.

    Overrides parse() to return FRInvoice, with FRParty.siren and FRParty.siret
    read from BT-30 / BT-47 (scheme 0002) and BT-29 / BT-46 (scheme 0009).
    """

    def parse(self, xml_bytes: bytes) -> FRInvoice:  # type: ignore[override]
        return _to_fr_invoice(super().parse(xml_bytes))
