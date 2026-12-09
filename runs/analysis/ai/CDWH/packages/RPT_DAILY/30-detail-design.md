# RPT_DAILY 詳細設計書

> 対象: `PRC_RPT_DELINQ_DAILY_LIST`（延滞先日報作成）、`PRC_RPT_COLLECTION_NOTICE`（督促リスト作成）。ソースは `plsql/prc_rpt_delinq_daily_list.sql`（103 行）、`plsql/prc_rpt_collection_notice.sql`（101 行）。どちらもパッケージに入っていない単独のプロシージャで、仕様部は無い。根拠は「ファイル名:行番号」（`plsql/` は省いて書く）。
> 表記: 【事実】/【推測】/【不明】/【データ】。
> 関連: 概要は `10-overview.md`、機能の単位の説明は `20-basic-design.md`、項目の移送と編集は `40-dataflow.md`。

## 1. サブプログラムの一覧

| 名前 | 公開 / 非公開 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `PRC_RPT_DELINQ_DAILY_LIST`（延滞先日報作成） | 単独 | `PROCEDURE` | 処理日の延滞状況に氏名・連絡先・商品名・元金残高を付けて、`RPT_DELINQ_DAILY_LIST`（延滞先日報）の当日分を作り直す | ジョブ `D10_010`（延滞先日報）→ `run_plsql.sh` | `prc_rpt_delinq_daily_list.sql:18-102` |
| `PRC_RPT_COLLECTION_NOTICE`（督促リスト作成） | 単独 | `PROCEDURE` | 処理日の督促対象に氏名・連絡先・住所を付け、死亡・解散の顧客を除いて、`RPT_COLLECTION_NOTICE`（督促リスト）の当日分を作り直す | ジョブ `D10_020`（督促リスト）→ `run_plsql.sh` | `prc_rpt_collection_notice.sql:18-100` |

本数: 公開 0、非公開 0、単独 2、計 2。

## 2. パッケージの状態

パッケージではないので、パッケージ変数・型・カーソル・初期化部は無い。2 本とも、ローカルの定数と変数だけを持つ。

| 変数・定数 | 型と初期値 | 意味 | 設定する所 | 読む所 |
|---|---|---|---|---|
| `c_program_id`（プログラムID【推測】） | `CONSTANT VARCHAR2(30)`。`'PRC_RPT_DELINQ_DAILY_LIST'` / `'PRC_RPT_COLLECTION_NOTICE'` | 実行管理に記録する自分の名前 | `prc_rpt_delinq_daily_list.sql:22`、`prc_rpt_collection_notice.sql:22` | 同 `:32`、`:32`（`START_RUN` に渡す） |
| `v_run_id`（実行ID【推測】） | `NUMBER`、初期値なし（NULL） | `PKG_CTL_COMMON.START_RUN` が返す実行ID | 同 `:32`、`:32` | 日報 `:47`、`:76`、`:96`、`:100`。督促 `:70`、`:87`、`:94`、`:98` |
| `v_proc_date`（処理日【推測】） | `DATE`、初期値なし | `PKG_CTL_COMMON.GET_PROC_DATE` が返す処理日。抜き出し・削除・登録の基準日 | 同 `:33`、`:33` | 日報 `:39`、`:44`、`:74-75`、`:86`、`:90`。督促 `:39`、`:44`、`:68-69`、`:79` |
| `v_in_cnt`（入力件数） | `NUMBER := 0` | 処理日の入力の件数。論理名は手順のコメント「入力件数」（日報 `:35`、督促 `:35`）による | 日報 `:36-39`、督促 `:36-39` | 日報 `:96`。督促 `:82`、`:94` |
| `v_del_cnt`（削除件数【推測】） | `NUMBER := 0`（日報だけ） | 消した当日分の既存行の数 | 日報 `:45` | 日報 `:46`、`:48` |
| `v_excl_cnt`（除外件数【推測】） | `NUMBER := 0`（督促だけ） | 入力件数から登録件数を引いた数。死亡・解散の顧客として除いた数として記録する | 督促 `:82` | 督促 `:86`、`:88` |
| `v_out_cnt`（出力件数【推測】） | `NUMBER := 0` | 登録した行の数（`SQL%ROWCOUNT`） | 日報 `:91`、督促 `:81` | 日報 `:96`。督促 `:82`、`:94` |

- 宣言した変数はどれも値を入れ、使っている【事実】（上の表）。値を入れずに使う変数、入れたのに使わない変数は無い。
- 引数 `p_job_id`（ジョブID）は `START_RUN` に渡すだけで、ほかには使わない（日報 `:19`、`:32`、督促 `:19`、`:32`）。論理名は見出しのコメントによる（日報 `:8`、督促 `:9`）。

## 3. サブプログラムの詳細

### 3.1 PRC_RPT_DELINQ_DAILY_LIST（単独）

