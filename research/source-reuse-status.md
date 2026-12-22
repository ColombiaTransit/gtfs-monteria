# Source reuse status — 2026-12-12

The project maintainer confirmed that the stops from the supplied Montería GTFS may be reused ("We mogen de stops hergebruiken"). This removes the previously recorded stop-reuse blocker for the reviewed stop inventory and derived GTFS stop data. This is a maintainer confirmation, not an independently inspected license document; retain source attribution and any applicable license conditions.

The confirmation concerns stops. It does not by itself establish permission for redistribution of the original third-party GTFS, its schedules, original timetable PDFs, or other source datasets. Do not copy the entire original feed or original PDFs into the repository. Review any separately applicable source conditions.

The local editor preview revision 2 is unchanged: 16 routes, 31 directions, 375 stops, 277 trip records. SHA-256 f0f690fc350e1a97cf2832cbee0713cd7613150dfe7dee460141831b080da2c2. The earlier validation result was zero errors and six warnings. Physical boarding locations, timing-point hypotheses, current operations and omitted directions remain provisional.

The existing draft prerelease v0.1.0-alpha.1 is intended for editor review, not a latest production feed. Upload of the validated ZIP still requires a release asset attachment; the connected repository tools do not expose a binary release upload action.

## Update 13 December 2026

The maintainer approved publishing the version derived from the feed of the operator, as release `v1.0.0`. The operator publishes the source without a licence.
