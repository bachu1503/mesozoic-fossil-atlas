#!/usr/bin/env python3
"""
Mesozoic Tetrapods DES — Repeatable Quarterly PBDB Diff Pipeline
Queries the Paleobiology Database (PBDB v1.2) API for all 5 Mesozoic tetrapod clades
(Dinosauria, Pterosauria, Plesiosauria, Ichthyosauria, Mosasauria), compares live
valid genera and taxonomic statuses against mesozoic_tetrapods_des.sqlite, and
produces a dated Markdown + CSV diff report for curator review.

Usage:
    python3 pbdb_quarterly_diff.py --db mesozoic_tetrapods_des.sqlite --out-dir ./pbdb_diffs
    python3 pbdb_quarterly_diff.py --db mesozoic_tetrapods_des.sqlite --clades Mosasauria --dry-run
"""

import argparse
import csv
import datetime
import json
import sqlite3
import urllib.parse
import urllib.request
from pathlib import Path

PBDB_API_BASE = "https://paleobiodb.org/data1.2/taxa/list.json"
USER_AGENT = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"

DEFAULT_CLADES = {
    "Dinosauria": {"base_name": "Dinosauria", "exclude_aves": True},
    "Pterosauria": {"base_name": "Pterosauria", "exclude_aves": False},
    "Plesiosauria": {"base_name": "Plesiosauria", "exclude_aves": False},
    "Ichthyosauria": {"base_name": "Ichthyosauria", "exclude_aves": False},
    "Mosasauria": {"base_name": "Mosasauridae", "exclude_aves": False},
}


def fetch_pbdb_genera(base_name: str, timeout: int = 45) -> list[dict]:
    params = urllib.parse.urlencode({
        "base_name": base_name,
        "rank": "genus",
        "show": "attr,app,class,ref",
        "vocab": "pbdb",
    })
    url = f"{PBDB_API_BASE}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    return payload.get("records", [])


def load_local_taxa(conn: sqlite3.Connection, clade_group: str) -> dict[str, dict]:
    cur = conn.cursor()
    rows = cur.execute(
        """
        SELECT genus, pbdb_taxon_no, is_valid, taxonomic_status, accepted_name, family, naming_year
        FROM taxa
        WHERE rank = 'genus' AND clade_group = ? AND genus IS NOT NULL
        """,
        (clade_group,),
    ).fetchall()
    result = {}
    for g, tno, is_val, status, acc, fam, yr in rows:
        result[g] = {
            "pbdb_taxon_no": tno,
            "is_valid": bool(is_val),
            "taxonomic_status": status or "",
            "accepted_name": acc or g,
            "family": fam or "",
            "naming_year": yr,
        }
    return result


