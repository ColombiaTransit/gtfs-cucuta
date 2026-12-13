"""Preserve prior successful path; test local, directed carriageway repairs.
All outputs are engineering candidates, not verified passenger service.
"""
import hashlib
import itertools
import json
from collections import defaultdict
import numpy as np
from shapely.geometry import LineString, Point
from shapely.ops import substring
import reconstruct_corta_distancia as base
from recover_corta_osm_corridors import Matcher, qa
from review_corta_gaps import route, gap
from ordered_corta_patterns import choose, join
from repair_corta_targeted import endpoints, make_options

OUT=base.OUT
PINNED={
"ordered-reference-paths.geojson":"be007323807d9b0ad05a5b5a4e000eae8c5b46b010528ee40bec03ff7218ab41",
"ordered-pattern-fragments.geojson":"1ab2a2e3bb03d8816b797ee2090699343ccf4d0cba1856351992b12db9a7e0c5",
"ordered-pattern-results.json":"34dec44714e8a7b1f3cb445510ec293386236843d5ac38a5a39fe657f0ad182e",
"osm-roads.json":"fef847b8ac188fdb99dfb06685be798a8bbb3ce9269c511a8ed7af6530cd0c7f",
"targeted-repair-options.geojson":"73d3e5185455b204f8aaed8dcac902e5514ba02a108d093c0cc949b138d0912f",
"targeted-complete-candidates.geojson":"b49db5ca32f9862e10bf0963c7270694d81a0153eb4c9d09cb962bfb93acf0af"}
def load(name):
    raw=(OUT/name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PINNED[name]:
        raise ValueError("Source hash mismatch "+name)
    return json.loads(raw)

def end_candidates(p, matcher, direction):
    # Raster endpoint has no confirmed physical stop; consider nearby legal
    # carriageways, preserving the original endpoint within the same QA gate.
    q=Point(p); candidates=[tuple(base.inverse([p])[0])]
    for i in sorted(matcher.tree.query(q,predicate="dwithin",distance=35),key=lambda i:matcher.lines[i].distance(q)):
        line=matcher.lines[i]
        xy=line.interpolate(line.project(q)).coords[0]
        ll=tuple(base.inverse([xy])[0])
        if all(gap(ll,c)>4 for c in candidates):
            candidates.append(ll)
        if len(candidates)>=4:break
    return candidates

def repair(src,left,right,matcher,props):
    # First try prior bounded endpoint-locked algorithm. Then choose a
    # path through a sparse ordered chain of road-derived observations.
    result=make_options(src,left,right,matcher,props)
    if result:return result
    for start,end in itertools.product(left[:3],right[:3]):
        # Match the connector with already-snapped terminal vertices.
        coords=[base.metric([start])[0],*list(src.coords),base.metric([end])[0]]
        adjusted=LineString(coords)
        matched=matcher.match(adjusted)
        anchor_sets=[]
        if matched is not None and qa(src,matched[0])["ok"]:
            road=matched[0]
            for spacing in (450,250,120):
                via=base.inverse([road.interpolate(d).coords[0] for d in np.arange(spacing,road.length-40,spacing)])
                anchor_sets.append(("osm_"+str(spacing),via))
        # One central anchor can disambiguate a roundabout without imposing
        # a point on every divided roadway.
        for fraction in (.25,.5,.75):
            p=src.interpolate(fraction,normalized=True)
            indices=matcher.tree.query(p,predicate="dwithin",distance=40)
            near=sorted(indices,key=lambda i:matcher.lines[i].distance(p))[:4]
            for i in near:
                l=matcher.lines[i]
                anchor_sets.append(("single_road_via",base.inverse([l.interpolate(l.project(p)).coords[0]])))
        for method,via in anchor_sets:
            f=route(src,[list(start),*via,list(end)],props,"carriageway_"+method)
            if f and gap(start,f["geometry"]["coordinates"][0])<=5 and gap(end,f["geometry"]["coordinates"][-1])<=5:
                result.append(f)
                break
    return result

def main():
    refs=load("ordered-reference-paths.geojson")["features"]
    fragments=load("ordered-pattern-fragments.geojson")["features"]
    prior=load("ordered-pattern-results.json")
    repairs=load("targeted-repair-options.geojson")["features"]
    retained=load("targeted-complete-candidates.geojson")["features"]
    assert len(retained)==1 and retained[0]["properties"]["id"]=="CD-WEB-12"
    matcher=Matcher(load("osm-roads.json")["elements"])
    plans=[
      ("CD-WEB-08","A",[(3,6,"reuse"),(11,13,"Via Bocono / Anillo Vial Oriental"),(20,23,"Av Demetrio Mendoza / Puente San Luis"),(25,25,"reuse")]),
      ("CD-WEB-12","B",[(1,2,"Centro one-way streets"),(4,5,"Diagonal Santander / Rotonda San Mateo"),(7,7,"Autopista Internacional"),(9,9,"Autopista / Anillo Vial")])]
    new=[];all_options=[];reports=[]
    for rid,pattern,blocks in plans:
        def same(p):return (p["id"],p["pattern"],p["alternative"])==(rid,pattern,1)
        ref=next(f for f in refs if same(f["properties"]))
        old=next(r for r in prior if same(r))
        src=LineString(base.metric(ref["geometry"]["coordinates"]))
        n=old["legs"];bounds=np.linspace(0,src.length,n+1)
        existing=defaultdict(list)
        for f in fragments:
            if same(f["properties"]):existing[f["properties"]["leg"]].append(f)
        opts=[];i=1;rows=[]
        while i<=n:
            block=next((b for b in blocks if b[0]==i),None)
            if not block:
                opts.append(existing[i]);i+=1;continue
            a,b,reason=block
            part=substring(src,float(bounds[a-1]),float(bounds[b]))
            pp={"id":rid,"pattern":pattern,"alternative":1,"leg_from":a,"leg_to":b,"reason":reason}
            if reason=="reuse":
                rr=[f for f in repairs if same(f["properties"]) and f["properties"]["leg_from"]==a and f["properties"]["leg_to"]==b]
            else:
                left=endpoints(existing[a-1],False) if a>1 else end_candidates(part.coords[0],matcher,1)
                right=endpoints(existing[b+1],True) if b<n else end_candidates(part.coords[-1],matcher,-1)
                rr=repair(part,left,right,matcher,pp) if left and right else []
            opts.append(rr);all_options.extend(rr)
            rows.append({"from":a,"to":b,"reason":reason,"options":len(rr)})
            print("BLOCK",rid,pattern,a,b,"options",len(rr),flush=True)
            i=b+1
        selected=choose(opts)
        result={"id":rid,"pattern":pattern,"alternative":1,"blocks":rows,"complete":False,
                "reference_km":round(src.length/1000,3),"unaffected_legs":n-sum(b-a+1 for a,b,_ in blocks)}
        if selected:
            joined=join(selected)
            if joined:
                coords,seam=joined;q=qa(src,LineString(base.metric(coords)))
                result.update(qa=q,max_seam_m=round(seam,2))
                if q["ok"]:
                    result.update(complete=True,distance_m=round(sum(f["properties"]["distance_m"] for f in selected),1),
                                  time_ms=sum(f["properties"]["time_ms"] for f in selected))
                    new.append(base.feature(coords,result|{"status":"ordered_candidate_not_service_verified","source":"operator raster / private GraphHopper / OpenStreetMap contributors"}))
        if not result["complete"]:result["blocker"]="unrouted block or incompatible seams or full path QA"
        reports.append(result)
        print("CARRIAGEWAY",json.dumps(result),flush=True)
    base.save_geo("carriageway-repair-options.geojson",all_options)
    base.save_geo("carriageway-complete-candidates.geojson",retained+new)
    (OUT/"carriageway-results.json").write_text(json.dumps(reports,indent=2))
    print("CARRIAGEWAY-TOTAL",len(new),"new complete;",len(retained),"prior candidate retained",flush=True)
if __name__=="__main__":
    main()
