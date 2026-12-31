"""Every model field must reach the XML written by the French serialisers.

Each case changes one field of a fully populated FRInvoice and fails when the
serialised document stays the same. A field that is known not to be written is
listed in ``_NOT_WRITTEN_*`` and marked as a strict expected failure, so the
case fails as soon as the field is written and the entry has to be removed.
"""

from __future__ import annotations

import copy
from typing import Any

import pytest
from lxml import etree
from mcp_einvoicing_core.en16931 import (
    EN16931Address,
    EN16931AllowanceCharge,
    EN16931LineItem,
    EN16931PaymentMeans,
    EN16931Tax,
)

from mcp_facture_electronique_fr.models import (
    FACTURX_PROFILE_EN16931,
    FACTURX_PROFILE_EXTENDED,
    FRInvoice,
    FRParty,
)
from mcp_facture_electronique_fr.wire_formats import (
    FRCIIParser,
    FRCIISerializer,
    FRUBLParser,
    FRUBLSerializer,
)


def _tva(siren: str) -> str:
    return f"FR{(12 + 3 * (int(siren) % 97)) % 97:02d}{siren}"


def _party(prefix: str, siren: str, siret: str) -> dict[str, Any]:
    return {
        "name": f"{prefix} SAS",
        "siren": siren,
        "siret": siret,
        "tva_intra": _tva(siren),
        "electronic_address": siren,
        "electronic_address_scheme": "0225",
        "contact_name": f"{prefix} contact",
        "contact_phone": "+33100000001",
        "contact_email": "contact@example.fr",
        "address": {
            "line_one": "1 rue de Rivoli",
            "line_two": "Bat A",
            "city": "Paris",
            "postcode": "75001",
            "region": "Ile-de-France",
            "country_code": "FR",
        },
    }


_ALLOWANCE: dict[str, Any] = {
    "is_charge": False,
    "amount": "10.00",
    "base_amount": "100.00",
    "percentage": "10",
    "reason": "Remise",
    "reason_code": "95",
    "tax_category": "S",
    "tax_rate": "20.00",
}

_BASE: dict[str, Any] = {
    "profile": FACTURX_PROFILE_EN16931,
    "business_process": "S1",
    "invoice_number": "F202500001",
    "invoice_date": "2026-07-01",
    "invoice_type_code": "380",
    "currency_code": "USD",
    "vat_accounting_currency_code": "EUR",
    "document_uuid": "00000000-0000-0000-0000-000000000001",
    "buyer_reference": "SERVICE",
    "purchase_order_reference": "PO-1",
    "contract_reference": "CT-1",
    "project_reference": "PR-1",
    "note": "Note",
    "due_date": "2026-07-31",
    "payment_terms": "30 jours",
    "delivery_date": "2026-07-01",
    "billing_period_start": "2026-06-01",
    "billing_period_end": "2026-06-30",
    "preceding_invoice_reference": "F202400001",
    "preceding_invoice_date": "2026-06-01",
    "seller": _party("Vendeur", "732829320", "73282932000074"),
    "buyer": _party("Acheteur", "404833048", "40483304800022"),
    "sum_of_line_net_amounts": "1000.00",
    "allowances_total": "10.00",
    "charges_total": "0.00",
    "tax_exclusive_amount": "990.00",
    "tax_total": "198.00",
    "tax_total_in_accounting_currency": "180.00",
    "tax_inclusive_amount": "1188.00",
    "prepaid_amount": "1.00",
    "rounding_amount": "0.01",
    "amount_due": "1187.01",
    "tax_lines": [
        {
            "category": "S",
            "rate": "20.00",
            "taxable_amount": "990.00",
            "tax_amount": "198.00",
            "exemption_reason": "Motif",
            "exemption_reason_code": "VATEX-EU-AE",
        }
    ],
    "line_items": [
        {
            "line_id": "1",
            "name": "Article",
            "description": "Description",
            "quantity": "10",
            "unit_code": "C62",
            "unit_price": "100.00",
            "unit_price_base_quantity": "1",
            "line_net_amount": "1000.00",
            "tax_category": "S",
            "tax_rate": "20.00",
            "buyer_accounting_reference": "ACC-1",
            "seller_article_id": "SKU-1",
            "buyer_article_id": "BUY-1",
            "standard_article_id": "4012345678901",
            "standard_article_id_scheme": "0160",
            "line_allowances": [_ALLOWANCE],
        }
    ],
    "allowances_charges": [_ALLOWANCE],
    "payment_means": {
        "type_code": "59",
        "iban": "FR7630006000011234567890189",
        "bic": "AGRIFRPP",
        "account_name": "Vendeur SAS",
        "payment_id": "REF-1",
        "mandate_reference": "MANDATE-1",
        "creditor_id": "FR72ZZZ123456",
        "debited_account_id": "FR1420041010050500013M02606",
    },
}

