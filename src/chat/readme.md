# 問い合わせ画面（ローカル LLM × 検索の道具）

解析の結果（`runs/analysis` のリネージ CSV・補い・点検・JP1 の機械出力・設計書）を SQLite の知識ベースにし、
検索の道具がつながりをたどり、ローカルの LLM（別の PC の gemma4 12B）は「質問 → 道具と対象」と「検索結果 → 答えの文章」だけを受け持ちます。

Python は `python`（3.11、標準ライブラリだけ）。以下はプロジェクトの直下（`<プロジェクト>`）で流します。

## 1. 知識ベースを作る

```powershell
python -X utf8 src\kb\build_kb.py
```

`out\kb.sqlite` ができ、表ごとの件数が出ます。何度流しても同じものができます。
読むのは `runs/analysis` の決められたファイルだけで、`answer_key/`・`src/gen/`・`sample/` は読みません。
受信ファイル → `STG_` の表 は解析では【不明】なので、`supp/ctl_columns.csv` で補い、補った行は印を「補い」にしています。

## 2. 別の PC の Ollama につなぐ（SSH の転送）

別の窓で開いたままにします。

```powershell
ssh -o BatchMode=yes -o ConnectTimeout=10 -o ExitOnForwardFailure=yes -N -L 11435:127.0.0.1:11434 <利用者>@<別の PC のアドレス>
```

（`<利用者>` と `<別の PC のアドレス>` は、自分の環境のものに置き換えます。同じ PC で Ollama を動かすなら、転送は要らず `OLLAMA_URL=http://127.0.0.1:11434` を指定します。）

この間、この PC の `http://127.0.0.1:11435` が別の PC の Ollama になります。
環境変数で変えられます: `OLLAMA_URL`（既定 `http://127.0.0.1:11435`）、`OLLAMA_MODEL`（既定 `gemma4:12b-it-qat`）、`OLLAMA_NUM_CTX`（既定 8192）。
`OLLAMA_URL` がこの PC 自身（127.0.0.1 / localhost）でないときは、送らずに例外にします。

## 3. サーバーを起こす

```powershell
python -X utf8 -m src.chat.server
```

ブラウザで `http://127.0.0.1:8765/` を開きます。利用例のボタン 6 つ（影響調査・出どころ・障害対応・不備の照会・引き継ぎ・PR の判断）で質問文が入ります。
最初の 1 回はモデルの読み込みで 1 分ほどかかります。止めるときは Ctrl+C。

コマンド行から 1 問だけ聞くとき:

```powershell
python -X utf8 -c "from src.chat.engine import ask; r = ask('D06_010 が異常終了しました。流し直しの注意は？'); print(r['answer'])"
```

道具だけを流すとき（LLM を使わない）:

```powershell
python -X utf8 src\chat\tools.py origin "risk_loan_<対象月>.csv.DOUBTFUL_AMT"
```

PR の判断（`pr_review`）は、変える対象を `;` でつないで渡します。質問に「PR」「プルリクエスト」「レビュー」「マージ」があると、この道具に振り分けます。結果は、名寄せの結果・影響の範囲の合計（値と条件、送信ファイルと送り先。当局向けに印）・テストで流し直すジョブ（実行の順）・変える対象に付いた既知の指摘・【推測】【不明】の印のあるつながり・確かめることの一覧です。通してよいかの判断はしません（決めるのは人）。

```powershell
python -X utf8 src\chat\tools.py pr_review "PRC_DWH_LOAN_BALANCE;DWH_LOAN_BALANCE_DAILY.OVERDUE_AMT"
```

## 4. テスト（LLM を使わない）

```powershell
python -X utf8 -m unittest discover -s tests -v
```

## 記録

- `runs/chat/llm_calls.jsonl`: LLM の呼び出しごとに 1 行（時刻、接続先のホスト、モデル、入力・出力のトークン数、読み込み・入力・生成の秒数）
- `runs/chat/asks.jsonl`: 1 問ごとに 1 行（質問、選ばれた道具と対象、引き当ての経過、検索結果、答え、各段の秒数）

## ファイル

| ファイル | 役割 |
|---|---|
| `src/kb/build_kb.py` | 知識ベースを作る |
| `src/chat/tools.py` | 検索の道具（`resolve`・`impact`・`origin`・`job_trouble`・`findings`・`handover`・`pr_review`）と、LLM に渡す大きさ（2,500 文字）に切る `compact` |
| `src/chat/llm.py` | Ollama の呼び出し（この PC 自身以外へは送らない守りと、呼び出しの記録） |
| `src/chat/engine.py` | `ask(質問)`: 振り分け → 道具 → 答え。振り分けの JSON が使えないときは語による振り分けに落とす |
| `src/chat/server.py` | 1 ページの画面（`127.0.0.1:8765`、外の CDN を読まない） |
| `tests/test_chat.py` | テスト |
