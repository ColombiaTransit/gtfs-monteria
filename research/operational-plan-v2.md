# Operational plan v2 — 2026-12-12

Build on operational-register-v1.csv, reviewed geometry (17 routes, 34 directions) and the 795 local candidate stop passages. Source reuse and physical boarding verification remain unresolved. Stop coordinates are not committed.

## Service model

- Eight urban routes (1, 2, 5, 6, 13, 14, 15, 16): previously agreed provisional 05:00–21:00 window, weekday peaks 06:00–09:00 and 16:00–19:00, Saturday/Sunday/Colombian holidays off-peak. Headways per operational-register-v1.csv. Historical estimates, not actual dispatch data.
- Seven rural PDF routes (4, 7, 8, 9, 11, 12, 18): use separately verified departure timing points and source day labels. The 2024 documents are indexed and collected in an unpublished draft release. Original layout has not yet been visually checked in this round; do not generate trips from text-only counts. Caño Viejo weekday column assignment, KM15 urban timing point, Leticia intermediate point and Aguas Vivas Saturday status require explicit checks.
- Airport (3) and Sabanal (10): partial evidence only; no fabricated reverse or rural service windows. Furatena remains parked.
- No current fare or operator assignment inferred from historical documents. Do not copy the uploaded legacy GTFS schedules as current service.

## Running times

Use the existing GraphHopper bus profile, pinned reviewed geometry and road evidence. Partition each direction into sections <=1000 m with intermediate points <=200 m apart. Require endpoint and via distance <=10 m, symmetric sampled deviation <=25 m, length ratio 0.9–1.1, modeled speed 3–80 km/h, cumulative backwards progression <=20 m, ordered vias, and no sampled reverse/off-network/conditional road conflicts. Subdivide rejected sections up to twice. A rejected section is not assigned a duration; full route running times only when all sections pass. No changes to geometry. These are modeled motion times, not observed passenger-service journey times. Dwell and terminal layover remain separate.

Next: validate timing results, recover original PDF layouts for local research, resolve timing-point and day-type gaps, add dwell assumptions explicitly, and construct a local editor feed. Public release remains gated on reuse rights and operational verification.
