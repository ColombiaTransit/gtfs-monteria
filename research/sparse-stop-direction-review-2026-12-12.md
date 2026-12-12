# Sparse direction stop review — 2026-12-12

Follow-up to uploaded-gtfs-stop-mapping-2026-12-12.md. The same user-supplied GTFS and pinned corrected geometry (run 48946232554, artifact 16604795779) were reopened locally. All 752 previously mapped candidates retained.

## Method

Re-evaluate the 19 locally ordered Sabanal loop matches separately, retaining only points within 20 m of the target direction, heading cosine >=0.85, signed left offset <=3 m and >=15 m from a shape endpoint. These are local geometry candidates, not acceptance of the uploaded loop as the current complete route.

For all four sparse directions, compare original stop positions of already mapped candidates on other routes against the target direction. Require the same distance/heading/side/end criteria, a single eligible local passage, and matching donor and target geometry at offsets -40, -20, 0, +20 and +40 m from their respective projections (maximum separation 8 m, full 80 m context required). Reject inconsistent repeated-passage positions. Prefer original same-route evidence, then donors supported by more distinct routes. Suppress additional inferred passages within both 50 m chainage and 50 m physical distance of a retained candidate; do not merge stop identities. Preserve original coordinates, sort by target chainage and validate uniqueness of route/direction/source stop ID.

## Local results

| Route | Direction | Before | Same-route loop | Shared corridor | After | Largest uncovered interval, including endpoints (km) |
|---|---|---:|---:|---:|---:|---:|
| Sabanal | A_to_B | 0 | 6 | 8 | 14 | 8.452 |
| Sabanal | B_to_A | 0 | 11 | 2 | 13 | 16.956 |
| KM15 | A_to_B | 4 | 0 | 7 | 11 | 12.471 |
| KM15 | B_to_A | 1 | 0 | 9 | 10 | 9.253 |

Network: 795 candidate passages (+43), 379 distinct source stop IDs (+5), all 34 directions have at least two candidates. 17 additional same-route local loop candidates and 26 inferred shared-corridor candidates. No duplicate route/direction/stop combinations; zero new candidate threshold violations. Original coordinates preserved. 16 local review records (including two loop threshold failures and near-existing alternatives). These are not the complete inventory of remaining unresolved legacy visits.

The long gaps make these four directions incomplete despite the minimum-two-stop coverage. Shared roadway does not establish that the target service uses every donor stop. Do not treat the largest uncovered intervals as proof of absence of service. Do not invent intermediate stops or assume boarding along every road. No independently verified boarding positions. Furatena remains parked.

Local reproducibility package supplied to user: monteria-stop-mapping-expanded.zip, including fill_stop_gaps.py, map_uploaded_stops.py, report.json, summary.csv, additional-candidates.csv, all-mapped-candidates.csv, target-direction-stops.csv, target-direction-stops.geojson, remaining-local-review.csv. Detailed stop coordinates and user-provided feed remain outside public repository pending reuse assessment. No GTFS released.
