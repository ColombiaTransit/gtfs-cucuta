"""Convert operator raster strokes to *research* corridor candidates, not GTFS trips.
A colored union has no arrow/sequence evidence; branches stay separate.
"""
import csv
import hashlib
import json
import math
import os
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np
import requests
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point
from skimage.morphology import skeletonize

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"corta-research"
S=2**21/360
M0=math.degrees(math.asinh(math.tan(math.radians(8.17))))
METRES=np.array([111195*math.cos(math.radians(8)),111195])
LONLAT0=np.array([-72.68,8.17])
URL=os.getenv("GRAPHHOPPER_URL","").rstrip("/")
if not URL:
    raise SystemExit("Private GraphHopper URL missing")
if not URL.endswith("/route"):
    URL+="/route"
MATCH_URL=URL.removesuffix("/route")+"/match"
MATCH_ENABLED=False
HEADERS={"User-Agent":"Mozilla/5.0","Accept":"application/json","Content-Type":"application/json"}
cid,secret=os.getenv("CF_ACCESS_CLIENT_ID"),os.getenv("CF_ACCESS_CLIENT_SECRET")
if cid and secret:
    HEADERS.update({"CF-Access-Client-Id":cid,"CF-Access-Client-Secret":secret})

def metric(coords):
    return (np.asarray(coords)-LONLAT0)*METRES

def inverse(coords):
    return (np.asarray(coords)/METRES+LONLAT0).tolist()

def pixel_ll(p,c):
    x,y=p
    return [-72.68+(float(c["x"])+x*float(c["factor"]))/S,
            math.degrees(math.atan(math.sinh(math.radians(M0-(float(c["y"])+y*float(c["factor"]))/S))))]

def line_samples(line,interval=10):
    if line.length==0:
        return np.asarray([line.coords[0]])
    return np.array([line.interpolate(s).coords[0] for s in np.linspace(0,line.length,max(2,math.ceil(line.length/interval)+1))])

def feature(coords,props):
    return {"type":"Feature","properties":props,"geometry":{"type":"LineString","coordinates":coords}}

def save_geo(name,features):
    (OUT/name).write_text(json.dumps({"type":"FeatureCollection","features":features},ensure_ascii=False))

def trace(c):
    entry=c["id"]
    path=OUT/(entry+".png")
    if hashlib.sha256(path.read_bytes()).hexdigest()!=c["sha256"]:
        raise ValueError(f"{entry}: raster changed; recalibration required")
    im=cv2.imread(str(path))
    if (im.shape[1],im.shape[0])!=(int(c["width"]),int(c["height"])):
        raise ValueError(f"{entry}: raster dimensions changed")
    rgb=np.array([int(c[k]) for k in ("b","g","r")])
    mask=(np.max(np.abs(im.astype("int16")-rgb),axis=2)<=4).astype("uint8")
    n,labels,stats,_=cv2.connectedComponentsWithStats(mask,8)
    mask=np.isin(labels,np.where((stats[:,4]>=15)&(np.arange(n)>0))[0]).astype("uint8")
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    sk=skeletonize(mask)
    pts={(int(x),int(y)) for y,x in zip(*np.where(sk))}
    graph={p:set() for p in pts}
    for x,y in pts:
        for dx,dy in [(1,0),(0,1),(1,1),(1,-1)]:
            q=x+dx,y+dy
            if q in pts and not(dx and dy and ((x+dx,y) in pts or (x,y+dy) in pts)):
                graph[(x,y)].add(q)
                graph[q].add((x,y))
    used=set()
    chains=[]
    def walk(p,q):
        chain=[p,q]
        used.add(frozenset((p,q)))
        while len(graph[q])==2:
            r=next(iter(graph[q]-{p}))
            edge=frozenset((q,r))
            if edge in used:
                break
            used.add(edge)
            chain.append(r)
            p,q=q,r
        return chain
    for p in sorted(graph):
        if len(graph[p])!=2:
            for q in sorted(graph[p]):
                if frozenset((p,q)) not in used:
                    chains.append(walk(p,q))
    for p in sorted(graph):
        for q in sorted(graph[p]):
            if frozenset((p,q)) not in used:
                chains.append(walk(p,q))
    return chains,{"color_pixels":int(mask.sum()),"skeleton_pixels":len(pts),
        "endpoints":sum(len(v)==1 for v in graph.values()),
        "junctions":sum(len(v)>2 for v in graph.values()),
        "edge_touch":any(x<=2 or y<=2 or x>=im.shape[1]-3 or y>=im.shape[0]-3 for x,y in pts)}

