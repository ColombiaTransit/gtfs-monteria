"""Targeted landmark footprints and route inventory mismatch review.

Use verified object identities to inspect whole sites rather than building
centers. Nearby site boundary is NOT evidence of a boarding point.
For known far-away sites, retain the discrepancy instead of snapping.
"""
import argparse,csv,json,math
from collections import Counter,defaultdict
from pathlib import Path
from shapely.geometry import Point,LineString,Polygon
from shapely.ops import nearest_points
from review_long_segments import xy,ll,line
from review_osm_stops import GEOMETRY_SHA
from review_local_directions import read_checked
from review_stop_evidence import DIRECTIONS
from private_overpass import query_overpass

def geometry(e):
    if e["type"]=="node":
        return Point(xy([e["lon"],e["lat"]]))
    cs=[xy([p["lon"],p["lat"]]) for p in e.get("geometry",[]) if p and "lon" in p]
    if len(cs)<2:return None
    if len(cs)>=4 and cs[0]==cs[-1]:
        g=Polygon(cs)
        if g.is_valid and g.area>0:return g
    return LineString(cs)

def measure(g,site,role):
    # For a large site, measure distance to boundary and give a geographic
    # chainage interval, never a point claimed to be a passenger stop.
    edge=site.boundary if site.geom_type=="Polygon" else site
    distance=g.distance(edge)
    center=site.centroid
    lo,hi=None,None
    for d in range(0,int(g.length)+1,10):
        if g.interpolate(d).distance(edge)<=120:
            lo=d if lo is None else lo
            hi=d
    p,q=nearest_points(g,edge)
    status="near_site" if distance<=120 else "nearby_landmark_only" if distance<=300 else "outside_shape_corridor" if distance>500 else "uncertain_distance"
    if role=="adjacent_parking" and status=="near_site":status="near_adjacent_parking_only"
    return {"site_distance_m":round(distance,2),"centroid_distance_m":round(g.distance(center),2),"nearest_chainage_m":round(g.project(p),2),"nearby_chainage_range_m":[lo,hi] if lo is not None else [],"site_point":ll(q),"shape_point":ll(p),"status":status,"boarding_verified":False}

def direction_score(rows,d):
    # At most one observation per API occurrence. Preserve ambiguous
    # representations of a place; use only tightly grouped chainages.
    anchors=[]
    for r in rows:
        values=[]
        for c in r.get("candidates",[])+r.get("alias_leads",[]):
            values += [q["chainage_m"] for q in c.get("passages",{}).get(d,[]) if q["distance_m"]<=120]
        values += [q["chainage_m"] for q in r.get("endpoint_leads",[]) if q["direction"]==d]
        values += [q["nearest_chainage_m"] for q in r.get("footprint_leads",[]) if q["direction"]==d and q["status"]=="near_site" and q["role"]!="adjacent_parking" and q["nearby_chainage_range_m"] and q["nearby_chainage_range_m"][1]-q["nearby_chainage_range_m"][0]<=300]
        if values and max(values)-min(values)<=35:anchors.append((r["sequence"],min(values),max(values)))
    conflicts=sum(a[1]>b[2]+35 for a,b in zip(anchors,anchors[1:]))
    progress=sum(b[1]>a[2]+35 for a,b in zip(anchors,anchors[1:]))
    return {"anchors":len(anchors),"inversions":conflicts,"ordered_steps":progress}

