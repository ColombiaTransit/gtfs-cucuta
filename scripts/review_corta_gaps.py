"""Targeted third pass on pinned second-pass artifacts, not a GTFS exporter."""
import hashlib
import json
import math
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from shapely.geometry import LineString, Point
from shapely.ops import substring
import requests
import reconstruct_corta_distancia as base
from recover_corta_osm_corridors import Matcher, qa, key

OUT=base.OUT
PINNED={
    "raster-corridors.geojson":"c65021d0afb772e3014de09fd33704acd2cc6c8cd9c6f49e6f3758ac6333e923",
    "corridor-qa.json":"d4e24207f4e5a663054ed76f182aadc9141ac25665ca1edb6eb0ad33f9b7124a",
    "graphhopper-combined-corridors.geojson":"bd59559f7000ebe1a453d1459ab0b3fc21d1fd1273b46dfdf7aee79eb258b1cf",
    "osm-roads.json":"fef847b8ac188fdb99dfb06685be798a8bbb3ce9269c511a8ed7af6530cd0c7f",
    "osm-stops.json":"885e7b7cbea885292cb167c39f2fec25bf6e79c7da6ee16c5ef88650d79aed5e",
}

def load(name):
    raw=(OUT/name).read_bytes()
    if name in PINNED and hashlib.sha256(raw).hexdigest()!=PINNED[name]:
        raise ValueError(f"Unverified baseline {name}")
    return json.loads(raw)

def route(src, anchors, props, method):
    """Keep direction of the request, compare with original raster, never join gaps."""
    try:
        r=requests.post(base.URL,headers=base.HEADERS,json={
            "profile":"bus","points":anchors,"points_encoded":False,
            "instructions":False,"calc_points":True},timeout=(10,35),allow_redirects=False)
        if r.status_code!=200:
            return None
        p=r.json()["paths"][0]
        ll=p["points"]["coordinates"]
        snaps=p["snapped_waypoints"]["coordinates"]
        if len(ll)<2 or len(snaps)!=len(anchors):
            return None
        target=LineString(base.metric(ll))
        q=qa(src,target)
        snap=float(np.linalg.norm(base.metric(anchors)-base.metric(snaps),axis=1).max())
        end=max(Point(src.coords[0]).distance(Point(target.coords[0])),
                Point(src.coords[-1]).distance(Point(target.coords[-1])))
        limit=15 if src.length<65 else 50
        if not q["ok"] or snap>limit or end>limit or (src.length<65 and q["max_m"]>20):
            return None
        return base.feature(ll,props|q|{"method":method,"snap_max_m":round(snap,1),
          "directed_endpoint_gap_m":round(end,1),"distance_m":round(float(p["distance"]),1),
          "time_ms":int(p["time"]),"profile":"bus","status":"candidate_not_approved",
          "direction_status":"unresolved"})
    except (requests.RequestException,ValueError,TypeError,KeyError,IndexError):
        return None

def options(src,props,matcher):
    out={}
    if src.length<25:
        return out
    for direction in (1,-1):
        ref=src if direction==1 else LineString(list(src.coords)[::-1])
        pp=props|{"raster_direction":direction}
        matched=matcher.match(ref)
        f=None
        if matched is not None:
            road,ways=matched
            if qa(ref,road)["ok"]:
                f=route(ref,base.get_anchors(road),pp|{"osm_way_ids":list(dict.fromkeys(ways))},
                        "short_osm_anchors_graphhopper")
        if f is None and src.length>=65:
            f=route(ref,base.get_anchors(ref),pp,"short_raster_anchors_graphhopper")
        if f is not None:
            out[direction]=f
    return out

def gap(a,b):
    return float(np.linalg.norm(base.metric([a])[0]-base.metric([b])[0]))

