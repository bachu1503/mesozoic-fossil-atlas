# Mesozoic Fossil Atlas

An interactive world map and open SQLite database for dinosaur and prehistoric reptile enthusiasts who want to see **what actual fossil specimens look like**, **which museums hold them**, and **what the reference fossil (holotype) is** for each genus.

> **Hobby Project Disclaimer:** This is an amateur, enthusiast-built project made for fun and exploration—not an official academic or museum registry. Museum exhibits rotate, specimens go off display or out on loan, and taxonomy changes over time. Always verify specimen details with the holding museum or primary scientific literature before using this data for research or planning a museum trip.

## Try the Interactive Map

**[Open the live map → bachu1503.github.io/mesozoic-fossil-atlas](https://bachu1503.github.io/mesozoic-fossil-atlas/)**

_Not seeing the latest changes? Close the tab and reopen the link (on iPhone Safari: tap the aA button, then Reload). GitHub Pages can take a few minutes to update after a change._

It runs directly in any desktop or mobile browser with zero backend required. Share a specific fossil or museum with a deep link, e.g. `?genus=Tyrannosaurus` or `?museum=NHMUK`.

### What You Can Explore
- **5 Mesozoic Groups:** Non-avian dinosaurs (*Dinosauria*), flying reptiles (*Pterosauria*), and marine reptiles (*Plesiosauria*, *Ichthyosauria*, and *Mosasauria*).
- **527 Museums in 64 Countries:** Click any museum pin to see its collection, filter by **Has Specimen Photos** or **3D Scans**, or hit **Surprise Me** to jump to a random fossil.
- **Reference Fossils (Holotypes):** See the catalog number and holding museum of the original specimen used to name each genus.
- **Real Fossil Photos & 3D Scans:** Browse 4,759 fossil photos (Wikimedia Commons & GBIF) and links to 75 open 3D scans, plus 4,408 linked research papers.

## Play with the Relational Database (`mesozoic_tetrapods_des.sqlite`)

If you like poking around in data, the full SQLite database (`mesozoic_tetrapods_des.sqlite`, ~21 MB) is included right in this repo. You can open it with [DB Browser for SQLite](https://sqlitebrowser.org/), Datasette, or Python's built-in `sqlite3` module.

### Core Tables
| Table | Rows | What It Stores |
| :--- | ---: | :--- |
| `taxa` | 4,453 | Taxonomic hierarchy (clade, order, family, genus) and validity flags |
| `specimens` | 23,976 | Individual fossil records, catalog numbers, holotype flags, and anatomical elements |
| `repositories` | 539 | Geocoded museums & institutions (100% mapped with latitude/longitude) |
| `specimen_media` | 4,759 | Specimen and genus fossil photography URLs, attributions, and licenses |
| `specimen_3d_media` | 75 | Links to open 3D fossil scans (MorphoSource, Sketchfab, etc.) |
| `specimen_custody_history` | 19,893 | Display status and cross-museum loan tracking |
| `genus_papers` | 4,408 | Research papers per genus with DOIs and open-access links |
| `localities` | 7,923 | Fossil dig sites, formations, and coordinates |

### Sample SQL Queries

**Top 10 museums by cataloged specimen count:**
```sql
SELECT r.institution_code, r.institution_name, r.country, COUNT(s.specimen_id) AS specimen_count
FROM specimens s
JOIN repositories r ON s.repository_id = r.repository_id
GROUP BY r.repository_id
ORDER BY specimen_count DESC
LIMIT 10;
```

**Find *Tyrannosaurus* specimens with photos:**
```sql
SELECT s.genus, s.catalog_number, s.type_status, r.institution_name, m.image_url
FROM specimens s
JOIN repositories r ON s.repository_id = r.repository_id
JOIN specimen_media m ON s.specimen_id = m.specimen_id
WHERE s.genus = 'Tyrannosaurus'
LIMIT 10;
```

**See famous fossils currently on loan between museums:**
```sql
SELECT s.genus, s.catalog_number,
       own.institution_code AS owner_museum,
       cur.institution_code AS current_museum,
       ch.notes
FROM specimen_custody_history ch
JOIN specimens s ON ch.specimen_id = s.specimen_id
JOIN repositories own ON ch.owner_repository_id = own.repository_id
JOIN repositories cur ON ch.current_repository_id = cur.repository_id
WHERE ch.is_current = 1 AND ch.owner_repository_id != ch.current_repository_id;
```

## Repository Structure
- `index.html` — Single-file interactive web atlas (mobile & desktop friendly, no build step needed).
- `mesozoic_tetrapods_des.sqlite` — Full relational SQLite database.
- `scripts/mesozoic_des_qa.py` — Automated integrity & QA checker (`python3 scripts/mesozoic_des_qa.py`).
- `scripts/pbdb_quarterly_diff.py` — Checks the Paleobiology Database (PBDB) for newly named genera.
- `scripts/mesozoic_des_qa_report.md` — Latest QA run summary.

## Data Sources & Attribution
Compiled from open public datasets and repositories:
- [Paleobiology Database (PBDB)](https://paleobiodb.org/)
- [Global Biodiversity Information Facility (GBIF)](https://www.gbif.org/)
- [Wikimedia Commons](https://commons.wikimedia.org/) & Wikipedia
- [OpenAlex](https://openalex.org/)
- [MorphoSource](https://www.morphosource.org/) & open museum 3D portals
- [Natural Earth](https://www.naturalearthdata.com/) (world map geometry)

## License
Code (`index.html` and `scripts/`) is released under the [MIT License](LICENSE). Linked fossil photos, 3D scans, and upstream specimen records retain their respective original licenses and attributions (recorded in the database's `specimen_media` and `specimens` tables).
