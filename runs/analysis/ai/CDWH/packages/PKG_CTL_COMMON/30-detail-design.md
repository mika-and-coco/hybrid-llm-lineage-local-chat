# PKG_CTL_COMMON 詳細設計書

> 対象: まとまり 1「実行管理共通」`PKG_CTL_COMMON`。仕様部 `plsql/pkg_ctl_common.sql:18-53`、本体 `plsql/pkg_ctl_common.sql:56-256`（1 ファイル 258 行）。根拠は「ファイル名:行番号」。
> 表記: 【事実】/【推測】/【不明】/【データ】。
> 関連: 概要は `10-overview.md`、機能の単位の説明は `20-basic-design.md`、項目の移送と編集は `40-dataflow.md`。

`PKG_CTL_COMMON`（実行管理共通）は、処理日・月次の対象月・パラメータを返す部品と、実行の開始・正常終了・異常終了・エラーログを記録する部品をまとめたパッケージである【事実】（見出し `plsql/pkg_ctl_common.sql:3-12`）。ジョブから直接は呼ばれず、ほかのプログラム（`plsql/` の 40 ファイル）から呼ばれる。

## 1. サブプログラムの一覧

| 名前 | 公開 / 非公開 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `GET_PROC_DATE`（処理日） | 公開 | `FUNCTION` | `CTL_PROC_DATE`（処理日付管理）の処理日を返す。行が無ければ -20001 を上げる | プログラム 40 ファイル（`PKG_PARTITION_UTIL` を含む）、本パッケージの `START_RUN`・`LOG_ERROR` | `plsql/pkg_ctl_common.sql:21`、`:66-78` |
| `GET_PROC_MONTH`（月次の対象月） | 公開 | `FUNCTION` | `CTL_PROC_DATE` の月次処理の対象月（月初日）を返す。行が無ければ -20001 を上げる | 月次のプログラムなど 18 ファイル | `:23`、`:82-94` |
| `GET_PARAM`（パラメータ） | 公開 | `FUNCTION` | `CTL_PARAM`（パラメータ）の値を返す。行が無ければ例外をそのまま上げる | `PRC_MRT_COLLECTION_LIST`、`PRC_MRT_LARGE_EXPOSURE`、`PRC_RPT_LARGE_EXPOSURE` | `:25-28`、`:98-111` |
| `START_RUN`（実行開始） | 公開 | `FUNCTION` | `CTL_JOB_RUN`（実行管理）に状態 `'R'` の行を足し、実行 ID を返す。失敗したら NULL を返す | プログラム 40 ファイル | `:30-33`、`:115-141` |
| `END_RUN`（正常終了） | 公開 | `PROCEDURE` | `CTL_JOB_RUN` の行を状態 `'N'` にし、終了日時と件数を入れる | プログラム 40 ファイル | `:35-39`、`:145-164` |
| `FAIL_RUN`（異常終了（エラーログにも残す）） | 公開 | `PROCEDURE` | `CTL_JOB_RUN` の行を状態 `'E'` にしてメッセージを入れ、`LOG_ERROR` で重要度 `E` の記録を残す | プログラム 40 ファイルの例外部 | `:41-44`、`:168-193` |
| `LOG_ERROR`（エラーログ（表とログファイルの両方に書く）） | 公開 | `PROCEDURE` | `CTL_ERROR_LOG`（エラーログ）に 1 行足し、`DIR_CDWH_LOG`（ログ）の `cdwh_<処理日>.log` に 1 行追記する | 本パッケージの `FAIL_RUN`、プログラム 20 ファイル（`PKG_PARTITION_UTIL` を含む） | `:46-52`、`:197-255` |

本数: 公開 7、非公開 0、計 7。

呼び出し元の数は、`plsql/` で `PKG_CTL_COMMON.<名前>` を含むファイルを、本パッケージを除いて数えた（`grep -l`）【事実】。棚卸しは `START_RUN` の呼び出し元を「全プログラム（42 本）」としているが（`01-inventory.md` の 4.）、ソースで `START_RUN` を呼ぶのは 40 ファイルである。42 本には、`START_RUN` を呼ばない本パッケージと `PKG_PARTITION_UTIL`（パーティション操作共通）が含まれる【事実】（`plsql/pkg_partition_util.sql` に `START_RUN` が無い）。

## 2. パッケージの状態

| 変数・定数 | 型と初期値 | 意味 | 設定する所 | 読む所 |
|---|---|---|---|---|
| `c_system_id`（システムID【推測】） | `CONSTANT VARCHAR2(10) := 'CDWH'` | `CTL_PROC_DATE` を引くときの `SYSTEM_ID`（システムID） | 宣言だけ（`:58`） | `GET_PROC_DATE`（`:73,77`）、`GET_PROC_MONTH`（`:89,93`） |
| `c_log_dir`（ログのディレクトリ【推測】） | `CONSTANT VARCHAR2(30) := 'DIR_CDWH_LOG'` | ログファイルを書くディレクトリオブジェクトの名前。`DIR_CDWH_LOG`（ログ）は `/cdwh/log`（`ddl/00_directory.sql:11-12`） | 宣言だけ（`:59`） | `LOG_ERROR`（`:241`） |
| `g_run_id`（実行ID【推測】） | `NUMBER`、初期値なし（NULL） | このセッションで最後に開始した実行の実行 ID。実行 ID を持たない呼び出し元のログ用（コメント `:60`） | `START_RUN` が NULL にし（`:124`）、確定の後に新しい実行 ID を入れる（`:134`） | `LOG_ERROR`（`:214`） |
| `g_program_id`（プログラムID【推測】） | `VARCHAR2(30)`、初期値なし（NULL） | このセッションで最後に `START_RUN` を呼んだプログラムのプログラム ID | `START_RUN` の最初（`:123`。行を足す前なので、`START_RUN` が失敗しても入れ替わる） | `START_RUN`（`:130`）、`LOG_ERROR`（`:216`） |

