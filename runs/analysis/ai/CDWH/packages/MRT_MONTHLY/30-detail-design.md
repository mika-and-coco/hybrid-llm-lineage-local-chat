# MRT_MONTHLY 詳細設計書

> 対象: まとまり 13「月次の集計（MRT）」。`PRC_MRT_DELINQ_SUMMARY_M`、`PRC_MRT_LOAN_PORTFOLIO_M`、`PRC_MRT_INDUSTRY_EXPOSURE`、`PRC_MRT_LARGE_EXPOSURE`、`PRC_MRT_BRANCH_KPI`。パッケージは無く、単独プロシージャ 5 本である。ソースは `plsql/prc_mrt_delinq_summary_m.sql`（121 行）、`plsql/prc_mrt_loan_portfolio_m.sql`（92 行）、`plsql/prc_mrt_industry_exposure.sql`（85 行）、`plsql/prc_mrt_large_exposure.sql`（110 行）、`plsql/prc_mrt_branch_kpi.sql`（133 行）。仕様部は無い（単独プロシージャのため）。根拠は「ファイル名:行番号」（`input/CDWH/` からの相対パス）。
> 表記: 【事実】/【推測】/【不明】/【データ】。
> 関連: 概要は `10-overview.md`、機能の単位の説明は `20-basic-design.md`、項目の移送と編集は `40-dataflow.md`。

## 1. サブプログラムの一覧

| 名前 | 公開 / 非公開 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `PRC_MRT_DELINQ_SUMMARY_M`（延滞集計（月次）） | 単独 | `PROCEDURE` | 対象月の月末の延滞を店・商品・延滞区分ごとに数え、当月の延滞の発生・解消の件数と突き合わせて `MRT_DELINQ_SUMMARY_M`（延滞集計月次）に入れ直す | ジョブ `M03_010`（延滞集計）→ `run_plsql.sh` | `plsql/prc_mrt_delinq_summary_m.sql:2-120`（3.2） |
| `PRC_MRT_LOAN_PORTFOLIO_M`（貸出ポートフォリオ集計） | 単独 | `PROCEDURE` | 対象月の月末残高を店・商品・法人個人別に集計し、残高加重平均金利と当月新規実行額を求めて `MRT_LOAN_PORTFOLIO_M`（貸出ポートフォリオ月次）に入れ直す | ジョブ `M03_020`（ポートフォリオ）→ `run_plsql.sh` | `plsql/prc_mrt_loan_portfolio_m.sql:2-91`（3.3） |
| `PRC_MRT_INDUSTRY_EXPOSURE`（業種別与信集計） | 単独 | `PROCEDURE` | 対象月の月末残高を報告用業種区分・法人個人別に集計して `MRT_INDUSTRY_EXPOSURE_M`（業種別与信月次）に入れ直す | ジョブ `M03_030`（業種別与信）→ `run_plsql.sh` | `plsql/prc_mrt_industry_exposure.sql:2-84`（3.4） |
| `PRC_MRT_LARGE_EXPOSURE`（大口与信集計） | 単独 | `PROCEDURE` | 与信グループごとに月末の貸出残高と保証会社保証の充当額を合計し、与信額と自己資本に対する比率を求めて `MRT_LARGE_EXPOSURE_M`（大口与信月次）に入れ直す | ジョブ `M03_040`（大口与信）→ `run_plsql.sh` | `plsql/prc_mrt_large_exposure.sql:2-109`（3.5） |
| `PRC_MRT_BRANCH_KPI`（店別KPI集計） | 単独 | `PROCEDURE` | 店ごとの貸出件数・残高・延滞件数・延滞率・当月新規実行額・月末営業日の預金残高を集計して `MRT_BRANCH_KPI_M`（店別KPI月次）に入れ直す | ジョブ `M03_050`（店別KPI）→ `run_plsql.sh` | `plsql/prc_mrt_branch_kpi.sql:2-132`（3.6） |

本数: 公開 0、非公開 0、単独 5、計 5。

5 本とも中に入れ子のサブプログラムは無い【事実】（各ファイルの宣言部 `:18-25`、`:18-24`、`:18-25`、`:20-27`、`:18-26` に変数・定数しか無い）。5 本とも共通の部品 `PKG_CTL_COMMON`（実行管理共通）の `START_RUN`（実行開始）・`GET_PROC_DATE`（処理日）・`GET_PROC_MONTH`（月次の対象月）・`END_RUN`（正常終了）・`FAIL_RUN`（異常終了（エラーログにも残す））を呼ぶ。`PRC_MRT_LARGE_EXPOSURE` だけ `GET_PARAM`（パラメータ）も呼ぶ。`PKG_CTL_COMMON` の中身は別のまとまり（1. 実行管理共通）の設計書で扱う。ここでは、このまとまりの動きを決める所だけを `plsql/pkg_ctl_common.sql` の行で引く。

## 2. パッケージの状態

パッケージではないので、パッケージ変数・初期化部は無い【事実】。5 本のローカルの定数・変数は次のとおり（どれも呼び出しのたびに作り直され、呼び出しをまたいで値は残らない）。

| 変数・定数 | 型と初期値 | 意味 | 設定する所 | 読む所 |
|---|---|---|---|---|
| `c_program_id`（5 本） | `CONSTANT VARCHAR2(30)`。自分のプロシージャ名 | プログラム ID。実行管理に記録する名前 | 宣言（`plsql/prc_mrt_delinq_summary_m.sql:18`、`plsql/prc_mrt_loan_portfolio_m.sql:18`、`plsql/prc_mrt_industry_exposure.sql:18`、`plsql/prc_mrt_large_exposure.sql:20`、`plsql/prc_mrt_branch_kpi.sql:18`） | `START_RUN` の引数（各 `:27`、`:26`、`:27`、`:29`、`:28`） |
| `c_other_ind_cd`（`PRC_MRT_INDUSTRY_EXPOSURE` だけ） | `CONSTANT VARCHAR2(3) := '999'` | 業種が無い・マスタに当たらない貸出を寄せる報告用業種区分（コメントは「その他」。`plsql/prc_mrt_industry_exposure.sql:11`） | 宣言（`plsql/prc_mrt_industry_exposure.sql:19`） | `plsql/prc_mrt_industry_exposure.sql:59,72` |
| `v_run_id`（5 本） | `NUMBER`。初期値なし | 実行 ID | `START_RUN` の戻り値（各 `:27`、`:26`、`:27`、`:29`、`:28`） | 登録する `INS_RUN_ID`、`END_RUN`・`FAIL_RUN` の引数 |
| `v_proc_date`（5 本） | `DATE`。初期値なし | 処理日（`CTL_PROC_DATE.PROC_DATE`） | `GET_PROC_DATE`（各 `:28`、`:27`、`:28`、`:30`、`:29`） | 登録する `INS_PROC_DATE`・`UPD_PROC_DATE` |
| `v_base_month`（5 本） | `DATE`。初期値なし | 対象月の月初日（`CTL_PROC_DATE.PROC_MONTH`） | `GET_PROC_MONTH`（各 `:29`、`:28`、`:29`、`:31`、`:30`） | 削除・集計の条件、登録する `BASE_MONTH` |
| `v_next_month`（`PRC_MRT_DELINQ_SUMMARY_M`、`PRC_MRT_BRANCH_KPI`） | `DATE`。初期値なし | 対象月の翌月の月初日 | `ADD_MONTHS(v_base_month, 1)`（`plsql/prc_mrt_delinq_summary_m.sql:30`、`plsql/prc_mrt_branch_kpi.sql:31`） | 日付の範囲の上限（未満） |
| `v_capital_amt`（`PRC_MRT_LARGE_EXPOSURE` だけ） | `NUMBER`。初期値なし | 自己資本額（円）（コメント `plsql/prc_mrt_large_exposure.sql:15,33`） | `TO_NUMBER(GET_PARAM('REPORT', 'CAPITAL_AMT'))`（`plsql/prc_mrt_large_exposure.sql:34`） | 比率の分母（`plsql/prc_mrt_large_exposure.sql:93`） |
| `v_dep_date`（`PRC_MRT_BRANCH_KPI` だけ） | `DATE`。初期値なし | 月末営業日（対象月の預金残高の最終基準日）（コメント `plsql/prc_mrt_branch_kpi.sql:39`） | `SELECT MAX(...)`（`plsql/prc_mrt_branch_kpi.sql:40-44`） | 預金残高を取る日（`plsql/prc_mrt_branch_kpi.sql:93`） |
| `v_in_cnt`（5 本） | `NUMBER := 0` | 入力件数（対象月の月末残高の行数） | `SELECT COUNT(*)`（3.1 の手順 6） | `END_RUN` の引数 |
| `v_out_cnt`（5 本） | `NUMBER := 0` | 出力件数（登録した行数） | `SQL%ROWCOUNT`（3.1 の手順 8） | `END_RUN` の引数 |

