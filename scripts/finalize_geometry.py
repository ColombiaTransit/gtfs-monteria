"""Final geometry review of two explicit residual cases, not a GTFS release."""
import argparse,hashlib,json,math,os
from collections import Counter
from pathlib import Path
import requests
from shapely.geometry import Point
from shapely.ops import substring
from review_long_segments import ll,xy,line,tangent,road_samples,route_url,request,build_road_index,feature,compare
from review_local_directions import read_checked,ROAD_SHA,BAD,assemble
from review_residual_cases import assess,sharp_turns,legal_anchor
from review_final_corridors import anchors

PRIOR_SHA="fc1411ca12fbec5c18507769985f7262986ce1ad109b21f5d39348eeae8a4578"
SANTA_END=[-75.879117,8.763438]
SABANAL_WINDOW=(14862,15712)

def counts(g,index,step=25):
    return Counter(x["status"] for x in road_samples(g,index,step))
def qa_exception(ref,cs,seconds,index,kind):
    qa=assess(ref,cs,seconds,index)
    g=line(cs);c=qa["road_counts"]
    safe=(.85<=qa["length_ratio"]<=1.15 and qa["backward_m"]<=40
          and 3<=g.length/seconds*3.6<=80 and not qa["sharp_turns"]
          and not any(c.get(k,0) for k in BAD))
    if kind=="sabanal":
        qa["accepted"]=safe and max(qa["snap_m"])<=3 and qa["deviation_m"]<=55 and qa["aligned_pct"]>=99.9
    elif kind=="santa_in":
        qa["accepted"]=safe and qa["snap_m"][0]<=3 and qa["snap_m"][1]<=5 and qa["deviation_m"]<=50 and qa["aligned_pct"]>=80
    elif kind=="santa_out":
        qa["accepted"]=safe and qa["snap_m"][0]<=5 and qa["snap_m"][1]<=3 and qa["deviation_m"]<=50 and qa["aligned_pct"]>=80
    else:raise ValueError(kind)
    qa["case_specific_exception"]=kind
    return qa

def paired_probe(session,url,profile,g,a,b,points,index,kind,terminal=None):
    ref=substring(g,a,b);good=[];attempts=[]
    v=[tangent(g,d) for d in (a,b)]
    if not all(v):return None,attempts
    for mode,h in (("plain",None),("directed",[math.degrees(math.atan2(*x))%360 for x in v])):
        cs,r=request(session,url,profile,points,h)
        qa={"accepted":False,**r}
        if cs:
            qa=qa_exception(ref,cs,r["seconds"],index,kind)
            qa["router_endpoint_offsets_m"]=[round(Point(xy(c)).distance(Point(xy(p))),3) for c,p in zip((cs[0],cs[-1]),points)]
            qa["accepted"]=qa["accepted"] and max(qa["router_endpoint_offsets_m"])<=2
            if qa["accepted"]:good.append((cs,qa))
        attempts.append({"mode":mode,**qa})
    if len(good)!=2 or compare(line(good[0][0]),line(good[1][0]))>5:return None,attempts
    cs,qa=good[0];fixed=[]
    left=terminal if kind=="santa_out" else ll(g.interpolate(a))
    right=terminal if kind=="santa_in" else ll(g.interpolate(b))
    for c in [left]+cs+[right]:
        if not fixed or math.dist(xy(c),xy(fixed[-1]))>.001:fixed.append(c)
    start=max(0,a-25);end=min(g.length,b+25)
    joined=line(assemble(substring(g,start,end),[(a-start,b-start,fixed)]))
    if any(counts(joined,index,10)[k] for k in BAD) or sharp_turns(joined):return None,attempts
    return fixed,attempts

def santa_pair(session,url,profile,shapes,index,elements):
    # Both original lines meet at the same off-road marker. Shift the
    # marker as a pair, to the actual southbound Carrera 4 way only.
    incoming,outgoing=shapes[4,"B_to_A"],shapes[4,"A_to_B"]
    p=Point(xy(SANTA_END))
    assert p.distance(incoming.interpolate(incoming.length))<.01 and p.distance(outgoing.interpolate(0))<.01
    w=next(w for w in elements if w["type"]=="way" and w["id"]==38973472)
    assert w["tags"]["name"]=="Carrera 4" and w["tags"]["oneway"]=="yes"
    road=line([[v["lon"],v["lat"]] for v in w["geometry"]])
    terminal=ll(road.interpolate(road.project(p)));shift=p.distance(Point(xy(terminal)))
    assert shift<=5
    results={};logs=[]
    for kind,g,side,edge in (("santa_in",incoming,-1,25687),("santa_out",outgoing,1,0)):
        for anchor in anchors(g,edge,side,index,extent=1000):
            a,b=(anchor["d"],g.length) if side<0 else (0,anchor["d"])
            if b-a<30:continue
            pts=[anchor["point"],terminal] if side<0 else [terminal,anchor["point"]]
            cs,attempts=paired_probe(session,url,profile,g,a,b,pts,index,kind,terminal)
            logs.append({"kind":kind,"window":[a,b],"attempts":attempts,"accepted":cs is not None})
            if cs:
                new=line(assemble(g,[(a,b,cs)]))
                if not any(counts(new,index)[k] for k in BAD) and not sharp_turns(new):
                    results[kind]=new;break
    ok=len(results)==2 and results["santa_in"].interpolate(results["santa_in"].length).distance(results["santa_out"].interpolate(0))<=.01
    return (results if ok else {}),{"accepted":ok,"terminal_shift_m":round(shift,2),"terminal":terminal,"way":38973472,"attempts":logs,"note":"Shared geometry endpoint correction, not verified boarding location."}

