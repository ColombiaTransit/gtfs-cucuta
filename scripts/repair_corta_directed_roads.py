"""Targeted directed-road repairs, retaining the pinned successful candidate.
Legal deviations outside raster QA are diagnostics, never approved shapes.
"""
import json, hashlib, math, itertools
from collections import defaultdict
import numpy as np
import requests
from shapely.geometry import LineString, Point
from shapely.ops import substring
import reconstruct_corta_distancia as base
from recover_corta_osm_corridors import Matcher, qa
from review_corta_gaps import gap
from ordered_corta_patterns import choose, join

OUT=base.OUT
PINNED={
"ordered-reference-paths.geojson":"be007323807d9b0ad05a5b5a4e000eae8c5b46b010528ee40bec03ff7218ab41",
"ordered-pattern-fragments.geojson":"1ab2a2e3bb03d8816b797ee2090699343ccf4d0cba1856351992b12db9a7e0c5",
"ordered-pattern-results.json":"34dec44714e8a7b1f3cb445510ec293386236843d5ac38a5a39fe657f0ad182e",
"osm-roads.json":"fef847b8ac188fdb99dfb06685be798a8bbb3ce9269c511a8ed7af6530cd0c7f",
"carriageway-repair-options.geojson":"44e92b52dec3ebba1aec3e8c13516628229a23783d0f8330fcb3235598185e73",
"carriageway-complete-candidates.geojson":"b49db5ca32f9862e10bf0963c7270694d81a0153eb4c9d09cb962bfb93acf0af"}
def load(name):
    raw=(OUT/name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PINNED[name]:
        raise ValueError("Source hash mismatch "+name)
    return json.loads(raw)

def heading(vec):
    return math.degrees(math.atan2(vec[0],vec[1]))%360

def road_anchors(src,matcher,spacing):
    obs=[]
    for d in np.arange(spacing/2,src.length-30,spacing):
        p=src.interpolate(d)
        vec=np.array(src.interpolate(min(src.length,d+15)).coords[0])-np.array(src.interpolate(max(0,d-15)).coords[0])
        candidates=[]
        for i in matcher.tree.query(p,predicate="dwithin",distance=45):
            u,v,a,b,wid,one=matcher.edges[i]
            line=matcher.lines[i]
            delta=np.array(b)-np.array(a)
            dot=np.dot(delta,vec)/max(1e-8,np.linalg.norm(delta)*np.linalg.norm(vec))
            if one in ("yes","true","1") and dot<.35:continue
            if one=="-1" and dot>-.35:continue
            if abs(dot)<.35:continue
            q=line.interpolate(line.project(p))
            candidates.append((p.distance(q)+10*(1-abs(dot)),q.coords[0],heading(delta if dot>0 else -delta),wid))
        if candidates:
            _,xy,h,wid=min(candidates)
            obs.append((base.inverse([xy])[0],h,wid))
    return obs

def ends(options,first):
    return list(dict.fromkeys(tuple(f["geometry"]["coordinates"][0 if first else -1]) for f in options))

def try_route(src,points,headings,props,mode,diagnostics):
    body={"profile":"bus","points":points,"points_encoded":False,"instructions":False,"calc_points":True}
    if headings is not None:
        body.update({"headings":headings,"ch.disable":True})
    try:
        r=requests.post(base.URL,headers=base.HEADERS,json=body,timeout=(10,35),allow_redirects=False)
        if r.status_code!=200:
            diagnostics.append({"mode":mode,"http":r.status_code})
            return None
        p=r.json()["paths"][0]
        ll=p["points"]["coordinates"]
        if len(ll)<2:return None
        q=qa(src,LineString(base.metric(ll)))
        seam=max(gap(points[0],ll[0]),gap(points[-1],ll[-1]))
        directed=max(Point(src.coords[0]).distance(Point(base.metric([ll[0]])[0])),Point(src.coords[-1]).distance(Point(base.metric([ll[-1]])[0])))
        diagnostics.append({"mode":mode,**q,"locked_gap_m":round(seam,1),"directed_gap_m":round(directed,1)})
        return base.feature(ll,props|q|{"mode":mode,"locked_gap_m":round(seam,2),"directed_gap_m":round(directed,2),"distance_m":p["distance"],"time_ms":p["time"],"status":"candidate_not_approved" if q["ok"] and seam<=5 and directed<=50 else "diagnostic_detour_not_approved"})
    except (requests.RequestException,ValueError,TypeError,KeyError,IndexError) as e:
        diagnostics.append({"mode":mode,"error":type(e).__name__})
        return None

def options(src,left,right,matcher,props):
    accepted=[]; rejected=[]; diagnostics=[]
    via=[("endpoints",[],None)]
    for s in (450,250,120):
        obs=road_anchors(src,matcher,s)
        via.append(("directed_roads_"+str(s),[v[0] for v in obs],None))
        start_heading=heading(np.array(src.interpolate(min(30,src.length)).coords[0])-np.array(src.coords[0]))
        end_heading=heading(np.array(src.coords[-1])-np.array(src.interpolate(max(0,src.length-30)).coords[0]))
        via.append(("heading_roads_"+str(s),[v[0] for v in obs],[start_heading,*[v[1] for v in obs],end_heading]))
    for a,b in itertools.product(left[:4],right[:4]):
        for mode,mid,h in via:
            f=try_route(src,[list(a),*mid,list(b)],h,props,mode,diagnostics)
            if not f:continue
            if f["properties"]["status"]=="candidate_not_approved":
                if not any(x["geometry"]==f["geometry"] for x in accepted):accepted.append(f)
            else:rejected.append(f)
    best=min(rejected,key=lambda f:f["properties"]["max_m"],default=None)
    return accepted,best,diagnostics

def main():
    refs=load("ordered-reference-paths.geojson")["features"]
    original=load("ordered-pattern-fragments.geojson")["features"]
    results=load("ordered-pattern-results.json")
    repairs=load("carriageway-repair-options.geojson")["features"]
    retained=load("carriageway-complete-candidates.geojson")["features"]
    assert len(retained)==1 and retained[0]["properties"]["id"]=="CD-WEB-12"
    matcher=Matcher(load("osm-roads.json")["elements"])
    new=[];all_options=[];detours=[];reports=[]
    for rid,pat,blocks in [
        ("CD-WEB-08","A",[(3,6,"reuse"),(11,13,"reuse"),(19,24,"Puente San Luis / Avenida 2"),(25,25,"reuse")]),
        ("CD-WEB-12","B",[(1,2,"Centro one-way"),(4,5,"Rotonda San Mateo"),(7,7,"reuse"),(8,10,"Autopista / Calle 10")])]:
        def same(p):return (p["id"],p["pattern"],p["alternative"])==(rid,pat,1)
        ref=next(f for f in refs if same(f["properties"]))
        src=LineString(base.metric(ref["geometry"]["coordinates"]))
        n=next(r["legs"] for r in results if same(r))
        bounds=np.linspace(0,src.length,n+1)
        existing=defaultdict(list)
        for f in original:
            if same(f["properties"]):existing[f["properties"]["leg"]].append(f)
        opts=[];i=1;rows=[]
        while i<=n:
            block=next((x for x in blocks if x[0]==i),None)
            if not block:opts.append(existing[i]);i+=1;continue
            a,b,reason=block
            part=substring(src,float(bounds[a-1]),float(bounds[b]))
            pp={"id":rid,"pattern":pat,"alternative":1,"leg_from":a,"leg_to":b,"reason":reason}
            if reason=="reuse":
                rr=[f for f in repairs if same(f["properties"]) and f["properties"]["leg_from"]==a and f["properties"]["leg_to"]==b]
                best=None;diag=[]
            else:
                left=ends(existing[a-1],False) if a>1 else [tuple(base.inverse([part.coords[0]])[0])]
                right=ends(existing[b+1],True) if b<n else [tuple(base.inverse([part.coords[-1]])[0])]
                # adjoining block 25 has already repaired alternatives
                if rid=="CD-WEB-08" and b==24:
                    right=ends([f for f in repairs if same(f["properties"]) and f["properties"]["leg_from"]==25],True)
                rr,best,diag=options(part,left,right,matcher,pp) if left and right else ([],None,[])
            opts.append(rr);all_options.extend(rr)
            if best:detours.append(best)
            rows.append({"from":a,"to":b,"reason":reason,"options":len(rr),"best_rejected":best["properties"] if best else None,"diagnostics":diag})
            print("DIRECTED-BLOCK",rid,pat,a,b,"options",len(rr),"best rejected max",best["properties"]["max_m"] if best else None,flush=True)
            i=b+1
        selected=choose(opts)
        result={"id":rid,"pattern":pat,"complete":False,"blocks":[{k:v for k,v in x.items() if k!="diagnostics"} for x in rows]}
        if selected:
            joined=join(selected)
            if joined:
                coords,seam=joined;q=qa(src,LineString(base.metric(coords)))
                result.update(qa=q,max_seam_m=round(seam,2))
                if q["ok"]:
                    result.update(complete=True,distance_m=round(sum(f["properties"]["distance_m"] for f in selected),1),time_ms=sum(f["properties"]["time_ms"] for f in selected))
                    new.append(base.feature(coords,result|{"status":"ordered_candidate_not_service_verified","source":"operator raster / private GraphHopper / OpenStreetMap contributors"}))
        result["details"]=rows
        reports.append(result)
        print("DIRECTED-RESULT",json.dumps({k:v for k,v in result.items() if k not in ("details","blocks")}),flush=True)
    base.save_geo("directed-repair-options.geojson",all_options)
    base.save_geo("directed-diagnostic-detours.geojson",detours)
    base.save_geo("directed-complete-candidates.geojson",retained+new)
    (OUT/"directed-repair-results.json").write_text(json.dumps(reports,indent=2))
    print("DIRECTED-TOTAL",len(new),"new complete;",len(retained),"retained",flush=True)
if __name__=="__main__":main()