型、カーソル、初期化部: 無し【事実】。

## 3. サブプログラムの詳細

5 本は同じ骨組みで書かれている。骨組みを 3.1 に 1 回書き、3.2〜3.6 には、骨組みの手順の行番号と、プロシージャごとに違う所（集計の SQL など）を書く。

### 3.1 5 本に共通の骨組み

5 本のソースは、同じ並びの文を、表の名前・集計の SQL だけを変えて書いてある。`rules-design.md` の「同じ形のかたまりが並ぶ処理」に当てはめ、`PRC_MRT_DELINQ_SUMMARY_M` を型として、5 本を 1 つずつ照らした（照らし方は 4. の「同じ形のかたまり」）。

**型の手順**（根拠は型にした `plsql/prc_mrt_delinq_summary_m.sql`）:

1. `PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id)` を呼び、実行 ID を `v_run_id` に入れる（`:27`）。`START_RUN` は自律トランザクション（呼び出し元の確定と切り離して自分だけ確定するしくみ）で `CTL_JOB_RUN`（実行管理）に状態 `'R'` の行を足して確定し、失敗したときは例外を出さずに NULL を返す（`plsql/pkg_ctl_common.sql:120,126-133,136-140`）。
2. `GET_PROC_DATE` で処理日を `v_proc_date` に入れる（`:28`）。`CTL_PROC_DATE`（処理日付管理）に `SYSTEM_ID='CDWH'` の行が無ければ `-20001` のエラーになる（`plsql/pkg_ctl_common.sql:70-77`）。
3. `GET_PROC_MONTH` で対象月を `v_base_month` に入れる（`:29`）。行が無いときは手順 2 と同じ（`plsql/pkg_ctl_common.sql:86-93`）。
4. （かたまりごとに変わる所: 前処理）型では `v_next_month := ADD_MONTHS(v_base_month, 1)`（`:30`）。
5. 出力の表の、`BASE_MONTH = v_base_month` の行を全部消す（`:35-36`）。
6. `DWH_LOAN_MONTH_END`（貸出月末残高）の `BASE_MONTH = v_base_month` の行を数え、`v_in_cnt` に入れる（`:39-42`）。
7. （かたまりごとに変わる所: 集計）`INSERT ... SELECT` で、集計した行を出力の表に登録する（`:47-109`）。
8. 登録した行数（`SQL%ROWCOUNT`）を `v_out_cnt` に入れる（`:111`）。
9. `COMMIT` する（`:113`）。手順 5 の削除と手順 7 の登録が、ここで一緒に確定する。
10. `END_RUN(v_run_id, v_in_cnt, v_out_cnt)` を呼び、実行管理の行を状態 `'N'` にして件数を入れる（`:114`）。`END_RUN` も自律トランザクションで、失敗しても例外を出さない（`plsql/pkg_ctl_common.sql:151-163`）。
11. 例外部: `WHEN OTHERS` で受け、`ROLLBACK` → `FAIL_RUN(v_run_id, SQLERRM)` → `RAISE` で上げ直す（`:115-119`）。`FAIL_RUN` は実行管理の行を状態 `'E'` にし、`CTL_ERROR_LOG`（エラーログ）とログファイル `/cdwh/log/cdwh_<処理日>.log` に書く。どちらも例外を外に出さない（`plsql/pkg_ctl_common.sql:173-192,197-255`、`ddl/00_directory.sql:12`）。

**かたまりごとに変わる所**: 出力の表、前処理（手順 4）、集計（手順 7）、プログラム ID。

**かたまりの一覧**:

| # | 項目 | 行の範囲 | かたまりごとに変わる所の値 | 型との違い |
|---:|---|---|---|---|
| 1 | `PRC_MRT_DELINQ_SUMMARY_M` | `plsql/prc_mrt_delinq_summary_m.sql:2-120` | 表 `MRT_DELINQ_SUMMARY_M`。前処理 `v_next_month`（`:30`）。集計 3.2 | 無し（型） |
| 2 | `PRC_MRT_LOAN_PORTFOLIO_M` | `plsql/prc_mrt_loan_portfolio_m.sql:2-91` | 表 `MRT_LOAN_PORTFOLIO_M`。前処理なし。集計 3.3 | 手順 4 が無い（`v_next_month` を宣言していない。`:18-24`）。ほかの手順は型と同じ（`:26`、`:27`、`:28`、`:33-34`、`:37-40`、`:47-80`、`:82`、`:84`、`:85`、`:86-90`） |
| 3 | `PRC_MRT_INDUSTRY_EXPOSURE` | `plsql/prc_mrt_industry_exposure.sql:2-84` | 表 `MRT_INDUSTRY_EXPOSURE_M`。前処理なし。集計 3.4 | 手順 4 が無い（`:18-25`）。ほかの手順は型と同じ（`:27`、`:28`、`:29`、`:34-35`、`:38-41`、`:46-73`、`:75`、`:77`、`:78`、`:79-83`） |
| 4 | `PRC_MRT_LARGE_EXPOSURE` | `plsql/prc_mrt_large_exposure.sql:2-109` | 表 `MRT_LARGE_EXPOSURE_M`。前処理 `v_capital_amt`（`:34`）。集計 3.5 | 手順 4 が `v_next_month` ではなく自己資本額の取得で、削除（手順 5）より前にある（`:34`）。ほかの手順は型と同じ（`:29`、`:30`、`:31`、`:39-40`、`:43-46`、`:51-98`、`:100`、`:102`、`:103`、`:104-108`） |
| 5 | `PRC_MRT_BRANCH_KPI` | `plsql/prc_mrt_branch_kpi.sql:2-132` | 表 `MRT_BRANCH_KPI_M`。前処理 `v_next_month`（`:31`）。集計 3.6 | 手順 5 と手順 6 の間に、月末営業日を求める `SELECT` が 1 つ多い（`:40-44`）。ほかの手順は型と同じ（`:28`、`:29`、`:30`、`:36-37`、`:47-50`、`:55-121`、`:123`、`:125`、`:126`、`:127-131`） |

違いはどれも、そのプロシージャの集計に要る値を前もって求める所で、見出しのコメント（各 `:10-15` 付近）とも食い違わない。「人の判断が要る所」には挙げない。

**骨組みに共通の業務の規則**:

