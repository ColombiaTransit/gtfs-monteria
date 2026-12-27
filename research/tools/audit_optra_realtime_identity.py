"""Offline-only source versus published GTFS identity audit."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile


def table(b):
    return list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"))))


def index(rows, field):
    result = {r[field]: r for r in rows}
    if len(result) != len(rows):
        raise ValueError(f"Duplicate {field}")
    return result


def audit(source_dir, zip_path):
    manifest = json.loads((source_dir / "latest.json").read_bytes())
    files = ("routes.txt", "trips.txt", "stops.txt", "stop_times.txt", "gtfsData.json")
    raw = {f: (source_dir / f).read_bytes() for f in files}
    for f, b in raw.items():
        if "sha256:" + hashlib.sha256(b).hexdigest() != manifest["checksums"][f]:
            raise ValueError(f"Checksum mismatch: {f}")
    source = {f[:-4]: table(raw[f]) for f in files if f.endswith(".txt")}
    d = json.loads(raw["gtfsData.json"])
    with ZipFile(zip_path) as z:
        release = {k: table(z.read(k + ".txt")) for k in source}
        version = table(z.read("feed_info.txt"))[0]["feed_version"]
        has_frequencies = "frequencies.txt" in z.namelist()
    if not version.startswith(manifest["version"] + "-"):
        raise ValueError("Different source release versions")
    st = index(source["trips"], "trip_id")
    rt = index(release["trips"], "trip_id")
    src_routes = index(source["routes"], "route_id")
    ss = index(source["stops"], "stop_id")
    rs = index(release["stops"], "stop_id")
    group = defaultdict(set)
    for tid, s in st.items():
        if tid in rt:
            group[s["route_id"]].add(rt[tid]["route_id"])
    src_seq, rel_seq = defaultdict(list), defaultdict(list)
    for r in source["stop_times"]:
        src_seq[r["trip_id"]].append(r)
    for r in release["stop_times"]:
        rel_seq[r["trip_id"]].append(r)
    aliases = {}
    coords = {}
    for sid, row in sorted(ss.items()):
        pos = (round(float(row["stop_lat"]), 5), round(float(row["stop_lon"]), 5))
        aliases[sid] = coords.setdefault(pos, sid)
    exact_sequences = canonical_sequences = subsequences = 0
    for tid in set(st) & set(rt):
        old = [r["stop_id"] for r in sorted(src_seq[tid], key=lambda r: int(r["stop_sequence"]))]
        new = [r["stop_id"] for r in sorted(rel_seq[tid], key=lambda r: int(r["stop_sequence"]))]
        exact_sequences += old == new
        canon = [aliases[x] for x in old]
        canon = [x for i, x in enumerate(canon) if not i or x != canon[i - 1]]
        canonical_sequences += canon == new
        it = iter(canon)
        subsequences += all(any(x == y for x in it) for y in new)
    return {
        "source_version": manifest["version"], "release_feed_version": version,
        "release_sha256": hashlib.sha256(zip_path.read_bytes()).hexdigest(),
        "verified_source_checksums": {k: manifest["checksums"][k] for k in files},
        "source_counts": {k: len(v) for k,v in source.items()},
        "release_counts": {k: len(v) for k,v in release.items()},
        "release_has_frequencies": has_frequencies,
        "same_trip_ids": len(set(st) & set(rt)),
        "same_service_direction_block_shape": sum(all(s[k] == rt[t][k] for k in ("service_id","direction_id","block_id","shape_id")) for t,s in st.items() if t in rt),
        "trip_to_route_mapping_matches_source": sum(d["tripToRouteMapping"].get(t) == s["route_id"] for t,s in st.items()),
        "same_stop_ids": len(set(ss) & set(rs)),
        "same_stop_ids_and_coordinates": sum(all(float(ss[s][k]) == float(rs[s][k]) for k in ("stop_lat","stop_lon")) for s in set(ss) & set(rs)),
        "source_stops_not_in_release": sorted(set(ss)-set(rs)),
        "source_stop_aliases_in_release": {s: a for s,a in aliases.items() if s != a and a in rs},
        "exact_trip_stop_sequences": exact_sequences,
        "canonical_trip_stop_sequences": canonical_sequences,
        "canonical_source_contains_release_stop_sequence": subsequences,
        "route_crosswalk": [{"source_route_id": rid, "source_short_name": r["route_short_name"],
                             "published_route_ids": sorted(group[rid]),
                             "source_trips": sum(t["route_id"] == rid for t in st.values())}
                            for rid,r in sorted(src_routes.items())],
        "operator_json": {k: len(v) for k,v in d.items()},
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir", type=Path, required=True)
    p.add_argument("--release", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    a.output.write_text(json.dumps(audit(a.source_dir, a.release), indent=2) + "\n")
