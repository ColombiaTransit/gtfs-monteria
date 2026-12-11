"""Route-specific orientation correction and local repairs from pinned artifacts.

Only reverse source vertices when labels and road directions agree. For
reversed sparse lines, reroute the original long chords, never reverse
previously accepted router geometry. Retain all other source geometry.
"""
import argparse,json,math,hashlib,os,re
from collections import Counter
from pathlib import Path
import requests
from shapely.geometry import LineString,Point
from shapely.ops import substring
from compare_spatial import normalize,xy
from review_long_segments import (SOURCE_SHA,ll,line,samples,tangent,heading,route_url,
    build_road_index,road_samples,compare,request,repair,feature)

PRIOR_SHA="256bebff5c79dfee93ef81136727c630a6d547d71a1b126c3ad84a30a7f31441"
ROAD_SHA="0d94995e10224d6823841b1983b5c7f14ac37c2de81a0d1861dc8c4a7dd5b857"
FLIPS={6:{1:"A_to_B",2:"B_to_A"},10:{1:"B_to_A",2:"A_to_B"}}
LABELS={6:("PEP UPB","EL PORTAL"),10:("36K3","EL CAMPANO")}
BAD={"reverse","off_network","conditional"}
def read_checked(p,sha):
    b=p.read_bytes()
    if hashlib.sha256(b).hexdigest()!=sha:raise ValueError("Pinned artifact hash mismatch: "+p.name)
    return json.loads(b)
def direction_counts(g,index):
    return Counter(x["status"] for x in road_samples(g,index))
def forward_share(c):
    return c["forward"]/max(1,c["forward"]+c["reverse"])
def label_agrees(rid,name,direction):
    a,b=LABELS[rid]
    if direction=="B_to_A":a,b=b,a
    s=normalize(re.sub(r"^\d+\.+","",name))
    return s in (normalize(a+b+"NS"),normalize(a+b+"SN"),normalize(a+b))
def oriented_source(props,original,index):
    rid=props["route_id"];idx=props["line_index"]
    desired=FLIPS[rid][idx]
    assert props["direction"]!=desired and label_agrees(rid,props["name"],desired)
    before=direction_counts(line(original),index)
    rev=original[::-1];after=direction_counts(line(rev),index)
    ok=forward_share(after)>=.90 and forward_share(after)-forward_share(before)>=.60
    return rev if ok else original,{"selected":ok,"old_direction":props["direction"],"new_direction":desired if ok else props["direction"],"before":dict(before),"after":dict(after),"label":props["name"]}

def long_repair(session,url,profile,cs,index):
    new=[cs[0]];rows=[]
    for i,(a,b) in enumerate(zip(cs,cs[1:])):
        if math.dist(xy(a),xy(b))>500:
            candidate,qa=repair(session,url,profile,cs,i,index)
            rows.append({"segment_index":i,**qa})
            if candidate:
                new.extend(candidate[1:]);continue
        if math.dist(xy(b),xy(new[-1]))>.001:new.append(b)
    return new,rows

def grouped_conflicts(g,index,gap=75):
    groups=[]
    for r in road_samples(g,index):
        if r["status"] not in BAD:continue
        d=r["chainage_m"]
        if not groups or d-groups[-1][-1]>gap:groups.append([])
        groups[-1].append(d)
    return [(v[0],v[-1],len(v)) for v in groups]

def local_candidate(session,url,profile,ref,index):
    left,right=ref.interpolate(0),ref.interpolate(ref.length)
    h=[math.degrees(math.atan2(*tangent(ref,d)))%360 for d in (0,ref.length)]
    attempts=[]
    for mode,points,heads in (
        ("directed",[ll(left),ll(right)],h),
        ("plain",[ll(left),ll(right)],None),
        ("via_midpoint",[ll(left),ll(ref.interpolate(ref.length/2)),ll(right)],None)):
        cs,r=request(session,url,profile,points,heads)
        if not cs:
            attempts.append({"mode":mode,"accepted":False,**r});continue
        g=line(cs);snap=[left.distance(g.interpolate(0)),right.distance(g.interpolate(g.length))]
        counts=direction_counts(g,index)
        chain=[ref.project(p) for p in samples(g)]
        backward=max([0]+[a-b for a,b in zip(chain,chain[1:])])
        dev=compare(ref,g);ratio=g.length/ref.length
        aligned=(counts["forward"]+counts["two_way_or_unknown"])/max(1,sum(counts.values()))
        ok=max(snap)<=3 and dev<=50 and .85<=ratio<=1.15 and backward<=40 and 3<=g.length/r["seconds"]*3.6<=80 and aligned>=.8 and not any(counts[k] for k in BAD)
        qa={"mode":mode,"accepted":ok,"snap_m":[round(x,2) for x in snap],"deviation_m":round(dev,2),"length_ratio":round(ratio,4),"backward_m":round(backward,2),"aligned_pct":round(aligned*100,1),"road_counts":dict(counts)}
        attempts.append(qa)
        if ok:
            # Keep exact old cut anchors, with bounded local connectors.
            fixed=[ll(left)]
            for c in cs+[ll(right)]:
                if math.dist(xy(c),xy(fixed[-1]))>.001:fixed.append(c)
            if not any(direction_counts(line(fixed),index)[k] for k in BAD):
                return fixed,{"accepted":True,"qa":qa,"attempts":attempts}
    return None,{"accepted":False,"attempts":attempts}

