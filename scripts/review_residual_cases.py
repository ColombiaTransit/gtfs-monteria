"""Targeted residual review of the pinned post-assembly Monteria shapes."""
import argparse,json,math,os
from collections import Counter
from pathlib import Path
import requests
from shapely.geometry import Point
from shapely.ops import substring
from review_long_segments import (ll,line,samples,tangent,route_url,build_road_index,road_samples,compare,request,feature)
from review_local_directions import read_checked,ROAD_SHA,BAD,assemble,grouped_conflicts
PRIOR_SHA="a3f439e4139bbcb00e0fb285b33c4ad1211c039d0d7f823e2605151713f8c208"
# These are corridor cases from the report, not a general permission
# to relax tolerances or infer a new route.
LONG_CASES={(3,"A_to_B"),(3,"B_to_A"),(15,"A_to_B")}

def legal_anchor(g,d,index):
    p=g.interpolate(d);v=tangent(g,d)
    if not v:return None
    roads,meta,tree=index;hits=[]
    for i in tree.query(p,predicate="dwithin",distance=12):
        i=int(i);m=meta[i];r=roads[i]
        if m["conditional"]:continue
        pos=r.project(p);rv=tangent(r,pos)
        if not rv:continue
        dot=sum(a*b for a,b in zip(v,rv))
        if abs(dot)<.85 or m["sign"] and m["sign"]*dot<=0:continue
        q=r.interpolate(pos)
        hits.append((p.distance(q),m["way"],q))
    if not hits:return None
    distance,way,q=min(hits,key=lambda x:(x[0],x[1]))
    return {"d":d,"offset":distance,"way":way,"point":ll(q)}

def anchor_options(g,edge,limit,side,index):
    # Seek the nearest correctly aligned source vertex rather than
    # connecting across an opposing carriageway.
    ds=[edge+side*m for m in range(35,501,10)]
    ds=[d for d in ds if min(edge,limit)<=d<=max(edge,limit)]
    ds.append(limit)
    a=[x for d in ds if (x:=legal_anchor(g,d,index)) is not None and x["offset"]<=3]
    return sorted(a,key=lambda x:(x["offset"]+.006*abs(x["d"]-edge),abs(x["d"]-edge)))[:5]

def sharp_turns(g):
    rows=[]
    for d in range(10,int(g.length)-10,10):
        a,b,c=(g.interpolate(x) for x in (d-10,d,d+10))
        u=(b.x-a.x,b.y-a.y);v=(c.x-b.x,c.y-b.y)
        n=math.hypot(*u)*math.hypot(*v)
        if n>9 and sum(x*y for x,y in zip(u,v))/n<-.95:rows.append(d)
    return rows

def assess(ref,cs,seconds,index,terminal=False):
    g=line(cs);snap=[ref.interpolate(0).distance(g.interpolate(0)),ref.interpolate(ref.length).distance(g.interpolate(g.length))]
    audit=road_samples(g,index,10);counts=Counter(r["status"] for r in audit)
    chain=[ref.project(p) for p in samples(g)]
    backward=max([0]+[a-b for a,b in zip(chain,chain[1:])])
    dev=compare(ref,g);ratio=g.length/ref.length
    aligned=(counts["forward"]+counts["two_way_or_unknown"])/max(1,sum(counts.values()))
    turns=sharp_turns(g)
    ok=max(snap)<=3 and dev<=50 and .85<=ratio<=1.15 and backward<=40 and 3<=g.length/seconds*3.6<=80 and aligned>=.8 and not any(counts[k] for k in BAD) and not turns
    return {"accepted":ok,"snap_m":[round(x,2) for x in snap],"deviation_m":round(dev,2),"length_ratio":round(ratio,4),"backward_m":round(backward,2),"aligned_pct":round(aligned*100,1),"road_counts":dict(counts),"sharp_turns":turns}

def candidate(session,url,profile,g,left,right,index,long_case):
    a,b=left["d"],right["d"];ref=substring(g,a,b)
    # Project corridor vias only onto roads compatible with travel direction.
    points=[left["point"],right["point"]]
    modes=[("directed",points,True),("plain",points,False)]
    if long_case:
        for step in (100,200):
            anchors=[legal_anchor(g,d,index) for d in range(math.ceil((a+40)/step)*step,int(b-30),step)]
            if anchors and all(x is not None for x in anchors):
                modes.append(("corridor_"+str(step),[left["point"]]+[x["point"] for x in anchors]+[right["point"]],True))
    attempts=[]
    for mode,pts,directed in modes:
        heads=None
        if directed:
            vv=[tangent(g,g.project(Point(line([p,pts[-1]]).coords[0]))) if p!=pts[-1] else tangent(g,b) for p in pts]
            if any(v is None for v in vv):continue
            heads=[math.degrees(math.atan2(*v))%360 for v in vv]
        cs,r=request(session,url,profile,pts,heads)
        if not cs:
            attempts.append({"mode":mode,"accepted":False,**r});continue
        qa=assess(ref,cs,r["seconds"],index)
        route=line(cs);positions=[route.project(Point(line([p,pts[-1]]).coords[0])) if p!=pts[-1] else route.length for p in pts]
        qa["via_order_ok"]=all(x<y for x,y in zip(positions,positions[1:]))
        qa["accepted"]=qa["accepted"] and qa["via_order_ok"]
        attempts.append({"mode":mode,**qa})
        if not qa["accepted"]:continue
        # The <=3m join is preserved, rather than silently shifting adjacent
        # already reviewed geometry. Independently audit the joined section.
        out=[ll(ref.interpolate(0))]
        for c in cs+[ll(ref.interpolate(ref.length))]:
            if Point(line([out[-1],c]).coords[0]).distance(Point(line([out[-1],c]).coords[-1]))>.001:out.append(c)
        local=line(out)
        if any(x["status"] in BAD for x in road_samples(local,index,10)):continue
        # Check the junction with the untouched neighbors, too.
        start=max(0,a-25);end=min(g.length,b+25)
        around=assemble(substring(g,start,end),[(a-start,b-start,out)])
        around=line(around)
        if any(x["status"] in BAD for x in road_samples(around,index,10)):continue
        if sharp_turns(around):continue
        return out,{"accepted":True,"qa":qa,"attempts":attempts,"mode":mode}
    return None,{"accepted":False,"attempts":attempts}