- **目的**: 処理日の延滞状況（`DWH_DELINQUENCY_DAILY`（延滞状況日次））1 件ごとに、顧客の氏名・名称、主たる住所の電話番号と住所、融資商品の商品名、当日の元金残高を付けて、`RPT_DELINQ_DAILY_LIST`（延滞先日報）に当日分として作る（見出し `prc_rpt_delinq_daily_list.sql:4-6`）。表のコメントは「営業店向けの延滞先一覧（当日分）」（`ddl/06_rpt.sql:28`）。
- **呼び出し元**: ジョブネット `CDWH_DAILY`（日次バッチ 融資・延滞管理）→ `JN_D10_RPT_DAILY`（日次帳票・送信）→ ジョブ `D10_010`（延滞先日報）→ `/cdwh/bin/run_plsql.sh`（`prm="PRC_RPT_DELINQ_DAILY_LIST"`、`env="JOB_ID=D10_010"`。`jobnet/CDWH_DAILY.txt:522-534`）→ `PRC_RPT_DELINQ_DAILY_LIST('D10_010')`。`run_plsql.sh` は、`PRC_` で始まるプログラムID をそのまま呼び、第 1 引数に環境変数 `JOB_ID`（無ければ `'MANUAL'`）を文字列で渡す（`shell/run_plsql.sh:33,49,53-57`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id`（ジョブID） | `VARCHAR2` | IN | 呼んだジョブの名前 | 検査しない。`START_RUN` に渡すだけ（`:32`）。`run_plsql.sh` が `^[A-Za-z0-9_]{1,30}$` の形だけを通すので、ジョブから呼ばれたときは NULL にならない（`shell/run_plsql.sh:40-43`） |

  戻り値は無い（`PROCEDURE`）。

- **処理の流れ**:
  1. `PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id)` で実行の開始を記録し、実行ID を `v_run_id` に受ける（`:32`）。`START_RUN` は自律トランザクションで `CTL_JOB_RUN`（実行管理）に状態 `'R'` の行を登録して確定し、失敗したときは例外を出さずに NULL を返す（`pkg_ctl_common.sql:115-141`）。このプロシージャは `v_run_id` が NULL かどうかを確かめない。
  2. `PKG_CTL_COMMON.GET_PROC_DATE` で処理日を `v_proc_date` に受ける（`:33`）。`CTL_PROC_DATE`（処理日付管理）の `SYSTEM_ID='CDWH'` の行の `PROC_DATE` を返し、行が無ければ `-20001` の例外を出す（`pkg_ctl_common.sql:66-78`）。
  3. 入力件数を数える。`DWH_DELINQUENCY_DAILY` のうち `BASE_DATE = v_proc_date` の行の数を `v_in_cnt` に入れる（`:36-39`）。
  4. 当日分を消す。`RPT_DELINQ_DAILY_LIST` の `BASE_DATE = v_proc_date` の行を `DELETE` し、消した行の数を `v_del_cnt` に入れる（`:43-45`）。
  5. `v_del_cnt > 0` のときだけ、`PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'I', NULL, '当日分の既存行を削除して作り直します（<v_del_cnt> 件）', NULL)` を呼ぶ（`:46-49`）。`LOG_ERROR` は自律トランザクションで `CTL_ERROR_LOG`（エラーログ）に登録して確定し、ログファイル `/cdwh/log/cdwh_<処理日>.log` に追記する（`pkg_ctl_common.sql:197-255`、`ddl/00_directory.sql:12`）。
  6. 延滞先日報を登録する（`:56-90`）。`INSERT INTO RPT_DELINQ_DAILY_LIST (17 列) SELECT ...` の 1 文で、次の結合をする。項目に何が入るかは `40-dataflow.md` の 2.1。
     - 起点: `DWH_DELINQUENCY_DAILY d`、条件 `d.BASE_DATE = v_proc_date`（`:78`、`:90`）
     - `DWH_CUSTOMER cu`（顧客（履歴））を外部結合。条件 `cu.CUST_NO = d.CUST_NO AND cu.CURRENT_FLG = '1'`（`:79-81`）
     - `DWH_CUSTOMER_CONTACT ct`（顧客連絡先）を外部結合。条件 `ct.CUST_NO = d.CUST_NO AND ct.ADDR_SEQ = 1`（`:82-84`）
     - `DWH_LOAN_BALANCE_DAILY bl`（貸出残高日次）を外部結合。条件 `bl.BASE_DATE = v_proc_date AND bl.LOAN_NO = d.LOAN_NO`（`:85-87`）
     - `MST_PRODUCT pr`（融資商品マスタ）を外部結合。条件 `pr.PRODUCT_CD = d.PRODUCT_CD`（`:88-89`）。適用開始日・適用終了日（`VALID_FROM`・`VALID_TO`）は条件に入れていない
     - 並び順の指定は無い。コメントは「並び（店番、延滞日数の降順）は書き出し時に付ける」（`:54`）。書き出す側は `ORDER BY BRANCH_CD, DELINQ_DAYS DESC, LOAN_NO` で読む（`pkg_file_export.sql:124-126`）ので、登録の順に頼る処理は無い【事実】
  7. 登録した行の数を `v_out_cnt` に入れる（`:91`）。
  8. `COMMIT` する（`:95`）。
  9. `PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt)` で正常の終了を記録する（`:96`）。`END_RUN` は自律トランザクションで `CTL_JOB_RUN` の該当の行を状態 `'N'` と件数に更新し、失敗しても例外を出さない（`pkg_ctl_common.sql:145-164`）。
- **業務の規則**:

  | 判定 | 条件 | 結果 | 根拠 |
  |---|---|---|---|
  | 載せる貸出 | 延滞状況日次の基準日が処理日 | 1 貸出 1 行で載せる。ほかに行を外す条件は無い（死亡・解散の顧客も載る） | `:78`、`:90` |
  | 氏名・名称 | 顧客（履歴）に現在フラグ `'1'` の行がある / 無い | ある: その行の `CUST_NAME_KANJI`。無い: NULL | `:65`、`:79-81` |
  | 電話番号・住所 | 顧客連絡先に住所連番 1 の行がある / 無い | ある: その行の電話番号と「住所1 + 半角空白 1 つ + 住所2」。無い: 電話番号は NULL、住所は半角空白 1 つ（下の注） | `:66-67`、`:82-84` |
  | 商品名 | 融資商品マスタに商品コードの行がある / 無い | ある: `PRODUCT_NAME`。無い: NULL | `:68`、`:88-89` |
  | 元金残高 | 貸出残高日次に処理日・同じ貸出番号の行がある / 無い | ある: `PRINCIPAL_BAL`。無い: 0（`NVL`） | `:73`、`:85-87` |
  | 当日分の既存行 | 消した行が 1 件以上 | 情報（`'I'`）のログを 1 件残す。0 件なら残さない | `:46-49` |

  - 注: 住所は `ct.ADDRESS1 || ' ' || ct.ADDRESS2` である（`:67`）。Oracle の文字の連結は NULL を空の文字として扱うので、連絡先の行が無いとき、または住所1・住所2 がともに NULL のときも、結果は NULL ではなく半角空白 1 つになる。住所2 だけが NULL なら末尾に空白が残る。【事実】（連結の文法による）
  - 計算は無い（集計・丸めは無い）。
- **トランザクション**: 削除（手順 4）と登録（手順 6）は同じトランザクションで、手順 8 の `COMMIT` で一緒に確定する（`:95`）。途中で止まったときは `ROLLBACK`（`:99`）で、削除も登録も取り消され、当日分は流す前の状態に戻る。ただし、`START_RUN`・`LOG_ERROR`・`END_RUN`・`FAIL_RUN` は自律トランザクションで自分で確定する（`pkg_ctl_common.sql:120,133,151,159,173,181,205,226`）ので、手順 1 の実行の記録と手順 5 の情報のログは、取り消しの後も残る。手順 5 の「作り直します」のログは、その後に失敗しても残る。`SAVEPOINT` は無い。
- **エラーのときの動き**: ブロックは 1 段で、例外部は `WHEN OTHERS` だけ（`:97-101`）。

  | 段 | 受けるエラー | その後 |
  |---|---|---|
  | 本体（`:28-101`） | 手順 2〜8 のすべてのエラー（`GET_PROC_DATE` の `-20001`、`DELETE`・`INSERT` のエラー、`COMMIT` のエラー） | `ROLLBACK` → `PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM)` → `RAISE` で同じ例外を呼び出し元へ上げ直す（`:98-101`） |
  | 呼び出し元（`run_plsql.sh` の SQL*Plus） | 上げ直された例外 | `WHENEVER SQLERROR EXIT 8 ROLLBACK` で 8 を返して終わる（`shell/run_plsql.sh:65`、`product-behavior.md` の「SQL*Plus」）。シェルは 8 を返す（ログに接続エラーの文字があれば 12。`shell/run_plsql.sh:78-91`） |

  - 手順 1 の `START_RUN` と手順 9 の `END_RUN` は、自分の中で例外を握りつぶすので、ここには来ない（`pkg_ctl_common.sql:136-140,160-163`）。`END_RUN` が失敗しても、このプロシージャは正常で終わり、`CTL_JOB_RUN` の行は状態 `'R'` のまま残る。
  - `START_RUN` が NULL を返したときは、そのまま進む。当日の延滞状況が 1 件以上あれば、`INS_RUN_ID`（`NOT NULL`、`ddl/06_rpt.sql:24`）に NULL を入れることになり `INSERT` がエラーになる。0 件なら `INSERT` は 0 件でエラーにならず、正常で終わる。このとき `END_RUN(NULL, ...)`・`FAIL_RUN(NULL, ...)` はどの行も更新しない（`pkg_ctl_common.sql:158,180`）。5. の #2。
  - `FAIL_RUN` に渡すのは `SQLERRM` だけで、エラーの行やキーは渡さない（`:100`）。
  - 例外部の無い `SELECT INTO` は手順 3 の `COUNT(*)` だけで、行が無くても 1 行を返すので `NO_DATA_FOUND` は起きない。
  - 起こり得るエラー（ソースで追える範囲）: 住所の桁あふれ（ORA-12899。5. の #1）、主キー `(BASE_DATE, LOAN_NO)`（`ddl/06_rpt.sql:26`）の重複（ORA-00001。顧客（履歴）に現在フラグ `'1'` の行が 2 行ある顧客がいるとき。5. の #7）。どちらも全件が取り消され、ジョブは異常で終わる。
- **再実行**: 同じ処理日で流し直すと、手順 4 で当日分を消してから作り直すので、入力が変わっていなければ同じ行ができる【事実】（`:43-44`、`:56-90`。見出しも「何度流してもよい」とする `:12`）。2 回目は手順 5 の情報のログが 1 件増える。`START_RUN` は流すたびに新しい実行ID で行を登録する（`pkg_ctl_common.sql:125-132`）ので、前の回の実行の記録（異常なら状態 `'E'`）は残る。ファイルは作らないので、作り直した内容をファイルに出すには `D10_030`（書き出し）を流す必要がある（`jobnet/CDWH_DAILY.txt:518`）。

### 3.2 PRC_RPT_COLLECTION_NOTICE（単独）

- **目的**: 処理日の督促対象（`MRT_COLLECTION_LIST`（督促対象））1 件ごとに、顧客の氏名・名称（漢字・カナ）、主たる住所の電話番号・携帯電話番号・住所を付けて、`RPT_COLLECTION_NOTICE`（督促リスト）に当日分として作る。死亡・解散の顧客は「相続担当が別に扱うため」載せない（見出し `prc_rpt_collection_notice.sql:4-7`、更新履歴 `:16`）。表のコメントは「営業店システムに送る督促リスト（当日分）」（`ddl/06_rpt.sql:67`）。
- **呼び出し元**: `CDWH_DAILY` → `JN_D10_RPT_DAILY` → ジョブ `D10_020`（督促リスト）→ `/cdwh/bin/run_plsql.sh`（`prm="PRC_RPT_COLLECTION_NOTICE"`、`env="JOB_ID=D10_020"`。`jobnet/CDWH_DAILY.txt:535-547`）→ `PRC_RPT_COLLECTION_NOTICE('D10_020')`（`shell/run_plsql.sh:33,49,53-57`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id`（ジョブID） | `VARCHAR2` | IN | 呼んだジョブの名前 | 検査しない。`START_RUN` に渡すだけ（`:32`）。ジョブから呼ばれたときは NULL にならない（`shell/run_plsql.sh:40-43`） |

  戻り値は無い（`PROCEDURE`）。

