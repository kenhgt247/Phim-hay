import unittest
from unittest.mock import patch
from pairing import Pairing
from studio import serve
from http.client import HTTPConnection
from threading import Thread
import json


class PairTest(unittest.TestCase):
    def test_expiry_and_single_use(self):
        p = Pairing()
        p.issue("192.168.0.10:8764")
        old = p.ticket
        with patch("pairing.time.monotonic", return_value=p.deadline + 1):
            self.assertFalse(p.redeem(old))
        p.issue("192.168.0.10:8764")
        self.assertFalse(p.redeem(old))
        ticket = p.ticket
        self.assertTrue(p.redeem(ticket))
        self.assertFalse(p.redeem(ticket))

    def test_session(self):
        from studio import pair

        server = serve("127.0.0.1", False, 0)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def req(path, data=None, **h):
            conn = HTTPConnection(server.addr, timeout=5)
            headers = {
                "Origin": "http://" + server.addr,
                "Content-Type": "application/json",
                **h,
            }
            conn.request(
                "GET" if data is None else "POST",
                path,
                None if data is None else json.dumps(data),
                headers,
            )
            r = conn.getresponse()
            r.read()
            conn.close()
            return r

        for path in ["/catalog", "/state", "/app.js", "/video/" + "a" * 24 + ".mp4"]:
            self.assertEqual(req(path).status, 403)
        pair.issue(server.addr)
        body = {"ticket": pair.ticket}
        self.assertEqual(req("/pair", body, Origin="http://example.org").status, 403)
        res = req("/pair", body)
        self.assertEqual(res.status, 204)
        cookie = res.getheader("Set-Cookie").split(";")[0]
        self.assertEqual(req("/state", Cookie=cookie).status, 200)
        self.assertEqual(req("/pair", body).status, 403)
        self.assertEqual(
            req("/render", {}, Cookie=cookie, Origin="http://example.org").status, 403
        )
        self.assertEqual(req("/state", Cookie=cookie, Host="example.org").status, 403)


if __name__ == "__main__":
    unittest.main()
