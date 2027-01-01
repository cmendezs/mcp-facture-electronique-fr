# Release Process

This document describes how to release a new version of `mcp-facture-electronique-fr` to PyPI and the official MCP registry.

## One-Time Setup Requirements

### PyPI Trusted Publishing

PyPI publishing is fully automated via OIDC (no token stored). The Trusted Publisher is configured on PyPI under `cmendezs/mcp-facture-electronique-fr`, workflow `publish.yml`, environment `pypi`. No `.env` or secret needed.

### MCP Publisher CLI

Binary installed at `~/.local/bin/mcp-publisher` (already in `PATH`). To update to a newer version:

```bash
curl -L "https://github.com/modelcontextprotocol/registry/releases/latest/download/mcp-publisher_darwin_arm64.tar.gz" \
  | tar xzf - -C ~/.local/bin/
```

### MCP Registry Authentication

Authenticate once with GitHub (device flow):

```bash
mcp-publisher login github
```

---

## Release Steps

### 1. Bump the version

Edit **both** files — replace `X.X.X` with the new version (e.g. `0.1.3` → `0.1.4`):

- `pyproject.toml` → `version = "X.X.X"`
- `server.json` → `"version": "X.X.X"` and `"version": "X.X.X"` (in `packages[]`)

### 2. Commit, tag and push

GitHub Actions publishes to PyPI automatically on tag push.

```bash
git add pyproject.toml server.json
git commit -m "chore: bump version to X.X.X"
git push origin main
git tag vX.X.X
git push origin vX.X.X
```

### 3. Publish to the MCP registry

```bash
mcp-publisher publish
```

Expected output:
```
✓ Successfully published
✓ Server io.github.cmendezs/mcp-facture-electronique-fr version X.X.X
```

---

## Changelog

### [0.12.0] - 2027-01-01

#### Changed
- `validate_facturx` uses the Factur-X 1.10 / ZUGFeRD 2.6 Schematron rules, which apply from 2027-01-04. They replace the 1.09.2 rules for all profiles (MINIMUM, BASIC WL, BASIC, EN 16931, EXTENDED). The same XML can give a different result than with 0.11.0.
- The profile identifiers (BT-24) are unchanged.
- The `validate_facturx` description states the limits that Factur-X 1.10 sets in France and that the Schematron check does not enforce: MINIMUM does not conform to the e-invoicing reform, BASIC WL is allowed only until 2027-09-01, and the XRECHNUNG profile must not be used between two French parties (BR-HYBRID-FR-01).
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.45.0`, also in the `xslt2` extra, which now has the `<2.0.0` upper bound.

### [0.11.0] - 2026-12-31
#### Fixed
- `FRParty.siren` and `FRParty.siret` were accepted and never written by `FRUBLSerializer` and `FRCIISerializer`. `siren` is now written as the legal registration identifier (BT-30 / BT-47) with scheme `0002`, and `siret` as a party identifier (BT-29 / BT-46) with scheme `0009`, ahead of any other `identifiers`.
#### Changed
- `FRUBLParser` and `FRCIIParser` read them back into `siren` and `siret`. A value that is not a valid SIREN or SIRET, or one of several `0009` identifiers, stays in `legal_registration_id` or `identifiers`.
- `FRParty` refuses a `legal_registration_id` or scheme that contradicts `siren`, and a `0009` identifier that contradicts `siret`. The same value given twice is written once. To write another value as BT-30 / BT-47, leave `siren` unset.
- The XML of an invoice whose parties have a SIREN or SIRET now contains these elements.
- In Factur-X EN 16931, a buyer may have one identifier with a scheme (FX-SCH-A-000164). A buyer with a `siret` and another identifier with a scheme therefore fails validation.
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.44.1`.

### [0.10.1] - 2026-12-31

- Security: flow, webhook and directory tools validate identifiers before placing them in an API path, so a value such as `../flows/x` can no longer redirect a request to another endpoint of the platform.
- Core pin raised to `>=1.43.0`.

