# Operator website audit — 2026-12-13

| Operator | Public source | Finding |
|---|---|---|
| Corta Distancia | https://cortadistancia.com.co/?page_id=674 | 16 schedule entries and raster route maps, previously recorded |
| Coomicro | https://coomicroltda.com.co/nuestras-rutas/ | Seven named routes; inspect embedded maps |
| Trans Oriental | https://www.transoriental.com.co/Acercade.html | Four named services and interactive map; includes Ureña; no passenger service times verified |
| Cooptransoriente | https://www.cooptransoriente.com/ | El Zulia metropolitan service confirmed; Chinácota national service outside this scope |
| Trasan Plus | https://www.trasan.co/ | Trasan Group corporate internal application portal; no passenger route catalogue exposed; relationship to individual permit holder requires verification |
| Tonchalá | https://laopinion.co/cucuta/en-el-barrio-motilones-tienen-nueva-ruta-de-transporte | No verified operator route site; 2024 Motilones reactivation |
| Guasimales | https://amc.gov.co/amc/download/resolucion-149-reestructuracion-de-rutas-transportes-guasimales-sa/ | No verified route site; pilot revoked in 2024 |
| Transontiveros | https://amc.gov.co/amc/download/resolucion-037-de-2023-resuelve-un-recurso-de-reposicion/ | No verified route site; appeal of restructuring resolution 113/2022; Facebook reference not accessible |
| Transpetrolea | https://amc.gov.co/amc/download/resolucion-063-habilitacion-empresa-transporte-transpetrolea-s-a/ | No verified route site; historical authorization |
| Cootransfronorte | https://redcol.minciencias.gov.co/Record/RUDES2_48e0d16cceba98ac740486be42a5c031/Details | Academic mobile app 2021, no public running service or APK verified |
| Transrisaralda | https://amc.gov.co/amc/download/resolucion-086-habilitacion-empresa-transportes-transrisaralda-s-a/ | No verified route site; historical authorization |

12 additional route labels recorded in operator_web_routes.csv, not matched automatically to historical codes. Trans Oriental's office/workshop hours are not bus timetables. Facebook was inaccessible via search; absence of a verified site is not proof no site exists. Public map acquisition only; no authenticated tracking or corporate systems accessed.

Other app lead: https://www.fesc.edu.co/Revistas/OJS/index.php/mundofesc/article/view/81 (STOPBUS 2016, research prototype; no production dataset verified).

## Public geometry breakthrough

Source HTML retrieved in [run 49149745380](https://github.com/ColombiaTransit/gtfs-cucuta/actions/runs/49149745380). Coomicro's seven Leaflet elements expose KML URLs in data-kme attributes; URLs in scripts/extract_operator_geometry.py. The public Trans Oriental JavaScript contains eight lines and three named terminals. Its comment dates the source KML update to 17 September 2026. Antonia Santos (Centro, Las Américas) and Chaparral (Centro, Guaimaral) have two separate loop variants each; Acacías and Ureña have labelled outward/return lines. Both Acacías arrays start near the same terminal, so orientation must be reviewed before GTFS use. Source coordinates are not automatically stops. The extractor preserves map features, source URLs and SHA-256 hashes; output is an Action artifact, not a released feed. Do not equate group IDs to individual GTFS routes or use historic frequencies without a reviewed crosswalk.
