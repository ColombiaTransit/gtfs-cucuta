"""Independent historical field-observation comparison, not a current timetable.

2017 UFPS civil engineering field study: https://es.scribd.com/document/475204434/Ruta-La-Palmita-Hospital-Cenabastos-docx
Use only named landmarks and observed order. POI centre proximity is not
evidence of a boarding location. Current operator map remains primary.
"""
import base64,csv,hashlib,json,os,re,time
from pathlib import Path
import numpy as np
import requests
from shapely.geometry import LineString,Point
from shapely.ops import unary_union
import reconstruct_corta_distancia as base
import final_corta_corridor_inventory as inv

ROOT=base.ROOT
OUT=ROOT/"corta-field-review"
OUT.mkdir(exist_ok=True)
IDS=("CD-WEB-01","CD-WEB-04","CD-WEB-09","CD-WEB-11")
SOURCE="https://es.scribd.com/document/475204434/Ruta-La-Palmita-Hospital-Cenabastos-docx"
# The 2017 observation includes the following unmistakable named landmarks,
# among other places. Keep them separate from stop records.
LANDMARKS={
 "templo":r"templo hist.rico",
 "ventura":r"ventura plaza",
 "hospital":r"erasmo meoz",
 "casd":r"(^| )casd( |$)|auxiliar de servicios docentes",
 "unicentro":r"unicentro",
 "market":r"cenabastos|central de abastos"}
def query():
    url=(os.getenv("API_OVERPASS") or "").rstrip("/")
    if not url:raise SystemExit("Private Overpass not configured")
    if not url.endswith("/interpreter"):url+="/interpreter"
    headers={k:v for k,v in base.HEADERS.items() if k.lower()!="content-type"}
    headers["Content-Type"]="application/x-www-form-urlencoded"
    pattern="|".join(LANDMARKS.values())
    q=f'[out:json][timeout:60];nwr["name"~"{pattern}",i](7.78,-72.56,7.96,-72.43);out center;'
    for attempt in range(3):
        try:
            r=requests.post(url,headers=headers,data={"data":q},timeout=(10,90),allow_redirects=False)
            r.raise_for_status()
            j=r.json()
            if j.get("remark"):raise ValueError("Incomplete response")
            return j["elements"]
        except (requests.RequestException,ValueError):
            if attempt==2:raise
            time.sleep(2**attempt)
# Explicitly inspected physical landmarks; exclude bus route relations and
# same-name shops or transit stops elsewhere in the metropolitan area.
OBJECTS={"templo":{("node",598789678),("node",1632756090)},
 "ventura":{("way",646357565)},
 "hospital":{("way",133294411)},
 "casd":{("node",588594178),("node",3097529021)},
 "unicentro":{("way",69311608)},
 "market":{("way",69314107)}}
def pois(es):
    out={}
    for key,pattern in LANDMARKS.items():
        ff=[]
        for e in es:
            name=e.get("tags",{}).get("name","")
            xy=e.get("center",e)
            if (e["type"],e["id"]) in OBJECTS[key] and re.search(pattern,name,re.I) and "lon" in xy and "lat" in xy:
                ff.append({"name":name,"osm_type":e["type"],"osm_id":e["id"],"ll":[xy["lon"],xy["lat"]]})
        out[key]=ff
    return out
def compare(line,landmarks):
    rows={}
    for k,options in landmarks.items():
        # Report ambiguity, do not claim independent identity where several
        # names match. Choose only a proximity screening candidate.
        if not options:
            rows[k]={"matches":0};continue
        pp=[Point(base.metric([o["ll"]])[0]) for o in options]
        i=min(range(len(pp)),key=lambda i:line.distance(pp[i]))
        p=pp[i]
        rows[k]=options[i]|{"matches":len(options),"distance_m":round(line.distance(p),1)}
        if isinstance(line,LineString):
            rows[k]["along_m"]=round(line.project(p),1)
    return rows
def stats(rows):
    order=list(LANDMARKS)
    hits=[k for k in order if rows[k].get("distance_m",1e9)<=180]
    progress=[rows[k]["along_m"] for k in hits]
    forward=all(b>=a-30 for a,b in zip(progress,progress[1:]))
    backward=all(b<=a+30 for a,b in zip(progress,progress[1:]))
    return {"near_landmarks":len(hits),"near_keys":hits,"order":"forward" if forward and not backward else "reverse" if backward and not forward else "indeterminate" if len(hits)<2 else "mixed"}
