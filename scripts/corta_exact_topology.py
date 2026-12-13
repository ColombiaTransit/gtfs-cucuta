"""Recover real OSM node IDs, not inferred coordinate intersections.

The saved road snapshot was fetched with 'out tags geom', so shared OSM node
IDs are absent. Request original ways in bounded batches from the organization's
private Overpass, and retain only exact geometry matches. No public fallback.
"""
import hashlib
import json
import os
import time
from collections import Counter
import requests
import numpy as np
from shapely.geometry import LineString
from shapely.strtree import STRtree
from shapely.ops import unary_union
import reconstruct_corta_distancia as base
from final_corta_corridor_inventory import load,features,coords

OUT=base.OUT
ROADS_HASH="fef847b8ac188fdb99dfb06685be798a8bbb3ce9269c511a8ed7af6530cd0c7f"
def main():
    raw=(OUT/"osm-roads.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=ROADS_HASH:raise ValueError("Pinned road snapshot changed")
    roads=json.loads(raw)["elements"]
    maps=unary_union([coords(f) for f in features("raster-corridors.geojson") if f["properties"]["id"]!="CD-WEB-07"]+
        [coords(f) for f in features("acacios-recalibrated-corridors.geojson")])
    lines=[LineString(base.metric([[p["lon"],p["lat"]] for p in w["geometry"]])) for w in roads]
    tree=STRtree(lines)
    keep=sorted(set(int(i) for i in tree.query(maps,predicate="dwithin",distance=500)))
    wanted={roads[i]["id"]:roads[i] for i in keep}
    print("TOPOLOGY-REQUEST",len(wanted),"ways within 500 m of the raster corridors",flush=True)
    url=os.getenv("API_OVERPASS","").rstrip("/")
    if not url:raise SystemExit("Private Overpass not configured")
    if not url.endswith("/interpreter"):url+="/interpreter"
    headers={"User-Agent":"Mozilla/5.0","Accept":"application/json","Content-Type":"application/x-www-form-urlencoded"}
    cid,sec=os.getenv("CF_ACCESS_CLIENT_ID"),os.getenv("CF_ACCESS_CLIENT_SECRET")
    if cid and sec:headers.update({"CF-Access-Client-Id":cid,"CF-Access-Client-Secret":sec})
    ids=sorted(wanted);verified={};failures=[];changed=[];missing=[]
    session=requests.Session()
    for pos in range(0,len(ids),500):
        batch=ids[pos:pos+500]
        q="[out:json][timeout:60];way(id:"+",".join(map(str,batch))+");out body geom;"
        answer=None
        for retry in range(2):
            try:
                r=session.post(url,data={"data":q},headers=headers,timeout=(15,100),allow_redirects=False)
                if r.status_code==200:
                    j=r.json()
                    if not j.get("remark") and isinstance(j.get("elements"),list):
                        answer=j["elements"];break
                failures.append({"batch":pos//500+1,"http":r.status_code})
            except (requests.RequestException,ValueError) as e:
                failures.append({"batch":pos//500+1,"error":type(e).__name__})
        if answer is None:
            missing.extend(batch)
            print("TOPOLOGY-BATCH",pos//500+1,"unavailable",flush=True)
            continue
        by={w["id"]:w for w in answer if w.get("type")=="way"}
        before=len(verified)
        for wid in batch:
            w=by.get(wid);old=wanted[wid]
            if not w or len(w.get("nodes",[]))!=len(old["geometry"]):
                missing.append(wid);continue
            if w.get("geometry")!=old["geometry"]:
                changed.append(wid);continue
            # Keep current access and one-way tags only when exact geometry matches.
            verified[wid]=old|{"nodes":w["nodes"],"tags":w.get("tags",old["tags"])}
        print("TOPOLOGY-BATCH",pos//500+1,len(verified)-before,"verified",flush=True)
    result={"requested_ways":len(wanted),"verified_ways":len(verified),"missing_ways":len(missing),"changed_ways":len(changed),
            "coverage_pct":round(100*len(verified)/len(wanted),2),"failures":failures,"missing_ids":missing,"changed_ids":changed,
            "source":"private Overpass way body geom; exact source geometry comparison"}
    (OUT/"osm-exact-topology.json").write_text(json.dumps({"elements":list(verified.values())},separators=(",",":")))
    (OUT/"exact-topology-report.json").write_text(json.dumps(result,indent=2))
    print("TOPOLOGY-TOTAL",json.dumps({k:v for k,v in result.items() if k not in ("failures","missing_ids","changed_ids")}),flush=True)
    # Test graph coverage using actual map endpoints and report only snaps.
    probes=[
        ("Colombia",[-72.508230861,7.895169503],[-72.507644450,7.895453487]),
        ("San Antonio",[-72.435496888,7.826368765],[-72.436564833,7.825345855]),
        ("San Antonio south",[-72.4410708,7.8138669],[-72.4475078,7.8175869])]
    results=[]
    for label,a,b in probes:
        try:
            r=requests.post(base.URL,headers=base.HEADERS,json={"profile":"bus","points":[a,b],"points_encoded":False,"instructions":False},timeout=(10,45),allow_redirects=False)
            row={"area":label,"http":r.status_code}
            if r.status_code==200:
                path=r.json()["paths"][0]
                snaps=path["snapped_waypoints"]["coordinates"]
                row.update({"snaps":snaps,"snap_m":np.linalg.norm(base.metric([a,b])-base.metric(snaps),axis=1).round(1).tolist(),
                            "distance_m":path.get("distance")})
        except (requests.RequestException,ValueError,TypeError,KeyError,IndexError) as e:row={"area":label,"error":type(e).__name__}
        results.append(row)
        print("BORDER-PROBE",json.dumps(row),flush=True)
    (OUT/"border-router-probes.json").write_text(json.dumps(results,indent=2))
if __name__=="__main__":main()