- **処理の流れ**:
  1. `PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id)` で実行の開始を記録し、実行ID を `v_run_id` に受ける（`:32`）。動きは 3.1 の手順 1 と同じ。
  2. `PKG_CTL_COMMON.GET_PROC_DATE` で処理日を `v_proc_date` に受ける（`:33`）。動きは 3.1 の手順 2 と同じ。
  3. 入力件数を数える。`MRT_COLLECTION_LIST` のうち `BASE_DATE = v_proc_date` の行の数を `v_in_cnt` に入れる（`:36-39`）。
  4. 当日分を消す。`RPT_COLLECTION_NOTICE` の `BASE_DATE = v_proc_date` の行を `DELETE` する（`:43-44`）。消した行の数は数えず、ログにも残さない（3.1 の手順 4・5 との違い）。
  5. 督促リストを登録する（`:50-80`）。`INSERT INTO RPT_COLLECTION_NOTICE (17 列) SELECT ...` の 1 文で、次の結合をする。項目に何が入るかは `40-dataflow.md` の 2.2。
     - 起点: `MRT_COLLECTION_LIST ml`、条件 `ml.BASE_DATE = v_proc_date`（`:72`、`:79`）
     - `DWH_CUSTOMER cu` を外部結合。条件 `cu.CUST_NO = ml.CUST_NO AND cu.CURRENT_FLG = '1'`（`:73-75`）
     - `DWH_CUSTOMER_CONTACT ct` を外部結合。条件 `ct.CUST_NO = ml.CUST_NO AND ct.ADDR_SEQ = 1`（`:76-78`）
     - 外す条件: `NVL(cu.DECEASED_FLG, '0') <> '1'`（`:80`）。結合の後の `WHERE` なので、死亡・解散フラグが `'1'` の顧客の行が外れる。顧客（履歴）に現在の行が無い貸出と、フラグが NULL の顧客は、`'0'` と見なされて残る
     - 並び順の指定は無い。書き出す側が `ORDER BY BRANCH_CD, COLLECTION_STAGE DESC, LOAN_NO` で読む（`pkg_file_export.sql:149-151`）
  6. 登録した行の数を `v_out_cnt` に入れ、`v_excl_cnt := v_in_cnt - v_out_cnt` とする（`:81-82`）。
  7. `v_excl_cnt > 0` のときだけ、`PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'I', NULL, '死亡・解散の顧客を督促リストから除外しました（<v_excl_cnt> 件）', NULL)` を呼ぶ（`:86-89`）。見出しのコメントは「件数だけを残す」（`:84`）で、どの貸出を外したかは残さない。
  8. `COMMIT` する（`:93`）。
  9. `PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt)` で正常の終了を記録する（`:94`）。
