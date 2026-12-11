#!/usr/bin/env python3
"""Review route pairs before GTFS generation; do not infer boarding locations."""
import csv, json, math, hashlib
from pathlib import Path
from collections import Counter
from shapely.geometry import LineString, Point, mapping
from shapely.ops import transform
from pyproj import Transformer
from compare_spatial import shapes, normalize

BACK = Transformer.from_crs(32618,4326,always_xy=True)

def read_rows(path):
    with open(path,encoding="utf-8") as f:
        return list(csv.DictReader(f))

def marker(name, points):
    matches=[p for n,p in points if normalize(n)==normalize(name)]
    if len(matches)!=1:
        raise ValueError(f"Expected one marker for {name}, got {len(matches)}")
    return matches[0]

def assess_line(geom,a,b):
    start,end=Point(geom.coords[0]),Point(geom.coords[-1])
    direct=[start.distance(a),end.distance(b)]
    reverse=[start.distance(b),end.distance(a)]
    # Thresholds are triage gates, not evidence of actual route operation.
    if max(direct)<=100 and sum(reverse)-sum(direct)>=25:
        direction="A_to_B"
        offsets=direct
    elif max(reverse)<=100 and sum(direct)-sum(reverse)>=25:
        direction="B_to_A"
        offsets=reverse
    else:
        direction="unresolved"
        offsets=direct if sum(direct)<sum(reverse) else reverse
    lengths=[math.dist(x,y) for x,y in zip(geom.coords,list(geom.coords)[1:])]
    return {"direction":direction,"length_km":round(geom.length/1000,3),
            "endpoint_offsets_m":[round(x,2) for x in offsets],
            "A_to_B_offsets_m":[round(x,2) for x in direct],
            "B_to_A_offsets_m":[round(x,2) for x in reverse],
            "vertices":len(geom.coords),"max_segment_m":round(max(lengths),2),
            "segments_over_100m":sum(x>100 for x in lengths),
            "segments_over_500m":sum(x>500 for x in lengths),
            "duplicate_segments":sum(x<.001 for x in lengths)}

def audit_pair(row,lines,points):
    rid=int(row["api_route_id"])
    if len(lines)!=2:raise ValueError(f"Expected two lines, got {len(lines)}")
    a,b=marker(row["endpoint_a"],points),marker(row["endpoint_b"],points)
    reports=[]
    for i,(name,g) in enumerate(lines,1):
        m=assess_line(g,a,b)
        m.update(line_index=i,name=name,reversed=False)
        reports.append(m)
    geoms=[g for _,g in lines]
    # Previously reviewed Tambo exception: both source lines A->B.
    # Reverse only the documented second line; require source marker
    # agreement and agreement with the historical recorded line lengths.
    if rid==14 and all(r["direction"]=="A_to_B" for r in reports):
        if abs(reports[0]["length_km"]-15.221)<=.15 and abs(reports[1]["length_km"]-14.193)<=.15:
            geoms[1]=LineString(list(geoms[1].coords)[::-1])
            reports[1].update(assess_line(geoms[1],a,b),reversed=True)
    by_direction={r["direction"]:i for i,r in enumerate(reports)}
    paired=set(by_direction)=={"A_to_B","B_to_A"}
    result={"route_id":rid,"route_name":row["route_name"],"endpoints":[row["endpoint_a"],row["endpoint_b"]],
            "marker_separation_m":round(a.distance(b),2),"lines":reports,
            "paired_orientation":paired,"api_direction_assignment_verified":False,
            "road_alignment_verified":False,"eligible_for_gtfs":False}
    if paired:
        u,v=(geoms[by_direction[k]] for k in ("A_to_B","B_to_A"))
        result["pair_terminal_gaps_m"]=[round(Point(u.coords[0]).distance(Point(v.coords[-1])),2),round(Point(u.coords[-1]).distance(Point(v.coords[0])),2)]
        result["length_ratio"]=round(max(u.length,v.length)/min(u.length,v.length),4)
        result["historical_length_delta_m"]={}
        for k,col in (("A_to_B","a_to_b_km"),("B_to_A","b_to_a_km")):
            old=row.get(col)
            if old:
                result["historical_length_delta_m"][k]=round((reports[by_direction[k]]["length_km"]-float(old))*1000,1)
    return result,geoms

def main():
    inv={r["api_route_id"]:r for r in read_rows("research/api-route-inventory.csv")}
    refs=read_rows("research/kmz-endpoints.csv")
    results=[];features=[]
    for row in refs:
        rid=int(row["api_route_id"]);url=inv[str(rid)]["kmz_url"]
        if not url:
            results.append({"route_id":rid,"route_name":row["route_name"],"status":"missing_source_geometry","eligible_for_gtfs":False})
            continue
        try:
            lines,points=shapes(url)
            result,geoms=audit_pair(row,lines,points)
            result["status"]="reference_pair_oriented" if result["paired_orientation"] else "orientation_review"
            result["source_url"]=url
            for r,g in zip(result["lines"],geoms):
                features.append({"type":"Feature","properties":{"route_id":rid,"source_url":url,**r},"geometry":mapping(transform(BACK.transform,g))})
        except Exception as exc:
            result={"route_id":rid,"route_name":row["route_name"],"status":"source_or_marker_review","error":str(exc)[:240],"eligible_for_gtfs":False}
        results.append(result)
        print("MONTERIA_PAIR",json.dumps(result,ensure_ascii=False),flush=True)
    out=Path("artifacts/geometry-audit");out.mkdir(parents=True,exist_ok=True)
    path=out/"reference-directions.geojson"
    path.write_text(json.dumps({"type":"FeatureCollection","features":features},ensure_ascii=False))
    report={"scope":"research only; no boarding coordinates, service or reuse clearance established",
            "source_routes":len(refs),"reference_lines":len(features),
            "status_counts":dict(Counter(r["status"] for r in results)),
            "reference_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"routes":results}
    (out/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False))
    print("MONTERIA_GEOMETRY_SUMMARY",json.dumps({k:v for k,v in report.items() if k!="routes"}))
    if len(features)!=34 or any(r["status"]=="source_or_marker_review" for r in results):
        raise SystemExit("Source/marker inventory changed or unavailable; inspect report before building.")

if __name__=="__main__":main()