- 対象月はいつも `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））である。引数で月を指定する入口は無い【事実】（引数は `p_job_id` だけ。各 `:3`）。`PROC_MONTH` は、月末営業日に `PRC_SET_PROC_DATE`（処理日付更新）が当月の月初日へ進め、ほかの日は変えない（`plsql/prc_set_proc_date.sql:11-12,84-87`）。
- 削除も集計も `BASE_MONTH` で絞るので、ほかの月の行には触れない【事実】。
- 登録の項目は `40-dataflow.md` の 2.1〜2.5。

**骨組みに共通のトランザクション**: 確定は手順 9 の 1 回だけ。削除と登録は 1 つのトランザクションなので、途中で止まると両方とも取り消され、前の回の行が残る【事実】（例外部の `ROLLBACK`、各 `:117`、`:88`、`:81`、`:106`、`:129`）。実行管理とエラーログは自律トランザクションで別に確定する（`plsql/pkg_ctl_common.sql:120,151,173,205`）。

**骨組みに共通のエラーのときの動き**:

| 段 | 受けるエラー | その後 |
|---|---|---|
| プロシージャの本体（`BEGIN`〜`EXCEPTION`） | 手順 2〜9 のどこで起きた例外も `WHEN OTHERS` で受ける | `ROLLBACK` → `FAIL_RUN` → `RAISE`。例外は呼び出し元の `run_plsql.sh` の無名ブロックへ伝わる【事実】（各 `:115-119` ほか） |
| `START_RUN`・`END_RUN`・`FAIL_RUN` の中 | 自分の中の例外を `WHEN OTHERS` で受け、`DBMS_OUTPUT` に出すだけ | 呼び出し元へは伝わらない【事実】（`plsql/pkg_ctl_common.sql:136-140,160-163,189-192`）。`DBMS_OUTPUT` の行は `run_plsql.sh` の `SET SERVEROUTPUT ON` でログファイル `/cdwh/log/<プログラムID>_<日時>.log` に入る（`shell/run_plsql.sh:59,63,66`） |
| `run_plsql.sh` の `sqlplus` | PL/SQL ブロックのエラー | `WHENEVER SQLERROR EXIT 8 ROLLBACK` で 8 で終わる（`shell/run_plsql.sh:65`、`product-behavior.md` の「SQL*Plus」）。シェルは 8 を返す（接続エラーの文字があれば 12。`shell/run_plsql.sh:78-91`） |

- `START_RUN` が失敗して `v_run_id` が NULL のまま進むと、登録する行が 1 行以上あるときは `INS_RUN_ID`（`NOT NULL`。`ddl/05_mrt.sql:50,79,160,186,214`）に NULL を入れることになり、ORA-01400 で手順 7 が失敗して異常終了する【事実】。登録する行が 0 行なら失敗せず、実行管理の行が無いまま正常終了する（`END_RUN` は `RUN_ID = NULL` の更新で 0 行になる。`plsql/pkg_ctl_common.sql:153-158`）【事実】。5. の #2。

**骨組みに共通の再実行**: 同じ対象月の行を消してから入れ直すので、同じ日に同じ入力でもう一度流すと、同じ行ができる（`INS_RUN_ID`・`UPD_TS`・`INS_PROC_DATE` は流した回の値になる）【事実】。引き継ぎ資料も「同じ処理日で流し直してよい作り」としている（引き継ぎ資料による。`docs/README.md:161`）。別の日に流し直したときの違いは、3.2〜3.6 の「再実行」に書く。

### 3.2 PRC_MRT_DELINQ_SUMMARY_M（単独）

- **目的**: 月末時点で延滞している貸出を、店・商品・延滞区分ごとに件数と元金残高で数え、当月に始まった延滞・解消した延滞の件数を同じ単位で並べる（見出し `plsql/prc_mrt_delinq_summary_m.sql:8-13`）。
- **呼び出し元**: ジョブ `M03_010`（延滞集計）→ `/cdwh/bin/run_plsql.sh PRC_MRT_DELINQ_SUMMARY_M` → `PRC_MRT_DELINQ_SUMMARY_M('M03_010')`（`jobnet/CDWH_MONTH_END.txt:59-71`、`shell/run_plsql.sh:33,49,56`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id` | `VARCHAR2` | IN | ジョブID【推測】（`run_plsql.sh` の `JOB_ID` のコメント「ジョブID」。`shell/run_plsql.sh:10`） | `START_RUN` に渡して `CTL_JOB_RUN.JOB_ID` に入るだけ。検査しない。値で処理は変わらない【事実】（`:27`、`plsql/pkg_ctl_common.sql:130`） |

- **処理の流れ**:
  1. 3.1 の手順 1〜3（`:27-29`）。
  2. `v_next_month` に翌月の月初日を入れる（`:30`）。
  3. `MRT_DELINQ_SUMMARY_M` の対象月の行を消す（`:35-36`）。
  4. `DWH_LOAN_MONTH_END` の対象月の行数を `v_in_cnt` に入れる（`:39-42`）。延滞していない貸出も数える。
  5. `WITH` 句 `month_end`（`:61-74`）: `DWH_LOAN_MONTH_END` の、`BASE_MONTH = v_base_month` かつ `DELINQ_CLASS <> '0'` の行を、`BRANCH_CD`（取扱店番）・`PRODUCT_CD`（融資商品コード）・`DELINQ_CLASS`（延滞区分）でまとめ、行数と `PRINCIPAL_BAL`（元金残高（円））の合計を出す。1 行 = 1 店・1 商品・1 延滞区分。
  6. `WITH` 句 `movement`（`:75-92`）: `DWH_DELINQ_HISTORY`（延滞履歴）と `DWH_LOAN_CONTRACT`（貸出契約）を `LOAN_NO` で内部結合し、延滞開始日が対象月の中にある行、または延滞解消日が対象月の中にある行だけを残す（`:87-88`）。`DWH_LOAN_CONTRACT.BRANCH_CD`・`PRODUCT_CD` と `DWH_DELINQ_HISTORY.MAX_DELINQ_CLASS`（最大延滞区分）でまとめ、延滞開始日が対象月の中にある行の数（`new_cnt`）と、延滞解消日が対象月の中にある行の数（`cured_cnt`）を出す（`:80-83`）。1 行 = 1 店・1 商品・1 最大延滞区分。
  7. `month_end` と `movement` を、店・商品・区分の 3 つが等しいもので完全外部結合し（`:105-109`）、両方にある組は 1 行に、片方にしかない組もそのまま 1 行にして、`MRT_DELINQ_SUMMARY_M` に登録する（`:47-104`）。並び順の指定は無い。項目は `40-dataflow.md` の 2.1。
  8. 3.1 の手順 8〜10（`:111-114`）。例外部は 3.1 の手順 11（`:115-119`）。
- **業務の規則**:

  | 判定 | 条件 | 結果 | 根拠 |
  |---|---|---|---|
  | 月末に延滞しているか | `DWH_LOAN_MONTH_END.DELINQ_CLASS <> '0'` | 件数・元金残高に数える。`'0'`（延滞なし。`ddl/01_mst.sql:81`）は数えない | `:70` |
  | 当月の新規延滞か | `DELINQ_START_DATE >= v_base_month` かつ `< v_next_month` | `new_cnt` に 1 を足す | `:80-81` |
  | 当月の解消か | `DELINQ_END_DATE >= v_base_month` かつ `< v_next_month` | `cured_cnt` に 1 を足す。`DELINQ_END_DATE` が NULL（継続中。`ddl/04_dwh.sql:332`）の行は比べた結果が真にならず、数えない | `:82-83` |
  | 同じ月に始まって解消した延滞 | 両方の条件に当たる | `new_cnt` と `cured_cnt` の両方に 1 ずつ数える【事実】 | `:80-83` |

  - 件数と元金残高は、月末の延滞区分（`DWH_LOAN_MONTH_END.DELINQ_CLASS`）の行に入る。新規・解消の件数は、延滞履歴の最大延滞区分（`MAX_DELINQ_CLASS`）の行に入る（コメント「最大延滞区分の行に数える」`:76`）。同じ貸出でも、件数と新規・解消の件数が別の区分の行に入ることがある【事実】。5. の #5。
  - 店と商品も、件数・元金残高は月末残高の `DWH_LOAN_MONTH_END` の値、新規・解消は契約の最新状態の `DWH_LOAN_CONTRACT` の値（「貸出契約の最新状態」`ddl/04_dwh.sql:138`）でまとめる【事実】。5. の #5。
  - 新規・解消だけの組（月末に延滞が無い組）は、件数 0・元金残高 0 の行になる（`NVL`。`:97-98`）。延滞はあるが新規・解消が無い組は、新規・解消が 0 の行になる（`:99-100`）。
  - `DWH_DELINQ_HISTORY` に行があっても `DWH_LOAN_CONTRACT` に同じ貸出番号の行が無ければ、内部結合で落ちて新規・解消に数えない【事実】（`:85-86`）。
  - 丸めは無い。
