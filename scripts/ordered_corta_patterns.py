"""Ordered path hypotheses, not confirmed service patterns. Never silently omit failed legs."""
import csv
import hashlib
import json
import math
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import networkx as nx
import numpy as np
from shapely.geometry import LineString
from shapely.ops import substring
import reconstruct_corta_distancia as base
from recover_corta_osm_corridors import Matcher, qa
from review_corta_gaps import route, gap

OUT=base.OUT
PINNED={"raster-corridors.geojson":"c65021d0afb772e3014de09fd33704acd2cc6c8cd9c6f49e6f3758ac6333e923",
        "osm-roads.json":"fef847b8ac188fdb99dfb06685be798a8bbb3ce9269c511a8ed7af6530cd0c7f"}

def load(name):
    raw=(OUT/name).read_bytes()
    if name in PINNED and hashlib.sha256(raw).hexdigest()!=PINNED[name]:
        raise ValueError("Source hash mismatch "+name)
    return json.loads(raw)

def graph(features):
    g=nx.Graph()
    lines={}
    for f in features:
        p=f["properties"]
        ll=f["geometry"]["coordinates"]
        a,b=tuple(ll[0]),tuple(ll[-1])
        edge=(p["chain"],p["chunk"])
        lines[edge]=ll
        length=LineString(base.metric(ll)).length
        g.add_edge(a,edge,weight=length/2)
        g.add_edge(edge,b,weight=length/2)
    return g,lines

def nearest(g,ll):
    nodes=[v for v in g if isinstance(v[0],float)]
    node=min(nodes,key=lambda v:gap(v,ll))
    if gap(node,ll)>2:
        raise ValueError("Endpoint changed")
    return node

def reference(path,lines):
    coords=[]
    for a,e,b in zip(path[::2],path[1::2],path[2::2]):
        ll=lines[e]
        if tuple(ll[0])!=a:
            ll=ll[::-1]
        assert tuple(ll[0])==a and tuple(ll[-1])==b
        coords.extend(ll if not coords else ll[1:])
    return LineString(base.metric(coords))

def alternatives(g,a,b,lines,previous):
    first=nx.shortest_path(g,a,b,weight="weight")
    paths=[first]
    # Alternative using other mapped branches, rather than a guessed return street.
    used=set(first[1::2])|previous
    def weight(u,v,attrs):
        edge=u if isinstance(u[0],int) else v
        return attrs["weight"]*(2.5 if edge in used else 1)
    alt=nx.shortest_path(g,a,b,weight=weight)
    if alt!=first and reference(alt,lines).length<1.6*reference(first,lines).length:
        paths.append(alt)
    return paths

def leg_options(part,matcher,props):
    options=[]
    match=matcher.match(part)
    if match is not None and qa(part,match[0])["ok"]:
        anchors=base.get_anchors(match[0])
        f=route(part,anchors,props,"ordered_osm_anchors")
        if f:
            options.append(f)
    for spacing in (250,100):
        if spacing==250:
            anchors=base.get_anchors(part)
        else:
            anchors=base.inverse([part.interpolate(d).coords[0] for d in np.linspace(0,part.length,max(2,math.ceil(part.length/spacing)+1))])
        f=route(part,anchors,props,"ordered_raster_anchors")
        if f and not any(f["geometry"]==x["geometry"] for x in options):
            options.append(f)
    return options

def join(fs):
    coords=fs[0]["geometry"]["coordinates"][:]
    seams=[]
    for f in fs[1:]:
        c=f["geometry"]["coordinates"]
        d=gap(coords[-1],c[0])
        if d>5:
            return None
        seams.append(d)
        # Keep distinct snapped vertices, so a nonzero seam remains visible.
        coords.extend(c if d>0.01 else c[1:])
    return coords,max(seams,default=0)

def choose(opts):
    if not opts or any(not o for o in opts):
        return None
    states=[(f["properties"]["p95_m"],[f]) for f in opts[0]]
    for options in opts[1:]:
        new=[]
        for f in options:
            candidates=[]
            for score,fs in states:
                d=gap(fs[-1]["geometry"]["coordinates"][-1],f["geometry"]["coordinates"][0])
                if d<=5:
                    candidates.append((score+f["properties"]["p95_m"]+d,[*fs,f]))
            if candidates:
                new.append(min(candidates,key=lambda x:x[0]))
        states=new
        if not states:
            return None
    return min(states,key=lambda x:x[0])[1]

