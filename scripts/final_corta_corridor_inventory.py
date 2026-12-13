"""Final bounded corridor audit; produces reviewable shapes, not an approved GTFS.

Route order/terminals are hypotheses from the published raster maps.
OSM coordinate topology is only a way to propose anchors. GraphHopper is the
actual directed bus router. No route is fabricated by joining disconnected legs.
"""
import csv
import hashlib
import itertools
import json
import math
from collections import defaultdict, Counter
import networkx as nx
import numpy as np
import requests
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, MultiLineString
from shapely.ops import unary_union
import reconstruct_corta_distancia as base
from recover_corta_osm_corridors import Matcher, qa
from repair_corta_directed_roads import road_anchors

OUT=base.OUT
REF_NAMES=("ordered-reference-paths.geojson","remaining-reference-paths.geojson","acacios-reference-paths.geojson")
def load(name):
    return json.loads((OUT/name).read_text())
def features(name):
    return load(name)["features"]
def key(p):
    return p["id"],p["pattern"]
def samples(line, spacing):
    return base.line_samples(line,spacing)
def coords(f):
    return LineString(base.metric(f["geometry"]["coordinates"]))

def road_graph(matcher,union):
    # Use the entire colored union, not the shortest path through its branches.
    graph=nx.DiGraph()
    for i in matcher.tree.query(union,predicate="dwithin",distance=220):
        u,v,a,b,wid,one=matcher.edges[i]
        # Matcher constructed directed access edges from the private OSM snapshot.
        l=matcher.lines[i]
        dev=l.interpolate(.5,normalized=True).distance(union)
        w=l.length*(1+min((dev/22)**2,100))
        attrs={"weight":w,"length":l.length,"dev":dev,"way":wid}
        for s,t in ((u,v),) if one in ("yes","true","1") else ((v,u),) if one=="-1" else ((u,v),(v,u)):
            if not graph.has_edge(s,t) or graph[s][t]["weight"]>w:
                graph.add_edge(s,t,**attrs)
        graph.nodes[u]["xy"]=a
        graph.nodes[v]["xy"]=b
    return graph

def directed_path(graph,ref,bias):
    nodes=list(graph)
    xy=np.array([graph.nodes[n]["xy"] for n in nodes])
    tree=cKDTree(xy)
    ref_samples=samples(ref,20)
    rt=cKDTree(ref_samples)
    dist,progress=rt.query(xy)
    D=dict(zip(nodes,dist)); P=dict(zip(nodes,progress))
    start,end=ref.coords[0],ref.coords[-1]
    aa=tree.query_ball_point(start,60)
    bb=tree.query_ball_point(end,60)
    if not aa or not bb:return None
    g=graph.copy()
    for i in aa:
        g.add_edge("start",nodes[i],weight=8*float(np.linalg.norm(xy[i]-start)),virtual=True)
    for i in bb:
        g.add_edge(nodes[i],"end",weight=8*float(np.linalg.norm(xy[i]-end)),virtual=True)
    def weight(u,v,attrs):
        if attrs.get("virtual"):return attrs["weight"]
        back=max(0,P[u]-P[v]-3)*20
        return attrs["weight"]+attrs["length"]*bias*min((D[u]/35)**2,40)+back*.5*bias
    try:
        path=nx.shortest_path(g,"start","end",weight=weight)[1:-1]
    except (nx.NetworkXNoPath,nx.NodeNotFound):
        return None
    if len(path)<2:return None
    return LineString([graph.nodes[n]["xy"] for n in path])

def anchors(line,spacing):
    # Stay below common route API via-point limits.
    count=max(2,min(45,math.ceil(line.length/spacing)+1))
    return base.inverse([line.interpolate(s).coords[0] for s in np.linspace(0,line.length,count)])

def gh(ref,union,points,method,props):
    try:
        r=requests.post(base.URL,headers=base.HEADERS,json={"profile":"bus","points":points,
          "points_encoded":False,"instructions":False,"calc_points":True},timeout=(10,45),allow_redirects=False)
        if r.status_code!=200:return None,{"method":method,"http":r.status_code}
        p=r.json()["paths"][0]
        ll=p["points"]["coordinates"]
        snaps=p["snapped_waypoints"]["coordinates"]
        if len(ll)<2 or len(snaps)!=len(points):return None,{"method":method,"error":"invalid response"}
        line=LineString(base.metric(ll))
        q=qa(ref,line)
        end=max(Point(ref.coords[0]).distance(Point(line.coords[0])),Point(ref.coords[-1]).distance(Point(line.coords[-1])))
        snap=float(np.linalg.norm(base.metric(points)-base.metric(snaps),axis=1).max())
        rs=samples(ref,10); ls=samples(line,10)
        d=np.array([Point(x).distance(union) for x in ls])
        cov=float(np.mean(cKDTree(ls).query(rs)[0]<=50)*100)
        p95=float(np.percentile(d,95)); maxdev=float(d.max())
        strict=q["ok"] and end<=50 and snap<=50
        # Review geometry is intentionally a separate class, not a waiver.
        review=end<=100 and snap<=100 and p95<=100 and maxdev<=500 and .65<=q["length_ratio"]<=1.50 and cov>=75
        status="strict_geometry_candidate" if strict else "review_required" if review else "rejected"
        m=props|q|{"method":method,"status":status,"union_p95_m":round(p95,1),"union_max_m":round(maxdev,1),
          "reference_coverage_50m_pct":round(cov,1),"directed_endpoint_gap_m":round(end,1),
          "anchor_snap_m":round(snap,1),"distance_m":round(float(p["distance"]),1),"time_ms":int(p["time"])}
        return base.feature(ll,m),m
    except (requests.RequestException,ValueError,TypeError,KeyError,IndexError) as e:
        return None,{"method":method,"error":type(e).__name__}

