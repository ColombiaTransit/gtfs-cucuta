"""Batch candidate routing for remaining Corta Distancia maps.

Raster endpoints are visual hypotheses. No schedule, route direction or
boarding location is inferred from proximity. Every accepted path must pass
the existing bidirectional geometric gate, and branch coverage is reported.
"""
import json, hashlib, math
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import networkx as nx
from shapely.geometry import LineString, Point
from shapely.ops import unary_union
import reconstruct_corta_distancia as base
from recover_corta_osm_corridors import Matcher, qa
from review_corta_gaps import route
from repair_corta_directed_roads import road_anchors

OUT=base.OUT
# Visual extreme/corridor anchors, not confirmed operator stops.
ENDPOINTS={
"CD-WEB-02": ([-72.475722772,7.809440777],[-72.487395810,7.946324756],"both"),
"CD-WEB-03": ([-72.475722961,7.809441088],[-72.492374115,7.929322651],"both"),
"CD-WEB-04": ([-72.475722961,7.809441088],[-72.490314178,7.935103295],"both"),
"CD-WEB-05": ([-72.473147958,7.783419984],[-72.492373971,7.929322493],"both"),
"CD-WEB-09": ([-72.455123400,7.817093644],[-72.490142441,7.934763168],"both"),
"CD-WEB-11": ([-72.454258556,7.819431282],[-72.501254611,7.921976146],"both"),
"CD-WEB-13": ([-72.484707444,7.853995245],[-72.507596184,7.895203252],"both"),
"CD-WEB-14": ([-72.435496888,7.826368765],[-72.517894456,7.908104155],"map_order"),
"CD-WEB-15": ([-72.508230861,7.895169503],[-72.436564833,7.825345855],"map_order"),
"CD-WEB-16": ([-72.507476360,7.895341221],[-72.435319292,7.826287381],"both"),
}
# CD-WEB-07 has low calibration score and requires separate review.
def load(name,digest=None):
    raw=(OUT/name).read_bytes()
    if digest and hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("Source hash mismatch "+name)
    return json.loads(raw)

def graph(features):
    g=nx.Graph()
    for f in features:
        coords=[tuple(x) for x in f["geometry"]["coordinates"]]
        for a,b in zip(coords,coords[1:]):
            if a!=b:g.add_edge(a,b,weight=float(np.linalg.norm(base.metric([a])[0]-base.metric([b])[0])))
    return g

def nearest(g,ll):
    xy=base.metric([ll])[0]
    v=min(g,key=lambda p:float(np.linalg.norm(base.metric([p])[0]-xy)))
    if np.linalg.norm(base.metric([v])[0]-xy)>2:raise ValueError("Endpoint changed")
    return v

def alternatives(g,a,b):
    first=nx.shortest_path(g,a,b,weight="weight")
    used={frozenset(e) for e in zip(first,first[1:])}
    def weight(u,v,attrs):return attrs["weight"]*(2.5 if frozenset((u,v)) in used else 1)
    alt=nx.shortest_path(g,a,b,weight=weight)
    paths=[first]
    if alt!=first and LineString(base.metric(alt)).length<1.6*LineString(base.metric(first)).length:
        paths.append(alt)
    return paths

def anchors(line,spacing):
    return base.inverse([line.interpolate(s).coords[0] for s in np.linspace(0,line.length,max(2,math.ceil(line.length/spacing)+1))])

def route_path(src,matcher,props):
    trials=[]
    matched=matcher.match(src)
    if matched is not None and qa(src,matched[0])["ok"]:
        for s in (500,300):
            trials.append(("whole_osm_"+str(s),anchors(matched[0],s)))
    for s in (600,350):
        obs=road_anchors(src,matcher,s)
        if obs:
            trials.append(("whole_directed_"+str(s),[base.inverse([src.coords[0]])[0],*[x[0] for x in obs],base.inverse([src.coords[-1]])[0]]))
        trials.append(("whole_raster_"+str(s),anchors(src,s)))
    for method,points in trials:
        if len(points)>100:continue
        f=route(src,points,props,method)
        if f:return f
    return None

def main():
    source=load("raster-corridors.geojson","c65021d0afb772e3014de09fd33704acd2cc6c8cd9c6f49e6f3758ac6333e923")["features"]
    matcher=Matcher(load("osm-roads.json","fef847b8ac188fdb99dfb06685be798a8bbb3ce9269c511a8ed7af6530cd0c7f")["elements"])
    results=[];refs=[];complete=[]
    for rid,(a,b,mode) in ENDPOINTS.items():
        ff=[f for f in source if f["properties"]["id"]==rid]
        g=graph(ff);aa,bb=nearest(g,a),nearest(g,b)
        total=sum(d["weight"] for _,_,d in g.edges(data=True))
        good_edges=set()
        for direction,start,end in ([("A",aa,bb),("B",bb,aa)] if mode=="both" else [("A",aa,bb)]):
            paths=alternatives(g,start,end)
            passed=False
            for i,path in enumerate(paths,1):
                line=LineString(base.metric(path))
                props={"id":rid,"pattern":direction,"alternative":i,"status":"visual_endpoint_hypothesis",
                       "reference_km":round(line.length/1000,3)}
                edges={frozenset(e) for e in zip(path,path[1:])}
                props["raster_edge_pct"]=round(100*sum(g.edges[tuple(e)]["weight"] for e in edges)/total,1)
                refs.append(base.feature(path,props))
                f=route_path(line,matcher,props)
                row=props|{"complete":bool(f)}
                if f:
                    f["properties"]["status"]="ordered_candidate_not_service_verified"
                    complete.append(f);good_edges|=edges
                    row.update({k:v for k,v in f["properties"].items() if k in ("distance_m","time_ms","p95_m","max_m","length_ratio","method")})
                    passed=True
                results.append(row)
                print("REMAINING",json.dumps(row),flush=True)
                if passed:break
        covered=sum(g.edges[tuple(e)]["weight"] for e in good_edges)
        print("MAP-COVERAGE",rid,round(100*covered/total,1),flush=True)
    base.save_geo("remaining-reference-paths.geojson",refs)
    base.save_geo("remaining-complete-candidates.geojson",complete)
    (OUT/"remaining-map-results.json").write_text(json.dumps(results,indent=2))
    print("REMAINING-TOTAL",len(complete),"complete endpoint hypotheses, no operational approval",flush=True)
if __name__=="__main__":main()
