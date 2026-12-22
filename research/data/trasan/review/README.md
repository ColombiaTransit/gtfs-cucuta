# Trasan historical reconstruction (Resolution 121 of 14 June 2006)

Source: https://es.scribd.com/document/452598556/trasan-pdf, route entries following articles 2–3. Personal notification explicitly identifies Resolution 121, 14 June 2006; the first-page OCR year is inconsistent. Historical entries and timing parameters are in data/trasan_2006_routes.csv.

First batch: entries 1, 4 and 7; six directional candidate paths. All pass the selected road-anchor and directed San Rafael bridge tests. The historical return uses Avenida 2 instead of Avenida 4. Neighbourhood hypotheses Montebello II, Villabetania and Trigal del Norte use OSM place nodes 846272000, 5511978026 and 847031352 (coordinates independently inspected via Mapcarta). Exact operator boarding locations and individual historical landmarks remain unresolved.

| Entry | Source km | Computed roundtrip km | Historical headway min |
|---|---:|---:|---:|
| 1 | 24 | 24.785 | 12 |
| 4 | 37 | 33.269 | 4 |
| 7 | 34 | 41.682 | 24 |

Entries 1 and 4 are within the provisional 20% screening tolerance; entry 7 exceeds it. All remain historical corridor hypotheses, not current routes. Missing source landmarks are recorded in route-review.json. In particular check the old consulate / Aeropuerto junction and Avenida 2 approach for entry 7, and the historical Ciudad Jardín / social security passage for entry 4.

OSM comparison (osm-overlap.csv): deduplicate exact undirected member segments, approximate metres locally (110050 m/degree lon, 111195 m/degree lat), sample at most every 20 m and length-weight the fraction within 50 m of either direction of the matching historical candidate. TS-M1 relation 5642427: 100% of 5.835 km; TS-M4 5642484 and TS-M7 5642488: 100% of about 0.505 km each. Unnamed Montebello–Cenabastos relation 4270317: 41.5% of 1.351 km. This is geographic corroboration of parts of the old corridor, not evidence of present-day operation or full identity.

Remaining entries: 2, 8 and 9 require verification of Cerro Pico and the historic El Progreso turnaround; 3 Villa Silvania requires the northern approach via Anillo Vial; 5 requires the Idema / Las Américas historical turnaround; 6 requires the Prados Norte / UDES / Universidad Libre loop (title differs from itinerary); entry 10 requires Camilo Daza and the distinct Escobal / Boconó return. Do not copy the omitted streets from other operators by name alone. No confirmed service calendar, stops or PMSS 2022 crosswalk.

Run: https://github.com/ColombiaTransit/gtfs-cucuta/actions/runs/49233022406. Source road data © OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright. The SHA256SUMS covers the three successful workflow outputs. No GTFS export.
