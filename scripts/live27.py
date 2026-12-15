"""Run six public queries serially, or rescore the saved response fields offline."""
import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter,sleep

import httpx
from scripts.validate27 import reference,SOURCE,OUT

URL="https://floatchat-ocean.onrender.com/api/v1/chat"
SAMPLE=[0,89,58,63,27,119]


def capture(q):
    start=perf_counter()
    response=httpx.post(URL,json={"message":q,"confirm_region":True},timeout=48)
    status=response.status_code
    a=response.json() if status==200 else {}
    d=a.get("analysis") or {}
    f=d.get("filters",{})
    groups=d.get("groups") or [{}]
    bins=groups[0].get("bins") or [{}]
    return dict(question=q,status=status,provider=a.get("provider"),action=a.get("status"),
        ms=round(1000*(perf_counter()-start)),revision=d.get("snapshot",{}).get("revision"),
        variable=f.get("variable"),wmo=f.get("wmo"),area=f.get("area"),
        periods=[[p["start"],p["end_exclusive"]] for p in f.get("periods",[])],
        depth=[f.get("depth_min"),f.get("depth_max")],median=bins[0].get("median"),
        source=[s["path"] for s in d.get("sources",[])][:5])


def main():
    args=argparse.ArgumentParser()
    args.add_argument("--capture",type=Path,help="Use recorded JSON instead of live Gemini quota")
    args.add_argument("--output",type=Path)
    args=args.parse_args()
    gold=sorted(reference().items())
    questions=json.loads((OUT/"benchmark.json").read_text())["cases"]
    recorded=json.loads(args.capture.read_text()) if args.capture else None
    if isinstance(recorded,dict):
        recorded=recorded["cases"]
    results=[]
    for i,n in enumerate(SAMPLE):
        if recorded is not None and i>=len(recorded):
            break
        if i and recorded is None:
            sleep(5.2)
        q=questions[n]["question"]
        row=recorded[i] if recorded is not None else capture(q)
        assert row["question"]==q
        results.append(row)
        if row["status"]!=200 or row["provider"]!="Gemini":
            break
        (code,month,low),values=gold[n]
        expected=median(values)
        assert abs(expected-questions[n]["expected"])<1e-6
        row.update(expected=expected,
            number=row.get("median") is not None and abs(row["median"]-expected)<1e-5,
            citation="dac/"+SOURCE in row.get("source",[]),
            plan=(row.get("action")=="complete" and row.get("variable")==code and row.get("wmo")=="2902269"
                  and row.get("area")=={"type":"Polygon","coordinates":[[[52,8],[76,8],[76,25],[52,25],[52,8]]]}
                  and row.get("periods")==[[f"2019-{month:02}-01",f"2019-{month+1:02}-01"]]
                  and row.get("depth")==[low,low+25]))
    valid=[r for r in results if r["provider"]=="Gemini" and r["status"]==200]
    scores={k:sum(r[k] for r in valid) for k in ("plan","number","citation")}
    report=dict(endpoint=URL,requested=len(SAMPLE),attempted=len(results),gemini=len(valid),passed=scores,
        median_ms=median(r["ms"] for r in valid) if valid else None,cases=results)
    if args.output:
        args.output.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="cases"}))


if __name__=="__main__":
    main()
