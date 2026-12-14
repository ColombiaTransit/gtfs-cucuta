"""Verify the immutable operator geometry archive without private services."""
import csv,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/"data/operator_vectors/review"
def digest(x):
    return hashlib.sha256(json.dumps(x,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
PIN={
"CM-WEB-01-":"e334986ae25791b878db1a6bd34129a2a3748edb37ecca1c762a298a6cb604e6",
"CM-WEB-02-":"ad9d6c14fbf36d9bbb486a81ab632a99daf6938a7318ef46dd8b9688eac0d1af",
"CM-WEB-03-":"8a4bdcd4f0a45224d90b832f2592f7691cb8cf03dc7f3987e29540e6e995ddf8",
"CM-WEB-04-":"fa016176705322626cefae436b1908b593d4a8db3075459e7d047ffa7381bd66",
"CM-WEB-05-":"84188d9da2fe73894f6cf034b12d4e4c785fbf49c2fb180c3b2ec62fdb2bf32b",
"CM-WEB-06-":"b38970fe6f8bce53c4ecb9e10ff44b2dd53b48e806ca543c23d6c6a829638d28",
"CM-WEB-07-":"33416dd1ff98bc980b5216767deb04281de9aea16db4b4c96c21fac9c5e692ba",
"TO-WEB-01-antonia_centro":"d9c2cef29ed3f652f1120c59445b188fb3416a7b4fa672c08c026d952737df65",
"TO-WEB-01-antonia_americas":"b27f9ad356567464401bc74bc79ca30965e3c5cc4813708a82e5a7da143e0c59",
"TO-WEB-02-chaparral_centro":"7cc28ba5477055c498876b00bff81e7120e165aa6ebd9941c06c4e0c5d401b64",
"TO-WEB-02-chaparral_guaimaral":"946155eda0c580e175d268fc6de281692f820781debda04704a7bb3c6dddec16",
"TO-WEB-03-acacias_ida":"9293fc15a52f02207534b22d66d950a79f934b9fd9891030ff995904b5f38914",
"TO-WEB-03-acacias_retorno":"e74f6772ab5a5b419c7755b1db558056d3a3a8db2f79269eb27a5b70087f5f69",
"TO-WEB-04-urena_ida":"94877150074bac17a9d4a950bf5bd33e63091a827d66a11204f16408cd7cffe5",
"TO-WEB-04-urena_retorno":"7debee106ae83101861bceba7f147e2360c1ce9f961747aed02419b73ed22e44",
"TO-TERMINAL-Terminal Sabana Verde (Antonia Santos)":"5c6428210ea47ba607b6eb687e6947a78af2396d0bc3492fc1cbf5deca05a232",
"TO-TERMINAL-Terminal Chaparral":"4431fe4ff34df9b58ba36f75c01ff010cf57bd15ecd38a95e6715c585b47041e",
"TO-TERMINAL-Terminal / Peaje Los Acacios":"15a9a4081282b274acadde20d3b30430f43086eb250773bc665f942518c19d57"}
def main():
    seen={}
    for path in P.glob("source-operator-maps-*.geojson"):
        for f in json.loads(path.read_text())["features"]:
            p=f["properties"]
            key=p["source_entry_id"]+"-"+p.get("variant_id",p["label"] if f["geometry"]["type"]=="Point" else "")
            assert key not in seen
            seen[key]=digest(f["geometry"]["coordinates"])
    assert seen==PIN, "Original vector geometry changed"
    rows=json.loads((P/"final-summary.json").read_text())
    assert len(rows)==len({r["id"] for r in rows})==15
    inv=list(csv.DictReader((P.parent/"source-pattern-inventory.csv").open()))
    assert len(inv)==15
    fs=json.loads((P/"final-complete-candidates.geojson").read_text())["features"]
    expected={r["id"] for r in rows if r["full_status"] in ("strict","review")}
    assert {f["properties"]["id"] for f in fs}==expected
    for r in rows:
        assert r["service_verified"] is False
        if r["id"] in expected:
            assert r["remaining_mismatch_blocks"]==0 and r["unjoined_seams"]==0 and r["max_seam_m"]<=1
    for f in fs:
        assert f["properties"]["service_verified"] is False
        assert len(f["geometry"]["coordinates"])>=2
    print("Verified 15 original line geometries, 3 original terminal points, all review rows and complete candidates.")
if __name__=="__main__":main()