- **トランザクション**: 3.1 のとおり（`:113`、`:117`）。
- **エラーのときの動き**: 3.1 のとおり。この本体で起き得る主な例外は、`CTL_PROC_DATE` の行が無いとき（-20001）、主キー（`BASE_MONTH, BRANCH_CD, PRODUCT_CD, DELINQ_CLASS`。`ddl/05_mrt.sql:52`）の重複。重複は、`month_end` と `movement` のそれぞれが店・商品・区分で 1 行にまとめてから結合するので起きない【事実】（`:71-73,89-91`）。
- **再実行**: 3.1 のとおり。別の日に流し直すと、対象月は同じでも（`PROC_MONTH` は次の月末営業日まで変わらない。`plsql/prc_set_proc_date.sql:84-87`）、`DWH_LOAN_CONTRACT` の店・商品と `DWH_DELINQ_HISTORY` の最大延滞区分・解消日は流し直した日の状態で読むので、新規・解消の件数と入る行が変わることがある【推測】（どちらの表も日次で更新される。`01-inventory.md` の 6.）。5. の #9。

### 3.3 PRC_MRT_LOAN_PORTFOLIO_M（単独）

- **目的**: 月末残高を店・商品・法人個人別に集計し、残高加重平均金利と当月の新規実行額を求める（見出し `plsql/prc_mrt_loan_portfolio_m.sql:8-13`）。
- **呼び出し元**: ジョブ `M03_020`（ポートフォリオ）→ `run_plsql.sh PRC_MRT_LOAN_PORTFOLIO_M` → `PRC_MRT_LOAN_PORTFOLIO_M('M03_020')`（`jobnet/CDWH_MONTH_END.txt:72-84`、`shell/run_plsql.sh:33,49,56`）。
- **引数と戻り値**: `p_job_id`（`VARCHAR2`、IN）。扱いは 3.2 と同じ（`:3,26`）。
- **処理の流れ**:
  1. 3.1 の手順 1〜3（`:26-28`）。
  2. `MRT_LOAN_PORTFOLIO_M` の対象月の行を消す（`:33-34`）。
  3. `DWH_LOAN_MONTH_END` の対象月の行数を `v_in_cnt` に入れる（`:37-40`）。
  4. `DWH_LOAN_MONTH_END` の対象月の行に、`DWH_LOAN_CONTRACT` を `LOAN_NO` で外部結合し（契約が無くても月末残高の行は残る。`:74-77`）、`BRANCH_CD`・`PRODUCT_CD`・`CORP_INDIV_KBN`（法人個人区分）でまとめて `MRT_LOAN_PORTFOLIO_M` に登録する（`:47-80`）。1 行 = 1 店・1 商品・1 法人個人区分。`DWH_LOAN_CONTRACT` の主キーは `LOAN_NO`（`ddl/04_dwh.sql:132`）なので、結合で行は増えない【事実】。並び順の指定は無い。項目は `40-dataflow.md` の 2.2。
  5. 3.1 の手順 8〜10（`:82-85`）。例外部は 3.1 の手順 11（`:86-90`）。
- **業務の規則**:
  - 残高加重平均金利（`:67-68`。コメント「平均金利 = 残高加重（小数点以下 5 桁で四捨五入）」`:44`）:
    1. 行ごとに `PRINCIPAL_BAL × RATE`（元金残高 × 適用金利（%））を出す。
    2. 1 の値をまとまりごとに合計する。`RATE` が NULL の行は 1 の値が NULL になり、合計に入らない（`SUM` は NULL を飛ばす）。
    3. まとまりの `PRINCIPAL_BAL` の合計を出す。`RATE` が NULL の行の元金残高も、こちらには入る【事実】。5. の #4。
    4. 3 が 0 なら `NULLIF` で NULL にし、割り算の結果を NULL にする（0 で割るエラーにならない）。
    5. 2 ÷ 3 を、小数点以下 5 桁に四捨五入する（`ROUND(..., 5)`）。
    - まとまりの元金残高の合計が 0 のとき、またはまとまりの全行の `RATE` が NULL のとき、平均金利は NULL になる（`AVG_RATE` は NULL を許す。`ddl/05_mrt.sql:75`）【事実】。
  - 当月新規実行額（`:69`。コメント「当月新規の貸出の契約金額の合計」`:45`）: `DWH_LOAN_MONTH_END.NEW_LOAN_FLG`（当月新規実行フラグ）が `'1'` の行の `DWH_LOAN_CONTRACT.CONTRACT_AMT`（契約金額（円））を合計し、NULL なら 0 にする。契約が無い・契約金額が NULL の行は合計に入らない。該当が無いまとまりは 0。
  - `PRC_MRT_BRANCH_KPI` の当月新規実行額は、別の決め方（契約日で選ぶ）である（3.6）。5. の #6。
- **トランザクション**: 3.1 のとおり（`:84`、`:88`）。
- **エラーのときの動き**: 3.1 のとおり。主キー（`BASE_MONTH, BRANCH_CD, PRODUCT_CD, CORP_INDIV_KBN`。`ddl/05_mrt.sql:81`）は `GROUP BY` の列と同じなので重複しない【事実】。
- **再実行**: 3.1 のとおり。別の日に流し直すと、`DWH_LOAN_CONTRACT.CONTRACT_AMT` は流し直した日の値で読む【事実】（`:69,75`）。月末残高の行は対象月で固定（`PRC_LOAN_MONTH_END` が作った行）なので、ほかの項目は変わらない【推測】（`DWH_LOAN_MONTH_END` を対象月で書くのは `PRC_LOAN_MONTH_END` だけ。`01-inventory.md` の 6.）。

### 3.4 PRC_MRT_INDUSTRY_EXPOSURE（単独）

- **目的**: 月末残高を報告用業種区分・法人個人別に集計する。業種が無い・マスタに当たらない貸出は `'999'`（その他）に寄せる（見出し `plsql/prc_mrt_industry_exposure.sql:8-13`）。
- **呼び出し元**: ジョブ `M03_030`（業種別与信）→ `run_plsql.sh PRC_MRT_INDUSTRY_EXPOSURE` → `PRC_MRT_INDUSTRY_EXPOSURE('M03_030')`（`jobnet/CDWH_MONTH_END.txt:85-97`、`shell/run_plsql.sh:33,49,56`）。
- **引数と戻り値**: `p_job_id`（`VARCHAR2`、IN）。扱いは 3.2 と同じ（`:3,27`）。
- **処理の流れ**:
  1. 3.1 の手順 1〜3（`:27-29`）。
  2. `MRT_INDUSTRY_EXPOSURE_M` の対象月の行を消す（`:34-35`）。
  3. `DWH_LOAN_MONTH_END` の対象月の行数を `v_in_cnt` に入れる（`:38-41`）。
  4. `DWH_LOAN_MONTH_END` の対象月の行に、`MST_INDUSTRY`（業種コードマスタ）を `INDUSTRY_CD`（業種コード）で外部結合し（`:68-71`）、`NVL(MST_INDUSTRY.REPORT_INDUSTRY_CD, '999')` と `CORP_INDIV_KBN` でまとめて `MRT_INDUSTRY_EXPOSURE_M` に登録する（`:46-73`）。1 行 = 1 報告用業種区分・1 法人個人区分。`MST_INDUSTRY` の主キーは `INDUSTRY_CD`（`ddl/01_mst.sql:60`）なので、結合で行は増えない【事実】。並び順の指定は無い。項目は `40-dataflow.md` の 2.3。
  5. 3.1 の手順 8〜10（`:75-78`）。例外部は 3.1 の手順 11（`:79-83`）。
