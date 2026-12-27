# GTFS Montería

GTFS feed for the Movisinú buses of Montería, Córdoba, Colombia: 14 lines with a real timetable.

**Download:** https://github.com/ColombiaTransit/gtfs-monteria/releases/latest/download/gtfs-monteria.zip

This feed is unofficial. Trips, times, stops and lines come from the [feed of the operator](https://gtfs.op-tra.com/gtfs/latest.json), Recaudar Sinú. ColombiaTransit adds readable stop names and continues the calendar after the operator's end date. The [release notes](https://github.com/ColombiaTransit/gtfs-monteria/releases/latest) list all changes and assumptions.

## Building and releasing

```sh
pip install 'holidays>=0.60,<1'
python scripts/build_gtfs.py
python -m unittest discover -s tests
```

The first script downloads the source, checks its checksums and writes `build/gtfs-monteria.zip`. Use `--source` to build from a zip instead, and `--start` for another first day.

| File | Contents |
|---|---|
| `data/stop_names.csv` | Public name per stop, with the code of the operator |
| `data/lines.csv` | Public name per line, and the lines of the source that belong to it |

*Release GTFS* looks every day for a new version of the source. It publishes when there is one, when the data or scripts change on `main`, and otherwise every 28 days to extend the calendar. The download address stays the same.

A release fails on purpose when the operator changes its day types, or when more than 10% of the stops have no name yet. New stops get the name of the operator, or *Parada* with their code. New lines keep the name of the operator until they are added to `data/lines.csv`.

## How the stop names were made

Most names are the street of the line with the nearest crossing in OpenStreetMap. Outside the grid, the name is the street or sector with the nearest neighbourhood. A landmark within 75 metres is in brackets. Terminals and other stops that the operator names itself were written out by hand.

On 22 December 2026 the lines followed the one-way streets in OpenStreetMap over 341 km and ran against them over 0.2 km.

## Reuse

The operator publishes its feed without a licence. The maintainer of ColombiaTransit approved publishing this version on 13 December 2026; see the [note on reuse](research/source-reuse-status.md).

## Research

- [Operators](research/operator-research.md), [rules and permits](research/regulatory-research.md) and [sources](research/sources.csv)
- [API of Recaudar Sinú](research/recaudar-api.md) and [the Movisinú app](research/movisinu-android.md)
- [December 27 GTFS Realtime investigation](research/optra-realtime-2026-12-27.md): confirmed authenticated MQTT interface in the supplied app bundle and full static trip-ID linkage; no live feed yet.

These notes date from before the feed of the operator was found. They mention scripts and data that are only in the history, up to commit `5e5e6ce`.

## Next steps

- Ask Recaudar Sinú for permission in writing, and for official stop names.
- Add the fare.
- Look for bus lines outside Movisinú.
