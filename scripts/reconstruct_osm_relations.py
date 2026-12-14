"""Reconstruct source-backed OSM bus corridors, not confirmed service patterns."""
import csv
import hashlib
import json
import math
import os
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
import networkx as nx
import numpy as np
import requests
from shapely.geometry import LineString, Point
from shapely.ops import substring
from scipy.spatial import cKDTree
import reconstruct_corta_distancia as base
from audit_osm_bus_relations import attribution, expand, SHA

OUT=base.ROOT/"osm-corridor-review"
OUT.mkdir(exist_ok=True)
SOURCE=base.OUT
ROADS_HASH="fef847b8ac188fdb99dfb06685be798a8bbb3ce9269c511a8ed7af6530cd0c7f"
def distance(a,b):
    return float(np.linalg.norm(base.metric([a])[0]-base.metric([b])[0]))

def load(name,sha=None):
    raw=(SOURCE/name).read_bytes()
    if sha and hashlib.sha256(raw).hexdigest()!=sha:
        raise ValueError("Source changed: "+name)
    return json.loads(raw)

def recover_ways(elements,index):
    source={}
    for e in elements:
        if attribution(e["tags"])[0]=="Concorde":continue
        for parent,m in expand(e,index)[0]:
            if m["type"]=="way" and m.get("geometry"):
                if m["ref"] in source and source[m["ref"]]!=m["geometry"]:
                    raise ValueError("Conflicting source geometry")
                source[m["ref"]]=m["geometry"]
    old=load("osm-exact-topology.json")["elements"]
    verified={w["id"]:w for w in old if w["id"] in source and w["geometry"]==source[w["id"]] and len(w["nodes"])==len(w["geometry"])}
    initial=len(verified)
    missing=sorted(source.keys()-verified.keys())
    url=(os.getenv("API_OVERPASS") or "").rstrip("/")
    if not url:raise SystemExit("Private Overpass URL missing")
    if not url.endswith("/interpreter"):url+="/interpreter"
    headers={k:v for k,v in base.HEADERS.items() if k.lower()!="content-type"}
    headers["Content-Type"]="application/x-www-form-urlencoded"
    for pos in range(0,len(missing),100):
        batch=missing[pos:pos+100]
        query="[out:json][timeout:60];way(id:"+",".join(map(str,batch))+");out body geom;"
        r=requests.post(url,headers=headers,data={"data":query},timeout=(15,100),allow_redirects=False)
        r.raise_for_status()
        data=r.json()
        if data.get("remark"):raise ValueError("Incomplete Overpass response")
        for w in data["elements"]:
            if w["id"] in source and w.get("geometry")==source[w["id"]] and len(w.get("nodes",[]))==len(w["geometry"]):
                verified[w["id"]]=w
    report={"unique_ways":len(source),"previously_verified":initial,"newly_verified":len(verified)-initial,
            "verified":len(verified),"missing_ids":sorted(source.keys()-verified.keys())}
    (OUT/"topology.json").write_text(json.dumps(report,indent=2))
    print("RELATION-TOPOLOGY",json.dumps(report),flush=True)
    return verified

def directions(w):
    t=w.get("tags",{})
    if not t.get("highway"):return set()
    access=next((t[k] for k in ("bus","psv","motor_vehicle","vehicle","access") if k in t),"yes")
    if access in ("no","private"):return set()
    val=next((t[k] for k in ("oneway:bus","oneway:psv","oneway") if k in t),
        "yes" if t.get("junction")=="roundabout" or t.get("highway")=="motorway" else "no")
    if val in ("yes","1","true"):return {1}
    if val=="-1":return {-1}
    if val in ("reversible","alternating"):return set()
    return {1,-1}

