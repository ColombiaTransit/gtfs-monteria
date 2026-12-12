"""Research-only API stop inventory and independently mapped geographic leads.

Coordinates of schools, shops, intersections etc. are NOT boarding points.
Do not place a stop at a landmark centroid or infer boarding from projection.
"""
import argparse,csv,hashlib,json,re,unicodedata,math
from collections import Counter,defaultdict
from pathlib import Path
from shapely.geometry import Point
from review_long_segments import xy,ll,line
from review_osm_stops import GEOMETRY_SHA
from review_local_directions import read_checked,ROAD_SHA
from probe_spatial import API,js
from private_overpass import query_overpass

PARKED={17}
STREET=re.compile(r"\b(calle|carrera|diagonal|transversal)\s*(\d+[a-z]?(?:\s*bis)?)\b")
GENERIC={"centro","terminal","hospital","clinica","parque","iglesia","colegio","escuela","estacion","puente","bomba","cementerio","universidad","aeropuerto","glorieta","entrada","salida","retorno","mercado","sede","paradero","barrio"}
def norm(s):
    s=unicodedata.normalize("NFKD",str(s or "")).encode("ascii","ignore").decode().lower()
    s=re.sub(r"[^a-z0-9]+"," ",s)
    s=re.sub(r"\b(cra|kr|kra|cr)\s*(?=\d)","carrera ",s)
    s=re.sub(r"\b(cll|cl)\s*(?=\d)","calle ",s)
    s=re.sub(r"\b(dg|diag)\s*(?=\d)","diagonal ",s)
    s=re.sub(r"\b(tv|trv|transv)\s*(?=\d)","transversal ",s)
    for a,b in [(r"\bc c\b","centro comercial"),(r"\bi e\b","institucion educativa"),(r"\bt transporte(?:s)?\b","terminal de transporte"),(r"\bbr\b","barrio"),(r"\burb\b","urbanizacion")]:
        s=re.sub(a,b,s)
    return " ".join(s.split())
def names(t):
    return {norm(x) for k in ("name","official_name","short_name","alt_name","loc_name","brand") for x in str(t.get(k,"")).split(";") if norm(x)}
def street_tokens(s):
    return tuple((a,b.replace(" ","")) for a,b in STREET.findall(norm(s)))
def exact_landmark_key(s):
    n=norm(s)
    if n in GENERIC or not n or street_tokens(n):return None
    # Named neighborhoods and terminals are geographic leads only.
    if n in ("barrio","urbanizacion","pep","bd"):return None
    return n
def records():
    data=js(API+"rutas")
    if isinstance(data,dict):data=data.get("rutas")
    if not isinstance(data,list):raise ValueError("Unexpected route response")
    routes={int(r["id"]):r for r in data}
    expected=set(range(1,19))-PARKED
    if not expected<=routes.keys():raise ValueError("Missing routes from current API")
    rows=[]
    for rid in sorted(expected):
        dirs=js(API+f"sentidos/{rid}")
        if isinstance(dirs,dict):dirs=dirs.get("sentidos")
        if not isinstance(dirs,list) or len(dirs)!=2:raise ValueError("Unexpected direction inventory")
        for d in dirs:
            did=int(d["id"]);stops=js(API+f"paradas/{did}")
            if isinstance(stops,dict):stops=stops.get("paradas")
            if not isinstance(stops,list) or not stops:raise ValueError("Missing API stops")
            for seq,s in enumerate(stops,1):
                rows.append({"route_id":rid,"direction_id":did,"direction_name":d.get("sentido",""),"sequence":seq,"api_stop_id":int(s["id"]),"name":s.get("parada","") or "","latitude":s.get("latitud"),"longitude":s.get("longitud")})
    return rows

def landmark_index(elements):
    result=defaultdict(list)
    for e in elements:
        t=e.get("tags",{});p=e if e.get("type")=="node" else e.get("center",{})
        if "lat" not in p or "lon" not in p:continue
        if t.get("disused")=="yes" or t.get("abandoned")=="yes":continue
        keys=names(t)
        for k in keys:
            if not exact_landmark_key(k):continue
            result[k].append({"source":"osm_named_object","osm_id":e["type"]+"/"+str(e["id"]),"name":t.get("name",t.get("brand",k)),"coordinates":[p["lon"],p["lat"]],"position_basis":"node" if e["type"]=="node" else "object_center","category":next((str(t[x]) for x in ("amenity","shop","place","healthcare","leisure","public_transport","tourism") if x in t),"named_feature")})
    return result

