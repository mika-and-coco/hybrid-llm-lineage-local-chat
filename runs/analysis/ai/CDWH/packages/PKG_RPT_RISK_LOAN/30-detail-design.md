# PKG_RPT_RISK_LOAN 詳細設計書

> 対象: `PKG_RPT_RISK_LOAN`、`PRC_RPT_SELF_ASSESS`、`PRC_RPT_LARGE_EXPOSURE`、`PRC_RPT_INDUSTRY_LOAN`、`PRC_RPT_PROVISION`（まとまり 14「当局向け報告」）。ソースは `plsql/pkg_rpt_risk_loan.sql`（193 行。仕様部 :25-31、本体 :33-192）、`plsql/prc_rpt_self_assess.sql`（86 行）、`plsql/prc_rpt_large_exposure.sql`（115 行）、`plsql/prc_rpt_industry_loan.sql`（94 行）、`plsql/prc_rpt_provision.sql`（107 行）。根拠は「ファイル名:行番号」（`plsql/` 等のフォルダは `input/CDWH/` の下）。
> 表記: 【事実】/【推測】/【不明】/【データ】。
> 関連: 概要は `10-overview.md`、機能の単位の説明は `20-basic-design.md`、項目の移送と編集は `40-dataflow.md`。

## 1. サブプログラムの一覧

| 名前 | 公開 / 非公開 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `PKG_RPT_RISK_LOAN.RUN`（入口） | 公開 | `PROCEDURE` | 対象月のリスク管理債権を、消してから作り直す入口 | ジョブ `M04_010`（リスク管理債権）→ `run_plsql.sh` | `plsql/pkg_rpt_risk_loan.sql:28-30`（仕様部）、`:153-191`（本体） |
| `PKG_RPT_RISK_LOAN.delete_month`（【不明】） | 非公開 | `PROCEDURE` | 対象月の `RPT_RISK_LOAN_M` の行を消す | `RUN` | `plsql/pkg_rpt_risk_loan.sql:42-49` |
| `PKG_RPT_RISK_LOAN.check_rating`（【不明】） | 非公開 | `PROCEDURE` | 当月の債務者区分が無い顧客を数え、あれば警告を残す | `RUN` | `plsql/pkg_rpt_risk_loan.sql:55-83` |
| `PKG_RPT_RISK_LOAN.insert_report`（【不明】） | 非公開 | `PROCEDURE` | 貸出ごとに開示債権区分を決め、法人個人別と合計の行を登録する | `RUN` | `plsql/pkg_rpt_risk_loan.sql:88-148` |
| `PRC_RPT_SELF_ASSESS`（自己査定集計作成（当局向け）） | 単独 | `PROCEDURE` | 引当基礎集計を債務者区分ごとにまとめ、自己査定集計を作り直す | ジョブ `M04_020`（自己査定集計）→ `run_plsql.sh` | `plsql/prc_rpt_self_assess.sql:16-85` |
| `PRC_RPT_LARGE_EXPOSURE`（大口信用供与等作成（当局向け）） | 単独 | `PROCEDURE` | 大口与信月次から報告基準以上のグループを抜き出し、大口信用供与等を作り直す | ジョブ `M04_030`（大口信用供与等）→ `run_plsql.sh` | `plsql/prc_rpt_large_exposure.sql:19-114` |
| `PRC_RPT_INDUSTRY_LOAN`（業種別貸出金作成（当局向け）） | 単独 | `PROCEDURE` | 業種別与信月次を報告用業種区分ごとにまとめ、業種別貸出金を作り直す | ジョブ `M04_040`（業種別貸出金）→ `run_plsql.sh` | `plsql/prc_rpt_industry_loan.sql:16-93` |
| `PRC_RPT_PROVISION`（引当金算定基礎作成） | 単独 | `PROCEDURE` | 引当基礎集計を債務者区分ごとにまとめて引当率を付け、引当金算定基礎を作り直す | ジョブ `M04_050`（引当金算定基礎）→ `run_plsql.sh` | `plsql/prc_rpt_provision.sql:17-106` |

本数: 公開 1、非公開 3、単独 4、計 8。

非公開 3 本の論理名は、棚卸しの「論理名の一覧」で【不明】とされているので、そのとおり【不明】と書く（`output/CDWH/01-inventory.md` の論理名の一覧）。

## 2. パッケージの状態

| 変数・定数 | 型と初期値 | 意味 | 設定する所 | 読む所 |
|---|---|---|---|---|
| `PKG_RPT_RISK_LOAN.c_program_id` | `CONSTANT VARCHAR2(30) := 'PKG_RPT_RISK_LOAN'` | プログラムID【推測】（`START_RUN` に渡す名前） | 宣言 `plsql/pkg_rpt_risk_loan.sql:35` | `RUN` :164 |
| `PKG_RPT_RISK_LOAN.c_default_disc` | `CONSTANT VARCHAR2(1) := '4'` | 区分が決められない先に使う開示債権区分（正常）（`plsql/pkg_rpt_risk_loan.sql:36` のコメント） | 宣言 `plsql/pkg_rpt_risk_loan.sql:37` | `insert_report` :110 |

- パッケージ変数（定数でないもの）、型、カーソル、初期化部: 無し【事実】（`plsql/pkg_rpt_risk_loan.sql:33-192` に宣言が無い）。セッションをまたいで残る状態は持たない。
- 単独プロシージャ 4 本は、どれもローカル変数と定数だけを持ち、状態を持たない。各プロシージャの定数は 3.5〜3.8 に書く。
- 呼び出し先の `PKG_CTL_COMMON`（実行管理共通）は、セッションの中でパッケージ変数 `g_run_id`・`g_program_id` を持ち、`START_RUN` で設定し、`LOG_ERROR` が実行IDを渡されないときに使う（`plsql/pkg_ctl_common.sql:61-62,123-124,134,214-216`）。このまとまりの 5 本は、どれも `LOG_ERROR` に実行IDを渡している。

## 3. サブプログラムの詳細

### 3.1 RUN（公開）

