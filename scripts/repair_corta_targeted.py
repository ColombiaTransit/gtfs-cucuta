"""Targeted endpoint-locked repairs of two directed route hypotheses.
A complete engineering candidate is not confirmation of scheduled service.
"""
import json, hashlib, itertools, math
from collections import defaultdict
import numpy as np
from shapely.geometry import LineString, Point
from shapely.ops import substring
import reconstruct_corta_distancia as base
from recover_corta_osm_corridors import Matcher, qa
from review_corta_gaps import route, gap
from ordered_corta_patterns import choose, join

OUT=base.OUT
PINNED={
"ordered-reference-paths.geojson":"be007323807d9b0ad05a5b5a4e000eae8c5b46b010528ee40bec03ff7218ab41",
"ordered-pattern-fragments.geojson":"1ab2a2e3bb03d8816b797ee2090699343ccf4d0cba1856351992b12db9a7e0c5",
"ordered-pattern-results.json":"34dec44714e8a7b1f3cb445510ec293386236843d5ac38a5a39fe657f0ad182e",
"osm-roads.json":"fef847b8ac188fdb99dfb06685be798a8bbb3ce9269c511a8ed7af6530cd0c7f"}
PLANS={
"CD-WEB-12":[(4,5,"seam 4/5"),(9,9,"Diagonal Santander")],
"CD-WEB-08":[(3,6,"seams 3/4 and 5/6"),(12,12,"Via Bocono / Anillo Vial Oriental"),(21,22,"seam 21/22"),(25,25,"Diagonal Santander")]}
def load(name):
    raw=(OUT/name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PINNED[name]:
        raise ValueError("Source hash mismatch "+name)
    return json.loads(raw)
def endpoints(features,first):
    return list(dict.fromkeys(tuple(f["geometry"]["coordinates"][0 if first else -1]) for f in features))
def make_options(src, left, right, matcher, props):
    found=[]
    # Endpoints are locked to already routed adjoining fragments.
    # Diagonal Santander and roundabout interiors can snap to wrong carriageways:
    # try endpoint-only and progressively constrained road-derived vias.
    match=matcher.match(src)
    interior=[]
    if match is not None and qa(src,match[0])["ok"]:
        interior.append(("osm",base.get_anchors(match[0])[1:-1]))
    for spacing in (350,180,90):
        interior.append((str(spacing),base.inverse([src.interpolate(d).coords[0] for d in np.arange(spacing,src.length-35,spacing)])))
    interior.insert(0,("endpoints",[]))
    for start,end in itertools.product(left,right):
        for kind,via in interior:
            points=[list(start),*via,list(end)]
            f=route(src,points,props,"locked_"+kind)
            if f is None:continue
            coords=f["geometry"]["coordinates"]
            if gap(start,coords[0])>5 or gap(end,coords[-1])>5:continue
            if not any(x["geometry"]==f["geometry"] for x in found):found.append(f)
            # One valid alternative per endpoint pair suffices for seam selection.
            break
    return found
def main():
    refs=load("ordered-reference-paths.geojson")["features"]
    fragments=load("ordered-pattern-fragments.geojson")["features"]
    prior=load("ordered-pattern-results.json")
    matcher=Matcher(load("osm-roads.json")["elements"])
    output=[];repairs=[];reports=[]
    for rid,blocks in PLANS.items():
        def same(p):return (p["id"],p["pattern"],p["alternative"])==(rid,"A",1)
        ref=next(f for f in refs if same(f["properties"]))
        old=next(r for r in prior if same(r))
        src=LineString(base.metric(ref["geometry"]["coordinates"]))
        n=old["legs"];bounds=np.linspace(0,src.length,n+1)
        existing=defaultdict(list)
        for f in fragments:
            if same(f["properties"]):existing[f["properties"]["leg"]].append(f)
        assert [i for i in range(1,n+1) if not existing[i]]==old["failed_legs"]
        opts=[];i=1;blockreports=[]
        while i<=n:
            block=next((b for b in blocks if b[0]==i),None)
            if not block:
                opts.append(existing[i]);i+=1;continue
            a,b,reason=block
            part=substring(src,float(bounds[a-1]),float(bounds[b]))
            left=endpoints(existing[a-1],False);right=endpoints(existing[b+1],True)
            assert left and right
            props={"id":rid,"pattern":"A","alternative":1,"leg_from":a,"leg_to":b,"reason":reason}
            rr=make_options(part,left,right,matcher,props)
            repairs.extend(rr);opts.append(rr)
            blockreports.append({"from":a,"to":b,"reason":reason,"options":len(rr)})
            i=b+1
        selected=choose(opts)
        result={"id":rid,"pattern":"A","alternative":1,"blocks":blockreports,"complete":False,
                "reference_km":round(src.length/1000,3),"unaffected_legs":n-sum(b-a+1 for a,b,_ in blocks)}
        if selected:
            joined=join(selected)
            if joined:
                coords,seam=joined;q=qa(src,LineString(base.metric(coords)))
                result.update(qa=q,max_seam_m=round(seam,2))
                if q["ok"]:
                    result.update(complete=True,distance_m=round(sum(f["properties"]["distance_m"] for f in selected),1),
                                  time_ms=sum(f["properties"]["time_ms"] for f in selected))
                    output.append(base.feature(coords,result|{"status":"ordered_candidate_not_service_verified",
                                  "source":"operator raster / private GraphHopper / OpenStreetMap contributors"}))
        if not result["complete"]:result["blocker"]="unrouted block or incompatible seams or full path QA"
        reports.append(result)
        print("TARGETED",json.dumps(result),flush=True)
    base.save_geo("targeted-repair-options.geojson",repairs)
    base.save_geo("targeted-complete-candidates.geojson",output)
    (OUT/"targeted-repair-results.json").write_text(json.dumps(reports,indent=2))
    print("TARGETED-TOTAL",len(output),"complete of",len(PLANS),"directed hypotheses",flush=True)
if __name__=="__main__":main()
