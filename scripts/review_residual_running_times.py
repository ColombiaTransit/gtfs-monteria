"""Retain every accepted timing interval and retry only the 44 failures.

A road-projected timing estimate does not change the route geometry.
The <=20m offset exception applies only to original snap/via-only failures,
with independently mapped aligned road evidence and strict routing checks.
"""
import argparse,json,math,os
from collections import Counter
from pathlib import Path
import requests
from shapely.geometry import Point
from shapely.ops import substring
from review_long_segments import ll,xy,line,tangent,route_url,request,build_road_index,road_samples
from review_local_directions import read_checked,ROAD_SHA,BAD
from review_osm_stops import GEOMETRY_SHA
from review_running_times import validate,summarize
from review_residual_cases import sharp_turns

PRIOR_SHA="73d7fe51033a1c1c9c3bafc2a67b4de5eb510074ba6f270f61d4d32594679c5b"
def failure_class(part):
    failures=[set(a.get("failed_checks",[])) for a in part["attempts"] if a.get("failed_checks")]
    if any(f<={"snap","via"} for f in failures):return "offset_only"
    if {"deviation"} in failures:return "deviation_only"
    return "other"

def anchor(g,d,index,max_offset):
    p=g.interpolate(d);v=tangent(g,d)
    if not v:return None
    roads,meta,tree=index;hits=[]
    for i in tree.query(p,predicate="dwithin",distance=max_offset):
        i=int(i);road=roads[i];m=meta[i];at=road.project(p);rv=tangent(road,at)
        if not rv or m["conditional"]:continue
        dot=sum(x*y for x,y in zip(v,rv))
        if abs(dot)<.85 or m["sign"] and m["sign"]*dot<=0:continue
        q=road.interpolate(at)
        hits.append((p.distance(q),i,q,dot))
    if not hits:return None
    hits.sort(key=lambda t:(t[0],t[1]))
    dist,i,q,dot=hits[0]
    # Do not silently select a distinct parallel carriageway when two
    # similarly close candidates disagree on physical position.
    if any(h[0]<=dist+3 and h[2].distance(q)>5 for h in hits[1:]):return None
    return {"point":ll(q),"offset_m":dist,"way":meta[i]["way"],"heading":math.degrees(math.atan2(*v))%360}

def offset_qa(qa,ref,cs,index,anchors):
    g=line(cs);counts=Counter(r["status"] for r in road_samples(g,index,10))
    aligned=(counts["forward"]+counts["two_way_or_unknown"])/max(1,sum(counts.values()))
    accepted=(not set(qa["failed_checks"])-{"snap","via"}
              and max(qa["snap_m"])<=20 and qa["via_max_distance_m"]<=20
              and qa["via_ordered"] and aligned>=.9
              and not any(counts[k] for k in BAD) and not sharp_turns(g)
              and all(a["offset_m"]<=20 for a in anchors))
    return {"accepted":accepted,"aligned_pct":round(100*aligned,2),"road_counts":dict(counts),"sharp_turns":sharp_turns(g),"offset_exception":True}

def retry(session,url,profile,g,a,b,index,kind,depth=0):
    ref=substring(g,a,b);attempts=[]
    # Original shape constraints remain the baseline. First try shorter
    # spacing of via points; then explicitly project all points to roads.
    for spacing,projected in ((80,False),(40,False),(80,True),(40,True)):
        n=max(1,math.ceil((b-a)/spacing));ds=[a+(b-a)*i/n for i in range(n+1)]
        original=[ll(g.interpolate(d)) for d in ds]
        if projected:
            aa=[anchor(g,d,index,20 if kind=="offset_only" else 10) for d in ds]
            if any(x is None for x in aa):continue
            pts=[x["point"] for x in aa];heads=[x["heading"] for x in aa]
        else:
            aa=[];pts=original;vs=[tangent(g,d) for d in ds]
            if any(v is None for v in vs):continue
            heads=[math.degrees(math.atan2(*v))%360 for v in vs]
        for mode,h in (("directed",heads),("plain",None)):
            cs,r=request(session,url,profile,pts,h)
            if r.get("reason") in ("HTTP_401","HTTP_403"):raise RuntimeError("GraphHopper access denied")
            qa=validate(ref,cs,r["seconds"],index,original) if cs else {"accepted":False,**r}
            row={"spacing_m":spacing,"projected":projected,"mode":mode,**qa}
            if cs and not qa["accepted"] and projected and kind=="offset_only" and "failed_checks" in qa:
                # The actual routing must still hit the projected waypoints
                # in order and within 3m, not merely be near the source.
                path=line(cs);p=[Point(xy(x)) for x in pts];chain=[path.project(x) for x in p]
                if max(path.distance(x) for x in p)<=3 and all(y>x for x,y in zip(chain,chain[1:])):
                    row.update(offset_qa(qa,ref,cs,index,aa))
                    row["anchors"]=aa
            attempts.append(row)
            if row["accepted"]:
                return [{"from_m":a,"to_m":b,"accepted":True,"seconds":qa["seconds"],"method":"offset_review" if row.get("offset_exception") else "strict_retry","attempts":attempts}]
    # Splitting changes only the timing query. Keep every interval exactly
    # accounted for; very short segments can magnify intersection errors.
    if depth<2 and b-a>=120:
        m=(a+b)/2
        return retry(session,url,profile,g,a,m,index,kind,depth+1)+retry(session,url,profile,g,m,b,index,kind,depth+1)
    return [{"from_m":a,"to_m":b,"accepted":False,"seconds":None,"attempts":attempts,"method":"unresolved"}]