- **業務の規則**:

  | 月末残高の `INDUSTRY_CD` | `MST_INDUSTRY` | 入る報告用業種区分 | 根拠 |
  |---|---|---|---|
  | NULL（`ddl/04_dwh.sql:508` で NULL を許す） | 結合の条件が真にならず当たらない | `'999'` | `:59,70,72` |
  | 値あり | 同じ `INDUSTRY_CD` の行がある | その行の `REPORT_INDUSTRY_CD`（`NOT NULL`。`ddl/01_mst.sql:57`） | `:59,70` |
  | 値あり | 同じ `INDUSTRY_CD` の行が無い | `'999'` | `:59,72` |

  - マスタに `REPORT_INDUSTRY_CD = '999'` の行があれば、その業種の貸出も、業種が無い・当たらない貸出と同じ行にまとまる【事実】（同じ値でまとめるため）。マスタに `'999'` があるかは、`MST_INDUSTRY` の初期値も更新する処理も入力に無いので【不明】（`plsql/00_param.sql:4-6` に MST_INDUSTRY は無い）。5. の #10。
  - 先数（`CUST_CNT`）は、まとまりの中の `CUST_NO`（顧客番号）の異なる数である（`:61`）。同じ顧客が別の業種・別の法人個人区分の貸出を持つと、それぞれの行に 1 と数える。行を足した先数は、全体の顧客数より多くなりうる【事実】。
  - 丸めは無い。
- **トランザクション**: 3.1 のとおり（`:77`、`:81`）。
- **エラーのときの動き**: 3.1 のとおり。主キー（`BASE_MONTH, REPORT_INDUSTRY_CD, CORP_INDIV_KBN`。`ddl/05_mrt.sql:162`）は `GROUP BY` の式と同じなので重複しない【事実】。
- **再実行**: 3.1 のとおり。別の日に流し直すと、`MST_INDUSTRY` はその日の内容で読む【事実】（`:69`）。

### 3.5 PRC_MRT_LARGE_EXPOSURE（単独）

- **目的**: 与信グループごとに月末の貸出残高（元金残高＋未収利息）を合計し、保証会社保証の充当額を控除して与信額を求め、与信額の自己資本に対する比率（%）を求める（見出し `plsql/prc_mrt_large_exposure.sql:8-15`）。
- **呼び出し元**: ジョブ `M03_040`（大口与信）→ `run_plsql.sh PRC_MRT_LARGE_EXPOSURE` → `PRC_MRT_LARGE_EXPOSURE('M03_040')`（`jobnet/CDWH_MONTH_END.txt:98-110`、`shell/run_plsql.sh:33,49,56`）。
- **引数と戻り値**: `p_job_id`（`VARCHAR2`、IN）。扱いは 3.2 と同じ（`:3,29`）。
- **処理の流れ**:
  1. 3.1 の手順 1〜3（`:29-31`）。
  2. `PKG_CTL_COMMON.GET_PARAM('REPORT', 'CAPITAL_AMT')` で `CTL_PARAM`（パラメータ）の値（文字列）を取り、`TO_NUMBER` で数にして `v_capital_amt` に入れる（`:34`）。行が無ければ `GET_PARAM` が `NO_DATA_FOUND` をそのまま上げる（`plsql/pkg_ctl_common.sql:24,105-110`。例外部が無い）。数にできない文字なら変換のエラーになる【事実】。どちらも削除の前なので、表は変わらないまま異常終了する。
  3. `MRT_LARGE_EXPOSURE_M` の対象月の行を消す（`:39-40`）。
  4. `DWH_LOAN_MONTH_END` の対象月の行数を `v_in_cnt` に入れる（`:43-46`）。
  5. `WITH` 句 `grt`（`:64-72`）: `DWH_COLLATERAL_ALLOC`（保全配分（月次））の、`BASE_MONTH = v_base_month` かつ `ALLOC_KBN = '2'`（充当区分 2:保証。`ddl/04_dwh.sql:563`）の行を `LOAN_NO` でまとめ、`ALLOC_AMT`（充当額（円））を合計する。1 行 = 1 貸出。`ALLOC_KBN = '2'` の行は、保全配分を作る `PRC_COLLATERAL_ALLOC` が、保証人区分が `'1'`（保証会社。`ddl/04_dwh.sql:394`）の保証だけから作っている【事実】（`plsql/prc_collateral_alloc.sql:127-129,147`）。見出しの「保証会社保証」（`:11`）と合う。
  6. `WITH` 句 `grp`（`:73-86`）: `DWH_LOAN_MONTH_END` の対象月の行を、`DWH_CREDIT_GROUP`（与信グループ（履歴））と `CUST_NO` だけで内部結合し（`:80-81`）、`grt` を `LOAN_NO` で外部結合して（`:82-83`）、`GROUP_CD`（グループコード）でまとめる。構成先数（`CUST_NO` の異なる数）、貸出残高（`PRINCIPAL_BAL + ACCRUED_INT` の合計）、保証額（`NVL(guarantee_amt, 0)` の合計）を出す（`:75-78`）。1 行 = 1 グループ。
  7. `grp` の行ごとに、与信額と比率を計算して `MRT_LARGE_EXPOSURE_M` に登録する（`:51-63,87-98`）。並び順の指定は無い。項目は `40-dataflow.md` の 2.4。
  8. 3.1 の手順 8〜10（`:100-103`）。例外部は 3.1 の手順 11（`:104-108`）。
- **業務の規則**:
  - 与信グループの当て方: `DWH_CREDIT_GROUP` は有効開始日・有効終了日を持つ履歴の表（`ddl/04_dwh.sql:91-92,99,102`）だが、結合の条件は `CUST_NO` だけで、有効期間（`EFF_FROM`・`EFF_TO`）を見ていない【事実】（`:80-81`）。そのため次のようになる【事実】。5. の #1。
    - 対象月より前に抜けた（有効終了日が過ぎた）構成先の貸出も、そのグループに数える。
    - 同じグループ・同じ顧客の履歴の行が 2 行以上あると、その顧客の貸出の行が履歴の行の数だけ重なり、貸出残高と保証額が重ねて合計される。構成先数は異なる数なので重ならない。
    - 同じ顧客が別々のグループに属していると、その顧客の貸出をそれぞれのグループに数える。
  - どのグループにも属さない顧客の貸出は、内部結合で落ちて、どの行にも入らない【事実】（`:80-81`）。
  - 報告の対象かどうか（自己資本比のしきい値）でグループを絞ることはしない。結合で当たったグループは全部登録する【事実】（`:87-98` に条件が無い）。しきい値の値（`LARGE_EXP_REPORT_PCT` など）は `CTL_PARAM` にあるが（`plsql/00_param.sql:22-23`）、このプロシージャは読まない。5. の #7。
  - 計算（`:77-78,92-93`）:
    1. 貸出残高 = グループの貸出の行ごとの `PRINCIPAL_BAL + ACCRUED_INT`（どちらも `NOT NULL`。`ddl/04_dwh.sql:509-510`）の合計。
    2. 保証額 = グループの貸出の行ごとの保証会社保証の充当額（無ければ 0）の合計。
    3. 与信額 = 1 − 2。丸めは無い。
    4. 比率 = 3 ÷ `v_capital_amt` × 100 を、小数点以下 4 桁に四捨五入（`ROUND(..., 4)`）。
    - `v_capital_amt` が NULL（`CTL_PARAM.PARAM_VALUE` が NULL。`ddl/02_ctl.sql:122` で NULL を許す）なら比率が NULL になり、`CAPITAL_RATIO`（`NOT NULL`。`ddl/05_mrt.sql:183`）に入れるときに ORA-01400 で異常終了する【事実】（登録するグループが 1 つ以上あるとき）。0 なら 0 で割るエラーで異常終了する【事実】。5. の #11。
    - 比率の列は `NUMBER(7,4)`（`ddl/05_mrt.sql:183`）で、整数部は 3 桁まで。与信額が自己資本の 10 倍以上（比率 1000% 以上）になると桁あふれのエラーになる【事実】。初期値の自己資本額（`180000000000`。`plsql/00_param.sql:21`）なら、与信額 1 兆 8,000 億円以上のときである。