def test(src,matcher,props):
    n=max(1,math.ceil(src.length/750))
    bounds=np.linspace(0,src.length,n+1)
    parts=[substring(src,float(a),float(b)) for a,b in zip(bounds,bounds[1:])]
    with ThreadPoolExecutor(max_workers=4) as executor:
        opts=list(executor.map(lambda i:leg_options(parts[i],matcher,props|{"leg":i+1}),range(n)))
    # Retry only failed legs on smaller intervals.
    for i,options in enumerate(opts):
        if options:
            continue
        p=parts[i]
        sub=[substring(p,0,p.length/2),substring(p,p.length/2,p.length)]
        oo=[leg_options(s,matcher,props|{"leg":i+1}) for s in sub]
        chosen=choose(oo)
        if chosen:
            merged=join(chosen)
            if merged:
                ll,seam=merged
                q=qa(p,LineString(base.metric(ll)))
                if q["ok"]:
                    opts[i]=[base.feature(ll,props|q|{"leg":i+1,"time_ms":sum(f["properties"]["time_ms"] for f in chosen),
                      "distance_m":sum(f["properties"]["distance_m"] for f in chosen),"method":"ordered_split_retry"})]
    selected=choose(opts)
    result=props|{"reference_km":round(src.length/1000,3),"legs":n,"routed_legs":sum(bool(o) for o in opts),
                   "failed_legs":[i+1 for i,o in enumerate(opts) if not o],"complete":False}
    fragments=[f for o in opts for f in o]
    if selected:
        merged=join(selected)
        if merged:
            coords,seam=merged
            q=qa(src,LineString(base.metric(coords)))
            if q["ok"]:
                result.update(complete=True,qa=q,max_seam_m=round(seam,2),
                  distance_m=round(sum(f["properties"]["distance_m"] for f in selected),1),
                  time_ms=sum(f["properties"]["time_ms"] for f in selected))
                return result,fragments,base.feature(coords,result|{"status":"ordered_candidate_not_service_verified"})
    result["blocker"]="failed_legs" if result["failed_legs"] else "seam_or_full_path_QA"
    return result,fragments,None

def main():
    source=load("raster-corridors.geojson")["features"]
    matcher=Matcher(load("osm-roads.json")["elements"])
    rows=list(csv.DictReader((base.ROOT/"data/corta_distancia/ordered_pattern_endpoints.csv").open()))
    results=[];refs=[];fragments=[];complete=[];prior=defaultdict(set)
    for row in rows:
        rid=row["id"]
        g,lines=graph([f for f in source if f["properties"]["id"]==rid])
        a=nearest(g,[float(row["start_lon"]),float(row["start_lat"])])
        b=nearest(g,[float(row["end_lon"]),float(row["end_lat"])])
        paths=alternatives(g,a,b,lines,prior[rid])
        for i,path in enumerate(paths,1):
            src=reference(path,lines)
            props={"id":rid,"pattern":row["pattern"],"alternative":i,"status":"hypothesis",
                   "endpoint_evidence":row["evidence"],"source_edges":[list(e) for e in path[1::2]]}
            refs.append(base.feature(base.inverse(src.coords),props))
            result,fs,full=test(src,matcher,props)
            results.append(result);fragments.extend(fs)
            print("ORDERED",json.dumps({k:v for k,v in result.items() if k!="source_edges"}),flush=True)
            if full:
                complete.append(full)
                prior[rid].update(path[1::2])
                break
    base.save_geo("ordered-reference-paths.geojson",refs)
    base.save_geo("ordered-pattern-fragments.geojson",fragments)
    base.save_geo("ordered-complete-candidates.geojson",complete)
    (OUT/"ordered-pattern-results.json").write_text(json.dumps(results,indent=2))
    print("ORDERED-TOTAL",len(complete),"complete candidates from",len(rows),"endpoint hypotheses; route operation and branch order not confirmed",flush=True)
if __name__=="__main__":
    main()
