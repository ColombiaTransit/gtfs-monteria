"""Complete a *modeled* timing profile without promoting rejected GH intervals.

Usage: python scripts/complete_modeled_times.py --prior report.json --out artifacts/modeled-times
All accepted GraphHopper intervals are unchanged. Only the pinned twelve
unresolved intervals receive a conservative neighboring-speed estimate.
The original QA result is preserved separately. Not observed travel times.
"""
import argparse,csv,hashlib,json,math
from pathlib import Path
from collections import Counter
PRIOR_SHA="d2c4e6eccd387581a81b7dd96a21fe7a45f64fd2bbe416bb739244ae7de76162"
CAP_KMH=30
def neighbor_estimate(parts,i):
    p=parts[i];length=p["to_m"]-p["from_m"]
    if p["accepted"] or not 0<length<=125:raise ValueError("Not a short unresolved timing interval")
    neighbors=[]
    for step in (-1,1):
        j=i+step
        while 0<=j<len(parts) and not parts[j]["accepted"]:j+=step
        if not 0<=j<len(parts):continue
        n=parts[j];length_n=n["to_m"]-n["from_m"];speed=length_n*3.6/n["seconds"]
        gap=max(0,p["from_m"]-n["to_m"],n["from_m"]-p["to_m"])
        if gap>125 or not 3<=speed<=80:continue
        neighbors.append({"side":"before" if step<0 else "after","from_m":n["from_m"],"to_m":n["to_m"],"speed_kmh":round(speed,5),"seconds":n["seconds"]})
    if not neighbors:raise ValueError("No nearby approved timing evidence")
    speed=min(CAP_KMH,*(n["speed_kmh"] for n in neighbors))
    return {"model_seconds":round(length*3.6/speed,3),"model_speed_kmh":round(speed,3),"model_method":"neighbor_speed_capped_30","neighbors":neighbors,"graphhopper_accepted":False}
def complete_direction(row):
    parts=row["parts"]
    if not parts or abs(parts[0]["from_m"])>.001 or any(abs(a["to_m"]-b["from_m"])>.001 for a,b in zip(parts,parts[1:])):raise ValueError("Noncontiguous intervals")
    output=[]
    for i,p in enumerate(parts):
        if p["accepted"]:
            if not math.isfinite(p["seconds"]) or p["seconds"]<=0:raise ValueError("Invalid accepted duration")
            m={"model_seconds":p["seconds"],"model_method":p.get("method","graphhopper"),"graphhopper_accepted":True}
        else:m=neighbor_estimate(parts,i)
        output.append({**p,**m})
    modeled=sum(p["model_seconds"] for p in output)
    estimated=[p for p in output if not p["graphhopper_accepted"]]
    return {**row,"parts":output,"modeled_running_seconds":round(modeled,3),"modeled_running_minutes":round(modeled/60,2),"estimated_intervals":len(estimated),"estimated_m":round(sum(p["to_m"]-p["from_m"] for p in estimated),2),"estimated_seconds":round(sum(p["model_seconds"] for p in estimated),3),"timing_status":"mixed_graphhopper_and_neighbor_estimate" if estimated else "graphhopper_complete","observed":False}
def main():
    a=argparse.ArgumentParser();a.add_argument("--prior",type=Path,required=True);a.add_argument("--out",type=Path,required=True);args=a.parse_args()
    raw=args.prior.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PRIOR_SHA:raise ValueError("Unexpected timing source")
    prior=json.loads(raw);rows=[complete_direction(r) for r in prior["directions"]]
    assert len(rows)==34 and len({(r["route_id"],r["direction"]) for r in rows})==34
    assert sum(r["estimated_intervals"] for r in rows)==12
    assert sum(p["graphhopper_accepted"] for r in rows for p in r["parts"])==800
    total_m=sum(r["parts"][-1]["to_m"] for r in rows)
    est_m=sum(p["to_m"]-p["from_m"] for r in rows for p in r["parts"] if not p["graphhopper_accepted"])
    summary={"modeled_directions":len(rows),"graphhopper_complete_directions":sum(r["complete"] for r in rows),"mixed_directions":sum(bool(r["estimated_intervals"]) for r in rows),"graphhopper_accepted_intervals":800,"estimated_intervals":12,"total_m":round(total_m,2),"estimated_m":round(est_m,2),"estimated_distance_pct":round(est_m/total_m*100,4),"estimated_seconds":round(sum(r["estimated_seconds"] for r in rows),3),"graphhopper_qa_unchanged":True}
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/"report.json").write_text(json.dumps({"prior_sha256":PRIOR_SHA,"geometry_sha256":prior["geometry_sha256"],"summary":summary,"directions":rows,"note":"Editor-only modeled running times. No dwell, layover or actual dispatch. Rejected intervals remain rejected in GH QA."},indent=2))
    fields=["route_id","direction","length_km","timing_status","coverage_pct","running_seconds","modeled_running_seconds","modeled_running_minutes","estimated_intervals","estimated_m","estimated_seconds"]
    with (args.out/"directions.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore");w.writeheader();w.writerows(rows)
    print("MONTERIA_MODELED_TIMES",json.dumps(summary),flush=True)
    for r in rows:print("MONTERIA_MODELED_DIRECTION",json.dumps({k:r[k] for k in fields}),flush=True)
if __name__=="__main__":main()
