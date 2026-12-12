# Stop evidence review — 2026-12-12

Scope: 17 routes, 34 directions, 591 API occurrences and 146 distinct IDs, excluding parked Furatena. Baseline: run 48948226626, 82 occurrences with an OSM geographic lead. Geometry: run 48946232554. Road snapshot: run 48879807949.

A local review of the user-supplied municipal contractor report (INFORME DE GESTION FINAL BIG.pdf, SECOP 804228578, May 2026), read using text captions on physical pages 20–91 and 177–193, extracted 159 usable caption records. The earlier inventory counted 160 Bandera/PEP captions; one was not recovered in this extraction. This pass did not revalidate photos or publish the original report.

- 16 API IDs / 69 occurrences have a candidate municipal name/code link; these are not confirmed identities or stop coordinates.
- 21 API IDs / 56 occurrences have an endpoint geographic lead derived from explicit candidate aliases to KMZ termini.
- 21 municipal codes / 27 code-junction pairs have a matching shared OSM road junction within 30 m of at least one route shape. Street-range captions and reported missing/stolen signs were excluded where identifiable.
- 11 API IDs / 15 occurrences have a candidate municipal street-code junction link.
- 36 API IDs / 144 occurrences have a nearby named street junction (20 m); these are usually ambiguous and not boarding points.
- 133 occurrences have an OSM named-object, endpoint or municipal junction lead. Including broad street junction possibilities gives 262 occurrences. The counts overlap; do not sum them.
- Initial sequence screening for 26 direction hypotheses: 18 with at least two ordered anchors, eight insufficient; eight API directions unassigned. 15 street occurrences have a single junction bracketed between two ordered geographic anchors, 76 multiple, 27 without both anchors. No verified physical stop positions.

These are geographic research candidates, not an accepted stop inventory. Named landmarks can be large areas and street-only labels can describe different places on different routes. Municipal signs require current location and direction verification. No route service, continuous boarding rights, or redistribution permission inferred. No full third-party report or raw stop extract committed.

The second-pass script independently queries the same private Overpass instance, expands explicit candidate aliases, retains endpoint aliases and hypotheses, preserves repeated street passages and vetoes inconsistent anchor order. Its counts may differ from the local screening because it preserves additional repeated projections and expands aliases; keep the two methods distinct.
