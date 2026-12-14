# GTFS Cúcuta – AMC

ColombiaTransit research into the existing metropolitan bus network in Cúcuta, Los Patios, Villa del Rosario, El Zulia, San Cayetano and Puerto Santander, including documented cross-border services.

## Status

Research only; no GTFS feed published yet. Do not mix the proposed SETP network with observed services.

- [PMSS historical intervals (2022)](data/pmss_2022_intervals.csv): observed directional intervals, not a current timetable.
- [Corta Distancia published service windows](data/corta_distancia_services.csv): source timetable entries, day types and direction coverage not established.
- [Sources and gaps](docs/sources.md)
- [First GTFS candidates and operating evidence](docs/first-gtfs-candidates.md)

## Approach

Prefer current operator timetables and AMC resolutions over historical estimates. Preserve variants and direction-specific intervals. Obtain original GIS route traces or reconstruct from documented paths, using GraphHopper where appropriate. Match observed stops from authoritative sources or OSM; assess GTFS Flex for continuous boarding where supported by evidence. Do not invent coordinates, calendar days, or route identities. Use Colombian holidays in the generator once service-day policy is established. Validate before publication.

A route is eligible for export only after its identity, geometry, boarding model, timing and calendar have been established and reviewed.
