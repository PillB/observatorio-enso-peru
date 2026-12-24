"""Un cambio de contrato no debe tumbar la corrida ni ocultar un día posterior."""
import json
import unittest

from enso.senamhi_idesep import read_maps


def layer(rows):
    return json.dumps({"type": "FeatureCollection", "features": rows}).encode()


class TestGeoServerDrift(unittest.TestCase):
    def test_bad_second_map_invalidates_partial_notice(self):
        first = layer([{"properties": {"nivel": "Nivel 2"}}])
        for invalid in (None, "error", {}, {"properties": None}, {"properties": ["err"]},
                        {"properties": "error"}, 5):
            with self.subTest(invalid=invalid):
                stream = iter([first, layer([invalid]), layer([])])
                maps, reason = read_maps(lambda _: next(stream), 533, 2026)
                self.assertEqual([], maps)
                self.assertIn("mapa 2", reason)
                self.assertIn("533-2026", reason)

    def test_valid_empty_terminator_and_bom(self):
        stream = iter([b"\xef\xbb\xbf" + layer([{"properties": {"nivel": "Nivel 4"}}]), layer([])])
        maps, reason = read_maps(lambda _: next(stream), 533, 2026)
        self.assertEqual("", reason)
        self.assertEqual([3], maps[0]["ranks"])

    def test_non_geojson(self):
        for payload in (b"<html>OK</html>", b"{}", b"\xff", b'{"features":{}}'):
            with self.subTest(payload=payload):
                maps, reason = read_maps(lambda _: payload, 7, 2026)
                self.assertFalse(maps)
                self.assertIn("mapa 1", reason)
