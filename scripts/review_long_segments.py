"""Keep dense source geometry intact; route only sparse chords.
All outputs are research candidates, not an assertion of boarding rights,
current operation or permission to redistribute source data.
"""
import argparse,json,math,hashlib,os
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
import requests
from shapely.geometry import LineString,Point
from shapely.ops import substring
from shapely.strtree import STRtree
from compare_spatial import xy,PROJECT
from audit_direction_geometry import BACK
from private_overpass import query_overpass

SOURCE_SHA="b94a300d26b65a3b665f9a935ce354c8b8336d8c2c539d1278fd0ea49894b5b6"
def ll(p):return list(BACK.transform(p.x,p.y))
def samples(g,step=10):
    n=max(1,math.ceil(g.length/step))
    return [g.interpolate(g.length*i/n) for i in range(n+1)]
def line(cs):return LineString([xy(c) for c in cs])
def tangent(g,d,delta=8):
    a,b=g.interpolate(max(0,d-delta)),g.interpolate(min(g.length,d+delta))
    x,y=b.x-a.x,b.y-a.y;n=math.hypot(x,y)
    return (x/n,y/n) if n>.1 else None
def heading(a,b):
    x,y=xy(a);u,v=xy(b)
    return math.degrees(math.atan2(u-x,v-y))%360
def route_url(base):
    p=urlsplit(base)
    if p.scheme not in ("http","https") or not p.netloc or p.username or p.password:
        raise ValueError("Invalid GRAPHHOPPER_URL")
    path=p.path.rstrip("/")
    if path.endswith(("/route","/info")):path=path.rsplit("/",1)[0]
    return urlunsplit((p.scheme,p.netloc,path+"/route",p.query,""))
def build_road_index(elements):
    roads=[];meta=[]
    for e in elements:
        t=e.get("tags",{})
        if e.get("type")!="way" or not t.get("highway") or t["highway"] in ("footway","path","cycleway","steps","construction","proposed","pedestrian","platform"):continue
        access=next((t[k] for k in ("bus","psv","motor_vehicle","vehicle","access") if k in t),"yes")
        if access in ("no","private"):continue
        cs=[(p["lon"],p["lat"]) for p in e.get("geometry",[]) if p and "lat" in p and "lon" in p]
        if len(cs)<2:continue
        g=line(cs)
        if g.length<1:continue
        one=next((t[k] for k in ("oneway:bus","oneway:psv","oneway") if k in t),None)
        if one is None and (t.get("junction")=="roundabout" or t.get("highway")=="motorway"):one="yes"
        sign=1 if one in ("yes","1","true") else -1 if one=="-1" else 0
        # Ordinary same-direction bus lanes are not time-dependent rules.
        conditional=one in ("reversible","alternating") or any("conditional" in k or "opposite" in str(v) or k.startswith(("busway","lanes:bus","lanes:psv")) and not (k=="busway:right" and v=="lane" and sign==1) and not (k=="lanes:bus" and str(v).isdigit() and sign==1) for k,v in t.items())
        roads.append(g);meta.append({"way":e["id"],"name":t.get("name",""),"sign":sign,"conditional":conditional})
    if not roads:raise ValueError("No roads")
    return roads,meta,STRtree(roads)
