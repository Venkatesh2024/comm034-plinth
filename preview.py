"""Isolated rehearsal with an optional short clock, independent of cloud profiles."""
from argparse import ArgumentParser
from threading import Thread, Event
from waitress import serve
from catalog import transfer, InUse
from local import Gallery
from web import site


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--interval",type=int,default=28800)
    parser.add_argument("--port",type=int,default=5734)
    args = parser.parse_args()
    if args.interval < 5:
        parser.error("Use an interval of at least five seconds.")
    store, stop = Gallery(), Event()

    def run():
        while not stop.wait(args.interval):
            try:
                print(transfer(store,"scheduled"),flush=True)
            except InUse:
                pass

    Thread(target=run,daemon=True).start()
    try:
        serve(site("preview",store),host="127.0.0.1",port=args.port,threads=6)
    finally:
        stop.set()
