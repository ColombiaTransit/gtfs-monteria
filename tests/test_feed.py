"""Checks on the built feed. Run scripts/build_gtfs.py first."""
import csv
import io
import math
import sys
import unittest
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_gtfs as b


def seconds(t):
    h, m, s = map(int, t.split(":"))
    return h * 3600 + m * 60 + s


class FeedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with zipfile.ZipFile(ROOT / "build/gtfs-monteria.zip") as z:
            cls.t = {n[:-4]: list(csv.DictReader(io.StringIO(z.read(n).decode()))) for n in z.namelist()}
        cls.times = defaultdict(list)
        for x in cls.t["stop_times"]:
            cls.times[x["trip_id"]].append(x)
        cls.stops = {s["stop_id"]: b.xy(s["stop_lat"], s["stop_lon"]) for s in cls.t["stops"]}

    def test_the_timetable_is_complete(self):
        weekday = [t for t in self.t["trips"] if t["service_id"] == "HABIL"]
        self.assertGreater(len(weekday), 1000)
        self.assertGreaterEqual(len({t["route_id"] for t in weekday}), 12)
        self.assertGreater(len(self.stops), 250)

    def test_times_increase(self):
        for trip, rows in self.times.items():
            s = [seconds(x["departure_time"]) for x in rows]
            self.assertGreaterEqual(len(rows), 4, trip)
            self.assertTrue(all(p <= q for p, q in zip(s, s[1:])), trip)

    def test_stops_lie_near_their_line(self):
        lines, seen = defaultdict(list), set()
        for s in self.t["shapes"]:
            lines[s["shape_id"]].append((int(s["shape_pt_sequence"]), b.xy(s["shape_pt_lat"], s["shape_pt_lon"])))
        for t in self.t["trips"]:
            rows = self.times[t["trip_id"]]
            key = t["shape_id"], tuple(x["stop_id"] for x in rows)
            if key in seen:
                continue
            seen.add(key)
            line = [p for _, p in sorted(lines[t["shape_id"]])]
            for x in rows[1:-1]:
                self.assertLessEqual(b.distance(self.stops[x["stop_id"]], line), b.MAX_STOP_DISTANCE, (t["trip_id"], x["stop_id"]))

    def test_directions_run_opposite(self):
        ends = defaultdict(set)
        for t in self.t["trips"]:
            rows = self.times[t["trip_id"]]
            p, q = self.stops[rows[0]["stop_id"]], self.stops[rows[-1]["stop_id"]]
            if math.dist(p, q) > 3000:
                ends[t["route_id"], t["direction_id"]].add((q[0] - p[0], q[1] - p[1]))
        for rid in {r for r, _ in ends}:
            for u in ends[rid, "0"]:
                for v in ends[rid, "1"]:
                    self.assertLess(u[0] * v[0] + u[1] * v[1], 0, rid)

    def test_public_names(self):
        for s in self.t["stops"]:
            self.assertNotRegex(s["stop_name"], r"^$|^(TER|PEP|PSI) ")
        named = sum(not s["stop_name"].startswith("Parada ") for s in self.t["stops"])
        self.assertGreater(named / len(self.t["stops"]), 0.9, "Too many stops without a name in data/stop_names.csv")
        for t in self.t["trips"]:
            self.assertNotRegex(t["trip_headsign"], r"^$|^(TER|PEP|PSI) ")

    def test_every_day_has_one_service(self):
        source = dict(calendar=[dict(service_id=k, start_date="20260101", end_date="20261231", **dict(zip(b.DAY_NAMES, v)))
                                for k, v in b.SERVICES.items()], trips=[dict(service_id="FES")],
                      calendar_dates=[dict(service_id="FES", date="20261225", exception_type="1"),
                                      dict(service_id="HABIL", date="20261225", exception_type="2")])
        rows, exceptions, _ = b.calendars(source, date(2026, 12, 22), b.end_date(date(2026, 12, 22)))
        self.assertEqual({r["date"] for r in exceptions if r["service_id"] == "FES"}, {"20261225", "20270101", "20270111"})
        self.assertEqual({r["end_date"] for r in rows}, {"20270321"})

    def test_new_stops_get_a_usable_name(self):
        self.assertEqual(b.tidy("PEP Villa Nueva"), "Villa Nueva")
        self.assertEqual(b.tidy("BD999"), "Parada BD999")


if __name__ == "__main__":
    unittest.main()
