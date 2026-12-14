"""Inventory the pinned Overpass route snapshot, without claiming complete trips.

Relations are frequently incomplete, unordered, unnamed or overlap other
relations. Preserve the original member order and roles; never fill missing
links with straight lines or convert ref numerals directly to PMSS route IDs.
"""
import base64
import csv
import hashlib
import json
import math
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
import networkx as nx

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"osm-relation-review"
OUT.mkdir(exist_ok=True)
SNAPSHOT=ROOT/"corta-research/osm-routes.json"
SHA="36d71c1e66438d572348aa4773770d4aa9b02f44c97439d3dd9f18df921ff09c"
OPERATORS={
    "COOMICRO":"Coomicro","TRASAN":"Trasan","TONCHALA":"Tonchala",
    "TRANSTONCHALA":"Tonchala","GUASIMALES":"Guasimales",
    "TRANSGUASIMALES":"Guasimales","TRASNGUASIMALES":"Guasimales",
    "TRANSGUASIMAES":"Guasimales","ORIENTAL":"Trans Oriental",
    "TRANSORIENTAL":"Trans Oriental","CONCORDE":"Concorde"}
PREFIX={"CM":"Coomicro","TC":"Tonchala","GS":"Guasimales","TS":"Trasan","TO":"Trans Oriental"}

def norm(s):
    return re.sub(r"[^A-Z0-9]","",unicodedata.normalize("NFKD",s.upper()).encode("ascii","ignore").decode())

def attribution(tags):
    raw=tags.get("operator","")
    ref=norm(tags.get("ref",""))
    if norm(raw) in OPERATORS:
        return OPERATORS[norm(raw)],"operator_tag"
    if "," in raw:
        return "Multiple operators","shared_corridor_tag"
    # Missing/malformed operator may have an explicit operator-prefixed ref.
    prefix=next((x for x in PREFIX if re.fullmatch(x+r"[UM]\d+(?:V\d+)?",ref)),None)
    if prefix:
        return PREFIX[prefix],"ref_prefix_candidate"
    if not raw and ref=="TONCHALA":
        return "Tonchala","ref_operator_candidate"
    return "Unknown","unassigned"

def length(a,b):
    # WGS84 spherical great-circle distance, in metres.
    x,y=map(math.radians,a);u,v=map(math.radians,b)
    h=math.sin((v-y)/2)**2+math.cos(y)*math.cos(v)*math.sin((u-x)/2)**2
    return 6371008.8*2*math.asin(math.sqrt(min(1,h)))

def expand(e,index,seen=()):
    if e["id"] in seen:
        raise ValueError("Recursive relation cycle")
    out=[];unresolved=[]
    for m in e.get("members",[]):
        if m["type"]=="relation":
            child=index.get(m["ref"])
            if child is None:
                unresolved.append(m["ref"])
            else:
                mm,uu=expand(child,index,seen+(e["id"],))
                out.extend(mm);unresolved.extend(uu)
        else:
            out.append((e["id"],m))
    return out,unresolved

def inspect(e,index,pmss):
    t=e["tags"];rid=e["id"];op,op_basis=attribution(t)
    members,missing=expand(e,index)
    g=nx.Graph();ways=[];points=[];no_geometry=[]
    for parent,m in members:
        if m["type"]=="way":
            if len(m.get("geometry",[]))<2:
                no_geometry.append(m["ref"]);continue
            ll=[(p["lon"],p["lat"]) for p in m["geometry"]]
            ways.append({"ref":m["ref"],"role":m.get("role",""),"parent_relation":parent,"coordinates":ll})
            for a,b in zip(ll,ll[1:]):
                if a!=b:g.add_edge(a,b,length=length(a,b))
        elif m["type"]=="node":
            points.append({"ref":m["ref"],"role":m.get("role",""),"parent_relation":parent,
                "lon":m.get("lon"),"lat":m.get("lat")})
    components=sorted(nx.connected_components(g),key=lambda c:sum(d["length"] for _,_,d in g.subgraph(c).edges(data=True)),reverse=True)
    total=sum(d["length"] for _,_,d in g.edges(data=True))
    longest=sum(d["length"] for _,_,d in g.subgraph(components[0]).edges(data=True)) if components else 0
    branch=sum(d>2 for _,d in g.degree)
    role_stops=sum(p["role"] in ("stop","stop_entry_only","stop_exit_only","platform","platform_entry_only","platform_exit_only") for p in points)
    # Exact coordinate connectivity is diagnostic only; not a legal bus path.
    if op=="Concorde":status="exclude_intercity"
    elif not ways:status="point_only_or_no_geometry"
    elif len(ways)==1:status="single_way_fragment"
    elif missing or no_geometry:status="missing_members"
    elif len(components)>1:status="disconnected_corridor"
    elif branch:status="connected_branching_corridor"
    else:status="connected_corridor_unverified"
    ref=norm(t.get("ref",""))
    # Historical U/M references are a different coding scheme. Never remove
    # U/M and silently map the number. Exact literal 2022 match only.
    exact=ref if ref in pmss else ""
    row={"relation_id":rid,"operator":op,"operator_basis":op_basis,"raw_operator":t.get("operator",""),
         "raw_ref":t.get("ref",""),"normalized_ref":ref,"name":t.get("name",""),"from":t.get("from",""),"to":t.get("to",""),
         "direct_members":len(e.get("members",[])),"expanded_way_members":len(ways),"node_members":len(points),
         "explicit_stop_nodes":role_stops,"nested_relations":sum(m["type"]=="relation" for m in e["members"]),
         "missing_nested_relations":len(missing),"missing_way_geometry":len(no_geometry),
         "unique_corridor_km":round(total/1000,3),"components":len(components),
         "longest_component_km":round(longest/1000,3),"branch_vertices":branch,
         "status":status,"pmss_exact_code":exact,"pmss_link_status":"exact_text_requires_identity_review" if exact else "not_established"}
    return row,ways,points