- 型、カーソル: 無し【事実】。
- 初期化部（本体の最後の `BEGIN`）: 無し【事実】（`:255` の `END LOG_ERROR;` の次が `:256` の `END PKG_CTL_COMMON;`）。
- パッケージ変数は、セッションごとに持たれる。ジョブの PL/SQL は `run_plsql.sh`（ジョブから PL/SQL のプログラムを呼ぶ共通のシェル）が 1 回ごとに `sqlplus` を起動して 1 本のプログラムを呼ぶので（`shell/run_plsql.sh:63-74`）、ジョブ 1 本につき `g_run_id`・`g_program_id` は空から始まると考えられる【推測】（`sqlplus` を起動するたびに新しいセッションになるのは製品の標準の動きとして）。ほかのプログラムの `RUN` やプロシージャを呼ぶプログラムは `plsql/` に無いので（`grep` で確かめた）、1 回の実行の中で `START_RUN` が 2 回呼ばれることは無い【事実】。

## 3. サブプログラムの詳細

### 3.1 GET_PROC_DATE（公開）

- **目的**: その日の処理日を返す。処理の中の日付は、OS の日付ではなくこの値を使う（棚卸しの 2.3）。
- **呼び出し元**: プログラム 40 ファイルが入口で呼ぶ。本パッケージの中では `START_RUN`（`:130`）と `LOG_ERROR`（`:234`）が呼ぶ【事実】。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | （戻り値） | `DATE` | — | `CTL_PROC_DATE.PROC_DATE`（処理日） | 行が無ければ -20001。`PROC_DATE` は `NOT NULL`（`ddl/02_ctl.sql:10`）なので NULL は返らない |

- **処理の流れ**:
  1. `CTL_PROC_DATE` から `SYSTEM_ID = 'CDWH'`（`c_system_id`）の行の `PROC_DATE` を 1 つ読む（`:70-73`）。
  2. 読んだ値を返す（`:74`）。
- **業務の規則**:

  | 条件 | 結果 |
  |---|---|
  | `SYSTEM_ID='CDWH'` の行がある | その `PROC_DATE` を返す |
  | 行が無い（`NO_DATA_FOUND`） | `RAISE_APPLICATION_ERROR(-20001, 'CTL_PROC_DATE に SYSTEM_ID=CDWH の行がありません')`（`:75-77`） |
  | 行が 2 行以上 | 起きない。`SYSTEM_ID` が主キー（`ddl/02_ctl.sql:16`） |

- **トランザクション**: 読むだけ。確定・取り消しは無い。自律トランザクションの `START_RUN`・`LOG_ERROR` の中から呼ばれたときは、その自律トランザクションの中で読むので、呼び出し元がまだ確定していない `CTL_PROC_DATE` の変更は見えないと考えられる【推測】（自律トランザクションが呼び出し元の未確定の変更を見ないのは製品の標準の動きとして。`product-behavior.md` に無い）。
- **エラーのときの動き**: `NO_DATA_FOUND` だけを捕まえて -20001 に付け替えて上げる。ほかの例外は捕まえずに上げる【事実】（`:75-77`）。
- **再実行**: 読むだけなので、何度呼んでも同じ値を返す（`CTL_PROC_DATE` が変わらない限り）。

### 3.2 GET_PROC_MONTH（公開）

- **目的**: 月次処理の対象月（月初日）を返す。
- **呼び出し元**: 月次のプログラム、`PKG_FILE_EXPORT.RUN`、`PRC_STG_SIN_RATING_LOAD` など 18 ファイル。本パッケージの中からは呼ばない【事実】。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | （戻り値） | `DATE` | — | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日）） | 行が無ければ -20001。`PROC_MONTH` は `NOT NULL`（`ddl/02_ctl.sql:14`） |

- **処理の流れ**:
  1. `CTL_PROC_DATE` から `SYSTEM_ID = 'CDWH'` の行の `PROC_MONTH` を読む（`:86-89`）。
  2. 読んだ値を返す（`:90`）。月初日かどうかは確かめない（値を `TRUNC` しない）【事実】。月初日にするのは `PRC_SET_PROC_DATE`（処理日付更新）の `TRUNC(v_new_date, 'MM')`（`plsql/prc_set_proc_date.sql:84-87`）と、初期値の SQL（`plsql/00_param.sql:51`）である。
- **業務の規則**: 3.1 と同じ表で、読む列が `PROC_MONTH` になる。行が無いときのメッセージは 3.1 と同じ文（`:91-93`）。
- **トランザクション**: 読むだけ。
- **エラーのときの動き**: 3.1 と同じ（`:91-93`）。
- **再実行**: 3.1 と同じ。

### 3.3 GET_PARAM（公開）

