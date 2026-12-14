"""Bounded historical Trasan reconstruction. No current service or stops inferred."""
import base64,csv,hashlib,json
from pathlib import Path
import numpy as np
from shapely.geometry import LineString,Point
import reconstruct_corta_distancia as base
import reconstruct_ontiveros_2006 as ont
import reconstruct_osm_relations as rec

OUT=base.ROOT/"trasan-review"
OUT.mkdir(exist_ok=True)
SOURCE="https://es.scribd.com/document/452598556/trasan-pdf"
ARCH=base.ROOT/"data/ontiveros/redoma-review/anchor-evidence.json"
PIN="f50d5d3fd5c017084d6205554017cbc5a4f6e87c6572ea66a66e08ed8a38434e"
# All coordinates are road/area hypotheses, not terminal locations.
# Neighbourhood nodes independently identified: Montebello II 846272000,
# Villabetania 5511978026, Trigal del Norte 847031352.
NEW={
 "monte2":(None,[-72.52127,7.80291],"Montebello II area"),
 "betania":(None,[-72.51908,7.80260],"Villabetania area"),
 "trigal":(71127779,[-72.507,7.94713],"Trigal del Norte / Avenida 2 Norte"),
 "av2":(28551256,[-72.4994,7.879],"Avenida 2 southbound"),
 "calle9_e":(1050706249,[-72.499,7.8889],"Calle 9 eastbound"),
 "diag_e":(1051333785,[-72.4968,7.8892],"Diagonal Santander eastbound"),
 "gran_e":(375277039,[-72.493,7.892],"Gran Colombia eastbound"),
 "gran_w":(176719615,[-72.493,7.892],"Gran Colombia westbound"),
 "gua_n":(315992920,[-72.4914,7.903],"Guaimaral northbound"),
 "gua_s":(308249260,[-72.4914,7.903],"Guaimaral southbound"),
 "casd_n":(1592407361,[-72.48685,7.90837],"CASD / Libertadores northbound"),
 "casd_s":(1592407359,[-72.48696,7.90834],"CASD / Libertadores southbound"),
 "lib_n":(44809013,[-72.491,7.9166],"Libertadores northwestbound"),
 "lib_s":(630061121,[-72.491,7.9166],"Libertadores southeastbound"),
 "calle8_w":(393079602,[-72.500,7.8897],"Calle 8 westbound"),
 "sevilla_n":(628874376,[-72.503,7.914],"Avenida Aeropuerto northbound"),
 "sevilla_s":(378493043,[-72.503,7.914],"Avenida Aeropuerto southbound"),
 "aeropuerto_av2":(378923619,[-72.505,7.930],"Avenida 2 barrio Aeropuerto"),
}
def anchors(roads):
    raw=ARCH.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PIN:raise ValueError("Pinned prior archive changed")
    aa=json.loads(raw)
    for k,(wid,ll,label) in NEW.items():
        p=ont.project(roads,ll,wid)
        aa[k]={"label":label,"input":ll,**p,"status":"road_or_neighbourhood_hypothesis"}
    return aa
# The source explicitly uses Av 2 instead of Ontiveros' Av 4 in central return.
CENTRAL=["terminal_av8","c1","c1av10","av10","c9","av8","c13","av6","c15","av2","patios_s"]
PLANS={
 1:(["tierra","patios_n","av1","diag","terminal"],
    ["terminal",*CENTRAL,"tierra"]),
 4:(["monte2","patios_n","av1","calle9_e","diag_e","gran_e","gua_n","casd_n","lib_n","market"],
    ["market","lib_s","casd_s","gua_s","gran_w","calle8_w","av2","patios_s","monte2"]),
 7:(["betania","patios_n","av1","diag","terminal_ring","sevilla_n","aeropuerto_av2","trigal"],
    ["trigal","aeropuerto_av2","sevilla_s","terminal",*CENTRAL,"betania"]),
}
# Road anchor candidates are not all the named source streets. Preserve these
# explicit unresolved items before promotion to any service geometry.
GAPS={
 1:["exact Tierra Linda boarding place","Pinar del Rio and historical terminal access"],
 4:["Montebello II boarding place","Banco de la Republica, Seguros Social, Ciudad Jardin street sequence","Cenabastos access","DAS landmark"],
 7:["Betania and Trigal boarding places","historical consulate and Redoma Aeropuerto access to Avenida 2","DAS landmark"],
}
def main():
    roads=ont.load_roads();aa=anchors(roads)
    hist={int(r["historical_entry"]):r for r in csv.DictReader((base.ROOT/"data/trasan_2006_routes.csv").open())}
    assert len(hist)==10
    rows=[];ff=[]
    for n,(out,back) in PLANS.items():
        r=hist[n]
        row={"entry":n,"source_km":float(r["reported_km"]),"historical_headway_min":int(r["headway_min"]),"unresolved":GAPS[n],
             "service_verified":False}
        for label,keys in (("outbound",out),("return",back)):
            try:
                ll,m=ont.route_direction(keys,aa,roads,label)
            except (rec.requests.RequestException,ValueError,TypeError,KeyError,IndexError) as e:
                ll=None;m={"error":type(e).__name__}
            m["anchors"]=keys
            row[label]=m
            if ll:
                ff.append(base.feature(ll,{"entry":n,"direction":label,"source":SOURCE,"service_verified":False,
                    "status":"historical_corridor_hypothesis" if m["passed_anchor_checks"] else "review_required",**m}))
        if all("distance_m" in row[d] for d in ("outbound","return")):
            total=sum(row[d]["distance_m"] for d in ("outbound","return"))/1000
            row["computed_roundtrip_km"]=round(total,3)
            row["length_ratio"]=round(total/row["source_km"],3)
            row["both_anchor_checks"]=all(row[d]["passed_anchor_checks"] for d in ("outbound","return"))
        rows.append(row)
        print("TRASAN-RESULT",json.dumps(row,ensure_ascii=False),flush=True)
    (OUT/"anchor-evidence.json").write_text(json.dumps(aa,ensure_ascii=False,indent=2)+"\n")
    (OUT/"route-review.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
    (OUT/"historical-candidates.geojson").write_text(json.dumps({"type":"FeatureCollection","attribution":"© OpenStreetMap contributors (ODbL)","features":ff},ensure_ascii=False,separators=(",",":"))+"\n")
    print("TRASAN-TOTAL",json.dumps({"tested_entries":len(rows),"directions":len(ff),"both_anchor_checks":sum(r.get("both_anchor_checks",False) for r in rows)}),flush=True)
    for p in sorted(OUT.iterdir()):
        raw=p.read_bytes();s=base64.b64encode(raw).decode();parts=[s[i:i+6000] for i in range(0,len(s),6000)]
        print("TRASAN-MANIFEST",json.dumps({"file":p.name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"parts":len(parts)}))
        for i,chunk in enumerate(parts):print("TRASAN-PART",p.name,i,chunk)
if __name__=="__main__":main()
