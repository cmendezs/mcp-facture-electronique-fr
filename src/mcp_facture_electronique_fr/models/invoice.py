"""French e-invoicing Pydantic models — NF XP Z12-012 v1.4 (June 2026) / EN 16931.

All three formats accepted by the French reform (Factur-X, UBL 2.1, CII)
are explicitly based on EN 16931 (NF EN 16931-1).  The primary invoice class
therefore extends EN16931Invoice from mcp-einvoicing-core.

FR-specific fields (SIRET, SIREN, TVA intracommunautaire) are optional
extensions on FRParty. Validation delegates to core TaxIdentifier.
"""

from __future__ import annotations

import warnings
from typing import Annotated, Literal

from mcp_einvoicing_core.en16931 import (
    EN16931Invoice,
    EN16931Party,
    EN16931PartyIdentifier,
)
from mcp_einvoicing_core.models import TaxIdentifier
from pydantic import Field, field_validator, model_validator

# ---------------------------------------------------------------------------
# Factur-X profile URN constants (NF XP Z12-012 / Factur-X 1.10)
# Profile URNs are embedded in the CII payload as ram:ID in the
# GuidelineSpecifiedDocumentContextParameter element.
#
# MINIMUM to EXTENDED: BT-24 table of the Factur-X 1.10 specification (PDF page 2),
# identical to the code lists of the bundled Schematron.
#
# Usage limits in France (Factur-X 1.10, PDF pages 14 and 110): MINIMUM does not
# conform to the e-invoicing reform, BASIC WL is allowed only until 2027-09-01, and
# XRECHNUNG must not be used between two French parties (BR-HYBRID-FR-01).
# XRECHNUNG: Factur-X 1.10 section 7.7 defers to the XRechnung specification. The
# value is the XRechnung 3.0 identifier used by the ZUGFeRD 2.5.2 XRECHNUNG samples.
# ---------------------------------------------------------------------------

FacturXProfile = Literal[
    "urn:factur-x.eu:1p0:minimum",
    "urn:factur-x.eu:1p0:basicwl",
    "urn:cen.eu:en16931:2017#compliant#urn:factur-x.eu:1p0:basic",
    "urn:cen.eu:en16931:2017",
    "urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:extended",
    "urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0",
]

FACTURX_PROFILE_MINIMUM: str = "urn:factur-x.eu:1p0:minimum"
FACTURX_PROFILE_BASICWL: str = "urn:factur-x.eu:1p0:basicwl"
FACTURX_PROFILE_BASIC: str = "urn:cen.eu:en16931:2017#compliant#urn:factur-x.eu:1p0:basic"
FACTURX_PROFILE_EN16931: str = "urn:cen.eu:en16931:2017"
FACTURX_PROFILE_EXTENDED: str = "urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:extended"
FACTURX_PROFILE_XRECHNUNG: str = (
    "urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0"
)

# Values that this package exposed before 0.10.0. The Factur-X Schematron rejects them.
# FRInvoice replaces them, so that existing callers and documents keep working.
_LEGACY_PROFILE_VALUES: dict[str, str] = {
    "urn:factur-x.eu:1p0:basic": FACTURX_PROFILE_BASIC,
    "urn:factur-x.eu:1p0:en16931": FACTURX_PROFILE_EN16931,
    "urn:factur-x.eu:1p0:extended": FACTURX_PROFILE_EXTENDED,
    "urn:factur-x.eu:1p0:xrechnung": FACTURX_PROFILE_XRECHNUNG,
}

# Deprecated: no longer used, kept only so that existing imports keep working.
# Do not write it as schemeID on the CII BT-24 element: Factur-X 1.10 states that
# no identification scheme is to be used there, and EN 16931 rule CII-DT-005 rejects it.
FACTURX_SCHEME_ID: str = "urn:cen.eu:en16931:2017"

