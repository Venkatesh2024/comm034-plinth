"""Exercise a fresh, dedicated deployment with fabricated labels and seven comparisons."""
import json
from datetime import datetime,timezone
from pathlib import Path
import sys
from secrets import token_hex
from time import perf_counter, sleep, time
from statistics import median

import requests

site=sys.argv[1].rstrip("/")
out=Path(sys.argv[2])
out.mkdir(exist_ok=True,parents=True)
client=requests.Session()

def record(name,value):
    (out/(name+".json")).write_text(json.dumps(value,indent=2)+"\n",encoding="utf8")
    return value


def snapshot(endpoint):
    r=client.get(site+endpoint,timeout=140)
    r.raise_for_status()
    return r.json()


def batch(files,mode="parallel"):
    fields=[("label",(title,data,"text/plain")) for title,data in files]
    start=perf_counter()
    r=client.post(site+"/api/compare",files=fields,
        data={"view":["terms","lengths","openings"],"mode":mode},timeout=140)
    duration=(perf_counter()-start)*1000
    r.raise_for_status()
    return round(duration,3),r.json()["labels"]


def check():
    before=record("start",snapshot("/api/collection"))
    if before["labels"]:
        raise RuntimeError("Use a new empty demonstration gallery")
    cases=[(x["name"],x["text"].encode()) for x in snapshot("/examples")]
    if site.startswith("https") and time()%120>64:
        sleep(122-time()%120)
    initial=record("samples",batch(cases)[1])
    assert [r["words"] for r in initial]==[34,32,31]
    repeats=record("renamed",batch([("copy-"+f,d) for f,d in cases])[1])
    assert all(r["source"]=="cached" for r in repeats)
    dupe=record("pair",batch([(f,b"Ink stains the edge. Look closely.") for f in ("ink.txt","copy.txt")])[1])
    assert dupe[1]["source"]=="same batch" and dupe[0]["sha256"]==dupe[1]["sha256"]
    r=client.post(site+"/api/publish",headers={"X-Plinth":"publish"},timeout=140)
    r.raise_for_status()
    manual=record("manual",snapshot("/api/collection"))
    assert manual["labels"]==4 and manual["words"]==103
    print(manual["runs"][0],flush=True)
    record("fifth",batch([("bell.txt",b"Listen for the bell. Can you find it?")])[1])
    for _ in range(95):
        sleep(3 if site.startswith("https") else 1)
        board=snapshot("/api/collection")
        if board["labels"]==5:
            assert board["runs"][0]["trigger"]=="scheduled"
            assert board["words"]==111 and board["sentences"]==14
            record("scheduled",board)
            print(board["runs"][0],flush=True)
            return
    raise RuntimeError("No scheduled transfer observed.")


def benchmark():
    def text():
        return b"Look closer. A pale line follows the silver rim of the jar. "*1400+token_hex(8).encode()+b"."
    batch([("warm.txt",text())])
    pairs=[]
    for i in range(7):
        raw=text()
        a,first=batch([("new.txt",raw)])
        b,hit=batch([("copy.txt",raw)])
        assert first[0]["source"]=="new" and hit[0]["source"]=="cached"
        for key in ("sha256","views"):
            assert first[0][key]==hit[0][key]
        row=dict(new=a,repeat=b,sha256=first[0]["sha256"])
        for mode in (["serial","parallel"] if i%2==0 else ["parallel","serial"]):
            duration,results=batch([(str(n)+".txt",text()) for n in range(4)],mode)
            assert all(x["source"]=="new" for x in results)
            row[mode]=duration
        pairs.append(row)
    medians={k:median(t[k] for t in pairs) for k in ("new","repeat","serial","parallel")}
    record("timing",dict(environment=site,observed=datetime.now(timezone.utc).isoformat(),
           size=len(raw),trials=pairs,median_ms=medians))
    print(medians)


if __name__=="__main__":
    if len(sys.argv)<4 or sys.argv[3]=="scenario":
        record("health",snapshot("/health"))
        check()
    if len(sys.argv)<4 or sys.argv[3]=="benchmark":
        benchmark()