### [0.10.0] - 2026-12-31
#### Fixed
- The Factur-X profile identifiers (BT-24) for BASIC, EN 16931 and EXTENDED now have the values given in Factur-X 1.09.2. The short values used before were rejected by the Factur-X Schematron (FX-SCH-A-000493, FX-SCH-A-000556, FX-SCH-A-000636), so every invoice written with one of these three profiles failed validation. New values:
  - BASIC: `urn:cen.eu:en16931:2017#compliant#urn:factur-x.eu:1p0:basic`
  - EN 16931: `urn:cen.eu:en16931:2017`
  - EXTENDED: `urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:extended`
- `FACTURX_PROFILE_XRECHNUNG` is now the XRechnung 3.0 identifier, `urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0`. The previous value appears in no specification.
#### Changed
- `FacturXProfile` and the matching `FACTURX_PROFILE_*` constants carry the new values. Code that compares a profile with a hard-coded short value must be updated; code that uses the constants needs no change.
- The `validate_facturx` documentation states that EXTENDED-CTC-FR documents always trigger FX-SCH-A-000636, because the EXTENDED code list does not contain their identifier.
#### Deprecated
- `FRInvoice` still accepts the short values `urn:factur-x.eu:1p0:basic`, `:en16931`, `:extended` and `:xrechnung`, from callers and from parsed documents. It replaces them with the correct value and emits a `DeprecationWarning`. `validate_facturx` checks the XML as received and still reports them.

### [0.9.3] - 2026-12-31
#### Fixed
- The CII output no longer carries `schemeID="urn:cen.eu:en16931:2017"` on `GuidelineSpecifiedDocumentContextParameter/ID` (BT-24). The EN 16931 CII rules CII-DT-005 and BR-CL-11 reject that attribute, so every invoice serialised by `FRCIISerializer` failed them. Factur-X 1.09.2 states for BT-24 that no identification scheme is to be used; the section 3.4 cited earlier as the source does not exist in that document.
#### Deprecated
- `FACTURX_SCHEME_ID` is no longer used. The name stays importable from `mcp_facture_electronique_fr.models` for compatibility.

### [0.9.2] - 2026-12-08
#### Security
- A confirmation token now only confirms the tool and the arguments it was issued for. Previously any unexpired token was accepted, so a token issued for one sign, submit or delete tool could execute another one, or the same one with different arguments.
#### Changed
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.39.0`.

### [0.9.1] - 2026-09-12
#### Changed
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.34.1` (was `>=1.34.0`). This package's own CI now runs `CHECK_PUBLIC_HYGIENE`, the pre-publish audit check that blocks accidental citations of the private orchestration repo.

### [0.9.0] - 2026-09-09
#### Added
- `FlowClient` now also implements `mcp-einvoicing-core`'s
  `BaseLifecycleManager` (via multiple inheritance alongside
  `BaseEInvoicingClient`), resolving CORE-2's own observation
  that FR's docstring names it as the abstraction's intended primary user despite
  never implementing it (core audit Step 8).
- `FRSubmissionMetadata` (file_name, flow_syntax, processing_rule,
  flow_type, tracking_id, sha256) and `FRSearchCriteria`
  (processing_rule, flow_type, status, flow_direction, ack_status,
  updated_after, updated_before, tracking_id, limit): typed subclasses of
  core's `SubmissionMetadata`/`SearchCriteria`.
- `tests/test_metadata.py` and `__version__` in `__init__.py` (both
  previously missing) — closes the version-slot drift gap this package
  had going forward.

#### Changed
- `submit_document`/`get_document_status`/`search_documents` are thin
  adapters delegating to the existing `submit_flow`/`get_flow`/
  `search_flows` methods, for callers wanting the generic cross-country
  interface. `submit_lifecycle_status` keeps its own rich, CDAR-specific
  signature unchanged (not the base class's generic 3-arg shape) — every
  existing MCP tool still calls it by that signature; the method name
  alone satisfies the base class since Python does not enforce signature
  compatibility on a non-abstract override. No existing tool name,
  parameter, or return shape changed.
- `mcp-einvoicing-core` floor pin bumped to `>=1.34.0,<2.0.0`.

New tests in `test_flow.py`'s `TestBaseLifecycleManagerAdapter` (5
tests). 270/270 tests passing (265 prior + 5 new); `ruff check` and
`ruff format --check` both clean; cross-package audit re-run with zero
BLOCKING findings.

