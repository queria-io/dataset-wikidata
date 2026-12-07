import gzip
import json
import tempfile
import unittest
from pathlib import Path

from pipelines import wikidata


def snak(prop, datatype, datavalue=None, snaktype="value"):
    s = {"snaktype": snaktype, "property": prop, "datatype": datatype}
    if datavalue is not None:
        s["datavalue"] = datavalue
    return s


KOKUGIKAN = {
    "type": "item",
    "id": "Q176821",
    "modified": "2026-11-01T00:00:00Z",
    "lastrevid": 1,
    "labels": {"ja": {"language": "ja", "value": "両国国技館"}, "en": {"language": "en", "value": "Ryōgoku Kokugikan"}},
    "descriptions": {"ja": {"language": "ja", "value": "東京都墨田区にある競技場"}},
    "aliases": {"ko": [{"language": "ko", "value": "료고쿠"}], "ja": [{"language": "ja", "value": "国技館"}, {"language": "ja", "value": "両国"}]},
    "sitelinks": {
        "jawiki": {"site": "jawiki", "title": "両国国技館", "url": "https://ja.wikipedia.org/wiki/%E4%B8%A1%E5%9B%BD%E5%9B%BD%E6%8A%80%E9%A4%A8"},
        "enwiki": {"site": "enwiki", "title": "Ryōgoku Kokugikan", "url": "https://en.wikipedia.org/wiki/Ry%C5%8Dgoku_Kokugikan"},
    },
    "claims": {
        "P625": [{
            "id": "Q176821$A", "rank": "normal",
            "mainsnak": snak("P625", "globe-coordinate", {"type": "globecoordinate", "value": {
                "latitude": 35.696944, "longitude": 139.793333, "globe": "http://www.wikidata.org/entity/Q2"}}),
        }],
        "P31": [{
            "id": "Q176821$B", "rank": "preferred",
            "mainsnak": snak("P31", "wikibase-item", {"type": "wikibase-entityid", "value": {"id": "Q483110"}}),
            "qualifiers-order": ["P580"],
            "qualifiers": {"P580": [snak("P580", "time", {"type": "time", "value": {
                "time": "+1985-01-09T00:00:00Z", "precision": 11,
                "calendarmodel": "http://www.wikidata.org/entity/Q1985727"}})]},
        }],
        "P2049": [{
            "id": "Q176821$C", "rank": "normal",
            "mainsnak": snak("P2049", "quantity", {"type": "quantity", "value": {
                "amount": "+100", "unit": "http://www.wikidata.org/entity/Q11573"}}),
        }],
        "P576": [{"id": "Q176821$D", "rank": "normal", "mainsnak": snak("P576", "time", snaktype="novalue")}],
    },
}


class EntityRowsTest(unittest.TestCase):
    def test_item(self):
        rows = wikidata.entity_rows(KOKUGIKAN)
        self.assertEqual(rows["item"][0]["label_ja"], "両国国技館")
        self.assertEqual(rows["item"][0]["sitelink_count"], 2)
        self.assertEqual([r["site"] for r in rows["sitelink"]], ["enwiki", "jawiki"])

    def test_labels(self):
        labels = [(r["kind"], r["language"], r["ordinal"], r["text"]) for r in wikidata.entity_rows(KOKUGIKAN)["label"]]
        self.assertIn(("alias", "ja", 1, "両国"), labels)
        self.assertIn(("label", "en", 0, "Ryōgoku Kokugikan"), labels)
        self.assertIn(("alias", "ko", 0, "료고쿠"), labels)

    def test_statements_in_property_order(self):
        statements = wikidata.entity_rows(KOKUGIKAN)["statement"]
        self.assertEqual([s["property"] for s in statements], ["P31", "P576", "P625", "P2049"])
        by_prop = {s["property"]: s for s in statements}
        self.assertEqual(by_prop["P31"]["value"], "Q483110")
        self.assertEqual(by_prop["P31"]["rank"], "preferred")
        self.assertEqual((by_prop["P625"]["latitude"], by_prop["P625"]["longitude"]), (35.696944, 139.793333))
        self.assertEqual((by_prop["P2049"]["value"], by_prop["P2049"]["unit"]), ("100", "Q11573"))
        self.assertEqual((by_prop["P576"]["snak_type"], by_prop["P576"]["value"]), ("novalue", None))

    def test_qualifier(self):
        [q] = wikidata.entity_rows(KOKUGIKAN)["qualifier"]
        self.assertEqual(
            (q["statement_id"], q["value"], q["time_precision"], q["calendar"]),
            ("Q176821$B", "1985-01-09T00:00:00Z", 11, "gregorian"),
        )

    def test_coordinate_off_earth_has_no_lat_lon(self):
        row = wikidata.snak_value(snak("P625", "globe-coordinate", {"type": "globecoordinate", "value": {
            "latitude": 1.0, "longitude": 2.0, "globe": "http://www.wikidata.org/entity/Q405"}}))
        self.assertEqual((row["value"], row["latitude"]), ("1.0,2.0", None))

    def test_julian_date(self):
        row = wikidata.snak_value(snak("P571", "time", {"type": "time", "value": {
            "time": "+0593-00-00T00:00:00Z", "precision": 9,
            "calendarmodel": "http://www.wikidata.org/entity/Q1985786"}}))
        self.assertEqual((row["value"], row["calendar"]), ("0593-00-00T00:00:00Z", "julian"))

    def test_referenced_ids(self):
        ids = wikidata.referenced_ids(wikidata.entity_rows(KOKUGIKAN))
        self.assertEqual(ids, {"P31", "P576", "P625", "P2049", "P580", "Q483110", "Q11573"})


class DownloadTest(unittest.TestCase):
    def test_keeps_input_order_across_batches(self):
        ids = [f"Q{n}" for n in range(1, 160)]

        def fake_fetch(batch, props):
            return {i: {"id": i, "labels": {"ja": {"value": i}}} for i in batch}

        with tempfile.TemporaryDirectory() as tmp:
            wikidata.download_items(ids, Path(tmp), fetch=fake_fetch)
            with gzip.open(Path(tmp) / "item.ndjson.gz", "rt") as f:
                self.assertEqual([json.loads(line)["id"] for line in f], ids)

    def test_writes_tables_and_referenced_labels(self):
        def fake_fetch(ids, props):
            entities = {"Q176821": KOKUGIKAN, "P31": {"id": "P31", "labels": {"ja": {"value": "分類"}}}}
            return {i: entities[i] for i in ids if i in entities}

        with tempfile.TemporaryDirectory() as tmp:
            counts = wikidata.download_items(["Q176821", "Q999999999"], Path(tmp), fetch=fake_fetch)
            self.assertEqual(counts["item"], 1)
            with gzip.open(Path(tmp) / "label.ndjson.gz", "rt") as f:
                labels = [json.loads(line) for line in f]
            self.assertIn({"id": "P31", "kind": "label", "language": "ja", "ordinal": 0, "text": "分類"}, labels)

    def test_keeps_previous_output_when_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "item.ndjson.gz").write_bytes(b"previous")
            with self.assertRaises(RuntimeError):
                wikidata.download_items(["Q1"], Path(tmp), fetch=lambda ids, props: {})
            self.assertEqual((Path(tmp) / "item.ndjson.gz").read_bytes(), b"previous")


if __name__ == "__main__":
    unittest.main()
