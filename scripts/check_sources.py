from pathlib import Path
import csv
from datetime import time

ROOT = Path(__file__).resolve().parents[1]

def load(name):
    with (ROOT / "data" / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

def main():
    intervals = load("pmss_2022_intervals.csv")
    services = load("corta_distancia_services.csv")
    assert len(intervals) == 114
    assert len({r["outbound_route_code"] for r in intervals}) == len(intervals)
    for r in intervals:
        assert all(int(r[k]) > 0 for k in ("outbound_interval_min", "return_interval_min"))
        assert r["printed_page"] in {"136", "137", "138"}
        mismatch = r["outbound_route_code"] != r["return_route_code"]
        assert mismatch == (r["review_flag"] == "return_code_mismatch")
        if mismatch:
            print("REVIEW:", r["outbound_route_code"], r["return_route_code"])
    assert len(services) == 16
    assert len({r["source_entry_id"] for r in services}) == len(services)
    for r in services:
        assert r["origin_label"] and r["destination_label"]
        assert time.fromisoformat(r["first_departure"]) < time.fromisoformat(r["last_departure"])
        assert 0 < int(r["headway_min_minutes"]) <= int(r["headway_max_minutes"])
        assert r["direction_status"] in {"stated", "unspecified"}
    print(f"Checked {len(intervals)} historical interval pairs and {len(services)} operator entries.")
    print("Source integrity only; not a GTFS or current-service validation.")

if __name__ == "__main__":
    main()
