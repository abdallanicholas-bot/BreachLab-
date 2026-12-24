import json
import secrets
import socket
import tempfile
import threading
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path

import uvicorn

from breachlab.app import create_app


class LocalServer(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "workspace.sqlite3"
        self.key = secrets.token_urlsafe(32)
        app = create_app(self.path, self.key)
        sock = socket.socket()
        self.addCleanup(sock.close)
        sock.bind(("127.0.0.1", 0))
        self.port = sock.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        config = uvicorn.Config(app, access_log=False, log_level="warning", ws="none")
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(setattr, server, "should_exit", True)
        for _ in range(300):
            if server.started:
                return
            time.sleep(0.01)
        self.fail("Server did not start")

    def api(self, path="workspace", method="GET", data=None, status=200, *, timeout=5, **headers):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        headers.setdefault("Authorization", "Bearer " + self.key)
        if isinstance(data, dict):
            data = json.dumps(data).encode()
            headers.setdefault("Content-Type", "application/json")
        try:
            conn.request(method, "/api/" + path, data, headers)
            response = conn.getresponse()
            body = response.read()
            self.assertEqual(response.status, status, body[:300])
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            return json.loads(body)
        finally:
            conn.close()
