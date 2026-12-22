"""Check the built feed and print the release notes in Markdown."""
import csv
import io
import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path


def main(directory):
    notices = json.loads((directory / "validation/report.json").read_text())["notices"]
    count = lambda level: sum(n.get("totalNotices", 0) for n in notices if n.get("severity") == level)
    if count("ERROR"):
        raise SystemExit("Validator errors; refusing release")
    with zipfile.ZipFile(directory / "gtfs-cucuta.zip") as z:
        rows = lambda name: list(csv.DictReader(io.StringIO(z.read(name + ".txt").decode())))
        routes, stops, info, trips, bands = rows("routes"), rows("stops"), rows("feed_info")[0], rows("trips"), rows("frequencies")
        agency = {a["agency_id"]: a["agency_name"] for a in rows("agency")}
    day = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:]}"
    trip = {t["trip_id"]: t for t in trips}
    minutes = defaultdict(set)
    for f in bands:
        t = trip[f["trip_id"]]
        minutes[t["route_id"], t["service_id"]].add(int(f["headway_secs"]) // 60)
    cell = lambda v: "/".join(map(str, sorted(v))) + " min" if v else "no service"
    print("""GTFS feed for the urban buses of Cúcuta, Los Patios and Villa del Rosario, with the services to San Antonio del Táchira and Ureña in Venezuela. Unofficial: made by ColombiaTransit, not by the city or the operators.

**This feed is incomplete.** It has the 27 lines of Corta Distancia, Coomicro and Trans Oriental. A study of 2022 counted about 96 routes in the area. The routes of Trasan, Trans Guasimales, Trans Tonchalá, Transontiveros, Transpetrolea and the other companies are missing, so a journey planner can say that there is no bus where there is one.

**All stops and passing times are estimates.** Buses in Cúcuta have few fixed stops, and no operator publishes them.

**Download:** https://github.com/ColombiaTransit/gtfs-cucuta/releases/latest/download/gtfs-cucuta.zip

| Operator | Route | Weekdays | Saturday | Sunday and public holidays |
|---|---|---|---|---|""")
    for r in routes:
        cells = " | ".join(cell(minutes[r["route_id"], s]) for s in ("weekday", "saturday", "sunday"))
        print(f"| {agency[r['agency_id']]} | {(r['route_short_name'] + ' ' + r['route_long_name']).strip()} | {cells} |")
    print(f"""
Valid from {day(info['feed_start_date'])} to {day(info['feed_end_date'])}. {len(stops)} stops. MobilityData validator: errors 0, warnings {count('WARNING')}.

## From published sources

- **Corta Distancia:** the lines, the first and last departure and the headway on its [route page](https://cortadistancia.com.co/?page_id=674), read in December 2026. The page gives a range, such as 8 to 10 minutes. The feed uses the middle.
- **Coomicro:** the lines on its [route maps](https://coomicroltda.com.co/nuestras-rutas/). The first departures come from a duty roster of February 2026.
- **Trans Oriental:** the lines on its [route maps](https://www.transoriental.com.co/Acercade.html), and headways from the municipal mobility study of 2022.

## Assumptions

- **Days:** no source says how the service differs between days, with one exception. The feed runs the weekday headway on Saturdays and half the service on Sundays and public holidays. The exception is Nuevo Horizonte - Los Patios, where the roster gives 45 minutes on Sundays and public holidays.
- **Hours of Coomicro and Trans Oriental:** 04:45 to 19:00 and 05:00 to 19:00. The last departures are not published.
- **Headways of Coomicro:** the roster only shows the first departures of the morning, between 7 and 14 minutes apart on each line. Fewer buses probably run later in the day, so the feed uses about one and a half times those gaps for the whole day. The roster has no departures for Villa la Paz - Guaimaral, where 15 minutes is an estimate. It is also not certain that the departures used for Villa la Paz - Escobal belong to that line.
- **Headway to Ureña:** 15 minutes is an estimate. The study of 2022 only covers another line, Escobal - Ureña.
- **Lines of Corta Distancia:** the operator publishes pictures of maps. These were placed on OpenStreetMap and traced along the streets, with respect for one-way streets. Where a picture shows one direction, the other one uses the nearest street in the other direction.
- **Campo Verde:** the operator calls this line La Parada - Campo Verde, but its map starts in Campo Verde. The feed follows the map.
- **San Antonio through Boconó:** only the direction to San Antonio is published, so the way back is missing.
- **Bus stops:** placed near street crossings, about every 320 metres in town, 480 metres on wide roads and 900 metres outside town. Most buses also stop when a passenger raises a hand.
- **Travel times:** the average speeds per operator in the study of 2022, 15 to 17 km/h, and up to 22 km/h on the lines to Los Acacios. Waiting at the border is not included.

## Crossing the border

Times are Colombian time. In Venezuela it is one hour later. The border can close or have other opening hours than the buses, and the streets in San Antonio may have changed since the operator made its map.

**Not included:** the routes of the other companies, and fares.

Corrections are welcome as an [issue](https://github.com/ColombiaTransit/gtfs-cucuta/issues), in Spanish or English. [PROVENANCE.md](https://github.com/ColombiaTransit/gtfs-cucuta/blob/main/data/PROVENANCE.md) describes how the data was made.

Lines, stops and stop names contain data © OpenStreetMap contributors, available under the [ODbL](https://www.openstreetmap.org/copyright).

> **En español:** feed no oficial e incompleto. Incluye las 27 rutas de Corta Distancia, Coomicro y Trans Oriental. Faltan las de Trasan, Trans Guasimales, Trans Tonchalá, Transontiveros, Transpetrolea y otras empresas. Todos los paraderos y las horas de paso son aproximados. Las horas de los servicios a San Antonio y Ureña están en hora colombiana.""")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