- **目的**: 月次の対象月について、リスク管理債権（当局向け）`RPT_RISK_LOAN_M` を作り直す（`plsql/pkg_rpt_risk_loan.sql:4-6`）。
- **呼び出し元**: ジョブ `M04_010`（リスク管理債権）が `sc="/cdwh/bin/run_plsql.sh"`、`prm="PKG_RPT_RISK_LOAN"`、`env="JOB_ID=M04_010"` で動く（`jobnet/CDWH_MONTH_RPT.txt:137-149`）。`run_plsql.sh`（ジョブから PL/SQL のプログラムを呼ぶ共通のシェル）が、`PKG_` で始まる名前なので `PKG_RPT_RISK_LOAN.RUN('M04_010')` を組み立てて `sqlplus` で実行する（`shell/run_plsql.sh:31-33,49,53-54,63-74`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id` | `VARCHAR2` | IN | ジョブID（`plsql/pkg_rpt_risk_loan.sql:8`） | `START_RUN` に渡して `CTL_JOB_RUN.JOB_ID` に入るだけで、処理の分岐には使わない（`plsql/pkg_rpt_risk_loan.sql:164`、`plsql/pkg_ctl_common.sql:130`）。シェルが `^[A-Za-z0-9_]{1,30}$` の形だけを通し、環境変数が無ければ `MANUAL` を渡す（`shell/run_plsql.sh:33,40-43`） |

- **処理の流れ**:
  1. `PKG_CTL_COMMON.START_RUN`（実行開始）に `c_program_id` と `p_job_id` を渡し、実行IDを `v_run_id` に受ける（`plsql/pkg_rpt_risk_loan.sql:164`）。`START_RUN` は自律トランザクションで `CTL_JOB_RUN` に状態 `'R'` の行を登録して確定し、失敗すると例外を外に出さずに NULL を返す（`plsql/pkg_ctl_common.sql:115-141`）。
  2. `GET_PROC_DATE`（処理日）で `CTL_PROC_DATE.PROC_DATE` を `v_proc_date` に、`GET_PROC_MONTH`（月次の対象月）で `CTL_PROC_DATE.PROC_MONTH` を `v_month` に受ける（`plsql/pkg_rpt_risk_loan.sql:165-166`、`plsql/pkg_ctl_common.sql:66-94`）。`PROC_MONTH` は月初日で、月末営業日に当月の月初日へ進み、翌月第 5 営業日までは前月のまま（`ddl/02_ctl.sql:24`、`plsql/prc_set_proc_date.sql:11-12,84-86`）。行が無ければ `-20001` を上げる（`plsql/pkg_ctl_common.sql:76-77,92-93`）。
  3. 入力件数として、`DWH_LOAN_MONTH_END`（貸出月末残高）の `BASE_MONTH = v_month` の行を数え、`v_in_cnt` に入れる（`plsql/pkg_rpt_risk_loan.sql:169-172`）。貸出の件数であり、顧客の数ではない。
  4. `delete_month(v_month)` で対象月の既存行を消す（`plsql/pkg_rpt_risk_loan.sql:175`。3.2）。
  5. `check_rating(v_run_id, v_month)` で、当月の債務者区分が無い顧客を数えて、あれば警告を残す。処理は止めない（`plsql/pkg_rpt_risk_loan.sql:177-178`。3.3）。
  6. `insert_report(v_run_id, v_month, v_proc_date, v_out_cnt)` で、法人個人別と合計の行を登録し、登録した行数を `v_out_cnt` に受ける（`plsql/pkg_rpt_risk_loan.sql:180-181`。3.4）。
  7. `COMMIT` で、4 の削除と 6 の登録をまとめて確定する（`plsql/pkg_rpt_risk_loan.sql:184`）。
  8. `END_RUN` に `v_run_id`、`v_in_cnt`、`v_out_cnt` を渡し、実行管理を正常（`'N'`）にする（`plsql/pkg_rpt_risk_loan.sql:185`、`plsql/pkg_ctl_common.sql:145-164`）。
- **業務の規則**: 区分の決め方と金額は 3.4 に書く。`RUN` 自身の判定は無い。
- **トランザクション**: 確定は 7 の 1 回だけ（`plsql/pkg_rpt_risk_loan.sql:184`）。4 の削除と 6 の登録は同じトランザクションで、途中で止まれば例外部の `ROLLBACK` でどちらも取り消され、前の回の行が残る（`plsql/pkg_rpt_risk_loan.sql:188`）。1 の実行開始、5 の警告、8 の正常終了、例外部の `FAIL_RUN` は、`PKG_CTL_COMMON` の自律トランザクションで確定するので、この `ROLLBACK` では戻らない（`plsql/pkg_ctl_common.sql:120,151,173,205`）。
- **エラーのときの動き**:

  | 段 | 受けるエラー | 受けた後 |
  |---|---|---|
  | `RUN` の例外部（`plsql/pkg_rpt_risk_loan.sql:186-190`） | 1〜8 のすべての例外（`WHEN OTHERS`）。`GET_PROC_DATE`・`GET_PROC_MONTH` の `-20001`、非公開 3 本の SQL のエラーを含む（非公開 3 本に例外部は無い） | `ROLLBACK` → `FAIL_RUN(v_run_id, SQLERRM)` で実行管理を `'E'` にしてエラーログを書く → `RAISE` で同じ例外を外へ出す |
  | `run_plsql.sh` の `sqlplus` | 外へ出た例外 | `WHENEVER SQLERROR EXIT 8 ROLLBACK` で終了コード 8（`shell/run_plsql.sh:65`）。シェルは接続のエラーなら 12、それ以外は 8 を返す（`shell/run_plsql.sh:78-91`） |
  | JP1 | 終了コード 8・12 | `wth=0; tho=4;` なので 5 以上は異常終了（`jobnet/CDWH_MONTH_RPT.txt:146-148`、`jp1-unit-definition.md` の「終了コードの判定」） |

  - `END_RUN`・`FAIL_RUN`・`LOG_ERROR` は失敗しても例外を外に出さない（`plsql/pkg_ctl_common.sql:160-163,189-192,251-254`）。`START_RUN` が失敗して `v_run_id` が NULL のまま進んだときは、6 の登録で `INS_RUN_ID`（`NOT NULL`、`ddl/06_rpt.sql:97`）に NULL を入れることになり、登録する行があれば `ORA-01400` で異常終了する（5. の #10）。
- **再実行**: 同じ対象月で流し直すと、4 で対象月の行を全部消してから作り直すので、行が重ならない（`plsql/pkg_rpt_risk_loan.sql:19,47-48`）。`CTL_JOB_RUN` には実行のたびに新しい行が増え、警告（3.3）も実行のたびに `CTL_ERROR_LOG` に増える。

### 3.2 delete_month（非公開）

- **目的**: 対象月の既存行を削除する（`plsql/pkg_rpt_risk_loan.sql:40`）。
- **呼び出し元**: `RUN`（`plsql/pkg_rpt_risk_loan.sql:175`）。`p_month` に対象月 `v_month` が渡る。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_month` | `DATE` | IN | 対象月（月初日） | NULL なら `BASE_MONTH = NULL` がどの行にも成り立たず、1 行も消さない。`GET_PROC_MONTH` は `NOT NULL` の列を返すので（`ddl/02_ctl.sql:14`）、NULL は渡らない |

- **処理の流れ**:
  1. `RPT_RISK_LOAN_M`（リスク管理債権（当局向け））から `BASE_MONTH = p_month` の行を消す（`plsql/pkg_rpt_risk_loan.sql:47-48`）。消した件数は数えない。
- **業務の規則**: 無し。
- **トランザクション**: 確定しない。`RUN` の `COMMIT` で確定する。
- **エラーのときの動き**: 例外部は無い。エラーは `RUN` の例外部が受ける。
- **再実行**: 消す行が無くてもエラーにならない。

### 3.3 check_rating（非公開）

- **目的**: 当月の債務者区分が無い顧客を数えて警告に残す。件数だけを出し、顧客番号は出さない（`plsql/pkg_rpt_risk_loan.sql:52-53`）。
- **呼び出し元**: `RUN`（`plsql/pkg_rpt_risk_loan.sql:178`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_run_id` | `NUMBER` | IN | 実行ID | `LOG_ERROR` に渡すだけ。NULL なら `LOG_ERROR` がセッションの `g_run_id` を使う（`plsql/pkg_ctl_common.sql:214`） |
  | `p_month` | `DATE` | IN | 対象月（月初日） | 3.2 と同じ |

- **処理の流れ**:
  1. `DWH_LOAN_MONTH_END` の `BASE_MONTH = p_month` の行から、顧客番号 `CUST_NO` を重ねずに取り出す（`SELECT DISTINCT`、`plsql/pkg_rpt_risk_loan.sql:66-68`）。
  2. 1 の顧客ごとに、`DWH_OBLIGOR_RATING`（債務者区分（月次））の当月（`BASE_MONTH = p_month`）の行を外部結合し（`plsql/pkg_rpt_risk_loan.sql:69-71`）、前月（`BASE_MONTH = ADD_MONTHS(p_month, -1)`）の行も外部結合する（`plsql/pkg_rpt_risk_loan.sql:72-74`）。
  3. 当月の行が無い顧客だけを残す（`WHERE rc.CUST_NO IS NULL`、`plsql/pkg_rpt_risk_loan.sql:75`）。
  4. 3 のうち前月の行がある顧客の数を `v_prev_cnt`、前月の行も無い顧客の数を `v_default_cnt` に入れる。該当が無ければ `NVL` でどちらも 0（`plsql/pkg_rpt_risk_loan.sql:63-65`）。
  5. 2 つの和が 0 より大きければ、`PKG_CTL_COMMON.LOG_ERROR`（エラーログ）に重要度 `'W'`、コード `'RPT0101'`、件数を入れたメッセージ、対象キー `'BASE_MONTH=' || YYYYMM` を渡す（`plsql/pkg_rpt_risk_loan.sql:77-82`）。渡す値は `40-dataflow.md` の 2.7。
- **業務の規則**:

  | 当月の区分 | 前月の区分 | 数える先 | `insert_report` での扱い（3.4） |
  |---|---|---|---|
  | 有り | — | 数えない | 当月の区分 |
  | 無し | 有り | `v_prev_cnt` | 前月の区分 |
  | 無し | 無し | `v_default_cnt` | 正常（`'4'`） |

  - `DWH_OBLIGOR_RATING` の主キーは `(BASE_MONTH, CUST_NO)` なので（`ddl/04_dwh.sql:482`）、結合で顧客が重なることは無い【事実】。
- **トランザクション**: 自分では確定しない。`LOG_ERROR` は自律トランザクションで確定するので（`plsql/pkg_ctl_common.sql:205,226`）、後で `RUN` が `ROLLBACK` しても警告は残る。
- **エラーのときの動き**: 例外部は無い。`SELECT INTO` は集計なので必ず 1 行を返し、`NO_DATA_FOUND` は起きない【事実】。`LOG_ERROR` は失敗しても例外を外に出さない（`plsql/pkg_ctl_common.sql:251-254`）。
- **再実行**: 流すたびに同じ条件なら同じ警告がもう 1 行増える。

### 3.4 insert_report（非公開）

- **目的**: リスク管理債権を作る（法人個人別＋合計行）（`plsql/pkg_rpt_risk_loan.sql:86`）。
- **呼び出し元**: `RUN`（`plsql/pkg_rpt_risk_loan.sql:181`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_run_id` | `NUMBER` | IN | 実行ID | `INS_RUN_ID` に入る。NULL で行があれば `NOT NULL` 違反（`ddl/06_rpt.sql:97`） |
  | `p_month` | `DATE` | IN | 対象月（月初日） | 3.2 と同じ |
  | `p_proc_date` | `DATE` | IN | 処理日 | `INS_PROC_DATE`・`UPD_PROC_DATE` に入る |
  | `p_out_cnt` | `NUMBER` | OUT | 登録した行数 | `SQL%ROWCOUNT` を入れる（`plsql/pkg_rpt_risk_loan.sql:147`） |