- **トランザクション**: 3.1 のとおり（`:102`、`:106`）。
- **エラーのときの動き**: 3.1 のとおり。手順 2 の失敗も本体の `WHEN OTHERS` で受ける（`:34` は `BEGIN` の中）。主キー（`BASE_MONTH, GROUP_CD`。`ddl/05_mrt.sql:188`）は `GROUP BY g.GROUP_CD` と同じなので重複しない【事実】。構成先数は `NUMBER(5)`（`ddl/05_mrt.sql:179`）。
- **再実行**: 3.1 のとおり。別の日に流し直すと、`DWH_CREDIT_GROUP` と `CTL_PARAM` は流し直した日の内容で読む【事実】（`:34,80`）。`DWH_CREDIT_GROUP` は日次で `MERGE` され、消えたグループの行を消さない（`01-inventory.md` の 11.）。

### 3.6 PRC_MRT_BRANCH_KPI（単独）

- **目的**: 店ごとの貸出件数・貸出残高・延滞件数・延滞率・当月新規実行額・月末預金残高を集計する（見出し `plsql/prc_mrt_branch_kpi.sql:8-13`）。
- **呼び出し元**: ジョブ `M03_050`（店別KPI）→ `run_plsql.sh PRC_MRT_BRANCH_KPI` → `PRC_MRT_BRANCH_KPI('M03_050')`（`jobnet/CDWH_MONTH_END.txt:111-123`、`shell/run_plsql.sh:33,49,56`）。
- **引数と戻り値**: `p_job_id`（`VARCHAR2`、IN）。扱いは 3.2 と同じ（`:3,28`）。
- **処理の流れ**:
  1. 3.1 の手順 1〜3（`:28-30`）。
  2. `v_next_month` に翌月の月初日を入れる（`:31`）。
  3. `MRT_BRANCH_KPI_M` の対象月の行を消す（`:36-37`）。
  4. `DWH_DEPOSIT_BALANCE`（預金残高日次）の、`BASE_DATE`（基準日）が対象月の中にある行のうち、いちばん遅い基準日を `v_dep_date` に入れる（`:40-44`）。行が無ければ `MAX` は NULL を返し、エラーにならない【事実】。
  5. `DWH_LOAN_MONTH_END` の対象月の行数を `v_in_cnt` に入れる（`:47-50`）。
  6. `WITH` 句 `loan`（`:69-78`）: `DWH_LOAN_MONTH_END` の対象月の行を `BRANCH_CD` でまとめ、行数、`PRINCIPAL_BAL` の合計、`DELINQ_CLASS <> '0'` の行数を出す。1 行 = 1 店。
  7. `WITH` 句 `new_loan`（`:79-87`）: `DWH_LOAN_CONTRACT` の、`CONTRACT_DATE`（契約日）が対象月の中にある行を `BRANCH_CD` でまとめ、`CONTRACT_AMT` を合計する。1 行 = 1 店。契約状態（`STATUS_CD`。`ddl/04_dwh.sql:150` に 99:取消 がある）では絞らない【事実】。
  8. `WITH` 句 `deposit`（`:88-95`）: `DWH_DEPOSIT_BALANCE` の `BASE_DATE = v_dep_date` の行を `BRANCH_CD` でまとめ、`BALANCE`（残高（円））を合計する。1 行 = 1 店。`v_dep_date` が NULL なら、条件が真にならず 0 行になる【事実】。
  9. `WITH` 句 `merged`（`:96-108`）: `loan` と `new_loan` を店番で完全外部結合し、その結果と `deposit` を、`COALESCE(loan の店番, new_loan の店番)` と等しい店番で完全外部結合する。3 つのどれかにある店が 1 行ずつになる。無い側の値は `NVL` で 0 にする（`:98-102`）。
  10. `merged` の行ごとに延滞率を計算して `MRT_BRANCH_KPI_M` に登録する（`:55-68,109-121`）。並び順の指定は無い。項目は `40-dataflow.md` の 2.5。
  11. 3.1 の手順 8〜10（`:123-126`）。例外部は 3.1 の手順 11（`:127-131`）。
- **業務の規則**:
  - 月末営業日（`v_dep_date`）: 対象月の預金残高があるいちばん遅い日（コメント `:39`、更新履歴「預金残高を月末営業日の残高に統一」`:16`）。月末営業日の預金残高が入っていなくても、それより前の日の残高があればその日を使う。対象月の預金残高が 1 行も無ければ、全店の預金残高が 0 になる。どちらもエラーにはならず正常終了する【事実】。5. の #8。
  - 延滞件数: 月末の `DELINQ_CLASS <> '0'` の貸出の数（`:74`）。3.2 の件数と同じ条件である。
  - 延滞率（`:114`。列のコメント「延滞率（%、件数ベース）」`ddl/05_mrt.sql:224`）:
    1. 貸出件数が 0 なら `NULLIF` で NULL にし、割り算の結果を NULL にする。
    2. 延滞件数 ÷ 貸出件数 × 100 を、小数点以下 4 桁に四捨五入（`ROUND(..., 4)`）。
    3. 1 で NULL になったときは `NVL` で 0 にする。
  - 当月新規実行額: 契約日が対象月の中にある契約の契約金額の合計（コメント「当月に契約した貸出の契約金額」`:80`）。契約の最新状態の店番でまとめる。取消の契約も入り、月末残高に無い契約も入る。契約金額が NULL の契約は入らない【事実】。`PRC_MRT_LOAN_PORTFOLIO_M` の当月新規実行額（月末残高の当月新規実行フラグで選ぶ）とは決め方が違う。5. の #6。
  - 店の行は、貸出・新規実行・預金のどれか 1 つでもある店に作る。預金だけの店は貸出件数・残高・延滞件数・延滞率・新規実行額が 0 の行になる【事実】（`:98-102,114`）。
- **トランザクション**: 3.1 のとおり（`:125`、`:129`）。
- **エラーのときの動き**: 3.1 のとおり。主キー（`BASE_MONTH, BRANCH_CD`。`ddl/05_mrt.sql:216`）: `loan`・`new_loan`・`deposit` がどれも店番で 1 行にまとめてあり、店番の列はどれも `NOT NULL`（`ddl/04_dwh.sql:117,409,505`）なので、`merged` の店番は NULL にならず重複もしない【事実】。
- **再実行**: 3.1 のとおり。別の日に流し直すと、`DWH_LOAN_CONTRACT` はその日の状態で読むので、後から登録された契約（契約日が対象月のもの）や店番の変わった契約で、当月新規実行額が変わることがある【推測】（契約は日次で `MERGE` される。`01-inventory.md` の 6.）。`DWH_DEPOSIT_BALANCE` は 60 日で消される（`ddl/04_dwh.sql:423`、`plsql/00_param.sql:29`）。対象月の残高が消された後に流し直すと、預金残高が 0 になる【推測】（消すのは別のまとまり（2.）の処理で、ここでは確かめていない）。

## 4. 確認した点

