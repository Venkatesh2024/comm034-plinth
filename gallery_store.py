"""A conditional Table cache and one versioned analytical snapshot per gallery."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import zlib

from azure.core import MatchConditions
from azure.core.exceptions import (ResourceNotFoundError, ResourceExistsError,
                                   ResourceModifiedError)
from azure.data.tables import TableClient, UpdateMode
from azure.identity import ManagedIdentityCredential
from azure.storage.blob import BlobClient

from catalog import InUse

SQL = Path(__file__).parent / "sql"
CLASH = (ResourceExistsError, ResourceModifiedError, ResourceNotFoundError)


def unpack(row):
    raw = b"".join(row[f"Block{i}"] for i in range(row["Blocks"]))
    return dict(name=row["Title"], received=row["Received"],
                result=json.loads(zlib.decompress(raw)), pending=row["Pending"])


def empty_report():
    return dict(labels=0, words=0, sentences=0, mean=None, lengthy=0,
                terms=[], openings=[], runs=[])


def warehouse(blob, facts=None, run=None):
    with TemporaryDirectory() as tmp:
        file = Path(tmp) / "collection.sqlite3"
        try:
            stream = blob.download_blob()
            tag = stream.properties.etag
            file.write_bytes(stream.readall())
        except ResourceNotFoundError:
            if facts is None:
                return empty_report()
            tag = None
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(file)) as db:
            if facts is None:
                db.execute("PRAGMA query_only = ON")
                cursor = db.execute((SQL / "report.sql").read_text("utf8"))
                report = dict(zip([c[0] for c in cursor.description], cursor.fetchone()))
                for column in ("terms", "openings", "runs"):
                    report[column] = json.loads(report[column])
                return report
            statements = (SQL / "publish.sql").read_text("utf8").split(";")
            values = dict(items=json.dumps(facts),run=run["run_id"],
                          stamp=run["published"],cause=run["trigger"])
            db.execute("BEGIN")
            for statement in statements:
                if statement.strip():
                    args = {k:v for k,v in values.items() if "$"+k in statement}
                    db.execute(statement, args)
            added = db.execute("SELECT added FROM editions WHERE run_id=?",
                               [run["run_id"]]).fetchone()[0]
            db.execute("COMMIT")
        condition = (dict(overwrite=True, etag=tag,
                          match_condition=MatchConditions.IfNotModified)
                     if tag else dict(overwrite=False))
        try:
            blob.upload_blob(file.read_bytes(), **condition)
        except CLASH as exc:
            raise InUse("The collection changed. Please publish again.") from exc
        return added


class AzureGallery:
    def __init__(self):
        account = os.environ["PLINTH_ACCOUNT"]
        cred = ManagedIdentityCredential(client_id=os.environ["PLINTH_CLIENT"])
        self.table = TableClient(f"https://{account}.table.core.windows.net",
                                 "Readings", credential=cred)
        self.blob = BlobClient(f"https://{account}.blob.core.windows.net",
                               "editions", "collection.sqlite3", credential=cred,
                               api_version="2023-11-03")

    def row(self, key):
        try:
            return self.table.get_entity("v1", key)
        except ResourceNotFoundError:
            return None

    def get(self, key):
        row = self.row(key)
        if row is None:
            return None
        return unpack(row) if "Blocks" in row else {"until":row["Until"]}

    def claim(self, key, owner, now, ttl=60):
        entity = dict(PartitionKey="v1",RowKey=key,Owner=owner,Until=now+ttl)
        try:
            self.table.create_entity(entity)
        except ResourceExistsError:
            old = self.row(key)
            if not old or "Until" not in old or old["Until"] > now:
                return False
            try:
                self.replace(entity, old)
            except CLASH:
                return False
        return True

    def replace(self, entity, old):
        self.table.update_entity(entity, mode=UpdateMode.REPLACE, etag=old.metadata["etag"],
                                 match_condition=MatchConditions.IfNotModified)

    def finish(self, key, owner, value):
        old = self.row(key)
        if not old or old.get("Owner") != owner:
            return False
        try:
            if value is None:
                self.table.delete_entity("v1",key,etag=old.metadata["etag"],
                                         match_condition=MatchConditions.IfNotModified)
            else:
                raw = zlib.compress(json.dumps(value["result"]).encode())
                blocks = {f"Block{i}":raw[j:j+60000]
                          for i,j in enumerate(range(0,len(raw),60000))}
                entity = dict(PartitionKey="v1",RowKey=key,Title=value["name"],
                              Received=value["received"],Pending=True,
                              Blocks=len(blocks),**blocks)
                self.replace(entity, old)
        except CLASH:
            return False
        return True

    def pending(self, limit):
        from itertools import islice
        query = "PartitionKey eq 'v1' and Pending eq true"
        stream = self.table.query_entities(query, results_per_page=limit)
        return [(row["RowKey"],unpack(row)) for row in islice(stream,limit)]

    def acknowledge(self, keys):
        self.table.submit_transaction([
            ("update",dict(PartitionKey="v1", RowKey=k, Pending=False),
             {"mode":UpdateMode.MERGE}) for k in keys
        ])

    def write(self, facts, run):
        try:
            return warehouse(self.blob, facts, run)
        except InUse:
            raise
        except Exception as exc:
            import sqlite3
            from azure.core.exceptions import HttpResponseError
            reason = ("warehouse SQL" if isinstance(exc, sqlite3.Error)
                      else "snapshot access" if isinstance(exc, HttpResponseError)
                      else "snapshot creation")
            raise InUse("Unable to complete " + reason + ".") from exc

    def report(self):
        try:
            return warehouse(self.blob)
        except Exception as exc:
            from azure.core.exceptions import HttpResponseError
            if isinstance(exc, HttpResponseError):
                reason = "storage status " + str(exc.status_code)
            elif isinstance(exc, ImportError):
                reason = "database library unavailable"
            elif isinstance(exc, OSError):
                reason = "temporary storage unavailable"
            else:
                reason = "database query failed"
            raise InUse("Edition unavailable, " + reason + ".") from exc
