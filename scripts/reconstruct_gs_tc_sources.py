"""Source-constrained corridors, never current service or stops.
Guasimales: Los Patios development plan 2004–07, printed pages 70–71.
Tonchala: dated local reporting 2018/2024 and historical TC-M8 evidence.
A matched street or neighbourhood is not a verified terminal.
"""
import base64,csv,hashlib,json,math
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import LineString,Point
from shapely.ops import unary_union
import reconstruct_corta_distancia as base
import reconstruct_ontiveros_2006 as ont
import reconstruct_osm_relations as rec

ROOT=base.ROOT
OUT=ROOT/"gs-tc-review"
OUT.mkdir(exist_ok=True)
PLAN="https://repositoriocdim.esap.edu.co/server/api/core/bitstreams/e66e1437-1a3f-426a-880a-1118fc6fbcec/content"
OBS18="https://laopinion.co/cucuta/como-es-viajar-en-una-buseta-de-cucuta"
OBS24="https://laopinion.co/cucuta/en-el-barrio-motilones-tienen-nueva-ruta-de-transporte"
ACT="https://es.scribd.com/document/414498856/ontiveros"
PREV=ROOT/"data/trasan/batch-review/anchor-evidence.json"
PIN="0a28455198b2509deff1aaa0d9d23ba673e643a2d7632f6261d61a82e263944d"
# Named street intersections independently located in the private OSM
# snapshot. For the dated neighbourhood observations, place coordinates
# are identified via the recorded OSM/GeoNames objects, not a stop search.
NEW={
 "c19av4":(1008839217,[-72.5064533,7.8280787],"Calle 19 / Avenida 4, Los Patios","OSM shared street geometry"),
 "av4_mid1":(1008839217,None,"Avenida 4, Los Patios","OSM named street"),
 "av4_mid2":(39195298,None,"Avenida 4, Los Patios","OSM named street"),
 "c38av4":(39195298,[-72.5013326,7.8455516],"Calle 38 / Avenida 4, Los Patios","OSM shared street geometry"),
 "av4_south_end":(1008839217,[-72.5042029,7.8357614],"End of northbound-accessible Avenida 4 section","OSM named road"),
 "av5_parallel":(39195295,None,"Modern parallel Avenida 5 alternative","OSM named road; not historic Av4"),
 "av5_c38":(39195295,[-72.5020173,7.8466831],"Modern Avenida 5 / Calle 38","OSM named road"),
 "gua_area":(None,[-72.49401,7.90913],"Guaimaral area","https://mapcarta.com/es/36415810"),
 "siglo":(None,[-72.47022,7.90041],"Siglo XXI area","https://www.openstreetmap.org/node/1475245050"),
 "sanluis":(None,[-72.4765,7.90038],"San Luis area","https://mapcarta.com/es/19684434"),
 "sanmateo":(None,[-72.48478,7.88216],"San Mateo area","https://www.openstreetmap.org/node/836006484"),
 "ventura":(None,[-72.4966604,7.8877934],"Ventura Plaza area","https://www.openstreetmap.org/way/646357565"),
 "motilones":(None,[-72.52351,7.91781],"Motilones area","https://www.openstreetmap.org/node/833655478"),
 "motilones_av1":(79995071,None,"Avenida 1 in Motilones","OSM named street; actual boarding unknown"),
 "ospina":(None,[-72.52004,7.92451],"Ospina Perez area","https://www.openstreetmap.org/node/833655480"),
 "ermita":(None,None,"La Ermita area","https://www.openstreetmap.org/node/833655481"),
 "buenos":(None,[-72.51999,7.93043],"Buenos Aires area, Comuna 7","https://www.openstreetmap.org/node/833655479"),
 "laguna":(None,[-72.51608,7.91601],"La Laguna area","https://www.openstreetmap.org/node/851091591"),
 "colon":(None,[-72.50081,7.88485],"Parque Colon area","https://www.openstreetmap.org/way/936390977"),
 "bellavista":(None,[-72.47887,7.87731],"Bellavista area, La Libertad","https://www.openstreetmap.org/node/836006485"),
 "zulia":(None,None,"El Zulia town area","private Overpass exact place node"),
}
DRIVE={"motorway","motorway_link","trunk","trunk_link","primary","primary_link","secondary","secondary_link","tertiary","tertiary_link","unclassified","residential","living_street","service"}
def landmarks():
    import os,time,requests
    url=(os.getenv("API_OVERPASS") or "").rstrip("/")
    if not url:return {}
    if not url.endswith("/interpreter"):url+="/interpreter"
    h={k:v for k,v in base.HEADERS.items() if k.lower()!="content-type"}
    h["Content-Type"]="application/x-www-form-urlencoded"
    q='[out:json][timeout:30];(node(833655481);node["place"~"town|village"]["name"="El Zulia"](7.90,-72.64,7.97,-72.58););out body;'
    for i in range(3):
        try:
            r=requests.post(url,headers=h,data={"data":q},timeout=(10,60),allow_redirects=False)
            r.raise_for_status();es=r.json()["elements"]
            (OUT/"place-evidence.json").write_text(json.dumps(es,ensure_ascii=False,indent=2)+"\n")
            ret={}
            for e in es:
                if e["id"]==833655481:ret["ermita"]=[e["lon"],e["lat"]]
            z=[e for e in es if e.get("tags",{}).get("name")=="El Zulia"]
            if len(z)==1:ret["zulia"]=[z[0]["lon"],z[0]["lat"]]
            return ret
        except (requests.RequestException,ValueError,TypeError,KeyError):
            if i<2:time.sleep(2**i)
    return {}
