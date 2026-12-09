# PKG_OBLIGOR_RATING 詳細設計書（まとまり 12「債務者区分と引当」）

> 対象: `PKG_OBLIGOR_RATING`、`PKG_MRT_PROVISION_BASE`、`PRC_MRT_OBLIGOR_MIGRATION`。ソースは `plsql/pkg_obligor_rating.sql`（179 行。仕様部 :2-21、本体 :24-178）、`plsql/pkg_mrt_provision_base.sql`（174 行。仕様部 :2-23、本体 :26-173）、`plsql/prc_mrt_obligor_migration.sql`（112 行。単独プロシージャ :2-111）。根拠は「ファイル名:行番号」（ファイル名は `input/CDWH/` からの相対）。
> 表記: 【事実】/【推測】/【不明】/【データ】。
> 関連: 概要は `10-overview.md`、機能の単位の説明は `20-basic-design.md`、項目の移送と編集は `40-dataflow.md`。

## 1. サブプログラムの一覧

| 名前 | 公開 / 非公開 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `PKG_OBLIGOR_RATING.BUILD_RATING`（債務者区分の作成） | 非公開 | `PROCEDURE` | 月末残高にいる顧客ごとに、自己査定 → 前月 → 正常先の順で区分を決め、三月以上延滞・条件緩和の補正をかけて `DWH_OBLIGOR_RATING`（債務者区分（月次））に登録する | `PKG_OBLIGOR_RATING.RUN` | `plsql/pkg_obligor_rating.sql:43-139` |
| `PKG_OBLIGOR_RATING.RUN`（入口） | 公開 | `PROCEDURE` | 対象月のパーティションを空にし、`BUILD_RATING` を呼んで確定し、実行の記録を残す | ジョブ `M02_040`（債務者区分）→ `run_plsql.sh` | `plsql/pkg_obligor_rating.sql:144-176`（仕様部 :19） |
| `PKG_MRT_PROVISION_BASE.BUILD_BASE`（引当基礎の作成） | 非公開 | `PROCEDURE` | 貸出ごとに債権額・保全額・未保全額と引当額を求め、債務者ごとにまとめて `MRT_PROVISION_BASE_M`（引当基礎集計）に登録する | `PKG_MRT_PROVISION_BASE.RUN` | `plsql/pkg_mrt_provision_base.sql:37-120` |
| `PKG_MRT_PROVISION_BASE.RUN`（入口） | 公開 | `PROCEDURE` | 対象月のパーティションを空にし、`BUILD_BASE` を呼び、引当率が当たらない債務者があれば警告を残して確定する | ジョブ `M02_050`（引当基礎）→ `run_plsql.sh` | `plsql/pkg_mrt_provision_base.sql:125-171`（仕様部 :21） |
| `PRC_MRT_OBLIGOR_MIGRATION`（債務者区分遷移集計） | 単独 | `PROCEDURE` | 前月と当月の債務者区分の組み合わせごとに先数と当月の債権額を数え、`MRT_OBLIGOR_MIGRATION_M`（債務者区分遷移）を対象月だけ入れ替える | ジョブ `M02_060`（区分遷移）→ `run_plsql.sh` | `plsql/prc_mrt_obligor_migration.sql:2-111` |

本数: 公開 2、非公開 2、単独 1、計 5。

## 2. パッケージの状態

パッケージ変数、カーソル、型、初期化部は、2 本のパッケージのどちらにも無い【事実】（`plsql/pkg_obligor_rating.sql:24-178`、`plsql/pkg_mrt_provision_base.sql:26-173` を通して読んだ）。定数だけを持つ。単独プロシージャは宣言部に定数と変数を持つ。

| 変数・定数 | 型と初期値 | 意味 | 設定する所 | 読む所 |
|---|---|---|---|---|
| `PKG_OBLIGOR_RATING.c_program_id` | `CONSTANT VARCHAR2(30) := 'PKG_OBLIGOR_RATING'` | 実行の記録に書くプログラム ID【推測】 | `plsql/pkg_obligor_rating.sql:27` | `:152` |
| `PKG_OBLIGOR_RATING.c_table_name` | `CONSTANT VARCHAR2(30) := 'DWH_OBLIGOR_RATING'` | パーティションを操作する表の名前【推測】 | `:28` | `:157-158` |
| `PKG_OBLIGOR_RATING.c_class_normal` | `CONSTANT VARCHAR2(2) := '10'` | 債務者区分 正常先（見出しのコメント「債務者区分」、`ddl/01_mst.sql:97` のコード値） | `:31` | `:104,116,123,125` |
| `PKG_OBLIGOR_RATING.c_class_watch` | `CONSTANT VARCHAR2(2) := '20'` | 債務者区分 その他要注意先（同） | `:32` | `:116,123,125` |
| `PKG_OBLIGOR_RATING.c_class_special` | `CONSTANT VARCHAR2(2) := '30'` | 債務者区分 要管理先（同） | `:33` | `:118` |
| `PKG_OBLIGOR_RATING.c_reason_3m` | `CONSTANT VARCHAR2(2) := '01'` | 補正理由 三月以上延滞（見出しのコメント「補正理由」、`ddl/04_dwh.sql:492`） | `:36` | `:124` |
| `PKG_OBLIGOR_RATING.c_reason_restr` | `CONSTANT VARCHAR2(2) := '02'` | 補正理由 条件緩和（同） | `:37` | `:126` |
| `PKG_OBLIGOR_RATING.c_reason_noasmt` | `CONSTANT VARCHAR2(2) := '03'` | 補正理由 査定なし（同） | `:38` | `:105` |
| `PKG_MRT_PROVISION_BASE.c_program_id` | `CONSTANT VARCHAR2(30) := 'PKG_MRT_PROVISION_BASE'` | 実行の記録に書くプログラム ID【推測】 | `plsql/pkg_mrt_provision_base.sql:29` | `:134` |
| `PKG_MRT_PROVISION_BASE.c_table_name` | `CONSTANT VARCHAR2(30) := 'MRT_PROVISION_BASE_M'` | パーティションを操作する表の名前【推測】 | `:30` | `:139-140` |
| `PKG_MRT_PROVISION_BASE.c_default_cls` | `CONSTANT VARCHAR2(2) := '10'` | 債務者区分が無い先に当てる区分（正常先のコード値。`ddl/01_mst.sql:97`）【推測】 | `:31` | `:76` |
| `PKG_MRT_PROVISION_BASE.c_basis_claim` | `CONSTANT VARCHAR2(1) := '2'` | 算定基礎 債権額のコード値（`ddl/01_mst.sql:118`）【推測】 | `:32` | `:93` |
| `PRC_MRT_OBLIGOR_MIGRATION.c_program_id` | `CONSTANT VARCHAR2(30) := 'PRC_MRT_OBLIGOR_MIGRATION'` | 実行の記録に書くプログラム ID【推測】 | `plsql/prc_mrt_obligor_migration.sql:18` | `:27` |
| `PRC_MRT_OBLIGOR_MIGRATION` の変数 `v_run_id`、`v_proc_date`、`v_base_month`、`v_prev_month`、`v_in_cnt`（初期値 0）、`v_out_cnt`（初期値 0） | `NUMBER` / `DATE` | 実行 ID、処理日、対象月、前月、入力件数、出力件数【推測】 | `:27-30,39-42,102` | `:36,42,62,68,75,87,92-94,105,109` |

