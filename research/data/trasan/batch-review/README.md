# Trasan — complete historical screening (2026-12-14)

All ten entries in AMC Resolution 121 (14 June 2006) are now represented by twenty directional GraphHopper corridor hypotheses. Source: https://es.scribd.com/document/452598556/trasan-pdf (third-party reproduction; tenth entry has no printed number in transcription). The preceding archive at data/trasan/review is retained; entries 1 and 4 are carried forward unchanged. No current service or GTFS boarding permissions are inferred.

Successful complete run: https://github.com/ColombiaTransit/gtfs-cucuta/actions/runs/49234586484. Original private Overpass road geometry is pinned through the earlier historical reconstruction. GraphHopper uses the organization's bus profile.

## Results

| Entry | Historic roundtrip km | Computed roundtrip km |
|---|---:|---:|
| 1 | 24 | 24.785 |
| 2 | 37.1 | 42.659 |
| 3 | 43.8 | 45.700 |
| 4 | 37 | 33.269 |
| 5 | 52.8 | 42.759 |
| 6 | 36.6 | 38.476 |
| 7 | 34 | 38.860 |
| 8 | 41 | 36.080 |
| 9 | 43 | 46.817 |
| 10 | 47 | 52.959 |

All 20 candidates pass selected anchor checks; the six routes originating in Los Patios also pass the directed bridge checks where computed by the shared routing helper. The 10 roundtrips meet the provisional 20% length screen. This is **not** exhaustive street-by-street source verification. The geometry_review_required field records failure of that numerical screen only; a false value does not remove any unresolved source evidence or approve a route. Entry 5 is especially close to the screening boundary (19% shorter).

## Targeted evidence and corrections

- Cerro Pico: Avenida 66 location corroborated by https://caracol.com.co/2024/10/01/un-hombre-resulto-herido-en-ataque-con-arma-de-fuego-en-cerro-pico/; actual turnaround unknown. El Progreso OSM node 835999357 (https://mapcarta.com/es/36415948) is distinct from Ciudadela El Progreso (1412600632); municipality https://cucuta.gov.co/wp-content/uploads/2023/11/COMUNA-8.pdf lists both separately. The first-pass incorrect area is not used in final output.
- Diagonal Santander: adjacent westbound way 1051294319 removes the excessive GraphHopper snap on way 39822199. Exact historical Vivero and junction passage remain unresolved.
- Universidad Libre: private Overpass returned the actual campus polygon way 69255371 (campus-evidence.json), corroborated by https://mapcarta.com/es/36415966. Public road anchor on Avenida Canal de Bogotá lies 8.6 m from the polygon, versus 156.6 m from its centre. No campus entrance or boarding location is confirmed. 
- Lomitas: use named southbound Autopista Internacional way 1049338878; midpoint is 313.4 m from the neighbourhood centre (node 847915610, https://mapcarta.com/es/36416000). The check is on the named highway corridor, not an inferred terminal or exact approach street.
- Villa Silvania node 568717573, Postobón node 834901560, Las Margaritas area way 1041608155, UDES node 568205625, Prados Norte way 289734107, IDEMA node 834951739 and Claret node 3232783930 identify neighbourhood/campus areas only. Camilo Daza is a neighbourhood rather than the airport; use the GeoNames location 12035300 as an area hypothesis, not a confirmed terminal.
- Entry 6 title refers to Cenabastos but the itinerary describes a Prados Norte loop. The reconstruction follows the described loop. Splitting it into two paths is an analytical convention, not a claim of two separate services.
- Entry 7: remove forced terminal street access on return, retaining the source central corridor; candidate roundtrip improved from 41.682 to 38.860 km.
- Entries 8–10 do not cross Puente San Rafael. La Parada points are road access hypotheses on the Colombian side, not a cross-border trip. 

Exact historical street turns, actual terminals, modern route amendments, current frequencies/calendar and PMSS 2022 code correspondence remain unconfirmed. See unresolved per entry in route-review.json. Do not silently fill missing historical streets, or publish the data as a current GTFS service. The historical dispatch intervals are separately stored in data/trasan_2006_routes.csv.

Files: historical-candidates.geojson, route-review.json, routing-trials.json, anchor-evidence.json, campus-evidence.json and SHA256SUMS. Source road data © OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright.