def main():
    p=argparse.ArgumentParser();p.add_argument("--prior",type=Path,required=True);p.add_argument("--roads",type=Path,required=True);a=p.parse_args()
    prior=read_checked(a.prior/"review.geojson",PRIOR_SHA)
    raw=read_checked(a.roads/"roads.json",ROAD_SHA);index=build_road_index(raw["elements"])
    old=json.loads((a.prior/"report.json").read_text())
    rows={(r["route_id"],r["direction"]):r for r in old["directions"]}
    session=requests.Session();session.headers.update({"Accept":"application/json","User-Agent":"ColombiaTransit Monteria individual residuals"})
    cid=os.getenv("CF_ACCESS_CLIENT_ID");secret=os.getenv("CF_ACCESS_CLIENT_SECRET")
    if cid and secret:session.headers.update({"CF-Access-Client-Id":cid,"CF-Access-Client-Secret":secret})
    url=route_url(os.environ.get("GRAPHHOPPER_URL",""));profile=os.getenv("GRAPHHOPPER_PROFILE","bus")
    results=[];geo=[];out=Path("artifacts/residual-cases");out.mkdir(parents=True,exist_ok=True)
    for f in prior["features"]:
        props=f["properties"]
        if props.get("layer")!="locally_repaired_reference":continue
        rid=props["route_id"];direction=props["direction"];key=(rid,direction)
        g=line(f["geometry"]["coordinates"]);groups=grouped_conflicts(g,index)
        assert [list(x) for x in groups]==rows[key]["remaining_groups"]
        patches=[];cases=[]
        for i,(lo,hi,n) in enumerate(groups):
            lower=(groups[i-1][1]+lo)/2 if i else 0
            upper=(hi+groups[i+1][0])/2 if i+1<len(groups) else g.length
            lefts=anchor_options(g,lo,lower,-1,index);rights=anchor_options(g,hi,upper,1,index)
            row={"start_m":lo,"end_m":hi,"conflict_samples":n,"accepted":False,"attempts":[]}
            # Prioritize local anchors with the smallest road offsets.
            pairs=sorted([(l,r) for l in lefts for r in rights],key=lambda lr:(lr[0]["offset"]+lr[1]["offset"]+.003*(lr[1]["d"]-lr[0]["d"])))[:12]
            for l,r in pairs:
                if r["d"]-l["d"]<20:continue
                cand,qa=candidate(session,url,profile,g,l,r,index,key in LONG_CASES and hi-lo>500)
                row["attempts"].append({"window":[l["d"],r["d"]],"anchor_offsets":[round(l["offset"],2),round(r["offset"],2)],**qa})
                if cand:
                    row.update(accepted=True,patch=[l["d"],r["d"]],qa=qa["qa"]);patches.append((l["d"],r["d"],cand));break
            if not pairs:row["reason"]="no_direction_compatible_source_anchors_within_3m"
            cases.append(row)
            print("MONTERIA_RESIDUAL_CASE",json.dumps({"route_id":rid,"direction":direction,**{k:v for k,v in row.items() if k!="attempts"}}),flush=True)
        actual=line(assemble(g,patches)) if patches else g
        audit=road_samples(actual,index);counts=Counter(r["status"] for r in audit)
        row={"route_id":rid,"direction":direction,"cases_total":len(cases),"cases_accepted":sum(c["accepted"] for c in cases),"cases":cases,"before":rows[key]["final_road_counts"],"after":dict(counts),"remaining_groups":grouped_conflicts(actual,index),"sharp_turns":sharp_turns(actual),"length_km":round(actual.length/1000,3),"eligible_for_gtfs":False}
        results.append(row)
        geo.append(feature({**props,"layer":"residual_review_candidate"},[ll(Point(p)) for p in actual.coords]))
        for x in audit:
            if x["status"] in BAD or x["status"]=="no_aligned_match":
                geo.append({"type":"Feature","properties":{"route_id":rid,"direction":direction,**{k:v for k,v in x.items() if k!="point"}},"geometry":{"type":"Point","coordinates":x["point"]}})
    summary={"directions":len(results),"cases_total":sum(r["cases_total"] for r in results),"cases_accepted":sum(r["cases_accepted"] for r in results),"remaining_groups":sum(len(r["remaining_groups"]) for r in results),"road_counts_before":dict(sum((Counter(r["before"]) for r in results),Counter())),"road_counts_after":dict(sum((Counter(r["after"]) for r in results),Counter())),"directions_without_conflicts":sum(not r["remaining_groups"] for r in results)}
    (out/"report.json").write_text(json.dumps({"prior_run":48880659661,"prior_sha256":PRIOR_SHA,"road_sha256":ROAD_SHA,"summary":summary,"directions":results},indent=2))
    (out/"review.geojson").write_text(json.dumps({"type":"FeatureCollection","features":geo}))
    print("MONTERIA_RESIDUAL_SUMMARY",json.dumps(summary),flush=True)
if __name__=="__main__":main()
