# Cúcuta and metropolitan area — GTFS-Realtime research

Date: 2026-12-28. **Decision: fleet systems identified; no confirmed public
passenger-facing GTFS-RT feed or source for live positions, predictions or alerts.**
This is a scoped finding, not evidence that no other feed exists. The new
finding is shared fleet-management infrastructure, not a new static route dataset.

## 1. Fleet control: strongest lead

The [2022 PMSS diagnostic, volume II](https://cucuta.gov.co/wp-content/uploads/2023/02/PAF024-UT-2-GEN-INF-BIM-Informe-Etapa-II-Diagnostico-PMSS-2.2_TOMO-II.pdf#page=267),
section 5.8.1.2, pp. 267–272, documents operational satellite-based fleet control:

| Operator | Evidence | Current release routes |
| --- | --- | ---: |
| Coomicro | Sections 5.8.1.2.1, pp. 267–269: GPS tracking and route/dispatch reports | 7 |
| Cootransfronorte | Section 5.8.1.2.2, p. 270: vehicle tracking at its control centre | 4 |
| Cooptransoriente | Section 5.8.1.2.3, p. 271: vehicle monitoring and fleet reports | 0 |
| Corta Distancia | Section 5.8.1.2.4, p. 271 onwards: geolocation equipment; today's public website independently advertises GPS for metropolitan and intermunicipal buses | 15 |
| Trans Oriental | Today's public website explicitly describes real-time satellite fleet monitoring | 6 |

The diagnostic is historical and does not prove that every device is active today.
The 2026 operator websites independently confirm current advertised functionality
for Corta Distancia and Trans Oriental. Neither publishes a verified anonymous
vehicle or ETA feed.

### Shared supplier: TuSatelital / INKCO

Public operator pages were directly retrieved with HTTP 200 on 2026-12-28:

- [Corta Distancia homepage](https://cortadistancia.com.co/) and [routes page](https://cortadistancia.com.co/?page_id=674)
  both have a navigation item labelled **Despacho Buses** linking to the
  operator-specific TuSatelital application on host tusatelital.xyz.
- [Trans Oriental about page](https://www.transoriental.com.co/Acercade.html)
  has a **Rastreo satelital** link to its own application on www.tusatelital.xyz.
- The [supplier's site](https://tusatelital.co/tusatelitalweb/) identifies
  INKCO S.A.S. as the service provider, and advertises fleet monitoring for
  passenger transport. The [TuSatelital Android app](https://play.google.com/store/apps/details?id=inkco.tusatelital.site)
  is described as fleet/asset management, not as a public bus arrival app.
- Cross-city lead: the [Bucaramanga metropolitan authority report, July 2024,
  p. 54](https://concejobga.cloud/descargas/CONTROL_POLITICO_AREAMETROPOLITANA_JULIO_2024.pdf#page=54)
  lists Transpiedecuesta as using Tu Satelital. That is a documented historical
  supplier relationship; no common public API or current access is implied.

Both operator links lead to an operational entry path, not an advertised public
passenger map. No attempt was made to open them, probe access control, reuse the
query parameters, or access operator accounts. Query parameters have deliberately
not been recorded. Ask operator/provider to confirm whether a sanctioned
read-only passenger data API exists, with redistributable non-personal IDs,
fresh observation timestamps, route/direction assignments, and rate limits.
The two operators represent 21 of our 67 static routes (31.3%); this is only
the static potential coverage if all corresponding services are supplied.
It is not a measurement of current telemetry coverage.

### Public geometry confirmation (already used in GTFS)

| Public resource | Direct result |
| --- | --- |
| Coomicro [route page](https://coomicroltda.com.co/nuestras-rutas/) | HTTP 200, seven Leaflet KML embeds, consistent with existing provenance |
| [One Coomicro KML](https://coomicroltda.com.co/wp-content/uploads/2026/11/RINCON-DEL-RODEO-VILLASILVANIA-.kml) | HTTP 200, one LineString, no Point, Track, TimeStamp or NetworkLink |
| [Trans Oriental routes-map JS](https://www.transoriental.com.co/assets/js/rutas-map.js) | HTTP 200, four route groups/eight variants, source dated 17 Sep 2026 in comment; no fetch, WebSocket or setInterval in sampled file |

These are static shapes, not vehicle positions. The Trans Oriental route
script distinguishes Antonia Centro/Américas, Chaparral Centro/Guaimaral, Acacías
outward/return and Ureña outward/return. Existing GTFS already incorporates this
material; no repeat GTFS ingestion or shape modifications proposed. See
[HTTP evidence](cucuta-realtime-http-2026-12-28.json) for response sizes and hashes.

## 2. Apps and other public sources

| Source | Result / classification |
| --- | --- |
| [Corta Distancia Android](https://play.google.com/store/apps/details?id=com.autocab.cortadistancia), package com.autocab.cortadistancia | Operator app is explicitly for taxi ordering and following the requested taxi; exclude from fixed-route bus research. No need to acquire APK. |
| [TuSatelital Android](https://play.google.com/store/apps/details?id=inkco.tusatelital.site), package inkco.tusatelital.site | Fleet management, potentially useful contact but no public passenger feed or authorization to obtain vehicle data. |
| [STOPBUS 2016](https://www.fesc.edu.co/Revistas/OJS/index.php/mundofesc/article/view/81) | Academic Android georeferencing project for Cúcuta, no current APK or production endpoint located. |
| [UFPS 2018 web service](https://revistas.ufps.edu.co/index.php/respuestas/article/download/1498/2462), DOI 10.22463/0122820X.1498 | Research prototype with GPS vehicle location and web UI; no active public endpoint confirmed. |
| [Cootransfronorte 2021 research project](https://redcol.minciencias.gov.co/Record/RUDES2_48e0d16cceba98ac740486be42a5c031/Details) | Android prototype for route monitoring, directly tied to local operator; ask whether still operational, no verified distribution/package or live API. |
| [2021 Unisimón route information project](https://bonga.unisimon.edu.co/items/df36ef8f-da0e-4e13-82e7-1852da2792ee) | Static route information goal; deployment unverified. |
| [2024 interactive guide proposal](https://ufpso.edu.co/media/contenido/programas%20academicos/administraci%C3%B3n%20de%20empresas%20/cider/memorias/memorias%20x%20congreso%20internacional%20dossier%202024.pdf#page=100) | Proposed passenger app and bus location; not proof of deployment. |
| [Enrútate](https://www.enrutate.com/?ciudades=1), com.esoftmovil.enrutate | Mexican service; public city list does not include Cúcuta. Exclude. |
| Moovit/Google Maps | General app or third-party tourism mentions do not establish Cúcuta-specific live data. No verified local public feed found. |
| Terminal Cúcuta, taxi/ride-hailing apps | Intercity terminal or individual rides; outside urban fixed-route scope. |

No relevant APK was located in the accessible Library title search.
App store descriptions and academic abstracts were inspected, not APK internals
or live traffic. No public active Cúcuta bus passenger APK could be established.
Private fleet apps and school transport are not suitable substitutes.

## 3. Municipality / proposed SETP

- [2022 PMSS formulation, volume II](https://cucuta.gov.co/wp-content/uploads/2023/02/PAF024-UT-7-GEN-INF-BIM-Informe-Fomulacion-PMSS_Tomo2.pdf#page=89)
  describes SGCF fleet tracking, centralized fare collection and passenger
  information as a planned SETP architecture, including access control.
- [2026 La Opinión interview on the area's collective transport](https://laopinion.co/cucuta/cual-es-el-futuro-del-transporte-publico-colectivo-en-cucuta-y-el-area-metropolitana)
  reports that AMC proposed new GPS, passenger counts and cameras and identified
  funding as an obstacle. A modernization proposal is not evidence of an
  operating citywide feed.
- Contact [Área Metropolitana de Cúcuta](https://amc.gov.co/) for a current
  inventory of participating fleet systems, official route IDs, and any
  traveler-information API. No municipality-operated live passenger link
  verified. Existing static-data request is in
  [solicitud-informacion-amc.md](solicitud-informacion-amc.md).

## 4. Match with published static GTFS

Downloaded and independently hashed
[release v2026.12.22-2](https://github.com/ColombiaTransit/gtfs-cucuta/releases/tag/v2026.12.22-2);
gtfs-cucuta.zip is 769,810 bytes, SHA-256
c90eb3ddf16b9524da55f0947440d3ef05465ec131269968f1db565f66b8ac27.
Feed runs 2026-12-22 – 2027-03-21. 67 bus routes, 9 agencies, 369 trips,
1,597 stops, 22,383 stop times and 369 frequency rows, all exact_times=0.
28 routes are based on operator sources; 39 use the 2021 route booklet and
require current-service verification. All route_short_name values are blank.
The feed is unofficial; all boarding locations and passing times are estimates.
Cooptransoriente is not present.

| Agency | Routes |
| --- | ---: |
| Corta Distancia | 15 |
| Trasan | 10 |
| Trans Guasimales | 10 |
| Coomicro | 7 |
| Trans Tonchalá | 7 |
| Trans Oriental | 6 |
| Transontiveros | 5 |
| Cootransfronorte | 4 |
| Transpetrolea | 3 |

Potential source-to-static examples (route-level candidates only):
Trans Oriental geometry variant `antonia_centro` -> `to-antonia-centro`,
`antonia_americas` -> `to-antonia-americas`, `chaparral_centro` ->
`to-chaparral-centro`, `chaparral_guaimaral` -> `to-chaparral-guaimaral`;
`acacias_ida` / `acacias_retorno` -> `to-acacios`; `urena_ida` /
`urena_retorno` -> `to-urena`. Those source IDs are **map variants, not verified
fleet API keys**. Coomicro Rincón del Rodeo–Villa Silvania geometry corresponds
to `cm-villa-silvania`. Use agency plus authoritative operational identifier;
verify direction, route and geometry, and validate stop associations. Do not
join on blank short names; do not assume geometry IDs equal GPS route IDs.

Since exact_times=0, trip-level RT requires actual instance start_date/start_time
and verified direction, not a fabricated timetable departure. Preserve
original UTC observation time; the feed uses America/Bogota as agency timezone,
including cross-border routes to Venezuela. Verify time interpretation from
provider before converting Venezuelan local reports to Colombian service dates.
See [audit JSON](cucuta-realtime-audit-2026-12-28.json).

## 5. Readiness and follow-up

| Message | Status |
| --- | --- |
| VehiclePositions | Strong operator/provider lead, no authorized public sample or timestamp |
| TripUpdates | No observed predicted arrival or actual-trip identifiers |
| ServiceAlerts | No machine-readable operational alert feed identified |
| Static data | Already used in generator; no change needed here |

1. Contact Corta Distancia and Trans Oriental jointly via their respective
   public contacts, and INKCO, about permission to consume a read-only public
   transport API/feed. Coomicro, Cootransfronorte and AMC are second contact batch;
   verify Cooptransoriente routes before integrating that operator.
2. If provided a public or authorized interface, verify actual positions for
   multiple observations with known timestamps and route/direction, no personal
   tracking, and documented data redistribution/refresh limits.
3. Investigate Cootransfronorte academic application only if a maintained
   public passenger version is confirmed by the operator. Do not probe obsolete
   servers or private operational portals.
4. Implement RT adapter and freshness/ID tests only after source validation.
   Do not produce invented GTFS-Realtime data, schedule polling, or change the
   existing GTFS generator. Draft inquiry is available in
   [solicitud-gtfs-rt-cucuta.md](solicitud-gtfs-rt-cucuta.md), not sent.

Offline audit (Python standard library):

```sh
python3 research/tools/audit_cucuta_realtime.py gtfs-cucuta.zip
CUCUTA_GTFS_ZIP=gtfs-cucuta.zip python3 -m unittest discover -s research/tools -p test_cucuta_realtime.py -v
```

All four pinned-release audit checks passed locally.
