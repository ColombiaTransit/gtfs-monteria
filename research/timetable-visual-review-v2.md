# Timetable visual review v2 — 2026-12-12

All twelve indexed Movisinú/Recaudar Sinú PDFs for seven baseline routes were reopened and visually inspected at page 1 on 2026-12-12. URLs are recorded in timetables.csv. This supersedes the earlier text-only column assignment in timetable-review-v1.md, not the current-validity or redistribution gate. No full departure lists or user-provided feed are committed.

| Document | First timing point (count, first–last) | Second timing point (count, first–last) | Intermediate |
|---|---|---|---|
| santa_lucia_habil | Santa Lucía 19, 05:33–17:56 | 41K4 20, 06:28–18:20 | — |
| km30_habil | KM30 24, 06:00–18:05 | 41K4 21, 06:00–16:59 | — |
| km30_fest | KM30 10, 08:30–18:05 | 41K4 10, 07:19–16:59 | — |
| aguas_vivas_habil | Aguas Vivas 13, 06:15–18:15 | 41K4 11, 07:15–17:16 | — |
| aguas_vivas_fest | Aguas Vivas 4, 09:00–17:30 | 41K4 4, 09:58–18:28 | — |
| leticia_habil | 41K4 4, 05:20–15:10 | Tronco 4, 06:40–16:40 | Granero Colón 4 |
| leticia_fest | 41K4 3, 06:50–15:50 | Tronco 3, 08:10–17:20 | Granero Colón 3 |
| cano_viejo_habil | C. Viejo 5, 06:00–16:30 | 41K4 4, 06:50–15:30 | — |
| cano_viejo_fest | C. Viejo 3, 07:50–16:30 | 41K4 3, 06:50–15:30 | — |
| carrizal_habil | Carrizal 7, 05:57–17:17 | 41K4 6, 06:34–16:20 | — |
| carrizal_fest | Carrizal 6, 07:46–17:38 | 41K4 5, 08:36–16:40 | — |
| km15_habil | KM15 33, 06:10–18:36 | Parque 29, 06:50–17:44 | — |

Local transcription validated against document counts: 258 timing records, 251 endpoint/departure candidates (200 Hábil or Lunes–Sábado, 51 Festivos), seven intermediate timing records, zero unassigned columns. The Granero Colón column is consistent with the city-to-Tronco order and occurs 10–20 minutes after 41K4; interpret as intermediate candidates, not additional trips. The malformed 15:30 pm in Leticia Hábil is interpreted as 15:30. PM values in KM15, KM30 Hábil and Santa Lucía normalized by reading each subcolumn in chronological order. Actual stop IDs remain unassigned.

Calendar: preserve literal source labels. Aguas Vivas Hábil does not explicitly establish Saturday service. Santa Lucía and KM15 have no indexed Festivos timetable. Festivos as Sunday remains the earlier provisional assumption, not a confirmed Sunday timetable. Do not equate missing timetable with proof that no service operates. No 2024 fare carried forward as current.

Timing-point alignment: directions starting at 41K4 use A_to_B for routes 4,7,8,9,11,12 as endpoint-label hypotheses. Rural starts use B_to_A. Caño Viejo versus Palotal, Carrizal's Parque Catedral itinerary versus 41K4 timing column, and KM15's Parque versus 27K4 require location verification. The local candidate inventory has substantial endpoint gaps (e.g. Carrizal A_to_B last candidate ~14.77km before endpoint, Caño Viejo B_to_A first ~8.72km after start, KM15 B_to_A first ~9.25km after start). Do not assign a terminal departure time to a remote first mapped stop. Preserve full-shape time origin and calculate offset to first candidate, or hold direction if timing point unknown.

## Aeropuerto (3)
Primary airport page search result https://dev-mtr.airplan.aero/como-llegar (direct open inaccessible) describes roughly hourly departures from Terminal around 07:00–17:30. Independent secondary travel-information page https://mail.aeropuertosdelmundo.net/aeropuerto-MTR-transporte/ dated 2026-11-08 also reports 06:00–18:00 from airport and repeats terminal window/hourly frequency. This improves the reverse-direction evidence but does not establish exact departures, exact last departure, frequency by day, or holiday service. Proposed editor frequency model: A_to_B airport–terminal 06:00–18:00, B_to_A terminal–airport 07:00–17:30, 60 minutes provisional both ways, weekdays only as a model assumption if selected. Do not treat 17:30 as necessarily an actual scheduled departure. User-supplied GTFS has nine weekday trips each way with different windows; only corroborates service presence, not the proposed dispatch times. First A_to_B mapped stop is ~7.96km from airport geometry origin, so airport terminal boarding location still requires evidence.

## Sabanal (10)
Prior POT historical estimate 150-minute headway (row 21) remains. No primary or independent current rural service window found. User-provided GTFS route 37244014 has one shorter loop, 12 nominal weekday departures, 01:15–12:15, unlike the two current KMZ directions. Public Moovit schedule https://moovitapp.com/index/es-419/transporte_p%C3%BAblico-time-s2-Monter%C3%ADa-6129-2060393-37244014-5149151-0 gives inconsistent day patterns and clock display. This is not independent corroboration, and no arbitrary timezone correction is made. Do not transfer that schedule. Hold for explicit rural window assumption or more primary evidence. Furatena remains excluded.

## Urban service and dwell
Keep earlier approved urban frequencies and windows in operational-register-v1.csv (8 routes). No more authoritative current replacement found. Original uploaded GTFS has identical arrival/departure values on all 148,782 stop_times rows; it does not establish measured boarding dwell. Proposed editor-only dwell assumption: 15s at each intermediate candidate stop, 0 at trip endpoints, no terminal layover included. This is a new modeling decision, not field evidence. Add to running-time profile once, avoid double counting in observed schedule intervals. Published timing-point times take priority and should constrain interpolation when location and pairing are reliable. Full timetable layout verified; current service, timing-point coordinates, dwell and reuse remain unverified. Local CSV with 258 records supplied separately. No public GTFS.
