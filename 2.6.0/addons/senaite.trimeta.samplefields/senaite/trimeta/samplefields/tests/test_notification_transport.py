# -*- coding: utf-8 -*-
"""Serveur SMTP synthetique: boucle locale, port ephemere, aucune livraison."""
import threading
import unittest
try:
    import socketserver
except ImportError:
    import SocketServer as socketserver

from senaite.trimeta.samplefields import notification_queue as queue
from senaite.trimeta.samplefields.notification_transport import attempt
from senaite.trimeta.samplefields.inventory import Refused


class Sink(socketserver.StreamRequestHandler):
    def reply(self, value):
        self.wfile.write(value+b"\r\n")
        self.wfile.flush()

    def handle(self):
        self.request.settimeout(5)
        self.reply(b"220 qa.invalid synthetic sink")
        while True:
            line = self.rfile.readline(4096)
            if not line:
                return
            command = line.upper()
            if command.startswith((b"EHLO ", b"HELO ")):
                self.reply(b"250 qa.invalid")
            elif command.startswith(b"MAIL FROM:"):
                self.server.commands.append(line)
                self.reply(b"250 OK")
            elif command.startswith(b"RCPT TO:"):
                self.server.commands.append(line)
                if self.server.scenario == "reject":
                    self.reply(b"550 synthetic refusal")
                else:
                    self.reply(b"250 OK")
            elif command == b"DATA\r\n":
                self.reply(b"354 synthetic input")
                body = []
                while True:
                    data = self.rfile.readline(4096)
                    if not data:
                        return
                    if data == b".\r\n":
                        break
                    body.append(data)
                self.server.messages.append(b"".join(body))
                if self.server.scenario == "drop":
                    return
                if self.server.scenario == "data_reject":
                    self.reply(b"451 synthetic rejection")
                else:
                    self.reply(b"250 synthetic accepted")
            else:
                self.reply(b"500 unsupported synthetic command")


class TestNotificationTransport(unittest.TestCase):
    def run_attempt(self, scenario):
        server = socketserver.TCPServer(("127.0.0.1", 0), Sink)
        server.scenario, server.commands, server.messages = scenario, [], []
        thread = threading.Thread(target=server.serve_forever)
        thread.daemon = True
        thread.start()
        try:
            store = queue.fresh()
            alert = dict(category="stock", reference="PRIVATE-QA-REFERENCE",
                         state_code="low", date="")
            row = queue.enqueue(store, alert, "2026-12-17", "qa_sink", 0, "qa", "now")
            row = queue.claim(store, row["id"], 1, "a"*32, 3, "qa", "now")
            result, reason = attempt(row, server.server_address[1])
            self.assertEqual(store["revision"], 2)
            queue.finish(store, row["id"], 2, row["token"], result, reason, "qa", "now")
            self.assertEqual(store["items"][row["id"]]["state"], result)
            self.assertEqual(len(server.commands), 2)
            self.assertIn(b"qa-sender@example.invalid", server.commands[0])
            self.assertIn(b"qa-recipient@example.invalid", server.commands[1])
            if server.messages:
                self.assertEqual(len(server.messages), 1)
                self.assertNotIn(b"PRIVATE-QA-REFERENCE", server.messages[0])
                self.assertIn(b"Synthetic fixture only.", server.messages[0])
            return result, len(server.messages), store, row
        finally:
            server.shutdown()
            server.server_close()
            thread.join(6)

    def test_accept(self):
        result, count, store, row = self.run_attempt("accept")
        self.assertEqual((result, count), ("simulated_success", 1))
        with self.assertRaises(Refused):
            queue.claim(store, row["id"], 3, "b"*32, 3, "qa", "now")

    def test_refusal_before_data(self):
        result, count, store, row = self.run_attempt("reject")
        self.assertEqual((result, count), ("failed_before_send", 0))
        queue.claim(store, row["id"], 3, "b"*32, 3, "qa", "now")

    def test_lost_final_response(self):
        result, count, store, row = self.run_attempt("drop")
        self.assertEqual((result, count), ("uncertain", 1))
        with self.assertRaises(Refused):
            queue.claim(store, row["id"], 3, "b"*32, 3, "qa", "now")

    def test_data_rejection_is_conservative(self):
        result, count, store, row = self.run_attempt("data_reject")
        self.assertEqual((result, count), ("uncertain", 1))

    def test_invalid_route(self):
        with self.assertRaises(Refused):
            attempt(dict(route="live", state="in_flight"), 2525)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestNotificationTransport)
