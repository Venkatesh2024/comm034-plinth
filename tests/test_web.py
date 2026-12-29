from io import BytesIO
from unittest import TestCase
from threading import Barrier
from catalog import VIEWS, analyse
from local import Gallery
from web import site


class RouteTests(TestCase):
    def setUp(self):
        self.db=Gallery()
        self.client=site("preview",self.db).test_client()

    def send(self, files, view=VIEWS, mode="parallel"):
        return self.client.post("/api/compare",data={
            "label":[(BytesIO(body),name) for name,body in files],
            "view":list(view),"mode":mode})

    def test_combinations(self):
        for bits in range(1,8):
            v=[k for i,k in enumerate(sorted(VIEWS)) if bits & (1<<i)]
            r=self.send([("a.txt",b"Find the shell.")],v)
            self.assertEqual(set(r.json["labels"][0]["views"]),set(v))

    def test_separation(self):
        self.assertEqual(self.client.post("/publish/scheduled").status_code,404)
        self.assertEqual(self.client.post("/read").status_code,404)
        private=site("worker",self.db).test_client()
        self.assertEqual(private.get("/").status_code,404)
        r=private.post("/read",data={"file":(BytesIO(b"Blue."),"map.txt"),"view":"terms"})
        self.assertEqual(r.json["source"],"new")
        self.assertEqual(private.post("/publish/scheduled").json["added"],1)

    def test_pool(self):
        gate=Barrier(3,timeout=3)
        db=self.db

        class SimulatedService:
            def reading(self, name, data, views):
                gate.wait()
                return analyse(db,name,data,views)
        self.client=site("web",self.db,SimulatedService()).test_client()
        data=[(x+".txt",x.encode()) for x in ("blue","moon","silver","blue")]
        r=self.send(data).json
        self.assertEqual(r["distinct"],3)
        self.assertEqual([x["name"] for x in r["labels"]],[k for k,_ in data])
        self.assertEqual(r["labels"][3]["source"],"same batch")

    def test_publish(self):
        docs=[(x["name"],x["text"].encode()) for x in self.client.get("/examples").json]
        rows=self.send(docs).json["labels"]
        self.assertEqual([x["words"] for x in rows],[34,32,31])
        again=self.send(docs,mode="serial").json["labels"]
        self.assertTrue(all(x["source"]=="cached" for x in again))
        self.assertEqual(self.client.get("/api/collection").json["labels"],0)
        self.assertEqual(self.client.post("/api/publish").status_code,400)
        h={"X-Plinth":"publish"}
        self.assertEqual(self.client.post("/api/publish",headers=h).json["added"],3)
        self.assertEqual(self.client.post("/api/publish",headers=h).status_code,429)
        board=self.client.get("/api/collection").json
        self.assertEqual((board["words"],board["sentences"],board["lengthy"]),(97,10,1))

    def test_errors(self):
        for n in (0,7):
            self.assertEqual(self.send([("x.txt",b"Blue.")]*n).status_code,400)
        for name in ["a.bin","a.txt\x01.txt"]:
            self.assertEqual(self.send([(name,b"abc")]).status_code,400)
        self.assertEqual(self.send([("a.txt",b"abc")],[]).status_code,400)