- **処理の流れ**:
  1. `WITH` 句 `loan_disc`: `DWH_LOAN_MONTH_END` の `BASE_MONTH = p_month` の行を、貸出 1 件 1 行で読む（`plsql/pkg_rpt_risk_loan.sql:100-123`）。各行に次の値を作る。
     - 債権額 `claim_amt` = `PRINCIPAL_BAL`（元金残高（円））＋ `ACCRUED_INT`（未収利息（円））（`plsql/pkg_rpt_risk_loan.sql:104`）。丸めは無い。
     - 開示債権区分 `disc_cls`: 当月の `DWH_OBLIGOR_RATING`（`rc`）を外部結合し、その `OBLIGOR_CLASS` で `MST_OBLIGOR_CLASS`（債務者区分マスタ）（`oc`）を外部結合する。前月についても同じ（`rp`、`op`）（`plsql/pkg_rpt_risk_loan.sql:113-122`）。決め方は下の「業務の規則」の表 1。
     - 法人個人区分 `corp_kbn`、三月以上延滞フラグ `dlq3m_flg`、条件変更フラグ `rst_flg` は、貸出の行の値をそのまま持つ（`plsql/pkg_rpt_risk_loan.sql:103,105-106`）。
  2. `loan_disc` を `GROUP BY ROLLUP (ld.corp_kbn)` で、法人個人区分ごとの行と、全体の合計行にまとめる（`plsql/pkg_rpt_risk_loan.sql:145-146`）。合計行は `GROUPING(ld.corp_kbn) = 1` で見分け、法人個人区分を `'0'` にする（`plsql/pkg_rpt_risk_loan.sql:126`）。
  3. 行ごとに、開示債権区分ごとの債権額の合計 5 つと全体の合計を作り（下の表 2）、`RPT_RISK_LOAN_M` に登録する（`plsql/pkg_rpt_risk_loan.sql:96-144`）。項目は `40-dataflow.md` の 2.1。
  4. 登録した行数を `p_out_cnt` に入れる（`plsql/pkg_rpt_risk_loan.sql:147`）。
  - 並び順（`ORDER BY`）は無い。後ろの処理は表を読むので、登録の順には頼らない【推測】（書き出す側の並びは `PKG_FILE_EXPORT` の設計書で確かめる）。
- **業務の規則**:

  表 1: 貸出ごとの開示債権区分（`plsql/pkg_rpt_risk_loan.sql:107-111`。コメント `:11-18`）

  | 当月の債務者区分（`rc`） | 前月の債務者区分（`rp`） | 開示債権区分 `disc_cls` |
  |---|---|---|
  | 有り | — | 当月の区分の `MST_OBLIGOR_CLASS.DISCLOSURE_CLASS`（開示債権区分（1:破産更生等 2:危険 3:要管理 4:正常）） |
  | 無し | 有り | 前月の区分の `MST_OBLIGOR_CLASS.DISCLOSURE_CLASS` |
  | 無し | 無し | `c_default_disc` の `'4'` |

  - `DWH_OBLIGOR_RATING.OBLIGOR_CLASS` には `MST_OBLIGOR_CLASS` への外部キーがあり（`ddl/04_dwh.sql:483`）、`DISCLOSURE_CLASS` は `NOT NULL` なので（`ddl/01_mst.sql:91`）、区分の行がある顧客の `disc_cls` が NULL になることは無い【事実】。
  - 初期値の `MST_OBLIGOR_CLASS` は、`10`・`20` → `'4'`、`30` → `'3'`、`40` → `'2'`、`50`・`60` → `'1'`（`plsql/00_param.sql:86-91`）。本番の値は【不明】。

  表 2: 合計する金額（`plsql/pkg_rpt_risk_loan.sql:127-140`）

  | 出力の列 | 足し込む貸出の条件 |
  |---|---|
  | `BANKRUPT_ETC_AMT`（破産更生債権及びこれらに準ずる債権（円）） | `disc_cls = '1'` |
  | `DOUBTFUL_AMT`（危険債権（円）） | `disc_cls = '2'` |
  | `DELINQ_3M_AMT`（三月以上延滞債権（円）） | `disc_cls IN ('3','4')` かつ `dlq3m_flg = '1'` |
  | `RESTRUCT_AMT`（貸出条件緩和債権（円）） | `disc_cls IN ('3','4')` かつ `dlq3m_flg <> '1'` かつ `rst_flg = '1'` |
  | `NORMAL_AMT`（正常債権（円）） | `disc_cls IN ('3','4')` かつ `dlq3m_flg <> '1'` かつ `rst_flg <> '1'` |
  | `TOTAL_AMT`（合計（円）） | 条件なし（全部の貸出） |

  - 三月以上延滞と条件緩和の両方が `'1'` の貸出は、三月以上延滞債権にだけ入る（`plsql/pkg_rpt_risk_loan.sql:129-135`）。
  - 開示債権区分 `'3'`（要管理）の先でも、延滞・条件のフラグが無い貸出は正常債権に入り、`'4'`（正常）の先でもフラグのある貸出は三月以上延滞債権・貸出条件緩和債権に入る。ヘッダーのコメントのとおり（`plsql/pkg_rpt_risk_loan.sql:14-16`）。
  - フラグは貸出の行（`DWH_LOAN_MONTH_END`）の値を使い、`DWH_OBLIGOR_RATING` の同じ名前の列（`DELINQ_3M_FLG`、`RESTRUCT_FLG`）は使わない【事実】。貸出の側の `RESTRUCT_FLG` の論理名は「条件変更フラグ」で（`ddl/04_dwh.sql:538`）、コメントの「条件緩和フラグ」（`plsql/pkg_rpt_risk_loan.sql:15`）と言葉が違う（5. の #2）。
  - 2 つのフラグは `CHAR(1) NOT NULL` なので（`ddl/04_dwh.sql:513-514`）、`<> '1'` が NULL のせいで外れることは無い【事実】。
  - 5 つの金額の和は、`disc_cls` が `'1'`〜`'4'` のどれかである限り `TOTAL_AMT` と等しい。マスタに `'1'`〜`'4'` 以外の値があれば、その貸出は `TOTAL_AMT` にだけ入る【事実】（定義のコメントの値は 1〜4、`ddl/01_mst.sql:99`）。
  - 金額の丸め: 無し。円のまま足す。
- **トランザクション**: 確定しない。`RUN` の `COMMIT` で確定する。
- **エラーのときの動き**: 例外部は無い。法人個人区分の値が `'0'` の貸出があると、合計行と主キー `(BASE_MONTH, CORP_INDIV_KBN)`（`ddl/06_rpt.sql:99`）が重なって `ORA-00001` になる（5. の #4）。どちらも `RUN` の例外部が受ける。
- **再実行**: `RUN` が先に対象月の行を消すので、重ならない。

### 3.5 PRC_RPT_SELF_ASSESS（単独）