def main():
    p=argparse.ArgumentParser();p.add_argument("--prior",type=Path,required=True);p.add_argument("--geometry",type=Path,required=True);a=p.parse_args()
    geo=read_checked(a.geometry,GEOMETRY_SHA);rows=json.loads((a.prior/"occurrences.json").read_text())
    assert len(rows)==591 and len({r["api_stop_id"] for r in rows})==146
    shapes=defaultdict(dict)
    for f in geo["features"]:
        pr=f["properties"];shapes[pr["route_id"]][pr["direction"]]=line(f["geometry"]["coordinates"])
    refs=list(csv.DictReader(open("research/landmark-object-review.csv",encoding="utf-8")))
    query="[out:json][timeout:180];("+ "".join(r["osm_type"]+"("+r["osm_id"]+");" for r in refs)+");out geom;"
    raw=query_overpass(query);objs={(e["type"],str(e["id"])):e for e in raw["elements"]}
    sites=defaultdict(list);missing=[]
    for r in refs:
        e=objs.get((r["osm_type"],r["osm_id"]))
        g=geometry(e) if e else None
        if g is None:missing.append(r["osm_type"]+"/"+r["osm_id"]);continue
        # Reject moved/reused IDs when the separately checked reference is
        # far from the returned geometry.
        if r["reference_lon"] and g.distance(Point(xy([float(r["reference_lon"]),float(r["reference_lat"])])))>150:
            missing.append(r["osm_type"]+"/"+r["osm_id"]+":reference_mismatch");continue
        sites[int(r["api_stop_id"])].append((r,g))
    dirs=defaultdict(list);counts=Counter();new_ids=set();new_visits=0;discrepancies=[]
    for r in rows:
        r["footprint_leads"]=[];sid=r["api_stop_id"];rid=r["route_id"]
        for ref,site in sites[sid]:
            for d,g in shapes[rid].items():
                result=measure(g,site,ref["role"])
                r["footprint_leads"].append({"direction":d,"osm_id":ref["osm_type"]+"/"+ref["osm_id"],"role":ref["role"],**result})
        if r["footprint_leads"]:
            primary=[x for x in r["footprint_leads"] if x["role"]!="adjacent_parking"]
            if primary:
                best=min(primary,key=lambda x:x["site_distance_m"])
                counts[best["status"]]+=1
                if best["status"]=="near_site" and not (r["candidates"] or r["alias_leads"] or r["endpoint_leads"]):
                    new_ids.add(sid);new_visits+=1
                if all(x["site_distance_m"]>500 for x in primary):
                    discrepancies.append({"route_id":rid,"direction_id":r["direction_id"],"api_stop_id":sid,"minimum_distance_m":best["site_distance_m"]})
        dirs[r["direction_id"]].append(r)
    audits=[]
    for did,rs in sorted(dirs.items()):
        rs.sort(key=lambda r:r["sequence"])
        scores={d:direction_score(rs,d) for d in ("A_to_B","B_to_A")}
        strong=[d for d,s in scores.items() if s["anchors"]>=3 and s["inversions"]==0 and s["ordered_steps"]>=2]
        # Never change shape direction based solely on a weak score.
        proposed=None
        if len(strong)==1:
            d=strong[0];other=scores["B_to_A" if d=="A_to_B" else "A_to_B"]
            if other["inversions"]>0 or scores[d]["anchors"]>=other["anchors"]+2:proposed=d
        old=DIRECTIONS.get(did)
        status="sequence_supports_prior" if proposed and proposed==old else "sequence_conflicts_with_prior" if proposed and old else "new_direction_hypothesis" if proposed else "insufficient_direction_evidence"
        audits.append({"direction_id":did,"route_id":rs[0]["route_id"],"prior_hypothesis":old,"sequence_candidate":proposed,"status":status,"scores":scores})
    summary={"occurrences":len(rows),"objects_resolved":sum(len(x) for x in sites.values()),"missing_objects":missing,"targeted_occurrence_status":dict(counts),"new_near_site_occurrences":new_visits,"new_ids_with_near_site":len(new_ids),"outside_shape_occurrences":len(discrepancies),"affected_routes":sorted({r["route_id"] for r in discrepancies}),"direction_audit":dict(Counter(r["status"] for r in audits)),"verified_boarding_locations":0}
    out=Path("artifacts/landmark-footprints");out.mkdir(parents=True,exist_ok=True)
    (out/"report.json").write_text(json.dumps({"summary":summary,"directions":audits,"shape_discrepancies":discrepancies},indent=2))
    (out/"occurrences.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    (out/"osm-objects.json").write_text(json.dumps(raw))
    print("MONTERIA_FOOTPRINT_SUMMARY",json.dumps(summary),flush=True)
    for r in discrepancies:print("MONTERIA_SHAPE_MISMATCH",json.dumps(r),flush=True)
if __name__=="__main__":main()
