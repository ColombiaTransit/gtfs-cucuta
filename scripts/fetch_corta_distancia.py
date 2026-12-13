"""Acquire sources for raster reconstruction. Never publish provisional routes as GTFS."""
import csv
import hashlib
import json
import os
from pathlib import Path
import requests
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "corta-research"
OUT.mkdir(exist_ok=True)
manifest = []
calibration_path=ROOT / 'data/corta_distancia/raster_calibration.csv'
expected={r['id']:r['sha256'] for r in csv.DictReader(calibration_path.open())} if calibration_path.exists() else {}
for r in csv.DictReader((ROOT / "data/corta_distancia_map_index.csv").open()):
    entry = r["source_entry_id"]
    try:
        path = OUT / (entry + ".png")
        if path.exists() and expected.get(entry)==hashlib.sha256(path.read_bytes()).hexdigest():
            body=path.read_bytes()
        else:
            res = requests.get(r["image_url"], timeout=30)
            res.raise_for_status()
            body=res.content
            path.write_bytes(body)
        with Image.open(path) as im:
            im.verify()
        with Image.open(path) as im:
            size = im.size
        manifest.append({"id": entry, "url": r["image_url"], "size": size, "sha256": hashlib.sha256(body).hexdigest()})
        print(entry, size, flush=True)
    except (requests.RequestException, OSError) as exc:
        manifest.append({"id": entry, "error": type(exc).__name__})
(OUT / "maps.json").write_text(json.dumps(manifest, indent=2))
# Covers Cúcuta, Villa del Rosario, Los Patios, Juan Frío and the international corridor.
bbox = "7.70,-72.68,8.17,-72.35"
url = (os.getenv("API_OVERPASS") or os.getenv("OVERPASS_URL") or "").rstrip("/")
if not url:
    raise SystemExit("Private Overpass not configured")
if not url.endswith("/interpreter"):
    url += "/interpreter"
headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
cid, secret = os.getenv("CF_ACCESS_CLIENT_ID"), os.getenv("CF_ACCESS_CLIENT_SECRET")
if cid and secret:
    headers.update({"CF-Access-Client-Id": cid, "CF-Access-Client-Secret": secret})
queries = {
    "roads": f'[out:json][timeout:180];way["highway"~"^(motorway|trunk|primary|secondary|tertiary|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link|residential|unclassified|living_street|service)$"]({bbox});out body geom;',
    "stops": f'[out:json][timeout:120];(nwr["highway"="bus_stop"]({bbox});nwr["public_transport"~"^(platform|stop_position|station)$"]({bbox});nwr["amenity"="bus_station"]({bbox}););out center;',
    "routes": f'[out:json][timeout:120];relation["type"="route"]["route"="bus"]({bbox});out geom;',
}
for name, query in queries.items():
    try:
        snapshot=OUT/("osm-"+name+".json")
        if os.getenv("REUSE_OSM_SNAPSHOT")=="1" and snapshot.exists():
            cached=json.loads(snapshot.read_text())
            if cached.get("remark") or not cached.get("elements"):
                raise ValueError("Invalid cached OSM snapshot")
            print("OSM",name,len(cached["elements"]),"reused private snapshot",flush=True)
            continue
        res = requests.post(url, data={"data": query}, headers=headers, timeout=(15, 240), allow_redirects=False)
        if res.status_code != 200:
            raise ValueError(f"HTTP {res.status_code}")
        data = res.json()
        if data.get("remark"):
            raise ValueError("Overpass incomplete result")
        (OUT / ("osm-" + name + ".json")).write_text(json.dumps(data, ensure_ascii=False))
        print("OSM", name, len(data.get("elements", [])), flush=True)
    except (requests.RequestException, ValueError) as exc:
        print("OSM", name, "failed", type(exc).__name__, flush=True)
        raise SystemExit("Private Overpass query failed")
if len(manifest) != 16 or any("error" in r for r in manifest):
    raise SystemExit("Incomplete raster acquisition")
