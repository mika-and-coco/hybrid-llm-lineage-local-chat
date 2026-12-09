# PKG_CTL_COMMON データフロー

> 対象: まとまり 1「実行管理共通」`PKG_CTL_COMMON`。本体 `plsql/pkg_ctl_common.sql:56-256`。根拠は「ファイル名:行番号」。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> 関連: 手順は `30-detail-design.md`、サブシステム全体のつながりは `overall/30-dataflow.md`。

## 1. このパッケージのデータの流れ

```mermaid
flowchart LR
  PD[(CTL_PROC_DATE<br/>処理日付管理)]
  PR[(CTL_PARAM<br/>パラメータ)]
  ARG([呼び出し元の引数<br/>プログラムID・ジョブID・件数・メッセージ など])
  SYS([SYSTIMESTAMP・<br/>SEQ_CTL_RUN_ID・SEQ_CTL_LOG_ID])
  GD[GET_PROC_DATE<br/>処理日]
  GM[GET_PROC_MONTH<br/>月次の対象月]
  GP[GET_PARAM<br/>パラメータ]
  SR[START_RUN<br/>実行開始]
  ER[END_RUN<br/>正常終了]
  FR[FAIL_RUN<br/>異常終了]
  LE[LOG_ERROR<br/>エラーログ]
  RV([戻り値<br/>処理日・対象月・値・実行ID])
  JR[(CTL_JOB_RUN<br/>実行管理)]
  EL[(CTL_ERROR_LOG<br/>エラーログ)]
  LF[/cdwh_処理日.log<br/>エラーログファイル/]
  SO[/プログラムID_日時.log<br/>プログラム実行ログ/]
  PD --> GD
  PD --> GM
  PR --> GP
  GD --> SR
  GD --> LE
  ARG --> SR
  ARG --> ER
  ARG --> FR
  ARG --> LE
  SYS --> SR
  SYS --> LE
  GD --> RV
  GM --> RV
  GP --> RV
  SR --> RV
  SR -->|登録| JR
  ER -->|更新| JR
  FR -->|更新| JR
  FR --> LE
  LE -->|登録| EL
  LE -->|追記| LF
  SR -.->|失敗時 DBMS_OUTPUT| SO
  ER -.-> SO
  FR -.-> SO
  LE -.-> SO
```

