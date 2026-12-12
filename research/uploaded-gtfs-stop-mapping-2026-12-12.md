# User-provided GTFS stop mapping — 2026-12-12

Source: user-provided gtfs-monteria.zip, SHA-256 6208daaa0aaaf1b8f25656484a26abdb6fabdf061679325550f992260b8085be. Agency Metrosinú, agency_url https://moovitapp.com. Provenance, current operation and redistribution permission not independently established. Keep source and derived detailed stop inventory local until reuse basis is confirmed.

Source contains 20 routes, 550 stops, 3,887 trips, 148,782 stop_times records, 39 distinct route/shape/stop-sequence patterns. Calendar is 2026-12-11 through 2027-12-10, not verified schedules. 17 routes correspond by name and geometry to existing research network. Their 33 source patterns contain 989 visits and 479 unique source stop IDs. Review uses corrected geometry artifact 16604795779 from run 48946232554, review.geojson SHA-256 09eed09a5ab5483afe0b358ab46b3a7da388927a9c0bc99bd4a92ea594ac7bc5. Original point coordinates preserved. Source shape progression identifies direction independently of potentially misleading headsigns. Local heading calculated over 12m on either side; match candidates within 30m, maximize number of monotone matches in source stop order, then minimize distance and direction cost. Strict selection: distance <=20m, heading cosine >=0.85, signed left offset <=3m, no competing ordered repeated passage within 5m distance cost, not within 15m of endpoint. Do not equate source IDs with Recaudar API or municipal IDs.

## Results (validated locally)
| Route ID | Route | A_to_B | B_to_A | Total |
|---|---|---:|---:|---:|
|1|Pradera|30|38|68|
|2|Dorado|31|27|58|
|3|Aeropuerto|20|23|43|
|4|Santa Lucía|16|17|33|
|5|Panzenú|41|37|78|
|6|Rancho Grande|33|31|64|
|7|KM30|19|14|33|
|8|Aguas Vivas|18|17|35|
|9|Leticia|13|15|28|
|10|Sabanal|0|0|0|
|11|Caño Viejo|18|16|34|
|12|Carrizal|16|10|26|
|13|Santander|41|40|81|
|14|Tambo|35|32|67|
|15|Mogambo|23|25|48|
|16|6 de Marzo|24|27|51|
|18|KM15|4|1|5|
|Total||382|370|752|

752 strict candidates / 374 unique source IDs; median distance 4.30m, max 17.47m. 31/34 directions with two or more candidates. No duplicate strict source stop ID within direction, no descending chainages, all source coordinates unchanged. 237 additional review passages: 134 outside 30m, 53 left-side, 19 Sabanal loop matches, 13 heading, 7 direction/order, 5 terminal, 3 distance 20–30m, 2 ambiguous repeated source passages, 1 source order/distance. No independently verified boarding positions. 845 passages have an ordered diagnostic projection, including the 752 strict candidates. 411 distinct source IDs have a projection.

Sabanal source shape is a 31.647km loop; corrected shapes are 15.270km and 24.409km. Ordered split places 12 local matches in B_to_A and 7 in A_to_B, all review-only. KM15 source differs in urban corridor, Carrizal source endpoints ~5.4km from reference terminal, Mogambo and 6 de Marzo legacy variants have shorter coverage. Do not infer missing stops or change corrected geometry solely to accommodate the uploaded file. Furatena 24 (Furatena–Santa Elena in source, not El Privilegio–UPB in API), P2 Pradera Mercasur and C2 Cantaclaro–La Esperanza lack accepted geometries; 235 source passages excluded. Keep these separate.

Local output supplied to user: monteria-stop-mapping-review.zip, containing all-stop-passages.csv, mapped-stop-candidates.csv, route-direction-summary.csv, shape-alignment.csv, excluded-patterns.csv, stop-passages.geojson, reviewed-route-shapes.geojson, report.json, map_uploaded_stops.py and README.txt. No source ZIP, raw stop list, schedules or detailed derived positions are committed to the repository. Review candidates only, not public GTFS. Continue with targeted review of 237 remaining passages, then independent source/reuse assessment and endpoint/coverage validation.