def diff_clade(conn: sqlite3.Connection, clade_name: str, cfg: dict) -> dict:
    local = load_local_taxa(conn, clade_name)
    records = fetch_pbdb_genera(cfg["base_name"])

    new_valid = []
    newly_synonymized = []
    status_changed = []
    live_valid_count = 0

    for rec in records:
        genus = (rec.get("taxon_name") or "").strip()
        if not genus or " " in genus:
            continue
        # Exclude crown/stem Aves when scanning Dinosauria
        if cfg.get("exclude_aves") and (rec.get("class") == "Aves" or rec.get("order") == "Aves"):
            continue
        # Skip ichnotaxa / ootaxa via PBDB flags field
        flags = (rec.get("flags") or "").upper()
        if "I" in flags or "O" in flags:
            continue

        acc_name = (rec.get("accepted_name") or genus).strip()
        diff_flag = (rec.get("difference") or "").strip()
        is_live_valid = (diff_flag == "") and (acc_name == genus)

        if is_live_valid:
            live_valid_count += 1

        if genus not in local:
            if is_live_valid:
                new_valid.append({
                    "clade": clade_name,
                    "change_type": "NEW_VALID_GENUS",
                    "genus": genus,
                    "pbdb_taxon_no": rec.get("taxon_no"),
                    "family": rec.get("family") or "",
                    "author": rec.get("taxon_attr") or "",
                    "accepted_name": acc_name,
                    "pbdb_difference": diff_flag,
                })
        else:
            loc = local[genus]
            if loc["is_valid"] and not is_live_valid:
                newly_synonymized.append({
                    "clade": clade_name,
                    "change_type": "NEWLY_INVALIDATED_OR_SYNONYMIZED",
                    "genus": genus,
                    "pbdb_taxon_no": rec.get("taxon_no"),
                    "family": rec.get("family") or loc["family"],
                    "author": rec.get("taxon_attr") or "",
                    "accepted_name": acc_name,
                    "pbdb_difference": diff_flag or "reassigned",
                })
            elif (not loc["is_valid"]) and is_live_valid:
                status_changed.append({
                    "clade": clade_name,
                    "change_type": "REVALIDATED_IN_PBDB",
                    "genus": genus,
                    "pbdb_taxon_no": rec.get("taxon_no"),
                    "family": rec.get("family") or loc["family"],
                    "author": rec.get("taxon_attr") or "",
                    "accepted_name": acc_name,
                    "pbdb_difference": "now valid",
                })

    return {
        "clade": clade_name,
        "local_valid_count": sum(1 for v in local.values() if v["is_valid"]),
        "live_valid_count": live_valid_count,
        "new_valid": new_valid,
        "newly_synonymized": newly_synonymized,
        "revalidated": status_changed,
    }


def main():
    parser = argparse.ArgumentParser(description="Quarterly PBDB taxonomic diff against mesozoic_tetrapods_des.sqlite")
    parser.add_argument("--db", default="mesozoic_tetrapods_des.sqlite", help="Path to local DES SQLite DB")
    parser.add_argument("--clades", nargs="+", default=list(DEFAULT_CLADES.keys()), choices=list(DEFAULT_CLADES.keys()))
    parser.add_argument("--out-dir", default=".", help="Output directory for diff CSV and Markdown summary")
    parser.add_argument("--dry-run", action="store_true", help="Print summary to stdout without writing files")
    args = parser.parse_args()

    conn = sqlite3.connect(args.db)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    all_changes = []
    summaries = []

    for c in args.clades:
        print(f"[PBDB Diff] Querying PBDB v1.2 for {c}...")
        res = diff_clade(conn, c, DEFAULT_CLADES[c])
        summaries.append(res)
        all_changes.extend(res["new_valid"])
        all_changes.extend(res["newly_synonymized"])
        all_changes.extend(res["revalidated"])
        print(
            f"  {c}: local_valid={res['local_valid_count']}, live_pbdb_valid={res['live_valid_count']}, "
            f"+{len(res['new_valid'])} new, -{len(res['newly_synonymized'])} synonymized, ~{len(res['revalidated'])} revalidated"
        )

    conn.close()

    if args.dry_run:
        print(f"[PBDB Diff] Dry run complete. Total candidate changes: {len(all_changes)}")
        return

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / f"pbdb_diff_{stamp}.csv"
    md_path = out_dir / f"pbdb_diff_{stamp}.md"

    fieldnames = ["clade", "change_type", "genus", "pbdb_taxon_no", "family", "author", "accepted_name", "pbdb_difference"]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(all_changes)

    md_lines = [
        f"# PBDB Quarterly Taxonomic Diff Report ({stamp})",
        "",
        "| Clade | Local Valid | Live PBDB Valid | New Valid | Newly Invalidated | Revalidated |",
        "| :--- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for s in summaries:
        md_lines.append(
            f"| {s['clade']} | {s['local_valid_count']} | {s['live_valid_count']} | "
            f"{len(s['new_valid'])} | {len(s['newly_synonymized'])} | {len(s['revalidated'])} |"
        )
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"[PBDB Diff] Wrote {csv_path} and {md_path}")


if __name__ == "__main__":
    main()
