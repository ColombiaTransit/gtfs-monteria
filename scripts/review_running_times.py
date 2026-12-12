"""Calculate geometry-constrained GraphHopper running-time estimates.
Not a timetable, no dwell time or dispatch assumptions. Rejected sections
remain unknown. Never change reviewed shapes to match the routing engine.
"""
import argparse,json,math,os
from pathlib import Path
from collections import Counter
import requests
from shapely.geometry import Point
from shapely.ops import substring
from review_long_segments import ll,xy,line,samples,tangent,compare,route_url,request,build_road_index,road_samples
from review_local_directions import read_checked,ROAD_SHA,BAD
from review_osm_stops import GEOMETRY_SHA

def partition(length,max_m=1000):
    n=max(1,math.ceil(length/max_m))
    return [(length*i/n,length*(i+1)/n) for i in range(n)]

def validate(ref,cs,seconds,index,vias):
    if not math.isfinite(seconds) or seconds<=0:return {"accepted":False,"reason":"invalid_seconds"}
    g=line(cs)
    snap=[ref.interpolate(0).distance(g.interpolate(0)),ref.interpolate(ref.length).distance(g.interpolate(g.length))]
    dev=compare(ref,g)
    ratio=g.length/ref.length
    speed=g.length/seconds*3.6
    progress=[ref.project(p) for p in samples(g,10)]
    backward=sum(max(0,a-b) for a,b in zip(progress,progress[1:]))
    via_pts=[Point(xy(p)) for p in vias]
    via_dist=max(g.distance(p) for p in via_pts)
    via_chain=[g.project(p) for p in via_pts]
    ordered=all(b>a for a,b in zip(via_chain,via_chain[1:]))
    counts=Counter(r["status"] for r in road_samples(g,index,20))
    checks={"snap":max(snap)<=10,"deviation":dev<=25,"length":.9<=ratio<=1.1,"speed":3<=speed<=80,"backward":backward<=20,"via":via_dist<=10 and ordered,"road_direction":not any(counts[k] for k in BAD)}
    return {"accepted":all(checks.values()),"failed_checks":[k for k,v in checks.items() if not v],"seconds":round(seconds,3),"snap_m":[round(x,2) for x in snap],"deviation_m":round(dev,2),"length_ratio":round(ratio,4),"speed_kmh":round(speed,2),"backward_m":round(backward,2),"via_max_distance_m":round(via_dist,2),"via_ordered":ordered,"road_counts":dict(counts)}

def probe(session,url,profile,g,a,b,index,depth=0):
    ref=substring(g,a,b);n=max(1,math.ceil(ref.length/200))
    ds=[a+(b-a)*i/n for i in range(n+1)]
    points=[ll(g.interpolate(d)) for d in ds]
    vs=[tangent(g,d) for d in ds]
    heads=[math.degrees(math.atan2(*v))%360 for v in vs] if all(v is not None for v in vs) else None
    attempts=[]
    for mode,h in (("directed",heads),("plain",None)):
        if mode=="directed" and heads is None:continue
        cs,r=request(session,url,profile,points,h)
        qa=validate(ref,cs,r["seconds"],index,points) if cs else {"accepted":False,**r}
        attempts.append({"mode":mode,**qa})
        if qa["accepted"]:
            return [{"from_m":a,"to_m":b,"accepted":True,"seconds":qa["seconds"],"attempts":attempts}]
        # Do not retry an authentication or access failure for hundreds of chunks.
        if r.get("reason") in ("HTTP_401","HTTP_403"):
            raise RuntimeError("GraphHopper access denied")
    if depth<2 and b-a>=400:
        mid=(a+b)/2
        return probe(session,url,profile,g,a,mid,index,depth+1)+probe(session,url,profile,g,mid,b,index,depth+1)
    return [{"from_m":a,"to_m":b,"accepted":False,"seconds":None,"attempts":attempts}]

def summarize(g,parts):
    assert parts and abs(parts[0]["from_m"])<.001 and abs(parts[-1]["to_m"]-g.length)<.001
    assert all(abs(a["to_m"]-b["from_m"])<.001 for a,b in zip(parts,parts[1:]))
    accepted=[p for p in parts if p["accepted"]]
    length=sum(p["to_m"]-p["from_m"] for p in accepted)
    seconds=sum(p["seconds"] for p in accepted)
    complete=len(accepted)==len(parts)
    return {"length_km":round(g.length/1000,3),"chunks":len(parts),"accepted_chunks":len(accepted),"coverage_pct":round(100*length/g.length,2),"accepted_seconds":round(seconds,2),"running_seconds":round(seconds,2) if complete else None,"running_minutes":round(seconds/60,2) if complete else None,"missing_m":round(g.length-length,2),"complete":complete}

def main():
    p=argparse.ArgumentParser();p.add_argument("--geometry",type=Path,required=True);p.add_argument("--roads",type=Path,required=True);a=p.parse_args()
    geo=read_checked(a.geometry,GEOMETRY_SHA);raw=read_checked(a.roads,ROAD_SHA);index=build_road_index(raw["elements"])
    fs=geo["features"];assert len(fs)==34 and all(f["properties"]["geometry_candidate"] for f in fs)
    session=requests.Session();session.headers.update({"Accept":"application/json","User-Agent":"ColombiaTransit Monteria timing review"})
    cid=os.getenv("CF_ACCESS_CLIENT_ID");secret=os.getenv("CF_ACCESS_CLIENT_SECRET")
    if cid and secret:session.headers.update({"CF-Access-Client-Id":cid,"CF-Access-Client-Secret":secret})
    url=route_url(os.environ["GRAPHHOPPER_URL"]);profile=os.getenv("GRAPHHOPPER_PROFILE","bus")
    out=Path("artifacts/running-times");out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for f in sorted(fs,key=lambda f:(f["properties"]["route_id"],f["properties"]["direction"])):
        pr=f["properties"];g=line(f["geometry"]["coordinates"]);parts=[]
        for a,b in partition(g.length):parts.extend(probe(session,url,profile,g,a,b,index))
        row={"route_id":pr["route_id"],"direction":pr["direction"],**summarize(g,parts),"parts":parts}
        rows.append(row)
        print("MONTERIA_RUNNING_TIME",json.dumps({k:v for k,v in row.items() if k!="parts"}),flush=True)
        (out/"report.json").write_text(json.dumps({"geometry_sha256":GEOMETRY_SHA,"road_sha256":ROAD_SHA,"profile":profile,"directions":rows,"note":"Bus-profile modeled running times only, no stop dwell or actual dispatch data."},indent=2))
    summary={"directions":len(rows),"complete_directions":sum(r["complete"] for r in rows),"chunks":sum(r["chunks"] for r in rows),"accepted_chunks":sum(r["accepted_chunks"] for r in rows),"missing_m":round(sum(r["missing_m"] for r in rows),2)}
    report=json.loads((out/"report.json").read_text());report["summary"]=summary;(out/"report.json").write_text(json.dumps(report,indent=2))
    print("MONTERIA_RUNNING_SUMMARY",json.dumps(summary),flush=True)
if __name__=="__main__":main()
