"""Local-only simulation. All state disappears on exit. No external credentials required."""
from collections import Counter
from threading import RLock
from copy import deepcopy


class Gallery:
    def __init__(self):
        self.lock = RLock()
        self.docs = {}
        self.facts = {}
        self.runs = []

    def get(self, key):
        with self.lock:
            return deepcopy(self.docs.get(key))

    def claim(self, key, owner, now, ttl=60):
        with self.lock:
            r = self.docs.get(key)
            if r and ("result" in r or r["until"] > now):
                return False
            self.docs[key] = dict(owner=owner, until=now+ttl)
            return True

    def finish(self, key, owner, value):
        with self.lock:
            if self.docs.get(key, {}).get("owner") != owner:
                return False
            if value is None:
                del self.docs[key]
            else:
                self.docs[key] = deepcopy(value)
            return True

    def pending(self, limit):
        with self.lock:
            return [(k,deepcopy(v)) for k,v in self.docs.items() if v.get("pending")][:limit]

    def write(self, facts, run):
        with self.lock:
            count = 0
            for f in facts:
                if f["digest"] not in self.facts:
                    self.facts[f["digest"]] = f
                    count += 1
            self.runs.insert(0, dict(run, added=count))
            return count

    def acknowledge(self, keys):
        with self.lock:
            for key in keys:
                self.docs[key]["pending"] = False

    def report(self):
        with self.lock:
            labels = list(self.facts.values())
            runs = list(self.runs[:8])
        total = sum(r["words"] for r in labels)
        s = sum(r["sentences"] for r in labels)
        result = dict(labels=len(labels), words=total, sentences=s,
                      mean=round(total/s, 2) if s else None,
                      lengthy=sum(r["peak"] >= 20 for r in labels), runs=runs)
        for key in ("terms","openings"):
            reach, hits = Counter(), Counter()
            for r in labels:
                for pair in r[key]:
                    token = pair["term"]
                    reach[token] += 1
                    hits[token] += pair["count"]
            order = sorted(hits, key=lambda t:(-reach[t], -hits[t], t))
            result[key] = [dict(term=t, labels=reach[t], hits=hits[t]) for t in order[:8]]
        return result