- **目的**: 業務パラメータの値を、群とキーで引いて返す。
- **呼び出し元**: `PRC_MRT_COLLECTION_LIST`（群 `COLLECTION`、キー `STAGE2_DAYS`・`STAGE3_DAYS`・`STAGE4_DAYS`。`plsql/prc_mrt_collection_list.sql:35-37`）、`PRC_MRT_LARGE_EXPOSURE`（`REPORT`・`CAPITAL_AMT`。`plsql/prc_mrt_large_exposure.sql:34`）、`PRC_RPT_LARGE_EXPOSURE`（`REPORT`・`LARGE_EXP_REPORT_PCT`、`LARGE_EXP_LIMIT_PCT`。`plsql/prc_rpt_large_exposure.sql:44-45`）。どれも戻り値を `TO_NUMBER` で数にする【事実】。この 6 つのキーの初期値は `plsql/00_param.sql:21-26` にあるが、本番の値は【不明】（棚卸しの 9.）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_group`（パラメータ群【推測】） | `VARCHAR2` | IN | `CTL_PARAM.PARAM_GROUP`（パラメータ群）と比べる | NULL なら `=` が成り立たず行が見つからない → `NO_DATA_FOUND` |
  | `p_key`（キー【推測】） | `VARCHAR2` | IN | `CTL_PARAM.PARAM_KEY`（キー）と比べる | 同上 |
  | （戻り値） | `VARCHAR2`（`CTL_PARAM.PARAM_VALUE%TYPE`。`VARCHAR2(400)`） | — | `CTL_PARAM.PARAM_VALUE`（値） | `PARAM_VALUE` は NULL を許す（`ddl/02_ctl.sql:122`）ので、NULL が返ることがある |

- **処理の流れ**:
  1. `CTL_PARAM` から `PARAM_GROUP = p_group AND PARAM_KEY = p_key` の行の `PARAM_VALUE` を読む（`:105-109`）。
  2. 読んだ値を返す（`:110`）。
- **業務の規則**:

  | 条件 | 結果 |
  |---|---|
  | 行がある | `PARAM_VALUE` を返す（NULL もそのまま） |
  | 行が無い | `NO_DATA_FOUND`（ORA-01403）をそのまま上げる（例外部が無い。仕様部のコメント `:24`） |
  | 行が 2 行以上 | 起きない。`(PARAM_GROUP, PARAM_KEY)` が主キー（`ddl/02_ctl.sql:125`） |

- **トランザクション**: 読むだけ。
- **エラーのときの動き**: 例外部が無いので、どの例外も呼び出し元へ上がる【事実】（`:98-111`）。呼び出し元の例外部が `FAIL_RUN(..., SQLERRM)` を呼ぶと、記録されるのは `ORA-01403` のメッセージで、どの群・キーが無かったかはメッセージに入らない【推測】（`SQLERRM` に群とキーが入らないため）。
- **再実行**: 読むだけ。

### 3.4 START_RUN（公開）

- **目的**: プログラムの実行の始まりを `CTL_JOB_RUN` に記録し、その実行 ID を返す。セッションの中で、その後の `LOG_ERROR` が使う実行 ID とプログラム ID を覚える。
- **呼び出し元**: プログラム 40 ファイルが、最初に `START_RUN(c_program_id, p_job_id)` の形で呼ぶ【事実】（`grep` で 40 か所すべてこの形）。`c_program_id` は各プログラムの定数（例 `plsql/prc_set_proc_date.sql:23`）、`p_job_id` は各プログラムの第 1 引数で、ジョブ → `run_plsql.sh` → プログラムの順に、ジョブ定義の `env="JOB_ID=<ジョブ名>"` の値が入る。環境変数が無ければ `'MANUAL'`（`shell/run_plsql.sh:33,49`、例 `jobnet/CDWH_DAILY.txt:252`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_program_id`（プログラムID【推測】） | `VARCHAR2` | IN | 実行するプログラムの ID | 31 文字目から後は切り捨てる（`:123`）。NULL なら `PROGRAM_ID` の `NOT NULL`（`ddl/02_ctl.sql:29`）で登録が失敗し、NULL を返す |
  | `p_job_id`（ジョブID【推測】） | `VARCHAR2` | IN | 呼んだジョブの ID | 31 文字目から後は切り捨てる（`:130`）。NULL でもよい（`JOB_ID` は NULL を許す。`ddl/02_ctl.sql:30`） |
  | （戻り値） | `NUMBER` | — | 実行 ID | 失敗したときは NULL |

- **処理の流れ**:
  1. 自律トランザクションとして動く（`PRAGMA AUTONOMOUS_TRANSACTION`。`:120`）。
  2. `g_program_id` に `p_program_id` の先頭 30 文字を入れる（`:123`）。
  3. `g_run_id` を NULL にする（`:124`）。
  4. シーケンス `SEQ_CTL_RUN_ID`（実行IDの採番【推測】）の次の値を取って `v_run_id` に入れる（`:125`）。シーケンスは 1 から 1 ずつ、`CACHE 100`、`NOCYCLE`（`ddl/02_ctl.sql:134`）。
  5. `CTL_JOB_RUN` に 1 行登録する（`:126-132`）。処理日は `GET_PROC_DATE` を呼んで入れる（3.1）。項目は `40-dataflow.md` の 2.1。
  6. 確定する（`:133`）。
  7. `g_run_id` に `v_run_id` を入れ（`:134`）、`v_run_id` を返す（`:135`）。
- **業務の規則**: 実行のたびに新しい実行 ID で 1 行足す。同じプログラム・同じ処理日の前の行を探したり、消したり、書き換えたりしない【事実】（`:126-132` は `INSERT` だけ）。
- **トランザクション**: 自律トランザクションで、行を足したら自分で確定する（`:133`）。呼び出し元のトランザクションとは別なので、呼び出し元が後で `ROLLBACK` しても、この行は残る【推測】（自律トランザクションの確定が呼び出し元の取り消しで戻らないのは製品の標準の動きとして。`product-behavior.md` に無い。見出しのコメント `:9-10` も同じ趣旨）。失敗したときは `ROLLBACK`（`:138`）してから戻るので、未確定のまま抜ける経路は無い【事実】。
- **エラーのときの動き**: 手順 2〜7 のどこでエラーが起きても `WHEN OTHERS` で受け、`ROLLBACK` し、`DBMS_OUTPUT` に `START_RUN 失敗: <プログラムID> <エラーメッセージ>` を出して、NULL を返す（`:136-140`）。例外は呼び出し元に伝わらない【事実】。起こりうるエラーは、`GET_PROC_DATE` の -20001（`CTL_PROC_DATE` に行が無い）、`PROGRAM_ID` が NULL、表領域やロックの障害など。手順 2 で `g_program_id` を入れ替えた後、手順 3 で `g_run_id` を NULL にしているので、失敗したときは「プログラム ID は今のプログラム、実行 ID は NULL」の状態で残る【事実】（`:123-124`）。NULL を受け取った呼び出し元は、そのまま本処理を続ける（呼び出し元は戻り値を確かめていない。例 `plsql/prc_set_proc_date.sql:33-34`）【事実】。その後の `END_RUN`・`FAIL_RUN` は 0 行の更新になり（3.5、3.6）、この実行の記録は `CTL_JOB_RUN` に残らない（5. の #2）。
- **再実行**: 呼ぶたびに新しい行が増える。前の実行の行（状態 `'E'` や `'R'`）はそのまま残る【事実】（5. の #1）。

### 3.5 END_RUN（公開）

