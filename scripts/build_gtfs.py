"""Build the GTFS feed for Montería from the feed of the operator, Recaudar Sinú.

Trips, times, stops and lines come from the operator. This script gives stops and headsigns
readable names, joins both directions of a line in one route and keeps the calendar
three months ahead. See README.md.
"""
import argparse
import calendar
import csv
import hashlib
import io
import json
import math
import re
import urllib.request
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import holidays

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://gtfs.op-tra.com/"
TABLES = ("agency", "calendar", "calendar_dates", "feed_info", "routes", "shapes", "stop_times", "stops", "trips")
MONTHS = 3
MAX_STOP_DISTANCE = 150  # metres; stops further from the line are skipped on that trip
DAY_NAMES = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
SERVICES = {"HABIL": "1111100", "SAB": "0000010", "DOM": "0000001"}
HOLIDAY = "FES"
HEADSIGNS = {"P250": "Centro", "P268": "Centro", "P147": "Los Robles"}


def fetch(path, limit=100_000_000):
    request = urllib.request.Request(SOURCE + path, headers={"User-Agent": "ColombiaTransit GTFS (github.com/ColombiaTransit)"})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"{path} is too large")
    return data


def manifest():
    m = json.loads(fetch("gtfs/latest.json", 100_000))
    if not re.fullmatch(r"v\d{14}", m["version"]) or m["basePath"] != f"gtfs/{m['version']}/":
        raise ValueError("Unexpected manifest")
    return m


def download():
    m, files = manifest(), {}
    for t in TABLES:
        data = fetch(m["basePath"] + t + ".txt")
        if "sha256:" + hashlib.sha256(data).hexdigest() != m["checksums"][t + ".txt"]:
            raise ValueError(f"Checksum of {t}.txt does not match")
        files[t] = data
    return m["version"], files


def from_zip(path):
    with zipfile.ZipFile(path) as z:
        files = {t: z.read(t + ".txt") for t in TABLES}
    return table(files["feed_info"])[0]["feed_version"].split("-")[0], files


