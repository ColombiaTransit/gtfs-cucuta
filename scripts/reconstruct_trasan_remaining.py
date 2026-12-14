"""Complete the historical Resolution 121 screening batch, not current GTFS.
The source is https://es.scribd.com/document/452598556/trasan-pdf (2006).
Every omitted historic landmark is explicit. Modern roads are hypotheses.
"""
import base64,csv,hashlib,json,os,time
import numpy as np
from shapely.geometry import LineString,Point,Polygon
import reconstruct_corta_distancia as base
import reconstruct_ontiveros_2006 as ont
import reconstruct_trasan_2006 as first
import reconstruct_osm_relations as rec

OUT=base.ROOT/"trasan-batch-review"
OUT.mkdir(exist_ok=True)
ARCH=base.ROOT/"data/trasan/review"
PINS={"anchor-evidence.json":"eda928762bfb546cb9ba79e501a99d6832ecd64941148a858135072e7ac70db6",
 "historical-candidates.geojson":"3e31818b02bac376c6612b8a76d59fb59c103ce7cb0fdc144332eb14302ed03d",
 "route-review.json":"8b438a927fcf8a83a6a10985366d77658bfa7960fa79b2ef3dd11b7fbab3d41d"}
def load(name):
    raw=(ARCH/name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PINS[name]:raise ValueError("Pinned prior archive changed "+name)
    return json.loads(raw)

# Midpoint of an actual named road way, or an exact source-street
# intersection. Place points are only approximate neighbourhood approaches.
# Cerro Pico: local Avenida 66 confirmed by 2024 news and private OSM,
# not the separate GeoNames hill. El Progreso place node 1412600632.
# Villa Silvania: node 568717573; Postobon 834901560; Margaritas 1041608155.
# Idema 834951739; Claret 3232783930; UDES 568205625; Libre 69255371;
# Prados sports area 289734107; Lomitas 847915610.
NEW={
 "atalaya_w":(378931070,None,"Autopista Atalaya westbound"),
 "atalaya_e":(1042978995,None,"Autopista Atalaya eastbound"),
 "cerro":(69963126,None,"Cerro Pico area, Avenida 66; turnaround uncertain"),
 "progreso":(None,[-72.54527,7.92099],"El Progreso neighbourhood node 835999357, not Ciudadela El Progreso"),
 "c18av5":(792707876,[-72.5023118,7.8788414],"Calle 18 / Avenida 5 (printed OCR reading)"),
 "c15av5":(45396276,[-72.5028778,7.8818121],"Calle 15 / Avenida 5"),
 "c15av1":(378328331,[-72.4988373,7.8825985],"Calle 15 / Avenida 1"),
 "c8av1":(393079602,[-72.5001233,7.8896959],"Calle 8 / Avenida 1"),
 "c8av3":(378480109,[-72.5021546,7.8892812],"Calle 8 / Avenida 3"),
 "c6av3":(392477672,[-72.5025691,7.8913588],"Calle 6 / Avenida 3"),
 "c6av5":(176719607,[-72.5046099,7.8909609],"Calle 6 / Avenida 5"),
 "c6av7":(378324943,[-72.5067157,7.8905501],"Calle 6 / Avenida 7"),
 "c7av4":(381997195,[-72.5033557,7.8901423],"Calle 7 / Avenida 4"),
 "diag_vivero_e":(39822184,None,"Diagonal Santander toward San Mateo"),
 "diag_vivero_w":(1051294319,None,"Diagonal Santander toward centre"),
 "dem_n":(1049396519,None,"Demetrio Mendoza toward Escobal"),
 "dem_s":(568595710,None,"Demetrio Mendoza toward San Luis"),
 "anillo_s":(1049973537,None,"Anillo Vial Oriental southbound"),
 "anillo_n":(133863469,None,"Anillo Vial Oriental northbound near Escobal"),
 "postobon":(None,[-72.46409,7.90986],"Postobon neighbourhood access"),
 "margaritas":(39821940,[-72.46367,7.88593],"Las Margaritas approach on Via Bocono"),
 "silvania":(39821940,[-72.46492,7.8781],"Villa Silvania approach on Via Bocono"),
 "bocono_s":(39821593,[-72.46569,7.85699],"Via Bocono south"),
 "lomitas":(1049338878,None,"Autopista Internacional southbound at Lomitas; verified named corridor"),
 "parada_n":(1049424458,[-72.4536719,7.8188418],"La Parada Colombian road approach outbound"),
 "parada_s":(39821636,[-72.4537458,7.8187195],"La Parada Colombian road approach return"),
 "templo_n":(39820017,[-72.4626,7.8289],"Templo Historico northbound"),
 "templo_s":(39821636,[-72.4626,7.8289],"Templo Historico southbound"),
 "intern_n":(1049437196,None,"Autopista Internacional northbound"),
 "intern_s":(630003379,None,"Autopista Internacional southbound"),
 "rosario6":(45407583,[-72.4705116,7.8308414],"Villa del Rosario Calle 7 / Carrera 6"),
 "rosario8":(790516548,[-72.4721993,7.8310222],"Villa del Rosario Calle 7 / Carrera 8"),
 "amer_w":(46414572,[-72.513,7.916],"Avenida Las Americas westbound"),
 "amer_e":(378644661,[-72.513,7.916],"Avenida Las Americas eastbound"),
 "idema":(None,[-72.52938,7.91097],"IDEMA neighbourhood approach"),
 "claret":(None,[-72.52819,7.91296],"Claret neighbourhood approach"),
 "camilo":(None,[-72.52469,7.94184],"Camilo Daza neighbourhood approach, not airport"),
 "av5c25":(79991806,[-72.5189415,7.9274129],"Avenida 5 / Calle 25, old street grid hypothesis"),
 "av3c25":(1046180735,[-72.5174859,7.9262035],"Avenida 3 / Calle 25, old street grid hypothesis"),
 "av9e_n":(316980931,None,"Avenida 9E northbound"),
 "av9e_s":(375278872,None,"Avenida 9E southbound"),
 "inem":(None,[-72.48902,7.90209],"INEM area, school way 69665539"),
 "sena_area":(None,[-72.5039,7.9022],"Pescadero SENA area; actual historical access unresolved"),
 "udes":(None,[-72.49676,7.90953],"UDES access area"),
 "libre":(None,[-72.49711,7.91256],"Universidad Libre access area"),
 "prados":(None,[-72.49903,7.91957],"Prados Norte area; lower turnaround unresolved"),
 "av4c7n":(630064520,[-72.5009381,7.9051177],"Avenida 4 / Calle 7 N"),
 "c7n":(380721211,None,"Calle 7 N / Zona Industrial"),
 "av6n":(39453331,None,"Avenida 6 industrial corridor"),
 "redoma_av2":(808511998,None,"Avenida 2 airport neighbourhood south access"),
}
DRIVE={"motorway","motorway_link","trunk","trunk_link","primary","primary_link","secondary","secondary_link","tertiary","tertiary_link","unclassified","residential","living_street","service"}
def build(roads):
    aa=load("anchor-evidence.json")
    by={w["id"]:w for w in roads}
    public=[w for w in roads if w["tags"].get("highway") in DRIVE and w["tags"].get("access") not in ("private","no") and w["tags"].get("motor_vehicle") not in ("private","no")]
    for k,(wid,ll,label) in NEW.items():
        if wid is not None and ll is None:
            line=LineString(base.metric([[p["lon"],p["lat"]] for p in by[wid]["geometry"]]))
            ll=base.inverse([line.interpolate(.5,normalized=True).coords[0]])[0]
        p=ont.project(public if wid is None else roads,ll,wid)
        aa[k]={"label":label,"input":ll,**p,"status":"street_or_area_hypothesis_not_stop"}
    # A campus centre is not an entrance. Verify the public-road candidate
    # against the actual OSM campus boundary, not a larger distance threshold.
    url=(os.getenv("API_OVERPASS") or "").rstrip("/")
    if url:
        if not url.endswith("/interpreter"):url+="/interpreter"
        headers={k:v for k,v in base.HEADERS.items() if k.lower()!="content-type"}
        headers["Content-Type"]="application/x-www-form-urlencoded"
        for attempt in range(3):
            try:
                r=rec.requests.post(url,headers=headers,data={"data":"[out:json][timeout:30];way(69255371);out geom;"},timeout=(10,60),allow_redirects=False)
                r.raise_for_status()
                e=next(w for w in r.json()["elements"] if w["id"]==69255371)
                polygon=Polygon(base.metric([[p["lon"],p["lat"]] for p in e["geometry"]]))
                if not polygon.is_valid:raise ValueError("Invalid campus polygon")
                p=Point(base.metric([aa["libre"]["coordinates"]])[0])
                # Keep the original legal public road point and centre offset.
                aa["libre"]["centre_projection_m"]=aa["libre"]["projection_m"]
                aa["libre"]["campus_osm_way"]=69255371
                aa["libre"]["projection_m"]=round(p.distance(polygon),1)
                aa["libre"]["projection_basis"]="distance to verified campus polygon, not centre; no entrance confirmed"
                (OUT/"campus-evidence.json").write_text(json.dumps(e,ensure_ascii=False,indent=2)+"\n")
                break
            except (rec.requests.RequestException,ValueError,TypeError,KeyError,IndexError,StopIteration):
                if attempt<2:time.sleep(2**attempt)
    aa["lomitas"]["neighbourhood_centre"]=[-72.47622,7.85828]
    aa["lomitas"]["neighbourhood_centre_distance_m"]=round(rec.distance(aa["lomitas"]["neighbourhood_centre"],aa["lomitas"]["coordinates"]),1)
    return aa

SOUTH=["patios_n","av1"]
CENTRAL=first.CENTRAL
HOSP_OUT=["av1","diag_e","gran_e","gua_n","casd_n","lib_n"]
HOSP_BACK=["lib_s","casd_s","gua_s","gran_w","calle8_w","av2","patios_s"]
ROS_OUT=["parada_n","templo_n","intern_n","diag_vivero_w"]
ROS_BACK=["diag_vivero_e","intern_s","templo_s","parada_s"]
# Entry 6 is a split of a described loop, not a second marketed direction.
# Entry 10 is the tenth entry, printed number absent in reproduction.
PLANS={
 2:[(["tierra",*SOUTH,"diag","terminal_av8","c1","c18av5","c15av5","c15av1","c8av1","c8av3","c6av3","c6av5","diag","atalaya_w","cerro","progreso"],
     ["progreso","cerro","atalaya_e",*CENTRAL,"tierra"])],
 3:[(["monte2",*SOUTH,"diag_vivero_e","dem_n","anillo_s","postobon","margaritas","silvania"],
     ["silvania","margaritas","postobon","anillo_n","dem_s","diag_vivero_w","calle8_w","av2","patios_s","monte2"])],
 5:[(["monte2","patios_n",*HOSP_OUT,"amer_w","atalaya_w","idema"],
     ["idema","atalaya_e","amer_e",*HOSP_BACK,"monte2"])],
 6:[(["betania","monte2",*SOUTH,"diag","sena_area","udes","libre","prados"],
     ["prados","libre","udes","av4c7n","c7n","av6n","sena_area","diag","av6","c15","av2","patios_s","monte2","betania"])],
 7:[(["betania",*SOUTH,"diag","terminal_ring","sevilla_n","redoma_av2","aeropuerto_av2","trigal"],
     ["trigal","aeropuerto_av2","redoma_av2","sevilla_s",*CENTRAL,"betania"]),
    (["betania",*SOUTH,"diag","terminal_ring","sevilla_n","aeropuerto_av2","trigal"],
     ["trigal","aeropuerto_av2","sevilla_s",*CENTRAL,"betania"])],
 8:[([*ROS_OUT,"c6av7","terminal","atalaya_w","cerro"],
     ["cerro","atalaya_e","terminal","c7av4",*ROS_BACK])],
 9:[(["parada_n","templo_n","rosario6","intern_n","diag_vivero_w","diag_e","av9e_n","inem","lib_n","amer_w","atalaya_w","cerro"],
     ["cerro","atalaya_e","amer_e","lib_s","inem","av9e_s","gran_w",*ROS_BACK])],
 10:[(["parada_n","templo_n","rosario6","intern_n","diag_vivero_w","c6av7","terminal","atalaya_w","claret","av5c25","camilo"],
      ["camilo","av5c25","claret","atalaya_e","terminal","diag_vivero_e","dem_n","anillo_s","silvania","bocono_s","lomitas","rosario8","rosario6","templo_s","parada_s"])],
}
GAPS={
 2:["Exact old El Progreso turnaround; neighbourhood node 835999357 identified","Cerro Pico boarding position","Pinar del Rio","Calle 1 to Calle 18 transcription and local loop"],
 3:["Montebello II boarding position","Vivero and San Mateo interchange details","Postobon factory access, El Cuji and local Villa Silvania turnaround","San Luis historical local streets"],
 5:["Banco de la Republica, Seguros Social, Ciudad Jardin, Zona Franca exact passage","Old Redoma Aeropuerto / Las Americas connection","Historic Av 3 / Calle 25 / Av 5 / IDEMA turnaround"],
 6:["Title Cenabastos disagrees with described Prados Norte loop; no market added","Historical La Merced SENA entrance","El Bosque local streets and Prados Norte lower turnaround","DAS passage"],
 7:["Consulate and historic Redoma Aeropuerto location not exact","Betania and Trigal boarding positions","DAS passage"],
 8:["La Parada boarding position","Cerro Pico turnaround","Vivero and complete Terminal access"],
 9:["Casa Santander / La Pastora local street alignment","Banco de la Republica, Palacio de Justicia, Domingo Savio, Centro Cristiano, Colpatria exact passage","Historical Redoma Aeropuerto and Cerro Pico turnaround"],
 10:["Printed route number absent","La Pastora, Villa del Rosario stadium and exact Carrera 8 alignment","Historic Calle 25 / Av 5 in Camilo Daza","Escobal roundabout and local Villa Silvania connection","La Parada boarding position"],
}
def route(keys,aa,roads,n,label):
    # Only Los Patios itineraries cross San Rafael. Do not apply that
    # bridge test to Villa del Rosario services.
    if n<=7:return ont.route_direction(keys,aa,roads,label)
    ll,m=ont.route(keys,aa)
    if ll:
        line=LineString(base.metric(ll))
        # Verify the route remains on the Colombian side near La Parada.
        # It is an area approach rather than a border crossing service.
        m["colombian_parada_end"]=bool(max(p[0] for p in ll)<-72.45)
        m["passed_anchor_checks"]=bool(m["passed_anchor_checks"] and m["colombian_parada_end"])
    return ll,m
def main():
    roads=ont.load_roads();aa=build(roads)
    prior=load("historical-candidates.geojson")["features"]
    oldrows={r["entry"]:r for r in load("route-review.json")}
    hist={int(r["historical_entry"]):r for r in csv.DictReader((base.ROOT/"data/trasan_2006_routes.csv").open())}
    assert set(hist)==set(range(1,11))
    rows=[];ff=[];trials=[]
    for n,r in sorted(hist.items()):
        if n in (1,4):
            rows.append(oldrows[n]|{"selection":"retained_prior"})
            ff.extend(f for f in prior if f["properties"]["entry"]==n)
            continue
        row={"entry":n,"source_km":float(r["reported_km"]),"historical_headway_min":int(r["headway_min"]),
             "origin":r["origin"],"destination":r["destination_or_via"],"unresolved":GAPS[n],"service_verified":False}
        options=[]
        for i,(out,back) in enumerate(PLANS[n],1):
            fs=[];ms={}
            for label,keys in (("outbound",out),("return",back)):
                try:ll,m=route(keys,aa,roads,n,label)
                except (rec.requests.RequestException,ValueError,TypeError,KeyError,IndexError) as e:
                    ll=None;m={"error":type(e).__name__}
                m.setdefault("anchors",keys);ms[label]=m
                trials.append({"entry":n,"alternative":i,"direction":label,**m})
                if ll:
                    fs.append(base.feature(ll,{"entry":n,"direction":label,"source":first.SOURCE,"service_verified":False,
                        "status":"historical_corridor_hypothesis" if m["passed_anchor_checks"] else "review_required",**m}))
            if len(fs)==2:
                total=sum(m["distance_m"] for m in ms.values())/1000
                ratio=total/row["source_km"]
                passed=all(m["passed_anchor_checks"] for m in ms.values())
                # Prefer valid source anchors over historical length. Among
                # equivalent variants prefer less inferred looping.
                options.append((not passed,total,i,fs,ms,ratio))
        if n==7:
            pp=[f for f in prior if f["properties"]["entry"]==7]
            oo=oldrows[7]
            options.append((not oo["both_anchor_checks"],oo["computed_roundtrip_km"],0,pp,{d:oo[d] for d in ("outbound","return")},oo["length_ratio"]))
        if options:
            failed,total,i,fs,ms,ratio=min(options,key=lambda x:(x[0],x[1]))
            row.update(ms,computed_roundtrip_km=round(total,3),length_ratio=round(ratio,3),
                       both_anchor_checks=not failed,selection=i,geometry_review_required=bool(failed or not .8<=ratio<=1.2))
            ff.extend(fs)
        else:
            row.update(selection="no_complete_router_pair",geometry_review_required=True)
        rows.append(row)
        print("BATCH-ROUTE",json.dumps({k:v for k,v in row.items() if k not in ("outbound","return")},ensure_ascii=False),flush=True)
    for row in rows:
        row.setdefault("geometry_review_required",not (row.get("both_anchor_checks") and .8<=row.get("length_ratio",0)<=1.2))
    (OUT/"anchor-evidence.json").write_text(json.dumps(aa,ensure_ascii=False,indent=2)+"\n")
    (OUT/"route-review.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
    (OUT/"routing-trials.json").write_text(json.dumps(trials,ensure_ascii=False,indent=2)+"\n")
    (OUT/"historical-candidates.geojson").write_text(json.dumps({"type":"FeatureCollection","attribution":"© OpenStreetMap contributors (ODbL)","features":ff},ensure_ascii=False,separators=(",",":"))+"\n")
    print("BATCH-TOTAL",json.dumps({"entries":len(rows),"directions":len(ff),"complete_pairs":sum("computed_roundtrip_km" in r for r in rows),"both_anchor_checks":sum(r.get("both_anchor_checks",False) for r in rows),"within_review_threshold":sum(not r["geometry_review_required"] for r in rows)}),flush=True)
    for p in sorted(OUT.iterdir()):
        raw=p.read_bytes();s=base64.b64encode(raw).decode();parts=[s[i:i+6000] for i in range(0,len(s),6000)]
        print("BATCH-MANIFEST",json.dumps({"file":p.name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"parts":len(parts)}))
        for i,chunk in enumerate(parts):print("BATCH-PART",p.name,i,chunk)
if __name__=="__main__":main()
