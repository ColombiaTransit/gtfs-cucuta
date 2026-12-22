# Where the data comes from

Made on 22 December 2026 from:

- **Corta Distancia:** the names, hours, headways and map pictures on https://cortadistancia.com.co/?page_id=674.
- **Coomicro:** the KML files on https://coomicroltda.com.co/nuestras-rutas/, and a [duty roster](../research/data/coomicro_dispatch_evidence.csv) of 8 to 14 February 2026.
- **Trans Oriental:** the map data on https://www.transoriental.com.co/Acercade.html.
- **Other companies:** the maps, headways and codes in the [route booklet of 2021](../research/route-booklet-2021.md).
- **Plan Maestro de Movilidad Sostenible y Segura (2022):** headways and average speeds.
- **OpenStreetMap:** streets, crossings, landmarks and bus stops.

| File | Contents |
|---|---|
| `routes.csv` | Routes, operator and name. The operators use no route numbers. An id such as `ts-m1` is the code in the booklet of 2021 |
| `stops.csv` | Stops. `osm-…` is a stop in OpenStreetMap, `i-…` stands at the bus terminal, `e-…` is an estimate |
| `patterns.csv` | Stop order per pattern, with the distance along the line in metres, the run time in seconds and the headsign from that stop |
| `shapes.csv` | Route lines |
| `service.csv` | Service hours and headway per pattern and day type |

## How it was made

- **Corta Distancia lines:** each picture was placed on OpenStreetMap by matching its streets. The line was then traced along the coloured route, with respect for one-way streets. The mean distance between the picture and the street is 4 to 17 metres.
- **Streets that the pictures do not show:**
  - The lines from La Palmita to Sevilla, Modelo, Hospital and Terminal return from the Templo Histórico to the centre of Villa del Rosario along the street on the maps of the La Parada lines.
  - Parts of Boconó, Directo Cúcuta and Campo Verde use the parallel street in the other direction.
- **Coomicro and Trans Oriental lines:** matched to the streets, at most 8 metres off for 95 percent of most lines. Coomicro Pórtico and Trans Oriental Chaparral - Guaimaral differ more in a few places (at most 60 and 330 metres), because the original line goes against a one-way street there. The way back of Rincón del Rodeo - Villa Silvania is not on the map and uses the same streets.
- **Los Acacios:** the lines of both operators share the road between Los Patios and the toll station.
- **Routes from the booklet of 2021:** all maps in the booklet use the same background, so one placement on OpenStreetMap serves all 39. It was fitted on the main roads. Each direction was then traced along the coloured line, with respect for one-way streets. Where the map shows the street of that direction, the mean distance is 5 to 8 metres.
- **Terminus in Los Patios:** some lines from Tierra Linda and Montebello first go south to the turning place on Avenida 10 and then north, as on the maps.
- **San Luis:** TS-M3, TS-M10, TC-M4 and the Boconó line of Corta Distancia were moved from Avenida 3 to Calle 14 and Avenida 5, the route since June 2023. The current maps of Coomicro and Trans Oriental already show it.
- **Evidence that routes still ran later:** the study of 2022 names San Cayetano - Cúcuta and Los Patios - El Zulia of Transpetrolea. The press named Montebello - Villa Silvania of Trasan and Bellavista - El Zulia of Trans Tonchalá in June 2023. For the other 35 routes no later source was found.
- **Direction:** the lines were compared with the one-way streets in OpenStreetMap. Of all metres on one-way streets, 0.2 percent goes against the direction. Most of these are on the main road at La Parada and in Boconó.
- **Venezuela:** the streets in San Antonio follow the map of Corta Distancia. The part in Ureña follows the original line of Trans Oriental. Neither was checked against another map.
- **Loops:** most Coomicro and Trans Oriental lines are one loop. The headsign changes at the point furthest from the start.
- **Stops:** existing stops within 18 metres on the right-hand side of the road come first. The rest were placed just before a crossing: 210 to 480 metres apart in town, 300 to 750 metres on wide roads and 500 to 1500 metres outside town. Routes on the same street share their stops. In Venezuela stops are 700 to 1900 metres apart.
- **Names:** the crossing, or the street with the nearest neighbourhood. A landmark is in brackets when it is within 85 metres.
- **Run times:** 16.2 km/h for Corta Distancia, 15 km/h for Coomicro and 17 km/h for Trans Oriental. The other companies have their average in the study of 2022: 16.7 km/h for Trasan, 16.9 for Transontiveros, 15.5 for Trans Guasimales, 15.3 for Trans Tonchalá and Transpetrolea. Cootransfronorte has 16 km/h, the average of all companies. Wide roads count as 1.7 times faster than city streets. Exceptions are 17 km/h for Juan Frío and both Boconó lines, 18 km/h for Directo Cúcuta, and 22 (Corta Distancia) and 20 km/h (Trans Oriental) for Los Acacios.
- **Headways:** see the [release notes](https://github.com/ColombiaTransit/gtfs-cucuta/releases/latest).

Older scripts and data are in the repository history up to commit `67c58b8`.
