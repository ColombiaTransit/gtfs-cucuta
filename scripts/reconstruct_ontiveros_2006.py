"""Historical route reconstruction, not current-service approval.

Resolution 128 (2006-06-22), article 2, reproduced at
https://es.scribd.com/document/414498856/ontiveros.
Only the ordered street/landmark facts are used; modern access and exact
boarding locations are not assumed. All output is explicitly provisional.
"""
import base64,csv,hashlib,json,math,os,time
from pathlib import Path
import numpy as np
import requests
from shapely.geometry import LineString,Point
from scipy.spatial import cKDTree
import reconstruct_corta_distancia as base
import reconstruct_osm_relations as rec

ROOT=base.ROOT
OUT=ROOT/"ontiveros-review"
OUT.mkdir(exist_ok=True)
ROADS_SHA="fef847b8ac188fdb99dfb06685be798a8bbb3ce9269c511a8ed7af6530cd0c7f"
# Candidate street anchors on the pinned Overpass road geometry. Named
# junctions were resolved in the urban grid, not merely by street number.
# Each value: source label, source OSM way id, approximate location [lon,lat].
A={
"monte":("Montebello access (fuel station not confirmed)",39819263,[-72.5172576,7.8086158]),
"monte_s":("Montebello opposite carriageway",377730155,[-72.517346,7.808629]),
"tierra":("Tierra Linda neighbourhood access",506241913,[-72.513771,7.816080]),
"daniel":("Daniel Jordan / Calle 9",70931007,[-72.510884,7.820392]),
"daniel2":("Calle 9 / Avenida 2, Daniel Jordan",810875104,[-72.5096811,7.8200308]),
"sabana":("Avenida 1 / Calle 28, Los Patios",31540015,[-72.5012167,7.8349084]),
"sabana5":("Calle 28 / Avenida 5",1008418802,[-72.5051562,7.8360559]),
"sabana38":("Avenida 5 / Calle 38",39583395,[-72.5022858,7.8458186]),
"sabana10":("Calle 38 / Avenida 10",70995047,[-72.5057095,7.8466833]),
"sabana10_s":("Avenida 10 southbound near Calle 38",1049143316,[-72.5058078,7.8467136]),
"patios_n":("Avenida 10 northbound",378690805,[-72.4995945,7.8651451]),
"patios_s":("Avenida 10 southbound",379231440,[-72.4996651,7.8652466]),
"bridge_n":("Puente San Rafael outbound",100184217,[-72.5010595,7.8682829]),
"bridge_s":("Puente San Rafael return",379231447,[-72.5011802,7.8681815]),
"av1":("Avenida 1 northbound",378328331,[-72.4994,7.8860]),
"diag":("Diagonal Santander north-westbound",145575939,[-72.5055,7.8952]),
"terminal":("Terminal area street access (not a confirmed stop)",986824242,[-72.5078562,7.8956608]),
"terminal_ring":("Diagonal Santander / Avenida Aeropuerto junction outbound",1044801588,[-72.5075,7.8978]),
"terminal_av8":("Avenida 8 near Terminal",988353359,[-72.508709,7.895799]),
"c1":("Calle 1 towards Avenida 10",765541110,[-72.508997,7.895383]),
"c3":("Calle 3 near Avenida 10 (modern one-way)",33045786,[-72.5108,7.89293]),
"air_n":("Avenida Aeropuerto (Camilo Daza), towards airport",377731512,[-72.5078463,7.9250325]),
"air_s":("Avenida Aeropuerto return",28228564,[-72.5079167,7.9249837]),
"rot_air":("Rotonda Aeropuerto",100180393,[-72.5080776,7.9260352]),
"lib":("Avenida Libertadores near airport access",69312154,[-72.5005,7.9213]),
"lib_back":("Avenida Libertadores opposite carriageway",69312162,[-72.5005,7.9213]),
"c1av10":("Calle 1 / Avenida 10",39378472,[-72.5106901,7.8950447]),
"c3av10":("Calle 3 / Avenida 10",381937398,[-72.5103235,7.8930255]),
"av10":("Avenida 10 central southbound",381937398,[-72.5099539,7.8909906]),
"c9":("Calle 9 eastbound",378478848,[-72.5086,7.88706]),
"av8":("Avenida 8 southbound",176716971,[-72.5067808,7.8852736]),
"c13":("Calle 13 eastbound",33173290,[-72.5053522,7.8834629]),
"av6":("Avenida 6 southbound",313280425,[-72.50415,7.8828]),
"c15":("Calle 15 eastbound",133433711,[-72.5028772,7.8818122]),
"av4":("Avenida 4 southbound",80443988,[-72.5015,7.8802]),
}
# Known road names and actual intersection coordinates in Los Patios.
# A road point is a hypothesis, not a boarding location.
ORIGINS={1:"monte",2:"monte",3:"sabana",4:"sabana",5:"tierra",6:"tierra",7:"daniel2",8:"daniel"}
CENTRAL=["av10","c9","av8","c13","av6","c15","av4"]
HISTORICAL_URL="https://es.scribd.com/document/414498856/ontiveros"
def load_roads():
    raw=(base.OUT/"osm-roads.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=ROADS_SHA:raise ValueError("Pinned roads changed")
    return json.loads(raw)["elements"]
def project(roads,point,wid=None):
    options=[w for w in roads if wid is None or w["id"]==wid]
    if not options:raise ValueError(f"Unknown way {wid}")
    p=Point(base.metric([point])[0])
    best=None
    for w in options:
        if w["tags"].get("access") in ("private","no") and w["tags"].get("bus")!="yes":continue
        line=LineString(base.metric([[x["lon"],x["lat"]] for x in w["geometry"]]))
        if line.length==0:continue
        q=line.interpolate(line.project(p))
        d=p.distance(q)
        if best is None or d<best[0]:best=(d,w,base.inverse([q.coords[0]])[0])
    if not best:raise ValueError("No accessible candidate way")
    d,w,ll=best
    return {"coordinates":ll,"osm_way":w["id"],"osm_name":w["tags"].get("name",""),"projection_m":round(d,1)}
def landmarks():
    url=(os.getenv("API_OVERPASS") or "").rstrip("/")
    if not url:raise SystemExit("Private Overpass not configured")
    if not url.endswith("/interpreter"):url+="/interpreter"
    headers={k:v for k,v in base.HEADERS.items() if k.lower()!="content-type"}
    headers["Content-Type"]="application/x-www-form-urlencoded"
    bbox="7.78,-72.56,7.96,-72.46"
    q=f'[out:json][timeout:60];(nwr["name"~"cenabastos|central de abastos|montebello|terminal de transportes|tierra.?linda|daniel jord|la sabana",i]({bbox});nwr["amenity"="fuel"](7.79,-72.53,7.82,-72.50););out center;'
    for attempt in range(3):
        try:
            r=requests.post(url,headers=headers,data={"data":q},timeout=(15,100),allow_redirects=False)
            r.raise_for_status()
            data=r.json()
            if data.get("remark"):raise ValueError("Incomplete Overpass response")
            (OUT/"landmark-evidence.json").write_text(json.dumps(data,ensure_ascii=False,indent=2))
            return data["elements"]
        except (requests.RequestException,ValueError):
            if attempt==2:raise
            time.sleep(2**attempt)
def build(roads,pois):
    resolved={}
    for key,(label,wid,point) in A.items():
        p=project(roads,point,wid)
        resolved[key]={"label":label,"input":point,**p,"status":"street_anchor_hypothesis"}
    market=[]
    for e in pois:
        tag=e.get("tags",{})
        name=tag.get("name","").strip().casefold()
        if name in ("cenabastos","central de abastos","central de abastos de cúcuta","central de abastos de cucuta"):
            p=e.get("center",e)
            if "lon" in p and "lat" in p:
                market.append((0 if e["type"]=="way" else 1,e["id"],[p["lon"],p["lat"]],tag.get("name")))
    if market:
        _,oid,point,name=sorted(market)[0]
        p=project(roads,point)
        resolved["market"]={"label":"Cenabastos area access candidate","input":point,**p,"status":"osm_landmark_not_confirmed_stop","landmark_id":oid,"landmark_name":name}
    else:
        # CD-WEB-01 north endpoint is an independently digitized map labeled
        # Sevilla–Cenabastos, not proof of the Ontiveros turnaround.
        point=[-72.49240646263353,7.929247742142128]
        resolved["market"]={"label":"Cenabastos area: other operator raster endpoint hypothesis","input":point,**project(roads,point),"status":"cross_operator_raster_hypothesis"}
    (OUT/"anchor-evidence.json").write_text(json.dumps(resolved,ensure_ascii=False,indent=2))
    print("ONTIVEROS-ANCHORS",json.dumps(resolved,ensure_ascii=False),flush=True)
    return resolved

def plans(n):
    start=ORIGINS[n]
    # Source says via Calle 28 / Avenida 5 / Calle 38 for La Sabana.
    # Route 3 has an OCR-obscured Av. 5 corroborated by route 4.
    out=[start]
    if n in (3,4):out+=["sabana5","sabana38","sabana10"]
    if n==7:out+=["daniel"]
    out+=["patios_n","bridge_n","av1","diag"]
    # For Cenabastos the terminal area is an intermediate landmark, not a stop.
    market=n in (1,3,5,8)
    if market:out+=["terminal_ring","air_n","rot_air","lib","market"]
    else:out+=["terminal"]
    ret=["market","lib_back","rot_air","air_s","terminal"] if market else ["terminal"]
    if n==7:ret+=["terminal_av8"]
    ret+=(["c3","c3av10"] if n==8 else ["c1","c1av10"])+[*CENTRAL,"bridge_s","patios_s"]
    if n in (3,4):
        ret+=["sabana10_s","sabana38"]
        # Exact return inside the neighbourhood unspecified (route 4 names Calle 38).
    ret+=["monte_s" if n in (1,2) else start]
    return out,ret

def route(keys,anchors):
    points=[anchors[k]["coordinates"] for k in keys]
    # One continuous request preserves routing continuity through all vias.
    r=requests.post(base.URL,headers=base.HEADERS,json={"profile":"bus","points":points,
        "points_encoded":False,"instructions":False,"calc_points":True},timeout=(10,60),allow_redirects=False)
    if r.status_code!=200:return None,{"http":r.status_code}
    p=r.json()["paths"][0]
    ll=p["points"]["coordinates"]
    snaps=p["snapped_waypoints"]["coordinates"]
    if len(snaps)!=len(points) or len(ll)<2:return None,{"error":"invalid response"}
    delta=np.linalg.norm(base.metric(points)-base.metric(snaps),axis=1)
    # Verify the selected street anchors remain on the result, in order.
    route_line=LineString(base.metric(ll))
    near=[float(Point(base.metric([point])[0]).distance(route_line)) for point in points]
    return ll,{"distance_m":round(float(p["distance"]),1),"time_ms":int(p["time"]),
        "max_snap_m":round(float(delta.max()),1),"max_anchor_deviation_m":round(max(near),1),
        "anchor_snaps_m":dict(zip(keys,delta.round(1).tolist())),
        "max_input_projection_m":max(anchors[k]["projection_m"] for k in keys),
        "passed_anchor_checks":bool(delta.max()<=40 and max(near)<=40 and max(anchors[k]["projection_m"] for k in keys)<=150)}
def verify_bridge(ll,roads,label):
    wid=100184217 if label=="outbound" else 379231447
    w=next(w for w in roads if w["id"]==wid)
    ref=LineString(base.metric([[p["lon"],p["lat"]] for p in w["geometry"]]))
    target=LineString(base.metric(ll))
    samples=[ref.interpolate(d) for d in np.linspace(0,ref.length,20)]
    dev=[p.distance(target) for p in samples]
    progress=[target.project(p) for p in samples]
    return {"bridge_osm_way":wid,"bridge_max_deviation_m":round(max(dev),1),
            "bridge_forward_progress":bool(progress[-1]>progress[0] and all(b>=a-2 for a,b in zip(progress,progress[1:]))),
            "bridge_coverage_ok":bool(max(dev)<=20 and progress[-1]>progress[0] and all(b>=a-2 for a,b in zip(progress,progress[1:])))}
def route_direction(keys,anchors,roads,label):
    bridge_key="bridge_n" if label=="outbound" else "bridge_s"
    # Test the natural crossing between source landmarks first, with independent
    # directed bridge geometry verification. Keep explicit via as fallback.
    best=None
    for use_bridge in (False,True):
        kk=keys if use_bridge else [k for k in keys if k!=bridge_key]
        ll,metrics=route(kk,anchors)
        if ll:
            check=verify_bridge(ll,roads,label)
            metrics.update(check,anchors=kk,explicit_bridge_via=use_bridge)
            metrics["passed_anchor_checks"]=bool(metrics["passed_anchor_checks"] and check["bridge_coverage_ok"])
            if metrics["passed_anchor_checks"]:return ll,metrics
            score=(not check["bridge_coverage_ok"],metrics["max_snap_m"])
            if best is None or score<best[0]:best=(score,ll,metrics)
        elif best is None:best=((True,99999),None,metrics|{"anchors":kk})
    return (best[1],best[2]) if best else (None,{"error":"no route","anchors":keys})
def main():
    roads=load_roads()
    pois=landmarks()
    anchors=build(roads,pois)
    historical={int(r["historical_route_number"]):r for r in csv.DictReader((ROOT/"data/ontiveros_2006_routes.csv").open())}
    assert set(historical)==set(range(1,9))
    features=[];rows=[]
    for n,r in historical.items():
        paths=plans(n)
        row={"route":n,"origin":r["origin"],"destination":r["destination"],
             "source_km":float(r["reported_roundtrip_km"]),"historical_headway_min":int(r["headway_min"]),
             "source_url":HISTORICAL_URL,"service_verified":False,"status":"historical_route_hypothesis"}
        for label,keys in zip(("outbound","return"),paths):
            try:ll,metrics=route_direction(keys,anchors,roads,label)
            except (requests.RequestException,ValueError,TypeError,KeyError,IndexError) as e:
                ll=None;metrics={"error":type(e).__name__}
            metrics.setdefault("anchors",keys)
            row[label]=metrics
            if ll:
                features.append({"type":"Feature","properties":{"route":n,"direction":label,"origin":r["origin"],"destination":r["destination"],**metrics,
                   "status":"anchor_checked_historical_candidate" if metrics["passed_anchor_checks"] else "review_required",
                   "service_verified":False,"source_url":HISTORICAL_URL},"geometry":{"type":"LineString","coordinates":ll}})
        if all("distance_m" in row[d] for d in ("outbound","return")):
            total=sum(row[d]["distance_m"] for d in ("outbound","return"))/1000
            row["computed_roundtrip_km"]=round(total,3)
            row["length_ratio"]=round(total/row["source_km"],3)
            row["both_anchor_checks"]=all(row[d]["passed_anchor_checks"] for d in ("outbound","return"))
            row["roundtrip_length_within_20pct"]=bool(.80<=row["length_ratio"]<=1.20)
            row["geometry_review_required"]=not (row["both_anchor_checks"] and row["roundtrip_length_within_20pct"])
        rows.append(row)
        print("ONTIVEROS-ROUTE",json.dumps(row,ensure_ascii=False),flush=True)
    (OUT/"historical-route-candidates.geojson").write_text(json.dumps({"type":"FeatureCollection","attribution":"© OpenStreetMap contributors (ODbL); AMC Resolution 128 (2006)","features":features},ensure_ascii=False,separators=(",",":"))+"\n")
    (OUT/"route-review.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
    print("ONTIVEROS-TOTAL",json.dumps({"routes":len(rows),"routed_directions":len(features),"both_anchor_checks":sum(r.get("both_anchor_checks",False) for r in rows)}),flush=True)
    for p in sorted(OUT.iterdir()):
        raw=p.read_bytes();s=base64.b64encode(raw).decode()
        parts=[s[i:i+6000] for i in range(0,len(s),6000)]
        print("ONT-MANIFEST",json.dumps({"file":p.name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"parts":len(parts)}))
        for i,chunk in enumerate(parts):print("ONT-PART",p.name,i,chunk)
if __name__=="__main__":main()
