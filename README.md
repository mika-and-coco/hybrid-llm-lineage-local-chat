# hybrid-llm-lineage-local-chat

Zenn の記事「金融の情報系 DWH で考える準ハイブリッド LLM：解析はクラウド、問い合わせはローカルの gemma4 12B」の、見本・道具・実行記録です。

- クラウドの AI（Claude Code、モデルは Claude Opus 5.5）が、見本のプログラムを解析して設計書とリネージを作る
- ローカルの LLM（Ollama の `gemma4:12b-it-qat`）が、その結果を引くチャット画面で問い合わせに答える
- ローカルの LLM の答えを、スキル（答え方の手順書）で 4 つの版まで直し、そのたびに採点した

## 先に知っておいてほしいこと

- 見本は架空の地方銀行「C 銀行」の情報系 DWH で、この記事のために作ったものです。実在のシステムのコードやデータは入っていません。
- 見本には、不具合 10 件と情報セキュリティの不備 8 件をわざと仕込んであります（平文のパスワードの書き方など。値は作り物です）。正解は `answer_key/defects.csv` にあります。
- JP1・HULFT の定義は公式マニュアルの書式で書きましたが、実機では動かしていません。
- 答えの採点は、人ではなく Claude Opus の採点役が行いました。質問を作ったのも Claude Opus です。

## 中身

| 場所 | 中身 |
|---|---|
| `sample/` | 見本の資産（DDL、PL/SQL 42 本、シェル、JP1 のユニット定義、HULFT の管理情報） |
| `answer_key/` | 見本の正解（表・プログラム・リネージ・仕込み）。解析には渡していない |
| `src/gen/` | 見本の台帳・DDL・ジョブ定義・転送定義を書き出す道具 |
| `kit/` | 解析に使ったスキルと道具。`plsql-reverse/` は Claude Code のスキル（AI が読む手順書）、`analysis_CLAUDE.md` は解析の作業フォルダに置く進め方、ほかは AI を使わない道具 |
| `src/analysis/` | 解析の作業フォルダを作る道具（`prepare_analysis.py`）、解析の結果を補う道具、トークンと金額を数える道具 |
| `runs/analysis/` | 解析の結果（`ai/` が AI の出力、`mech/` と `supp/` が AI を使わない道具の出力）と、トークンの記録 |
| `src/kb/` | 解析の結果から知識ベース（SQLite）を作る道具 |
| `src/chat/` | 問い合わせの部品（検索の道具、振り分けと要約、スキルの仕組み、機械の点検、画面） |
| `skills/` | 問い合わせのスキル 6 つ（4 回目の版） |
| `data/` | 質問集 4 つ、採点の決まり（`chat_rubric.md`）、単価 |
| `src/eval/` | 質問集を流す道具、伏せた採点の束を作って集計する道具 |
| `runs/eval/` | 問い合わせの実行記録。`skill_v1`〜`skill_v4` は各回のスキルと部品の控え |
| `runs/score/` | 採点の記録（リネージ、仕込み、答えの伏せた採点） |
| `tests/` | 自動テスト |

## 動かし方

Python 3.11 以上（標準ライブラリだけ）。プロジェクトの直下で流します。

```bash
# 1. 知識ベースを作る（out/kb.sqlite）
python -X utf8 src/kb/build_kb.py

# 2. テスト（LLM は使わない）
python -X utf8 -m unittest discover -s tests

# 3. 記事の採点の数字を、記録から集計し直す（LLM は使わない）
python -X utf8 src/eval/chat_compare.py tally runs/score/chat_blind_N runs/score/chat_blind_N/score_0*.jsonl
```

ここから先は Ollama が要ります。`gemma4:12b-it-qat` を入れ、接続先を環境変数 `OLLAMA_URL` で指定します（既定は `http://127.0.0.1:11435`。この PC 自身以外の接続先には送らずに止まります）。

```bash
# 4. 画面を起こす（http://127.0.0.1:8765/）
python -X utf8 -m src.chat.server

# 5. 質問集を流す（スキルなし／スキルあり）
python -X utf8 src/eval/run_eval.py . --questions questions_round4.csv --tag baseN
python -X utf8 src/eval/run_eval.py . --skills --questions questions_round4.csv --tag skill4N
```

モデルを替えるときは `OLLAMA_MODEL` を指定します。Granite 4.2 での追試は、答えの長さの上限を 2 倍にして流しました（日本語 1 文字あたりのトークンが多いため）。

```bash
OLLAMA_MODEL=granite4.2:8b ANSWER_PREDICT_SCALE=2 python -X utf8 src/eval/run_eval.py . --skills --questions questions_round4.csv --tag skill4Ngr
```

画面と道具の詳しい使い方は `src/chat/readme.md` にあります。

## 解析を流す（クラウドの AI）