- **目的**: 引当基礎集計（債務者ごと）を債務者区分ごとにまとめ、先数・債権額・保全額・未保全額・引当額を出す（`plsql/prc_rpt_self_assess.sql:4-6`）。
- **呼び出し元**: ジョブ `M04_020`（自己査定集計）→ `run_plsql.sh` `PRC_RPT_SELF_ASSESS` → `PRC_RPT_SELF_ASSESS('M04_020')`（`jobnet/CDWH_MONTH_RPT.txt:150-162`、`shell/run_plsql.sh:55-56`）。
- **引数と戻り値**: `p_job_id`（`VARCHAR2`、IN、ジョブID）。扱いは 3.1 と同じ（`plsql/prc_rpt_self_assess.sql:17,30`）。
- **定数**: `c_program_id`（プログラムID【推測】）= `'PRC_RPT_SELF_ASSESS'`（`plsql/prc_rpt_self_assess.sql:20`）。
- **処理の流れ**:
  1. `START_RUN`、`GET_PROC_DATE`、`GET_PROC_MONTH` で実行IDと処理日と対象月を得る（`plsql/prc_rpt_self_assess.sql:30-32`）。3.1 の 1・2 と同じ。
  2. 入力件数として、`MRT_PROVISION_BASE_M`（引当基礎集計）の `BASE_MONTH = v_month` の行を数える（`plsql/prc_rpt_self_assess.sql:35-38`）。
  3. 2 が 0 件なら、`LOG_ERROR` に `'W'`、`'RPT0201'`、`'対象月の引当基礎集計がありません'`、`'BASE_MONTH=' || YYYYMM` を渡す。処理は続ける（`plsql/prc_rpt_self_assess.sql:40-46`）。
  4. `RPT_SELF_ASSESS_M`（自己査定集計（当局向け））の `BASE_MONTH = v_month` の行を消す（`plsql/prc_rpt_self_assess.sql:50-51`）。
  5. `MRT_PROVISION_BASE_M` の `BASE_MONTH = v_month` の行を `OBLIGOR_CLASS` ごとにまとめ、行数と 4 つの金額の合計を `RPT_SELF_ASSESS_M` に登録する（`plsql/prc_rpt_self_assess.sql:56-73`）。項目は `40-dataflow.md` の 2.2。並び順は無い。
  6. 登録した行数を `v_out_cnt` に入れ（`:74`）、`COMMIT`（`:78`）、`END_RUN`（`:79`）。
- **業務の規則**:
  - 先数 = 区分ごとの行数。引当基礎集計は債務者ごとに 1 行なので、行数がそのまま先数になる（`plsql/prc_rpt_self_assess.sql:54,62`）。主キーは `(BASE_MONTH, CUST_NO)`（`ddl/05_mrt.sql:110`）で、この前提は定義と合う【事実】。
  - 金額は合計するだけで、丸めも計算も無い（`plsql/prc_rpt_self_assess.sql:63-66`）。保全額＋未保全額＝債権額になるかは確かめない。
  - 引当基礎集計が 0 件のときは、警告を残して 0 行のまま正常に終わる（`plsql/prc_rpt_self_assess.sql:40-41`）。
- **トランザクション**: 確定は 6 の 1 回だけ。4 の削除と 5 の登録は一緒に確定し、途中で止まれば `ROLLBACK`（`:82`）で前の回の行が残る。3 の警告は自律トランザクションで残る。
- **エラーのときの動き**: 例外部は `WHEN OTHERS` → `ROLLBACK` → `FAIL_RUN` → `RAISE`（`plsql/prc_rpt_self_assess.sql:80-84`）。後は 3.1 の表と同じ（終了コード 8、JP1 で異常終了）。
- **再実行**: 対象月の行を消してから作るので重ならない（`plsql/prc_rpt_self_assess.sql:11`）。

### 3.6 PRC_RPT_LARGE_EXPOSURE（単独）

- **目的**: 大口与信集計のうち、自己資本に対する比率が報告基準以上のグループを抜き出し、グループ名と行内上限超過フラグを付ける（`plsql/prc_rpt_large_exposure.sql:4-6`）。
- **呼び出し元**: ジョブ `M04_030`（大口信用供与等）→ `run_plsql.sh` `PRC_RPT_LARGE_EXPOSURE` → `PRC_RPT_LARGE_EXPOSURE('M04_030')`（`jobnet/CDWH_MONTH_RPT.txt:163-175`）。
- **引数と戻り値**: `p_job_id`（`VARCHAR2`、IN、ジョブID）。扱いは 3.1 と同じ（`plsql/prc_rpt_large_exposure.sql:20,37`）。
- **定数**: `c_program_id`（プログラムID【推測】）= `'PRC_RPT_LARGE_EXPOSURE'`（`plsql/prc_rpt_large_exposure.sql:23`）。
- **処理の流れ**:
  1. `START_RUN`、`GET_PROC_DATE`、`GET_PROC_MONTH` で実行IDと処理日と対象月を得る（`plsql/prc_rpt_large_exposure.sql:37-39`）。
  2. 対象月の末日 `v_month_end = LAST_DAY(v_month)` を求める（`plsql/prc_rpt_large_exposure.sql:40`）。
  3. `PKG_CTL_COMMON.GET_PARAM`（パラメータ）で `CTL_PARAM`（パラメータ）の `('REPORT','LARGE_EXP_REPORT_PCT')` を読み、`TO_NUMBER` して報告基準 `v_report_pct` に、`('REPORT','LARGE_EXP_LIMIT_PCT')` を同じく行内上限 `v_limit_pct` に入れる（`plsql/prc_rpt_large_exposure.sql:44-45`）。初期値は報告基準 `'10'`、行内上限 `'25'`（自己資本比 %）（`plsql/00_param.sql:22-23`）。本番の値は【不明】。
  4. 入力件数として、`MRT_LARGE_EXPOSURE_M`（大口与信月次）の `BASE_MONTH = v_month` の行を数える（`plsql/prc_rpt_large_exposure.sql:48-51`）。
  5. `RPT_LARGE_EXPOSURE_M`（大口信用供与等（当局向け））の `BASE_MONTH = v_month` の行を消す（`plsql/prc_rpt_large_exposure.sql:55-56`）。
  6. `MRT_LARGE_EXPOSURE_M` の `BASE_MONTH = v_month` かつ `CAPITAL_RATIO >= v_report_pct` の行を読み、グループ名を外部結合して、`RPT_LARGE_EXPOSURE_M` に登録する（`plsql/prc_rpt_large_exposure.sql:62-87`）。グループ名は、`DWH_CREDIT_GROUP`（与信グループ（履歴））のうち `v_month_end BETWEEN EFF_FROM AND EFF_TO` の行を `GROUP_CD` ごとにまとめた `MAX(GROUP_NAME)`（`plsql/prc_rpt_large_exposure.sql:78-85`）。項目は `40-dataflow.md` の 2.3。並び順は無い。
  7. 登録した行数を `v_out_cnt` に入れる（`plsql/prc_rpt_large_exposure.sql:88`）。
  8. `MRT_LARGE_EXPOSURE_M` を同じ対象月で読み直し、`CAPITAL_RATIO >= v_report_pct` かつ `CAPITAL_RATIO >= v_limit_pct` のグループを数えて `v_over_cnt` に入れる（`plsql/prc_rpt_large_exposure.sql:92-97`）。
  9. `v_over_cnt > 0` なら、`LOG_ERROR` に `'W'`、`'RPT0301'`、行内上限とグループ数を入れたメッセージ、`'BASE_MONTH=' || YYYYMM` を渡す（`plsql/prc_rpt_large_exposure.sql:98-103`）。担当部署への連絡用とコメントにある（`:90`）。
  10. `COMMIT`（`:107`）、`END_RUN`（`:108`）。
- **業務の規則**:

  | 判定 | 条件 | 結果 | 根拠 |
  |---|---|---|---|
  | 報告に載せるか | `CAPITAL_RATIO >= v_report_pct` | 載せる。下回れば載せない | `plsql/prc_rpt_large_exposure.sql:87` |
  | 行内上限超過フラグ | `CAPITAL_RATIO >= v_limit_pct` | `'1'`。それ以外（`v_limit_pct` が NULL のときを含む）は `'0'` | `plsql/prc_rpt_large_exposure.sql:72` |
  | 警告を残すか | 報告に載せた行のうち、`CAPITAL_RATIO >= v_limit_pct` が 1 件以上 | `RPT0301` を残す | `plsql/prc_rpt_large_exposure.sql:92-103` |

  - どれも「以上」で比べるので、比率がちょうど基準や上限と同じグループも、報告に載り、超過として扱われる。コメントとメッセージは「上限を超えた」「超える」と書いている（`plsql/prc_rpt_large_exposure.sql:90,100`）（5. の #7）。
  - 比率は `MRT_LARGE_EXPOSURE_M.CAPITAL_RATIO`（自己資本に対する比率（%））をそのまま使い、ここでは計算し直さない。自己資本額のパラメータ `CAPITAL_AMT`（`plsql/00_param.sql:21`）は読まない【事実】。
  - グループ名は、月末日に有効な行が同じグループに複数あれば `MAX`（文字の大きい方）、1 行も無ければ NULL（`GROUP_NAME` は NULL を許す。`ddl/06_rpt.sql:145`）。
  - `CTL_PARAM` に行が無ければ `GET_PARAM` が `NO_DATA_FOUND` を上げ（`plsql/pkg_ctl_common.sql:24,105-110`）、値が数字でなければ `TO_NUMBER` がエラーになる。どちらも例外部へ進む。値が NULL（`PARAM_VALUE` は NULL を許す。`ddl/02_ctl.sql:122`）なら `v_report_pct` が NULL になり、6 の条件がどの行にも成り立たず、0 行のまま正常に終わる（5. の #6）。