# Profile URNs for BT-24 (NF XP Z12-012 v1.3 / v1.4 (June 2026)
# [Unverified against v1.4], §4.4.2).
# EN16931 profile uses the same URN for both UBL and CII syntaxes.
FR_UBL_PROFILE_URN: str = "urn:cen.eu:en16931:2017"
FR_CII_PROFILE_URN: str = "urn:cen.eu:en16931:2017"

# EXTENDED-CTC-FR profile URN (NF XP Z12-012 v1.3 / v1.4 (June 2026)
# [Unverified against v1.4], §4.4.2).
FR_EXTENDED_CTC_FR_PROFILE_URN: str = (
    "urn:cen.eu:en16931:2017#conformant#urn.cpro.gouv.fr:1p0:extended-ctc-fr"
)


# ISO 6523 ICD codes of the French identifiers.
SIREN_SCHEME_ID = "0002"
SIRET_SCHEME_ID = "0009"


# ---------------------------------------------------------------------------
# Party model
# ---------------------------------------------------------------------------


class FRParty(EN16931Party):
    """French trading party — adds SIRET and SIREN identifiers.

    SIRET: 14-digit INSEE establishment identifier (SIREN 9 + NIC 5).
    SIREN: 9-digit INSEE enterprise identifier.
    Both use the Luhn check-digit algorithm, enforced by the field_validators
    below via TaxIdentifier.validate_fr_siret/siren in core.

    In UBL and CII, `siren` is written as the legal registration identifier
    (BT-30 / BT-47) with scheme 0002, and `siret` as a party identifier
    (BT-29 / BT-46) with scheme 0009, ahead of any other `identifiers`.

    The same value may also be given in `legal_registration_id` or
    `identifiers`; it is written once. A different value there is refused:
    a `legal_registration_id` or its scheme that contradicts `siren`, or a
    0009 identifier that contradicts `siret`. To write something else as
    BT-30 / BT-47, leave `siren` unset.
    """

    siret: Annotated[
        str | None,
        Field(
            default=None,
            description=(
                "SIRET — 14-digit INSEE establishment identifier (SIREN 9 + NIC 5). "
                "Format: [0-9]{14}. Check digit: Luhn algorithm on all 14 digits."
            ),
            pattern=r"^\d{14}$",
        ),
    ] = None

    siren: Annotated[
        str | None,
        Field(
            default=None,
            description=(
                "SIREN — 9-digit INSEE enterprise identifier. "
                "Format: [0-9]{9}. Check digit: Luhn algorithm on all 9 digits."
            ),
            pattern=r"^\d{9}$",
        ),
    ] = None

    @field_validator("siret")
    @classmethod
    def _validate_siret(cls, v: str | None) -> str | None:
        if v is None:
            return v
        ok, error = TaxIdentifier.validate_fr_siret(v)
        if not ok:
            msg = f"Invalid SIRET: {error}"
            raise ValueError(msg)
        return v

    @field_validator("siren")
    @classmethod
    def _validate_siren(cls, v: str | None) -> str | None:
        if v is None:
            return v
        ok, error = TaxIdentifier.validate_fr_siren(v)
        if not ok:
            msg = f"Invalid SIREN: {error}"
            raise ValueError(msg)
        return v

    tva_intra: Annotated[
        str | None,
        Field(
            default=None,
            description=(
                "TVA intracommunautaire (BT-31 seller / BT-48 buyer). "
                "Format: FR + 2 check digits + 9-digit SIREN. "
                "Check key: (12 + 3 * (SIREN mod 97)) mod 97."
            ),
        ),
    ] = None

    @field_validator("tva_intra")
    @classmethod
    def _validate_tva_intra(cls, v: str | None) -> str | None:
        if v is None:
            return v
        ok, error = TaxIdentifier.validate_fr_tva_intra(v)
        if not ok:
            msg = f"Invalid TVA intracommunautaire: {error}"
            raise ValueError(msg)
        return v.replace(" ", "").upper()

    def with_wire_identifiers(self) -> FRParty:
        """Return a copy with `siren` and `siret` in the EN 16931 fields.

        Raises:
            ValueError: `siren` or `siret` contradicts `legal_registration_id`,
                its scheme or `identifiers`.
        """
        update: dict[str, object] = {}
        if self.siren:
            if self.legal_registration_id not in (None, self.siren):
                msg = (
                    "siren and legal_registration_id are both BT-30 / BT-47 and differ. "
                    "Set only one of them."
                )
                raise ValueError(msg)
            if self.legal_registration_id_scheme not in (None, SIREN_SCHEME_ID):
                msg = f"legal_registration_id_scheme of a siren must be {SIREN_SCHEME_ID}."
                raise ValueError(msg)
            update["legal_registration_id"] = self.siren
            update["legal_registration_id_scheme"] = SIREN_SCHEME_ID
        if self.siret:
            siret = EN16931PartyIdentifier(id=self.siret, scheme_id=SIRET_SCHEME_ID)
            others = []
            for identifier in self.identifiers:
                if identifier.id == self.siret and identifier.scheme_id in (None, SIRET_SCHEME_ID):
                    siret.scheme_name = siret.scheme_name or identifier.scheme_name
                elif identifier.scheme_id == SIRET_SCHEME_ID:
                    msg = (
                        f"siret and an identifier with scheme {SIRET_SCHEME_ID} differ. "
                        "Set only one of them."
                    )
                    raise ValueError(msg)
                else:
                    others.append(identifier)
            update["identifiers"] = [siret, *others]
        return self.model_copy(update=update)

    @model_validator(mode="after")
    def _check_identifier_conflicts(self) -> FRParty:
        self.with_wire_identifiers()
        return self

    @model_validator(mode="after")
    def _sync_tva_to_vat_id(self) -> FRParty:
        if self.tva_intra and not self.vat_id:
            normalized = (
                self.tva_intra if self.tva_intra.startswith("FR") else f"FR{self.tva_intra}"
            )
            self.vat_id = normalized
        return self


