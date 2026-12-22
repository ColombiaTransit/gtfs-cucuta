import math
import sys
import unittest
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_gtfs as b


def dist(a, c):
    return math.hypot((a[0] - c[0]) * 110590, (a[1] - c[1]) * 110270)

LINES, PATTERNS = 67, 123


class FeedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = b.build(date(2026, 12, 22))
        cls.stops = {s["stop_id"]: (float(s["stop_lat"]), float(s["stop_lon"])) for s in cls.t["stops"]}
        cls.lines, cls.patterns = defaultdict(list), defaultdict(list)
        for p in cls.t["shapes"]:
            cls.lines[p["shape_id"]].append((float(p["shape_dist_traveled"]), float(p["shape_pt_lat"]), float(p["shape_pt_lon"])))
        for r in b.read("patterns"):
            cls.patterns[r["pattern_id"]].append((r["stop_id"], float(r["shape_dist_traveled"])))

    def test_counts(self):
        self.assertEqual((len(self.t["routes"]), len(self.patterns), len(self.lines)), (LINES, PATTERNS, PATTERNS))
        self.assertEqual({s["stop_id"] for s in self.t["stop_times"]}, set(self.stops))
        for pid, stops in self.patterns.items():
            self.assertGreaterEqual(len(stops), 15, pid)

    def test_stops_lie_on_their_line(self):
        for pid, stops in self.patterns.items():
            line = self.lines[pid]
            for sid, s in stops:
                i = max(1, next((i for i, p in enumerate(line) if p[0] >= s), len(line) - 1))
                p, q = line[i - 1], line[i]
                f = (s - p[0]) / ((q[0] - p[0]) or 1)
                self.assertLess(dist((p[1] + f * (q[1] - p[1]), p[2] + f * (q[2] - p[2])), self.stops[sid]), 61, (pid, sid))

    def test_distances_match_the_line(self):
        for pid, line in self.lines.items():
            for p, q in zip(line, line[1:]):
                self.assertLess(abs(dist(p[1:], q[1:]) - (q[0] - p[0])), 3, pid)
            for (_, x), (_, y) in zip(self.patterns[pid], self.patterns[pid][1:]):
                self.assertGreater(y, x, pid)

    def test_loops_and_directions(self):
        directions = defaultdict(set)
        for r in b.read("patterns"):
            directions[r["route_id"]].add((r["pattern_id"], r["direction_id"]))
        for rid, found in directions.items():
            loop = {p for p, _ in found} == {rid}
            self.assertEqual(len(found), 1 if loop or rid == "cd-bocono-san-antonio" else 2, rid)
            ends = [self.patterns[p] for p, _ in sorted(found)]
            if loop:
                self.assertLess(dist(self.stops[ends[0][0][0]], self.stops[ends[0][-1][0]]), 900, rid)
            elif len(ends) == 2:
                self.assertLess(dist(self.stops[ends[0][-1][0]], self.stops[ends[1][0][0]]), 900, rid)
                # Buses from San Antonio end further on, on Autopista Atalaya.
                self.assertLess(dist(self.stops[ends[1][-1][0]], self.stops[ends[0][0][0]]), 1900 if rid == "cd-san-antonio" else 900, rid)
        for pid, stops in self.patterns.items():
            self.assertTrue(all(x[0] != y[0] for x, y in zip(stops, stops[1:])), pid)

    def test_buses_follow_the_one_way_streets_in_the_centre(self):
        # Avenida 7 runs north, Avenida 6 south, Calle 6 and Calle 4 west, Calle 7 east.
        streets = [((7.89135, -72.50687), (7.89406, -72.50735)), ((7.89590, -72.50664), (7.88872, -72.50529)),
                   ((7.89136, -72.50257), (7.89018, -72.50875)), ((7.89289, -72.50553), (7.89240, -72.50808)),
                   ((7.89014, -72.50336), (7.89087, -72.49925))]
        seen = 0
        for pid, line in self.lines.items():
            for p, q in zip(line, line[1:]):
                m = ((p[1] + q[1]) / 2, (p[2] + q[2]) / 2)
                for a, c in streets:
                    d = ((c[0] - a[0]) / dist(a, c), (c[1] - a[1]) / dist(a, c))
                    along = (m[0] - a[0]) * 110590 * d[0] * 110590 + (m[1] - a[1]) * 110270 * d[1] * 110270
                    across = abs((m[0] - a[0]) * 110590 * d[1] * 110270 - (m[1] - a[1]) * 110270 * d[0] * 110590)
                    move = (q[1] - p[1]) * 110590 * d[0] * 110590 + (q[2] - p[2]) * 110270 * d[1] * 110270
                    if 30 < along < dist(a, c) - 30 and across < 15 and abs(move) > 25:
                        seen += 1
                        self.assertGreater(move, 0, (pid, m))
        self.assertGreater(seen, 40)

    def test_stops_are_on_the_right_hand_side(self):
        right = total = 0
        for pid, stops in self.patterns.items():
            line = self.lines[pid]
            for sid, s in stops[1:-1]:
                i = max(1, next((i for i, p in enumerate(line) if p[0] >= s), len(line) - 1))
                p, q, x = line[i - 1], line[i], self.stops[sid]
                cross = ((q[2] - p[2]) * (x[0] - p[1]) - (q[1] - p[1]) * (x[1] - p[2]))
                right += cross < 0
                total += 1
        self.assertGreater(right / total, 0.9)

    def test_routes_from_the_old_catalogue_carry_a_warning(self):
        old = [r for r in self.t["routes"] if "2021" in r["route_desc"]]
        self.assertEqual(len(old), 39)
        self.assertEqual({r["agency_id"] for r in old}, b.OLD_SOURCE)

    def test_buses_avoid_the_church_of_san_luis(self):
        # Since June 2023 buses to Avenida Demetrio Mendoza use Calle 14 and Avenida 5, not Avenida 3.
        church = (7.89506, -72.48249)
        for pid, line in self.lines.items():
            for p, q in zip(line, line[1:]):
                steps = max(1, int((q[0] - p[0]) / 10))
                near = min(dist((p[1] + (q[1] - p[1]) * i / steps, p[2] + (q[2] - p[2]) * i / steps), church) for i in range(steps + 1))
                self.assertFalse(near < 20 and q[1] - p[1] > 0.00005, pid)

    def test_public_names(self):
        for s in self.t["stops"]:
            self.assertNotRegex(s["stop_name"].lower(), r"^$|paradero|estimada|rural|t[eé]cnico")

    def test_no_gaps_or_detours_between_stops(self):
        for pid, stops in self.patterns.items():
            for (a, x), (c, y) in zip(stops, stops[1:]):
                self.assertLess(y - x, 1800, (pid, a, c))

    def test_headsign_changes_once_on_loops(self):
        signs = defaultdict(list)
        for r in b.read("patterns"):
            signs[r["pattern_id"]].append(r["headsign"])
        for pid, s in signs.items():
            self.assertEqual(sum(x != y for x, y in zip(s, s[1:])), 1 if pid in {r["route_id"] for r in b.read("routes")} else 0, pid)

    def test_speeds_are_plausible(self):
        last = {}
        for r in b.read("patterns"):
            last[r["pattern_id"]] = float(r["shape_dist_traveled"]) / max(1, int(r["run_seconds"])) * 3.6
        for pid, speed in last.items():
            self.assertTrue(11 < speed < 25, (pid, speed))

    def test_frequencies_and_calendar(self):
        last = {}
        for f in self.t["frequencies"]:
            self.assertLess(f["start_time"], f["end_time"])
            self.assertGreaterEqual(f["start_time"], last.get(f["trip_id"], ""))
            last[f["trip_id"]] = f["end_time"]
        added = {r["date"] for r in self.t["calendar_dates"] if r["exception_type"] == 1}
        self.assertEqual(added, {"20261225", "20270101", "20270111"})


if __name__ == "__main__":
    unittest.main()