def member_graph(members,ways):
    g=nx.Graph()
    for _,m in members:
        w=ways.get(m["ref"]) if m["type"]=="way" else None
        if w is None:continue
        ns=w["nodes"];ll=[(p["lon"],p["lat"]) for p in w["geometry"]]
        for u,v,a,b in zip(ns,ns[1:],ll,ll[1:]):
            if u==v or a==b:continue
            g.add_node(u,ll=a);g.add_node(v,ll=b)
            if g.has_edge(u,v):
                g[u][v]["way_ids"].add(w["id"])
            else:g.add_edge(u,v,length=distance(a,b),way_ids={w["id"]})
    return g

def chains(g):
    used=set()
    def walk(a,b):
        path=[a,b];used.add(frozenset((a,b)))
        while g.degree[b]==2:
            c=next(iter(set(g[b])-{a}))
            edge=frozenset((b,c))
            if edge in used:break
            used.add(edge);path.append(c);a,b=b,c
        return path
    for a in sorted(g):
        if g.degree[a]!=2:
            for b in sorted(g[a]):
                if frozenset((a,b)) not in used:yield walk(a,b)
    for a in sorted(g):
        for b in sorted(g[a]):
            if frozenset((a,b)) not in used:yield walk(a,b)

def request(points):
    r=requests.post(base.URL,headers=base.HEADERS,json={"profile":"bus","points":points,
        "points_encoded":False,"instructions":False,"calc_points":True},timeout=(10,40),allow_redirects=False)
    if r.status_code!=200:return None
    p=r.json()["paths"][0]
    ll=p["points"]["coordinates"]
    if len(ll)<2 or len(p["snapped_waypoints"]["coordinates"])!=len(points):return None
    return p

def qa(ref,line):
    a=base.line_samples(ref,5);b=base.line_samples(line,5)
    ab=cKDTree(b).query(a)[0];ba=cKDTree(a).query(b)[0]
    p95=float(max(np.percentile(ab,95),np.percentile(ba,95)))
    maxdev=float(max(ab.max(),ba.max()))
    ratio=line.length/ref.length
    end=max(np.linalg.norm(a[0]-b[0]),np.linalg.norm(a[-1]-b[-1]))
    return {"ok":bool(p95<=20 and maxdev<=50 and .85<=ratio<=1.20 and end<=15),
        "p95_m":round(p95,1),"max_m":round(maxdev,1),"length_ratio":round(ratio,3),"end_gap_m":round(float(end),1)}

def anchors(line,spacing):
    # Include observed turns as well as regular points; preserve loop traversal.
    simple=line.simplify(7,preserve_topology=False)
    ds={0.0,line.length,*np.arange(spacing,line.length,spacing)}
    # Projection ambiguous on repeated roads; use only regular samples on loops.
    if line.is_simple:
        ds.update(line.project(Point(p)) for p in simple.coords)
    keep=[0.0]
    for d in sorted(ds)[1:-1]:
        if d-keep[-1]>=20 and line.length-d>=20:keep.append(float(d))
    keep.append(line.length)
    return base.inverse([line.interpolate(d).coords[0] for d in keep])

def route_source(ll):
    ref=LineString(base.metric(ll))
    if ref.length<50:return None
    cuts=np.linspace(0,ref.length,max(2,math.ceil(ref.length/1800)+1))
    result=[];time=0;length=0;checks=[]
    try:
        for a,b in zip(cuts,cuts[1:]):
            part=substring(ref,float(a),float(b))
            accepted=None
            for spacing in (220,100):
                points=anchors(part,spacing)
                if len(points)>45:continue
                p=request(points)
                if p is None:continue
                target=LineString(base.metric(p["points"]["coordinates"]))
                check=qa(part,target)
                snap=float(np.linalg.norm(base.metric(points)-base.metric(p["snapped_waypoints"]["coordinates"]),axis=1).max())
                if check["ok"] and snap<=20:
                    accepted=p;break
            if accepted is None:return None
            cc=accepted["points"]["coordinates"]
            if result and distance(result[-1],cc[0])>5:return None
            result.extend(cc if not result or distance(result[-1],cc[0])>.01 else cc[1:])
            time+=accepted["time"];length+=accepted["distance"]
        check=qa(ref,LineString(base.metric(result)))
        if check["ok"]:return result,check|{"distance_m":round(length,1),"time_ms":int(time)}
    except (requests.RequestException,ValueError,TypeError,KeyError,IndexError):
        return None
    return None