# ---------------------------------------------------------------------------
# Invoice model
# ---------------------------------------------------------------------------


class FRInvoice(EN16931Invoice):
    """French electronic invoice — NF XP Z12-012 v1.4 (June 2026) / EN 16931.

    Extends EN16931Invoice with French-specific party identifiers.
    Accepted formats: Factur-X (PDF/A-3 + CII), UBL 2.1, CII (NF XP Z12-012).

    The `profile` field should be one of the FacturXProfile URNs for Factur-X
    submissions, or FR_UBL_PROFILE_URN / FR_CII_PROFILE_URN for UBL/CII. The
    short values used before 0.10.0 (for example `urn:factur-x.eu:1p0:basic`)
    are replaced with the correct ones, with a DeprecationWarning.

    `business_process` (BT-23, inherited from EN16931Invoice) is distinct from
    `profile` (BT-24): callers route Chorus Pro / PDP business-process routing
    codes through it. FRUBLSerializer emits it as `<cbc:ProfileID>` when set
    (mcp-einvoicing-core >=1.15.0); the CII serialiser emits it as
    `<ram:BusinessProcessSpecifiedDocumentContextParameter><ram:ID>` via the
    inherited base `_build_root`. Leave unset for flows that do not require
    business-process routing.
    """

    seller: FRParty = Field(..., description="Seller (BG-4) with optional SIRET/SIREN")
    buyer: FRParty = Field(..., description="Buyer (BG-7) with optional SIRET/SIREN")

    @field_validator("profile")
    @classmethod
    def _replace_legacy_profile(cls, value: str) -> str:
        """Replace a short Factur-X profile value used before 0.10.0."""
        replacement = _LEGACY_PROFILE_VALUES.get(value)
        if replacement is None:
            return value
        warnings.warn(
            f"{value!r} is not a valid Factur-X profile identifier (BT-24); "
            f"using {replacement!r} instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        return replacement
