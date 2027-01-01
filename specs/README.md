# mcp-facture-electronique-fr — Specification assets

Reference files for the AFNOR XP Z12-013 Compatible Solution (CS) integration.

## AFNOR XP Z12-012, XP Z12-013 and XP Z12-014

The AFNOR standards, annexes, API definitions and worked examples are protected by AFNOR
copyright and are not distributed in this repository. They are available from the AFNOR
boutique (references FA300082, FA300084, FA301169, FA301170, FA301171). The server
implements the XP Z12-013 v1.2.0 wire contract.

To run the tests that use the worked examples, set `AFNOR_SPECS_DIR` to a local folder
that holds them.

---

## Factur-X 1.10 — XSD, Schematron, and XSLT (`facturx/`)

Factur-X 1.10 / ZUGFeRD 2.6, joint FeRD/FNFE-MPE common release, dated
2026-12-08, applicable from 2027-01-04. Based on EN 16931:2017 and UN/CEFACT
CII D25A-1. Source: FNFE-MPE French release archive
`Factur-X-1.10-Zugferd-2.6-2026-12-08-FINAL-FR.zip`,
<https://fnfe-mpe.org/factur-x/>. Licence: Apache 2.0 (specification PDF
page 4).

| File / Directory | Contents |
|---|---|
| `facturx/Factur-X_1.10.0_FR.pdf` | Factur-X 1.10 specification (French) |
| `facturx/<PROFILE>/` | XSD (4 files), Schematron (.sch), codedb.xml, XSLT/ |

The field mapping workbook, technical appendices, examples and full CII D25A-1
XSD set of the release are not copied here.

The XSLT and codedb files are also shipped in the wheel, under
`src/mcp_facture_electronique_fr/resources/facturx/<PROFILE>/`.

**Per-profile files** (`validate_facturx` runs the XSLT only, with no XSD check):

| Profile | Entry XSD | Schematron |
|---|---|---|
| MINIMUM | `facturx/MINIMUM/Factur-X_1.10.0_MINIMUM.xsd` | `FACTUR-X_MINIMUM.sch` |
| BASIC WL | `facturx/BASICWL/Factur-X_1.10.0_BASICWL.xsd` | `FACTUR-X_BASIC-WL.sch` |
| BASIC | `facturx/BASIC/Factur-X_1.10.0_BASIC.xsd` | `FACTUR-X_BASIC.sch` |
| EN 16931 | `facturx/EN16931/Factur-X_1.10.0_EN16931.xsd` | `FACTUR-X_EN16931.sch` |
| EXTENDED | `facturx/EXTENDED/Factur-X_1.10.0_EXTENDED.xsd` | `FACTUR-X_EXTENDED.sch` |

Retrieved: 2027-01-01

> The June 2026 AFNOR XP Z12-012 and XP Z12-013 texts cite UN/CEFACT CII D22B.
> Factur-X 1.10 is based on D25A-1 and states that D25A-1 stays compatible with
> D22B. Tool descriptions that refer to the XP Z12-013 flow syntax keep "D22B".

---

## DGFiP Spécifications Externes v3.2 — E-reporting Flux 10 (`dgfip/`)

Official DGFiP specification bundle for the French electronic invoicing reform.
Version 3.2, published 30/04/2026. Source: impots.gouv.fr (B2B e-invoicing page).
No AFNOR copyright restriction on DGFiP material.

**E-reporting covers:**
- Flux 10.1 — `IndividualCustomerTransactionReport`: individual B2C / international B2B transactions
- Flux 10.2 — `UnitaryCustomerPaymentReport`: individual payment data for B2C / intl B2B invoices
- Flux 10.3 — `AggregatedCustomerTransactionReport`: aggregated B2C transactions
- Flux 10.4 — `AggregatedCustomerPaymentReport`: aggregated B2C payment data

### XSD schemas (`dgfip/xsd/`)

These schemas are loaded at runtime by `validate_ereporting_xml` and used by the XML builders
in `tools/ereporting_tools.py`.

| File | Contents | Namespace |
|---|---|---|
| `ereporting.xsd` | Root schema — `<Report>` root element | (none) |
| `report.xsd` | `ReportDocumentType` — transmission header (TT-1 to TT-16) | `report` |
| `transaction.xsd` | `TransactionsReportType` — Flux 10.1/10.3 invoice data (TT-17 to TT-88+) | `transaction` |
| `payment.xsd` | `PaymentsReportType` — Flux 10.2/10.4 payment data (TT-89 to TT-99) | `payment` |
| `parametre.xsd` | Simple type definitions (string ID types) | `parametre` |
| `Changelog_XSD.md` | XSD change log (v3.0 to v3.2 delta) | — |

Retrieved: 2026-05-18

### Annexes (`dgfip/annexes/`)

| File | Contents |
|---|---|
| `20260430_Annexe 6 - Format sémantique FE e-reporting - V1.10.xlsx` | Data dictionary for all Flux 10 fields (TT-* codes, xpath mapping, cardinality, code lists) |
| `20260430_Annexe 7 - Règles de gestion - V1.9.xlsx` | Business rules and validation logic (conditional field rules, error codes REJ_SEMAN, REJ_COH, etc.) |

### Documentation (`dgfip/docs/`)

| File | Contents |
|---|---|
| `0- Dossier de specifications externes FE - Dossier général_v3.2.pdf` | Master technical specification — transmission periodicity, Flux 10 packaging (tar.gz/USTAR), API overview |
| `1- Dossier de spécifications externes FE - Chorus Pro_v1.1.pdf` | Chorus Pro (DFH / public-sector invoicing) integration specification |

### PPF Annuaire Swagger (`dgfip/swagger/`)

| File | Contents |
|---|---|
| `ppf-openapi-annuaire-api-public-1.11.0-openapi.json` | PPF Annuaire (directory) REST API — endpoints for SIREN/SIRET lookup and directory-line management via the PPF portal |

---

## Still missing

| Asset | Standard | Notes |
|---|---|---|
| DGFiP e-invoicing XSDs (F1_BASE / F1_FULL) | DGFiP Spécifications Externes v3.2 | CII D22B and UBL 2.1 schemas restricted to French BASE and FULL profiles. Available in the DGFiP v3.2 ZIP; not copied here (these XSDs are for invoice validation, not e-reporting). |
| XP Z12-013 June 2026 swagger | XP Z12-013 | Not in AFNOR delivery of 2026-07-03 — only the narrative PDF (FA301171) was resupplied. Server continues to implement the v1.2.0 wire contract until AFNOR publishes an updated swagger. |

---

## Update process

When AFNOR or DGFiP publishes a new version of any spec file:
1. Download the new file from the official source.
2. Add it here and update the Version and Retrieved columns in the relevant table.
3. Move the superseded file to the "Version history" section (or delete once the server
   has been updated to the new version).
4. Update any version constants in `clients/flow_client.py` or `clients/directory_client.py`.
5. Run the test suite to verify no regressions.