# Replacement value for each field. A new model field without an entry fails
# test_every_model_field_has_a_case.
_PARTY_CHANGES: dict[str, Any] = {
    "name": "Autre SAS",
    "siren": "552100554",
    "siret": "55210055400013",
    "tva_intra": _tva("552100554"),
    "vat_id": "FR00000000000",
    "identifiers": [{"id": "4012345000009", "scheme_id": "0088"}],
    "legal_registration_id": "RCS-2",
    "legal_registration_id_scheme": "0088",
    "electronic_address": "552100554",
    "electronic_address_scheme": "0009",
    "contact_name": "Autre contact",
    "contact_phone": "+33100000002",
    "contact_email": "autre@example.fr",
}
_ADDRESS_CHANGES: dict[str, Any] = {
    "line_one": "2 rue de Rivoli",
    "line_two": "Bat B",
    "city": "Lyon",
    "postcode": "69001",
    "region": "Rhone",
    "country_code": "BE",
}
_ALLOWANCE_CHANGES: dict[str, Any] = {
    "is_charge": True,
    "amount": "11.00",
    "base_amount": "110.00",
    "percentage": "11",
    "reason": "Autre",
    "reason_code": "100",
    "tax_category": "Z",
    "tax_rate": "10.00",
}
_TAX_CHANGES: dict[str, Any] = {
    "category": "Z",
    "rate": "10.00",
    "taxable_amount": "991.00",
    "tax_amount": "199.00",
    "exemption_reason": "Autre motif",
    "exemption_reason_code": "VATEX-EU-G",
}
_LINE_CHANGES: dict[str, Any] = {
    "line_id": "2",
    "name": "Autre article",
    "description": "Autre description",
    "quantity": "11",
    "unit_code": "HUR",
    "unit_price": "101.00",
    "unit_price_base_quantity": "2",
    "line_net_amount": "1001.00",
    "tax_category": "Z",
    "tax_rate": "10.00",
    "buyer_accounting_reference": "ACC-2",
    "seller_article_id": "SKU-2",
    "buyer_article_id": "BUY-2",
    "standard_article_id": "4012345678918",
    "standard_article_id_scheme": "0088",
    "line_allowances": [],
}
_PAYMENT_CHANGES: dict[str, Any] = {
    "type_code": "58",
    "iban": "FR1420041010050500013M02606",
    "bic": "BNPAFRPP",
    "account_name": "Autre SAS",
    "payment_id": "REF-2",
    "mandate_reference": "MANDATE-2",
    "creditor_id": "FR72ZZZ654321",
    "debited_account_id": "FR7630006000011234567890189",
}
_INVOICE_CHANGES: dict[str, Any] = {
    "profile": FACTURX_PROFILE_EXTENDED,
    "business_process": "B1",
    "invoice_number": "F202500002",
    "invoice_date": "2026-07-02",
    "invoice_type_code": "384",
    "currency_code": "GBP",
    "vat_accounting_currency_code": "CHF",
    "document_uuid": "00000000-0000-0000-0000-000000000002",
    "buyer_reference": "AUTRE",
    "purchase_order_reference": "PO-2",
    "contract_reference": "CT-2",
    "project_reference": "PR-2",
    "note": "Autre note",
    "due_date": "2026-08-31",
    "payment_terms": "60 jours",
    "delivery_date": "2026-07-02",
    "billing_period_start": "2026-06-02",
    "billing_period_end": "2026-06-29",
    "preceding_invoice_reference": "F202400002",
    "preceding_invoice_date": "2026-06-02",
    "sum_of_line_net_amounts": "1001.00",
    "allowances_total": "11.00",
    "charges_total": "1.00",
    "tax_exclusive_amount": "991.00",
    "tax_total": "199.00",
    "tax_total_in_accounting_currency": "181.00",
    "tax_inclusive_amount": "1189.00",
    "prepaid_amount": "2.00",
    "rounding_amount": "0.02",
    "amount_due": "1188.01",
}
# Invoice fields whose own fields are changed one by one.
_CONTAINERS = {"seller", "buyer", "tax_lines", "line_items", "allowances_charges", "payment_means"}