### 1.1 受け取るもの

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / 定数 / システムの値） | 使うサブプログラム | 用意する側 |
|---|---|---|---|---|
| `CTL_PROC_DATE.PROC_DATE` | 処理日 | テーブル | `GET_PROC_DATE`（`START_RUN`・`LOG_ERROR` から） | `PRC_SET_PROC_DATE`（処理日付更新。ジョブ `D01_010`）。初期値は `00_param.sql`（棚卸しの 6.） |
| `CTL_PROC_DATE.PROC_MONTH` | 月次処理の対象月（月初日） | テーブル | `GET_PROC_MONTH` | 同上 |
| `CTL_PROC_DATE.SYSTEM_ID` | システムID | テーブル（条件にだけ使う） | `GET_PROC_DATE`、`GET_PROC_MONTH` | 同上 |
| `CTL_PARAM.PARAM_VALUE` | 値 | テーブル | `GET_PARAM` | 初期値は `00_param.sql`（ジョブからは流れない）。運用ロールに `INSERT`・`UPDATE` がある（`ddl/08_grant.sql:44`） |
| `CTL_PARAM.PARAM_GROUP`、`PARAM_KEY` | パラメータ群、キー | テーブル（条件にだけ使う） | `GET_PARAM` | 同上 |
| `p_group`、`p_key` | パラメータ群【推測】、キー【推測】 | 引数 | `GET_PARAM` | `PRC_MRT_COLLECTION_LIST`、`PRC_MRT_LARGE_EXPOSURE`、`PRC_RPT_LARGE_EXPOSURE`（定数を渡す） |
| `p_program_id` | プログラムID【推測】 | 引数 | `START_RUN` | 各プログラムの定数 `c_program_id` |
| `p_job_id` | ジョブID【推測】 | 引数 | `START_RUN` | 各プログラムの第 1 引数。JP1 の `env="JOB_ID=<ジョブ名>"` → `run_plsql.sh`（無ければ `'MANUAL'`）（`shell/run_plsql.sh:33,49`） |
| `p_run_id` | 実行ID【推測】 | 引数 | `END_RUN`、`FAIL_RUN`、`LOG_ERROR` | 各プログラムが `START_RUN` の戻り値を持っておいて渡す。`PKG_PARTITION_UTIL` は NULL を渡す |
| `p_in_cnt`、`p_out_cnt` | 入力件数【推測】、出力件数【推測】 | 引数 | `END_RUN` | 各プログラムが数えた件数 |
| `p_message` | メッセージ【推測】 | 引数 | `FAIL_RUN` | 各プログラムの例外部の `SQLERRM`（`PKG_FILE_RECV_CHECK` だけは自分で作った文） |
| `p_severity`、`p_err_code`、`p_err_msg`、`p_key_info` | 重要度【推測】、エラーコード【推測】、エラーメッセージ【推測】、対象キー【推測】 | 引数 | `LOG_ERROR` | `FAIL_RUN` と、プログラム 20 ファイル |
| `c_system_id`（`'CDWH'`）、`c_log_dir`（`'DIR_CDWH_LOG'`） | システムID【推測】、ログのディレクトリ【推測】 | 定数 | 上のとおり | 本パッケージ（`:58-59`） |
| `g_run_id`、`g_program_id` | 実行ID【推測】、プログラムID【推測】 | パッケージ変数（`START_RUN` が入れた値） | `LOG_ERROR` | 本パッケージの `START_RUN`（`:123,134`） |
| `SYSTIMESTAMP` | — | システムの値 | `START_RUN`、`END_RUN`、`FAIL_RUN`、`LOG_ERROR` | DB サーバー |
| `SEQ_CTL_RUN_ID`、`SEQ_CTL_LOG_ID` | 実行IDの採番【推測】、ログIDの採番【推測】 | システムの値（シーケンス） | `START_RUN`、`LOG_ERROR` | DB（`ddl/02_ctl.sql:134-135`）。`SEQ_CTL_LOG_ID` は `PRC_DWH_DEPOSIT_TXN` も使う（棚卸しの 4.） |

### 1.2 書き出すもの

| # | 名前 | 論理名 | 種類 | 操作（登録 / 更新 / 削除 / ファイル出力 / 戻り値） | サブプログラム | 項目数 | 受け取る側 |
|---:|---|---|---|---|---|---:|---|
| 1 | `CTL_JOB_RUN` | 実行管理 | テーブル | 登録、更新 | `START_RUN`（登録）、`END_RUN`・`FAIL_RUN`（更新） | 10 | `day_end.sh`（`D11_050` 日次終了確認。`shell/day_end.sh:27-28,39-40`）、運用ロールの参照（`ddl/08_grant.sql:39`）。`CTL_ERROR_LOG` の外部キーの親（`ddl/02_ctl.sql:105`） |
| 2 | `CTL_ERROR_LOG` | エラーログ | テーブル | 登録 | `LOG_ERROR` | 8 | 運用ロールの参照（`ddl/08_grant.sql:40`）。バッチの中で読む処理は無い（棚卸しの 6.） |
| 3 | `/cdwh/log/cdwh_<処理日>.log` | エラーログファイル【推測】 | ファイル | ファイル出力（追記） | `LOG_ERROR` | 6 | 読むプログラムは入力に無い。`purge_log.sh`（ログ削除）が 90 日を超えたものを消す（`shell/purge_log.sh:22-25`） |
| 4 | `/cdwh/log/<プログラムID>_<日時>.log` | プログラム実行ログ【推測】 | ファイル（`DBMS_OUTPUT` が `sqlplus` の出力に入る） | ファイル出力 | `START_RUN`、`END_RUN`、`FAIL_RUN`、`LOG_ERROR`（失敗したときだけ） | 15（6 種類の行の項目の和） | `run_plsql.sh` が、`sqlplus` が 0 以外で終わったときに `ORA-` の行を探す（`shell/run_plsql.sh:84,89`）。人が読む |
| 5 | 戻り値 | — | 戻り値 | 戻り値 | `GET_PROC_DATE`、`GET_PROC_MONTH`、`GET_PARAM`、`START_RUN` | 4（1 本 1 つ） | 呼び出し元のプログラム |

