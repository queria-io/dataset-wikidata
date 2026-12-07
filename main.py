"""Wikidata のデータパイプライン。

1. items: 国（P17）が日本の項目を Wikidata から取る
2. dbt:   dbt ビルド
"""

import logging

from dbt.cli.main import dbtRunner

from pipelines.wikidata import download_items

# dbt を import した時点で、依存先の snowplow_tracker が basicConfig() を呼んでルートロガーに
# ハンドラを付ける。後から呼ぶ basicConfig は効かないので、force で付け直す
logging.basicConfig(level=logging.INFO, format="%(message)s", force=True)
logger = logging.getLogger("pipelines")


def dbt_build():
    dbt = dbtRunner()
    for command in (["deps"], ["build"]):
        result = dbt.invoke(command)
        if not result.success:
            raise SystemExit(f"dbt {' '.join(command)} failed")


def main():
    logger.info("1/2: items (Wikidata)")
    download_items()

    logger.info("2/2: dbt build")
    dbt_build()


if __name__ == "__main__":
    main()