### [0.8.2] - 2026-08-14
#### Changed
- **Factur-X 1.08 → 1.09.2 / EN 16931 code lists v17b spec-asset upgrade**
  (FNFE-MPE/FeRD joint common release with `mcp-einvoicing-de` v0.8.2,
  effective 2026-09-01): replaced the bundled Schematron/XSLT/codedb in
  `src/mcp_facture_electronique_fr/resources/facturx/{MINIMUM,BASICWL,BASIC,
  EN16931,EXTENDED}/`, the dev-reference specs in `specs/facturx/`, and the
  top-level spec PDF, field-mapping xlsx, and appendices. `specs/facturx/XSD_CII_D22B/`
  was already D22B and byte-identical to the new release — left unchanged.
  Reconciled stale `1.0.07`/`1.08` version labels in `wire_formats.py`,
  `models/invoice.py`, `validators.py`, `tools/facturx_tools.py`, `README.md`,
  `README.fr.md`, and `specs/README.md`. No API, profile-URN, or wire-format
  change — profile URNs remain version-independent
  (`urn:factur-x.eu:1p0:<profile>`).
- **CI lint pin:** `ruff>=0.4.0` had no upper bound, so CI's `pip install
  -e ".[dev]"` picked up ruff 0.16.x, whose default rule set grew from 61 to
  415 rules with no `[tool.ruff.lint]` `select` configured, breaking CI on
  files this release never touched. Pinned to `ruff>=0.4.0,<0.16.0` (matching
  the workspace-locked 0.15.12) and fixed the 219 findings the newer default
  set surfaced: import sorting, `dict()` → literal, narrowed 6 previously
  blind `except Exception` fallbacks in `directory_client.py`/`flow_client.py`/
  `flow_tools.py` to their actual expected exception types (behavior
  unchanged — same fallback paths, same triggering conditions), and narrowed
  3 `pytest.raises(Exception)` in `test_wire_formats.py` to `ValueError`
  (matching what `_decimal_str` actually raises). *(v0.8.1 was tagged but
  never reached PyPI — CI failed on this pre-existing lint drift before the
  publish job could run; superseded by this release rather than retagged.)*

#### Known issues
- If FR's EXTENDED-profile validation reproduces DE's `BR-FXEXT-CO-15` finding
  on invoices with a VAT total (tracked as DE-ZF252-3 for the ZUGFeRD 2.5.2
  upgrade), it is a pre-existing FeRD/FNFE-MPE stylesheet characteristic, not
  a regression from this upgrade.

### [0.8.0] - 2026-07-15
Remediation sprint for the 2026-07 full-sweep audit. Core pin bumped to `>=1.15.0,<2.0.0`.
#### Fixed
- **FR-SC-1 (HIGH):** `FRCIISerializer._build_root` no longer builds a
  parallel `ExchangedDocumentContext` subtree via `etree.SubElement(...,
  text=invoice.profile)` — lxml turns an unrecognised `text=` kwarg into a
  real XML attribute named `text`, leaving the actual element text empty.
  The serialiser now delegates fully to `super()._build_root()` (which
  also correctly emits BT-23 `BusinessProcessSpecifiedDocumentContextParameter`
  when `business_process` is set) and only adds the `schemeID` attribute
  onto the existing `GuidelineSpecifiedDocumentContextParameter/ID` element.
- **FR-SH-2 (MEDIUM):** `_validate_against_xsd` (e-reporting XSD validation)
  parsed untrusted XML with the stdlib `xml.etree.ElementTree` parser and a
  bare `lxml.etree.fromstring`. Both call sites now route through core's
  `safe_fromstring` (XXE / DoS hardened).
- **FR-SH-1 (MEDIUM):** e-reporting XML builders (`_build_transaction_invoice`,
  `_build_payment_invoice`) interpolated caller-supplied amount/percent
  fields into XML templates without escaping. All amount/percent fields are
  now coerced through `Decimal` first (new `_decimal_str` helper), rejecting
  injected markup with a structured `{"error": ...}` response.
- **FR-SH-3 (LOW):** `FRParty.siret` / `FRParty.siren` were pattern-only
  (14/9 digits) with no check-digit enforcement despite the docstring
  claiming Luhn validation. Added `field_validator`s delegating to core's
  `TaxIdentifier.validate_fr_siret` / `validate_fr_siren`.
- **FR-LC-1 (LOW, `[Unverified]` — no CDAR XSD bundled to confirm max
  cardinality directly):** `_build_lifecycle_status_xml` could emit two
  sibling `<ram:SpecifiedDocumentStatus>` elements when both a reason and a
  payment were set on the same status. Every bundled Annex B / `examples/cdar`
  worked example shows at most one status block per
  `ReferenceReferencedDocument`, so reason and payment content are now
  merged into a single block.
#### Added
- `tests/test_wire_formats.py` (FR-TC-1): `wire_formats.py` was previously
  at 0% test coverage; now at 100%. Covers CII BT-24 roundtrip (schemeID +
  text, no stray `text=` attributes) across every bundled Factur-X profile,
  UBL BT-23/BT-24 roundtrip, e-reporting XXE/injection guards, and SIRET/SIREN
  Luhn validation.
- Audit gate CHECK 7 (FR-AG-2): BLOCKING CII/UBL generate → parse structural
  roundtrip — the guardrail that would have caught FR-SC-1. Does not depend
  on the optional `saxonche` backend, so it always runs in CI. CHECK 2 also
  now covers the Factur-X, e-reporting, and webhook tool groups (previously
  only flow/directory tools were required).
#### Changed
- `FRInvoice.business_process` docstring documents Chorus Pro / PDP routing
  usage (FR-SC-2); consumer wiring itself required no code change beyond the
  core pin bump — `mcp-einvoicing-core` 1.15.0 already emits
  `<cbc:ProfileID>` for UBL when `business_process` is set.
#### Documentation
- (FR-DOC-1) Corrected base standard
  from NF XP Z12-013 (API spec) to NF XP Z12-012 (formats spec), and pathway
  from `InvoiceDocument` to `EN16931Invoice` (matches `FRInvoice(EN16931Invoice)`).
- (FR-DOC-2) Flipped FR-SC-1 / FR-CORE-1 /
  FR-CORE-2 from BLOCKING/`[CONFIRMED GAP]` to `[DONE]` (resolved in Sprint 1,
  v0.4.0). Added an `FR_VAT_RATES` reference table by territory (FR-TL-1):
  metropolitan (20/10/5.5/2.1), Corsica (20/13/10/2.1/0.9), DOM
  (8.5/2.1/1.75/1.05) — advisory only, not enforced by this CS-architecture
  package.

### [0.7.0] - 2026-07-05
#### Added
- **CDAR PPF recipient + dispute fields (FR-CDAR-PPF-RECIPIENT-2026-07,
  resolved):** `PAConfig` gained optional `ppf_global_id` / `ppf_scheme_id`
  (default `0238`) / `ppf_name` (default `PPF`) / `ppf_role_code` (default
  `DFH`). `ppf_global_id` is unset by default — no bundled worked-example
  value (`9998`, `0000`) is a stable production identifier, so callers must
  supply their own. When set, `flow_client._build_lifecycle_status_xml`
  emits a second `RecipientTradeParty` sibling, matching the three-recipient
  shape confirmed in `UC2_F202500004_02-CDV-213_Rejetee.xml`. `submit_lifecycle_status`
  also gained `requested_action_code` / `requested_action` (MDT-121/122, per
  the `En_litige` worked example) and `included_note` (per the `Rejetee`
  worked example).
- **PPF Annuaire (directory) wiring (FR-FLUX11-2026-06, closed for the CRUD
  surface):** the directory tools are now wired directly against the
  bundled PPF-platform swagger `ppf-openapi-annuaire-api-public-1.11.0-openapi.json`
  (20 tools covering SIREN/SIRET lookup and search, code-routage CRUD,
  ligne-annuaire CRUD, and healthcheck). This is a deliberate framing
  shift: the tools are now PPF-platform-specific, not a PDP-agnostic Annex
  B abstraction — see the README "PPF Annuaire" note. New
  `models/annuaire.py` module for the write-path request bodies. The bulk
  `AnnuaireConsultationF11` full/differential sync flow remains out of
  scope, re-parked as `FR-FLUX11-BULK-2026-07` (blocked on the XP Z12-013
  swagger resupply).
- **Annex B v1.4 regression fixtures (FR-UC-CATALOG-2026-06, closed):**
  `tests/conftest.py` discovers the bundled Annex B v1.4 worked-example
  catalog (skips cleanly on wheel installs, where `specs/` is excluded).
  `tests/test_annex_b_regression.py` runs Factur-X Schematron validation
  and CDAR shape parsing over the discovered examples.
  `tests/test_flow.py` gained a worked-example reconstruction test
  comparing `_build_lifecycle_status_xml` output against the bundled CDAR
  examples that correspond to a `_STATUS_MAP` entry.
#### Changed
- `PA_BASE_URL_DIRECTORY` is deprecated (no longer read); the PPF Annuaire
  client now uses `PPF_ANNUAIRE_BASE_URL`, defaulting to the swagger's
  production `servers` URL.
- Several directory-tool parameter names changed to match the PPF Annuaire
  swagger contract (e.g. `addressing_identifier` → `id_instance`,
  `platform_id` → `matricule_plateforme`).
#### Fixed
- SIREN/SIRET validation in `tools/directory_tools.py` now delegates to
  core's `TaxIdentifier.validate_fr_siren()` / `validate_fr_siret()` instead
  of a duplicate inline Luhn implementation.

### [0.6.0] - 2026-07-03
#### Changed
- Bundled specs refreshed to the June 2026 AFNOR delivery: XP Z12-012 v1.4
  (FA301169) + Annex A/B v1.4, XP Z12-013 June 2026 text (FA301171, v1.2.0
  wire contract unchanged), XP Z12-014 v1.4 (FA301170) + Annex A/B v1.4.
  Docs and docstrings updated to cite the new versions. See `specs/README.md`
  for the full version history.
- `VATEX_CODES_EU` / `VATEX_CODES_FR` constants added to `ereporting_tools.py`
  (NF XP Z12-012 Annex A v1.4 "Codelists for XML Fx" worksheet). Documented,
  not enforced — `exemption_reason_code` (TT-59) remains free-form, consistent
  with this server's no-payload-semantic-validation design.
- **Packaging fix:** Factur-X 1.08 Schematron stylesheets (FNFE-MPE, no AFNOR
  restriction) and the DGFiP e-reporting XSDs are now bundled under
  `src/mcp_facture_electronique_fr/resources/`, shipped in the wheel/sdist.
  Previously `_XSD_DIR` in `ereporting_tools.py` resolved to `specs/dgfip/xsd/`,
  which `pyproject.toml` excludes from both build targets — `validate_ereporting_xml`'s
  `xsd` validation level was non-functional for any `pip`/`uvx`-installed copy
  of the server, silently falling back to well-formedness-only checks. Fixed.
#### Added
- `validate_facturx` MCP tool (`tools/facturx_tools.py`, `validators.py`):
  Schematron (SVRL) validation for Factur-X CII XML against MINIMUM, BASICWL,
  BASIC, EN16931, EXTENDED, and EXTENDED-CTC-FR (mapped to the generic
  EXTENDED ruleset — AFNOR has not published a CTC-FR-specific Schematron).
#### Fixed
- **FR-XSLT2-1 (resolved):** all five bundled Factur-X 1.08 Schematron
  stylesheets use XPath 2.0 constructs that `lxml`/`libxslt` (XSLT 1.0 only)
  cannot compile. `validators.py` now dispatches through
  `mcp_einvoicing_core.schematron.load_schematron_validator()` (core v1.14.0),
  which resolves these stylesheets to `SaxonSchematronValidator` (Saxon-HE via
  the optional `saxonche` extra). `validate_facturx` now returns real
  Schematron findings instead of `level="unavailable"`. Requires
  `pip install mcp-facture-electronique-fr[xslt2]` (or `mcp-einvoicing-core[xslt2]`
  directly); without it, the tool still degrades gracefully to
  `level="unavailable"`, `is_valid=None`. Same root cause as `DE-XSLT2-1`
  (ZUGFeRD), resolved once in core rather than duplicated per package. Core
  dependency bumped to `>=1.14.0`.
#### Fixed
- **FR-CDAR-MISMATCH-1 (resolved):** `flow_client._build_lifecycle_status_xml`
  previously emitted a custom `<LifecycleStatus>` shape matching no part of
  the real AFNOR CDAR schema. Rewritten to emit the actual UN/CEFACT
  `rsm:CrossDomainAcknowledgementAndResponse` document (`ExchangedDocumentContext`,
  `ExchangedDocument` with Sender/Issuer/Recipient trade parties,
  `AcknowledgementDocument`/`ReferenceReferencedDocument` with `StatusCode`/
  `ProcessConditionCode`/`ProcessCondition`, `SpecifiedDocumentStatus` for
  reasons and payment characteristics), verified field-by-field against 11
  official AFNOR worked examples under `specs/examples/cdar/` and the v1.4
  annex, plus the MDT-88/MDT-105/MDT-106 status code mapping table
  (`XP_Z12-012_Annexe_A_2026_V1.4_VF.xlsx`, sheet "CDV FE - CDAR"). The
  `submit_lifecycle_status` tool gained required party/invoice-reference
  parameters (`invoice_id`, `invoice_issue_date`, `issuer_party_*`,
  `recipient_party_*`) needed to build a structurally valid document — these
  were previously absent from the API entirely. `PartiallyApproved`'s
  `ProcessCondition` label text is `[Inference]` (pattern-matched from the
  other multi-word labels; no worked example ships one). A second
  `RecipientTradeParty` for the PPF and the optional `RequestedActionCode`/
  `IncludedNote` fields seen in one example are deliberately not modelled —
  deferred.
#### Deferred (FR June 2026 follow-up)
- Flux 11 (directory-service `AnnuaireConsultationF11`): data shape confirmed
  via Annex A v1.4, but no swagger endpoint was resupplied for June 2026 — no
  client method added; fabricating an unverified endpoint path was rejected.
- Credit-note prohibition, discount/charge refinement, rounding-rule
  reconciliation, and the ~44-scenario use-case catalog: confirmed doc-only —
  this CS server does not model invoice content, so no code change applies.

### [0.5.0] - 2026-06-25
#### Added
- `FRParty.tva_intra` field with `@field_validator` calling
  `TaxIdentifier.validate_fr_tva_intra()` from core v1.9.0. Model validator
  auto-syncs `tva_intra` to `vat_id` (BT-31/BT-48) for UBL/CII emission.
- **Webhook Service** (XP Z12-013 v1.2.0): 5 new MCP tools (`list_webhooks`,
  `get_webhook`, `create_webhook`, `update_webhook`, `delete_webhook`) and
  corresponding `FlowClient` methods. Human-in-the-loop for create/delete.
- `PA_ORGANIZATION_ID` config field and `Organization-Id` header injection
  in both `FlowClient` and `DirectoryClient` for multi-tenant AP contexts
  (FR-14, XP Z12-013 v1.2.0).
- "Scope (Compatible Solution)" section in README.md and README.fr.md (FR-9/FR-10).
- Scope notes added to `submit_flow`, `validate_ereporting_xml`,
  `submit_transaction_report`, and `submit_payment_report` docstrings.
- `FR_EXTENDED_CTC_FR_PROFILE_URN` constant for the EXTENDED-CTC-FR profile
  (NF XP Z12-012 v1.3 §4.4.2).
#### Fixed
- `FR_UBL_PROFILE_URN` corrected from Peppol BIS 3.0 placeholder to
  `urn:cen.eu:en16931:2017` (NF XP Z12-012 v1.3 §4.4.2, FR-INV-1).
- Rounding mode confirmed as HALF_UP per NF XP Z12-012 v1.3 §4.4.6 (FR-INV-3).
- Removed stale `[Unverified]` markers from `wire_formats.py` and `models.py`.
- Core lower-bound bumped to `>=1.9.0,<2.0.0`.
- Audit `_INTENTIONAL_OVERRIDES` expanded for core v1.8.0/v1.9.0 symbols.
- Audit `_PKG_MODULES` and CHECK_5 imports fixed to use fully qualified paths.

### [0.4.0] - 2026-05-31
#### Added
- `FRInvoice(EN16931Invoice)` and `FRParty(EN16931Party)` in `models.py`.
  Corrects the long-standing incorrect non-EN 16931 classification; set
  `_IS_EN16931_FAMILY = True` in `audit/audit_vs_core.py`.
  **[FR-SC-1] BLOCKING resolved.**
- `FRUBLSerializer` and `FRUBLParser` extending `EN16931UBLSerializer` /
  `EN16931UBLParser` from core v1.3.0. Needed for Chorus Pro UBL 2.1
  submission and NF XP Z12-012 compliance. **[FR-CORE-1] resolved.**
- `FRCIISerializer` and `FRCIIParser` extending `EN16931CIISerializer` /
  `EN16931CIIParser`. `FRCIISerializer` injects `schemeID="urn:cen.eu:en16931:2017"`
  per Factur-X 1.0.07 §3.4. **[FR-CORE-2] resolved.**
- Core lower-bound bumped to `>=1.3.0,<2.0.0`.
#### Fixed
- YAML syntax error in `.github/workflows/publish.yml` (multi-line `python -c`
  replaced with `run: |` block scalar).

### [0.3.0] - 2026-05-21
#### Changed / Added
- **[FR-1] HIGH:** XML escaping via `xml.sax.saxutils.escape()` in
  `_build_lifecycle_status_xml`; well-formedness test added.
- **[FR-2] HIGH:** `_parse_error_body` overridden in `FlowClient` and `DirectoryClient`
  to parse `errorCode`/`errorMessage` from XP Z12-013 error bodies.
- **[FR-3] MEDIUM:** `audit/audit_vs_core.py` scaffolded; wired into `publish.yml`
  as blocking CI gate.
- **[FR-4] MEDIUM:** Interim SIREN/SIRET Luhn validators in `tools/directory_tools.py`;
  marked `[GAP id=FR-SIRET-VALIDATOR]` pending core addition.
- **[FR-5] MEDIUM:** XP Z12-013, XP Z12-012, v1.2.0 Swagger, and CDAR XML examples
  added to `specs/`; `specs/README.md` updated.
- **[FR-6]** `LifecycleStatusCode` Literal added.
- **[FR-7]** `_check_flow_not_terminal()` pre-flight helper added.
- **[FR-8]** `pa_oauth_scope` split into `pa_oauth_scope_flow` and
  `pa_oauth_scope_directory` in `PAConfig`.
- **[FR-11]** `specs/README.md` with source URL, version, and retrieval date.
- **[FR-12]** XP Z12-013 v1.1.0 → v1.2.0 delta: 5 Directory write endpoints
  tombstoned, 3 B2G processing rules added, 204 handling fixed.
- **[FR-15]** DGFiP Flux 10 e-reporting: `specs/dgfip/` populated; new tools
  `submit_transaction_report`, `submit_payment_report`, `validate_ereporting_xml`;
  36 new tests; 118 total passing; ruff clean.

### [0.2.2] - 2026-04-29
#### Changed
- Improved tool descriptions for `search_company` and `update_routing_code`:
  added Behavior, Response, and Usage Guidelines sections.

### [0.2.1] - 2026-04-29
#### Changed
- Improved tool descriptions for `search_establishment`, `search_routing_code`,
  `create_routing_code`, `search_directory_line`, and `submit_flow`: added
  explicit Behavior, Response, and Usage Guidelines sections to each docstring.

### [0.2.0] - 2026-04-19
#### Changed
- Refactored to use `mcp-einvoicing-core>=0.1.0` as base package.
  Shared utilities (`TokenCache`, `OAuthConfig`, `BaseEInvoicingClient`, logging,
  `format_error`) are now imported from the base package instead of being duplicated
  locally. `FlowClient` and `DirectoryClient` extend `BaseEInvoicingClient`.

### [0.1.3] - 2025-xx-xx
- Previous release.

---

## Notes

- The MCP registry does **not** sync automatically with PyPI or GitHub — step 3 is required for every release.
- The `server.json` description field must be **≤ 100 characters**.
- PyPI rejects re-uploads of the same version — always bump before tagging.
- GitHub Actions creates the GitHub Release automatically (with release notes) alongside the PyPI publish.