| 項目 | 結果 |
|---|---|
| トランザクション | 5 本とも確定は `INSERT` の後の `COMMIT` 1 回（`plsql/prc_mrt_delinq_summary_m.sql:113`、`plsql/prc_mrt_loan_portfolio_m.sql:84`、`plsql/prc_mrt_industry_exposure.sql:77`、`plsql/prc_mrt_large_exposure.sql:102`、`plsql/prc_mrt_branch_kpi.sql:125`）。`SAVEPOINT` 無し。`PRAGMA AUTONOMOUS_TRANSACTION` は 5 本には無く、呼ぶ `START_RUN`・`END_RUN`・`FAIL_RUN`・`LOG_ERROR` にある（`plsql/pkg_ctl_common.sql:120,151,173,205`）。確定を呼び出し元に任せている所は無い（正常なら `run_plsql.sh` の `EXIT 0` の時点で未確定の変更は無い） |
| 例外 | 5 本とも `WHEN OTHERS` → `ROLLBACK` → `FAIL_RUN` → `RAISE` で上げ直す（3.1 の手順 11）。握りつぶしは無い。例外部の無い `SELECT INTO` は `COUNT(*)`（行が無くても 1 行）と `MAX`（同）だけで、`NO_DATA_FOUND` は起きない（`plsql/prc_mrt_branch_kpi.sql:40-44` ほか）。`GET_PARAM` の `NO_DATA_FOUND`（`plsql/pkg_ctl_common.sql:24`）は本体の `WHEN OTHERS` で受ける。`RAISE_APPLICATION_ERROR` は 5 本には無い（呼ぶ `GET_PROC_DATE`・`GET_PROC_MONTH` に -20001。`plsql/pkg_ctl_common.sql:77,93`）。明示カーソル無し。入れ子のブロック無し |
| 状態 | パッケージ変数無し。呼ぶ `PKG_CTL_COMMON` はセッションの中で `g_run_id`・`g_program_id` を持つ（`plsql/pkg_ctl_common.sql:61-62,123-124,134`）。1 回の `sqlplus` で 1 本だけ呼ぶので（`shell/run_plsql.sh:69-71`）、前の実行の値は残らない |
| 再帰 | 無し |
| 同じ形のかたまり | 5 本の骨組みを型（`PRC_MRT_DELINQ_SUMMARY_M`）と照らした（3.1 の「かたまりの一覧」）。方法: 5 ファイルで `START_RUN`・`GET_PROC_DATE`・`GET_PROC_MONTH`・`DELETE FROM`・`SELECT COUNT(*)`・`INSERT INTO`・`SQL%ROWCOUNT`・`COMMIT`・`END_RUN`・`EXCEPTION`・`ROLLBACK`・`FAIL_RUN`・`RAISE` の行を `grep -n` で抜き出し、5 本とも 1 回ずつあることを数え、行を読んで順と中身を確かめた。照らした数 5。違いは前処理の 3 か所（3.1 の表）。どれもコメントと食い違わない。`INSERT` の列の並びと値の並びは 5 本とも 1 つずつ対にして照らし、順が合っていた（`40-dataflow.md` の 2.1〜2.5）。宣言した変数で値を入れていないもの、入れて使っていないものは無い。ループは無い |
| 動的 SQL | 無し |
| 暗黙の動作 | 日付と文字の暗黙の変換は無い（日付はどれも `DATE` 型の変数・列どうしで比べる）。`TO_NUMBER(GET_PARAM(...))` は書式を指定していないので、小数点や桁区切りの文字を含む値の読み方は NLS の設定（`NLS_NUMERIC_CHARACTERS`）による【不明】（初期値 `180000000000` は数字だけ。`plsql/00_param.sql:21`）。NULL: `SUM` の NULL 飛ばし（3.3 の平均金利）、`NVL`・`COALESCE`・`NULLIF` の位置は 3.2〜3.6 に書いた。`SYSDATE` は使わず、日付は `CTL_PROC_DATE` から取る。`UPD_TS` だけ `SYSTIMESTAMP` |
| 計算 | 丸めは 3 か所: 平均金利 `ROUND(..., 5)`（`plsql/prc_mrt_loan_portfolio_m.sql:67-68`）、比率 `ROUND(..., 4)`（`plsql/prc_mrt_large_exposure.sql:93`）、延滞率 `ROUND(..., 4)`（`plsql/prc_mrt_branch_kpi.sql:114`）。どれも割り算の後に 1 回だけ丸める。桁: 平均金利は `NUMBER(7,5)`（整数部 2 桁）で入力の `RATE` も `NUMBER(7,5)`（`ddl/04_dwh.sql:511`）なので、加重平均が入力の範囲を超えることは無い。比率 `NUMBER(7,4)` は 3.5 のとおり 1000% 以上で桁あふれ。延滞率 `NUMBER(7,4)` は 100 以下にしかならない。金額は合計を `NUMBER(15)` に入れる（入力の各行も `NUMBER(15)`）。合計が 15 桁を超えれば桁あふれのエラーになる【事実】。件数は `NUMBER(9)`（大口与信の構成先数だけ `NUMBER(5)`） |
| 問い合わせの書き方 | `WITH` 句: `month_end`・`movement`（3.2）、`grt`・`grp`（3.5）、`loan`・`new_loan`・`deposit`・`merged`（3.6）を節ごとに書いた。完全外部結合 2 か所（3.2、3.6）。`UNION` 無し。`CONNECT BY` 無し。通らない処理・コメントにされた処理は無い |
| 性能と排他 | `BULK COLLECT`・`FORALL`・カーソルループ無し。どれも 1 文の `INSERT ... SELECT`。`FOR UPDATE`・`LOCK TABLE` 無し。`DWH_LOAN_MONTH_END`・`DWH_COLLATERAL_ALLOC` は月の、`DWH_DEPOSIT_BALANCE` は日のパーティションで、`BASE_MONTH`・`BASE_DATE` の条件で絞る（`ddl/04_dwh.sql:420,522,558`）。`DWH_DELINQ_HISTORY` は開始日・解消日の範囲の `OR` で絞り、索引は主キー（`LOAN_NO, DELINQ_START_DATE`）だけ（`ddl/04_dwh.sql:327`）なので、全件を読むと考えられる【推測】。`DWH_LOAN_CONTRACT` の契約日にも索引が無い（`ddl/04_dwh.sql:136-137`）。5 本は同時に動く可能性があるが、書く表がそれぞれ別なので、互いに行を取り合うことは無い【事実】（`jobnet/CDWH_MONTH_END.txt:50-124` に `ar=` が無い） |
| 権限と外とのやり取り | `AUTHID` の指定無し。製品の標準の動きとして定義者権限で動くと考えられる【推測】。実行権限は `CDWH_BATCH` に付与（`plsql/99_grant_exec.sql:41-42,45-47`）。`run_plsql.sh` は `CURRENT_SCHEMA = CDWH` にしてから呼ぶ（`shell/run_plsql.sh:68`）。DB リンク・`UTL_FILE`・`DBMS_SCHEDULER` などは 5 本に無い（ログファイルへの追記は `LOG_ERROR` の `UTL_FILE`。`DIR_CDWH_LOG` = `/cdwh/log`、追記 `'a'`。`plsql/pkg_ctl_common.sql:241`、`ddl/00_directory.sql:12`）。トリガー・シノニム・マテリアライズドビュー・一時テーブルは、読み書きする表に無い（`01-inventory.md` の 11. の照合）。出力の 5 表は分析ロールに `SELECT` 付与（`ddl/08_grant.sql:19-20,22-24`） |
| 起動シェル | `run_plsql.sh`。1 番目の引数にジョブ ID（環境変数 `JOB_ID`、無ければ `'MANUAL'`）を渡す（`shell/run_plsql.sh:33,49,56`）。終了コードは 0 / 8 / 12（3.1 のエラーの表）。接続の利用者とパスワードが平文で書かれている（`shell/run_plsql.sh:24`。値は写さない） |
| ジョブ（JP1） | `JN_M03_MRT_MONTHLY`（月次集計）の 5 ジョブ。`jd=cod; wth=0; tho=4;` で、0 が正常、1〜4 が警告、5 以上が異常（`jobnet/CDWH_MONTH_END.txt:68-70` ほか、`jp1-unit-definition.md` の「終了コードの判定」）。シェルは 1〜4 を返さない。`etm=120`、`abr=` 無し（リトライ指定なし）。5 ジョブの間に `ar=` が無く、同時に動く可能性がある。先行は `JN_M01_MONTH_START`（月次開始（月末残高・保全））（`jobnet/CDWH_MONTH_END.txt:12`）。異常のときは `R_JN_M03_MRT_MONTHLY`（異常通知）が動くと考えられる【推測】（`ty=rj` は参考資料に無い。`jobnet/CDWH_MONTH_END.txt:14,133-140`、`01-inventory.md` の 2.） |

