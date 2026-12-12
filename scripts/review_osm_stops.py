"""Monteria OSM stop research, separate from API stop IDs and GTFS.

A mapped platform is a candidate, not confirmation of current route service.
No synthetic stops, automatic continuous boarding or Furatena reconstruction.
"""
import argparse,json,math,hashlib
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
from shapely.geometry import Point
from review_long_segments import xy,ll,line,tangent
from private_overpass import query_overpass

GEOMETRY_SHA="09eed09a5ab5483afe0b358ab46b3a7da388927a9c0bc99bd4a92ea594ac7bc5"
MAX_DISTANCE=30
def inventory(elements):
    """Distinguish boarding features from vehicle stop positions and areas."""
    result=[]
    for e in elements:
        t=e.get("tags",{});typ=e.get("type")
        if typ not in ("node","way","relation"):continue
        if t.get("disused")=="yes" or t.get("abandoned")=="yes" or t.get("bus")=="no":continue
        if t.get("public_transport")=="stop_position":
            kind="vehicle_position"
        elif t.get("highway")=="bus_stop" or (t.get("public_transport")=="platform" and t.get("bus")=="yes"):
            kind="boarding_node" if typ=="node" else "boarding_area"
        elif t.get("amenity")=="bus_station":
            kind="station"
        elif t.get("public_transport")=="platform":
            kind="unclassified_platform"
        else:continue
        p=e if typ=="node" else e.get("center",{})
        if "lat" not in p or "lon" not in p:continue
        result.append({"osm_id":typ+"/"+str(e["id"]),"kind":kind,"name":t.get("name",""),"coordinates":[p["lon"],p["lat"]],"tags":t,"position_basis":"node" if typ=="node" else "object_center"})
    return sorted(result,key=lambda x:x["osm_id"])

class PassageIndex:
    def __init__(self,cs):
        self.g=line(cs)
        arr=np.array(self.g.coords)
        self.a=arr[:-1];self.v=np.diff(arr,axis=0);self.length=np.linalg.norm(self.v,axis=1)
        self.chain=np.r_[0,np.cumsum(self.length)]
        self.den=np.maximum(self.length**2,1e-12)
    def passages(self,coord):
        p=np.array(xy(coord));w=p-self.a
        f=np.clip(np.sum(w*self.v,axis=1)/self.den,0,1)
        q=self.a+f[:,None]*self.v;dist=np.linalg.norm(p-q,axis=1)
        d=self.chain[:-1]+f*self.length
        hits=np.where((dist<=MAX_DISTANCE)&(self.length>.001))[0]
        if len(hits)==0:return []
        clusters=[]
        for i in hits:
            if not clusters or d[i]-d[clusters[-1][-1]]>35:clusters.append([])
            clusters[-1].append(i)
        result=[]
        for c in clusters:
            i=min(c,key=lambda i:dist[i]);pos=float(d[i]);v=tangent(self.g,pos)
            if not v:continue
            u=p-q[i];signed=v[0]*u[1]-v[1]*u[0]
            result.append({"chainage_m":round(pos,2),"distance_m":round(float(dist[i]),2),"signed_offset_m":round(float(signed),2),"tangent":list(v),"projected":ll(Point(q[i])),"terminal_distance_m":round(min(pos,self.g.length-pos),2)})
        return result

def classify(stop,by_direction):
    """Each route is assessed as a pair; no assignment by proximity alone
    when both directions or repeated passages can reach the same object."""
    hits=[(d,p) for d,ps in by_direction.items() for p in ps]
    if not hits:return [],"outside_corridor"
    if stop["kind"]!="boarding_node":return [],"non_boarding_node_review"
    if len(hits)==1:
        d,p=hits[0]
        if p["terminal_distance_m"]<30:return [],"terminal_review"
        if p["signed_offset_m"]>2:return [],"left_side_review"
        if p["distance_m"]>20:return [],"distant_review"
        return [(d,p)],"unique_passage_candidate"
    if len(hits)!=2 or hits[0][0]==hits[1][0]:return [],"repeated_passage_review"
    (d,p),(e,q)=hits
    dot=sum(x*y for x,y in zip(p["tangent"],q["tangent"]))
    if dot>-.85 or min(p["terminal_distance_m"],q["terminal_distance_m"])<30:return [],"ambiguous_pair_review"
    for (d,p),(e,q) in ((hits[0],hits[1]),(hits[1],hits[0])):
        if -12<=p["signed_offset_m"]<=-2 and q["signed_offset_m"]>=2 and p["distance_m"]<=12 and q["distance_m"]-p["distance_m"]>=5:
            return [(d,p)],"right_side_opposing_candidate"
    return [],"ambiguous_pair_review"

