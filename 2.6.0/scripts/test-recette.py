"""Offline regression tests for make recette."""
from email.message import Message
import unittest
from unittest.mock import patch
import recette


class ProbeTest(unittest.TestCase):
    def status(self, code=200, body=b"<html>Page</html>", auth="Basic fake", mime="text/html"):
        with patch("recette.http.client.HTTPSConnection") as connection:
            conn = connection.return_value
            response = conn.getresponse.return_value
            response.read.return_value = body
            response.status = code
            response.headers = Message()
            response.headers["Content-Type"] = mime
            result = recette.probe("127.0.0.1", 8443, None, "samples", auth)
            conn.request.assert_called_once_with("GET", "/senaite/samples",
                                                 headers={"Authorization": auth} if auth else {})
            conn.close.assert_called_once()
            return result

    def test_status(self):
        self.assertEqual("OK", self.status())
        self.assertEqual("HTTP 302", self.status(302))
        self.assertEqual("HTTP 500 (view/pil)", self.status(500, b"view/pil"))
        for bad in (b"Traceback (innermost last)", b"", b'name="__ac_password"'):
            self.assertNotEqual("OK", self.status(body=bad))
        self.assertNotEqual("OK", self.status(mime="application/json"))
        self.assertEqual("OK", self.status(body=b'name="__ac_password"', auth=None))
        self.assertNotEqual("OK", self.status(auth=None))


if __name__ == "__main__":
    unittest.main()