- **目的**: 実行の行を正常終了にし、終了日時と件数を入れる。
- **呼び出し元**: プログラム 40 ファイルが、本処理の最後に `END_RUN(<実行ID>, <入力件数>, <出力件数>)` の形で呼ぶ。件数に何を渡すかは呼び出し元ごとに違う（例 `plsql/prc_set_proc_date.sql:97` は 1 と 1、`plsql/pkg_dwh_customer.sql:162` は閉じた件数と入れた件数の和）。呼び出し元が自分の変更を確定してから呼ぶか、呼んだ後に確定するかも呼び出し元ごとに違う（例 `plsql/pkg_mrt_provision_base.sql:164-165` は確定の後、`plsql/prc_set_proc_date.sql:93,97` も確定の後）。各プログラムの設計書による。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_run_id`（実行ID【推測】） | `NUMBER` | IN | 更新する行の実行 ID | NULL や、無い実行 ID なら 0 行の更新で、エラーにならない |
  | `p_in_cnt`（入力件数【推測】） | `NUMBER` | IN | `IN_CNT`（入力件数）に入れる | NULL ならそのまま NULL が入る。13 桁以上や小数は列 `NUMBER(12)`（`ddl/02_ctl.sql:35`）に入らないか丸められる（下の「エラーのときの動き」） |
  | `p_out_cnt`（出力件数【推測】） | `NUMBER` | IN | `OUT_CNT`（出力件数）に入れる | 同上（`ddl/02_ctl.sql:36`） |

- **処理の流れ**:
  1. 自律トランザクションとして動く（`:151`）。
  2. `CTL_JOB_RUN` の `RUN_ID = p_run_id` の行を、状態 `'N'`、終了日時 `SYSTIMESTAMP`、入力件数、出力件数に更新する（`:153-158`）。項目は `40-dataflow.md` の 2.1。
  3. 確定する（`:159`）。
- **業務の規則**: 今の状態を確かめずに `'N'` にする【事実】（`WHERE` は `RUN_ID` だけ。`:158`）。すでに `'E'` の行でも `'N'` に変わる。`MESSAGE` は触らない。
- **トランザクション**: 自律トランザクションで自分で確定する（`:159`）。呼び出し元の確定とは別なので、呼び出し元が `END_RUN` の後でエラーになって `ROLLBACK` しても、状態 `'N'` は残ると考えられる【推測】（3.4 と同じ理由）。
- **エラーのときの動き**: `WHEN OTHERS` で受け、`ROLLBACK` し、`DBMS_OUTPUT` に `END_RUN 失敗: RUN_ID=<実行ID> <エラーメッセージ>` を出して戻る（`:160-163`）。例外は呼び出し元に伝わらない【事実】。このとき行は状態 `'R'` のまま残り、プログラムとジョブは正常で終わる。`D11_050`（日次終了確認）の `day_end.sh`（日次終了）が、処理日の行のうち状態が `'N'` でないものを数えて異常にする（`shell/day_end.sh:27-28,36-45`）ので、日次の終わりで異常として見える【事実】。
- **再実行**: 同じ実行 ID で 2 回呼ぶと、終了日時と件数が後の値で上書きされる【事実】。

### 3.6 FAIL_RUN（公開）

- **目的**: 実行の行を異常終了にしてメッセージを残し、同じ内容をエラーログ（表とログファイル）にも残す。
- **呼び出し元**: プログラム 40 ファイルの例外部。39 か所は `ROLLBACK` の後に `FAIL_RUN(<実行ID>, SQLERRM)` を呼び、`RAISE` で上げ直す（棚卸しの 3.）。`PKG_FILE_RECV_CHECK.RUN` だけは、例外部ではなく件数照合が合わないときに `FAIL_RUN(v_run_id, v_message)` で自分で作った文を渡し、続けて -20101 を上げる（`plsql/pkg_file_recv_check.sql:148-151`）【事実】。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_run_id`（実行ID【推測】） | `NUMBER` | IN | 更新する行の実行 ID。`LOG_ERROR` にもそのまま渡す | NULL や無い実行 ID なら、`CTL_JOB_RUN` は 0 行の更新でエラーにならない。`LOG_ERROR` では NULL のとき `g_run_id` に置き換わる（3.7） |
  | `p_message`（メッセージ【推測】） | `VARCHAR2` | IN | 異常の内容。ふつうは `SQLERRM` | NULL なら `MESSAGE` は NULL、エラーコードは `'FAIL'`（下の表） |

- **処理の流れ**:
  1. 自律トランザクションとして動く（`:173`）。
  2. `CTL_JOB_RUN` の `RUN_ID = p_run_id` の行を、状態 `'E'`、終了日時 `SYSTIMESTAMP`、メッセージ（`p_message` の先頭 1000 文字）に更新する（`:176-180`）。項目は `40-dataflow.md` の 2.1。
  3. 確定する（`:181`）。
  4. エラーコードを決める（`:183-187`。下の表）。
  5. `LOG_ERROR(p_run_id, 'E', <エラーコード>, p_message, NULL)` を呼ぶ（`:188`。3.7）。
- **業務の規則**: エラーコードの決め方（`:182-187`）。

  | 条件 | エラーコード（`v_err_code`） |
  |---|---|
  | `p_message` が `'ORA-'` で始まる（`LIKE 'ORA-%'`） | `p_message` の先頭 9 文字（`ORA-01403` のように、`ORA-` と 5 桁の番号） |
  | それ以外（`'ORA-'` で始まらない、または NULL） | `'FAIL'` |

  `RAISE_APPLICATION_ERROR` で上げたエラーの `SQLERRM` も `ORA-20001: …` の形なので、先頭 9 文字になる【推測】（`SQLERRM` の形は製品の標準の動きとして）。`PKG_FILE_RECV_CHECK` が渡す文は `受信ファイルの…` で始まるので `'FAIL'` になる【事実】（`plsql/pkg_file_recv_check.sql:148`）。`v_err_code` は `CTL_ERROR_LOG.ERR_CODE%TYPE`（`VARCHAR2(10)`。`ddl/02_ctl.sql:101`）で、9 文字も `'FAIL'` も入る。
  状態を確かめずに `'E'` にする（`WHERE` は `RUN_ID` だけ。`:180`）。`IN_CNT`・`OUT_CNT` は触らない。