def road_samples(g,index,step=25):
    roads,meta,tree=index;result=[]
    for d in range(step//2,int(g.length),step):
        p=g.interpolate(d);v=tangent(g,d)
        if not v:continue
        nearest=int(tree.nearest(p));dist=p.distance(roads[nearest])
        status="off_network" if dist>30 else "no_aligned_match"
        selected=nearest;hits=[]
        for i in tree.query(p,predicate="dwithin",distance=12):
            i=int(i);road=roads[i];rv=tangent(road,road.project(p))
            if not rv:continue
            dot=sum(a*b for a,b in zip(v,rv))
            if abs(dot)<.85:continue
            m=meta[i]
            state="conditional" if m["conditional"] else "two_way_or_unknown" if not m["sign"] else "forward" if m["sign"]*dot>0 else "reverse"
            hits.append((p.distance(road),i,state))
        hits.sort()
        if hits and hits[0][0]<=8:
            best,selected,status=hits[0]
            if any(x[0]<=best+4 and x[2]!=status for x in hits[1:]):status="ambiguous"
        result.append({"chainage_m":d,"point":ll(p),"status":status,"nearest_road_m":round(dist,2),**meta[selected]})
    return result
def compare(ref,actual):
    return max(max(p.distance(actual) for p in samples(ref)),max(p.distance(ref) for p in samples(actual)))
def evaluate(ref,cs,seconds,index):
    g=line(cs)
    snap=[ref.interpolate(0).distance(g.interpolate(0)),ref.interpolate(ref.length).distance(g.interpolate(g.length))]
    dev=compare(ref,g);ratio=g.length/ref.length
    counts=Counter(r["status"] for r in road_samples(g,index,20))
    speed=g.length/seconds*3.6
    along=[ref.project(p) for p in samples(g)]
    backward=max([0]+[a-b for a,b in zip(along,along[1:])])
    ok=max(snap)<=20 and .95<=ratio<=1.6 and dev<=100 and 3<=speed<=80 and backward<=40 and not any(counts[k] for k in ("reverse","off_network","conditional"))
    return {"accepted":ok,"snap_m":[round(x,2) for x in snap],"deviation_m":round(dev,2),"length_ratio":round(ratio,4),"seconds":round(seconds,2),"backward_m":round(backward,2),"road_counts":dict(counts),"aligned_pct":round(100*(counts["forward"]+counts["two_way_or_unknown"])/max(1,sum(counts.values())),1)}
def request(session,url,profile,points,headings=None):
    payload={"profile":profile,"points":points,"points_encoded":False,"instructions":False,"calc_points":True,"details":["street_name","road_class"]}
    if headings is not None:payload.update({"ch.disable":True,"headings":headings,"heading_penalty":300})
    try:
        r=session.post(url,json=payload,timeout=(10,60),allow_redirects=False)
        if r.status_code!=200:return None,{"reason":"HTTP_"+str(r.status_code)}
        p=r.json()["paths"][0]
        cs=[x[:2] for x in p["points"]["coordinates"]]
        sec=float(p["time"])/1000
        if len(cs)<2 or sec<=0:return None,{"reason":"empty_geometry_or_duration"}
        return cs,{"seconds":sec,"details":p.get("details",{})}
    except (requests.RequestException,ValueError,TypeError,KeyError,IndexError):
        return None,{"reason":"routing_or_response_failure"}
def repair(session,url,profile,coords,i,index):
    a,b=coords[i:i+2];pre=coords[max(0,i-1)];post=coords[min(len(coords)-1,i+2)]
    ref=line([a,b])
    attempts=[]
    for name,heads in (("directed",[heading(pre,a) if pre!=a else heading(a,b),heading(b,post) if post!=b else heading(a,b)]),("plain",None)):
        cs,r=request(session,url,profile,[a,b],heads)
        qa=evaluate(ref,cs,r["seconds"],index) if cs else {"accepted":False,**r}
        attempts.append({"mode":name,**qa})
        if not qa["accepted"]:continue
        # Preserve source endpoints; small connectors remain explicitly audited
        # and are not an assertion of road connectivity.
        new=[a]
        for c in cs+[b]:
            if math.dist(xy(c),xy(new[-1]))>.001:new.append(c)
        counts=Counter(x["status"] for x in road_samples(line(new),index,20))
        if any(counts[k] for k in ("reverse","off_network","conditional")):continue
        return new,{"accepted":True,"mode":name,"qa":qa,"attempts":attempts,"road_details":r["details"]}
    return None,{"accepted":False,"attempts":attempts}
def feature(p,cs):
    return {"type":"Feature","properties":p,"geometry":{"type":"LineString","coordinates":cs}}
def main():
    p=argparse.ArgumentParser();p.add_argument("--prior",type=Path,required=True);a=p.parse_args()
    file=a.prior/"reference-directions.geojson"
    assert hashlib.sha256(file.read_bytes()).hexdigest()==SOURCE_SHA
    fs=json.loads(file.read_text())["features"];assert len(fs)==34
    points=[p for f in fs for p in f["geometry"]["coordinates"]]
    bbox=(min(p[1] for p in points)-.006,min(p[0] for p in points)-.006,max(p[1] for p in points)+.006,max(p[0] for p in points)+.006)
    raw=query_overpass('[out:json][timeout:180];way["highway"]('+','.join(f"{v:.6f}" for v in bbox)+');out geom;')
    index=build_road_index(raw["elements"])
    out=Path("artifacts/long-segment-review");out.mkdir(parents=True,exist_ok=True)
    (out/"roads.json").write_text(json.dumps(raw))
    session=requests.Session();session.headers.update({"Accept":"application/json","User-Agent":"ColombiaTransit Monteria geometry audit"})
    cid=os.getenv("CF_ACCESS_CLIENT_ID");secret=os.getenv("CF_ACCESS_CLIENT_SECRET")
    if cid and secret:session.headers.update({"CF-Access-Client-Id":cid,"CF-Access-Client-Secret":secret})
    url=route_url(os.environ.get("GRAPHHOPPER_URL",""));profile=os.getenv("GRAPHHOPPER_PROFILE","bus")
    results=[];geo=[];issues=[]
    for f in fs:
        props=f["properties"];rid=props["route_id"];direction=props["direction"];cs=f["geometry"]["coordinates"]
        new=[cs[0]];repairs=[]
        for i,(a,b) in enumerate(zip(cs,cs[1:])):
            if math.dist(xy(a),xy(b))>500:
                candidate,qa=repair(session,url,profile,cs,i,index)
                repairs.append({"segment_index":i,"source_length_m":round(math.dist(xy(a),xy(b)),2),**qa})
                if candidate:
                    new.extend(candidate[1:]);continue
            if math.dist(xy(b),xy(new[-1]))>.001:new.append(b)
        g=line(new);audit=road_samples(g,index);counts=Counter(r["status"] for r in audit)
        unresolved=[r for r in repairs if not r["accepted"]]
        row={"route_id":rid,"direction":direction,"source_length_km":props["length_km"],"candidate_length_km":round(g.length/1000,3),"long_segments":len(repairs),"long_segments_accepted":len(repairs)-len(unresolved),"max_segment_m":round(max(math.dist(x,y) for x,y in zip(g.coords,list(g.coords)[1:])),2),"road_counts":dict(counts),"eligible_for_gtfs":False,"repairs":repairs}
        results.append(row)
        geo.append(feature({**props,"layer":"reference_with_accepted_repairs"},new))
        for x in audit:
            if x["status"] in ("reverse","off_network","conditional","no_aligned_match"):
                issues.append({"type":"Feature","properties":{"route_id":rid,"direction":direction,**{k:v for k,v in x.items() if k!="point"}},"geometry":{"type":"Point","coordinates":x["point"]}})
        print("MONTERIA_DIRECTION_QA",json.dumps({k:v for k,v in row.items() if k!="repairs"}),flush=True)
    summary={"directions":len(results),"long_segments":sum(x["long_segments"] for x in results),"long_segments_accepted":sum(x["long_segments_accepted"] for x in results),"road_counts":dict(sum((Counter(x["road_counts"]) for x in results),Counter()))}
    (out/"report.json").write_text(json.dumps({"source_sha256":SOURCE_SHA,"prior_run":48878190815,"road_source":"private_overpass","summary":summary,"directions":results,"note":"Research only. Review residuals and source rights before GTFS inclusion."},indent=2))
    (out/"review.geojson").write_text(json.dumps({"type":"FeatureCollection","features":geo+issues}))
    print("MONTERIA_LONG_SUMMARY",json.dumps(summary),flush=True)
if __name__=="__main__":main()
