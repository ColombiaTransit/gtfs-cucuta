"""Independent CD-WEB-07 recalibration; do not change previous pinned artifacts."""
import csv,json,hashlib,math
import numpy as np
import cv2
from scipy.spatial import cKDTree
from scipy.optimize import minimize
from skimage.morphology import skeletonize
from shapely.geometry import LineString
import reconstruct_corta_distancia as base
from recover_corta_osm_corridors import Matcher
from test_corta_remaining_maps import graph,nearest,alternatives,route_path

OUT=base.OUT
def main():
    c=next(r for r in csv.DictReader((base.ROOT/"data/corta_distancia/raster_calibration.csv").open()) if r["id"]=="CD-WEB-07")
    im=cv2.imread(str(OUT/"CD-WEB-07.png"))
    mask=np.max(abs(im.astype("int16")-[0,100,0]),axis=2)<=4
    px=np.array([(x,y) for y,x in zip(*np.where(skeletonize(mask))) if y>360])
    raw=(OUT/"osm-roads.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest()=="fef847b8ac188fdb99dfb06685be798a8bbb3ce9269c511a8ed7af6530cd0c7f"
    roads=json.loads(raw)["elements"]
    samples=[]
    for w in roads:
        if w["tags"]["highway"] not in ("trunk","primary","secondary","trunk_link","primary_link","secondary_link","tertiary","unclassified","residential"):
            continue
        xy=np.array([(base.S*(q["lon"]+72.68),base.S*(base.M0-math.degrees(math.asinh(math.tan(math.radians(q["lat"])))))) for q in w["geometry"]])
        for a,b in zip(xy,xy[1:]):
            n=max(1,int(np.linalg.norm(a-b)/.3))
            samples.extend(np.linspace(a,b,n+1))
    tree=cKDTree(samples)
    def distances(z):return tree.query(px*z[2]+z[:2])[0]
    def objective(z):return float(np.mean(np.minimum(distances(z),10)**2))
    original=np.array([float(c[k]) for k in ("x","y","factor")])
    fit=minimize(objective,original,method="Nelder-Mead",options={"maxiter":200})
    new=fit.x
    assert abs(new[2]-original[2])<.01 and np.linalg.norm(new[:2]-original[:2])<10
    report={"rural_pixels":len(px),"old":original.tolist(),"new":new.tolist(),
            "old_p95_pixels":float(np.percentile(distances(original),95)),
            "new_p95_pixels":float(np.percentile(distances(new),95))}
    c.update(dict(zip(("x","y","factor"),map(str,new))))
    chains,stats=base.trace(c)
    features=[base.feature([base.pixel_ll(p,c) for p in chain],{"id":"CD-WEB-07","chain":i}) for i,chain in enumerate(chains,1)]
    base.save_geo("acacios-recalibrated-corridors.geojson",features)
    g=graph(features)
    # Visible terminals: the southeastern La Parada loop and Peaje Los Acacios.
    def near_pixel(target):
        p=min((p for ch in chains for p in ch),key=lambda p:np.linalg.norm(np.array(p)-target))
        assert np.linalg.norm(np.array(p)-target)<20
        return nearest(g,base.pixel_ll(p,c))
    a=near_pixel([785,288]);b=near_pixel([98,850])
    matcher=Matcher(roads)
    refs=[];accepted=[];results=[]
    total=sum(d["weight"] for _,_,d in g.edges(data=True))
    for pat,start,end in (("A",a,b),("B",b,a)):
        for i,path in enumerate(alternatives(g,start,end),1):
            src=LineString(base.metric(path))
            props={"id":"CD-WEB-07","pattern":pat,"alternative":i,"reference_km":round(src.length/1000,3),
                   "raster_edge_pct":round(100*src.length/total,1),"status":"visual_endpoint_hypothesis"}
            refs.append(base.feature(path,props))
            f=route_path(src,matcher,props)
            row=props|{"complete":bool(f)}
            if f:
                f["properties"]["status"]="ordered_candidate_not_service_verified"
                accepted.append(f)
                row.update({k:v for k,v in f["properties"].items() if k in ("distance_m","time_ms","p95_m","max_m","length_ratio","method")})
            results.append(row)
            print("ACACIOS-PATTERN",json.dumps(row),flush=True)
            if f:break
    report["patterns"]=results
    base.save_geo("acacios-reference-paths.geojson",refs)
    base.save_geo("acacios-complete-candidates.geojson",accepted)
    (OUT/"acacios-review.json").write_text(json.dumps(report,indent=2))
    print("ACACIOS",json.dumps({k:v for k,v in report.items() if k!="patterns"}),flush=True)
if __name__=="__main__":main()