def split_line(coords):
    p=metric(coords)
    cum=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    cuts=[0]
    for i in range(1,len(p)-1):
        if cum[i]-cum[cuts[-1]]>=1600:
            cuts.append(i)
    cuts.append(len(p)-1)
    return [coords[a:b+1] for a,b in zip(cuts,cuts[1:])]

def get_anchors(src):
    # 10-18 m simplification retains visible bends, with additional 250 m anchors.
    simple=src.simplify(12,preserve_topology=False)
    ds=sorted({0.0,src.length,*np.arange(250,src.length,250).tolist(),
               *[src.project(Point(p)) for p in simple.coords]})
    keep=[0.0]
    for d in ds[1:-1]:
        if d-keep[-1]>=45 and src.length-d>=45:
            keep.append(d)
    keep.append(src.length)
    return inverse([src.interpolate(d).coords[0] for d in keep])

def map_match(src, reverse=False):
    points=inverse(line_samples(src,35))
    if reverse:
        points=points[::-1]
    # The GPX represents digitized raster observations, NOT measured GPS.
    gpx='<?xml version="1.0" encoding="UTF-8"?><gpx version="1.1" creator="ColombiaTransit raster digitization" xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>'+''.join(
        f'<trkpt lat="{lat:.7f}" lon="{lon:.7f}"/>' for lon,lat in points)+'</trkseg></trk></gpx>'
    headers=HEADERS|{"Content-Type":"application/gpx+xml"}
    r=requests.post(MATCH_URL,params={"profile":"bus","type":"json","gps_accuracy":30,
        "points_encoded":"false","instructions":"false"},headers=headers,data=gpx.encode(),
        timeout=(10,45),allow_redirects=False)
    if r.status_code!=200:
        return r.status_code,None
    return 200,r.json()["paths"][0]

def match_candidate(src,props):
    a=line_samples(src)
    for reverse in (False,True):
        try:
            status,path=map_match(src,reverse)
            if status!=200:
                continue
            line=path["points"]["coordinates"]
            if len(line)<2:
                continue
            target=LineString(metric(line))
            b=line_samples(target)
            ab=cKDTree(b).query(a)[0]; ba=cKDTree(a).query(b)[0]
            p95=float(max(np.percentile(ab,95),np.percentile(ba,95)))
            maxdev=float(max(ab.max(),ba.max()))
            end=float(max(np.linalg.norm(a[0]-b[-1 if reverse else 0]),np.linalg.norm(a[-1]-b[0 if reverse else -1])))
            ratio=target.length/src.length
            if end<=50 and p95<=50 and maxdev<=100 and .72<=ratio<=1.30:
                m=props|{"result":"accepted_corridor","method":"graphhopper_map_match","reversed_request":reverse,
                    "snap_max_m":round(end,1),"p95_m":round(p95,1),"max_m":round(maxdev,1),
                    "length_ratio":round(ratio,3),"distance_m":round(float(path["distance"]),1),"time_ms":int(path["time"])}
                return m,feature(line,m)
        except (requests.RequestException,ValueError,KeyError,IndexError,TypeError):
            continue
    return None

def route_chunk(task):
    entry,chain,chunk,coords=task
    props={"id":entry,"chain":chain,"chunk":chunk,"source":"operator raster / OSM",
           "status":"candidate_not_approved","profile":"bus","direction_status":"unresolved"}
    src=LineString(metric(coords))
    props["source_length_m"]=round(src.length,1)
    if src.length<65:
        return props|{"result":"short_junction_fragment"},None
    anchors=get_anchors(src)
    if len(anchors)>45:
        return props|{"result":"too_many_anchors"},None
    a=line_samples(src)
    best=None
    for reverse in (False,True):
        points=anchors[::-1] if reverse else anchors
        try:
            r=requests.post(URL,headers=HEADERS,json={"profile":"bus","points":points,
                "points_encoded":False,"instructions":False,"calc_points":True},
                timeout=(10,45),allow_redirects=False)
            if r.status_code!=200:
                result={"result":f"http_{r.status_code}","reversed_request":reverse}
                if best is None:
                    best=result
                continue
            path=r.json()["paths"][0]
            line=path["points"]["coordinates"]
            snaps=path["snapped_waypoints"]["coordinates"]
            if len(line)<2 or len(snaps)!=len(points):
                raise ValueError("Invalid response")
            target=LineString(metric(line))
            b=line_samples(target)
            ab=cKDTree(b).query(a)[0]
            ba=cKDTree(a).query(b)[0]
            snap=float(np.linalg.norm(metric(points)-metric(snaps),axis=1).max())
            p95=float(max(np.percentile(ab,95),np.percentile(ba,95)))
            maxdev=float(max(ab.max(),ba.max()))
            ratio=target.length/src.length
            ok=snap<=50 and p95<=50 and maxdev<=100 and .72<=ratio<=1.30
            result={"result":"accepted_corridor" if ok else "geometry_mismatch","reversed_request":reverse,
                "snap_max_m":round(snap,1),"p95_m":round(p95,1),"max_m":round(maxdev,1),
                "length_ratio":round(ratio,3),"distance_m":round(float(path["distance"]),1),
                "time_ms":int(path["time"]),"anchor_count":len(points)}
            if ok:
                return props|result,feature(line,props|result)
            if best is None or best.get("p95_m",9999)>p95:
                best=result
        except (requests.RequestException,ValueError,KeyError,IndexError,TypeError) as exc:
            if best is None:
                best={"result":type(exc).__name__}
    if MATCH_ENABLED:
        matched=match_candidate(src,props)
        if matched:
            return matched
    return props|(best or {"result":"unknown_failure"}),None