def ordered_runs(members,ways):
    """Orient the existing member sequence with minimum gap, respecting tags/roles."""
    if any(m["type"]=="way" and m["ref"] not in ways for _,m in members):return None
    mm=[m for _,m in members if m["type"]=="way"]
    if not mm:return None
    states=[]
    for i,m in enumerate(mm):
        w=ways[m["ref"]];allowed=directions(w)
        if m.get("role")=="forward":allowed&={1}
        if m.get("role")=="backward":allowed&={-1}
        new=[]
        for d in sorted(allowed):
            ll=[(p["lon"],p["lat"]) for p in w["geometry"]]
            if d==-1:ll.reverse()
            if i==0:new.append((0,[ll],[]));continue
            opts=[]
            for score,parts,gaps in states:
                gap=distance(parts[-1][-1],ll[0])
                opts.append((score+gap,parts+[ll],gaps+[gap]))
            if opts:new.append(min(opts,key=lambda x:x[0]))
        states=new
        if not states:return None
    _,parts,gaps=min(states,key=lambda x:x[0])
    runs=[parts[0][:]]
    for part,gap in zip(parts[1:],gaps):
        if gap<=.1:runs[-1].extend(part[1:])
        else:runs.append(part[:])
    return runs,gaps

def bridge(a,b):
    direct=distance(a,b)
    if direct>1000:return None
    try:
        p=request([a,b])
        if p is None:return None
        ll=p["points"]["coordinates"]
        if distance(a,ll[0])>5 or distance(b,ll[-1])>5:return None
        if p["distance"]>1.8*direct+100:return None
        return ll,p["distance"],p["time"]
    except (requests.RequestException,ValueError,TypeError,KeyError,IndexError):return None

def try_ordered(members,ways,props):
    plan=ordered_runs(members,ways)
    if plan is None:return None,{"ordered_status":"unavailable"}
    runs,gaps=plan
    source_m=sum(LineString(base.metric(ll)).length for ll in runs)
    row={"ordered_runs":len(runs),"ordered_gap_sum_m":round(sum(gaps),1),"ordered_max_gap_m":round(max(gaps,default=0),1)}
    if max(gaps,default=0)>1000 or sum(gaps)>.30*source_m or source_m<1000:
        return None,row|{"ordered_status":"too_fragmented_or_short"}
    ll=[];added=[];time=0;length=0
    for run in runs:
        result=route_source(run)
        if not result:return None,row|{"ordered_status":"source_run_not_bus_verified"}
        cc,q=result
        if ll and distance(ll[-1],cc[0])>5:
            b=bridge(ll[-1],cc[0])
            if not b:return None,row|{"ordered_status":"gap_not_bus_verified"}
            bc,bl,bt=b;ll.extend(bc);added.append(round(bl,1));length+=bl;time+=bt
        ll.extend(cc);length+=q["distance_m"];time+=q["time_ms"]
    if sum(added)>.35*source_m:return None,row|{"ordered_status":"too_much_inferred"}
    return base.feature(ll,props|row|{"status":"ordered_relation_candidate_not_service_verified",
        "source_member_length_m":round(source_m,1),"inserted_gap_m":round(sum(added),1),
        "inserted_gap_lengths_m":added,"distance_m":round(length,1),"time_ms":int(time)}),row|{"ordered_status":"candidate"}

