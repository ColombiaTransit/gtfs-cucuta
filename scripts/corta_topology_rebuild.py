"""Exact OSM topology where available; GraphHopper still validates bus routing.

No invented service patterns. If the private router lacks Venezuela, retain
a separately labeled OSM path for editor review, with no fabricated drive time.
"""
import json
import math
from collections import defaultdict, Counter
import networkx as nx
import numpy as np
from shapely.geometry import LineString, Point
from shapely.ops import unary_union
import requests
import reconstruct_corta_distancia as base
from recover_corta_osm_corridors import Matcher, qa
from final_corta_corridor_inventory import load,features,coords,key,anchors,gh,rank,directed_path

OUT=base.OUT
REF_NAMES=("ordered-reference-paths.geojson","remaining-reference-paths.geojson","acacios-reference-paths.geojson")
def graph(matcher,union):
    g=nx.DiGraph()
    for i in matcher.tree.query(union,predicate="dwithin",distance=450):
        u,v,a,b,wid,one=matcher.edges[i]
        l=matcher.lines[i]
        dev=l.interpolate(.5,normalized=True).distance(union)
        w=l.length*(1+min((dev/22)**2,100))
        attrs={"weight":w,"length":l.length,"dev":dev,"way":wid}
        directions=((u,v),) if one in ("yes","true","1") else ((v,u),) if one=="-1" else ((u,v),(v,u))
        for s,t in directions:
            if not g.has_edge(s,t) or g[s][t]["weight"]>w:g.add_edge(s,t,**attrs)
        g.nodes[u]["xy"]=a;g.nodes[v]["xy"]=b
    return g

def anchor_variants(road):
    # Sparse observations on the road line, not at every junction.
    for spacing in (1100,750,450):
        yield "exact_osm_"+str(spacing),anchors(road,spacing)
    simple=road.simplify(18,preserve_topology=False)
    ds=sorted({0.0,road.length,*[road.project(Point(x)) for x in simple.coords]})
    keep=[0.0]
    for d in ds[1:-1]:
        if d-keep[-1]>=180 and road.length-d>=180:keep.append(d)
    keep.append(road.length)
    if 2<len(keep)<=45:
        yield "exact_osm_turns",base.inverse([road.interpolate(d).coords[0] for d in keep])

def main():
    report=load("exact-topology-report.json")
    verified=load("osm-exact-topology.json")["elements"]
    original=load("osm-roads.json")["elements"]
    exact=report["coverage_pct"]>=95 and bool(verified)
    # If topology acquisition is incomplete, use coordinate-only candidates
    # only as via-point proposals. Joining grade-separated roads is not evidence.
    roads=verified if exact else original
    matcher=Matcher(roads)
    print("REBUILD-TOPOLOGY",len(roads),"ways; exact_node_topology",exact,flush=True)
    maps=defaultdict(list)
    for f in features("raster-corridors.geojson"):
        if f["properties"]["id"]!="CD-WEB-07":maps[f["properties"]["id"]].append(coords(f))
    maps["CD-WEB-07"]=[coords(f) for f in features("acacios-recalibrated-corridors.geojson")]
    refs=defaultdict(list)
    for name in REF_NAMES:
        for f in features(name):refs[key(f["properties"])].append(f)
    prior={}
    for name in ("final-strict-candidates.geojson","final-editor-review-candidates.geojson","final-rejected-candidates.geojson"):
        for f in features(name):prior[key(f["properties"])]=f
    assert len(prior)==30
    rows=[];final=[];osm=[];improved=0
    for rid in sorted(maps):
        union=unary_union(maps[rid])
        g=graph(matcher,union)
        for k,ff in sorted(refs.items()):
            if k[0]!=rid:continue
            old=prior[k]
            # Retain strict prior path. Do not lose previous improvements.
            if old["properties"].get("ok") is True or (rid=="CD-WEB-12" and k[1]=="A"):
                final.append(old)
                rows.append({"id":rid,"pattern":k[1],"status":"strict_geometry_candidate","method":"retained_prior","distance_m":old["properties"]["distance_m"]})
                continue
            candidates=[];osm_candidates=[];attempts=0
            for f in sorted(ff,key=lambda x:x["properties"].get("alternative",1))[:2]:
                ref=coords(f)
                props={"id":rid,"pattern":k[1],"alternative":f["properties"].get("alternative",1),
                       "reference_km":round(ref.length/1000,3),"service_verified":False,
                       "source":"operator raster / private Overpass / private GraphHopper"}
                for bias in (.1,.8,2.0):
                    road=directed_path(g,ref,bias)
                    if road is None:continue
                    q=qa(ref,road)
                    if not .65<=q["length_ratio"]<=1.50:continue
                    # OSM-only road candidates for border review require real
                    # topology, not coordinate-only connectivity.
                    if exact and rid in ("CD-WEB-14","CD-WEB-15","CD-WEB-16"):
                        osm_candidates.append(base.feature(base.inverse(road.coords),props|q|{
                            "status":"osm_topology_candidate_not_bus_router_verified",
                            "turn_restrictions_verified":False,"distance_m":round(road.length,1),
                            "source":"operator raster / private Overpass exact OSM nodes"}))
                    # Avoid trying grossly different OSM paths on the bus router.
                    if q["p95_m"]>250 or q["max_m"]>1000:continue
                    for method,points in anchor_variants(road):
                        if len(points)>45:continue
                        attempts+=1
                        shape,m=gh(ref,union,points,method,props)
                        if shape:candidates.append(shape)
                        if shape and m["status"]=="strict_geometry_candidate":break
                    if any(x["properties"]["status"]=="strict_geometry_candidate" for x in candidates):break
                if any(x["properties"]["status"]=="strict_geometry_candidate" for x in candidates):break
            best=min([old,*candidates],key=rank)
            if best is not old:improved+=1
            final.append(best)
            row={**best["properties"],"topology_attempts":attempts,"improved":best is not old}
            if osm_candidates:
                winner=min(osm_candidates,key=lambda f:(not f["properties"]["ok"],f["properties"]["p95_m"],f["properties"]["max_m"]))
                osm.append(winner)
                row["osm_candidate"]={k:v for k,v in winner["properties"].items() if k in ("ok","p95_m","max_m","length_ratio","endpoint_gap_m","distance_m")}
            rows.append(row)
            print("REBUILD-CANDIDATE",json.dumps({k:v for k,v in row.items() if k not in ("source",)}),flush=True)
    strict=[];review=[];rejected=[]
    for f in final:
        p=f["properties"]
        if p.get("status")=="strict_geometry_candidate" or (p["id"],p["pattern"])==("CD-WEB-12","A"):strict.append(f)
        elif p["status"]=="review_required":review.append(f)
        else:rejected.append(f)
    base.save_geo("topology-strict-candidates.geojson",strict)
    base.save_geo("topology-editor-candidates.geojson",review)
    base.save_geo("topology-rejected-candidates.geojson",rejected)
    base.save_geo("topology-osm-border-candidates.geojson",osm)
    (OUT/"topology-final-inventory.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    print("REBUILD-TOTAL",json.dumps({"patterns":len(final),"strict":len(strict),"review":len(review),"rejected":len(rejected),"osm_border":len(osm),"improved":improved,"exact_topology":exact}),flush=True)
    print("No operational route, stop, or schedule approval is inferred.")
if __name__=="__main__":main()