項目数の合計は 43（10 + 8 + 6 + 15 + 4）。

## 2. 書き出すものごとの移送と編集

### 2.1 CTL_JOB_RUN（登録・更新、START_RUN・END_RUN・FAIL_RUN、`plsql/pkg_ctl_common.sql:126-132,153-158,176-180`）

- **対象の行**: `START_RUN` を 1 回呼ぶと 1 行登録する（プログラムの実行 1 回で 1 行）。`END_RUN`・`FAIL_RUN` は `RUN_ID = p_run_id` の 1 行を更新する。`p_run_id` が NULL か無い値なら、どの行も更新しない（エラーにならない）【事実】。
- **並び順**: 無し（登録・更新だけ）。
- **レイアウト**: 該当なし（テーブル）。

列の順と値の順を 1 つずつ対にして照らした（`INSERT` の列 10 個 `:127-128` と値 10 個 `:130-131`、DDL の列 10 個 `ddl/02_ctl.sql:28-37`）。漏れと入れ違いは無い【事実】。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `RUN_ID` | 実行ID | `NUMBER(12)` `NOT NULL`、主キー | `SEQ_CTL_RUN_ID.NEXTVAL`（実行IDの採番【推測】） | システム値 | シーケンスの次の値をそのまま入れる。更新では触らない（変更なし） | 登録のとき | `:125,130`、`ddl/02_ctl.sql:28,38,134` |
| 2 | `PROGRAM_ID` | プログラムID | `VARCHAR2(30)` `NOT NULL` | 引数 `p_program_id`（プログラムID【推測】） | 編集 | 先頭 30 文字を取る（`SUBSTR(p_program_id, 1, 30)`）。同じ値を `g_program_id` にも入れる。更新では触らない | 登録のとき | `:123,130`、`ddl/02_ctl.sql:29` |
| 3 | `JOB_ID` | ジョブID | `VARCHAR2(30)` | 引数 `p_job_id`（ジョブID【推測】） | 編集 | 先頭 30 文字を取る（`SUBSTR(p_job_id, 1, 30)`）。更新では触らない | 登録のとき | `:130`、`ddl/02_ctl.sql:30` |
| 4 | `PROC_DATE` | 処理日 | `DATE` `NOT NULL` | `CTL_PROC_DATE.PROC_DATE`（処理日）（`GET_PROC_DATE`。`SYSTEM_ID = 'CDWH'` の行） | 移送 | そのまま入れる。`START_RUN` の自律トランザクションの中で読むので、呼んだ時点で確定している値と考えられる【推測】（`30-detail-design.md` の 3.1）。更新では触らない | 登録のとき | `:70-73,130`、`ddl/02_ctl.sql:31` |
| 5 | `START_TS` | 開始日時 | `TIMESTAMP` `NOT NULL` | `SYSTIMESTAMP` | システム値 | 時間帯つきの時刻を `TIMESTAMP` の列に入れる（暗黙の変換。どの時間帯の時刻になるかは【不明】。`30-detail-design.md` の 5. の #6）。更新では触らない | 登録のとき | `:130`、`ddl/02_ctl.sql:32` |
| 6 | `END_TS` | 終了日時 | `TIMESTAMP` | 登録: 定数 NULL。更新: `SYSTIMESTAMP` | 固定値 → システム値（更新） | 登録のときは NULL を入れる。`END_RUN` か `FAIL_RUN` が、呼ばれた時刻に更新する（暗黙の変換は #5 と同じ） | 更新は `RUN_ID = p_run_id` の行 | `:130,155,177`、`ddl/02_ctl.sql:33` |
| 7 | `STATUS` | 状態（R:実行中 N:正常 E:異常） | `VARCHAR2(1)` `NOT NULL` | 登録: 定数 `'R'`。更新: 定数 `'N'`（`END_RUN`）／`'E'`（`FAIL_RUN`） | 固定値 → 固定値（更新） | 登録のときは `'R'`。`END_RUN` は `'N'`、`FAIL_RUN` は `'E'` にする。今の状態は確かめない（`'E'` の後に `END_RUN` を呼べば `'N'` になる） | 同上 | `:131,154,177`、`ddl/02_ctl.sql:34,48` |
| 8 | `IN_CNT` | 入力件数 | `NUMBER(12)` | 登録: 定数 NULL。更新: 引数 `p_in_cnt`（入力件数【推測】） | 固定値 → 移送（更新） | 登録のときは NULL。`END_RUN` が引数の値をそのまま入れる。`FAIL_RUN` は触らない（変更なし。NULL のまま） | `END_RUN` のとき | `:131,156`、`ddl/02_ctl.sql:35` |
| 9 | `OUT_CNT` | 出力件数 | `NUMBER(12)` | 登録: 定数 NULL。更新: 引数 `p_out_cnt`（出力件数【推測】） | 固定値 → 移送（更新） | #8 と同じ | `END_RUN` のとき | `:131,157`、`ddl/02_ctl.sql:36` |
| 10 | `MESSAGE` | メッセージ | `VARCHAR2(1000)`（文字数の単位。`ddl/02_ctl.sql:6`） | 登録: 定数 NULL。更新: 引数 `p_message`（メッセージ【推測】） | 固定値 → 編集（更新） | 登録のときは NULL。`FAIL_RUN` が先頭 1000 文字を取って入れる（`SUBSTR(p_message, 1, 1000)`）。`END_RUN` は触らない（変更なし） | `FAIL_RUN` のとき | `:131,179`、`ddl/02_ctl.sql:37` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| `START_RUN` | 呼ぶたびに 1 行増える。同じプログラム・同じ処理日の行が前にあっても、別の行として増える | 無し（`INSERT` だけ） | `:126-132` |
| `START_RUN` が失敗 | 行は増えない（取り消して NULL を返す） | 例外のとき | `:136-140` |
| `END_RUN`・`FAIL_RUN` | 1 行を書き換える。`p_run_id` が NULL か無い値なら 0 行 | `RUN_ID = p_run_id` | `:158,180` |