- **業務の規則**:

  | 判定 | 条件 | 結果 | 根拠 |
  |---|---|---|---|
  | 載せる貸出 | 督促対象の基準日が処理日、かつ、顧客の現在の行の死亡・解散フラグが `'1'` でない（現在の行が無い、フラグが NULL も含む） | 1 貸出 1 行で載せる | `:72`、`:79-80` |
  | 外す貸出 | 顧客の現在の行の死亡・解散フラグが `'1'` | 載せない。件数だけを情報のログに残す | `:80`、`:82`、`:86-89` |
  | 氏名・名称（漢字・カナ） | 顧客（履歴）に現在フラグ `'1'` の行がある / 無い | ある: その行の値。無い: NULL | `:58-59`、`:73-75` |
  | 電話番号・携帯電話番号・住所 | 顧客連絡先に住所連番 1 の行がある / 無い | ある: その行の値と「住所1 + 半角空白 1 つ + 住所2」。無い: 電話番号・携帯電話番号は NULL、住所は半角空白 1 つ（3.1 の注と同じ） | `:60-62`、`:76-78` |

  - 除外件数は「入力件数 − 登録件数」で数える（`:82`）。同じトランザクションの中で、同じ条件 `BASE_DATE = v_proc_date` で数えて登録しているので、外部結合で行が増えない限り、`:80` の条件で外れた行の数に等しい【推測】（結合で行が増えるのは、現在フラグ `'1'` の行が 2 行ある顧客がいるときで、そのときは主キーの重複で登録自体がエラーになる。5. の #7）。
  - 死亡・解散フラグの値は `'1'` だけを外す。ほかの値の意味は DDL のコメントに無い（`ddl/04_dwh.sql:49`）。
  - 計算は無い（集計・丸めは無い）。
