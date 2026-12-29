from unittest import TestCase
from unittest.mock import Mock
from google.cloud import bigquery
from gcp import GoogleGallery
from catalog import analyse, transfer, VIEWS
from local import Gallery
import json


class OfflineAdapter(TestCase):
    def setUp(self):
        self.db = GoogleGallery.__new__(GoogleGallery)
        self.db.dataset = 'sandbox-study.plinth'
        self.db.client = Mock(spec=bigquery.Client)
        self.db.client.query.return_value.result.return_value = [{"added":1}]

    def test_bound_data(self):
        test = Gallery()
        analyse(test,"O'Hara.txt",b"Blue blue. Clay.",VIEWS)
        test.write = self.db.write
        result = transfer(test, "manual")
        self.assertEqual(result["added"],1)
        args,kw = self.db.client.query.call_args
        self.assertIn("MERGE `sandbox-study.plinth.labels`",args[0])
        self.assertNotIn("O'Hara",args[0])
        values={x.name:x.value for x in kw["job_config"].query_parameters}
        row=json.loads(values["items"])[0]
        self.assertEqual(row["original_name"],"O'Hara.txt")
        self.assertEqual(row["terms"][0]["count"],2)
        self.assertEqual(values["cause"],"manual")

    def test_packed_doc_and_lease(self):
        self.db.docs=Mock()
        docs={}
        def change(k,fn):
            allowed,new=fn(docs.get(k))
            if allowed:
                docs[k]=new
            return allowed
        self.db.change=change
        self.db.docs.document.side_effect=lambda k:Mock(get=lambda:Mock(to_dict=lambda:dict(docs[k]) if k in docs else None))
        a=analyse(self.db,"blue.txt",b"Look here.",VIEWS)
        b=analyse(self.db,"second.txt",b"Look here.",VIEWS)
        self.assertIsInstance(docs[a["sha256"]]["profile"],bytes)
        self.assertEqual((a["source"],b["source"]),("new","cached"))
        self.assertEqual(a["views"],b["views"])
