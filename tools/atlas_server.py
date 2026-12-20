"""Serve staged atlas files on a private port for browser checks."""
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread


class AtlasServer(ThreadingHTTPServer):
    # A reload can request scripts, fonts and plates in the same burst.
    request_queue_size = 128


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def serve(directory='public'):
    with AtlasServer(('127.0.0.1', 0), partial(Quiet, directory=directory)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f'http://127.0.0.1:{server.server_port}/'
        finally:
            server.shutdown()
