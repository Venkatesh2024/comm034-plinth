"""Cloud Run service identities provide short-lived credentials to both clients."""
from pathlib import Path
import json
import logging
import os
import zlib

from google.cloud import bigquery as bq
from google.cloud import firestore as fs
from google.cloud.firestore_v1.base_query import FieldFilter

HERE = Path(__file__).parent


class GoogleGallery:
    def __init__(self, writer):
        project = os.environ["PLINTH_PROJECT"]
        self.dataset = project + ".plinth"
        self.client = bq.Client(project=project, location=os.environ["PLINTH_REGION"])
        if writer:
            self.db = fs.Client(project=project, database="(default)")
            self.docs = self.db.collection("labels_v1")

    def get(self, key):
        doc = self.docs.document(key).get().to_dict()
        if doc and "profile" in doc:
            doc["result"] = json.loads(zlib.decompress(doc.pop("profile")))
        return doc

    def change(self, key, fn):
        ref = self.docs.document(key)

        @fs.transactional
        def modify(tx):
            prev = ref.get(transaction=tx).to_dict()
            allowed, replacement = fn(prev)
            if allowed:
                if replacement is None:
                    tx.delete(ref)
                else:
                    tx.set(ref, replacement)
            return allowed

        return modify(self.db.transaction())

    def claim(self, key, owner, now, ttl=60):
        reservation = dict(owner=owner, until=now+ttl)

        def attempt(old):
            return (old is None or ("until" in old and old["until"] <= now)), reservation
        return self.change(key, attempt)

    def finish(self, key, owner, value):
        doc = None
        if value is not None:
            doc = dict(value)
            doc["profile"] = zlib.compress(json.dumps(doc.pop("result")).encode())
        return self.change(key, lambda old: (bool(old and old.get("owner")==owner), doc))

    def pending(self, limit):
        query = self.docs.where(filter=FieldFilter("pending", "==", True)).limit(limit)
        for snapshot in query.stream():
            doc = snapshot.to_dict()
            doc["result"] = json.loads(zlib.decompress(doc.pop("profile")))
            yield snapshot.id, doc

    def acknowledge(self, keys):
        batch = self.db.batch()
        for key in keys:
            batch.update(self.docs.document(key), {"pending": False})
        batch.commit()

    def execute(self, script, arguments):
        statement = (HERE/"sql"/script).read_text("utf8").replace("__DATA__", self.dataset)
        params = [bq.ScalarQueryParameter(k,"STRING",v) for k,v in arguments.items()]
        config = bq.QueryJobConfig(query_parameters=params, maximum_bytes_billed=128*1024**2)
        job = self.client.query(statement, job_config=config)
        row = dict(next(iter(job.result(timeout=100))))
        logging.info("Warehouse %s processed %s bytes, billed %s", script,
                     job.total_bytes_processed, job.total_bytes_billed)
        return row

    def write(self, facts, run):
        return self.execute("publish.sql",dict(
            items=json.dumps(facts, ensure_ascii=False),
            run=run["run_id"], stamp=run["published"], cause=run["trigger"]))["added"]

    def report(self):
        return self.execute("report.sql", {})
