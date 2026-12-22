"""Check the built feed and print the release notes in Markdown."""
import csv
import io
import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path


def main(directory):
    notices = json.loads((directory / "validation/report.json").read_text())["notices"]
    report = json.loads((directory / "build-report.json").read_text(encoding="utf-8"))
    count = lambda level: sum(n.get("totalNotices", 0) for n in notices if n.get("severity") == level)
    if count("ERROR"):
        raise SystemExit("Validator errors; refusing release")
    with zipfile.ZipFile(directory / "gtfs-monteria.zip") as z:
        rows = lambda name: list(csv.DictReader(io.StringIO(z.read(name + ".txt").decode())))
        routes, stops, info, trips, times = rows("routes"), rows("stops"), rows("feed_info")[0], rows("trips"), rows("stop_times")
    day = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:]}"
    first = {x["trip_id"]: x["departure_time"][:5] for x in times if x["stop_sequence"] == "1"}
    departures = defaultdict(list)
    for t in trips:
        departures[t["route_id"], t["service_id"]].append(first[t["trip_id"]])
    cell = lambda v: f"{len(v)} trips, {min(v)}-{max(v)}" if v else "no service"
    print("""GTFS feed for the Movisinú buses of Montería, Córdoba. Unofficial: made by ColombiaTransit, not by the city or the operator.

**The timetable is real:** trips, times, stops and lines come from the feed of the operator, Recaudar Sinú.

**Download:** https://github.com/ColombiaTransit/gtfs-monteria/releases/latest/download/gtfs-monteria.zip

Trips per day in both directions together, with the first and last departure:

| Line | Weekdays | Saturday | Sunday | Public holidays |
|---|---|---|---|---|""")
    for r in routes:
        cells = " | ".join(cell(departures[r["route_id"], s]) for s in ("HABIL", "SAB", "DOM", "FES"))
        print(f"| {r['route_short_name']} {r['route_long_name']} | {cells} |")
    print("\nThe operator lists Sunday and holiday service for a few lines only. The other lines may still run then.")
    print(f"""
Valid from {day(info['feed_start_date'])} to {day(info['feed_end_date'])}. {len(stops)} stops. MobilityData validator: errors 0, warnings {count('WARNING')}.

Source: version `{report['source_version']}` of the [feed of Recaudar Sinú](https://gtfs.op-tra.com/gtfs/latest.json).

## Changes to the source

- **Stop names:** the operator only has codes for most stops, such as `BD148`. This feed names them after the crossing, neighbourhood or landmark. The code of the operator is in `stop_code`.
- **Lines:** both directions of a line are one route. The Saturday service of D1 from Mocarí is part of D1.
- **Headsigns:** the name of the last stop, without the codes of the operator.""")
    if report["skipped_stops"]:
        print("- **Skipped stops:** left out on trips that do not pass within 150 metres: "
              + "; ".join(f"{k.split(' ', 3)[3]} on {k.split(' ')[0]} ({n} trips)" for k, n in report["skipped_stops"].items()) + ".")
    print(f"""
## Assumptions

- **Dates after {report['source_calendar_end']}:** the calendar of the operator ends there. The same timetable is continued until the end of this feed. The operator has not confirmed this. A new timetable is picked up automatically within a day.
- **Public holidays** after that date get the holiday service of the operator.
- **Stop names** were derived from OpenStreetMap and have not been checked on site.

**Not included:**
- **Lines without trips in the source:** {', '.join(x for x in report['lines_without_trips'] if not x.startswith('CL-'))}. The operator has them in its system, but without a timetable.
- **Fares.**

Corrections are welcome as an [issue](https://github.com/ColombiaTransit/gtfs-monteria/issues), in Spanish or English.

Stop names contain data © OpenStreetMap contributors, available under the [ODbL](https://www.openstreetmap.org/copyright).

> **En español:** feed no oficial de los buses Movisinú de Montería. Los viajes, horarios, paraderos y recorridos son los del operador, Recaudar Sinú. ColombiaTransit agregó nombres legibles a los paraderos y prolongó el calendario del operador.""")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