- **トランザクション**: 手順 3 で `CTL_JOB_RUN` の更新を自分で確定してから、`LOG_ERROR` を呼ぶ。`LOG_ERROR` も自律トランザクションで、自分で確定する（3.7）。`CTL_JOB_RUN` の更新とエラーログの記録は別々に確定するので、片方だけ残ることがある【事実】（`:181`、`:226`）。呼び出し元は `FAIL_RUN` の前に `ROLLBACK` しているので（棚卸しの 3.）、呼び出し元の変更は取り消された後で、`FAIL_RUN` の記録だけが残る。
- **エラーのときの動き**: 手順 2〜5 のエラーを `WHEN OTHERS` で受け、`ROLLBACK` し、`DBMS_OUTPUT` に `FAIL_RUN 失敗: RUN_ID=<実行ID> <エラーメッセージ>` を出して戻る（`:189-192`）。例外は呼び出し元に伝わらない【事実】。手順 2 で失敗したときは、`CTL_JOB_RUN` は状態 `'R'` のまま、`LOG_ERROR` も呼ばれない。`LOG_ERROR` は中で例外を外に出さないので（3.7）、手順 5 でこの例外部に入ることは無いと読める【事実】（`:251-254` まで含め、`LOG_ERROR` の例外部はすべて上げ直さない）。呼び出し元は `FAIL_RUN` の後に `RAISE` で上げ直すので、ジョブの異常終了は `FAIL_RUN` の成否に関係なく起きる【事実】（棚卸しの 3.）。
- **再実行**: 同じ実行 ID で 2 回呼ぶと、`CTL_JOB_RUN` は後の値で上書きされ、`CTL_ERROR_LOG` とログファイルには 2 回分が残る【事実】。

### 3.7 LOG_ERROR（公開）

