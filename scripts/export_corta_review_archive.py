"""Prepare persistent editor-review data from the final research artifact."""
import csv, json, hashlib, base64
from pathlib import Path
from collections import defaultdict, Counter

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"corta-research"
DEST=ROOT/"corta-archive"
DEST.mkdir(exist_ok=True)
def load(name):return json.loads((OUT/name).read_text())
def fs(name):return load(name)["features"]

def main():
    service={r["source_entry_id"]:r for r in csv.DictReader((ROOT/"data/corta_distancia_services.csv").open())}
    maps={r["id"]:r for r in load("maps.json")}
    src=defaultdict(list)
    for f in fs("raster-corridors.geojson"):
        if f["properties"]["id"]!="CD-WEB-07":src[f["properties"]["id"]].append(f)
    src["CD-WEB-07"]=fs("acacios-recalibrated-corridors.geojson")
    refs=defaultdict(list)
    for name in ("ordered-reference-paths.geojson","remaining-reference-paths.geojson","acacios-reference-paths.geojson"):
        for f in fs(name):refs[f["properties"]["id"]].append(f)
    current=defaultdict(list)
    for name,status in [("topology-strict-candidates.geojson","strict_geometry_candidate"),("topology-editor-candidates.geojson","review_required"),("topology-rejected-candidates.geojson","rejected"),("topology-osm-border-candidates.geojson","osm_only_unverified")]:
        for f in fs(name):
            p=f["properties"]
            current[p["id"]].append({"type":"Feature","properties":p|{"archive_class":status,"service_verified":False},
                                     "geometry":f["geometry"]})
    assert len(service)==16 and set(service)==set(src)==set(refs)==set(current)
    rows=[]
    for rid in sorted(service):
        fset=[]
        for f in src[rid]:
            fset.append({"type":"Feature","properties":f["properties"]|{"archive_class":"raster_corridor_reference"},"geometry":f["geometry"]})
        for f in refs[rid]:
            fset.append({"type":"Feature","properties":f["properties"]|{"archive_class":"ordered_raster_hypothesis"},"geometry":f["geometry"]})
        for f in current[rid]:
            fset.append(f)
            p=f["properties"]
            rows.append({"id":rid,"pattern":p.get("pattern"),"class":p["archive_class"],
                "distance_m":p.get("distance_m"),"time_ms":p.get("time_ms"),"p95_m":p.get("p95_m"),
                "max_m":p.get("max_m"),"reference_coverage_50m_pct":p.get("reference_coverage_50m_pct"),
                "source_url":maps[rid]["url"],"source_sha256":maps[rid]["sha256"],"service_verified":False})
        obj={"type":"FeatureCollection","source_service":service[rid],"source_map":maps[rid],
             "attribution":"Source raster: Corta Distancia. Derived road data: OpenStreetMap contributors (https://www.openstreetmap.org/copyright).",
             "features":fset}
        (DEST/(rid+".geojson")).write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n")
    (DEST/"inventory.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
    fields=list(rows[0])
    with (DEST/"inventory.csv").open("w") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    for name in ("exact-topology-report.json","border-router-probes.json","topology-final-inventory.json"):
        (DEST/name).write_bytes((OUT/name).read_bytes())
    # Emit bounded chunks so a maintainer can persist the exact output via
    # GitHub's contents API without changing CI write permissions.
    for p in sorted(DEST.iterdir()):
        raw=p.read_bytes()
        encoded=base64.b64encode(raw).decode("ascii")
        parts=[encoded[i:i+6000] for i in range(0,len(encoded),6000)]
        print("ARCHIVE-MANIFEST",json.dumps({"file":p.name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"parts":len(parts)}))
        for i,chunk in enumerate(parts):print("ARCHIVE-PART",p.name,i,chunk)
    print("ARCHIVE-TOTAL",len(service),"maps",dict(Counter(r["class"] for r in rows)),flush=True)
if __name__=="__main__":main()