- **トランザクション**: 確定は 10 の 1 回だけ。5 の削除と 6 の登録は一緒に確定する。9 の警告は自律トランザクションで残る。
- **エラーのときの動き**: 例外部は `WHEN OTHERS` → `ROLLBACK` → `FAIL_RUN` → `RAISE`（`plsql/prc_rpt_large_exposure.sql:109-113`）。後は 3.1 の表と同じ。
- **再実行**: 対象月の行を消してから作るので重ならない（`plsql/prc_rpt_large_exposure.sql:13`）。

### 3.7 PRC_RPT_INDUSTRY_LOAN（単独）

- **目的**: 業種別与信集計（報告用業種区分・法人個人別）を報告用業種区分ごとにまとめ、貸出金残高を百万円単位（切り捨て）にする（`plsql/prc_rpt_industry_loan.sql:4-6`）。
- **呼び出し元**: ジョブ `M04_040`（業種別貸出金）→ `run_plsql.sh` `PRC_RPT_INDUSTRY_LOAN` → `PRC_RPT_INDUSTRY_LOAN('M04_040')`（`jobnet/CDWH_MONTH_RPT.txt:176-188`）。
- **引数と戻り値**: `p_job_id`（`VARCHAR2`、IN、ジョブID）。扱いは 3.1 と同じ（`plsql/prc_rpt_industry_loan.sql:17,35`）。
- **定数**:

  | 定数 | 値 | 意味 | 根拠 |
  |---|---|---|---|
  | `c_program_id` | `'PRC_RPT_INDUSTRY_LOAN'` | プログラムID【推測】 | `plsql/prc_rpt_industry_loan.sql:20` |
  | `c_unclass_cd` | `'999'` | 分類不能の報告用業種区分（コメント） | `plsql/prc_rpt_industry_loan.sql:21-22` |
  | `c_unclass_name` | `'その他・分類不能'` | 分類不能の名称（コメント） | `plsql/prc_rpt_industry_loan.sql:21,23` |
  | `c_unit` | `1000000` | 百万円（コメント） | `plsql/prc_rpt_industry_loan.sql:24-25` |

- **処理の流れ**:
  1. `START_RUN`、`GET_PROC_DATE`、`GET_PROC_MONTH`（`plsql/prc_rpt_industry_loan.sql:35-37`）。
  2. 入力件数として、`MRT_INDUSTRY_EXPOSURE_M`（業種別与信月次）の `BASE_MONTH = v_month` の行を数える（`plsql/prc_rpt_industry_loan.sql:40-43`）。
  3. `RPT_INDUSTRY_LOAN_M`（業種別貸出金（当局向け））の `BASE_MONTH = v_month` の行を消す（`plsql/prc_rpt_industry_loan.sql:47-48`）。
  4. 副問い合わせ `ag`: `MRT_INDUSTRY_EXPOSURE_M` の `BASE_MONTH = v_month` の行を `REPORT_INDUSTRY_CD` ごとにまとめ（法人個人区分をまたいでまとめる）、`CUST_CNT` の合計と `PRINCIPAL_BAL` の合計を作る（`plsql/prc_rpt_industry_loan.sql:69-74`）。
  5. 副問い合わせ `nm`: `MST_INDUSTRY`（業種コードマスタ）を `REPORT_INDUSTRY_CD` ごとにまとめ、`MAX(REPORT_INDUSTRY_NAME)` を作る（`plsql/prc_rpt_industry_loan.sql:75-80`）。
  6. `ag` に `nm` を報告用業種区分で外部結合し、`RPT_INDUSTRY_LOAN_M` に登録する（`plsql/prc_rpt_industry_loan.sql:54-81`）。項目は `40-dataflow.md` の 2.4。並び順は無い。
  7. 登録した行数を `v_out_cnt` に入れ（`:82`）、`COMMIT`（`:86`）、`END_RUN`（`:87`）。
- **業務の規則**:
  - 業種名: 報告用業種区分が `'999'` なら固定の `'その他・分類不能'`、それ以外は 5 の `MAX(REPORT_INDUSTRY_NAME)`（`plsql/prc_rpt_industry_loan.sql:60-62`）。`'999'` を固定にしたのは 2022-07-11 の変更（`:14`）。
  - 貸出金残高: (1) 報告用業種区分ごとに `PRINCIPAL_BAL`（元金残高（円））を合計する（`:71`）。(2) 合計を 1,000,000 で割る。(3) `TRUNC` で小数部を切り捨てる（`:64`）。合計してから切り捨てる、とコメントにある（`:51`）。負の合計なら `TRUNC` は 0 の側へ切り捨てる【事実】（`TRUNC` の意味）。
  - 先数: 法人個人区分ごとの `CUST_CNT`（先数）を足すだけ（`:70`）。同じ顧客が同じ業種で法人・個人の両方の行に数えられていれば 2 回数えるが、そうなるかは前の処理（`PRC_MRT_INDUSTRY_EXPOSURE`）による【不明】。
  - 業種名の列は `NOT NULL`（`ddl/06_rpt.sql:197`）。`'999'` 以外で `MST_INDUSTRY` に無い区分が来ると NULL になり `ORA-01400` で異常終了する。前の処理は、マスタに当たらない貸出を `'999'` に寄せるとコメントにあるので（`plsql/prc_mrt_industry_exposure.sql:11,59`）、ふつうは起きないと考えられる【推測】。
- **トランザクション**: 確定は 7 の 1 回だけ。3 の削除と 6 の登録は一緒に確定する。
- **エラーのときの動き**: 例外部は `WHEN OTHERS` → `ROLLBACK` → `FAIL_RUN` → `RAISE`（`plsql/prc_rpt_industry_loan.sql:88-92`）。後は 3.1 の表と同じ。
- **再実行**: 対象月の行を消してから作るので重ならない（`plsql/prc_rpt_industry_loan.sql:11`）。

### 3.8 PRC_RPT_PROVISION（単独）

- **目的**: 引当基礎集計（債務者ごと）を債務者区分ごとにまとめ、対象月の末日に有効な引当率を付けて、リスク管理システムに送る引当金算定基礎を作る（`plsql/prc_rpt_provision.sql:4-7`）。
- **呼び出し元**: ジョブ `M04_050`（引当金算定基礎）→ `run_plsql.sh` `PRC_RPT_PROVISION` → `PRC_RPT_PROVISION('M04_050')`（`jobnet/CDWH_MONTH_RPT.txt:189-201`）。
- **引数と戻り値**: `p_job_id`（`VARCHAR2`、IN、ジョブID）。扱いは 3.1 と同じ（`plsql/prc_rpt_provision.sql:18,33`）。
- **定数**: `c_program_id`（プログラムID【推測】）= `'PRC_RPT_PROVISION'`（`plsql/prc_rpt_provision.sql:21`）。
- **処理の流れ**:
  1. `START_RUN`、`GET_PROC_DATE`、`GET_PROC_MONTH`（`plsql/prc_rpt_provision.sql:33-35`）。対象月の末日 `v_month_end = LAST_DAY(v_month)`（`:36`）。
  2. 入力件数として、`MRT_PROVISION_BASE_M` の `BASE_MONTH = v_month` の行を数える（`plsql/prc_rpt_provision.sql:39-42`）。
  3. 引当率の確認: `MRT_PROVISION_BASE_M` の対象月に出てくる債務者区分を重ねずに取り出し、そのうち `MST_PROVISION_RATE`（引当率マスタ）に `OBLIGOR_CLASS` が同じで `v_month_end BETWEEN APPLY_FROM AND APPLY_TO` の行が無い区分を数える（`plsql/prc_rpt_provision.sql:48-57`）。
  4. 3 が 1 件以上なら、`RAISE_APPLICATION_ERROR(-20501, '月末日（YYYY-MM-DD）に有効な引当率が無い債務者区分があります（N 区分）')` で止める（`plsql/prc_rpt_provision.sql:58-62`）。率の無い区分が黙って落ちるのを防ぐため、とコメントにある（`:45-46`）。
  5. `RPT_PROVISION_M`（引当金算定基礎）の `BASE_MONTH = v_month` の行を消す（`plsql/prc_rpt_provision.sql:66-67`）。
  6. 副問い合わせ `sm`: `MRT_PROVISION_BASE_M` の対象月の行を `OBLIGOR_CLASS` ごとにまとめ、`LOAN_BAL`・`UNSECURED_AMT`・`PROVISION_AMT` の合計を作る（`plsql/prc_rpt_provision.sql:85-91`）。
  7. `sm` に `MST_PROVISION_RATE` を、区分が同じで `v_month_end BETWEEN APPLY_FROM AND APPLY_TO` の条件で内部結合し、`RPT_PROVISION_M` に登録する（`plsql/prc_rpt_provision.sql:71-94`）。項目は `40-dataflow.md` の 2.5。並び順は無い。
  8. 登録した行数を `v_out_cnt` に入れ（`:95`）、`COMMIT`（`:99`）、`END_RUN`（`:100`）。
