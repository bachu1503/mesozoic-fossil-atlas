#!/usr/bin/env python3
"""
Mesozoic Tetrapods Digital Extended Specimen (DES) — Automated Database QA Suite
Audits referential integrity, taxonomic & repository resolution, geocoding,
custody verification, literature coverage, and media coverage across all 5 clades.

Usage:
    python3 mesozoic_des_qa.py --db mesozoic_tetrapods_des.sqlite --out mesozoic_des_qa_report.md
"""

import argparse
import datetime
import sqlite3
import sys
from pathlib import Path


def run_qa(db_path: str, out_path: str) -> int:
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    now_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    checks = []  # (name, status, detail)

    # 1. Table inventory
    tables = [
        r[0]
        for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
    ]
    table_counts = {}
    for t in tables:
        table_counts[t] = cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]

    # 2. Five-clade taxonomic & museum resolution summary
    clades = ["Dinosauria", "Pterosauria", "Plesiosauria", "Ichthyosauria", "Mosasauria"]
    clade_stats = []
    tot_valid = 0
    tot_resolved = 0
    tot_specs = 0
    tot_papers = 0
    tot_photos = 0

    for c in clades:
        n_valid = cur.execute(
            "SELECT COUNT(DISTINCT genus) FROM taxa WHERE is_valid = 1 AND rank = 'genus' AND clade_group = ?",
            (c,),
        ).fetchone()[0]
        n_resolved = cur.execute(
            """
            SELECT COUNT(DISTINCT t.genus)
            FROM taxa t
            JOIN specimens s ON s.genus = t.genus
            WHERE t.is_valid = 1 AND t.rank = 'genus' AND t.clade_group = ?
              AND s.repository_id IS NOT NULL
            """,
            (c,),
        ).fetchone()[0]
        n_spec = cur.execute(
            """
            SELECT COUNT(DISTINCT s.specimen_id)
            FROM specimens s
            JOIN taxa t ON t.genus = s.genus AND t.is_valid = 1 AND t.rank = 'genus'
            WHERE t.clade_group = ?
            """,
            (c,),
        ).fetchone()[0]
        n_pap = cur.execute(
            """
            SELECT COUNT(DISTINCT p.paper_id)
            FROM genus_papers p
            JOIN taxa t ON t.genus = p.genus AND t.is_valid = 1 AND t.rank = 'genus'
            WHERE t.clade_group = ?
            """,
            (c,),
        ).fetchone()[0]
        n_pho = cur.execute(
            """
            SELECT COUNT(DISTINCT m.genus)
            FROM specimen_media m
            JOIN taxa t ON t.genus = m.genus AND t.is_valid = 1 AND t.rank = 'genus'
            WHERE t.clade_group = ?
            """,
            (c,),
        ).fetchone()[0]
        pct = (100.0 * n_resolved / n_valid) if n_valid else 0.0
        clade_stats.append((c, n_valid, n_resolved, pct, n_spec, n_pap, n_pho))
        tot_valid += n_valid
        tot_resolved += n_resolved
        tot_specs += n_spec
        tot_papers += n_pap
        tot_photos += n_pho

    # 3. Referential integrity checks
    orphan_spec_repo = cur.execute(
        """
        SELECT COUNT(*) FROM specimens s
        LEFT JOIN repositories r ON r.repository_id = s.repository_id
        WHERE s.repository_id IS NOT NULL AND r.repository_id IS NULL
        """
    ).fetchone()[0]
    checks.append((
        "Referential Integrity: specimens.repository_id -> repositories",
        "PASS" if orphan_spec_repo == 0 else "FAIL",
        f"{orphan_spec_repo} orphan repository foreign keys",
    ))

    orphan_cust_spec = cur.execute(
        """
        SELECT COUNT(*) FROM specimen_custody_history c
        LEFT JOIN specimens s ON s.specimen_id = c.specimen_id
        WHERE s.specimen_id IS NULL
        """
    ).fetchone()[0]
    checks.append((
        "Referential Integrity: custody.specimen_id -> specimens",
        "PASS" if orphan_cust_spec == 0 else "FAIL",
        f"{orphan_cust_spec} orphan custody specimen foreign keys",
    ))

    orphan_cust_repo = cur.execute(
        """
        SELECT COUNT(*) FROM specimen_custody_history c
        LEFT JOIN repositories r1 ON r1.repository_id = c.owner_repository_id
        LEFT JOIN repositories r2 ON r2.repository_id = c.current_repository_id
        WHERE (c.owner_repository_id IS NOT NULL AND r1.repository_id IS NULL)
           OR (c.current_repository_id IS NOT NULL AND r2.repository_id IS NULL)
        """
    ).fetchone()[0]
    checks.append((
        "Referential Integrity: custody repository FKs -> repositories",
        "PASS" if orphan_cust_repo == 0 else "FAIL",
        f"{orphan_cust_repo} orphan custody repository foreign keys",
    ))

    # 4. Repository geocoding & coordinate validity
    total_repos = table_counts.get("repositories", 0)
    ungeocoded_repos = cur.execute(
        "SELECT COUNT(*) FROM repositories WHERE latitude IS NULL OR longitude IS NULL"
    ).fetchone()[0]
    invalid_coords = cur.execute(
        "SELECT COUNT(*) FROM repositories WHERE latitude < -90 OR latitude > 90 OR longitude < -180 OR longitude > 180"
    ).fetchone()[0]
    checks.append((
        "Repository Geocoding Completeness",
        "PASS" if ungeocoded_repos == 0 else "WARN",
        f"{total_repos - ungeocoded_repos}/{total_repos} ({100.0*(total_repos-ungeocoded_repos)/max(total_repos,1):.1f}%) geocoded; {invalid_coords} out-of-range coordinates",
    ))

    # 5. ISO2 country code hygiene
    bad_iso2 = cur.execute(
        "SELECT COUNT(*) FROM repositories WHERE country IS NOT NULL AND country != '' AND LENGTH(country) != 2"
    ).fetchone()[0]
    checks.append((
        "Repository ISO2 Country Normalization",
        "PASS" if bad_iso2 == 0 else "WARN",
        f"{bad_iso2} repositories with non-ISO2 country codes",
    ))

    # 6. Custody verification & active cross-museum loans
    unverified_custody = cur.execute(
        "SELECT COUNT(*) FROM specimen_custody_history WHERE LOWER(COALESCE(location_status,'')) = 'unverified'"
    ).fetchone()[0]
    on_display_count = cur.execute(
        "SELECT COUNT(*) FROM specimen_custody_history WHERE LOWER(COALESCE(location_status,'')) = 'on_display' AND is_current = 1"
    ).fetchone()[0]
    active_loans = cur.execute(
        """
        SELECT COUNT(*) FROM specimen_custody_history
        WHERE owner_repository_id IS NOT NULL
          AND current_repository_id IS NOT NULL
          AND owner_repository_id != current_repository_id
          AND is_current = 1
        """
    ).fetchone()[0]
    checks.append((
        "Custody Verification (Zero Unverified)",
        "PASS" if unverified_custody == 0 else "WARN",
        f"{unverified_custody} unverified records; {on_display_count} confirmed on_display; {active_loans} structured cross-museum loans",
    ))

    # 7. Literature DOI & Open Access coverage
    total_papers = table_counts.get("genus_papers", 0)
    doi_papers = cur.execute(
        "SELECT COUNT(*) FROM genus_papers WHERE doi IS NOT NULL AND doi != ''"
    ).fetchone()[0]
    oa_papers = cur.execute(
        "SELECT COUNT(*) FROM genus_papers WHERE open_access_url IS NOT NULL AND open_access_url != ''"
    ).fetchone()[0]
    genera_with_papers = cur.execute("SELECT COUNT(DISTINCT genus) FROM genus_papers").fetchone()[0]
    checks.append((
        "Literature Repository Coverage",
        "PASS" if total_papers > 0 else "FAIL",
        f"{total_papers:,} papers across {genera_with_papers:,} genera ({doi_papers:,} with DOI, {oa_papers:,} with OA PDF/link)",
    ))

    # 8. Photo & 3D Scan media coverage
    total_photos = table_counts.get("specimen_media", 0)
    genera_with_photos = cur.execute("SELECT COUNT(DISTINCT genus) FROM specimen_media").fetchone()[0]
    total_3d = table_counts.get("specimen_3d_media", 0)
    checks.append((
        "Visual & 3D Media Coverage",
        "PASS" if total_photos > 0 and total_3d > 0 else "WARN",
        f"{total_photos:,} fossil photos across {genera_with_photos:,} genera; {total_3d} verified 3D scans",
    ))

    # 9. Duplicate catalog number check within same repository
    dup_cats = cur.execute(
        """
        SELECT COUNT(*) FROM (
            SELECT repository_id, catalog_number, COUNT(*) as c
            FROM specimens
            WHERE repository_id IS NOT NULL AND catalog_number IS NOT NULL AND catalog_number != ''
            GROUP BY repository_id, catalog_number
            HAVING c > 1
        )
        """
    ).fetchone()[0]
    checks.append((
        "Catalog Number Uniqueness Advisory",
        "PASS" if dup_cats == 0 else "INFO",
        f"{dup_cats} (repository_id, catalog_number) pairs shared by >1 specimen row (multi-element or multi-source records)",
    ))

    # Build Markdown QA Report
    n_fail = sum(1 for _, st, _ in checks if st == "FAIL")
    n_warn = sum(1 for _, st, _ in checks if st == "WARN")
    overall = "PASS" if n_fail == 0 else "FAIL"

    lines = [
        "# Mesozoic Tetrapods DES — Automated Database QA Report",
        "",
        f"- **Generated:** {now_str}",
        f"- **Database:** `{Path(db_path).name}`",
        f"- **Overall Audit Status:** **{overall}** ({len(checks)} checks: {sum(1 for _,s,_ in checks if s=='PASS')} PASS, {n_warn} WARN, {n_fail} FAIL)",
        "",
        "## 1. QA Scorecard",
        "",
        "| Check | Status | Audit Finding |",
        "| :--- | :---: | :--- |",
    ]
    for name, st, detail in checks:
        lines.append(f"| {name} | **{st}** | {detail} |")

    lines += [
        "",
        "## 2. Five-Clade Coverage Breakdown",
        "",
        "| Clade | Valid Genera | Museum-Resolved | Specimens | Papers / Photo Genera |",
        "| :--- | ---: | ---: | ---: | ---: |",
    ]
    for c, nv, nr, pct, ns, npap, npho in clade_stats:
        lines.append(f"| {c} | {nv:,} | {nr:,} ({pct:.1f}%) | {ns:,} | {npap:,} / {npho:,} |")
    tot_pct = (100.0 * tot_resolved / tot_valid) if tot_valid else 0.0
    lines.append(
        f"| **Total (5 Clades)** | **{tot_valid:,}** | **{tot_resolved:,} ({tot_pct:.1f}%)** | **{tot_specs:,}** | **{tot_papers:,} / {tot_photos:,}** |"
    )

    lines += [
        "",
        "## 3. Schema Inventory",
        "",
        "| Table | Row Count |",
        "| :--- | ---: |",
    ]
    for t, cnt in table_counts.items():
        lines.append(f"| `{t}` | {cnt:,} |")

    # Top 10 repositories across all 5 clades
    top_repos = cur.execute(
        """
        SELECT r.institution_code, r.institution_name, r.country,
               COUNT(DISTINCT s.genus) as n_gen, COUNT(DISTINCT s.specimen_id) as n_spec
        FROM repositories r
        JOIN specimens s ON s.repository_id = r.repository_id
        GROUP BY r.repository_id
        ORDER BY n_gen DESC, n_spec DESC
        LIMIT 10
        """
    ).fetchall()
    lines += [
        "",
        "## 4. Top 10 Global Repositories (All 5 Clades)",
        "",
        "| Code | Institution | Country | Genera | Specimens |",
        "| :--- | :--- | :---: | ---: | ---: |",
    ]
    for code, name, country, ng, ns in top_repos:
        lines.append(f"| `{code or '—'}` | {name} | {country or '—'} | {ng:,} | {ns:,} |")

    Path(out_path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    conn.close()
    print(f"[QA] Report written to {out_path} — Overall: {overall} (FAIL={n_fail}, WARN={n_warn})")
    return 1 if n_fail > 0 else 0


def main():
    parser = argparse.ArgumentParser(description="Run automated QA checks on mesozoic_tetrapods_des.sqlite")
    parser.add_argument("--db", default="mesozoic_tetrapods_des.sqlite", help="Path to SQLite database")
    parser.add_argument("--out", default="mesozoic_des_qa_report.md", help="Path to Markdown QA report output")
    args = parser.parse_args()
    sys.exit(run_qa(args.db, args.out))


if __name__ == "__main__":
    main()
