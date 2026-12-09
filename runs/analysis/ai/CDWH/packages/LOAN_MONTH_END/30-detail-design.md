# LOAN_MONTH_END 詳細設計書

> 対象: まとまり 11「月末の確定」。単独プロシージャ `PRC_LOAN_MONTH_END`（貸出月末残高確定。`input/CDWH/plsql/prc_loan_month_end.sql`、128 行）、`PRC_COLLATERAL_ALLOC`（保全配分。`input/CDWH/plsql/prc_collateral_alloc.sql`、173 行）。あわせて、月末処理を起動するシェル `month_check.sh`（月末判定。`input/CDWH/shell/month_check.sh`、41 行）をこのまとまりで書く。パッケージを含まない組なので、仕様部は無い。根拠は「ファイル名:行番号」（`plsql/`・`shell/`・`ddl/`・`jobnet/` は `input/CDWH/` の下）。
> 表記: 【事実】/【推測】/【不明】/【データ】。
> 関連: 概要は `10-overview.md`、機能の単位の説明は `20-basic-design.md`、項目の移送と編集は `40-dataflow.md`。

## 1. サブプログラムの一覧

| 名前 | 公開 / 非公開 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `PRC_LOAN_MONTH_END`（貸出月末残高確定） | 単独 | `PROCEDURE` | 月末営業日の貸出残高に契約・商品・顧客・延滞の属性を付けて、`DWH_LOAN_MONTH_END`（貸出月末残高）の対象月のパーティションに入れ直す | ジョブ `M01_010`（貸出月末残高）→ `run_plsql.sh` | `plsql/prc_loan_month_end.sql:2-127` |
| `PRC_COLLATERAL_ALLOC`（保全配分） | 単独 | `PROCEDURE` | 対象月の貸出ごとの債権額に、担保の処分可能見込額と保証会社の保証を順に充て、`DWH_COLLATERAL_ALLOC`（保全配分（月次））の対象月のパーティションに入れ直す | ジョブ `M01_020`（保全配分）→ `run_plsql.sh` | `plsql/prc_collateral_alloc.sql:2-172` |

本数: 公開 0、非公開 0、単独 2、計 2。

このまとまりで書くシェル（PL/SQL の部品ではないので本数に入れない）:

| 名前 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|
| `month_check.sh`（月末判定） | シェル | `CTL_PROC_DATE`（処理日付管理）の `MONTH_END_FLG`（月末処理日フラグ（1:月末営業日））が `'1'` なら、ルートジョブネット `CDWH_MONTH_END`（月次 月末処理（月末判定から起動））を `ajsentry -n` で登録する | ジョブ `D11_010`（月末判定） | `shell/month_check.sh:1-41` |

## 2. パッケージの状態

パッケージではないので、パッケージ変数・初期化部・型・カーソルは無い【事実】。各プロシージャのローカルの定数と変数は次のとおり（呼ぶたびに初期化される）。

| 変数・定数 | 型と初期値 | 意味 | 設定する所 | 読む所 |
|---|---|---|---|---|
| `PRC_LOAN_MONTH_END.c_program_id` | `CONSTANT VARCHAR2(30) := 'PRC_LOAN_MONTH_END'` | 実行管理に記録するプログラム ID | `plsql/prc_loan_month_end.sql:21` | :30 |
| `PRC_LOAN_MONTH_END.c_table_name` | `CONSTANT VARCHAR2(30) := 'DWH_LOAN_MONTH_END'` | パーティションを操作する表の名前 | :22 | :48-49 |
| `PRC_LOAN_MONTH_END.v_run_id` | `NUMBER`（初期値なし） | 実行 ID（`PKG_CTL_COMMON.START_RUN` の戻り値） | :30 | :102、:121、:125 |
| `PRC_LOAN_MONTH_END.v_base_date` | `DATE`（初期値なし） | 基準日 = 処理日（`PKG_CTL_COMMON.GET_PROC_DATE`） | :37 | :38、:42、:55、:100-101、:113、:115 |
| `PRC_LOAN_MONTH_END.v_base_month` | `DATE`（初期値なし） | 対象月 = 基準日の月初日（`TRUNC(v_base_date, 'MM')`） | :38 | :40、:48-49、:81、:95-96 |
| `PRC_LOAN_MONTH_END.v_in_cnt` | `NUMBER := 0` | 入力件数（基準日の `DWH_LOAN_BALANCE_DAILY`（貸出残高日次）の行数） | :52-55 | :121 |
| `PRC_LOAN_MONTH_END.v_out_cnt` | `NUMBER := 0` | 出力件数（`INSERT` の行数） | :118 | :121 |
| `PRC_COLLATERAL_ALLOC.c_program_id` | `CONSTANT VARCHAR2(30) := 'PRC_COLLATERAL_ALLOC'` | 実行管理に記録するプログラム ID | `plsql/prc_collateral_alloc.sql:20` | :30 |
| `PRC_COLLATERAL_ALLOC.c_table_name` | `CONSTANT VARCHAR2(30) := 'DWH_COLLATERAL_ALLOC'` | パーティションを操作する表の名前 | :21 | :38-39 |
| `PRC_COLLATERAL_ALLOC.v_run_id` | `NUMBER`（初期値なし） | 実行 ID | :30 | :158、:166、:170 |
| `PRC_COLLATERAL_ALLOC.v_proc_date` | `DATE`（初期値なし） | 処理日（`GET_PROC_DATE`） | :31 | :156-157 |
| `PRC_COLLATERAL_ALLOC.v_base_month` | `DATE`（初期値なし） | 対象月（`GET_PROC_MONTH`。`CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））） | :32 | :33、:38-39、:45、:70、:150 |
| `PRC_COLLATERAL_ALLOC.v_month_last` | `DATE`（初期値なし） | 対象月の暦の末日（`LAST_DAY(v_base_month)`） | :33 | :130-131 |
| `PRC_COLLATERAL_ALLOC.v_in_cnt` | `NUMBER := 0` | 入力件数（対象月の `DWH_LOAN_MONTH_END` の行数） | :42-45 | :166 |
| `PRC_COLLATERAL_ALLOC.v_out_cnt` | `NUMBER := 0` | 出力件数（`INSERT` の行数） | :163 | :166 |
| `month_check.sh` の `MONTH_END_UNIT` | 文字列 `/CDWH/CDWH_MONTH_END` | 登録するルートジョブネットの完全名 | `shell/month_check.sh:19` | :30-31、:34 |
| `month_check.sh` の `FLG` | 文字列 | 月末フラグ（`run_sql` の結果から空白を除いたもの） | :22 | :23-24、:29 |

## 3. サブプログラムの詳細

### 3.1 PRC_LOAN_MONTH_END（単独）

- **目的**: 月末営業日の夜に、基準日（処理日）の貸出残高を貸出ごとに 1 行として、契約・商品・顧客・延滞の属性とともに `DWH_LOAN_MONTH_END`（貸出月末残高）の対象月に確定する（見出しのコメント `plsql/prc_loan_month_end.sql:10-12`）。
- **呼び出し元**: ルートジョブネット `CDWH_MONTH_END` → `JN_M01_MONTH_START`（月次開始（月末残高・保全））→ ジョブ `M01_010`（`sc="/cdwh/bin/run_plsql.sh"; prm="PRC_LOAN_MONTH_END"; env="JOB_ID=M01_010";`。`jobnet/CDWH_MONTH_END.txt:23-35`）→ `run_plsql.sh` が `BEGIN PRC_LOAN_MONTH_END('M01_010'); END;` を組み立てて `sqlplus` で流す（位置で渡す。1 番目の実引数は環境変数 `JOB_ID`、無ければ `'MANUAL'`。`shell/run_plsql.sh:33,49,55-56,63-73`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id` | `VARCHAR2` | IN | ジョブ ID。実行管理に記録するためだけに `START_RUN` に渡す | 値を検査しない。`run_plsql.sh` が `^[A-Za-z0-9_]{1,30}$` の形でなければ呼ぶ前に 8 で終わる（`shell/run_plsql.sh:40-43`）。`START_RUN` は 30 文字に切って記録する（`plsql/pkg_ctl_common.sql:130`） |

  戻り値は無い（`PROCEDURE`）。

