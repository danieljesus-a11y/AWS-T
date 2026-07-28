"""Testes da plataforma (unittest, stdlib puro).

    python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dammplat import db, driver, exporters, parser, seed  # noqa: E402

CHANNELS = ["MCCH", "SCCH1", "SCCH2", "SCCH3"]


class TestParser(unittest.TestCase):

    def test_extract_columns_basic(self):
        line = "Current DL Free : 1200 600 300 0"
        self.assertEqual(parser.extract_columns(line, value_type="int"),
                         [1200, 600, 300, 0])

    def test_extract_columns_percent(self):
        line = "Current Calc carried traffic RA : 11.8% 5.9% 2.9% 0.0%"
        self.assertEqual(parser.extract_columns(line, strip_suffix="%"),
                         [11.8, 5.9, 2.9, 0.0])

    def test_extract_columns_no_colon(self):
        self.assertEqual(parser.extract_columns("sem separador"), [])

    def test_extract_columns_comma_decimal(self):
        line = "X : 1,5 2,5"
        self.assertEqual(parser.extract_columns(line), [1.5, 2.5])

    def test_extract_columns_non_numeric_becomes_none(self):
        line = "X : 10 N/A 30 --"
        self.assertEqual(parser.extract_columns(line, value_type="int"),
                         [10, None, 30, None])

    def test_parse_full_sample(self):
        result = parser.parse(seed.SAMPLE_OUTPUT, seed.UMAC_RULES, CHANNELS)

        self.assertEqual(set(result), set(CHANNELS))
        # 15 regras devem casar em todos os 4 canais
        for channel in CHANNELS:
            self.assertEqual(len(result[channel]), 15,
                             "canal %s incompleto: %s" % (channel, result[channel]))

        self.assertEqual(result["MCCH"]["dl_free"], 1200)
        self.assertEqual(result["SCCH1"]["dl_free"], 600)
        self.assertEqual(result["MCCH"]["curr_carried_ul_pct"], 45.2)
        self.assertEqual(result["SCCH3"]["ul_opp_linearization"], 0)
        # tipagem por regra respeitada
        self.assertIsInstance(result["MCCH"]["dl_bsch"], int)
        self.assertIsInstance(result["MCCH"]["curr_offered_ra_pct"], float)

    def test_prefix_ambiguity_longest_wins(self):
        """'Current DL BSCH' nao deve ser capturado por 'Current DL B'."""
        rules = [
            {"match_prefix": "Current DL B", "field_name": "curto",
             "value_type": "int"},
            {"match_prefix": "Current DL BSCH", "field_name": "longo",
             "value_type": "int"},
        ]
        result = parser.parse("Current DL BSCH : 100", rules, ["MCCH"])
        self.assertIn("longo", result["MCCH"])
        self.assertNotIn("curto", result["MCCH"])

    def test_parse_scalar_command(self):
        rules = [{"match_prefix": "Temperature", "field_name": "temp",
                  "value_type": "float"}]
        result = parser.parse("Temperature : 42.5", rules, [])
        self.assertEqual(result["_"]["temp"], 42.5)

    def test_parse_empty_inputs(self):
        self.assertEqual(parser.parse("", seed.UMAC_RULES, CHANNELS),
                         {c: {} for c in CHANNELS})

    def test_validate_rules_catches_bad_field(self):
        errors = parser.validate_rules([
            {"match_prefix": "X", "field_name": "9bad"},
            {"match_prefix": "", "field_name": "ok_field"},
            {"match_prefix": "Y", "field_name": "ok_field"},
            {"match_prefix": "Z", "field_name": "z", "value_type": "bogus"},
        ])
        joined = " | ".join(errors)
        self.assertIn("9bad", joined)
        self.assertIn("match_prefix vazio", joined)
        self.assertIn("duplicado", joined)
        self.assertIn("bogus", joined)

    def test_validate_rules_accepts_good(self):
        self.assertEqual(parser.validate_rules(seed.UMAC_RULES), [])


class TestDriverSanitize(unittest.TestCase):

    def test_accepts_normal_payload(self):
        self.assertEqual(driver.sanitize_payload("S99/UMACSTATISTIC"),
                         "S99/UMACSTATISTIC")

    def test_rejects_empty(self):
        with self.assertRaises(driver.DriverError):
            driver.sanitize_payload("   ")

    def test_rejects_control_bytes(self):
        with self.assertRaises(driver.DriverError):
            driver.sanitize_payload("S99/CMD\x00\x07")

    def test_rejects_oversize(self):
        with self.assertRaises(driver.DriverError):
            driver.sanitize_payload("A" * (driver.MAX_PAYLOAD_LEN + 1))

    def test_terminator_not_duplicated(self):
        self.assertEqual(driver._terminate("CMD\r\n"), b"CMD\r\n")
        self.assertEqual(driver._terminate("CMD"), b"CMD\r\n")


class TestExporters(unittest.TestCase):

    def test_tag_escaping_order(self):
        # A barra deve ser escapada primeiro, senao as barras inseridas
        # pelos escapes seguintes seriam re-escapadas.
        self.assertEqual(exporters.escape_tag("a b"), "a\\ b")
        self.assertEqual(exporters.escape_tag("a,b"), "a\\,b")
        self.assertEqual(exporters.escape_tag("a=b"), "a\\=b")
        self.assertEqual(exporters.escape_tag("a\\b"), "a\\\\b")

    def test_field_value_types(self):
        self.assertEqual(exporters.format_field_value(5), "5i")
        self.assertEqual(exporters.format_field_value(5.5), "5.5")
        self.assertEqual(exporters.format_field_value("txt"), '"txt"')

    def test_line_protocol_shape(self):
        samples = [{
            "device_name": "radio-01", "host": "172.16.1.10", "port": 1024,
            "site": "GALEAO", "measurement": "damm_umac_current",
            "series_label": "channel", "series_value": "MCCH",
            "ts_ns": 1700000000000000000,
            "fields": {"dl_free": 1200, "curr_carried_ul_pct": 45.2},
        }]
        line = exporters.to_line_protocol(samples).strip()

        self.assertTrue(line.startswith("damm_umac_current,"))
        self.assertIn("channel=MCCH", line)
        self.assertIn("device=radio-01", line)
        self.assertIn("site=GALEAO", line)
        self.assertIn("dl_free=1200i", line)
        self.assertIn("curr_carried_ul_pct=45.2", line)
        self.assertTrue(line.endswith("1700000000000000000"))
        # exatamente uma linha -- o script original emitia duplicado
        self.assertEqual(len(exporters.to_line_protocol(samples).strip().split("\n")), 1)

    def test_line_protocol_deterministic_field_order(self):
        samples = [{
            "device_name": "d", "host": "h", "port": 1, "measurement": "m",
            "series_label": None, "series_value": "_", "ts_ns": 1,
            "fields": {"z": 1, "a": 2, "m": 3},
        }]
        first = exporters.to_line_protocol(samples)
        for _ in range(5):
            self.assertEqual(exporters.to_line_protocol(samples), first)
        self.assertIn("a=2i,m=3i,z=1i", first)

    def test_prometheus_shape(self):
        samples = [{
            "device_name": "radio-01", "host": "172.16.1.10",
            "measurement": "damm_umac_current", "series_label": "channel",
            "series_value": "MCCH", "ts_ns": 1, "fields": {"dl_free": 1200},
        }]
        out = exporters.to_prometheus(samples, [])
        self.assertIn("# TYPE damm_umac_current_dl_free gauge", out)
        self.assertIn('channel="MCCH"', out)
        self.assertIn("1200", out)


class TestDatabase(unittest.TestCase):

    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        os.unlink(self.path)
        db.init_db(self.path)

    def tearDown(self):
        conn = db.get_conn(self.path)
        conn.close()
        delattr(db._local, "conn_" + self.path)
        for suffix in ("", "-wal", "-shm"):
            try:
                os.unlink(self.path + suffix)
            except OSError:
                pass

    def test_seed_is_idempotent(self):
        first = seed.seed(db_path=self.path)
        second = seed.seed(db_path=self.path)
        self.assertEqual(first["device_id"], second["device_id"])
        self.assertEqual(first["command_id"], second["command_id"])
        self.assertEqual(len(db.list_devices(path=self.path)), 1)
        self.assertEqual(len(db.list_commands(path=self.path)), 1)

    def test_seed_creates_15_rules(self):
        info = seed.seed(db_path=self.path)
        command = db.get_command(info["command_id"], path=self.path)
        self.assertEqual(len(command["rules"]), 15)
        self.assertEqual(command["series_values"], CHANNELS)
        self.assertEqual(command["send_count"], 2)

    def test_end_to_end_parse_to_line_protocol(self):
        info = seed.seed(db_path=self.path)
        command = db.get_command(info["command_id"], path=self.path)

        series = parser.parse(seed.SAMPLE_OUTPUT, command["rules"],
                             command["series_values"])
        points = db.insert_samples(info["device_id"], info["command_id"],
                                   1700000000000000000, series, path=self.path)
        self.assertEqual(points, 4)

        latest = db.latest_samples(path=self.path)
        self.assertEqual(len(latest), 4)

        lines = exporters.to_line_protocol(latest).strip().split("\n")
        self.assertEqual(len(lines), 4)
        for line in lines:
            self.assertIn("damm_umac_current,", line)
            self.assertIn("channel=", line)

    def test_execution_recorded_on_failure(self):
        info = seed.seed(db_path=self.path)
        db.record_execution(info["device_id"], info["command_id"],
                            started_at=1.0, duration_ms=12, status="timeout",
                            error="sem resposta", path=self.path)
        rows = db.list_executions(path=self.path)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "timeout")
        self.assertEqual(rows[0]["error"], "sem resposta")

    def test_bindings_respect_enabled_flag(self):
        info = seed.seed(db_path=self.path)
        self.assertEqual(len(db.list_bindings(path=self.path)), 1)
        db.update_device(info["device_id"], path=self.path, enabled=False)
        self.assertEqual(len(db.list_bindings(path=self.path)), 0)

    def test_cascade_delete_removes_rules(self):
        info = seed.seed(db_path=self.path)
        db.delete_command(info["command_id"], path=self.path)
        self.assertEqual(db.get_rules(info["command_id"], path=self.path), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