各サブプログラムの外で状態を持つのは、呼び出し先の `PKG_CTL_COMMON`（実行管理共通）である。`START_RUN` がセッションのパッケージ変数 `g_run_id`・`g_program_id` に値を入れ、`LOG_ERROR` が実行 ID を渡されなかったときにそれを使う【事実】（`plsql/pkg_ctl_common.sql:61-62,123-124,134,214-216`）。この組の 3 本は、`PKG_PARTITION_UTIL`（パーティション操作共通）が実行 ID なしで `LOG_ERROR` を呼ぶときに、この値が使われる（`plsql/pkg_partition_util.sql:68,96-97`）。

## 3. サブプログラムの詳細

### 3.1 PKG_OBLIGOR_RATING.BUILD_RATING（非公開）

- **目的**: 対象月の月末残高にいる顧客について、月末基準の債務者区分（補正後）を 1 先 1 行で作る。
- **呼び出し元**: `PKG_OBLIGOR_RATING.RUN` の手順 4（`plsql/pkg_obligor_rating.sql:167`）。引数は対象月、処理日、実行 ID。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_base_month` | `DATE` | IN | 対象月（月初日。`CTL_PROC_DATE.PROC_MONTH`） | NULL なら、どの条件にも当たらず 0 行登録になる【推測】（`= NULL` は真にならないため）。`RUN` は `CTL_PROC_DATE` の `NOT NULL` の列から渡す（`ddl/02_ctl.sql:14`） |
  | `p_proc_date` | `DATE` | IN | 処理日（`CTL_PROC_DATE.PROC_DATE`） | そのまま登録処理日・更新処理日に入る |
  | `p_run_id` | `NUMBER` | IN | 実行 ID（`START_RUN` の戻り値） | NULL のときは、登録する行があれば `INS_RUN_ID`（`NOT NULL`。`ddl/04_dwh.sql:480`）でエラーになる。3.2 の「エラーのときの動き」 |
  | `p_out_cnt` | `NUMBER` | OUT | 登録した行数（`SQL%ROWCOUNT`） | — |

- **処理の流れ**:
  1. `DWH_OBLIGOR_RATING`（債務者区分（月次））に、次の `WITH` 句から作った行を `INSERT ... SELECT` で登録する（`plsql/pkg_obligor_rating.sql:51-136`）。登録する項目は `40-dataflow.md` の 2.1。
     - `target`（対象先）: `DWH_LOAN_MONTH_END`（貸出月末残高）の `BASE_MONTH = p_base_month` の行を `CUST_NO`（顧客番号）でまとめ、1 先 1 行にする。`DELINQ_3M_FLG`（三月以上延滞フラグ）と `RESTRUCT_FLG`（条件変更フラグ）は、その先の貸出の中の最大値を取る（`:65-73`）。
     - `sin`（当月の自己査定結果）: `STG_SIN_RATING`（自己査定結果（取込））の `BASE_YM = TO_CHAR(p_base_month, 'YYYYMM')` の行に、`CUST_NO` ごとに `LOAD_SEQ`（取込レコード番号）の大きい順で番号を振り、1 番の行だけを残す。取るのは `OBLIGOR_CLASS`（債務者区分）と `ASSESS_YMD`（査定日（YYYYMMDD））（`:74-89`）。
     - `prev`（前月の債務者区分）: `DWH_OBLIGOR_RATING` の `BASE_MONTH = ADD_MONTHS(p_base_month, -1)` の行の `OBLIGOR_CLASS`（債務者区分（補正後））（`:90-96`）。
     - `base`（補正前の区分）: `target` に `sin` と `prev` を `CUST_NO` で外部結合し、補正前の区分と補正前の理由を決める（`:97-111`）。規則は下の表 A。
     - 最後の `SELECT`: `base` の 1 行ごとに、補正後の区分と補正理由を決めて 1 行を作る（`:112-136`）。規則は下の表 B・表 C。並び順の指定は無い。
  2. 登録した行数を `p_out_cnt` に入れる（`:138`）。
- **業務の規則**:

  表 A 補正前の区分（`plsql/pkg_obligor_rating.sql:104-105`）

  | 当月の自己査定結果 | 前月の区分 | 補正前の区分 | 補正前の理由 |
  |---|---|---|---|
  | 有る | （問わない） | 自己査定の区分 | 無し（NULL） |
  | 無い | 有る | 前月の区分（前月の補正後の区分） | `'03'`（査定なし） |
  | 無い | 無い | `'10'`（正常先） | `'03'`（査定なし） |

  表 B 補正後の区分（`:115-120`）

  | 補正前の区分 | 三月以上延滞フラグ、条件変更フラグ | 補正後の区分 |
  |---|---|---|
  | `'10'` または `'20'` | どちらかが `'1'` | `'30'`（要管理先） |
  | `'10'` または `'20'` | どちらも `'1'` でない | 補正前の区分のまま |
  | それ以外（`'30'` 以上） | （問わない） | 補正前の区分のまま |

  表 C 補正理由（`:122-128`。上の行から順に当てはめる）

  | 条件 | 補正理由 |
  |---|---|
  | 補正前の区分が `'10'`・`'20'` で、三月以上延滞フラグが `'1'` | `'01'`（三月以上延滞） |
  | 補正前の区分が `'10'`・`'20'` で、条件変更フラグが `'1'` | `'02'`（条件緩和） |
  | それ以外 | 補正前の理由（表 A。自己査定が有れば NULL、無ければ `'03'`） |

  - 両方のフラグが `'1'` の先は、理由が `'01'` になる（表 C の順）【事実】。
  - 先のフラグは、その先の貸出の最大値である（`:68-69`）。文字の比較で最大を取るので、`'0'` と `'1'` だけなら、1 件でも `'1'` の貸出があれば `'1'` になる【推測】（値の種類は `DWH_LOAN_MONTH_END` を作る側による。`DELINQ_3M_FLG` は `NVL(..., '0')` で入る。`plsql/prc_loan_month_end.sql:92`。`RESTRUCT_FLG` は契約の値をそのまま写す。同 :93）。
  - 条件緩和の判定に使うのは `DWH_LOAN_MONTH_END.RESTRUCT_FLG`（条件変更フラグ）で、`STG_SIN_RATING.RESTRUCT_KBN`（条件緩和区分）は使っていない【事実】（`:69,117,125`。`sin` の選ぶ列は :80-82）。5. の #6。
  - 査定日は `TO_DATE(ASSESS_YMD, 'YYYYMMDD')` で日付にする（`:131`）。`ASSESS_YMD` が NULL なら NULL。8 桁の日付の形でない値があればエラーになる【事実】（`TO_DATE` の書式の指定による）。
  - 対象は月末残高にいる顧客だけである。自己査定結果があっても、当月の月末残高に貸出が無い先は登録しない（`:106-110` の `target` を起点にした `LEFT JOIN`）。
- **トランザクション**: 自分では確定も取り消しもしない。確定は `RUN` が行う（`:169`）。
- **エラーのときの動き**: 例外部は無い。`INSERT` のエラーは、そのまま `RUN` に出る【事実】。起こり得るエラー: `TO_DATE` の書式の誤り（`:131`）、`p_run_id` が NULL のときの `NOT NULL` 違反（`ddl/04_dwh.sql:480`）、`OBLIGOR_CLASS` がマスタに無いときの外部キー違反（`ddl/04_dwh.sql:483`。自己査定の区分は取込のときにマスタで検査済み。`plsql/prc_stg_sin_rating_load.sql:56-58`）。主キー（`BASE_MONTH`、`CUST_NO`。`ddl/04_dwh.sql:482`）の重複は、`target` が 1 先 1 行、`sin` が 1 先 1 行、`prev` が前月の主キーで 1 先 1 行なので、起きないと読める【推測】。
- **再実行**: 単独では呼ばれない。`RUN` が対象月のパーティションを空にしてから呼ぶ（3.2）。

### 3.2 PKG_OBLIGOR_RATING.RUN（公開）

- **目的**: 債務者区分判定の入口。実行の記録を始め、対象月のパーティションを空にして作り直し、確定する。
- **呼び出し元**: ジョブ `M02_040`（債務者区分）→ `/cdwh/bin/run_plsql.sh PKG_OBLIGOR_RATING` → `PKG_OBLIGOR_RATING.RUN('M02_040')`（1 番目の引数は環境変数 `JOB_ID`。`jobnet/CDWH_MONTH_RPT.txt:73-85`、`shell/run_plsql.sh:33,49,53-54`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id` | `VARCHAR2` | IN | ジョブ ID（実行の記録に書く） | 検査しない。`START_RUN` が先頭 30 文字を記録する（`plsql/pkg_ctl_common.sql:130`）。`run_plsql.sh` は英数字と `_` の 30 文字以内だけを通す（`shell/run_plsql.sh:40-43`） |

