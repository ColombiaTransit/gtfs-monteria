#!/usr/bin/env python3
"""Map user-supplied GTFS stop patterns to reviewed Monteria geometry.

Research candidates only. Preserve source positions; do not redistribute inputs.
Usage: python scripts/map_uploaded_stops.py INPUT.zip REVIEW.zip OUTPUT_DIR
Dependencies: numpy pandas shapely pyproj
"""
import argparse, csv, hashlib, json, math, zipfile
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
import pandas as pd
from pyproj import Transformer
from shapely.geometry import LineString, Point

ROUTES = {1:'37244009',2:'37244005',3:'37243999',4:'37244015',5:'37244011',6:'37244012',7:'37244018',8:'37244000',9:'37244007',10:'37244014',11:'37244004',12:'37244003',13:'37244013',14:'37244016',15:'37244008',16:'37243998',18:'37244017'}
# Based on coordinate overlap, endpoint distances and progression along the
# reviewed geometry, not the legacy headsign text. Sabanal is a single loop.
PAIRS={1:('8669413','8669443'),2:('8669412','8669416'),3:('8669403','8669405'),4:('8669426','8669424'),5:('8669408','8669409'),6:('8669431','8669432'),7:('8669407','8669406'),8:('8669434','8669433'),9:('8669427','8669425'),11:('8669442','8669441'),12:('8669439','8669440'),13:('8669420','8669419'),14:('8669411','8669410'),15:('8669417','8669418'),16:('8669429','8669430'),18:('8669423','8669422')}
T=Transformer.from_crs(4326,32618,always_xy=True)
BACK=Transformer.from_crs(32618,4326,always_xy=True)

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def line(coords):
    g=LineString([T.transform(float(x),float(y)) for x,y in coords])
    if not g.is_valid or g.length<=0:raise ValueError('Invalid geometry')
    return g
def tangent(g,d,delta=12):
    a=g.interpolate(max(0,d-delta));b=g.interpolate(min(g.length,d+delta))
    v=np.array([b.x-a.x,b.y-a.y]);n=np.linalg.norm(v)
    return v/n if n>1e-8 else None

class Index:
    def __init__(self,g):
        self.g=g;cs=np.asarray(g.coords);self.a=cs[:-1];self.v=np.diff(cs,axis=0);self.len=np.linalg.norm(self.v,axis=1);self.chain=np.r_[0,np.cumsum(self.len)];self.den=np.maximum(self.len**2,1e-12)
    def candidates(self,p,radius,heading=None):
        w=np.asarray(p)-self.a;f=np.clip(np.sum(w*self.v,axis=1)/self.den,0,1);q=self.a+f[:,None]*self.v;dist=np.linalg.norm(np.asarray(p)-q,axis=1);ds=self.chain[:-1]+f*self.len
        hits=[]
        for i in np.where((dist<=radius)&(self.len>.001))[0]:
            v=tangent(self.g,float(ds[i]))
            if v is None:continue
            dot=float(np.dot(v,heading)) if heading is not None else 1.
            if dot<.65:continue
            offset=np.asarray(p)-q[i];side=float(v[0]*offset[1]-v[1]*offset[0]);lon,lat=BACK.transform(*q[i]);hits.append({'chainage':float(ds[i]),'distance':float(dist[i]),'dot':dot,'offset':side,'projected_lon':lon,'projected_lat':lat})
        groups=[]
        for x in hits:
            if not groups or x['chainage']-groups[-1][-1]['chainage']>35:groups.append([])
            groups[-1].append(x)
        return [min(gr,key=lambda x:(x['distance']+5*(1-x['dot']),x['chainage'])) for gr in groups]

def ordered(options):
    """Maximum number of monotone matches, then minimum distance/angle cost.

    O(number of candidates squared); stop patterns are small. Can skip points.
    Does not force unmatched points onto a shape or reverse the source order.
    """
    nodes=[];scores=[];prev=[]
    for i,opts in enumerate(options):
        for o in opts:
            cost=o['distance']+5*(1-o['dot']);best=(1,-cost);parent=-1
            for j,(k,p) in enumerate(nodes):
                if k<i and p['chainage']<=o['chainage']+.01:
                    s=(scores[j][0]+1,scores[j][1]-cost)
                    if s>best:best=s;parent=j
            nodes.append((i,o));scores.append(best);prev.append(parent)
    result={}
    if nodes:
        k=max(range(len(nodes)),key=lambda i:scores[i])
        while k>=0:
            i,p=nodes[k];result[i]=p;k=prev[k]
    return result

