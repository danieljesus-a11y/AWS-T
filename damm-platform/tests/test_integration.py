"""Integracao ponta a ponta: radio falso -> driver -> parser -> API -> exporters.

Sobe o radio simulado e o servidor HTTP em threads, exercita a API real por
socket e encerra. Sem dependencias externas.

    python3 -m unittest tests.test_integration -v
"""

from __future__ import annotations

import json
import os
import socketserver
import sys
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from dammplat import api, db, seed  # noqa: E402
from fake_radio import Handler as RadioHandler  # noqa: E402

TOKEN = "test-token-123"


class _Radio(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class TestIntegration(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        fd, cls.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        os.unlink(cls.db_path)
        db.init_db(cls.db_path)

        # radio simulado em porta efemera
        cls.radio = _Radio(("127.0.0.1", 0), RadioHandler)
        cls.radio_port = cls.radio.server_address[1]
        threading.Thread(target=cls.radio.serve_forever, daemon=True).start()

        # API em porta efemera, com token
        cls.server = api.build_server("127.0.0.1", 0, db_path=cls.db_path,
                                      auth_token=TOKEN)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close()
        cls.radio.shutdown(); cls.radio.server_close()
        for suffix in ("", "-wal", "-shm"):
            try:
                os.unlink(cls.db_path + suffix)
            except OSError:
                pass

    # ---- helpers ----

    def call(self, path, method="GET", body=None, token=TOKEN, raw=False):
        url = "http://127.0.0.1:%d%s" % (self.port, path)
        data = json.dumps(body).encode() if body is not None else None
        req = Request(url, data=data, method=method)
        if token:
            req.add_header("X-Auth-Token", token)
        if data:
            req.add_header("Content-Type", "application/json")
        with urlopen(req, timeout=30) as res:
            text = res.read().decode()
        return text if raw else json.loads(text)

    # ---- testes (ordenados por nome) ----

    def test_01_auth_is_enforced(self):
        with self.assertRaises(HTTPError) as ctx:
            self.call("/api/devices", token=None)
        self.assertEqual(ctx.exception.code, 401)

    def test_02_health(self):
        health = self.call("/health")
        self.assertEqual(health["status"], "ok")

    def test_03_create_device_and_command(self):
        dev = self.call("/api/devices", "POST", {
            "name": "radio-sim", "host": "127.0.0.1",
            "port": self.radio_port, "site": "LAB", "wake_sequence": "!",
            "timeout_s": 5})
        TestIntegration.device_id = dev["id"]

        cmd = self.call("/api/commands", "POST", {
            "name": "umac-sim", "payload": "S99/UMACSTATISTIC",
            "measurement": "damm_umac_current", "series_label": "channel",
            "series_values": ["MCCH", "SCCH1", "SCCH2", "SCCH3"],
            "send_count": 2, "wake_delay_ms": 100, "send_delay_ms": 100,
            "interval_s": 60, "rules": seed.UMAC_RULES})
        TestIntegration.command_id = cmd["id"]

        self.call("/api/bind", "POST", {"device_id": self.device_id,
                                        "command_id": self.command_id})
        self.assertEqual(self.call("/health")["bindings"], 1)

    def test_04_reject_bad_rules(self):
        with self.assertRaises(HTTPError) as ctx:
            self.call("/api/commands", "POST", {
                "name": "ruim", "payload": "X", "measurement": "m",
                "rules": [{"match_prefix": "A", "field_name": "1invalido"}]})
        self.assertEqual(ctx.exception.code, 400)

    def test_05_reject_control_bytes_in_payload(self):
        with self.assertRaises(HTTPError) as ctx:
            self.call("/api/commands", "POST", {
                "name": "ruim2", "payload": "CMD\x00\x07", "measurement": "m"})
        self.assertEqual(ctx.exception.code, 400)

    def test_06_preview_without_touching_radio(self):
        result = self.call("/api/commands/%d/preview" % self.command_id,
                           "POST", {"raw": seed.SAMPLE_OUTPUT})
        self.assertEqual(len(result["fields_matched"]), 15)
        self.assertEqual(result["fields_missing"], [])
        self.assertEqual(result["series"]["MCCH"]["dl_free"], 1200)
        self.assertEqual(result["series"]["SCCH1"]["curr_carried_ul_pct"], 22.1)

    def test_07_execute_against_fake_radio(self):
        report = self.call("/api/execute", "POST", {
            "device_id": self.device_id, "command_id": self.command_id})

        self.assertEqual(report["status"], "ok", report.get("error"))
        self.assertEqual(report["points"], 4)
        self.assertGreater(report["bytes_read"], 0)
        self.assertEqual(report["series"]["MCCH"]["dl_free"], 1200)
        self.assertEqual(report["series"]["SCCH3"]["ul_opp_random_access"], 0)

    def test_08_influx_output_is_not_duplicated(self):
        text = self.call("/influx", raw=True)
        lines = [ln for ln in text.strip().split("\n") if ln]

        # 4 canais -> exatamente 4 linhas. O script original emitia 2x.
        self.assertEqual(len(lines), 4, text)
        self.assertEqual(len(set(lines)), 4, "linhas duplicadas")

        for line in lines:
            self.assertTrue(line.startswith("damm_umac_current,"))
            self.assertIn("device=radio-sim", line)
            self.assertIn("site=LAB", line)
            self.assertIn("channel=", line)
            self.assertRegex(line, r" \d{19}$")   # timestamp em ns

        mcch = [ln for ln in lines if "channel=MCCH" in ln][0]
        self.assertIn("dl_free=1200i", mcch)
        self.assertIn("curr_carried_ul_pct=45.2", mcch)

    def test_09_prometheus_output(self):
        text = self.call("/metrics", raw=True)
        self.assertIn("# TYPE damm_umac_current_dl_free gauge", text)
        self.assertIn('channel="MCCH"', text)
        self.assertIn("damm_platform_executions_total", text)
        self.assertIn('status="ok"', text)

    def test_10_samples_and_executions_query(self):
        samples = self.call("/api/samples?latest=1")["samples"]
        self.assertEqual(len(samples), 4)

        history = self.call("/api/samples?limit=10")["samples"]
        self.assertGreaterEqual(len(history), 4)

        execs = self.call("/api/executions?limit=10")["executions"]
        self.assertGreaterEqual(len(execs), 1)
        self.assertEqual(execs[0]["status"], "ok")

    def test_11_adhoc_payload_execution(self):
        report = self.call("/api/execute", "POST", {
            "device_id": self.device_id, "payload": "S99/UMACSTATISTIC",
            "send_count": 2, "wake_delay_ms": 100, "send_delay_ms": 100})
        self.assertGreater(report["bytes_read"], 0)
        self.assertIn("Current DL Free", report["raw"])

    def test_12_unreachable_device_is_recorded_not_silent(self):
        """O script original saia calado. Aqui a falha fica registrada."""
        dev = self.call("/api/devices", "POST", {
            "name": "radio-morto", "host": "127.0.0.1", "port": 1,
            "timeout_s": 1})

        report = self.call("/api/execute", "POST", {
            "device_id": dev["id"], "command_id": self.command_id,
            "persist": True})

        self.assertNotEqual(report["status"], "ok")
        self.assertIsNotNone(report["error"])
        self.assertEqual(report["points"], 0)

        execs = self.call("/api/executions?limit=5")["executions"]
        failed = [e for e in execs if e["device_name"] == "radio-morto"]
        self.assertTrue(failed, "falha nao foi registrada")
        self.assertIsNotNone(failed[0]["error"])

    def test_13_ui_is_served(self):
        html = self.call("/", raw=True, token=None)
        self.assertIn("Plataforma DAMM", html)
        self.assertIn("Testar regras sem tocar", html)

    def test_14_unknown_route_returns_404(self):
        with self.assertRaises(HTTPError) as ctx:
            self.call("/api/nao-existe")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