def build(roads):
    raw=PREV.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PIN:raise ValueError("Pinned prior archive changed")
    aa=json.loads(raw);places=landmarks()
    by={w["id"]:w for w in roads}
    public=[w for w in roads if w["tags"].get("highway") in DRIVE and rec.directions(w)]
    for k,(wid,ll,label,source) in NEW.items():
        if ll is None and wid is not None:
            l=LineString(base.metric([[p["lon"],p["lat"]] for p in by[wid]["geometry"]]))
            ll=base.inverse([l.interpolate(.5,normalized=True).coords[0]])[0]
        if ll is None:ll=places.get(k)
        if ll is None:continue
        p=ont.project(public if wid is None else roads,ll,wid)
        aa[k]={"label":label,"input":ll,**p,"status":"street_or_area_hypothesis_not_stop","landmark_source":source}
    return aa
def overlap(line,lines):
    # Approximate length-weighted coverage of unique source segments within
    # 50 m of candidate, not percentage of a complete bus service.
    seen=set();tot=hit=0
    for ll in lines:
        for a,b in zip(ll,ll[1:]):
            key=tuple(sorted((tuple(a),tuple(b))))
            if key in seen:continue
            seen.add(key);l=LineString(base.metric([a,b]))
            if l.length<=0:continue
            n=max(1,math.ceil(l.length/20))
            tot+=l.length
            hit+=l.length*sum(l.interpolate((j+.5)/n,normalized=True).distance(line)<=50 for j in range(n))/n
    return {"source_km":round(tot/1000,3),"within_50m_pct":round(100*hit/tot,1)} if tot else {}
def way_ll(roads,wid):
    return [[p["lon"],p["lat"]] for p in next(w for w in roads if w["id"]==wid)["geometry"]]

