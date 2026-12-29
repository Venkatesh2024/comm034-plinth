from unittest import TestCase
from unittest.mock import Mock,patch
from types import SimpleNamespace
from azure.core.exceptions import ResourceNotFoundError, ResourceModifiedError
from gallery_store import warehouse, AzureGallery, unpack
from catalog import analyse, transfer, VIEWS, InUse
from local import Gallery
import os


class StoreTests(TestCase):
    def setUp(self):
        self.blob = Mock()
        self.blob.download_blob.side_effect = ResourceNotFoundError()
        self.store = Gallery()
        self.store.write = lambda items,run:warehouse(self.blob,items,run)
        self.store.report = lambda:warehouse(self.blob)

    def make_available(self):
        data = self.blob.upload_blob.call_args.args[0]
        self.blob.download_blob.side_effect = None
        stream = self.blob.download_blob.return_value
        stream.properties.etag = "v1"
        stream.readall.return_value = data

    def test_empty(self):
        self.assertEqual(self.store.report()["labels"],0)
        transfer(self.store,"scheduled")
        self.make_available()
        self.assertIsNone(self.store.report()["mean"])

    def test_publish_replay(self):
        for n,raw in enumerate([b"Look again. Look here.",b"Look down."]):
            analyse(self.store,str(n)+".txt",raw,VIEWS)
        with patch.object(self.store,"acknowledge",side_effect=OSError):
            with self.assertRaises(OSError):
                transfer(self.store,"manual")
        self.make_available()
        self.assertEqual(transfer(self.store,"scheduled")["added"],0)
        self.assertEqual(self.blob.upload_blob.call_args.kwargs["etag"],"v1")
        self.make_available()
        report = self.store.report()
        self.assertEqual(report["labels"],2)
        self.assertEqual(report["mean"],2)
        self.assertEqual(report["openings"][0],dict(term="look",labels=2,hits=3))
        self.assertEqual(len(report["runs"]),2)

    def test_conflict(self):
        analyse(self.store,"ink.txt",b"Silver.",VIEWS)
        self.blob.upload_blob.side_effect = ResourceModifiedError()
        with self.assertRaises(InUse):
            transfer(self.store,"scheduled")
        self.assertEqual(len(self.store.pending(30)),1)

    def test_packed_table(self):
        client = AzureGallery.__new__(AzureGallery)
        client.table = Mock()
        row = Mock(metadata={"etag":"abc"})
        row.get.return_value="lease"
        client.table.get_entity.return_value = row
        value = dict(name="label.txt",received="2026-12-29",result={"words":2},pending=True)
        self.assertTrue(client.finish("x","lease",value))
        call = client.table.update_entity.call_args
        self.assertEqual(call.kwargs["etag"],"abc")
        self.assertEqual(unpack(call.args[0]),value)
        self.assertFalse(client.finish("x","not-the-owner",value))

    def test_trigger_index(self):
        with patch.dict(os.environ, PLINTH_ACCOUNT="plinthtest", PLINTH_CLIENT="fixture"):
            import function_app, azure.functions as func
            self.assertEqual({x.get_function_name() for x in function_app.app.get_functions()},
                             {"Gallery","PublishEdition"})
            req=func.HttpRequest(method="GET",url="https://example.org/health",
                                 params={},body=b"")
            self.assertEqual(function_app.gallery(req,None).status_code,200)
