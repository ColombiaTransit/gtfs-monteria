# Modeled running times v3 — 2026-12-12

Run 48968205202 (artifact 16614211788) completed successfully, 51 tests. All 748 previously accepted intervals preserved, 52 newly accepted (30 with explicit offset exception), 800 accepted intervals in total. 33/44 originally rejected intervals completely recovered. 24/34 full GraphHopper timing profiles; 12 unresolved intervals in ten directions. Original timing report SHA-256 d2c4e6eccd387581a81b7dd96a21fe7a45f64fd2bbe416bb739244ae7de76162.

A local editor-only model covers all 34 directions. For the twelve unresolved intervals (60–120 m each), use the slower nearby accepted speed, capped at 30 km/h; require a neighboring accepted interval within 125m. This is a new provisional modeling assumption, not user-confirmed observed service. Preserve original rejected status, original missing duration, and neighboring evidence. No changes to geometry or accepted timings. The estimate covers 901.80m of 679447.43m (0.1327%), with total added modeled time 112.853 seconds across ten directions. The original report sums rounded per-direction missing distance to 901.81m. The full model remains an estimate, excluding dwell and layover.

| Route ID | Route | A→B minutes | B→A minutes |
|---|---|---:|---:|
|1|Pradera|22.36|24.87|
|2|Dorado|15.77*|12.83*|
|3|Aeropuerto|30.04*|22.01*|
|4|Santa Lucía|25.61|28.61|
|5|Panzenú|19.12|20.70|
|6|Rancho Grande|15.78*|19.01|
|7|KM30|33.54*|34.24|
|8|Aguas Vivas|31.85|35.51|
|9|Leticia|52.67|53.96|
|10|Sabanal|28.42|45.16*|
|11|Caño Viejo|35.76|37.66|
|12|Carrizal|27.77|28.73|
|13|Santander|23.35|25.41*|
|14|Tambo|16.99|16.78|
|15|Mogambo|30.70*|34.82|
|16|6 de Marzo|21.69|24.31|
|18|KM15|20.01|19.35*|

* Includes estimated residual interval(s). Independent wider-context GraphHopper check is implemented and pending CI. Context support is evidence of route corridor only, not a directly measured interval time. Do not equate complete model with 100% GraphHopper approval.

Next: validate original 2024 timetable layouts and timing-point locations, prepare explicitly estimated dwell assumptions and a local editor generator. Airport and Sabanal service windows remain unresolved. No public release.