### 2.2 CTL_ERROR_LOG（登録、LOG_ERROR、`plsql/pkg_ctl_common.sql:219-225`）

- **対象の行**: `LOG_ERROR` を 1 回呼ぶと 1 行登録する（`FAIL_RUN` からの呼び出しも 1 回で 1 行）。登録が失敗したときは行が増えず、2.3 のファイルにだけ残る【事実】（`:227-230`）。
- **並び順**: 無し。
- **レイアウト**: 該当なし（テーブル）。

列の順と値の順を 1 つずつ対にして照らした（`INSERT` の列 8 個 `:220` と値 8 個 `:222-224`、DDL の列 8 個 `ddl/02_ctl.sql:96-103`）。漏れと入れ違いは無い【事実】。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `LOG_ID` | ログID | `NUMBER(12)` `NOT NULL`、主キー | `SEQ_CTL_LOG_ID.NEXTVAL`（ログIDの採番【推測】） | システム値 | シーケンスの次の値をそのまま入れる | — | `:222`、`ddl/02_ctl.sql:96,104,135` |
| 2 | `RUN_ID` | 実行ID | `NUMBER(12)`、`CTL_JOB_RUN` への外部キー | 引数 `p_run_id`（実行ID【推測】）。NULL のときはパッケージ変数 `g_run_id`（`START_RUN` が返した実行 ID。`SEQ_CTL_RUN_ID` の値） | 編集 | `NVL(p_run_id, g_run_id)`。両方 NULL なら NULL。`CTL_JOB_RUN` に無い値なら外部キーで登録が失敗する | — | `:214,222`、`ddl/02_ctl.sql:97,105` |
| 3 | `PROGRAM_ID` | プログラムID | `VARCHAR2(30)` `NOT NULL` | パッケージ変数 `g_program_id`（このセッションで最後に `START_RUN` に渡された `p_program_id` の先頭 30 文字）。NULL のときは定数 `'UNKNOWN'` | 編集 | `NVL(g_program_id, 'UNKNOWN')`。引数の実行 ID からは引かない | — | `:123,216,222`、`ddl/02_ctl.sql:98` |
| 4 | `LOG_TS` | 記録日時 | `TIMESTAMP` `NOT NULL` | `SYSTIMESTAMP` | システム値 | `LOG_ERROR` の宣言で取った時刻（`v_log_ts`）。2.3 の 1 項目めと同じ値（暗黙の変換は 2.1 の #5 と同じ） | — | `:208,222`、`ddl/02_ctl.sql:99` |
| 5 | `SEVERITY` | 重要度（I:情報 W:警告 E:エラー） | `VARCHAR2(1)` `NOT NULL` | 引数 `p_severity`（重要度【推測】）。`FAIL_RUN` からは定数 `'E'` | 編集 | 先頭 1 文字を取る（`SUBSTR(p_severity, 1, 1)`）。値が I・W・E かは確かめない。NULL なら `NOT NULL` で登録が失敗する | — | `:188,223`、`ddl/02_ctl.sql:100` |
| 6 | `ERR_CODE` | エラーコード | `VARCHAR2(10)` | 引数 `p_err_code`（エラーコード【推測】）。`FAIL_RUN` からは、`p_message` が `'ORA-'` で始まれば先頭 9 文字、そうでなければ `'FAIL'` | 編集 | 先頭 10 文字を取る（`SUBSTR(p_err_code, 1, 10)`）。`FAIL_RUN` からの値の決め方は `30-detail-design.md` の 3.6 | — | `:183-188,223`、`ddl/02_ctl.sql:101` |
| 7 | `ERR_MSG` | エラーメッセージ | `VARCHAR2(4000)`（文字数の単位） | 引数 `p_err_msg`（エラーメッセージ【推測】）。`FAIL_RUN` からは `p_message`（切り詰める前の値） | 編集 | 先頭 4000 文字を取る（`SUBSTR(p_err_msg, 1, 4000)`）。CR・LF は置き換えない。バイトの上限で入らないことがあるかは【不明】（`30-detail-design.md` の 5. の #4） | — | `:188,224`、`ddl/02_ctl.sql:6,102` |
| 8 | `KEY_INFO` | 対象キー | `VARCHAR2(400)` | 引数 `p_key_info`（対象キー【推測】）。`FAIL_RUN` からは定数 NULL | 編集 | 先頭 400 文字を取る（`SUBSTR(p_key_info, 1, 400)`）。`FAIL_RUN` からは NULL が入る | — | `:188,224`、`ddl/02_ctl.sql:103` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| `LOG_ERROR` | 呼ぶたびに 1 行増える。重要度での振り分けは無い | 無し | `:219-225` |
| 登録が失敗 | 行は増えない（取り消して、ファイルへの追記に進む） | 例外のとき（`SEVERITY` が NULL、外部キー違反、など） | `:227-230` |