- **処理の流れ**:
  1. `PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id)` で実行の記録を始め、実行 ID を `v_run_id` に入れる（`plsql/pkg_obligor_rating.sql:152`）。`START_RUN` は自律トランザクションで `CTL_JOB_RUN`（実行管理）に状態 `'R'` の行を登録して確定し、失敗したときは NULL を返す（`plsql/pkg_ctl_common.sql:120-140`）。
  2. `PKG_CTL_COMMON.GET_PROC_DATE` で処理日を、`GET_PROC_MONTH` で対象月を取る（`:153-154`）。行が無ければ -20001 のエラー（`plsql/pkg_ctl_common.sql:76-77,92-93`）。対象月は、月末営業日に当月の月初日へ進められ、次の月末営業日まで変わらない（`plsql/prc_set_proc_date.sql:84-87`）。
  3. `PKG_PARTITION_UTIL.ENSURE_PARTITION('DWH_OBLIGOR_RATING', 対象月)` で対象月のパーティションを確保し、`TRUNCATE_FOR` で空にする（`:157-158`）。中身は動的 SQL で、`LOCK TABLE DWH_OBLIGOR_RATING PARTITION FOR (DATE '<対象月>') IN SHARE MODE` と `ALTER TABLE DWH_OBLIGOR_RATING TRUNCATE PARTITION FOR (DATE '<対象月>') UPDATE INDEXES` を実行し、どちらの文も実行の前に `LOG_ERROR` へ重要度 `'I'`・コード `'PRT001'` で記録する（`plsql/pkg_partition_util.sql:63-70,80-81,92-93`）。パーティションが無いエラー（ORA-02149）だけは記録して読み飛ばす（`plsql/pkg_partition_util.sql:94-97`）。
  4. 入力件数として、`STG_SIN_RATING` の `BASE_YM = TO_CHAR(対象月, 'YYYYMM')` の行を数えて `v_in_cnt` に入れる（`:161-164`）。同じ先の重複行も、月末残高にいない先の行も数える。
  5. `BUILD_RATING(対象月, 処理日, v_run_id, v_out_cnt)` を呼ぶ（`:167`。3.1）。
  6. `COMMIT` で確定する（`:169`）。
  7. `PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt)` で、実行の記録を状態 `'N'` にし、入力件数と出力件数を入れる（`:170`。`plsql/pkg_ctl_common.sql:153-159`）。
- **業務の規則**: 入力件数（自己査定結果の行数）と出力件数（月末残高にいる先の数）は数える単位が違い、突き合わせても一致しない【事実】（`:161-164` と `:65-73`）。どちらも比べる処理は無い。
- **トランザクション**:
  - 手順 3 の `TRUNCATE PARTITION` は DDL なので、実行の前と後に暗黙に確定する【事実】（`product-behavior.md` の「Oracle の SQL と PL/SQL」）。手順 3 が終わった時点で、対象月のパーティションが空になったことは確定している。手順 3 の `LOCK TABLE` のロックは、この確定で放される【推測】（製品の標準の動きとして、ロックは確定のときに放されるため）。
  - 手順 5 の登録は手順 6 の `COMMIT` で確定する。途中で止まると、手順 5 の登録は取り消され、対象月のパーティションは空のまま残る【事実】（`:173` の `ROLLBACK`。手順 3 の確定は戻らない）。
  - 実行の記録とログは自律トランザクションで書かれ、この処理の取り消しでは消えない（`plsql/pkg_ctl_common.sql:120,151,173,205`）。
- **エラーのときの動き**:

  | 段 | ブロック | 受けるエラー | 受けた後 |
  |---|---|---|---|
  | 1 | `BUILD_RATING`（例外部なし） | — | そのまま `RUN` に出る |
  | 2 | `PKG_PARTITION_UTIL.TRUNCATE_FOR` の例外部 | ORA-02149（パーティションが無い）だけ | `LOG_ERROR` に記録して戻り、手順 4 へ進む（`plsql/pkg_partition_util.sql:94-97`）。ほかのエラーは段 3 へ出る |
  | 3 | `RUN` の例外部 `WHEN OTHERS`（`:171-175`） | 手順 2〜6 のすべてのエラー | `ROLLBACK` → `PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM)`（状態 `'E'`、メッセージ、`CTL_ERROR_LOG`（エラーログ）とログファイルに重要度 `'E'`）→ `RAISE` で同じ例外を上げ直す |
  | 4 | `run_plsql.sh` の `sqlplus`（`shell/run_plsql.sh:63-75`） | 上げ直された例外 | `WHENEVER SQLERROR EXIT 8 ROLLBACK` で 8 を返し、シェルが 8 で終わる（`shell/run_plsql.sh:65,89-91`）。JP1 の判定（`wth=0; tho=4;`）で異常（`jobnet/CDWH_MONTH_RPT.txt:82-84`、`jp1-unit-definition.md` の「終了コードの判定」） |

  - `START_RUN` が失敗して NULL を返すと、例外は出ずに処理が進む。手順 3 で対象月のパーティションを空にして確定した後、手順 5 で登録する行があれば `INS_RUN_ID` の `NOT NULL` 違反（ORA-01400）になり、段 3 に進む。`FAIL_RUN` は実行 ID が NULL なので `CTL_JOB_RUN` のどの行も更新しない（`plsql/pkg_ctl_common.sql:176-180`）。結果として、ジョブは異常で終わり、対象月のパーティションは空のまま残る【事実】。5. の #4。
  - `END_RUN`・`FAIL_RUN`・`LOG_ERROR` は失敗しても例外を外に出さない（`plsql/pkg_ctl_common.sql:160-163,189-192,251-254`）。`END_RUN` が失敗すると、データは確定済みで、実行の記録は状態 `'R'` のまま残る【事実】。
