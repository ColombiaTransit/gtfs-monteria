# Movisinú APK research — 2026-12-12

## APK evidence

User-supplied Movisinú APK, SHA-256 `be3bccba035496f752585d0deb8385a62bbade6c6eb5017cb792ef08d83502dc`. Static inspection of packaged JavaScript and DEX bytecode. No APK, proprietary JS, tokens or user data retained in GitHub.

The Android shell's `assets/public/assets/index-3KBGKq0d.js` resolves the ConfigCat flag `movisinuLatestVersion`, using the locally stored user identifier or "unknown". It builds the versioned URL under `https://rs-mobile-app-users.op-tra.com/apps/siu-movisinu`. The app uses `Filesystem.downloadFile({url,path,directory})` without app-supplied headers or parameters, caches the archive under internal data storage, extracts it, locates remoteEntry.js, and updates its cached-version/local-URL preferences. Module Federation can load the remote entry directly.

Native DEX method-reference and string inspection (not a full Java source decompilation):

- FilesystemPlugin.downloadFile delegates to obfuscated filesystem implementation class l, methods e/f/d (via worker thread).
- l.d reads optional headers, params, timeout, redirect and method arguments. Default method GET. The caller supplies none of those optional arguments.
- r0.f$a.c uses URL.openConnection and HttpURLConnection; r0.e.l sets Accept-Language from the device locale; r0.e.q applies supplied headers.
- r0.e.s has generic optional TLS integration via reflection on io.ionic.sslpinning.SSLPinning. No such class definition was found in the APK's DEX. No app-specific download auth was identified in the traced path. Runtime platform headers/cookies or server-side controls cannot be ruled out.
- No literal Barranquilla GraphQL endpoint, ServiceMngCompressedItineraryListing, compressedModsBase64 or data.recaudarsinu.com occurs in the inspected shell JS. This does not prove the remote module lacks these references.

## Remote module status

[Run 49022946087](https://github.com/ColombiaTransit/gtfs-monteria/actions/runs/49022946087) returned HTTP 200 from ConfigCat, default version 2.0.45, no targeting rules or percentage options recorded. Versioned bundle.zip and remoteEntry.js and unversioned remoteEntry.js each returned HTTP 403. Workflow execution succeeded; module acquisition did not. No additional attempts to defeat the access restriction.

## Comparison with Barranquilla

The [Barranquilla public extractor](https://github.com/ColombiaTransit/gtfs-barranquilla-urbanas/blob/main/scripts/extract_siu_public_itinerary_stops.py) observes the actual anonymous browser response from siu.ambq.gov.co/api/pis-gateway/graphql/http. It decodes data.ServiceMngCompressedItineraryListing.compressedModsBase64 using Base64 and zlib and exports route, stop name, coordinate and ordered sequence fields. Its documented baseline is 36 itineraries (33 excluding 3 tests), 6873 stop occurrences (6407 excluding tests). The schema decoder is a reusable candidate, not proof of the same backend in Montería. Do not copy Barranquilla organization IDs or guess authenticated operations.

The known [Montería website API](recaudar-api.md) uses REST at data.recaudarsinu.com, not the observed Barranquilla GraphQL path. The earlier confirmed baseline is 18 routes, 36 directions, 639 stop occurrences, 148 distinct API stop IDs, zero usable coordinates, 17 KMZ pairs. The website source review found no mobile backend endpoint. Public /api/info historically returned empty company and navs arrays. GeekCorp's public portfolio (https://geekcorp.co/portfolio/transporte-monteria) confirms its Op-Tra project for Recaudar Sinú and Metrosinú, not the identity of the Barranquilla backend or a public Montería SIU endpoint.

## Remaining blocker and next evidence

The actual Movisinú transport requests remain unavailable without the remote module or ordinary public passenger app network observation. If a normal installed copy loads successfully, inspect its own downloaded module or sanitized read-only public passenger network requests. Do not collect account/card/payment data, credentials, or circumvent access controls. Alternatively request a documented public API or GTFS export and reuse permission from Recaudar Sinú/GeekCorp. No route, stop, frequency or travel-time data was added by this APK investigation; no feed changes.