- **業務の規則**:
  - 引当額は、引当基礎集計の債務者ごとの `PROVISION_AMT`（引当額（円））を合計した値で、ここで率を掛けて計算し直さない（`plsql/prc_rpt_provision.sql:80,88`）。付ける引当率 `PROVISION_RATE` は、マスタから月末日に有効な行の値を写すだけで、算定基礎（`RATE_BASIS`）は読まない【事実】（5. の #9）。
  - `MST_PROVISION_RATE.PROVISION_RATE` は `NUMBER(5,2)` で、コメントは「小数で保持。例: 0.85% は 0.0085」（`ddl/01_mst.sql:107,117`）。小数 2 桁までの列なので、初期値の `0.0021`・`0.0085`・`0.1250`（`plsql/00_param.sql:105-107`）は `0.00`・`0.01`・`0.13` に丸めて入っていると考えられる【推測】（製品の標準の動きとして。`NUMBER(p,s)` の丸めは参考資料に無い）。そうなら `RPT_PROVISION_M.PROVISION_RATE`（`NUMBER(7,5)`、`ddl/06_rpt.sql:174`）にも丸めた値が入る（5. の #8）。
  - 3 の確認と 7 の結合は同じ条件（区分と月末日の有効期間）なので、4 で止まらなければ、7 の内部結合で落ちる区分は無い【事実】。
  - 引当率マスタの主キーは `(OBLIGOR_CLASS, APPLY_FROM)`（`ddl/01_mst.sql:110`）で、適用期間の重なりを防ぐ制約は無い。月末日に有効な行が同じ区分に 2 行あれば、7 でその区分の行が 2 行になり、`RPT_PROVISION_M` の主キー `(BASE_MONTH, OBLIGOR_CLASS)`（`ddl/06_rpt.sql:180`）に反して `ORA-00001` で異常終了する（5. の #9 に含めて挙げる）。
  - 引当基礎集計が 0 件のときは、3 の数が 0 で 4 を通り、0 行のまま正常に終わる。`PRC_RPT_SELF_ASSESS` のような警告は無い（5. の #5）。
- **トランザクション**: 確定は 8 の 1 回だけ。4 で止まるときは 5 の削除より前なので、前の回の行はそのまま残る。5 の削除と 7 の登録は一緒に確定する。
- **エラーのときの動き**: 例外部は `WHEN OTHERS` → `ROLLBACK` → `FAIL_RUN` → `RAISE`（`plsql/prc_rpt_provision.sql:101-105`）。4 の `-20501` もここを通り、`FAIL_RUN` が `CTL_JOB_RUN.MESSAGE` と `CTL_ERROR_LOG` に `ORA-20501: 月末日…` を残す（メッセージが `ORA-` で始まるので、エラーコードは先頭 9 文字の `ORA-20501`。`plsql/pkg_ctl_common.sql:183-188`）。後は 3.1 の表と同じ（終了コード 8、JP1 で異常終了）。
- **再実行**: 対象月の行を消してから作るので重ならない（`plsql/prc_rpt_provision.sql:12`）。4 で止まった後は、マスタを直してから流し直す前提と考えられる【推測】（手順は入力に無い）。

### 3.9 単独プロシージャ 4 本と RUN の骨組みの見比べ

5 本は同じ骨組み（実行開始 → 入力件数 → 削除 → 登録 → 確定 → 実行終了、例外部で取り消し → 異常の記録 → 再送出）で書かれている。同じ形の文が 3 回以上並ぶので、`rules-design.md` の「同じ形のかたまり」に準じて、`RUN` を型として全部を 1 つずつ照らした。

| # | プログラム | 行の範囲 | 入力件数を数える表 | 削除と登録の表 | 型との違い |
|---:|---|---|---|---|---|
| 1 | `PKG_RPT_RISK_LOAN.RUN`（型） | `plsql/pkg_rpt_risk_loan.sql:153-191` | `DWH_LOAN_MONTH_END` | `RPT_RISK_LOAN_M` | —（削除・確認・登録を非公開サブプログラムに分けている。警告は 3.3） |
| 2 | `PRC_RPT_SELF_ASSESS` | `plsql/prc_rpt_self_assess.sql:26-85` | `MRT_PROVISION_BASE_M` | `RPT_SELF_ASSESS_M` | 入力件数が 0 件なら警告 `RPT0201` を残す手順がある（`:42-46`）。理由はコメントにある（`:40-41`） |
| 3 | `PRC_RPT_LARGE_EXPOSURE` | `plsql/prc_rpt_large_exposure.sql:33-114` | `MRT_LARGE_EXPOSURE_M` | `RPT_LARGE_EXPOSURE_M` | パラメータを 2 つ読む手順（`:44-45`）と、登録の後に超過グループを数えて警告 `RPT0301` を残す手順（`:92-103`）がある |
| 4 | `PRC_RPT_INDUSTRY_LOAN` | `plsql/prc_rpt_industry_loan.sql:31-93` | `MRT_INDUSTRY_EXPOSURE_M` | `RPT_INDUSTRY_LOAN_M` | 無し |
| 5 | `PRC_RPT_PROVISION` | `plsql/prc_rpt_provision.sql:29-106` | `MRT_PROVISION_BASE_M` | `RPT_PROVISION_M` | 削除の前に引当率を確かめ、無ければ `-20501` で止める手順がある（`:48-62`）。理由はコメントにある（`:45-46`） |

- 5 本とも、`START_RUN` に自分の名前の定数を渡し、`GET_PROC_DATE` → `GET_PROC_MONTH` の順に呼び、削除と登録は同じ `v_month` で行い、`COMMIT` の後に `END_RUN(v_run_id, v_in_cnt, v_out_cnt)`、例外部は `ROLLBACK` → `FAIL_RUN(v_run_id, SQLERRM)` → `RAISE` の順で同じ【事実】。
- 監査列 4 つ（`INS_PROC_DATE`、`UPD_PROC_DATE`、`INS_RUN_ID`、`UPD_TS`）の値の並びは、5 本とも `処理日, 処理日, 実行ID, SYSTIMESTAMP` で、列の並びと合っている（`plsql/pkg_rpt_risk_loan.sql:141-144`、`plsql/prc_rpt_self_assess.sql:67-70`、`plsql/prc_rpt_large_exposure.sql:73-76`、`plsql/prc_rpt_industry_loan.sql:65-68`、`plsql/prc_rpt_provision.sql:81-84`）。
- 型との違いは、どれも理由がコメントにあるか、そのプログラムの目的から来る手順で、直し忘れに見えるものは無い。2 と 5 の「0 件のときの警告」の有無の違いは 5. の #5 に挙げる。

## 4. 確認した点