def main():
    global MATCH_ENABLED
    source=[];tasks=[];summary={};accepted=[];metrics=[]
    for c in csv.DictReader((ROOT/"data/corta_distancia/raster_calibration.csv").open()):
        entry=c["id"]
        chains,stats=trace(c)
        summary[entry]=stats|{"chains":len(chains),"alignment_score":float(c["alignment_score"])}
        for j,chain in enumerate(chains,1):
            coords=[pixel_ll(p,c) for p in chain]
            for k,chunk in enumerate(split_line(coords),1):
                source.append(feature(chunk,{"id":entry,"chain":j,"chunk":k,"status":"raster_centerline_not_approved"}))
                tasks.append((entry,j,k,chunk))
    save_geo("raster-corridors.geojson",source)
    print("Raster corridor chunks",len(tasks),flush=True)
    probe=next(LineString(metric(t[3])) for t in tasks if LineString(metric(t[3])).length>1000)
    try:
        status,path=map_match(probe)
        MATCH_ENABLED=status==200
        print("Private map matching probe:",status,"enabled",MATCH_ENABLED,flush=True)
    except (requests.RequestException,ValueError,KeyError,IndexError,TypeError) as exc:
        print("Private map matching probe failed",type(exc).__name__,flush=True)
    # Limited concurrency; no public fallback and no credentials in logs.
    with ThreadPoolExecutor(max_workers=4) as executor:
        for m,f in executor.map(route_chunk,tasks):
            metrics.append(m)
            if f:
                accepted.append(f)
    save_geo("graphhopper-corridors.geojson",accepted)
    (OUT/"corridor-qa.json").write_text(json.dumps(metrics,indent=2))
    stop_data=json.loads((OUT/"osm-stops.json").read_text())["elements"]
    stop_hits=[]
    by_entry=defaultdict(list)
    for f in accepted:
        by_entry[f["properties"]["id"]].append(LineString(metric(f["geometry"]["coordinates"])))
    for stop in stop_data:
        tags=stop.get("tags",{})
        if not (tags.get("bus")=="yes" or tags.get("highway")=="bus_stop" or tags.get("amenity")=="bus_station"):
            continue
        p=stop.get("center",stop)
        if "lon" not in p or "lat" not in p:
            continue
        xy=Point(metric([[p["lon"],p["lat"]]])[0])
        for entry,lines in by_entry.items():
            d=min(xy.distance(line) for line in lines)
            if d<=35:
                stop_hits.append({"id":entry,"osm_id":f'{stop["type"]}/{stop["id"]}',"name":tags.get("name",""),
                                  "lon":p["lon"],"lat":p["lat"],"distance_m":round(d,1),
                                  "status":"proximity_only_not_verified_boarding"})
    (OUT/"stop-candidates.json").write_text(json.dumps(stop_hits,ensure_ascii=False,indent=2))
    for entry,stats in summary.items():
        rows=[m for m in metrics if m["id"]==entry]
        total=sum(m["source_length_m"] for m in rows)
        good=sum(m["source_length_m"] for m in rows if m["result"]=="accepted_corridor")
        stats.update(chunks=len(rows),accepted=sum(m["result"]=="accepted_corridor" for m in rows),
                     source_km=round(total/1000,2),accepted_km=round(good/1000,2),
                     coverage_pct=round(100*good/total,1) if total else 0,
                     stop_candidates=sum(r["id"]==entry for r in stop_hits))
        print(entry,json.dumps(stats),flush=True)
    (OUT/"raster-summary.json").write_text(json.dumps(summary,indent=2))
    print("Accepted candidate chunks",len(accepted),"of",len(tasks),"; stop proximity matches",len(stop_hits))
    print("No directional GTFS shapes or scheduled trips produced; review junctions and failures.")
    if not accepted:
        raise SystemExit("No acceptable private bus routing candidates")
if __name__=="__main__":
    main()
