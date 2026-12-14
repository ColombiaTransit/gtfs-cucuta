# OSM bus relation reconstruction — 2026-12-14

Source: pinned private Overpass relation snapshot from run 49164965220. Reconstruction run: https://github.com/ColombiaTransit/gtfs-cucuta/actions/runs/49223084465.

All 435 distinct local member ways recovered with original OSM nodes and exact geometry comparison (332 reused, 103 newly fetched). Of 148 unique connected source chains >=100 m, 134 passed the private GraphHopper bus profile in at least one direction. Multiple relations can share the same chains; these are not 134 bus routes. The archive retains all 42 multi-member local relations' reconstruction results. A direction hypothesis is not evidence of scheduled service.

Six ordered relation candidates:
- 5641469 Tonchala TC-M8: 8.388 km, 770.6 m inferred connector; not necessarily the complete operator route.
- 5642633 Coomicro CM-U1V2: 3.287 km, 295.1 m inferred connector; partial corridor.
- 4170877 shared corridor: 2.952 km, no inserted gap.
- 5641478 unknown: 1.860 km, no inserted gap.
- 5641897 unknown: 6.028 km, no inserted gap.
- 5642426 unnamed nested corridor of Trasan TS-M1 (relation 5642427): 5.330 km, no inserted gap. The parent relation itself did not pass the ordered reconstruction; do not promote the child to a complete route.

29 other relations were too fragmented/short, four lacked a viable direction/access plan, and three failed source-run verification. Long gaps and disordered road members require additional route evidence. No confirmed new trips or stops. See historical_code_crosswalk.csv for old catalogue identities; the 2022 code crosswalk remains unresolved.

Files: bus-verified-corridors.geojson, ordered-relation-candidates.geojson, relation-reconstruction.csv/json, topology.json. Road data © OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright.