| 項目 | 結果 |
|---|---|
| トランザクション | 5 本とも確定は登録の後の `COMMIT` 1 回だけ（`plsql/pkg_rpt_risk_loan.sql:184`、`plsql/prc_rpt_self_assess.sql:78`、`plsql/prc_rpt_large_exposure.sql:107`、`plsql/prc_rpt_industry_loan.sql:86`、`plsql/prc_rpt_provision.sql:99`）。ループの中の確定は無い。`SAVEPOINT` は無い。このまとまりのソースに `PRAGMA AUTONOMOUS_TRANSACTION` は無いが、呼ぶ `START_RUN`・`END_RUN`・`FAIL_RUN`・`LOG_ERROR` が自律トランザクション（`plsql/pkg_ctl_common.sql:120,151,173,205`）。確定を呼び出し元に任せてはいない。シェルの `EXIT 0`（`shell/run_plsql.sh:73`）の時点で未確定の変更は残っていない |
| 例外 | 例外部は 5 本の入口に 1 つずつ。どれも `WHEN OTHERS` で `ROLLBACK` → `FAIL_RUN` → `RAISE` と再送出しているので、呼び出し元にエラーが伝わる。握りつぶす所は無い。非公開 3 本に例外部は無く、入れ子のブロックも無い。`RAISE_APPLICATION_ERROR` は `PRC_RPT_PROVISION` の `-20501` だけ（`plsql/prc_rpt_provision.sql:59-61`）。呼ぶ側の `GET_PROC_DATE`・`GET_PROC_MONTH` は `-20001`、`GET_PARAM` は `NO_DATA_FOUND` を上げる（`plsql/pkg_ctl_common.sql:77,93,105-110`）。例外部の無い `SELECT INTO` は、どれも `COUNT(*)` か `SUM` の集計で必ず 1 行を返すので、`NO_DATA_FOUND`・`TOO_MANY_ROWS` は起きない。明示カーソルは無い |
| 状態 | パッケージ変数は無い（2.）。初期化部は無い。呼び出し先 `PKG_CTL_COMMON` のパッケージ変数は 2. に書いた |
| 再帰 | 無し（`RUN` → 非公開 3 本の一方向だけ） |
| 動的 SQL | 無し（`EXECUTE IMMEDIATE`・`DBMS_SQL`・`OPEN ... FOR` は 5 本に無い） |
| 暗黙の動作 | 日付はすべて `DATE` どうしで比べ、文字との暗黙の変換は無い。日付を文字にする所は `TO_CHAR(..., 'YYYYMM')` と `'YYYY-MM-DD'` の書式を書いている（`plsql/pkg_rpt_risk_loan.sql:81`、`plsql/prc_rpt_provision.sql:60` ほか）。数値を文字に連結する所が 3 か所（値は 5 つ）ある（`plsql/pkg_rpt_risk_loan.sql:79-80` の件数 2 つ、`plsql/prc_rpt_large_exposure.sql:100-101` の行内上限と件数、`plsql/prc_rpt_provision.sql:61` の件数）。件数は整数なので書式の影響は無いが、行内上限が小数のときの小数点の文字は `NLS_NUMERIC_CHARACTERS` による【不明】（シェルは `NLS_LANG=JAPANESE_JAPAN.AL32UTF8`、`shell/batch.env:19`）。NULL の扱い: `check_rating` の `NVL`（`plsql/pkg_rpt_risk_loan.sql:63-64`）。集計の `SUM` の列はどれも `NOT NULL` の列の合計で、対象の行があれば NULL にならない。`PRC_RPT_LARGE_EXPOSURE` のパラメータが NULL のときは 3.6 のとおり 0 行になる。`SYSDATE` は使わない。処理日と対象月は `CTL_PROC_DATE` から取り、`UPD_TS` だけ `SYSTIMESTAMP`。日付をまたいで動いても結果は変わらない |
| 計算 | 丸めは `PRC_RPT_INDUSTRY_LOAN` の `TRUNC(合計 / 1000000)` の 1 か所だけ（`plsql/prc_rpt_industry_loan.sql:64`。合計してから割って切り捨て）。ほかは円の合計で丸めは無い。`PKG_RPT_RISK_LOAN` の債権額は貸出ごとに `元金残高 + 未収利息` を作ってから足す（`plsql/pkg_rpt_risk_loan.sql:104`）。桁: 出力の金額列は `NUMBER(15)` で（`ddl/06_rpt.sql:89-94,119-122,147,172-175,199`）、入力も `NUMBER(15)` の合計。合計が 15 桁（1,000 兆円）を超えると登録でエラーになるが、そこまで達するかは【不明】。引当率の桁は 3.8（5. の #8） |
| 問い合わせの書き方 | 階層の問い合わせは無い。`WITH` 句は `insert_report` の `loan_disc` 1 つ（貸出月末残高を入口に、貸出 1 件 1 行で開示債権区分と債権額を作る。`plsql/pkg_rpt_risk_loan.sql:100-124`）。`GROUP BY ROLLUP` は `insert_report` の 1 か所（法人個人区分ごと＋合計）。対象月の貸出が 0 件のとき `ROLLUP` の合計行が出るかは、参考資料に無く【不明】（5. の #5）。`UNION` は無い。`insert_report` の金額 5 列（同じ形の `SUM(CASE ...)` が 5 つ並ぶ）は、条件を 1 つずつ表 2 と照らし、比べる向き・値・条件の数・入れ先の列の順が合っていることを確かめた（`plsql/pkg_rpt_risk_loan.sql:97-98` の列の並びと `:127-140` の値の並び、6 対）。定数だけで成り立たない条件やコメントにされた行は無い |
| 性能と排他 | `BULK COLLECT`・`FORALL`・カーソルループは無く、どれも 1 文の `INSERT ... SELECT`。`SELECT ... FOR UPDATE`・`LOCK TABLE` は無い。5 本は同時に動くが（`jobnet/CDWH_MONTH_RPT.txt:130-134` で `M04_010`〜`M04_050` は互いに `ar=` が無い）、書く表はそれぞれ別で、読むだけの表を共有する（`MRT_PROVISION_BASE_M` は `M04_020` と `M04_050` の両方が読む）。`PRC_RPT_LARGE_EXPOSURE` は `MRT_LARGE_EXPOSURE_M` を 2 回読む（`:77-87`、`:92-97`） |
| 権限と外とのやり取り | `AUTHID` の指定は 5 本とも無い。権限付与の SQL のコメントに「プログラムはすべて定義者権限（AUTHID の指定なし）」とある（`plsql/99_grant_exec.sql:8`）。定義者権限で動くと考えられる【推測】（製品の標準の動きとして）。実行権限は `CDWH_BATCH` に付与（`plsql/99_grant_exec.sql:53-57`）。出力の 5 表の `SELECT` は `ROLE_CDWH_REPORT` に付与（`ddl/08_grant.sql:32-36`）。DB リンク、`UTL_FILE`、`UTL_HTTP`、`DBMS_SCHEDULER`、`DBMS_LOCK`、`DBMS_PIPE`、メールは 5 本に無い（`UTL_FILE` は呼ぶ側の `LOG_ERROR` が `DIR_CDWH_LOG` に追記で使う。`plsql/pkg_ctl_common.sql:241`）。トリガー、シノニム、ビュー、マテリアライズドビュー、一時テーブルは、読み書きする表のどれにも無い（`ddl/` の該当する表の定義と `ddl/07_view.sql` で確かめた。ビュー 3 本はこのまとまりの表を使わない）。レイアウトの資料は無い |
| 起動シェル | `run_plsql.sh` が `PKG_` なら `<名前>.RUN(...)`、`PRC_` なら `<名前>(...)` を組み立て、第 1 引数に環境変数 `JOB_ID` を渡す（`shell/run_plsql.sh:33,49-57`）。接続は平文の接続文字列の変数 `CONNECT_STR`（`shell/run_plsql.sh:24`。値は写さない）を使い、共通の環境ファイルのコメントの「ウォレットを使う」（`shell/batch.env:5-6`）と食い違う（棚卸しの 11. に既出のため、ここでは挙げない）。`WHENEVER SQLERROR EXIT 8 ROLLBACK`（`:65`）、`ALTER SESSION SET CURRENT_SCHEMA = CDWH`（`:68`）、`SERVEROUTPUT ON`（`:66`）。`sqlplus` の出力はすべて `/cdwh/log/<プログラムID>_YYYYMMDD_HHMMSS.log` に上書きで書く（`:59,63`）。終了コード 0 / 8 / 12（`:78-91`） |
| ジョブ（JP1） | `JN_M04_RPT_REG`（当局向け報告作成・送信）の中で、`M04_010`〜`M04_050` は先行が無く同時に動き、5 本すべてが終わると `M04_060`（書き出し）が動く（`jobnet/CDWH_MONTH_RPT.txt:130-136`）。終了判定は 5 本とも `jd=cod; wth=0; tho=4;`（0 正常、1〜4 警告、5 以上異常。`jp1-unit-definition.md` の「終了コードの判定」）。シェルの 8・12 は異常終了になる。異常終了すると後続の `M04_060` は動かない（`jp1-unit-definition.md` の「終わり方と、後続・リカバリー・リトライ」）。`abr=`・`ha=` は無い。`etm=120` は参考資料に無く【不明】。ジョブネットは `sd=1,*3; st=1,21:00; cy=1,(1,m);`（`jobnet/CDWH_MONTH_RPT.txt:125-128`）。`*3` の読み方は参考資料に無く【不明】（引き継ぎ資料による説明は「毎月の第 3 運用日」、`docs/README.md:123`）。`JN_M02_RATING` と `JN_M04_RPT_REG` は `ar=` で結ばれていない（`jobnet/CDWH_MONTH_RPT.txt:16-19`）（5. の #1）。ジョブネットの先行の異常を受けて `R_JN_M04_RPT_REG`（`ty=rj`、異常通知）が `notify.sh` を動かす（`jobnet/CDWH_MONTH_RPT.txt:18,299-306`）。`ty=rj` の種類は参考資料に無く【不明】 |

## 5. 人の判断が要る所