def road_junctions(elements):
    # A shared OSM road node is stronger evidence than two lines crossing in
    # plan view (bridges or tunnels). A street alone is not a stop location.
    nodes=defaultdict(set);coords={}
    for e in elements:
        if e.get("type")!="way":continue
        t=e.get("tags",{});tokens=set()
        for k in names(t):tokens.update(street_tokens(k))
        if not tokens:continue
        ids=e.get("nodes",[]);geom=e.get("geometry",[])
        if len(ids)!=len(geom):continue
        for n,p in zip(ids,geom):
            if not p or "lon" not in p:continue
            nodes[n].update(tokens);coords[n]=[p["lon"],p["lat"]]
    result=defaultdict(list)
    for n,ts in nodes.items():
        ts=sorted(ts)
        for i,a in enumerate(ts):
            for b in ts[i+1:]:
                if a[0]==b[0]:continue
                result[(a,b)].append({"source":"osm_shared_street_node","osm_id":"node/"+str(n),"name":" / ".join(" ".join(x) for x in (a,b)),"coordinates":coords[n],"position_basis":"road_junction","category":"intersection"})
    return result
def candidates(name,landmarks,junctions):
    ts=sorted(set(street_tokens(name)))
    if len(ts)==2 and ts[0][0]!=ts[1][0]:
        return junctions.get(tuple(ts),[]),"street_intersection"
    if ts:return [],"street_only_or_complex_address"
    k=exact_landmark_key(name)
    if not k:return [],"generic_or_empty_name"
    return landmarks.get(k,[]),"named_landmark"

def nearby_passages(g,p,limit=120):
    # Distinct chainage clusters rather than a single nearest projection.
    # Split into vertex segments, then keep the closest point of each pass.
    hits=[];chain=0.
    cs=list(g.coords)
    for a,b in zip(cs,cs[1:]):
        vx=b[0]-a[0];vy=b[1]-a[1];l=math.hypot(vx,vy)
        if l<.001:continue
        f=max(0,min(1,((p.x-a[0])*vx+(p.y-a[1])*vy)/(l*l)))
        q=Point(a[0]+f*vx,a[1]+f*vy);dist=q.distance(p)
        if dist<=limit:hits.append((chain+f*l,dist))
        chain+=l
    groups=[]
    for h in hits:
        if not groups or h[0]-groups[-1][-1][0]>max(35,limit):groups.append([])
        groups[-1].append(h)
    return [{"chainage_m":round(d,2),"distance_m":round(dist,2)} for group in groups for d,dist in [min(group,key=lambda x:x[1])]]
def evaluate_occurrence(row,options,shapes):
    nearby=[]
    for c in options:
        p=Point(xy(c["coordinates"]))
        passages={d:nearby_passages(g,p) for d,g in shapes.items() if g.distance(p)<=120}
        if any(passages.values()):nearby.append({**c,"passages":passages})
    # Co-located representations of the same named place are retained as
    # separate objects, not falsely asserted to be unique boarding points.
    if not nearby:status="no_nearby_geographic_lead"
    elif len(nearby)==1:status="single_geographic_lead"
    else:status="multiple_geographic_leads"
    return {**row,"status":status,"candidates":nearby,"boarding_verified":False}
