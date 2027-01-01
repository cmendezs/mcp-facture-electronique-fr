# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

---

## [0.12.0] - 2027-01-01

### Changed
- `validate_facturx` uses the Factur-X 1.10 / ZUGFeRD 2.6 Schematron rules, which apply from 2027-01-04. They replace the 1.09.2 rules for all profiles (MINIMUM, BASIC WL, BASIC, EN 16931, EXTENDED). The same XML can give a different result than with 0.11.0.
- The profile identifiers (BT-24) are unchanged.
- The `validate_facturx` description states the limits that Factur-X 1.10 sets in France and that the Schematron check does not enforce: MINIMUM does not conform to the e-invoicing reform, BASIC WL is allowed only until 2027-09-01, and the XRECHNUNG profile must not be used between two French parties (BR-HYBRID-FR-01).
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.45.0`, also in the `xslt2` extra, which now has the `<2.0.0` upper bound.

---

## [0.11.0] - 2026-12-31

### Fixed
- `FRParty.siren` and `FRParty.siret` were accepted and never written by `FRUBLSerializer` and `FRCIISerializer`. `siren` is now written as the legal registration identifier (BT-30 / BT-47) with scheme `0002`, and `siret` as a party identifier (BT-29 / BT-46) with scheme `0009`, ahead of any other `identifiers`.

### Changed
- `FRUBLParser` and `FRCIIParser` read them back into `siren` and `siret`. A value that is not a valid SIREN or SIRET, or one of several `0009` identifiers, stays in `legal_registration_id` or `identifiers`.
- `FRParty` refuses a `legal_registration_id` or scheme that contradicts `siren`, and a `0009` identifier that contradicts `siret`. The same value given twice is written once. To write another value as BT-30 / BT-47, leave `siren` unset.
- The XML of an invoice whose parties have a SIREN or SIRET now contains these elements.
- In Factur-X EN 16931, a buyer may have one identifier with a scheme (FX-SCH-A-000164). A buyer with a `siret` and another identifier with a scheme therefore fails validation.
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.44.1`.

---

## [0.10.1] - 2026-12-31

### Security
- Flow, webhook and directory tools validate identifiers before placing them in an API path. A value such as `../flows/x` or `x?y` could previously redirect the request, including PATCH, PUT and DELETE, to another endpoint of the configured platform. Routing and addressing identifiers are percent-encoded, since they may contain `/`.

### Changed
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.43.0`.

---

## [0.10.0] - 2026-12-31

### Fixed
- The Factur-X profile identifiers (BT-24) for BASIC, EN 16931 and EXTENDED now have the values given in Factur-X 1.09.2. The short values used before were rejected by the Factur-X Schematron (FX-SCH-A-000493, FX-SCH-A-000556, FX-SCH-A-000636), so every invoice written with one of these three profiles failed validation. New values:
  - BASIC: `urn:cen.eu:en16931:2017#compliant#urn:factur-x.eu:1p0:basic`
  - EN 16931: `urn:cen.eu:en16931:2017`
  - EXTENDED: `urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:extended`
- `FACTURX_PROFILE_XRECHNUNG` is now the XRechnung 3.0 identifier, `urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0`. The previous value appears in no specification.

### Changed
- `FacturXProfile` and the matching `FACTURX_PROFILE_*` constants carry the new values. Code that compares a profile with a hard-coded short value must be updated; code that uses the constants needs no change.
- The `validate_facturx` documentation states that EXTENDED-CTC-FR documents always trigger FX-SCH-A-000636, because the EXTENDED code list does not contain their identifier.

### Deprecated
- `FRInvoice` still accepts the short values `urn:factur-x.eu:1p0:basic`, `:en16931`, `:extended` and `:xrechnung`, from callers and from parsed documents. It replaces them with the correct value and emits a `DeprecationWarning`. `validate_facturx` checks the XML as received and still reports them.

---

## [0.9.3] - 2026-12-31

### Fixed
- The CII output no longer carries `schemeID="urn:cen.eu:en16931:2017"` on `GuidelineSpecifiedDocumentContextParameter/ID` (BT-24). The EN 16931 CII rules CII-DT-005 and BR-CL-11 reject that attribute, so every invoice serialised by `FRCIISerializer` failed them. Factur-X 1.09.2 states for BT-24 that no identification scheme is to be used; the section 3.4 cited earlier as the source does not exist in that document.

### Deprecated
- `FACTURX_SCHEME_ID` is no longer used. The name stays importable from `mcp_facture_electronique_fr.models` for compatibility.

---

## [0.9.2] - 2026-12-08

### Security
- A confirmation token now only confirms the tool and the arguments it was issued for. Previously any unexpired token was accepted, so a token issued for one sign, submit or delete tool could execute another one, or the same one with different arguments. A mismatched call now returns `awaiting_confirmation` with a new token.

### Changed
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.39.0`.

---

## [0.9.1] - 2026-09-12

### Changed
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.34.1` (was `>=1.34.0`). This package's own CI now runs `CHECK_PUBLIC_HYGIENE`, the pre-publish audit check that blocks accidental citations of the private orchestration repo.

---

## [0.8.2] - 2026-08-22

### Added
- Initial changelog. Prior release history is recorded in the Git tags and
  GitHub Releases for this repository.
