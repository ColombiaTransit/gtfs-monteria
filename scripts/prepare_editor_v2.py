"""Prepare local editor v2 inputs from pinned review CSVs; no redistribution."""
import argparse,csv,hashlib
from pathlib import Path
from collections import Counter
from build_editor_feed import INPUT_SHA,V2_INPUT_SHA

REVIEW_SHA='b9ec0f9d084032817c0e79bafe3b8028e3a9b5a2008b4f859023b96eda6b059f'
TIMING_HYPOTHESES={
    ('12','A_to_B','41K4','urban_timing_point_review'),
    ('18','A_to_B','Parque','Parque_vs_27K4_unresolved'),
}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        r=csv.DictReader(f);return r.fieldnames,list(r)
def key(r):return r['route_id'],r['direction'],r['source_stop_id']
def main():
    a=argparse.ArgumentParser()
    for k in ('stops','review','schedule','out'):a.add_argument('--'+k,type=Path,required=True)
    p=a.parse_args()
    for path,sha in ((p.stops,INPUT_SHA['stops']),(p.review,REVIEW_SHA),(p.schedule,INPUT_SHA['schedule'])):
        if digest(path)!=sha:raise ValueError('Unexpected input '+path.name)
    fields,rows=load(p.stops);_,review=load(p.review);known={key(r) for r in rows}
    additions=[r for r in review if r['status']=='terminal_review']
    assert len(additions)==5
    for r in additions:
        assert float(r['distance_m'])<=20 and float(r['heading_dot'])>=.85 and float(r['signed_offset_m'])<=3
        assert key(r) not in known
        known.add(key(r));r.update(status='terminal_candidate',evidence='source_pattern_terminal_projection_review')
    rows+=additions;rows.sort(key=lambda r:(int(r['route_id']),r['direction'],float(r['chainage_m'])))
    assert len(rows)==800 and len({r['source_stop_id'] for r in rows})==382
    p.out.mkdir(parents=True,exist_ok=True)
    with (p.out/'stops-v2.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(rows)
    fields,ss=load(p.schedule);counts=Counter()
    for r in ss:
        if tuple(r[k] for k in ('route_id','direction_hypothesis','timing_point','point_status')) in TIMING_HYPOTHESES:
            counts[r['route_id']]+=1;r['point_status']='editor_endpoint_hypothesis_v2'
    assert counts=={'12':11,'18':29}
    with (p.out/'schedule-v2.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(ss)
    for k,name in [('stops','stops-v2.csv'),('schedule','schedule-v2.csv')]:
        assert digest(p.out/name)==V2_INPUT_SHA[k],name
    print('Editor v2: 800 candidate visits, 382 distinct source stop IDs, 40 additional departure candidates.')
if __name__=='__main__':main()
