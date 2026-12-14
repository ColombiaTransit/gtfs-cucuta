"""Operator vector audit, not a GTFS service approval.
Source is the successful operator extraction run 49152222108. Preserve
original geometries, loop/open topology, variants, and terminal points.
Never auto-close an open trace, assume a stop, or publish a schedule.
"""
import base64,csv,hashlib,json,math
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from shapely.geometry import LineString,Point
from shapely.ops import substring
from scipy.spatial import cKDTree
import reconstruct_corta_distancia as base
import reconstruct_osm_relations as rec

ROOT=base.ROOT
OUT=ROOT/"operator-vector-review";OUT.mkdir(exist_ok=True)
INPUT=ROOT/"operator-geometry"

def save(name,obj):
    (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
def fc(features):
    return {"type":"FeatureCollection","features":features,"attribution":"Source: public operator maps; road candidates © OpenStreetMap contributors (ODbL)"}
def qa(src,dst):
    a=base.line_samples(src,10);b=base.line_samples(dst,10)
    ab=cKDTree(b).query(a)[0];ba=cKDTree(a).query(b)[0]
    ratio=dst.length/src.length
    end=max(np.linalg.norm(a[0]-b[0]),np.linalg.norm(a[-1]-b[-1]))
    p95=float(max(np.percentile(ab,95),np.percentile(ba,95)))
    maxdev=float(max(ab.max(),ba.max()))
    return {"p95_m":round(p95,2),"max_m":round(maxdev,2),"length_ratio":round(ratio,4),
            "endpoint_gap_m":round(float(end),2),"source_within_50m_pct":round(float(np.mean(ab<=50)*100),2),
            "strict":bool(p95<=25 and maxdev<=75 and .85<=ratio<=1.20 and end<=30),
            "review":bool(p95<=60 and maxdev<=180 and .72<=ratio<=1.35 and end<=50)}
def source_positions(line):
    xy=np.asarray(line.coords)
    cum=np.r_[0,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
    return xy,cum
def pick_anchors(line,spacing,turns):
    xy,cum=source_positions(line)
    ds={0.,float(line.length)}
    # On a sparse chord, an interpolated point is not an observed waypoint.
    for d in np.arange(spacing,line.length,spacing):
        i=max(0,min(len(cum)-2,int(np.searchsorted(cum,d)-1)))
        if cum[i+1]-cum[i]<=220:ds.add(float(d))
        else:ds.update((float(cum[i]),float(cum[i+1])))
    for i in range(1,len(xy)-1):
        a,b=xy[i]-xy[i-1],xy[i+1]-xy[i]
        n=np.linalg.norm(a)*np.linalg.norm(b)
        if n>1 and (np.dot(a,b)/n<math.cos(math.radians(turns))):
            ds.add(float(cum[i]))
    keep=[0.]
    for d in sorted(ds)[1:-1]:
        if d-keep[-1]>=35 and line.length-d>=35:keep.append(d)
    keep.append(float(line.length))
    if len(keep)>45:return None
    return base.inverse([line.interpolate(d).coords[0] for d in keep])
def cut(line):
    _,cum=source_positions(line)
    edges=[0.]
    # Prefer actual source vertices so long sparse source edges are not
    # divided at invented via points. Keep every observed edge.
    for d in cum[1:-1]:
        if d-edges[-1]>=1400:edges.append(float(d))
    edges.append(float(line.length))
    return [(a,b,substring(line,a,b)) for a,b in zip(edges,edges[1:]) if b-a>.01]
def try_chunk(line):
    best=None
    for spacing,turn in ((260,32),(130,24),(400,45)):
        points=pick_anchors(line,spacing,turn)
        if not points:continue
        try:
            p=rec.request(points)
            if not p:continue
            ll=p["points"]["coordinates"]
            target=LineString(base.metric(ll))
            q=qa(line,target)
            snap=float(np.linalg.norm(base.metric(points)-base.metric(p["snapped_waypoints"]["coordinates"]),axis=1).max())
            q.update(snap_m=round(snap,2),distance_m=round(float(p["distance"]),1),time_ms=int(p["time"]),anchor_count=len(points))
            q["status"]="strict" if q["strict"] and snap<=30 else "review" if q["review"] and snap<=60 else "mismatch"
            score=({"strict":0,"review":1,"mismatch":2}[q["status"]],q["p95_m"],q["max_m"])
            if best is None or score<best[0]:best=(score,ll,q)
            if q["status"]=="strict":break
        except (rec.requests.RequestException,ValueError,TypeError,KeyError,IndexError):continue
    return (best[1],best[2]) if best else (None,{"status":"no_router_path"})
def process(f):
    p=f["properties"];ll=f["geometry"]["coordinates"]
    ident=p["source_entry_id"]+("-"+p["variant_id"] if p.get("variant_id") else "")
    src=LineString(base.metric(ll))
    segments=np.linalg.norm(np.diff(np.asarray(src.coords),axis=0),axis=1)
    gap=float(np.linalg.norm(np.asarray(src.coords[0])-np.asarray(src.coords[-1])))
    row={"id":ident,**p,"service_verified":False,"source_vertices":len(ll),"source_km":round(src.length/1000,3),
        "endpoint_gap_m":round(gap,1),"max_source_segment_m":round(float(segments.max()),1),
        "source_segments_over_250m":int(sum(segments>250)),
        "topology":"near_closed" if gap<=30 else "open",
        "source_start":ll[0],"source_end":ll[-1]}
    chunks=[];fragments=[];complete=[]
    for reverse in (False,True):
        # Do not silently reverse source labels. Reverse is a separately
        # labelled geometry test, not a marketed return.
        if reverse and row.get("strict_full_count",0)>0:break
        ref=LineString(list(src.coords)[::-1]) if reverse else src
        direction="reversed_source_order" if reverse else "original_source_order"
        cc=[];dist=0;tm=0;seams=[];strict=True;valid=True;strict_m=0;review_m=0
        for i,(a,b,part) in enumerate(cut(ref),1):
            geo,q=try_chunk(part)
            entry={"id":ident,"direction_test":direction,"chunk":i,"source_start_m":round(a,2),"source_end_m":round(b,2),**q}
            chunks.append(entry)
            if geo:
                fragments.append(base.feature(geo,entry|{"service_verified":False}))
            if q["status"]=="strict":strict_m+=b-a
            elif q["status"]=="review":review_m+=b-a;strict=False
            else:valid=False;strict=False
            if geo:
                if cc:
                    seam=rec.distance(cc[-1],geo[0]);seams.append(seam)
                    if seam>1:valid=False
                    # Keep both observations for tiny nonzero seam; record
                    # the maximum. No substantial straight-line gaps filled.
                    cc.extend(geo[1:] if seam<.01 else geo)
                else:cc.extend(geo)
                dist+=q["distance_m"];tm+=q["time_ms"]
        m={"direction_test":direction,"strict_source_pct":round(100*strict_m/ref.length,1),
           "review_source_pct":round(100*review_m/ref.length,1),"max_seam_m":round(max(seams,default=0),2),
           "complete_connected":valid and len(cc)>1}
        if valid and len(cc)>1:
            q=qa(ref,LineString(base.metric(cc)))
            m.update(q,distance_m=round(dist,1),time_ms=tm)
            m["full_status"]="strict" if strict and q["strict"] else "review" if q["review"] else "mismatch"
            if m["full_status"]!="mismatch":
                complete.append(base.feature(cc,row|m))
        else:m["full_status"]="fragmented"
        row.setdefault("tests",[]).append(m)
        row["strict_full_count"]=sum(x["full_status"]=="strict" for x in row["tests"])
    row["best_status"]="strict" if any(x["full_status"]=="strict" for x in row["tests"]) else "review" if any(x["full_status"]=="review" for x in row["tests"]) else "fragmented"
    return row,chunks,fragments,complete

def main():
    source=json.loads((INPUT/"operator-maps.geojson").read_text())
    lines=[f for f in source["features"] if f["geometry"]["type"]=="LineString"]
    terminals=[f for f in source["features"] if f["geometry"]["type"]=="Point"]
    assert len(lines)==15 and len(terminals)==3
    assert sum(f["properties"]["operator"]=="Coomicro" for f in lines)==7
    save("source-operator-maps.geojson",source)
    save("source-provenance.json",json.loads((INPUT/"sources.json").read_text()))
    rows=[];chunks=[];fragments=[];full=[]
    # Four workers, at most four simultaneous requests to the private router.
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row,qq,ff,cc in pool.map(process,lines):
            if row["operator"]=="Trans Oriental":
                row["published_terminal_distances"]=[{"name":t["properties"]["label"],
                   "start_m":round(rec.distance(row["source_start"],t["geometry"]["coordinates"]),1),
                   "end_m":round(rec.distance(row["source_end"],t["geometry"]["coordinates"]),1)} for t in terminals]
            rows.append(row);chunks.extend(qq);fragments.extend(ff);full.extend(cc)
            print("VECTOR-RESULT",json.dumps(row,ensure_ascii=False),flush=True)
    save("vector-summary.json",rows);save("vector-chunk-qa.json",chunks)
    save("routed-fragments.geojson",fc(fragments));save("complete-candidates.geojson",fc(full))
    print("VECTOR-TOTAL",json.dumps({"source_lines":len(rows),"source_terminals":len(terminals),
          "strict":sum(r["best_status"]=="strict" for r in rows),"review":sum(r["best_status"]=="review" for r in rows),
          "fragmented":sum(r["best_status"]=="fragmented" for r in rows),"complete_candidates":len(full),"chunks":len(chunks)}),flush=True)
    # Export durable compact archive; large fragment file split by operator ID
    # for manageable GitHub contents API transfers.
    for name in ("routed-fragments.geojson","source-operator-maps.geojson","complete-candidates.geojson"):
        obj=json.loads((OUT/name).read_text());groups={}
        for f in obj["features"]:
            p=f["properties"];key=p.get("id") or p.get("source_entry_id")
            groups.setdefault(key,[]).append(f)
        for key,features in sorted(groups.items()):
            safe="".join(c if c.isalnum() or c in "-_" else "_" for c in key)
            save(name.removesuffix(".geojson")+"-"+safe+".geojson",fc(features))
        (OUT/name).unlink()
    for p in sorted(OUT.iterdir()):
        raw=p.read_bytes();s=base64.b64encode(raw).decode();parts=[s[i:i+6000] for i in range(0,len(s),6000)]
        print("VECTOR-MANIFEST",json.dumps({"file":p.name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"parts":len(parts)}))
        for i,chunk in enumerate(parts):print("VECTOR-PART",p.name,i,chunk)
if __name__=="__main__":main()
