"""Azure Functions WSGI workbench and ephemeral local preview."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from threading import Lock
from time import monotonic
import logging
import os

from flask import Flask, request, jsonify, render_template
from werkzeug.exceptions import HTTPException

from catalog import analyse, transfer, validate, VIEWS, LIMIT, InUse

from pathlib import Path
HERE = Path(__file__).parent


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
        return jsonify(transfer(store,"manual"))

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