_GROUPS: list[tuple[type, tuple[str | int, ...], dict[str, Any]]] = [
    (FRInvoice, (), _INVOICE_CHANGES),
    (FRParty, ("seller",), _PARTY_CHANGES),
    (FRParty, ("buyer",), _PARTY_CHANGES),
    (EN16931Address, ("seller", "address"), _ADDRESS_CHANGES),
    (EN16931Address, ("buyer", "address"), _ADDRESS_CHANGES),
    (EN16931Tax, ("tax_lines", 0), _TAX_CHANGES),
    (EN16931LineItem, ("line_items", 0), _LINE_CHANGES),
    (EN16931AllowanceCharge, ("line_items", 0, "line_allowances", 0), _ALLOWANCE_CHANGES),
    (EN16931AllowanceCharge, ("allowances_charges", 0), _ALLOWANCE_CHANGES),
    (EN16931PaymentMeans, ("payment_means",), _PAYMENT_CHANGES),
]

_NOT_WRITTEN_UBL: set[str] = set()
# cbc:UUID is a UBL element; the core CII serialiser has no counterpart.
_NOT_WRITTEN_CII: set[str] = {"document_uuid"}

# These fields carry what `siren` carries, so their cases start from a party
# without a SIREN.
_WITHOUT_SIREN: dict[str, Any] = {
    "siren": None,
    "legal_registration_id": "RCS-1",
    "legal_registration_id_scheme": "0007",
}

_SERIALIZERS = {
    "ubl": (FRUBLSerializer, FRUBLParser, _NOT_WRITTEN_UBL),
    "cii": (FRCIISerializer, FRCIIParser, _NOT_WRITTEN_CII),
}


def _cases() -> list[Any]:
    cases = []
    for syntax, (_, _, not_written) in _SERIALIZERS.items():
        for _, path, changes in _GROUPS:
            for field, value in changes.items():
                name = ".".join(str(part) for part in (*path, field))
                marks = (
                    [pytest.mark.xfail(strict=True, reason="field not written")]
                    if name in not_written
                    else []
                )
                cases.append(
                    pytest.param(syntax, path, field, value, id=f"{syntax}-{name}", marks=marks)
                )
    return cases


def test_every_model_field_has_a_case() -> None:
    for model, path, changes in _GROUPS:
        expected = set(model.model_fields) - (_CONTAINERS if model is FRInvoice else {"address"})
        assert set(changes) == expected, f"{model.__name__} at {path}"


@pytest.mark.parametrize(("syntax", "path", "field", "value"), _cases())
def test_changing_one_field_changes_the_xml(
    syntax: str, path: tuple[str | int, ...], field: str, value: Any
) -> None:
    serializer = _SERIALIZERS[syntax][0]()
    base = copy.deepcopy(_BASE)
    if field in ("legal_registration_id", "legal_registration_id_scheme"):
        base[path[0]].update(_WITHOUT_SIREN)
    changed = copy.deepcopy(base)
    target: Any = changed
    for part in path:
        target = target[part]
    assert target.get(field) != value
    target[field] = value

    before = serializer.serialize(FRInvoice.model_validate(base))
    after = serializer.serialize(FRInvoice.model_validate(changed))

    assert before != after


# ---------------------------------------------------------------------------
# SIREN (BT-30 / BT-47, scheme 0002) and SIRET (BT-29 / BT-46, scheme 0009)
# ---------------------------------------------------------------------------

_SIREN, _SIRET = "732829320", "73282932000074"
_UBL_NS = {
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
}
_CII_NS = {
    "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"
}


def _with_seller(**fields: Any) -> FRInvoice:
    data = copy.deepcopy(_BASE)
    data["seller"].update(fields)
    return FRInvoice.model_validate(data)