### 2.3 /cdwh/log/cdwh_<処理日>.log（ファイル出力、LOG_ERROR、`plsql/pkg_ctl_common.sql:233-243`）

- **対象の行**: `LOG_ERROR` を 1 回呼ぶと 1 行追記する。2.2 の登録が失敗しても追記する。`CTL_PROC_DATE` に行が無いとき（ファイル名を決められない）や `UTL_FILE` のエラーのときは書かない【事実】（`:244-249`）。
- **並び順**: 呼ばれた順に後ろへ足す。同じ処理日のすべてのプログラムが同じファイルに足すので、同時に動くジョブの行は入り混じる【推測】（同時に書いたときの動きは【不明】。`30-detail-design.md` の 5. の #5）。
- **レイアウト**:
  - ファイル名: `'cdwh_' || TO_CHAR(GET_PROC_DATE, 'YYYYMMDD') || '.log'`（`:234`）。日付は処理日で、OS の日付ではない。日付をまたいで動いても、同じ処理日のファイルに足す。
  - 置き場所: ディレクトリオブジェクト `DIR_CDWH_LOG`（ログ）＝ `/cdwh/log`（`:59,241`、`ddl/00_directory.sql:11-12`）。
  - 開く向き: 追記 `'a'`、1 行の上限 32767（`:241`）。ファイルが無いときは作ると考えられる【推測】（製品の標準の動きとして）。
  - 区切り: タブ（`CHR(9)`）。囲み文字は無い。見出し行・トレーラーは無い（コメント `:232`）。
  - 改行: `UTL_FILE.PUT_LINE` が行の終わりを書く（`:242`）。改行の文字は【推測】で OS の改行（製品の標準の動きとして）。
  - 文字コード: 【不明】（DB の文字コードと `UTL_FILE` の扱いによる。入力に無い）。
  - NULL の項目は空の欄になる（`||` は NULL を空文字としてつなぐ）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1 項目め | 記録日時【推測】 | 文字 23 桁（`YYYY-MM-DD HH24:MI:SS.FF3`） | `SYSTIMESTAMP`（`v_log_ts`。2.2 の `LOG_TS` と同じ値） | システム値 → 編集 | `TO_CHAR(v_log_ts, 'YYYY-MM-DD HH24:MI:SS.FF3')` で、ミリ秒 3 桁までの文字にする | — | `:208,235` |
