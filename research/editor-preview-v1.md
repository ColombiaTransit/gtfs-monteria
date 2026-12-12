# Local editor preview v1 — 2026-12-12

Built locally from the pinned 34-direction geometry, reviewed 795 candidate passages, complete modeled timing profile, and 258 locally transcribed timing records. The detailed third-party/source-derived inputs and output ZIP remain local; they are not checked into GitHub or distributed publicly. Source reuse permission and current operator/service verification remain unresolved.

## Build

Run `scripts/build_editor_feed.py --geometry <final geometry artifact ZIP> --stops <all-mapped-candidates.csv> --times <modeled timing report.json> --schedule <timetable-timing-points.csv> --out <local output directory>`. Python dependencies: pyproj; holidays recommended to check the pinned Colombian holiday dates. Input SHA-256 values are validated before the build. Do not substitute regenerated inputs without reviewing their hashes and results. Source geometry: run 48946232554, artifact 16604795779. Local timing report from the PR 15 model. The candidate stops and timetable CSV are the local review outputs supplied in this conversation.

## Results

16/17 in-scope routes, 29/34 directions, 370 unique candidate stops, 725 distinct direction stop visits. 237 trip records: 203 departure candidates from 2024 timetable PDFs and 34 frequency templates (98 frequency intervals, exact_times=0). 4,122 stop-time rows; 23,593 shape points. Calendar 2026-12-12–2027-03-11 inclusive, holidays 2026-12-25, 2027-01-01, 2027-01-11. No actual current dispatch or boarding verification. Local structural/semantic assertions and ZIP integrity checks passed; the official MobilityData validator was not run (network unavailable in local environment). This is an editor-only preview, not a journey-planning or public GTFS release.

## Exclusions

- Sabanal, both directions: rural operating window unresolved.
- Caño Viejo B_to_A: rural timing point C. Viejo versus Palotal not verified (8 departures).
- Carrizal A_to_B: urban timing point still in review (11 departures).
- KM15 A_to_B: Parque versus 27K4 unresolved (29 departures).
- Seven Granero Colón intermediate times preserved for review, not additional trips.
- Furatena outside the original accepted 17-route geometry scope.

## Model decisions

Use 05:00–21:00 and previously approved urban headways for eight urban routes; no weekday peak on weekends or Colombian holidays. Airport approximate hourly service on weekdays only is a provisional calendar assumption. PDF calendar labels are preserved conservatively: Hábil weekdays, Lunes–Sábado Monday through Saturday, Festivos Sundays and holidays by the earlier provisional convention. Missing day data does not establish absence of service. Apply 15 seconds at intermediate mapped stops only, an explicit model assumption. Use modeled running time from the full route origin, not the first mapped stop, to offset each departure. Stops retain their original coordinates, not projections. Shapes retain reviewed routes (consecutive coincident points removed). Large stop coverage gaps and missing terminal boarding stops remain, including in included directions. Headsigns are geographic endpoint labels, not proof that the endpoint has a boarding stop. Unverified virtual agency for editor review, no fares, no continuous boarding. Do not publish without resolving those limits.

Local output includes editor-preview-report.json, direction-coverage.csv and held-timetable-records.csv. The first local build successfully validated references, ordered chainages, times, distinct stop IDs per trip and nonoverlapping frequency intervals; no canonical validator result is claimed.