- **トランザクション**: 3.1 と同じ。削除（手順 4）と登録（手順 5）は手順 8 の `COMMIT` で一緒に確定し（`:93`）、途中で止まれば `ROLLBACK`（`:97`）で両方取り消される。手順 7 の情報のログは `COMMIT` の前に自律トランザクションで確定するので、その後に `COMMIT` が失敗しても残る。
- **エラーのときの動き**: 3.1 と同じ形（`:95-99`。`ROLLBACK` → `FAIL_RUN(v_run_id, SQLERRM)` → `RAISE`）。`START_RUN` が NULL を返したときの動き、起こり得るエラー（住所の桁あふれ、主キー `(BASE_DATE, LOAN_NO)`（`ddl/06_rpt.sql:65`）の重複）も 3.1 と同じ。
- **再実行**: 3.1 と同じく、当日分を消して作り直すので、入力が変わっていなければ同じ行ができる（`:43-44`、見出し `:12`）。ただし入力の `MRT_COLLECTION_LIST` は「当日分だけ保持」の表で、`PRC_MRT_COLLECTION_LIST` が `TRUNCATE` して作り直す（`ddl/05_mrt.sql:276`、棚卸しの 6.）。処理日が進んで次の日の督促対象が作られた後は、前の処理日の督促リストを作り直すことはできない（処理日は `CTL_PROC_DATE` から取るので、流した時点の処理日の分を作る）【事実】。

### 3.3 2 本の見比べ

2 本は同じ並び（実行開始 → 処理日 → 入力件数 → 当日分の削除 → `INSERT ... SELECT` → 確定 → 実行終了、例外部は `ROLLBACK` → `FAIL_RUN` → `RAISE`）で書かれている。同じ形のかたまりが 3 つ以上並ぶ処理ではないので、型とかたまりの一覧は作らず、1 行ずつ見比べた（`rules-design.md`）。違いは次のとおり。

| 違い | 延滞先日報（3.1） | 督促リスト（3.2） |
|---|---|---|
| 削除した件数 | 数えて、1 件以上なら情報のログを残す（`prc_rpt_delinq_daily_list.sql:45-49`） | 数えず、ログも残さない（`prc_rpt_collection_notice.sql:43-44`） |
| 行を外す条件 | 無い | 死亡・解散フラグ `'1'` を外し、件数をログに残す（`:80`、`:82-89`） |
| 起点 | `DWH_DELINQUENCY_DAILY`（延滞している貸出） | `MRT_COLLECTION_LIST`（督促対象） |
| 顧客番号の列 | 登録する（`:64`） | 表に列が無い（`ddl/06_rpt.sql:47-66`） |
| ほかに結合する表 | 貸出残高日次、融資商品マスタ | 無し |

