# GTFS Cúcuta

GTFS feed for the urban buses of Cúcuta, Los Patios and Villa del Rosario, Norte de Santander, Colombia, with the services to San Antonio del Táchira and Ureña in Venezuela.

**Download:** https://github.com/ColombiaTransit/gtfs-cucuta/releases/latest/download/gtfs-cucuta.zip

This feed is unofficial and incomplete. It has the 27 lines of Corta Distancia (16), Coomicro (7) and Trans Oriental (4), out of about 96 routes in 2022. All stops and passing times are estimates. The [release notes](https://github.com/ColombiaTransit/gtfs-cucuta/releases/latest) list all assumptions.

In the feed these lines are 28 routes. The two directions of Corta Distancia between Cúcuta and San Antonio are one route, and the variants of Trans Oriental in Antonia Santos and Chaparral are separate routes.

## Building and releasing

```sh
pip install 'holidays>=0.60,<1'
python scripts/build_gtfs.py
```

This writes `build/gtfs-cucuta.zip` from the tables in `data/`. The calendar covers three months from the build date; use `--start` for another date. [PROVENANCE.md](data/PROVENANCE.md) describes every table and how it was made.

*Build and validate GTFS* does the same with tests and the MobilityData validator. *Release GTFS* publishes the feed when the data or scripts change on `main`, and every month to extend the calendar. The download address stays the same.

## Missing routes

The notes and data in [`research/`](research/) are the starting point for the other companies:

- [Route booklet of 2021](research/route-booklet-2021.md): maps, lengths and headways of 39 routes
- [Operators](research/remaining-operators.md), and [older route descriptions](research/additional-historical-route-sources.md) of Trasan and Transontiveros
- [Headways](research/data/pmss_2022_intervals.csv) and [speeds](research/data/pmss_2022_operator_speeds.csv) in the mobility study of 2022
- [Draft request for information](research/solicitud-informacion-amc.md) to the Área Metropolitana de Cúcuta, not sent yet

The notes mention scripts, workflows and data that are no longer in the repository. They are in the history, up to commit `67c58b8`.

## Next steps

- Trace the 39 routes in the booklet of 2021, and find out which of them still run.
- Ask Coomicro and Trans Oriental for their last departures and weekend service.
- Ask Corta Distancia for the way back from San Antonio through Boconó.