## 5. 人の判断が要る所

| # | 種類 | 内容 | 根拠 | 確かめる相手・資料 |
|---:|---|---|---|---|
| 1 | 不具合の可能性 | `PRC_MRT_LARGE_EXPOSURE` は、履歴の表 `DWH_CREDIT_GROUP`（与信グループ（履歴））を `CUST_NO` だけで結合し、有効期間（`EFF_FROM`・`EFF_TO`）を見ていない。抜けた構成先の貸出も数え、同じグループ・同じ顧客の履歴が 2 行以上あると、その顧客の貸出残高・保証額が重ねて合計される（構成先数は重ならない）。エラーにはならず、重なった値が `MRT_LARGE_EXPOSURE_M` の貸出残高・保証額・与信額・比率に入り、`PRC_RPT_LARGE_EXPOSURE`（大口信用供与等作成（当局向け））が読む | `plsql/prc_mrt_large_exposure.sql:79-81`、`ddl/04_dwh.sql:91-92,99,102,106` | 業務の担当（当局報告）、`DWH_CREDIT_GROUP` を作る `PRC_DWH_CREDIT_GROUP` の担当（同じ顧客の履歴が何行できるか） |
| 2 | 不具合の可能性 | `START_RUN` が失敗すると `v_run_id` が NULL のまま進み、登録する行が 1 行以上あれば `INS_RUN_ID`（`NOT NULL`）で ORA-01400 になり異常終了する。`PKG_CTL_COMMON` の見出しは「ログが書けないことで本処理を止めない」としており、合わない。登録が 0 行なら正常終了するが、実行管理の行は残らない（5 本共通） | `plsql/prc_mrt_delinq_summary_m.sql:27,58,103`（ほかの 4 本も同じ）、`ddl/05_mrt.sql:50,79,160,186,214`、`plsql/pkg_ctl_common.sql:11-12,136-140` | 開発の担当 |
| 3 | 業務の意図 | 5 本とも、対象月の `DWH_LOAN_MONTH_END` が 0 行でも、前の行を消して 0 行を入れ、正常終了する。入力件数の検査は無い。ジョブネットの順（`JN_M01_MONTH_START` の後）では起きにくいが、手で流したときなどに集計が空のまま残る | `plsql/prc_mrt_delinq_summary_m.sql:35-42,113`（ほかの 4 本も同じ） | 業務の担当、運用担当 |
| 4 | 業務の意図 | `PRC_MRT_LOAN_PORTFOLIO_M` の残高加重平均金利は、`RATE` が NULL の貸出の元金残高を分母には入れ、分子には入れない。NULL の貸出があると平均金利が低く出る | `plsql/prc_mrt_loan_portfolio_m.sql:67-68`、`ddl/04_dwh.sql:511` | 業務の担当（経営月報） |
| 5 | 業務の意図 | `PRC_MRT_DELINQ_SUMMARY_M` は、件数・元金残高を月末残高の店・商品・延滞区分の行に、新規・解消の件数を契約の最新状態の店・商品と延滞履歴の最大延滞区分の行に入れる。同じ行の件数と新規・解消が別の貸出の集まりを指し、件数 0 で新規・解消だけの行もできる。区分の違いはコメントに書いてある（`:76`）が、店・商品を別の表から取ることは書かれていない | `plsql/prc_mrt_delinq_summary_m.sql:63-65,76-79,105-109` | 業務の担当（経営月報） |
| 6 | 業務の意図 | 「当月新規実行額（円）」が 2 つの表で決め方が違う。`MRT_LOAN_PORTFOLIO_M` は月末残高の当月新規実行フラグが `'1'` の貸出の契約金額、`MRT_BRANCH_KPI_M` は契約日が対象月の契約（取消・月末残高に無い契約を含む）の契約金額。どちらも `PRC_RPT_MGMT_MONTHLY`（経営会議月報作成）が読む（`01-inventory.md` の 4.）ので、店ごとの合計が合わないことがある | `plsql/prc_mrt_loan_portfolio_m.sql:69`、`plsql/prc_mrt_branch_kpi.sql:79-87`、`ddl/05_mrt.sql:91,225` | 業務の担当（経営月報） |
| 7 | 業務の意図 | 大口与信の集計は、自己資本比のしきい値で絞らず、与信グループに当たった全グループを登録する。どのグループにも属さない顧客（単独の大口先）は入らない。同じ顧客が複数のグループに属すと、それぞれに数える | `plsql/prc_mrt_large_exposure.sql:80-81,87-98`、`plsql/00_param.sql:22-23` | 業務の担当（当局報告）。`PRC_RPT_LARGE_EXPOSURE` の設計書（絞り込みをどこでしているか） |
| 8 | 業務の意図 | `PRC_MRT_BRANCH_KPI` の月末営業日は、対象月の預金残高があるいちばん遅い日。月末営業日の預金が入っていなければ前の日の残高を、対象月の預金が 1 行も無ければ全店 0 を、エラーにせず入れる | `plsql/prc_mrt_branch_kpi.sql:40-44,93,102` | 業務の担当、運用担当 |
| 9 | 不明 | 別の日に流し直したときの扱い。対象月は次の月末営業日まで変わらないが、5 本とも最新状態の表（`DWH_LOAN_CONTRACT`、`DWH_DELINQ_HISTORY`、`DWH_CREDIT_GROUP`、`MST_INDUSTRY`、`CTL_PARAM`）をその日の内容で読み、登録処理日も変わる。`DWH_DEPOSIT_BALANCE` は 60 日で消える。引き継ぎ資料は「同じ処理日で流し直してよい」とだけ書く | 3.2〜3.6 の「再実行」、`plsql/prc_set_proc_date.sql:84-87`、`docs/README.md:161`（引き継ぎ資料による） | 運用担当（流し直しの手順と期限） |
| 10 | 不明 | `MST_INDUSTRY`（業種コードマスタ）を作る・直す処理が入力に無い。マスタに報告用業種区分 `'999'` の業種があれば、業種が無い・当たらない貸出と同じ行にまとまる | `plsql/prc_mrt_industry_exposure.sql:19,59,72`、`plsql/00_param.sql:4-6` | マスタの管理者 |
| 11 | 不明 | 自己資本額 `CTL_PARAM`（`REPORT`／`CAPITAL_AMT`）の本番の値と更新の手順。運用ロールが更新できる。行が無い・数にできない・NULL・0 のときは異常終了する（NULL と 0 は登録するグループがあるとき） | `plsql/prc_mrt_large_exposure.sql:34,93`、`plsql/00_param.sql:21`、`ddl/08_grant.sql:44`、`ddl/05_mrt.sql:183` | 運用担当、業務の担当（当局報告） |
| 12 | 不明 | `JN_M03_MRT_MONTHLY` の 5 ジョブは同時に動き、1 つが異常でもほかは続く【推測】（`ar=` が無いため）。異常のときに動く `R_JN_M03_MRT_MONTHLY` の種類（`ty=rj`）と、当局向け報告のルートジョブネットが月末処理の終わりを待たないこと（引き継ぎ資料は、運用担当が保留にするとしている）は、JP1 の定義だけでは決まらない | `jobnet/CDWH_MONTH_END.txt:14,50-140`、`docs/README.md:136`（引き継ぎ資料による） | JP1 の運用担当 |

種類別の件数: 業務の意図 6、不明 4、不具合の可能性 2、計 12。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。単独プロシージャ 5 本を 1 組で書いた） |
