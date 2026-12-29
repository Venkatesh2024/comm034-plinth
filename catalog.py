"""Content-addressed label readings. A lease separates short DB writes from CPU work."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import PurePosixPath
from time import sleep, time
from uuid import uuid4

from reading import inspect_label

LIMIT = 96 * 1024
VIEWS = {"terms", "openings", "lengths"}


class InUse(Exception):
    pass


def validate(title, raw):
    name = PurePosixPath(title.replace(chr(92), "/")).name
    if not name.lower().endswith(".txt") or len(name) > 96:
        raise ValueError("Choose a .txt label with a name up to 96 characters.")
    if not 0 < len(raw) <= LIMIT or b"\x00" in raw:
        raise ValueError("Use a non-empty text file up to 96 KiB.")
    if not name.isprintable():
        raise ValueError("Remove control characters from the filename.")
    try:
        raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Save the label as UTF-8.") from exc
    return name


def analyse(store, title, raw, views):
    title = validate(title, raw)
    if not views or not set(views) <= VIEWS:
        raise ValueError("Select at least one available reading.")
    digest = sha256(raw).hexdigest()
    owner = uuid4().hex
    for attempt in range(36):
        saved = store.get(digest)
        if saved and saved.get("result"):
            result = saved["result"]
            source = "cached"
            break
        now = time()
        if saved and saved["until"] > now:
            sleep(min(0.05 * (attempt+1), .25))
            continue
        if not store.claim(digest, owner, now):
            continue
        try:
            result = inspect_label(raw)
            if not result["words"]:
                raise ValueError("The label must contain at least one word or number.")
            record = dict(name=title, result=result, pending=True,
                          received=datetime.now(timezone.utc).isoformat())
            if not store.finish(digest, owner, record):
                continue
        except ValueError:
            store.finish(digest, owner, None)
            raise
        source = "new"
        break
    else:
        raise InUse("Another reader has this label. Try again in a few seconds.")
    return dict(name=title, sha256=digest, source=source, words=result["words"],
                sentences=result["sentences"], views={key:result[key] for key in views})


def outcome(digest, record):
    """Materialise one analytics fact without original text."""
    r = record["result"]
    return dict(digest=digest, original_name=record["name"], received=record["received"],
                words=r["words"], sentences=r["sentences"], mean_words=r["lengths"]["mean"],
                median_words=r["lengths"]["median"], sd=r["lengths"]["sd"],
                peak=r["lengths"]["longest"], terms=r["terms"], openings=r["openings"])


def transfer(store, trigger):
    owner = uuid4().hex
    if not store.claim("publication", owner, time(), 420):
        raise InUse("A publication is already running.")
    try:
        facts = [outcome(key, item) for key, item in store.pending(30)]
        run = dict(run_id=owner, trigger=trigger,
                   published=datetime.now(timezone.utc).isoformat())
        added = store.write(facts, run)
        # A failure between MERGE and acknowledgement leaves work for safe replay.
        if facts:
            store.acknowledge([f["digest"] for f in facts])
        return dict(run, added=added)
    finally:
        store.finish("publication", owner, None)