def sabanal(session,url,profile,g,index):
    a,b=SABANAL_WINDOW
    left,right=legal_anchor(g,a,index),legal_anchor(g,b,index)
    if not left or not right or max(left["offset"],right["offset"])>3:return g,{"accepted":False,"reason":"anchor_mismatch"}
    cs,attempts=paired_probe(session,url,profile,g,a,b,[left["point"],right["point"]],index,"sabanal")
    if cs:
        new=line(assemble(g,[(a,b,cs)]))
        if not any(counts(new,index)[k] for k in BAD) and not sharp_turns(new):
            return new,{"accepted":True,"window":[a,b],"attempts":attempts,"note":"Bounded 55m exception for this specific Calle 29 corridor; plain and directed agree within 5m, 100% aligned required."}
    return g,{"accepted":False,"attempts":attempts}

def main():
    p=argparse.ArgumentParser();p.add_argument("--prior",type=Path,required=True);p.add_argument("--roads",type=Path,required=True);a=p.parse_args()
    prior=read_checked(a.prior/"review.geojson",PRIOR_SHA)
    raw=read_checked(a.roads/"roads.json",ROAD_SHA);index=build_road_index(raw["elements"])
    fs=[f for f in prior["features"] if f["properties"].get("layer")=="corridor_review_candidate"]
    shapes={(f["properties"]["route_id"],f["properties"]["direction"]):line(f["geometry"]["coordinates"]) for f in fs}
    assert len(shapes)==34
    session=requests.Session();session.headers.update({"Accept":"application/json","User-Agent":"ColombiaTransit Monteria final geometry"})
    cid=os.getenv("CF_ACCESS_CLIENT_ID");secret=os.getenv("CF_ACCESS_CLIENT_SECRET")
    if cid and secret:session.headers.update({"CF-Access-Client-Id":cid,"CF-Access-Client-Secret":secret})
    url=route_url(os.environ["GRAPHHOPPER_URL"]);profile=os.getenv("GRAPHHOPPER_PROFILE","bus")
    pair,santa=santa_pair(session,url,profile,shapes,index,raw["elements"])
    final=dict(shapes)
    if pair:
        final[4,"B_to_A"]=pair["santa_in"];final[4,"A_to_B"]=pair["santa_out"]
    final[10,"B_to_A"],sab=sabanal(session,url,profile,shapes[10,"B_to_A"],index)
    print("MONTERIA_FINAL_CASES",json.dumps({"santa":{k:v for k,v in santa.items() if k!="attempts"},"sabanal":sab}),flush=True)
    rows=[];geo=[]
    for f in fs:
        props=f["properties"];key=(props["route_id"],props["direction"]);g=final[key];ref=shapes[key]
        c=counts(g,index);turns=sharp_turns(g)
        endpoint=max(ref.interpolate(0).distance(g.interpolate(0)),ref.interpolate(ref.length).distance(g.interpolate(g.length)))
        max_seg=max(math.dist(x,y) for x,y in zip(g.coords,list(g.coords)[1:]))
        # Long straight routed segments are possible; report rather than
        # invent geometry by interpolation.
        ok=not any(c[k] for k in BAD) and not turns and endpoint<=5 and .85<=g.length/ref.length<=1.15
        row={"route_id":key[0],"direction":key[1],"geometry_candidate":ok,"road_counts":dict(c),"sharp_turns":turns,"endpoint_shift_m":round(endpoint,2),"length_km":round(g.length/1000,3),"max_segment_m":round(max_seg,2),"eligible_for_gtfs":False}
        rows.append(row);geo.append(feature({**props,**row,"layer":"final_geometry_candidate"},[ll(Point(p)) for p in g.coords]))
    pairs=[]
    for rid in sorted({k[0] for k in final}):
        u,v=final[rid,"A_to_B"],final[rid,"B_to_A"]
        gaps=[u.interpolate(0).distance(v.interpolate(v.length)),u.interpolate(u.length).distance(v.interpolate(0))]
        pairs.append({"route_id":rid,"terminal_gaps_m":[round(x,3) for x in gaps],"geometry_candidate":max(gaps)<=5 and all(r["geometry_candidate"] for r in rows if r["route_id"]==rid)})
    summary={"directions":len(rows),"geometry_candidates":sum(r["geometry_candidate"] for r in rows),"route_pairs_accepted":sum(p["geometry_candidate"] for p in pairs),"road_counts":dict(sum((Counter(r["road_counts"]) for r in rows),Counter())),"sharp_turns":sum(len(r["sharp_turns"]) for r in rows),"missing_route":17}
    out=Path("artifacts/final-geometry");out.mkdir(parents=True,exist_ok=True)
    (out/"report.json").write_text(json.dumps({"prior_run":48944837812,"prior_sha256":PRIOR_SHA,"road_sha256":ROAD_SHA,"santa":santa,"sabanal":sab,"summary":summary,"directions":rows,"pairs":pairs,"note":"Geometry candidates only; stop assignment, timing, source reuse and public release not approved."},indent=2))
    (out/"review.geojson").write_text(json.dumps({"type":"FeatureCollection","features":geo}))
    print("MONTERIA_FINAL_SUMMARY",json.dumps(summary),flush=True)
if __name__=="__main__":main()