問い合わせの側は、リポジトリに置いた解析の結果（`runs/analysis/`）で動くので、解析を流し直す必要はありません。自分で流すときは、次の 3 手順です。Claude Code が要ります（記事の解析は、モデルに Claude Opus 5.5 を使いました）。

```bash
# 1. 解析の作業フォルダを作る（AI は使わない。作業フォルダはこのリポジトリの外に置く）
python -X utf8 src/analysis/prepare_analysis.py ../cdwh-analysis

# 2. 作業フォルダで Claude Code を起こす
cd ../cdwh-analysis
claude
```

3. Claude Code に、次のように頼みます。

```text
CDWH の解析を通しで実施してください
```

棚卸し → 個別の設計書 → 全体の設計書 → リネージの 4 段が順に進み、結果は作業フォルダの `output/CDWH/` にできます（リポジトリの `runs/analysis/ai/CDWH/` に当たるもの）。1 段だけ流すときは「CDWH の棚卸しをしてください」のように頼みます。進め方は、作業フォルダの `CLAUDE.md`（`kit/analysis_CLAUDE.md` の写し）に書いてあります。

- 作業フォルダをリポジトリの外に置くのは、見本の正解（`answer_key/`）と記事で使った解析の結果（`runs/analysis/`）を、解析の AI に読ませないためです。リポジトリの中を指定すると、道具は何も作らずに止まります。
- 手順 1 が作る入力（`input/CDWH/`）は、記事の解析に渡した入力と同じ中身です（突き合わせて確かめました）。
- 手順 3 の頼み方では、通しで流して確かめていません。記事の解析は、同じスキルと同じ入力で、1 段ずつ担当（サブエージェント）に指示して流しました。その進め方を `CLAUDE.md` に書き起こしたものです。
- 記事の解析の 5 段目（情報セキュリティと運用定義の点検）は、スキルの外で行ったもので、指示文は入っていません。結果だけが `runs/analysis/ai/seccheck/` にあります。
- 記事の解析は、5 段の合計で約 2 億 8,751 万トークン、2 時間ほどかかりました（5 段目を除く 4 段で約 2 億 7,867 万トークン）。

## 再現できる範囲

| 段 | 再現できるか |
|---|---|
| 見本の生成、知識ベース作り、検索の道具、テスト、採点の集計 | できる（何度流しても同じ結果） |
| gemma4 の答え | 流せるが、答えは流すたびに少し変わる。点数は完全には一致しない |
| Claude Opus の答えと採点 | 同じモデルを使える契約があれば流せる。指示は `runs/score/*/_scorer_prompt.txt`、決まりは `data/chat_rubric.md` |
| 解析（クラウドの AI） | 1〜4 段目（棚卸し〜リネージ）は「解析を流す」の手順で流せるが、出力は流すたびに変わり、約 2.8 億トークンかかる（この頼み方では通しで確かめていない）。5 段目（情報セキュリティと運用定義の点検）の指示は入っていない。記事で使った結果は `runs/analysis/` にある |

## 記事の数字と記録の対応

| 記事の数字 | 記録 |
|---|---|
| 最初の 48 問（スキルなし・1 回目・2 回目、Opus） | `runs/score/chat_blind/summary.csv`、実行記録は `runs/eval/{base36,basefresh,skill36,skillfresh,skill2x36,skill2xfresh}_*` |
| 初見 A の 24 問（3 回目） | `runs/score/chat_blind_H/summary.csv`、`runs/eval/{baseH,skill3H}_*`、質問は `data/questions_holdout.csv` |
| 初見 B の 24 問（4 回目） | `runs/score/chat_blind_N/summary.csv`、`runs/eval/{baseN,skill3N,skill4N}_*`、質問は `data/questions_round4.csv` |
| Granite 4.2 8B での追試（初見 B の 24 問） | `runs/score/chat_blind_G/summary.csv`、`runs/eval/{baseNgr,skill4Ngr}_*`。gemma4 の答えも混ぜて採点し直している |
| 利用方法 6 例の答え | `runs/eval/skill4ex6_20261209.jsonl`（3 回目の版は `skill3ex6_20261209.jsonl`） |
| リネージの正しさ、仕込み 18 件 | `runs/score/lineage_*.csv`、`runs/score/defects_score.csv` |
| 解析のトークンと金額（計算値） | `runs/analysis/ai_usage_by_stage.csv`、`runs/analysis/ai_cost.csv`、単価は `data/prices.csv` |

採点の束（`pack_*.txt`）は書き手を伏せてあり、対応は各フォルダの `_key/key.csv` にあります。

## 記録の中の置き換え

公開にあたり、記録に出ていた作業 PC のフォルダの場所は `<プロジェクト>`・`<解析キット>`・`<ホーム>` に置き換えました。数字と答えの文は変えていません。

## ライセンス

MIT License（`LICENSE`）。
