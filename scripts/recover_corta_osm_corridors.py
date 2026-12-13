"""Second-pass corridor recovery. OSM geometry is evidence, not an approved bus route."""
import collections
import heapq
import json
import math
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree
from scipy.spatial import cKDTree
import reconstruct_corta_distancia as base

OUT=base.OUT

class Matcher:
    def __init__(self, roads):
        self.edges=[]
        self.lines=[]
        self.coordinate_only=False
        for w in roads:
            t=w["tags"]
            access=next((t[k] for k in ("bus","psv","motor_vehicle","vehicle","access") if k in t),"yes")
            if access in ("no","private"):
                continue
            one=next((t[k] for k in ("oneway:bus","oneway:psv","oneway") if k in t),
                     "yes" if t.get("junction")=="roundabout" or t["highway"]=="motorway" else "no")
            if one in ("reversible","alternating"):
                continue
            coords=base.metric([[p["lon"],p["lat"]] for p in w["geometry"]])
            ids=w.get("nodes")
            if not ids or len(ids)!=len(coords):
                ids=None
                self.coordinate_only=True
            layer=t.get("layer","0")
            for j,(aa,bb) in enumerate(zip(coords,coords[1:])):
                length=np.linalg.norm(bb-aa)
                if length<.01:
                    continue
                count=math.ceil(length/35)
                for k in range(count):
                    a=tuple(aa if k==0 else aa+(bb-aa)*k/count)
                    b=tuple(bb if k==count-1 else aa+(bb-aa)*(k+1)/count)
                    u=(("n",ids[j]) if ids else ("c",layer,*a)) if k==0 else ("w",w["id"],j,k)
                    v=(("n",ids[j+1]) if ids else ("c",layer,*b)) if k==count-1 else ("w",w["id"],j,k+1)
                    self.edges.append((u,v,a,b,w["id"],one))
                    self.lines.append(LineString([a,b]))
        self.tree=STRtree(self.lines)

    def match(self, src):
        a,b=Point(src.coords[0]),Point(src.coords[-1])
        adj=collections.defaultdict(list)
        start,end="START","END"
        for i in self.tree.query(src,predicate="dwithin",distance=75):
            u,v,p,q,wid,one=self.edges[i]
            line=self.lines[i]
            length=line.length
            dev=max(Point(p).distance(src),Point(q).distance(src),line.interpolate(.5,normalized=True).distance(src))
            if dev>85:
                continue
            weight=1+(dev/20)**2
            da,db=a.distance(line),b.distance(line)
            pa,pb=line.project(a)/length,line.project(b)/length
            aa=line.interpolate(pa,normalized=True).coords[0]
            bb=line.interpolate(pb,normalized=True).coords[0]
            forward=(u,v,p,q,pa,pb)
            reverse=(v,u,q,p,1-pa,1-pb)
            directions=[forward] if one in ("yes","true","1") else [reverse] if one=="-1" else [forward,reverse]
            for uu,vv,pp,qq,fa,fb in directions:
                adj[uu].append((vv,length*weight,[pp,qq],wid))
                if da<=50:
                    adj[start].append((vv,(1-fa)*length*weight+da*4,[aa,qq],wid))
                if db<=50:
                    adj[uu].append((end,fb*length*weight+db*4,[pp,bb],wid))
                if da<=50 and db<=50 and fb>=fa:
                    adj[start].append((end,(fb-fa)*length*weight+(da+db)*4,[aa,bb],wid))
        distances={start:0}
        parent={}
        heap=[(0,0,start)]
        ctr=0
        while heap:
            cost,_,u=heapq.heappop(heap)
            if cost!=distances.get(u):
                continue
            if u==end:
                break
            for v,c,coords,wid in adj[u]:
                nc=cost+c
                if nc<distances.get(v,float("inf")):
                    distances[v]=nc
                    parent[v]=(u,coords,wid)
                    ctr+=1
                    heapq.heappush(heap,(nc,ctr,v))
        if end not in distances:
            return None
        pieces=[]
        ways=[]
        u=end
        while u!=start:
            u,coords,wid=parent[u]
            pieces.append(coords)
            ways.append(wid)
        coords=[]
        for piece in reversed(pieces):
            if not coords:
                coords+=piece
            elif np.linalg.norm(np.array(coords[-1])-piece[0])<.1:
                coords+=piece[1:]
            else:
                return None
        if len(coords)<2:
            return None
        return LineString(coords),ways[::-1]