| # | 種類 | 内容 | 根拠 | 確かめる相手・資料 |
|---:|---|---|---|---|
| 1 | 不明 | `JN_M04_RPT_REG` は、同じルートジョブネットの `JN_M02_RATING`（債務者区分・引当基礎）と `ar=` で結ばれておらず、21:00 の開始時刻だけで動く。`JN_M02_RATING` が作る `DWH_OBLIGOR_RATING` の当月分と `MRT_PROVISION_BASE_M` の当月分が、21:00 までにできている前提と考えられる【推測】。できていないと、(1) `PKG_RPT_RISK_LOAN` は全顧客を前月の区分で数え、警告 `RPT0101` を残して正常に終わる、(2) `PRC_RPT_SELF_ASSESS` は警告 `RPT0201` を残して 0 行で正常に終わる、(3) `PRC_RPT_PROVISION` は警告も無く 0 行で正常に終わる。どれも JP1 では正常なので `M04_060` 以降が動き、その内容で書き出しと送信へ進むと考えられる【推測】（書き出し以降は `PKG_FILE_EXPORT` の設計書で確かめる）。`JN_M02_RATING` が 21:00 の時点でまだ動いているときに、途中までの行を読むかも【不明】 | `jobnet/CDWH_MONTH_RPT.txt:11-19,113-136`、`plsql/pkg_rpt_risk_loan.sql:107-111,177-178`、`plsql/prc_rpt_self_assess.sql:40-46`、`plsql/prc_rpt_provision.sql:48-58` | JP1 の運用担当（前提の待ち合わせの運用。引き継ぎ資料は月末処理が異常のとき報告のルートジョブネットを保留にすると書くが、`JN_M02_RATING` の扱いは書いていない。`docs/README.md:25,136`） |
| 2 | 業務の意図 | リスク管理債権の「貸出条件緩和債権」に分ける判定に、貸出月末残高の `RESTRUCT_FLG` を使う。この列の論理名は「条件変更フラグ」（`ddl/04_dwh.sql:538`）で、コメントは「条件緩和フラグ」と書く（`plsql/pkg_rpt_risk_loan.sql:15`）。条件変更のすべてが条件緩和に当たるのか、列に入る値が条件緩和に限られるのかが、このまとまりのソースからは分からない。債務者区分（月次）の側には「条件緩和フラグ」という同じ名前の列があるが使っていない（`ddl/04_dwh.sql:494`） | `plsql/pkg_rpt_risk_loan.sql:106,132-139`、`ddl/04_dwh.sql:494,538` | 業務の担当（当局報告）、`DWH_LOAN_MONTH_END` を作る `PRC_LOAN_MONTH_END` の設計書 |
| 3 | 業務の意図 | 当月の債務者区分が無い顧客の貸出は、前月の区分、前月も無ければ正常（`'4'`）で数える。区分を補ったことは警告 `RPT0101`（件数だけ）を `CTL_ERROR_LOG` とログファイルに残すだけで、ジョブは正常に終わり、報告の行にも印は残らない。補った件数がどれだけあっても報告を出してよいのか | `plsql/pkg_rpt_risk_loan.sql:18,22,77-82,107-111` | 業務の担当（当局報告）、運用担当（警告を誰が見るか） |
| 4 | 不明 | 合計行の法人個人区分を `'0'` にしている。貸出月末残高の `CORP_INDIV_KBN` に `'0'` が入ることがあると、合計行と主キーが重なって `ORA-00001` で異常終了する。貸出月末残高の列の定義に値の一覧は無い（融資商品マスタの同じ名前の列は「1:法人 2:個人」、`ddl/01_mst.sql:45`） | `plsql/pkg_rpt_risk_loan.sql:126`、`ddl/06_rpt.sql:99,103`、`ddl/04_dwh.sql:531` | `PRC_LOAN_MONTH_END` の設計書（値の出どころ）、業務の担当 |
| 5 | 業務の意図 | 入力が 0 件のときの扱いが 5 本で違う。`PRC_RPT_SELF_ASSESS` だけが警告 `RPT0201` を残し、ほかの 4 本は警告も無く正常に終わる。特に `PRC_RPT_PROVISION` は同じ `MRT_PROVISION_BASE_M` を読むのに警告が無い。`PKG_RPT_RISK_LOAN` は 0 件のとき合計行（`'0'`）が出るかも【不明】（`GROUP BY ROLLUP` の空の入力での動きは参考資料に無い）。後ろの経営会議月報は合計行を読む（`plsql/prc_rpt_mgmt_monthly.sql:92`） | `plsql/prc_rpt_self_assess.sql:40-46`、`plsql/prc_rpt_provision.sql:39-62`、`plsql/pkg_rpt_risk_loan.sql:145-146`、`plsql/prc_rpt_large_exposure.sql:48-51`、`plsql/prc_rpt_industry_loan.sql:40-43` | 業務の担当、DBA（`ROLLUP` の 0 件のときの動き） |
| 6 | 不具合の可能性 | `PRC_RPT_LARGE_EXPOSURE` は、パラメータ `LARGE_EXP_REPORT_PCT` の値が NULL のとき、報告の条件 `CAPITAL_RATIO >= NULL` がどの行にも成り立たず、エラーにならずに 0 行で正常に終わる。`LARGE_EXP_LIMIT_PCT` が NULL のときも、全グループの行内上限超過フラグが `'0'` になり、警告 `RPT0301` も出ない。行が無いときは `NO_DATA_FOUND` で止まるのに、値が空のときは止まらない（`PARAM_VALUE` は NULL を許す。運用ロールが `CTL_PARAM` を更新できる） | `plsql/prc_rpt_large_exposure.sql:44-45,72,87,96-97`、`ddl/02_ctl.sql:122`、`ddl/08_grant.sql:44` | 業務の担当（当局報告）、運用担当（パラメータの保守の手順） |
| 7 | 業務の意図 | 大口信用供与等の行内上限超過フラグと警告は `CAPITAL_RATIO >= 行内上限` で判定する。比率がちょうど上限（初期値 25%）と同じグループも「超過」になる。コメントとメッセージは「上限を超えた」「超える」と書いている。報告基準も「以上」で、こちらはコメント（「報告基準以上」）と合う | `plsql/prc_rpt_large_exposure.sql:5,72,87,90,97,100`、`plsql/00_param.sql:22-23` | 業務の担当（当局報告・与信管理） |
| 8 | 不具合の可能性 | 引当金算定基礎に付ける引当率は、引当率マスタ `MST_PROVISION_RATE.PROVISION_RATE`（`NUMBER(5,2)`）の値を写す。列のコメントと初期値は 0.0085 のように小数 4 桁で持つ前提だが、列は小数 2 桁までなので、初期値の 0.0021・0.0085・0.1250 は 0.00・0.01・0.13 として入っていると考えられる【推測】（`NUMBER(p,s)` の丸めは参考資料に無い）。そうなら `RPT_PROVISION_M.PROVISION_RATE`（`NUMBER(7,5)`）にも丸めた率が入り、リスク管理システムに送られる。棚卸しの 11. に型の不一致として既出 | `plsql/prc_rpt_provision.sql:79,92-94`、`ddl/01_mst.sql:107,117`、`plsql/00_param.sql:101,105-107`、`ddl/06_rpt.sql:174` | DBA（実際に入っている値）、業務の担当（引当） |
| 9 | 業務の意図 | 引当金算定基礎の引当額は、引当基礎集計の債務者ごとの引当額の合計で、同じ行の引当率は月末日に有効なマスタの値を写しただけである。引当額 ＝ 債権額や未保全額 × 引当率 にはならない（算定基礎 `RATE_BASIS` は読まない、債務者ごとに丸めた額の合計である、`M02_050` の後にマスタが変わると別の率になる）。受け取るリスク管理システムがこの関係をどう読むか。あわせて、引当率マスタは適用期間の重なりを防ぐ制約が無く、月末日に有効な行が同じ区分に 2 行あると `ORA-00001` で異常終了する | `plsql/prc_rpt_provision.sql:77-80,85-94`、`ddl/01_mst.sql:108,110`、`ddl/06_rpt.sql:180` | 業務の担当（引当）、リスク管理システムの担当、`PKG_MRT_PROVISION_BASE` の設計書 |
| 10 | 不明 | `START_RUN` が失敗すると、例外を出さずに実行IDを NULL で返す。このまとまりの 5 本はそのまま進み、登録する行があれば `INS_RUN_ID`（`NOT NULL`）で `ORA-01400` になって異常終了する。登録が 0 行なら正常に終わり、実行管理の行は残らない。`FAIL_RUN` も実行ID が NULL なので `CTL_JOB_RUN` を更新しない。異常終了のときのエラーは実行開始の失敗ではなく `ORA-01400` として残る | `plsql/pkg_ctl_common.sql:136-141,176-180`、`plsql/pkg_rpt_risk_loan.sql:143,164`、`ddl/06_rpt.sql:97,125,152,178,202` | `PKG_CTL_COMMON` の設計書、運用担当 |

件数: 業務の意図 5（#2、#3、#5、#7、#9）、不明 3（#1、#4、#10）、不具合の可能性 2（#6、#8）、計 10。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 14「当局向け報告」） |
