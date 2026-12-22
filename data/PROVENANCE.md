# Where the data comes from

Made on 22 December 2026 from:

- **Corta Distancia:** the names, hours, headways and map pictures on https://cortadistancia.com.co/?page_id=674.
- **Coomicro:** the KML files on https://coomicroltda.com.co/nuestras-rutas/, and a [duty roster](../research/data/coomicro_dispatch_evidence.csv) of 8 to 14 February 2026.
- **Trans Oriental:** the map data on https://www.transoriental.com.co/Acercade.html.
- **Plan Maestro de Movilidad Sostenible y Segura (2022):** headways and average speeds.
- **OpenStreetMap:** streets, crossings, landmarks and bus stops.

| File | Contents |
|---|---|
| `routes.csv` | Routes, operator and name. The operators use no route numbers |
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
- **Direction:** the lines were compared with the one-way streets in OpenStreetMap. Of all metres on one-way streets, 0.4 percent goes against the direction. Most of these are on the main road at La Parada and in Boconó.
- **Venezuela:** the streets in San Antonio follow the map of Corta Distancia. The part in Ureña follows the original line of Trans Oriental. Neither was checked against another map.
- **Loops:** most Coomicro and Trans Oriental lines are one loop. The headsign changes at the point furthest from the start.
- **Stops:** existing stops within 18 metres on the right-hand side of the road come first. The rest were placed just before a crossing: 210 to 480 metres apart in town, 300 to 750 metres on wide roads and 500 to 1500 metres outside town. Routes on the same street share their stops. In Venezuela stops are 700 to 1900 metres apart.
- **Names:** the crossing, or the street with the nearest neighbourhood. A landmark is in brackets when it is within 85 metres.
- **Run times:** 16.2 km/h for Corta Distancia, 15 km/h for Coomicro and 17 km/h for Trans Oriental. Wide roads count as 1.7 times faster than city streets. Exceptions are 17 km/h for Juan Frío and both Boconó lines, 18 km/h for Directo Cúcuta, and 22 (Corta Distancia) and 20 km/h (Trans Oriental) for Los Acacios.
- **Headways:** see the [release notes](https://github.com/ColombiaTransit/gtfs-cucuta/releases/latest).

Older scripts and data are in the repository history up to commit `67c58b8`.
