# Mesozoic Tetrapods DES — Automated Database QA Report

- **Generated:** 2026-12-10 21:43 UTC
- **Database:** `mesozoic_tetrapods_des.sqlite`
- **Overall Audit Status:** **PASS** (9 checks: 8 PASS, 0 WARN, 0 FAIL)

## 1. QA Scorecard

| Check | Status | Audit Finding |
| :--- | :---: | :--- |
| Referential Integrity: specimens.repository_id -> repositories | **PASS** | 0 orphan repository foreign keys |
| Referential Integrity: custody.specimen_id -> specimens | **PASS** | 0 orphan custody specimen foreign keys |
| Referential Integrity: custody repository FKs -> repositories | **PASS** | 0 orphan custody repository foreign keys |
| Repository Geocoding Completeness | **PASS** | 539/539 (100.0%) geocoded; 0 out-of-range coordinates |
| Repository ISO2 Country Normalization | **PASS** | 0 repositories with non-ISO2 country codes |
| Custody Verification (Zero Unverified) | **PASS** | 0 unverified records; 140 confirmed on_display; 3 structured cross-museum loans |
| Literature Repository Coverage | **PASS** | 4,408 papers across 1,797 genera (2,663 with DOI, 1,538 with OA PDF/link) |
| Visual & 3D Media Coverage | **PASS** | 4,965 fossil photos across 1,501 genera; 75 verified 3D scans |
| Catalog Number Uniqueness Advisory | **INFO** | 416 (repository_id, catalog_number) pairs shared by >1 specimen row (multi-element or multi-source records) |

## 2. Five-Clade Coverage Breakdown

| Clade | Valid Genera | Museum-Resolved | Specimens | Papers / Photo Genera |
| :--- | ---: | ---: | ---: | ---: |
| Dinosauria | 1,281 | 1,273 (99.4%) | 11,363 | 3,192 / 1,092 |
| Pterosauria | 223 | 178 (79.8%) | 940 | 501 / 162 |
| Plesiosauria | 151 | 117 (77.5%) | 1,138 | 313 / 115 |
| Ichthyosauria | 83 | 65 (78.3%) | 1,151 | 229 / 54 |
| Mosasauria | 59 | 42 (71.2%) | 3,290 | 173 / 41 |
| **Total (5 Clades)** | **1,797** | **1,675 (93.2%)** | **17,882** | **4,408 / 1,464** |

## 3. Schema Inventory

| Table | Row Count |
| :--- | ---: |
| `bib_references` | 4,208 |
| `genus_papers` | 4,408 |
| `localities` | 7,923 |
| `occurrences_link` | 12,429 |
| `repositories` | 539 |
| `specimen_3d_media` | 75 |
| `specimen_custody_history` | 19,893 |
| `specimen_media` | 4,965 |
| `specimens` | 23,976 |
| `taxa` | 4,453 |

## 4. Top 10 Global Repositories (All 5 Clades)

| Code | Institution | Country | Genera | Specimens |
| :--- | :--- | :---: | ---: | ---: |
| `NHMUK` | Natural History Museum, London | GB | 195 | 1,979 |
| `YPM` | Yale Peabody Museum | US | 154 | 2,800 |
| `ROM` | Royal Ontario Museum | CA | 149 | 1,622 |
| `USNM` | Smithsonian Institution, National Museum of Natural History | US | 124 | 997 |
| `IVPP` | Institute of Vertebrate Paleontology and Paleoanthropology, Chinese Academy of Sciences | CN | 118 | 295 |
| `CMN` | Canadian Museum of Nature | CA | 110 | 1,449 |
| `UCMP` | University of California Museum of Paleontology | US | 97 | 1,587 |
| `CM` | Carnegie Museum of Natural History | US | 74 | 416 |
| `AMNH` | American Museum of Natural History | US | 61 | 257 |
| `CMC` | Cincinnati Museum Center | US | 58 | 1,555 |