def rank(f):
    p=f["properties"]
    return ({"strict_geometry_candidate":0,"review_required":1,"rejected":2}[p["status"]],
        -p["reference_coverage_50m_pct"],p["union_p95_m"],p["p95_m"],p["union_max_m"])

def main():
    src=features("raster-corridors.geojson")
    ac=features("acacios-recalibrated-corridors.geojson")
    refs=[f for name in REF_NAMES for f in features(name)]
    existing=features("directed-complete-candidates.geojson")
    assert len(existing)==1
    oldkeys={key(f["properties"]) for f in existing}
    assert len({f["properties"]["id"] for f in refs})==16
    roads=load("osm-roads.json")["elements"]
    matcher=Matcher(roads)
    maps=defaultdict(list)
    for f in src:
        if f["properties"]["id"]!="CD-WEB-07":maps[f["properties"]["id"]].append(coords(f))
    maps["CD-WEB-07"]=[coords(f) for f in ac]
    by=defaultdict(list)
    for f in refs:by[key(f["properties"])].append(f)
    strict=existing[:]; review=[]; rejected=[]; inventory=[]
    for rid in sorted(maps):
        union=unary_union(maps[rid])
        g=road_graph(matcher,union)
        for k,ff in sorted(by.items()):
            if k[0]!=rid:continue
            if k in oldkeys:
                inventory.append({"id":rid,"pattern":k[1],"status":"strict_geometry_candidate","method":"retained_prior","distance_m":existing[0]["properties"]["distance_m"]})
                continue
            outputs=[]; trials=[]
            # Compare whole directed network paths with sparse anchors to the
            # original ordered hypothesis; try at most two alternatives.
            for f in sorted(ff,key=lambda f:f["properties"].get("alternative",1))[:2]:
                ref=coords(f)
                props={"id":rid,"pattern":k[1],"alternative":f["properties"].get("alternative",1),
                       "reference_km":round(ref.length/1000,3),"source":"operator raster / private GraphHopper / OSM",
                       "service_verified":False}
                variants=[]
                for b in (.12,1.0):
                    road=directed_path(g,ref,b)
                    if road is not None and .60<=road.length/ref.length<=1.6:
                        for spacing in (800,400):
                            variants.append(("union_directed_"+str(b)+"_"+str(spacing),anchors(road,spacing)))
                # Sparse source-derived anchors; no indiscriminate shortest
                # path between the terminal points alone.
                for spacing in (900,450):
                    obs=road_anchors(ref,matcher,spacing)
                    if obs:
                        pp=[base.inverse([ref.coords[0]])[0],*[x[0] for x in obs],base.inverse([ref.coords[-1]])[0]]
                        if len(pp)<=45:variants.append(("source_direction_"+str(spacing),pp))
                    variants.append(("source_sparse_"+str(spacing),anchors(ref,spacing)))
                for method,points in variants:
                    shape,m=gh(ref,union,points,method,props)
                    trials.append(m)
                    if shape:outputs.append(shape)
                    if shape and m["status"]=="strict_geometry_candidate":break
                if any(x["properties"]["status"]=="strict_geometry_candidate" for x in outputs):break
            best=min(outputs,key=rank,default=None)
            if best:
                p=best["properties"]
                {"strict_geometry_candidate":strict,"review_required":review,"rejected":rejected}[p["status"]].append(best)
                row=p.copy()
            else:row={"id":rid,"pattern":k[1],"status":"no_router_path"}
            row["attempts"]=len(trials)
            row["http_errors"]=dict(Counter(str(t["http"]) for t in trials if "http" in t))
            inventory.append(row)
            print("FINAL-CANDIDATE",json.dumps(row),flush=True)
        chosen=[coords(f) for f in strict+review if f["properties"]["id"]==rid]
        # Length-weighted raster union coverage, not confirmation of a loop.
        if chosen:
            pts=np.concatenate([samples(l,10) for l in chosen])
            tree=cKDTree(pts)
            pieces=list(union.geoms) if hasattr(union,"geoms") else [union]
            covered=sum(l.length*float(np.mean(tree.query(samples(l,10))[0]<=50)) for l in pieces)
            print("FINAL-MAP",rid,round(100*covered/union.length,1),"percent of raster union near strict/review shapes",flush=True)
        else:print("FINAL-MAP",rid,0,flush=True)
    base.save_geo("final-strict-candidates.geojson",strict)
    base.save_geo("final-editor-review-candidates.geojson",review)
    base.save_geo("final-rejected-candidates.geojson",rejected)
    (OUT/"final-corridor-inventory.json").write_text(json.dumps(inventory,ensure_ascii=False,indent=2))
    fields=sorted({k for r in inventory for k in r})
    with (OUT/"final-corridor-inventory.csv").open("w") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(inventory)
    print("FINAL-TOTAL",len(inventory),dict(Counter(r["status"] for r in inventory)),flush=True)
    print("No confirmed GTFS service patterns or boarding permissions; all results classified explicitly.")
if __name__=="__main__":main()
