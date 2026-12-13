# Coomicro KML audit — 2026-12-13

Seven public operator KMLs supplied by user after HTTP 403 from Actions. Archived in data/coomicro/kml; extractor now uses local copies, no remote access required for Coomicro. The text transfer may normalize whitespace (notably Escobal and Guaimaral); SHA-256 of whitespace-normalized original coordinate sequences is enforced in the extractor.

| Source entry | KML placemark | Vertices | WGS84 length km | Endpoint gap m | Max segment m |
|---|---|---:|---:|---:|---:|
| CM-WEB-01 | 6. RINCON - VILLA | 483 | 20.22 | 10189.0 | 357.1 |
| CM-WEB-02 | RUTA BELLAVISTA NUEVA | 365 | 34.34 | 832.8 | 576.7 |
| CM-WEB-03 | 8 VALLES-ESCOBAL | 1246 | 35.59 | 6.2 | 237.2 |
| CM-WEB-04 | 7. HOSPITAL CON 20 | 1369 | 31.63 | 5.9 | 107.8 |
| CM-WEB-05 | Ruta PORTICO | 336 | 33.81 | 24.0 | 1031.3 |
| CM-WEB-06 | RUTA PATIOS NUEVA | 822 | 41.09 | 3.9 | 469.0 |
| CM-WEB-07 | SAN MARTIN NUEVA | 1072 | 47.88 | 4.8 | 544.7 |

Each has exactly one LineString and no Point features. Five are nearly closed geometries; do not assume operating direction or loop timetable from geometry alone. CM-WEB-01 is open and may cover a single direction; CM-WEB-02 has an 833 m endpoint gap. Review sparse sections, especially Portico (maximum segment 1.03 km), before matching to streets. Original geometry retained without snapping, closure or invented return paths. KML labels 6, 8 and 7 are possible crosswalk leads, not proof of identity with the PMSS route codes. Current service windows, stops and frequencies remain unverified. No GTFS export claimed.
