from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase
from unittest.mock import patch
from time import time

from catalog import analyse, InUse, transfer, VIEWS
from local import Gallery


class CatalogueTests(TestCase):
    def setUp(self):
        self.store = Gallery()

    def read(self, text=b"Look down. Look here.", name="label.txt", views=VIEWS):
        return analyse(self.store, name, text, sorted(views))

    def test_reuse(self):
        a = self.read(views={"terms"})
        b = self.read(name="copy.txt", views={"lengths"})
        self.assertEqual((a["source"],b["source"]),("new","cached"))
        self.assertEqual(set(b["views"]),{"lengths"})
        self.assertEqual(a["sha256"],b["sha256"])
        self.assertEqual(self.store.get(a["sha256"])["name"],"label.txt")

    def test_byte_difference(self):
        self.assertNotEqual(self.read(b"Clay.")["sha256"],self.read(b"Clay. ")["sha256"])

    def test_race(self):
        with ThreadPoolExecutor(6) as workers:
            results = list(workers.map(lambda i:self.read(name=str(i)+".txt"),range(6)))
        self.assertEqual([r["source"] for r in results].count("new"),1)

    def test_bad_inputs_release_claim(self):
        for text in [b"",b"?",b"abc\x00",b"\xff",b"x"*98305]:
            with self.assertRaises(ValueError):
                self.read(text)
        self.assertEqual(self.store.docs,{})

    def test_abandoned_claim(self):
        self.assertTrue(self.store.claim("x","a",10))
        self.assertFalse(self.store.claim("x","b",11))
        self.assertTrue(self.store.claim("x","b",71))
        self.assertFalse(self.store.finish("x","a",{}))
        self.assertTrue(self.store.finish("x","b",None))

    def test_pending(self):
        self.read()
        self.assertEqual(self.store.report()["labels"],0)
        self.assertEqual(transfer(self.store,"manual")["added"],1)
        self.assertEqual(transfer(self.store,"scheduled")["added"],0)
        self.assertEqual(self.store.report()["labels"],1)

    def test_replay(self):
        self.read()
        with patch.object(self.store,"acknowledge",side_effect=OSError):
            with self.assertRaises(OSError):
                transfer(self.store,"manual")
        self.assertEqual(transfer(self.store,"scheduled")["added"],0)
        self.assertEqual(self.store.report()["words"],4)
        self.assertFalse(self.store.pending(2))

    def test_limit(self):
        for i in range(32):
            self.read(str(i).encode())
        self.assertEqual(transfer(self.store,"manual")["added"],30)
        self.assertEqual(transfer(self.store,"scheduled")["added"],2)

    def test_publication_lock(self):
        self.store.claim("publication","a",time())
        with self.assertRaises(InUse):
            transfer(self.store,"scheduled")