- **処理の流れ**:
  1. `PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id)`（実行開始）を呼び、実行 ID を `v_run_id` に受ける（`plsql/prc_loan_month_end.sql:30`）。`START_RUN` は自律トランザクションで `CTL_JOB_RUN`（実行管理）に状態 `'R'` の行を足して確定し、失敗したときは例外を出さずに NULL を返す（`plsql/pkg_ctl_common.sql:120-140`）。
  2. `PKG_CTL_COMMON.GET_PROC_DATE`（処理日）で `CTL_PROC_DATE.PROC_DATE`（処理日）を `v_base_date` に受け、その月初日を `v_base_month` にする（`TRUNC(v_base_date, 'MM')`。`plsql/prc_loan_month_end.sql:37-38`）。
  3. 月末営業日かを確かめる。`PKG_CTL_COMMON.GET_PROC_MONTH`（月次の対象月）の値が `v_base_month` と違えば、`RAISE_APPLICATION_ERROR(-20121, '月末営業日ではありません。処理日=YYYY-MM-DD')` を上げる（:40-43）。コメントの理由は「対象月は月末営業日に当月へ切り替わるので、処理日の月と一致しなければ月末営業日ではない」（:33-35）。`CTL_PROC_DATE.PROC_MONTH` は `NOT NULL`（`ddl/02_ctl.sql:14`）なので、比べる値が NULL になって判定をすり抜けることは無い【事実】。
  4. `PKG_PARTITION_UTIL.ENSURE_PARTITION('DWH_LOAN_MONTH_END', v_base_month)`（パーティションの確保）で、対象月のパーティションを作らせる（`LOCK TABLE DWH_LOAN_MONTH_END PARTITION FOR (DATE 'YYYY-MM-01') IN SHARE MODE`。`plsql/prc_loan_month_end.sql:48`、`plsql/pkg_partition_util.sql:80-81`）。
  5. `PKG_PARTITION_UTIL.TRUNCATE_FOR('DWH_LOAN_MONTH_END', v_base_month)`（パーティションの切り捨て）で、対象月のパーティションを空にする（`ALTER TABLE ... TRUNCATE PARTITION FOR (...) UPDATE INDEXES`。`plsql/prc_loan_month_end.sql:49`、`plsql/pkg_partition_util.sql:92-93`）。DDL なので、この時点で前の変更が確定し、切り捨ても確定する（`product-behavior.md` の「Oracle の SQL と PL/SQL」）。
  6. 入力件数として、`DWH_LOAN_BALANCE_DAILY` の `BASE_DATE = v_base_date` の行を数えて `v_in_cnt` に入れる（`plsql/prc_loan_month_end.sql:52-55`）。
  7. `DWH_LOAN_MONTH_END` に `INSERT ... SELECT` で登録する（:61-116）。項目は `40-dataflow.md` の 2.1。
     - 起点: `DWH_LOAN_BALANCE_DAILY b` の `b.BASE_DATE = v_base_date` の行（:104、:115）。
     - `JOIN DWH_LOAN_CONTRACT lc`（貸出契約）`ON lc.LOAN_NO = b.LOAN_NO`（内部結合。契約の無い残高の行は落ちる。:105-106）。
     - `JOIN MST_PRODUCT mp`（融資商品マスタ）`ON mp.PRODUCT_CD = lc.PRODUCT_CD`（内部結合。:107-108）。`DWH_LOAN_CONTRACT.PRODUCT_CD` には `MST_PRODUCT` への外部キーがある（`ddl/04_dwh.sql:134`）ので、この結合で落ちる行は無い【事実】。
     - `LEFT JOIN DWH_CUSTOMER cu`（顧客（履歴））`ON cu.CUST_NO = LPAD(TO_CHAR(lc.CUST_NO), 10, '0') AND cu.CURRENT_FLG = '1'`（外部結合。:109-111）。`DWH_LOAN_CONTRACT.CUST_NO` は `NUMBER(10)`、`DWH_CUSTOMER.CUST_NO` は `VARCHAR2(10)`（`ddl/04_dwh.sql:116,9`）で、0 を詰めた 10 桁の文字にしてから比べる（明示の変換で、暗黙の変換は無い）。
     - `LEFT JOIN DWH_DELINQUENCY_DAILY dd`（延滞状況日次）`ON dd.BASE_DATE = v_base_date AND dd.LOAN_NO = b.LOAN_NO`（外部結合。:112-114）。延滞していない貸出は行が無い（表のコメント「基準日時点で延滞している貸出」。`ddl/04_dwh.sql:298`）。
     - 外す行: `NOT (b.PRINCIPAL_BAL = 0 AND lc.STATUS_CD <> '10')`（元金残高が 0 で、契約状態が `'10'`（実行中）でない貸出を外す。:116）。
     - 並び順: 指定なし（`INSERT ... SELECT` に `ORDER BY` は無い）。
  8. 登録した行数（`SQL%ROWCOUNT`）を `v_out_cnt` に入れ（:118）、`COMMIT` する（:120）。
  9. `PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt)`（正常終了）で、実行管理の状態を `'N'` にし件数を入れる（:121。`plsql/pkg_ctl_common.sql:153-159`）。

