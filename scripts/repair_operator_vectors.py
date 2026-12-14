"""Second-pass directed geometry repair. Original vectors remain immutable."""
import base64,hashlib,json,math
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from shapely.geometry import LineString
from shapely.ops import substring
import audit_operator_vectors as v
import reconstruct_corta_distancia as base
import reconstruct_osm_relations as rec
from recover_corta_osm_corridors import Matcher
from repair_corta_directed_roads import road_anchors,heading

ROOT=base.ROOT
FIRST=ROOT/"vector-first"
OUT=ROOT/"operator-vector-final";OUT.mkdir(exist_ok=True)
def save(name,obj):
    (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n")
def load(path):return json.loads(path.read_text())
def kind(q):return {"strict":0,"review":1,"mismatch":2,"no_router_path":3}[q["status"]]
def attempt(src,points,headings=None):
    if len(points)<2 or len(points)>45:return None
    body={"profile":"bus","points":points,"points_encoded":False,"instructions":False,"calc_points":True}
    if headings is not None:body.update(headings=headings,**{"ch.disable":True})
    try:
        r=rec.requests.post(base.URL,headers=base.HEADERS,json=body,timeout=(10,30),allow_redirects=False)
        if r.status_code!=200:return None
        p=r.json()["paths"][0];ll=p["points"]["coordinates"]
        if len(ll)<2 or len(p["snapped_waypoints"]["coordinates"])!=len(points):return None
        q=v.qa(src,LineString(base.metric(ll)))
        snap=float(np.linalg.norm(base.metric(points)-base.metric(p["snapped_waypoints"]["coordinates"]),axis=1).max())
        q.update(snap_m=round(snap,2),distance_m=round(float(p["distance"]),1),time_ms=int(p["time"]),anchor_count=len(points))
        q["status"]="strict" if q["strict"] and snap<=30 else "review" if q["review"] and snap<=60 else "mismatch"
        return ll,q
    except (rec.requests.RequestException,ValueError,TypeError,KeyError,IndexError):return None
def options(src,old,left,right,matcher):
    pp=old["properties"] if old else {}
    best=old
    if old and pp["status"]=="strict":return old
    a=left or base.inverse([src.coords[0]])[0];b=right or base.inverse([src.coords[-1]])[0]
    h1=heading(np.array(src.interpolate(min(30,src.length)).coords[0])-np.array(src.coords[0]))
    h2=heading(np.array(src.coords[-1])-np.array(src.interpolate(max(0,src.length-30)).coords[0]))
    tries=[]
    # Preserve known neighbouring endpoints, use directional OSM candidates
    # rather than interpolation on the wrong side of divided carriageways.
    match=matcher.match(src)
    if match:
        line,_=match
        q=v.qa(src,line)
        if q["review"]:
            for spacing in (220,110):
                mid=base.inverse([line.interpolate(d).coords[0] for d in np.arange(spacing/2,line.length-15,spacing)])
                tries.append(([a,*mid,b],None,"osm_directed_path"))
    for spacing in (300,150):
        obs=road_anchors(src,matcher,spacing)
        if obs:
            points=[a,*[r[0] for r in obs],b]
            tries.append((points,[h1,*[r[1] for r in obs],h2],"osm_heading"))
            tries.append((points,None,"osm_directional_anchors"))
    # Sparse and dense raw source alternatives. A large deviation remains a
    # diagnostic, not permission to replace the operator geometry.
    for spacing,turn in ((500,50),(100,35)):
        mid=v.pick_anchors(src,spacing,turn)
        if mid:tries.append(([a,*mid[1:-1],b],None,"source_anchors"))
    for pts,hs,method in tries:
        result=attempt(src,pts,hs)
        if not result:continue
        ll,q=result;q["repair_method"]=method
        if best is None or (kind(q),q["p95_m"],q["max_m"])<(kind(best["properties"]),best["properties"]["p95_m"],best["properties"]["max_m"]):
            best=base.feature(ll,pp|q)
        if q["status"]=="strict" and rec.distance(ll[0],a)<=1 and rec.distance(ll[-1],b)<=1:break
    return best
def main():
    roads=rec.load("osm-roads.json",rec.ROADS_HASH)["elements"]
    matcher=Matcher(roads)
    prior=load(FIRST/"vector-summary.json")
    qa=load(FIRST/"vector-chunk-qa.json")
    lookup={(q["id"],q["direction_test"],q["chunk"]):q for q in qa}
    summaries=[];all_full=[];all_frag=[];all_qa=[]
    # One preferred direction per source trace. Acacias return has the same
    # digitization order as Ida; test the reversed array separately as the
    # marketed return. No reverse of any other label is substituted.
    for row in prior:
        ident=row["id"]
        direction="reversed_source_order" if ident.endswith("acacias_retorno") else "original_source_order"
        fs=load(FIRST/("source-operator-maps-"+row["source_entry_id"]+".geojson"))["features"]
        source=next(f for f in fs if f["properties"].get("variant_id")==row.get("variant_id"))
        src=LineString(base.metric(source["geometry"]["coordinates"]))
        if direction.startswith("reversed"):src=LineString(list(src.coords)[::-1])
        oldfs=load(FIRST/("routed-fragments-"+ident+".geojson"))["features"]
        old={f["properties"]["chunk"]:f for f in oldfs if f["properties"]["direction_test"]==direction}
        cuts=v.cut(src);tasks=[]
        for i,(a,b,part) in enumerate(cuts,1):
            prev,nxt=old.get(i-1),old.get(i+1)
            left=prev["geometry"]["coordinates"][-1] if prev and prev["properties"]["status"]=="strict" else None
            right=nxt["geometry"]["coordinates"][0] if nxt and nxt["properties"]["status"]=="strict" else None
            tasks.append((i,a,b,part,old.get(i),left,right))
        def work(t):
            i,a,b,part,f,left,right=t
            result=options(part,f,left,right,matcher)
            if result:
                result["properties"].update(id=ident,direction_test=direction,chunk=i,source_start_m=round(a,2),source_end_m=round(b,2),service_verified=False)
            return result
        with ThreadPoolExecutor(max_workers=4) as pool:rr=list(pool.map(work,tasks))
        cc=[];seams=[];valid=True;strict=True;sm=rm=0;distance=0;tm=0;improved=0;metrics=[]
        for t,f in zip(tasks,rr):
            i,a,b,part,previous,_,_=t
            if f:
                p=f["properties"];all_frag.append(f)
                if previous is None or kind(p)<kind(previous["properties"]):improved+=1
                if p["status"]=="strict":sm+=b-a
                elif p["status"]=="review":rm+=b-a;strict=False
                else:valid=False;strict=False
                ll=f["geometry"]["coordinates"]
                if cc:
                    seam=rec.distance(cc[-1],ll[0]);seams.append(seam)
                    if seam>1:valid=False
                    cc.extend(ll[1:] if seam<.01 else ll)
                else:cc.extend(ll)
                distance+=p["distance_m"];tm+=p["time_ms"]
                metrics.append(p)
            else:
                valid=False;strict=False
                metrics.append({"id":ident,"direction_test":direction,"chunk":i,"source_start_m":round(a,2),"source_end_m":round(b,2),"status":"no_router_path"})
        # Final global QA is independent of per-chunk results. Unconnected
        # chunks are never silently joined into a published shape.
        m={"id":ident,"source_entry_id":row["source_entry_id"],"operator":row["operator"],"label":row["label"],
           "direction_test":direction,"source_km":row["source_km"],"source_topology":row["topology"],"source_endpoint_gap_m":row["endpoint_gap_m"],
           "strict_source_pct":round(sm/src.length*100,1),"review_source_pct":round(rm/src.length*100,1),
           "improved_chunks":improved,"max_seam_m":round(max(seams,default=0),2),"service_verified":False,
           "full_status":"fragmented"}
        if valid and len(cc)>1:
            q=v.qa(src,LineString(base.metric(cc)));m.update(q,distance_m=round(distance,1),time_ms=tm)
            m["full_status"]="strict" if strict and q["strict"] else "review" if q["review"] else "fragmented"
            if m["full_status"]!="fragmented":all_full.append(base.feature(cc,m))
        m["previous_preferred"]=next((x for x in row["tests"] if x["direction_test"]==direction),None)
        m["remaining_mismatch_chunks"]=sum(p["status"] in ("mismatch","no_router_path") for p in metrics)
        summaries.append(m);all_qa.extend(metrics)
        print("FINAL-VECTOR",json.dumps(m,ensure_ascii=False),flush=True)
    save("final-summary.json",summaries);save("final-chunk-qa.json",all_qa)
    for ident in sorted({p["id"] for p in summaries}):
        f=[f for f in all_frag if f["properties"]["id"]==ident]
        if f:save("final-fragments-"+ident+".geojson",v.fc(f))
    save("final-complete-candidates.geojson",v.fc(all_full))
    # Preserve original vectors separately, including terminal coordinates.
    for p in sorted(FIRST.glob("source-*")):
        (OUT/p.name).write_bytes(p.read_bytes())
    save("initial-summary.json",prior)
    print("FINAL-VECTOR-TOTAL",json.dumps({"source_lines":len(summaries),"strict":sum(m["full_status"]=="strict" for m in summaries),
        "review":sum(m["full_status"]=="review" for m in summaries),"fragmented":sum(m["full_status"]=="fragmented" for m in summaries),
        "improved_chunks":sum(m["improved_chunks"] for m in summaries)}),flush=True)
    for p in sorted(OUT.iterdir()):
        raw=p.read_bytes();s=base64.b64encode(raw).decode();parts=[s[i:i+6000] for i in range(0,len(s),6000)]
        print("FINAL-VECTOR-MANIFEST",json.dumps({"file":p.name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"parts":len(parts)}))
        for i,chunk in enumerate(parts):print("FINAL-VECTOR-PART",p.name,i,chunk)
if __name__=="__main__":main()
