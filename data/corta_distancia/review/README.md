# Corta Distancia raster review — 2026-12-13

All 16 source maps have been digitized, compared with the organization’s private Overpass and GraphHopper bus profile, and tested as 30 directed path hypotheses. The selected full router paths and original published service metadata are now preserved here independently of Action artifact expiry. These files are a review archive, **not an approved GTFS input**.

Final run: https://github.com/ColombiaTransit/gtfs-cucuta/actions/runs/49164965220. Packaging: https://github.com/ColombiaTransit/gtfs-cucuta/actions/runs/49165461769.

## Classification

- 3 strict geometry candidates: CD-WEB-04 B (Cenabastos), CD-WEB-11 A (Directo Cúcuta), CD-WEB-12 A (Campo Verde). Geometry checks passed; operational order/direction and boarding permissions still require evidence.
- 22 full router paths requiring editor review. Review candidates are not promoted to approved shapes. Raster branches and alternative streets can differ from the ordered hypothesis.
- 5 rejected paths: CD-WEB-12 B, CD-WEB-14 A, CD-WEB-15 A, CD-WEB-16 A/B. Rejected paths are retained solely for diagnostics.
- The second direction of CD-WEB-16 is an exploratory hypothesis, not a second published service. The source lists Boconó–San Antonio as a stated direction.
- No OSM-only border candidate passed the topology/path constraints. Do not fill missing connections with straight lines.

The exact topology run verified all 9,616 selected OSM ways against their pinned geometry, recovering original node IDs. This improved 21 path candidates. GraphHopper snaps San Antonio endpoints back to the border (approximately 830–930 m); the present router cannot support these cross-border hypotheses. The rural Acacios calibration was separately refined. An earlier continuous Boconó A detour (20.53 km, maximum raster deviation 153.3 m) is retained in run 49162700936; the current archive selects a different review candidate by the stated ranking, not confirmed operator service.

The original raster screenshots do not unambiguously identify branch traversal or the direction of every street. Source service windows/headways are preserved in each GeoJSON. Days of operation, direction assignments for the first 13 entries and actual stops are not established. Do not generate schedules for exploratory directions or infer boarding from proximity.

## Files

Each CD-WEB-*.geojson contains selected full path hypotheses, original map URL and SHA-256, source service information, and classification. inventory.csv and inventory.json summarize the classifications. exact-topology-report.json and border-router-probes.json preserve the technical evidence. topology-final-inventory.json contains detailed QA metrics. Full raster traces and prior alternatives are retained in the research Actions.

Attribution: source maps Corta Distancia; road data © OpenStreetMap contributors (https://www.openstreetmap.org/copyright). GraphHopper calculations use the organization's bus profile. No definitive Corta Distancia GTFS shapes have been published.
