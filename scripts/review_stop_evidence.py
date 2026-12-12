"""Second-pass geographic evidence for the 17-route research network.

No landmark centroid, intersection or KMZ terminus is promoted to an actual
boarding location. Explicit endpoint/direction aliases are hypotheses, and
inconsistent ordered anchors veto street narrowing.
"""
import argparse,json,re,math
from collections import Counter,defaultdict
from pathlib import Path
from shapely.geometry import Point
from review_long_segments import xy,ll,line
from review_local_directions import read_checked,ROAD_SHA
from review_osm_stops import GEOMETRY_SHA
from review_api_stop_landmarks import norm,names,nearby_passages
from private_overpass import query_overpass

# Explicit expansions of abbreviations and distinctive names. A matching
# name remains a geographic candidate, not confirmation of identity/service.
ALIASES={
  4:["Universidad Pontificia Bolivariana","UPB","PEP UPB"],
  5:["Universidad de Córdoba","Universidad de Cordoba","Unicordoba","Unicord"],
  6:["Buenavista","Centro Comercial Buenavista","C C Buenavista"],
  7:["Homecenter","Homecenter Montería"],
  8:["Places","Places Mall","Centro Comercial Places","Places Centro Comercial"],
  9:["Sexta Avenida","Sexta Avenida Centro de Negocios"],
  10:["Clínica Montería","Clínica de Montería"],
  15:["Ara Costa de Oro","Costa de Oro"],
  17:["COLSAFA","Colegio Sagrada Familia","Colegio de la Sagrada Familia"],
  18:["Nuestro","Nuestro Montería","Centro Comercial Nuestro"],
  20:["Parque Lineal Cantaclaro","Parque Lineal de Cantaclaro"],
  23:["Colegio Militar Almirante Colón","Almirante Colón"],
  37:["CAI Ribera","CAI La Ribera"],
  40:["Aeropuerto Los Garzones","Aeropuerto Internacional Los Garzones","Los Garzones Airport"],
  44:["CAI Garzones","CAI Los Garzones"],
  45:["La Salle","Colegio La Salle"],
  46:["Glorieta Cantaclaro","Glorieta Canta Claro"],
  47:["Terminal de Transporte","Terminal de Transportes","Terminal de Transportes de Montería","Terminal de Transporte de Montería"],
  70:["Centro Logístico San Jerónimo","Centro Logistico San Jeronimo"],
  73:["Hospital San Jerónimo","Hospital San Jerónimo de Montería"],
  77:["Alamedas","Alamedas del Sinú","Centro Comercial Alamedas","Centro Comercial Alamedas del Sinú"],
  78:["Metro","Metro Cencosud"],81:["Suricentro","Centro Comercial Suricentro"],
  82:["Batallón Junín","Batallón de Infantería Junín","Batallón de Infantería No 33 Junín"],
  100:["Institución Educativa Juan XXIII","Colegio Juan XXIII"],
  104:["Coliseo Miguel Happy Lora","Miguel Happy Lora"],
  107:["Cancha de Softbol de Mocarí","Cancha de Sóftbol Mocarí"],
  110:["Universidad del Sinú","Unisinu"],114:["Villa Melisa","Villa Mellisa"],
  122:["Estadio de Softbol El Prado","Estadio de Sóftbol El Prado"],
  124:["Comfacor","Caja de Compensación Familiar de Córdoba"],
  141:["CAMU Edmundo López","ESE Vida Sinú Edmundo López"]
}
# Geographic endpoint aliases from KMZ labels and API endpoint audit.
# Never infer the unnamed or inconsistent endpoint of another rural route.
ENDPOINTS={(1,"A"):1,(1,"B"):28,(2,"A"):32,(2,"B"):4,(3,"A"):40,(3,"B"):47,
 (4,"B"):48,(6,"A"):4,(7,"B"):56,(8,"B"):57,(11,"B"):61,(12,"B"):66,
 (13,"A"):75,(13,"B"):93,(14,"A"):107,(14,"B"):111,(15,"A"):128,(15,"B"):112,
 (16,"A"):1,(16,"B"):139,(18,"B"):68}
EXTRA={(14,"B"):[98],(16,"B"):[146]}
DIRECTIONS={**{i:"A_to_B" for i in (1,3,5,8,14,16,22,24,25,28,30,32,36)},
 **{i:"B_to_A" for i in (2,4,6,7,13,15,21,23,26,27,29,31,35)}}
STREET=re.compile(r"\b(?:avenida\s+)?(calle|carrera|diagonal|transversal)\s*(\d+\s*[a-z]{0,2}(?:\s+(?:w|sur|este|bis))?)\b")
def street_keys(s):
    n=norm(s);keys={(a,b.replace(" ","")) for a,b in STREET.findall(n)}
    if "circunvalar" in n:keys.add(("avenida","circunvalar"))
    if n in ("avenida primera","av primera"):keys.add(("avenida","primera"))
    return keys