- **業務の規則**:

  対象の判定（:115-116）:

  | 元金残高 `PRINCIPAL_BAL` | 契約状態 `STATUS_CD` | 結果 |
  |---|---|---|
  | 0 | `'10'`（実行中） | 載せる |
  | 0 | `'10'` 以外（`'90'` 完済、`'99'` 取消、ほかの値） | 外す |
  | 0 以外 | どれでも | 載せる |

  未収利息 `ACCRUED_INT` は判定に使わない。`PRINCIPAL_BAL`・`STATUS_CD` はどちらも `NOT NULL`（`ddl/04_dwh.sql:160,126`）なので、NULL による判定の抜けは無い。更新履歴の文言は「完済済みで残高 0 の貸出を対象外に」（`plsql/prc_loan_month_end.sql:19`）で、条件は取消（`'99'`）なども外す（5. の #4）。

  当月新規実行フラグ（:94-99）:

  | 契約日 `CONTRACT_DATE` | 結果 |
  |---|---|
  | `v_base_month` 以上、`ADD_MONTHS(v_base_month, 1)` 未満（対象月の暦の 1 日〜末日） | `'1'` |
  | それ以外、または NULL | `'0'` |

  延滞区分・三月以上延滞フラグは、基準日の `DWH_DELINQUENCY_DAILY` に行が無ければ `'0'` にする（`NVL(..., '0')`。:91-92）。

  計算（丸め）は無い。

- **トランザクション**: 確定は 4 か所。(1) `START_RUN` の自律トランザクション（`plsql/pkg_ctl_common.sql:120,133`）。(2) 手順 5 の `TRUNCATE_FOR`（DDL の暗黙の確定。手順 4 の `LOCK TABLE` もここで解ける【推測】製品の標準の動きとして、確定でロックが解けるため）。(3) 手順 8 の `COMMIT`（`plsql/prc_loan_month_end.sql:120`）。(4) `END_RUN`・`FAIL_RUN` の自律トランザクション。手順 7 の `INSERT` で止まったときは、例外部の `ROLLBACK`（:124）で `INSERT` だけが戻り、対象月のパーティションは空のまま確定している（5. の #1）。手順 3 で止まったときは、パーティションに触る前なので、前の内容がそのまま残る。

- **エラーのときの動き**: 例外部は `WHEN OTHERS` の 1 つだけで、`ROLLBACK` → `PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM)`（異常終了（エラーログにも残す））→ `RAISE` で上げ直す（:122-126）。呼び出し元に伝わる。`run_plsql.sh` の `WHENEVER SQLERROR EXIT 8 ROLLBACK` が働いて `sqlplus` は 8 で終わり（`shell/run_plsql.sh:65`、`product-behavior.md` の「SQL*Plus」）、シェルは接続エラーの文字がログにあれば 12、それ以外は 8 を返す（`shell/run_plsql.sh:84-91`）。

  | 起きる所 | 例外 | 受けるブロック | その後 |
  |---|---|---|---|
  | 手順 2・3 の `GET_PROC_DATE`・`GET_PROC_MONTH` | `CTL_PROC_DATE` に行が無ければ -20001（`plsql/pkg_ctl_common.sql:76-77,92-93`） | プロシージャの例外部 | `ROLLBACK` → `FAIL_RUN` → `RAISE` |
  | 手順 3 | -20121「月末営業日ではありません」 | 同上 | 同上。パーティションには触っていない |
  | 手順 4・5 | `LOCK TABLE`・`TRUNCATE` のエラー（`TRUNCATE_FOR` は ORA-02149 だけを自分で受けて情報のログに残し、先へ進む。`plsql/pkg_partition_util.sql:94-97`） | 同上 | 同上 |
  | 手順 7 | 主キーの重複（ORA-00001）、`NOT NULL` の列への NULL（ORA-01400）など | 同上 | 同上。パーティションは空のまま |
  | 例外部の `FAIL_RUN` | `FAIL_RUN` は自分の `WHEN OTHERS` で受けて `DBMS_OUTPUT` に出すだけ（`plsql/pkg_ctl_common.sql:189-192`） | — | もとの例外がそのまま `RAISE` される |

  主キーは `(BASE_MONTH, LOAN_NO)`（`ddl/04_dwh.sql:520`）。起点の `DWH_LOAN_BALANCE_DAILY` は `(BASE_DATE, LOAN_NO)` が主キー（`ddl/04_dwh.sql:168`）で、結合する `DWH_LOAN_CONTRACT`・`MST_PRODUCT`・`DWH_DELINQUENCY_DAILY` も 1 行に決まる。`DWH_CUSTOMER` だけは `CURRENT_FLG = '1'` の行が顧客ごとに 1 行であることを DDL が保証していない（主キーは `(CUST_NO, EFF_FROM)`、`(CUST_NO, CURRENT_FLG)` の索引は一意でない。`ddl/04_dwh.sql:29,31`）。2 行あると同じ貸出が 2 行になり、ORA-00001 で全体が止まる（5. の #9）。

  `START_RUN` が失敗して `v_run_id` が NULL のときは、`INS_RUN_ID`（`NOT NULL`。`ddl/04_dwh.sql:518`）に NULL を入れることになり、1 行でも登録する行があれば ORA-01400 で止まる（5. の #2）。

- **再実行**: 同じ処理日のうちに流し直すと、手順 5 で対象月を空にしてから入れ直すので、二重にはならない【事実】（:48-49）。実行管理には実行ごとに行が増える。処理日が進んだ後（翌営業日の `D01_010`（処理日更新）の後）に流すと、処理日の月と `PROC_MONTH` が違うので手順 3 で -20121 になり、確定し直せない【推測】（`PROC_MONTH` が月末営業日にだけ切り替わることは、ソースのコメント :33-35 と引き継ぎ資料 `docs/README.md:157` による。切り替える `PRC_SET_PROC_DATE` はこのまとまりの外）。契約・商品・顧客は実行した時点の最新の内容を読む（5. の #8）。

