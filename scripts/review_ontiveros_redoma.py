"""Test corrected historical junction identification; never approve current service."""
import base64, hashlib, json
from pathlib import Path
import numpy as np
from shapely.geometry import LineString, Point
import reconstruct_corta_distancia as base
import reconstruct_ontiveros_2006 as old
import reconstruct_osm_relations as rec

ARCH=base.ROOT/"data/ontiveros/review"
OUT=base.ROOT/"ontiveros-redoma-review"
OUT.mkdir(exist_ok=True)
PINS={"anchor-evidence.json":"e24e59bc4267ed7c609010552825e2e25e3ed467a024e7270fa08ec7247becb2",
"historical-route-candidates.geojson":"5e070f5be51683b81c2b1fa86b0ff2df29635cfcb82849b9cdff967ce5571c92",
"route-review.json":"57185e63a4353c86b90d2102c97e4fef8f4ee227d70d5943970736089e542836"}
def load(name):
    raw=(ARCH/name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PINS[name]:raise ValueError("Archived source changed "+name)
    return json.loads(raw)
# 2007 bridge replaced the intersection of old Avenida Aeropuerto (Av 7)
# and Libertadores, not the current roundabout near the passenger terminal.
# https://laopinion.co/cucuta/desarrollo-urbanistico-de-cucuta-despues-de-los-anos-80
# Current directed ramp geometry (pinned private Overpass).
WAYS={"redoma_out":69314544,"redoma_return":69314545,"redoma_return_south":1045113785}
def wayline(roads,wid):
    w=next(w for w in roads if w["id"]==wid)
    assert w["tags"].get("oneway")=="yes"
    return LineString(base.metric([[p["lon"],p["lat"]] for p in w["geometry"]]))
def check_way(ll,roads,wid):
    src=wayline(roads,wid);line=LineString(base.metric(ll))
    obs=[src.interpolate(d) for d in np.linspace(.1*src.length,.9*src.length,15)]
    dev=max(p.distance(line) for p in obs)
    prog=[line.project(p) for p in obs]
    ok=dev<=15 and prog[-1]>prog[0] and all(b>=a-2 for a,b in zip(prog,prog[1:]))
    return {"osm_way":wid,"max_deviation_m":round(dev,1),"forward":bool(ok)}
def main():
    roads=old.load_roads();anchors=load("anchor-evidence.json")
    for key,wid in WAYS.items():
        l=wayline(roads,wid)
        ll=base.inverse([l.interpolate(.5,normalized=True).coords[0]])[0]
        anchors[key]={"label":"Modern ramp at historical Redoma Aeropuerto / Libertadores interchange","coordinates":ll,
            "projection_m":0,"osm_way":wid,"status":"historical_junction_interpretation_not_stop"}
    prior=load("historical-route-candidates.geojson")["features"]
    rows=load("route-review.json")
    new=[];trials=[]
    for row in rows:
        n=row["route"]
        if n not in (1,3,5,8):
            new.extend(f for f in prior if f["properties"]["route"]==n)
            continue
        row["previous_roundtrip_km"]=row.get("computed_roundtrip_km")
        row["junction_interpretation"]="historical Avenida Aeropuerto / Libertadores intersection, modern El Salado interchange"
        paths=old.plans(n)
        candidates={}
        for label,keys in zip(("outbound","return"),paths):
            if label=="outbound":
                # Ramp joins Libertadores eastbound AFTER the old lib via.
                i=keys.index("air_n")
                kk=keys[:i]+["redoma_out"]+keys[keys.index("market"):]
                ww=[WAYS["redoma_out"]]
            else:
                kk=["market","redoma_return","redoma_return_south"]+keys[keys.index("terminal"):]
                ww=[WAYS["redoma_return"],WAYS["redoma_return_south"]]
            ll,m=old.route_direction(kk,anchors,roads,label)
            if ll:
                checks=[check_way(ll,roads,wid) for wid in ww]
                m["interchange_checks"]=checks
                m["interchange_ok"]=all(x["forward"] for x in checks)
                m["passed_anchor_checks"]=bool(m["passed_anchor_checks"] and m["interchange_ok"])
            trials.append({"route":n,"direction":label,**m})
            if ll and m["passed_anchor_checks"]:
                candidates[label]=(ll,m)
        if len(candidates)==2:
            total=sum(m["distance_m"] for ll,m in candidates.values())/1000
            row["computed_roundtrip_km"]=round(total,3)
            row["length_ratio"]=round(total/row["source_km"],3)
            row["roundtrip_length_within_20pct"]=bool(.80<=row["length_ratio"]<=1.20)
            row["geometry_review_required"]=not row["roundtrip_length_within_20pct"]
            row["both_anchor_checks"]=True
            row["junction_correction_accepted"]=True
            for label,(ll,m) in candidates.items():
                row[label]=m
                new.append(base.feature(ll,{"route":n,"direction":label,"origin":row["origin"],"destination":row["destination"],
                   **m,"service_verified":False,"status":"anchor_checked_historical_candidate",
                   "source_url":old.HISTORICAL_URL,"junction_source":"https://laopinion.co/cucuta/desarrollo-urbanistico-de-cucuta-despues-de-los-anos-80"}))
        else:
            row["junction_correction_accepted"]=False
            row["geometry_review_required"]=True
            new.extend(f for f in prior if f["properties"]["route"]==n)
        print("REDOMA-RESULT",json.dumps({k:v for k,v in row.items() if k not in ("outbound","return")},ensure_ascii=False),flush=True)
    assert len(new)==16
    (OUT/"historical-route-candidates.geojson").write_text(json.dumps({"type":"FeatureCollection","attribution":"© OpenStreetMap contributors (ODbL); AMC Resolution 128 (2006)","features":new},ensure_ascii=False,separators=(",",":"))+"\n")
    for name,obj in [("route-review.json",rows),("anchor-evidence.json",anchors),("interchange-trials.json",trials)]:
        (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n")
    print("REDOMA-TOTAL",json.dumps({"accepted_corrections":sum(r.get("junction_correction_accepted",False) for r in rows),"within_20pct":sum(r.get("roundtrip_length_within_20pct",False) for r in rows),"routes":len(rows)}),flush=True)
    for p in sorted(OUT.iterdir()):
        raw=p.read_bytes();s=base64.b64encode(raw).decode();parts=[s[i:i+6000] for i in range(0,len(s),6000)]
        print("REDOMA-MANIFEST",json.dumps({"file":p.name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"parts":len(parts)}))
        for i,chunk in enumerate(parts):print("REDOMA-PART",p.name,i,chunk)
if __name__=="__main__":main()
