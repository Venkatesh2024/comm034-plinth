"""One public Cloud Run service distributes distinct labels to a private service."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from threading import Lock
from time import monotonic, time
import logging
import os

from flask import Flask, request, jsonify, render_template
from werkzeug.exceptions import HTTPException

from catalog import analyse, transfer, validate, VIEWS, LIMIT, InUse

HERE = Path(__file__).parent


class Service:
    """The URL comes from Terraform, never from an HTTP parameter."""
    def __init__(self, url):
        self.url = url
        self.expiry = 0
        self.lock = Lock()

    def call(self, path, **kw):
        import requests
        from google.auth.transport.requests import Request
        from google.oauth2.id_token import fetch_id_token

        with self.lock:
            if time() >= self.expiry:
                self.token = fetch_id_token(Request(), self.url)
                self.expiry = time()+2700
            bearer = self.token
        r = requests.post(self.url+path,headers={"Authorization":"Bearer "+bearer},
                          timeout=(6,125), allow_redirects=False, **kw)
        if r.status_code == 400:
            raise ValueError(r.json()["error"])
        if r.status_code in (409,429):
            raise InUse("The private worker is busy. Please retry.")
        r.raise_for_status()
        return r.json()

    def reading(self, name, data, views):
        return self.call("/read",files={"file":(name,data,"text/plain")},
                         data={"view":views})

    def publish(self):
        return self.call("/publish/manual")


def site(role, store, worker=None):
    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=6*(LIMIT+4096), MAX_FORM_PARTS=12)

    @app.after_request
    def protect(reply):
        reply.headers["Cache-Control"] = "no-store"
        reply.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; "
            "frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        reply.headers["X-Content-Type-Options"] = "nosniff"
        reply.headers["Referrer-Policy"] = "no-referrer"
        return reply

    @app.errorhandler(Exception)
    def problem(e):
        if isinstance(e, HTTPException):
            return jsonify(error=e.description),e.code
        if isinstance(e, ValueError):
            return jsonify(error=str(e)),400
        if isinstance(e, InUse):
            return jsonify(error=str(e)),409
        logging.exception("Unable to serve gallery request")
        return jsonify(error="The gallery is unavailable. Please retry shortly."),503

    @app.get("/health")
    def health():
        return jsonify(role=role, version=os.getenv("PLINTH_VERSION","preview"),
                       schedule=os.getenv("PLINTH_CLOCK","local preview"))

    if role == "worker":
        @app.post("/read")
        def read():
            f = request.files["file"]
            return jsonify(analyse(store, f.filename, f.read(), request.form.getlist("view")))

        @app.post("/publish/<cause>")
        def publish_now(cause):
            if cause not in ("manual","scheduled"):
                raise ValueError("Unknown publication type.")
            return jsonify(transfer(store,cause))
        return app

    @app.get("/")
    def home():
        return render_template("home.html", local=role=="preview")

    @app.get("/examples")
    def examples():
        return jsonify([{"name":p.name,"text":p.read_bytes().decode("utf8")}
                        for p in sorted((HERE/"labels").glob("*.txt"))])

    @app.get("/collection")
    def dashboard():
        return render_template("report.html", data=store.report(), local=role=="preview")

    @app.get("/api/collection")
    def collection():
        return jsonify(store.report())

    last = [0.0]
    lock = Lock()

    @app.post("/api/publish")
    def publish():
        if request.headers.get("X-Plinth") != "publish":
            raise ValueError("Publish from the collection page.")
        with lock:
            if monotonic() < last[0]:
                return jsonify(error="Please wait 30 seconds before publishing again."),429
            last[0] = monotonic()+30
        return jsonify(worker.publish() if worker else transfer(store,"manual"))

    @app.post("/api/compare")
    def compare():
        views = request.form.getlist("view")
        if not views or not set(views)<=VIEWS:
            raise ValueError("Choose at least one reading.")
        files = request.files.getlist("label")
        if not 1<=len(files)<=6:
            raise ValueError("Choose one to six labels.")
        mode = request.form.get("mode","parallel")
        if mode not in ("parallel","serial"):
            raise ValueError("Invalid mode.")
        order, inputs = [], {}
        for f in files:
            data = f.read()
            name = validate(f.filename, data)
            digest = sha256(data).hexdigest()
            order.append((name,digest))
            inputs.setdefault(digest,(name,data))

        def dispatch(pair):
            name,data = pair
            if worker:
                return worker.reading(name,data,views)
            return analyse(store,name,data,views)

        slots = 1 if mode=="serial" else min(len(inputs),4)
        with ThreadPoolExecutor(max_workers=slots) as pool:
            table = dict(zip(inputs,pool.map(dispatch,inputs.values())))
        seen, rows = set(), []
        for name,key in order:
            row = dict(table[key],name=name)
            if key in seen:
                row["source"] = "same batch"
            seen.add(key)
            rows.append(row)
        return jsonify(labels=rows, distinct=len(table), mode=mode)
    return app


def create_app():
    role = os.getenv("PLINTH_ROLE","preview")
    if role == "preview":
        from local import Gallery
        return site(role, Gallery())
    if role not in ("web","worker"):
        raise RuntimeError("Unexpected service role.")
    from gcp import GoogleGallery
    worker = Service(os.environ["PLINTH_WORKER"]) if role=="web" else None
    return site(role, GoogleGallery(writer=role=="worker"),worker)