def canonical(s):
    s=norm(s)
    s=re.sub(r"^(?:centro comercial|institucion educativa|colegio|barrio|urbanizacion|pep)\s+","",s)
    s=re.sub(r"\b(?:monteria)\b$","",s).strip()
    return s
def alias_keys(sid,name):
    return {canonical(x) for x in [name]+ALIASES.get(sid,[]) if canonical(x)}-{"centro","terminal","hospital","clinica","parque","barrio","universidad"}
def alias_index(elements):
    by=defaultdict(list)
    for e in elements:
        t=e.get("tags",{});p=e if e.get("type")=="node" else e.get("center",{})
        if "lat" not in p or "lon" not in p or t.get("disused")=="yes" or t.get("abandoned")=="yes":continue
        if "highway" in t and t["highway"]!="bus_stop":continue
        obj={"osm_id":e["type"]+"/"+str(e["id"]),"name":t.get("name",t.get("brand","")),"coordinates":[p["lon"],p["lat"]],"position_basis":"node" if e["type"]=="node" else "object_center"}
        for n in {canonical(x) for x in names(t)}-{""}:by[n].append(obj)
    return by
def junction_index(elements):
    ns=defaultdict(set);ps={}
    for e in elements:
        t=e.get("tags",{})
        if e.get("type")!="way" or t.get("highway") in ("path","footway","steps","cycleway","construction","proposed"):continue
        keys=set()
        for name in names(t):keys.update(street_keys(name))
        if not keys or len(e.get("nodes",[]))!=len(e.get("geometry",[])):continue
        for n,p in zip(e["nodes"],e["geometry"]):
            if p and "lon" in p:ns[n].update(keys);ps[n]=[p["lon"],p["lat"]]
    result=defaultdict(list)
    for n,ks in ns.items():
        if len(ks)<2:continue
        for k in ks:result[k].append((n,ps[n]))
    return result
def street_passages(g,points):
    hits=[]
    for n,c in points:
        p=Point(xy(c));dist=g.distance(p)
        if dist<=20:
            # Preserve repeated passages of the same junction.
            for q in nearby_passages(g,p,20):hits.append((q["chainage_m"],q["distance_m"],n,c))
    groups=[]
    for x in sorted(hits,key=lambda x:x[0]):
        if not groups or x[0]-groups[-1][-1][0]>35:groups.append([])
        groups[-1].append(x)
    return [{"chainage_m":d,"distance_m":dist,"osm_node":n,"coordinates":c,"node_count":len(group)} for group in groups for d,dist,n,c in [min(group,key=lambda x:x[1])]]
def single_anchor(row,d):
    vals=[p["chainage_m"] for c in row["candidates"]+row["alias_leads"] for p in c.get("passages",{}).get(d,[]) if p["distance_m"]<=120]
    vals += [p["chainage_m"] for p in row["endpoint_leads"] if p["direction"]==d]
    if vals and max(vals)-min(vals)<=35:return (min(vals),max(vals))
    return None
def bound_streets(rs):
    d=DIRECTIONS.get(rs[0]["direction_id"])
    if not d:return "unassigned_direction",[]
    anchors=[(r["sequence"],a) for r in rs if (a:=single_anchor(r,d)) is not None]
    if any(x[0]>y[1]+35 for (_,x),(_,y) in zip(anchors,anchors[1:])):return "anchor_order_conflict",[]
    result=[]
    for r in rs:
        opts=r["street_leads"].get(d,[])
        if not opts:continue
        q=r["sequence"];prev=[(i,x) for i,x in anchors if i<q];nxt=[(i,x) for i,x in anchors if i>q]
        if not prev or not nxt:status="missing_bracket";c=[]
        else:
            c=[p for p in opts if prev[-1][1][1]<p["chainage_m"]<nxt[0][1][0]]
            status="unique_bracketed_junction" if len(c)==1 else "multiple_bracketed_junctions" if c else "no_bracketed_junction"
        result.append({"route_id":r["route_id"],"direction_id":r["direction_id"],"sequence":q,"api_stop_id":r["api_stop_id"],"status":status,"candidates":c,"previous_anchor_seq":prev[-1][0] if prev else None,"next_anchor_seq":nxt[0][0] if nxt else None})
    return "ordered" if len(anchors)>=2 else "insufficient_anchors",result

