"""Group historical OSM route codes without assuming service endpoints.

All 20 groups are audited. Source ways are deduplicated by actual node edges;
shared roads remain source evidence, not unique route identities. Only short
inter-component connectors are proposed and independently bus-routed.
"""
import base64,csv,hashlib,itertools,json,math,time
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import networkx as nx
import numpy as np
from shapely.geometry import LineString
import reconstruct_corta_distancia as base
import reconstruct_osm_relations as rec
from audit_osm_bus_relations import expand,SHA

ROOT=base.ROOT
OUT=ROOT/"osm-group-review"
OUT.mkdir(exist_ok=True)
LIMIT=250
def readcsv(name):
    with (ROOT/"data/osm_relations"/name).open(encoding="utf-8") as f:return list(csv.DictReader(f))

def feature(ll,p):
    return {"type":"Feature","properties":p,"geometry":{"type":"LineString","coordinates":ll}}
def save(name,features):
    (OUT/name).write_text(json.dumps({"type":"FeatureCollection","attribution":"© OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright","features":features},ensure_ascii=False,separators=(",",":"))+"\n")

def way_ids(members):
    return {m["ref"] for _,m in members if m["type"]=="way"}

def source_graph(ids,ways):
    u=nx.Graph();d=nx.DiGraph()
    for wid in sorted(ids):
        w=ways.get(wid)
        if w is None:continue
        ns=w["nodes"];ll=[(p["lon"],p["lat"]) for p in w["geometry"]]
        allowed=rec.directions(w)
        for a,b,x,y in zip(ns,ns[1:],ll,ll[1:]):
            if a==b or x==y:continue
            u.add_node(a,ll=x);u.add_node(b,ll=y)
            d.add_node(a,ll=x);d.add_node(b,ll=y)
            dist=rec.distance(x,y)
            if u.has_edge(a,b):u[a][b]["ways"].add(wid)
            else:u.add_edge(a,b,length=dist,ways={wid})
            for aa,bb,cc,dd in ((a,b,x,y),) if allowed=={1} else ((b,a,y,x),) if allowed=={-1} else ((a,b,x,y),(b,a,y,x)) if allowed=={1,-1} else ():
                if not d.has_edge(aa,bb):
                    d.add_edge(aa,bb,length=dist,weight=dist,source=True,coords=[cc,dd])
    return u,d

def propose(g):
    comps=sorted(nx.connected_components(g),key=lambda c:min(c))
    ends=[[n for n in sorted(c) if g.degree[n]==1] for c in comps]
    pairs=[]
    for i,j in itertools.combinations(range(len(comps)),2):
        options=[]
        for a,b in itertools.product(ends[i],ends[j]):
            dist=rec.distance(g.nodes[a]["ll"],g.nodes[b]["ll"])
            if 0.1<dist<=LIMIT:options.append((dist,a,b))
        # Do not try all parallel street pairs; preserve the two closest
        # plausible endpoint hypotheses per pair of components.
        pairs.extend((i,j,a,b,dist) for dist,a,b in sorted(options)[:2])
    return comps,ends,pairs

def check_link(job):
    key,aa,bb,dist=job
    try:
        p=rec.request([aa,bb])
        if not p:return key,None
        ll=p["points"]["coordinates"]
        end=max(rec.distance(aa,ll[0]),rec.distance(bb,ll[-1]))
        if end>5 or p["distance"]>1.5*dist+50:return key,None
        return key,{"coords":ll,"length":float(p["distance"]),"time_ms":int(p["time"]),"snap_m":round(end,2)}
    except (rec.requests.RequestException,ValueError,TypeError,KeyError,IndexError):
        return key,None

def path_options(d,g,ends):
    # Endpoints are source geometry extrema, never claimed operator termini.
    terminals=sorted({n for group in ends for n in group})
    rows=[]
    for a in terminals:
        _,paths=nx.single_source_dijkstra(d,a,weight="weight")
        for b in terminals:
            if a==b or b not in paths:continue
            path=paths[b]
            ed=[d[x][y] for x,y in zip(path,path[1:])]
            src=sum(e["length"] for e in ed if e["source"])
            gap=sum(e["length"] for e in ed if not e["source"])
            if src<1000 or gap>min(1000,.25*src):continue
            rows.append((src,gap,a,b,path))
    rows.sort(key=lambda r:(-r[0],r[1],r[2],r[3]))
    return rows

def route_path(d,row,props):
    src,gap,a,b,path=row
    ll=[];max_seam=0
    for x,y in zip(path,path[1:]):
        cc=d[x][y]["coords"]
        if ll:
            seam=rec.distance(ll[-1],cc[0]);max_seam=max(max_seam,seam)
            if seam>5:return None
            ll.extend(cc[1:] if seam<.01 else cc)
        else:ll.extend(cc)
    routed=rec.route_source(ll)
    if not routed:return None
    cc,q=routed
    return feature(cc,props|q|{"source_path_m":round(src,1),"inferred_connector_m":round(gap,1),
        "start_source_node":a,"end_source_node":b,"start_coordinate":ll[0],"end_coordinate":ll[-1],
        "max_input_seam_m":round(max_seam,2),"status":"ordered_corridor_hypothesis_not_service_verified"})

