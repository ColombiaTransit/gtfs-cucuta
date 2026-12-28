# GTFS Cúcuta

GTFS feed for the urban buses of Cúcuta, Los Patios and Villa del Rosario, Norte de Santander, Colombia, with the services to San Antonio del Táchira and Ureña in Venezuela.

**Download:** https://github.com/ColombiaTransit/gtfs-cucuta/releases/latest/download/gtfs-cucuta.zip

This feed is unofficial and incomplete. All stops and passing times are estimates. The [release notes](https://github.com/ColombiaTransit/gtfs-cucuta/releases/latest) list all assumptions.

| Source | Companies | Routes |
|---|---|---|
| Operator websites | Corta Distancia, Coomicro, Trans Oriental | 28 |
| Route booklet of 2021, may be out of date | Trasan, Trans Guasimales, Trans Tonchalá, Transontiveros, Transpetrolea, Cootransfronorte | 39 |

## Building and releasing

```sh
pip install 'holidays>=0.60,<1'
python scripts/build_gtfs.py
```

This writes `build/gtfs-cucuta.zip` from the tables in `data/`. The calendar covers three months from the build date; use `--start` for another date. [PROVENANCE.md](data/PROVENANCE.md) describes every table and how it was made.

*Build and validate GTFS* does the same with tests and the MobilityData validator. *Release GTFS* publishes the feed when the data or scripts change on `main`, and every month to extend the calendar. The download address stays the same.

## Research

- [Route booklet of 2021](research/route-booklet-2021.md) and [the table with its values](research/data/route_booklet_2021.csv)
- [Operators](research/remaining-operators.md), and [older route descriptions](research/additional-historical-route-sources.md) of Trasan and Transontiveros
- [Headways](research/data/pmss_2022_intervals.csv) and [speeds](research/data/pmss_2022_operator_speeds.csv) in the mobility study of 2022
- [Draft request for information](research/solicitud-informacion-amc.md) to the Área Metropolitana de Cúcuta, not sent yet

The notes mention scripts, workflows and data that are no longer in the repository. They are in the history, up to commit `67c58b8`.

## Next steps

- Find out which of the 39 routes in the booklet of 2021 still run, and remove the others.
- Find the routes that are missing, such as Cooptransoriente to El Zulia and Expreso Barí to Puerto Santander.
- Ask Coomicro and Trans Oriental for their last departures and weekend service.
- Ask Corta Distancia for the way back from San Antonio through Boconó.

## Realtime research

[GTFS-Realtime research (2026-12-28)](research/cucuta-realtime-2026-12-28.md) documents the shared TuSatelital fleet-management platform, local GPS evidence, public static maps and the pinned release audit. No public live passenger feed is verified and no realtime publishing is configured.
