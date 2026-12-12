# Local editor preview v2 — 2026-12-12

Revision 2 uses the same geometry and modeled running times as revision 1. The source inputs are pinned and prepared locally using scripts/prepare_editor_v2.py. The new generator option --revision 2 accepts only the revised input hashes; default revision 1 is retained.

## New timing point hypotheses

- Carrizal A_to_B: official 2024 weekday and holiday timetable columns explicitly label 41K4. The KMZ starts at Calle 41/Carrera 4 (-75.879117,8.763438). Adopt 11 departure candidates for the local editor only. The text itinerary still mentions Parque Catedral, so exact boarding remains unverified. Sources: https://recaudarsinu.com/assets/horarios/HorarioCarrizal-HABIL.pdf and https://recaudarsinu.com/assets/horarios/HorarioCarrizal-FES.pdf.
- KM15 A_to_B: Parque column (29 departures). The municipality identifies Parque Laureano Gómez by Calle 27 and Carrera 4 (https://www.monteria.gov.co/publicaciones/3876/alcaldia-de-monteria-realizara-acompanamiento-institucional-en-las-marchas-y-concentracion-de-este-martes/). The KMZ begins at 27K4 (-75.886249,8.755091). This supports an editor-only geographic hypothesis, not a confirmed exact timing point. The 2024 itinerary is internally inconsistent (KM30 fragment); https://recaudarsinu.com/assets/horarios/HorarioKm15-HABIL.pdf.
- Caño Viejo B_to_A remains held. Local route description distinguishes Palotal and Caño Viejo, while the municipality and school use the joint corregimiento name. The Registraduría 2026 school reference (-75.89840354,8.85809198283196) is 1173.5m from the KMZ start, 170.2m from the reviewed shape. It is not a verified stop or timing point. Eight departures remain excluded; do not assume interchangeability.
- Sabanal still lacks independently corroborated service windows; both directions excluded. No new arbitrary rural window.

## Terminal candidate review

Recover the five previously excluded terminal_review passages from the supplied GTFS pattern analysis: one Dorado return endpoint, two airport endpoint visits (same source ID), one Caño Viejo arrival endpoint, one KM15 city origin. All retain original coordinates, pass <=20m offset, heading cosine >=0.85 and signed left offset <=3m, and are checked for unique route/direction/stop and strictly increasing chainage. KM15's source pattern starts elsewhere but this passage is aligned with the reviewed geometry origin. No physical boarding verification. Caño Viejo's return endpoint stop remains excluded due to left offset. Network candidate inventory increases from 795 to 800 visits, from 379 to 382 unique source IDs.

## Local build result

16 routes, 31 directions, 375 distinct stops, 757 direction stop visits, 277 trip records (243 historical departure candidates and 34 frequency templates), 4657 stop_times, 25150 shape points, 98 frequency intervals. All local structural assertions and ZIP integrity checks passed. Same calendar and dwell assumptions. Large gaps and incomplete rural stop coverage remain. No current operator or reuse permission established.

Canonical validator completed locally on the actual revision-2 ZIP, SHA-256 f0f690fc350e1a97cf2832cbee0713cd7613150dfe7dee460141831b080da2c2. GitHub run 48971366847 passed 61 unit tests and retrieved the official MobilityData CLI v8.0.1 with verified published SHA-256; artifact 16616075636 contains only the validator binary. Local validation with Java 21, country CO and date 2026-12-12 returned exit 0, zero errors, six warnings (five mixed_case_recommended_field, one missing_feed_contact_email_and_url), zero system errors. Do not invent a contact address or change source names merely to suppress warnings. Local report supplied separately. No source-derived data or feed uploaded; no public release. A clean structural result does not verify physical boarding locations, schedules or source reuse rights.