### 3.2 PRC_COLLATERAL_ALLOC（単独）

- **目的**: 担保の処分可能見込額と保証会社の保証を、貸出の月末の債権額（元金残高＋未収利息）に順に充当し、`DWH_COLLATERAL_ALLOC` の対象月に確定する。担保（充当区分 1）を先に、残りに保証（充当区分 2）を充てる（見出しのコメント `plsql/prc_collateral_alloc.sql:10-12`）。
- **呼び出し元**: `CDWH_MONTH_END` → `JN_M01_MONTH_START` → ジョブ `M01_020`（`sc="/cdwh/bin/run_plsql.sh"; prm="PRC_COLLATERAL_ALLOC"; env="JOB_ID=M01_020";`、先行は `M01_010`。`jobnet/CDWH_MONTH_END.txt:21,36-48`）→ `run_plsql.sh` が `PRC_COLLATERAL_ALLOC('M01_020')` を呼ぶ（位置で渡す。`shell/run_plsql.sh:49,55-56`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id` | `VARCHAR2` | IN | ジョブ ID。`START_RUN` に渡すだけ | 3.1 と同じ |

  戻り値は無い（`PROCEDURE`）。

- **処理の流れ**:
  1. `START_RUN(c_program_id, p_job_id)` で実行 ID を受ける（`plsql/prc_collateral_alloc.sql:30`）。
  2. `GET_PROC_DATE` を `v_proc_date` に、`GET_PROC_MONTH` を `v_base_month` に、`LAST_DAY(v_base_month)` を `v_month_last` に入れる（:31-33）。月末営業日かどうかの確かめは無い（3.1 の手順 3 に当たる所が無い）【事実】。
  3. `ENSURE_PARTITION('DWH_COLLATERAL_ALLOC', v_base_month)`、`TRUNCATE_FOR('DWH_COLLATERAL_ALLOC', v_base_month)` で、対象月のパーティションを作らせて空にする（:38-39）。DDL の確定は 3.1 の手順 5 と同じ。
  4. 入力件数として、`DWH_LOAN_MONTH_END` の `BASE_MONTH = v_base_month` の行を数えて `v_in_cnt` に入れる（:42-45）。
  5. `DWH_COLLATERAL_ALLOC` に、`WITH` 句 8 つを使った `INSERT ... SELECT` で登録する（:53-161）。項目は `40-dataflow.md` の 2.2。`WITH` 句は次のとおり。

     | 句 | 入口 | 作る行の単位 | 中身 | 根拠 |
     |---|---|---|---|---|
     | `claim`（貸出ごとの債権額） | `DWH_LOAN_MONTH_END`（`BASE_MONTH = v_base_month`） | 貸出 1 件 1 行 | `claim_amt = PRINCIPAL_BAL + ACCRUED_INT` | :65-71 |
     | `col_src`（担保ごとの処分可能見込額） | `claim` × `DWH_COLLATERAL`（担保。`LOAN_NO` で内部結合）× `MST_COLLATERAL_TYPE`（担保種類マスタ。`COLLATERAL_TYPE_CD` で内部結合） | 担保 1 件 1 行 | `source_no = COLLATERAL_NO`、`type_priority = PRIORITY`（保全充当順位）、`disposable_amt`（下の計算 1〜4） | :72-85 |
     | `col_cum`（充当順の累計） | `col_src` | 担保 1 件 1 行 | 貸出ごとに `type_priority`、`source_no` の昇順で、`alloc_order = ROW_NUMBER()`、`cum_amt = disposable_amt` の先頭からその行までの合計 | :86-98 |
     | `col_alloc`（担保の充当額） | `col_cum` | 担保 1 件 1 行 | `alloc_amt`（下の計算 5〜7） | :99-107 |
     | `col_total`（貸出ごとの担保充当額の合計） | `col_alloc` | 担保のある貸出 1 件 1 行 | `col_alloc_amt = SUM(alloc_amt)`（`GROUP BY loan_no`） | :108-114 |
     | `grt_cum`（保証会社の保証を保証番号の順に累計） | `claim` × `DWH_GUARANTEE`（保証。内部結合。条件は下）、`col_total` を外部結合 | 保証 1 件 1 行 | `remain_amt`、`guarantee_amt`、`alloc_order`、`cum_amt`（下の計算 8〜10） | :115-134 |
     | `grt_alloc` | `grt_cum` | 保証 1 件 1 行 | `alloc_amt`（下の計算 11〜13） | :135-142 |
     | `all_alloc` | `col_alloc` と `grt_alloc` | 担保・保証 1 件 1 行 | `col_alloc` に `alloc_kbn = '1'`、`grt_alloc` に `'2'` を付けて `UNION ALL` で並べる（同じ値の行もまとめない） | :143-149 |

     `DWH_GUARANTEE` を結ぶ条件（:127-131）: `gu.LOAN_NO = cl.loan_no`、`gu.GUARANTOR_KBN = '1'`（保証人区分（1:保証会社 2:個人 3:法人）の保証会社だけ）、`NVL(gu.EFF_FROM, DATE '0001-01-01') <= v_month_last`、`NVL(gu.EFF_TO, DATE '9999-12-31') >= v_month_last`（開始日・終了日が NULL なら制限なしとして扱う）。

     最後の `SELECT` は `all_alloc` のうち `alloc_amt > 0` の行だけを登録する（:160-161）。充当額が 0 の担保・保証の行は登録しない。並び順は指定なし。
  6. 登録した行数を `v_out_cnt` に入れ（:163）、`COMMIT`（:165）、`END_RUN(v_run_id, v_in_cnt, v_out_cnt)`（:166）。

- **業務の規則**: 計算はソースの順に次のとおり。

  担保（貸出ごと。`type_priority` 昇順、同じなら `source_no`（担保番号）昇順の順に充てる。:92-96）:
  1. `NVL(APPRAISAL_AMT, 0)`（評価額（円）。NULL は 0）に `HAIRCUT_RATE`（掛目）を掛ける（丸めない）（:78）。
  2. 1 から `NVL(SENIOR_CLAIM_AMT, 0)`（先順位債権額（円）。NULL は 0）を引く（:78-79）。
  3. 2 と 0 の大きい方を取る（`GREATEST(..., 0)`。負なら 0）（:78-79）。
  4. 3 を `FLOOR` で円未満を切り捨て、`disposable_amt`（処分可能見込額）とする（:78-79。コメント「円未満切り捨て」:73）。3 で 0 以上にしてあるので、`FLOOR` は切り捨てと同じ。
  5. `cum_amt − disposable_amt`（その担保より前に並ぶ担保の処分可能見込額の合計）を求める（:105）。
  6. `claim_amt − 5` と 0 の大きい方を取る（残りの債権額）（:105）。
  7. `disposable_amt` と 6 の小さい方を、その担保の `alloc_amt`（充当額）とする（:104-105）。

  保証（貸出ごと。`GUARANTEE_NO`（保証番号）昇順に充てる。:121-125）:
  8. `remain_amt = claim_amt − NVL(col_alloc_amt, 0)`（担保で埋まらなかった残り。担保の無い貸出は債権額のまま）（:118、:132-133）。
  9. `guarantee_amt = NVL(GUARANTEE_AMT, 0)`（保証金額（円）。NULL は 0）（:120）。
  10. `cum_amt` = 貸出ごとの `guarantee_amt` の先頭からその行までの合計（:123-125）。
  11. `cum_amt − guarantee_amt`（前に並ぶ保証の合計）を求める（:140）。
  12. `remain_amt − 11` と 0 の大きい方を取る（:140）。
  13. `guarantee_amt` と 12 の小さい方を、その保証の `alloc_amt` とする（:139-140）。

  - 丸めは手順 4 の `FLOOR` だけ。掛目を掛けた後、先順位債権額を引いてから切り捨てる。
  - `HAIRCUT_RATE`・`PRIORITY` は `NOT NULL`（`ddl/01_mst.sql:179-180`）なので、掛目が NULL で処分可能見込額が NULL になることは無い。
  - `alloc_order`（充当順。`ALLOC_SEQ` に入る）は、充当額が 0 になる担保・保証も含めて振った番号で、0 の行は最後に外す（:92-93、:121-122、:161）。担保と保証は別々に 1 から振る（5. の #6）。
  - `DWH_COLLATERAL.PRIORITY_RANK`（順位）は使わない。充当の順は担保種類マスタの `PRIORITY` で決まる（コメント「充当順位・担保番号の順」:49）。
  - 担保の評価日（`APPRAISAL_DATE`）や有効期間による絞り込みは無い。保証は対象月の暦の末日 `v_month_last` で有効かを見る（5. の #3）。
  - 債権額が 0 以下の貸出は、6・12 が 0 になるので、充当額はすべて 0 で、行は登録されない。

- **トランザクション**: 3.1 と同じ形（`plsql/prc_collateral_alloc.sql:30,39,165-166,169`）。`INSERT` で止まると、対象月のパーティションは空のまま確定している（5. の #1）。
- **エラーのときの動き**: 例外部は `WHEN OTHERS` で `ROLLBACK` → `FAIL_RUN(v_run_id, SQLERRM)` → `RAISE`（:167-171）。呼び出し元への伝わり方は 3.1 と同じ。主キーは `(BASE_MONTH, LOAN_NO, ALLOC_KBN, SOURCE_NO)`（`ddl/04_dwh.sql:556`）。`DWH_COLLATERAL` は `COLLATERAL_NO`、`DWH_GUARANTEE` は `GUARANTEE_NO` が主キー（`ddl/04_dwh.sql:355,388`）で、1 件の担保・保証は 1 つの貸出にだけ付くので、重複は起きない【事実】。`ALLOC_SEQ` は `NUMBER(3)`（`ddl/04_dwh.sql:550`）で、1 つの貸出に担保（または保証）が 1,000 件以上あると ORA-01438 で止まる。`START_RUN` が NULL を返したときは 3.1 と同じく `INS_RUN_ID` で ORA-01400 になる（5. の #2）。
- **再実行**: 同じ対象月を空にしてから入れ直すので、二重にはならない（:38-39）。月末営業日かを確かめないので、処理日が進んだ後でも、`PROC_MONTH` が同じあいだ（次の月末営業日まで）は同じ対象月で流し直せる【推測】（`PROC_MONTH` の切り替わりは 3.1 の再実行と同じ根拠）。そのとき担保・保証は流し直した時点の最新の内容を読み、`INS_PROC_DATE`・`UPD_PROC_DATE` はその日の処理日になる（:156-157。5. の #8）。

### 3.3 month_check.sh（シェル）

- **目的**: 処理日が月末営業日（`MONTH_END_FLG = '1'`）なら、月末処理のルートジョブネット `/CDWH/CDWH_MONTH_END` を JP1/AJS3（ジョブ管理の製品）に登録する（見出し `shell/month_check.sh:4-6`）。
- **呼び出し元**: `CDWH_DAILY`（日次バッチ 融資・延滞管理）→ `JN_D11_END`（日次終了）→ ジョブ `D11_010`（`sc="/cdwh/bin/month_check.sh"; env="JOB_ID=D11_010";`、`prm=` なし。`jobnet/CDWH_DAILY.txt:603-614`）。後続は `D11_020`・`D11_030`・`D11_040`（:597-599）。
- **引数と戻り値**: 引数なし（:8）。終了コードは 0（正常）か 8（異常）。

  | 返す値 | どんなとき | 根拠 |
  |---|---|---|
  | 8 | `batch.env` を読めない | :17 |
  | 8 | 月末フラグが `0`・`1` の 1 文字でない（行が無い、`run_sql` のエラーの文字が入った、など） | :22-26 |
  | 8 | `ajsentry` の終了コードが 0 以外 | :31-35 |
  | 0 | フラグが `1` で登録できた、またはフラグが `0` | :29-41 |

- **処理の流れ**:
  1. `set -u`（:14）。`. /cdwh/etc/batch.env` を読む（:17）。`batch.env` は接続の別名、フォルダ、`AJSENTRY_CMD`（既定は `ajsentry`）、関数 `log_msg`・`run_sql` を持つ（`shell/batch.env:30,56,68-91`）。
  2. `run_sql "SELECT MONTH_END_FLG FROM CTL_PROC_DATE WHERE SYSTEM_ID = 'CDWH';"` の出力から空白を除いて `FLG` に入れる（:22）。`run_sql` はウォレットの接続 `CDWH_CONN` で `sqlplus` を開き、`WHENEVER SQLERROR EXIT 8 ROLLBACK`、見出しなし（`SET HEADING OFF FEEDBACK OFF PAGESIZE 0`）で結果を標準出力に返す（`shell/batch.env:81-91`）。`FLG=$(... | tr ...)` なので `run_sql` の終了コードは見ておらず、出力の文字だけで判定する【事実】。
  3. `FLG` が `^[01]$` に合わなければ、`log_msg E` を出して 8 で終わる（:23-26）。
  4. `FLG` が `1` なら、`log_msg I` を出し、`"${AJSENTRY_CMD}" -n /CDWH/CDWH_MONTH_END` を実行する（:29-31）。終了コードが 0 以外なら `log_msg E` を出して 8 で終わる（:32-35）。`-n` の意味は参考資料に無い【不明】（見出しは「即時実行登録」:6、引き継ぎ資料も同じ `docs/README.md:98`）。
  5. `FLG` が `0` なら、`log_msg I "月末営業日ではありません"` を出す（:37-38）。
  6. 0 で終わる（:41）。
- **業務の規則**:

  | `MONTH_END_FLG` | 動き | 終了コード |
  |---|---|---|
  | `'1'` | `CDWH_MONTH_END` を登録 | 登録できれば 0、できなければ 8 |
  | `'0'` | 何もしない | 0 |
  | それ以外（空、エラーの文字） | 何もしない | 8 |

  月末営業日かどうかは `MONTH_END_FLG` だけで決め、`PRC_LOAN_MONTH_END` は `PROC_MONTH` と処理日の月で決める。2 つは別の列で、値を進めるのはこのまとまりの外の `PRC_SET_PROC_DATE`（5. の #12）。
- **トランザクション**: 読むだけ。`run_sql` は最後に `EXIT 0` で終わる（`shell/batch.env:89`）。
- **エラーのときの動き**: 上の表のとおり。8 は `D11_010` の判定（`wth=0; tho=4;`。`jobnet/CDWH_DAILY.txt:611-613`）で異常になり、後続の `D11_020`・`D11_030`・`D11_040`・`D11_050` は動かない（`jp1-unit-definition.md` の「終わり方と、後続・リカバリー・リトライ」）。月末処理も登録されない。
- **再実行**: `D11_010` を流し直すと、フラグが `1` ならもう一度 `CDWH_MONTH_END` を登録する。前の登録が正常に済んでいた後に流し直すと、月末処理が 2 回動くことになる【推測】（登録のたびに 1 回動く、という `ajsentry -n` の動きは参考資料で確かめられていないため）。2 つの世代が同時に動いたときの扱い（`rg=3`。`jobnet/CDWH_MONTH_END.txt:10`）は参考資料に無く【不明】（5. の #11）。

## 4. 確認した点

| 項目 | 結果 |
|---|---|
| トランザクション | 2 本とも `START_RUN`（自律）→ `TRUNCATE_FOR`（DDL の暗黙の確定）→ `INSERT` → `COMMIT` → `END_RUN`（自律）。`plsql/prc_loan_month_end.sql:30,49,120,121`、`plsql/prc_collateral_alloc.sql:30,39,165,166`。`SAVEPOINT`・ループの中の確定は無し。自分の `PRAGMA AUTONOMOUS_TRANSACTION` は無し（呼ぶ `PKG_CTL_COMMON` の 3 本が自律。`plsql/pkg_ctl_common.sql:120,151,173`）。確定を呼び出し元に任せる所は無し（`run_plsql.sh` の `EXIT 0` の前に `COMMIT` 済み） |
| 例外 | `WHEN OTHERS` → `ROLLBACK` → `FAIL_RUN` → `RAISE`（`plsql/prc_loan_month_end.sql:122-126`、`plsql/prc_collateral_alloc.sql:167-171`）。握りつぶし無し。入れ子のブロック無し。明示カーソル無し。`RAISE_APPLICATION_ERROR` は -20121（`plsql/prc_loan_month_end.sql:41-42`）の 1 つ。例外部の無い `SELECT INTO` は `COUNT(*)` の 2 つ（:52-55、`plsql/prc_collateral_alloc.sql:42-45`）で、行が無くても 1 行返るので `NO_DATA_FOUND` は起きない。`GET_PROC_DATE`・`GET_PROC_MONTH` は行が無ければ -20001（`plsql/pkg_ctl_common.sql:76-77,92-93`） |
| 状態 | パッケージ変数無し。初期化部無し。ローカル変数は 2. の表 |
| 再帰 | 無し |
| 動的 SQL | 自分では無し。`PKG_PARTITION_UTIL.ENSURE_PARTITION`・`TRUNCATE_FOR` が、渡した表名（定数 `c_table_name`）と対象月から `LOCK TABLE ... PARTITION FOR (DATE 'YYYY-MM-DD') IN SHARE MODE`、`ALTER TABLE ... TRUNCATE PARTITION FOR (...) UPDATE INDEXES` を組み立てて `EXECUTE IMMEDIATE` で流す（`plsql/pkg_partition_util.sql:58,69,80-81,92-93`）。流した文は `LOG_ERROR`（重要度 I）にも残る（:68） |
| 暗黙の動作 | 暗黙の型変換無し（顧客番号は `LPAD(TO_CHAR(...))` で明示。`plsql/prc_loan_month_end.sql:83,110`）。`TO_CHAR` の書式は `'YYYY-MM-DD'` を明示（:42、`plsql/pkg_partition_util.sql:58`）。NULL は `NVL` で置き換え（`plsql/prc_loan_month_end.sql:91-92`、`plsql/prc_collateral_alloc.sql:78-79,118,120,123,130-131`）。`SUM` が NULL を返す場面は無い（`disposable_amt`・`guarantee_amt` は NULL にならない）。日付は `SYSDATE` を使わず処理日（`CTL_PROC_DATE`）で決める。更新日時だけ `SYSTIMESTAMP`。保証の有効判定だけ暦の末日（`LAST_DAY`）を使う（5. の #3） |
| 計算 | 丸めは `FLOOR` 1 か所（掛目を掛け、先順位債権額を引き、0 未満を 0 にしてから切り捨て。`plsql/prc_collateral_alloc.sql:78-79`）。充当額は切り捨て後の整数どうしの差と最小で、ほかに丸めは無い。桁: `disposable_amt` は `NUMBER(15)` の評価額×`NUMBER(5,4)` の掛目で、`ALLOC_AMT NUMBER(15)` に入る値は債権額（`NUMBER(15)` の和）と保証金額（`NUMBER(15)`）を超えない。`ALLOC_SEQ NUMBER(3)` は 1 貸出あたり 999 件まで（3.2）。`TO_CHAR` で数値を文字にする所は顧客番号（`NUMBER(10)` → 10 桁）だけ |
| 問い合わせの書き方 | `CONNECT BY` 無し。`WITH` 句 8 つ（3.2 の表）。`UNION ALL`（:146）で、同じ行をまとめない。分析関数の並びは `type_priority, source_no` と `GUARANTEE_NO` で、どちらも貸出の中で一意（主キー）なので順は決まる。通らない処理・コメントにされた処理は無し |
| 性能と排他 | `BULK COLLECT`・`FORALL`・ループ無し（`INSERT ... SELECT` 1 文ずつ。更新履歴に「ループを廃止」`plsql/prc_collateral_alloc.sql:18`）。`ENSURE_PARTITION` の `LOCK TABLE ... IN SHARE MODE` に `NOWAIT` は無い。ほかのセッションが同じパーティションに未確定の変更を持っていると待つ【推測】（製品の標準の動きとして）。`FOR UPDATE` 無し |
| 権限と外とのやり取り | `AUTHID` の指定なし（`plsql/prc_loan_month_end.sql:2-5`、`plsql/prc_collateral_alloc.sql:2-5`）。実行権限は `CDWH_BATCH` に付与（`plsql/99_grant_exec.sql:38-39`）。2 表へのビュー・個別の権限付与は無い（`ddl/07_view.sql`、`ddl/08_grant.sql` に名前が無い。`ROLE_CDWH_ANALYST` の `SELECT ANY TABLE` では読める。`ddl/08_grant.sql:28`）。DB リンク・`UTL_FILE`・トリガー・シノニム・一時テーブル無し |
| 起動シェル | PL/SQL の 2 本は `run_plsql.sh`（`sqlplus -s -L` に平文の接続文字列 `CONNECT_STR`。値は写さない。`shell/run_plsql.sh:24,63`）。`WHENEVER OSERROR EXIT 8`、`WHENEVER SQLERROR EXIT 8 ROLLBACK`、`EXIT 0`（:64-73）。`RC=$?` はパイプの後ではない（:63,75）。0 以外は 12（接続エラーの文字）か 8（:78-91）。エラーで 0 を返す経路は無い。`month_check.sh` は 3.3。`run_sql` の終了コードを見ず、出力の形だけで判定する（`shell/month_check.sh:22-23`）。`batch.env` は `PATH` を上書きし（`shell/batch.env:20`）、`AJSENTRY_CMD` の既定はパスを付けない `ajsentry`（:56。5. の #10） |
| ジョブ（JP1） | `M01_010`→`M01_020` の順（`jobnet/CDWH_MONTH_END.txt:21`）。両方 `jd=cod; wth=0; tho=4;`（:32-34,45-47）。返し得る値 0 / 8 / 12 のうち、0 は正常、8・12 は異常（`jp1-unit-definition.md`）。`M01_010` が異常なら `M01_020` は動かない（同）。`JN_M01_MONTH_START` の後続 `JN_M03_MRT_MONTHLY`（月次集計）、リカバリーの `R_JN_M01_MONTH_START`（異常通知。`ty=rj` で種類は【不明】）（:12-13）。`abr=`・`ha=` は指定なし（`abr=` の省略時は `n`）。`etm=120` は参考資料に無い（引き継ぎ資料は「実行打ち切り時間」`docs/README.md:133`）。`eun=/CDWH/CDWH_DAILY/JN_D11_END`（:22）は参考資料に無い【不明】（引き継ぎ資料は「別のルートジョブネットのユニットの終了を待つ（同じ実行日の世代どうし）」`docs/README.md:128`。5. の #11）。`CDWH_MONTH_END` は `sd=0,ud`（スケジュールなし）で、`D11_010` の登録だけで動く（:9、`shell/month_check.sh:31`）。`D11_010` は `jd=cod; wth=0; tho=4;`（`jobnet/CDWH_DAILY.txt:611-613`）。返し得る値 0 / 8 で、警告は無い |

## 5. 人の判断が要る所

| # | 種類 | 内容 | 根拠 | 確かめる相手・資料 |
|---:|---|---|---|---|
| 1 | 不具合の可能性 | 2 本とも、対象月のパーティションを `TRUNCATE`（DDL で暗黙に確定。`product-behavior.md` の「Oracle の SQL と PL/SQL」）してから `INSERT` する。`INSERT` が失敗すると例外部の `ROLLBACK` は `INSERT` だけを戻し、対象月のパーティションは空のまま確定して残る。流し直しで失敗したときは、前回までに確定していた月末残高・保全配分も消える。JP1 では `M01_020`・`JN_M03_MRT_MONTHLY` は動かないが、`CDWH_MONTH_RPT`（月次の報告。第 3 運用日）は月末処理の終わりを待たない（引き継ぎ資料 `docs/README.md:136`。保留は人の運用）ので、空の月を読む可能性がある | `plsql/prc_loan_month_end.sql:49,61-116,124`、`plsql/prc_collateral_alloc.sql:39,53-161,169` | 業務の主管部署、運用担当 |
| 2 | 不具合の可能性 | `START_RUN` が失敗すると例外を出さずに NULL を返し（`plsql/pkg_ctl_common.sql:136-140`）、`v_run_id` が NULL のまま `INS_RUN_ID`（`NOT NULL`）に入る。登録する行が 1 行でもあれば ORA-01400 で止まり、#1 のとおりパーティションは空で残る。`PKG_CTL_COMMON` の見出しは「ログが書けないことで本処理を止めない」としている（`plsql/pkg_ctl_common.sql:11-12`）。0 行のときは止まらずに正常で終わり、実行管理には何も残らない（`END_RUN` は `RUN_ID = NULL` で 0 行の更新） | `plsql/prc_loan_month_end.sql:30,102`、`plsql/prc_collateral_alloc.sql:30,158`、`ddl/04_dwh.sql:518,554` | 開発の担当（`PKG_CTL_COMMON` の設計の意図） |
| 3 | 業務の意図 | 保証の有効判定に、対象月の暦の末日（`LAST_DAY(PROC_MONTH)`）を使う。月末残高は月末営業日（処理日）の残高で作る。月末営業日の後、暦の末日より前に終わる保証は外れ、その間に始まる保証は入る。担保には有効期間や評価日の絞り込みが無い | `plsql/prc_collateral_alloc.sql:33,130-131`、`plsql/prc_loan_month_end.sql:37,115` | 業務の主管部署（保全の基準日） |
| 4 | 業務の意図 | 対象外にする条件は「元金残高が 0 で、契約状態が `'10'`（実行中）以外」。更新履歴の文言は「完済済みで残高 0 の貸出を対象外に」で、取消（`'99'`）などの完済以外も外す。未収利息は見ないので、元金 0・未収利息ありの完済の貸出も外れる | `plsql/prc_loan_month_end.sql:19,116`、`ddl/04_dwh.sql:150` | 業務の主管部署 |
| 5 | 業務の意図 | 当月新規実行フラグを契約日（`CONTRACT_DATE`）が対象月の暦の 1 日〜末日にあるかで決める。列の論理名は「当月新規実行フラグ」で、実行日は使っていない（貸出契約に実行日の列は無い）。契約日が NULL なら `'0'` | `plsql/prc_loan_month_end.sql:94-99`、`ddl/04_dwh.sql:119,539` | 業務の主管部署 |
| 6 | 業務の意図 | `ALLOC_SEQ`（充当順）は、充当額 0 の担保・保証も含めて振った番号で、0 の行は最後に外すので、登録される番号は飛ぶことがある（例: 先順位債権額が評価額×掛目を超える担保が途中にある）。担保と保証は別々に 1 から振る | `plsql/prc_collateral_alloc.sql:92-93,121-122,161` | 業務の主管部署、`DWH_COLLATERAL_ALLOC` を読む側（`PKG_MRT_PROVISION_BASE`、`PRC_MRT_LARGE_EXPOSURE`） |
| 7 | 不明 | 引き継ぎ資料の「保全額」の決まりは「担保の処分可能見込額（評価額×掛目−先順位債権額）と保証会社の保証を、債権額を上限に充当した額」で、ソースと合う。円未満の切り捨ての位置（掛目を掛けて先順位債権額を引いた後）は引き継ぎ資料に書かれていない | `docs/README.md:51`、`plsql/prc_collateral_alloc.sql:78-79` | 業務の主管部署（切り捨ての位置の決まり） |
| 8 | 不明 | 2 本とも、契約（`DWH_LOAN_CONTRACT`）、顧客の現在の行、担保、保証は「最新の状態」の表を読み、月末時点の版を持たない（`ddl/04_dwh.sql:138,33,359,391`）。月末営業日の夜のうちに流せば月末の内容になるが、後日に流し直すと、その日の内容で作られる。`PRC_LOAN_MONTH_END` は処理日が進むと -20121 で流せず、`PRC_COLLATERAL_ALLOC` は流せる（3.1・3.2 の再実行）。流し直しの手順は入力に無い | `plsql/prc_loan_month_end.sql:40-43,105-111`、`plsql/prc_collateral_alloc.sql:31-33,81-84,127-131` | 運用担当（月末処理が失敗したときの手順） |
| 9 | 不明 | `DWH_CUSTOMER` の `CURRENT_FLG = '1'` の行が顧客ごとに 1 行であることを DDL は保証しない（一意の制約が無い）。2 行あると同じ貸出が 2 行になり、主キー違反で `PRC_LOAN_MONTH_END` 全体が止まる（#1 のとおりパーティションは空で残る）。現在の行が無い顧客は業種コードが NULL で登録される | `plsql/prc_loan_month_end.sql:109-111`、`ddl/04_dwh.sql:29,31,520` | `PKG_DWH_CUSTOMER` の設計書・開発の担当 |
| 10 | 不明 | `month_check.sh` は `"${AJSENTRY_CMD}"` を呼ぶ。既定はパスを付けない `ajsentry` で、`batch.env` は `PATH` を `${ORACLE_HOME}/bin:/cdwh/bin:/usr/local/bin:/usr/bin:/bin` に置き換える。JP1/AJS3 のコマンドがこの中に無く、`AJSENTRY_CMD` がジョブの環境に設定されていなければ、コマンドが見つからずに 0 以外で終わり、`D11_010` は 8 で異常になる（後続の `D11_020`〜`D11_050` も動かない）。`ajsentry` の置き場所と、ジョブの環境変数（`env=` は `JOB_ID` だけ）は入力に無い | `shell/month_check.sh:31-35`、`shell/batch.env:20,52-56`、`jobnet/CDWH_DAILY.txt:608` | JP1 の運用担当、基盤の担当 |
| 11 | 不明 | `JN_M01_MONTH_START` の `eun=/CDWH/CDWH_DAILY/JN_D11_END` は参考資料に無い。引き継ぎ資料のとおり `JN_D11_END` の終了を待つなら、`D11_050`（日次終了確認）の後に月末処理が動く。待たずに動くと、`day_end.sh` が同じ処理日の `CTL_JOB_RUN` の `STATUS <> 'N'`（実行中の `'R'` を含む）を数えるので、`D11_050` が 8 で終わりうる。`ajsentry -n` で登録した世代と `CDWH_DAILY` の世代の「実行日」が合うか、`rg=3`、`D11_010` を流し直したときに 2 回登録されるかも、参考資料に無い | `jobnet/CDWH_MONTH_END.txt:9-10,22`、`docs/README.md:128`、`shell/day_end.sh:27-28`、`plsql/pkg_ctl_common.sql:130` | JP1 の運用担当 |
| 12 | 不明 | 月末営業日の判定が 2 か所で別の列による。`month_check.sh` は `MONTH_END_FLG = '1'` で月末処理を登録し、`PRC_LOAN_MONTH_END` は `PROC_MONTH` と処理日の月が同じかで判定する。2 つが食い違うと、登録されても -20121 で止まる（フラグ `'1'`・対象月が前月のまま）か、月末なのに登録されない（フラグ `'0'`）。`PRC_COLLATERAL_ALLOC` は判定しない。2 つの列を進める `PRC_SET_PROC_DATE` はこのまとまりの外 | `shell/month_check.sh:22,29`、`plsql/prc_loan_month_end.sql:37-43`、`plsql/prc_collateral_alloc.sql:32` | `PRC_SET_PROC_DATE` の設計書 |
| 13 | 不明 | `DWH_LOAN_MONTH_END` の表のコメントは「月単位のパーティションで10年保存」だが、初期値の `CTL_PARAM` の削除対象（群 `PURGE`）に 2 表とも無い。`DWH_COLLATERAL_ALLOC` の保存期間はどこにも書かれていない。本番の値は入力に無い | `ddl/04_dwh.sql:525,560`、`plsql/00_param.sql:27-32` | 運用担当 |

種類別の件数: 不具合の可能性 2、業務の意図 4、不明 7、計 13。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 11「月末の確定」） |
