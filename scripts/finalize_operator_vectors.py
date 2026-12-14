"""Final targeted vector QA, preserving the original operator source.
No straight-line repair between route fragments and no inferred closure.
"""
import base64,hashlib,json,math
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from shapely.geometry import LineString
from shapely.ops import substring
import audit_operator_vectors as v
import repair_operator_vectors as r
import reconstruct_corta_distancia as base
import reconstruct_osm_relations as rec
from recover_corta_osm_corridors import Matcher
from repair_corta_directed_roads import road_anchors,heading

ROOT=base.ROOT
SECOND=ROOT/"vector-second"
OUT=ROOT/"operator-vector-archive";OUT.mkdir(exist_ok=True)
def load(p):return json.loads(p.read_text())
def save(name,obj):(OUT/name).write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n")
def status(f):return f["properties"]["status"] if f else "no_router_path"
def seam(f,g):
    if not f or not g:return float("inf")
    return rec.distance(f["geometry"]["coordinates"][-1],g["geometry"]["coordinates"][0])
def good(f):return status(f) in ("strict","review")
def repair_block(src,left,right,matcher,props):
    a=left if left is not None else base.inverse([src.coords[0]])[0]
    b=right if right is not None else base.inverse([src.coords[-1]])[0]
    if src.length<1:return None
    h1=heading(np.array(src.interpolate(min(30,src.length)).coords[0])-np.array(src.coords[0]))
    h2=heading(np.array(src.coords[-1])-np.array(src.interpolate(max(0,src.length-30)).coords[0]))
    tests=[]
    match=matcher.match(src)
    if match:
        line,_=match
        if v.qa(src,line)["review"]:
            for spacing in (220,130):
                mid=base.inverse([line.interpolate(d).coords[0] for d in np.arange(spacing/2,line.length-15,spacing)])
                tests.append(([a,*mid,b],None,"osm_match_locked"))
    for spacing in (400,220,130):
        obs=road_anchors(src,matcher,spacing)
        if obs:
            points=[a,*[z[0] for z in obs],b]
            tests.append((points,None,"directed_roads_locked"))
            tests.append((points,[h1,*[z[1] for z in obs],h2],"directed_heading_locked"))
    for spacing,turn in ((400,45),(220,32),(130,24)):
        mid=v.pick_anchors(src,spacing,turn)
        if mid:tests.append(([a,*mid[1:-1],b],None,"source_locked"))
    best=None
    for pts,hs,method in tests:
        result=r.attempt(src,pts,hs)
        if not result:continue
        ll,q=result
        # Both endpoints must actually connect to retained neighbouring
        # router paths. Do not waive seams by increasing tolerance.
        ls=rec.distance(ll[0],left) if left is not None else 0
        rs=rec.distance(ll[-1],right) if right is not None else 0
        if max(ls,rs)>1 or q["status"] not in ("strict","review"):continue
        score=(r.kind(q),q["p95_m"],q["max_m"])
        q.update(repair_method=method,locked_left_m=round(ls,3),locked_right_m=round(rs,3))
        if best is None or score<best[0]:best=(score,base.feature(ll,props|q|{"service_verified":False}))
        if q["status"]=="strict":break
    return best[1] if best else None