def main():
    p=argparse.ArgumentParser();p.add_argument("--geometry",type=Path,required=True);p.add_argument("--roads",type=Path,required=True);a=p.parse_args()
    geo=read_checked(a.geometry,GEOMETRY_SHA);raw=read_checked(a.roads,ROAD_SHA)
    shapes=defaultdict(dict);points=[]
    for f in geo["features"]:
        pr=f["properties"];rid=pr["route_id"];cs=f["geometry"]["coordinates"]
        assert pr["geometry_candidate"] and rid not in PARKED
        shapes[rid][pr["direction"]]=line(cs);points.extend(cs)
    rows=records()
    old={int(r["api_route_id"]):int(r["direction_1_stop_count"])+int(r["direction_2_stop_count"]) for r in csv.DictReader(open("research/api-route-inventory.csv",encoding="utf-8")) if int(r["api_route_id"]) not in PARKED}
    actual=Counter(r["route_id"] for r in rows)
    # Document current source changes rather than silently enforcing stale counts.
    print("MONTERIA_API_INVENTORY",json.dumps({"occurrences":len(rows),"unique_ids":len({r["api_stop_id"] for r in rows}),"directions":len({r["direction_id"] for r in rows}),"changes":[{"route_id":rid,"prior":n,"current":actual[rid]} for rid,n in old.items() if n!=actual[rid]]}),flush=True)
    bbox=(min(p[1] for p in points)-.003,min(p[0] for p in points)-.003,max(p[1] for p in points)+.003,max(p[0] for p in points)+.003)
    box="("+",".join(f"{v:.6f}" for v in bbox)+")"
    # Named geographic features, including named shops and schools, not only
    # bus stops. Include short/official names and brands for exact aliases.
    query='[out:json][timeout:180];('+''.join('nwr["'+k+'"]'+box+';' for k in ("name","official_name","short_name","alt_name","loc_name","brand"))+');out center;'
    named=query_overpass(query)
    landmarks=landmark_index([e for e in named["elements"] if "highway" not in e.get("tags",{}) or e["tags"]["highway"]=="bus_stop"])
    junctions=road_junctions(raw["elements"])
    reviewed=[];byid=defaultdict(list);route_stats=defaultdict(Counter)
    cache={}
    for row in rows:
        key=norm(row["name"])
        if key not in cache:cache[key]=candidates(row["name"],landmarks,junctions)
        opts,kind=cache[key]
        r=evaluate_occurrence(row,opts,shapes[row["route_id"]]);r["name_kind"]=kind
        reviewed.append(r);byid[r["api_stop_id"]].append(r);route_stats[r["route_id"]][r["status"]]+=1
    unique=[]
    for sid,rs in sorted(byid.items()):
        matched=[r for r in rs if r["candidates"]]
        common=set.intersection(*(set(c["osm_id"] for c in r["candidates"]) for r in rs)) if all(r["candidates"] for r in rs) else set()
        unique.append({"api_stop_id":sid,"names":sorted({r["name"] for r in rs}),"occurrences":len(rs),"routes":sorted({r["route_id"] for r in rs}),"occurrences_with_leads":len(matched),"common_osm_ids":sorted(common),"status":"single_common_geographic_lead" if len(common)==1 else "multiple_or_partial_leads" if matched else "unresolved"})
    summary={"occurrences":len(rows),"unique_api_ids":len(unique),"reused_ids":sum(u["occurrences"]>1 for u in unique),"name_kinds":dict(Counter(r["name_kind"] for r in reviewed)),"occurrence_status":dict(Counter(r["status"] for r in reviewed)),"unique_id_status":dict(Counter(u["status"] for u in unique)),"occurrences_with_single_common_lead":sum(u["occurrences"] for u in unique if u["status"]=="single_common_geographic_lead"),"named_osm_objects":len(named["elements"]),"verified_boarding_locations":0,"parked_route":17}
    out=Path("artifacts/api-landmark-review");out.mkdir(parents=True,exist_ok=True)
    (out/"report.json").write_text(json.dumps({"summary":summary,"routes":[{"route_id":k,**v} for k,v in sorted(route_stats.items())],"note":"Geographic leads only. API stop array order retained, directions not silently equated with KMZ directions. No boarding positions inferred."},indent=2,ensure_ascii=False))
    (out/"occurrences.json").write_text(json.dumps(reviewed,indent=2,ensure_ascii=False))
    (out/"unique-ids.json").write_text(json.dumps(unique,indent=2,ensure_ascii=False))
    # No raw third-party data is committed. Temporary review artifact only.
    print("MONTERIA_API_LANDMARK_SUMMARY",json.dumps(summary),flush=True)
    for rid,v in sorted(route_stats.items()):print("MONTERIA_API_LANDMARK_ROUTE",json.dumps({"route_id":rid,**v}),flush=True)
if __name__=="__main__":main()