def main():
    p=argparse.ArgumentParser();p.add_argument("--prior",type=Path,required=True);p.add_argument("--geometry",type=Path,required=True);p.add_argument("--roads",type=Path,required=True);a=p.parse_args()
    geo=read_checked(a.geometry,GEOMETRY_SHA);raw=read_checked(a.roads,ROAD_SHA)
    rows=json.loads((a.prior/"occurrences.json").read_text())
    assert len(rows)==591 and len({r["api_stop_id"] for r in rows})==146
    shapes=defaultdict(dict);points=[]
    for f in geo["features"]:
        pr=f["properties"];cs=f["geometry"]["coordinates"];shapes[pr["route_id"]][pr["direction"]]=line(cs);points.extend(cs)
    endpoints=defaultdict(list)
    for (rid,side),sid in ENDPOINTS.items():
        g=shapes[rid]["A_to_B"];c=ll(g.interpolate(0 if side=="A" else g.length))
        for i in [sid]+EXTRA.get((rid,side),[]):endpoints[i].append({"source_route_id":rid,"side":side,"coordinates":c})
    bbox=(min(p[1] for p in points)-.003,min(p[0] for p in points)-.003,max(p[1] for p in points)+.003,max(p[0] for p in points)+.003)
    box="("+",".join(f"{v:.6f}" for v in bbox)+")"
    query='[out:json][timeout:180];('+''.join('nwr["'+k+'"]'+box+';' for k in ("name","official_name","short_name","alt_name","loc_name","brand"))+');out center;'
    named=query_overpass(query);idx=alias_index(named["elements"]);junctions=junction_index(raw["elements"])
    byid=defaultdict(list);bydir=defaultdict(list)
    for r in rows:
        sid=r["api_stop_id"];rid=r["route_id"];ds=shapes[rid];d=DIRECTIONS.get(r["direction_id"]);r["shape_direction_candidate"]=d
        r["alias_leads"]=[];r["endpoint_leads"]=[];r["street_leads"]={}
        original={c["osm_id"] for c in r["candidates"]};seen=set(original)
        if r["name_kind"]=="named_landmark":
            for k in sorted(alias_keys(sid,r["name"])):
                for c in idx.get(k,[]):
                    if c["osm_id"] in seen:continue
                    seen.add(c["osm_id"]);pt=Point(xy(c["coordinates"]))
                    passages={dr:nearby_passages(g,pt) for dr,g in ds.items() if g.distance(pt)<=120}
                    if any(passages.values()):r["alias_leads"].append({**c,"matched_key":k,"passages":passages})
        for e in endpoints[sid]:
            pt=Point(xy(e["coordinates"]))
            for dr,g in ds.items():
                if d and dr!=d:continue
                if g.distance(pt)<=120:
                    for q in nearby_passages(g,pt):r["endpoint_leads"].append({**e,"direction":dr,**q})
        ks=street_keys(r["name"])
        if len(ks)==1 and (re.fullmatch(r"(?:calle|carrera|diagonal|transversal)\s*\d+[a-z]*",norm(r["name"])) or ks=={("avenida","circunvalar")}):
            for dr,g in ds.items():
                if not d or dr==d:r["street_leads"][dr]=street_passages(g,junctions.get(next(iter(ks)),[]))
        byid[sid].append(r);bydir[r["direction_id"]].append(r)
    sequence=[];dir_stats=Counter()
    for did,rs in sorted(bydir.items()):
        status,result=bound_streets(sorted(rs,key=lambda r:r["sequence"]));dir_stats[status]+=1;sequence.extend(result)
    summary={"occurrences":len(rows),"unique_ids":len(byid),"new_alias_occurrences":sum(bool(r["alias_leads"]) and not r["candidates"] for r in rows),"occurrences_with_alias_leads":sum(bool(r["alias_leads"]) for r in rows),"ids_with_alias_leads":sum(any(r["alias_leads"] for r in rs) for rs in byid.values()),"occurrences_with_endpoint_leads":sum(bool(r["endpoint_leads"]) for r in rows),"occurrences_with_street_leads":sum(any(r["street_leads"].values()) for r in rows),"occurrences_with_any_named_or_endpoint_lead":sum(bool(r["candidates"] or r["alias_leads"] or r["endpoint_leads"]) for r in rows),"ids_with_any_named_or_endpoint_lead":sum(any(r["candidates"] or r["alias_leads"] or r["endpoint_leads"] for r in rs) for rs in byid.values()),"direction_order":dict(dir_stats),"sequence_status":dict(Counter(r["status"] for r in sequence)),"verified_boarding_locations":0}
    out=Path("artifacts/stop-evidence");out.mkdir(parents=True,exist_ok=True)
    (out/"report.json").write_text(json.dumps({"summary":summary,"note":"All candidates require boarding verification. Municipal PDF review separate."},indent=2))
    (out/"occurrences.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    (out/"sequence.json").write_text(json.dumps(sequence,indent=2))
    (out/"unique-ids.json").write_text(json.dumps([{"api_stop_id":sid,"name":rs[0]["name"],"occurrences":len(rs),"named_or_endpoint_leads":sum(bool(r["candidates"] or r["alias_leads"] or r["endpoint_leads"]) for r in rs),"alias_leads":sum(bool(r["alias_leads"]) for r in rs)} for sid,rs in sorted(byid.items(),key=lambda x:-len(x[1]))],ensure_ascii=False,indent=2))
    print("MONTERIA_STOP_EVIDENCE",json.dumps(summary),flush=True)
if __name__=="__main__":main()