def qa(src,target):
    a=base.line_samples(src)
    b=base.line_samples(target)
    ab=cKDTree(b).query(a)[0]
    ba=cKDTree(a).query(b)[0]
    p95=float(max(np.percentile(ab,95),np.percentile(ba,95)))
    maxdev=float(max(ab.max(),ba.max()))
    ratio=target.length/src.length
    end=min(max(np.linalg.norm(a[0]-b[0]),np.linalg.norm(a[-1]-b[-1])),
            max(np.linalg.norm(a[0]-b[-1]),np.linalg.norm(a[-1]-b[0])))
    return {"ok":bool(end<=50 and p95<=50 and maxdev<=100 and .72<=ratio<=1.30),
            "p95_m":round(p95,1),"max_m":round(maxdev,1),"length_ratio":round(ratio,3),"endpoint_gap_m":round(float(end),1)}

def key(p):
    return p["id"],p["chain"],p["chunk"]

def main():
    roads=json.loads((OUT/"osm-roads.json").read_text())["elements"]
    matcher=Matcher(roads)
    print("OSM directed matching edges",len(matcher.edges),"coordinate-only topology",matcher.coordinate_only,flush=True)
    source=json.loads((OUT/"raster-corridors.geojson").read_text())["features"]
    original={key(m):m for m in json.loads((OUT/"corridor-qa.json").read_text())}
    accepted=json.loads((OUT/"graphhopper-corridors.geojson").read_text())["features"]
    osm_candidates=[]
    retries=[]
    unmatched=[]
    for f in source:
        p=f["properties"]
        m=original[key(p)]
        if m["result"]=="accepted_corridor" or m["source_length_m"]<65:
            continue
        coords=f["geometry"]["coordinates"]
        src=LineString(base.metric(coords))
        for reverse in (False,True):
            line=LineString(list(src.coords)[::-1]) if reverse else src
            result=matcher.match(line)
            if result is None:
                continue
            target,ways=result
            check=qa(line,target)
            if not check["ok"]:
                continue
            ll=base.inverse(target.coords)
            props=p|check|{"status":"osm_corridor_candidate_not_gh_verified","reversed":reverse,
                            "way_ids":list(dict.fromkeys(ways)),"coordinate_only_topology":matcher.coordinate_only}
            candidate=base.feature(ll,props)
            osm_candidates.append(candidate)
            retries.append((p,coords,ll))
            break
        else:
            unmatched.append(p)
    base.save_geo("osm-corridor-candidates.geojson",osm_candidates)
    print("OSM corridor candidates",len(osm_candidates),"unmatched",len(unmatched),flush=True)
    def retry(item):
        p,coords,ll=item
        m,f=base.route_chunk((p["id"],p["chain"],p["chunk"],ll))
        if f:
            q=qa(LineString(base.metric(coords)),LineString(base.metric(f["geometry"]["coordinates"])))
            if q["ok"]:
                f["properties"].update(q,method="osm_directed_anchors_graphhopper",status="candidate_not_approved")
                return key(p),f
        return key(p),None
    recovered={}
    with ThreadPoolExecutor(max_workers=4) as executor:
        for k,f in executor.map(retry,retries):
            if f:
                recovered[k]=f
    base.save_geo("graphhopper-recovered-corridors.geojson",list(recovered.values()))
    combined=accepted+list(recovered.values())
    base.save_geo("graphhopper-combined-corridors.geojson",combined)
    osmkeys={key(f["properties"]) for f in osm_candidates}
    ghkeys={key(f["properties"]) for f in combined}
    summary={}
    for entry in sorted({m["id"] for m in original.values()}):
        rows=[m for m in original.values() if m["id"]==entry]
        total=sum(m["source_length_m"] for m in rows)
        gh=sum(m["source_length_m"] for m in rows if key(m) in ghkeys)
        osm=sum(m["source_length_m"] for m in rows if key(m) in osmkeys-ghkeys)
        summary[entry]={"source_km":round(total/1000,2),"graphhopper_km":round(gh/1000,2),
                        "osm_only_km":round(osm/1000,2),"graphhopper_pct":round(100*gh/total,1),
                        "combined_candidate_pct":round(100*(gh+osm)/total,1)}
        print("RECOVERY",entry,json.dumps(summary[entry]),flush=True)
    (OUT/"recovery-summary.json").write_text(json.dumps(summary,indent=2))
    print("GraphHopper recovered",len(recovered),"combined",len(combined),"OSM candidates",len(osm_candidates),flush=True)
    print("No complete directional GTFS shapes: unresolved junctions, seams and route identities remain.")
if __name__=="__main__":
    main()