def main():
    es=query();landmarks=pois(es)
    (OUT/"landmark-evidence.json").write_text(json.dumps(landmarks,ensure_ascii=False,indent=2)+"\n")
    raster=inv.features("raster-corridors.geojson")
    refs=[f for name in inv.REF_NAMES for f in inv.features(name)]
    old={}
    for name in ("topology-strict-candidates.geojson","topology-editor-candidates.geojson","topology-rejected-candidates.geojson"):
        for f in inv.features(name):
            old[inv.key(f["properties"])]=f
    rows=[];alternatives=[];trials=[]
    for rid in IDS:
        union=unary_union([inv.coords(f) for f in raster if f["properties"]["id"]==rid])
        raster_hit=compare(union,landmarks)
        for k,f in sorted(old.items()):
            if k[0]!=rid:continue
            line=inv.coords(f);hits=compare(line,landmarks);s=stats(hits)
            row={"id":rid,"pattern":k[1],"raster":raster_hit,"candidate":hits,**s,
                 "source":SOURCE,"interpretation":"historical landmark proximity screening, not stop or service confirmation"}
            # For the similarly named current Palmita-Cenabastos route only:
            # use source landmark observations that are close to BOTH the
            # raster and the independently established reference geometry.
            # Add an anchor on the reference, not the POI centre.
            if rid=="CD-WEB-04":
                for ref_f in [x for x in refs if inv.key(x["properties"])==k][:2]:
                    ref=inv.coords(ref_f)
                    checks=compare(ref,landmarks)
                    eligible=[v["along_m"] for key,v in checks.items() if v.get("distance_m",1e9)<=120 and raster_hit[key].get("distance_m",1e9)<=120]
                    if len(eligible)<2:continue
                    for spacing in (650,350):
                        ds=sorted({0.0,ref.length,*np.linspace(0,ref.length,max(2,min(37,int(ref.length/spacing)+2))),*eligible})
                        keep=[ds[0]]
                        for x in ds[1:-1]:
                            if x-keep[-1]>=40 and ref.length-x>=40:keep.append(x)
                        keep.append(ref.length)
                        if len(keep)>45:continue
                        points=base.inverse([ref.interpolate(x).coords[0] for x in keep])
                        candidate,m=inv.gh(ref,union,points,"field_evidence_reference_anchors",{"id":rid,"pattern":k[1],"alternative":ref_f["properties"].get("alternative",1),"service_verified":False})
                        trials.append({"id":rid,"pattern":k[1],**m})
                        if candidate:
                            ss=stats(compare(inv.coords(candidate),landmarks))
                            candidate["properties"].update(ss,field_source=SOURCE,service_verified=False)
                            # Strict geometry gate unchanged. Require no loss of
                            # matched landmarks before retaining a candidate.
                            if m["status"]=="strict_geometry_candidate" and ss["near_landmarks"]>=s["near_landmarks"] and ss["order"] in ("forward","reverse"):
                                alternatives.append(candidate)
                                break
            rows.append(row)
            print("FIELD-RESULT",json.dumps({"id":rid,"pattern":k[1],"raster_near":sum(v.get("distance_m",1e9)<=180 for v in raster_hit.values()),**s},ensure_ascii=False),flush=True)
    (OUT/"field-comparison.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
    (OUT/"field-routing-trials.json").write_text(json.dumps(trials,ensure_ascii=False,indent=2)+"\n")
    (OUT/"field-strict-alternatives.geojson").write_text(json.dumps({"type":"FeatureCollection","attribution":"© OpenStreetMap contributors (ODbL)","features":alternatives},ensure_ascii=False,separators=(",",":"))+"\n")
    print("FIELD-TOTAL",json.dumps({"comparisons":len(rows),"landmarks_found":sum(bool(v) for v in landmarks.values()),"routing_trials":len(trials),"strict_alternatives":len(alternatives)}),flush=True)
    for p in sorted(OUT.iterdir()):
        raw=p.read_bytes();s=base64.b64encode(raw).decode();parts=[s[i:i+6000] for i in range(0,len(s),6000)]
        print("FIELD-MANIFEST",json.dumps({"file":p.name,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"parts":len(parts)}))
        for i,chunk in enumerate(parts):print("FIELD-PART",p.name,i,chunk)
if __name__=="__main__":main()