| 2 | 2 項目め | プログラムID【推測】 | 最大 30 文字 | `g_program_id`。NULL なら定数 `'UNKNOWN'` | 編集 | 2.2 の #3 と同じ値（`v_program_id`） | — | `:216,236` |
| 3 | 3 項目め | 重要度【推測】 | 長さは決めていない | 引数 `p_severity` | 移送 | 切り詰めずにそのまま書く（表は 1 文字に切り詰める。2.2 の #5）。`FAIL_RUN` からは `'E'` | — | `:237` |
| 4 | 4 項目め | エラーコード【推測】 | 長さは決めていない | 引数 `p_err_code` | 移送 | 切り詰めずにそのまま書く（表は 10 文字。2.2 の #6）。`FAIL_RUN` からは `ORA-nnnnn` か `'FAIL'` | — | `:238` |
| 5 | 5 項目め | エラーメッセージ【推測】 | 最大 4000 文字 | 引数 `p_err_msg` | 編集 | (1) 先頭 4000 文字を取る → (2) CR（`CHR(13)`）を空白にする → (3) LF（`CHR(10)`）を空白にする | — | `:239` |
| 6 | 6 項目め | 対象キー【推測】 | 最大 400 文字 | 引数 `p_key_info` | 編集 | 先頭 400 文字を取る。CR・LF は置き換えない（`30-detail-design.md` の 5. の #7）。`FAIL_RUN` からは NULL（空の欄） | — | `:240` |

連結の順（`:235-240`）とコメントの並び「日時 TAB プログラムID TAB 重要度 TAB コード TAB メッセージ TAB 対象キー」（`:232`）を 1 つずつ照らした。順は合っている【事実】。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| `LOG_ERROR` | 呼ぶたびに 1 行増える（対象キーに改行があると、1 件が複数の行に分かれる） | 無し | `:241-243` |
| 書けない | 行は増えない | `GET_PROC_DATE` の -20001、`UTL_FILE` のエラー | `:244-249` |

