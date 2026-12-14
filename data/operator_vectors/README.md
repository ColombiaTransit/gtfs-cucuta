# Coomicro and Trans Oriental — complete vector review

Original inputs: seven Coomicro KMLs in data/coomicro/kml and eight line features plus three published terminal points from Trans Oriental's public map at https://www.transoriental.com.co/assets/js/rutas-map.js (source extraction 49152222108). The 15 original coordinate arrays and the three points are independently pinned and preserved in review/source-operator-maps-*.geojson. Source provenance includes original KML coordinate hashes and the source JS hash. The archive can be read without downloading ephemeral workflow artifacts.

Three routing passes with the organization bus profile and the pinned private Overpass road snapshot:
- https://github.com/ColombiaTransit/gtfs-cucuta/actions/runs/49243228437 — initial vector QA (627 chunks across source-order and reverse tests).
- https://github.com/ColombiaTransit/gtfs-cucuta/actions/runs/49243779899 — directed road repair (82 chunks improved).
- https://github.com/ColombiaTransit/gtfs-cucuta/actions/runs/49244290486 — locked continuous seam repair (25 targeted repairs).

| Source | Source km | Final strict source % | Review source % | Full path status | Unresolved blocks | Unjoined seams |
|---|---:|---:|---:|---|---:|---:|
| CM-WEB-01 | 20.272 | 100 | 0 | strict | 0 | 0 |
| CM-WEB-02 | 34.419 | 100 | 0 | strict | 0 | 0 |
| CM-WEB-03 | 35.675 | 96 | 4 | review | 0 | 0 |
| CM-WEB-04 | 31.704 | 100 | 0 | strict | 0 | 0 |
| CM-WEB-05 | 33.9 | 95.8 | 0 | fragmented | 1 | 1 |
| CM-WEB-06 | 41.223 | 100 | 0 | strict | 0 | 0 |
| CM-WEB-07 | 48.009 | 100 | 0 | strict | 0 | 0 |
| TO-WEB-01-antonia_centro | 24.135 | 100 | 0 | fragmented | 0 | 1 |
| TO-WEB-01-antonia_americas | 24.506 | 93.6 | 0 | fragmented | 1 | 0 |
| TO-WEB-02-chaparral_centro | 40.826 | 96.1 | 0 | fragmented | 1 | 0 |
| TO-WEB-02-chaparral_guaimaral | 46.636 | 82.1 | 10.9 | fragmented | 2 | 0 |
| TO-WEB-03-acacias_ida | 31.423 | 53.4 | 15.6 | fragmented | 6 | 1 |
| TO-WEB-03-acacias_retorno | 31.941 | 56.1 | 4.6 | fragmented | 9 | 2 |
| TO-WEB-04-urena_ida | 12.506 | 59.2 | 0 | fragmented | 4 | 1 |
| TO-WEB-04-urena_retorno | 13.5 | 63.3 | 0 | fragmented | 3 | 0 |

**Outcome:** five strict full path candidates (CM-WEB-01,02,04,06,07), one full review candidate (CM-WEB-03), nine fragmented lines. Strict means per-chunk source fidelity and global p95 <=25 m, max <=75 m, source-length ratio 0.85–1.20, endpoint gap <=30 m; anchor snap <=30 m; joined seams <=1 m. Review means p95 <=60 m, max <=180 m, ratio 0.72–1.35, endpoint gap <=50 m, snap <=60 m. Coverage is length fraction of source classified strict/review, not verified present-day service or proof of stop order. Source lengths use a local metric projection. All geometry is preserved even where routing fails. The output contains no artificial route closure, reverse return manufactured from an open trace, or substantial straight-line seam bridge.

## Remaining geometry issues

- CM-WEB-05 (Pórtico): one unresolved block and residual seam; sparse KML has a ~1 km chord. CM-WEB-03 (Escobal) has a continuous but review-level road path; inspect the review segment.
- Antonia Santos Centro has individually strict blocks but an unresolved junction seam (~6.36 m). Las Américas, both Chaparral variants, and Acacías still need source-to-road corrections; see per-ID final metrics and fragments.
- Acacías original Ida and Retorno arrays both run from the Acacios area toward Camilo Daza. The preferred Retorno routing test reverses the coordinate array only as an explicit direction hypothesis; the original is unchanged. The historic 2022 named headways for five matching services are listed separately in source-pattern-inventory.csv; they are not current schedules. Ureña historical Escobal origin differs from the current source extent; no headway assigned.
- Ureña: cross-border sections have no private-router path or large endpoint snap. The operator geometry remains intact, including Venezuela; verify graph coverage and the current authorization separately. No guessed cross-border connectors.
- Three named published terminal points retained; none of the other line vertices is promoted to a stop. KML traces are not automatically loop trips; CM-WEB-01 and 02 remain open. No operating calendar, current headway, stop sequence or GTFS release has been established.

## Archive
review/final-complete-candidates.geojson: six full routed paths, strictly classified or review. review/final-fragments-*.geojson: selected router fragments, including explicitly rejected diagnostics. review/final-metrics-*.json: per-block metrics with original source offsets. review/final-summary.json: final classifications, source lengths and seam statistics. review/targeted-repair-trials.json: repair attempts. review/initial-summary.json and second-pass-summary.json plus diagnostics/ retain prior round metrics. SHA256SUMS and scripts/verify_operator_vector_archive.py validate archive integrity and original source coordinates. Manual rerouting requires the prior pinned input artifacts while available; the committed review itself does not depend on them.

Original source attribution: Coomicro and Trans Oriental public route maps. Routed geometry: © OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright. All candidates service_verified=false; no GTFS export.
