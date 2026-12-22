# Ontiveros historical reconstruction — Resolution 128 (2006)

The source is Article 2 of AMC Resolution 128 of 22 June 2006, available as a third-party scanned-document transcription: https://es.scribd.com/document/414498856/ontiveros. The original official PDF and current validity of the itineraries have not been independently established.

Eight historical route entries, with different outbound and return street sequences, were reconstructed using the organization’s private Overpass and GraphHopper bus profile. Run: https://github.com/ColombiaTransit/gtfs-cucuta/actions/runs/49226649782. The original OSM road snapshot is pinned by SHA-256. The private landmark query identified the Central de Abastos property (OSM way 69314107). Neighbourhood access points and the terminal road access are hypotheses, not confirmed operator boarding positions. The historic Montebello fuel station remains unidentified. The OCR-obscured Avenida 5 in route 3 is corroborated by the description of route 4; the exact return streets within La Sabana are not specified for all routes.

All 16 directed candidates pass the anchor and directed bridge geometry checks. Removing the forced bridge via point resolved GraphHopper snap discrepancies while retaining independently checked forward traversal of Puente San Rafael (maximum geometric deviation 0.2 m outbound and 0.5 m return). This is not proof of every named street being followed or of historical/current service validity. The current network has one-way constraints; Calle 3 on route 8 requires particular review.

| Route | Reported km | Computed roundtrip km | Length difference |
|---|---:|---:|---:|
| 1 | 35 | 38.752 | +10.7% |
| 2 | 25 | 24.552 | -1.8% |
| 3 | 27 | 35.367 | +31.0% |
| 4 | 18 | 21.166 | +17.6% |
| 5 | 31 | 37.626 | +21.4% |
| 6 | 22 | 23.426 | +6.5% |
| 7 | 21 | 24.134 | +14.9% |
| 8 | 29 | 36.563 | +26.1% |

Reported recorrido lengths are interpreted as roundtrip because the source describes both directions. Five candidates meet the provisional 20% roundtrip-length review threshold; routes 3, 5 and 8 exceed it. Do not equate this tolerance to validation of an operational route. Historic frequency and time parameters remain in data/ontiveros_2006_routes.csv. No current headway, day of operation, stop sequence or PMSS 2022 code is inferred.

Files: historical-route-candidates.geojson (16 paths); anchor-evidence.json; landmark-evidence.json; route-review.json; SHA256SUMS. Source: AMC historical resolution; road data © OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright. No GTFS export.
