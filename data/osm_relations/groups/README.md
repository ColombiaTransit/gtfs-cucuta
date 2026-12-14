# Historical OSM route groups — 2026-12-14

Source: 85-relation pinned private Overpass snapshot; 20 historical ref groups with exact original topology. Run https://github.com/ColombiaTransit/gtfs-cucuta/actions/runs/49224341780.

Deduplicating member ways and exact node edges produces 120 disconnected components across groups. The private GraphHopper bus profile accepts 54 directed connector hypotheses (straight-line endpoint gap <=250 m, routing distance <=1.5 times gap +50 m, endpoint deviation <=5 m). The undirected component count decreases to 77 when these hypotheses are included; this is not a guarantee of through-running or direction connectivity. The directed path search then independently checks 21 ordered corridor hypotheses across 12 groups. No source endpoint is a confirmed terminal; no operational path, timetable or PMSS code is approved.

Shared source percentage measures the fraction of a group's unique source edge length carried on at least one member way also present in another historical group. Some groups are 100% shared. This does not invalidate shared roads; it prevents inferring unique route identity or full route coverage from them. Best source coverage is the portion of the deduplicated historical group corridor represented by a candidate, not full service coverage.

The best source coverage is TS-M1 (91.3%, largely its unnamed nested relation), CM-U1V2 (60.2%), and TC-M5 (51.5%). Most other hypotheses cover less than a third of their source group's road union. TS-M1 is still missing an independently confirmed terminal-to-terminal path. 296 source endpoints are recorded, not stops or terminals.

Files: group-summary.csv/json; group-candidate-links.geojson; group-ordered-corridors.geojson; group-source-endpoints.geojson. Source attribution: © OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright. See docs/osm-corridor-historical-evidence.md for new legal-source leads. No GTFS export.