def review(item,matcher):
    feature,row=item
    p=feature["properties"]
    src=LineString(base.metric(feature["geometry"]["coordinates"]))
    n=max(1,math.ceil(src.length/400))
    cuts=np.linspace(0,src.length,n+1)
    pieces=[]
    for i,(a,b) in enumerate(zip(cuts,cuts[1:]),1):
        part=substring(src,float(a),float(b))
        pp={k:p[k] for k in ("id","chain","chunk")}|{
            "part":i,"part_count":n,"source_from_m":round(float(a),3),
            "source_to_m":round(float(b),3),"source_length_m":round(part.length,3)}
        pieces.append((pp,options(part,pp,matcher)))
    # Full parent only when every part can be routed in one consistent orientation
    # and road geometry endpoints meet; no straight-line join across a gap.
    full=[]
    for direction in (1,-1):
        ordered=pieces if direction==1 else pieces[::-1]
        if not all(direction in opts for _,opts in ordered):
            continue
        fs=[opts[direction] for _,opts in ordered]
        seams=[gap(a["geometry"]["coordinates"][-1],b["geometry"]["coordinates"][0])
               for a,b in zip(fs,fs[1:])]
        if max(seams,default=0)<=5:
            coords=fs[0]["geometry"]["coordinates"][:]
            for f in fs[1:]:
                coords.extend(f["geometry"]["coordinates"][1:])
            ref=src if direction==1 else LineString(list(src.coords)[::-1])
            q=qa(ref,LineString(base.metric(coords)))
            if q["ok"]:
                full.append(base.feature(coords,p|q|{"raster_direction":direction,
                    "status":"candidate_not_approved","direction_status":"unresolved",
                    "method":"targeted_gap_review","max_seam_m":round(max(seams,default=0),2),
                    "source_length_m":round(src.length,1),"distance_m":round(sum(f["properties"]["distance_m"] for f in fs),1),
                    "time_ms":sum(f["properties"]["time_ms"] for f in fs)}))
    # Count source coverage once, even when both directions are possible.
    covered=sum(pp["source_length_m"] for pp,opts in pieces if opts)
    result={k:p[k] for k in ("id","chain","chunk")}|{
        "previous_result":row["result"],"source_length_m":row["source_length_m"],
        "covered_m":round(covered,1),"parts":n,
        "parts_routed":sum(bool(opts) for _,opts in pieces),
        "full_parent":bool(full),"full_directions":[f["properties"]["raster_direction"] for f in full],
        "unresolved_parts":[pp for pp,opts in pieces if not opts]}
    return result,[f for _,opts in pieces for f in opts.values()],full

def main():
    source=load("raster-corridors.geojson")["features"]
    original={key(p):p for p in load("corridor-qa.json")}
    accepted=load("graphhopper-combined-corridors.geojson")["features"]
    done={key(f["properties"]) for f in accepted}
    assert len(source)==428 and len(done)==279 and len(accepted)==279
    assert len(original)==428 and {key(f["properties"]) for f in source}==set(original)
    jobs=[(f,original[key(f["properties"])]) for f in source if key(f["properties"]) not in done]
    assert len(jobs)==149
    matcher=Matcher(load("osm-roads.json")["elements"])
    print("REVIEW",len(jobs),"unresolved parents",flush=True)
    results=[]; parts=[]; complete=[]
    for rid in sorted({f["properties"]["id"] for f,_ in jobs}):
        batch=[job for job in jobs if job[0]["properties"]["id"]==rid]
        with ThreadPoolExecutor(max_workers=4) as executor:
            for row,fs,full in executor.map(lambda job:review(job,matcher),batch):
                results.append(row); parts.extend(fs); complete.extend(full)
        print("REVIEWED",rid,len(batch),flush=True)
    base.save_geo("gap-review-parts.geojson",parts)
    base.save_geo("gap-review-complete-parents.geojson",complete)
    (OUT/"gap-review-results.json").write_text(json.dumps(results,indent=2))
    summary={}
    for rid in sorted({r["id"] for r in original.values()}):
        prior=sum(r["source_length_m"] for k,r in original.items() if r["id"]==rid and k in done)
        total=sum(r["source_length_m"] for r in original.values() if r["id"]==rid)
        rr=[r for r in results if r["id"]==rid]
        full=sum(r["source_length_m"] for r in rr if r["full_parent"])
        extra=sum(min(r["covered_m"],r["source_length_m"]) for r in rr)
        summary[rid]={"source_km":round(total/1000,3),"baseline_km":round(prior/1000,3),
            "additional_partial_km":round(extra/1000,3),"full_parent_extra_km":round(full/1000,3),
            "coverage_pct":round(100*(prior+extra)/total,1),
            "continuous_parent_pct":round(100*(prior+full)/total,1),
            "fully_recovered_parents":sum(r["full_parent"] for r in rr),
            "unresolved_parents":sum(not r["full_parent"] for r in rr)}
        print("GAP-QA",rid,json.dumps(summary[rid]),flush=True)
    (OUT/"gap-review-summary.json").write_text(json.dumps(summary,indent=2))
    print("GAP-TOTAL",json.dumps({"fully_recovered_parents":sum(r["full_parent"] for r in results),
          "parts_routed":sum(r["parts_routed"] for r in results),"parts":sum(r["parts"] for r in results),
          "additional_coverage_km":round(sum(min(r["covered_m"],r["source_length_m"]) for r in results)/1000,3),
          "additional_complete_parent_km":round(sum(r["source_length_m"] for r in results if r["full_parent"])/1000,3)}),flush=True)
    print("Route sequence and direction still require review; no GTFS shapes generated.")
if __name__=="__main__":
    main()