顧客（履歴）と顧客連絡先の結合条件、住所の連結の式は 2 本で同じ（日報 `:67`、`:79-84`、督促 `:62`、`:73-78`）。

## 4. 確認した点

| 項目 | 結果 |
|---|---|
| トランザクション | 2 本とも、確定は最後の `COMMIT` の 1 か所（日報 `:95`、督促 `:93`）、取り消しは例外部の `ROLLBACK` の 1 か所（日報 `:99`、督促 `:97`）。`SAVEPOINT` は無い。確定を呼び出し元に任せていない。`PRAGMA AUTONOMOUS_TRANSACTION` はこの 2 本には無いが、呼ぶ `PKG_CTL_COMMON` の 4 本にある（`pkg_ctl_common.sql:120,151,173,205`） |
| 例外 | 例外部は `WHEN OTHERS` で `ROLLBACK` → `FAIL_RUN` → `RAISE`（日報 `:97-101`、督促 `:95-99`）。握りつぶしは無い。入れ子のブロックは無い。明示カーソルは無い。`RAISE_APPLICATION_ERROR` は無い（`GET_PROC_DATE` が `-20001` を出し得る。`pkg_ctl_common.sql:77`）。例外部の無い `SELECT INTO` は `COUNT(*)` だけで、`NO_DATA_FOUND`・`TOO_MANY_ROWS` は起きない。呼ぶ `START_RUN`・`END_RUN` の失敗は握りつぶされる（`pkg_ctl_common.sql:136-140,160-163`。5. の #2） |
| 状態 | パッケージ変数は無い。呼ぶ `PKG_CTL_COMMON` のパッケージ変数 `g_run_id`・`g_program_id` は `START_RUN` が入れ、`LOG_ERROR` が使う（`pkg_ctl_common.sql:61-62,123-124,134,214-216`）。2 本の呼び出しは別々の `sqlplus` のセッションなので、互いの値は見えない【推測】（`run_plsql.sh` が 1 回ごとに `sqlplus` を起こすため。`shell/run_plsql.sh:63`） |
| 再帰 | 無し |
| 動的 SQL | 無し |
| 暗黙の動作 | 日付は `DATE` どうしの比較だけで、文字との変換は無い（日報 `:39,44,86,90`、督促 `:39,44,79`）。ログの文で件数（`NUMBER`）を文字に連結する所で暗黙の変換がある（日報 `:48`、督促 `:88`）。整数なので書式の影響は小さいと考えられる【推測】。NULL の扱い: 元金残高は `NVL(..., 0)`（日報 `:73`）、死亡・解散フラグは `NVL(..., '0')`（督促 `:80`）。住所の連結は NULL でも半角空白 1 つになる（3.1 の注）。`SYSDATE` は使わず、`UPD_TS` に `SYSTIMESTAMP` を入れる（日報 `:77`、督促 `:71`）。処理日は `CTL_PROC_DATE` から取るので、日付をまたいで流れても抜き出す日は変わらない。`CTL_PROC_DATE.PROC_DATE` に時刻が入っているかは【不明】（入っていれば `BASE_DATE` との等号で行が合わない。入れる側の `PRC_SET_PROC_DATE` は別のまとまり） |
| 計算 | 計算・丸めは無い。桁: 住所は `ADDRESS1`（200 文字）＋空白 1 ＋ `ADDRESS2`（200 文字）で最大 401 文字、入れ先の `ADDRESS` は 400 文字（`ddl/04_dwh.sql:60-61`、`ddl/06_rpt.sql:15,55`。どちらも `NLS_LENGTH_SEMANTICS = CHAR`。`ddl/04_dwh.sql:6`、`ddl/06_rpt.sql:6`）。5. の #1。ほかの列は移送元と入れ先の型・桁が同じ（`40-dataflow.md` の 2.1・2.2） |
| 問い合わせの書き方 | 階層の問い合わせ、`WITH` 句、`UNION` は無い。外部結合の条件はすべて `ON` に書き、外す条件は `WHERE` に書く（督促 `:80` は結合の後に効く）。動かない処理（定数だけで成り立たない条件、コメントにした文）は無い |
| 性能と排他 | `INSERT ... SELECT` の 1 文で、ループは無い。`BULK COLLECT`・`FORALL`・`FOR UPDATE`・`LOCK TABLE` は無い。2 本は同時に動く（`D10_010` と `D10_020` の間に `ar=` が無い。`jobnet/CDWH_DAILY.txt:518-521`）が、書く表が別で、読む表（顧客（履歴）、顧客連絡先）は読むだけ。`RPT_` の 2 表は日のパーティションではなく、過去の日の行を消す処理が入力に無いので、行が積み上がる（5. の #9） |
| 権限と外とのやり取り | `AUTHID` の指定は無い。省いたときは定義者の権限で動くと考えられる【推測】（製品の標準の動きとして）。実行権限は `CDWH_BATCH` に付けている（`99_grant_exec.sql:51-52`）。`run_plsql.sh` は `ALTER SESSION SET CURRENT_SCHEMA = CDWH` をしてから呼ぶ（`shell/run_plsql.sh:68`）。DB リンク、`UTL_FILE`（直接）、`UTL_HTTP`、`DBMS_SCHEDULER`、メールは無い。ファイルへの書き出しは、呼ぶ `LOG_ERROR` がディレクトリオブジェクト `DIR_CDWH_LOG`（`/cdwh/log`。`ddl/00_directory.sql:12`）に追記（`'a'`）で行う（`pkg_ctl_common.sql:241`）。トリガー、シノニム、ビュー、一時テーブルは、読み書きする表に無い（`ddl/` に、この 7 表を対象とするトリガー・シノニムは無い。ビューはこの 2 本からは読まない）。書く 2 表は帳票ロール（本部の帳票画面）に `SELECT` を付けている（`ddl/08_grant.sql:29-31`）。読む `DWH_CUSTOMER_CONTACT` は `PUBLIC` に `SELECT` を付けている（`ddl/08_grant.sql:16`） |
| 起動シェル | `run_plsql.sh`。`batch.env` を読み、平文の接続文字列 `CONNECT_STR` で `sqlplus` を起こす（`shell/run_plsql.sh:21,24,63`。値は写さない）。`WHENEVER SQLERROR EXIT 8 ROLLBACK`、`SET SERVEROUTPUT ON`、呼び出し文、`EXIT 0`（`shell/run_plsql.sh:64-73`）。出力は `/cdwh/log/<プログラムID>_<日時>.log` に上書きのリダイレクトで入る（`shell/run_plsql.sh:59,63`）。この 2 本は `DBMS_OUTPUT` を呼ばないが、呼ぶ `PKG_CTL_COMMON` が失敗したときに `DBMS_OUTPUT` に出す文はこのファイルに入る【推測】（`SERVEROUTPUT ON` のため） |
| ジョブ（JP1） | `D10_010`・`D10_020` は `JN_D10_RPT_DAILY` の先頭で、互いに先行が無く同時に動く。後続は両方を先行に持つ `D10_030`（`jobnet/CDWH_DAILY.txt:518-519`）。`jd=cod; wth=0; tho=4;`（`:531-533`、`:544-546`）で、0 は正常、8・12 は異常（`jp1-unit-definition.md` の「終了コードの判定」）。異常で終わると `D10_030` 以降は実行されない（同「終わり方と、後続・リカバリー・リトライ」）。`abr=` は指定なし。`etm=120`（`:529`、`:542`）は参考資料に無く、意味は【不明】。`ex=` は配下に無く、ルートの `ex="cdwh-bat01"`（`jobnet/CDWH_DAILY.txt:32`）を継ぐと考えられる【推測】。`JN_D10_RPT_DAILY` の先行は `JN_D09_MRT_DAILY`（`jobnet/CDWH_DAILY.txt:44`） |

