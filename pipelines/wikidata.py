"""Wikidata から、国（P17）が日本の項目を取り出す。

1. Wikidata Query Service（SPARQL）で、P17 が日本（Q17）の項目の QID を集める
2. Wikidata の API（wbgetentities）で、50 件ずつ項目の中身を取る
3. 項目・名前・文・修飾子・記事の行に分けて data/items/*.ndjson.gz に書く
4. 文と修飾子の値に出てくる項目とプロパティの名前を取り、名前の行に足す
"""

import gzip
import json
import logging
import re
import threading
import time
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from typing import TextIO
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request

from shared.fetch import replacing, request

logger = logging.getLogger("pipelines")

# Wikimedia の API は、連絡先の URL を含む User-Agent の利用者に毎分 200 回まで答える。
# 形の合わない User-Agent は毎分 10 回に絞られる
USER_AGENT = "QueriaDatasetWikidata/1.0 (https://github.com/queria-io/dataset-wikidata) python-urllib"
# 毎分 200 回を超えないよう、API の呼び出しを始める間を空ける。1 回に 0.5 秒ほどかかるので、
# 同時に 3 本まで（Wikimedia の勧める上限）送って間隔を詰める
MIN_INTERVAL = 0.31
CONCURRENCY = 3
SPARQL_URL = "https://query.wikidata.org/sparql"
API_URL = "https://www.wikidata.org/w/api.php"

OUTPUT_DIR = Path("data/items")
TABLES = ("item", "label", "statement", "qualifier", "sitelink")

JAPAN_ITEMS_QUERY = "SELECT ?item WHERE { ?item wdt:P17 wd:Q17 . }"
# 名前・説明・別名を取る言語。中国語は簡体・繁体と、どちらでもない zh を別に持つ
LANGUAGES = ("ja", "en", "zh-hans", "zh-hant", "zh", "ko")
# wbgetentities が 1 回で返す項目の上限（ログインしない利用者）
BATCH_SIZE = 50
REQUEST_TIMEOUT = 120
RATE_LIMIT_RETRIES = 30

ENTITY_ID = re.compile(r"^[QP][1-9][0-9]*$")
ENTITY_URL = "http://www.wikidata.org/entity/"
# 時刻の値の暦。古い寺社の創建日などはユリウス暦で入っている
CALENDARS = {"Q1985727": "gregorian", "Q1985786": "julian"}


def _post(url: str, form: dict[str, str]) -> bytes:
    req = Request(
        url,
        data=urlencode(form).encode(),
        headers={"User-Agent": USER_AGENT, "Content-Type": "application/x-www-form-urlencoded"},
    )
    for _ in range(RATE_LIMIT_RETRIES):
        try:
            return request(req, lambda response: response.read(), timeout=REQUEST_TIMEOUT, retries=2)
        except HTTPError as error:
            if error.code != 429:
                raise
            # 回数制限は 1 分ごと。Retry-After の秒数だけ待つ
            wait = int(error.headers.get("Retry-After") or 30) + 1
            logger.info("rate limited, retry in %ds", wait)
            time.sleep(wait)
    raise RuntimeError(f"{url}: still rate limited after {RATE_LIMIT_RETRIES} retries")


def japan_item_ids() -> list[str]:
    """P17 が日本の項目の QID を、番号の順に返す。"""
    body = json.loads(
        _post(SPARQL_URL, {"query": JAPAN_ITEMS_QUERY, "format": "json"})
    )
    ids = {
        binding["item"]["value"].removeprefix(ENTITY_URL)
        for binding in body["results"]["bindings"]
    }
    return sorted((i for i in ids if ENTITY_ID.match(i)), key=_entity_order)


def _entity_order(entity_id: str) -> tuple[str, int]:
    return entity_id[0], int(entity_id[1:])


_pace_lock = threading.Lock()
_next_call = 0.0


def _pace() -> None:
    """前の呼び出しの開始から MIN_INTERVAL 秒たつまで待つ。スレッドをまたいで数える。"""
    global _next_call
    with _pace_lock:
        start = max(time.monotonic(), _next_call)
        _next_call = start + MIN_INTERVAL
    time.sleep(max(0.0, start - time.monotonic()))