def main():
    roads=ont.load_roads();aa=build(roads)
    prior=json.loads((ROOT/"data/osm_relations/reconstruction/ordered-relation-candidates.geojson").read_text())["features"]
    frag=next(f for f in prior if f["properties"]["relation_id"]==5641469)
    fragment=LineString(base.metric(frag["geometry"]["coordinates"]))
    # Retain this independently verified 8.39 km source corridor as ordered
    # via observations. Connect it to named endpoint areas, not straight lines.
    fragkeys=[]
    for i,d in enumerate(np.linspace(0,fragment.length,13)):
        k="tc8_member_"+str(i)
        aa[k]={"label":"TC-M8 relation 5641469 verified corridor observation",
            "coordinates":base.inverse([fragment.interpolate(d).coords[0]])[0],
            "projection_m":0,"status":"source_member_anchor_not_stop"}
        fragkeys.append(k)
    cases=[
      ("GS-2004-01","Guasimales",PLAN,["c19av4","av4_mid1","av4_mid2","c38av4","sabana10","patios_n","gua_n","gua_area"],"outbound_description","Avenida 4 / Calle 38 source order; current road route to Guaimaral is inferred"),
      ("GS-2004-01-MODERN","Guasimales",PLAN,["c19av4","av4_mid1","av4_south_end","av5_parallel","av5_c38","patios_n","gua_n","gua_area"],"modern_detour_review","Historical Av4 northbound is now one-way southbound on way 39195298; alternative via Av5 is not the historical path"),
      ("GS-2004-02","Guasimales",PLAN,[],"unresolved_circuit","Avenida 10, Avenida 4 and Calle 38 named; no precise start/end or traversal order for complete Juan Atalaya circuit"),
      ("GS-2004-03","Guasimales",PLAN,["monte","monte2","patios_n","terminal"],"outbound_description","Montebello I/II area access and terminal inferred; exact parking point unknown"),
      ("GS-2004-04","Guasimales",PLAN,["tierra","patios_n","market"],"outbound_description","Avenida 10 named; precise Tierra Linda / Cenabastos access and city streets inferred"),
      ("TC-2018-OBS","Tonchala",OBS18,["siglo","sanluis","sanmateo","ventura","claret","motilones","ospina","ermita","buenos","camilo"],"observed_direction_hypothesis","Partial ordered list from observed 2018 trip; all twelve neighbourhoods and exact streets not specified"),
      ("TC-2024-OBS","Tonchala",OBS24,["camilo","buenos","ospina","laguna","motilones_av1","diag","terminal_av8","terminal","av8","colon"],"observed_direction_hypothesis","Named neighbourhood order; downtown street/landmark order is an inference, no confirmed turnaround"),
      ("TC-M8-CORE","Tonchala",ACT,["bellavista",*fragkeys,"zulia"],"osm_and_historical_corridor","OSM TC-M8 core only; 2011 route 7 included La Alejandra, not established here; no old collaboration schedule assigned"),
      ("TC-M8-CORE-RETURN","Tonchala",ACT,["zulia",*reversed(fragkeys),"bellavista"],"return_corridor_hypothesis","2011 authorization states vice versa; reversed source observations are a hypothesis, actual directional route unconfirmed"),
    ]
    osmf={}
    for op,file in [("Guasimales","guasimales.geojson"),("Tonchala","tonchala.geojson")]:
        osmf[op]=json.loads((ROOT/"data/osm_relations"/file).read_text())["features"]
    rows=[];ff=[]
    for rid,op,source,keys,kind,note in cases:
        row={"id":rid,"operator":op,"source_url":source,"kind":kind,"unresolved":note,"service_verified":False,"anchors":keys}
        missing=[k for k in keys if k not in aa]
        if not keys or missing:
            row.update(status="insufficient_source_anchors",missing=missing)
        else:
            try:ll,m=ont.route(keys,aa)
            except (rec.requests.RequestException,ValueError,TypeError,KeyError,IndexError) as e:
                ll=None;m={"error":type(e).__name__}
            row.update(m)
            if ll:
                line=LineString(base.metric(ll))
                if rid=="GS-2004-01":
                    row["av4_source_check"]=overlap(line,[way_ll(roads,w) for w in (1008839217,39195298)])
                    row["required_street_check"]=row["av4_source_check"].get("within_50m_pct",0)>=95
                elif rid=="TC-2024-OBS":
                    row["motilones_av1_check"]=overlap(line,[way_ll(roads,79995071)])
                    # The article does not state the full limits of the
                    # travelled Avenida 1 segment. Report, not assume all.
                elif rid.startswith("TC-M8-CORE"):
                    row["relation_5641469_check"]=overlap(line,[frag["geometry"]["coordinates"]])
                    row["required_street_check"]=row["relation_5641469_check"].get("within_50m_pct",0)>=95
                # Check that all snapped/selected anchors appear monotonically
                # on the line. This rejects many wrong-way detours / loops.
                progress=[line.project(Point(base.metric([aa[k]["coordinates"]])[0])) for k in keys]
                row["anchor_order_ok"]=bool(all(b>=a-30 for a,b in zip(progress,progress[1:])))
                row["source_screen_pass"]=bool(m["passed_anchor_checks"] and row["anchor_order_ok"] and row.get("required_street_check",True))
                if kind=="modern_detour_review":
                    row["modern_anchor_checks"]=row["source_screen_pass"]
                    row["source_screen_pass"]=False
                row["status"]="source_screen_candidate" if row["source_screen_pass"] else "review_required"
                matches=[]
                for f in osmf[op]:
                    if f["geometry"]["type"]!="MultiLineString":continue
                    o=overlap(line,f["geometry"]["coordinates"])
                    if o.get("source_km",0)>0:
                        matches.append({"relation_id":f["properties"]["relation_id"],"ref":f["properties"].get("raw_ref",""),"name":f["properties"].get("name",""),**o})
                row["osm_overlap"]=sorted(matches,key=lambda x:(-x["within_50m_pct"],-x["source_km"]))
                ff.append(base.feature(ll,row))
            else:row["status"]="no_router_path"
        rows.append(row)
        print("GS-TC-RESULT",json.dumps({k:v for k,v in row.items() if k not in ("osm_overlap","anchor_snaps_m","anchors")},ensure_ascii=False),flush=True)
    (OUT/"anchor-evidence.json").write_text(json.dumps(aa,ensure_ascii=False,indent=2)+"\n")
    (OUT/"source-review.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
    (OUT/"source-corridors.geojson").write_text(json.dumps({"type":"FeatureCollection","attribution":"© OpenStreetMap contributors (ODbL)","features":ff},ensure_ascii=False,separators=(",",":"))+"\n")
    print("GS-TC-TOTAL",json.dumps({"source_entries":len(rows),"routed_corridors":len(ff),"screen_pass":sum(r.get("source_screen_pass",False) for r in rows)}),flush=True)
    for p in sorted(OUT.iterdir()):
        raw=p.read_bytes();s=base64.b64encode(raw).decode();parts=[s[i:i+6000] for i in range(0,len(s),6000)]
        print("GS-TC-MANIFEST",json.dumps({"file":p.name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"parts":len(parts)}))
        for i,chunk in enumerate(parts):print("GS-TC-PART",p.name,i,chunk)
if __name__=="__main__":main()
