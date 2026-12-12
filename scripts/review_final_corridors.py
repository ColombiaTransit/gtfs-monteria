"""Case-specific repair of the remaining 11 conflict groups.

Keep validated neighboring geometry. Group nearby conflicts only where
they share a corridor. No change to global geometry thresholds.
"""
import argparse,json,math,os
from collections import Counter
from pathlib import Path
import requests
from shapely.geometry import Point
from shapely.ops import substring
from review_long_segments import ll,xy,line,tangent,road_samples,route_url,request,build_road_index,feature
from review_local_directions import read_checked,ROAD_SHA,BAD,assemble,grouped_conflicts
from review_residual_cases import legal_anchor,assess,sharp_turns

PRIOR_SHA="16c2aa1f4631430f5f56fcd487918597200ca0a845656c098ba04a013e253f57"
# Explicit source chainage groups from run 48881536764. Four airport
# return groups and two Panzenú groups share the same wrong carriageway.
CASES={
    (2,"A_to_B"):[(10862,10862,"UPB service road")],
    (3,"A_to_B"):[(12062,12912,"Avenida Circunvalar")],
    (3,"B_to_A"):[(14012,15187,"Alternas a la Transversal del Caribe")],
    (4,"B_to_A"):[(25687,25687,"Calle 41 terminal approach")],
    (5,"B_to_A"):[(7887,8137,"Avenida Carrera 4")],
    (6,"A_to_B"):[(2812,2812,"Avenida Circunvalar")],
    (10,"B_to_A"):[(15062,15087,"Calle 29")]
}
def anchors(g,edge,side,index,extent=1500):
    # Larger window is allowed, but joins remain <=3m from the existing line.
    ds=[max(0,min(g.length,edge+side*d)) for d in range(25,extent+1,25)]
    if side<0 and edge<=extent:ds.append(0)
    if side>0 and g.length-edge<=extent:ds.append(g.length)
    result=[]
    for d in sorted(set(ds)):
        x=legal_anchor(g,d,index)
        if x and x["offset"]<=3:result.append(x)
    return sorted(result,key=lambda x:(x["offset"]+.004*abs(x["d"]-edge),abs(x["d"]-edge)))[:8]

def projected_via(g,d,index):
    # A via is not a seam: may select nearby parallel legal carriageway
    # within 35m; entire routed result must still meet 50m deviation.
    p=g.interpolate(d);v=tangent(g,d)
    if not v:return None
    roads,meta,tree=index;hits=[]
    for i in tree.query(p,predicate="dwithin",distance=35):
        i=int(i);m=meta[i];r=roads[i]
        if m["conditional"]:continue
        pos=r.project(p);rv=tangent(r,pos)
        if not rv:continue
        dot=sum(a*b for a,b in zip(v,rv))
        if abs(dot)<.85 or m["sign"] and m["sign"]*dot<=0:continue
        q=r.interpolate(pos)
        hits.append((p.distance(q),m["way"],q))
    if not hits:return None
    dist,way,q=min(hits,key=lambda x:(x[0],x[1]))
    return {"d":d,"point":ll(q),"way":way,"offset":dist}

def try_case(session,url,profile,g,lo,hi,index):
    left=anchors(g,lo,-1,index);right=anchors(g,hi,1,index)
    pairs=sorted([(l,r) for l in left for r in right if r["d"]-l["d"]>=20],
      key=lambda lr:lr[0]["offset"]+lr[1]["offset"]+.004*(lr[1]["d"]-lr[0]["d"]))[:16]
    attempts=[]
    for l,r in pairs:
        a,b=l["d"],r["d"];ref=substring(g,a,b)
        modes=[("directed",[l,r],True),("plain",[l,r],False)]
        for step in (150,300):
            vias=[projected_via(g,d,index) for d in range(math.ceil((a+35)/step)*step,int(b-35),step)]
            if vias and all(x is not None for x in vias):
                modes.append(("corridor_"+str(step),[l]+vias+[r],True))
        for mode,vs,directed in modes:
            points=[x["point"] for x in vs]
            vv=[tangent(g,x["d"]) for x in vs]
            if directed and any(v is None for v in vv):continue
            heads=[math.degrees(math.atan2(*v))%360 for v in vv] if directed else None
            cs,resp=request(session,url,profile,points,heads)
            qa={"accepted":False,**resp}
            if cs:
                qa=assess(ref,cs,resp["seconds"],index)
                routed=line(cs)
                via_pos=[routed.project(Point(xy(v["point"]))) for v in vs]
                via_dist=[routed.distance(Point(xy(v["point"]))) for v in vs]
                qa["via_order_ok"]=all(x<y for x,y in zip(via_pos,via_pos[1:]))
                qa["via_max_offset_m"]=round(max(via_dist),2)
                qa["accepted"]=qa["accepted"] and qa["via_order_ok"] and max(via_dist)<=5
                if qa["accepted"]:
                    out=[ll(g.interpolate(a))]
                    for c in cs+[ll(g.interpolate(b))]:
                        if math.dist(xy(c),xy(out[-1]))>.001:out.append(c)
                    # Inspect joins with adjacent unchanged geometry.
                    start=max(0,a-25);end=min(g.length,b+25)
                    joined=line(assemble(substring(g,start,end),[(a-start,b-start,out)]))
                    qa["joined_conflicts"]=sum(x["status"] in BAD for x in road_samples(joined,index,10))
                    qa["joined_turns"]=sharp_turns(joined)
                    qa["accepted"]=not qa["joined_conflicts"] and not qa["joined_turns"]
                    if qa["accepted"]:
                        return (a,b,out),{"accepted":True,"window":[a,b],"mode":mode,"qa":qa,"attempts":attempts}
            attempts.append({"window":[a,b],"mode":mode,**qa})
    return None,{"accepted":False,"reason":"no_acceptable_connected_corridor" if pairs else "no_compatible_seam_anchors","attempts":attempts}