### 2.4 /cdwh/log/<プログラムID>_<日時>.log（ファイル出力、DBMS_OUTPUT、`plsql/pkg_ctl_common.sql:139,163,192,230,249,254`）

- **対象の行**: 記録用の 4 本が失敗したときだけ、1 回につき 1 行を `DBMS_OUTPUT.PUT_LINE` で出す。成功したときは何も出さない【事実】。
- **並び順**: 出した順。
- **レイアウト**:
  - 入る先: `run_plsql.sh` が `SET SERVEROUTPUT ON SIZE UNLIMITED` にして（`shell/run_plsql.sh:66`）、`sqlplus` の標準出力と標準エラーを `/cdwh/log/<プログラムID>_<YYYYMMDD_HHMMSS>.log` にリダイレクト（`>`）する（`shell/run_plsql.sh:59,63`）。ファイル名の日時はシェルの `date` で、`sqlplus` を起動するたびに新しいファイルになる（同じ秒に同じプログラムを起動したときだけ上書き）【事実】。
  - `DBMS_OUTPUT` の行がいつ表示されるか（PL/SQL ブロックが終わった後にまとめて出るか、ブロックがエラーで終わったときにも出るか）は、製品の標準の動きとして、ブロックの終わりにまとめて出ると考えられる【推測】。
  - 区切り: 項目の間は空白か `: `。決まった区切りは無い。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `START_RUN` の行の 1 項目め | 見出しの文字【推測】 | — | 定数 `'START_RUN 失敗: '` | 固定値 | そのまま | `START_RUN` が失敗したとき | `:139` |
| 2 | 同 2 項目め | プログラムID【推測】 | — | 引数 `p_program_id` | 移送 | 切り詰めずにそのまま（後ろに空白 1 つ） | 同上 | `:139` |
| 3 | 同 3 項目め | エラーメッセージ【推測】 | — | `SQLERRM` | システム値 | そのまま | 同上 | `:139` |
| 4 | `END_RUN` の行の 1 項目め | 見出しの文字【推測】 | — | 定数 `'END_RUN 失敗: RUN_ID='` | 固定値 | そのまま | `END_RUN` が失敗したとき | `:163` |
| 5 | 同 2 項目め | 実行ID【推測】 | — | 引数 `p_run_id` | 編集 | 数を暗黙に文字にする（後ろに空白 1 つ） | 同上 | `:163` |
| 6 | 同 3 項目め | エラーメッセージ【推測】 | — | `SQLERRM` | システム値 | そのまま | 同上 | `:163` |
| 7 | `FAIL_RUN` の行の 1 項目め | 見出しの文字【推測】 | — | 定数 `'FAIL_RUN 失敗: RUN_ID='` | 固定値 | そのまま | `FAIL_RUN` が失敗したとき | `:192` |
| 8 | 同 2 項目め | 実行ID【推測】 | — | 引数 `p_run_id` | 編集 | 数を暗黙に文字にする（後ろに空白 1 つ） | 同上 | `:192` |
| 9 | 同 3 項目め | エラーメッセージ【推測】 | — | `SQLERRM` | システム値 | そのまま | 同上 | `:192` |
| 10 | 表の記録の失敗の行の 1 項目め | 見出しの文字【推測】 | — | 定数 `'CTL_ERROR_LOG 記録失敗: '` | 固定値 | そのまま | `LOG_ERROR` の表への登録が失敗したとき | `:230` |
| 11 | 同 2 項目め | エラーメッセージ【推測】 | — | `SQLERRM` | システム値 | そのまま | 同上 | `:230` |
| 12 | ファイルの失敗の行の 1 項目め | 見出しの文字【推測】 | — | 定数 `'ログファイル出力失敗: '` | 固定値 | そのまま | `LOG_ERROR` のファイルへの追記が失敗したとき | `:249` |
| 13 | 同 2 項目め | エラーメッセージ【推測】 | — | `SQLERRM` | システム値 | そのまま | 同上 | `:249` |
| 14 | `LOG_ERROR` の外側の失敗の行の 1 項目め | 見出しの文字【推測】 | — | 定数 `'LOG_ERROR 失敗: '` | 固定値 | そのまま | `LOG_ERROR` の外側の例外部に入ったとき | `:254` |
| 15 | 同 2 項目め | エラーメッセージ【推測】 | — | `SQLERRM` | システム値 | そのまま | 同上 | `:254` |

