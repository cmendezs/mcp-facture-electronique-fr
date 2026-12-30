# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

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