def main():
    p=argparse.ArgumentParser();p.add_argument("--geometry",type=Path,required=True);a=p.parse_args()
    b=a.geometry.read_bytes()
    if hashlib.sha256(b).hexdigest()!=GEOMETRY_SHA:raise ValueError("Final geometry snapshot changed")
    fs=json.loads(b)["features"]
    pairs=defaultdict(dict);all_points=[]
    for f in fs:
        pr=f["properties"];rid=pr["route_id"];direction=pr["direction"]
        if not pr["geometry_candidate"] or rid==17:raise ValueError("Unreviewed source geometry")
        cs=f["geometry"]["coordinates"];all_points.extend(cs);pairs[rid][direction]=PassageIndex(cs)
    assert len(pairs)==17 and all(set(x)=={"A_to_B","B_to_A"} for x in pairs.values())
    bbox=(min(p[1] for p in all_points)-.002,min(p[0] for p in all_points)-.002,max(p[1] for p in all_points)+.002,max(p[0] for p in all_points)+.002)
    box="("+",".join(f"{v:.6f}" for v in bbox)+")"
    query='[out:json][timeout:180];('+''.join('nwr'+tag+box+';' for tag in ('["highway"="bus_stop"]','["public_transport"="platform"]','["public_transport"="stop_position"]','["amenity"="bus_station"]'))+');out center;'
    raw=query_overpass(query);stops=inventory(raw["elements"])
    out=Path("artifacts/stop-review");out.mkdir(parents=True,exist_ok=True)
    (out/"osm-stops.json").write_text(json.dumps(raw))
    visits=[];review=[];features=[];stats=[]
    for rid,dirs in sorted(pairs.items()):
        counts=Counter();dircounts=Counter()
        for stop in stops:
            hits={d:i.passages(stop["coordinates"]) for d,i in dirs.items()}
            if not any(hits.values()):continue
            chosen,status=classify(stop,hits);counts[status]+=1
            review.append({"route_id":rid,"osm_id":stop["osm_id"],"name":stop["name"],"kind":stop["kind"],"status":status,"passages":hits})
            for d,passage in chosen:
                visits.append({"route_id":rid,"direction":d,"osm_id":stop["osm_id"],"name":stop["name"],"coordinates":stop["coordinates"],"status":status,**passage,"boarding_verified":False})
                dircounts[d]+=1
        row={"route_id":rid,"candidate_visits_by_direction":{d:dircounts[d] for d in dirs},"review_counts":dict(counts)}
        stats.append(row);print("MONTERIA_STOP_ROUTE",json.dumps(row),flush=True)
    used={v["osm_id"] for v in visits};near={r["osm_id"] for r in review}
    for stop in stops:
        if stop["osm_id"] not in near:continue
        props={k:v for k,v in stop.items() if k not in ("coordinates","tags")}
        props.update(candidate_selected=stop["osm_id"] in used,boarding_verified=False)
        features.append({"type":"Feature","properties":props,"geometry":{"type":"Point","coordinates":stop["coordinates"]}})
    visits.sort(key=lambda x:(x["route_id"],x["direction"],x["chainage_m"],x["osm_id"]))
    summary={"route_pairs":len(pairs),"osm_objects":len(stops),"inventory_by_kind":dict(Counter(s["kind"] for s in stops)),"objects_near_any_route":len(near),"unique_candidate_boarding_nodes":len(used),"candidate_visits":len(visits),"directions_with_two_or_more_candidates":sum(n>=2 for row in stats for n in row["candidate_visits_by_direction"].values()),"review_counts":dict(Counter(x["status"] for x in review)),"verified_boarding_locations":0,"parked_route":17}
    (out/"report.json").write_text(json.dumps({"geometry_run":48946232554,"geometry_sha256":GEOMETRY_SHA,"summary":summary,"routes":stats,"note":"OSM candidate locations only. Do not equate OSM IDs with API IDs or infer service. Preserve unresolved objects and distinguish boarding areas, vehicle positions, and stations."},indent=2))
    (out/"candidate-visits.json").write_text(json.dumps(visits,indent=2))
    (out/"passage-review.json").write_text(json.dumps(review,indent=2))
    (out/"stops.geojson").write_text(json.dumps({"type":"FeatureCollection","features":features}))
    print("MONTERIA_STOP_SUMMARY",json.dumps(summary),flush=True)
if __name__=="__main__":main()