- **再実行**: 同じ処理日・対象月でもう一度流すと、対象月のパーティションを空にしてから作り直すので、入力が同じなら同じ行ができる【事実】（手順 3、手順 5）。実行の記録 `CTL_JOB_RUN` には、流すたびに新しい行が足される（`plsql/pkg_ctl_common.sql:125-132`）。この表を読む後続（`M02_050`、`M02_060`、`JN_M04_RPT_REG` の `M04_010`）は、自動では流し直されない【推測】（JP1 の定義に、再実行のときの扱いが書かれていないため）。前月の区分を引き継ぐので、ある月を作り直した結果は、翌月の区分を作り直さない限り翌月には反映されない【事実】（`:90-96`）。

### 3.3 PKG_MRT_PROVISION_BASE.BUILD_BASE（非公開）

- **目的**: 対象月の債務者ごとに、債権額・保全額・未保全額・適用引当率・引当額を 1 行にまとめて作る。
- **呼び出し元**: `PKG_MRT_PROVISION_BASE.RUN` の手順 5（`plsql/pkg_mrt_provision_base.sql:151`）。引数は対象月、処理日、実行 ID。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_base_month` | `DATE` | IN | 対象月（月初日） | NULL なら 0 行登録になる【推測】（3.1 と同じ理由） |
  | `p_proc_date` | `DATE` | IN | 処理日 | そのまま登録処理日・更新処理日に入る |
  | `p_run_id` | `NUMBER` | IN | 実行 ID | NULL のときは、登録する行があれば `INS_RUN_ID`（`NOT NULL`。`ddl/05_mrt.sql:108`）でエラーになる |
  | `p_out_cnt` | `NUMBER` | OUT | 登録した行数（債務者の数） | — |

- **処理の流れ**:
  1. 宣言部で、対象月の末日（`LAST_DAY(p_base_month)`）を `v_month_last` に入れる（`plsql/pkg_mrt_provision_base.sql:44`）。
  2. `MRT_PROVISION_BASE_M`（引当基礎集計）に、次の `WITH` 句から作った行を `INSERT ... SELECT` で登録する（`:46-117`）。登録する項目は `40-dataflow.md` の 2.2。
     - `secured`（貸出ごとの保全額）: `DWH_COLLATERAL_ALLOC`（保全配分（月次））の `BASE_MONTH = p_base_month` の行を `LOAN_NO`（貸出番号）でまとめ、`ALLOC_AMT`（充当額（円））を合計する。担保と保証の両方を足す（`:60-67`）。
     - `loan`（貸出ごとの値）: `DWH_LOAN_MONTH_END` の `BASE_MONTH = p_base_month` の行を起点に、`secured` を `LOAN_NO` で、`DWH_OBLIGOR_RATING` を `BASE_MONTH = p_base_month` かつ `CUST_NO` で、それぞれ外部結合する。貸出 1 件 1 行（`:68-84`）。計算は下の「業務の規則」の 1〜4。
     - `loan_prov`（貸出ごとの引当額）: `loan` に `MST_PROVISION_RATE`（引当率マスタ）を、`OBLIGOR_CLASS` が同じで `v_month_last` が `APPLY_FROM`（適用開始日）〜`APPLY_TO`（適用終了日）の間（両端を含む）の行と内部結合する（`:85-101`）。当たる率が無い貸出は、ここで落ちる。当たる率が 2 行以上あれば、貸出の行が増える。計算は「業務の規則」の 5。
     - 最後の `SELECT`: `loan_prov` を `cust_no`・`obligor_cls` でまとめ、1 債務者 1 行にする（`:102-117`）。計算は「業務の規則」の 6。並び順の指定は無い。
  3. 登録した行数を `p_out_cnt` に入れる（`:119`）。
- **業務の規則**（ソースの順のとおり。丸めは 5 の 1 か所だけ）:
  1. 債権額 = `PRINCIPAL_BAL`（元金残高（円））＋ `ACCRUED_INT`（未収利息（円））（`:72`）。
  2. 保全額 = `secured` の合計。保全配分の行が無い貸出は 0（`NVL(..., 0)`。`:73`）。
  3. 未保全額 = 元金残高 ＋ 未収利息 − 保全額（`:74-75`）。丸めは無い。保全額が債権額を超えると負になる。保全配分の側で、充当額を残りの債権額以下に抑えている（`plsql/prc_collateral_alloc.sql:104-105,139-140`）ので、ふつうは 0 以上と考えられる【推測】。
  4. 債務者区分 = `DWH_OBLIGOR_RATING.OBLIGOR_CLASS`。その先の対象月の行が無ければ `'10'`（`NVL(..., c_default_cls)`。`:76`）。
  5. 貸出ごとの引当額（`:93-96`）:

     | `MST_PROVISION_RATE.RATE_BASIS`（算定基礎） | 率を掛ける金額 |
     |---|---|
     | `'2'`（債権額） | 債権額（1） |
     | それ以外（`'1'`（未保全額）を含む） | 未保全額（3） |

     引当額 = `ROUND(率を掛ける金額 × PROVISION_RATE)`。小数第 1 位で四捨五入して円単位にする（`ROUND` の桁の指定が無いので 0 桁）。貸出ごとに丸める。
  6. 債務者ごとにまとめる（`:106-110`）: 債権額・保全額・未保全額・引当額は貸出の合計（`SUM`）。適用引当率は貸出の率の最大値（`MAX`）。丸め直しは無い。
  - 正常先・その他要注意先を債権額で、それより下を未保全額で計算するのは、ソースではなく `MST_PROVISION_RATE.RATE_BASIS` の値で決まる【事実】（`:93`）。見出しのコメントはこの決まりを区分の名前で書いている（`:10-11`）。初期値の SQL は `'10'`・`'20'` を `'2'`、`'30'`〜`'60'` を `'1'` にしている（`plsql/00_param.sql:105-110`）。本番の値は【不明】。
  - 引当率マスタの `PROVISION_RATE` の列は `NUMBER(5,2)`（小数 2 桁）である（`ddl/01_mst.sql:107`）。5. の #1。
- **トランザクション**: 自分では確定も取り消しもしない。確定は `RUN` が行う（`:164`）。
- **エラーのときの動き**: 例外部は無い。`INSERT` のエラーは、そのまま `RUN` に出る【事実】。起こり得るエラー: `p_run_id` が NULL のときの `NOT NULL` 違反（`ddl/05_mrt.sql:108`）、合計が桁（`NUMBER(15)`。`ddl/05_mrt.sql:101-105`）を超えたときのエラー。主キー（`BASE_MONTH`、`CUST_NO`。`ddl/05_mrt.sql:110`）は、`DWH_OBLIGOR_RATING` の主キーで先ごとの区分が 1 つに決まり、`cust_no`・`obligor_cls` でまとめた行が 1 先 1 行になるので、重複しないと読める【推測】。
- **再実行**: 単独では呼ばれない。`RUN` が対象月のパーティションを空にしてから呼ぶ（3.4）。

### 3.4 PKG_MRT_PROVISION_BASE.RUN（公開）

- **目的**: 引当基礎集計の入口。対象月のパーティションを空にして作り直し、引当率が当たらずに落ちた債務者があれば警告を残して確定する。
- **呼び出し元**: ジョブ `M02_050`（引当基礎）→ `/cdwh/bin/run_plsql.sh PKG_MRT_PROVISION_BASE` → `PKG_MRT_PROVISION_BASE.RUN('M02_050')`（`jobnet/CDWH_MONTH_RPT.txt:86-98`、`shell/run_plsql.sh:33,49,53-54`）。先行は `M02_040`（`jobnet/CDWH_MONTH_RPT.txt:33`）。
- **引数と戻り値**: `p_job_id`（`VARCHAR2`、IN、ジョブ ID）。扱いは 3.2 と同じ。
- **処理の流れ**:
  1. `START_RUN`、`GET_PROC_DATE`、`GET_PROC_MONTH` で、実行 ID、処理日、対象月を取る（`plsql/pkg_mrt_provision_base.sql:134-136`）。3.2 の手順 1・2 と同じ。
  2. `PKG_PARTITION_UTIL.ENSURE_PARTITION('MRT_PROVISION_BASE_M', 対象月)` と `TRUNCATE_FOR` で、対象月のパーティションを確保して空にする（`:139-140`）。中身は 3.2 の手順 3 と同じ。
  3. 入力件数として、`DWH_LOAN_MONTH_END` の対象月の貸出の行数を `v_in_cnt` に、その中の異なる `CUST_NO` の数を `v_cust_cnt` に入れる（`:143-148`）。
  4. `BUILD_BASE(対象月, 処理日, v_run_id, v_out_cnt)` を呼ぶ（`:151`。3.3）。
  5. 登録した債務者の数 `v_out_cnt` が `v_cust_cnt` より少なければ、`PKG_CTL_COMMON.LOG_ERROR` に重要度 `'W'`、コード `'PRV001'`、メッセージ「引当率が見つからない債務者区分があります。対象外の債務者数=<差>」、対象キー「BASE_MONTH=<対象月の YYYYMM>」を記録する（`:154-162`）。処理は止めない。
  6. `COMMIT` で確定し（`:164`）、`END_RUN(v_run_id, v_in_cnt, v_out_cnt)` で実行の記録を閉じる（`:165`）。
- **業務の規則**:

  | 条件 | 動き |
  |---|---|
  | 登録した債務者の数 < 月末残高の債務者の数 | 警告 `PRV001` を記録し、正常に終わる |
  | 登録した債務者の数 = 月末残高の債務者の数 | 何も記録しない |

  - 差が出るのは、債務者区分に当たる引当率が対象月の末日に無く、その債務者の貸出が 3.3 の `loan_prov` で全部落ちたときである【事実】（`:98-100`。区分は先ごとに 1 つなので、同じ先の貸出は全部落ちるか全部残る）。メッセージは「債務者区分」としているが、記録するのは落ちた債務者の数で、どの区分かは書かない（`:159-161`）。
  - 引当率の適用期間が重なって貸出の行が増えたときは、債務者の数は変わらないので警告は出ない（3.3 の `loan_prov`、5. の #10）。
  - 実行の記録の出力件数は登録した債務者の数、入力件数は貸出の行数で、単位が違う【事実】（`:143-148,165`）。
- **トランザクション**: 3.2 と同じ。手順 2 の `TRUNCATE PARTITION` で、対象月のパーティションが空になったことが確定する。手順 4 の登録は手順 6 で確定し、途中で止まると取り消されてパーティションは空のまま残る。手順 5 の警告は自律トランザクションで書かれ、その後に処理が止まっても残る（`plsql/pkg_ctl_common.sql:205,226`）。
- **エラーのときの動き**: 3.2 の表と同じ形（例外部 `:166-170`。`ROLLBACK` → `FAIL_RUN` → `RAISE`。シェルは 8）。`START_RUN` が NULL を返したときの動きも 3.2 と同じで、対象月のパーティションは空のまま、ジョブは異常で終わる【事実】。手順 5 の警告ではジョブの終了コードは 0 のままで、JP1 からは正常に見える【事実】（`:154-165`、`shell/run_plsql.sh:78-80`）。
- **再実行**: 同じ処理日・対象月で流し直すと、対象月のパーティションを空にしてから作り直す【事実】。`DWH_OBLIGOR_RATING`・`DWH_COLLATERAL_ALLOC`・`MST_PROVISION_RATE` が変わっていれば、その時点の値で作り直される。読む側の `M04_020`・`M04_050` は自動では流し直されない【推測】。

### 3.5 PRC_MRT_OBLIGOR_MIGRATION（単独）

- **目的**: 前月から当月への債務者区分の移り変わりを、区分の組み合わせごとの先数と当月の債権額で数える。
- **呼び出し元**: ジョブ `M02_060`（区分遷移）→ `/cdwh/bin/run_plsql.sh PRC_MRT_OBLIGOR_MIGRATION` → `PRC_MRT_OBLIGOR_MIGRATION('M02_060')`（`jobnet/CDWH_MONTH_RPT.txt:99-111`、`shell/run_plsql.sh:33,49,55-56`）。先行は `M02_040`（`jobnet/CDWH_MONTH_RPT.txt:34`）。`M02_050` とは `ar=` で結ばれていないので、同時に動く可能性がある（`jp1-unit-definition.md` の「ジョブネットのパラメーター」）。
- **引数と戻り値**: `p_job_id`（`VARCHAR2`、IN、ジョブ ID）。扱いは 3.2 と同じ。
- **処理の流れ**:
  1. `START_RUN`、`GET_PROC_DATE`、`GET_PROC_MONTH` で、実行 ID、処理日、対象月を取り、前月（`ADD_MONTHS(対象月, -1)`）を `v_prev_month` に入れる（`plsql/prc_mrt_obligor_migration.sql:27-30`）。
  2. `MRT_OBLIGOR_MIGRATION_M`（債務者区分遷移）の `BASE_MONTH = 対象月` の行を `DELETE` する（`:35-36`）。
  3. 入力件数として、`DWH_OBLIGOR_RATING` の `BASE_MONTH` が前月か対象月の行を数え、`v_in_cnt` に入れる（`:39-42`）。
  4. `MRT_OBLIGOR_MIGRATION_M` に、次の `WITH` 句から作った行を `INSERT ... SELECT` で登録する（`:47-100`）。登録する項目は `40-dataflow.md` の 2.3。
     - `prev_r`: `DWH_OBLIGOR_RATING` の前月の行（`CUST_NO`、`OBLIGOR_CLASS`）（`:58-63`）。
     - `curr_r`: `DWH_OBLIGOR_RATING` の対象月の行（同）（`:64-69`）。
     - `cust_bal`: `DWH_LOAN_MONTH_END` の対象月の行を `CUST_NO` でまとめ、`PRINCIPAL_BAL + ACCRUED_INT` を合計した債権額（`:70-77`）。
     - `pair`: `prev_r` と `curr_r` を `CUST_NO` で完全外部結合し、1 先 1 行にする。遷移元は前月の区分（無ければ `'00'`）、遷移先は当月の区分（無ければ `'99'`）。当月の顧客番号も残す（`:78-86`）。
     - 最後の `SELECT`: `pair` に `cust_bal` を当月の顧客番号で外部結合し、遷移元・遷移先でまとめて、先数（`COUNT(*)`）と債権額の合計（無ければ 0）を出す（`:87-100`）。並び順の指定は無い。
  5. 登録した行数を `v_out_cnt` に入れ（`:102`）、`COMMIT` で確定し（`:104`）、`END_RUN(v_run_id, v_in_cnt, v_out_cnt)` で実行の記録を閉じる（`:105`）。
- **業務の規則**:

  | 前月の区分 | 当月の区分 | 遷移元 | 遷移先 | 債権額に入る値 |
  |---|---|---|---|---|
  | 有る | 有る | 前月の区分 | 当月の区分 | 当月の債権額 |
  | 無い | 有る | `'00'`（新規） | 当月の区分 | 当月の債権額 |
  | 有る | 無い | 前月の区分 | `'99'`（解消） | 0（当月の顧客番号が無いので結合しない。`:82,97-98`。合計が NULL になり `NVL` で 0。`:91`） |

  - 区分は、どちらの月も `DWH_OBLIGOR_RATING.OBLIGOR_CLASS`（債務者区分（補正後））を使う（`:60,66`）。補正前の自己査定の区分ではない。
  - 当月の区分が有る先は、当月の月末残高にいる先だけである（3.1 の対象先）。なので遷移先 `'99'` は、当月の月末残高に貸出が無くなった先を指す【事実】（`plsql/pkg_obligor_rating.sql:65-73`）。
  - `'00'`・`'99'` は `MST_OBLIGOR_CLASS`（債務者区分マスタ）に無いコードだが、`MRT_OBLIGOR_MIGRATION_M` に外部キーは無い（`ddl/05_mrt.sql:128-139`）。
  - 債権額は、先ごとに `PRINCIPAL_BAL + ACCRUED_INT` を合計し、さらに組み合わせごとに合計する。丸めは無い（`:73,91`）。
- **トランザクション**: 手順 2 の `DELETE` と手順 4 の `INSERT` は同じトランザクションで、手順 5 の `COMMIT` でまとめて確定する。途中で止まると、`ROLLBACK`（`:108`）で `DELETE` も取り消され、対象月の行は流す前のまま残る【事実】。DDL は無い。
- **エラーのときの動き**: 例外部 `WHEN OTHERS`（`:106-110`）で `ROLLBACK` → `FAIL_RUN(v_run_id, SQLERRM)` → `RAISE`。シェルは 8 を返す（3.2 の表の段 3・4 と同じ）。`START_RUN` が NULL を返したときは、登録する行があれば `INS_RUN_ID` の `NOT NULL` 違反（`ddl/05_mrt.sql:136`）になり、`DELETE` も取り消されて対象月の行は元のまま、ジョブは異常で終わる【事実】。主キー（`BASE_MONTH`、`FROM_CLASS`、`TO_CLASS`。`ddl/05_mrt.sql:138`）は、遷移元・遷移先でまとめるので重複しない【事実】。
- **再実行**: 同じ処理日・対象月で流し直すと、対象月の行を消してから作り直すので、入力が同じなら同じ行ができる【事実】。

## 4. 確認した点

| 項目 | 結果 |
|---|---|
| トランザクション | `COMMIT`: `plsql/pkg_obligor_rating.sql:169`、`plsql/pkg_mrt_provision_base.sql:164`、`plsql/prc_mrt_obligor_migration.sql:104`。`ROLLBACK`: 各例外部 `:173`、`:168`、`:108`。`SAVEPOINT` 無し。ループの中の確定は無い。2 本のパッケージは `PKG_PARTITION_UTIL.TRUNCATE_FOR` の DDL で暗黙に確定する（`plsql/pkg_partition_util.sql:92-93`、`product-behavior.md`）。この組の 3 本に `PRAGMA AUTONOMOUS_TRANSACTION` は無い。呼び出し先の `PKG_CTL_COMMON` の `START_RUN`・`END_RUN`・`FAIL_RUN`・`LOG_ERROR` が自律トランザクション（`plsql/pkg_ctl_common.sql:120,151,173,205`）。確定を呼び出し元に任せている所は無い（`run_plsql.sh` の `EXIT 0` の確定は、`RUN` の `COMMIT` の後で、残る変更は無い【推測】） |
| 例外 | 各入口の `WHEN OTHERS` は `ROLLBACK` → `FAIL_RUN` → `RAISE` で上げ直す（`:171-175`、`:166-170`、`:106-110`）。握りつぶす所はこの組の 3 本には無い。呼び出し先の `TRUNCATE_FOR` が ORA-02149 だけを記録して読み飛ばす（`plsql/pkg_partition_util.sql:94-97`）。`PKG_CTL_COMMON` の記録用のサブプログラムは例外を外に出さず、`START_RUN` は失敗すると NULL を返す（3.2）。`RAISE_APPLICATION_ERROR` はこの組の 3 本に無い（呼び出し先の `GET_PROC_DATE`・`GET_PROC_MONTH` が -20001）。例外部の無い `SELECT INTO` は件数を数える 3 か所（`:161-164`、`:143-148`、`:39-42`）で、`COUNT` は行が無くても 1 行を返すので `NO_DATA_FOUND` は起きない。入れ子のブロックは無い。明示カーソルは無い |
| 状態 | パッケージ変数・初期化部は無い（2.）。呼び出し先の `PKG_CTL_COMMON.g_run_id`・`g_program_id` を `START_RUN` が設定し、`PKG_PARTITION_UTIL` からの `LOG_ERROR` が使う |
| 再帰 | 無し（3 本とも自分自身を呼ばない。`BUILD_RATING`・`BUILD_BASE` を呼ぶのは各 `RUN` だけ） |
| 同じ形のかたまり | 無し（同じ並びの文が 3 回以上続く所は無い）。1 本の中で同じ形の文が 2 つ並ぶ所として、`BUILD_RATING` の補正後の区分（`:115-120`）と補正理由（`:122-128`）の `CASE` を見比べた。どちらも「補正前の区分が `'10'`・`'20'`」の条件と、フラグ 2 つの条件を同じ向き（`= '1'`）で使っており、違いは理由の側がフラグを 1 つずつ順に見ることだけ（表 C）。`INSERT` の列と値の並びは 3 本とも 1 つずつ対にして照らし、合っている（`DWH_OBLIGOR_RATING` 12 対 `:52-63`/`:112-135`、`MRT_PROVISION_BASE_M` 12 対 `:47-58`/`:103-114`、`MRT_OBLIGOR_MIGRATION_M` 9 対 `:48-56`/`:87-95`）。宣言した変数は、どれも値を入れて使っている |
| 動的 SQL | この組の 3 本には無い。呼び出し先の `PKG_PARTITION_UTIL` が、表名の定数と対象月から `LOCK TABLE ... PARTITION FOR (DATE '<対象月>') IN SHARE MODE` と `ALTER TABLE ... TRUNCATE PARTITION FOR (DATE '<対象月>') UPDATE INDEXES` を組み立てて `EXECUTE IMMEDIATE` する（`plsql/pkg_partition_util.sql:58,69,80-81,92-93`）。先の表は `DWH_OBLIGOR_RATING`（`plsql/pkg_obligor_rating.sql:28`）と `MRT_PROVISION_BASE_M`（`plsql/pkg_mrt_provision_base.sql:30`） |
| 暗黙の動作 | 日付の比較はすべて `DATE` どうし、または `TO_CHAR(..., 'YYYYMM')`・`TO_DATE(..., 'YYYYMMDD')` の書式つきで、`NLS_DATE_FORMAT` に頼る所は無い（`:86,131,164`）。`PKG_PARTITION_UTIL.DATE_LITERAL` も書式つき（`plsql/pkg_partition_util.sql:58`）。数値と文字の連結は警告のメッセージの `TO_CHAR(v_cust_cnt - v_out_cnt)`（書式なし。整数なのでそのままの数字になる【推測】）（`plsql/pkg_mrt_provision_base.sql:160`）。NULL: 区分の `COALESCE`（`:104`）、保全額の `NVL`（`:73`）、区分の `NVL`（`:76`）、遷移の `NVL`（`:80-81,91`）。`SYSDATE` は使わない。処理日・対象月は `CTL_PROC_DATE` から取る。`UPD_TS` だけ `SYSTIMESTAMP` |
| 計算 | 丸めは `PKG_MRT_PROVISION_BASE` の `ROUND(金額 × 率)`（0 桁、貸出ごと。`:93-96`）の 1 か所。丸めた後に合計する（`:110`）。率の列は、マスタが `NUMBER(5,2)`、集計表が `NUMBER(7,5)`（`ddl/01_mst.sql:107`、`ddl/05_mrt.sql:104`）。5. の #1。金額の列は `NUMBER(15)`、先数は `NUMBER(9)`（`ddl/05_mrt.sql:101-105,132-133`）。`TO_CHAR` で数値を書式つきで出す所は無い |
| 問い合わせの書き方 | `CONNECT BY` 無し。`WITH` 句は 3.1（`target`・`sin`・`prev`・`base`）、3.3（`secured`・`loan`・`loan_prov`）、3.5（`prev_r`・`curr_r`・`cust_bal`・`pair`）で句ごとに書いた。`UNION` 無し。分析関数は `ROW_NUMBER() OVER (PARTITION BY CUST_NO ORDER BY LOAD_SEQ DESC)`（`:83-84`）。完全外部結合は 3.5（`:84`）。通らない処理・コメントにされた行は無い |
| 性能と排他 | `BULK COLLECT`・`FORALL`・カーソルループ無し。どれも 1 文の `INSERT ... SELECT`。`SELECT ... FOR UPDATE` 無し。呼び出し先の `ENSURE_PARTITION` が `LOCK TABLE ... IN SHARE MODE`（`plsql/pkg_partition_util.sql:80-81`）。`NOWAIT`・`WAIT` の指定は無いので、ほかのセッションが同じパーティションに書いていれば待つ【推測】（製品の標準の動きとして）。件数が増えて効くのは、月末残高の全件を読む所（3 本とも） |
| 権限と外とのやり取り | `AUTHID` の指定は無い（3 本とも）。導入用の SQL は「プログラムはすべて定義者権限（AUTHID の指定なし）」と書く（`plsql/99_grant_exec.sql:8`）。実行権限は `CDWH_BATCH` に付与（`plsql/99_grant_exec.sql:37,43,44`）。DB リンク・`UTL_FILE`・`UTL_HTTP`・`DBMS_SCHEDULER`・`DBMS_JOB`・メールは、この組の 3 本には無い。呼び出し先の `LOG_ERROR` が `UTL_FILE` で `DIR_CDWH_LOG`（`/cdwh/log`。`ddl/00_directory.sql:12`）の `cdwh_<処理日>.log` に追記（`'a'`）する（`plsql/pkg_ctl_common.sql:234-243`）。トリガー・シノニム・ビュー・一時テーブルは、読み書きする表に無い（`ddl/04_dwh.sql:469-486,501-524,545-559`、`ddl/05_mrt.sql:97-113,128-139`、`ddl/01_mst.sql:103-112`、`ddl/03_stg.sql:329-340` は通常の表。`ddl/07_view.sql` のビューはこの組の表を読まない） |
| 起動シェル | 3 本とも `run_plsql.sh`（`shell/run_plsql.sh`）。`. /cdwh/etc/batch.env` を読み（:21）、接続文字列 `CONNECT_STR`（:24。平文で書かれている。値は写さない）で `sqlplus -s -L` に接続し、`WHENEVER OSERROR EXIT 8`・`WHENEVER SQLERROR EXIT 8 ROLLBACK`・`SET SERVEROUTPUT ON`・`ALTER SESSION SET CURRENT_SCHEMA = CDWH` の後に `BEGIN <呼び出し文>; END;` と `EXIT 0` を流す（:63-74）。出力は `/cdwh/log/<プログラムID>_YYYYMMDD_HHMMSS.log` に上書きのリダイレクト（:59,63）。終了コードは 0（正常）、12（接続エラーの文字がログにある）、8（そのほか）（:78-91） |
| ジョブ（JP1） | `JN_M02_RATING`（債務者区分・引当基礎）の `M02_040` → `M02_050`・`M02_060`（`jobnet/CDWH_MONTH_RPT.txt:30-34`）。3 ジョブとも `jd=cod; wth=0; tho=4;`（0 正常、1〜4 警告、5 以上異常）、`un="cdwhbat"`、`env="JOB_ID=<ジョブ名>"`。`abr=`（自動リトライ）・`ha=`（保留）の指定は無い。`etm=120` は参考資料に無く【不明】。ジョブネットの異常のときは `R_JN_M02_RATING`（異常通知。`ty=rj`、`notify.sh`）が動くと考えられる【推測】（`jobnet/CDWH_MONTH_RPT.txt:17,291-298`。`ty=rj` は参考資料に無い）。ルートの `CDWH_MONTH_RPT` は `sd=1,*3; st=1,18:00;`（`jobnet/CDWH_MONTH_RPT.txt:11-12`。`*3` の読み方は【不明】。引き継ぎ資料による「第 3 運用日」。`docs/README.md:99,123`） |

## 5. 人の判断が要る所

| # | 種類 | 内容 | 根拠 | 確かめる相手・資料 |
|---:|---|---|---|---|
| 1 | 不具合の可能性 | 引当率マスタの `PROVISION_RATE` の列は `NUMBER(5,2)`（小数 2 桁）だが、列のコメントと初期値の SQL は「0.85% は 0.0085」と小数 4 桁で持つとしている。この列に 0.0085 を入れると、小数 3 桁目で丸めた 0.01 が入ると考えられる【推測】（製品の標準の動きとして。参考資料には無い）。初期値の SQL の値なら、正常先 0.0021 → 0.00、その他要注意先 0.0085 → 0.01、要管理先 0.1250 → 0.13 になり、`BUILD_BASE` の引当額は、正常先が 0 円、その他要注意先・要管理先が資料の率より大きくなる。集計表 `MRT_PROVISION_BASE_M.PROVISION_RATE` は `NUMBER(7,5)` で、マスタの丸めた値をそのまま写す。本番のマスタの列の定義と値は【不明】 | `ddl/01_mst.sql:107,117`、`plsql/00_param.sql:101,105-107`、`plsql/pkg_mrt_provision_base.sql:92-96,109`、`ddl/05_mrt.sql:104` | DBA（本番の列の定義）、主管部署（マスタの値） |
| 2 | 不具合の可能性 | 引当額の丸めが、引き継ぎ資料とソースで違う。資料のとおりなら「円未満を切り上げる」が、ソースは `ROUND`（四捨五入）である | `docs/README.md:50`（引き継ぎ資料による）、`plsql/pkg_mrt_provision_base.sql:93-96` | 主管部署・経理（引当の算定規則） |
| 3 | 不具合の可能性 | 引当額を計算する単位が、引き継ぎ資料とソースで違う。資料のとおりなら「債務者ごとの未保全額（正常先・その他要注意先は債権額）の合計に引当率を掛け」るが、ソースは貸出ごとに率を掛けて丸め、その後に債務者ごとに合計する。丸めの回数が違うので、債務者の引当額が数円ずれうる | `docs/README.md:50`（引き継ぎ資料による）、`plsql/pkg_mrt_provision_base.sql:93-96,110` | 主管部署・経理 |
| 4 | 不具合の可能性 | 実行の記録を始められないと（`START_RUN` が NULL を返すと）、各表の `INS_RUN_ID`（`NOT NULL`）でエラーになり、ジョブが異常で終わる。`PKG_CTL_COMMON` の見出しは「ログが書けないことで本処理を止めない」としているが、この組では本処理が止まる。2 本のパッケージは、その前に対象月のパーティションを空にして確定しているので、`DWH_OBLIGOR_RATING`・`MRT_PROVISION_BASE_M` の対象月は空のまま残る。`FAIL_RUN` も実行 ID が NULL なので実行の記録を更新しない | `plsql/pkg_ctl_common.sql:11-12,136-140,176-180`、`plsql/pkg_obligor_rating.sql:152,157-158,134`、`plsql/pkg_mrt_provision_base.sql:134,139-140,113`、`plsql/prc_mrt_obligor_migration.sql:27,94`、`ddl/04_dwh.sql:480`、`ddl/05_mrt.sql:108,136` | 開発・運用担当 |
| 5 | 業務の意図 | 当月の自己査定結果が無い先は、前月の「補正後」の区分（`DWH_OBLIGOR_RATING.OBLIGOR_CLASS`）を引き継ぐ。前月に三月以上延滞・条件緩和で要管理先（`'30'`）に補正された先は、当月に延滞が解消していても、自己査定が届くまで `'30'` のまま残る（表 B は `'10'`・`'20'` だけを補正し、`'30'` を戻す規則は無い）。見出しのコメントは「前月の区分を引き継ぐ」とだけ書き、補正前か補正後かを書いていない | `plsql/pkg_obligor_rating.sql:10,90-96,104,115-120` | 主管部署（自己査定の運用） |
| 6 | 業務の意図 | 条件緩和の補正に、貸出の `DWH_LOAN_MONTH_END.RESTRUCT_FLG`（列のコメントは「条件変更フラグ」）を使い、自己査定結果の `STG_SIN_RATING.RESTRUCT_KBN`（条件緩和区分）は使っていない。出力の `DWH_OBLIGOR_RATING.RESTRUCT_FLG` のコメントは「条件緩和フラグ」で、条件変更を条件緩和として写している | `plsql/pkg_obligor_rating.sql:69,80-82,117,125,130`、`ddl/04_dwh.sql:494,538`、`ddl/03_stg.sql:350` | 主管部署 |
| 7 | 業務の意図 | 自己査定結果も前月の区分も無い先（新しく貸出のできた先など）は、正常先 `'10'`・補正理由 `'03'` になる。見出しのコメントは「自己査定の無い先は前月の区分を引き継ぐ」とだけ書き、前月も無いときの扱いを書いていない | `plsql/pkg_obligor_rating.sql:9-10,98,104-105` | 主管部署 |
| 8 | 業務の意図 | 当月の月末残高に貸出が無い先は、自己査定結果があっても `DWH_OBLIGOR_RATING` に載らない。実行の記録の入力件数は自己査定結果の全行（重複行も含む）、出力件数は月末残高の先の数で、件数から落ちた行を知ることはできない | `plsql/pkg_obligor_rating.sql:65-73,106-110,161-164,170` | 主管部署・運用担当 |
| 9 | 業務の意図 | 引当率が当たらない債務者は、`MRT_PROVISION_BASE_M` に載らず、警告 `PRV001` を `CTL_ERROR_LOG` とログファイルに残すだけで、ジョブは正常（0）で終わる。後続の当局向け報告（`M04_020`・`M04_050`）は、その債務者を除いた値で作られる | `plsql/pkg_mrt_provision_base.sql:98-100,154-165`、`shell/run_plsql.sh:78-80` | 主管部署・運用担当（警告の見方） |
| 10 | 不明 | 引当率マスタの主キーは `OBLIGOR_CLASS`・`APPLY_FROM` で、同じ区分の適用期間の重なりを防ぐ制約は無い。重なると、貸出の行が増えて債権額・保全額・未保全額・引当額が二重に数えられ、適用引当率は大きい方になる。警告 `PRV001` にもかからない。マスタの保守で重なりを防いでいるかは入力から分からない | `ddl/01_mst.sql:110`、`plsql/pkg_mrt_provision_base.sql:98-100,106-110,154` | 主管部署（マスタを保守する画面） |
| 11 | 不明 | 査定日 `ASSESS_YMD` が `YYYYMMDD` の日付の形でない行があると、`TO_DATE` でエラーになり、`M02_040` が異常で終わる。取込（`PRC_STG_SIN_RATING_LOAD`）は顧客番号と区分だけを検査し、査定日は検査しない。審査システムがこの形を保証しているかは入力から分からない | `plsql/pkg_obligor_rating.sql:131`、`plsql/prc_stg_sin_rating_load.sql:54-58`、`ddl/03_stg.sql:336` | 審査システムの担当 |
| 12 | 不明 | 同じ先の自己査定結果が複数行あるときは、`LOAD_SEQ` の大きい行（見出しのコメントは「後から取り込んだ行」）を使う。`LOAD_SEQ` は取込のときの `ROWNUM` で、並び順の指定が無いので、ファイルの行の順になるかは外部表の読み方による【推測】 | `plsql/pkg_obligor_rating.sql:75,83-84`、`plsql/prc_stg_sin_rating_load.sql:44,53` | DBA、審査システムの担当（同じ先が複数行で届くことがあるか） |
| 13 | 不明 | `JN_M02_RATING` は、月末残高・保全配分を作る `CDWH_MONTH_END`（`M01_010`・`M01_020`）の終わりを JP1 の定義では待たない（引き継ぎ資料による「暦の順で前提を満たす」）。また、`JN_M02_RATING` を読む `JN_M04_RPT_REG` は 21:00 開始で、`JN_M02_RATING` との間に `ar=` が無い。ルートは 18:00 開始で、`M02_010` の受信待ちの上限は 180 分なので、受信が遅れると `M02_040`〜`M02_060` が 21:00 より後に動き、`M04_010`・`M04_020`・`M04_050` が前の値や空のパーティションを読む可能性がある【推測】 | `jobnet/CDWH_MONTH_RPT.txt:12,16-19,126`、`shell/batch.env:46`、`docs/README.md:136`（引き継ぎ資料による） | JP1 の運用担当 |
| 14 | 不明 | `M02_040` を流し直したとき、`DWH_OBLIGOR_RATING` を読む `M02_050`・`M02_060`、`JN_M04_RPT_REG` の各ジョブ、翌月以降の区分（前月を引き継ぐため）を流し直す手順は、入力に無い。引き継ぎ資料は「同じ処理日で流し直してよい作り」とだけ書く | `plsql/pkg_obligor_rating.sql:90-96`、`docs/README.md:161`（引き継ぎ資料による） | JP1 の運用担当 |

種類別の件数: 業務の意図 5、不明 5、不具合の可能性 4、計 14。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 12） |
