#!/usr/bin/env python3
"""Local-only Montería editor feed from reviewed inputs. No public release.
Input coordinates remain unchanged. Timing-point hypotheses and partial
coverage are explicit; no invented stops or continuous boarding.
"""
import argparse,csv,datetime as dt,hashlib,io,json,math,zipfile
from collections import defaultdict,Counter
from pathlib import Path
from pyproj import Transformer

GEOMETRY_SHA='09eed09a5ab5483afe0b358ab46b3a7da388927a9c0bc99bd4a92ea594ac7bc5'
INPUT_SHA={'stops':'22069305d489c2102d8b4a30dc02867eceb08a2c98d887157dcd79eec8c011a0','times':'13cc943046ae2890c0568121f316545e081dd3f2d438355ca3be26de36d7a5b9','schedule':'f4752e32b32dadca592b22386d04ea3d7f66156c9763e28d32d22346513cbbdb'}
V2_INPUT_SHA={**INPUT_SHA,'stops':'716c143b92f8fab7df4839f52e4668e9c3cfda237443dd587564782d206072f5','schedule':'541368a05b183340550764af88f8f1ca61d8782f7a2fccffe20151142c1cd72b'}
START=dt.date(2026,12,12);END=dt.date(2027,3,11)
# Fixed preview period only. If python-holidays is available, cross-check it.
HOLIDAYS={dt.date(2026,12,25),dt.date(2027,1,1),dt.date(2027,1,11)}
URBAN={1:(12,16),2:(5,8),5:(5,8),6:(6,9),13:(5,8),14:(7,10),15:(5,8),16:(7,10)}
ROUTES={1:('P1','Pradera','La Ceiba','Vereda Tropical'),2:('D1','Dorado','Poblado','PEP UPB'),3:('','Aeropuerto','Aeropuerto','Terminal'),4:('','Santa Lucía','41K4','Santa Lucía'),5:('P3','Panzenú','Mocarí','Araujo'),6:('','Rancho Grande','PEP UPB','El Portal'),7:('','KM30','41K4','KM30'),8:('','Aguas Vivas','41K4','Aguas Vivas'),9:('','Leticia','41K4','El Tronco'),10:('','Sabanal','36K3','El Campano'),11:('','Caño Viejo','41K4','Palotal'),12:('','Carrizal','41K4','Carrizal'),13:('S1','Santander','Urb. Comfacor','El Privilegio'),14:('T2','Tambo','Mocarí','Tambo'),15:('M1','Mogambo','Aguas Negras','Araujo'),16:('','6 de Marzo','La Ceiba','6 de Marzo'),18:('','KM15','27K4','KM15')}
FIELDS={'agency':['agency_id','agency_name','agency_url','agency_timezone','agency_lang'],'stops':['stop_id','stop_name','stop_lat','stop_lon'],'routes':['route_id','agency_id','route_short_name','route_long_name','route_type','continuous_pickup','continuous_drop_off'],'trips':['route_id','service_id','trip_id','trip_headsign','direction_id','shape_id'],'stop_times':['trip_id','arrival_time','departure_time','stop_id','stop_sequence','shape_dist_traveled','timepoint'],'shapes':['shape_id','shape_pt_lat','shape_pt_lon','shape_pt_sequence','shape_dist_traveled'],'calendar':['service_id','monday','tuesday','wednesday','thursday','friday','saturday','sunday','start_date','end_date'],'calendar_dates':['service_id','date','exception_type'],'frequencies':['trip_id','start_time','end_time','headway_secs','exact_times'],'feed_info':['feed_publisher_name','feed_publisher_url','feed_lang','feed_start_date','feed_end_date','feed_version']}
T=Transformer.from_crs(4326,32618,always_xy=True)
def read_csv(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def checked(p,key,pins=INPUT_SHA):
    b=p.read_bytes()
    if hashlib.sha256(b).hexdigest()!=pins[key]:raise ValueError('Unexpected '+key+' input')
    return b
def sec(t):
    h,m,s=map(int,t.split(':'));return h*3600+m*60+s
def clock(t):
    t=int(t);return f'{t//3600:02d}:{t//60%60:02d}:{t%60:02d}'
def model_at(parts,d):
    if not 0<=d<=parts[-1]['to_m']+.02:raise ValueError('Chainage outside timing profile')
    return sum(float(p['model_seconds'])*max(0,min(1,(d-p['from_m'])/(p['to_m']-p['from_m']))) for p in parts)
def offsets(rows,parts,dwell):
    out=[]
    for i,r in enumerate(rows):
        a=math.ceil(model_at(parts,float(r['chainage_m']))-1e-8)+max(0,i-1)*dwell
        if out:a=max(a,out[-1][1]+1)
        b=a+(dwell if 0<i<len(rows)-1 else 0);out.append((a,b))
    return out
def main():
    ap=argparse.ArgumentParser()
    for k in ('geometry','stops','times','schedule','out'):ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--revision',type=int,choices=(1,2),default=1)
    a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    pins=V2_INPUT_SHA if a.revision==2 else INPUT_SHA
    for k in pins:checked(getattr(a,k),k,pins)
    with zipfile.ZipFile(a.geometry) as z:raw=z.read('review.geojson')
    if hashlib.sha256(raw).hexdigest()!=GEOMETRY_SHA:raise ValueError('Unexpected reviewed geometry')
    geo={(int(f['properties']['route_id']),f['properties']['direction']):f['geometry']['coordinates'] for f in json.loads(raw)['features'] if f['properties']['geometry_candidate']}
    times=json.loads(a.times.read_bytes());assert times['geometry_sha256']==GEOMETRY_SHA
    profiles={(r['route_id'],r['direction']):r['parts'] for r in times['directions']};assert set(geo)==set(profiles) and len(geo)==34
    bydir=defaultdict(list);source=read_csv(a.stops);assert len(source)==(800 if a.revision==2 else 795)
    for r in source:bydir[int(r['route_id']),r['direction']].append(r)
    assert set(bydir)==set(geo)
    for k,rs in bydir.items():
        rs.sort(key=lambda r:float(r['chainage_m']));assert len(rs)>=2 and len({r['source_stop_id'] for r in rs})==len(rs)
        assert all(float(r['distance_m'])<=20 and float(r['heading_dot'])>=.85 and float(r['signed_offset_m'])<=3 for r in rs)
        assert all(float(x['chainage_m'])<float(y['chainage_m']) for x,y in zip(rs,rs[1:]))
    sched=read_csv(a.schedule);assert len(sched)==258
    try:
        import holidays
        cal=holidays.country_holidays('CO',years=[2026,2027]);assert {d for d in cal if START<=d<=END}==HOLIDAYS
        holiday_basis='python-holidays checked'
    except ImportError:holiday_basis='fixed preview-period dates; python-holidays unavailable locally'
    service={'weekday':(1,1,1,1,1,0,0),'sat':(0,0,0,0,0,1,0),'sunholiday':(0,0,0,0,0,0,1),'mon_sat':(1,1,1,1,1,1,0),'weekend':(0,0,0,0,0,1,1)}
    jobs=defaultdict(list);held=[];intermediate=[]
    for rid,(peak,off) in URBAN.items():
        for d in ('A_to_B','B_to_A'):
            jobs[rid,d].append(('weekday','freq',[(5*3600,6*3600,off*60),(6*3600,9*3600,peak*60),(9*3600,16*3600,off*60),(16*3600,19*3600,peak*60),(19*3600,21*3600,off*60)]))
            jobs[rid,d].append(('weekend','freq',[(5*3600,21*3600,off*60)]))
    for d,lo,hi in [('A_to_B',6*3600,18*3600),('B_to_A',7*3600,17*3600+1800)]:jobs[3,d].append(('weekday','freq',[(lo,hi,3600)]))
    for r in sched:
        if r['point_status']=='intermediate_candidate':intermediate.append(r);continue
        allowed={'endpoint_label_match'} | ({'editor_endpoint_hypothesis_v2'} if a.revision==2 else set())
        if r['point_status'] not in allowed:held.append(r);continue
        sid='sunholiday' if r['source_day_label']=='Festivos' else 'weekday' if r['source_day_label']=='Hábil' else 'mon_sat'
        jobs[int(r['route_id']),r['direction_hypothesis']].append((sid,'exact',sec(r['time'])))
    assert len(held)==(8 if a.revision==2 else 48) and len(intermediate)==7
    data={k:[] for k in FIELDS};url='https://github.com/ColombiaTransit/gtfs-monteria'
    data['agency']=[dict(agency_id='editor',agency_name='Montería - modelo de revisión',agency_url=url,agency_timezone='America/Bogota',agency_lang='es')]
    data['feed_info']=[dict(feed_publisher_name='ColombiaTransit - revisión local',feed_publisher_url=url,feed_lang='es',feed_start_date=START.strftime('%Y%m%d'),feed_end_date=END.strftime('%Y%m%d'),feed_version=f'editor-20261212-alpha{a.revision}-local')]
    used_routes=set();used_services=set();stopmap={};qa=[];exact=0;freq=0;coverage=[]
    for (rid,d),cs in sorted(geo.items()):
        rs=bydir[rid,d];parts=profiles[rid,d];length=parts[-1]['to_m'];start=float(rs[0]['chainage_m']);end=float(rs[-1]['chainage_m']);gaps=[start,length-end]+[float(y['chainage_m'])-float(x['chainage_m']) for x,y in zip(rs,rs[1:])]
        coverage.append(dict(route_id=rid,direction=d,visits=len(rs),included=bool(jobs[rid,d]),first_gap_m=round(start,2),last_gap_m=round(length-end,2),largest_gap_m=round(max(gaps),2)))
        if not jobs[rid,d]:continue
        used_routes.add(rid);shape=f'r{rid}_{d}';off=offsets(rs,parts,15);xy_prev=None;chain=0;seq=0
        for lon,lat in cs:
            xy=T.transform(lon,lat)
            if xy_prev is not None:
                delta=math.dist(xy,xy_prev)
                if delta<.001:continue
                chain+=delta
            xy_prev=xy;seq+=1;data['shapes'].append(dict(shape_id=shape,shape_pt_lat=lat,shape_pt_lon=lon,shape_pt_sequence=seq,shape_dist_traveled=round(chain,3)))
        assert abs(chain-length)<.1
        for r in rs:
            st='s'+r['source_stop_id'];s=dict(stop_id=st,stop_name=r['stop_name'],stop_lat=r['stop_lat'],stop_lon=r['stop_lon'])
            if st in stopmap:assert stopmap[st]==s
            stopmap[st]=s
        for n,(service_id,kind,v) in enumerate(jobs[rid,d],1):
            used_services.add(service_id);tid=f'{shape}_{service_id}_{n}';origin=v[0][0] if kind=='freq' else v
            data['trips'].append(dict(route_id=f'r{rid}',service_id=service_id,trip_id=tid,trip_headsign=ROUTES[rid][3 if d=='A_to_B' else 2],direction_id=0 if d=='A_to_B' else 1,shape_id=shape))
            for i,(r,(arr,dep)) in enumerate(zip(rs,off),1):data['stop_times'].append(dict(trip_id=tid,arrival_time=clock(origin+arr),departure_time=clock(origin+dep),stop_id='s'+r['source_stop_id'],stop_sequence=i,shape_dist_traveled=r['chainage_m'],timepoint=0))
            if kind=='freq':
                freq+=1
                for lo,hi,head in v:data['frequencies'].append(dict(trip_id=tid,start_time=clock(lo+off[0][1]),end_time=clock(hi+off[0][1]),headway_secs=head,exact_times=0))
            else:exact+=1
        qa.append(dict(route_id=rid,direction=d,modeled_full_running_seconds=round(sum(p['model_seconds'] for p in parts),3),first_stop_offset_seconds=off[0][1],last_stop_offset_seconds=off[-1][0],intermediate_dwell_seconds=15,estimated_intervals=sum(not p['graphhopper_accepted'] for p in parts)))
    data['stops']=list(stopmap.values())
    for rid in sorted(used_routes):code,name,_,_=ROUTES[rid];data['routes'].append(dict(route_id=f'r{rid}',agency_id='editor',route_short_name=code,route_long_name=name,route_type=3,continuous_pickup=1,continuous_drop_off=1))
    for sid in sorted(used_services):
        days=service[sid];data['calendar'].append(dict(service_id=sid,**dict(zip(FIELDS['calendar'][1:8],days)),start_date=START.strftime('%Y%m%d'),end_date=END.strftime('%Y%m%d')))
        for day in sorted(HOLIDAYS):
            active=bool(days[day.weekday()]);wanted=sid in ('sunholiday','weekend')
            if active!=wanted:data['calendar_dates'].append(dict(service_id=sid,date=day.strftime('%Y%m%d'),exception_type=1 if wanted else 2))
    # Structural and semantic checks for local preview, not canonical validator.
    routeids={r['route_id'] for r in data['routes']};tripids={r['trip_id'] for r in data['trips']};shapeids={r['shape_id'] for r in data['shapes']};st={r['stop_id'] for r in data['stops']}
    assert len(tripids)==len(data['trips']) and all(r['route_id'] in routeids and r['service_id'] in used_services and r['shape_id'] in shapeids for r in data['trips'])
    trows=defaultdict(list);frows=defaultdict(list)
    for r in data['stop_times']:assert r['stop_id'] in st and r['trip_id'] in tripids;trows[r['trip_id']].append(r)
    for tid,rs in trows.items():
        assert len(rs)>=2 and len({r['stop_id'] for r in rs})==len(rs)
        assert all(sec(r['arrival_time'])<=sec(r['departure_time']) for r in rs)
        assert all(sec(x['departure_time'])<sec(y['arrival_time']) and float(x['shape_dist_traveled'])<float(y['shape_dist_traveled']) for x,y in zip(rs,rs[1:]))
    for r in data['frequencies']:assert r['trip_id'] in tripids and sec(r['start_time'])<sec(r['end_time']) and r['headway_secs']>0;frows[r['trip_id']].append(r)
    for tid,rs in frows.items():assert sec(rs[0]['start_time'])==sec(trows[tid][0]['departure_time']) and all(sec(x['end_time'])<=sec(y['start_time']) for x,y in zip(rs,rs[1:]))
    assert len(used_routes)==16 and len(qa)==(31 if a.revision==2 else 29) and exact==(243 if a.revision==2 else 203) and freq==34
    target=a.out/'gtfs-monteria-editor-preview.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        for k,fields in FIELDS.items():
            buf=io.StringIO(newline='');w=csv.DictWriter(buf,fieldnames=fields,lineterminator='\n');w.writeheader();w.writerows(data[k]);z.writestr(k+'.txt',buf.getvalue().encode('utf-8'))
    with zipfile.ZipFile(target) as z:assert z.testzip() is None
    summary=dict(routes=len(used_routes),directions=len(qa),stops=len(stopmap),visits=sum(r['visits'] for r in coverage if r['included']),exact_departure_candidates=exact,frequency_templates=freq,frequency_rows=len(data['frequencies']),trips=len(data['trips']),stop_times=len(data['stop_times']),shape_points=len(data['shapes']),held_departure_candidates=len(held),held_intermediate_times=len(intermediate),omitted_directions=[r for r in coverage if not r['included']],calendar_start=str(START),calendar_end=str(END),holiday_basis=holiday_basis,holidays=[str(d) for d in sorted(HOLIDAYS)],local_checks='passed',canonical_validator='not run',public_release=False)
    report=dict(summary=summary,revision=a.revision,inputs=pins,geometry_sha256=GEOMETRY_SHA,coverage=coverage,timing=qa,assumptions=['historical urban frequencies; airport weekdays only approximate hourly','2024 departure candidates only for endpoint-label hypotheses; no actual timing-point verification', 'revision 2 adds Carrizal 41K4 and KM15 Parque/27K4 as editor-only location hypotheses, plus five source stop terminal candidates' if a.revision==2 else 'revision 1 baseline','15 s intermediate dwell, no terminal dwell','no continuous pickup/dropoff or fares','unverified operator; virtual editor agency','partial stop coverage; full geometry origin used to offset first mapped stop','no reuse rights established; local editor review only'])
    (a.out/'editor-preview-report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    for name,rows in [('held-timetable-records',held+intermediate),('direction-coverage',coverage)]:
        with (a.out/(name+'.csv')).open('w',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
