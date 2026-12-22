# Ontiveros historical Redoma Aeropuerto correction

Source: AMC Resolution 128, 22 June 2006, article 2 (https://es.scribd.com/document/414498856/ontiveros). Historical infrastructure evidence: https://laopinion.co/cucuta/desarrollo-urbanistico-de-cucuta-despues-de-los-anos-80, section describing the 2007 bridge at Avenida 7 / Avenida Libertadores. The 2006 construction tender is separately indexed at https://colombialicita.com/licitacion/122861. These support identifying the historical Redoma Aeropuerto with the present El Salado interchange, rather than the roundabout near the passenger airport.

The four Cenabastos entries (1, 3, 5, 8) retain the historical street sequence but use modern directed ramps at that interchange instead of the approximately 4 km roundtrip excursion toward the airport. OSM ways 69314544, 69314545 and 1045113785 are independently checked for proximity and forward progress. The San Rafael bridge and other anchors also pass their earlier checks. The four Terminal entries are unchanged. The previous archive at data/ontiveros/review is preserved for provenance; use this new archive for the corrected historical candidates.

| Route | Reported km | Previous km | Corrected km |
|---|---:|---:|---:|
| 1 | 35 | 38.752 | 34.719 |
| 3 | 27 | 35.367 | 31.334 |
| 5 | 31 | 37.626 | 33.594 |
| 8 | 29 | 36.563 | 32.531 |

All 8 roundtrip candidates are now within the provisional 20% historical distance tolerance. This is a geometric screening result, not an operating permit, complete street-by-street verification, or proof of the current service. Exact neighbourhood terminals, market boarding access, calendar, and the 2022 PMSS code mapping remain unresolved. Do not automatically export as active GTFS.

Run: https://github.com/ColombiaTransit/gtfs-cucuta/actions/runs/49229786242. Files are pinned by SHA256SUMS. Source: historical resolution, road data © OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright.