- **目的**: プログラムの情報・警告・エラーを、表 `CTL_ERROR_LOG` とログファイル `cdwh_<処理日>.log` の両方に 1 件ずつ残す。
- **呼び出し元**: `FAIL_RUN`（重要度 `E`。3.6）と、プログラム 20 ファイル。渡す重要度は `I`・`W`・`E` で、エラーコードは `'CUS001'`、`'RPT0101'` のような 6〜7 文字の定数か NULL（`grep` で 29 か所を見た。例 `plsql/pkg_dwh_customer.sql:159`、`plsql/pkg_rpt_risk_loan.sql:78`、`plsql/pkg_file_export.sql:109`）。`PKG_PARTITION_UTIL` は実行 ID に NULL を渡し、`g_run_id` に頼る（`plsql/pkg_partition_util.sql:68,96,115,172,177`）。`PKG_PARTITION_UTIL` は実行した SQL の文をメッセージに渡す（`plsql/pkg_partition_util.sql:68`）【事実】。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_run_id`（実行ID【推測】） | `NUMBER` | IN | 記録を結び付ける実行 ID | NULL なら `g_run_id`（このセッションで最後に開始した実行）を使う。`g_run_id` も NULL なら NULL のまま登録する（`RUN_ID` は NULL を許す。`ddl/02_ctl.sql:97`）。`CTL_JOB_RUN` に無い実行 ID なら、外部キー `FK_CTL_ERROR_LOG_01`（`ddl/02_ctl.sql:105`）で表への登録が失敗する（ログファイルには書く） |
  | `p_severity`（重要度【推測】） | `VARCHAR2` | IN | 重要度（仕様部のコメントでは I:情報 W:警告 E:エラー。`:45`） | 値は確かめない。表には先頭 1 文字を入れる。NULL なら `SEVERITY` の `NOT NULL`（`ddl/02_ctl.sql:100`）で表への登録が失敗する（ログファイルには空の欄で書く） |
  | `p_err_code`（エラーコード【推測】） | `VARCHAR2` | IN | エラーコード | 表には先頭 10 文字。ログファイルには切り詰めずに書く |
  | `p_err_msg`（エラーメッセージ【推測】） | `VARCHAR2` | IN | メッセージ | 表には先頭 4000 文字。ログファイルには先頭 4000 文字の CR・LF を空白に置き換えて書く |
  | `p_key_info`（対象キー【推測】） | `VARCHAR2` | IN | 対象のキー | 表にもログファイルにも先頭 400 文字。CR・LF は置き換えない |

- **処理の流れ**:
  1. 自律トランザクションとして動く（`:205`）。宣言で `v_log_ts` に `SYSTIMESTAMP` を入れる（`:208`）。表とログファイルの日時は、この同じ値である。
  2. 実行 ID を決める: `p_run_id` が NULL なら `g_run_id`（`:214`）。
  3. プログラム ID を決める: `g_program_id` が NULL なら `'UNKNOWN'`（`:216`）。引数の実行 ID とは結び付けず、セッションで最後に `START_RUN` を呼んだプログラムの ID を使う【事実】。
  4. 表への記録（入れ子のブロック 1。`:218-231`）: シーケンス `SEQ_CTL_LOG_ID`（ログIDの採番【推測】。`ddl/02_ctl.sql:135`）の次の値で `CTL_ERROR_LOG` に 1 行登録し（`:219-225`）、確定する（`:226`）。項目は `40-dataflow.md` の 2.2。
  5. ログファイルへの追記（入れ子のブロック 2。`:233-250`）:
     1. ファイル名を `'cdwh_' || TO_CHAR(GET_PROC_DATE, 'YYYYMMDD') || '.log'` にする（`:234`）。日付は OS の日付ではなく処理日である。
     2. 1 行の文字列を、日時・プログラム ID・重要度・コード・メッセージ・対象キーをタブでつないで作る（`:235-240`。項目は `40-dataflow.md` の 2.3）。
     3. `UTL_FILE.FOPEN(c_log_dir, <ファイル名>, 'a', 32767)` で追記の向きに開き（`:241`）、`PUT_LINE` で 1 行書き（`:242`）、閉じる（`:243`）。
- **業務の規則**: 重要度に関係なく、呼ばれるたびに表とファイルの両方に書く（重要度での振り分けは無い）【事実】。表とファイルで切り詰め方が違う（上の引数の表、`:223-224` と `:237-240`）。
- **トランザクション**: 自律トランザクション。表への登録は、入れ子のブロック 1 の中で確定（`:226`）か取り消し（`:229`）をする。ブロック 2 には DML が無い。外側の例外部も `ROLLBACK`（`:253`）する。どの経路も、確定か取り消しをしてから戻る【事実】。呼び出し元が後で `ROLLBACK` しても、表の行は残ると考えられる【推測】（3.4 と同じ理由）。
- **エラーのときの動き**（入れ子のブロックの段ごと）:

  | 段 | 受けるエラー | 受けた後の動き | 根拠 |
  |---|---|---|---|
  | ブロック 1（表への記録） | `INSERT`・`COMMIT` のエラーすべて（`WHEN OTHERS`）。例: `SEVERITY` が NULL、外部キー違反、`ERR_MSG` が列に入らない | `ROLLBACK` し、`DBMS_OUTPUT` に `CTL_ERROR_LOG 記録失敗: <エラーメッセージ>` を出して、ブロック 2 に進む | `:227-230` |
  | ブロック 2（ログファイルへの追記） | `GET_PROC_DATE` の -20001、`UTL_FILE` のエラー（ディレクトリが無い・書けない、など）すべて（`WHEN OTHERS`） | ファイルが開いていれば閉じ、`DBMS_OUTPUT` に `ログファイル出力失敗: <エラーメッセージ>` を出して、外側の終わりに進む | `:244-249` |
  | 外側 | 手順 2・3 と、ブロック 1・2 の例外部の中で起きたエラー | `ROLLBACK` し、`DBMS_OUTPUT` に `LOG_ERROR 失敗: <エラーメッセージ>` を出して戻る | `:251-254` |

  どの段でも例外を上げ直さないので、呼び出し元には伝わらない【事実】。ブロック 1 だけが失敗するとファイルにだけ、ブロック 2 だけが失敗すると表にだけ残る【事実】。`CTL_PROC_DATE` に行が無いときは、ファイルには書かれない（`GET_PROC_DATE` が -20001 を上げてブロック 2 の例外部に入る。`:234`、`:244-249`）。ブロック 2 の例外部で、開く前に失敗したときの `UTL_FILE.IS_OPEN(v_file)`（`:246`）は、値を入れていない `v_file` に対して呼ばれる。`IS_OPEN` が偽を返して `FCLOSE` を呼ばないと考えられる【推測】（製品の標準の動きとして。`product-behavior.md` に無い）。
- **再実行**: 呼ぶたびに表に 1 行、ファイルに 1 行が増える。同じ内容を重ねて書いてもエラーにならない（`LOG_ID` はシーケンスで毎回変わる）【事実】。

## 4. 確認した点

| 項目 | 結果 |
|---|---|
| トランザクション | `START_RUN`・`END_RUN`・`FAIL_RUN`・`LOG_ERROR` の 4 本が `PRAGMA AUTONOMOUS_TRANSACTION`（`:120,151,173,205`）。どれも自分で `COMMIT`（`:133,159,181,226`）し、例外部で `ROLLBACK`（`:138,162,191,229,253`）する。未確定のまま抜ける経路は無い。`FAIL_RUN` は `CTL_JOB_RUN` を確定してから `LOG_ERROR` を呼ぶので、2 つの記録は別々に確定する（3.6）。`GET_PROC_DATE`・`GET_PROC_MONTH`・`GET_PARAM` は読むだけで確定は無い。`SAVEPOINT` は無い。呼び出し元の確定には触れない |
| 例外 | `GET_PROC_DATE`・`GET_PROC_MONTH` は `NO_DATA_FOUND` だけを -20001 に付け替える（`:75-77,91-93`）。`GET_PARAM` は例外部が無く、`NO_DATA_FOUND` がそのまま上がる（`:98-111`）。記録用の 4 本は `WHEN OTHERS` で `DBMS_OUTPUT` に出すだけで上げ直さない（`:136-140,160-163,189-192,227-230,244-249,251-254`）。見出しのコメントのとおり（`:11-12`）。握りつぶした結果: `START_RUN` が失敗すると実行の記録が残らない（5. の #2）、`END_RUN` が失敗すると状態 `'R'` のまま残る（3.5）、`LOG_ERROR` は表かファイルの片方だけになる（3.7）。`RAISE_APPLICATION_ERROR` は -20001 の 1 種類（`:77,93`）。例外部の無い `SELECT INTO` は `GET_PARAM`（`:105-109`）だけで、`TOO_MANY_ROWS` は主キーで起きない。入れ子のブロックは `LOG_ERROR` だけで、段ごとの表は 3.7。明示カーソルは無い |
| 状態 | パッケージ変数 `g_run_id`・`g_program_id`（`:61-62`）。`START_RUN` が設定し、`LOG_ERROR` が読む（2.）。`START_RUN` を呼ばずに `LOG_ERROR` を呼んだセッションでは、実行 ID は引数の値か NULL、プログラム ID は `'UNKNOWN'` になる（`:214,216`）。`START_RUN` が失敗したセッションでは、プログラム ID は新しい値、実行 ID は NULL になる（`:123-124`）。初期化部は無い |
| 再帰 | 無し。`FAIL_RUN` → `LOG_ERROR` → `GET_PROC_DATE`、`START_RUN` → `GET_PROC_DATE` の一方向だけ（`:130,188,234`） |
| 同じ形のかたまり | 無し。`GET_PROC_DATE` と `GET_PROC_MONTH` は同じ形の 2 つで（`:66-78`、`:82-94`）、1 行ずつ見比べた。違いは読む列（`PROC_DATE` / `PROC_MONTH`）と変数名だけで、条件・例外・メッセージは同じ |
| 動的 SQL | 無し（`EXECUTE IMMEDIATE`・`DBMS_SQL`・`OPEN ... FOR` は無い） |
| 暗黙の動作 | 日付を文字にする所は書式を明示している（`TO_CHAR(GET_PROC_DATE, 'YYYYMMDD')` `:234`、`TO_CHAR(v_log_ts, 'YYYY-MM-DD HH24:MI:SS.FF3')` `:235`）ので、`NLS_DATE_FORMAT` には頼らない。`DBMS_OUTPUT` の文で実行 ID（数）を文字につなぐ所（`:163,192`）は暗黙の変換で、整数なので書式の影響は無いと考えられる【推測】。`SYSTIMESTAMP`（時間帯つき）を `TIMESTAMP` の列と変数に入れる所（`:130,155,177,208`）は暗黙の変換で、どの時間帯の時刻になるかは【不明】（5. の #6）。NULL: `LIKE 'ORA-%'` は NULL のとき成り立たず `'FAIL'` になる（`:183`）。ログファイルの行で NULL の項目は空の欄になる（`||` で NULL は空文字として扱われる）。日付: 処理日は `CTL_PROC_DATE` から取り、`SYSDATE` は使わない。日時の列は `SYSTIMESTAMP` |
| 計算 | 無し（丸め・集計は無い）。桁: `SUBSTR` で列の長さに切り詰める（`PROGRAM_ID` 30、`JOB_ID` 30、`MESSAGE` 1000、`SEVERITY` 1、`ERR_CODE` 10、`ERR_MSG` 4000、`KEY_INFO` 400。`:123,130,179,223-224`）。DDL は `NLS_LENGTH_SEMANTICS = CHAR`（`ddl/02_ctl.sql:6`）で作るので、列の長さも文字数で、`SUBSTR` の文字数と合う。ただし `ERR_MSG` の 4000 文字は、バイトで上限がある場合に入らないことがある（5. の #4）。`IN_CNT`・`OUT_CNT` は `NUMBER(12)`（`ddl/02_ctl.sql:35-36`）で、引数の桁は確かめない |
| 問い合わせの書き方 | 主キーで 1 行を引く `SELECT INTO` が 3 つ（`:70-73,86-89,105-109`）。`CONNECT BY`・`WITH`・`UNION` は無い。通らない処理（定数だけで成り立たない条件、コメントにした行）は無い |
| 性能と排他 | `BULK COLLECT`・`FORALL`・ループは無い。`FOR UPDATE`・`LOCK TABLE` は無い。`END_RUN`・`FAIL_RUN` の `UPDATE` は主キーで 1 行。呼び出し元はこの行を自分のトランザクションで触らないので、自律トランザクションとの間でロックを待ち合うことは無いと読める（`CTL_JOB_RUN` を更新するのは本パッケージだけ。棚卸しの 6.）。同じログファイルに、同時に動くジョブが追記する（5. の #5） |
| 権限と外とのやり取り | `AUTHID` の指定は無い（`:18,56`）。定義者（`CDWH`）の権限で動くと考えられる【推測】（指定が無いときの既定は製品の標準の動きとして）。実行するのは `CDWH_BATCH`（`plsql/99_grant_exec.sql:19`。`run_plsql.sh` は `CURRENT_SCHEMA = CDWH` にして呼ぶ。`shell/run_plsql.sh:68`）。`CDWH_BATCH` には `CTL_JOB_RUN` の `SELECT` だけが付与されている（`plsql/99_grant_exec.sql:78`）。`UTL_FILE`: ディレクトリオブジェクト `DIR_CDWH_LOG` は `/cdwh/log`（`ddl/00_directory.sql:12`）、`CDWH` に `READ, WRITE`（`ddl/00_directory.sql:17`）。開く向きは追記 `'a'`、1 行の上限 32767（`:241`）。同じ名前のファイルがあれば後ろに足す。無いときは新しく作ると考えられる【推測】（`'a'` の動きは製品の標準の動きとして。`product-behavior.md` に無い）。`DBMS_OUTPUT`: 6 か所（`:139,163,192,230,249,254`）。`run_plsql.sh` が `SET SERVEROUTPUT ON SIZE UNLIMITED`（`shell/run_plsql.sh:66`）にしているので、`sqlplus` の出力ファイル `/cdwh/log/<プログラムID>_<日時>.log` に入る（`shell/run_plsql.sh:59,63`。`40-dataflow.md` の 2.4）。DB リンク、`UTL_HTTP`、`DBMS_SCHEDULER`、`DBMS_LOCK`、`DBMS_PIPE`、メールは無い。トリガー・シノニム・一時テーブルは CTL_ の表に無い（`ddl/02_ctl.sql:1-135`、棚卸しの 11.） |
| 起動シェル | 本パッケージを直接呼ぶシェルは無い。プログラムを呼ぶ `run_plsql.sh` は、`WHENEVER SQLERROR EXIT 8 ROLLBACK` で、PL/SQL ブロックのエラーなら 8、正常なら `EXIT 0` で確定して 0（`shell/run_plsql.sh:64-75`、`product-behavior.md` の「SQL*Plus」）。本パッケージの記録用の 4 本は例外を出さないので、`sqlplus` の終了コードには影響しない。`GET_PROC_DATE`・`GET_PROC_MONTH`・`GET_PARAM` の例外は、呼び出し元の例外部を通ってジョブの異常（8）になる（棚卸しの 3.）。シェルの中の SQL（`run_sql`）は本パッケージを呼ばず、`CTL_PROC_DATE` と `CTL_JOB_RUN` を直接読む（`shell/batch.env:94-101`、`shell/day_end.sh:27-28,39-40`） |
| ジョブ（JP1） | 本パッケージを直接呼ぶジョブは無い。プログラムを呼ぶジョブ 43 本（`run_plsql.sh` を `sc=` に書くユニット。`jobnet/CDWH_DAILY.txt` 23、`CDWH_MONTH_END.txt` 7、`CDWH_MONTH_RPT.txt` 12、`CDWH_MONTH_PURGE.txt` 1）と、`run_plsql.sh` を入れ子で呼ぶ `D01_010`（処理日更新）・`M02_020` が、`env="JOB_ID=<ジョブ名>"` でジョブ ID を渡し、それが `START_RUN` の `p_job_id` になる（`jobnet/CDWH_DAILY.txt:67,252`、`shell/day_start.sh:20`、`shell/load_sin.sh:72`）。入れ子の場合に環境変数が子のシェルに渡るのは【推測】（棚卸しの 3.）。判定はどれも `jd=cod; wth=0; tho=4;`（0 正常、1〜4 警告、5 以上 異常。`jp1-unit-definition.md`）。`abr=`（自動のリトライ）はどのユニットにも無く、省いたときは `n`（`jp1-unit-definition.md`）なので、JP1 が自動で流し直して実行の行を重ねることは無い |
| 棚卸しとの照合 | 棚卸しの「`START_RUN` は全プログラム（42 本）」はソースでは 40 ファイル（1.）。棚卸しの 11. の「`START_RUN`・`END_RUN`・`FAIL_RUN`・`LOG_ERROR` は `WHEN OTHERS` で `DBMS_OUTPUT` に出すだけ」はソースと合う |
| 古い設計書との照合 | 引き継ぎ資料（設計書ではない）は「実行の記録は `CTL_JOB_RUN`、警告・エラーは `CTL_ERROR_LOG` とログファイル（`/cdwh/log/cdwh_YYYYMMDD.log`）」「再実行: プログラムは同じ処理日で流し直してよい作り」と書く（`docs/README.md:158,161`）。前者はソースと合う。後者は、本パッケージについては、流し直すと前の実行の行が残る（5. の #1）。引き継ぎ資料による記述で、ソースと食い違うのはこの点だけ |

## 5. 人の判断が要る所

| # | 種類 | 内容 | 根拠 | 確かめる相手・資料 |
|---:|---|---|---|---|
| 1 | 業務の意図 | 異常で止まったジョブを同じ処理日で流し直すと、`START_RUN` は新しい実行 ID で行を足すだけで、前の実行の行（状態 `'E'`、または途中で切れて `'R'`）を消しも直しもしない。`day_end.sh`（`D11_050` 日次終了確認）は処理日の行のうち状態が `'N'` でないものを数えるので、流し直しが正常に終わっても、前の行が残っている限り日次終了確認は異常（8）で終わり、通知が出る。運用ロールには `CTL_JOB_RUN` の `SELECT` しか付与されていない（`ddl/08_grant.sql:39`）。引き継ぎ資料は「同じ処理日で流し直してよい作り」と書く（引き継ぎ資料による）。流し直した後に前の行をどう扱う運用か（手で直すのか、日次終了確認の異常を承知で進めるのか）はソースから決まらない | `plsql/pkg_ctl_common.sql:125-133`、`shell/day_end.sh:27-28,36-45`、`docs/README.md:161` | 運用担当 |
| 2 | 業務の意図 | `START_RUN` が失敗すると（`CTL_PROC_DATE` に行が無い、など）、`DBMS_OUTPUT` に出して NULL を返すだけで、呼び出し元は本処理を続ける。その後の `END_RUN`・`FAIL_RUN` は `RUN_ID = NULL` の 0 行の更新でエラーにならず、`CTL_JOB_RUN` にこの実行の行が残らない。`day_end.sh` は行がある実行しか数えないので、日次終了確認でも見えない。失敗が分かるのは、`sqlplus` の出力ファイルの `START_RUN 失敗` の行だけである。見出しのコメントは「ログが書けないことで本処理を止めない」と理由を書いているが、日次終了確認が実行の記録に頼っていることと合わせて、それでよいか | `plsql/pkg_ctl_common.sql:11-12,136-140,153-158,176-180`、`shell/day_end.sh:27-28`、`shell/run_plsql.sh:59,63,66` | 運用担当、業務担当 |
| 3 | 業務の意図 | `START_RUN` は、自分を呼んだ時点で確定している処理日を `CTL_JOB_RUN.PROC_DATE` に入れる。`PRC_SET_PROC_DATE`（`D01_010` 処理日更新）は処理日を進める前に `START_RUN` を呼ぶので、その実行の行は進める前の処理日（前の日）の行になる。`END_RUN`・`FAIL_RUN` は `PROC_DATE` を直さない。その日の `day_end.sh` は進めた後の処理日で数えるので、処理日更新の実行はその日の日次終了確認に入らない | `plsql/pkg_ctl_common.sql:130`、`plsql/prc_set_proc_date.sql:33,79-93`、`shell/day_end.sh:27-28` | 運用担当 |
| 4 | 不明 | `CTL_ERROR_LOG.ERR_MSG` は `VARCHAR2(4000)` を文字数の単位で作り（`NLS_LENGTH_SEMANTICS = CHAR`）、`LOG_ERROR` は先頭 4000 文字に切り詰めて入れる。DB の設定（`MAX_STRING_SIZE`）と文字コードによっては、4000 バイトを超える値は入らないと考えられ【推測】、そのときは表への登録が失敗してログファイルにだけ残る（3.7 のブロック 1）。日本語のメッセージは 1 文字が複数バイトになる。DB の設定と文字コードは入力に無い。ふだん渡るのは `SQLERRM` や短い文で、`PKG_PARTITION_UTIL` は SQL の文を渡す | `ddl/02_ctl.sql:6,102`、`plsql/pkg_ctl_common.sql:224,227-230`、`plsql/pkg_partition_util.sql:68` | DBA |
| 5 | 不明 | ログファイル `cdwh_<処理日>.log` は、同じ処理日のすべてのプログラムが同じファイルに追記する。同時に動くジョブがある（`D07_010` と `D07_020`、`D09_010`〜`D09_030` など。棚卸しの 2.1）。別々のセッションが同時に `'a'` で開いて書いたときに、行が混ざったり欠けたりしないかは、`UTL_FILE` と OS の動きによる | `plsql/pkg_ctl_common.sql:234,241-243`、`jobnet/CDWH_DAILY.txt:384-385,451-455` | DBA、基盤担当 |
| 6 | 不明 | `START_TS`・`END_TS`・`LOG_TS` とログファイルの日時は、`SYSTIMESTAMP`（DB サーバーの時間帯つきの時刻）を時間帯の無い `TIMESTAMP` に入れた値である。どの時間帯の時刻として入るかは、DB サーバーとセッションの時間帯の設定による | `plsql/pkg_ctl_common.sql:130,155,177,208,235`、`ddl/02_ctl.sql:32-33,99` | DBA |
| 7 | 不具合の可能性 | ログファイルの 1 行は「日時 TAB プログラムID TAB 重要度 TAB コード TAB メッセージ TAB 対象キー」の 1 行 1 件の形（コメント `:232`）で、メッセージの CR・LF は空白に置き換えるが、対象キーの CR・LF は置き換えない。対象キーに改行が入ると、1 件が 2 行以上に分かれて形が崩れる。あわせて、重要度とコードは表では 1 文字・10 文字に切り詰めるが、ファイルには切り詰めずに書くので、長い値を渡すと表とファイルで値が違う。今の呼び出し元が渡す対象キーは `'BASE_MONTH=…'` のような短い文で、改行を含むものは見当たらない（29 か所を見た範囲） | `plsql/pkg_ctl_common.sql:223-224,232,237-240` | 開発担当、ログを読む運用担当 |

件数: 業務の意図 3、不明 3、不具合の可能性 1、計 7。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 1「実行管理共通」） |