def main():
    roads=rec.load("osm-roads.json",rec.ROADS_HASH)["elements"]
    matcher=Matcher(roads)
    prior=load(SECOND/"final-summary.json")
    oldqa=load(SECOND/"final-chunk-qa.json")
    summaries=[];full=[];trials=[]
    for row in prior:
        ident=row["id"]
        direction=row["direction_test"]
        fs=load(SECOND/("source-operator-maps-"+row["source_entry_id"]+".geojson"))["features"]
        source=next(f for f in fs if row["source_entry_id"]+(("-"+f["properties"]["variant_id"]) if f["properties"].get("variant_id") else "")==ident)
        src=LineString(base.metric(source["geometry"]["coordinates"]))
        if direction.startswith("reversed"):src=LineString(list(src.coords)[::-1])
        oldfs=load(SECOND/("final-fragments-"+ident+".geojson"))["features"]
        old={f["properties"]["chunk"]:f for f in oldfs}
        cuts=v.cut(src)
        parts=[{"a":a,"b":b,"f":old.get(i),"first":i,"last":i} for i,(a,b,_) in enumerate(cuts,1)]
        repairs=0
        # Merge a failing pair into a continuous router request with the
        # endpoints locked to the previous/next verified block. Two passes
        # permit adjacent repaired blocks to become neighbours.
        if row["full_status"]=="fragmented":
            for iteration in range(2):
                i=0
                while i<len(parts):
                    bad=not good(parts[i]["f"])
                    gap=i+1<len(parts) and seam(parts[i]["f"],parts[i+1]["f"])>1
                    if not bad and not gap:i+=1;continue
                    # Try the smallest repair window first; expand by one
                    # source chunk on each side, bounded to 5.2 km.
                    ranges=[(i,i)] if bad else [(i,i+1)]
                    ranges.extend([(max(0,i-1),min(len(parts)-1,i+1)),(i,min(len(parts)-1,i+2)),(max(0,i-1),min(len(parts)-1,i+2))])
                    repaired=False
                    for a,b in dict.fromkeys(ranges):
                        start,end=parts[a]["a"],parts[b]["b"]
                        if end-start>5200:continue
                        if a==b and good(parts[a]["f"]):continue
                        left=parts[a-1]["f"]["geometry"]["coordinates"][-1] if a>0 and good(parts[a-1]["f"]) else None
                        right=parts[b+1]["f"]["geometry"]["coordinates"][0] if b+1<len(parts) and good(parts[b+1]["f"]) else None
                        pp={"id":ident,"direction_test":direction,"first_chunk":parts[a]["first"],"last_chunk":parts[b]["last"],"source_start_m":round(start,2),"source_end_m":round(end,2)}
                        f=repair_block(substring(src,start,end),left,right,matcher,pp)
                        trials.append(pp|{"pass":iteration+1,"accepted":bool(f),"status":status(f)})
                        if not f:continue
                        oldbad=sum(not good(p["f"]) for p in parts[a:b+1])+sum(seam(p["f"],q["f"])>1 for p,q in zip(parts[a:b],parts[a+1:b+1]))
                        newbad=(int(left is not None and rec.distance(left,f["geometry"]["coordinates"][0])>1)+int(right is not None and rec.distance(right,f["geometry"]["coordinates"][-1])>1))
                        if oldbad<=newbad:continue
                        parts[a:b+1]=[{"a":start,"b":end,"f":f,"first":parts[a]["first"],"last":parts[b]["last"]}]
                        repairs+=1;repaired=True;i=max(a-1,0);break
                    if not repaired:i+=1
        cc=[];seams=[];valid=True;strict=True;sm=rm=0;distance=0;tm=0;features=[];metrics=[]
        for p in parts:
            f=p["f"];a,b=p["a"],p["b"]
            if not f:
                valid=False;strict=False
                metrics.append({"id":ident,"direction_test":direction,"first_chunk":p["first"],"last_chunk":p["last"],"source_start_m":round(a,2),"source_end_m":round(b,2),"status":"no_router_path"})
                continue
            q=f["properties"];q.update(first_chunk=p["first"],last_chunk=p["last"],source_start_m=round(a,2),source_end_m=round(b,2))
            features.append(f);metrics.append(q)
            if q["status"]=="strict":sm+=b-a
            elif q["status"]=="review":rm+=b-a;strict=False
            else:valid=False;strict=False
            ll=f["geometry"]["coordinates"]
            if cc:
                s=rec.distance(cc[-1],ll[0]);seams.append(s)
                if s>1:valid=False
                cc.extend(ll[1:] if s<.01 else ll)
            else:cc.extend(ll)
            distance+=q["distance_m"];tm+=q["time_ms"]
        m={k:row[k] for k in ("id","source_entry_id","operator","label","direction_test","source_km","source_topology","source_endpoint_gap_m")}
        m.update(strict_source_pct=round(100*sm/src.length,1),review_source_pct=round(100*rm/src.length,1),targeted_repairs=repairs,max_seam_m=round(max(seams,default=0),2),
            remaining_mismatch_blocks=sum(not good(p["f"]) for p in parts),unjoined_seams=sum(s>1 for s in seams),
            previous_status=row["full_status"],previous_strict_source_pct=row["strict_source_pct"],previous_review_source_pct=row["review_source_pct"],
            service_verified=False,full_status="fragmented")
        if valid and len(cc)>1:
            q=v.qa(src,LineString(base.metric(cc)));m.update(q,distance_m=round(distance,1),time_ms=tm)
            m["full_status"]="strict" if strict and q["strict"] else "review" if q["review"] else "fragmented"
            if m["full_status"]!="fragmented":full.append(base.feature(cc,m))
        summaries.append(m)
        save("final-fragments-"+ident+".geojson",v.fc(features))
        save("final-metrics-"+ident+".json",metrics)
        print("ARCHIVE-RESULT",json.dumps(m,ensure_ascii=False),flush=True)
    save("final-summary.json",summaries);save("final-complete-candidates.geojson",v.fc(full));save("targeted-repair-trials.json",trials)
    for p in sorted(SECOND.glob("source-*")):(OUT/p.name).write_bytes(p.read_bytes())
    for name in ("initial-summary.json","final-summary.json"):
        (OUT/("initial-summary.json" if name.startswith("initial") else "second-pass-summary.json")).write_bytes((SECOND/name).read_bytes())
    print("ARCHIVE-TOTAL",json.dumps({"source_lines":len(summaries),"strict":sum(m["full_status"]=="strict" for m in summaries),
        "review":sum(m["full_status"]=="review" for m in summaries),"fragmented":sum(m["full_status"]=="fragmented" for m in summaries),
        "targeted_repairs":sum(m["targeted_repairs"] for m in summaries)}),flush=True)
    for p in sorted(OUT.iterdir()):
        raw=p.read_bytes();s=base64.b64encode(raw).decode();parts=[s[i:i+6000] for i in range(0,len(s),6000)]
        print("ARCHIVE-MANIFEST",json.dumps({"file":p.name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"parts":len(parts)}))
        for i,chunk in enumerate(parts):print("ARCHIVE-PART",p.name,i,chunk)
if __name__=="__main__":main()
