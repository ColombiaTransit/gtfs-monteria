"""Try a wider GraphHopper window around each remaining rejected interval.
Context QA is separate evidence; no replacement of accepted interval times.
"""
import argparse,json,math,os
from pathlib import Path
import requests
from shapely.ops import substring
from review_long_segments import ll, line, tangent, route_url, request, build_road_index, compare
from review_local_directions import read_checked,ROAD_SHA
from review_osm_stops import GEOMETRY_SHA
from review_running_times import validate
from complete_modeled_times import PRIOR_SHA

def context_review(session,url,profile,g,p,index):
    a,b=p["from_m"],p["to_m"];attempts=[]
    for margin in (150,300,500):
        lo=max(0,a-margin);hi=min(g.length,b+margin)
        ref=substring(g,lo,hi)
        n=max(1,math.ceil((hi-lo)/100))
        ds=[lo+(hi-lo)*i/n for i in range(n+1)]
        pts=[ll(g.interpolate(d)) for d in ds]
        vs=[tangent(g,d) for d in ds]
        heads=[math.degrees(math.atan2(*v))%360 for v in vs] if all(v is not None for v in vs) else None
        for mode,h in (("directed",heads),("plain",None)):
            if mode=="directed" and h is None:continue
            cs,r=request(session,url,profile,pts,h)
            if r.get("reason") in ("HTTP_401","HTTP_403"):raise RuntimeError("GraphHopper access denied")
            qa=validate(ref,cs,r["seconds"],index,pts) if cs else {"accepted":False,**r}
            row={"margin_m":margin,"mode":mode,"window":[lo,hi],**qa}
            if qa["accepted"]:
                actual=line(cs)
                pa=actual.project(g.interpolate(a));pb=actual.project(g.interpolate(b))
                if pb>pa:
                    local=substring(actual,pa,pb)
                    dev=compare(substring(g,a,b),local);ratio=local.length/(b-a)
                    row["local_deviation_m"]=round(dev,2);row["local_length_ratio"]=round(ratio,4)
                    # A passing context is independent corridor evidence,
                    # not a measured travel time on the original interval.
                    row["local_corridor_supported"]=dev<=25 and .8<=ratio<=1.2
                else:row["local_corridor_supported"]=False
            attempts.append(row)
            if row.get("local_corridor_supported"):
                return {"context_supported":True,"attempts":attempts}
    return {"context_supported":False,"attempts":attempts}
def main():
    p=argparse.ArgumentParser()
    for arg in ("prior","geometry","roads","out"):p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    prior=read_checked(a.prior,PRIOR_SHA);geo=read_checked(a.geometry,GEOMETRY_SHA);roads=read_checked(a.roads,ROAD_SHA)
    index=build_road_index(roads["elements"]);shapes={(f["properties"]["route_id"],f["properties"]["direction"]):line(f["geometry"]["coordinates"]) for f in geo["features"]}
    session=requests.Session();session.headers.update({"Accept":"application/json","User-Agent":"ColombiaTransit Monteria timing context"})
    cid=os.getenv("CF_ACCESS_CLIENT_ID");secret=os.getenv("CF_ACCESS_CLIENT_SECRET")
    if cid and secret:session.headers.update({"CF-Access-Client-Id":cid,"CF-Access-Client-Secret":secret})
    url=route_url(os.environ["GRAPHHOPPER_URL"]);profile=os.getenv("GRAPHHOPPER_PROFILE","bus");assert profile==prior["profile"]
    cases=[]
    for row in prior["directions"]:
        for part in row["parts"]:
            if part["accepted"]:continue
            rid=row["route_id"];direction=row["direction"]
            result={"route_id":rid,"direction":direction,"from_m":part["from_m"],"to_m":part["to_m"],**context_review(session,url,profile,shapes[rid,direction],part,index)}
            cases.append(result);print("MONTERIA_TIMING_CONTEXT",json.dumps({k:v for k,v in result.items() if k!="attempts"}),flush=True)
    assert len(cases)==12
    summary={"cases":len(cases),"context_supported":sum(c["context_supported"] for c in cases),"geometry_unchanged":True,"timing_estimates_unchanged":True}
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/"context-review.json").write_text(json.dumps({"summary":summary,"cases":cases},indent=2))
    print("MONTERIA_TIMING_CONTEXT_SUMMARY",json.dumps(summary),flush=True)
if __name__=="__main__":main()