def main():
    es=load("osm-routes.json",SHA)["elements"];index={e["id"]:e for e in es}
    ways=recover_ways(es,index)
    all_chains=[];rows=[];ordered=[];jobs={};refrows=[]
    for e in sorted(es,key=lambda x:x["id"]):
        op,basis=attribution(e["tags"])
        if op=="Concorde":continue
        members,missing=expand(e,index)
        if sum(m["type"]=="way" for _,m in members)<2:continue
        g=member_graph(members,ways)
        props={"relation_id":e["id"],"operator":op,"operator_basis":basis,"ref":e["tags"].get("ref",""),"name":e["tags"].get("name",""),"service_verified":False}
        total=sum(v["length"] for _,_,v in g.edges(data=True))
        rr=[]
        for j,path in enumerate(chains(g),1):
            ll=[g.nodes[n]["ll"] for n in path]
            l=sum(g[a][b]["length"] for a,b in zip(path,path[1:]))
            p=props|{"chain":j,"source_length_m":round(l,1),"member_way_ids":sorted(set().union(*(g[a][b]["way_ids"] for a,b in zip(path,path[1:]))))}
            k=min(tuple(ll),tuple(ll[::-1]))
            rr.append((p,k,ll,l))
            if l>=100:jobs[k]=list(k)
        refrows.append((e,props,members,missing,rr,total,nx.number_connected_components(g)))
    print("RELATION-CHAINS",len(jobs),"unique chains at least 100 m",flush=True)
    def task(item):
        k,ll=item
        return k,[(d,r) for d in (1,-1) if (r:=route_source(ll if d==1 else ll[::-1])) is not None]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=dict(pool.map(task,jobs.items()))
    for e,props,members,missing,rr,total,components in refrows:
        covered=0;passed=0
        for p,k,ll,l in rr:
            opts=results.get(k,[])
            if opts:covered+=l;passed+=1
            for d,(cc,q) in opts:
                all_chains.append(base.feature(cc,p|q|{"status":"bus_corridor_candidate_not_service_verified","direction_hypothesis":d if tuple(ll)==k else -d}))
        f,o=try_ordered(members,ways,props) if not missing else (None,{"ordered_status":"missing_nested_relation"})
        if f:ordered.append(f)
        row=props|{"source_km":round(total/1000,3),"components":components,"chains":len(rr),
            "routed_chains":passed,"routed_source_km":round(covered/1000,3),
            "routed_source_pct":round(covered/total*100,1) if total else 0}|o
        rows.append(row);print("RELATION-RESULT",json.dumps(row,ensure_ascii=False),flush=True)
    def save(name,features):
        (OUT/name).write_text(json.dumps({"type":"FeatureCollection","attribution":"© OpenStreetMap contributors (ODbL)","features":features},ensure_ascii=False,separators=(",",":"))+"\n")
    save("bus-verified-corridors.geojson",all_chains);save("ordered-relation-candidates.geojson",ordered)
    (OUT/"relation-reconstruction.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
    fields=sorted({k for r in rows for k in r})
    with (OUT/"relation-reconstruction.csv").open("w") as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)
    print("RELATION-TOTAL",json.dumps({"relations":len(rows),"unique_tested_chains":len(jobs),
        "verified_unique_chains":sum(bool(v) for v in results.values()),
        "ordered_candidates":len(ordered),"ordered_status":dict(Counter(r["ordered_status"] for r in rows))}),flush=True)
    # Compact ordered candidates and inventory persisted separately after review.
    import base64
    for name in ("topology.json","ordered-relation-candidates.geojson","bus-verified-corridors.geojson","relation-reconstruction.json","relation-reconstruction.csv"):
        raw=(OUT/name).read_bytes();enc=base64.b64encode(raw).decode()
        parts=[enc[i:i+6000] for i in range(0,len(enc),6000)]
        print("RELATION-MANIFEST",json.dumps({"file":name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"parts":len(parts)}))
        for i,p in enumerate(parts):print("RELATION-PART",name,i,p)
if __name__=="__main__":main()