`SQLERRM` は、そのとき起きたエラーの番号とメッセージを返す組み込みの関数で、実行時に決まるので「システム値」とした。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 記録用の 4 本 | 失敗したときだけ 1 行出る | 例外のとき | `:136-140,160-163,189-192,227-230,244-249,251-254` |

### 2.5 戻り値（GET_PROC_DATE・GET_PROC_MONTH・GET_PARAM・START_RUN）

- **対象の行**: 呼ぶたびに 1 つの値を返す。
- **並び順**: 該当なし。
- **レイアウト**: 該当なし。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `GET_PROC_DATE` の戻り値 | 処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | `SYSTEM_ID = 'CDWH'` の行の値をそのまま返す | 行が無ければ -20001（返らない） | `:70-74` |
| 2 | `GET_PROC_MONTH` の戻り値 | 月次の対象月 | `DATE` | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日）） | 移送 | 同上。月初日にはしない（入っている値のまま） | 同上 | `:86-90` |
| 3 | `GET_PARAM` の戻り値 | パラメータ | `VARCHAR2(400)` | `CTL_PARAM.PARAM_VALUE`（値） | 移送 | `PARAM_GROUP = p_group AND PARAM_KEY = p_key` の行の値をそのまま返す（NULL もそのまま） | 行が無ければ `NO_DATA_FOUND`（返らない） | `:103-110` |
| 4 | `START_RUN` の戻り値 | 実行ID【推測】 | `NUMBER` | `SEQ_CTL_RUN_ID.NEXTVAL`。失敗したときは NULL | システム値（失敗したときは固定値 NULL） | 成功: 2.1 の `RUN_ID` と同じ値。失敗: NULL | 失敗は例外のとき | `:125,135,140` |

## 3. 書き出しに使われない入力

- `CTL_PROC_DATE` の `PREV_PROC_DATE`（前回処理日）、`NEXT_PROC_DATE`（次回処理日）、`MONTH_END_FLG`（月末処理日フラグ（1:月末営業日））、`UPD_TS`（更新日時）は読まない【事実】（`:70,86`）。
- `CTL_PROC_DATE.SYSTEM_ID` と `c_system_id` は、行を選ぶ条件にだけ使う（`:73,89`）。`GET_PROC_DATE`・`GET_PROC_MONTH` の -20001 のメッセージにも入る（`:77,93`）。
- `CTL_PARAM` の `REMARKS`（備考）、`UPD_TS`（更新日時）は読まない。`PARAM_GROUP`・`PARAM_KEY` と引数 `p_group`・`p_key` は条件にだけ使う（`:108-109`）。
- 引数 `p_run_id` は、`END_RUN`・`FAIL_RUN` では更新する行を選ぶ条件にだけ使う（`:158,180`）。失敗したときの `DBMS_OUTPUT` の行には入る（2.4）。
- `FAIL_RUN` の引数 `p_message` は、`MESSAGE`（2.1 の #10）と `ERR_MSG`（2.2 の #7）に入るほか、エラーコードを決める条件にも使う（`:183-184`）。

## 4. サンプルデータで確かめたこと

無し（テーブルのデータも入出力ファイルの実物も渡されていない。`data/hulft/` は HULFT の管理情報のパラメーターファイルで、本パッケージの読み書きとは関係しない。棚卸しの 7. の「サンプルデータ」）。

### 4.1 検算

無し。

### 4.2 データで分かったこと

無し。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 1「実行管理共通」） |
