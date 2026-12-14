# Historical field comparison (2017) against current raster

Source: https://es.scribd.com/document/475204434/Ruta-La-Palmita-Hospital-Cenabastos-docx. Six physical landmark identities verified by private Overpass using explicit node/way IDs; unrelated same-name transit relations excluded. Screening distance is 180 m from a landmark centre, not a boarding-point or full street-path confirmation.

| Map | Raster landmarks | A candidate | B candidate |
|---|---:|---:|---:|
| CD-WEB-01 | 2 | 3 | 2 |
| CD-WEB-04 | 5 | 4 | 4 |
| CD-WEB-09 | 6 | 5 | 6 |
| CD-WEB-11 | 2 | 2 | 2 |

All eight selected candidate paths visit their matched landmarks in the expected forward/reverse order. CD-WEB-04 is the better correspondence to the 2017 Palmita-Hospital study than CD-WEB-01, given the five matched raster landmarks and shared origin. CD-WEB-09 shares the hospital corridor but has a different published origin. Do not equate any current service with a historical route solely on that basis. CD-WEB-04 A/B currently miss Ventura Plaza under the chosen centre-distance screening; assess the actual adjacent road before altering shapes.

Eight additional directed GraphHopper trials for CD-WEB-04 did not meet the unchanged strict QA. No previous candidate was replaced. Current operator data remains the primary geometry/schedule source. Field report supports investigation of continuous boarding but does not establish current rules. See docs/additional-historical-route-sources.md.

Successful corrected run: https://github.com/ColombiaTransit/gtfs-cucuta/actions/runs/49231292591. SHA256SUMS pins results. Road data © OpenStreetMap contributors (ODbL).