def _seller_ids(syntax: str, xml: bytes) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Return (party identifiers, legal registration identifiers) of the seller."""
    if syntax == "ubl":
        namespaces = _UBL_NS
        party = "//cac:AccountingSupplierParty/cac:Party"
        paths = (
            f"{party}/cac:PartyIdentification/cbc:ID[@schemeID!='SEPA']",
            f"{party}/cac:PartyLegalEntity/cbc:CompanyID",
        )
    else:
        namespaces = _CII_NS
        party = "//ram:SellerTradeParty"
        paths = (
            f"{party}/ram:ID | {party}/ram:GlobalID",
            f"{party}/ram:SpecifiedLegalOrganization/ram:ID",
        )
    root = etree.fromstring(xml)
    identifiers, legal = (
        [(el.text, el.get("schemeID")) for el in root.xpath(path, namespaces=namespaces)]
        for path in paths
    )
    return identifiers, legal


@pytest.mark.parametrize("syntax", list(_SERIALIZERS))
class TestFrenchIdentifiers:
    def test_written_with_their_schemes(self, syntax: str) -> None:
        xml = _SERIALIZERS[syntax][0]().serialize(_with_seller())

        assert _seller_ids(syntax, xml) == ([(_SIRET, "0009")], [(_SIREN, "0002")])

    def test_same_value_given_twice_is_written_once(self, syntax: str) -> None:
        invoice = _with_seller(
            legal_registration_id=_SIREN,
            legal_registration_id_scheme="0002",
            identifiers=[{"id": _SIRET, "scheme_id": "0009"}, {"id": _SIRET}],
        )

        xml = _SERIALIZERS[syntax][0]().serialize(invoice)

        assert _seller_ids(syntax, xml) == ([(_SIRET, "0009")], [(_SIREN, "0002")])

    def test_other_identifiers_are_kept_and_read_back(self, syntax: str) -> None:
        serializer, parser, _ = _SERIALIZERS[syntax]
        invoice = _with_seller(identifiers=[{"id": "4012345000009", "scheme_id": "0088"}])

        xml = serializer().serialize(invoice)
        parsed = parser().parse(xml)

        assert _seller_ids(syntax, xml)[0] == [(_SIRET, "0009"), ("4012345000009", "0088")]
        assert (parsed.seller.siren, parsed.seller.siret) == (_SIREN, _SIRET)
        assert parsed.seller.identifiers == invoice.seller.identifiers
        assert parsed.seller.legal_registration_id is None
        assert _seller_ids(syntax, serializer().serialize(parsed)) == _seller_ids(syntax, xml)

    def test_read_back_on_both_parties(self, syntax: str) -> None:
        serializer, parser, _ = _SERIALIZERS[syntax]
        invoice = FRInvoice.model_validate(_BASE)

        parsed = parser().parse(serializer().serialize(invoice))

        for role in ("seller", "buyer"):
            before, after = getattr(invoice, role), getattr(parsed, role)
            assert (after.siren, after.siret) == (before.siren, before.siret)
            assert after.identifiers == []

    @pytest.mark.parametrize(
        "legal_id", ["123456789", _SIRET], ids=["bad-check-digit", "siret-under-0002"]
    )
    def test_legal_id_that_is_not_a_siren_stays(self, syntax: str, legal_id: str) -> None:
        serializer, parser, _ = _SERIALIZERS[syntax]
        invoice = _with_seller(
            siren=None, legal_registration_id=legal_id, legal_registration_id_scheme="0002"
        )

        parsed = parser().parse(serializer().serialize(invoice))

        assert parsed.seller.siren is None
        assert parsed.seller.legal_registration_id == legal_id
        assert parsed.seller.legal_registration_id_scheme == "0002"

    def test_several_sirets_stay_identifiers(self, syntax: str) -> None:
        serializer, parser, _ = _SERIALIZERS[syntax]
        identifiers = [
            {"id": _SIRET, "scheme_id": "0009"},
            {"id": "55210055400013", "scheme_id": "0009"},
        ]
        invoice = _with_seller(siret=None, identifiers=identifiers)

        parsed = parser().parse(serializer().serialize(invoice))

        assert parsed.seller.siret is None
        assert parsed.seller.identifiers == invoice.seller.identifiers

    def test_value_changed_after_validation_is_checked(self, syntax: str) -> None:
        invoice = _with_seller()
        invoice.seller.legal_registration_id = "552100554"

        with pytest.raises(ValueError, match="BT-30"):
            _SERIALIZERS[syntax][0]().serialize(invoice)


@pytest.mark.parametrize(
    "fields",
    [
        {"legal_registration_id": "552100554"},
        {"legal_registration_id": _SIREN, "legal_registration_id_scheme": "0009"},
        {"identifiers": [{"id": "55210055400013", "scheme_id": "0009"}]},
    ],
    ids=["other-legal-id", "other-scheme", "other-siret"],
)
def test_contradicting_values_are_refused(fields: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="siren|siret"):
        _with_seller(**fields)