def get_entities(ids: list[str], props: str) -> dict[str, dict]:
    """wbgetentities で項目を取る。消えた項目・転送された項目は返さない。"""
    _pace()
    form = {
        "action": "wbgetentities",
        "format": "json",
        "ids": "|".join(ids),
        "props": props,
        "languages": "|".join(LANGUAGES),
    }
    # 読むだけなので maxlag は付けない。Wikidata の maxlag には Query Service の更新の遅れも
    # 入り、数百秒のまま続くことがある
    body = json.loads(_post(API_URL, form))
    if "error" in body:
        raise RuntimeError(f"wbgetentities: {body['error']}")
    return {
        entity_id: entity
        for entity_id, entity in body["entities"].items()
        if "missing" not in entity and entity.get("id") == entity_id
    }


def batches(ids: list[str], size: int = BATCH_SIZE) -> Iterator[list[str]]:
    for start in range(0, len(ids), size):
        yield ids[start : start + size]


def fetch_batches(
    executor: ThreadPoolExecutor,
    fetch: Callable[[list[str], str], dict[str, dict]],
    ids: list[str],
    props: str,
) -> Iterator[tuple[list[str], dict[str, dict]]]:
    """ids を 50 件ずつ並行して取り、元の順に返す。"""
    chunks = list(batches(ids))
    yield from zip(chunks, executor.map(lambda chunk: fetch(chunk, props), chunks))


def snak_value(snak: dict) -> dict:
    """snak の値を、型によらず同じ列に入れる。値の無い snak（somevalue・novalue）は value が NULL。"""
    row = {
        "snak_type": snak["snaktype"],
        "data_type": snak.get("datatype"),
        "value": None,
        "time_precision": None,
        "calendar": None,
        "unit": None,
        "latitude": None,
        "longitude": None,
        "language": None,
    }
    datavalue = snak.get("datavalue")
    if snak["snaktype"] != "value" or datavalue is None:
        return row
    value = datavalue["value"]
    match datavalue["type"]:
        case "wikibase-entityid":
            row["value"] = value.get("id")
        case "string":
            row["value"] = value
        case "monolingualtext":
            row["value"] = value["text"]
            row["language"] = value["language"]
        case "time":
            row["value"] = value["time"].removeprefix("+")
            row["time_precision"] = value["precision"]
            row["calendar"] = CALENDARS.get(value.get("calendarmodel", "").removeprefix(ENTITY_URL))
        case "quantity":
            row["value"] = value["amount"].removeprefix("+")
            unit = value.get("unit", "1")
            row["unit"] = None if unit == "1" else unit.removeprefix(ENTITY_URL)
        case "globecoordinate":
            # 地球の上の座標だけを緯度・経度に入れる（月・火星の座標もある）
            row["value"] = f"{value['latitude']},{value['longitude']}"
            if value.get("globe") == ENTITY_URL + "Q2":
                row["latitude"] = value["latitude"]
                row["longitude"] = value["longitude"]
        case _:
            row["value"] = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return row


def label_rows(entity: dict) -> Iterator[dict]:
    qid = entity["id"]
    for kind, key in (("label", "labels"), ("description", "descriptions")):
        for language in LANGUAGES:
            text = entity.get(key, {}).get(language)
            if text:
                yield {"id": qid, "kind": kind, "language": language, "ordinal": 0, "text": text["value"]}
    for language in LANGUAGES:
        for ordinal, alias in enumerate(entity.get("aliases", {}).get(language, [])):
            yield {"id": qid, "kind": "alias", "language": language, "ordinal": ordinal, "text": alias["value"]}