def ambiguous(i,p,options,selected):
    prev=max((j for j in selected if j<i),default=None);nxt=min((j for j in selected if j>i),default=None)
    lo=selected[prev]['chainage'] if prev is not None else -1;hi=selected[nxt]['chainage'] if nxt is not None else float('inf')
    return any(abs(q['chainage']-p['chainage'])>35 and lo-.01<=q['chainage']<=hi+.01 and q['distance']<=p['distance']+5 and q['dot']>=p['dot']-.15 for q in options[i])

def evaluate_shape(a,b):
    ps=[a.interpolate(x) for x in np.linspace(0,a.length,max(2,int(a.length/25)+1))]
    ds=np.array([b.distance(x) for x in ps]);chain=np.array([b.project(x) for x in ps]);mask=ds<=50;cc=chain[mask];steps=np.diff(cc)
    return {'source_length_km':round(a.length/1000,3),'reviewed_length_km':round(b.length/1000,3),'source_within_50m_pct':round(100*float(mask.mean()),1),'progress_m':round(float(cc[-1]-cc[0]),1) if len(cc)>1 else 0,'backward_m':round(float(-steps[steps<-10].sum()),1),'start_distance_m':round(a.interpolate(0).distance(b.interpolate(0)),1),'end_distance_m':round(a.interpolate(a.length).distance(b.interpolate(b.length)),1)}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('source',type=Path);ap.add_argument('review',type=Path);ap.add_argument('out',type=Path);args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(args.source) as z:
        data={k:pd.read_csv(z.open(k+'.txt'),dtype=str,keep_default_na=False) for k in ('stops','routes','trips','stop_times','shapes','agency')}
    with zipfile.ZipFile(args.review) as z:
        raw=z.read('review.geojson')
    if hashlib.sha256(raw).hexdigest()!='09eed09a5ab5483afe0b358ab46b3a7da388927a9c0bc99bd4a92ea594ac7bc5':
        raise ValueError('Unexpected reviewed geometry snapshot')
    geo=json.loads(raw)
    target={(int(f['properties']['route_id']),f['properties']['direction']):Index(line(f['geometry']['coordinates'])) for f in geo['features'] if f['properties']['geometry_candidate']}
    assert len(target)==34 and set(r for r,d in target)==set(ROUTES)
    orig={k:Index(line(v.sort_values('shape_pt_sequence',key=lambda s:s.astype(int))[['shape_pt_lon','shape_pt_lat']].values)) for k,v in data['shapes'].groupby('shape_id')}
    stopdict=data['stops'].set_index('stop_id').to_dict('index');rnames=data['routes'].set_index('route_id').route_long_name.to_dict()
    seqs=data['stop_times'].sort_values('stop_sequence',key=lambda s:s.astype(int)).groupby('trip_id').stop_id.agg(tuple)
    patterns=defaultdict(list)
    for r in data['trips'].itertuples():patterns[(r.route_id,r.shape_id,seqs[r.trip_id])].append(r.trip_id)
    mapped=[];alignment=[];excluded=[];ridmap={s:r for r,s in ROUTES.items()}
    for (src,sid,stops),trips in sorted(patterns.items()):
        if src not in ridmap:
            excluded.append({'source_route_id':src,'route_name':rnames[src],'shape_id':sid,'visits':len(stops),'trip_count':len(trips),'reason':'no_reviewed_geometry'});continue
        rid=ridmap[src];old=orig[sid];pcoords=[T.transform(float(stopdict[s]['stop_lon']),float(stopdict[s]['stop_lat'])) for s in stops];sopts=[old.candidates(p,40) for p in pcoords];sel=ordered(sopts)
        direction=None
        if rid!=10:
            direction=('A_to_B','B_to_A')[PAIRS[rid].index(sid)]
            a=evaluate_shape(old.g,target[rid,direction].g);opposite='B_to_A' if direction=='A_to_B' else 'A_to_B';opp=evaluate_shape(old.g,target[rid,opposite].g)
            assert a['progress_m']>0 and opp['progress_m']<0, (rid,sid,a,opp)
            alignment.append({'route_id':rid,'source_shape_id':sid,'direction':direction,'source_visits':len(stops),**a,'alignment_status':'partial_variant_review' if a['source_within_50m_pct']<90 or max(a['start_distance_m'],a['end_distance_m'])>500 else 'same_corridor_candidate'})
            inds={direction:list(range(len(stops)))}
        else:
            # Loop source is not equivalent to either reviewed direction.
            # Both resulting segments remain review-only.
            terminal=target[rid,'A_to_B'].g.interpolate(0)
            ds=np.linspace(old.g.length*.25,old.g.length*.75,1001);split=float(min(ds,key=lambda c:old.g.interpolate(c).distance(terminal)))
            # Test every single split of the ordered pattern. Prefer the
            # greatest number of locally aligned, monotone matches, then
            # smallest geometry cost, then proximity to the terminal lead.
            loopopts={}
            for dr in ('B_to_A','A_to_B'):
                loopopts[dr]=[target[rid,dr].candidates(pcoords[i],30,tangent(old.g,sel[i]['chainage'])) if i in sel and not ambiguous(i,sel[i],sopts,sel) else [] for i in range(len(stops))]
            def score(k):
                b=ordered(loopopts['B_to_A'][:k]);a=ordered(loopopts['A_to_B'][k:]);ps=list(b.values())+list(a.values())
                cost=sum(x['distance']+5*(1-x['dot']) for x in ps)
                mid=(sel[k-1]['chainage']+sel[k]['chainage'])/2 if k-1 in sel and k in sel else float('inf')
                return (len(ps),-cost,-abs(mid-split))
            k=max(range(1,len(stops)),key=score)
            inds={'B_to_A':list(range(k)),'A_to_B':list(range(k,len(stops)))}
            alignment.append({'route_id':rid,'source_shape_id':sid,'direction':'loop_review','source_visits':len(stops),'source_length_km':round(old.g.length/1000,3),'split_source_chainage_m':round(split,1),'split_terminal_distance_m':round(old.g.interpolate(split).distance(terminal),1),'split_after_source_sequence':k,'alignment_status':'loop_variant_review'})
        used=set()
        for dr,indices in inds.items():
            used.update(indices);g=target[rid,dr];opts=[]
            for i in indices:
                h=tangent(old.g,sel[i]['chainage']) if i in sel and not ambiguous(i,sel[i],sopts,sel) else None
                opts.append(g.candidates(pcoords[i],30,h) if h is not None else [])
            choose=ordered(opts)
            for j,i in enumerate(indices):
                st=stops[i];s=stopdict[st];p=choose.get(j);source_p=sel.get(i);point=Point(pcoords[i]);nearest=g.g.distance(point)
                if source_p is None:status='source_order_or_distance_review'
                elif ambiguous(i,source_p,sopts,sel):status='source_repeated_passage_review'
                elif p is None:status='outside_30m' if nearest>30 else 'direction_or_order_review'
                elif ambiguous(j,p,opts,choose):status='repeated_passage_review'
                elif rid==10:status='sabanal_loop_review'
                elif p['distance']>20:status='distance_20_to_30m_review'
                elif p['dot']<.85:status='heading_review'
                elif p['offset']>3:status='left_side_review'
                elif min(p['chainage'],g.g.length-p['chainage'])<15:status='terminal_review'
                else:status='mapped_candidate'
                row={'route_id':rid,'direction':dr,'source_route_id':src,'source_route_name':rnames[src],'source_shape_id':sid,'source_sequence':i+1,'source_stop_id':st,'stop_name':s['stop_name'],'stop_lon':float(s['stop_lon']),'stop_lat':float(s['stop_lat']),'nearest_shape_distance_m':round(nearest,2),'source_chainage_m':round(source_p['chainage'],2) if source_p else None,'source_stop_distance_m':round(source_p['distance'],2) if source_p else None,'status':status,'boarding_verified':False}
                if p:row.update(chainage_m=round(p['chainage'],2),distance_m=round(p['distance'],2),heading_dot=round(p['dot'],3),signed_offset_m=round(p['offset'],2),projected_lon=round(p['projected_lon'],8),projected_lat=round(p['projected_lat'],8))
                mapped.append(row)
        for i in set(range(len(stops)))-used:
            s=stopdict[stops[i]];mapped.append({'route_id':rid,'direction':'unassigned','source_route_id':src,'source_route_name':rnames[src],'source_shape_id':sid,'source_sequence':i+1,'source_stop_id':stops[i],'stop_name':s['stop_name'],'stop_lon':float(s['stop_lon']),'stop_lat':float(s['stop_lat']),'status':'source_order_or_distance_review','boarding_verified':False})
    assert len(mapped)==sum(len(key[2]) for key in patterns if key[0] in ridmap)
    mapped.sort(key=lambda r:(r['route_id'],r['direction'],r['source_shape_id'],r['source_sequence']))
    accepted=[r for r in mapped if r['status']=='mapped_candidate'];bydir=defaultdict(list)
    keys=set();last={}
    for r in accepted:
        k=(r['route_id'],r['direction'],r['source_stop_id']);d=k[:2]
        assert k not in keys and r['chainage_m']>=last.get(d,-1)-.01
        assert r['distance_m']<=20 and r['heading_dot']>=.85 and r['signed_offset_m']<=3
        assert r['stop_lon']==float(stopdict[r['source_stop_id']]['stop_lon']) and r['stop_lat']==float(stopdict[r['source_stop_id']]['stop_lat'])
        keys.add(k);last[d]=r['chainage_m']
    for r in mapped:bydir[r['route_id'],r['direction']].append(r)
    stats=[]
    for (rid,dr),rs in sorted(bydir.items()):
        ok=[r for r in rs if r['status']=='mapped_candidate'];length=target[rid,dr].g.length if (rid,dr) in target else None
        stats.append({'route_id':rid,'direction':dr,'source_route_name':rs[0]['source_route_name'],'source_visits':len(rs),'mapped_candidates':len(ok),'other_review':len(rs)-len(ok),'first_candidate_chainage_m':min((r['chainage_m'] for r in ok),default=None),'last_candidate_chainage_m':max((r['chainage_m'] for r in ok),default=None),'shape_length_m':round(length,1) if length else None,'status_counts':json.dumps(dict(Counter(r['status'] for r in rs)),ensure_ascii=False)})
    for filename,rows in [('all-stop-passages.csv',mapped),('mapped-stop-candidates.csv',accepted),('route-direction-summary.csv',stats),('shape-alignment.csv',alignment),('excluded-patterns.csv',excluded)]:
        pd.DataFrame(rows).to_csv(args.out/filename,index=False)
    features=[]
    for r in mapped:
        features.append({'type':'Feature','properties':{k:v for k,v in r.items() if k not in ('stop_lon','stop_lat')},'geometry':{'type':'Point','coordinates':[r['stop_lon'],r['stop_lat']]}})
    (args.out/'stop-passages.geojson').write_text(json.dumps({'type':'FeatureCollection','features':features},ensure_ascii=False))
    (args.out/'reviewed-route-shapes.geojson').write_text(json.dumps(geo,ensure_ascii=False))
    summary={'source_sha256':sha(args.source),'geometry_zip_sha256':sha(args.review),'source_agency':data['agency'].iloc[0].to_dict(),'source_routes':len(data['routes']),'source_stops':len(data['stops']),'source_trips':len(data['trips']),'source_stop_times':len(data['stop_times']),'source_patterns':len(patterns),'matched_route_ids':len(ridmap),'mapped_pattern_visits':len(mapped),'unique_source_stop_ids_in_scope':len({r['source_stop_id'] for r in mapped}),'candidate_visits':len(accepted),'unique_candidate_stop_ids':len({r['source_stop_id'] for r in accepted}),'directions_with_two_candidates':sum(s['mapped_candidates']>=2 for s in stats),'status_counts':dict(Counter(r['status'] for r in mapped)),'excluded_routes':sorted({x['route_name'] for x in excluded}),'excluded_visits':sum(x['visits'] for x in excluded),'verified_boarding_locations':0,'validation':{'source_coordinates_preserved':True,'ordered_candidate_chainages':True,'candidate_thresholds_pass':True,'duplicate_candidate_ids_within_direction':0},'candidate_distance_median_m':round(float(np.median([r['distance_m'] for r in accepted])),2)}
    (args.out/'report.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2));print(json.dumps(summary,ensure_ascii=False,indent=2));print(pd.DataFrame(stats).drop(columns=['status_counts']).to_string(index=False))
if __name__=='__main__':main()
