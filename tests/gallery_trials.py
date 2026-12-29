"""Time a fixed extension to the tidal gallery. Run once in an authorised gallery."""
from pathlib import Path
from statistics import median
from datetime import datetime, timezone
import json
import sys
from trial import batch, snapshot

EXTRAS = {
    "rope": "Turn the coil with your eyes. Which strand has faded? Salt gathers along the lower edge.",
    "coin": "Look for a tiny bird. The coin travelled between two ports before a collector found it.",
    "oar": "Three marks remain on the oar. The deepest one follows a line of dark blue paint.",
    "glass": "The sea has rounded the green edge. Hold the colour against the white sand in the photograph.",
    "stamp": "Two letters meet beside a crown. The postmark places this envelope on a ferry in late autumn.",
    "tile": "A wave runs across the tile. The pattern repeats when the maker turns a second square.",
    "net": "Count the knots along the top. Each opening gives a small fish a way through the net."
}

if __name__ == "__main__":
    out=Path(sys.argv[2])
    out.mkdir(exist_ok=True, parents=True)
    samples=[(x["name"],x["text"].encode()) for x in snapshot("/examples")]
    samples.append(("ink.txt",b"Ink stains the edge. Look closely."))
    assert all(r["source"]=="cached" for r in batch(samples)[1])
    trials=[]
    for i,(word,text) in enumerate(EXTRAS.items()):
        raw=text.encode()
        first,a=batch([(word+".txt",raw)])
        repeat,b=batch([("copy-"+word+".txt",raw)])
        assert (a[0]["source"],b[0]["source"])==("new","cached")
        assert a[0]["sha256"]==b[0]["sha256"] and a[0]["views"]==b[0]["views"]
        row=dict(new=first,repeat=repeat,name=word,bytes=len(raw),sha256=a[0]["sha256"])
        for mode in (["serial","parallel"] if i%2==0 else ["parallel","serial"]):
            elapsed,results=batch(samples,mode)
            assert all(v["source"]=="cached" for v in results)
            row[mode]=elapsed
        trials.append(row)
        print(word,row["new"],row["repeat"],flush=True)
        saved=dict(environment=sys.argv[1],observed=datetime.now(timezone.utc).isoformat(),
                   trials=trials,median_ms={k:median(r[k] for r in trials)
                            for k in ("new","repeat","serial","parallel")})
        (out/"timing.json").write_text(json.dumps(saved,indent=2),encoding="utf8")
    print(saved["median_ms"])
