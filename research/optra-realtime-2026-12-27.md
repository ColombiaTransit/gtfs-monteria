# Montería — Movisinú / Op-Tra GTFS Realtime investigation
Research snapshot: 2026-12-27; existing bus GTFS only. No recurring probe, production endpoint, static schedule, or upstream dataset changed.

## 1. Sources and updated APK examination

- [Official passenger app listing](https://play.google.com/store/apps/details?id=com.recaudar.movisinu) describes GPS bus tracking and service notices.
- [Recaudar Sinú app](https://recaudarsinu.com/apps/movisinu), [GeekCorp Op-Tra project](https://geekcorp.co/portfolio/transporte-monteria) describe passenger information and operational fleet tracking; stack includes AWS IoT Core. The older [Busser](https://metrosinu.wordpress.com/busser/) initiative also advertised location and notices, but historical, availability not established.
- The maintainer's uploaded APK, Movisinú.apk (24,408,513 bytes, SHA-256 be3bccba035496f752585d0deb8385a62bbade6c6eb5017cb792ef08d83502dc), was locally inspected without executing. Manifest package com.recaudar.movisinu, versionName 2.0.2, versionCode 200024; Capacitor config confirms package. This supersedes the earlier missing-APK note.
- The native APK is primarily a React/Capacitor module-federation shell. Its index-3KBGKq0d.js obtains the passenger module version through ConfigCat flag movisinuLatestVersion and loads remoteEntry.js from the versioned public CDN https://rs-mobile-app-users.op-tra.com/apps/siu-movisinu. The default unconditionally public read-only client configuration returned version 2.0.46 (200, zero targeting or percentage rules). No SDK key retained in report, no individual targeting or user identifiers used. [ConfigCat JS docs](https://configcat.com/docs/sdk-reference/js/overview/) describe client-side configuration.
- Both unversioned guest fallback and the ordinary versioned 2.0.46 remote entry returned HTTP 403 (986-byte HTML). Stopped access attempts. No claim that current MFE code was obtained. No alternative geographic routing or access-control workaround.
- Fortunately, the maintainer previously supplied bundle.zip (3,280,857 bytes; SHA-256 c020fd7134364c8553a0e7eff02d07af865462565c5cb32b5b056fc05d14e646) dated 2026-12-13 in project history; archive entries dated 2026-11-23. This is the actual separately packaged Movisinú passenger MFE, including assets/App-Cku-fFRh.js and bundled static GTFS. Exact MFE version is not independently established; evidence below pertains to this supplied historical bundle, not assumed current build. No APK, bundle, raw JS, credentials or account data committed.

## 2. Realtime interfaces found in the supplied MFE

| Interface | Evidence | Classification |
|---|---|---|
| wss://rs-iot.op-tra.com:443/mqtt | Paho-style MQTT over WebSocket, QoS 1; AWS IoT custom authorizer | Strong vehicle-position candidate, authenticated |
| rs/topic/driver/bus-state | passenger route-map subscription by route code and vehicle; route code parsed from topic | Confirmed client-side topic family, not a received payload |
| https://api-mts.op-tra.com | HTTP wrapper using encryption | Account/service backend, not established as public realtime API |
| https://gtfs.op-tra.com/gtfs/latest.json | passenger app centralized GTFS cache and bundled fallback | Confirmed public static manifest, no RT files in index |
| Control-center messages | constant declared; no passenger subscription invocation found in bundle | Alert candidate only, not verified or tested |

The supplied app invokes the MQTT connection with a user identifier and access token from legitimate app authentication, including after sign-in. [Operator terms](https://recaudarsinu.com/terminos-y-condiciones) describe account registration and restrictions on access/reuse. Custom-authorizer parameters, access tokens, SDK keys and unrelated topics deliberately omitted. **No MQTT connection or subscription attempted** without authorized external access. No account, payment, driver identity, private vehicle history or telemetry queried. The only observed data is static/public data; no claim of realtime freshness, coverage, or native GTFS-RT.

### Vehicle field candidates from actual passenger rendering logic

| Field | Meaning / proposed GTFS-RT | Verification needed |
|---|---|---|
| bus_id or busCode | Stable vehicle.id candidate | uniqueness, pseudonymization, scope |
| lat, lng | raw vehicle coordinates | range, shape-distance and timestamps |
| matched, matched_lat, matched_lng | optional map-matched position used when valid | distinguish observed vs interpolated coordinates |
| matched_shape or route_id | source route/variant candidate (map renderer) | exact source shape/route crosswalk |
| timestamp | client multiplies by 1000, consistent with epoch seconds | actual payload, time zone and age |
| speed, bearing | candidate speed and bearing | actual units, range; speed converted to m/s only after verification |
| topicRouteCode | client derives route code from topic | distinguish public route from variant and exclude non-service topics |
| trip_id | not found in realtime rendering path | need associated service date and actual trip identity |

A passenger-facing stop arrival estimate is calculated locally: distances are measured along the route shape, divided by an assumed 15 km/h and converted to minutes; estimates above 60 min are suppressed. This is not a verified backend ETA, delay, or GTFS-RT TripUpdate. Do not treat interpolated markers or local heuristic arrival estimates as observed GPS or authoritative predictions.

## 3. Public direct HTTP checks and identity audit

At about 03:08–03:13 America/Bogota on 2026-12-27 (outside ordinary operation): public GTFS manifest 200, version v20261206145340, updated 2026-12-06. Lists nine static GTFS tables plus gtfsData.json and shapes.json, **no realtime files**. Verified each downloaded route, trip, stop, stop-time, calendar, calendar_dates, feed_info and gtfsData.json against SHA-256 manifest. The earlier Recaudar website GET /api/info and /api/rutas returned 503 (91 bytes) on this visit, not JSON. Earlier 200s documented in recaudar-api.md; this is a temporary error observation, not proof of withdrawal. No retries or high-rate polling. No indexed independent native GTFS-RT endpoint identified through targeted public searches.

The public gtfsData.json contains 20 routeMapping entries, 20 routeVariants groups, 2,273 tripToRouteMapping records and 20 routeThresholds entries (headway/distance configuration; not telemetry). All 2,273 mapping values exactly match source trips.route_id. This is unusually strong static linking evidence.

Compared the source with the currently published ColombiaTransit GTFS feed version v20261206145340-20261222, validity 2026-12-22 – 2027-03-21. Source calendar expires 2026-12-31; later dates are the project's extrapolation, not observed operator schedules.

| Item | Operator | Published | Verified mapping |
|---|---:|---:|---|
| route variants / public lines | 47 | 14 | 30 source route IDs with scheduled trips map to 14 public lines; 17 unused source route IDs excluded |
| trips | 2,273 | 2,273 | All IDs match and service_id, direction_id, block_id, shape_id preserved |
| stops | 335 | 316 | 316 identical IDs and coordinates; one coordinate alias and remaining omitted stops under existing builder rules |
| stop_times | 72,696 | 72,595 | 101 fewer ordered occurrences in published feed |
| ordered trip stop patterns | 2,273 | 2,273 | 1,995 exact; 2,172 match after existing rounding/canonicalization and consecutive duplicate removal; every published pattern an ordered subsequence |

No frequencies.txt; these are individually scheduled trip IDs unlike frequency-based feeds in some other cities. For live trip binding require payload evidence, date, service and confirmed route/shape. No live event can be linked solely by a static trip table. Use explicit route crosswalk (including D1-MONS/MOSN -> D1), never guess from labels or assign an unused source route to a current line. Reject/review unmapped stops; preserve the released stop_sequence even when source sequence numbers differ.

See [optra-realtime-identity-2026-12-27.json](optra-realtime-identity-2026-12-27.json). Run offline:
```sh
python research/tools/audit_optra_realtime_identity.py --source-dir raw --release release.zip --output research/optra-realtime-identity-2026-12-27.json
python -m unittest discover -s research/tools -p test_optra_realtime_identity.py
```
Raw directory requires latest.json, routes.txt, trips.txt, stops.txt, stop_times.txt, gtfsData.json from its versioned basePath. No third-party raw files included.

## 4. Alerts and the new SETP

Passenger app describes service notifications and has local bus proximity notifications; these are not proof of an Alert feed. Control-center message topic declared only, not subscribed or accessed. Municipal [February 7 mobility notice](https://www.monteria.gov.co/publicaciones/6046/hacemos-un-llamado-a-la-movilidad-responsable-en-la-margen-izquierda-secretaria-de-transito-de-monteria/) and contemporaneous [bridge traffic report](https://caracol.com.co/2026/02/07/cambian-los-sentidos-viales-en-dos-puentes-de-monteria-por-emergencia-invernal/) are examples of disruption sources, but not route-specific notices with confirmed start/end. No historical or inferred live alert emitted. [February 2 navigation suspension](https://www.monteria.gov.co/publicaciones/6024/alcaldia-de-monteria-suspende-navegacion-por-el-rio-sinu-ante-aumento-del-caudal/) concerns planchones and smaller boats, not a bus alert; do not attach to Movisinú or Businú which launched later.

The Ministry [project report](https://mintransporte.gov.co/loader.php?idFile=33109&lFuncion=exposeDocument&lServicio=Tools2&lTipo=descargas) outlines the planned SETP passenger BusApp with routes/stops/arrivals. [November 2026 announcement reporting](https://larazon.co/monteria-estrenara-su-setp-en-enero-de-2027-la-flota-renovada-llegaria-en-septiembre/) projects new SETP operation from January 2027 with changing control responsibilities. This is a planned launch, not verification of deployed passenger API or shared Op-Tra identities. Recheck authority and network when launched; include Businú separately only when a verified source and correct mode/agency are available. No assumption of coverage beyond the 14 published Movisinú lines.

## 5. Decision and next gate

- VehiclePositions: strong technical candidate, blocked on provider-approved MQTT/public GTFS-RT access, freshness and scope/identifier sampling. Use only actual GPS measurements, stable opaque vehicle IDs, verified timestamp and source-to-release route mapping; do not expose driver data.
- TripUpdates: static IDs excellent but actual trip binding and authoritative predictions absent. No delay or arrival time inferred from the 15 km/h UI heuristic.
- ServiceAlerts: candidate notification channels, no structured passenger alert payload or current route-specific verified notice. Require authoritative public message source, valid route selectors, start/end evidence, attribution.
- Ask Recaudar Sinú/GeekCorp for a documented public or partner GTFS-RT endpoint (or sanctioned read-only transport telemetry subset), expected timestamp and speed units, published route/trip/stop IDs, operator coverage, rate limits and permission for redistribution. Ask Montería Amable for SETP cutover data. Prior maintainer approval relates to static feed only; there is no verified realtime redistribution permission.
- Until then, no placeholder realtime protobuf, no credential reuse, no production updater. If legitimate sample access becomes available, test during service hours, compare live updates 30–90 seconds apart and check route geometry and trip-instance identities. Native GTFS-RT publication is not demonstrated.

**Conclusion:** Op-Tra transport telemetry architecture and passenger integration are identified from supplied application material. Static identity mapping is ready for an authorized integration. The live transport stream is not independently observed.
