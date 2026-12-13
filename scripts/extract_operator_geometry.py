"""Download public passenger map geometry, preserving source features and direction ambiguity."""
import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit
import requests

OUT = Path("operator-geometry")
OUT.mkdir(exist_ok=True)
CM = "https://coomicroltda.com.co/wp-content/uploads/2026/11/"
TO = "https://www.transoriental.com.co/assets/js/rutas-map.js"
KMLS = [
    "RINCON-DEL-RODEO-VILLASILVANIA-.kml",
    "RUTA-ESCALABRINI-BELLAVISTA.kml",
    "VILLA-LA-PAZ-ESCOBAL.kml",
    "VILLA-LA-PAZ-GUAIMARAL.kml",
    "RUTA-ESCALABRINI-PORTICO.kml",
    "RUTA-HORIZONTE-PATIOS.kml",
    "RINCON-DEL-RODEO-SAN-MARTIN-NUEVA.kml",
]
LOCAL_KML = Path(__file__).resolve().parents[1] / "data/coomicro/kml"
COORD_HASHES = ["807b261feec9deb6effed0558080c650924c45fdffd52e0208906003e39c34e9","de860ff66a44d2e599b8a8413a053bc6860e3e8aabf104f2efe7fc858c6d98c4","797857c8ef881a74caf8bb87843591e71d9bfd6bd4fb20dd0252c07a20165b16","b0e52175730e12c7d6e38efee33a7ab21a04b04aa953760c8a73d70aae27fdc6","2771a61434b771295a4f08b115e24828fd8b467ef10c17ad07aa313e55694f1c","701e55d006fd362b3c36ceec02b728c2521a7c299d95d4e5290886adb606c2f1","08e432c49c18988e956c3190afd9ed92c37aae91a47ac0b366021dfcff65aa54"]
NS = {"k": "http://www.opengis.net/kml/2.2"}
features = []
sources = []

def get(url):
    with requests.get(url, timeout=(10, 30), stream=True) as r:
        r.raise_for_status()
        b = bytearray()
        for chunk in r.iter_content(65536):
            b.extend(chunk)
            if len(b) > 20 * 1024 * 1024:
                raise ValueError("Source exceeds size limit")
    body = bytes(b)
    sources.append({"url": url, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)})
    return body

def add(operator, entry, label, url, kind, coords, **props):
    if not coords or (kind == "LineString" and len(coords) < 2):
        raise ValueError(f"Empty geometry: {entry}")
    points = [coords] if kind == "Point" else coords
    for lon, lat in points:
        if not (math.isfinite(lon) and math.isfinite(lat) and -73 < lon < -71 and 7 < lat < 9):
            raise ValueError(f"Out-of-region coordinate: {entry}")
    features.append({"type": "Feature", "properties": {"operator": operator, "source_entry_id": entry, "label": label, "source_url": url, **props}, "geometry": {"type": kind, "coordinates": coords}})

failures = []
for i, filename in enumerate(KMLS, 1):
    entry = f"CM-WEB-{i:02}"
    before = len(features)
    try:
        url = CM + filename
        local = LOCAL_KML / filename
        body = local.read_bytes()
        root = ET.fromstring(body)
        lines = root.findall(".//k:LineString/k:coordinates", NS)
        if len(lines) != 1:
            raise ValueError(f"Expected one line in {filename}")
        normalized = " ".join(lines[0].text.split()).encode()
        digest = hashlib.sha256(normalized).hexdigest()
        if digest != COORD_HASHES[i - 1]:
            raise ValueError(f"Coordinate checksum mismatch: {filename}")
        sources.append({"url": url, "local_file": str(local.relative_to(LOCAL_KML.parents[2])), "acquisition": "user_supplied_public_kml", "sha256": hashlib.sha256(body).hexdigest(), "coordinate_sha256": digest, "bytes": len(body)})
        entry = f"CM-WEB-{i:02}"
        before = len(features)
        for p in root.findall(".//k:Placemark", NS):
            label = p.findtext("k:name", default="", namespaces=NS)
            for g in p.findall(".//k:LineString", NS) + p.findall(".//k:Point", NS):
                coords = [[float(v) for v in x.split(",")[:2]] for x in (g.findtext("k:coordinates", default="", namespaces=NS)).split()]
                kind = g.tag.rsplit("}", 1)[-1]
                add("Coomicro", entry, label, url, kind, coords[0] if kind == "Point" else coords, direction_status="unreviewed")
        count = len(features) - before
        if not any(f["geometry"]["type"] == "LineString" for f in features[before:]):
            raise ValueError(f"No route line: {entry}")
        print(entry, filename, "features", count, "lines", sum(f["geometry"]["type"] == "LineString" for f in features[before:]), flush=True)
    except (OSError, requests.RequestException, ET.ParseError, ValueError, IndexError) as error:
        del features[before:]
        failures.append({"entry": entry, "url": CM + filename, "error": str(error)})
        print("UNAVAILABLE", entry, error, flush=True)

js = get(TO).decode("utf-8-sig")
def array(name):
    match = re.search(r"const\s+" + name + r"\s*=\s*", js)
    if not match:
        raise ValueError(f"Missing array {name}")
    return json.JSONDecoder().raw_decode(js[match.end():])[0]

for i, group in enumerate(array("RUTAS"), 1):
    for v in group["variantes"]:
        coords = [[lon, lat] for lat, lon in v["coords"]]
        add("Trans Oriental", f"TO-WEB-{i:02}", v["nombre"], TO, "LineString", coords, group=group["grupo"], variant_id=v["id"], direction_status="source_label_only")
        print(v["id"], len(coords), "points", flush=True)
for t in array("TERMINALES"):
    lat, lon = t["coords"]
    add("Trans Oriental", "TO-TERMINAL", t["nombre"], TO, "Point", [lon, lat], point_role="published_terminal")

(OUT / "operator-maps.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False), encoding="utf-8")
(OUT / "sources.json").write_text(json.dumps(sources, indent=2), encoding="utf-8")
(OUT / "coverage.json").write_text(json.dumps({"complete": not failures, "failed_sources": failures}, indent=2), encoding="utf-8")
print("Unavailable Coomicro sources:", len(failures), flush=True)
if failures:
    raise SystemExit("Local Coomicro geometry validation failed")
print("Total lines:", sum(f["geometry"]["type"] == "LineString" for f in features))
print("Total points:", sum(f["geometry"]["type"] == "Point" for f in features))