def assemble(g,patches):
    out=[]
    cursor=0
    def append(cs):
        for c in cs:
            if not out or math.dist(xy(c),xy(out[-1]))>.001:out.append(c)
    for a,b,cs in sorted(patches):
        assert a>=cursor-1e-6
        if a>cursor:append([ll(Point(p)) for p in substring(g,cursor,a).coords])
        append(cs);cursor=b
    if cursor<g.length:append([ll(Point(p)) for p in substring(g,cursor,g.length).coords])
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument("--prior",type=Path,required=True);p.add_argument("--source",type=Path,required=True);a=p.parse_args()
    prior=read_checked(a.prior/"review.geojson",PRIOR_SHA)
    raw=read_checked(a.prior/"roads.json",ROAD_SHA);index=build_road_index(raw["elements"])
    source=read_checked(a.source/"reference-directions.geojson",SOURCE_SHA)
    originals={(f["properties"]["route_id"],f["properties"]["line_index"]):f["geometry"]["coordinates"] for f in source["features"]}
    session=requests.Session();session.headers.update({"Accept":"application/json","User-Agent":"ColombiaTransit Monteria local direction review"})
    cid=os.getenv("CF_ACCESS_CLIENT_ID");secret=os.getenv("CF_ACCESS_CLIENT_SECRET")
    if cid and secret:session.headers.update({"CF-Access-Client-Id":cid,"CF-Access-Client-Secret":secret})
    url=route_url(os.environ.get("GRAPHHOPPER_URL",""));profile=os.getenv("GRAPHHOPPER_PROFILE","bus")
    results=[];geo=[];out=Path("artifacts/local-direction-review");out.mkdir(parents=True,exist_ok=True)
    for f in prior["features"]:
        props=f["properties"]
        if props.get("layer")!="reference_with_accepted_repairs":continue
        rid=props["route_id"];idx=props["line_index"];cs=f["geometry"]["coordinates"]
        before=direction_counts(line(cs),index);orientation=None;long=[]
        if rid in FLIPS:
            alt,orientation=oriented_source(props,originals[rid,idx],index)
            if orientation["selected"]:
                cs,long=long_repair(session,url,profile,alt,index)
                props={**props,"direction":orientation["new_direction"]}
            print("MONTERIA_ORIENTATION",json.dumps({"route_id":rid,"line_index":idx,**orientation}),flush=True)
        g=line(cs);initial=direction_counts(g,index);groups=grouped_conflicts(g,index)
        patches=[];cases=[]
        for i,(lo,hi,n) in enumerate(groups):
            lower=(groups[i-1][1]+lo)/2 if i else 0
            upper=(hi+groups[i+1][0])/2 if i+1<len(groups) else g.length
            row={"start_m":lo,"end_m":hi,"conflict_samples":n,"accepted":False,"attempts":[]}
            # Large contiguous residuals require separate itinerary research.
            if hi-lo>500:
                row["reason"]="long_conflict_requires_specific_review";cases.append(row);continue
            for margin in (50,100,175):
                x=max(lower,lo-margin);y=min(upper,hi+margin)
                if y-x<20:continue
                cand,qa=local_candidate(session,url,profile,substring(g,x,y),index)
                row["attempts"].append({"window_m":[x,y],**qa})
                if cand:
                    patches.append((x,y,cand));row.update(accepted=True,patch_start_m=x,patch_end_m=y);break
            cases.append(row)
        new=assemble(g,patches);actual=line(new)
        after=direction_counts(actual,index)
        row={"route_id":rid,"line_index":idx,"direction":props["direction"],"orientation":orientation,"reversed_long_segments":long,"prior_road_counts":dict(before),"oriented_road_counts":dict(initial),"final_road_counts":dict(after),"source_length_km":round(g.length/1000,3),"candidate_length_km":round(actual.length/1000,3),"cases_total":len(cases),"cases_accepted":sum(x["accepted"] for x in cases),"cases":cases,"remaining_groups":grouped_conflicts(actual,index),"eligible_for_gtfs":False}
        results.append(row)
        geo.append(feature({**props,"layer":"locally_repaired_reference"},new))
        for x in road_samples(actual,index):
            if x["status"] in BAD or x["status"]=="no_aligned_match":
                geo.append({"type":"Feature","properties":{"route_id":rid,"direction":props["direction"],**{k:v for k,v in x.items() if k!="point"}},"geometry":{"type":"Point","coordinates":x["point"]}})
        print("MONTERIA_LOCAL",json.dumps({k:v for k,v in row.items() if k not in ("cases","orientation","reversed_long_segments")}),flush=True)
    summary={"directions":len(results),"orientation_flips":sum(bool(r["orientation"] and r["orientation"]["selected"]) for r in results),"cases_total":sum(r["cases_total"] for r in results),"cases_accepted":sum(r["cases_accepted"] for r in results),"road_counts_before":dict(sum((Counter(r["prior_road_counts"]) for r in results),Counter())),"road_counts_after":dict(sum((Counter(r["final_road_counts"]) for r in results),Counter()))}
    (out/"report.json").write_text(json.dumps({"prior_run":48879807949,"source_sha256":SOURCE_SHA,"prior_geometry_sha256":PRIOR_SHA,"road_sha256":ROAD_SHA,"summary":summary,"directions":results},indent=2))
    (out/"review.geojson").write_text(json.dumps({"type":"FeatureCollection","features":geo}))
    print("MONTERIA_LOCAL_SUMMARY",json.dumps(summary),flush=True)
if __name__=="__main__":main()