def review_parts(parts,recover):
    result=[];records=[]
    for old in parts:
        if old["accepted"]:
            result.append(old);continue
        kind=failure_class(old);new=recover(old,kind)
        assert abs(new[0]["from_m"]-old["from_m"])<.001 and abs(new[-1]["to_m"]-old["to_m"])<.001
        assert all(abs(x["to_m"]-y["from_m"])<.001 for x,y in zip(new,new[1:]))
        result.extend(new)
        records.append({"from_m":old["from_m"],"to_m":old["to_m"],"failure_class":kind,"recovered":all(x["accepted"] for x in new),"new_parts":new,"original_attempts":old["attempts"]})
    return result,records

def main():
    p=argparse.ArgumentParser();p.add_argument("--prior",type=Path,required=True);p.add_argument("--geometry",type=Path,required=True);p.add_argument("--roads",type=Path,required=True);a=p.parse_args()
    prior=read_checked(a.prior,PRIOR_SHA);geo=read_checked(a.geometry,GEOMETRY_SHA);raw=read_checked(a.roads,ROAD_SHA)
    assert prior["geometry_sha256"]==GEOMETRY_SHA and prior["road_sha256"]==ROAD_SHA
    index=build_road_index(raw["elements"]);shapes={(f["properties"]["route_id"],f["properties"]["direction"]):line(f["geometry"]["coordinates"]) for f in geo["features"]}
    assert len(shapes)==34
    session=requests.Session();session.headers.update({"Accept":"application/json","User-Agent":"ColombiaTransit Monteria timing residual review"})
    cid=os.getenv("CF_ACCESS_CLIENT_ID");secret=os.getenv("CF_ACCESS_CLIENT_SECRET")
    if cid and secret:session.headers.update({"CF-Access-Client-Id":cid,"CF-Access-Client-Secret":secret})
    url=route_url(os.environ["GRAPHHOPPER_URL"]);profile=os.getenv("GRAPHHOPPER_PROFILE","bus");assert profile==prior["profile"]
    rows=[];cases=[];preserved=0;out=Path("artifacts/residual-running-times");out.mkdir(parents=True,exist_ok=True)
    for row in prior["directions"]:
        rid=row["route_id"];direction=row["direction"];g=shapes[rid,direction]
        preserved+=sum(x["accepted"] for x in row["parts"])
        parts,review=review_parts(row["parts"],lambda p,k:retry(session,url,profile,g,p["from_m"],p["to_m"],index,k))
        for c in review:
            c.update(route_id=rid,direction=direction);cases.append(c)
            print("MONTERIA_TIMING_CASE",json.dumps({k:v for k,v in c.items() if k not in ("new_parts","original_attempts")}),flush=True)
        r={"route_id":rid,"direction":direction,**summarize(g,parts),"parts":parts}
        rows.append(r);print("MONTERIA_RESIDUAL_TIMING",json.dumps({k:v for k,v in r.items() if k!="parts"}),flush=True)
    assert preserved==748 and len(cases)==44
    summary={"directions":len(rows),"complete_directions":sum(r["complete"] for r in rows),"preserved_chunks":preserved,"original_failed_cases":len(cases),"fully_recovered_cases":sum(c["recovered"] for c in cases),"failure_classes":dict(Counter(c["failure_class"] for c in cases)),"remaining_chunks":sum(r["chunks"]-r["accepted_chunks"] for r in rows),"missing_m":round(sum(r["missing_m"] for r in rows),2),"additional_accepted_chunks":sum(r["accepted_chunks"] for r in rows)-preserved,"offset_review_chunks":sum(p.get("method")=="offset_review" for r in rows for p in r["parts"])}
    (out/"report.json").write_text(json.dumps({"geometry_sha256":GEOMETRY_SHA,"road_sha256":ROAD_SHA,"prior_sha256":PRIOR_SHA,"profile":profile,"summary":summary,"directions":rows,"cases":cases,"note":"Modeled running times, not observed schedules. Geometry unchanged. Unresolved intervals have no assigned duration."},indent=2))
    print("MONTERIA_RESIDUAL_TIMING_SUMMARY",json.dumps(summary),flush=True)
if __name__=="__main__":main()