def table(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def read(name):
    with (ROOT / "data" / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def tidy(name):
    """A stop of the operator that is not in data/stop_names.csv yet."""
    name = re.sub(r"^(TER|PEP|PSI|CIN)\s+", "", name).strip()
    return name if re.search(r"[a-z]", name) else f"Parada {name}"


def xy(lat, lon):
    return float(lon) * 110050, float(lat) * 110600


def distance(p, line):
    best = math.inf
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        u, v = bx - ax, by - ay
        q = max(0, min(1, ((p[0] - ax) * u + (p[1] - ay) * v) / (u * u + v * v or 1)))
        best = min(best, math.hypot(p[0] - ax - q * u, p[1] - ay - q * v))
    return best


def end_date(start):
    year, month = divmod(start.year * 12 + start.month - 1 + MONTHS, 12)
    return date(year, month + 1, min(start.day, calendar.monthrange(year, month + 1)[1])) - timedelta(days=1)


def calendars(source, start, end):
    code, parse = lambda d: d.strftime("%Y%m%d"), lambda s: datetime.strptime(s, "%Y%m%d").date()
    regular = {r["service_id"]: r for r in source["calendar"] if any(r[d] == "1" for d in DAY_NAMES)}
    if {k: "".join(r[d] for d in DAY_NAMES) for k, r in regular.items()} != SERVICES:
        raise ValueError("The operator changed its day types; review the calendar")
    if {t["service_id"] for t in source["trips"]} - set(SERVICES) - {HOLIDAY}:
        raise ValueError("New service in the trips; review the calendar")
    known = max(parse(r["end_date"]) for r in regular.values())
    rows = [{**dict(service_id=k), **dict(zip(DAY_NAMES, days)), "start_date": code(start), "end_date": code(end)}
            for k, days in SERVICES.items()]
    # Exceptions of the operator win. After its calendar ends, public holidays get the holiday service.
    exceptions = [dict(service_id=r["service_id"], date=r["date"], exception_type=r["exception_type"])
                  for r in source["calendar_dates"] if code(start) <= r["date"] <= code(end)]
    done = {r["date"] for r in exceptions}
    for day in holidays.country_holidays("CO", years=range(start.year, end.year + 1)):
        if max(start, known + timedelta(days=1)) <= day <= end and code(day) not in done:
            normal = "HABIL" if day.weekday() < 5 else "SAB" if day.weekday() == 5 else "DOM"
            exceptions += [dict(service_id=normal, date=code(day), exception_type=2),
                           dict(service_id=HOLIDAY, date=code(day), exception_type=1)]
    return rows, sorted(exceptions, key=lambda r: (r["date"], r["service_id"])), known


def build(version, files, start):
    source, end = {t: table(d) for t, d in files.items()}, end_date(start)
    names = {r["stop_id"]: r for r in read("stop_names.csv")}
    stops = {s["stop_id"]: s for s in source["stops"]}
    # A stop id that now has another code is another stop: do not reuse the old name.
    public = {i: names[i]["stop_name"] if i in names and names[i]["source_name"] == s["stop_name"] else tidy(s["stop_name"])
              for i, s in stops.items()}
    line_of = {short: r for r in read("lines.csv") for short in r["source_short_names"].split("|")}
    # The operator sometimes has two codes for one spot: use the first.
    spot, same = {}, {}
    for i, s in sorted(stops.items()):
        same[i] = spot.setdefault((round(float(s["stop_lat"]), 5), round(float(s["stop_lon"]), 5)), i)
    source_routes = {r["route_id"]: r for r in source["routes"]}
    lines = defaultdict(list)
    for s in source["shapes"]:
        lines[s["shape_id"]].append((int(s["shape_pt_sequence"]), xy(s["shape_pt_lat"], s["shape_pt_lon"])))
    lines = {k: [p for _, p in sorted(v)] for k, v in lines.items()}
    far = {}

    t, routes, times, skipped = defaultdict(list), {}, defaultdict(list), defaultdict(int)
    for r in source["stop_times"]:
        times[r["trip_id"]].append({**r, "stop_id": same[r["stop_id"]]})
    for trip in source["trips"]:
        r, rows = source_routes[trip["route_id"]], sorted(times[trip["trip_id"]], key=lambda x: int(x["stop_sequence"]))
        line = line_of.get(r["route_short_name"])
        rid = line["short_name"] if line else r["route_short_name"]
        routes.setdefault(rid, dict(route_id=rid, agency_id=r["agency_id"], route_short_name=rid,
                                    route_long_name=line["name"] if line else r["route_long_name"], route_type=3,
                                    route_color=r["route_color"], route_text_color=r["route_text_color"]))
        kept = []
        for i, x in enumerate(rows):
            key = trip["shape_id"], x["stop_id"]
            if key not in far:
                s = stops[x["stop_id"]]
                far[key] = distance(xy(s["stop_lat"], s["stop_lon"]), lines[trip["shape_id"]]) > MAX_STOP_DISTANCE
            if far[key] and 0 < i < len(rows) - 1:
                skipped[f"{rid} {trip['shape_id']} {x['stop_id']} {public[x['stop_id']]}"] += 1
                continue
            if kept and kept[-1]["stop_id"] == x["stop_id"]:
                continue
            kept.append(x)
        last = kept[-1]["stop_id"]
        t["trips"].append(dict(route_id=rid, service_id=trip["service_id"], trip_id=trip["trip_id"],
                               trip_headsign=HEADSIGNS.get(last, public[last]), direction_id=trip["direction_id"],
                               block_id=trip["block_id"], shape_id=trip["shape_id"]))
        t["stop_times"] += [dict(trip_id=trip["trip_id"], arrival_time=x["arrival_time"], departure_time=x["departure_time"],
                                 stop_id=x["stop_id"], stop_sequence=n, timepoint=x["timepoint"]) for n, x in enumerate(kept, 1)]
    used, shapes = {x["stop_id"] for x in t["stop_times"]}, {x["shape_id"] for x in t["trips"]}
    a = source["agency"][0]
    t["agency"].append(dict(agency_id=a["agency_id"], agency_name="Movisinú (Recaudar Sinú)", agency_url=a["agency_url"],
                            agency_timezone="America/Bogota", agency_lang="es"))
    order = [r["short_name"] for r in read("lines.csv")]
    t["routes"] = sorted(routes.values(), key=lambda r: (order.index(r["route_id"]) if r["route_id"] in order else len(order), r["route_id"]))
    t["stops"] = [dict(stop_id=i, stop_code=s["stop_name"], stop_name=public[i], stop_lat=s["stop_lat"], stop_lon=s["stop_lon"])
                  for i, s in sorted(stops.items()) if i in used]
    t["shapes"] = [s for s in source["shapes"] if s["shape_id"] in shapes]
    t["calendar"], t["calendar_dates"], known = calendars(source, start, end)
    code = lambda d: d.strftime("%Y%m%d")
    t["feed_info"].append(dict(feed_publisher_name="ColombiaTransit", feed_publisher_url="https://colombiatransit.co", feed_lang="es",
                               feed_start_date=code(start), feed_end_date=code(end), feed_version=f"{version}-{code(start)}",
                               feed_contact_url="https://github.com/ColombiaTransit/gtfs-monteria/issues"))
    t["attributions"] = [dict(attribution_id="recaudar-sinu", organization_name="Recaudar Sinú S.A.S.", is_producer=1,
                              attribution_url="https://recaudarsinu.com"),
                         dict(attribution_id="osm", organization_name="OpenStreetMap contributors (ODbL)", is_producer=1,
                              attribution_url="https://www.openstreetmap.org/copyright")]
    report = dict(source_version=version, source_calendar_end=known.isoformat(), skipped_stops=dict(skipped),
                  unnamed_stops=sorted(public[i] for i in used if i not in names or names[i]["source_name"] != stops[i]["stop_name"]),
                  new_lines=sorted(r for r in routes if r not in {x["short_name"] for x in read("lines.csv")}),
                  lines_without_trips=sorted({r["route_short_name"] for r in source["routes"]}
                                             - {source_routes[x["route_id"]]["route_short_name"] for x in source["trips"]}))
    return t, report


def write(tables, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, rows in sorted(tables.items()):
            f = io.StringIO(newline="")
            writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)), restval="", lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
            z.writestr(f"{name}.txt", f.getvalue())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat, default=datetime.now(ZoneInfo("America/Bogota")).date())
    parser.add_argument("--source", type=Path, help="a zip of the source feed, instead of a download")
    parser.add_argument("--version", action="store_true", help="only print the current version of the source")
    parser.add_argument("--output", type=Path, default=ROOT / "build/gtfs-monteria.zip")
    args = parser.parse_args()
    if args.version:
        print(manifest()["version"])
        return
    tables, report = build(*(from_zip(args.source) if args.source else download()), args.start)
    write(tables, args.output)
    report["counts"] = {k: len(v) for k, v in tables.items()}
    args.output.with_name("build-report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
