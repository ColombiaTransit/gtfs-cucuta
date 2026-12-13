"""Verify mapped connector 1545951045 against private bus router.
Never override route QA; retain separately labeled legal-detour hypotheses."""
import json, hashlib, itertools
from collections import defaultdict
import numpy as np
from shapely.geometry import LineString
from shapely.ops import substring
import reconstruct_corta_distancia as base
from recover_corta_osm_corridors import qa
from ordered_corta_patterns import choose,join
from repair_corta_directed_roads import try_route,ends,road_anchors
from recover_corta_osm_corridors import Matcher

OUT=base.OUT
RID="CD-WEB-08"
def load(name):
    return json.loads((OUT/name).read_text())
def same(p):
    return (p.get("id"),p.get("pattern"),p.get("alternative"))==(RID,"A",1)
def main():
    roads=load("osm-roads.json")["elements"]
    link=next(w for w in roads if w["id"]==1545951045)
    assert link["tags"]["oneway"]=="yes"
    lc=[[p["lon"],p["lat"]] for p in link["geometry"]]
    mid=lc[len(lc)//2]
    # Explicit, source-derived approach / connector / departure. The old
    # GraphHopper snapshot may not contain the new OSM link.
    approach=[-72.4821409,7.8980752] # way 568595721, westbound approach
    departure=[-72.4824187,7.8979975] # eastbound ramp to Avenida 2
    dep2=[-72.4828807,7.8972512]
    ref=next(f for f in load("ordered-reference-paths.geojson")["features"] if same(f["properties"]))
    src=LineString(base.metric(ref["geometry"]["coordinates"]))
    bounds=np.linspace(0,src.length,29)
    span=substring(src,float(bounds[18]),float(bounds[24]))
    original=defaultdict(list)
    for f in load("ordered-pattern-fragments.geojson")["features"]:
        if same(f["properties"]):original[f["properties"]["leg"]].append(f)
    old=load("carriageway-repair-options.geojson")["features"]
    block25=[f for f in old if same(f["properties"]) and f["properties"]["leg_from"]==25]
    left=ends(original[18],False);right=ends(block25,True)
    accepted=[];diagnostics=[];detours=[]
    props={"id":RID,"pattern":"A","alternative":1,"leg_from":19,"leg_to":24,"way_id":1545951045}
    for a,b in itertools.product(left,right):
        for name,via in [("explicit_link",[approach,mid,dep2]),("link_midpoint",[mid]),
                         ("explicit_ramp",[approach,lc[1],mid,lc[-2],departure,dep2])]:
            f=try_route(span,[list(a),*via,list(b)],None,props,name,diagnostics)
            if f:
                if f["properties"]["status"]=="candidate_not_approved":
                    accepted.append(f)
                else:detours.append(f)
    retained=load("directed-complete-candidates.geojson")["features"]
    report={"connector_osm_way":1545951045,"strict_options":len(accepted),"complete":False,"diagnostics":diagnostics}
    opts=[];i=1
    while i<=28:
        blocks={3:6,11:13,19:24,25:25}
        if i not in blocks:
            opts.append(original[i]);i+=1;continue
        b=blocks[i]
        rr=accepted if i==19 else [f for f in old if same(f["properties"]) and f["properties"]["leg_from"]==i and f["properties"]["leg_to"]==b]
        opts.append(rr);i=b+1
    selected=choose(opts)
    if selected:
        merged=join(selected)
        if merged:
            ll,seam=merged
            q=qa(src,LineString(base.metric(ll)))
            report.update(qa=q,max_seam_m=seam)
            if q["ok"]:
                report.update(complete=True,distance_m=sum(f["properties"]["distance_m"] for f in selected),time_ms=sum(f["properties"]["time_ms"] for f in selected))
                retained.append(base.feature(ll,{"id":RID,"pattern":"A","status":"ordered_candidate_not_service_verified",**report}))
    # Also assemble the best existing road-legal detour if its seams pass,
    # but do not count it as strict or claim operator service.
    alt=next((f for f in load("directed-diagnostic-detours.geojson")["features"] if same(f["properties"])),None)
    detour_shape=[]
    if not report["complete"] and alt:
        opts2=opts[:]
        idx=next(j for j,oo in enumerate(opts) if not oo) if sum(not o for o in opts)==1 else None
        if idx is not None:
            opts2[idx]=[alt]
            sel=choose(opts2)
            if sel and (joined:=join(sel)):
                ll,seam=joined;q=qa(src,LineString(base.metric(ll)))
                detour_shape.append(base.feature(ll,{"id":RID,"pattern":"A","status":"legal_router_detour_not_source_verified","qa":q,"max_seam_m":seam,
                    "distance_m":sum(f["properties"]["distance_m"] for f in sel),"time_ms":sum(f["properties"]["time_ms"] for f in sel),
                    "deviation_reason":"GraphHopper uses Calle 7 / Avenida 4 / Calle 8 instead of mapped connector at Puente San Luis"}))
                report["detour_full_path"]=detour_shape[0]["properties"]
    base.save_geo("bridge-options.geojson",accepted)
    base.save_geo("bridge-diagnostic-detours.geojson",detours)
    base.save_geo("bridge-complete-candidates.geojson",retained)
    base.save_geo("bridge-unverified-full-detour.geojson",detour_shape)
    (OUT/"bridge-review.json").write_text(json.dumps(report,indent=2))
    print("BRIDGE",json.dumps({k:v for k,v in report.items() if k!="diagnostics"}),flush=True)
if __name__=="__main__":main()
