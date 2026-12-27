# Wikidata

国（P17）が日本の Wikidata の項目を、SQL で引けるようにしたデータセットです。施設・寺社・駅・学校・山・川・町丁・企業などの項目を、Wikidata のデータの形（項目・文・修飾子・名前・記事へのリンク）のまま持ちます。

## 出典と利用条件

[Wikidata](https://www.wikidata.org/) の項目を加工しています。Wikidata の構造化データは [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) で提供されています。

- Queria は、項目の JSON を表に分け、日本語・英語・中国語・韓国語の名前・説明・別名だけを残しています
- 文の出典（reference）は持っていません。出典は各項目のページ（`items.items` の `source_url`）で確認できます

## テーブル

| テーブル | 内容 |
| --- | --- |
| `items.items` | 1 行が 1 項目。QID、日本語・英語の名前、説明、記事のある言語版の数、出典 URL |
| `items.statements` | 1 行が 1 つの文。項目・プロパティ・値・ランク。種類（P31）、座標（P625）、法人番号（P3225）、設立日（P571）などはすべてここにあります |
| `items.qualifiers` | 文に付いた修飾子。期間（P580・P582）や時点（P585）など |
| `items.labels` | 日本語・英語・中国語・韓国語の名前・説明・別名。文の値やプロパティに出てくる項目（「企業」「分類」など）の名前も持ちます |
| `items.sitelinks` | Wikipedia などの各言語版の記事名と URL |
| `items.external_ids` | 外部 ID（法人番号・地方公共団体コード・OpenStreetMap の ID など）と項目の対応。プロパティと値の順に並ぶので、値から項目を速く引けます |

## 使い方

項目の位置と種類を、名前つきで取り出す:

```sql
SELECT
    i.id,
    i.label_ja,
    t.text AS type,
    c.latitude,
    c.longitude,
    i.sitelink_count
FROM wikidata.items.items AS i
JOIN wikidata.items.statements AS c
    ON c.id = i.id AND c.property = 'P625' AND c.rank <> 'deprecated'
LEFT JOIN wikidata.items.statements AS p
    ON p.id = i.id AND p.property = 'P31' AND p.rank <> 'deprecated'
LEFT JOIN wikidata.items.labels AS t
    ON t.id = p.value AND t.kind = 'label' AND t.language = 'ja'
WHERE i.label_ja LIKE '%国技館%';
```

種類（P31）ごとに項目を数える:

```sql
SELECT s.value AS type_id, l.text AS type, count(DISTINCT s.id) AS items
FROM wikidata.items.statements AS s
LEFT JOIN wikidata.items.labels AS l
    ON l.id = s.value AND l.kind = 'label' AND l.language = 'ja'
WHERE s.property = 'P31' AND s.rank <> 'deprecated'
GROUP BY ALL
ORDER BY items DESC
LIMIT 20;
```

法人番号のある企業を取り出す:

```sql
SELECT i.id, i.label_ja, s.value AS corporate_number
FROM wikidata.items.items AS i
JOIN wikidata.items.statements AS s ON s.id = i.id AND s.property = 'P3225'
LIMIT 20;
```

外部の ID（データ型が external-id の文）ごとに、付いている項目を数える。地方公共団体コード（P429）・法人番号（P3225）・OpenStreetMap の ID（P402）などで、ほかのデータセットと結合できます:

```sql
SELECT s.property, l.text AS property_name, count(DISTINCT s.id) AS items
FROM wikidata.items.statements AS s
LEFT JOIN wikidata.items.labels AS l
    ON l.id = s.property AND l.kind = 'label' AND l.language = 'ja'
WHERE s.data_type = 'external-id' AND s.rank <> 'deprecated'
GROUP BY ALL
ORDER BY items DESC
LIMIT 30;
```

地方公共団体コードから項目を引く（P429 は検査数字つきの 6 桁）:

```sql
SELECT i.id, i.label_ja, e.value AS local_government_code
FROM wikidata.items.external_ids AS e
JOIN wikidata.items.items AS i ON i.id = e.id
WHERE e.property = 'P429' AND e.value = '131130';
```

法人番号から会社の項目を引く:

```sql
SELECT e.id, i.label_ja, i.label_en
FROM wikidata.items.external_ids AS e
JOIN wikidata.items.items AS i ON i.id = e.id
WHERE e.property = 'P3225' AND e.value = '1180301018771';
```

施設の名前を中国語（簡体字）・韓国語で引く:

```sql
SELECT id, language, text
FROM wikidata.items.labels
WHERE id = 'Q176821' AND kind = 'label' AND language IN ('zh-hans', 'ko');
```

## 収録範囲と値の読み方

- 収録するのは、国（P17）の文のうち最も高いランクの値に日本（Q17）がある項目です。日本にあっても P17 の無い項目は入りません。人物は国籍（P27）で日本と結びつくため、ほとんど入りません
- 座標の無い項目も入ります。位置を使うときは P625 の文がある項目に絞ってください
- 同じプロパティに値が複数あるときは、ランクが preferred の文があればそれを、無ければ normal の文を使うのが Wikidata の決まりです。deprecated は誤りや古い値として残された文です
- 時刻の値は Wikidata の形（`1985-01-09T00:00:00Z`）のまま持ち、精度を `time_precision`（9 は年、10 は年月、11 は年月日）、暦を `calendar`（gregorian・julian）に持ちます。精度より細かい桁は意味を持ちません。古い寺社の創建日などはユリウス暦の日付です
- 名前・説明・別名は日本語（ja）・英語（en）・中国語（zh-hans・zh-hant・zh）・韓国語（ko）だけです。`items` 表の名前は日本語と英語、説明は日本語だけです

## ビルド

```bash
git clone https://github.com/queria-io/dataset-shared.git shared  # 初回のみ。更新は git -C shared pull
uv sync
bash scripts/build.sh
```

`main.py` が Wikidata Query Service で P17 が日本の項目の QID を集め、Wikidata の API（`wbgetentities`）で 50 件ずつ項目を取ります。API の回数制限（連絡先つきの User-Agent で毎分 200 回）に合わせて、同時に 3 本まで、呼び出しを始める間を空けて送るので、取得に 1 時間ほどかかります。そのあと dbt build で各テーブルを作り直します。Sync は毎日 00:00（JST）に取得し直します。

取得した JSON を表の行に分ける処理は、テスト用の項目で確認できます。

```bash
uv run python -m unittest discover -s tests -p 'test_*.py'
```

## ライセンス

このリポジトリのコードのライセンスは [MIT](LICENSE.md) です。データには適用されません。データの利用条件は、出典の説明を確認してください。