def entity_rows(entity: dict) -> dict[str, list[dict]]:
    """1 項目を、表ごとの行に分ける。"""
    qid = entity["id"]
    claims = entity.get("claims", {})
    sitelinks = entity.get("sitelinks", {})
    labels = entity.get("labels", {})
    descriptions = entity.get("descriptions", {})
    statements = []
    qualifiers = []
    for prop in sorted(claims, key=_entity_order):
        for ordinal, claim in enumerate(claims[prop]):
            statements.append(
                {
                    "statement_id": claim["id"],
                    "id": qid,
                    "property": prop,
                    "ordinal": ordinal,
                    "rank": claim["rank"],
                    **snak_value(claim["mainsnak"]),
                }
            )
            for qualifier_prop in claim.get("qualifiers-order", []):
                for q_ordinal, snak in enumerate(claim["qualifiers"][qualifier_prop]):
                    qualifiers.append(
                        {
                            "statement_id": claim["id"],
                            "property": qualifier_prop,
                            "ordinal": q_ordinal,
                            **snak_value(snak),
                        }
                    )
    return {
        "item": [
            {
                "id": qid,
                "label_ja": labels.get("ja", {}).get("value"),
                "label_en": labels.get("en", {}).get("value"),
                "description_ja": descriptions.get("ja", {}).get("value"),
                "sitelink_count": len(sitelinks),
                "modified": entity.get("modified"),
                "revision_id": entity.get("lastrevid"),
            }
        ],
        "label": list(label_rows(entity)),
        "statement": statements,
        "qualifier": qualifiers,
        "sitelink": [
            {"id": qid, "site": site, "title": link["title"], "url": link.get("url")}
            for site, link in sorted(sitelinks.items())
        ],
    }


def referenced_ids(rows: dict[str, list[dict]]) -> set[str]:
    """文と修飾子に出てくる項目とプロパティの ID。"""
    ids = set()
    for table in ("statement", "qualifier"):
        for row in rows[table]:
            ids.add(row["property"])
            if row["data_type"] in ("wikibase-item", "wikibase-property") and row["value"]:
                ids.add(row["value"])
            if row["unit"]:
                ids.add(row["unit"])
    return {i for i in ids if ENTITY_ID.match(i)}


def _write(out: TextIO, rows: Iterable[dict]) -> int:
    count = 0
    for row in rows:
        out.write(json.dumps(row, ensure_ascii=False))
        out.write("\n")
        count += 1
    return count


def download_items(
    ids: list[str] | None = None,
    output_dir: Path = OUTPUT_DIR,
    fetch: Callable[[list[str], str], dict[str, dict]] = get_entities,
) -> dict[str, int]:
    """日本の項目を取り、表ごとの ndjson.gz を書き直す。0 件なら前回の出力を残す。"""
    ids = japan_item_ids() if ids is None else ids
    logger.info("%d items", len(ids))
    output_dir.mkdir(parents=True, exist_ok=True)
    counts = dict.fromkeys(TABLES, 0)
    with ExitStack() as stack:
        # 例外のときは送っていない呼び出しを取り消して抜ける
        executor = stack.enter_context(ThreadPoolExecutor(CONCURRENCY))
        stack.callback(executor.shutdown, wait=False, cancel_futures=True)
        outs = {
            table: stack.enter_context(
                gzip.open(stack.enter_context(replacing(output_dir / f"{table}.ndjson.gz")), "wt", encoding="utf-8")
            )
            for table in TABLES
        }
        seen = set()
        referenced = set()
        item_props = "info|labels|descriptions|aliases|claims|sitelinks/urls"
        for number, (batch, entities) in enumerate(fetch_batches(executor, fetch, ids, item_props), 1):
            for qid in batch:
                entity = entities.get(qid)
                if entity is None:
                    continue
                seen.add(qid)
                rows = entity_rows(entity)
                referenced |= referenced_ids(rows)
                for table, table_rows in rows.items():
                    counts[table] += _write(outs[table], table_rows)
            if number % 200 == 0:
                logger.info("%d / %d items", min(number * BATCH_SIZE, len(ids)), len(ids))
        if not seen:
            raise RuntimeError("no items")

        # 日本の項目に無い、値として出てくる項目とプロパティは、名前と説明だけを持つ
        others = sorted(referenced - seen, key=_entity_order)
        logger.info("%d referenced entities", len(others))
        for batch, entities in fetch_batches(executor, fetch, others, "labels|descriptions"):
            for entity_id in batch:
                entity = entities.get(entity_id)
                if entity is not None:
                    counts["label"] += _write(
                        outs["label"], (r for r in label_rows(entity) if r["kind"] != "alias")
                    )
    logger.info("rows: %s", counts)
    return counts