- 古い設計書（引き継ぎ資料）との照合: `RPT_` は「INSERT … SELECT、UTL_FILE で書き出し」（`docs/README.md:34`）、「プログラムは同じ処理日で流し直してよい作り」（`docs/README.md:161`）と書かれており、ソースと食い違いは無い。
- 書き出す 2 表の列は、`INSERT` の列の並びと値の並びを 1 つずつ対にして照らし、17 列とも順が合っている（日報 `:57-60` と `:61-77`、督促 `:51-54` と `:55-71`）。DDL の列の数も 17 と 17（`ddl/06_rpt.sql:9-25`、`:48-64`）。

## 5. 人の判断が要る所

| # | 種類 | 内容 | 根拠 | 確かめる相手・資料 |
|---:|---|---|---|---|
| 1 | 不具合の可能性 | 住所を「住所1 + 空白 1 + 住所2」で作るが、住所1・住所2 はそれぞれ最大 200 文字で、合わせて最大 401 文字になる。入れ先の `ADDRESS` は 400 文字なので、両方が 200 文字近い顧客がいると `INSERT` が ORA-12899 になる。その日の延滞先日報（または督促リスト）は 1 行も作られず（削除も取り消され前の状態に戻る）、ジョブは 8 で異常終了し、`D10_030`（書き出し）以降の書き出し・件数確認・送信は動かない。2 本とも同じ | `prc_rpt_delinq_daily_list.sql:67`、`prc_rpt_collection_notice.sql:62`、`ddl/04_dwh.sql:60-61`、`ddl/06_rpt.sql:15,55` | 業務の担当（住所の最大の長さ）、データの管理者（実際の住所の長さ） |
| 2 | 不具合の可能性 | `START_RUN` が失敗すると例外を出さず NULL を返す（`PKG_CTL_COMMON` の動き）が、2 本とも NULL を確かめずに進む。当日の入力が 1 件以上なら `INS_RUN_ID`（`NOT NULL`）に NULL を入れて `INSERT` がエラーになり、異常で終わる。当日の入力が 0 件なら正常で終わるが、`CTL_JOB_RUN` に実行の記録が 1 行も残らない（`END_RUN(NULL, …)` はどの行も更新しない）。日次の終わりの確認は `CTL_JOB_RUN` の状態で数える（棚卸しの 3.）ので、記録の無い実行は数えられない【推測】 | `prc_rpt_delinq_daily_list.sql:32,76,96`、`prc_rpt_collection_notice.sql:32,70,94`、`pkg_ctl_common.sql:136-140,153-158`、`ddl/06_rpt.sql:24,63` | 開発の担当（`PKG_CTL_COMMON` の設計書と合わせて） |
| 3 | 業務の意図 | 住所の連結は NULL を空の文字として扱うので、顧客連絡先に住所連番 1 の行が無い貸出、または住所1・住所2 がともに NULL の貸出では、住所に NULL ではなく半角空白 1 つが入る。住所2 だけが NULL なら末尾に空白が残る。そのまま書き出しのファイルにも出る（`pkg_file_export.sql:130,155`）。受け取る営業店システムで空白の住所をどう扱うか | `prc_rpt_delinq_daily_list.sql:67,82-84`、`prc_rpt_collection_notice.sql:62,76-78` | 業務の担当、営業店システムの担当 |
| 4 | 業務の意図 | 顧客（履歴）に現在の行が無い貸出、顧客連絡先に住所連番 1 の行が無い貸出も、外部結合なので外されず、氏名・電話番号が空のまま載る。督促リストでは、現在の行が無い顧客は死亡・解散かどうかが分からないまま載る（`NVL(…, '0')`） | `prc_rpt_delinq_daily_list.sql:79-84`、`prc_rpt_collection_notice.sql:73-80` | 業務の担当（延滞管理・督促の担当部署） |
| 5 | 業務の意図 | 延滞先日報の元金残高は、貸出残高日次に処理日の行が無いと 0 を入れる。残高が本当に 0 の貸出と、残高の行が無い貸出が、帳票の上で区別できない | `prc_rpt_delinq_daily_list.sql:73,85-87` | 業務の担当 |
| 6 | 業務の意図 | 督促リストは死亡・解散フラグ `'1'` の顧客を「相続担当が別に扱うため」外すが、延滞先日報は外さない（同じ営業店向けで、氏名・電話番号・住所を載せる）。延滞先日報に死亡・解散の顧客が載るのが意図どおりか | `prc_rpt_collection_notice.sql:7,16,80`、`prc_rpt_delinq_daily_list.sql:78-90` | 業務の担当（延滞管理・相続担当） |
| 7 | 不明 | 2 本とも、顧客（履歴）を現在フラグ `'1'` だけで結合している。DDL には顧客番号と現在フラグの組の一意の制約が無い（主キーは顧客番号と有効開始日、索引は一意でない）。現在の行が 2 行ある顧客がいると、同じ貸出が 2 行になって主キー `(BASE_DATE, LOAN_NO)` の重複で `INSERT` がエラーになり、その日の帳票は作られず異常で終わる。現在の行が顧客ごとに 1 行であることは、顧客（履歴）を作る `PKG_DWH_CUSTOMER` の作りで決まる | `prc_rpt_delinq_daily_list.sql:79-81`、`prc_rpt_collection_notice.sql:73-75`、`ddl/04_dwh.sql:29,31`、`ddl/06_rpt.sql:26,65` | `PKG_DWH_CUSTOMER` の設計書、データの管理者 |
| 8 | 不明 | `CTL_PROC_DATE.PROC_DATE` に時刻が入らないことを前提に、`BASE_DATE = v_proc_date` の等号で抜き出し・削除している。時刻が入ると 1 行も合わない | `prc_rpt_delinq_daily_list.sql:39,44,90`、`prc_rpt_collection_notice.sql:39,44,79`、`pkg_ctl_common.sql:70-73` | 処理日を進める `PRC_SET_PROC_DATE` の設計書 |
| 9 | 不明 | 書く 2 表は当日分を消して作り直すだけで、過去の処理日の行を消す処理が入力に無い。保存期間切れ削除の初期値（`CTL_PARAM` の `PURGE`）にも 2 表は入っていない。本番の `CTL_PARAM` の値は【不明】。氏名・電話番号・住所を含む行が、日ごとに積み上がって残る | `prc_rpt_delinq_daily_list.sql:43-44`、`prc_rpt_collection_notice.sql:43-44`、`00_param.sql:27-32` | 運用担当（本番の `CTL_PARAM`、帳票の保存期間の決まり） |
| 10 | 不明 | `D10_010`・`D10_020` が異常で終わったとき、`JN_D10_RPT_DAILY` を先行に持つ `R_JN_D10_RPT_DAILY`（異常通知、`ty=rj`）が動くか。`ty=rj` は参考資料に無い。また `etm=120` の意味も参考資料に無い | `jobnet/CDWH_DAILY.txt:55,529,542,736-742` | JP1 の運用担当 |

種類別の件数: 業務の意図 4、不明 4、不具合の可能性 2（計 10）。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書） |