def main():
    raw=SNAPSHOT.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SHA:raise ValueError("Pinned Overpass snapshot mismatch")
    es=json.loads(raw)["elements"];index={e["id"]:e for e in es}
    assert len(es)==len(index)==85 and all(e["tags"]["route"]=="bus" for e in es)
    pmss={norm(r["outbound_route_code"]) for r in csv.DictReader((ROOT/"data/pmss_2022_intervals.csv").open())}
    rows=[];grouped=defaultdict(list);features=defaultdict(list)
    for e in sorted(es,key=lambda e:e["id"]):
        row,ways,points=inspect(e,index,pmss);rows.append(row)
        if row["status"]=="exclude_intercity":continue
        if row["normalized_ref"] and re.fullmatch(r"[A-Z]{2}[UM]\d+(?:V\d+)?",row["normalized_ref"]):
            grouped[(row["operator"],row["normalized_ref"])].append(row)
        if ways:
            features[row["operator"]].append({"type":"Feature","properties":row|{"member_way_ids":[w["ref"] for w in ways],
                "member_roles":[w["role"] for w in ways],"member_parent_relations":[w["parent_relation"] for w in ways],
                "service_verified":False},
                "geometry":{"type":"MultiLineString","coordinates":[w["coordinates"] for w in ways]}})
        for p in points:
            if p["lat"] is not None and p["lon"] is not None:
                features[row["operator"]].append({"type":"Feature","properties":row|{"member_node_id":p["ref"],"member_role":p["role"],
                    "boarding_verified":False},"geometry":{"type":"Point","coordinates":[p["lon"],p["lat"]]}})
    groups=[]
    for (op,ref),rr in sorted(grouped.items()):
        groups.append({"operator":op,"osm_ref":ref,"relation_ids":";".join(str(r["relation_id"]) for r in rr),
            "names":" | ".join(sorted(set(r["name"] for r in rr))),"relations":len(rr),
            "max_single_relation_km":max(r["unique_corridor_km"] for r in rr),
            "pmss_link_status":"not_established","note":"shared ref is a group hypothesis, not verified route or direction"})
    def write_csv(name,data):
        with (OUT/name).open("w",encoding="utf-8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
    write_csv("relations.csv",rows);write_csv("ref-groups.csv",groups)
    for op,ff in sorted(features.items()):
        name=norm(op).lower()+".geojson"
        (OUT/name).write_text(json.dumps({"type":"FeatureCollection","attribution":"© OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright",
            "source_snapshot_sha256":SHA,"features":ff},ensure_ascii=False,separators=(",",":"))+"\n")
    summary={"relations":len(rows),"classes":dict(Counter(r["status"] for r in rows)),
         "operator_counts":dict(Counter(r["operator"] for r in rows)),
         "operator_basis":dict(Counter(r["operator_basis"] for r in rows)),
         "ref_groups":len(groups),"exact_pmss_text_matches":sum(bool(r["pmss_exact_code"]) for r in rows),
         "explicit_stop_nodes":sum(r["explicit_stop_nodes"] for r in rows),
         "snapshot_sha256":SHA}
    (OUT/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n")
    print("OSM-SUMMARY",json.dumps(summary),flush=True)
    for row in rows:
        print("OSM-RELATION",json.dumps(row,ensure_ascii=False),flush=True)
    for group in groups:
        print("OSM-GROUP",json.dumps(group,ensure_ascii=False),flush=True)
    # Inventory/geometry persistence: exact output chunks, not credentials.
    for p in sorted(OUT.iterdir()):
        raw=p.read_bytes()
        encoded=base64.b64encode(raw).decode("ascii")
        parts=[encoded[i:i+6000] for i in range(0,len(encoded),6000)]
        print("OSM-MANIFEST",json.dumps({"file":p.name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"parts":len(parts)}))
        for i,chunk in enumerate(parts):print("OSM-PART",p.name,i,chunk)
if __name__=="__main__":main()