def main():
    p=argparse.ArgumentParser();p.add_argument("--prior",type=Path,required=True);p.add_argument("--roads",type=Path,required=True);a=p.parse_args()
    prior=read_checked(a.prior/"review.geojson",PRIOR_SHA)
    raw=read_checked(a.roads/"roads.json",ROAD_SHA);index=build_road_index(raw["elements"])
    previous=json.loads((a.prior/"report.json").read_text())
    old={(r["route_id"],r["direction"]):r for r in previous["directions"]}
    session=requests.Session();session.headers.update({"Accept":"application/json","User-Agent":"ColombiaTransit Monteria focused corridor cases"})
    cid=os.getenv("CF_ACCESS_CLIENT_ID");secret=os.getenv("CF_ACCESS_CLIENT_SECRET")
    if cid and secret:session.headers.update({"CF-Access-Client-Id":cid,"CF-Access-Client-Secret":secret})
    url=route_url(os.environ.get("GRAPHHOPPER_URL",""));profile=os.getenv("GRAPHHOPPER_PROFILE","bus")
    results=[];geo=[];out=Path("artifacts/final-corridor-review");out.mkdir(parents=True,exist_ok=True)
    for f in prior["features"]:
        props=f["properties"]
        if props.get("layer")!="residual_review_candidate":continue
        key=(props["route_id"],props["direction"]);g=line(f["geometry"]["coordinates"]);groups=grouped_conflicts(g,index)
        assert [list(x) for x in groups]==old[key]["remaining_groups"]
        assert bool(groups)==(key in CASES)
        patches=[];cases=[]
        for lo,hi,name in CASES.get(key,[]):
            patch,qa=try_case(session,url,profile,g,lo,hi,index)
            if patch:patches.append(patch)
            row={"corridor":name,"conflict_window":[lo,hi],**qa}
            cases.append(row)
            print("MONTERIA_CORRIDOR_CASE",json.dumps({"route_id":key[0],"direction":key[1],**{k:v for k,v in row.items() if k!="attempts"}}),flush=True)
        actual=line(assemble(g,patches)) if patches else g
        audit=road_samples(actual,index);counts=Counter(r["status"] for r in audit)
        remaining=grouped_conflicts(actual,index);turns=sharp_turns(actual)
        endpoints=[g.interpolate(0).distance(actual.interpolate(0)),g.interpolate(g.length).distance(actual.interpolate(actual.length))]
        # Retain exact source endpoints and independently veto regression.
        if patches and (sum(counts[k] for k in BAD)>sum(old[key]["after"].get(k,0) for k in BAD) or turns or max(endpoints)>0.01):
            actual=g;audit=road_samples(actual,index);counts=Counter(r["status"] for r in audit);remaining=groups;turns=sharp_turns(actual)
            for c in cases:
                if c["accepted"]:c.update(accepted=False,reason="full_shape_regression")
        row={"route_id":key[0],"direction":key[1],"before":old[key]["after"],"after":dict(counts),"cases":cases,"remaining_groups":remaining,"sharp_turns":turns,"length_km":round(actual.length/1000,3),"eligible_for_gtfs":False}
        results.append(row)
        geo.append(feature({**props,"layer":"corridor_review_candidate"},[ll(Point(p)) for p in actual.coords]))
        for x in audit:
            if x["status"] in BAD or x["status"]=="no_aligned_match":
                geo.append({"type":"Feature","properties":{"route_id":key[0],"direction":key[1],**{k:v for k,v in x.items() if k!="point"}},"geometry":{"type":"Point","coordinates":x["point"]}})
    summary={"directions":len(results),"cases_total":sum(len(r["cases"]) for r in results),"cases_accepted":sum(c["accepted"] for r in results for c in r["cases"]),"remaining_groups":sum(len(r["remaining_groups"]) for r in results),"road_counts_before":dict(sum((Counter(r["before"]) for r in results),Counter())),"road_counts_after":dict(sum((Counter(r["after"]) for r in results),Counter())),"directions_without_conflicts":sum(not r["remaining_groups"] for r in results)}
    (out/"report.json").write_text(json.dumps({"prior_run":48881536764,"prior_sha256":PRIOR_SHA,"road_sha256":ROAD_SHA,"summary":summary,"directions":results},indent=2))
    (out/"review.geojson").write_text(json.dumps({"type":"FeatureCollection","features":geo}))
    print("MONTERIA_CORRIDOR_SUMMARY",json.dumps(summary),flush=True)
if __name__=="__main__":main()