def main():
    es=rec.load("osm-routes.json",SHA)["elements"];index={e["id"]:e for e in es}
    # Reuse prior exact topology and retry temporary invalid Overpass responses.
    for attempt in range(3):
        try:
            ways=rec.recover_ways(es,index);break
        except (rec.requests.RequestException,ValueError):
            if attempt==2:raise
            time.sleep(2**attempt)
    groups=readcsv("ref-groups.csv")
    cross={(r["operator"],r["osm_ref"]):r for r in readcsv("historical_code_crosswalk.csv")}
    assert len(groups)==len(cross)==20
    grouped={}
    for r in groups:
        ids=[int(x) for x in r["relation_ids"].split(";")]
        mm=[]
        for rid in ids:mm.extend(expand(index[rid],index)[0])
        grouped[r["osm_ref"]]=way_ids(mm)
    shared=Counter(w for ids in grouped.values() for w in ids)
    reports=[];link_features=[];candidates=[];endpoints=[]
    for r in groups:
        ref=r["osm_ref"];ids=grouped[ref]
        hist=cross[(r["operator"],ref)]
        g,d=source_graph(ids,ways)
        comps,ends,pairs=propose(g)
        total=sum(v["length"] for _,_,v in g.edges(data=True))
        shared_m=sum(v["length"] for _,_,v in g.edges(data=True) if any(shared[w]>1 for w in v["ways"]))
        props={"operator":r["operator"],"osm_ref":ref,"historical_ref":hist["historical_ref"],"names":r["names"],
            "relation_ids":r["relation_ids"],"service_verified":False}
        jobs=[]
        for i,j,a,b,dist in pairs:
            for x,y in ((a,b),(b,a)):
                jobs.append(((i,j,x,y),g.nodes[x]["ll"],g.nodes[y]["ll"],dist))
        with ThreadPoolExecutor(max_workers=4) as pool:
            links=dict(pool.map(check_link,jobs))
        linked=nx.Graph();linked.add_nodes_from(range(len(comps)))
        for (i,j,a,b),link in links.items():
            if link is None:continue
            linked.add_edge(i,j)
            d.add_edge(a,b,length=link["length"],weight=link["length"]*3+100,source=False,coords=link["coords"])
            link_features.append(feature(link["coords"],props|{"from_node":a,"to_node":b,"source_component_a":i,"source_component_b":j,
                "distance_m":round(link["length"],1),"snap_m":link["snap_m"],"status":"inferred_local_connector_not_service_verified"}))
        for i,nn in enumerate(ends):
            for n in nn:
                endpoints.append({"type":"Feature","properties":props|{"node_id":n,"component":i,"status":"source_endpoint_not_terminal"},
                  "geometry":{"type":"Point","coordinates":g.nodes[n]["ll"]}})
        # Two diverse, bus-verified corridor hypotheses, not a guessed loop.
        good=[];attempts=0
        for row in path_options(d,g,ends):
            if attempts>=8 or len(good)>=2:break
            if any(row[2]==f["properties"]["start_source_node"] or row[3]==f["properties"]["end_source_node"] for f in good):continue
            attempts+=1
            f=route_path(d,row,props)
            if f:
                f["properties"]["source_coverage_pct"]=round(100*row[0]/total,1)
                good.append(f)
        candidates.extend(good)
        row=props|{"unique_ways":len(ids),"verified_ways":sum(w in ways for w in ids),"source_km":round(total/1000,3),
            "shared_source_pct":round(100*shared_m/total,1) if total else 0,
            "source_components":len(comps),"source_endpoint_count":sum(map(len,ends)),
            "local_link_attempts":len(jobs),"accepted_directed_links":sum(v is not None for v in links.values()),
            "components_after_candidate_links":nx.number_connected_components(linked),
            "path_attempts":attempts,"ordered_corridor_hypotheses":len(good),
            "best_source_coverage_pct":max((f["properties"]["source_coverage_pct"] for f in good),default=0),
            "terminal_identity":"not_established","pmss_link_status":"not_established"}
        reports.append(row)
        print("GROUP-RESULT",json.dumps(row,ensure_ascii=False),flush=True)
    save("group-candidate-links.geojson",link_features);save("group-ordered-corridors.geojson",candidates);save("group-source-endpoints.geojson",endpoints)
    (OUT/"group-summary.json").write_text(json.dumps(reports,ensure_ascii=False,indent=2)+"\n")
    with (OUT/"group-summary.csv").open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(reports[0]));writer.writeheader();writer.writerows(reports)
    print("GROUP-TOTAL",json.dumps({"groups":len(reports),"source_components":sum(r["source_components"] for r in reports),
        "components_after_candidate_links":sum(r["components_after_candidate_links"] for r in reports),
        "directed_links":len(link_features),"ordered_corridors":len(candidates),"groups_with_candidates":sum(r["ordered_corridor_hypotheses"]>0 for r in reports),
        "source_endpoints":len(endpoints)}),flush=True)
    for p in sorted(OUT.iterdir()):
        raw=p.read_bytes();s=base64.b64encode(raw).decode()
        parts=[s[i:i+6000] for i in range(0,len(s),6000)]
        print("GROUP-MANIFEST",json.dumps({"file":p.name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"parts":len(parts)}))
        for i,chunk in enumerate(parts):print("GROUP-PART",p.name,i,chunk)
if __name__=="__main__":main()
