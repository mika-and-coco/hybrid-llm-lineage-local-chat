# CDWH データフロー

> もとにした文書: `01-inventory.md`、`packages/<まとまり>/40-dataflow.md` の 15 本。パッケージをまたぐつなぎ目はソースで確かめた。個別の設計書を作らなかった処理（シェルに直接書かれた SQL）はシェルを読んで書いた。SQL*Loader の制御ファイル 11 本は渡されていないので、受信ファイルから STG_ の 11 表までは【不明】である。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> モード: マルチ（データフローだけ）。棚卸しの 7 節の最終的な出力 9 に、【不明】22 と入口への書き戻し 2 を加えると 33 で、10 を超えるため（`rules-mode.md`）。出力を 8 つの組に分けてサブエージェントに書かせ、1・2・4・5 節と組み立て、番号の付け替えは自分で行った。
> 人の判断が要る所の番号（B・U・D）は `overall/99-open-issues.md` の番号である。

## 1. 全体のデータの流れ

```mermaid
flowchart LR
  subgraph 入口
    FCIF[/"cif_*.dat 3 本<br/>顧客管理"/]
    FLN[/"ln_*.dat 6 本<br/>融資システム"/]
    FACC[/"acc_*.dat 2 本<br/>勘定系"/]
    FSIN[/"sin_rating.csv<br/>審査システム"/]
    MST[("MST_ 10 表・CTL_PARAM<br/>マスタ・パラメータ")]
    CAL[("MST_CALENDAR<br/>カレンダー")]
  end
  D01["D01_010<br/>PRC_SET_PROC_DATE"]
  PD[("CTL_PROC_DATE<br/>処理日付管理")]
  LD["D02〜D04_020<br/>load_*.sh（SQL*Loader）"]
  LS["M02_020<br/>load_sin.sh → PRC_STG_SIN_RATING_LOAD"]
  STG[("STG_ 12 表<br/>取込")]
  DWH1["D05〜D07<br/>顧客・貸出・預金の統合"]
  DWHT[("DWH_CUSTOMER・DWH_LOAN_CONTRACT<br/>DWH_LOAN_BALANCE_DAILY ほか")]
  DLQ["D08<br/>PKG_DELINQ_CALC・PRC_DELINQ_HISTORY"]
  DLQT[("DWH_DELINQUENCY_DAILY<br/>DWH_DELINQ_HISTORY")]
  MD["D09<br/>日次集計（MRT）"]
  MDT[("MRT_ 日次 4 表")]
  RD["D10_010・020<br/>日次帳票"]
  RDT[("RPT_DELINQ_DAILY_LIST<br/>RPT_COLLECTION_NOTICE")]
  ME["M01<br/>PRC_LOAN_MONTH_END・PRC_COLLATERAL_ALLOC"]
  MET[("DWH_LOAN_MONTH_END<br/>DWH_COLLATERAL_ALLOC")]
  RT["M02_040〜060<br/>債務者区分・引当基礎・区分遷移"]
  RTT[("DWH_OBLIGOR_RATING<br/>MRT_PROVISION_BASE_M ほか")]
  MM["M03<br/>月次集計（MRT）"]
  MMT[("MRT_ 月次 5 表")]
  RR["M04_010〜050・M05_010<br/>当局向け報告・経営月報"]
  RRT[("RPT_ 月次 6 表")]
  EX["D10_030・M04_060・M05_020<br/>PKG_FILE_EXPORT.RUN"]
  OUT[/"送信ファイル 8 本<br/>（HULFT で外へ）"/]
  SHR[/"延滞先一覧_処理日.csv<br/>共有フォルダ"/]
  CAL --> D01 --> PD
  FCIF --> LD
  FLN --> LD
  FACC --> LD
  LD --> STG
  FSIN --> LS --> STG
  STG --> DWH1 --> DWHT
  DWHT --> DLQ --> DLQT
  DLQT --> MD
  DWHT --> MD --> MDT
  MDT --> RD
  DLQT --> RD
  DWHT --> RD --> RDT
  DWHT --> ME
  DLQT --> ME --> MET
  STG --> RT
  MET --> RT --> RTT
  MET --> MM
  DLQT --> MM
  RTT --> MM --> MMT
  RTT --> RR
  MMT --> RR --> RRT
  RDT --> EX
  RRT --> EX
  EX --> OUT
  EX --> SHR
  MST --> DWH1
  MST --> RT
  MST --> RR
  PD --> DWH1
```

- 処理の中の日付は、どのプログラムも `CTL_PROC_DATE`（処理日付管理）の処理日（`PROC_DATE`）と対象月（`PROC_MONTH`）から取る【事実】（棚卸しの 2.3。`PKG_CTL_COMMON.GET_PROC_DATE`・`GET_PROC_MONTH`、シェルの `get_proc_date`）。図では `CTL_PROC_DATE` からの矢印を 1 本だけ描いた。
- `PKG_CTL_COMMON`（実行管理共通）への呼び出しと、実行の記録（`CTL_JOB_RUN`）・エラーログ（`CTL_ERROR_LOG`）は図から省いた（2.4 と 3.34・3.35）。
- 月次（`M01`〜`M05`）は、日次の最後の `D11_010`（月末判定）が月末営業日に `CDWH_MONTH_END` を登録して動く。`CDWH_MONTH_RPT`（`M02`・`M04`・`M05`）は第 3 運用日と考えられる日に動く（`sd=1,*3` の読み方は【不明】。棚卸しの 2.3）。

## 2. 入口と出口の一覧

### 2.1 入口（サブシステムが受け取るもの）

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / システムの値） | 誰が用意するか | レイアウトの資料 |
|---|---|---|---|---|
| `cif_customer.dat`、`cif_address.dat`、`cif_group.dat` | 顧客ファイル【推測】 | ファイル（`/cdwh/recv/cif/`、HULFT `CDWHR01`〜`03`） | 顧客管理（`cif-bat01`）。HULFT の集信 | 無し（SQL*Loader の制御ファイルも渡されていない） |
| `ln_contract.dat`、`ln_balance.dat`、`ln_repay_sched.dat`、`ln_repay_result.dat`、`ln_collateral.dat`、`ln_guarantee.dat` | 融資ファイル【推測】 | ファイル（`/cdwh/recv/loan/`、`CDWHR04`〜`09`。`ln_repay_result` だけ追記 `TRANSMODE=MOD`） | 融資システム（`loan-bat01`） | 無し |
| `acc_balance.dat`、`acc_txn.dat` | 勘定系ファイル【推測】 | ファイル（`/cdwh/recv/acc/`、`CDWHR10`・`11`） | 勘定系（`core-gw01`） | 無し |
| `sin_rating.csv` | 自己査定結果【推測】 | ファイル（`/cdwh/recv/sin/`、`CDWHR12`。シフト JIS、見出しつき CSV） | 審査システム（`sin-app01`） | 無し（外部表 `STG_SIN_RATING_EXT` の定義に列がある。`ddl/03_stg.sql:303-327`） |
| 受信完了フラグ `*.end` 12 本 | 受信完了フラグ【推測】 | ファイル | HULFT の集信後ジョブ（`touch`。`data/hulft/hulft_job.prm:5-87`） | — |
| `MST_PRODUCT`、`MST_INDUSTRY`、`MST_DELINQ_CLASS`、`MST_OBLIGOR_CLASS`、`MST_PROVISION_RATE`、`MST_CALENDAR`、`MST_CODE`、`MST_REPORT_ITEM`、`MST_COLLATERAL_TYPE`、`MST_BRANCH` | マスタ 10 表（論理名は棚卸しの一覧） | テーブル | 主管部署が画面で保守（引き継ぎ資料。`docs/README.md:35`）。初期値は `plsql/00_param.sql` | — |
| `CTL_PARAM` | パラメータ | テーブル | 初期値は `plsql/00_param.sql`。運用ロールに `INSERT`・`UPDATE` がある（`ddl/08_grant.sql:44`） | — |
| `p_job_id`（各プログラムの 1 番目の引数） | ジョブ ID（引数） | 引数（ジョブの `env=JOB_ID=<ジョブ名>` → `run_plsql.sh` → PL/SQL） | JP1 のジョブ定義（全体では固定値） | — |
| `p_arg`（`PKG_FILE_RECV_CHECK.RUN`・`PKG_FILE_EXPORT.RUN` の 2 番目の引数）、`PRC_SET_PROC_DATE` の `p_mode` | 種類（引数） | 引数（ジョブの `prm=` の 2 語目。`day_start.sh` は定数 `NEXT`） | JP1 のジョブ定義・シェル（全体では固定値） | — |
| `SYSDATE`・`SYSTIMESTAMP`・シーケンス `SEQ_CTL_RUN_ID`・`SEQ_CTL_LOG_ID`、シェルの `date` | システムの値 | システムの値 | DB・OS | — |

### 2.2 最終的な出力（【不明】と、入口への書き戻しを含む）

最終的な出力 9、【不明】 22、入口への書き戻し 2。

| # | 名前 | 論理名 | 種類 | 作るジョブとサブプログラム | 項目数 | 渡す先 | レイアウトの資料 |
|---:|---|---|---|---|---:|---|---|
| 3.1 | `delinq_daily_list_<処理日>.csv` | 延滞先日報ファイル【推測】 | ファイル（`/cdwh/send`） | `D10_030` `PKG_FILE_EXPORT.RUN` → `write_delinq_daily` | 13 / 13 | HULFT `CDWHS01` → 営業店システム | 無し（見出し行がソースにある） |
| 3.2 | `延滞先一覧_<処理日>.csv` | 延滞先一覧【推測】 | ファイル（共有フォルダ `/mnt/share/eigyo/cdwh`） | `D10_030` `PKG_FILE_EXPORT.RUN` → `write_delinq_daily` | 13 / 13 | 営業推進部（コメント） | 無し |
| 3.3 | `collection_notice_<処理日>.csv` | 督促リストファイル【推測】 | ファイル（`/cdwh/send`） | `D10_030` `PKG_FILE_EXPORT.RUN` → `write_collection` | 13 / 13 | HULFT `CDWHS02` → 営業店システム | 無し |
| 3.4 | `risk_loan_<対象月>.csv` | リスク管理債権ファイル【推測】 | ファイル（`/cdwh/send`） | `M04_060` `PKG_FILE_EXPORT.RUN` → `write_risk_loan` | 8 / 8 | HULFT `CDWHS03` → 当局報告システム | 無し |
| 3.5 | `self_assess_<対象月>.csv` | 自己査定集計ファイル【推測】 | ファイル（`/cdwh/send`） | `M04_060` `PKG_FILE_EXPORT.RUN` → `write_self_assess` | 7 / 7 | HULFT `CDWHS04` → 当局報告システム | 無し |
| 3.6 | `large_exposure_<対象月>.csv` | 大口信用供与等ファイル【推測】 | ファイル（`/cdwh/send`） | `M04_060` `PKG_FILE_EXPORT.RUN` → `write_large_exposure` | 7 / 7 | HULFT `CDWHS05` → 当局報告システム | 無し |
| 3.7 | `industry_loan_<対象月>.csv` | 業種別貸出金ファイル【推測】 | ファイル（`/cdwh/send`） | `M04_060` `PKG_FILE_EXPORT.RUN` → `write_industry_loan` | 5 / 5 | HULFT `CDWHS06` → 当局報告システム | 無し |
| 3.8 | `provision_<対象月>.csv` | 引当金算定基礎ファイル【推測】 | ファイル（`/cdwh/send`） | `M04_060` `PKG_FILE_EXPORT.RUN` → `write_provision` | 6 / 6 | HULFT `CDWHS07` → リスク管理システム | 無し |
| 3.9 | `mgmt_monthly_<対象月>.csv` | 経営会議月報ファイル【推測】 | ファイル（`/cdwh/send`） | `M05_020` `PKG_FILE_EXPORT.RUN` → `write_mgmt_monthly` | 6 / 6 | HULFT `CDWHS08` → 経営管理システム | 無し |
| 3.10 | `DWH_CUSTOMER` | 顧客（履歴） | テーブル（【不明】） | `D05_010` `PKG_DWH_CUSTOMER.RUN` | 20 / 20 | 中の 5 本、照会用ビュー `V_CUSTOMER_MASKED` | — |
| 3.11 | `DWH_CUSTOMER_CONTACT` | 顧客連絡先 | テーブル（【不明】） | `D05_020` `PRC_DWH_CUSTOMER_CONTACT` | 14 / 14 | 中の 3 本、`V_CUSTOMER_MASKED`、`PUBLIC` | — |
| 3.12 | `DWH_LOAN_CONTRACT` | 貸出契約 | テーブル（【不明】） | `D06_010` `PKG_DWH_LOAN_CONTRACT.RUN` | 17 / 17 | 中の 7 本、`V_LOAN_CURRENT` | — |
| 3.13 | `DWH_LOAN_BALANCE_DAILY` | 貸出残高日次 | テーブル（【不明】） | `D06_020` `PRC_DWH_LOAN_BALANCE` | 10 / 10 | 中の 4 本、`V_LOAN_CURRENT` | — |
| 3.14 | `DWH_DELINQUENCY_DAILY` | 延滞状況日次 | テーブル（【不明】） | `D08_010` `PKG_DELINQ_CALC.RUN` | 16 / 16 | 中の 6 本、`V_DELINQ_CURRENT` | — |
| 3.15 | `DWH_DEPOSIT_TXN` | 入出金明細 | テーブル（【不明】） | `D07_020` `PRC_DWH_DEPOSIT_TXN` | 13 / 13 | 入力の中に無し | — |
| 3.16 | `MRT_DELINQ_SUMMARY_D` | 延滞集計日次 | テーブル（【不明】） | `D09_010` `PRC_MRT_DELINQ_SUMMARY_D` | 12 / 12 | 分析ロール | — |
| 3.17 | `MRT_DELINQ_SUMMARY_M` | 延滞集計月次 | テーブル（【不明】） | `M03_010` `PRC_MRT_DELINQ_SUMMARY_M` | 12 / 12 | `M05_010`、分析ロール | — |
| 3.18 | `MRT_LOAN_PORTFOLIO_M` | 貸出ポートフォリオ月次 | テーブル（【不明】） | `M03_020` `PRC_MRT_LOAN_PORTFOLIO_M` | 12 / 12 | `M05_010`、分析ロール | — |
| 3.19 | `MRT_OBLIGOR_MIGRATION_M` | 債務者区分遷移 | テーブル（【不明】） | `M02_060` `PRC_MRT_OBLIGOR_MIGRATION` | 9 / 9 | 分析ロール | — |
| 3.20 | `MRT_INDUSTRY_EXPOSURE_M` | 業種別与信月次 | テーブル（【不明】） | `M03_030` `PRC_MRT_INDUSTRY_EXPOSURE` | 10 / 10 | `M04_040`、分析ロール | — |
| 3.21 | `MRT_LARGE_EXPOSURE_M` | 大口与信月次 | テーブル（【不明】） | `M03_040` `PRC_MRT_LARGE_EXPOSURE` | 11 / 11 | `M04_030`、分析ロール | — |
| 3.22 | `MRT_BRANCH_KPI_M` | 店別KPI月次 | テーブル（【不明】） | `M03_050` `PRC_MRT_BRANCH_KPI` | 12 / 12 | `M05_010`、分析ロール | — |
| 3.23 | `MRT_CUSTOMER_MSK` | 分析用顧客（マスク済み） | テーブル（【不明】） | `D09_040` `PRC_MRT_ANALYTICS_MASK` | 14 / 14 | 分析ロール | — |
| 3.24 | `RPT_DELINQ_DAILY_LIST` | 延滞先日報 | テーブル（【不明】） | `D10_010` `PRC_RPT_DELINQ_DAILY_LIST` | 17 / 17 | `D10_030`、帳票ロール | — |
| 3.25 | `RPT_COLLECTION_NOTICE` | 督促リスト | テーブル（【不明】） | `D10_020` `PRC_RPT_COLLECTION_NOTICE` | 17 / 17 | `D10_030`、帳票ロール | — |
| 3.26 | `RPT_RISK_LOAN_M` | リスク管理債権（当局向け） | テーブル（【不明】） | `M04_010` `PKG_RPT_RISK_LOAN.RUN` | 12 / 12 | `M04_060`、`M05_010`、帳票ロール | — |
| 3.27 | `RPT_SELF_ASSESS_M` | 自己査定集計（当局向け） | テーブル（【不明】） | `M04_020` `PRC_RPT_SELF_ASSESS` | 11 / 11 | `M04_060`、帳票ロール | — |
| 3.28 | `RPT_LARGE_EXPOSURE_M` | 大口信用供与等（当局向け） | テーブル（【不明】） | `M04_030` `PRC_RPT_LARGE_EXPOSURE` | 11 / 11 | `M04_060`、帳票ロール | — |
| 3.29 | `RPT_PROVISION_M` | 引当金算定基礎 | テーブル（【不明】） | `M04_050` `PRC_RPT_PROVISION` | 10 / 10 | `M04_060`、帳票ロール | — |
| 3.30 | `RPT_INDUSTRY_LOAN_M` | 業種別貸出金（当局向け） | テーブル（【不明】） | `M04_040` `PRC_RPT_INDUSTRY_LOAN` | 9 / 9 | `M04_060`、帳票ロール | — |
| 3.31 | `RPT_MGMT_MONTHLY` | 経営会議月報 | テーブル（【不明】） | `M05_010` `PRC_RPT_MGMT_MONTHLY` | 10 / 10 | `M05_020`、次の月以降の自分、帳票ロール | — |
| 3.32 | 受信ファイル 11 本（`/cdwh/recv/{cif,loan,acc}/*.dat`） | 受信ファイル【推測】 | ファイル（入口への書き戻し） | `D11_030` `archive_recv.sh` | —（圧縮して移し、元を削除するだけ） | `/cdwh/archive/<処理日>/`（31 日を超えると削除） | — |
| 3.33 | 受信完了フラグ 12 本（`*.end`） | 受信完了フラグ【推測】 | ファイル（入口への書き戻し） | `D11_030` `archive_recv.sh`（cif・loan・acc）、`M02_020` `load_sin.sh`（sin） | —（削除だけ） | — | — |

項目数の計: 最終的な出力 9 本で 78、【不明】の 22 表で 279、計 357 項目（値を入れる項目と定義の全項目は、どの出力も同じ）。入口までたどれなかった項目は 0。ただし、受信ファイルから STG_ の表までの取り込み（SQL*Loader の制御ファイルが渡されていない）を通る 232 項目（最終的な出力 66、【不明】の表 166）は、受信ファイルの何項目めか、取り込みで編集があるかが【不明】である（5 節）。

### 2.3 中間のデータ

| 名前 | 作る処理 | 読む処理 |
|---|---|---|
| `CTL_PROC_DATE`（処理日付管理） | `D01_010` `PRC_SET_PROC_DATE` | 全プログラム（`PKG_CTL_COMMON.GET_PROC_DATE`・`GET_PROC_MONTH`）、全シェル（`get_proc_date`・`get_proc_month`）、`month_check.sh`、ビュー 2 本 |
| `STG_CIF_CUSTOMER`・`STG_CIF_ADDRESS`・`STG_CIF_GROUP` | `D02_020` `load_cif.sh`（SQL*Loader。制御ファイルは渡されていない） | `D02_030` `PKG_FILE_RECV_CHECK`、`D05_010` `PKG_DWH_CUSTOMER`、`D05_020` `PRC_DWH_CUSTOMER_CONTACT`、`D05_030` `PRC_DWH_CREDIT_GROUP` |
| `STG_LN_CONTRACT`・`STG_LN_BALANCE`・`STG_LN_REPAY_SCHED`・`STG_LN_REPAY_RESULT`・`STG_LN_COLLATERAL`・`STG_LN_GUARANTEE` | `D03_020` `load_loan.sh`（SQL*Loader） | `D03_030` `PKG_FILE_RECV_CHECK`、`D06_010`〜`060` |
| `STG_ACC_BALANCE`・`STG_ACC_TXN` | `D04_020` `load_acc.sh`（SQL*Loader。`acc_balance` はダイレクト・パス） | `D04_030` `PKG_FILE_RECV_CHECK`、`D07_010`・`020` |
| `STG_SIN_RATING`（自己査定結果） | `M02_020` `PRC_STG_SIN_RATING_LOAD`（外部表 `STG_SIN_RATING_EXT` から） | `M02_030` `PKG_FILE_RECV_CHECK`、`M02_040` `PKG_OBLIGOR_RATING` |
| `DWH_CREDIT_GROUP`（与信グループ） | `D05_030` `PRC_DWH_CREDIT_GROUP` | `M03_040` `PRC_MRT_LARGE_EXPOSURE`、`M04_030` `PRC_RPT_LARGE_EXPOSURE` |
| `DWH_REPAY_RESULT`（返済実績） | `D06_030` `PRC_DWH_REPAY_RESULT` | `D06_040` `PRC_DWH_REPAY_SCHEDULE`、`D09_030` `PRC_MRT_COLLECTION_LIST` |
| `DWH_REPAY_SCHEDULE`（返済予定） | `D06_040` `PRC_DWH_REPAY_SCHEDULE` | `D08_010` `PKG_DELINQ_CALC` |
| `DWH_COLLATERAL`（担保）・`DWH_GUARANTEE`（保証） | `D06_050` `PRC_DWH_COLLATERAL`・`D06_060` `PRC_DWH_GUARANTEE` | `M01_020` `PRC_COLLATERAL_ALLOC` |
| `DWH_LOAN_BALANCE_WK`（貸出残高の作業表） | `D06_020` `PRC_DWH_LOAN_BALANCE` | 同（パーティション交換の相手） |
| `DWH_DEPOSIT_BALANCE`（預金残高） | `D07_010` `PRC_DWH_DEPOSIT_BALANCE` | `D09_020` `PRC_MRT_CUSTOMER_EXPOSURE`、`D09_030` `PRC_MRT_COLLECTION_LIST`、`M03_050` `PRC_MRT_BRANCH_KPI` |
| `DWH_DELINQ_HISTORY`（延滞履歴） | `D08_020` `PRC_DELINQ_HISTORY` | `M03_010` `PRC_MRT_DELINQ_SUMMARY_M` |
| `DWH_LOAN_MONTH_END`（貸出月末残高） | `M01_010` `PRC_LOAN_MONTH_END` | `M01_020`、`M02_040`・`050`・`060`、`M03_010`〜`050`、`M04_010` |
| `DWH_COLLATERAL_ALLOC`（保全配分） | `M01_020` `PRC_COLLATERAL_ALLOC` | `M02_050` `PKG_MRT_PROVISION_BASE`、`M03_040` `PRC_MRT_LARGE_EXPOSURE` |
| `DWH_OBLIGOR_RATING`（債務者区分） | `M02_040` `PKG_OBLIGOR_RATING` | 同（前月分）、`M02_050`、`M02_060`、`M04_010` `PKG_RPT_RISK_LOAN`、`D09_040` `PRC_MRT_ANALYTICS_MASK` |
| `DWH_CUST_KEY_MAP`（顧客キー対応） | `D09_040` `PRC_MRT_ANALYTICS_MASK`（無い顧客だけ足す） | 同 |
| `MRT_PROVISION_BASE_M`（引当基礎） | `M02_050` `PKG_MRT_PROVISION_BASE` | `M04_020` `PRC_RPT_SELF_ASSESS`、`M04_050` `PRC_RPT_PROVISION` |
| `MRT_CUSTOMER_EXPOSURE`（顧客別与信残高） | `D09_020` `PRC_MRT_CUSTOMER_EXPOSURE` | `D09_040` `PRC_MRT_ANALYTICS_MASK` |
| `MRT_COLLECTION_LIST`（督促対象） | `D09_030` `PRC_MRT_COLLECTION_LIST` | `D10_020` `PRC_RPT_COLLECTION_NOTICE` |
| `/cdwh/recv/sin_rating.csv`（自己査定結果の写し） | `load_sin.sh`（`cp -p`） | 外部表 `STG_SIN_RATING_EXT` |
| `/cdwh/work/<処理日>/<名前>.ctl`（制御ファイルの写し） | `load_*.sh` 3 本（`sed` で処理日を埋める） | `sqlldr` |

（`DWH_` の中間 12 表、`MRT_` の中間 3 表、`STG_` 12 表は棚卸しの 7 節のとおり。最終的な出力か【不明】か中間かの分け方も棚卸しのとおりで、ここでは変えていない）

### 2.4 運用向けの出力

| 名前 | 種類 | 書く処理 | 項目を書いた所 |
|---|---|---|---|
| `CTL_JOB_RUN`（実行管理） | テーブル | `PKG_CTL_COMMON.START_RUN`・`END_RUN`・`FAIL_RUN`（PL/SQL のプログラム 40 本から） | 3.34 |
| `CTL_ERROR_LOG`（エラーログ） | テーブル | `PKG_CTL_COMMON.LOG_ERROR`、`PRC_DWH_DEPOSIT_TXN`（直接） | 3.35 |
| `CTL_FILE_RECV`（受信ファイル管理） | テーブル（件数照合にも使う） | `load_cif.sh`・`load_loan.sh`・`load_acc.sh`・`load_sin.sh`（`run_sql` の `MERGE`）、`PKG_FILE_RECV_CHECK.RUN` | 3.36 |
| `CTL_FILE_SEND`（送信ファイル管理） | テーブル（件数確認と送信の対象を決めるのにも使う） | `PKG_FILE_EXPORT.register_file`、`send_file.sh`（`run_sql` の `UPDATE`） | 3.37 |
| `/cdwh/log/cdwh_<処理日>.log`（エラーログファイル【推測】） | ファイル（`UTL_FILE`、ディレクトリオブジェクト `DIR_CDWH_LOG`） | `PKG_CTL_COMMON.LOG_ERROR` | `packages/PKG_CTL_COMMON/40-dataflow.md` の 2.3。追記（`'a'`）。ファイル名の日付は処理日。シェルが足す行は無い |
| `/cdwh/log/<プログラムID>_<YYYYMMDD_HHMMSS>.log`（プログラム実行ログ【推測】） | ファイル（`sqlplus` の標準出力と標準エラー） | `run_plsql.sh`（`D01_010`・`M02_020` の入れ子の呼び出しを含む） | `DBMS_OUTPUT` の行は `PKG_CTL_COMMON` だけが出し、項目は `packages/PKG_CTL_COMMON/40-dataflow.md` の 2.4（記録用の 4 本が失敗したときだけ）。ほかに `sqlplus` が出すエラーの文（`ORA-`・`SP2-`）が入る。シェルの `echo` の行は入らない。`sqlplus` を起動するたびに新しいファイルを作り、`>` で書く（同じ秒に同じプログラムを起動したときだけ上書き）（`shell/run_plsql.sh:59,63-74`） |
| `/cdwh/log/shell_<YYYYMMDD>.log`（シェルのログ【推測】）と標準出力（JP1 が受け取る） | ファイル・標準出力 | `batch.env` の `log_msg`（全シェル） | 項目の表は書かない。`log_msg` の `echo` の行（`<日時> [<I/W/E>] <シェル名> <メッセージ>`）で、ファイルは追記（`>>`）。ファイル名の日付は OS の当日（`date`）で処理日ではない（`shell/batch.env:68-75`） |
| `/cdwh/log/<名前>_<処理日>.log`・`.bad`（SQL*Loader のログ・不良ファイル【推測】） | ファイル | `sqlldr`（`load_cif.sh`・`load_loan.sh`・`load_acc.sh`） | —（中身は SQL*Loader が決め、制御ファイルが渡されていない。上書きか追記かは【不明】）（`shell/load_cif.sh:61-63`） |
| `/cdwh/log/sin_rating.log`・`sin_rating.bad`（外部表のログ・不良ファイル【推測】） | ファイル | 外部表 `STG_SIN_RATING_EXT`（自己査定結果（外部表））を読む Oracle（`PRC_STG_SIN_RATING_LOAD` の読み込み） | —（中身は Oracle の外部表の機能が決める。上書きか追記かは【不明】）（`ddl/03_stg.sql:319-320`） |
| 運用監視への通知 | 外部（`opsmsg send`。渡されていない） | `notify.sh`（`R_` の 17 ユニット、`day_end.sh`） | —（`opsmsg` が渡されていない）。渡す文は `CDWH ジョブ異常 ROOT=… JOBNET=… JOB=… RC=… PRE_ST=… HOST=…`（`shell/notify.sh:39,43`） |
| syslog | 外部（`logger -t cdwh-notify -p user.err`。渡されていない） | `notify.sh`（通知に失敗したときだけ） | —（`logger` と syslog の設定が渡されていない）。渡す文は上の文に「（運用監視への通知に失敗）」を足したもの（`shell/notify.sh:45`） |

（参考: `/cdwh/archive/<処理日>/<名前>.dat.gz`（退避ファイル【推測】）は 3.32 の行き先、`/cdwh/send/done/<ファイル名>` は `packages/PKG_FILE_EXPORT/40-dataflow.md` の 2.14、`/cdwh/work/<処理日>/<名前>.ctl` は中間（棚卸しの 7.）なので、この表には入れない。）

## 3. 出力ごとのデータフロー

3.1〜3.9 は最終的な出力、3.10〜3.31 は棚卸しで最終的な出力か中間かを【不明】としたテーブル、3.32・3.33 は入口への書き戻し、3.34〜3.37 は運用向けの出力（項目の表だけ）である。

### 3.1 delinq_daily_list_<処理日>.csv（延滞先日報ファイル【推測】）

- **作るジョブとサブプログラム**: `D10_030`（書き出し）の `PKG_FILE_EXPORT.RUN`（ファイル書き出し。引数 `DAILY`）→ `write_delinq_daily`（`plsql/pkg_file_export.sql:116-136,319-321`）。もとの表 `RPT_DELINQ_DAILY_LIST`（延滞先日報）は `D10_010` の `PRC_RPT_DELINQ_DAILY_LIST`（延滞先日報作成）が作る（3.24）。送るのは `D10_040`（件数確認。`send_verify.sh DAILY`）と `D10_050`（送信。`send_file.sh DAILY`）。
- **出力の単位と並び順**: `RPT_DELINQ_DAILY_LIST` の処理日の行 1 行を 1 行に書く（延滞している実行中の貸出 1 件 1 行）。並びは `BRANCH_CD`（取扱店番）、`DELINQ_DAYS`（延滞日数）の降順、`LOAN_NO`（貸出番号）（`plsql/pkg_file_export.sql:124-126`）。受け取る側が並びに頼っているかは【不明】。
- **レイアウト**: 区切りは `,`、文字列の項目は `"` で囲む（`q`）、数値（`n`）と日付（`d`）は囲まない。1 行目は見出し行（`open_csv`）。トレーラーは無い。行は `UTL_FILE.PUT_LINE` で書く。文字コードはヘッダーのコメントで UTF-8（`plsql/pkg_file_export.sql:17`）。行の終わりの文字は LF と考えられる【推測】（製品の標準の動きとして）。同じ名前のファイルがあれば置き換える【推測】（`'w'` で開く。`plsql/pkg_file_export.sql:81`）。文字コード・行の終わり・最後の行の改行は【不明】U27。見出し行は `BASE_DATE,BRANCH_CD,LOAN_NO,CUST_NO,CUST_NAME_KANJI,TEL_NO,ADDRESS,PRODUCT_NAME,DELINQ_DAYS,DELINQ_CLASS,UNPAID_PRINCIPAL,UNPAID_INTEREST,PRINCIPAL_BAL`（`plsql/pkg_file_export.sql:121-123`）。ファイル名は `'delinq_daily_list_'` に処理日の `TO_CHAR(…, 'YYYYMMDD')` と `'.csv'` をつないだもの（`plsql/pkg_file_export.sql:313,319`）。書いた明細の行数（見出しを除く）を `CTL_FILE_SEND.RECORD_CNT` に登録し（`plsql/pkg_file_export.sql:96-108,133,321`）、`send_verify.sh` がファイルの改行の数 − 1 と比べる（`shell/send_verify.sh:52-57`）。
- **置き場所**: `DIR_CDWH_SEND`（`/cdwh/send`。`ddl/00_directory.sql:10`）。`send_file.sh` が HULFT `CDWHS01`（営業店システム。`data/hulft/hulft_snd.prm:7-16`）で送り、成功したら `/cdwh/send/done` に移す（`shell/send_file.sh:38,77-84`）。送信の前後でファイルの中身は変えない。

#### 流れの図

```mermaid
flowchart LR
  CAL[(MST_CALENDAR<br/>カレンダー)] --> D01[D01_010<br/>PRC_SET_PROC_DATE] --> PD[(CTL_PROC_DATE<br/>処理日付管理)]
  F04[/ln_contract.dat<br/>貸出契約ファイル/] --> S04[(STG_LN_CONTRACT)] --> D0610[D06_010<br/>PKG_DWH_LOAN_CONTRACT.RUN] --> LC[(DWH_LOAN_CONTRACT<br/>貸出契約)]
  F06[/ln_repay_sched.dat<br/>返済予定ファイル/] --> S06[(STG_LN_REPAY_SCHED)] --> D0640[D06_040<br/>PRC_DWH_REPAY_SCHEDULE]
  F07[/ln_repay_result.dat<br/>返済実績ファイル/] --> S07[(STG_LN_REPAY_RESULT)] --> D0630[D06_030<br/>PRC_DWH_REPAY_RESULT] --> RR[(DWH_REPAY_RESULT<br/>返済実績)] --> D0640
  D0640 --> RS[(DWH_REPAY_SCHEDULE<br/>返済予定)]
  F05[/ln_balance.dat<br/>貸出残高ファイル/] --> S05[(STG_LN_BALANCE)] --> D0620[D06_020<br/>PRC_DWH_LOAN_BALANCE] --> LB[(DWH_LOAN_BALANCE_DAILY<br/>貸出残高日次)]
  F01[/cif_customer.dat<br/>顧客基本ファイル/] --> S01[(STG_CIF_CUSTOMER)] --> D0510[D05_010<br/>PKG_DWH_CUSTOMER.RUN] --> CU[(DWH_CUSTOMER<br/>顧客（履歴）)]
  F02[/cif_address.dat<br/>顧客住所・連絡先ファイル/] --> S02[(STG_CIF_ADDRESS)] --> D0520[D05_020<br/>PRC_DWH_CUSTOMER_CONTACT] --> CT[(DWH_CUSTOMER_CONTACT<br/>顧客連絡先)]
  RS --> D0810[D08_010<br/>PKG_DELINQ_CALC.CALC_DELINQUENCY]
  LC --> D0810
  DC[(MST_DELINQ_CLASS<br/>延滞区分マスタ)] --> D0810
  PD --> D0810 --> DD[(DWH_DELINQUENCY_DAILY<br/>延滞状況日次)]
  DD --> D1010[D10_010<br/>PRC_RPT_DELINQ_DAILY_LIST]
  CU --> D1010
  CT --> D1010
  LB --> D1010
  PR[(MST_PRODUCT<br/>融資商品マスタ)] --> D1010
  PD --> D1010
  SEQ([SEQ_CTL_RUN_ID・SYSTIMESTAMP]) --> D1010
  D1010 --> RD[(RPT_DELINQ_DAILY_LIST<br/>延滞先日報)]
  RD --> D1030[D10_030<br/>PKG_FILE_EXPORT.RUN<br/>write_delinq_daily]
  D1030 --> OUT[/delinq_daily_list_処理日.csv<br/>延滞先日報ファイル<br/>/cdwh/send/]
  D1030 --> FS[(CTL_FILE_SEND<br/>送信ファイル管理)]
  OUT --> D1040[D10_040<br/>send_verify.sh] --> D1050[D10_050<br/>send_file.sh] --> H[/HULFT CDWHS01<br/>営業店システム/]
```

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1（見出し `BASE_DATE`） | 基準日【推測】 | 文字 10（`YYYY-MM-DD`）。元は `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D08_010） → `DWH_DELINQUENCY_DAILY.BASE_DATE`（基準日） → `RPT_DELINQ_DAILY_LIST.BASE_DATE` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `delinq_daily_list_<処理日>.csv` の 1 項目め | 1〜3. 3.24（`RPT_DELINQ_DAILY_LIST`）の `BASE_DATE` の行のとおり。4. `d`: `TO_CHAR(値, 'YYYY-MM-DD')`。引用符で囲まない。 B36 | 編集 | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:66-78`、`plsql/pkg_delinq_calc.sql:97,132,145`、`plsql/prc_rpt_delinq_daily_list.sql:33,61,90`、`plsql/pkg_file_export.sql:124-126,128,319`、`plsql/pkg_file_export.sql:47-68` |
| 2 | 2（見出し `BRANCH_CD`） | 取扱店番【推測】 | 引用符つき文字。元は `VARCHAR2(4)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.BRANCH_CD`（取扱店番） → `DWH_LOAN_CONTRACT.BRANCH_CD`（取扱店番。D06_010 の `PKG_DWH_LOAN_CONTRACT.RUN`） → `DWH_DELINQUENCY_DAILY.BRANCH_CD`（取扱店番。D08_010 の `PKG_DELINQ_CALC.CALC_DELINQUENCY`） → `RPT_DELINQ_DAILY_LIST.BRANCH_CD` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `delinq_daily_list_<処理日>.csv` の 2 項目め | 1〜4. 3.24（`RPT_DELINQ_DAILY_LIST`）の `BRANCH_CD` の行のとおり。5. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D6 | 編集 | `plsql/pkg_dwh_loan_contract.sql:60,74-75,80,98,105-107`、`plsql/pkg_delinq_calc.sql:85,100`、`plsql/prc_rpt_delinq_daily_list.sql:62`、`plsql/pkg_file_export.sql:124-126,128,319`、`plsql/pkg_file_export.sql:47-68` |
| 3 | 3（見出し `LOAN_NO`） | 貸出番号【推測】 | 引用符つき文字。元は `VARCHAR2(14)` | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.LOAN_NO`（貸出番号） → `DWH_REPAY_SCHEDULE.LOAN_NO`（貸出番号。D06_040 の `PRC_DWH_REPAY_SCHEDULE`） → `DWH_DELINQUENCY_DAILY.LOAN_NO`（貸出番号。D08_010。`DWH_LOAN_CONTRACT.LOAN_NO`（貸出番号）と一致する行だけ） → `RPT_DELINQ_DAILY_LIST.LOAN_NO` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `delinq_daily_list_<処理日>.csv` の 3 項目め | 1〜4. 3.24（`RPT_DELINQ_DAILY_LIST`）の `LOAN_NO` の行のとおり。5. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 | 編集 | `plsql/prc_dwh_repay_schedule.sql:39,44-47,59`、`plsql/pkg_delinq_calc.sql:72,79,83,93-94,98`、`plsql/prc_rpt_delinq_daily_list.sql:63`、`plsql/pkg_file_export.sql:124-126,128,319`、`plsql/pkg_file_export.sql:47-68` |
| 4 | 4（見出し `CUST_NO`） | 顧客番号【推測】 | 引用符つき文字。元は `VARCHAR2(10)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.CUST_NO`（顧客番号。`VARCHAR2(10)`） → `DWH_LOAN_CONTRACT.CUST_NO`（顧客番号。`NUMBER(10)`。D06_010） → `DWH_DELINQUENCY_DAILY.CUST_NO`（顧客番号。`VARCHAR2(10)`。D08_010） → `RPT_DELINQ_DAILY_LIST.CUST_NO` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `delinq_daily_list_<処理日>.csv` の 4 項目め | 1〜4. 3.24（`RPT_DELINQ_DAILY_LIST`）の `CUST_NO` の行のとおり。5. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D9D9D6 | 編集 | `ddl/03_stg.sql:29,96`、`plsql/pkg_dwh_loan_contract.sql:59,79,98,105-107`、`ddl/04_dwh.sql:116,278`、`plsql/pkg_delinq_calc.sql:84,99`、`plsql/prc_rpt_delinq_daily_list.sql:64`、`plsql/pkg_file_export.sql:124-126,129,319`、`plsql/pkg_file_export.sql:47-68` |
| 5 | 5（見出し `CUST_NAME_KANJI`） | 氏名・名称【推測】 | 引用符つき文字。元は `VARCHAR2(120)` | 受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】）。結び付けるキーは #4 の入口（`ln_contract.dat` の顧客番号） | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.CUST_NAME_KANJI`（氏名・名称（漢字）） → `DWH_CUSTOMER.CUST_NAME_KANJI`（氏名・名称（漢字）。D05_010 の `PKG_DWH_CUSTOMER.RUN`） → 顧客番号（延滞状況日次の `DWH_DELINQUENCY_DAILY.CUST_NO`（顧客番号））と現在フラグ `'1'` で外部結合 → `RPT_DELINQ_DAILY_LIST.CUST_NAME_KANJI` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `delinq_daily_list_<処理日>.csv` の 5 項目め | 1〜3. 3.24（`RPT_DELINQ_DAILY_LIST`）の `CUST_NAME_KANJI` の行のとおり。4. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D9D9B30U25 | 編集 | `plsql/pkg_dwh_customer.sql:118,137,153-156`、`plsql/prc_rpt_delinq_daily_list.sql:65,79-81`、`ddl/04_dwh.sql:9,278`、`plsql/pkg_file_export.sql:124-126,129,319`、`plsql/pkg_file_export.sql:47-68` |
| 6 | 6（見出し `TEL_NO`） | 電話番号【推測】 | 引用符つき文字。元は `VARCHAR2(15)` | 受信ファイル `cif_address.dat`（HULFT `CDWHR02`、顧客管理）の項目（位置【不明】）。結び付けるキーは #4 の入口 | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.TEL_NO`（電話番号） → `DWH_CUSTOMER_CONTACT.TEL_NO`（電話番号）（D05_020 の `PRC_DWH_CUSTOMER_CONTACT`） → 顧客番号（延滞状況日次の `DWH_DELINQUENCY_DAILY.CUST_NO`（顧客番号））と住所連番 1 で外部結合 → `RPT_DELINQ_DAILY_LIST.TEL_NO` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `delinq_daily_list_<処理日>.csv` の 6 項目め | 1〜3. 3.24（`RPT_DELINQ_DAILY_LIST`）の `TEL_NO` の行のとおり。4. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D9D9B30 | 編集 | `plsql/prc_dwh_customer_contact.sql:46-47,56,63,69,81`、`plsql/prc_rpt_delinq_daily_list.sql:66,82-84`、`plsql/pkg_file_export.sql:124-126,129,319`、`plsql/pkg_file_export.sql:47-68` |
| 7 | 7（見出し `ADDRESS`） | 住所【推測】 | 引用符つき文字。元は `VARCHAR2(400)` | 受信ファイル `cif_address.dat`（HULFT `CDWHR02`、顧客管理）の項目（位置【不明】）（住所1・住所2 の 2 項目）。結び付けるキーは #4 の入口 | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.ADDRESS1`（住所1（都道府県・市区町村））・`STG_CIF_ADDRESS.ADDRESS2`（住所2（番地・建物）） → `DWH_CUSTOMER_CONTACT.ADDRESS1`（住所1）・`DWH_CUSTOMER_CONTACT.ADDRESS2`（住所2）（D05_020 の `PRC_DWH_CUSTOMER_CONTACT`） → 顧客番号（延滞状況日次の `DWH_DELINQUENCY_DAILY.CUST_NO`（顧客番号））と住所連番 1 で外部結合 → `RPT_DELINQ_DAILY_LIST.ADDRESS` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `delinq_daily_list_<処理日>.csv` の 7 項目め | 1〜4. 3.24（`RPT_DELINQ_DAILY_LIST`）の `ADDRESS` の行のとおり。5. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D18B29D9D9B30U25 | 編集 | `plsql/prc_dwh_customer_contact.sql:54-55,67-68,80`、`plsql/prc_rpt_delinq_daily_list.sql:67,82-84`、`ddl/04_dwh.sql:60-61`、`ddl/06_rpt.sql:15`、`plsql/pkg_file_export.sql:124-126,130,319`、`plsql/pkg_file_export.sql:47-68` |
| 8 | 8（見出し `PRODUCT_NAME`） | 商品名【推測】 | 引用符つき文字。元は `VARCHAR2(80)` | `MST_PRODUCT.PRODUCT_NAME`（商品名。マスタ）。引くキーは 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）（融資商品コード） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.PRODUCT_CD`（融資商品コード） → `DWH_LOAN_CONTRACT.PRODUCT_CD`（融資商品コード。D06_010） → `DWH_DELINQUENCY_DAILY.PRODUCT_CD`（融資商品コード。D08_010） → `MST_PRODUCT.PRODUCT_CD`（融資商品コード）で結合 → `MST_PRODUCT.PRODUCT_NAME`（商品名） → `RPT_DELINQ_DAILY_LIST.PRODUCT_NAME` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `delinq_daily_list_<処理日>.csv` の 8 項目め | 1〜4. 3.24（`RPT_DELINQ_DAILY_LIST`）の `PRODUCT_NAME` の行のとおり。5. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D6 | 編集 | `plsql/pkg_dwh_loan_contract.sql:61,81,98`、`ddl/04_dwh.sql:134`、`plsql/pkg_delinq_calc.sql:86,101`、`plsql/prc_rpt_delinq_daily_list.sql:68,88-89`、`ddl/01_mst.sql:31`、`plsql/pkg_file_export.sql:124-126,130,319`、`plsql/pkg_file_export.sql:47-68` |
| 9 | 9（見出し `DELINQ_DAYS`） | 延滞日数【推測】 | 数字。元は `NUMBER(5)` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行）、受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）（約定日） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.DUE_YMD`（約定日（YYYYMMDD）） → `DWH_REPAY_SCHEDULE.DUE_DATE`（約定日。D06_040） → `DWH_DELINQUENCY_DAILY.OLDEST_DUE_DATE`（最も古い未収の約定日。D08_010）、`MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D08_010） → `DWH_DELINQUENCY_DAILY.DELINQ_DAYS`（延滞日数） → `RPT_DELINQ_DAILY_LIST.DELINQ_DAYS` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `delinq_daily_list_<処理日>.csv` の 9 項目め | 1〜5. 3.24（`RPT_DELINQ_DAILY_LIST`）の `DELINQ_DAYS` の行のとおり。6. `n`: `TO_CHAR(値, 'FM999999999999990.99999')` の右端の `.` を除く。NULL は空。 U48B8 | 編集 | `plsql/prc_dwh_repay_schedule.sql:41,49,59`、`plsql/pkg_delinq_calc.sql:73,77-79,90,103`、`plsql/prc_rpt_delinq_daily_list.sql:69`、`plsql/pkg_file_export.sql:124-126,130,319`、`plsql/pkg_file_export.sql:47-68` |
| 10 | 10（見出し `DELINQ_CLASS`） | 延滞区分【推測】 | 引用符つき文字。元は `VARCHAR2(1)` | `MST_DELINQ_CLASS.DELINQ_CLASS`（延滞区分。マスタ）。選ぶ値は #9 の入口 | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.DUE_YMD`（約定日（YYYYMMDD）） → `DWH_REPAY_SCHEDULE.DUE_DATE`（約定日。D06_040） → `DWH_DELINQUENCY_DAILY.OLDEST_DUE_DATE`（最も古い未収の約定日。D08_010）、`MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D08_010） → `DWH_DELINQUENCY_DAILY.DELINQ_DAYS`（延滞日数） → 延滞月数（`DWH_DELINQUENCY_DAILY.DELINQ_MONTHS`） → `MST_DELINQ_CLASS.FROM_MONTHS`（延滞月数（以上））・`TO_MONTHS`（延滞月数（未満。NULL は上限なし））の範囲で選ぶ → `MST_DELINQ_CLASS.DELINQ_CLASS`（延滞区分） → `DWH_DELINQUENCY_DAILY.DELINQ_CLASS`（延滞区分） → `RPT_DELINQ_DAILY_LIST.DELINQ_CLASS` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `delinq_daily_list_<処理日>.csv` の 10 項目め | 1〜3. 3.24（`RPT_DELINQ_DAILY_LIST`）の `DELINQ_CLASS` の行のとおり。4. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D12U48 | 編集 | `plsql/pkg_delinq_calc.sql:91,105,114-116`、`plsql/prc_rpt_delinq_daily_list.sql:70`、`plsql/pkg_file_export.sql:124-126,131,319`、`plsql/pkg_file_export.sql:47-68` |
| 11 | 11（見出し `UNPAID_PRINCIPAL`） | 未収元金（円）【推測】 | 数字。元は `NUMBER(15)` | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）（約定元金）、受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】）（入金元金） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.SCHED_PRINCIPAL`（約定元金（円）） → `DWH_REPAY_SCHEDULE.SCHED_PRINCIPAL`（約定元金（円））（D06_040 の手順 1）、受信ファイル `ln_repay_result.dat` → `STG_LN_REPAY_RESULT.PAY_PRINCIPAL`（入金元金（円）） → `DWH_REPAY_RESULT.PAY_PRINCIPAL`（入金元金（円））（D06_030 の `PRC_DWH_REPAY_RESULT`） → `DWH_REPAY_SCHEDULE.PAID_PRINCIPAL`（入金済元金（円））（D06_040 の手順 2-3） → `DWH_DELINQUENCY_DAILY.UNPAID_PRINCIPAL`（未収元金（円））（D08_010） → `RPT_DELINQ_DAILY_LIST.UNPAID_PRINCIPAL` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `delinq_daily_list_<処理日>.csv` の 11 項目め | 1〜6. 3.24（`RPT_DELINQ_DAILY_LIST`）の `UNPAID_PRINCIPAL` の行のとおり。7. `n`: `TO_CHAR(値, 'FM999999999999990.99999')` の右端の `.` を除く。NULL は空。 U17B8 | 編集 | `plsql/prc_dwh_repay_schedule.sql:42,50,59,75-83,87`、`plsql/prc_dwh_repay_result.sql:43,52-53`、`plsql/pkg_delinq_calc.sql:74,77-79,106`、`plsql/prc_rpt_delinq_daily_list.sql:71`、`plsql/pkg_file_export.sql:124-126,131,319`、`plsql/pkg_file_export.sql:47-68` |
| 12 | 12（見出し `UNPAID_INTEREST`） | 未収利息（円）【推測】 | 数字。元は `NUMBER(15)` | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）（約定利息）、受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】）（入金利息） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.SCHED_INTEREST`（約定利息（円）） → `DWH_REPAY_SCHEDULE.SCHED_INTEREST`（約定利息（円））（D06_040 の手順 1）、受信ファイル `ln_repay_result.dat` → `STG_LN_REPAY_RESULT.PAY_INTEREST`（入金利息（円）） → `DWH_REPAY_RESULT.PAY_INTEREST`（入金利息（円））（D06_030 の `PRC_DWH_REPAY_RESULT`） → `DWH_REPAY_SCHEDULE.PAID_INTEREST`（入金済利息（円））（D06_040 の手順 2-3） → `DWH_DELINQUENCY_DAILY.UNPAID_INTEREST`（未収利息（円））（D08_010） → `RPT_DELINQ_DAILY_LIST.UNPAID_INTEREST` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `delinq_daily_list_<処理日>.csv` の 12 項目め | 1〜6. 3.24（`RPT_DELINQ_DAILY_LIST`）の `UNPAID_INTEREST` の行のとおり。7. `n`: `TO_CHAR(値, 'FM999999999999990.99999')` の右端の `.` を除く。NULL は空。 U17B8 | 編集 | `plsql/prc_dwh_repay_schedule.sql:43,51,59,75-83,88`、`plsql/prc_dwh_repay_result.sql:44,52-53`、`plsql/pkg_delinq_calc.sql:75,77-79,107`、`plsql/prc_rpt_delinq_daily_list.sql:72`、`plsql/pkg_file_export.sql:124-126,132,319`、`plsql/pkg_file_export.sql:47-68` |
| 13 | 13（見出し `PRINCIPAL_BAL`） | 元金残高（円）【推測】 | 数字。元は `NUMBER(15)` | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）、固定値 `0` | 受信ファイル `ln_balance.dat` → `STG_LN_BALANCE.PRINCIPAL_BAL`（元金残高（円）） → `DWH_LOAN_BALANCE_WK.PRINCIPAL_BAL`（元金残高（円）。D06_020 の `PRC_DWH_LOAN_BALANCE`） → `DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL`（元金残高（円）。パーティション交換） → 処理日・貸出番号で外部結合 → `RPT_DELINQ_DAILY_LIST.PRINCIPAL_BAL` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `delinq_daily_list_<処理日>.csv` の 13 項目め | 1〜3. 3.24（`RPT_DELINQ_DAILY_LIST`）の `PRINCIPAL_BAL` の行のとおり。4. `n`: `TO_CHAR(値, 'FM999999999999990.99999')` の右端の `.` を除く。NULL は空。 B31B6D10 | 編集 | `plsql/prc_dwh_loan_balance.sql:38-46,56,64-65,71-72`、`plsql/prc_rpt_delinq_daily_list.sql:73,85-87`、`plsql/pkg_file_export.sql:124-126,132,319`、`plsql/pkg_file_export.sql:47-68` |

見出しの 13 個と `PUT_LINE` の連結の 13 個は同じ順で対になる（`plsql/pkg_file_export.sql:122-123,128-132`）。`RPT_DELINQ_DAILY_LIST` の監査の 4 列（`INS_PROC_DATE`・`UPD_PROC_DATE`・`INS_RUN_ID`・`UPD_TS`）は書き出さない。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 1. 受信・取り込み（D02_020・D03_020・D04_020） | 受信ファイルの行を STG_ の表に入れる。取り込み方（`APPEND`／`TRUNCATE`、`WHEN` で読み飛ばす行）は【不明】（制御ファイルが渡されていない）。読む側はどれも `PROC_DATE = 処理日` の行だけを使う | `PROC_DATE = 処理日` | `shell/load_cif.sh:60-63`、`shell/load_loan.sh:61-65`、`shell/load_acc.sh:62`、`plsql/pkg_dwh_loan_contract.sql:74`、`plsql/prc_dwh_repay_schedule.sql:45`、`plsql/prc_dwh_repay_result.sql:53` |
| 2. 貸出契約（D06_010） | 店ごとに `MERGE`。店の `MERGE` がエラーになると `WHEN OTHERS THEN NULL` で捨て、その店の当日の契約は反映されない（前の値のまま）。全件ファイルに無くなった契約も消さない D6 | 店番ごと、キー `LOAN_NO` | `plsql/pkg_dwh_loan_contract.sql:50-53,56-77,105-107` |
| 3. 返済実績（D06_030） | 当日分を全部登録する（同じキーの行を確かめない） | `PROC_DATE = 処理日` | `plsql/prc_dwh_repay_result.sql:35-53` |
| 4. 返済予定（D06_040） | 回ごとに `MERGE`（キー `LOAN_NO`・`SCHED_NO`）。入金済額・未収額は約定日が処理日 + 31 日以内の回だけ計算し直す。返済実績が 1 行も無い回は、入金済額と未収額が NULL になる（`約定額 − NULL` は NULL）。当日のファイルに無くなった回は消さない D7B8 | `t.LOAN_NO = s.LOAN_NO AND t.SCHED_NO = s.SCHED_NO`、`sc.DUE_DATE <= 処理日 + 31` | `plsql/prc_dwh_repay_schedule.sql:37-62,67-92` |
| 5. 延滞状況日次（D08_010）: 未収の回 | 減る: 約定日が処理日より前で、未収額が 0 より大きい回だけ。未収額が NULL の回（4 の返済実績が無い回）は外れる【事実】。未収額は入金損害金を含まない D7B9 | `s.DUE_DATE < 処理日 AND s.UNPAID_AMT > 0` | `plsql/pkg_delinq_calc.sql:76-78` |
| 6. 延滞状況日次: まとめ | まとまる: 回 1 件 1 行 → 貸出 1 件 1 行 | `GROUP BY s.LOAN_NO` | `plsql/pkg_delinq_calc.sql:79` |
| 7. 延滞状況日次: 契約 | 減る: 契約の状態が `'10'`（実行中）の貸出だけ（内部結合）B24 | `lc.LOAN_NO = u.loan_no AND lc.STATUS_CD = '10'` | `plsql/pkg_delinq_calc.sql:93-95` |
| 8. 延滞状況日次: 延滞区分 | 減る・増える: 延滞区分マスタの範囲と内部結合。範囲に隙間があれば行が落ち、重なれば 2 行になって主キーの重複でエラー D14 | `c.delinq_months_calc >= dc.FROM_MONTHS AND (dc.TO_MONTHS IS NULL OR c.delinq_months_calc < dc.TO_MONTHS)` | `plsql/pkg_delinq_calc.sql:114-116` |
| 9. 延滞状況日次: 当日パーティション | 当日パーティションを切り捨ててから入れる | 処理日 | `plsql/pkg_delinq_calc.sql:37-38,135` |
| 10. 延滞先日報（D10_010）: 起点 | 減る: 延滞状況日次の処理日の行だけ。等号なので処理日に時刻が入ると 1 行も合わない U48 | `d.BASE_DATE = 処理日` | `plsql/prc_rpt_delinq_daily_list.sql:90` |
| 11. 延滞先日報: 顧客（履歴）を外部結合 | 減らない。現在フラグ `'1'` の行が顧客に 2 行以上あれば増え、主キーの重複でエラー U13。顧客番号の形の違い（3.24 の #4）で結び付かない行も外されない | `cu.CUST_NO = d.CUST_NO AND cu.CURRENT_FLG = '1'` | `plsql/prc_rpt_delinq_daily_list.sql:79-81` |
| 12. 延滞先日報: 顧客連絡先・貸出残高日次・融資商品マスタを外部結合 | 減らない・増えない（主キーで 1 行以下） | `ct.CUST_NO = d.CUST_NO AND ct.ADDR_SEQ = 1`、`bl.BASE_DATE = 処理日 AND bl.LOAN_NO = d.LOAN_NO`、`pr.PRODUCT_CD = d.PRODUCT_CD` | `plsql/prc_rpt_delinq_daily_list.sql:82-89`、`ddl/04_dwh.sql:70,168`、`ddl/01_mst.sql:39` |
| 13. 延滞先日報: 死亡・解散 | 外さない（督促リストとは違い、死亡・解散フラグで外す条件は無い）B32 | — | `plsql/prc_rpt_delinq_daily_list.sql:78-90` |
| 14. 延滞先日報: 削除 | 登録の前に当日分の既存行を全部消す。過去の処理日の行は消さずに残る U45 | `BASE_DATE = 処理日` | `plsql/prc_rpt_delinq_daily_list.sql:43-44` |
| 15. 書き出し（D10_030） | 減る: `RPT_DELINQ_DAILY_LIST` の処理日の行だけを読む。並べ替える | `BASE_DATE = g_proc_date`、`ORDER BY BRANCH_CD, DELINQ_DAYS DESC, LOAN_NO` | `plsql/pkg_file_export.sql:124-126` |
| 16. 書き出しの確定 | 共有フォルダへの書き出し（3.2）と督促リストの書き出し（3.3）が同じ `RUN` の中にある。この後で失敗すると `ROLLBACK` で送信ファイル管理の登録が取り消され、このファイルは送られない（ファイル自体は `UTL_FILE` で書かれて閉じられた後なので残ると考えられる【推測】）B34 | — | `plsql/pkg_file_export.sql:320-329,363-370` |
| 17. 件数確認・送信（D10_040・D10_050） | 処理日・未送信（`SEND_STATUS = '0'`）の行のファイルだけを照合し、送る。送ったら `/cdwh/send/done` に移す | `PROC_DATE = 処理日 AND SEND_STATUS = '0'`、ファイル名の形 | `shell/send_verify.sh:20,32-33,46`、`shell/send_file.sh:38,56-57,69-84` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D6、D9、B30、D18、B29、U48、B8、D12、U17、B31、B6、D10、B36、U25、U27 ／ 関わる番号（行の有無）: D6、D7、B8、B9、B24、D14、U48、U13、B32、U45、B34、U27

### 3.2 延滞先一覧_<処理日>.csv（延滞先一覧【推測】）

- **作るジョブとサブプログラム**: `D10_030` の `PKG_FILE_EXPORT.RUN`（引数 `DAILY`）が、3.1 と同じ `write_delinq_daily` を、置き場とファイル名だけ変えてもう一度呼ぶ（`plsql/pkg_file_export.sql:323-324`）。もとの表は 3.24。
- **出力の単位と並び順**: 3.1 と同じ（`plsql/pkg_file_export.sql:124-126`）。
- **レイアウト**: 3.1 と同じ（見出し行も同じ）。ファイル名は `'延滞先一覧_'` に処理日の `TO_CHAR(…, 'YYYYMMDD')` と `'.csv'` をつないだもの（`plsql/pkg_file_export.sql:313,324`）。送信ファイル管理には登録しない。書いた行数は `v_tmp_cnt` に入るが使わない（`plsql/pkg_file_export.sql:306,324`）。ファイル名（日本語）がファイルサーバーの上でどう見えるかは【不明】U27。
- **置き場所**: `DIR_CDWH_SHARE`（`/mnt/share/eigyo/cdwh`。営業推進部との共有フォルダ。ファイルサーバーのマウント。`ddl/00_directory.sql:13-14`）。扱うシェルは無く、件数確認・送信・移動・削除をする処理は入力に無い B33。

#### 流れの図

```mermaid
flowchart LR
  CAL[(MST_CALENDAR<br/>カレンダー)] --> D01[D01_010<br/>PRC_SET_PROC_DATE] --> PD[(CTL_PROC_DATE<br/>処理日付管理)]
  F04[/ln_contract.dat<br/>貸出契約ファイル/] --> S04[(STG_LN_CONTRACT)] --> D0610[D06_010<br/>PKG_DWH_LOAN_CONTRACT.RUN] --> LC[(DWH_LOAN_CONTRACT<br/>貸出契約)]
  F06[/ln_repay_sched.dat<br/>返済予定ファイル/] --> S06[(STG_LN_REPAY_SCHED)] --> D0640[D06_040<br/>PRC_DWH_REPAY_SCHEDULE]
  F07[/ln_repay_result.dat<br/>返済実績ファイル/] --> S07[(STG_LN_REPAY_RESULT)] --> D0630[D06_030<br/>PRC_DWH_REPAY_RESULT] --> RR[(DWH_REPAY_RESULT<br/>返済実績)] --> D0640
  D0640 --> RS[(DWH_REPAY_SCHEDULE<br/>返済予定)]
  F05[/ln_balance.dat<br/>貸出残高ファイル/] --> S05[(STG_LN_BALANCE)] --> D0620[D06_020<br/>PRC_DWH_LOAN_BALANCE] --> LB[(DWH_LOAN_BALANCE_DAILY<br/>貸出残高日次)]
  F01[/cif_customer.dat<br/>顧客基本ファイル/] --> S01[(STG_CIF_CUSTOMER)] --> D0510[D05_010<br/>PKG_DWH_CUSTOMER.RUN] --> CU[(DWH_CUSTOMER<br/>顧客（履歴）)]
  F02[/cif_address.dat<br/>顧客住所・連絡先ファイル/] --> S02[(STG_CIF_ADDRESS)] --> D0520[D05_020<br/>PRC_DWH_CUSTOMER_CONTACT] --> CT[(DWH_CUSTOMER_CONTACT<br/>顧客連絡先)]
  RS --> D0810[D08_010<br/>PKG_DELINQ_CALC.CALC_DELINQUENCY]
  LC --> D0810
  DC[(MST_DELINQ_CLASS<br/>延滞区分マスタ)] --> D0810
  PD --> D0810 --> DD[(DWH_DELINQUENCY_DAILY<br/>延滞状況日次)]
  DD --> D1010[D10_010<br/>PRC_RPT_DELINQ_DAILY_LIST]
  CU --> D1010
  CT --> D1010
  LB --> D1010
  PR[(MST_PRODUCT<br/>融資商品マスタ)] --> D1010
  PD --> D1010
  SEQ([SEQ_CTL_RUN_ID・SYSTIMESTAMP]) --> D1010
  D1010 --> RD[(RPT_DELINQ_DAILY_LIST<br/>延滞先日報)]
  RD --> D1030[D10_030<br/>PKG_FILE_EXPORT.RUN<br/>write_delinq_daily]
  D1030 --> OUT[/延滞先一覧_処理日.csv<br/>延滞先一覧<br/>/mnt/share/eigyo/cdwh/]
```

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1（見出し `BASE_DATE`） | 基準日【推測】 | 文字 10（`YYYY-MM-DD`）。元は `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D08_010） → `DWH_DELINQUENCY_DAILY.BASE_DATE`（基準日） → `RPT_DELINQ_DAILY_LIST.BASE_DATE` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `延滞先一覧_<処理日>.csv` の 1 項目め | 1〜3. 3.24（`RPT_DELINQ_DAILY_LIST`）の `BASE_DATE` の行のとおり。4. `d`: `TO_CHAR(値, 'YYYY-MM-DD')`。引用符で囲まない。 B36 | 編集 | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:66-78`、`plsql/pkg_delinq_calc.sql:97,132,145`、`plsql/prc_rpt_delinq_daily_list.sql:33,61,90`、`plsql/pkg_file_export.sql:124-126,128,324`、`plsql/pkg_file_export.sql:47-68` |
| 2 | 2（見出し `BRANCH_CD`） | 取扱店番【推測】 | 引用符つき文字。元は `VARCHAR2(4)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.BRANCH_CD`（取扱店番） → `DWH_LOAN_CONTRACT.BRANCH_CD`（取扱店番。D06_010 の `PKG_DWH_LOAN_CONTRACT.RUN`） → `DWH_DELINQUENCY_DAILY.BRANCH_CD`（取扱店番。D08_010 の `PKG_DELINQ_CALC.CALC_DELINQUENCY`） → `RPT_DELINQ_DAILY_LIST.BRANCH_CD` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `延滞先一覧_<処理日>.csv` の 2 項目め | 1〜4. 3.24（`RPT_DELINQ_DAILY_LIST`）の `BRANCH_CD` の行のとおり。5. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D6 | 編集 | `plsql/pkg_dwh_loan_contract.sql:60,74-75,80,98,105-107`、`plsql/pkg_delinq_calc.sql:85,100`、`plsql/prc_rpt_delinq_daily_list.sql:62`、`plsql/pkg_file_export.sql:124-126,128,324`、`plsql/pkg_file_export.sql:47-68` |
| 3 | 3（見出し `LOAN_NO`） | 貸出番号【推測】 | 引用符つき文字。元は `VARCHAR2(14)` | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.LOAN_NO`（貸出番号） → `DWH_REPAY_SCHEDULE.LOAN_NO`（貸出番号。D06_040 の `PRC_DWH_REPAY_SCHEDULE`） → `DWH_DELINQUENCY_DAILY.LOAN_NO`（貸出番号。D08_010。`DWH_LOAN_CONTRACT.LOAN_NO`（貸出番号）と一致する行だけ） → `RPT_DELINQ_DAILY_LIST.LOAN_NO` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `延滞先一覧_<処理日>.csv` の 3 項目め | 1〜4. 3.24（`RPT_DELINQ_DAILY_LIST`）の `LOAN_NO` の行のとおり。5. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 | 編集 | `plsql/prc_dwh_repay_schedule.sql:39,44-47,59`、`plsql/pkg_delinq_calc.sql:72,79,83,93-94,98`、`plsql/prc_rpt_delinq_daily_list.sql:63`、`plsql/pkg_file_export.sql:124-126,128,324`、`plsql/pkg_file_export.sql:47-68` |
| 4 | 4（見出し `CUST_NO`） | 顧客番号【推測】 | 引用符つき文字。元は `VARCHAR2(10)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.CUST_NO`（顧客番号。`VARCHAR2(10)`） → `DWH_LOAN_CONTRACT.CUST_NO`（顧客番号。`NUMBER(10)`。D06_010） → `DWH_DELINQUENCY_DAILY.CUST_NO`（顧客番号。`VARCHAR2(10)`。D08_010） → `RPT_DELINQ_DAILY_LIST.CUST_NO` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `延滞先一覧_<処理日>.csv` の 4 項目め | 1〜4. 3.24（`RPT_DELINQ_DAILY_LIST`）の `CUST_NO` の行のとおり。5. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D9D9D6 | 編集 | `ddl/03_stg.sql:29,96`、`plsql/pkg_dwh_loan_contract.sql:59,79,98,105-107`、`ddl/04_dwh.sql:116,278`、`plsql/pkg_delinq_calc.sql:84,99`、`plsql/prc_rpt_delinq_daily_list.sql:64`、`plsql/pkg_file_export.sql:124-126,129,324`、`plsql/pkg_file_export.sql:47-68` |
| 5 | 5（見出し `CUST_NAME_KANJI`） | 氏名・名称【推測】 | 引用符つき文字。元は `VARCHAR2(120)` | 受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】）。結び付けるキーは #4 の入口（`ln_contract.dat` の顧客番号） | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.CUST_NAME_KANJI`（氏名・名称（漢字）） → `DWH_CUSTOMER.CUST_NAME_KANJI`（氏名・名称（漢字）。D05_010 の `PKG_DWH_CUSTOMER.RUN`） → 顧客番号（延滞状況日次の `DWH_DELINQUENCY_DAILY.CUST_NO`（顧客番号））と現在フラグ `'1'` で外部結合 → `RPT_DELINQ_DAILY_LIST.CUST_NAME_KANJI` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `延滞先一覧_<処理日>.csv` の 5 項目め | 1〜3. 3.24（`RPT_DELINQ_DAILY_LIST`）の `CUST_NAME_KANJI` の行のとおり。4. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D9D9B30U25 | 編集 | `plsql/pkg_dwh_customer.sql:118,137,153-156`、`plsql/prc_rpt_delinq_daily_list.sql:65,79-81`、`ddl/04_dwh.sql:9,278`、`plsql/pkg_file_export.sql:124-126,129,324`、`plsql/pkg_file_export.sql:47-68` |
| 6 | 6（見出し `TEL_NO`） | 電話番号【推測】 | 引用符つき文字。元は `VARCHAR2(15)` | 受信ファイル `cif_address.dat`（HULFT `CDWHR02`、顧客管理）の項目（位置【不明】）。結び付けるキーは #4 の入口 | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.TEL_NO`（電話番号） → `DWH_CUSTOMER_CONTACT.TEL_NO`（電話番号）（D05_020 の `PRC_DWH_CUSTOMER_CONTACT`） → 顧客番号（延滞状況日次の `DWH_DELINQUENCY_DAILY.CUST_NO`（顧客番号））と住所連番 1 で外部結合 → `RPT_DELINQ_DAILY_LIST.TEL_NO` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `延滞先一覧_<処理日>.csv` の 6 項目め | 1〜3. 3.24（`RPT_DELINQ_DAILY_LIST`）の `TEL_NO` の行のとおり。4. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D9D9B30 | 編集 | `plsql/prc_dwh_customer_contact.sql:46-47,56,63,69,81`、`plsql/prc_rpt_delinq_daily_list.sql:66,82-84`、`plsql/pkg_file_export.sql:124-126,129,324`、`plsql/pkg_file_export.sql:47-68` |
| 7 | 7（見出し `ADDRESS`） | 住所【推測】 | 引用符つき文字。元は `VARCHAR2(400)` | 受信ファイル `cif_address.dat`（HULFT `CDWHR02`、顧客管理）の項目（位置【不明】）（住所1・住所2 の 2 項目）。結び付けるキーは #4 の入口 | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.ADDRESS1`（住所1（都道府県・市区町村））・`STG_CIF_ADDRESS.ADDRESS2`（住所2（番地・建物）） → `DWH_CUSTOMER_CONTACT.ADDRESS1`（住所1）・`DWH_CUSTOMER_CONTACT.ADDRESS2`（住所2）（D05_020 の `PRC_DWH_CUSTOMER_CONTACT`） → 顧客番号（延滞状況日次の `DWH_DELINQUENCY_DAILY.CUST_NO`（顧客番号））と住所連番 1 で外部結合 → `RPT_DELINQ_DAILY_LIST.ADDRESS` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `延滞先一覧_<処理日>.csv` の 7 項目め | 1〜4. 3.24（`RPT_DELINQ_DAILY_LIST`）の `ADDRESS` の行のとおり。5. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D18B29D9D9B30U25 | 編集 | `plsql/prc_dwh_customer_contact.sql:54-55,67-68,80`、`plsql/prc_rpt_delinq_daily_list.sql:67,82-84`、`ddl/04_dwh.sql:60-61`、`ddl/06_rpt.sql:15`、`plsql/pkg_file_export.sql:124-126,130,324`、`plsql/pkg_file_export.sql:47-68` |
| 8 | 8（見出し `PRODUCT_NAME`） | 商品名【推測】 | 引用符つき文字。元は `VARCHAR2(80)` | `MST_PRODUCT.PRODUCT_NAME`（商品名。マスタ）。引くキーは 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）（融資商品コード） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.PRODUCT_CD`（融資商品コード） → `DWH_LOAN_CONTRACT.PRODUCT_CD`（融資商品コード。D06_010） → `DWH_DELINQUENCY_DAILY.PRODUCT_CD`（融資商品コード。D08_010） → `MST_PRODUCT.PRODUCT_CD`（融資商品コード）で結合 → `MST_PRODUCT.PRODUCT_NAME`（商品名） → `RPT_DELINQ_DAILY_LIST.PRODUCT_NAME` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `延滞先一覧_<処理日>.csv` の 8 項目め | 1〜4. 3.24（`RPT_DELINQ_DAILY_LIST`）の `PRODUCT_NAME` の行のとおり。5. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D6 | 編集 | `plsql/pkg_dwh_loan_contract.sql:61,81,98`、`ddl/04_dwh.sql:134`、`plsql/pkg_delinq_calc.sql:86,101`、`plsql/prc_rpt_delinq_daily_list.sql:68,88-89`、`ddl/01_mst.sql:31`、`plsql/pkg_file_export.sql:124-126,130,324`、`plsql/pkg_file_export.sql:47-68` |
| 9 | 9（見出し `DELINQ_DAYS`） | 延滞日数【推測】 | 数字。元は `NUMBER(5)` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行）、受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）（約定日） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.DUE_YMD`（約定日（YYYYMMDD）） → `DWH_REPAY_SCHEDULE.DUE_DATE`（約定日。D06_040） → `DWH_DELINQUENCY_DAILY.OLDEST_DUE_DATE`（最も古い未収の約定日。D08_010）、`MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D08_010） → `DWH_DELINQUENCY_DAILY.DELINQ_DAYS`（延滞日数） → `RPT_DELINQ_DAILY_LIST.DELINQ_DAYS` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `延滞先一覧_<処理日>.csv` の 9 項目め | 1〜5. 3.24（`RPT_DELINQ_DAILY_LIST`）の `DELINQ_DAYS` の行のとおり。6. `n`: `TO_CHAR(値, 'FM999999999999990.99999')` の右端の `.` を除く。NULL は空。 U48B8 | 編集 | `plsql/prc_dwh_repay_schedule.sql:41,49,59`、`plsql/pkg_delinq_calc.sql:73,77-79,90,103`、`plsql/prc_rpt_delinq_daily_list.sql:69`、`plsql/pkg_file_export.sql:124-126,130,324`、`plsql/pkg_file_export.sql:47-68` |
| 10 | 10（見出し `DELINQ_CLASS`） | 延滞区分【推測】 | 引用符つき文字。元は `VARCHAR2(1)` | `MST_DELINQ_CLASS.DELINQ_CLASS`（延滞区分。マスタ）。選ぶ値は #9 の入口 | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.DUE_YMD`（約定日（YYYYMMDD）） → `DWH_REPAY_SCHEDULE.DUE_DATE`（約定日。D06_040） → `DWH_DELINQUENCY_DAILY.OLDEST_DUE_DATE`（最も古い未収の約定日。D08_010）、`MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D08_010） → `DWH_DELINQUENCY_DAILY.DELINQ_DAYS`（延滞日数） → 延滞月数（`DWH_DELINQUENCY_DAILY.DELINQ_MONTHS`） → `MST_DELINQ_CLASS.FROM_MONTHS`（延滞月数（以上））・`TO_MONTHS`（延滞月数（未満。NULL は上限なし））の範囲で選ぶ → `MST_DELINQ_CLASS.DELINQ_CLASS`（延滞区分） → `DWH_DELINQUENCY_DAILY.DELINQ_CLASS`（延滞区分） → `RPT_DELINQ_DAILY_LIST.DELINQ_CLASS` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `延滞先一覧_<処理日>.csv` の 10 項目め | 1〜3. 3.24（`RPT_DELINQ_DAILY_LIST`）の `DELINQ_CLASS` の行のとおり。4. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D12U48 | 編集 | `plsql/pkg_delinq_calc.sql:91,105,114-116`、`plsql/prc_rpt_delinq_daily_list.sql:70`、`plsql/pkg_file_export.sql:124-126,131,324`、`plsql/pkg_file_export.sql:47-68` |
| 11 | 11（見出し `UNPAID_PRINCIPAL`） | 未収元金（円）【推測】 | 数字。元は `NUMBER(15)` | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）（約定元金）、受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】）（入金元金） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.SCHED_PRINCIPAL`（約定元金（円）） → `DWH_REPAY_SCHEDULE.SCHED_PRINCIPAL`（約定元金（円））（D06_040 の手順 1）、受信ファイル `ln_repay_result.dat` → `STG_LN_REPAY_RESULT.PAY_PRINCIPAL`（入金元金（円）） → `DWH_REPAY_RESULT.PAY_PRINCIPAL`（入金元金（円））（D06_030 の `PRC_DWH_REPAY_RESULT`） → `DWH_REPAY_SCHEDULE.PAID_PRINCIPAL`（入金済元金（円））（D06_040 の手順 2-3） → `DWH_DELINQUENCY_DAILY.UNPAID_PRINCIPAL`（未収元金（円））（D08_010） → `RPT_DELINQ_DAILY_LIST.UNPAID_PRINCIPAL` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `延滞先一覧_<処理日>.csv` の 11 項目め | 1〜6. 3.24（`RPT_DELINQ_DAILY_LIST`）の `UNPAID_PRINCIPAL` の行のとおり。7. `n`: `TO_CHAR(値, 'FM999999999999990.99999')` の右端の `.` を除く。NULL は空。 U17B8 | 編集 | `plsql/prc_dwh_repay_schedule.sql:42,50,59,75-83,87`、`plsql/prc_dwh_repay_result.sql:43,52-53`、`plsql/pkg_delinq_calc.sql:74,77-79,106`、`plsql/prc_rpt_delinq_daily_list.sql:71`、`plsql/pkg_file_export.sql:124-126,131,324`、`plsql/pkg_file_export.sql:47-68` |
| 12 | 12（見出し `UNPAID_INTEREST`） | 未収利息（円）【推測】 | 数字。元は `NUMBER(15)` | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）（約定利息）、受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】）（入金利息） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.SCHED_INTEREST`（約定利息（円）） → `DWH_REPAY_SCHEDULE.SCHED_INTEREST`（約定利息（円））（D06_040 の手順 1）、受信ファイル `ln_repay_result.dat` → `STG_LN_REPAY_RESULT.PAY_INTEREST`（入金利息（円）） → `DWH_REPAY_RESULT.PAY_INTEREST`（入金利息（円））（D06_030 の `PRC_DWH_REPAY_RESULT`） → `DWH_REPAY_SCHEDULE.PAID_INTEREST`（入金済利息（円））（D06_040 の手順 2-3） → `DWH_DELINQUENCY_DAILY.UNPAID_INTEREST`（未収利息（円））（D08_010） → `RPT_DELINQ_DAILY_LIST.UNPAID_INTEREST` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `延滞先一覧_<処理日>.csv` の 12 項目め | 1〜6. 3.24（`RPT_DELINQ_DAILY_LIST`）の `UNPAID_INTEREST` の行のとおり。7. `n`: `TO_CHAR(値, 'FM999999999999990.99999')` の右端の `.` を除く。NULL は空。 U17B8 | 編集 | `plsql/prc_dwh_repay_schedule.sql:43,51,59,75-83,88`、`plsql/prc_dwh_repay_result.sql:44,52-53`、`plsql/pkg_delinq_calc.sql:75,77-79,107`、`plsql/prc_rpt_delinq_daily_list.sql:72`、`plsql/pkg_file_export.sql:124-126,132,324`、`plsql/pkg_file_export.sql:47-68` |
| 13 | 13（見出し `PRINCIPAL_BAL`） | 元金残高（円）【推測】 | 数字。元は `NUMBER(15)` | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）、固定値 `0` | 受信ファイル `ln_balance.dat` → `STG_LN_BALANCE.PRINCIPAL_BAL`（元金残高（円）） → `DWH_LOAN_BALANCE_WK.PRINCIPAL_BAL`（元金残高（円）。D06_020 の `PRC_DWH_LOAN_BALANCE`） → `DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL`（元金残高（円）。パーティション交換） → 処理日・貸出番号で外部結合 → `RPT_DELINQ_DAILY_LIST.PRINCIPAL_BAL` → `write_delinq_daily`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `延滞先一覧_<処理日>.csv` の 13 項目め | 1〜3. 3.24（`RPT_DELINQ_DAILY_LIST`）の `PRINCIPAL_BAL` の行のとおり。4. `n`: `TO_CHAR(値, 'FM999999999999990.99999')` の右端の `.` を除く。NULL は空。 B31B6D10 | 編集 | `plsql/prc_dwh_loan_balance.sql:38-46,56,64-65,71-72`、`plsql/prc_rpt_delinq_daily_list.sql:73,85-87`、`plsql/pkg_file_export.sql:124-126,132,324`、`plsql/pkg_file_export.sql:47-68` |

項目は 3.1 と同じ 13 個で、同じ順（`plsql/pkg_file_export.sql:122-123,128-132`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 1. 受信・取り込み（D02_020・D03_020・D04_020） | 受信ファイルの行を STG_ の表に入れる。取り込み方（`APPEND`／`TRUNCATE`、`WHEN` で読み飛ばす行）は【不明】（制御ファイルが渡されていない）。読む側はどれも `PROC_DATE = 処理日` の行だけを使う | `PROC_DATE = 処理日` | `shell/load_cif.sh:60-63`、`shell/load_loan.sh:61-65`、`shell/load_acc.sh:62`、`plsql/pkg_dwh_loan_contract.sql:74`、`plsql/prc_dwh_repay_schedule.sql:45`、`plsql/prc_dwh_repay_result.sql:53` |
| 2. 貸出契約（D06_010） | 店ごとに `MERGE`。店の `MERGE` がエラーになると `WHEN OTHERS THEN NULL` で捨て、その店の当日の契約は反映されない（前の値のまま）。全件ファイルに無くなった契約も消さない D6 | 店番ごと、キー `LOAN_NO` | `plsql/pkg_dwh_loan_contract.sql:50-53,56-77,105-107` |
| 3. 返済実績（D06_030） | 当日分を全部登録する（同じキーの行を確かめない） | `PROC_DATE = 処理日` | `plsql/prc_dwh_repay_result.sql:35-53` |
| 4. 返済予定（D06_040） | 回ごとに `MERGE`（キー `LOAN_NO`・`SCHED_NO`）。入金済額・未収額は約定日が処理日 + 31 日以内の回だけ計算し直す。返済実績が 1 行も無い回は、入金済額と未収額が NULL になる（`約定額 − NULL` は NULL）。当日のファイルに無くなった回は消さない D7B8 | `t.LOAN_NO = s.LOAN_NO AND t.SCHED_NO = s.SCHED_NO`、`sc.DUE_DATE <= 処理日 + 31` | `plsql/prc_dwh_repay_schedule.sql:37-62,67-92` |
| 5. 延滞状況日次（D08_010）: 未収の回 | 減る: 約定日が処理日より前で、未収額が 0 より大きい回だけ。未収額が NULL の回（4 の返済実績が無い回）は外れる【事実】。未収額は入金損害金を含まない D7B9 | `s.DUE_DATE < 処理日 AND s.UNPAID_AMT > 0` | `plsql/pkg_delinq_calc.sql:76-78` |
| 6. 延滞状況日次: まとめ | まとまる: 回 1 件 1 行 → 貸出 1 件 1 行 | `GROUP BY s.LOAN_NO` | `plsql/pkg_delinq_calc.sql:79` |
| 7. 延滞状況日次: 契約 | 減る: 契約の状態が `'10'`（実行中）の貸出だけ（内部結合）B24 | `lc.LOAN_NO = u.loan_no AND lc.STATUS_CD = '10'` | `plsql/pkg_delinq_calc.sql:93-95` |
| 8. 延滞状況日次: 延滞区分 | 減る・増える: 延滞区分マスタの範囲と内部結合。範囲に隙間があれば行が落ち、重なれば 2 行になって主キーの重複でエラー D14 | `c.delinq_months_calc >= dc.FROM_MONTHS AND (dc.TO_MONTHS IS NULL OR c.delinq_months_calc < dc.TO_MONTHS)` | `plsql/pkg_delinq_calc.sql:114-116` |
| 9. 延滞状況日次: 当日パーティション | 当日パーティションを切り捨ててから入れる | 処理日 | `plsql/pkg_delinq_calc.sql:37-38,135` |
| 10. 延滞先日報（D10_010）: 起点 | 減る: 延滞状況日次の処理日の行だけ。等号なので処理日に時刻が入ると 1 行も合わない U48 | `d.BASE_DATE = 処理日` | `plsql/prc_rpt_delinq_daily_list.sql:90` |
| 11. 延滞先日報: 顧客（履歴）を外部結合 | 減らない。現在フラグ `'1'` の行が顧客に 2 行以上あれば増え、主キーの重複でエラー U13。顧客番号の形の違い（3.24 の #4）で結び付かない行も外されない | `cu.CUST_NO = d.CUST_NO AND cu.CURRENT_FLG = '1'` | `plsql/prc_rpt_delinq_daily_list.sql:79-81` |
| 12. 延滞先日報: 顧客連絡先・貸出残高日次・融資商品マスタを外部結合 | 減らない・増えない（主キーで 1 行以下） | `ct.CUST_NO = d.CUST_NO AND ct.ADDR_SEQ = 1`、`bl.BASE_DATE = 処理日 AND bl.LOAN_NO = d.LOAN_NO`、`pr.PRODUCT_CD = d.PRODUCT_CD` | `plsql/prc_rpt_delinq_daily_list.sql:82-89`、`ddl/04_dwh.sql:70,168`、`ddl/01_mst.sql:39` |
| 13. 延滞先日報: 死亡・解散 | 外さない（督促リストとは違い、死亡・解散フラグで外す条件は無い）B32 | — | `plsql/prc_rpt_delinq_daily_list.sql:78-90` |
| 14. 延滞先日報: 削除 | 登録の前に当日分の既存行を全部消す。過去の処理日の行は消さずに残る U45 | `BASE_DATE = 処理日` | `plsql/prc_rpt_delinq_daily_list.sql:43-44` |
| 15. 書き出し（D10_030） | 減る: `RPT_DELINQ_DAILY_LIST` の処理日の行だけを読む（3.1 とは別の問い合わせで、同じ `RUN` の中で読む）。並べ替える | `BASE_DATE = g_proc_date`、`ORDER BY BRANCH_CD, DELINQ_DAYS DESC, LOAN_NO` | `plsql/pkg_file_export.sql:124-126,324` |
| 16. 書き出しの失敗 | 共有フォルダに書けないと `RUN` 全体が異常で終わる。このファイルは作られない、または途中までになる【推測】B34 | — | `plsql/pkg_file_export.sql:324,363-370` |
| 17. 残し方 | 日付つきの名前で毎日 1 本ずつ増え、消す処理は入力に無い B33 | — | `plsql/pkg_file_export.sql:23,323-324` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D6、D9、B30、D18、B29、U48、B8、D12、U17、B31、B6、D10、B36、U25、U27 ／ 関わる番号（行の有無）: D6、D7、B8、B9、B24、D14、U48、U13、B32、U45、B33、B34、U27

### 3.3 collection_notice_<処理日>.csv（督促リストファイル【推測】）

- **作るジョブとサブプログラム**: `D10_030` の `PKG_FILE_EXPORT.RUN`（引数 `DAILY`）→ `write_collection`（`plsql/pkg_file_export.sql:141-161,326-328`）。もとの表 `RPT_COLLECTION_NOTICE`（督促リスト）は `D10_020` の `PRC_RPT_COLLECTION_NOTICE`（督促リスト作成）が、`D09_030` の `PRC_MRT_COLLECTION_LIST`（督促対象抽出）が作る `MRT_COLLECTION_LIST`（督促対象）から作る（3.25）。送るのは `D10_040`・`D10_050`。
- **出力の単位と並び順**: `RPT_COLLECTION_NOTICE` の処理日の行 1 行を 1 行に書く（督促対象の貸出 1 件 1 行。死亡・解散の顧客を除く）。並びは `BRANCH_CD`（取扱店番）、`COLLECTION_STAGE`（督促段階）の降順、`LOAN_NO`（貸出番号）（`plsql/pkg_file_export.sql:149-151`）。受け取る側が頼っているかは【不明】。
- **レイアウト**: 区切りは `,`、文字列の項目は `"` で囲む（`q`）、数値（`n`）と日付（`d`）は囲まない。1 行目は見出し行（`open_csv`）。トレーラーは無い。行は `UTL_FILE.PUT_LINE` で書く。文字コードはヘッダーのコメントで UTF-8（`plsql/pkg_file_export.sql:17`）。行の終わりの文字は LF と考えられる【推測】（製品の標準の動きとして）。同じ名前のファイルがあれば置き換える【推測】（`'w'` で開く。`plsql/pkg_file_export.sql:81`）。文字コード・行の終わり・最後の行の改行は【不明】U27。見出し行は `BASE_DATE,BRANCH_CD,LOAN_NO,CUST_NAME_KANJI,CUST_NAME_KANA,TEL_NO,MOBILE_NO,ADDRESS,OLDEST_DUE_DATE,UNPAID_AMT,COLLECTION_STAGE,PAY_ACC_NO,DEPOSIT_BAL`（`plsql/pkg_file_export.sql:146-148`）。ファイル名は `'collection_notice_'` に処理日の `TO_CHAR(…, 'YYYYMMDD')` と `'.csv'` をつないだもの（`plsql/pkg_file_export.sql:313,326`）。明細の行数を `CTL_FILE_SEND.RECORD_CNT` に登録する（`plsql/pkg_file_export.sql:158,328`）。
- **置き場所**: `DIR_CDWH_SEND`（`/cdwh/send`。`ddl/00_directory.sql:10`）。`send_file.sh` が HULFT `CDWHS02`（営業店システム。`data/hulft/hulft_snd.prm:18-26`）で送り、成功したら `/cdwh/send/done` に移す（`shell/send_file.sh:39,77-84`）。

#### 流れの図

```mermaid
flowchart LR
  CAL[(MST_CALENDAR<br/>カレンダー)] --> D01[D01_010<br/>PRC_SET_PROC_DATE] --> PD[(CTL_PROC_DATE<br/>処理日付管理)]
  F04[/ln_contract.dat<br/>貸出契約ファイル/] --> S04[(STG_LN_CONTRACT)] --> D0610[D06_010<br/>PKG_DWH_LOAN_CONTRACT.RUN] --> LC[(DWH_LOAN_CONTRACT<br/>貸出契約)]
  F06[/ln_repay_sched.dat<br/>返済予定ファイル/] --> S06[(STG_LN_REPAY_SCHED)] --> D0640[D06_040<br/>PRC_DWH_REPAY_SCHEDULE]
  F07[/ln_repay_result.dat<br/>返済実績ファイル/] --> S07[(STG_LN_REPAY_RESULT)] --> D0630[D06_030<br/>PRC_DWH_REPAY_RESULT] --> RR[(DWH_REPAY_RESULT<br/>返済実績)] --> D0640
  D0640 --> RS[(DWH_REPAY_SCHEDULE<br/>返済予定)]
  F10[/acc_balance.dat<br/>預金残高ファイル/] --> S10[(STG_ACC_BALANCE)] --> D0710[D07_010<br/>PRC_DWH_DEPOSIT_BALANCE] --> DB[(DWH_DEPOSIT_BALANCE<br/>預金残高日次)]
  F01[/cif_customer.dat<br/>顧客基本ファイル/] --> S01[(STG_CIF_CUSTOMER)] --> D0510[D05_010<br/>PKG_DWH_CUSTOMER.RUN] --> CU[(DWH_CUSTOMER<br/>顧客（履歴）)]
  F02[/cif_address.dat<br/>顧客住所・連絡先ファイル/] --> S02[(STG_CIF_ADDRESS)] --> D0520[D05_020<br/>PRC_DWH_CUSTOMER_CONTACT] --> CT[(DWH_CUSTOMER_CONTACT<br/>顧客連絡先)]
  RS --> D0810[D08_010<br/>PKG_DELINQ_CALC.CALC_DELINQUENCY]
  LC --> D0810
  DC[(MST_DELINQ_CLASS<br/>延滞区分マスタ)] --> D0810
  PD --> D0810 --> DD[(DWH_DELINQUENCY_DAILY<br/>延滞状況日次)]
  DD --> D0930[D09_030<br/>PRC_MRT_COLLECTION_LIST]
  RR --> D0930
  DB --> D0930
  PRM[(CTL_PARAM<br/>パラメータ)] --> D0930
  PD --> D0930 --> ML[(MRT_COLLECTION_LIST<br/>督促対象)]
  ML --> D1020[D10_020<br/>PRC_RPT_COLLECTION_NOTICE]
  CU --> D1020
  CT --> D1020
  PD --> D1020
  SEQ([SEQ_CTL_RUN_ID・SYSTIMESTAMP]) --> D1020
  D1020 --> RC[(RPT_COLLECTION_NOTICE<br/>督促リスト)]
  RC --> D1030[D10_030<br/>PKG_FILE_EXPORT.RUN<br/>write_collection]
  D1030 --> OUT[/collection_notice_処理日.csv<br/>督促リストファイル<br/>/cdwh/send/]
  D1030 --> FS[(CTL_FILE_SEND<br/>送信ファイル管理)]
  OUT --> D1040[D10_040<br/>send_verify.sh] --> D1050[D10_050<br/>send_file.sh] --> H[/HULFT CDWHS02<br/>営業店システム/]
```

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1（見出し `BASE_DATE`） | 基準日【推測】 | 文字 10（`YYYY-MM-DD`）。元は `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D09_030） → `MRT_COLLECTION_LIST.BASE_DATE`（基準日） → `RPT_COLLECTION_NOTICE.BASE_DATE` → `write_collection`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `collection_notice_<処理日>.csv` の 1 項目め | 1〜3. 3.25（`RPT_COLLECTION_NOTICE`）の `BASE_DATE` の行のとおり。4. `d`: `TO_CHAR(値, 'YYYY-MM-DD')`。引用符で囲まない。 B36 | 編集 | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:66-78`、`plsql/prc_mrt_collection_list.sql:32,91,116`、`plsql/prc_rpt_collection_notice.sql:33,55,79`、`plsql/pkg_file_export.sql:149-151,153,326`、`plsql/pkg_file_export.sql:47-68` |
| 2 | 2（見出し `BRANCH_CD`） | 取扱店番【推測】 | 引用符つき文字。元は `VARCHAR2(4)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.BRANCH_CD`（取扱店番） → `DWH_LOAN_CONTRACT.BRANCH_CD`（取扱店番。D06_010 の `PKG_DWH_LOAN_CONTRACT.RUN`） → `DWH_DELINQUENCY_DAILY.BRANCH_CD`（取扱店番。D08_010 の `PKG_DELINQ_CALC.CALC_DELINQUENCY`） → `MRT_COLLECTION_LIST.BRANCH_CD`（取扱店番。D09_030 の `PRC_MRT_COLLECTION_LIST`） → `RPT_COLLECTION_NOTICE.BRANCH_CD` → `write_collection`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `collection_notice_<処理日>.csv` の 2 項目め | 1〜5. 3.25（`RPT_COLLECTION_NOTICE`）の `BRANCH_CD` の行のとおり。6. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D6 | 編集 | `plsql/pkg_dwh_loan_contract.sql:60,74-75,80,98,105-107`、`plsql/pkg_delinq_calc.sql:85,100`、`plsql/prc_mrt_collection_list.sql:94`、`plsql/prc_rpt_collection_notice.sql:56`、`plsql/pkg_file_export.sql:149-151,153,326`、`plsql/pkg_file_export.sql:47-68` |
| 3 | 3（見出し `LOAN_NO`） | 貸出番号【推測】 | 引用符つき文字。元は `VARCHAR2(14)` | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.LOAN_NO`（貸出番号） → `DWH_REPAY_SCHEDULE.LOAN_NO`（貸出番号。D06_040 の `PRC_DWH_REPAY_SCHEDULE`） → `DWH_DELINQUENCY_DAILY.LOAN_NO`（貸出番号。D08_010。`DWH_LOAN_CONTRACT.LOAN_NO`（貸出番号）と一致する行だけ） → `MRT_COLLECTION_LIST.LOAN_NO`（貸出番号。D09_030 の `PRC_MRT_COLLECTION_LIST`） → `RPT_COLLECTION_NOTICE.LOAN_NO` → `write_collection`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `collection_notice_<処理日>.csv` の 3 項目め | 1〜5. 3.25（`RPT_COLLECTION_NOTICE`）の `LOAN_NO` の行のとおり。6. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 | 編集 | `plsql/prc_dwh_repay_schedule.sql:39,44-47,59`、`plsql/pkg_delinq_calc.sql:72,79,83,93-94,98`、`plsql/prc_mrt_collection_list.sql:92`、`plsql/prc_rpt_collection_notice.sql:57`、`plsql/pkg_file_export.sql:149-151,153,326`、`plsql/pkg_file_export.sql:47-68` |
| 4 | 4（見出し `CUST_NAME_KANJI`） | 氏名・名称（漢字）【推測】 | 引用符つき文字。元は `VARCHAR2(120)` | 受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】）。結び付けるキーは 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）（顧客番号） | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.CUST_NAME_KANJI`（氏名・名称（漢字）） → `DWH_CUSTOMER.CUST_NAME_KANJI`（氏名・名称（漢字）。D05_010 の `PKG_DWH_CUSTOMER.RUN`） → 顧客番号（`MRT_COLLECTION_LIST.CUST_NO`（顧客番号。`DWH_DELINQUENCY_DAILY.CUST_NO` を D09_030 がそのまま写したもの））と現在フラグ `'1'` で外部結合 → `RPT_COLLECTION_NOTICE.CUST_NAME_KANJI` → `write_collection`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `collection_notice_<処理日>.csv` の 4 項目め | 1〜4. 3.25（`RPT_COLLECTION_NOTICE`）の `CUST_NAME_KANJI` の行のとおり。5. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D9D9B30U25 | 編集 | `plsql/pkg_dwh_customer.sql:118,137,153-156`、`plsql/prc_rpt_collection_notice.sql:58`、`plsql/prc_mrt_collection_list.sql:93`、`plsql/prc_rpt_collection_notice.sql:73-75`、`plsql/pkg_file_export.sql:149-151,154,326`、`plsql/pkg_file_export.sql:47-68` |
| 5 | 5（見出し `CUST_NAME_KANA`） | 氏名・名称（カナ）【推測】 | 引用符つき文字。元は `VARCHAR2(120)` | 受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】）。結び付けるキーは 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）（顧客番号） | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.CUST_NAME_KANA`（氏名・名称（カナ）） → `DWH_CUSTOMER.CUST_NAME_KANA`（氏名・名称（カナ）。D05_010 の `PKG_DWH_CUSTOMER.RUN`） → 顧客番号（`MRT_COLLECTION_LIST.CUST_NO`（顧客番号。`DWH_DELINQUENCY_DAILY.CUST_NO` を D09_030 がそのまま写したもの））と現在フラグ `'1'` で外部結合 → `RPT_COLLECTION_NOTICE.CUST_NAME_KANA` → `write_collection`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `collection_notice_<処理日>.csv` の 5 項目め | 1〜4. 3.25（`RPT_COLLECTION_NOTICE`）の `CUST_NAME_KANA` の行のとおり。5. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D9D9B30U25 | 編集 | `plsql/pkg_dwh_customer.sql:119,138,153-156`、`plsql/prc_rpt_collection_notice.sql:59`、`plsql/prc_mrt_collection_list.sql:93`、`plsql/prc_rpt_collection_notice.sql:73-75`、`plsql/pkg_file_export.sql:149-151,154,326`、`plsql/pkg_file_export.sql:47-68` |
| 6 | 6（見出し `TEL_NO`） | 電話番号【推測】 | 引用符つき文字。元は `VARCHAR2(15)` | 受信ファイル `cif_address.dat`（HULFT `CDWHR02`、顧客管理）の項目（位置【不明】）。結び付けるキーは 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）（顧客番号） | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.TEL_NO`（電話番号） → `DWH_CUSTOMER_CONTACT.TEL_NO`（電話番号）（D05_020 の `PRC_DWH_CUSTOMER_CONTACT`） → 顧客番号（`MRT_COLLECTION_LIST.CUST_NO`（顧客番号。`DWH_DELINQUENCY_DAILY.CUST_NO` を D09_030 がそのまま写したもの））と住所連番 1 で外部結合 → `RPT_COLLECTION_NOTICE.TEL_NO` → `write_collection`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `collection_notice_<処理日>.csv` の 6 項目め | 1〜3. 3.25（`RPT_COLLECTION_NOTICE`）の `TEL_NO` の行のとおり。4. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D9D9B30 | 編集 | `plsql/prc_dwh_customer_contact.sql:46-47,56,63,69,81`、`plsql/prc_rpt_collection_notice.sql:60`、`plsql/prc_mrt_collection_list.sql:93`、`plsql/prc_rpt_collection_notice.sql:76-78`、`plsql/pkg_file_export.sql:149-151,154,326`、`plsql/pkg_file_export.sql:47-68` |
| 7 | 7（見出し `MOBILE_NO`） | 携帯電話番号【推測】 | 引用符つき文字。元は `VARCHAR2(15)` | 受信ファイル `cif_address.dat`（HULFT `CDWHR02`、顧客管理）の項目（位置【不明】）。結び付けるキーは 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）（顧客番号） | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.MOBILE_NO`（携帯電話番号） → `DWH_CUSTOMER_CONTACT.MOBILE_NO`（携帯電話番号）（D05_020 の `PRC_DWH_CUSTOMER_CONTACT`） → 顧客番号（`MRT_COLLECTION_LIST.CUST_NO`（顧客番号。`DWH_DELINQUENCY_DAILY.CUST_NO` を D09_030 がそのまま写したもの））と住所連番 1 で外部結合 → `RPT_COLLECTION_NOTICE.MOBILE_NO` → `write_collection`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `collection_notice_<処理日>.csv` の 7 項目め | 1〜3. 3.25（`RPT_COLLECTION_NOTICE`）の `MOBILE_NO` の行のとおり。4. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D9D9B30 | 編集 | `plsql/prc_dwh_customer_contact.sql:46-47,57,63,70,81`、`plsql/prc_rpt_collection_notice.sql:61`、`plsql/prc_mrt_collection_list.sql:93`、`plsql/prc_rpt_collection_notice.sql:76-78`、`plsql/pkg_file_export.sql:149-151,155,326`、`plsql/pkg_file_export.sql:47-68` |
| 8 | 8（見出し `ADDRESS`） | 住所【推測】 | 引用符つき文字。元は `VARCHAR2(400)` | 受信ファイル `cif_address.dat`（HULFT `CDWHR02`、顧客管理）の項目（位置【不明】）（住所1・住所2 の 2 項目）。結び付けるキーは 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）（顧客番号） | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.ADDRESS1`（住所1（都道府県・市区町村））・`STG_CIF_ADDRESS.ADDRESS2`（住所2（番地・建物）） → `DWH_CUSTOMER_CONTACT.ADDRESS1`（住所1）・`DWH_CUSTOMER_CONTACT.ADDRESS2`（住所2）（D05_020 の `PRC_DWH_CUSTOMER_CONTACT`） → 顧客番号（`MRT_COLLECTION_LIST.CUST_NO`（顧客番号。`DWH_DELINQUENCY_DAILY.CUST_NO` を D09_030 がそのまま写したもの））と住所連番 1 で外部結合 → `RPT_COLLECTION_NOTICE.ADDRESS` → `write_collection`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `collection_notice_<処理日>.csv` の 8 項目め | 1〜4. 3.25（`RPT_COLLECTION_NOTICE`）の `ADDRESS` の行のとおり。5. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 D18B29D9D9B30U25 | 編集 | `plsql/prc_dwh_customer_contact.sql:54-55,67-68,80`、`plsql/prc_mrt_collection_list.sql:93`、`plsql/prc_rpt_collection_notice.sql:62,76-78`、`ddl/04_dwh.sql:60-61`、`ddl/06_rpt.sql:55`、`plsql/pkg_file_export.sql:149-151,155,326`、`plsql/pkg_file_export.sql:47-68` |
| 9 | 9（見出し `OLDEST_DUE_DATE`） | 最も古い未収の約定日【推測】 | 文字 10（`YYYY-MM-DD`）。元は `DATE` | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）（約定日） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.DUE_YMD`（約定日（YYYYMMDD）） → `DWH_REPAY_SCHEDULE.DUE_DATE`（約定日。D06_040） → `DWH_DELINQUENCY_DAILY.OLDEST_DUE_DATE`（最も古い未収の約定日。D08_010） → `MRT_COLLECTION_LIST.OLDEST_DUE_DATE`（最も古い未収の約定日。D09_030 の `PRC_MRT_COLLECTION_LIST`） → `RPT_COLLECTION_NOTICE.OLDEST_DUE_DATE` → `write_collection`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `collection_notice_<処理日>.csv` の 9 項目め | 1〜5. 3.25（`RPT_COLLECTION_NOTICE`）の `OLDEST_DUE_DATE` の行のとおり。6. `d`: `TO_CHAR(値, 'YYYY-MM-DD')`。引用符で囲まない。 B8B36 | 編集 | `plsql/prc_dwh_repay_schedule.sql:41,49,59`、`plsql/pkg_delinq_calc.sql:73,77-79,102`、`plsql/prc_mrt_collection_list.sql:95`、`plsql/prc_rpt_collection_notice.sql:63`、`plsql/pkg_file_export.sql:149-151,155,326`、`plsql/pkg_file_export.sql:47-68` |
| 10 | 10（見出し `UNPAID_AMT`） | 未収額（円）【推測】 | 数字。元は `NUMBER(15)` | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）（約定元金・約定利息）、受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】）（入金元金・入金利息） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.SCHED_PRINCIPAL`（約定元金（円）） → `DWH_REPAY_SCHEDULE.SCHED_PRINCIPAL`（約定元金（円））（D06_040 の手順 1）、受信ファイル `ln_repay_result.dat` → `STG_LN_REPAY_RESULT.PAY_PRINCIPAL`（入金元金（円）） → `DWH_REPAY_RESULT.PAY_PRINCIPAL`（入金元金（円））（D06_030 の `PRC_DWH_REPAY_RESULT`） → `DWH_REPAY_SCHEDULE.PAID_PRINCIPAL`（入金済元金（円））（D06_040 の手順 2-3） → `DWH_DELINQUENCY_DAILY.UNPAID_PRINCIPAL`（未収元金（円））（D08_010）、受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.SCHED_INTEREST`（約定利息（円）） → `DWH_REPAY_SCHEDULE.SCHED_INTEREST`（約定利息（円））（D06_040 の手順 1）、受信ファイル `ln_repay_result.dat` → `STG_LN_REPAY_RESULT.PAY_INTEREST`（入金利息（円）） → `DWH_REPAY_RESULT.PAY_INTEREST`（入金利息（円））（D06_030 の `PRC_DWH_REPAY_RESULT`） → `DWH_REPAY_SCHEDULE.PAID_INTEREST`（入金済利息（円））（D06_040 の手順 2-3） → `DWH_DELINQUENCY_DAILY.UNPAID_INTEREST`（未収利息（円））（D08_010） → `MRT_COLLECTION_LIST.UNPAID_AMT`（未収額（円）。D09_030 の `PRC_MRT_COLLECTION_LIST`） → `RPT_COLLECTION_NOTICE.UNPAID_AMT` → `write_collection`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `collection_notice_<処理日>.csv` の 10 項目め | 1〜3. 3.25（`RPT_COLLECTION_NOTICE`）の `UNPAID_AMT` の行のとおり。4. `n`: `TO_CHAR(値, 'FM999999999999990.99999')` の右端の `.` を除く。NULL は空。 U17B8 | 編集 | `plsql/prc_dwh_repay_schedule.sql:42-43,50-51,75-83,87-88`、`plsql/prc_dwh_repay_result.sql:43-44`、`plsql/pkg_delinq_calc.sql:74-79,106-107`、`plsql/prc_mrt_collection_list.sql:97`、`plsql/prc_rpt_collection_notice.sql:64`、`plsql/pkg_file_export.sql:149-151,156,326`、`plsql/pkg_file_export.sql:47-68` |
| 11 | 11（見出し `COLLECTION_STAGE`） | 督促段階【推測】 | 引用符つき文字。元は `VARCHAR2(1)` | `CTL_PARAM.PARAM_VALUE`（値。群 `COLLECTION` のキー `STAGE2_DAYS`・`STAGE3_DAYS`・`STAGE4_DAYS`）、固定値 `'1'`〜`'4'`、延滞日数の入口（3.24 の #9 と同じ: `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行）、受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.DUE_YMD`（約定日（YYYYMMDD）） → `DWH_REPAY_SCHEDULE.DUE_DATE`（約定日。D06_040） → `DWH_DELINQUENCY_DAILY.OLDEST_DUE_DATE`（最も古い未収の約定日。D08_010）、`MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D08_010） → `DWH_DELINQUENCY_DAILY.DELINQ_DAYS`（延滞日数）、`CTL_PARAM.PARAM_VALUE`（値） → `GET_PARAM`（D09_030） → 境界日数の変数 → `MRT_COLLECTION_LIST.COLLECTION_STAGE`（督促段階（1:電話 2:文書 3:訪問 4:本部移管）。D09_030 の `PRC_MRT_COLLECTION_LIST`） → `RPT_COLLECTION_NOTICE.COLLECTION_STAGE` → `write_collection`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `collection_notice_<処理日>.csv` の 11 項目め | 1〜4. 3.25（`RPT_COLLECTION_NOTICE`）の `COLLECTION_STAGE` の行のとおり。5. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 U19U48 | 編集 | `plsql/pkg_ctl_common.sql:98-111`、`plsql/prc_mrt_collection_list.sql:35-37,96,98-103`、`plsql/prc_rpt_collection_notice.sql:65`、`plsql/00_param.sql:24-26`、`plsql/pkg_file_export.sql:149-151,156,326`、`plsql/pkg_file_export.sql:47-68` |
| 12 | 12（見出し `PAY_ACC_NO`） | 引落口座番号【推測】 | 引用符つき文字。元は `VARCHAR2(10)` | 受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】）（引落口座番号。選ぶ順に入金日・取引通番も使う）、処理日（`MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行）） | 受信ファイル `ln_repay_result.dat` → `STG_LN_REPAY_RESULT.PAY_ACC_NO`（引落口座番号）・`PAY_YMD`（入金日（YYYYMMDD））・`TXN_SEQ`（取引通番） → `DWH_REPAY_RESULT.PAY_ACC_NO`（引落口座番号）・`PAY_DATE`（入金日）・`TXN_SEQ`（取引通番）（D06_030） → 貸出ごとの最新の 1 行（D09_030 の `PRC_MRT_COLLECTION_LIST` の `last_pay`） → `MRT_COLLECTION_LIST.PAY_ACC_NO`（引落口座番号。D09_030 の `PRC_MRT_COLLECTION_LIST`） → `RPT_COLLECTION_NOTICE.PAY_ACC_NO` → `write_collection`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `collection_notice_<処理日>.csv` の 12 項目め | 1〜6. 3.25（`RPT_COLLECTION_NOTICE`）の `PAY_ACC_NO` の行のとおり。7. `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`。 B26U21 | 編集 | `plsql/prc_dwh_repay_result.sql:39,42,46,52-53`、`plsql/prc_mrt_collection_list.sql:40,72-90,104,111-112`、`plsql/prc_rpt_collection_notice.sql:66`、`plsql/pkg_file_export.sql:149-151,156,326`、`plsql/pkg_file_export.sql:47-68` |
| 13 | 13（見出し `DEPOSIT_BAL`） | 引落口座残高（円）【推測】 | 数字。元は `NUMBER(15)` | 受信ファイル `acc_balance.dat`（HULFT `CDWHR10`、勘定系）の項目（位置【不明】）（残高）。結び付けるキーは #12 の入口（引落口座番号） | 受信ファイル `acc_balance.dat` → `STG_ACC_BALANCE.BALANCE`（残高（円））（キー `STG_ACC_BALANCE.ACC_NO`（口座番号（店番＋科目＋口座））、条件 `CLOSE_YMD`（解約日（YYYYMMDD））） → `DWH_DEPOSIT_BALANCE.BALANCE`（残高（円）。D07_010 の `PRC_DWH_DEPOSIT_BALANCE`） → 処理日・`DWH_DEPOSIT_BALANCE.ACC_NO`（口座番号）= #12 の口座番号で外部結合 → `MRT_COLLECTION_LIST.DEPOSIT_BAL`（引落口座残高（円）。D09_030 の `PRC_MRT_COLLECTION_LIST`） → `RPT_COLLECTION_NOTICE.DEPOSIT_BAL` → `write_collection`（D10_030 の `PKG_FILE_EXPORT.RUN`。処理日の行を読む） → `collection_notice_<処理日>.csv` の 13 項目め | 1〜4. 3.25（`RPT_COLLECTION_NOTICE`）の `DEPOSIT_BAL` の行のとおり。5. `n`: `TO_CHAR(値, 'FM999999999999990.99999')` の右端の `.` を除く。NULL は空。 B26U21B14B15U10B36 | 編集 | `plsql/prc_dwh_deposit_balance.sql:44-49,55-57`、`plsql/prc_mrt_collection_list.sql:105,113-115`、`plsql/prc_rpt_collection_notice.sql:67`、`ddl/04_dwh.sql:418`、`plsql/pkg_file_export.sql:149-151,157,326`、`plsql/pkg_file_export.sql:47-68` |

見出しの 13 個と連結の 13 個は同じ順で対になる（`plsql/pkg_file_export.sql:147-148,153-157`）。`RPT_COLLECTION_NOTICE` の監査の 4 列は書き出さない。顧客番号は督促リストにもこのファイルにも無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 1. 受信・取り込み（D02_020・D03_020・D04_020） | 受信ファイルの行を STG_ の表に入れる。取り込み方（`APPEND`／`TRUNCATE`、`WHEN` で読み飛ばす行）は【不明】（制御ファイルが渡されていない）。読む側はどれも `PROC_DATE = 処理日` の行だけを使う | `PROC_DATE = 処理日` | `shell/load_cif.sh:60-63`、`shell/load_loan.sh:61-65`、`shell/load_acc.sh:62`、`plsql/pkg_dwh_loan_contract.sql:74`、`plsql/prc_dwh_repay_schedule.sql:45`、`plsql/prc_dwh_repay_result.sql:53` |
| 2. 貸出契約（D06_010） | 店ごとに `MERGE`。店の `MERGE` がエラーになると `WHEN OTHERS THEN NULL` で捨て、その店の当日の契約は反映されない（前の値のまま）。全件ファイルに無くなった契約も消さない D6 | 店番ごと、キー `LOAN_NO` | `plsql/pkg_dwh_loan_contract.sql:50-53,56-77,105-107` |
| 3. 返済実績（D06_030） | 当日分を全部登録する（同じキーの行を確かめない） | `PROC_DATE = 処理日` | `plsql/prc_dwh_repay_result.sql:35-53` |
| 4. 返済予定（D06_040） | 回ごとに `MERGE`（キー `LOAN_NO`・`SCHED_NO`）。入金済額・未収額は約定日が処理日 + 31 日以内の回だけ計算し直す。返済実績が 1 行も無い回は、入金済額と未収額が NULL になる（`約定額 − NULL` は NULL）。当日のファイルに無くなった回は消さない D7B8 | `t.LOAN_NO = s.LOAN_NO AND t.SCHED_NO = s.SCHED_NO`、`sc.DUE_DATE <= 処理日 + 31` | `plsql/prc_dwh_repay_schedule.sql:37-62,67-92` |
| 5. 延滞状況日次（D08_010）: 未収の回 | 減る: 約定日が処理日より前で、未収額が 0 より大きい回だけ。未収額が NULL の回（4 の返済実績が無い回）は外れる【事実】。未収額は入金損害金を含まない D7B9 | `s.DUE_DATE < 処理日 AND s.UNPAID_AMT > 0` | `plsql/pkg_delinq_calc.sql:76-78` |
| 6. 延滞状況日次: まとめ | まとまる: 回 1 件 1 行 → 貸出 1 件 1 行 | `GROUP BY s.LOAN_NO` | `plsql/pkg_delinq_calc.sql:79` |
| 7. 延滞状況日次: 契約 | 減る: 契約の状態が `'10'`（実行中）の貸出だけ（内部結合）B24 | `lc.LOAN_NO = u.loan_no AND lc.STATUS_CD = '10'` | `plsql/pkg_delinq_calc.sql:93-95` |
| 8. 延滞状況日次: 延滞区分 | 減る・増える: 延滞区分マスタの範囲と内部結合。範囲に隙間があれば行が落ち、重なれば 2 行になって主キーの重複でエラー D14 | `c.delinq_months_calc >= dc.FROM_MONTHS AND (dc.TO_MONTHS IS NULL OR c.delinq_months_calc < dc.TO_MONTHS)` | `plsql/pkg_delinq_calc.sql:114-116` |
| 9. 延滞状況日次: 当日パーティション | 当日パーティションを切り捨ててから入れる | 処理日 | `plsql/pkg_delinq_calc.sql:37-38,135` |
| 10. 督促対象（D09_030）: 前回分 | 表の全件を `TRUNCATE` で消す（当日分だけ持つ） | — | `plsql/prc_mrt_collection_list.sql:45` |
| 11. 督促対象: 引落口座の別の流れ | 減る: 返済実績を入金日が処理月の月初日の 12 か月前の月初日以後で、当日の延滞状況にある貸出だけに絞る。まとまる: 貸出ごとに最新の 1 行 B26U21 | `rr.PAY_DATE >= ADD_MONTHS(TRUNC(処理日,'MM'),-12) AND rr.LOAN_NO IN (当日の延滞状況)`、`ROW_NUMBER() … = 1` | `plsql/prc_mrt_collection_list.sql:40,72-90` |
| 12. 督促対象: 起点 | 減る: 延滞状況日次の処理日の行だけ。延滞日数などで外す条件は無く、全件が入る B25 | `d.BASE_DATE = 処理日` | `plsql/prc_mrt_collection_list.sql:110,116` |
| 13. 督促対象: 引落口座・預金残高を外部結合 | 増えない（11 の結果は貸出 1 件に 1 行以下、預金残高は主キー `BASE_DATE, ACC_NO`） | `lp.loan_no = d.LOAN_NO`、`db.BASE_DATE = 処理日 AND db.ACC_NO = lp.pay_acc_no` | `plsql/prc_mrt_collection_list.sql:111-115`、`ddl/04_dwh.sql:418` |
| 14. 督促リスト（D10_020）: 起点 | 減る: 督促対象の処理日の行だけ U48 | `ml.BASE_DATE = 処理日` | `plsql/prc_rpt_collection_notice.sql:79` |
| 15. 督促リスト: 顧客（履歴）・顧客連絡先を外部結合 | 減らない。現在の行が 2 行以上ある顧客がいれば増え、主キーの重複でエラー U13 | `cu.CUST_NO = ml.CUST_NO AND cu.CURRENT_FLG = '1'`、`ct.CUST_NO = ml.CUST_NO AND ct.ADDR_SEQ = 1` | `plsql/prc_rpt_collection_notice.sql:73-78` |
| 16. 督促リスト: 死亡・解散を外す | 減る: 現在の行の死亡・解散フラグが `'1'` の行を外す。現在の行が見つからない行は `NVL` で `'0'` になり残る。督促対象の顧客番号は先頭のゼロが落ちていると考えられる【推測】ので、先頭がゼロの顧客は死亡・解散でも外れずに載ると考えられる【推測】D9D9B30 | `NVL(cu.DECEASED_FLG, '0') <> '1'` | `plsql/prc_rpt_collection_notice.sql:80`、`plsql/prc_mrt_collection_list.sql:93`、`plsql/pkg_delinq_calc.sql:84,99` |
| 17. 督促リスト: 削除 | 登録の前に当日分の既存行を全部消す。過去の処理日の行は残る U45 | `BASE_DATE = 処理日` | `plsql/prc_rpt_collection_notice.sql:43-44` |
| 18. 書き出し（D10_030） | 減る: `RPT_COLLECTION_NOTICE` の処理日の行だけを読む。並べ替える | `BASE_DATE = g_proc_date`、`ORDER BY BRANCH_CD, COLLECTION_STAGE DESC, LOAN_NO` | `plsql/pkg_file_export.sql:149-151` |
| 19. 書き出しの順 | 共有フォルダへの書き出し（3.2）の後に書く。3.2 で失敗すると、このファイルは書かれず、登録もされない B34 | — | `plsql/pkg_file_export.sql:324-328,363-370` |
| 20. 件数確認・送信（D10_040・D10_050） | 処理日・未送信の行のファイルだけを照合し、送る。送ったら移す | `PROC_DATE = 処理日 AND SEND_STATUS = '0'`、ファイル名の形 | `shell/send_verify.sh:20,32-33,46`、`shell/send_file.sh:39,56-57,69-84` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D6、D9、B30、D18、B29、B8、U17、U19、U48、B26、U21、B14、B15、U10、B36、U25、U27 ／ 関わる番号（行の有無）: D6、D7、B8、B9、B24、D14、B26、U21、B25、U48、U13、D9、B30、U45、B34、D30、U27

### 3.4 risk_loan_<対象月>.csv（リスク管理債権ファイル【推測】）

- **作るジョブとサブプログラム**: `M04_060`（`PKG_FILE_EXPORT.RUN('M04_060','MONTHLY_REG')`、`jobnet/CDWH_MONTH_RPT.txt:202-208`）の `write_risk_loan`（`plsql/pkg_file_export.sql:166-183`）。ファイル名は `'risk_loan_' || TO_CHAR(GET_PROC_MONTH,'YYYYMM') || '.csv'`（`:312,314,332`）。`M04_060` は `M04_010`〜`M04_050` の終わりを待つ（`jobnet/CDWH_MONTH_RPT.txt:130-134`）。
- **出力の単位と並び順**: 見出し 1 行（`:171-172`）の後に、`RPT_RISK_LOAN_M` の対象月の 1 行が 1 行になる。並びは `CORP_INDIV_KBN` の昇順（文字の順。`'0'`（合計）が先頭）（`:173-175`）。
- **レイアウト**: カンマ区切り。見出し `BASE_MONTH,CORP_INDIV_KBN,BANKRUPT_ETC_AMT,DOUBTFUL_AMT,DELINQ_3M_AMT,RESTRUCT_AMT,NORMAL_AMT,TOTAL_AMT`。文字の項目は `q`（`"` で囲み、中の `"` は 2 つ。`:47-51`）、数値の項目は `n`（NULL は空、`TO_CHAR(…,'FM999999999999990.99999')` の末尾の `.` を除く。`:54-61`）。`UTL_FILE.FOPEN(…,'w',…)` で上書き（`:81`）。行の終わり・文字コードは【不明】U27。
- **置き場所**: `DIR_CDWH_SEND`（`/cdwh/send`、`ddl/00_directory.sql:10`）。`M04_070`（`send_verify.sh`）が件数を確かめ、`M04_080`（`send_file.sh`）が HULFT `CDWHS03` で当局報告システムへ送る（棚卸しの 7 節）。

#### 流れの図

```mermaid
flowchart LR
  T1[(RPT_RISK_LOAN_M)] --> P1[M04_060<br>PKG_FILE_EXPORT.write_risk_loan]
  A1([対象月 GET_PROC_MONTH]) --> P1
  P1 --> F1[/risk_loan_対象月.csv/]
  F1 --> P2[M04_070 send_verify.sh<br>M04_080 send_file.sh]
  P2 --> F2[/HULFT CDWHS03 当局報告システム/]
```

上流（`RPT_RISK_LOAN_M` まで）は 3.26 の図のとおり。

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日）【推測】 | 文字 6 桁（引用符つき） | 3.26 の #1 の入口（`MST_CALENDAR.MONTH_END_BIZ_FLG` と新しい処理日） | 3.26 の #1 の道すじ → `RPT_RISK_LOAN_M.BASE_MONTH`（M04_010） → `risk_loan_<対象月>.csv`（M04_060） | 1〜. 3.26（RPT_RISK_LOAN_M）の `BASE_MONTH` の行のとおり。続けて `TO_CHAR(…,'YYYYMM')` → `q`（`"YYYYMM"`）B36 | 編集 | `plsql/pkg_file_export.sql:177`、`:50` |
| 2 | `CORP_INDIV_KBN` | 法人個人区分（0:合計）【推測】 | 文字 1 桁（引用符つき） | 3.26 の #2 の入口（`MST_PRODUCT.CORP_INDIV_KBN`、受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）`PRODUCT_CD`、固定値 `'0'`） | 3.26 の #2 の道すじ → `RPT_RISK_LOAN_M.CORP_INDIV_KBN` → CSV | 3.26 の `CORP_INDIV_KBN` の行のとおり。続けて `q`（`"1"` など）U42B36 | 移送【推測】（取り込みでの編集は【不明】）／固定値（合計行） → 編集（`q`） | `:177` |
| 3 | `BANKRUPT_ETC_AMT` | 破産更生債権及びこれらに準ずる債権（円）【推測】 | 数字の文字 | 3.26 の #3 の入口 | 3.26 の #3 の道すじ → `RPT_RISK_LOAN_M.BANKRUPT_ETC_AMT` → CSV | 3.26 の `BANKRUPT_ETC_AMT` の行のとおり（その行の番号もすべて関わる）。続けて `n`（整数なので小数点なし。NOT NULL なので空にならない） | 編集 | `:178`、`:57-60` |
| 4 | `DOUBTFUL_AMT` | 危険債権（円）【推測】 | 数字の文字 | 3.26 の #4 の入口 | 3.26 の #4 の道すじ → `RPT_RISK_LOAN_M.DOUBTFUL_AMT` → CSV | 3.26 の `DOUBTFUL_AMT` の行のとおり。続けて `n` | 編集 | `:178` |
| 5 | `DELINQ_3M_AMT` | 三月以上延滞債権（円）【推測】 | 数字の文字 | 3.26 の #5 の入口 | 3.26 の #5 の道すじ → `RPT_RISK_LOAN_M.DELINQ_3M_AMT` → CSV | 3.26 の `DELINQ_3M_AMT` の行のとおり。続けて `n` | 編集 | `:178` |
| 6 | `RESTRUCT_AMT` | 貸出条件緩和債権（円）【推測】 | 数字の文字 | 3.26 の #6 の入口 | 3.26 の #6 の道すじ → `RPT_RISK_LOAN_M.RESTRUCT_AMT` → CSV | 3.26 の `RESTRUCT_AMT` の行のとおり。続けて `n` | 編集 | `:179` |
| 7 | `NORMAL_AMT` | 正常債権（円）【推測】 | 数字の文字 | 3.26 の #7 の入口 | 3.26 の #7 の道すじ → `RPT_RISK_LOAN_M.NORMAL_AMT` → CSV | 3.26 の `NORMAL_AMT` の行のとおり。続けて `n` | 編集 | `:179` |
| 8 | `TOTAL_AMT` | 合計（円）【推測】 | 数字の文字 | 3.26 の #8 の入口 | 3.26 の #8 の道すじ → `RPT_RISK_LOAN_M.TOTAL_AMT` → CSV | 3.26 の `TOTAL_AMT` の行のとおり。続けて `n`（B70） | 編集 | `:179` |

`RPT_RISK_LOAN_M` の 12 列のうち、`INS_PROC_DATE`・`UPD_PROC_DATE`・`INS_RUN_ID`・`UPD_TS` の 4 列は書かない（`:177-179`）。見出しの 8 項目と値の 8 項目を 1 つずつ対にして、順が合っていることを確かめた（`:172,177-179`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 3.26 までの段 | 3.26 の表のとおり（法人個人区分ごとの行と合計行） | — | 3.26 |
| 対象月の行を読む | 減る（ほかの月の行を外す） | `BASE_MONTH = GET_PROC_MONTH`（`M04_060` の時点の対象月） | `plsql/pkg_file_export.sql:173-174,312` |
| 並べる | 法人個人区分の昇順U28 | `ORDER BY CORP_INDIV_KBN` | `:175` |
| 見出しを足す | 1 行増える（0 行の月も見出しだけのファイルができる） | `open_csv` | `:81-82` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: B36、U27、および 3.26 の「関わる番号（値）」のすべて、B70 ／ 関わる番号（行の有無）: U28、および 3.26 の「関わる番号（行の有無）」のすべて、U27

### 3.5 self_assess_<対象月>.csv（自己査定集計ファイル【推測】）

- **作るジョブとサブプログラム**: `M04_060`（`PKG_FILE_EXPORT.RUN('M04_060','MONTHLY_REG')`、`jobnet/CDWH_MONTH_RPT.txt:202-208`）の `write_self_assess`（`plsql/pkg_file_export.sql:188-205`）。ファイル名は `'self_assess_' || TO_CHAR(GET_PROC_MONTH,'YYYYMM') || '.csv'`（`:314,336`）。
- **出力の単位と並び順**: 見出し 1 行（`:193-194`）の後に、`RPT_SELF_ASSESS_M` の対象月の 1 行（債務者区分 1 つ）が 1 行になる。並びは `OBLIGOR_CLASS` の昇順（`:195-197`）。
- **レイアウト**: カンマ区切り。見出し `BASE_MONTH,OBLIGOR_CLASS,CUST_CNT,LOAN_BAL,SECURED_AMT,UNSECURED_AMT,PROVISION_AMT`。`q`・`n` は 3.4 と同じ（`:47-61`）。上書き（`:81`）。行の終わり・文字コードは【不明】U27。
- **置き場所**: `DIR_CDWH_SEND`（`/cdwh/send`）。`M04_070`・`M04_080` で HULFT `CDWHS04` により当局報告システムへ送る（棚卸しの 7 節）。

#### 流れの図

```mermaid
flowchart LR
  T1[(RPT_SELF_ASSESS_M)] --> P1[M04_060<br>PKG_FILE_EXPORT.write_self_assess]
  A1([対象月 GET_PROC_MONTH]) --> P1
  P1 --> F1[/self_assess_対象月.csv/]
  F1 --> P2[M04_070 send_verify.sh<br>M04_080 send_file.sh]
  P2 --> F2[/HULFT CDWHS04 当局報告システム/]
```

上流（`RPT_SELF_ASSESS_M` まで）は 3.27 の図のとおり。

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日）【推測】 | 文字 6 桁（引用符つき） | 3.27 の #1 の入口（`MST_CALENDAR.MONTH_END_BIZ_FLG` と新しい処理日） | 3.27 の #1 の道すじ → `RPT_SELF_ASSESS_M.BASE_MONTH`（M04_020） → CSV（M04_060） | 3.27 の `BASE_MONTH` の行のとおり。続けて `TO_CHAR(…,'YYYYMM')` → `q`B36 | 編集 | `plsql/pkg_file_export.sql:199` |
| 2 | `OBLIGOR_CLASS` | 債務者区分【推測】 | 文字 2 桁（引用符つき） | 3.27 の #2 の入口 | 3.27 の #2 の道すじ → `RPT_SELF_ASSESS_M.OBLIGOR_CLASS` → CSV | 3.27 の `OBLIGOR_CLASS` の行のとおり（その行の番号もすべて関わる）。続けて `q`B36 | 編集 | `:199` |
| 3 | `CUST_CNT` | 先数【推測】 | 数字の文字 | 3.27 の #3 の入口 | 3.27 の #3 の道すじ → `RPT_SELF_ASSESS_M.CUST_CNT` → CSV | 3.27 の `CUST_CNT` の行のとおり。続けて `n` | 編集 | `:200` |
| 4 | `LOAN_BAL` | 債権額（円）【推測】 | 数字の文字 | 3.27 の #4 の入口 | 3.27 の #4 の道すじ → `RPT_SELF_ASSESS_M.LOAN_BAL` → CSV | 3.27 の `LOAN_BAL` の行のとおり。続けて `n`（B70） | 編集 | `:200` |
| 5 | `SECURED_AMT` | 保全額（円）【推測】 | 数字の文字 | 3.27 の #5 の入口 | 3.27 の #5 の道すじ → `RPT_SELF_ASSESS_M.SECURED_AMT` → CSV | 3.27 の `SECURED_AMT` の行のとおり。続けて `n` | 編集 | `:200` |
| 6 | `UNSECURED_AMT` | 未保全額（円）【推測】 | 数字の文字 | 3.27 の #6 の入口 | 3.27 の #6 の道すじ → `RPT_SELF_ASSESS_M.UNSECURED_AMT` → CSV | 3.27 の `UNSECURED_AMT` の行のとおり。続けて `n` | 編集 | `:201` |
| 7 | `PROVISION_AMT` | 引当額（円）【推測】 | 数字の文字 | 3.27 の #7 の入口 | 3.27 の #7 の道すじ → `RPT_SELF_ASSESS_M.PROVISION_AMT` → CSV | 3.27 の `PROVISION_AMT` の行のとおり。続けて `n` | 編集 | `:201` |

`RPT_SELF_ASSESS_M` の 11 列のうち、`INS_PROC_DATE`・`UPD_PROC_DATE`・`INS_RUN_ID`・`UPD_TS` は書かない。見出しと値の 7 項目の順が合っていることを確かめた（`:194,199-201`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 3.27 までの段 | 3.27 の表のとおり（債務者区分ごとの行。前段が終わっていなければ 0 行） | — | 3.27 |
| 対象月の行を読む | 減る | `BASE_MONTH = GET_PROC_MONTH` | `plsql/pkg_file_export.sql:195-196` |
| 並べる | 債務者区分の昇順U28 | `ORDER BY OBLIGOR_CLASS` | `:197` |
| 見出しを足す | 1 行増える（0 行の月も見出しだけのファイルができ、送られる） | `open_csv` | `:81-82` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: B36、U27、および 3.27 の「関わる番号（値）」のすべて、B70 ／ 関わる番号（行の有無）: U28、および 3.27 の「関わる番号（行の有無）」のすべて、U27

### 3.6 large_exposure_<対象月>.csv（大口信用供与等ファイル【推測】）

- **作るジョブとサブプログラム**: `CDWH_MONTH_RPT`（月次 当局向け報告・経営月報）/ `JN_M04_RPT_REG`（当局向け報告作成・送信）/ `M04_060`（書き出し）→ `run_plsql.sh` → `PKG_FILE_EXPORT.RUN`（入口）（引数 `MONTHLY_REG`）→ `write_large_exposure`（大口信用供与等の CSV）。中身の表は前の `M04_030`（大口信用供与等）の `PRC_RPT_LARGE_EXPOSURE`（大口信用供与等作成（当局向け））が作る（3.28）。そのもとは `CDWH_MONTH_END`（月次 月末処理）の `M01_010`（`PRC_LOAN_MONTH_END`（貸出月末残高確定））・`M01_020`（`PRC_COLLATERAL_ALLOC`（保全配分））・`M03_040`（`PRC_MRT_LARGE_EXPOSURE`（大口与信集計））と、日次の `D05_030`（`PRC_DWH_CREDIT_GROUP`（与信グループ統合））・`D06_050`（`PRC_DWH_COLLATERAL`（担保統合））・`D06_060`（`PRC_DWH_GUARANTEE`（保証統合））ほか（`jobnet/CDWH_MONTH_RPT.txt:163,202`、`jobnet/CDWH_MONTH_END.txt:23,36,98`、`jobnet/CDWH_DAILY.txt:272,353,366`、`plsql/pkg_file_export.sql:330,340-343`）。
- **出力の単位と並び順**: `RPT_LARGE_EXPOSURE_M`（大口信用供与等（当局向け））の対象月の 1 行が 1 行（1 与信グループ 1 行）。並びは `CAPITAL_RATIO`（自己資本に対する比率（%））の降順、`GROUP_CD`（グループコード）の昇順（`plsql/pkg_file_export.sql:217-219`）。受け取る側がこの並びに頼っているかは【不明】U28。
- **レイアウト**: カンマ区切り。1 行目は見出し行 `BASE_MONTH,GROUP_CD,GROUP_NAME,CUST_CNT,EXPOSURE_AMT,CAPITAL_RATIO,LIMIT_EXCEED_FLG`（`plsql/pkg_file_export.sql:215-216,82`）。文字の項目（基準月・グループコード・グループ名・フラグ）は `q` で二重引用符で囲み、中の `"` を `""` にする（NULL は `""`）。数の項目は `n` で `TO_CHAR(<値>, 'FM999999999999990.99999')` の右端の `.` を除いたもの（NULL は空）（`plsql/pkg_file_export.sql:47-61`）。トレーラーは無い。文字コードはヘッダーのコメントで UTF-8（`plsql/pkg_file_export.sql:17`）、行の終わりは LF と考えられる【推測】（製品の標準の動きとして。`UTL_FILE.PUT_LINE`）。ファイル名は `'large_exposure_' || TO_CHAR(対象月, 'YYYYMM') || '.csv'`（`plsql/pkg_file_export.sql:312,314,340`）。`'w'` で開くので、同じ名前のファイルは置き換えると考えられる【推測】（`plsql/pkg_file_export.sql:81`）。HULFT のファイル ID は `CDWHS05`（当局報告システム）（`shell/send_file.sh:42`、`data/hulft/hulft_snd.prm:50-58`）。配信管理情報の `FILENAME=` は `/cdwh/send/large_exposure.csv`（対象月なし）で、実際のファイル名と違う（`utlsend -file` で名前を渡す。`shell/send_file.sh:77`）。
- **置き場所**: ディレクトリオブジェクト `DIR_CDWH_SEND`（定義は `/cdwh/send`）（`plsql/pkg_file_export.sql:37,215`、`ddl/00_directory.sql:10`）。送信後は `send_file.sh` が `/cdwh/send/done` へ移す（`shell/send_file.sh:83`）。DB のサーバーとバッチサーバーが同じフォルダを見ているかは【不明】U24。

#### 流れの図

```mermaid
flowchart LR
  F03[/cif_group.dat<br/>与信グループファイル<br/>CDWHR03/]
  F04[/ln_contract.dat<br/>貸出契約ファイル<br/>CDWHR04/]
  F05[/ln_balance.dat<br/>貸出残高ファイル<br/>CDWHR05/]
  F08[/ln_collateral.dat<br/>担保ファイル<br/>CDWHR08/]
  F09[/ln_guarantee.dat<br/>保証ファイル<br/>CDWHR09/]
  F01[/cif_customer.dat<br/>顧客基本ファイル<br/>CDWHR01/]
  LD1[D02_020 load_cif.sh<br/>SQL*Loader]
  LD2[D03_020 load_loan.sh<br/>SQL*Loader]
  SCG[(STG_CIF_GROUP<br/>与信グループ（受信）)]
  SCC[(STG_CIF_CUSTOMER<br/>顧客基本（受信）)]
  SLC[(STG_LN_CONTRACT<br/>貸出契約（受信）)]
  SLB[(STG_LN_BALANCE<br/>貸出残高（受信）)]
  SCO[(STG_LN_COLLATERAL<br/>担保（受信）)]
  SGU[(STG_LN_GUARANTEE<br/>保証（受信）)]
  P530[D05_030<br/>PRC_DWH_CREDIT_GROUP]
  P510[D05_010<br/>PKG_DWH_CUSTOMER.RUN]
  P610[D06_010<br/>PKG_DWH_LOAN_CONTRACT.RUN]
  P620[D06_020<br/>PRC_DWH_LOAN_BALANCE]
  P650[D06_050<br/>PRC_DWH_COLLATERAL]
  P660[D06_060<br/>PRC_DWH_GUARANTEE]
  CG[(DWH_CREDIT_GROUP<br/>与信グループ（履歴）)]
  CU[(DWH_CUSTOMER<br/>顧客（履歴）)]
  LC[(DWH_LOAN_CONTRACT<br/>貸出契約)]
  LB[(DWH_LOAN_BALANCE_DAILY<br/>貸出残高日次)]
  CO[(DWH_COLLATERAL<br/>担保)]
  GU[(DWH_GUARANTEE<br/>保証)]
  MP[(MST_PRODUCT<br/>融資商品マスタ)]
  MCT[(MST_COLLATERAL_TYPE<br/>担保種類マスタ)]
  CAL[(MST_CALENDAR<br/>営業日カレンダー)]
  P010[D01_010<br/>PRC_SET_PROC_DATE]
  PD[(CTL_PROC_DATE<br/>処理日付管理)]
  CP[(CTL_PARAM<br/>パラメータ)]
  M010[M01_010<br/>PRC_LOAN_MONTH_END]
  M020[M01_020<br/>PRC_COLLATERAL_ALLOC]
  ME[(DWH_LOAN_MONTH_END<br/>貸出月末残高)]
  CA[(DWH_COLLATERAL_ALLOC<br/>保全配分（月次）)]
  M340[M03_040<br/>PRC_MRT_LARGE_EXPOSURE]
  MLE[(MRT_LARGE_EXPOSURE_M<br/>大口与信月次)]
  M430[M04_030<br/>PRC_RPT_LARGE_EXPOSURE]
  RLE[(RPT_LARGE_EXPOSURE_M<br/>大口信用供与等（当局向け）)]
  RUNID([START_RUN の戻り値・SYSTIMESTAMP<br/>システム値])
  M460[M04_060<br/>PKG_FILE_EXPORT.RUN<br/>write_large_exposure]
  OUT[/large_exposure_対象月.csv<br/>大口信用供与等ファイル/]
  F03 --> LD1 --> SCG --> P530 --> CG
  F01 --> LD1 --> SCC --> P510 --> CU
  F04 --> LD2 --> SLC --> P610 --> LC
  F05 --> LD2 --> SLB --> P620 --> LB
  F08 --> LD2 --> SCO --> P650 --> CO
  F09 --> LD2 --> SGU --> P660 --> GU
  CAL --> P010 --> PD
  LB --> M010
  LC --> M010
  MP --> M010
  CU --> M010
  PD --> M010 --> ME
  ME --> M020
  CO --> M020
  MCT --> M020
  GU --> M020
  PD --> M020 --> CA
  ME --> M340
  CA --> M340
  CG --> M340
  CP --> M340
  PD --> M340 --> MLE
  MLE --> M430
  CG --> M430
  CP --> M430
  PD --> M430
  RUNID --> M430 --> RLE
  RLE --> M460
  PD --> M460 --> OUT
```

（`DWH_DELINQUENCY_DAILY`（延滞状況日次）も `M01_010` が読むが、この出力の項目には使わない。図から省く）

#### 項目ごとの移送と編集

表の中の略記: 「月末営業日」は `CDWH_MONTH_END` が動く日の処理日（`CTL_PROC_DATE.PROC_DATE`。`PRC_LOAN_MONTH_END` は `PROC_MONTH` と処理日の月が同じことを確かめる。`plsql/prc_loan_month_end.sql:37-43`）。「対象月」は `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））で、月末営業日に `PRC_SET_PROC_DATE` が `TRUNC(新しい処理日, 'MM')` にし、次の月末営業日まで変わらない（`plsql/prc_set_proc_date.sql:84-87`）。`M04_030`・`M04_060` は翌月の第 3 運用日【不明】（`sd=1,*3`。`jobnet/CDWH_MONTH_RPT.txt:11-13`）に動くので、そのときの処理日は翌月の日だが、対象月は月末営業日の月のままである【推測】（`PROC_MONTH` を変えるのはフラグ `'1'` の日だけなので）。

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1（見出し `BASE_MONTH`） | 基準月（月初日）【推測】 | 引用符つき文字 6（`YYYYMM`） | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE`（暦日）が前回の処理日の行）と、新しい処理日の行の `MST_CALENDAR.MONTH_END_BIZ_FLG`（月末営業日フラグ（1:その月の最終営業日）） | `MST_CALENDAR.NEXT_BIZ_DATE` → `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））（D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_MONTH` → `MRT_LARGE_EXPOSURE_M.BASE_MONTH`（基準月（月初日））（M03_040） → `RPT_LARGE_EXPOSURE_M.BASE_MONTH`（基準月（月初日））（M04_030） → CSV の 1 項目め（M04_060） | 1〜3. 3.28 の `BASE_MONTH` の行のとおり（月末営業日に `TRUNC(…,'MM')` で月初日 → そのまま移送）。4. `TO_CHAR(…, 'YYYYMM')` で 6 桁の文字にする。5. `q` で二重引用符で囲むB36 | 編集 | `plsql/prc_set_proc_date.sql:39-44,84-87`、`plsql/prc_mrt_large_exposure.sql:31,87`、`plsql/prc_rpt_large_exposure.sql:66,86`、`plsql/pkg_file_export.sql:47-51,221` |
| 2 | 2（見出し `GROUP_CD`） | グループコード【推測】 | 引用符つき文字（元は `VARCHAR2(8)`） | 受信ファイル `cif_group.dat`（HULFT `CDWHR03`、顧客管理）の項目（位置【不明】） | 受信ファイル `cif_group.dat` → `STG_CIF_GROUP.GROUP_CD`（グループコード） → `DWH_CREDIT_GROUP.GROUP_CD`（グループコード）（D05_030） → `MRT_LARGE_EXPOSURE_M.GROUP_CD`（グループコード）（M03_040） → `RPT_LARGE_EXPOSURE_M.GROUP_CD`（M04_030） → CSV の 2 項目め | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/cif_group.ctl` が渡されていない）。2〜4. 3.28 の `GROUP_CD` の行のとおり（そのまま移送。M03_040 でまとめるキー）。5. `q` で囲む | 編集（STG_ からは移送【推測】。CSV の書式だけ） | `plsql/prc_dwh_credit_group.sql:37,57`、`plsql/prc_mrt_large_exposure.sql:75,85,88`、`plsql/prc_rpt_large_exposure.sql:67`、`plsql/pkg_file_export.sql:221` |
| 3 | 3（見出し `GROUP_NAME`） | グループ名【推測】 | 引用符つき文字（元は `VARCHAR2(120)`、NULL を許す） | 受信ファイル `cif_group.dat`（HULFT `CDWHR03`、顧客管理）の項目（位置【不明】） | 受信ファイル `cif_group.dat` → `STG_CIF_GROUP.GROUP_NAME`（グループ名）・`EFF_FROM_YMD`（有効開始日（YYYYMMDD））・`EFF_TO_YMD`（有効終了日（YYYYMMDD、空欄は無期限）） → `DWH_CREDIT_GROUP.GROUP_NAME`（グループ名）・`EFF_FROM`（有効開始日）・`EFF_TO`（有効終了日（無期限は 9999-12-31））（D05_030） → `RPT_LARGE_EXPOSURE_M.GROUP_NAME`（グループ名）（M04_030） → CSV の 3 項目め | 1. 取り込みでの編集は【不明】（制御ファイルが渡されていない）。2〜4. 3.28 の `GROUP_NAME` の行のとおり（対象月の暦の末日に有効な行に絞り、グループごとに `MAX`、外部結合で当たらなければ NULL）。5. `q` で囲む。NULL なら `""`B36。改行は置き換えないU25。B4U10（D34） | 編集 | `plsql/prc_dwh_credit_group.sql:39-41,48-49,57`、`plsql/prc_rpt_large_exposure.sql:40,68,78-85`、`plsql/pkg_file_export.sql:47-51,222` |
| 4 | 4（見出し `CUST_CNT`） | 構成先数【推測】 | 数字（元は `NUMBER(5)`） | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）と、`cif_group.dat`（HULFT `CDWHR03`、顧客管理）の項目（位置【不明】）（結合のキー）。行を決めるのに `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目、`MST_PRODUCT`（融資商品マスタ）も使う | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.CUST_NO`（顧客番号） → `DWH_LOAN_CONTRACT.CUST_NO`（顧客番号。`NUMBER(10)`）（D06_010。3.12） → `DWH_LOAN_MONTH_END.CUST_NO`（顧客番号）（M01_010） → 結合: 受信ファイル `cif_group.dat` → `STG_CIF_GROUP.CUST_NO`（顧客番号） → `DWH_CREDIT_GROUP.CUST_NO`（顧客番号）（D05_030） → `MRT_LARGE_EXPOSURE_M.CUST_CNT`（構成先数）（M03_040） → `RPT_LARGE_EXPOSURE_M.CUST_CNT`（M04_030） → CSV の 4 項目め | 1〜5. 3.28 の `CUST_CNT` の行のとおり（文字から数へ暗黙の変換 → `LPAD(TO_CHAR(…),10,'0')` → グループと顧客番号で結合 → `COUNT(DISTINCT)` → 移送）。6. `n` で数字にする。D24B3D9B38 | 編集 | `plsql/pkg_dwh_loan_contract.sql:59,79,98`、`plsql/prc_loan_month_end.sql:83`、`plsql/prc_mrt_large_exposure.sql:76,80-81`、`plsql/prc_rpt_large_exposure.sql:69`、`plsql/pkg_file_export.sql:54-61,222` |
| 5 | 5（見出し `EXPOSURE_AMT`） | 与信額（円）【推測】 | 数字（元は `NUMBER(15)`） | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）、`ln_collateral.dat`（HULFT `CDWHR08`、融資システム）の項目（位置【不明】）、`ln_guarantee.dat`（HULFT `CDWHR09`、融資システム）の項目（位置【不明】）、`MST_COLLATERAL_TYPE.HAIRCUT_RATE`（掛目（評価額に乗じる率。例: 70% は 0.7000））・`PRIORITY`（保全充当順位）。グループに付けるのに `ln_contract.dat`・`cif_group.dat` の項目も使う | 受信ファイル `ln_balance.dat` → `STG_LN_BALANCE.PRINCIPAL_BAL`（元金残高（円））・`ACCRUED_INT`（未収利息（円）） → `DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL`・`ACCRUED_INT`（D06_020。3.13） → `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`（元金残高（円））・`ACCRUED_INT`（未収利息（円））（M01_010） → ①`MRT_LARGE_EXPOSURE_M.LOAN_BAL`（貸出残高（円））。受信ファイル `ln_collateral.dat` → `STG_LN_COLLATERAL.APPRAISAL_AMT`（評価額（円））・`SENIOR_CLAIM_AMT`（先順位債権額（円））・`COLLATERAL_TYPE_CD`（担保種類コード） → `DWH_COLLATERAL`（D06_050）、受信ファイル `ln_guarantee.dat` → `STG_LN_GUARANTEE.GUARANTEE_AMT`（保証金額（円））ほか → `DWH_GUARANTEE`（D06_060） → `DWH_COLLATERAL_ALLOC.ALLOC_AMT`（充当額（円））（M01_020） → ②`MRT_LARGE_EXPOSURE_M.GUARANTEE_BAL`（保証会社保証額（円）） → ①−② `MRT_LARGE_EXPOSURE_M.EXPOSURE_AMT`（与信額（円））（M03_040） → `RPT_LARGE_EXPOSURE_M.EXPOSURE_AMT`（M04_030） → CSV の 5 項目め | 1〜8. 3.28 の `EXPOSURE_AMT` の行のとおり。9. `n` で数字にする（整数なので小数点は付かない。15 桁を超える整数部は書式に収まらない【推測】が、列が `NUMBER(15)` なので起きない）。D24B3B4D9B37B38U30（B67） | 編集 | 3.28 の `EXPOSURE_AMT` の行の根拠、`plsql/pkg_file_export.sql:54-61,222` |
| 6 | 6（見出し `CAPITAL_RATIO`） | 自己資本に対する比率（%）【推測】 | 数字（小数 4 桁まで。元は `NUMBER(7,4)`） | 5 と同じ受信ファイルの項目と、`CTL_PARAM.PARAM_VALUE`（値）（`PARAM_GROUP='REPORT'`、`PARAM_KEY='CAPITAL_AMT'`） | 5 の道すじの `MRT_LARGE_EXPOSURE_M.EXPOSURE_AMT` の手前の値、`CTL_PARAM.PARAM_VALUE` → `GET_PARAM` → `MRT_LARGE_EXPOSURE_M.CAPITAL_RATIO`（自己資本に対する比率（%））（M03_040） → `RPT_LARGE_EXPOSURE_M.CAPITAL_RATIO`（M04_030） → CSV の 6 項目め | 1〜10. 3.28 の `CAPITAL_RATIO` の行のとおり（小数 4 桁で四捨五入は M03_040）。11. `n` で数字にする。`FM` の書式なので小数部の末尾の 0 は付かないと考えられる【推測】（`30-detail-design.md` の 3.3 による）。整数なら右端の `.` を除く。D24U41B3B4D9B37B38U30 | 編集 | 3.28 の `CAPITAL_RATIO` の行の根拠、`plsql/pkg_file_export.sql:54-61,223` |
| 7 | 7（見出し `LIMIT_EXCEED_FLG`） | 行内上限超過フラグ【推測】 | 引用符つき文字（元は `CHAR(1)`） | 6 の入口と、`CTL_PARAM.PARAM_VALUE`（値）（`REPORT`／`LARGE_EXP_LIMIT_PCT`） | 6 の道すじの `MRT_LARGE_EXPOSURE_M.CAPITAL_RATIO`、`CTL_PARAM.PARAM_VALUE` → `GET_PARAM` → `RPT_LARGE_EXPOSURE_M.LIMIT_EXCEED_FLG`（行内上限超過フラグ）（M04_030） → CSV の 7 項目め | 1. 3.28 の `LIMIT_EXCEED_FLG` の行のとおり（`CAPITAL_RATIO >= 行内上限` なら `'1'`、それ以外 `'0'`）。2. `q` で囲む。D25B54と、6 の番号すべて（U55） | 編集 | `plsql/prc_rpt_large_exposure.sql:45,72`、`plsql/pkg_file_export.sql:47-51,223` |

見出しの 7 個と連結の 7 個は同じ順で対になる（`plsql/pkg_file_export.sql:216,221-223`）。`RPT_LARGE_EXPOSURE_M` の `INS_PROC_DATE`（登録処理日）・`UPD_PROC_DATE`（更新処理日）・`INS_RUN_ID`（登録実行ID）・`UPD_TS`（更新日時）は CSV に出さない。

#### 行の絞り込みと単位の変わり目

3.28 の表の段 1〜15 のとおりに `RPT_LARGE_EXPOSURE_M` の行ができ、その後に次の段がある。

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 16 | 減る（対象月の行だけ読む） | `BASE_MONTH = g_month`（`GET_PROC_MONTH`） | `plsql/pkg_file_export.sql:312,217-218` |
| 17 | 並べる（行の数は変わらない） | `ORDER BY CAPITAL_RATIO DESC, GROUP_CD` | `plsql/pkg_file_export.sql:219` |
| 18 | 書く／書かない（ファイルの順） | `MONTHLY_REG` では `risk_loan` → `self_assess` → `large_exposure` → `industry_loan` → `provision` の順に書く。前のファイルの書き出しや登録で例外になると、このファイルは書かれない。このファイルを書いた後に例外になると、ファイルは残り、`CTL_FILE_SEND` の登録は `ROLLBACK` で取り消される【推測】（`UTL_FILE` の書き込みは取り消しの対象ではないと考えられるため） | `plsql/pkg_file_export.sql:330-351,363,366-370` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: B36、U25、B3、B4、U10、D9、B37、B38、U30、D24、U41、D25、B54、B67、U55、D34 ／ 関わる番号（行の有無）: D28、B3、B4、U9、U10、D28、D9、U15、U2、D17、D28、B37、B38、U13、D24、D28、B46、B50、U41、B53、D25、D28、U55、U27

### 3.7 industry_loan_<対象月>.csv（業種別貸出金ファイル【推測】）

- **作るジョブとサブプログラム**: `CDWH_MONTH_RPT` / `JN_M04_RPT_REG` / `M04_060`（書き出し）→ `run_plsql.sh` → `PKG_FILE_EXPORT.RUN`（入口）（引数 `MONTHLY_REG`）→ `write_industry_loan`（業種別貸出金の CSV）。中身の表は `M04_040`（業種別貸出金）の `PRC_RPT_INDUSTRY_LOAN`（業種別貸出金作成（当局向け））が作る（3.30）。そのもとは `M01_010`（`PRC_LOAN_MONTH_END`）・`M03_030`（`PRC_MRT_INDUSTRY_EXPOSURE`（業種別与信集計））と、日次の `D05_010`（`PKG_DWH_CUSTOMER.RUN`）・`D06_010`（`PKG_DWH_LOAN_CONTRACT.RUN`）・`D06_020`（`PRC_DWH_LOAN_BALANCE`（貸出残高日次反映））（`jobnet/CDWH_MONTH_RPT.txt:176,202`、`jobnet/CDWH_MONTH_END.txt:23,85`、`jobnet/CDWH_DAILY.txt:246,301,314`、`plsql/pkg_file_export.sql:330,344-347`）。
- **出力の単位と並び順**: `RPT_INDUSTRY_LOAN_M`（業種別貸出金（当局向け））の対象月の 1 行が 1 行（1 報告用業種区分 1 行）。並びは `REPORT_INDUSTRY_CD`（報告用業種区分）の昇順（`plsql/pkg_file_export.sql:239-241`）。受け取る側が頼っているかは【不明】U28。
- **レイアウト**: 3.6 と同じ決まり（カンマ区切り、文字は `q`、数は `n`、トレーラーなし、UTF-8、行の終わりは LF【推測】）。見出し行は `BASE_MONTH,REPORT_INDUSTRY_CD,INDUSTRY_NAME,CUST_CNT,LOAN_BAL`（`plsql/pkg_file_export.sql:237-238`）。ファイル名は `'industry_loan_' || TO_CHAR(対象月, 'YYYYMM') || '.csv'`（`plsql/pkg_file_export.sql:314,344`）。HULFT は `CDWHS06`（当局報告システム）（`shell/send_file.sh:43`、`data/hulft/hulft_snd.prm:61-69`。`FILENAME=` は `/cdwh/send/industry_loan.csv` で対象月なし）。
- **置き場所**: `DIR_CDWH_SEND`（`/cdwh/send`）（`plsql/pkg_file_export.sql:237`、`ddl/00_directory.sql:10`）。送信後は `/cdwh/send/done`（`shell/send_file.sh:83`）。U24

#### 流れの図

```mermaid
flowchart LR
  F01[/cif_customer.dat<br/>顧客基本ファイル<br/>CDWHR01/]
  F04[/ln_contract.dat<br/>貸出契約ファイル<br/>CDWHR04/]
  F05[/ln_balance.dat<br/>貸出残高ファイル<br/>CDWHR05/]
  LD1[D02_020 load_cif.sh<br/>SQL*Loader]
  LD2[D03_020 load_loan.sh<br/>SQL*Loader]
  SCC[(STG_CIF_CUSTOMER<br/>顧客基本（受信）)]
  SLC[(STG_LN_CONTRACT<br/>貸出契約（受信）)]
  SLB[(STG_LN_BALANCE<br/>貸出残高（受信）)]
  P510[D05_010<br/>PKG_DWH_CUSTOMER.RUN]
  P610[D06_010<br/>PKG_DWH_LOAN_CONTRACT.RUN]
  P620[D06_020<br/>PRC_DWH_LOAN_BALANCE]
  CU[(DWH_CUSTOMER<br/>顧客（履歴）)]
  LC[(DWH_LOAN_CONTRACT<br/>貸出契約)]
  LB[(DWH_LOAN_BALANCE_DAILY<br/>貸出残高日次)]
  MP[(MST_PRODUCT<br/>融資商品マスタ)]
  MI[(MST_INDUSTRY<br/>業種コードマスタ)]
  CAL[(MST_CALENDAR<br/>営業日カレンダー)]
  P010[D01_010<br/>PRC_SET_PROC_DATE]
  PD[(CTL_PROC_DATE<br/>処理日付管理)]
  M010[M01_010<br/>PRC_LOAN_MONTH_END]
  ME[(DWH_LOAN_MONTH_END<br/>貸出月末残高)]
  M330[M03_030<br/>PRC_MRT_INDUSTRY_EXPOSURE]
  MIE[(MRT_INDUSTRY_EXPOSURE_M<br/>業種別与信月次)]
  M440[M04_040<br/>PRC_RPT_INDUSTRY_LOAN]
  RIL[(RPT_INDUSTRY_LOAN_M<br/>業種別貸出金（当局向け）)]
  CONST([定数 '999'・'その他・分類不能'・1000000<br/>固定値])
  RUNID([START_RUN の戻り値・SYSTIMESTAMP<br/>システム値])
  M460[M04_060<br/>PKG_FILE_EXPORT.RUN<br/>write_industry_loan]
  OUT[/industry_loan_対象月.csv<br/>業種別貸出金ファイル/]
  F01 --> LD1 --> SCC --> P510 --> CU
  F04 --> LD2 --> SLC --> P610 --> LC
  F05 --> LD2 --> SLB --> P620 --> LB
  CAL --> P010 --> PD
  LB --> M010
  LC --> M010
  MP --> M010
  CU --> M010
  PD --> M010 --> ME
  ME --> M330
  MI --> M330
  PD --> M330 --> MIE
  MIE --> M440
  MI --> M440
  CONST --> M440
  PD --> M440
  RUNID --> M440 --> RIL
  RIL --> M460
  PD --> M460 --> OUT
```

#### 項目ごとの移送と編集

略記は 3.6 と同じ。

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1（見出し `BASE_MONTH`） | 基準月（月初日）【推測】 | 引用符つき文字 6（`YYYYMM`） | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日）と `MST_CALENDAR.MONTH_END_BIZ_FLG`（月末営業日フラグ（1:その月の最終営業日）） | `MST_CALENDAR.NEXT_BIZ_DATE` → `CTL_PROC_DATE.PROC_MONTH`（D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_MONTH` → `RPT_INDUSTRY_LOAN_M.BASE_MONTH`（基準月（月初日））（M04_040） → CSV の 1 項目め | 1〜2. 3.30 の `BASE_MONTH` の行のとおり（月末営業日に月初日にする → そのまま移送）。3. `TO_CHAR(…, 'YYYYMM')`。4. `q` で囲むB36 | 編集 | `plsql/prc_set_proc_date.sql:39-44,84-87`、`plsql/prc_rpt_industry_loan.sql:37,58`、`plsql/pkg_file_export.sql:47-51,243` |
| 2 | 2（見出し `REPORT_INDUSTRY_CD`） | 報告用業種区分【推測】 | 引用符つき文字（元は `VARCHAR2(3)`） | `MST_INDUSTRY.REPORT_INDUSTRY_CD`（報告用業種区分）、当たらなければ定数 `'999'`。引くキーは受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】）と、顧客に付けるための `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.INDUSTRY_CD`（業種コード） → `DWH_CUSTOMER.INDUSTRY_CD`（業種コード）（D05_010。3.10） → `DWH_LOAN_MONTH_END.INDUSTRY_CD`（業種コード）（M01_010） → `MST_INDUSTRY.REPORT_INDUSTRY_CD` → `MRT_INDUSTRY_EXPOSURE_M.REPORT_INDUSTRY_CD`（報告用業種区分）（M03_030） → `RPT_INDUSTRY_LOAN_M.REPORT_INDUSTRY_CD`（M04_040） → CSV の 2 項目め | 1〜4. 3.30 の `REPORT_INDUSTRY_CD` の行のとおり。5. `q` で囲む。U40U13D9 | 移送（マスタの値）／固定値（`'999'`）→ CSV の書式で編集 | 3.30 の `REPORT_INDUSTRY_CD` の行の根拠、`plsql/pkg_file_export.sql:47-51,243` |
| 3 | 3（見出し `INDUSTRY_NAME`） | 報告用業種名【推測】 | 引用符つき文字（元は `VARCHAR2(100)`） | 区分が `'999'` なら定数 `c_unclass_name`（`'その他・分類不能'`）、それ以外は `MST_INDUSTRY.REPORT_INDUSTRY_NAME`（報告用業種名）。区分は 2 の入口から | 2 の道すじの `MRT_INDUSTRY_EXPOSURE_M.REPORT_INDUSTRY_CD` → `MST_INDUSTRY.REPORT_INDUSTRY_NAME` または定数 → `RPT_INDUSTRY_LOAN_M.INDUSTRY_NAME`（報告用業種名）（M04_040） → CSV の 3 項目め | 1. 3.30 の `INDUSTRY_NAME` の行のとおり。2. `q` で囲む。改行は置き換えないU25。U40U13D9 | 固定値（`'999'`）／編集（`MAX`）→ CSV の書式で編集 | `plsql/prc_rpt_industry_loan.sql:22-23,60-61,75-81`、`plsql/pkg_file_export.sql:47-51,244` |
| 4 | 4（見出し `CUST_CNT`） | 先数【推測】 | 数字（元は `NUMBER(9)`） | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）。まとめるキーに 2 の入口と `MST_PRODUCT.CORP_INDIV_KBN`（法人個人区分（1:法人 2:個人））、行を決めるのに `ln_balance.dat`（HULFT `CDWHR05`）の項目 | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.CUST_NO`（顧客番号） → `DWH_LOAN_CONTRACT.CUST_NO`（D06_010。3.12） → `DWH_LOAN_MONTH_END.CUST_NO`（顧客番号）（M01_010） → `MRT_INDUSTRY_EXPOSURE_M.CUST_CNT`（先数）（M03_030） → `RPT_INDUSTRY_LOAN_M.CUST_CNT`（先数）（M04_040） → CSV の 4 項目め | 1〜4. 3.30 の `CUST_CNT` の行のとおり（区分・法人個人区分ごとに `COUNT(DISTINCT)` → 区分ごとに `SUM`）。5. `n` で数字にする。U40B38U13D9（B68） | 編集 | 3.30 の `CUST_CNT` の行の根拠、`plsql/pkg_file_export.sql:54-61,244` |
| 5 | 5（見出し `LOAN_BAL`） | 貸出金残高（百万円、切り捨て）【推測】 | 数字（元は `NUMBER(15)`） | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）。まとめるキーに 2 の入口 | 受信ファイル `ln_balance.dat` → `STG_LN_BALANCE.PRINCIPAL_BAL`（元金残高（円）） → `DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL`（元金残高（円））（D06_020。3.13） → `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`（元金残高（円））（M01_010） → `MRT_INDUSTRY_EXPOSURE_M.PRINCIPAL_BAL`（元金残高（円））（M03_030） → `RPT_INDUSTRY_LOAN_M.LOAN_BAL`（貸出金残高（百万円、切り捨て））（M04_040） → CSV の 5 項目め | 1〜6. 3.30 の `LOAN_BAL` の行のとおり（百万円への換算と切り捨ては M04_040 の 1 か所だけ）。7. `n` で数字にする（換算はしない）。U40U13D9（B67） | 編集 | 3.30 の `LOAN_BAL` の行の根拠、`plsql/pkg_file_export.sql:54-61,244` |

見出しの 5 個と連結の 5 個は同じ順で対になる（`plsql/pkg_file_export.sql:238,243-244`）。`RPT_INDUSTRY_LOAN_M` の管理項目 4 つは CSV に出さない。

#### 行の絞り込みと単位の変わり目

3.30 の表の段 1〜10 のとおりに `RPT_INDUSTRY_LOAN_M` の行ができ、その後に次の段がある。

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 11 | 減る（対象月の行だけ読む） | `BASE_MONTH = g_month` | `plsql/pkg_file_export.sql:312,239-240` |
| 12 | 並べる | `ORDER BY REPORT_INDUSTRY_CD` | `plsql/pkg_file_export.sql:241` |
| 13 | 書く／書かない（ファイルの順） | 3.6 の段 18 と同じ（`large_exposure` の次に書く） | `plsql/pkg_file_export.sql:330-351,363,366-370` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: B36、U25、D9、B38、U13、U40、B67、B68 ／ 関わる番号（行の有無）: D9、D17、D28、B38、U13、D28、B46、U40、B53、D28、U27

### 3.8 provision_<対象月>.csv（引当金算定基礎ファイル【推測】）

- **作るジョブとサブプログラム**: `M04_060`（`PKG_FILE_EXPORT.RUN('M04_060','MONTHLY_REG')`）の `write_provision`（`plsql/pkg_file_export.sql:253-270`）。ファイル名は `'provision_' || TO_CHAR(GET_PROC_MONTH,'YYYYMM') || '.csv'`（`:314,348`）。
- **出力の単位と並び順**: 見出し 1 行（`:258-259`）の後に、`RPT_PROVISION_M` の対象月の 1 行（債務者区分 1 つ）が 1 行になる。並びは `OBLIGOR_CLASS` の昇順（`:260-262`）。
- **レイアウト**: カンマ区切り。見出し `BASE_MONTH,OBLIGOR_CLASS,LOAN_BAL,UNSECURED_AMT,PROVISION_RATE,PROVISION_AMT`。`q`・`n` は 3.4 と同じ。引当率も `n` で書くので、小数は最大 5 桁、末尾の 0 と小数点は付かない（例: 0.01 → `0.01`、1 → `1`、0 → `0`）【推測】（`FM` の書式の働きとして）。上書き（`:81`）。行の終わり・文字コードは【不明】U27。
- **置き場所**: `DIR_CDWH_SEND`（`/cdwh/send`）。`M04_070`・`M04_080` で HULFT `CDWHS07` によりリスク管理システムへ送る（棚卸しの 7 節）。

#### 流れの図

```mermaid
flowchart LR
  T1[(RPT_PROVISION_M)] --> P1[M04_060<br>PKG_FILE_EXPORT.write_provision]
  A1([対象月 GET_PROC_MONTH]) --> P1
  P1 --> F1[/provision_対象月.csv/]
  F1 --> P2[M04_070 send_verify.sh<br>M04_080 send_file.sh]
  P2 --> F2[/HULFT CDWHS07 リスク管理システム/]
```

上流（`RPT_PROVISION_M` まで）は 3.29 の図のとおり。

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日）【推測】 | 文字 6 桁（引用符つき） | 3.29 の #1 の入口（`MST_CALENDAR.MONTH_END_BIZ_FLG` と新しい処理日） | 3.29 の #1 の道すじ → `RPT_PROVISION_M.BASE_MONTH`（M04_050） → CSV（M04_060） | 3.29 の `BASE_MONTH` の行のとおり。続けて `TO_CHAR(…,'YYYYMM')` → `q`B36 | 編集 | `plsql/pkg_file_export.sql:264` |
| 2 | `OBLIGOR_CLASS` | 債務者区分【推測】 | 文字 2 桁（引用符つき） | 3.29 の #2 の入口 | 3.29 の #2 の道すじ → `RPT_PROVISION_M.OBLIGOR_CLASS` → CSV | 3.29 の `OBLIGOR_CLASS` の行のとおり（その行の番号もすべて関わる）。続けて `q`B36 | 編集 | `:264` |
| 3 | `LOAN_BAL` | 債権額（円）【推測】 | 数字の文字 | 3.29 の #3 の入口 | 3.29 の #3 の道すじ → `RPT_PROVISION_M.LOAN_BAL` → CSV | 3.29 の `LOAN_BAL` の行のとおり。続けて `n` | 編集 | `:265` |
| 4 | `UNSECURED_AMT` | 未保全額（円）【推測】 | 数字の文字 | 3.29 の #4 の入口 | 3.29 の #4 の道すじ → `RPT_PROVISION_M.UNSECURED_AMT` → CSV | 3.29 の `UNSECURED_AMT` の行のとおり。続けて `n` | 編集 | `:265` |
| 5 | `PROVISION_RATE` | 引当率【推測】 | 数字の文字（小数） | `MST_PROVISION_RATE.PROVISION_RATE`（引当率（小数で保持。例: 0.85% は 0.0085））（マスタ） | `MST_PROVISION_RATE.PROVISION_RATE（NUMBER(5,2)） → RPT_PROVISION_M.PROVISION_RATE（NUMBER(7,5)。M04_050） → CSV` | 3.29 の `PROVISION_RATE` の行のとおり。続けて `n`（`FM999999999999990.99999` → 末尾の `.` を除く。マスタが小数 2 桁で持つなら、CSV も小数 2 桁以下になる【推測】）D21D21B55 | 移送 → 編集（`n`） | `:266`、`:60` |
| 6 | `PROVISION_AMT` | 引当額（円）【推測】 | 数字の文字 | 3.29 の #6 の入口 | 3.29 の #6 の道すじ → `RPT_PROVISION_M.PROVISION_AMT` → CSV | 3.29 の `PROVISION_AMT` の行のとおり。続けて `n` | 編集 | `:266` |

`RPT_PROVISION_M` の 10 列のうち、`INS_PROC_DATE`・`UPD_PROC_DATE`・`INS_RUN_ID`・`UPD_TS` は書かない。見出しと値の 6 項目の順が合っていることを確かめた（`:259,264-266`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 3.29 までの段 | 3.29 の表のとおり（債務者区分ごとの行。前段が終わっていなければ 0 行） | — | 3.29 |
| 対象月の行を読む | 減る | `BASE_MONTH = GET_PROC_MONTH` | `plsql/pkg_file_export.sql:260-261` |
| 並べる | 債務者区分の昇順U28 | `ORDER BY OBLIGOR_CLASS` | `:262` |
| 見出しを足す | 1 行増える（0 行の月も見出しだけのファイルができ、送られる） | `open_csv` | `:81-82` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: B36、U27、D21、B55、および 3.29 の「関わる番号（値）」のすべて ／ 関わる番号（行の有無）: U28、および 3.29 の「関わる番号（行の有無）」のすべて、U27

### 3.9 mgmt_monthly_<対象月>.csv（経営会議月報ファイル【推測】）

- **作るジョブとサブプログラム**: ジョブネット `CDWH_MONTH_RPT`（月次 当局向け報告・経営月報）→ `JN_M05_RPT_MGMT`（経営月報作成・送信）→ ジョブ `M05_020`（書き出し）→ `run_plsql.sh` → `PKG_FILE_EXPORT.RUN('M05_020', 'MONTHLY_MGMT')`（ファイル書き出し）→ `write_mgmt_monthly`（`plsql/pkg_file_export.sql:275-292,352-357`、`jobnet/CDWH_MONTH_RPT.txt:264-276`）。もとの表 `RPT_MGMT_MONTHLY`（経営会議月報）は同じジョブネットの `M05_010`（`PRC_RPT_MGMT_MONTHLY`、経営会議月報作成）が作る（3.31）。`M05_010` → `M05_020` → `M05_030`（送信）は `ar=` でつながる（`jobnet/CDWH_MONTH_RPT.txt:249-250`）。件数確認のジョブは無いB35（ジョブの定義だけの話なので項目には付けない）。
- **出力の単位と並び順**: `RPT_MGMT_MONTHLY` の `BASE_MONTH = 対象月`（`PKG_FILE_EXPORT` が `GET_PROC_MONTH` で取り直した `g_month`）の 1 行を 1 行に書く。並びは `ITEM_CD`（項目コード）の昇順（`plsql/pkg_file_export.sql:282-284,312`）。受け取る側がこの並びに頼っているかは【不明】。
- **レイアウト**: カンマ区切り。文字列の項目（基準月・項目コード・項目名）は `"` で囲み、中の `"` は `""` にする（関数 `q`。NULL は `""`）。数値の項目は囲まない（関数 `n`。NULL は空）。1 行目は見出し行 `BASE_MONTH,ITEM_CD,ITEM_NAME,CURR_VALUE,PREV_VALUE,YOY_VALUE`。トレーラーは無い（`plsql/pkg_file_export.sql:47-61,80-82,280-288`）。文字コードはパッケージのコメントで UTF-8（`:17`。DB の文字コードのまま書くと考えられる【推測】）、行の終わりは LF と考えられる【推測】（製品の標準の動きとして。`UTL_FILE.PUT_LINE`）。同じ名前のファイルがあれば置き換える【推測】（`'w'`。`:81`）。ファイル名は `'mgmt_monthly_' || TO_CHAR(対象月, 'YYYYMM') || '.csv'`（`:314,354`）。マスタの `ITEM_FORMAT`（出力書式）・`UNIT_KBN`（単位区分）は使わず、書式を当てない数のまま書く【事実】（`plsql/pkg_file_export.sql:285-288`）。
- **置き場所**: ディレクトリオブジェクト `DIR_CDWH_SEND`、定義上のフォルダは `/cdwh/send`（`ddl/00_directory.sql:10`、`plsql/pkg_file_export.sql:37,280`）。送信は `M05_030` の `send_file.sh` が HULFT `CDWHS08` で経営管理システムへ送り、送れたら `/cdwh/send/done` へ移す（`shell/send_file.sh:77,83`、棚卸しの 7.）。

#### 流れの図

```mermaid
flowchart LR
  CAL[(MST_CALENDAR<br/>営業日カレンダー)] --> SPD[D01_010<br/>PRC_SET_PROC_DATE]
  SPD --> CPD[(CTL_PROC_DATE<br/>処理日付管理)]
  MRI[(MST_REPORT_ITEM<br/>報告項目マスタ)] --> RMM
  LP[(MRT_LOAN_PORTFOLIO_M<br/>貸出ポートフォリオ月次<br/>3.18)] --> RMM
  DS[(MRT_DELINQ_SUMMARY_M<br/>延滞集計月次<br/>3.17)] --> RMM
  BK[(MRT_BRANCH_KPI_M<br/>店別KPI月次<br/>3.22)] --> RMM
  RL[(RPT_RISK_LOAN_M<br/>リスク管理債権（当局向け）<br/>3.26)] --> RMM
  OLD[(RPT_MGMT_MONTHLY<br/>前月・前年同月の行<br/>前の回の出力)] --> RMM
  CPD --> RMM[M05_010<br/>PRC_RPT_MGMT_MONTHLY]
  RUNID([SEQ_CTL_RUN_ID・SYSTIMESTAMP]) --> RMM
  RMM --> MM[(RPT_MGMT_MONTHLY<br/>経営会議月報<br/>3.31)]
  MM --> FEX[M05_020<br/>PKG_FILE_EXPORT.RUN<br/>write_mgmt_monthly]
  CPD --> FEX
  FEX --> CSV[/mgmt_monthly_YYYYMM.csv<br/>経営会議月報ファイル/]
  CSV --> SND[M05_030<br/>send_file.sh]
```

（`MRT_` の 3 表と `RPT_RISK_LOAN_M` より前の道すじは 3.31 の流れの図を参照）

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1（見出し `BASE_MONTH`） | 基準月（月初日）【推測】 | 引用符つき文字 6（`YYYYMM`）。元は `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日）と `MST_CALENDAR.MONTH_END_BIZ_FLG`（月末営業日フラグ（1:その月の最終営業日））（`CAL_DATE` が前回の処理日の行と、新しい処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE`・`MONTH_END_BIZ_FLG` → `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））（D01_010 の `PRC_SET_PROC_DATE`、月末営業日の回）→ `GET_PROC_MONTH` → `RPT_MGMT_MONTHLY.BASE_MONTH`（基準月（月初日））→ CSV の 1 項目め | 1〜3. 3.31 の `BASE_MONTH` の行のとおり（月末営業日の回だけ新しい処理日を `TRUNC(…,'MM')` した値が入り、ほかの日は前の値のまま → そのまま登録）。4. `M05_020`: 行を `BASE_MONTH = g_month`（`GET_PROC_MONTH`）で読み、`TO_CHAR(…, 'YYYYMM')` で 6 桁の文字にする。5. `q` で `"` で囲む。B2B36 | 編集 | `plsql/prc_set_proc_date.sql:39-44,62-65,84-87`、`plsql/pkg_ctl_common.sql:82-94`、`plsql/prc_rpt_mgmt_monthly.sql:48,106`、`plsql/pkg_file_export.sql:50,282-286,312` |
| 2 | 2（`ITEM_CD`） | 項目コード【推測】 | 引用符つき文字。元は `VARCHAR2(20)` | `MST_REPORT_ITEM.ITEM_CD`（項目コード）（`REPORT_ID = 'MGMT01'` の行。主管部署が保守。初期値は `plsql/00_param.sql:143-147`） | `MST_REPORT_ITEM.ITEM_CD` → `RPT_MGMT_MONTHLY.ITEM_CD`（項目コード）→ CSV の 2 項目め | 1. 3.31 の `ITEM_CD` の行のとおり（そのまま登録）。2. `M05_020`: `q` で `"` で囲み、中の `"` を `""` にする。改行は置き換えない。U25 | 編集 | `plsql/prc_rpt_mgmt_monthly.sql:107,122,129`、`plsql/pkg_file_export.sql:50,286` |
| 3 | 3（`ITEM_NAME`） | 項目名【推測】 | 引用符つき文字。元は `VARCHAR2(200)` | `MST_REPORT_ITEM.ITEM_NAME`（項目名）（同上。`M05_010` が流れたときのマスタの名前） | `MST_REPORT_ITEM.ITEM_NAME` → `RPT_MGMT_MONTHLY.ITEM_NAME`（項目名）→ CSV の 3 項目め | 1. 3.31 の `ITEM_NAME` の行のとおり（そのまま登録）。2. `M05_020`: `q`（2 と同じ）。U25 | 編集 | `plsql/prc_rpt_mgmt_monthly.sql:108`、`plsql/pkg_file_export.sql:50,287` |
| 4 | 4（`CURR_VALUE`） | 当月値【推測】 | 数字（小数 4 桁まで）。元は `NUMBER(18,4)`（NULL を許す） | 項目コードごとに 3.31 の `CURR_VALUE` の 6 行のとおり（受信ファイル `ln_balance.dat`・`ln_contract.dat`・`ln_repay_sched.dat`・`ln_repay_result.dat`・`acc_balance.dat`、`sin_rating.csv`、マスタ `MST_PRODUCT`・`MST_DELINQ_CLASS`・`MST_OBLIGOR_CLASS`、処理日・対象月） | 3.31 の `CURR_VALUE` の各行の道すじ → `RPT_MGMT_MONTHLY.CURR_VALUE`（当月値）→ CSV の 4 項目め | 1. 3.31 の `CURR_VALUE` の行のとおり（項目コードで 6 通り）。2. `M05_020`: `n` で文字にする。NULL なら空。そうでなければ `TO_CHAR(値, 'FM999999999999990.99999')`（整数部 16 桁まで、小数 5 桁で四捨五入。元が小数 4 桁までなので値は変わらない）の右端の `.` を `RTRIM` で除く（整数なら小数点を付けない）。B57B59B36と、3.31 の `CURR_VALUE` の各行に付けた番号（B72）（B73）（B74） | 編集 | `plsql/prc_rpt_mgmt_monthly.sql:109-115`、`plsql/pkg_file_export.sql:54-61,287`、`ddl/06_rpt.sql:221` |
| 5 | 5（`PREV_VALUE`） | 前月値【推測】 | 同上 | `RPT_MGMT_MONTHLY.CURR_VALUE`（当月値）の前月の行（前の月の `M05_010` の出力。その値の入口は前の月の回の 3.31 の `CURR_VALUE` の行） | 前の月の回の `RPT_MGMT_MONTHLY.CURR_VALUE` → `RPT_MGMT_MONTHLY.PREV_VALUE`（前月値）→ CSV の 5 項目め | 1. 3.31 の `PREV_VALUE` の行のとおり（前月の行の当月値をそのまま写す。無ければ NULL）。2. `M05_020`: `n`（4 と同じ）。B58B36（B73） | 編集 | `plsql/prc_rpt_mgmt_monthly.sql:116,123-125`、`plsql/pkg_file_export.sql:54-61,288` |
| 6 | 6（`YOY_VALUE`） | 前年同月値【推測】 | 同上 | `RPT_MGMT_MONTHLY.CURR_VALUE`（当月値）の 12 か月前の行（12 か月前の `M05_010` の出力） | 12 か月前の回の `RPT_MGMT_MONTHLY.CURR_VALUE` → `RPT_MGMT_MONTHLY.YOY_VALUE`（前年同月値）→ CSV の 6 項目め | 1. 3.31 の `YOY_VALUE` の行のとおり（前年同月の行の当月値をそのまま写す。無ければ NULL）。2. `M05_020`: `n`（4 と同じ）。B58B36（B73） | 編集 | `plsql/prc_rpt_mgmt_monthly.sql:117,126-128`、`plsql/pkg_file_export.sql:54-61,288` |

見出しの 6 個と連結の 6 個は同じ順で対になる（`plsql/pkg_file_export.sql:281,286-288`）。`RPT_MGMT_MONTHLY` の 10 列のうち `INS_PROC_DATE`・`UPD_PROC_DATE`・`INS_RUN_ID`・`UPD_TS` の 4 列は CSV に書かない。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 1〜 | `RPT_MGMT_MONTHLY` の対象月の行ができるまでは 3.31 の「行の絞り込みと単位の変わり目」のとおり（報告項目マスタの `MGMT01` の 1 項目 1 行）。D28U44 | 3.31 のとおり | 3.31 |
| 読む | 減る（対象月の行だけ）。1 行を 1 行に書く。対象月は `M05_020` が `GET_PROC_MONTH` で取り直した値で、`M05_010` の値と同じと考えられる【推測】（対象月は月末営業日の `D01_010` でしか変わらない） | `BASE_MONTH = g_month` | `plsql/pkg_file_export.sql:282-284,312`、`plsql/prc_set_proc_date.sql:84-87` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: B36、U25、B1、B2、U2、B57、B58、B59、B46、B48、B49、B51、B42、B52、U42、B53、B41、B42、B43、U16、D17、B38、B39、U13、D13、D14、B24、U17、U48、B14、B15、B17、U10、D6、D7、D10、B6、B7、B8（CSV の 4 項目めは 3.31 の `CURR_VALUE` の各行の番号を受け継ぐ）、B72、B73、B74 ／ 関わる番号（行の有無）: D28、U44、U27

### 3.10 DWH_CUSTOMER（顧客（履歴））

- **作るジョブとサブプログラム**: ジョブ `D05_010`（顧客履歴）→ `run_plsql.sh`（ジョブから PL/SQL のプログラムを呼ぶ共通のシェル）→ `PKG_DWH_CUSTOMER.RUN`（顧客統合（履歴）の入口）（`jobnet/CDWH_DAILY.txt:246-252`、`shell/run_plsql.sh:33,46-57`）。前段は `D01_010`（処理日更新。`day_start.sh` → `PRC_SET_PROC_DATE`（処理日付更新））と `D02_020`（取込。`load_cif.sh`（顧客ファイル取込）の SQL*Loader）。
- **出力の単位と並び順**: 1 顧客 1 版 1 行（主キー `CUST_NO, EFF_FROM`。`ddl/04_dwh.sql:29`）。1 回の実行で、行には次の順に手が入る（`plsql/pkg_dwh_customer.sql:52-157`）。
  - 道 A（戻し・削除）: この処理日に作った版を消す（再実行のときだけ当たる）。
  - 道 B（戻し・開き直す）: この処理日に閉じた版を今の版に戻す（再実行のときだけ当たる）。
  - 道 C（更新・閉じる）: 受信の当日分と結合でき、11 列のどれかが違う顧客の今の版を閉じる。
  - 道 D（登録）: 受信の当日分 1 行につき 1 行。今の版（`CURRENT_FLG='1'`）が無い顧客だけ（新しい顧客と、道 C で閉じた顧客）。
  - 並び順: 無し（`ORDER BY` は無い）。
- **レイアウト**: テーブルなので無し。
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  CAL[(MST_CALENDAR<br/>営業日カレンダー)] --> SPD[D01_010 処理日更新<br/>PRC_SET_PROC_DATE]
  SPD --> PD[(CTL_PROC_DATE<br/>処理日付管理)]
  F1[/cif_customer.dat<br/>顧客基本ファイル【推測】<br/>HULFT CDWHR01 顧客管理/] --> LC[D02_020 取込<br/>load_cif.sh の SQL*Loader]
  CTLF[/cif_customer.ctl<br/>制御ファイル 渡されていない/] --> LC
  PD --> LC
  LC --> S1[(STG_CIF_CUSTOMER<br/>顧客基本（受信）)]
  S1 --> RUN[D05_010 顧客履歴<br/>PKG_DWH_CUSTOMER.RUN]
  PD -->|GET_PROC_DATE| RUN
  RID([実行ID<br/>START_RUN の SEQ_CTL_RUN_ID]) --> RUN
  TS([SYSTIMESTAMP]) --> RUN
  K([固定値<br/>9999-12-31・1・0]) --> RUN
  DC[(DWH_CUSTOMER<br/>顧客（履歴）)] -->|今の版を読む| RUN
  RUN -->|A 削除・B 開き直す・C 閉じる・D 登録| DC
```

#### 項目ごとの移送と編集

処理日の道すじ（下の表で「処理日の道」と書く）: `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行）→ `CTL_PROC_DATE.PROC_DATE`（処理日。`D01_010` の `PRC_SET_PROC_DATE` が `p_mode='NEXT'` で更新）→ `PKG_CTL_COMMON.GET_PROC_DATE` → `v_proc_date`（処理日【推測】）。根拠は `plsql/prc_set_proc_date.sql:39-44,54,80`、`shell/day_start.sh:20`、`plsql/pkg_ctl_common.sql:70-73`、`plsql/pkg_dwh_customer.sql:44`。編集は「1. `D01_010`: 前回の処理日の行の翌営業日をそのまま入れる（`SET` で手で流したときは `TO_DATE(p_date,'YYYYMMDD')`）」。

STG の項目の入口は、受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】）。取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/cif_customer.ctl` が渡されていない）（`shell/load_cif.sh:25,60-63`、`data/hulft/hulft_rcv.prm:5-6,18`）。

登録（道 D）と更新（道 B・C）で値が入れ替わる項目は、道ごとに行を分けた（# の後ろに -D / -C / -B）。

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `CUST_NO` | 顧客番号 | `VARCHAR2(10)` NOT NULL | 受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】） | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.CUST_NO`（顧客番号（10桁、先頭ゼロあり）） → `DWH_CUSTOMER.CUST_NO` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/cif_customer.ctl` が渡されていない）。2. `D05_010`（道 D）: そのまま移送。道 B・C ではキーとして使うだけで触らない | 移送【推測】（取り込みでの編集は【不明】） → 変更なし（閉じる・開き直す） | `shell/load_cif.sh:60-63`、`plsql/pkg_dwh_customer.sql:116,132`、`:99`、`:58-59` |
| 2 | `EFF_FROM` | 有効開始日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | 処理日の道 → `DWH_CUSTOMER.EFF_FROM`（道 D） | 1. 処理日の道の編集。2. `D05_010`（道 D）: 処理日をそのまま入れる（取引開始日ではない）。道 B・C では触らない。個人法人区分だけが変わった顧客は版が作られないので、新しい区分の版の有効開始日は、区分が変わった日ではなく、ほかの属性が変わった日になるD5 | 移送（`p_mode='SET'` で手で流したときは編集） → 変更なし | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:70-73`、`plsql/pkg_dwh_customer.sql:44,133` |
| 3-D | `EFF_TO`（登録） | 有効終了日（現在の行は 9999-12-31） | `DATE` NOT NULL | 定数 `c_max_date`（無期限の日【推測】、`DATE '9999-12-31'`） | `c_max_date` → `DWH_CUSTOMER.EFF_TO` | 1. `D05_010`（道 D）: 9999-12-31 を入れる | 固定値（登録） | `plsql/pkg_dwh_customer.sql:29,134` |
| 3-C | `EFF_TO`（閉じる） | 同上 | 同上 | `MST_CALENDAR.NEXT_BIZ_DATE`（同上） | 処理日の道 → `v_proc_date - 1` → `DWH_CUSTOMER.EFF_TO`（閉じる版） | 1. 処理日の道の編集。2. `D05_010`（道 C）: 処理日から 1 を引く（暦の前日。丸めなし）。当たるのは、受信の当日分と結合でき 11 列のどれかが違う顧客の今の版 | 編集（更新・閉じる） | `plsql/pkg_dwh_customer.sql:63-101` |
| 3-B | `EFF_TO`（開き直す） | 同上 | 同上 | 定数 `c_max_date` | `c_max_date` → `DWH_CUSTOMER.EFF_TO`（この処理日に閉じた版） | 1. `D05_010`（道 B）: 9999-12-31 に戻す。当たるのは `EFF_TO = 処理日 − 1` かつ `UPD_PROC_DATE = 処理日` の行（再実行のときだけ） | 固定値（更新・開き直す） | `plsql/pkg_dwh_customer.sql:54-59` |
| 4-D | `CURRENT_FLG`（登録） | 現在フラグ（1:現在） | `CHAR(1)` NOT NULL | 定数 `'1'` | `'1'` → `DWH_CUSTOMER.CURRENT_FLG` | 1. `D05_010`（道 D）: `'1'` を入れる | 固定値（登録） | `plsql/pkg_dwh_customer.sql:135` |
| 4-C | `CURRENT_FLG`（閉じる） | 同上 | 同上 | 定数 `'0'` | `'0'` → `DWH_CUSTOMER.CURRENT_FLG`（閉じる版） | 1. `D05_010`（道 C）: `'0'` にする | 固定値（更新・閉じる） | `plsql/pkg_dwh_customer.sql:102` |
| 4-B | `CURRENT_FLG`（開き直す） | 同上 | 同上 | 定数 `'1'` | `'1'` → `DWH_CUSTOMER.CURRENT_FLG`（この処理日に閉じた版） | 1. `D05_010`（道 B）: `'1'` に戻す | 固定値（更新・開き直す） | `plsql/pkg_dwh_customer.sql:56` |
| 5 | `CUST_KBN` | 個人法人区分 | `VARCHAR2(1)` NOT NULL | 受信ファイル `cif_customer.dat`（同上）の項目（位置【不明】） | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.CUST_KBN`（個人法人区分（1:法人 2:個人 3:個人事業主）） → `DWH_CUSTOMER.CUST_KBN` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/cif_customer.ctl` が渡されていない）。2. `D05_010`（道 D）: そのまま移送。道 C の変化の判定（11 列）に入っていないので、区分だけが変わっても版は閉じられず、今の版に古い区分が残るD5 | 移送【推測】（取り込みでの編集は【不明】） → 変更なし | `plsql/pkg_dwh_customer.sql:66-77,87-97,117,136` |
| 6 | `CUST_NAME_KANJI` | 氏名・名称（漢字） | `VARCHAR2(120)` | 同上 | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.CUST_NAME_KANJI`（氏名・名称（漢字）） → `DWH_CUSTOMER.CUST_NAME_KANJI` | 1. 取り込み: 【不明】（同上）。2. `D05_010`（道 D）: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） → 変更なし | `plsql/pkg_dwh_customer.sql:118,137` |
| 7 | `CUST_NAME_KANA` | 氏名・名称（カナ） | `VARCHAR2(120)` | 同上 | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.CUST_NAME_KANA`（氏名・名称（カナ）） → `DWH_CUSTOMER.CUST_NAME_KANA` | 1. 取り込み: 【不明】（同上）。2. `D05_010`（道 D）: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） → 変更なし | `plsql/pkg_dwh_customer.sql:119,138` |
| 8 | `BIRTH_DATE` | 生年月日・設立日 | `DATE` | 同上 | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.BIRTH_YMD`（生年月日・設立日（YYYYMMDD）） → `DWH_CUSTOMER.BIRTH_DATE` | 1. 取り込み: 【不明】（同上）。2. `D05_010`（道 D）: `TO_DATE(BIRTH_YMD,'YYYYMMDD')` で日付にする。NULL は NULL。日付にならない値は文のエラーU10 | 編集 → 変更なし | `plsql/pkg_dwh_customer.sql:120,139` |
| 9 | `GENDER_CD` | 性別コード | `VARCHAR2(1)` | 同上 | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.GENDER_CD`（性別コード） → `DWH_CUSTOMER.GENDER_CD` | 1. 取り込み: 【不明】（同上）。2. `D05_010`（道 D）: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） → 変更なし | `plsql/pkg_dwh_customer.sql:121,140` |
| 10 | `INDUSTRY_CD` | 業種コード | `VARCHAR2(4)` | 同上 | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.INDUSTRY_CD`（業種コード） → `DWH_CUSTOMER.INDUSTRY_CD` | 1. 取り込み: 【不明】（同上）。2. `D05_010`（道 D）: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） → 変更なし | `plsql/pkg_dwh_customer.sql:122,141` |
| 11 | `MAIN_BRANCH_CD` | 主管店番 | `VARCHAR2(4)` | 同上 | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.MAIN_BRANCH_CD`（主管店番） → `DWH_CUSTOMER.MAIN_BRANCH_CD` | 1. 取り込み: 【不明】（同上）。2. `D05_010`（道 D）: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） → 変更なし | `plsql/pkg_dwh_customer.sql:123,142` |
| 12 | `CORP_NO` | 法人番号 | `VARCHAR2(13)` | 同上 | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.CORP_NO`（法人番号） → `DWH_CUSTOMER.CORP_NO` | 1. 取り込み: 【不明】（同上）。2. `D05_010`（道 D）: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） → 変更なし | `plsql/pkg_dwh_customer.sql:124,143` |
| 13 | `EMPLOYEE_CNT` | 従業員数 | `NUMBER(7)` | 同上 | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.EMPLOYEE_CNT`（従業員数） → `DWH_CUSTOMER.EMPLOYEE_CNT` | 1. 取り込み: 【不明】（同上）。2. `D05_010`（道 D）: `TO_NUMBER(EMPLOYEE_CNT)`（書式なし）で数値にする。数値にならない値は文のエラー。小数があれば列の定義（`NUMBER(7)`）で整数に丸まると考えられる【推測】U10 | 編集 → 変更なし | `plsql/pkg_dwh_customer.sql:125,144`、`ddl/04_dwh.sql:21` |
| 14 | `ANNUAL_SALES` | 年商（円） | `NUMBER(15)` | 同上 | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.ANNUAL_SALES`（年商（円）） → `DWH_CUSTOMER.ANNUAL_SALES` | 1. 取り込み: 【不明】（同上）。2. `D05_010`（道 D）: `TO_NUMBER(ANNUAL_SALES)`（書式なし）で数値にする。小数があれば列の定義（`NUMBER(15)`）で整数に丸まると考えられる【推測】。そのとき道 C の判定では丸める前の値と比べるので、毎日変わったと判定されると考えられる【推測】U10 | 編集 → 変更なし | `plsql/pkg_dwh_customer.sql:75,95,126,145`、`ddl/04_dwh.sql:22` |
| 15 | `OPEN_DATE` | 取引開始日 | `DATE` | 同上 | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.OPEN_YMD`（取引開始日（YYYYMMDD）） → `DWH_CUSTOMER.OPEN_DATE` | 1. 取り込み: 【不明】（同上）。2. `D05_010`（道 D）: `TO_DATE(OPEN_YMD,'YYYYMMDD')`。NULL は NULL。日付にならない値は文のエラーU10 | 編集 → 変更なし | `plsql/pkg_dwh_customer.sql:127,146` |
| 16 | `DECEASED_FLG` | 死亡・解散フラグ | `VARCHAR2(1)` | 同上 | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.DECEASED_FLG`（死亡・解散フラグ） → `DWH_CUSTOMER.DECEASED_FLG` | 1. 取り込み: 【不明】（同上）。2. `D05_010`（道 D）: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） → 変更なし | `plsql/pkg_dwh_customer.sql:128,147` |
| 17 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（同上） | 処理日の道 → `DWH_CUSTOMER.INS_PROC_DATE`（道 D） | 1. 処理日の道の編集。2. `D05_010`（道 D）: 処理日をそのまま入れる。次の再実行で道 A の削除の目印になる | 移送（`p_mode='SET'` で手で流したときは編集） → 変更なし | `plsql/pkg_dwh_customer.sql:148`、`:52-53` |
| 18-D | `UPD_PROC_DATE`（登録） | 更新処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（同上） | 処理日の道 → `DWH_CUSTOMER.UPD_PROC_DATE` | 1. 処理日の道の編集。2. `D05_010`（道 D）: 処理日を入れる | 移送（登録。`SET` のときは編集） | `plsql/pkg_dwh_customer.sql:149` |
| 18-C | `UPD_PROC_DATE`（閉じる） | 同上 | 同上 | 同上 | 処理日の道 → `DWH_CUSTOMER.UPD_PROC_DATE`（閉じる版） | 1. 処理日の道の編集。2. `D05_010`（道 C）: その日の処理日を入れる。次の再実行で道 B の開き直しの目印になる | 移送（更新・閉じる。`SET` のときは編集） | `plsql/pkg_dwh_customer.sql:103`、`:58-59` |
| 18-B | `UPD_PROC_DATE`（開き直す） | 同上 | 同上 | — | — | 道 B の `SET` に無い。開き直した版にも閉じたときの処理日が残る | 変更なし（開き直す） | `plsql/pkg_dwh_customer.sql:54-57` |
| 19 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | システムの値 `SEQ_CTL_RUN_ID.NEXTVAL`（`PKG_CTL_COMMON.START_RUN` の戻り値） | `SEQ_CTL_RUN_ID` → `START_RUN` の戻り値 → `v_run_id`（実行ID【推測】） → `DWH_CUSTOMER.INS_RUN_ID`（道 D） | 1. `START_RUN`: シーケンスの値を取り、`CTL_JOB_RUN` に登録してから返す。失敗すると NULL を返す。2. `D05_010`（道 D）: そのまま入れる。NULL のときは `NOT NULL` の違反で文のエラーになり、全体が取り消されるD28D28 | システム値 → 変更なし | `plsql/pkg_ctl_common.sql:125,135,136-140`、`plsql/pkg_dwh_customer.sql:43,150`、`ddl/04_dwh.sql:27` |
| 20-D | `UPD_TS`（登録） | 更新日時 | `TIMESTAMP` NOT NULL | システムの値 `SYSTIMESTAMP` | `SYSTIMESTAMP` → `DWH_CUSTOMER.UPD_TS` | 1. `D05_010`（道 D）: 文を実行した日時 | システム値（登録） | `plsql/pkg_dwh_customer.sql:151` |
| 20-C | `UPD_TS`（閉じる） | 同上 | 同上 | 同上 | 同上（閉じる版） | 1. `D05_010`（道 C）: 文を実行した日時 | システム値（更新・閉じる） | `plsql/pkg_dwh_customer.sql:104` |
| 20-B | `UPD_TS`（開き直す） | 同上 | 同上 | 同上 | 同上（この処理日に閉じた版） | 1. `D05_010`（道 B）: 文を実行した日時 | システム値（更新・開き直す） | `plsql/pkg_dwh_customer.sql:57` |

通しの区分（1 つの行が通る順。登録 → 後の処理日に閉じる → その処理日の再実行で開き直す）: `EFF_TO` は 固定値 → 編集（更新・閉じる） → 固定値（更新・開き直す）。`CURRENT_FLG` は 固定値 → 固定値（更新・閉じる） → 固定値（更新・開き直す）。`UPD_PROC_DATE` は 移送 → 移送（更新・閉じる） → 変更なし（開き直す）（`SET` で手で流したときは移送が編集になる）。`UPD_TS` は システム値 → システム値（更新・閉じる） → システム値（更新・開き直す）。どれも個別のデータフロー（`packages/PKG_DWH_CUSTOMER/40-dataflow.md` の 2.1）と同じ並び。DDL の列は 20（`ddl/04_dwh.sql:9-28`）で、上の 20 項目と一致する。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 1. 取り込み（`D02_020`） | 受信ファイルの行が `STG_CIF_CUSTOMER` に入る。見出し・トレーラの行の扱い、取り込み方（追加か置き換えか）、`WHEN` で読み飛ばす行は【不明】（制御ファイルが渡されていない）U2 | 制御ファイル `/cdwh/ctl/cif_customer.ctl`。`PROC_DATE` はシェルが制御ファイルに埋めた処理日が入ると考えられる【推測】 | `shell/load_cif.sh:60-63` |
| 2. 道 A（戻し・削除） | 減る（この処理日に作った版が消える。初回の実行では当たらない） | `INS_PROC_DATE = 処理日` | `plsql/pkg_dwh_customer.sql:52-53` |
| 3. 道 B（戻し・開き直す） | 行の数は変わらない（この処理日に閉じた版が今の版に戻る） | `EFF_TO = 処理日 − 1`、`UPD_PROC_DATE = 処理日` | `plsql/pkg_dwh_customer.sql:54-59` |
| 4. 受信の当日分 | 減る（ほかの処理日の行を外す） | `STG_CIF_CUSTOMER.PROC_DATE = 処理日` | `plsql/pkg_dwh_customer.sql:79,130` |
| 5. 道 C（閉じる顧客を選ぶ） | 減る（内部結合。今の版が無い顧客は落ちる。比べる 11 列がどれも同じ顧客も落ちる。`CUST_KBN` は比べないD5。年商に小数があると毎日選ばれると考えられる【推測】U10。受信に同じ顧客番号が 2 行あると、同じ版に 2 回当たり、製品の標準の動きとしてエラーになると考えられる【推測】U9） | `CUST_NO`、`CURRENT_FLG='1'`、11 列のどれかが `DECODE` で違う（NULL どうしは同じ） | `plsql/pkg_dwh_customer.sql:63-99` |
| 6. 道 C（閉じる版の更新） | 1 選んだ行 1 版 | `CUST_NO, EFF_FROM` | `plsql/pkg_dwh_customer.sql:99-104` |
| 7. 道 D（新しい版の登録） | 減る（今の版がある顧客は落ちる）。受信に同じ顧客番号が 2 行あると、主キーの重複でエラーになるU9 | `NOT EXISTS`（`CUST_NO`、`CURRENT_FLG='1'`） | `plsql/pkg_dwh_customer.sql:109-156`、`ddl/04_dwh.sql:29` |
| 8. 受信に無い顧客 | 触らない（今の版のまま残る）U12 | — | `plsql/pkg_dwh_customer.sql:12,84-86` |
| 9. 確定と取り消し | 道 A〜D は 1 回の `COMMIT` でまとめて確定する。途中のエラー（変換、`INS_RUN_ID` の NULL、主キーの重複など）では例外部の `ROLLBACK` で全部が取り消され、`RAISE` でジョブは異常になるD28D28U9U10 | `COMMIT`、`WHEN OTHERS THEN ROLLBACK; … RAISE` | `plsql/pkg_dwh_customer.sql:158,163-167` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D5、D28、U10、D28 ／ 関わる番号（行の有無）: U2、D5、D28、U9、U10、U12、D28

### 3.11 DWH_CUSTOMER_CONTACT（顧客連絡先）

- **作るジョブとサブプログラム**: ジョブ `D05_020`（顧客連絡先）→ `run_plsql.sh` → `PRC_DWH_CUSTOMER_CONTACT`（顧客連絡先統合）（`jobnet/CDWH_DAILY.txt:259-265`、`shell/run_plsql.sh:33,46-57`）。前段は `D01_010`（処理日更新）、`D02_020`（取込。`load_cif.sh`）。ジョブネットの中では `D05_010` の後に動く（`jobnet/CDWH_DAILY.txt` の `JN_D05_DWH_CUST`。棚卸しの 2.1）が、`DWH_CUSTOMER` は読まない。
- **出力の単位と並び順**: 受信の当日分 1 行につき 1 行（主キー `CUST_NO, ADDR_SEQ`。`ddl/04_dwh.sql:70`）。1 つの `MERGE` で、当たれば更新、無ければ登録（`plsql/prc_dwh_customer_contact.sql:44-83`）。その後、受信の当日分に無い行を消す（`:88-93`）。並び順は無し。
- **レイアウト**: テーブルなので無し。
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  CAL[(MST_CALENDAR<br/>営業日カレンダー)] --> SPD[D01_010 処理日更新<br/>PRC_SET_PROC_DATE]
  SPD --> PD[(CTL_PROC_DATE<br/>処理日付管理)]
  F2[/cif_address.dat<br/>顧客住所・連絡先ファイル【推測】<br/>HULFT CDWHR02 顧客管理/] --> LC[D02_020 取込<br/>load_cif.sh の SQL*Loader]
  CTLF[/cif_address.ctl<br/>制御ファイル 渡されていない/] --> LC
  PD --> LC
  LC --> S2[(STG_CIF_ADDRESS<br/>顧客住所・連絡先（受信）)]
  MC[(MST_CODE<br/>汎用コードマスタ)] --> CON
  S2 --> CON[D05_020 顧客連絡先<br/>PRC_DWH_CUSTOMER_CONTACT]
  PD -->|GET_PROC_DATE| CON
  RID([実行ID<br/>START_RUN の SEQ_CTL_RUN_ID]) --> CON
  TS([SYSTIMESTAMP]) --> CON
  CON -->|MERGE・DELETE| DCC[(DWH_CUSTOMER_CONTACT<br/>顧客連絡先)]
```

#### 項目ごとの移送と編集

処理日の道は 3.10 と同じ（`v_proc_date` は `plsql/prc_dwh_customer_contact.sql:30`）。STG の項目の入口は、受信ファイル `cif_address.dat`（HULFT `CDWHR02`、顧客管理）の項目（位置【不明】）。取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/cif_address.ctl` が渡されていない）（`shell/load_cif.sh:25,60-63`、`data/hulft/hulft_rcv.prm:21-22,34`）。`MERGE` の 1 つの文の中で行ごとに登録か更新のどちらか一方を通るので、区分は「登録／更新」の形で並べる（個別と同じ）。

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `CUST_NO` | 顧客番号 | `VARCHAR2(10)` NOT NULL | 受信ファイル `cif_address.dat`（HULFT `CDWHR02`、顧客管理）の項目（位置【不明】） | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.CUST_NO`（顧客番号） → `DWH_CUSTOMER_CONTACT.CUST_NO` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/cif_address.ctl` が渡されていない）。2. `D05_020`: 登録ではそのまま移送。更新では突き合わせのキーで触らない | 移送【推測】（取り込みでの編集は【不明】）（登録）／変更なし（更新。キー） | `plsql/prc_dwh_customer_contact.sql:46,63,80` |
| 2 | `ADDR_SEQ` | 住所連番（1:主たる住所） | `NUMBER(2)` NOT NULL | 同上 | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.ADDR_SEQ`（住所連番（01:主たる住所）） → `DWH_CUSTOMER_CONTACT.ADDR_SEQ` | 1. 取り込み: 【不明】（同上）。2. `D05_020`: `TO_NUMBER(ADDR_SEQ)` で数値にする（`'01'` は 1）。数値にならない値は文のエラー。`'1'` と `'01'` は同じキーになるU9U10。更新では突き合わせのキーで触らない | 編集（登録）／変更なし（更新。キー） | `plsql/prc_dwh_customer_contact.sql:47,63,80` |
| 3 | `ZIP_CD` | 郵便番号 | `VARCHAR2(7)` | 同上 | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.ZIP_CD`（郵便番号） → `DWH_CUSTOMER_CONTACT.ZIP_CD` | 1. 取り込み: 【不明】（同上）。2. `D05_020`: 登録・更新ともそのまま移送 | 移送【推測】（取り込みでの編集は【不明】）（登録・更新とも） | `plsql/prc_dwh_customer_contact.sql:48,65,80` |
| 4 | `PREFECTURE_CD` | 都道府県コード | `VARCHAR2(2)` | `MST_CODE.CODE_VALUE`（コード値。主管部署が保守する入口）。探す鍵は受信ファイル `cif_address.dat` の項目（位置【不明】）から入る `STG_CIF_ADDRESS.ADDRESS1` | `MST_CODE.CODE_VALUE`（`CODE_TYPE='PREF'`、`VALID_FLG='1'`）＋ 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.ADDRESS1`（住所1（都道府県・市区町村）） → `DWH_CUSTOMER_CONTACT.PREFECTURE_CD` | 1. 取り込み（鍵の住所1）: 【不明】（同上）。2. `D05_020`: `MST_CODE` のうち `CODE_TYPE='PREF'` かつ `VALID_FLG='1'` で、`ADDRESS1 LIKE CODE_NAME || '%'` に当たる行の `CODE_VALUE` の最小値（文字の比べ）を入れる。当たらなければ NULL。3 文字以上のコード値が当たると列の桁を超えてエラー。登録・更新ともU11 | 編集（登録・更新とも） | `plsql/prc_dwh_customer_contact.sql:49-53,66,80`、`ddl/01_mst.sql:142-143`、`ddl/04_dwh.sql:59` |
| 5 | `ADDRESS1` | 住所1 | `VARCHAR2(200)` | 受信ファイル `cif_address.dat`（同上）の項目（位置【不明】） | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.ADDRESS1`（住所1（都道府県・市区町村）） → `DWH_CUSTOMER_CONTACT.ADDRESS1` | 1. 取り込み: 【不明】（同上）。2. `D05_020`: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】）（登録・更新とも） | `plsql/prc_dwh_customer_contact.sql:54,67,80` |
| 6 | `ADDRESS2` | 住所2 | `VARCHAR2(200)` | 同上 | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.ADDRESS2`（住所2（番地・建物）） → `DWH_CUSTOMER_CONTACT.ADDRESS2` | 1. 取り込み: 【不明】（同上）。2. `D05_020`: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】）（登録・更新とも） | `plsql/prc_dwh_customer_contact.sql:55,68,80` |
| 7 | `TEL_NO` | 電話番号 | `VARCHAR2(15)` | 同上 | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.TEL_NO`（電話番号） → `DWH_CUSTOMER_CONTACT.TEL_NO` | 1. 取り込み: 【不明】（同上）。2. `D05_020`: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】）（登録・更新とも） | `plsql/prc_dwh_customer_contact.sql:56,69,81` |
| 8 | `MOBILE_NO` | 携帯電話番号 | `VARCHAR2(15)` | 同上 | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.MOBILE_NO`（携帯電話番号） → `DWH_CUSTOMER_CONTACT.MOBILE_NO` | 1. 取り込み: 【不明】（同上）。2. `D05_020`: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】）（登録・更新とも） | `plsql/prc_dwh_customer_contact.sql:57,70,81` |
| 9 | `EMAIL` | メールアドレス | `VARCHAR2(256)` | 同上 | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.EMAIL`（メールアドレス） → `DWH_CUSTOMER_CONTACT.EMAIL` | 1. 取り込み: 【不明】（同上）。2. `D05_020`: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】）（登録・更新とも） | `plsql/prc_dwh_customer_contact.sql:58,71,81` |
| 10 | `WORKPLACE_NAME` | 勤務先名 | `VARCHAR2(120)` | 同上 | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.WORKPLACE_NAME`（勤務先名） → `DWH_CUSTOMER_CONTACT.WORKPLACE_NAME` | 1. 取り込み: 【不明】（同上）。2. `D05_020`: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】）（登録・更新とも） | `plsql/prc_dwh_customer_contact.sql:59,72,81` |
| 11 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | 処理日の道 → `DWH_CUSTOMER_CONTACT.INS_PROC_DATE` | 1. 処理日の道の編集。2. `D05_020`: 登録で処理日を入れる。更新では触らない | 移送（`SET` で手で流したときは編集）（登録）／変更なし（更新） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:70-73`、`plsql/prc_dwh_customer_contact.sql:30,82` |
| 12 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | 同上 | 処理日の道 → `DWH_CUSTOMER_CONTACT.UPD_PROC_DATE` | 1. 処理日の道の編集。2. `D05_020`: 登録・更新とも処理日。値が変わらなくても当たった行は毎日更新される | 移送（`SET` で手で流したときは編集）（登録・更新とも） | `plsql/prc_dwh_customer_contact.sql:73,82` |
| 13 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | システムの値 `SEQ_CTL_RUN_ID.NEXTVAL`（`START_RUN` の戻り値） | `SEQ_CTL_RUN_ID` → `START_RUN` の戻り値 → `v_run_id`（実行ID【推測】） → `DWH_CUSTOMER_CONTACT.INS_RUN_ID` | 1. `START_RUN`: 失敗すると NULL。2. `D05_020`: 登録でそのまま入れる。NULL なら登録が 1 行でもあれば `NOT NULL` の違反で文のエラー（全体が取り消される）。更新では触らないD28D28 | システム値（登録）／変更なし（更新） | `plsql/pkg_ctl_common.sql:125,135,136-140`、`plsql/prc_dwh_customer_contact.sql:29,82`、`ddl/04_dwh.sql:68` |
| 14 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | システムの値 `SYSTIMESTAMP` | `SYSTIMESTAMP` → `DWH_CUSTOMER_CONTACT.UPD_TS` | 1. `D05_020`: 文を実行した日時。登録・更新とも | システム値（登録・更新とも） | `plsql/prc_dwh_customer_contact.sql:74,82` |

DDL の列は 14（`ddl/04_dwh.sql:56-69`）で、上の 14 項目と一致する。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 1. 取り込み（`D02_020`） | 受信ファイルの行が `STG_CIF_ADDRESS` に入る。見出し・トレーラの扱い、取り込み方、読み飛ばしは【不明】U2 | 制御ファイル `/cdwh/ctl/cif_address.ctl` | `shell/load_cif.sh:60-63` |
| 2. 受信の当日分 | 減る。0 件ならエラー（-20131）で止まり、何も書かない | `PROC_DATE = 処理日`、`v_in_cnt = 0` | `plsql/prc_dwh_customer_contact.sql:34-40,61` |
| 3. 都道府県コード | まとまる（当たる `MST_CODE` の行が複数でも `MIN` で 1 つ）。行の数は変わらないU11 | `CODE_TYPE='PREF'`、`VALID_FLG='1'`、`LIKE` | `plsql/prc_dwh_customer_contact.sql:49-53` |
| 4. 登録・更新 | 1 受信行 1 行。受信に同じキー（顧客番号と数値にした住所連番）が 2 行あると、登録では主キーの重複のエラー、更新では同じ行に 2 回当たり製品の標準の動きとしてエラーになると考えられる【推測】U9 | `CUST_NO, ADDR_SEQ` | `plsql/prc_dwh_customer_contact.sql:63`、`ddl/04_dwh.sql:70` |
| 5. 削除 | 減る（受信の当日分に無い行が消える） | `NOT EXISTS`（`PROC_DATE`、`CUST_NO`、`TO_NUMBER(ADDR_SEQ)`） | `plsql/prc_dwh_customer_contact.sql:88-93` |
| 6. 確定と取り消し | `MERGE` と削除は 1 回の `COMMIT` で確定する。途中のエラー（変換、`INS_RUN_ID` の NULL、主キーの重複、都道府県コードの桁あふれなど）では全部が取り消され、ジョブは異常になるD28D28U9U10U11 | `COMMIT`、`WHEN OTHERS THEN ROLLBACK; … RAISE` | `plsql/prc_dwh_customer_contact.sql:95,100-104` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D28、U9、U10、U11、D28 ／ 関わる番号（行の有無）: U2、D28、U9、U10、U11、D28

### 3.12 DWH_LOAN_CONTRACT（貸出契約）

- **作るジョブとサブプログラム**: ジョブ `D06_010`（貸出契約）→ `run_plsql.sh` → `PKG_DWH_LOAN_CONTRACT.RUN`（貸出契約統合の入口）（`jobnet/CDWH_DAILY.txt:301-307`、`shell/run_plsql.sh:33,46-57`）。前段は `D01_010`（処理日更新）、`D03_020`（取込。`load_loan.sh`（融資ファイル取込）の SQL*Loader）。
- **出力の単位と並び順**: 当日分の `STG_LN_CONTRACT` の 1 行が 1 契約 1 行になる（主キー `LOAN_NO`。`ddl/04_dwh.sql:132`）。取扱店番ごとに分けて店番の昇順に `MERGE` し（店ごとに確定）、貸出番号が同じ行があれば更新、無ければ登録（`plsql/pkg_dwh_loan_contract.sql:50-104`）。表に入る行の順には意味は無い。
- **レイアウト**: テーブルなので無し。
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  CAL[(MST_CALENDAR<br/>営業日カレンダー)] --> SPD[D01_010 処理日更新<br/>PRC_SET_PROC_DATE]
  SPD --> PD[(CTL_PROC_DATE<br/>処理日付管理)]
  F3[/ln_contract.dat<br/>貸出契約ファイル【推測】<br/>HULFT CDWHR04 融資システム/] --> LL[D03_020 取込<br/>load_loan.sh の SQL*Loader]
  CTLF[/ln_contract.ctl<br/>制御ファイル 渡されていない/] --> LL
  PD --> LL
  LL --> S3[(STG_LN_CONTRACT<br/>貸出契約（受信）)]
  S3 --> LNC[D06_010 貸出契約<br/>PKG_DWH_LOAN_CONTRACT.RUN<br/>店ごとに MERGE・確定]
  PD -->|GET_PROC_DATE| LNC
  RID([実行ID<br/>START_RUN の SEQ_CTL_RUN_ID]) --> LNC
  TS([SYSTIMESTAMP]) --> LNC
  K([固定値<br/>0・90]) --> LNC
  BR[(MST_BRANCH<br/>店舗マスタ)] -.->|外部キーの検査だけ| LNC
  PR[(MST_PRODUCT<br/>融資商品マスタ)] -.->|外部キーの検査だけ| LNC
  LNC -->|MERGE| T1[(DWH_LOAN_CONTRACT<br/>貸出契約)]
```

#### 項目ごとの移送と編集

処理日の道は 3.10 と同じ（`v_proc_date` は `plsql/pkg_dwh_loan_contract.sql:42`）。STG の項目の入口は、受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）。取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）（`shell/load_loan.sh:26,62-63`、`data/hulft/hulft_rcv.prm:53-54,66`）。どの項目も、その店の `MERGE` がエラーになると、その店の当日の契約は 1 件も反映されない（行の絞り込みの段 5）。

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` NOT NULL | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.LOAN_NO`（貸出番号） → `DWH_LOAN_CONTRACT.LOAN_NO` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）。2. `D06_010`: 登録ではそのまま移送。更新では突き合わせのキーで `SET` に無い | 移送【推測】（取り込みでの編集は【不明】）（登録）／変更なし（更新） | `plsql/pkg_dwh_loan_contract.sql:58,77,94,98` |
| 2 | `CUST_NO` | 顧客番号 | `NUMBER(10)` NOT NULL | 同上 | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.CUST_NO`（顧客番号。`VARCHAR2(10)`） → `DWH_LOAN_CONTRACT.CUST_NO` | 1. 取り込み: 【不明】（同上）。2. `D06_010`: 文字の値を数値の列に入れるので暗黙に数値へ変わる。先頭のゼロは消え、数字でない文字があればエラー（その店ごと捨てられる）。登録・更新ともD9 | 編集 | `plsql/pkg_dwh_loan_contract.sql:59,79,98`、`ddl/03_stg.sql:96`、`ddl/04_dwh.sql:116` |
| 3 | `BRANCH_CD` | 取扱店番 | `VARCHAR2(4)` NOT NULL | 同上 | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.BRANCH_CD`（取扱店番） → `DWH_LOAN_CONTRACT.BRANCH_CD` | 1. 取り込み: 【不明】（同上）。2. `D06_010`: そのまま移送（店のループの単位にも使う）。`MST_BRANCH` の外部キーなので、無い店番はエラー（その店ごと捨てられる） | 移送【推測】（取り込みでの編集は【不明】） | `plsql/pkg_dwh_loan_contract.sql:50-53,60,75,80,98`、`ddl/04_dwh.sql:133` |
| 4 | `PRODUCT_CD` | 融資商品コード | `VARCHAR2(6)` NOT NULL | 同上 | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.PRODUCT_CD`（融資商品コード） → `DWH_LOAN_CONTRACT.PRODUCT_CD` | 1. 取り込み: 【不明】（同上）。2. `D06_010`: そのまま移送。`MST_PRODUCT` の外部キーなので、無いコードはエラー（その店ごと捨てられる） | 移送【推測】（取り込みでの編集は【不明】） | `plsql/pkg_dwh_loan_contract.sql:61,81,98`、`ddl/04_dwh.sql:134` |
| 5 | `CONTRACT_DATE` | 契約日 | `DATE` | 同上 | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.CONTRACT_YMD`（契約日（YYYYMMDD）） → `DWH_LOAN_CONTRACT.CONTRACT_DATE` | 1. 取り込み: 【不明】（同上）。2. `D06_010`: `TO_DATE(CONTRACT_YMD,'YYYYMMDD')`。NULL は NULL | 編集 | `plsql/pkg_dwh_loan_contract.sql:62,82,98` |
| 6 | `MATURITY_DATE` | 最終期日 | `DATE` | 同上 | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.MATURITY_YMD`（最終期日（YYYYMMDD）） → `DWH_LOAN_CONTRACT.MATURITY_DATE` | 1. 取り込み: 【不明】（同上）。2. `D06_010`: `TO_DATE(MATURITY_YMD,'YYYYMMDD')` | 編集 | `plsql/pkg_dwh_loan_contract.sql:63,83,98` |
| 7 | `CONTRACT_AMT` | 契約金額（円） | `NUMBER(15)` | 同上 | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.CONTRACT_AMT`（契約金額（円）） → `DWH_LOAN_CONTRACT.CONTRACT_AMT` | 1. 取り込み: 【不明】（同上）。2. `D06_010`: `TO_NUMBER(CONTRACT_AMT)`（書式なし）。小数があれば列の定義（`NUMBER(15)`）で整数に丸まると考えられる【推測】 | 編集 | `plsql/pkg_dwh_loan_contract.sql:64,84,99`、`ddl/04_dwh.sql:121` |
| 8 | `RATE` | 適用金利（%） | `NUMBER(7,5)` | 同上 | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.RATE`（適用金利（%、小数点以下5桁）） → `DWH_LOAN_CONTRACT.RATE` | 1. 取り込み: 【不明】（同上）。2. `D06_010`: `TO_NUMBER(RATE)`（書式なし）。小数点の文字はセッションの設定による【推測】。列の小数 5 桁に丸められて入るU14 | 編集 | `plsql/pkg_dwh_loan_contract.sql:65,85,99`、`ddl/04_dwh.sql:122`、`shell/batch.env:19` |
| 9 | `REPAY_METHOD` | 返済方法 | `VARCHAR2(2)` | 同上 | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.REPAY_METHOD`（返済方法） → `DWH_LOAN_CONTRACT.REPAY_METHOD` | 1. 取り込み: 【不明】（同上）。2. `D06_010`: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/pkg_dwh_loan_contract.sql:66,86,99` |
| 10 | `REPAY_DAY` | 約定返済日（31は月末） | `NUMBER(2)` | 同上 | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.REPAY_DAY`（約定返済日（31は月末）） → `DWH_LOAN_CONTRACT.REPAY_DAY` | 1. 取り込み: 【不明】（同上）。2. `D06_010`: `TO_NUMBER(REPAY_DAY)` | 編集 | `plsql/pkg_dwh_loan_contract.sql:67,87,99` |
| 11 | `RESTRUCT_FLG` | 条件変更フラグ（1:貸出条件緩和あり） | `CHAR(1)` NOT NULL | 同上（NULL のときは定数 `'0'`） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.RESTRUCT_FLG`（条件変更フラグ（1:貸出条件緩和あり）） → `NVL(…,'0')` → `DWH_LOAN_CONTRACT.RESTRUCT_FLG` | 1. 取り込み: 【不明】（同上）。2. `D06_010`: `NVL(RESTRUCT_FLG,'0')`。NULL なら `'0'` | 編集 | `plsql/pkg_dwh_loan_contract.sql:68,88,99` |
| 12 | `STATUS_CD` | 契約状態（10:実行中 90:完済 99:取消） | `VARCHAR2(2)` NOT NULL | 同上 | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.STATUS_CD`（契約状態（10:実行中 90:完済 99:取消）） → `DWH_LOAN_CONTRACT.STATUS_CD` | 1. 取り込み: 【不明】（同上）。2. `D06_010`: そのまま移送。NULL なら `NOT NULL` の違反でエラー（受信側は NULL を許す。その店ごと捨てられる） | 移送【推測】（取り込みでの編集は【不明】） | `plsql/pkg_dwh_loan_contract.sql:69,89,99`、`ddl/03_stg.sql:106`、`ddl/04_dwh.sql:126` |
| 13 | `CLOSE_DATE` | 完済日 | `DATE` | 同上（`STG_LN_CONTRACT.CLOSE_YMD` と `STATUS_CD`） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.CLOSE_YMD`（完済日（YYYYMMDD））・`STG_LN_CONTRACT.STATUS_CD`（契約状態） → `CASE` → `DWH_LOAN_CONTRACT.CLOSE_DATE` | 1. 取り込み: 【不明】（同上）。2. `D06_010`: `STATUS_CD = '90'` なら `TO_DATE(CLOSE_YMD,'YYYYMMDD')`、それ以外（`'10'`・`'99'`・NULL・ほかの値）は NULL。更新でも NULL で上書きする | 編集 | `plsql/pkg_dwh_loan_contract.sql:70-72,90,100` |
| 14 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | 処理日の道 → `DWH_LOAN_CONTRACT.INS_PROC_DATE` | 1. 処理日の道の編集。2. `D06_010`: 登録で処理日を入れる。更新では触らない | 移送（`SET` で手で流したときは編集）（登録）／変更なし（更新） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:70-73`、`plsql/pkg_dwh_loan_contract.sql:42,96,100` |
| 15 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | 同上 | 処理日の道 → `DWH_LOAN_CONTRACT.UPD_PROC_DATE` | 1. 処理日の道の編集。2. `D06_010`: 登録・更新とも処理日 | 移送（`SET` で手で流したときは編集） | `plsql/pkg_dwh_loan_contract.sql:91,100` |
| 16 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | システムの値 `SEQ_CTL_RUN_ID.NEXTVAL`（`START_RUN` の戻り値） | `SEQ_CTL_RUN_ID` → `START_RUN` の戻り値 → `v_run_id`（実行ID【推測】） → `DWH_LOAN_CONTRACT.INS_RUN_ID` | 1. `START_RUN`: 失敗すると NULL。2. `D06_010`: 登録でそのまま入れる。NULL なら新しい契約がある店の `MERGE` は `NOT NULL` の違反でエラーになり、握りつぶされて店ごと捨てられる（ジョブは正常）。更新では触らないD28D28 | システム値（登録）／変更なし（更新） | `plsql/pkg_ctl_common.sql:125,135,136-140`、`plsql/pkg_dwh_loan_contract.sql:41,96,100,105-107`、`ddl/04_dwh.sql:130` |
| 17 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | システムの値 `SYSTIMESTAMP` | `SYSTIMESTAMP` → `DWH_LOAN_CONTRACT.UPD_TS` | 1. `D06_010`: 文を実行した日時。登録・更新とも | システム値 | `plsql/pkg_dwh_loan_contract.sql:92,100` |

DDL の列は 17（`ddl/04_dwh.sql:115-131`）で、上の 17 項目と一致する。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 1. 取り込み（`D03_020`） | 受信ファイルの行が `STG_LN_CONTRACT` に入る。見出し・トレーラの扱い、読み飛ばし、取り込み方（同じ処理日で取り込み直したときに前の行を消すか、追加するか）は【不明】。追加なら当日分に同じ貸出番号が重なるU2U2 | 制御ファイル `/cdwh/ctl/ln_contract.ctl` | `shell/load_loan.sh:62-63` |
| 2. 当日分を読む | 減る（ほかの処理日の行を外す） | `PROC_DATE = 処理日` | `plsql/pkg_dwh_loan_contract.sql:52,74` |
| 3. 店ごとに分ける | 単位が変わる（取扱店ごとに 1 回の `MERGE`。店番の昇順） | `SELECT DISTINCT BRANCH_CD … ORDER BY 1`、`BRANCH_CD = r_br.BRANCH_CD` | `plsql/pkg_dwh_loan_contract.sql:50-53,75` |
| 4. 店の中の `MERGE` | 1 受信行 1 行（貸出番号で突き合わせ）。同じ店の中に同じ貸出番号が 2 行あるとエラー（登録は主キーの重複。更新は同じ行に 2 回当たり、製品の標準の動きとしてエラーになると考えられる【推測】）。同じ貸出番号が別々の店の行にあると、店ごとの別の `MERGE` なのでエラーにならず、店番の昇順で後の店の値で上書きされる（登録処理日・登録実行ID は先の店のまま）【事実】 | `ON (t.LOAN_NO = s.LOAN_NO)` | `plsql/pkg_dwh_loan_contract.sql:50-53,77-104` |
| 5. 店の `MERGE` が失敗 | 減る（その店の当日の行が全部反映されない。変更が残らないのは【推測】）。エラーは `WHEN OTHERS THEN NULL` で捨てられ、記録も件数の加算もせず次の店へ進み、ジョブは正常で終わる。エラーになる例: 変換、`CUST_NO` に数字でない文字、`STATUS_CD` の NULL、店舗・商品マスタに無いコード、同じ店の中の同じ貸出番号、`INS_RUN_ID` の NULLD6D28D9D28 | `WHEN OTHERS THEN NULL` | `plsql/pkg_dwh_loan_contract.sql:55-108`、`ddl/04_dwh.sql:126,130,133-134` |
| 6. 確定 | 店ごとに `COMMIT`。先に成功した店の分は、後の店の失敗や店のループの外のエラーでは戻らない | `COMMIT` | `plsql/pkg_dwh_loan_contract.sql:104,113-117` |
| 7. 当日分に無い契約 | 変わらない（消さず、状態も変えない。前の値のまま残る）B7 | — | `plsql/pkg_dwh_loan_contract.sql:56-101`、`ddl/04_dwh.sql:138` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D28、D9、U14、D28 ／ 関わる番号（行の有無）: U2、D6、D28、D9、B7、U2、D28、U53

### 3.13 DWH_LOAN_BALANCE_DAILY（貸出残高日次）

- **作るジョブとサブプログラム**: ジョブ `D06_020`（貸出残高）→ `run_plsql.sh` → `PRC_DWH_LOAN_BALANCE`（貸出残高日次反映）。中で `PKG_PARTITION_UTIL.ENSURE_PARTITION`（パーティションの確保）と `PKG_PARTITION_UTIL.EXCHANGE_FOR`（パーティションの交換）を呼ぶ（`jobnet/CDWH_DAILY.txt:314-320`、`shell/run_plsql.sh:33,46-57`、`plsql/prc_dwh_loan_balance.sql:71-72`）。前段は `D01_010`、`D03_020`（取込。`load_loan.sh`）、ジョブネットの中で `D06_010`（契約は読まない）。行を消すのは、月次の `M06_010`（パーティション削除）→ `PRC_PURGE_HISTORY`（保存期間切れ削除）→ `PKG_PARTITION_UTIL.TRUNCATE_OLD`（保存期間切れパーティションの削除）。
- **出力の単位と並び順**: 1 基準日 1 貸出 1 行（主キー `BASE_DATE, LOAN_NO`。日のパーティション。`ddl/04_dwh.sql:168-171`）。処理日のパーティションの行が、作業表 `DWH_LOAN_BALANCE_WK`（貸出残高（交換用作業表））の行と入れ替わる。並び順は無し。
- **レイアウト**: テーブルなので無し。
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  CAL[(MST_CALENDAR<br/>営業日カレンダー)] --> SPD[D01_010 処理日更新<br/>PRC_SET_PROC_DATE]
  SPD --> PD[(CTL_PROC_DATE<br/>処理日付管理)]
  F4[/ln_balance.dat<br/>貸出残高ファイル【推測】<br/>HULFT CDWHR05 融資システム/] --> LL[D03_020 取込<br/>load_loan.sh の SQL*Loader]
  CTLF[/ln_balance.ctl<br/>制御ファイル 渡されていない/] --> LL
  PD --> LL
  LL --> S4[(STG_LN_BALANCE<br/>貸出残高（受信）)]
  S4 --> LNB[D06_020 貸出残高<br/>PRC_DWH_LOAN_BALANCE]
  PD -->|GET_PROC_DATE| LNB
  RID([実行ID<br/>START_RUN の SEQ_CTL_RUN_ID]) --> LNB
  TS([SYSTIMESTAMP]) --> LNB
  LNB -->|TRUNCATE・INSERT| WK[(DWH_LOAN_BALANCE_WK<br/>貸出残高（交換用作業表）)]
  WK --> EX[D06_020 貸出残高<br/>PKG_PARTITION_UTIL.ENSURE_PARTITION・EXCHANGE_FOR]
  EX -->|当日パーティションの交換| T3[(DWH_LOAN_BALANCE_DAILY<br/>貸出残高日次)]
  CP[(CTL_PARAM<br/>パラメータ 群 PURGE)] --> PUR[M06_010 パーティション削除<br/>PRC_PURGE_HISTORY・TRUNCATE_OLD]
  PD -->|GET_PROC_DATE| PUR
  PUR -->|保存期間切れのパーティションを削除| T3
```

#### 項目ごとの移送と編集

処理日の道は 3.10 と同じ（`v_proc_date` は `plsql/prc_dwh_loan_balance.sql:30`）。STG の項目の入口は、受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）。取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl` が渡されていない）（`shell/load_loan.sh:26,62-63`、`data/hulft/hulft_rcv.prm:69-70,82`）。どの項目も、作業表に `INSERT`（`plsql/prc_dwh_loan_balance.sql:50-65`）した値が、パーティションの交換（`plsql/pkg_partition_util.sql:109-112`）でそのまま日次の表の当日パーティションに入る。交換は値を変えない【推測】（交換という文の意味から。個別の `40-dataflow.md` の 2.3 と同じ扱い）。

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_DATE` | 基準日 | `DATE` NOT NULL | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】） | 受信ファイル `ln_balance.dat` → `STG_LN_BALANCE.BASE_YMD`（基準日（YYYYMMDD）） → `DWH_LOAN_BALANCE_WK.BASE_DATE`（基準日） → `DWH_LOAN_BALANCE_DAILY.BASE_DATE` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl` が渡されていない）。2. `D06_020`: 当日分に `BASE_YMD <> TO_CHAR(処理日,'YYYYMMDD')` の行が 1 行でもあれば -20111 で止まる。通った行を `TO_DATE(BASE_YMD,'YYYYMMDD')` で日付にして作業表に入れる（値は処理日と同じ日になる）。3. 交換: そのまま | 編集 | `plsql/prc_dwh_loan_balance.sql:38-46,54`、`plsql/pkg_partition_util.sql:109-112` |
| 2 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` NOT NULL | 同上 | 受信ファイル `ln_balance.dat` → `STG_LN_BALANCE.LOAN_NO`（貸出番号） → `DWH_LOAN_BALANCE_WK.LOAN_NO`（貸出番号） → `DWH_LOAN_BALANCE_DAILY.LOAN_NO` | 1. 取り込み: 【不明】（同上）。2. `D06_020`: そのまま作業表へ（同じ貸出番号の 2 行は作業表の主キーの重複でエラー）。3. 交換: そのまま | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_dwh_loan_balance.sql:55`、`ddl/04_dwh.sql:195`、`plsql/pkg_partition_util.sql:109-112` |
| 3 | `PRINCIPAL_BAL` | 元金残高（円） | `NUMBER(15)` NOT NULL | 同上 | 受信ファイル `ln_balance.dat` → `STG_LN_BALANCE.PRINCIPAL_BAL`（元金残高（円）） → `DWH_LOAN_BALANCE_WK.PRINCIPAL_BAL`（元金残高（円）） → `DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL` | 1. 取り込み: 【不明】（同上）。2. `D06_020`: `TO_NUMBER(PRINCIPAL_BAL)`（書式なし）→ `NVL(…, 0)`（NULL は 0）。小数があれば列の定義で整数に丸まると考えられる【推測】。3. 交換: そのまま | 編集 | `plsql/prc_dwh_loan_balance.sql:56`、`ddl/04_dwh.sql:187` |
| 4 | `ACCRUED_INT` | 未収利息（円） | `NUMBER(15)` NOT NULL | 同上 | 受信ファイル `ln_balance.dat` → `STG_LN_BALANCE.ACCRUED_INT`（未収利息（円）） → `DWH_LOAN_BALANCE_WK.ACCRUED_INT`（未収利息（円）） → `DWH_LOAN_BALANCE_DAILY.ACCRUED_INT` | 1. 取り込み: 【不明】（同上）。2. `D06_020`: `TO_NUMBER(ACCRUED_INT)` → `NVL(…, 0)`。3. 交換: そのまま | 編集 | `plsql/prc_dwh_loan_balance.sql:57` |
| 5 | `LAST_REPAY_DATE` | 最終入金日 | `DATE` | 同上 | 受信ファイル `ln_balance.dat` → `STG_LN_BALANCE.LAST_REPAY_YMD`（最終入金日（YYYYMMDD）） → `DWH_LOAN_BALANCE_WK.LAST_REPAY_DATE`（最終入金日） → `DWH_LOAN_BALANCE_DAILY.LAST_REPAY_DATE` | 1. 取り込み: 【不明】（同上）。2. `D06_020`: `TO_DATE(LAST_REPAY_YMD,'YYYYMMDD')`。3. 交換: そのまま | 編集 | `plsql/prc_dwh_loan_balance.sql:58` |
| 6 | `NEXT_DUE_DATE` | 次回約定日 | `DATE` | 同上 | 受信ファイル `ln_balance.dat` → `STG_LN_BALANCE.NEXT_DUE_YMD`（次回約定日（YYYYMMDD）） → `DWH_LOAN_BALANCE_WK.NEXT_DUE_DATE`（次回約定日） → `DWH_LOAN_BALANCE_DAILY.NEXT_DUE_DATE` | 1. 取り込み: 【不明】（同上）。2. `D06_020`: `TO_DATE(NEXT_DUE_YMD,'YYYYMMDD')`。3. 交換: そのまま | 編集 | `plsql/prc_dwh_loan_balance.sql:59` |
| 7 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | 処理日の道 → `DWH_LOAN_BALANCE_WK.INS_PROC_DATE`（登録処理日） → `DWH_LOAN_BALANCE_DAILY.INS_PROC_DATE` | 1. 処理日の道の編集。2. `D06_020`: 処理日を作業表に入れる。3. 交換: そのまま | 移送（`SET` で手で流したときは編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:70-73`、`plsql/prc_dwh_loan_balance.sql:30,60` |
| 8 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | 同上 | 処理日の道 → `DWH_LOAN_BALANCE_WK.UPD_PROC_DATE`（更新処理日） → `DWH_LOAN_BALANCE_DAILY.UPD_PROC_DATE` | 1. 処理日の道の編集。2. `D06_020`: 処理日を作業表に入れる。3. 交換: そのまま | 移送（`SET` で手で流したときは編集） | `plsql/prc_dwh_loan_balance.sql:61` |
| 9 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | システムの値 `SEQ_CTL_RUN_ID.NEXTVAL`（`START_RUN` の戻り値） | `SEQ_CTL_RUN_ID` → `START_RUN` の戻り値 → `v_run_id`（実行ID【推測】） → `DWH_LOAN_BALANCE_WK.INS_RUN_ID`（登録実行ID） → `DWH_LOAN_BALANCE_DAILY.INS_RUN_ID` | 1. `START_RUN`: 失敗すると NULL。2. `D06_020`: 作業表に入れる。NULL なら当日分が 1 行でもあれば `NOT NULL` の違反でエラー（ジョブは異常、交換は行われない）D28D28。3. 交換: そのまま | システム値 | `plsql/pkg_ctl_common.sql:125,135,136-140`、`plsql/prc_dwh_loan_balance.sql:29,62`、`ddl/04_dwh.sql:193` |
| 10 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | システムの値 `SYSTIMESTAMP` | `SYSTIMESTAMP` → `DWH_LOAN_BALANCE_WK.UPD_TS`（更新日時） → `DWH_LOAN_BALANCE_DAILY.UPD_TS` | 1. `D06_020`: 作業表に登録した日時（交換の時刻ではない）。2. 交換: そのまま | システム値 | `plsql/prc_dwh_loan_balance.sql:63` |

DDL の列は 10（`ddl/04_dwh.sql:158-167`）で、上の 10 項目と一致する。作業表と同じ列の並びと型である（`ddl/04_dwh.sql:185-194`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 1. 取り込み（`D03_020`） | 受信ファイルの行が `STG_LN_BALANCE` に入る。見出し・トレーラの扱い、読み飛ばし、取り込み方（取り込み直したときに追加か置き換えか）は【不明】。追加なら当日分に同じ貸出番号が重なり、段 5 の主キーの重複で異常終了するU2U2 | 制御ファイル `/cdwh/ctl/ln_balance.ctl` | `shell/load_loan.sh:62-63` |
| 2. 作業表を空にする | 減る（作業表の全行。DDL なので前の変更も確定する） | `TRUNCATE TABLE DWH_LOAN_BALANCE_WK` | `plsql/prc_dwh_loan_balance.sql:34`、`product-behavior.md` の「Oracle の SQL と PL/SQL」 |
| 3. 当日分を読む | 減る（ほかの処理日の行を外す） | `PROC_DATE = 処理日` | `plsql/prc_dwh_loan_balance.sql:42,65` |
| 4. 基準日の確かめ | 1 行でも基準日が処理日と違えばエラー（-20111）で止まり、作業表にも日次の表にも入らない。当日分が 0 行のときは `SUM` が NULL になって止まらず、0 行の作業表と交換して当日の残高が空になるB6 | `BASE_YMD <> TO_CHAR(処理日,'YYYYMMDD')` の行数 > 0 | `plsql/prc_dwh_loan_balance.sql:38-46` |
| 5. 作業表への登録 | 1 受信行 1 行。同じ貸出番号の 2 行は主キーの重複、`INS_RUN_ID` の NULL は `NOT NULL` の違反でエラー（ジョブは異常、交換は行われない）D28D28 | 作業表の主キー `BASE_DATE, LOAN_NO` | `plsql/prc_dwh_loan_balance.sql:50-67,74-78`、`ddl/04_dwh.sql:195` |
| 6. 当日パーティションの確保 | `LOCK TABLE … PARTITION FOR (DATE '<処理日>')` で当日のパーティションが作られる前提（参考資料に無い製品の動き）U47 | `ENSURE_PARTITION(DWH_LOAN_BALANCE_DAILY, 処理日)` | `plsql/prc_dwh_loan_balance.sql:71`、`plsql/pkg_partition_util.sql:80-81` |
| 7. パーティションの交換 | 当日パーティションの行が全部、作業表の行と入れ替わる（前の行は作業表に移る）【推測】。ほかの日のパーティションは変わらない【推測】。当日のパーティションが無いエラー（ORA-02149）は記録だけで握りつぶされ、入れ替わらないまま正常に終わるD10D10U47 | `EXCHANGE PARTITION FOR (DATE '<処理日>') WITH TABLE DWH_LOAN_BALANCE_WK INCLUDING INDEXES WITHOUT VALIDATION` | `plsql/prc_dwh_loan_balance.sql:72`、`plsql/pkg_partition_util.sql:109-116` |
| 8. 保存期間切れの削除（月次 `M06_010`） | 減る。`CTL_PARAM` の群 `PURGE` にこの表の行があれば、上限値が「処理日 − 保存期間」以前のインターバルのパーティションを切り捨ててから削除する。本番の値は【不明】で、初期値の SQL では `400D`。値の誤りで検査をすり抜けると何も消さず正常で終わる、前の表の誤りで止まると後ろの表は消されない、などD26B60B61B62 | `PARAM_GROUP='PURGE'`、`PARAM_KEY='DWH_LOAN_BALANCE_DAILY'`、`HIGH_VALUE <= 処理日 − 400`（初期値のとき） | `plsql/prc_purge_history.sql:40-64`、`plsql/pkg_partition_util.sql:139-142,147-150,161-168`、`plsql/00_param.sql:27` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D28 ／ 関わる番号（行の有無）: U2、D28、D10、B6、U2、D28、D26、D10、B60、B61、B62、U47

### 3.14 DWH_DELINQUENCY_DAILY（延滞状況日次）

- **作るジョブとサブプログラム**: `JN_D08_DELINQ` の `D08_010`（`run_plsql.sh PKG_DELINQ_CALC`、`env=JOB_ID=D08_010`）→ `PKG_DELINQ_CALC.RUN` → `PREPARE_PARTITION`（当日パーティションの確保と切り捨て）→ `CALC_DELINQUENCY`（`INSERT ... SELECT`）（`jobnet/CDWH_DAILY.txt:420,425-426`、`plsql/pkg_delinq_calc.sql:34-39,45-119,124-154`）
- **出力の単位と並び順**: 処理日に、約定日を過ぎて未収額が正の回を持つ「実行中」（`STATUS_CD='10'`）の貸出 1 件につき 1 行（主キー `BASE_DATE, LOAN_NO`）。日のパーティション（`BASE_DATE`）。並び順の指定は無い（テーブル）（`ddl/04_dwh.sql:292,295`）
- **レイアウト**: テーブル（`ddl/04_dwh.sql:275-296`）。外部キー `DELINQ_CLASS` → `MST_DELINQ_CLASS`（`:293`）、`CUST_NO` に索引（`:297`）
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  CAL[("MST_CALENDAR")] --> D01["D01_010<br/>PRC_SET_PROC_DATE"] --> CPD[("CTL_PROC_DATE")]
  F04[/"ln_contract.dat<br/>CDWHR04"/] --> SC[("STG_LN_CONTRACT")]
  F06[/"ln_repay_sched.dat<br/>CDWHR06"/] --> SS[("STG_LN_REPAY_SCHED")]
  F07[/"ln_repay_result.dat<br/>CDWHR07"/] --> SR[("STG_LN_REPAY_RESULT")]
  SC --> J1["D06_010<br/>PKG_DWH_LOAN_CONTRACT.RUN"] --> LC[("DWH_LOAN_CONTRACT")]
  SR --> J3["D06_030<br/>PRC_DWH_REPAY_RESULT"] --> RR[("DWH_REPAY_RESULT")]
  SS --> J4["D06_040<br/>PRC_DWH_REPAY_SCHEDULE"]
  RR --> J4 --> RS[("DWH_REPAY_SCHEDULE")]
  RS --> D08["D08_010<br/>PKG_DELINQ_CALC.CALC_DELINQUENCY"]
  LC --> D08
  MDC[("MST_DELINQ_CLASS")] --> D08
  CPD --> D08
  SEQ(["SEQ_CTL_RUN_ID / SYSTIMESTAMP"]) --> D08
  D08 --> OUT[("DWH_DELINQUENCY_DAILY")]
```

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_DATE` | 基準日 | DATE NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE`（暦日）が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE（処理日。D01_010 の PRC_SET_PROC_DATE） → GET_PROC_DATE → v_proc_date → p_proc_date → DWH_DELINQUENCY_DAILY.BASE_DATE` | 1. `PRC_SET_PROC_DATE`（`NEXT`）が前回の処理日の行の翌営業日を処理日に入れる（`SET` で手で流したときは引数 `p_date` を `TO_DATE(…,'YYYYMMDD')`）。2. `GET_PROC_DATE` が `TRUNC` せずに返す。3. そのまま移送 U48 | 移送（`SET` で手で流したときは編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:66-74`、`plsql/pkg_delinq_calc.sql:132,97` |
| 2 | `LOAN_NO` | 貸出番号 | VARCHAR2(14) NOT NULL | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】） | `受信ファイル ln_repay_sched.dat → STG_LN_REPAY_SCHED.LOAN_NO（貸出番号） → DWH_REPAY_SCHEDULE.LOAN_NO（貸出番号。D06_040） → unpaid.loan_no（GROUP BY のキー） → DWH_DELINQUENCY_DAILY.LOAN_NO` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_repay_sched.ctl` が渡されていない）。2. `PRC_DWH_REPAY_SCHEDULE` の `MERGE` の登録でそのまま移送（キー）。3. `PKG_DELINQ_CALC` で貸出ごとにまとめるキーとしてそのまま移送 | 移送【推測】（取り込みでの編集は【不明】） | `ddl/03_stg.sql:161`、`plsql/prc_dwh_repay_schedule.sql:39,47,59`、`plsql/pkg_delinq_calc.sql:72,79,83,98` |
| 3 | `CUST_NO` | 顧客番号 | VARCHAR2(10) NOT NULL | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | `受信ファイル ln_contract.dat → STG_LN_CONTRACT.CUST_NO（顧客番号。VARCHAR2(10)） → DWH_LOAN_CONTRACT.CUST_NO（顧客番号。NUMBER(10)。D06_010） → calc.cust_no_src → DWH_DELINQUENCY_DAILY.CUST_NO（VARCHAR2(10)）` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）。2. `PKG_DWH_LOAN_CONTRACT.RUN` の店ごとの `MERGE`（登録・更新）で、文字の `CUST_NO` を `NUMBER(10)` の列に入れる。書式の無い暗黙の数値への変換で、先頭のゼロが消える（数字以外があるとエラーになり、その店の分は `WHEN OTHERS THEN NULL` で捨てられる）。3. `PKG_DELINQ_CALC` が `NUMBER(10)` の値を `VARCHAR2(10)` の列に入れる。書式の無い暗黙の文字への変換で、左ゼロ埋めはされない（例: 受信 `'0000012345'` → 数値 12345 → 文字 `'12345'`）【推測】（変換の結果は製品の標準の動き） D9D9 | 編集 | `ddl/03_stg.sql:96`、`plsql/pkg_dwh_loan_contract.sql:59,79,98,105-107`、`ddl/04_dwh.sql:116,278`、`plsql/pkg_delinq_calc.sql:84,99` |
| 4 | `BRANCH_CD` | 取扱店番 | VARCHAR2(4) NOT NULL | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | `受信ファイル ln_contract.dat → STG_LN_CONTRACT.BRANCH_CD（取扱店番） → DWH_LOAN_CONTRACT.BRANCH_CD（取扱店番。D06_010） → calc.branch_cd_src → DWH_DELINQUENCY_DAILY.BRANCH_CD` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）。2. `MERGE` の登録・更新でそのまま移送（最後に届いた値で上書き）。3. そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） | `ddl/03_stg.sql:97`、`plsql/pkg_dwh_loan_contract.sql:60,80,98`、`plsql/pkg_delinq_calc.sql:85,100` |
| 5 | `PRODUCT_CD` | 融資商品コード | VARCHAR2(6) NOT NULL | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | `受信ファイル ln_contract.dat → STG_LN_CONTRACT.PRODUCT_CD（融資商品コード） → DWH_LOAN_CONTRACT.PRODUCT_CD（融資商品コード。D06_010） → calc.product_cd_src → DWH_DELINQUENCY_DAILY.PRODUCT_CD` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）。2. `MERGE` の登録・更新でそのまま移送。3. そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） | `ddl/03_stg.sql:98`、`plsql/pkg_dwh_loan_contract.sql:61,81,98`、`plsql/pkg_delinq_calc.sql:86,101` |
| 6 | `OLDEST_DUE_DATE` | 最も古い未収の約定日 | DATE NOT NULL | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）。どの回を選ぶかに、受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】）を使う | `受信ファイル ln_repay_sched.dat → STG_LN_REPAY_SCHED.DUE_YMD（約定日（YYYYMMDD）） → DWH_REPAY_SCHEDULE.DUE_DATE（約定日。D06_040） → unpaid.oldest_due → DWH_DELINQUENCY_DAILY.OLDEST_DUE_DATE`。選ぶ条件の側: `受信ファイル ln_repay_result.dat → STG_LN_REPAY_RESULT.PAY_PRINCIPAL・PAY_INTEREST → DWH_REPAY_RESULT.PAY_PRINCIPAL（入金元金（円））・PAY_INTEREST（入金利息（円））（D06_030） → DWH_REPAY_SCHEDULE.UNPAID_AMT（未収額（円）。D06_040）` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_repay_sched.ctl`・`ln_repay_result.ctl` が渡されていない）。2. `PRC_DWH_REPAY_SCHEDULE` の 1 回目の `MERGE` で `TO_DATE(DUE_YMD,'YYYYMMDD')`（登録・更新）。3. （条件の側）`PRC_DWH_REPAY_RESULT` が `NVL(TO_NUMBER(PAY_PRINCIPAL),0)`・`NVL(TO_NUMBER(PAY_INTEREST),0)` で蓄積し、`PRC_DWH_REPAY_SCHEDULE` の 2 回目の `MERGE` が、約定日が処理日 + 31 日以内の回について、`(SCHED_PRINCIPAL + SCHED_INTEREST) − (回ごとの SUM(PAY_PRINCIPAL) + SUM(PAY_INTEREST))` を `UNPAID_AMT` に入れる（返済実績が 1 行も無い回は NULL）。4. `PKG_DELINQ_CALC` が、約定日 < 処理日 かつ `UNPAID_AMT > 0` の回だけを貸出ごとにまとめ、約定日の最小値（`MIN`）を取る。`UNPAID_AMT` が NULL の回（入金が 1 円も無い回）は選ばれないので、もっと古い無入金の回があっても、それより新しい一部入金の回の約定日になる D7B8B9U17U48 | 編集 | `ddl/03_stg.sql:163`、`plsql/prc_dwh_repay_schedule.sql:41,49,59,67-92`、`plsql/prc_dwh_repay_result.sql:43-44`、`plsql/pkg_delinq_calc.sql:73,76-79,87,102` |
| 7 | `DELINQ_DAYS` | 延滞日数 | NUMBER(5) NOT NULL | #1 と #6 の入口 | #1 の道すじ と #6 の道すじ → `calc.delinq_days_calc → DWH_DELINQUENCY_DAILY.DELINQ_DAYS` | 1〜. #1・#6 の編集のとおり。次に `p_proc_date − oldest_due`（日の差）。丸めなし。日付に時刻が入っていれば小数になり、`NUMBER(5)` の列に入るときに整数へ丸められる【推測】（製品の標準の動き） D7B8B9U17U48 | 編集 | `plsql/pkg_delinq_calc.sql:90,103`、`ddl/04_dwh.sql:282` |
| 8 | `DELINQ_MONTHS` | 延滞月数 | NUMBER(3) NOT NULL | #1 と #6 の入口 | #1 の道すじ と #6 の道すじ → `calc.delinq_months_calc → DWH_DELINQUENCY_DAILY.DELINQ_MONTHS` | 1〜. #1・#6 の編集のとおり。次に `TRUNC((p_proc_date − oldest_due) / 30)`（30 で割って小数を切り捨て。応当日では数えない） D12D7B8B9U17U48 | 編集 | `plsql/pkg_delinq_calc.sql:91,104` |
| 9 | `DELINQ_CLASS` | 延滞区分 | VARCHAR2(1) NOT NULL | `MST_DELINQ_CLASS.DELINQ_CLASS`（延滞区分（0:延滞なし 1:1か月未満 2:1か月以上3か月未満 3:3か月以上6か月未満 4:6か月以上））。探す鍵は #8 の値（入口は #1・#6） | #8 の道すじ → `MST_DELINQ_CLASS（FROM_MONTHS（延滞月数（以上））・TO_MONTHS（延滞月数（未満。NULL は上限なし））の範囲との内部結合） → DWH_DELINQUENCY_DAILY.DELINQ_CLASS` | 1〜. #8 の編集のとおり。次に、延滞月数 ≥ `FROM_MONTHS` かつ（`TO_MONTHS` が NULL か 延滞月数 < `TO_MONTHS`）のマスタの行の `DELINQ_CLASS` を取る（当たる行が無い貸出は行ごと落ち、2 行当たると 2 行になる） D12D14D7B8B9U17U48 | 編集 | `plsql/pkg_delinq_calc.sql:105,114-116`、`ddl/01_mst.sql:71,81-84` |
| 10 | `UNPAID_PRINCIPAL` | 未収元金（円） | NUMBER(15) NOT NULL | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）と、受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】） | `受信ファイル ln_repay_sched.dat → STG_LN_REPAY_SCHED.SCHED_PRINCIPAL（約定元金（円）） → DWH_REPAY_SCHEDULE.SCHED_PRINCIPAL（約定元金（円）。D06_040）`、`受信ファイル ln_repay_result.dat → STG_LN_REPAY_RESULT.PAY_PRINCIPAL（入金元金（円）） → DWH_REPAY_RESULT.PAY_PRINCIPAL（入金元金（円）。D06_030） → DWH_REPAY_SCHEDULE.PAID_PRINCIPAL（入金済元金（円）。D06_040）` → `unpaid.unpaid_prin → DWH_DELINQUENCY_DAILY.UNPAID_PRINCIPAL` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_repay_sched.ctl`・`ln_repay_result.ctl` が渡されていない）。2. `PRC_DWH_REPAY_SCHEDULE` の 1 回目の `MERGE` で `NVL(TO_NUMBER(SCHED_PRINCIPAL),0)`（小数は `NUMBER(15)` に入るときに整数へ丸め【推測】）。登録時の `PAID_PRINCIPAL` は NULL。3. `PRC_DWH_REPAY_RESULT` で `NVL(TO_NUMBER(PAY_PRINCIPAL),0)` を当日分として追加。4. `PRC_DWH_REPAY_SCHEDULE` の 2 回目の `MERGE` で、約定日が処理日 + 31 日以内の回の `PAID_PRINCIPAL` を、その回の返済実績の全期間の `SUM(PAY_PRINCIPAL)` で置き換える（実績が無い回は NULL）。5. `PKG_DELINQ_CALC` が、約定日 < 処理日 かつ `UNPAID_AMT > 0` の回について `SCHED_PRINCIPAL − NVL(PAID_PRINCIPAL,0)` を求め、貸出ごとに `SUM`。丸めなし。回ごとに負の値もそのまま足す U17D7B8B9 | 編集 | `ddl/03_stg.sql:164,187`、`plsql/prc_dwh_repay_schedule.sql:42,50,59-60,75-83,87`、`plsql/prc_dwh_repay_result.sql:43`、`plsql/pkg_delinq_calc.sql:74,77-79,106` |
| 11 | `UNPAID_INTEREST` | 未収利息（円） | NUMBER(15) NOT NULL | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）と、受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】） | `受信ファイル ln_repay_sched.dat → STG_LN_REPAY_SCHED.SCHED_INTEREST（約定利息（円）） → DWH_REPAY_SCHEDULE.SCHED_INTEREST（約定利息（円））`、`受信ファイル ln_repay_result.dat → STG_LN_REPAY_RESULT.PAY_INTEREST（入金利息（円）） → DWH_REPAY_RESULT.PAY_INTEREST（入金利息（円）） → DWH_REPAY_SCHEDULE.PAID_INTEREST（入金済利息（円））` → `unpaid.unpaid_int → DWH_DELINQUENCY_DAILY.UNPAID_INTEREST` | #10 と同じ手順を利息の列で行う（`NVL(TO_NUMBER(SCHED_INTEREST),0)`、`NVL(TO_NUMBER(PAY_INTEREST),0)`、回ごとの `SUM(PAY_INTEREST)`、`SCHED_INTEREST − NVL(PAID_INTEREST,0)` の貸出ごとの `SUM`）。丸めなし。入金損害金は含めない U17D7B8B9 | 編集 | `ddl/03_stg.sql:165,188`、`plsql/prc_dwh_repay_schedule.sql:43,51,59-60,75-83,88`、`plsql/prc_dwh_repay_result.sql:44`、`plsql/pkg_delinq_calc.sql:75,77-79,107` |
| 12 | `DELINQ_3M_FLG` | 三月以上延滞フラグ（1:該当） | CHAR(1) NOT NULL | #7 の入口（#1・#6） | #7 の道すじ → `DWH_DELINQUENCY_DAILY.DELINQ_3M_FLG` | 1〜. #7 の編集のとおり。次に、延滞日数（丸める前の `delinq_days_calc`）≥ 90 なら `'1'`、それ以外は `'0'` D13D7B8B9U17U48 | 編集 | `plsql/pkg_delinq_calc.sql:108` |
| 13 | `INS_PROC_DATE` | 登録処理日 | DATE NOT NULL | #1 と同じ | #1 と同じ → `DWH_DELINQUENCY_DAILY.INS_PROC_DATE` | #1 と同じ。そのまま移送 U48 | 移送（`SET` で手で流したときは編集） | `plsql/pkg_delinq_calc.sql:109` |
| 14 | `UPD_PROC_DATE` | 更新処理日 | DATE NOT NULL | #1 と同じ | #1 と同じ → `DWH_DELINQUENCY_DAILY.UPD_PROC_DATE` | #1 と同じ。そのまま移送（更新は無い） U48 | 移送（`SET` で手で流したときは編集） | `plsql/pkg_delinq_calc.sql:110` |
| 15 | `INS_RUN_ID` | 登録実行ID | NUMBER(12) NOT NULL | シーケンス `SEQ_CTL_RUN_ID` | `SEQ_CTL_RUN_ID.NEXTVAL → START_RUN の戻り値 → v_run_id → p_run_id → DWH_DELINQUENCY_DAILY.INS_RUN_ID` | 1. `START_RUN` がシーケンスの次の値を取り、`CTL_JOB_RUN` に書いて返す（失敗したときは NULL を返し、登録で `NOT NULL` の違反になる）。2. そのまま移送 D28 | システム値 | `plsql/pkg_ctl_common.sql:115-141`、`plsql/pkg_delinq_calc.sql:131,111` |
| 16 | `UPD_TS` | 更新日時 | TIMESTAMP NOT NULL | `SYSTIMESTAMP` | `SYSTIMESTAMP → DWH_DELINQUENCY_DAILY.UPD_TS` | 登録の文を実行した時点の日時 | システム値 | `plsql/pkg_delinq_calc.sql:112` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 0. 当日パーティションの準備 | 処理日のパーティションを確保し、切り捨てて空にする（DDL で確定する） | `BASE_DATE` = 処理日 | `plsql/pkg_delinq_calc.sql:34-39,135` |
| 1. 上流: 契約の反映（D06_010） | 店ごとに `MERGE`。ある店でエラーが起きるとその店の当日分が反映されず、前の日の契約の状態のまま残る。全件ファイルに無くなった契約も消えない D6D28D9B7 | `STG_LN_CONTRACT.PROC_DATE` = 処理日、店番ごと、`LOAN_NO` で突き合わせ | `plsql/pkg_dwh_loan_contract.sql:50-53,56-77,105-107` |
| 2. 上流: 返済予定の反映（D06_040） | 当日の返済予定で登録・更新し、無くなった回は残る。入金済額・未収額は約定日が処理日 + 31 日以内の回だけ計算し直す。返済実績の無い回の未収額は NULL D7B8 | `LOAN_NO, SCHED_NO`、`DUE_DATE <= 処理日 + 31` | `plsql/prc_dwh_repay_schedule.sql:37-62,67-92` |
| 3. 減る（未収の回） | 約定日が処理日より前で、未収額が正の回だけを残す（未収額が NULL・0・負の回は落ちる） D7B9U17 | `DUE_DATE < 処理日 AND UNPAID_AMT > 0` | `plsql/pkg_delinq_calc.sql:77-78` |
| 4. まとまる | 回を貸出ごとに 1 行にまとめる | `GROUP BY LOAN_NO` | `plsql/pkg_delinq_calc.sql:79` |
| 5. 減る（実行中の契約） | 契約が無い貸出と、契約の状態が `'10'`（実行中）以外の貸出は落ちる（内部結合） B24B7 | `lc.LOAN_NO = u.loan_no AND lc.STATUS_CD = '10'` | `plsql/pkg_delinq_calc.sql:93-95` |
| 6. 減る・増える（延滞区分） | 延滞月数がマスタのどの範囲にも当たらない貸出は落ち、2 つの範囲に当たると 2 行になる（主キーの重複でエラー） D14 | `FROM_MONTHS <= 延滞月数 AND (TO_MONTHS IS NULL OR 延滞月数 < TO_MONTHS)` | `plsql/pkg_delinq_calc.sql:114-116` |
| 7. 0 件 | 0 件でも正常に終わる（件数の下限の検査は無い） B20 | — | `plsql/pkg_delinq_calc.sql:118,145-148` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D12、D13、D9、D14、U17、D28、U48、D7、D9、B8、B9 ／ 関わる番号（行の有無）: D14、B20、B24、U17、D6、D28、D7、D9、B7、B8、B9

### 3.15 DWH_DEPOSIT_TXN（入出金明細）

- **作るジョブとサブプログラム**: ジョブ `D07_020`（入出金明細）→ `run_plsql.sh` → `PRC_DWH_DEPOSIT_TXN`（入出金明細蓄積）（`jobnet/CDWH_DAILY.txt:399-405`、`shell/run_plsql.sh:33,46-57`）。前段は `D01_010`、`D04_020`（取込。`load_acc.sh`（勘定系ファイル取込）の SQL*Loader）。行を消すのは、このプロシージャ自身（同じキーの行）と、月次の `M06_010` → `PRC_PURGE_HISTORY` → `PKG_PARTITION_UTIL.TRUNCATE_OLD`。
- **出力の単位と並び順**: 1 明細 1 行（主キー `TXN_DATE, ACC_NO, TXN_SEQ`。取引日の月のパーティション。`ddl/04_dwh.sql:450-453`）。当日分の `STG_ACC_TXN` と同じキーの行を先に消し、取引金額が正しい行を入れる。並び順は無し。
- **レイアウト**: テーブルなので無し。
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  CAL[(MST_CALENDAR<br/>営業日カレンダー)] --> SPD[D01_010 処理日更新<br/>PRC_SET_PROC_DATE]
  SPD --> PD[(CTL_PROC_DATE<br/>処理日付管理)]
  F5[/acc_txn.dat<br/>入出金明細ファイル【推測】<br/>HULFT CDWHR11 勘定系/] --> LA[D04_020 取込<br/>load_acc.sh の SQL*Loader]
  CTLF[/acc_txn.ctl<br/>制御ファイル 渡されていない/] --> LA
  PD --> LA
  LA --> S5[(STG_ACC_TXN<br/>入出金明細（受信）)]
  S5 --> TXN[D07_020 入出金明細<br/>PRC_DWH_DEPOSIT_TXN]
  PD -->|GET_PROC_DATE| TXN
  RID([実行ID<br/>START_RUN の SEQ_CTL_RUN_ID]) --> TXN
  TS([SYSTIMESTAMP]) --> TXN
  TXN -->|同じキーを削除して登録| DT[(DWH_DEPOSIT_TXN<br/>入出金明細)]
  CP[(CTL_PARAM<br/>パラメータ 群 PURGE)] --> PUR[M06_010 パーティション削除<br/>PRC_PURGE_HISTORY・TRUNCATE_OLD]
  PD -->|GET_PROC_DATE| PUR
  PUR -->|保存期間切れのパーティションを削除| DT
```

#### 項目ごとの移送と編集

処理日の道は 3.10 と同じ（`v_proc_date` は `plsql/prc_dwh_deposit_txn.sql:34`）。STG の項目の入口は、受信ファイル `acc_txn.dat`（HULFT `CDWHR11`、勘定系）の項目（位置【不明】）。取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/acc_txn.ctl` が渡されていない）（`shell/load_acc.sh:27,62-63`、`data/hulft/hulft_rcv.prm:165-166,178`）。登録されるのは、取引金額が NULL でなく数値に変換できる行だけ（行の絞り込みの段 4）。

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `TXN_DATE` | 取引日 | `DATE` NOT NULL | 受信ファイル `acc_txn.dat`（HULFT `CDWHR11`、勘定系）の項目（位置【不明】） | 受信ファイル `acc_txn.dat` → `STG_ACC_TXN.TXN_YMD`（取引日（YYYYMMDD）） → `DWH_DEPOSIT_TXN.TXN_DATE` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/acc_txn.ctl` が渡されていない）。2. `D07_020`: `TO_DATE(TXN_YMD,'YYYYMMDD')` で日付にする（時刻は 0 時）。検査は無く、日付にならない値が 1 行でもあれば、先に動く削除の文でエラーになり全体が取り消されるB13 | 編集 | `plsql/prc_dwh_deposit_txn.sql:44,55` |
| 2 | `ACC_NO` | 口座番号 | `VARCHAR2(10)` NOT NULL | 同上 | 受信ファイル `acc_txn.dat` → `STG_ACC_TXN.ACC_NO`（口座番号） → `DWH_DEPOSIT_TXN.ACC_NO` | 1. 取り込み: 【不明】（同上）。2. `D07_020`: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_dwh_deposit_txn.sql:56` |
| 3 | `TXN_SEQ` | 取引通番 | `VARCHAR2(10)` NOT NULL | 同上 | 受信ファイル `acc_txn.dat` → `STG_ACC_TXN.TXN_SEQ`（取引通番） → `DWH_DEPOSIT_TXN.TXN_SEQ` | 1. 取り込み: 【不明】（同上）。2. `D07_020`: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_dwh_deposit_txn.sql:57` |
| 4 | `DR_CR_KBN` | 入出金区分（1:入金 2:出金） | `VARCHAR2(1)` NOT NULL | 同上 | 受信ファイル `acc_txn.dat` → `STG_ACC_TXN.DR_CR_KBN`（入出金区分（1:入金 2:出金）） → `DWH_DEPOSIT_TXN.DR_CR_KBN` | 1. 取り込み: 【不明】（同上）。2. `D07_020`: そのまま移送（値の検査は無い） | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_dwh_deposit_txn.sql:58` |
| 5 | `TXN_AMT` | 取引金額（円） | `NUMBER(15)` NOT NULL | 同上 | 受信ファイル `acc_txn.dat` → `STG_ACC_TXN.TXN_AMT`（取引金額（円）。`VARCHAR2(15)`） → `DWH_DEPOSIT_TXN.TXN_AMT` | 1. 取り込み: 【不明】（同上）。2. `D07_020`: `TO_NUMBER(TXN_AMT)`（書式なし）。行は `TXN_AMT IS NOT NULL` かつ `VALIDATE_CONVERSION(TXN_AMT AS NUMBER) = 1` に限る。小数は列の桁で丸められ、15 桁を超える値はエラーになると考えられる【推測】B17 | 編集 | `plsql/prc_dwh_deposit_txn.sql:59,70-71`、`ddl/04_dwh.sql:441` |
| 6 | `BALANCE_AFTER` | 取引後残高（円） | `NUMBER(15)` | 同上 | 受信ファイル `acc_txn.dat` → `STG_ACC_TXN.BALANCE_AFTER`（取引後残高（円）。`VARCHAR2(15)`） → `DWH_DEPOSIT_TXN.BALANCE_AFTER` | 1. 取り込み: 【不明】（同上）。2. `D07_020`: `TO_NUMBER(BALANCE_AFTER)`（書式なし、検査なし）。NULL は NULL。数値にならない値が 1 行でもあれば文のエラーで全体が取り消される。小数・桁あふれは #5 と同じ【推測】B12B17 | 編集 | `plsql/prc_dwh_deposit_txn.sql:60`、`ddl/04_dwh.sql:442` |
| 7 | `TXN_CD` | 取引コード | `VARCHAR2(3)` | 同上 | 受信ファイル `acc_txn.dat` → `STG_ACC_TXN.TXN_CD`（取引コード） → `DWH_DEPOSIT_TXN.TXN_CD` | 1. 取り込み: 【不明】（同上）。2. `D07_020`: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_dwh_deposit_txn.sql:61` |
| 8 | `COUNTERPARTY_NAME` | 相手先名 | `VARCHAR2(120)` | 同上 | 受信ファイル `acc_txn.dat` → `STG_ACC_TXN.COUNTERPARTY_NAME`（相手先名） → `DWH_DEPOSIT_TXN.COUNTERPARTY_NAME` | 1. 取り込み: 【不明】（同上）。2. `D07_020`: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_dwh_deposit_txn.sql:62` |
| 9 | `MEMO` | 摘要 | `VARCHAR2(60)` | 同上 | 受信ファイル `acc_txn.dat` → `STG_ACC_TXN.MEMO`（摘要） → `DWH_DEPOSIT_TXN.MEMO` | 1. 取り込み: 【不明】（同上）。2. `D07_020`: そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_dwh_deposit_txn.sql:63` |
| 10 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | 処理日の道 → `DWH_DEPOSIT_TXN.INS_PROC_DATE` | 1. 処理日の道の編集。2. `D07_020`: 処理日を入れる。同じキーの行が前の処理日に入っていても、消して入れ直すので今回の処理日になるB19 | 移送（`SET` で手で流したときは編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:70-73`、`plsql/prc_dwh_deposit_txn.sql:34,42-46,64` |
| 11 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | 同上 | 処理日の道 → `DWH_DEPOSIT_TXN.UPD_PROC_DATE` | 1. 処理日の道の編集。2. `D07_020`: 処理日を入れる | 移送（`SET` で手で流したときは編集） | `plsql/prc_dwh_deposit_txn.sql:65` |
| 12 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | システムの値 `SEQ_CTL_RUN_ID.NEXTVAL`（`START_RUN` の戻り値） | `SEQ_CTL_RUN_ID` → `START_RUN` の戻り値 → `v_run_id`（実行ID【推測】） → `DWH_DEPOSIT_TXN.INS_RUN_ID` | 1. `START_RUN`: 失敗すると NULL。2. `D07_020`: そのまま入れる。NULL なら登録が 1 行でもあれば `NOT NULL` の違反で文のエラー（削除も含めて全体が取り消される）D28D28 | システム値 | `plsql/pkg_ctl_common.sql:125,135,136-140`、`plsql/prc_dwh_deposit_txn.sql:33,66`、`ddl/04_dwh.sql:448` |
| 13 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | システムの値 `SYSTIMESTAMP` | `SYSTIMESTAMP` → `DWH_DEPOSIT_TXN.UPD_TS` | 1. `D07_020`: 文を実行した日時 | システム値 | `plsql/prc_dwh_deposit_txn.sql:67` |

DDL の列は 13（`ddl/04_dwh.sql:437-449`）で、上の 13 項目と一致する。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 1. 取り込み（`D04_020`） | 受信ファイルの行が `STG_ACC_TXN` に入る。見出し・トレーラの扱い、読み飛ばし、取り込み方は【不明】。取引金額の空白が NULL になるかも制御ファイル次第で、段 4 で入るか外れるかが変わるU2U10 | 制御ファイル `/cdwh/ctl/acc_txn.ctl` | `shell/load_acc.sh:62-63` |
| 2. 同じキーの行の削除 | 減る。当日分の `STG_ACC_TXN` のどれかと（取引日、口座番号、取引通番）が一致する行が消える（取引金額が正しくない行のキーも含む。処理日をまたいで、同じキーなら消える）。取引日が日付にならない値があればここでエラーB13B19 | `(TXN_DATE, ACC_NO, TXN_SEQ) IN (TO_DATE(TXN_YMD,'YYYYMMDD'), ACC_NO, TXN_SEQ)`、`PROC_DATE = 処理日` | `plsql/prc_dwh_deposit_txn.sql:42-46` |
| 3. 当日分を読む | 減る（ほかの処理日の行を外す） | `PROC_DATE = 処理日` | `plsql/prc_dwh_deposit_txn.sql:69` |
| 4. 取引金額の検査 | 減る（取引金額が NULL か数値にならない行が外れる。外れた行は `CTL_ERROR_LOG` に記録される）U10 | `TXN_AMT IS NOT NULL AND VALIDATE_CONVERSION(TXN_AMT AS NUMBER) = 1` | `plsql/prc_dwh_deposit_txn.sql:70-71,76-91` |
| 5. 登録 | 1 受信行 1 行。同じキーが当日分に 2 行以上あれば主キーの違反でエラーU9 | 主キー `TXN_DATE, ACC_NO, TXN_SEQ` | `plsql/prc_dwh_deposit_txn.sql:51-71`、`ddl/04_dwh.sql:450` |
| 6. 確定と取り消し | 削除・登録・除外の記録は 1 回の `COMMIT` で確定する。途中のエラー（取引日・取引後残高の変換、取引金額の桁あふれ、主キーの重複、`INS_RUN_ID` の NULL）では削除も含めて全部が取り消され、ジョブは異常になるD28D28B12B13U9B17 | `COMMIT`、`WHEN OTHERS THEN ROLLBACK; … RAISE` | `plsql/prc_dwh_deposit_txn.sql:93,114-118` |
| 7. 保存期間切れの削除（月次 `M06_010`） | 減る。`CTL_PARAM` の群 `PURGE` にこの表の行があれば、上限値が「処理日の保存期間か月前」以前のインターバルのパーティションを切り捨ててから削除する。本番の値は【不明】で、初期値の SQL では `13M`D26B60B61B62 | `PARAM_KEY='DWH_DEPOSIT_TXN'`、`HIGH_VALUE <= ADD_MONTHS(処理日, -13)`（初期値のとき） | `plsql/prc_purge_history.sql:40-64`、`plsql/pkg_partition_util.sql:139-142,147-150,161-168`、`plsql/00_param.sql:30` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D28、B12、B13、B17、B19、D28 ／ 関わる番号（行の有無）: U2、D28、B12、B13、U9、B17、U10、B19、D28、D26、B60、B61、B62

### 3.16 MRT_DELINQ_SUMMARY_D（延滞集計日次）

- **作るジョブとサブプログラム**: `JN_D09_MRT_DAILY` の `D09_010`（`run_plsql.sh PRC_MRT_DELINQ_SUMMARY_D`、`env=JOB_ID=D09_010`）→ `PRC_MRT_DELINQ_SUMMARY_D`（当日パーティションの確保と切り捨て → `INSERT ... SELECT`）。前段は `JN_D08_DELINQ`（`ar=(f=JN_D08_DELINQ,t=JN_D09_MRT_DAILY)`）（`jobnet/CDWH_DAILY.txt:43,456,461-462`、`plsql/prc_mrt_delinq_summary_d.sql:2-89`）
- **出力の単位と並び順**: 処理日の延滞状況日次を、店番・融資商品コード・延滞区分の組ごとに 1 行（主キー `BASE_DATE, BRANCH_CD, PRODUCT_CD, DELINQ_CLASS`）。日のパーティション。並び順の指定は無い（テーブル）（`ddl/05_mrt.sql:21,23`）
- **レイアウト**: テーブル（`ddl/05_mrt.sql:8-24`）
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  CAL[("MST_CALENDAR")] --> D01["D01_010<br/>PRC_SET_PROC_DATE"] --> CPD[("CTL_PROC_DATE")]
  F04[/"ln_contract.dat<br/>CDWHR04"/] --> SC[("STG_LN_CONTRACT")] --> J1["D06_010<br/>PKG_DWH_LOAN_CONTRACT.RUN"] --> LC[("DWH_LOAN_CONTRACT")]
  F05[/"ln_balance.dat<br/>CDWHR05"/] --> SB[("STG_LN_BALANCE")] --> J2["D06_020<br/>PRC_DWH_LOAN_BALANCE"] --> WK[("DWH_LOAN_BALANCE_WK")] --> J2X["D06_020<br/>PKG_PARTITION_UTIL.EXCHANGE_FOR"] --> BD[("DWH_LOAN_BALANCE_DAILY")]
  F06[/"ln_repay_sched.dat<br/>CDWHR06"/] --> SS[("STG_LN_REPAY_SCHED")] --> J4["D06_040<br/>PRC_DWH_REPAY_SCHEDULE"]
  F07[/"ln_repay_result.dat<br/>CDWHR07"/] --> SR[("STG_LN_REPAY_RESULT")] --> J3["D06_030<br/>PRC_DWH_REPAY_RESULT"] --> RR[("DWH_REPAY_RESULT")] --> J4
  J4 --> RS[("DWH_REPAY_SCHEDULE")]
  RS --> D08["D08_010<br/>PKG_DELINQ_CALC.CALC_DELINQUENCY"]
  LC --> D08
  MDC[("MST_DELINQ_CLASS")] --> D08
  D08 --> DD[("DWH_DELINQUENCY_DAILY")]
  DD --> D09["D09_010<br/>PRC_MRT_DELINQ_SUMMARY_D"]
  BD --> D09
  CPD --> D08
  CPD --> D09
  SEQ(["SEQ_CTL_RUN_ID / SYSTIMESTAMP"]) --> D09
  D09 --> OUT[("MRT_DELINQ_SUMMARY_D")]
```

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_DATE` | 基準日 | DATE NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE（処理日。D01_010 の PRC_SET_PROC_DATE） → GET_PROC_DATE → v_proc_date → MRT_DELINQ_SUMMARY_D.BASE_DATE` | 1. 3.14 の `BASE_DATE` の行の 1・2 のとおり。2. そのまま移送 U48 | 移送（`SET` で手で流したときは編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/prc_mrt_delinq_summary_d.sql:27,59` |
| 2 | `BRANCH_CD` | 店番 | VARCHAR2(4) NOT NULL | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | `受信ファイル ln_contract.dat → STG_LN_CONTRACT.BRANCH_CD（取扱店番） → DWH_LOAN_CONTRACT.BRANCH_CD（取扱店番。D06_010） → DWH_DELINQUENCY_DAILY.BRANCH_CD（取扱店番。D08_010） → MRT_DELINQ_SUMMARY_D.BRANCH_CD（まとめのキー）` | 1. 3.14（DWH_DELINQUENCY_DAILY）の `BRANCH_CD` の行のとおり（取り込みは【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）、その後はそのまま移送）。2. まとめのキーとしてそのまま移送 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/pkg_dwh_loan_contract.sql:60,80,98`、`plsql/pkg_delinq_calc.sql:85,100`、`plsql/prc_mrt_delinq_summary_d.sql:60,76` |
| 3 | `PRODUCT_CD` | 融資商品コード | VARCHAR2(6) NOT NULL | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | `受信ファイル ln_contract.dat → STG_LN_CONTRACT.PRODUCT_CD（融資商品コード） → DWH_LOAN_CONTRACT.PRODUCT_CD（D06_010） → DWH_DELINQUENCY_DAILY.PRODUCT_CD（D08_010） → MRT_DELINQ_SUMMARY_D.PRODUCT_CD（まとめのキー）` | 1. 3.14（DWH_DELINQUENCY_DAILY）の `PRODUCT_CD` の行のとおり。2. まとめのキーとしてそのまま移送 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/pkg_dwh_loan_contract.sql:61,81,98`、`plsql/pkg_delinq_calc.sql:86,101`、`plsql/prc_mrt_delinq_summary_d.sql:61,77` |
| 4 | `DELINQ_CLASS` | 延滞区分 | VARCHAR2(1) NOT NULL | `MST_DELINQ_CLASS.DELINQ_CLASS`（延滞区分）。探す鍵は延滞月数（入口は 3.14 の #1 と、受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）・`ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】）） | `受信ファイル ln_repay_sched.dat → STG_LN_REPAY_SCHED.DUE_YMD → DWH_REPAY_SCHEDULE.DUE_DATE（約定日）`（選ぶ条件に `受信ファイル ln_repay_result.dat → STG_LN_REPAY_RESULT → DWH_REPAY_RESULT → DWH_REPAY_SCHEDULE.UNPAID_AMT（未収額（円））`）`→ 延滞月数 → MST_DELINQ_CLASS → DWH_DELINQUENCY_DAILY.DELINQ_CLASS（D08_010） → MRT_DELINQ_SUMMARY_D.DELINQ_CLASS（まとめのキー）` | 1. 3.14（DWH_DELINQUENCY_DAILY）の `DELINQ_CLASS` の行のとおり（約定日の最小値 → 処理日との差 ÷ 30 を切り捨て → マスタの範囲で区分）。2. まとめのキーとしてそのまま移送 D12D14D7B8B9U17U48 | 編集 | `plsql/pkg_delinq_calc.sql:73,91,105,114-116`、`plsql/prc_mrt_delinq_summary_d.sql:62,78` |
| 5 | `LOAN_CNT` | 件数 | NUMBER(9) NOT NULL | 3.14 の行（延滞している貸出）。行の有無は、受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`）・`ln_repay_result.dat`（HULFT `CDWHR07`）・`ln_contract.dat`（HULFT `CDWHR04`）（いずれも融資システム、項目の位置【不明】）と `MST_DELINQ_CLASS` で決まる | `受信ファイル（上の 3 本） → STG_LN_REPAY_SCHED / STG_LN_REPAY_RESULT / STG_LN_CONTRACT → DWH_REPAY_SCHEDULE / DWH_LOAN_CONTRACT → DWH_DELINQUENCY_DAILY の行（D08_010） → 当日の行と残高の外部結合 → MRT_DELINQ_SUMMARY_D.LOAN_CNT` | 1. 3.14 の「行の絞り込みと単位の変わり目」のとおりに延滞状況日次の行ができる。2. 当日の延滞状況日次の行に、当日の貸出残高を `LOAN_NO` で外部結合する（残高の主キーが `BASE_DATE, LOAN_NO` なので行は増えない）。3. 店番・融資商品コード・延滞区分の組ごとに行を数える（`COUNT(*)`） D14B24D7B9U17 | 編集 | `plsql/prc_mrt_delinq_summary_d.sql:63,71-78`、`ddl/04_dwh.sql:168` |
| 6 | `UNPAID_PRINCIPAL` | 未収元金（円） | NUMBER(15) NOT NULL | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）と、受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】） | `受信ファイル ln_repay_sched.dat → STG_LN_REPAY_SCHED.SCHED_PRINCIPAL → DWH_REPAY_SCHEDULE.SCHED_PRINCIPAL（約定元金（円））`、`受信ファイル ln_repay_result.dat → STG_LN_REPAY_RESULT.PAY_PRINCIPAL → DWH_REPAY_RESULT.PAY_PRINCIPAL → DWH_REPAY_SCHEDULE.PAID_PRINCIPAL（入金済元金（円））` `→ DWH_DELINQUENCY_DAILY.UNPAID_PRINCIPAL（未収元金（円）。D08_010） → MRT_DELINQ_SUMMARY_D.UNPAID_PRINCIPAL` | 1. 3.14（DWH_DELINQUENCY_DAILY）の `UNPAID_PRINCIPAL` の行のとおり（回ごとの約定元金 − 入金済元金を貸出ごとに合計）。2. 組ごとに `SUM`。丸めなし U17D7B8B9 | 編集 | `plsql/pkg_delinq_calc.sql:74,106`、`plsql/prc_mrt_delinq_summary_d.sql:64` |
| 7 | `UNPAID_INTEREST` | 未収利息（円） | NUMBER(15) NOT NULL | #6 と同じ受信ファイル 2 本の項目（位置【不明】） | `受信ファイル ln_repay_sched.dat → STG_LN_REPAY_SCHED.SCHED_INTEREST → DWH_REPAY_SCHEDULE.SCHED_INTEREST（約定利息（円））`、`受信ファイル ln_repay_result.dat → STG_LN_REPAY_RESULT.PAY_INTEREST → DWH_REPAY_RESULT.PAY_INTEREST → DWH_REPAY_SCHEDULE.PAID_INTEREST（入金済利息（円））` `→ DWH_DELINQUENCY_DAILY.UNPAID_INTEREST（未収利息（円）） → MRT_DELINQ_SUMMARY_D.UNPAID_INTEREST` | 1. 3.14（DWH_DELINQUENCY_DAILY）の `UNPAID_INTEREST` の行のとおり。2. 組ごとに `SUM`。丸めなし U17D7B8B9 | 編集 | `plsql/pkg_delinq_calc.sql:75,107`、`plsql/prc_mrt_delinq_summary_d.sql:65` |
| 8 | `PRINCIPAL_BAL` | 元金残高（円） | NUMBER(15) NOT NULL | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】） | `受信ファイル ln_balance.dat → STG_LN_BALANCE.PRINCIPAL_BAL（元金残高（円）） → DWH_LOAN_BALANCE_WK.PRINCIPAL_BAL（元金残高（円）。D06_020） → DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL（元金残高（円）。パーティション交換） → MRT_DELINQ_SUMMARY_D.PRINCIPAL_BAL` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl` が渡されていない）。2. `PRC_DWH_LOAN_BALANCE` が `NVL(TO_NUMBER(PRINCIPAL_BAL),0)` で作業表に入れる（小数は `NUMBER(15)` に入るときに整数へ丸め【推測】）。3. 当日パーティションと作業表を交換（3.13（DWH_LOAN_BALANCE_DAILY）の `PRINCIPAL_BAL` の行のとおり）。4. `PRC_MRT_DELINQ_SUMMARY_D` が、当日の延滞状況日次の行に、基準日 = 処理日 かつ `LOAN_NO` が同じ残高を外部結合し、`NVL(PRINCIPAL_BAL,0)`（残高の無い貸出は 0）。5. 組ごとに `SUM`。丸めなし D10B6 | 編集 | `ddl/03_stg.sql:143`、`plsql/prc_dwh_loan_balance.sql:50-65,71-72`、`plsql/prc_mrt_delinq_summary_d.sql:66,72-74` |
| 9 | `INS_PROC_DATE` | 登録処理日 | DATE NOT NULL | #1 と同じ | #1 と同じ → `MRT_DELINQ_SUMMARY_D.INS_PROC_DATE` | #1 と同じ。そのまま移送 U48 | 移送（`SET` で手で流したときは編集） | `plsql/prc_mrt_delinq_summary_d.sql:67` |
| 10 | `UPD_PROC_DATE` | 更新処理日 | DATE NOT NULL | #1 と同じ | #1 と同じ → `MRT_DELINQ_SUMMARY_D.UPD_PROC_DATE` | #1 と同じ。そのまま移送（更新は無い） U48 | 移送（`SET` で手で流したときは編集） | `plsql/prc_mrt_delinq_summary_d.sql:68` |
| 11 | `INS_RUN_ID` | 登録実行ID | NUMBER(12) NOT NULL | シーケンス `SEQ_CTL_RUN_ID` | `SEQ_CTL_RUN_ID.NEXTVAL → START_RUN の戻り値 → v_run_id → MRT_DELINQ_SUMMARY_D.INS_RUN_ID` | 1. `START_RUN` がシーケンスの次の値を返す（失敗したときは NULL）。2. そのまま移送 D28 | システム値 | `plsql/pkg_ctl_common.sql:115-141`、`plsql/prc_mrt_delinq_summary_d.sql:26,69` |
| 12 | `UPD_TS` | 更新日時 | TIMESTAMP NOT NULL | `SYSTIMESTAMP` | `SYSTIMESTAMP → MRT_DELINQ_SUMMARY_D.UPD_TS` | 登録の文を実行した時点の日時 | システム値 | `plsql/prc_mrt_delinq_summary_d.sql:70` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 0. 上流 | 延滞状況日次の行は、3.14 の「行の絞り込みと単位の変わり目」の 1〜7 で決まる D14B20B24U17D6D28D7D9B7B8B9 | 3.14 のとおり | `plsql/pkg_delinq_calc.sql:77-79,93-95,114-116` |
| 1. 当日パーティションの準備 | 処理日のパーティションを確保し、切り捨てて空にする（DDL で確定。後の登録で止まると空のまま残る） D17D28 | `BASE_DATE` = 処理日 | `plsql/prc_mrt_delinq_summary_d.sql:32-33` |
| 2. 減る | 当日の延滞状況日次だけを読む | `d.BASE_DATE = 処理日` | `plsql/prc_mrt_delinq_summary_d.sql:75` |
| 3. 結合（行は増えない） | 当日の貸出残高を外部結合する。残高の行が無くても延滞の行は残る（元金残高 0 として足す） D10B6 | `b.BASE_DATE = 処理日 AND b.LOAN_NO = d.LOAN_NO`（残高の主キー `BASE_DATE, LOAN_NO`） | `plsql/prc_mrt_delinq_summary_d.sql:72-74`、`ddl/04_dwh.sql:168` |
| 4. まとまる | 店番・融資商品コード・延滞区分の組ごとに 1 行 | `GROUP BY BRANCH_CD, PRODUCT_CD, DELINQ_CLASS` | `plsql/prc_mrt_delinq_summary_d.sql:76-78` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D12、D14、B24、U17、U48、D7、D10、B6、B8、B9、D28 ／ 関わる番号（行の有無）: D14、B20、B24、U17、D6、D28、D7、D9、D10、B6、B7、B8、B9、D28、D17

### 3.17 MRT_DELINQ_SUMMARY_M（延滞集計月次）

- **作るジョブとサブプログラム**: `CDWH_MONTH_END`（スケジュールなし。月末営業日の `D11_010` の `month_check.sh` が `CTL_PROC_DATE.MONTH_END_FLG = '1'` を読んで `ajsentry -n /CDWH/CDWH_MONTH_END` で登録する）→ `JN_M01_MONTH_START`（`eun=/CDWH/CDWH_DAILY/JN_D11_END`）の `M01_010` `PRC_LOAN_MONTH_END` → `M01_020` `PRC_COLLATERAL_ALLOC` → `JN_M03_MRT_MONTHLY` の `M03_010` `PRC_MRT_DELINQ_SUMMARY_M`（`JN_M03` の 5 ジョブの間に `ar=` は無く、同時に動く）。読む月は、その夜の `CTL_PROC_DATE.PROC_MONTH`。月末営業日の `D01_010`（`PRC_SET_PROC_DATE`）が `TRUNC(月末営業日, 'MM')` に切り替えた値である。読むのは、同じ夜に `M01_010` が月末営業日の残高から作った `DWH_LOAN_MONTH_END` の、`BASE_MONTH` がこの値のパーティション。根拠: `shell/month_check.sh:19,22,29-31`、`jobnet/CDWH_MONTH_END.txt:9,12,21-23,36,50-65`、`plsql/prc_set_proc_date.sql:84-87`、`plsql/prc_loan_month_end.sql:37-43`、`plsql/prc_mrt_delinq_summary_m.sql:27-30`
- **出力の単位と並び順**: 基準月・店番・融資商品コード・延滞区分ごとに 1 行（主キー `ddl/05_mrt.sql:52`）。テーブルなので並び順は無い
- **レイアウト**: テーブル（`ddl/05_mrt.sql:39-53`）。対象月の行を `DELETE` してから登録する
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  F04[/"ln_contract.dat（CDWHR04）"/] --> S04[("STG_LN_CONTRACT")]
  F05[/"ln_balance.dat（CDWHR05）"/] --> S05[("STG_LN_BALANCE")]
  F06[/"ln_repay_sched.dat・ln_repay_result.dat（CDWHR06・07）"/] --> S06[("STG_LN_REPAY_SCHED・STG_LN_REPAY_RESULT")]
  CAL[("MST_CALENDAR")] --> P01["D01_010<br/>PRC_SET_PROC_DATE"] --> CTL[("CTL_PROC_DATE")]
  S04 --> P0610["D06_010<br/>PKG_DWH_LOAN_CONTRACT.RUN"] --> LC[("DWH_LOAN_CONTRACT")]
  S05 --> P0620["D06_020<br/>PRC_DWH_LOAN_BALANCE"] --> LB[("DWH_LOAN_BALANCE_DAILY")]
  S06 --> P0634["D06_030・D06_040<br/>PRC_DWH_REPAY_RESULT・PRC_DWH_REPAY_SCHEDULE"] --> RS[("DWH_REPAY_SCHEDULE")]
  MDC[("MST_DELINQ_CLASS")] --> P0810
  RS --> P0810["D08_010<br/>PKG_DELINQ_CALC.RUN"]
  LC --> P0810
  P0810 --> DD[("DWH_DELINQUENCY_DAILY")]
  DD --> P0820["D08_020<br/>PRC_DELINQ_HISTORY"]
  LC --> P0820
  P0820 --> DH[("DWH_DELINQ_HISTORY")]
  LB --> PM01["M01_010<br/>PRC_LOAN_MONTH_END"]
  LC --> PM01
  MP[("MST_PRODUCT")] --> PM01
  CU[("DWH_CUSTOMER")] --> PM01
  DD --> PM01
  PM01 --> ME[("DWH_LOAN_MONTH_END")]
  ME --> PM03["M03_010<br/>PRC_MRT_DELINQ_SUMMARY_M"]
  DH --> PM03
  LC --> PM03
  CTL --> PM03
  SYS(["SYSTIMESTAMP・SEQ_CTL_RUN_ID"]) --> PM03
  PM03 --> OUT[("MRT_DELINQ_SUMMARY_M")]
```

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日）、`MST_CALENDAR.MONTH_END_BIZ_FLG`（月末営業日フラグ（1:その月の最終営業日）） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_MONTH（月次処理の対象月（月初日）。D01_010 の PRC_SET_PROC_DATE） → GET_PROC_MONTH → v_base_month → MRT_DELINQ_SUMMARY_M.BASE_MONTH` | 1. `D01_010`: 新しい処理日の `MONTH_END_BIZ_FLG` が `'1'` の日だけ `TRUNC(新しい処理日, 'MM')` にする。それ以外の日は前の値のまま。2. `M03_010`: `GET_PROC_MONTH` で読み、そのまま入れる | 編集 | `plsql/prc_set_proc_date.sql:39-44,61-65,84-87`、`plsql/pkg_ctl_common.sql:86-89`、`plsql/prc_mrt_delinq_summary_m.sql:29,48,93` |
| 2 | `BRANCH_CD` | 店番 | `VARCHAR2(4)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | 月末の延滞の組: `受信ファイル ln_contract.dat → STG_LN_CONTRACT.BRANCH_CD（取扱店番） → DWH_LOAN_CONTRACT.BRANCH_CD（取扱店番。D06_010。3.12） → DWH_LOAN_MONTH_END.BRANCH_CD（取扱店番。M01_010） → MRT_DELINQ_SUMMARY_M.BRANCH_CD`。発生・解消の組: `… → DWH_LOAN_CONTRACT.BRANCH_CD（M03_010 が直接読む） → MRT_DELINQ_SUMMARY_M.BRANCH_CD` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）。2. 3.12（DWH_LOAN_CONTRACT）の `BRANCH_CD` の行のとおり。3. `M01_010`: 月末営業日の残高の貸出に、契約の店番をそのまま入れる。4. `M03_010`: 月末の延滞の組では月末残高の店番を、発生・解消の組では契約の最新の店番を、まとめるキーにする。5. 2 つの組を店・商品・延滞区分で完全外部結合し、`COALESCE(月末の延滞の組の店番, 発生・解消の組の店番)`。B48 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_loan_month_end.sql:84,105-106`、`plsql/prc_mrt_delinq_summary_m.sql:49,63,71,77,85-86,89,94,105-109` |
| 3 | `PRODUCT_CD` | 融資商品コード | `VARCHAR2(6)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | 月末の延滞の組: `受信ファイル ln_contract.dat → STG_LN_CONTRACT.PRODUCT_CD（融資商品コード） → DWH_LOAN_CONTRACT.PRODUCT_CD（融資商品コード。3.12） → DWH_LOAN_MONTH_END.PRODUCT_CD（融資商品コード。M01_010） → MRT_DELINQ_SUMMARY_M.PRODUCT_CD`。発生・解消の組: `… → DWH_LOAN_CONTRACT.PRODUCT_CD（M03_010 が直接読む） → MRT_DELINQ_SUMMARY_M.PRODUCT_CD` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）。2. 3.12 の `PRODUCT_CD` の行のとおり。3. `M01_010`: そのまま入れる。4〜5. 2 の 4〜5 と同じ（`COALESCE`）。B48 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_loan_month_end.sql:85,105-106`、`plsql/prc_mrt_delinq_summary_m.sql:50,64,72,78,90,95,105-109` |
| 4 | `DELINQ_CLASS` | 延滞区分 | `VARCHAR2(1)` | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）・`ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）・`ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）、`MST_DELINQ_CLASS.DELINQ_CLASS`（延滞区分）・`FROM_MONTHS`（延滞月数（以上））・`TO_MONTHS`（延滞月数（未満。NULL は上限なし））、`MST_CALENDAR.NEXT_BIZ_DATE`（処理日として） | `受信ファイル ln_repay_sched.dat・ln_repay_result.dat → STG_LN_REPAY_SCHED.DUE_YMD（約定日（YYYYMMDD））ほか・STG_LN_REPAY_RESULT → DWH_REPAY_SCHEDULE.DUE_DATE（約定日）・UNPAID_AMT（未収額（円）） → DWH_DELINQUENCY_DAILY.DELINQ_CLASS（延滞区分。D08_010。3.14）`。その先は 2 つ。(a) `→ DWH_LOAN_MONTH_END.DELINQ_CLASS（延滞区分。M01_010） → MRT_DELINQ_SUMMARY_M.DELINQ_CLASS`。(b) `→ DWH_DELINQ_HISTORY.MAX_DELINQ_CLASS（最大延滞区分。D08_020） → MRT_DELINQ_SUMMARY_M.DELINQ_CLASS` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_repay_sched.ctl`・`ln_repay_result.ctl`・`ln_contract.ctl` が渡されていない）。2. 3.14（DWH_DELINQUENCY_DAILY）の `DELINQ_CLASS` の行のとおり。契約状態 `'10'` の貸出について、約定日が処理日より前で未収額が正の回のうち、いちばん古い約定日を取る。延滞日数 = 処理日 − その日。延滞月数 = 延滞日数 ÷ 30 の切り捨て。延滞区分マスタの範囲で区分を選ぶ。3. (a) `M01_010`: 月末営業日の延滞状況を `LOAN_NO` で外部結合する。行が無ければ `'0'`（`NVL`）。(b) `D08_020`: 延滞が始まった日に、その日の区分を入れる。継続中は毎日 `GREATEST(今の値, 当日の区分)` で大きい方に更新する（1 文字の比較）。4. `M03_010`: (a) は `'0'` 以外の行をまとめるキーにする。(b) は、開始日か解消日が対象月にある履歴をまとめるキーにする。5. 完全外部結合で `COALESCE((a), (b))`。D12D14B24U17U48D7B8B9B48 | 編集 | `plsql/prc_loan_month_end.sql:91,112-114`、`plsql/prc_delinq_history.sql:41-49,55,76`、`plsql/prc_mrt_delinq_summary_m.sql:51,65,70,73,79,91,96,105-109`、`plsql/00_param.sql:63-72` |
| 5 | `LOAN_CNT` | 件数 | `NUMBER(9)` | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の行（位置【不明】）。延滞区分は 4 の入口 | `受信ファイル ln_balance.dat → STG_LN_BALANCE → DWH_LOAN_BALANCE_DAILY の行（3.13） → DWH_LOAN_MONTH_END の行（M01_010） → MRT_DELINQ_SUMMARY_M.LOAN_CNT` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl` が渡されていない）。2. `M01_010` の行の絞り込み（下の表）。3. `M03_010`: 対象月で、延滞区分（4 の (a)）が `'0'` 以外の行を、店・商品・延滞区分ごとに数える（`COUNT(*)`）。4. 組が無ければ 0（`NVL`）。D12D14B24U17U48D7B8B9 | 編集 | `plsql/prc_loan_month_end.sql:104-116`、`plsql/prc_mrt_delinq_summary_m.sql:52,66,68-73,97` |
| 6 | `PRINCIPAL_BAL` | 元金残高（円） | `NUMBER(15)` | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】） | `受信ファイル ln_balance.dat → STG_LN_BALANCE.PRINCIPAL_BAL（元金残高（円）） → DWH_LOAN_BALANCE_WK → DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL（元金残高（円）。D06_020。3.13） → DWH_LOAN_MONTH_END.PRINCIPAL_BAL（元金残高（円）。M01_010） → MRT_DELINQ_SUMMARY_M.PRINCIPAL_BAL` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl` が渡されていない）。2. 3.13（DWH_LOAN_BALANCE_DAILY）の `PRINCIPAL_BAL` の行のとおり（`TO_NUMBER` → `NVL(…, 0)`）。3. `M01_010`: 基準日が月末営業日（処理日）の値を、そのまま入れる。4. `M03_010`: 5 と同じ行の合計（`SUM`。丸めなし）。5. 組が無ければ 0（`NVL`）。D12D14B24U17U48D7B8B9 | 編集 | `plsql/prc_loan_month_end.sql:88,115`、`plsql/prc_mrt_delinq_summary_m.sql:53,67,98` |
| 7 | `NEW_DELINQ_CNT` | 当月新規延滞件数 | `NUMBER(9)` | 4 と同じ受信ファイルの項目（位置【不明】）。店・商品は `ln_contract.dat`（HULFT `CDWHR04`、融資システム）。処理日の `MST_CALENDAR.NEXT_BIZ_DATE`、対象月の `MST_CALENDAR.MONTH_END_BIZ_FLG` | `受信ファイル ln_repay_sched.dat・ln_repay_result.dat → STG_LN_REPAY_SCHED.DUE_YMD（約定日（YYYYMMDD））ほか → DWH_REPAY_SCHEDULE.DUE_DATE（約定日）・UNPAID_AMT（未収額（円）） → DWH_DELINQUENCY_DAILY.OLDEST_DUE_DATE（最も古い未収の約定日。3.14） → DWH_DELINQ_HISTORY.DELINQ_START_DATE（延滞開始日。D08_020） → MRT_DELINQ_SUMMARY_M.NEW_DELINQ_CNT` | 1. 取り込み: 【不明】（4 の 1 と同じ）。2. 3.14 の `OLDEST_DUE_DATE` の行のとおり。3. `D08_020`: 継続中（解消日が NULL）の履歴が無い貸出に、新しい履歴を登録する。延滞開始日 = 最も古い未収の約定日 + 1 日。継続中の行の開始日は変えない。4. `M03_010`: 延滞履歴と契約（最新の状態）を `LOAN_NO` で内部結合する。開始日か解消日が対象月（`v_base_month` 以上 `ADD_MONTHS(v_base_month, 1)` 未満）にある行を、契約の店・商品と最大延滞区分でまとめる。5. 開始日が対象月にある行を数える（`SUM(CASE … THEN 1 ELSE 0 END)`）。6. 完全外部結合で組が無ければ 0（`NVL`）。D12D14B24U17D7B8B9B48（D31） | 編集 | `plsql/prc_delinq_history.sql:41-51,73`、`plsql/prc_mrt_delinq_summary_m.sql:30,54,80-81,84-91,99,105-109` |
| 8 | `CURED_CNT` | 当月解消件数 | `NUMBER(9)` | `MST_CALENDAR.NEXT_BIZ_DATE`（処理日として）。解消かどうかは 4 の入口（当日の延滞状況に行が無いこと）。店・商品は `ln_contract.dat`（HULFT `CDWHR04`、融資システム） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE（処理日。D01_010） → DWH_DELINQ_HISTORY.DELINQ_END_DATE（延滞解消日（継続中は NULL）。D08_020） → MRT_DELINQ_SUMMARY_M.CURED_CNT` | 1. `D08_020`: 継続中の履歴のうち、当日の延滞状況日次に行が無い貸出の解消日に、処理日を入れる。2. `M03_010`: 7 の 4 と同じ行の集まりで、解消日が対象月にある行を数える（`SUM(CASE …)`。解消日が NULL の行は数えない）。3. 完全外部結合で組が無ければ 0（`NVL`）。D12D14B20B24U17D7B8B9B48 | 編集 | `plsql/prc_set_proc_date.sql:39-44,80`、`plsql/prc_delinq_history.sql:92,104-110`、`plsql/prc_mrt_delinq_summary_m.sql:55,82-83,87-88,100` |
| 9 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE（処理日。D01_010 の PRC_SET_PROC_DATE） → GET_PROC_DATE → v_proc_date → MRT_DELINQ_SUMMARY_M.INS_PROC_DATE` | 1. `D01_010`: 前回の処理日の翌営業日を入れる。2. `M03_010`: そのまま（月末営業日になる） | 移送（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:70-73`、`plsql/prc_mrt_delinq_summary_m.sql:28,56,101` |
| 10 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | 9 と同じ | `… → v_proc_date → MRT_DELINQ_SUMMARY_M.UPD_PROC_DATE` | 9 と同じ | 移送（`p_mode='SET'` のときは引数 `p_date` からの編集） | `plsql/prc_mrt_delinq_summary_m.sql:28,57,102` |
| 11 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `SEQ_CTL_RUN_ID.NEXTVAL`（`START_RUN` の戻り値） | `SEQ_CTL_RUN_ID → START_RUN → v_run_id → MRT_DELINQ_SUMMARY_M.INS_RUN_ID` | そのまま入れる。`START_RUN` が失敗すると NULL になり、`NOT NULL` の違反で登録が失敗する。D28 | システム値 | `plsql/pkg_ctl_common.sql:125,130,136-140`、`plsql/prc_mrt_delinq_summary_m.sql:27,58,103` |
| 12 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | `SYSTIMESTAMP → MRT_DELINQ_SUMMARY_M.UPD_TS` | そのまま | システム値 | `plsql/prc_mrt_delinq_summary_m.sql:59,104` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 前段（`D06_020`・`D08_010`・`D08_020`） | 当日の貸出残高日次・延滞状況日次・延滞履歴の行は、3.13・3.14 の行の絞り込みのとおり。当日分の受信が 0 行なら残高は空のまま正常に終わる。延滞状況日次に載るのは状態 `'10'` の貸出だけで、区分マスタに当たらない貸出は落ちる。落ちた貸出は、延滞履歴では解消として閉じられる D10B6D14B20B24 | 3.13・3.14 のとおり | `plsql/prc_delinq_history.sql:41-51,104-110` |
| `M01_010`-0 | 処理日の月と対象月が違えば -20121 で止まる（登録しない） | `GET_PROC_MONTH <> TRUNC(GET_PROC_DATE, 'MM')` | `plsql/prc_loan_month_end.sql:37-43` |
| `M01_010`-1 | 対象月のパーティションを確保して空にする | `BASE_MONTH = TRUNC(処理日, 'MM')` | `plsql/prc_loan_month_end.sql:48-49` |
| `M01_010`-2 | 貸出残高日次のうち、基準日が処理日（月末営業日）の行だけを読む | `b.BASE_DATE = v_base_date` | `plsql/prc_loan_month_end.sql:37,115` |
| `M01_010`-3 | 貸出契約と内部結合する。契約の無い残高の行は落ちる D6 | `lc.LOAN_NO = b.LOAN_NO` | `plsql/prc_loan_month_end.sql:105-106` |
| `M01_010`-4 | 融資商品マスタと内部結合する（契約に外部キーがあるので、落ちないと考えられる【推測】） | `mp.PRODUCT_CD = lc.PRODUCT_CD` | `plsql/prc_loan_month_end.sql:107-108` |
| `M01_010`-5 | 顧客の現在の行と、当日の延滞状況と外部結合する（行は減らない。顧客の現在の行が 2 行あると行が増え、主キー違反で止まる） | `cu.CUST_NO = LPAD(TO_CHAR(lc.CUST_NO), 10, '0') AND cu.CURRENT_FLG = '1'`、`dd.BASE_DATE = v_base_date AND dd.LOAN_NO = b.LOAN_NO` | `plsql/prc_loan_month_end.sql:109-114` |
| `M01_010`-6 | 元金残高が 0 で、契約状態が `'10'` 以外の貸出を外す B38 | `NOT (b.PRINCIPAL_BAL = 0 AND lc.STATUS_CD <> '10')` | `plsql/prc_loan_month_end.sql:116` |
| `M03_010`-1 | 対象月の行を全部消す | `BASE_MONTH = v_base_month` | `plsql/prc_mrt_delinq_summary_m.sql:35-36` |
| `M03_010`-2 | 月末の延滞の組: 対象月で延滞区分が `'0'` 以外の行に絞り、店・商品・延滞区分でまとめる（貸出の行 → 組の行）。対象月が 0 行でも止まらない D14B24B46 | `me.BASE_MONTH = v_base_month AND me.DELINQ_CLASS <> '0'`、`GROUP BY BRANCH_CD, PRODUCT_CD, DELINQ_CLASS` | `plsql/prc_mrt_delinq_summary_m.sql:68-73` |
| `M03_010`-3 | 発生・解消の組: 延滞履歴と契約を内部結合する（契約の無い履歴は落ちる）。開始日か解消日が対象月にある行に絞り、契約の店・商品と最大延滞区分でまとめる B48 | `lc.LOAN_NO = h.LOAN_NO`、開始日・解消日の条件、`GROUP BY lc.BRANCH_CD, lc.PRODUCT_CD, h.MAX_DELINQ_CLASS` | `plsql/prc_mrt_delinq_summary_m.sql:84-91` |
| `M03_010`-4 | 2 つの組を完全外部結合する。片方だけにある組も 1 行になり、件数 0 で新規・解消だけの行ができる B48 | 店番・商品・延滞区分の 3 つ | `plsql/prc_mrt_delinq_summary_m.sql:105-109` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D28、B48、D12、D14、B20、B24、U17、U48、D7、B8、B9、D31 ／ 関わる番号（行の有無）: B46、B48、B38、D6、D10、B6、D14、B20、B24

### 3.18 MRT_LOAN_PORTFOLIO_M（貸出ポートフォリオ月次）

- **作るジョブとサブプログラム**: 3.17 と同じ流れ（`CDWH_MONTH_END` → `JN_M01_MONTH_START` の `M01_010` `PRC_LOAN_MONTH_END` → `M01_020` → `JN_M03_MRT_MONTHLY`）の `M03_020` `PRC_MRT_LOAN_PORTFOLIO_M`。同じジョブネットのほかの 4 本とは同時に動く。読む月は 3.17 と同じで、月末営業日の夜の `PROC_MONTH` の `DWH_LOAN_MONTH_END` のパーティション。根拠: `jobnet/CDWH_MONTH_END.txt:12,72-78`、`plsql/prc_mrt_loan_portfolio_m.sql:26-28`
- **出力の単位と並び順**: 基準月・店番・融資商品コード・法人個人区分ごとに 1 行（主キー `ddl/05_mrt.sql:81`）。並び順は無い
- **レイアウト**: テーブル（`ddl/05_mrt.sql:68-82`）。対象月の行を `DELETE` してから登録する
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  F04[/"ln_contract.dat（CDWHR04）"/] --> S04[("STG_LN_CONTRACT")]
  F05[/"ln_balance.dat（CDWHR05）"/] --> S05[("STG_LN_BALANCE")]
  CAL[("MST_CALENDAR")] --> P01["D01_010<br/>PRC_SET_PROC_DATE"] --> CTL[("CTL_PROC_DATE")]
  S04 --> P0610["D06_010<br/>PKG_DWH_LOAN_CONTRACT.RUN"] --> LC[("DWH_LOAN_CONTRACT")]
  S05 --> P0620["D06_020<br/>PRC_DWH_LOAN_BALANCE"] --> LB[("DWH_LOAN_BALANCE_DAILY")]
  DD[("DWH_DELINQUENCY_DAILY（3.14）")] --> PM01
  CU[("DWH_CUSTOMER（3.10）")] --> PM01
  LB --> PM01["M01_010<br/>PRC_LOAN_MONTH_END"]
  LC --> PM01
  MP[("MST_PRODUCT")] --> PM01
  PM01 --> ME[("DWH_LOAN_MONTH_END")]
  ME --> PM03["M03_020<br/>PRC_MRT_LOAN_PORTFOLIO_M"]
  LC --> PM03
  CTL --> PM03
  SYS(["SYSTIMESTAMP・SEQ_CTL_RUN_ID"]) --> PM03
  PM03 --> OUT[("MRT_LOAN_PORTFOLIO_M")]
```

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日）、`MST_CALENDAR.MONTH_END_BIZ_FLG`（月末営業日フラグ（1:その月の最終営業日）） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_MONTH（月次処理の対象月（月初日）。D01_010） → GET_PROC_MONTH → v_base_month → MRT_LOAN_PORTFOLIO_M.BASE_MONTH` | 3.17 の 1 と同じ（月末営業日の日だけ `TRUNC(新しい処理日, 'MM')`、`M03_020` はそのまま） | 編集 | `plsql/prc_set_proc_date.sql:39-44,61-65,84-87`、`plsql/pkg_ctl_common.sql:86-89`、`plsql/prc_mrt_loan_portfolio_m.sql:28,48,61` |
| 2 | `BRANCH_CD` | 店番 | `VARCHAR2(4)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | `受信ファイル ln_contract.dat → STG_LN_CONTRACT.BRANCH_CD（取扱店番） → DWH_LOAN_CONTRACT.BRANCH_CD（取扱店番。3.12） → DWH_LOAN_MONTH_END.BRANCH_CD（取扱店番。M01_010） → MRT_LOAN_PORTFOLIO_M.BRANCH_CD` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）。2. 3.12 の `BRANCH_CD` の行のとおり。3. `M01_010`: そのまま。4. `M03_020`: まとめるキー | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_loan_month_end.sql:84`、`plsql/prc_mrt_loan_portfolio_m.sql:49,62,78` |
| 3 | `PRODUCT_CD` | 融資商品コード | `VARCHAR2(6)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | `受信ファイル ln_contract.dat → STG_LN_CONTRACT.PRODUCT_CD（融資商品コード） → DWH_LOAN_CONTRACT.PRODUCT_CD（融資商品コード。3.12） → DWH_LOAN_MONTH_END.PRODUCT_CD（融資商品コード。M01_010） → MRT_LOAN_PORTFOLIO_M.PRODUCT_CD` | 1. 取り込み: 【不明】（同上）。2. 3.12 の `PRODUCT_CD` の行のとおり。3. `M01_010`: そのまま。4. `M03_020`: まとめるキー | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_loan_month_end.sql:85`、`plsql/prc_mrt_loan_portfolio_m.sql:50,63,79` |
| 4 | `CORP_INDIV_KBN` | 法人個人区分 | `VARCHAR2(1)` | `MST_PRODUCT.CORP_INDIV_KBN`（法人個人区分（1:法人 2:個人）） | `MST_PRODUCT.CORP_INDIV_KBN → DWH_LOAN_MONTH_END.CORP_INDIV_KBN（法人個人区分。M01_010） → MRT_LOAN_PORTFOLIO_M.CORP_INDIV_KBN` | 1. `M01_010`: 契約の融資商品コード（2 の道すじの値）で融資商品マスタを内部結合し、その区分をそのまま入れる（顧客の区分ではない）。2. `M03_020`: まとめるキー | 移送 | `plsql/prc_loan_month_end.sql:86,107-108`、`plsql/prc_mrt_loan_portfolio_m.sql:51,64,80` |
| 5 | `LOAN_CNT` | 件数 | `NUMBER(9)` | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の行（位置【不明】） | `受信ファイル ln_balance.dat → STG_LN_BALANCE → DWH_LOAN_BALANCE_DAILY の行（3.13） → DWH_LOAN_MONTH_END の行（M01_010） → MRT_LOAN_PORTFOLIO_M.LOAN_CNT` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl` が渡されていない）。2. `M01_010` の行の絞り込み（下の表）。3. `M03_020`: まとまりの行数（`COUNT(*)`） | 編集 | `plsql/prc_loan_month_end.sql:104-116`、`plsql/prc_mrt_loan_portfolio_m.sql:52,65` |
| 6 | `PRINCIPAL_BAL` | 元金残高（円） | `NUMBER(15)` | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】） | `受信ファイル ln_balance.dat → STG_LN_BALANCE.PRINCIPAL_BAL（元金残高（円）） → DWH_LOAN_BALANCE_WK → DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL（元金残高（円）。3.13） → DWH_LOAN_MONTH_END.PRINCIPAL_BAL（元金残高（円）。M01_010） → MRT_LOAN_PORTFOLIO_M.PRINCIPAL_BAL` | 1. 取り込み: 【不明】（同上）。2. 3.13 の `PRINCIPAL_BAL` の行のとおり（`TO_NUMBER` → `NVL(…, 0)`）。3. `M01_010`: 月末営業日の値をそのまま。4. `M03_020`: まとまりの合計（`SUM`。丸めなし） | 編集 | `plsql/prc_loan_month_end.sql:88,115`、`plsql/prc_mrt_loan_portfolio_m.sql:53,66` |
| 7 | `AVG_RATE` | 残高加重平均金利（%） | `NUMBER(7,5)`（NULL 可） | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）・`ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | `受信ファイル ln_contract.dat → STG_LN_CONTRACT.RATE（適用金利（%、小数点以下5桁）） → DWH_LOAN_CONTRACT.RATE（適用金利（%）。3.12） → DWH_LOAN_MONTH_END.RATE（適用金利（%）。M01_010） → MRT_LOAN_PORTFOLIO_M.AVG_RATE`。元金残高は 6 の道すじ | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl`・`ln_balance.ctl` が渡されていない）。2. 適用金利は 3.12 の `RATE` の行のとおり（書式なしの `TO_NUMBER`、列の小数 5 桁に丸めて入る）。元金残高は 6 の 2。3. `M01_010`: どちらもそのまま。4. `M03_020`: 行ごとに 元金残高 × 適用金利。5. 4 をまとまりで合計する（適用金利が NULL の行は入らない）。6. 元金残高をまとまりで合計する（全行が入る）。7. 6 が 0 なら NULL（`NULLIF`）。8. 5 ÷ 7。9. 小数点以下 5 桁で四捨五入（`ROUND(…, 5)`）。6 が 0 のとき、または全行の適用金利が NULL のときは NULL。U14B47 | 編集 | `plsql/prc_loan_month_end.sql:88,90`、`plsql/prc_mrt_loan_portfolio_m.sql:54,67-68`、`ddl/05_mrt.sql:75` |
| 8 | `NEW_LOAN_AMT` | 当月新規実行額（円） | `NUMBER(15)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）、対象月の `MST_CALENDAR.NEXT_BIZ_DATE`（処理日として） | `受信ファイル ln_contract.dat → STG_LN_CONTRACT.CONTRACT_YMD（契約日（YYYYMMDD））・CONTRACT_AMT（契約金額（円）） → DWH_LOAN_CONTRACT.CONTRACT_DATE（契約日）・CONTRACT_AMT（契約金額（円）。3.12） → DWH_LOAN_MONTH_END.NEW_LOAN_FLG（当月新規実行フラグ。M01_010）、DWH_LOAN_CONTRACT.CONTRACT_AMT（M03_020 が直接読む） → MRT_LOAN_PORTFOLIO_M.NEW_LOAN_AMT` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）。2. 3.12 の `CONTRACT_DATE`（`TO_DATE(…, 'YYYYMMDD')`）・`CONTRACT_AMT`（書式なしの `TO_NUMBER`）の行のとおり。3. `M01_010`: 契約日が `TRUNC(処理日, 'MM')` 以上、`ADD_MONTHS(その日, 1)` 未満なら `'1'`、それ以外（NULL を含む）は `'0'`。4. `M03_020`: 月末残高と契約を `LOAN_NO` で外部結合し、フラグが `'1'` の行だけ契約金額を取る（ほかは NULL）。5. まとまりで合計（`SUM`）。6. NULL なら 0（`NVL`）。丸めなし。B39B49 | 編集 | `plsql/prc_loan_month_end.sql:38,94-99`、`plsql/prc_mrt_loan_portfolio_m.sql:55,69,75-76` |
| 9 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE（処理日。D01_010 の PRC_SET_PROC_DATE） → GET_PROC_DATE → v_proc_date → MRT_LOAN_PORTFOLIO_M.INS_PROC_DATE` | 3.17 の 9 と同じ（月末営業日） | 移送（`p_mode='SET'` のときは引数 `p_date` からの編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:70-73`、`plsql/prc_mrt_loan_portfolio_m.sql:27,56,70` |
| 10 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | 9 と同じ | `… → v_proc_date → MRT_LOAN_PORTFOLIO_M.UPD_PROC_DATE` | 9 と同じ | 移送（`p_mode='SET'` のときは引数 `p_date` からの編集） | `plsql/prc_mrt_loan_portfolio_m.sql:27,57,71` |
| 11 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `SEQ_CTL_RUN_ID.NEXTVAL`（`START_RUN` の戻り値） | `SEQ_CTL_RUN_ID → START_RUN → v_run_id → MRT_LOAN_PORTFOLIO_M.INS_RUN_ID` | そのまま。失敗すると NULL で登録が失敗する。D28 | システム値 | `plsql/pkg_ctl_common.sql:125,130,136-140`、`plsql/prc_mrt_loan_portfolio_m.sql:26,58,72` |
| 12 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | `SYSTIMESTAMP → MRT_LOAN_PORTFOLIO_M.UPD_TS` | そのまま | システム値 | `plsql/prc_mrt_loan_portfolio_m.sql:59,73` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 前段（`D06_020`） | 当日の貸出残高日次は 3.13 の行の絞り込みのとおり D10B6 | 3.13 のとおり | — |
| `M01_010`-0〜6 | 3.17 の `M01_010`-0〜6 と同じ（対象月の確かめ、パーティションを空にする、基準日、契約との内部結合、商品マスタとの内部結合、外部結合、残高 0 で状態 `'10'` 以外を外す）D6B38 | 3.17 のとおり | `plsql/prc_loan_month_end.sql:37-43,48-49,104-116` |
| `M03_020`-1 | 対象月の行を全部消す | `BASE_MONTH = v_base_month` | `plsql/prc_mrt_loan_portfolio_m.sql:33-34` |
| `M03_020`-2 | 対象月の月末残高だけを読む。0 行でも止まらない B46 | `me.BASE_MONTH = v_base_month` | `plsql/prc_mrt_loan_portfolio_m.sql:77` |
| `M03_020`-3 | 契約と外部結合する（`LOAN_NO` は契約の主キーなので、行は増えも減りもしない） | `lc.LOAN_NO = me.LOAN_NO` | `plsql/prc_mrt_loan_portfolio_m.sql:75-76` |
| `M03_020`-4 | 店・商品・法人個人区分でまとめる（貸出の行 → まとまりの行） | `GROUP BY BRANCH_CD, PRODUCT_CD, CORP_INDIV_KBN` | `plsql/prc_mrt_loan_portfolio_m.sql:78-80` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D28、B47、B49、B39、U14 ／ 関わる番号（行の有無）: B46、B38、D6、D10、B6

### 3.19 MRT_OBLIGOR_MIGRATION_M（債務者区分遷移）

- **作るジョブとサブプログラム**: `CDWH_MONTH_RPT`（毎月の第 3 運用日 18:00。`sd=1,*3;`、`st=1,18:00;`）の `JN_M02_RATING` で、`M02_010` 受信待ち（`recv_wait.sh SIN`）→ `M02_020` `load_sin.sh`（中で `PRC_STG_SIN_RATING_LOAD`）→ `M02_030` `PKG_FILE_RECV_CHECK SIN` → `M02_040` `PKG_OBLIGOR_RATING` → `M02_060` `PRC_MRT_OBLIGOR_MIGRATION` の順に動く（`M02_050` と `M02_060` は、どちらも `M02_040` の後に動く）。読む月は、動いたときの `CTL_PROC_DATE.PROC_MONTH` である。これは前月の月末営業日に切り替わった値で、次の月末営業日まで変わらないので、第 3 運用日には前月（締めた月）を指す【推測】（運用日と営業日の対応は、カレンダーが渡されていないため）。当月（＝対象月）の `DWH_OBLIGOR_RATING` は直前の `M02_040` が作ったもの。前月の `DWH_OBLIGOR_RATING` は前月の `M02_040`、対象月の `DWH_LOAN_MONTH_END` は月末営業日の `M01_010`（`CDWH_MONTH_END`）が作ったもの。`CDWH_MONTH_RPT` と `CDWH_MONTH_END` の間に `ar=` は無く、月末処理が終わったことを JP1 の定義では待たない。根拠: `jobnet/CDWH_MONTH_RPT.txt:11-13,30-34,35-41,48-53,60-66,73-79,99-105`、`docs/README.md:25,136`（引き継ぎ資料による）、`plsql/prc_set_proc_date.sql:84-87`、`plsql/prc_mrt_obligor_migration.sql:27-30`、`plsql/pkg_obligor_rating.sql:152-158,167`
- **出力の単位と並び順**: 基準月・前月の債務者区分・当月の債務者区分の組ごとに 1 行（主キー `ddl/05_mrt.sql:138`）。並び順は無い
- **レイアウト**: テーブル（`ddl/05_mrt.sql:128-139`）。対象月の行を `DELETE` してから登録する
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  FS[/"sin_rating.csv（CDWHR12）"/] --> EXT[("STG_SIN_RATING_EXT（外部表）")]
  EXT --> PM0220["M02_020<br/>load_sin.sh → PRC_STG_SIN_RATING_LOAD"]
  MOC[("MST_OBLIGOR_CLASS")] --> PM0220
  PM0220 --> SR[("STG_SIN_RATING")]
  F04[/"ln_contract.dat（CDWHR04）"/] --> LC[("DWH_LOAN_CONTRACT（3.12）")]
  F05[/"ln_balance.dat（CDWHR05）"/] --> LB[("DWH_LOAN_BALANCE_DAILY（3.13）")]
  F06[/"ln_repay_sched.dat・ln_repay_result.dat"/] --> DD[("DWH_DELINQUENCY_DAILY（3.14）")]
  LC --> PM01["M01_010（月末営業日）<br/>PRC_LOAN_MONTH_END"]
  LB --> PM01
  DD --> PM01
  PM01 --> ME[("DWH_LOAN_MONTH_END")]
  CAL[("MST_CALENDAR")] --> P01["D01_010<br/>PRC_SET_PROC_DATE"] --> CTL[("CTL_PROC_DATE")]
  ME --> PM0240["M02_040<br/>PKG_OBLIGOR_RATING.RUN"]
  SR --> PM0240
  OR_PREV[("DWH_OBLIGOR_RATING（前月）")] --> PM0240
  PM0240 --> OR[("DWH_OBLIGOR_RATING（当月）")]
  OR --> PM0260["M02_060<br/>PRC_MRT_OBLIGOR_MIGRATION"]
  OR_PREV --> PM0260
  ME --> PM0260
  CTL --> PM0260
  SYS(["SYSTIMESTAMP・SEQ_CTL_RUN_ID"]) --> PM0260
  PM0260 --> OUT[("MRT_OBLIGOR_MIGRATION_M")]
```

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日）、`MST_CALENDAR.MONTH_END_BIZ_FLG`（月末営業日フラグ（1:その月の最終営業日）） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_MONTH（月次処理の対象月（月初日）。前月の月末営業日の D01_010） → GET_PROC_MONTH → v_base_month → MRT_OBLIGOR_MIGRATION_M.BASE_MONTH` | 1. 前月の月末営業日の `D01_010`: `TRUNC(新しい処理日, 'MM')` に切り替わり、第 3 運用日まで変わらない【推測】。2. `M02_060`: そのまま | 編集 | `plsql/prc_set_proc_date.sql:39-44,61-65,84-87`、`plsql/pkg_ctl_common.sql:86-89`、`plsql/prc_mrt_obligor_migration.sql:29,87` |
| 2 | `FROM_CLASS` | 前月の債務者区分（新規は 00） | `VARCHAR2(2)` | `sin_rating.csv`（`/cdwh/recv/sin/`、HULFT `CDWHR12`、審査システム）の列（外部表の定義の順の `CUST_NO`・`BASE_YM`・`OBLIGOR_CLASS`。前月分）、受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`）・`ln_repay_result.dat`（HULFT `CDWHR07`）・`ln_contract.dat`（HULFT `CDWHR04`）（いずれも融資システム）の項目（位置【不明】）、処理日の `MST_CALENDAR.NEXT_BIZ_DATE`、定数 `'10'`・`'30'`・`'00'`、2 か月前の `DWH_OBLIGOR_RATING.OBLIGOR_CLASS`（同じ処理の前の月の結果） | 区分: `sin_rating.csv → （load_sin.sh が /cdwh/recv/sin_rating.csv に写す） → STG_SIN_RATING_EXT.OBLIGOR_CLASS（外部表） → STG_SIN_RATING.OBLIGOR_CLASS（債務者区分。前月の M02_020） → DWH_OBLIGOR_RATING.OBLIGOR_CLASS（債務者区分（補正後）。前月の M02_040） → MRT_OBLIGOR_MIGRATION_M.FROM_CLASS`。補正に使うフラグ: `受信ファイル ln_repay_sched.dat・ln_repay_result.dat → … → DWH_DELINQUENCY_DAILY.DELINQ_3M_FLG（三月以上延滞フラグ。3.14） → DWH_LOAN_MONTH_END.DELINQ_3M_FLG（三月以上延滞フラグ。前月の M01_010）`、`受信ファイル ln_contract.dat → STG_LN_CONTRACT.RESTRUCT_FLG（条件変更フラグ（1:貸出条件緩和あり）） → DWH_LOAN_CONTRACT.RESTRUCT_FLG（3.12） → DWH_LOAN_MONTH_END.RESTRUCT_FLG（条件変更フラグ。前月の M01_010）` | 1. 外部表: `sin_rating.csv` を外部表の定義（シフト JIS、見出し 1 行を飛ばす）で読む。2. 前月の `M02_020`（`PRC_STG_SIN_RATING_LOAD`）: 基準年月が対象月（`TO_CHAR(PROC_MONTH, 'YYYYMM')`）で、顧客番号が数字 10 桁（`REGEXP_LIKE(CUST_NO, '^[0-9]{10}$')`）、区分が債務者区分マスタにある行だけを、そのまま入れる（`LOAD_SEQ` = `ROWNUM`）。3. フラグ: 三月以上延滞フラグは 3.14 の `DELINQ_3M_FLG` の行のとおり（延滞日数が 90 以上なら `'1'`）で、月末営業日の延滞状況が無ければ `'0'`（`NVL`）。条件変更フラグは 3.12 の `RESTRUCT_FLG` の行のとおり（`NVL(…, '0')`）で、`M01_010` はそのまま。4. 前月の `M02_040`: 前月の月末残高の顧客ごとに、フラグの最大値（`MAX`）を取る。5. 自己査定の区分は、先ごとに `LOAD_SEQ` がいちばん大きい行の区分。6. 補正前の区分 = 自己査定の区分 → 無ければ 2 か月前の補正後の区分 → 無ければ `'10'`（`COALESCE`）。7. 補正前の区分が `'10'`・`'20'` で、4 のどちらかのフラグが `'1'` なら `'30'`。それ以外は補正前の区分のまま。8. 当月の `M02_060`: 前月と当月の区分を顧客番号で完全外部結合し、前月の行が無い先は `'00'`（`NVL`）。9. まとめるキー。B41B42B43U16B1D13D14B24U17U48D7B8B9 | 編集 | `ddl/03_stg.sql:303-327`、`plsql/prc_stg_sin_rating_load.sql:31,39-58`、`plsql/prc_loan_month_end.sql:92-93`、`plsql/pkg_obligor_rating.sql:31-38,65-73,74-89,90-96,97-111,115-120`、`plsql/prc_mrt_obligor_migration.sql:30,58-63,78-86,88,99` |
| 3 | `TO_CLASS` | 当月の債務者区分（解消は 99） | `VARCHAR2(2)` | 2 と同じ入口の当月分（`sin_rating.csv` の当月の行、当月の月末残高のフラグ）、前月の `DWH_OBLIGOR_RATING.OBLIGOR_CLASS`、定数 `'10'`・`'30'`・`'99'` | 2 と同じ道すじで、当月の `M02_020`・`M02_040`（直前に動いたもの）を通る: `sin_rating.csv → STG_SIN_RATING_EXT.OBLIGOR_CLASS → STG_SIN_RATING.OBLIGOR_CLASS（債務者区分） → DWH_OBLIGOR_RATING.OBLIGOR_CLASS（債務者区分（補正後）。当月） → MRT_OBLIGOR_MIGRATION_M.TO_CLASS` | 1〜7. 2 の 1〜7 と同じ編集を、当月の行で行う（6 で引き継ぐのは前月の補正後の区分）。8. `M02_060`: 完全外部結合で、当月の行が無い先は `'99'`（`NVL`）。9. まとめるキー。B41B42B43U16B1D13D14B24U17U48D7B8B9 | 編集 | `plsql/prc_stg_sin_rating_load.sql:31,39-58`、`plsql/pkg_obligor_rating.sql:65-136,154,167`、`plsql/prc_mrt_obligor_migration.sql:64-69,78-86,89,100` |
| 4 | `CUST_CNT` | 先数 | `NUMBER(9)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）・`ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目・行（位置【不明】）。どの組に数えるかは 2・3 の入口 | `受信ファイル ln_contract.dat → STG_LN_CONTRACT.CUST_NO（顧客番号） → DWH_LOAN_CONTRACT.CUST_NO（顧客番号。NUMBER(10)。3.12） → DWH_LOAN_MONTH_END.CUST_NO（顧客番号。M01_010） → DWH_OBLIGOR_RATING.CUST_NO（顧客番号。前月・当月の M02_040） → MRT_OBLIGOR_MIGRATION_M.CUST_CNT` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl`・`ln_balance.ctl` が渡されていない）。2. 3.12 の `CUST_NO` の行のとおり（数値の列に入れるので、暗黙に数値へ変わる）。3. `M01_010`: `LPAD(TO_CHAR(数値), 10, '0')` で 10 桁の文字にする。4. `M02_040`: その月の月末残高にいる顧客ごとに 1 行。5. `M02_060`: 前月と当月を顧客番号で完全外部結合して 1 先 1 行にし、前月・当月の区分の組ごとに数える（`COUNT(*)`）。D9B41B42B43B44U16B1D13D14B24U17U48D7B8B9 | 編集 | `plsql/prc_loan_month_end.sql:83`、`plsql/pkg_obligor_rating.sql:65-73,113`、`plsql/prc_mrt_obligor_migration.sql:58-69,78-86,90,99-100` |
| 5 | `LOAN_BAL` | 当月債権額（円） | `NUMBER(15)` | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）。どの組に入るかは 2・3 の入口 | `受信ファイル ln_balance.dat → STG_LN_BALANCE.PRINCIPAL_BAL（元金残高（円））・ACCRUED_INT（未収利息（円）） → DWH_LOAN_BALANCE_WK → DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL・ACCRUED_INT（3.13） → DWH_LOAN_MONTH_END.PRINCIPAL_BAL（元金残高（円））・ACCRUED_INT（未収利息（円）。M01_010） → MRT_OBLIGOR_MIGRATION_M.LOAN_BAL` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl` が渡されていない）。2. 3.13 の `PRINCIPAL_BAL`・`ACCRUED_INT` の行のとおり（それぞれ `TO_NUMBER` → `NVL(…, 0)`）。3. `M01_010`: 月末営業日の値をそのまま。4. `M02_060`: 対象月の月末残高を顧客ごとに `SUM(元金残高 + 未収利息)`。5. 当月の区分がある先の顧客番号で外部結合する（当月の区分が無い先、つまり遷移先 `'99'` には付かない）。6. 前月・当月の区分の組ごとに合計（`SUM`）。7. NULL なら 0（`NVL`）。丸めなし。B41B42B43U16B1D13D14B24U17U48D7D9B8B9 | 編集 | `plsql/prc_loan_month_end.sql:88-89`、`plsql/prc_mrt_obligor_migration.sql:70-77,82,91,97-98` |
| 6 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE（処理日。D01_010 の PRC_SET_PROC_DATE） → GET_PROC_DATE → v_proc_date → MRT_OBLIGOR_MIGRATION_M.INS_PROC_DATE` | 1. `D01_010`: 前回の処理日の翌営業日。2. `M02_060`: 動いた時点の処理日をそのまま入れる。`CDWH_MONTH_RPT` は 18:00、`CDWH_DAILY`（`D01_010` を含む）は 19:30 に始まるので、19:30 より前に動けば前の営業日、後なら第 3 運用日の日付になると考えられる【推測】 | 移送（`p_mode='SET'` のときは引数 `p_date` からの編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:70-73`、`plsql/prc_mrt_obligor_migration.sql:28,92`、`jobnet/CDWH_MONTH_RPT.txt:12`、`jobnet/CDWH_DAILY.txt:27-29` |
| 7 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | 6 と同じ | `… → v_proc_date → MRT_OBLIGOR_MIGRATION_M.UPD_PROC_DATE` | 6 と同じ | 移送（`p_mode='SET'` のときは引数 `p_date` からの編集） | `plsql/prc_mrt_obligor_migration.sql:28,93` |
| 8 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `SEQ_CTL_RUN_ID.NEXTVAL`（`START_RUN` の戻り値） | `SEQ_CTL_RUN_ID → START_RUN → v_run_id → MRT_OBLIGOR_MIGRATION_M.INS_RUN_ID` | そのまま。失敗すると NULL で登録が失敗する。D28 | システム値 | `plsql/pkg_ctl_common.sql:125,130,136-140`、`plsql/prc_mrt_obligor_migration.sql:27,94` |
| 9 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | `SYSTIMESTAMP → MRT_OBLIGOR_MIGRATION_M.UPD_TS` | そのまま | システム値 | `plsql/prc_mrt_obligor_migration.sql:95` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| `M01_010`（前月・当月の月末営業日） | 月末残高の行は、3.17 の `M01_010`-0〜6 のとおり D6D10B6B38 | 3.17 のとおり | `plsql/prc_loan_month_end.sql:37-43,48-49,104-116` |
| `M02_020`（前月・当月） | 外部表の行のうち、基準年月が対象月、顧客番号が数字 10 桁、区分が債務者区分マスタにある行だけを `STG_SIN_RATING` に入れる（前に `TRUNCATE`）。行の数は出力の行を決めず、区分の値だけを決める B1 | `BASE_YM = v_base_ym AND REGEXP_LIKE(…) AND EXISTS (MST_OBLIGOR_CLASS)` | `plsql/prc_stg_sin_rating_load.sql:31,35,54-58` |
| `M02_040`（前月・当月） | 対象月の月末残高にいる顧客ごとに 1 行（貸出の行 → 先の行）。月末残高に貸出の無い先は、自己査定結果があっても載らない B44 | `GROUP BY me.CUST_NO`、自己査定・前月とは外部結合 | `plsql/pkg_obligor_rating.sql:65-73,106-111` |
| `M02_060`-1 | 対象月の行を全部消す | `BASE_MONTH = v_base_month` | `plsql/prc_mrt_obligor_migration.sql:35-36` |
| `M02_060`-2 | 前月・当月の区分を顧客番号で完全外部結合する（どちらかにいる先が 1 行ずつ。前月だけの先は遷移先 `'99'`、当月だけの先は遷移元 `'00'`） | `c.cust_no = p.cust_no` | `plsql/prc_mrt_obligor_migration.sql:58-69,78-86` |
| `M02_060`-3 | 当月の顧客ごとの債権額と外部結合する（顧客ごとにまとめてあるので、行は増えない） | `lb.cust_no = pr.curr_cust_no` | `plsql/prc_mrt_obligor_migration.sql:70-77,97-98` |
| `M02_060`-4 | 前月・当月の区分の組でまとめる（先の行 → 組の行） | `GROUP BY from_cls, to_cls` | `plsql/prc_mrt_obligor_migration.sql:99-100` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D28、B41、B42、B43、B44、U16、B1、D13、D14、B24、U17、U48、D7、D9、B8、B9 ／ 関わる番号（行の有無）: B44、B1、B38、D6、D10、B6

### 3.20 MRT_INDUSTRY_EXPOSURE_M（業種別与信月次）

- **作るジョブとサブプログラム**: 3.17 と同じ流れの `M03_030` `PRC_MRT_INDUSTRY_EXPOSURE`。同じジョブネットのほかの 4 本とは同時に動く。読む月は 3.17 と同じで、月末営業日の夜の `PROC_MONTH` の `DWH_LOAN_MONTH_END`。根拠: `jobnet/CDWH_MONTH_END.txt:12,85-91`、`plsql/prc_mrt_industry_exposure.sql:27-29`
- **出力の単位と並び順**: 基準月・報告用業種区分・法人個人区分ごとに 1 行（主キー `ddl/05_mrt.sql:162`）。並び順は無い
- **レイアウト**: テーブル（`ddl/05_mrt.sql:151-163`）。対象月の行を `DELETE` してから登録する
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  F01[/"cif_customer.dat（CDWHR01）"/] --> S01[("STG_CIF_CUSTOMER")]
  S01 --> P0510["D05_010<br/>PKG_DWH_CUSTOMER.RUN"] --> CU[("DWH_CUSTOMER")]
  F04[/"ln_contract.dat（CDWHR04）"/] --> LC[("DWH_LOAN_CONTRACT（3.12）")]
  F05[/"ln_balance.dat（CDWHR05）"/] --> LB[("DWH_LOAN_BALANCE_DAILY（3.13）")]
  DD[("DWH_DELINQUENCY_DAILY（3.14）")] --> PM01
  LB --> PM01["M01_010<br/>PRC_LOAN_MONTH_END"]
  LC --> PM01
  CU --> PM01
  MP[("MST_PRODUCT")] --> PM01
  PM01 --> ME[("DWH_LOAN_MONTH_END")]
  CAL[("MST_CALENDAR")] --> P01["D01_010<br/>PRC_SET_PROC_DATE"] --> CTL[("CTL_PROC_DATE")]
  ME --> PM03["M03_030<br/>PRC_MRT_INDUSTRY_EXPOSURE"]
  MI[("MST_INDUSTRY")] --> PM03
  CTL --> PM03
  SYS(["SYSTIMESTAMP・SEQ_CTL_RUN_ID・定数 '999'"]) --> PM03
  PM03 --> OUT[("MRT_INDUSTRY_EXPOSURE_M")]
```

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日）、`MST_CALENDAR.MONTH_END_BIZ_FLG`（月末営業日フラグ（1:その月の最終営業日）） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_MONTH（月次処理の対象月（月初日）。D01_010） → GET_PROC_MONTH → v_base_month → MRT_INDUSTRY_EXPOSURE_M.BASE_MONTH` | 3.17 の 1 と同じ | 編集 | `plsql/prc_set_proc_date.sql:39-44,61-65,84-87`、`plsql/pkg_ctl_common.sql:86-89`、`plsql/prc_mrt_industry_exposure.sql:29,47,58` |
| 2 | `REPORT_INDUSTRY_CD` | 報告用業種区分 | `VARCHAR2(3)` | `MST_INDUSTRY.REPORT_INDUSTRY_CD`（報告用業種区分）。結合のキーは受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】）と、顧客番号をつなぐ `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）。当たらなければ定数 `c_other_ind_cd`（`'999'`） | `受信ファイル cif_customer.dat → STG_CIF_CUSTOMER.INDUSTRY_CD（業種コード） → DWH_CUSTOMER.INDUSTRY_CD（業種コード。D05_010。3.10） → DWH_LOAN_MONTH_END.INDUSTRY_CD（業種コード。M01_010） → MST_INDUSTRY.INDUSTRY_CD（業種コード）で引く → MST_INDUSTRY.REPORT_INDUSTRY_CD（報告用業種区分） → MRT_INDUSTRY_EXPOSURE_M.REPORT_INDUSTRY_CD` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/cif_customer.ctl` が渡されていない）。2. 3.10（DWH_CUSTOMER）の `INDUSTRY_CD` の行のとおり（現在の行は `CURRENT_FLG = '1'`）。3. `M01_010`: 契約の顧客番号（3.12。数値）を `LPAD(TO_CHAR(…), 10, '0')` で 10 桁にし、顧客の現在の行と外部結合して業種コードを入れる。現在の行が無ければ NULL。4. `M03_030`: 業種コードで業種コードマスタを外部結合し、当たればその報告用業種区分（移送）、業種コードが NULL か当たらなければ `'999'`（`NVL`。固定値）。5. まとめるキー。U13D9U40 | 移送 / 固定値 | `plsql/prc_loan_month_end.sql:87,109-111`、`plsql/prc_mrt_industry_exposure.sql:19,48,59,69-70,72` |
| 3 | `CORP_INDIV_KBN` | 法人個人区分 | `VARCHAR2(1)` | `MST_PRODUCT.CORP_INDIV_KBN`（法人個人区分（1:法人 2:個人）） | `MST_PRODUCT.CORP_INDIV_KBN → DWH_LOAN_MONTH_END.CORP_INDIV_KBN（法人個人区分。M01_010） → MRT_INDUSTRY_EXPOSURE_M.CORP_INDIV_KBN` | 1. `M01_010`: 契約の融資商品コード（3.12）で融資商品マスタを内部結合し、そのまま入れる。2. `M03_030`: まとめるキー | 移送 | `plsql/prc_loan_month_end.sql:86,107-108`、`plsql/prc_mrt_industry_exposure.sql:49,60,73` |
| 4 | `CUST_CNT` | 先数 | `NUMBER(9)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | `受信ファイル ln_contract.dat → STG_LN_CONTRACT.CUST_NO（顧客番号） → DWH_LOAN_CONTRACT.CUST_NO（顧客番号。NUMBER(10)。3.12） → DWH_LOAN_MONTH_END.CUST_NO（顧客番号。M01_010） → MRT_INDUSTRY_EXPOSURE_M.CUST_CNT` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）。2. 3.12 の `CUST_NO` の行のとおり（暗黙に数値へ変わる）。3. `M01_010`: `LPAD(TO_CHAR(…), 10, '0')`。4. `M03_030`: まとまりの中の、異なる顧客番号の数（`COUNT(DISTINCT)`）。D9U13U40 | 編集 | `plsql/prc_loan_month_end.sql:83`、`plsql/prc_mrt_industry_exposure.sql:50,61` |
| 5 | `LOAN_CNT` | 件数 | `NUMBER(9)` | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の行（位置【不明】） | `受信ファイル ln_balance.dat → STG_LN_BALANCE → DWH_LOAN_BALANCE_DAILY の行（3.13） → DWH_LOAN_MONTH_END の行（M01_010） → MRT_INDUSTRY_EXPOSURE_M.LOAN_CNT` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl` が渡されていない）。2. `M01_010` の行の絞り込み（下の表）。3. `M03_030`: まとまりの行数（`COUNT(*)`）。U13U40 | 編集 | `plsql/prc_loan_month_end.sql:104-116`、`plsql/prc_mrt_industry_exposure.sql:51,62` |
| 6 | `PRINCIPAL_BAL` | 元金残高（円） | `NUMBER(15)` | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】） | `受信ファイル ln_balance.dat → STG_LN_BALANCE.PRINCIPAL_BAL（元金残高（円）） → DWH_LOAN_BALANCE_WK → DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL（3.13） → DWH_LOAN_MONTH_END.PRINCIPAL_BAL（元金残高（円）。M01_010） → MRT_INDUSTRY_EXPOSURE_M.PRINCIPAL_BAL` | 1. 取り込み: 【不明】（同上）。2. 3.13 の `PRINCIPAL_BAL` の行のとおり（`TO_NUMBER` → `NVL(…, 0)`）。3. `M01_010`: そのまま。4. `M03_030`: まとまりの合計（`SUM`。丸めなし）。U13U40 | 編集 | `plsql/prc_loan_month_end.sql:88,115`、`plsql/prc_mrt_industry_exposure.sql:52,63` |
| 7 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE（処理日。D01_010 の PRC_SET_PROC_DATE） → GET_PROC_DATE → v_proc_date → MRT_INDUSTRY_EXPOSURE_M.INS_PROC_DATE` | 3.17 の 9 と同じ（月末営業日） | 移送（`p_mode='SET'` のときは引数 `p_date` からの編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:70-73`、`plsql/prc_mrt_industry_exposure.sql:28,53,64` |
| 8 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | 7 と同じ | `… → v_proc_date → MRT_INDUSTRY_EXPOSURE_M.UPD_PROC_DATE` | 7 と同じ | 移送（`p_mode='SET'` のときは引数 `p_date` からの編集） | `plsql/prc_mrt_industry_exposure.sql:28,54,65` |
| 9 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `SEQ_CTL_RUN_ID.NEXTVAL`（`START_RUN` の戻り値） | `SEQ_CTL_RUN_ID → START_RUN → v_run_id → MRT_INDUSTRY_EXPOSURE_M.INS_RUN_ID` | そのまま。失敗すると NULL で登録が失敗する。D28 | システム値 | `plsql/pkg_ctl_common.sql:125,130,136-140`、`plsql/prc_mrt_industry_exposure.sql:27,55,66` |
| 10 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | `SYSTIMESTAMP → MRT_INDUSTRY_EXPOSURE_M.UPD_TS` | そのまま | システム値 | `plsql/prc_mrt_industry_exposure.sql:56,67` |

（4〜6 の U13U40 は、どの報告用業種区分の行に数えるかに関わるので付けた。）

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 前段（`D06_020`） | 当日の貸出残高日次は 3.13 の行の絞り込みのとおり D10B6 | 3.13 のとおり | — |
| `M01_010`-0〜6 | 3.17 の `M01_010`-0〜6 と同じ D6B38 | 3.17 のとおり | `plsql/prc_loan_month_end.sql:37-43,48-49,104-116` |
| `M03_030`-1 | 対象月の行を全部消す | `BASE_MONTH = v_base_month` | `plsql/prc_mrt_industry_exposure.sql:34-35` |
| `M03_030`-2 | 対象月の月末残高だけを読む。0 行でも止まらない B46 | `me.BASE_MONTH = v_base_month` | `plsql/prc_mrt_industry_exposure.sql:71` |
| `M03_030`-3 | 業種コードマスタと外部結合する（業種コードはマスタの主キーと考えられ、行は増えない【推測】） | `mi.INDUSTRY_CD = me.INDUSTRY_CD` | `plsql/prc_mrt_industry_exposure.sql:69-70` |
| `M03_030`-4 | 報告用業種区分（無ければ `'999'`）・法人個人区分でまとめる（貸出の行 → まとまりの行） | `GROUP BY NVL(mi.REPORT_INDUSTRY_CD, '999'), me.CORP_INDIV_KBN` | `plsql/prc_mrt_industry_exposure.sql:72-73` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D28、U40、U13、D9 ／ 関わる番号（行の有無）: B46、B38、D6、D10、B6

### 3.21 MRT_LARGE_EXPOSURE_M（大口与信月次）

- **作るジョブとサブプログラム**: 3.17 と同じ流れの `M03_040` `PRC_MRT_LARGE_EXPOSURE`。同じジョブネットのほかの 4 本とは同時に動く。読む月は 3.17 と同じで、月末営業日の夜の `PROC_MONTH`。読むのは、その月の `DWH_LOAN_MONTH_END`（`M01_010`）と `DWH_COLLATERAL_ALLOC`（`M01_020`。`ar=` で `M01_010` の後、`JN_M03` の前に動く）のパーティション。根拠: `jobnet/CDWH_MONTH_END.txt:12,21,36-42,98-104`、`plsql/prc_mrt_large_exposure.sql:29-31`、`plsql/prc_collateral_alloc.sql:32-33`
- **出力の単位と並び順**: 基準月・グループコードごとに 1 行（主キー `ddl/05_mrt.sql:188`）。並び順は無い
- **レイアウト**: テーブル（`ddl/05_mrt.sql:176-189`）。対象月の行を `DELETE` してから登録する
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  F03[/"cif_group.dat（CDWHR03）"/] --> S03[("STG_CIF_GROUP")]
  S03 --> P0530["D05_030<br/>PRC_DWH_CREDIT_GROUP"] --> CG[("DWH_CREDIT_GROUP")]
  F08[/"ln_collateral.dat（CDWHR08）"/] --> S08[("STG_LN_COLLATERAL")]
  S08 --> P0650["D06_050<br/>PRC_DWH_COLLATERAL"] --> CO[("DWH_COLLATERAL")]
  F09[/"ln_guarantee.dat（CDWHR09）"/] --> S09[("STG_LN_GUARANTEE")]
  S09 --> P0660["D06_060<br/>PRC_DWH_GUARANTEE"] --> GU[("DWH_GUARANTEE")]
  F04[/"ln_contract.dat（CDWHR04）"/] --> LC[("DWH_LOAN_CONTRACT（3.12）")]
  F05[/"ln_balance.dat（CDWHR05）"/] --> LB[("DWH_LOAN_BALANCE_DAILY（3.13）")]
  LB --> PM01["M01_010<br/>PRC_LOAN_MONTH_END"]
  LC --> PM01
  PM01 --> ME[("DWH_LOAN_MONTH_END")]
  ME --> PM0120["M01_020<br/>PRC_COLLATERAL_ALLOC"]
  CO --> PM0120
  GU --> PM0120
  MCT[("MST_COLLATERAL_TYPE")] --> PM0120
  PM0120 --> CA[("DWH_COLLATERAL_ALLOC")]
  CAL[("MST_CALENDAR")] --> P01["D01_010<br/>PRC_SET_PROC_DATE"] --> CTL[("CTL_PROC_DATE")]
  ME --> PM03["M03_040<br/>PRC_MRT_LARGE_EXPOSURE"]
  CA --> PM03
  CG --> PM03
  PRM[("CTL_PARAM（REPORT／CAPITAL_AMT）")] --> PM03
  CTL --> PM03
  SYS(["SYSTIMESTAMP・SEQ_CTL_RUN_ID"]) --> PM03
  PM03 --> OUT[("MRT_LARGE_EXPOSURE_M")]
```

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日）、`MST_CALENDAR.MONTH_END_BIZ_FLG`（月末営業日フラグ（1:その月の最終営業日）） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_MONTH（月次処理の対象月（月初日）。D01_010） → GET_PROC_MONTH → v_base_month → MRT_LARGE_EXPOSURE_M.BASE_MONTH` | 3.17 の 1 と同じ | 編集 | `plsql/prc_set_proc_date.sql:39-44,61-65,84-87`、`plsql/pkg_ctl_common.sql:86-89`、`plsql/prc_mrt_large_exposure.sql:31,52,87` |
| 2 | `GROUP_CD` | グループコード | `VARCHAR2(8)` | 受信ファイル `cif_group.dat`（HULFT `CDWHR03`、顧客管理）の項目（位置【不明】） | `受信ファイル cif_group.dat → STG_CIF_GROUP.GROUP_CD（グループコード） → DWH_CREDIT_GROUP.GROUP_CD（グループコード。D05_030 の PRC_DWH_CREDIT_GROUP） → MRT_LARGE_EXPOSURE_M.GROUP_CD` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/cif_group.ctl` が渡されていない）。2. `D05_030`: 当日分（`PROC_DATE = 処理日`）を `MERGE` する。キーは グループコード・顧客番号・有効開始日（`TO_DATE(EFF_FROM_YMD, 'YYYYMMDD')`）で、グループコードはそのまま入る。受信に無くなった行は消さない。3. `M03_040`: 対象月の月末残高と顧客番号だけで結合し、まとめるキーにする。B3B4D24B50 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_dwh_credit_group.sql:39-40,44,46-59`、`plsql/prc_mrt_large_exposure.sql:53,75,80-81,85,88` |
| 3 | `CUST_CNT` | 構成先数 | `NUMBER(5)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）。グループへの割り当ては `cif_group.dat`（HULFT `CDWHR03`、顧客管理）の項目（位置【不明】） | `受信ファイル ln_contract.dat → STG_LN_CONTRACT.CUST_NO（顧客番号） → DWH_LOAN_CONTRACT.CUST_NO（顧客番号。NUMBER(10)。3.12） → DWH_LOAN_MONTH_END.CUST_NO（顧客番号。M01_010） → MRT_LARGE_EXPOSURE_M.CUST_CNT`。結合の相手: `受信ファイル cif_group.dat → STG_CIF_GROUP.CUST_NO（顧客番号） → DWH_CREDIT_GROUP.CUST_NO（顧客番号。D05_030）` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl`・`cif_group.ctl` が渡されていない）。2. 3.12 の `CUST_NO` の行のとおり（暗黙に数値へ変わる）。3. `M01_010`: `LPAD(TO_CHAR(…), 10, '0')`。4. `D05_030`: グループの顧客番号はそのまま入る。5. `M03_040`: 月末残高の顧客番号と与信グループの顧客番号を、そのまま等しいかで結合する（有効期間は見ない）。6. グループの中の、異なる顧客番号の数（`COUNT(DISTINCT m.CUST_NO)`）。貸出の無い構成先は数えない。D9B3D24B50 | 編集 | `plsql/prc_loan_month_end.sql:83`、`plsql/prc_dwh_credit_group.sql:46,53-59`、`plsql/prc_mrt_large_exposure.sql:54,76,80-81,89` |
| 4 | `LOAN_BAL` | 貸出残高（円） | `NUMBER(15)` | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）。グループへの割り当ては 3 と同じ | `受信ファイル ln_balance.dat → STG_LN_BALANCE.PRINCIPAL_BAL（元金残高（円））・ACCRUED_INT（未収利息（円）） → DWH_LOAN_BALANCE_WK → DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL・ACCRUED_INT（3.13） → DWH_LOAN_MONTH_END.PRINCIPAL_BAL（元金残高（円））・ACCRUED_INT（未収利息（円）。M01_010） → MRT_LARGE_EXPOSURE_M.LOAN_BAL` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl` が渡されていない）。2. 3.13 の `PRINCIPAL_BAL`・`ACCRUED_INT` の行のとおり（それぞれ `TO_NUMBER` → `NVL(…, 0)`）。3. `M01_010`: そのまま。4. `M03_040`: 行ごとに 元金残高 + 未収利息。5. 3 の 5 の結合で行が重なると（同じグループ・同じ顧客の履歴が 2 行以上）、重なった数だけ足す。6. グループで合計（`SUM`。丸めなし）。D9B3B4D24B50 | 編集 | `plsql/prc_loan_month_end.sql:88-89`、`plsql/prc_mrt_large_exposure.sql:55,77,79-81,85,90` |
| 5 | `GUARANTEE_BAL` | 保証会社保証額（円） | `NUMBER(15)` | 受信ファイル `ln_guarantee.dat`（HULFT `CDWHR09`、融資システム）・`ln_collateral.dat`（HULFT `CDWHR08`、融資システム）・`ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）、`MST_COLLATERAL_TYPE.HAIRCUT_RATE`（掛目）・`PRIORITY`（保全充当順位）、対象月の末日を決める `MST_CALENDAR`（`PROC_MONTH`）。グループへの割り当ては 3 と同じ | 保証: `受信ファイル ln_guarantee.dat → STG_LN_GUARANTEE.GUARANTEE_AMT（保証金額（円））・GUARANTOR_KBN（保証人区分（1:保証会社 2:個人 3:法人））・EFF_FROM_YMD（保証開始日（YYYYMMDD））・EFF_TO_YMD（保証終了日（YYYYMMDD））・GUARANTEE_NO（保証番号） → DWH_GUARANTEE.GUARANTEE_AMT（保証金額（円））・GUARANTOR_KBN・EFF_FROM（保証開始日）・EFF_TO（保証終了日）（D06_060 の PRC_DWH_GUARANTEE） → DWH_COLLATERAL_ALLOC.ALLOC_AMT（充当額（円）。ALLOC_KBN（充当区分（1:担保 2:保証））= '2'。M01_020 の PRC_COLLATERAL_ALLOC） → MRT_LARGE_EXPOSURE_M.GUARANTEE_BAL`。担保（残りの額に効く）: `受信ファイル ln_collateral.dat → STG_LN_COLLATERAL.APPRAISAL_AMT（評価額（円））・SENIOR_CLAIM_AMT（先順位債権額（円））・COLLATERAL_TYPE_CD（担保種類コード）・COLLATERAL_NO（担保番号） → DWH_COLLATERAL.APPRAISAL_AMT・SENIOR_CLAIM_AMT・COLLATERAL_TYPE_CD（D06_050 の PRC_DWH_COLLATERAL） → M01_020 の担保の充当額`。債権額: `受信ファイル ln_balance.dat → … → DWH_LOAN_MONTH_END.PRINCIPAL_BAL・ACCRUED_INT → M01_020 の債権額` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_guarantee.ctl`・`ln_collateral.ctl`・`ln_balance.ctl` が渡されていない）。2. `D06_060`: 当日分が 0 行なら -20133 で止まる。当日分を `MERGE` し、保証金額は `TO_NUMBER`、保証開始日・終了日は `TO_DATE(…, 'YYYYMMDD')`、保証人区分はそのまま入れる。当日分に無い保証は消す。3. `D06_050`: 当日分が 0 行なら -20132 で止まる。当日分を `MERGE` し、評価額・先順位債権額は `TO_NUMBER`、担保種類コード・貸出番号はそのまま入れる。当日分に無い担保は消す。4. `M01_020`（対象月 = `PROC_MONTH`）: 貸出ごとの債権額 = 月末残高の 元金残高 + 未収利息（3.13 → `M01_010` のとおり）。5. 担保ごとの処分可能見込額 = `FLOOR(GREATEST(NVL(評価額, 0) × 掛目 − NVL(先順位債権額, 0), 0))`。掛目を掛けて先順位債権額を引き、0 未満は 0、円未満を切り捨てる。担保種類マスタに無い担保は落ちる（内部結合）。6. 充当順位（`PRIORITY`）・担保番号の順に累計し、担保の充当額 = `LEAST(処分可能見込額, GREATEST(債権額 − (累計 − 処分可能見込額), 0))`。これを貸出ごとに合計する。7. 残り = 債権額 − `NVL(担保の充当額の合計, 0)`。8. 保証人区分が `'1'`（保証会社）で、`NVL(保証開始日, 0001-01-01) ≦ LAST_DAY(対象月) ≦ NVL(保証終了日, 9999-12-31)` の保証を、保証番号の順に `NVL(保証金額, 0)` で累計する。9. 保証の充当額 = `LEAST(保証金額, GREATEST(残り − (累計 − 保証金額), 0))`。0 の行は登録しない（`ALLOC_KBN = '2'`）。10. `M03_040`: 対象月で充当区分が `'2'` の充当額を、貸出ごとに合計（`SUM`）。11. 月末残高の貸出に `LOAN_NO` で外部結合し、無ければ 0（`NVL`）。12. 3 の 5 の結合の行を、グループで合計（`SUM`。行が重なると重ねて足す）。丸めは 5 の切り捨てだけ。B37U30U15D9B3B4D24B50 | 編集 | `plsql/prc_dwh_guarantee.sql:33-39,43-77,47,50,52-53,82-86`、`plsql/prc_dwh_collateral.sql:32-38,42-76,45,47-48,51,81-85`、`plsql/prc_collateral_alloc.sql:32-33,65-161`、`plsql/prc_mrt_large_exposure.sql:56,64-72,78,82-83,91` |
| 6 | `EXPOSURE_AMT` | 与信額（円） | `NUMBER(15)` | 4・5 の入口 | `4 の値・5 の値 → MRT_LARGE_EXPOSURE_M.EXPOSURE_AMT` | 1. 4 の 1〜6 と 5 の 1〜12 のとおり。2. `M03_040`: 4 − 5（丸めなし）。B37U30U15D9B3B4D24B50 | 編集 | `plsql/prc_mrt_large_exposure.sql:57,92` |
| 7 | `CAPITAL_RATIO` | 自己資本に対する比率（%） | `NUMBER(7,4)` | 4・5 の入口、`CTL_PARAM.PARAM_VALUE`（値）（`PARAM_GROUP = 'REPORT'`、`PARAM_KEY = 'CAPITAL_AMT'`。初期値 `'180000000000'`） | `4 の値・5 の値、CTL_PARAM.PARAM_VALUE → GET_PARAM('REPORT', 'CAPITAL_AMT') → v_capital_amt → MRT_LARGE_EXPOSURE_M.CAPITAL_RATIO` | 1. 4・5 は 6 の 1 のとおり。2. `M03_040`: 自己資本額の文字列を数にする（書式なしの `TO_NUMBER`）。3. (4 − 5) ÷ 自己資本額 × 100。4. 小数点以下 4 桁で四捨五入（`ROUND(…, 4)`）。自己資本額が NULL なら結果が NULL になり `NOT NULL` の違反で失敗し、0 なら 0 で割るエラーになる。U41B37U30U15D9B3B4D24B50 | 編集 | `plsql/00_param.sql:21`、`plsql/pkg_ctl_common.sql:105-109`、`plsql/prc_mrt_large_exposure.sql:34,58,93` |
| 8 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE（処理日。D01_010 の PRC_SET_PROC_DATE） → GET_PROC_DATE → v_proc_date → MRT_LARGE_EXPOSURE_M.INS_PROC_DATE` | 3.17 の 9 と同じ（月末営業日） | 移送（`p_mode='SET'` のときは引数 `p_date` からの編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:70-73`、`plsql/prc_mrt_large_exposure.sql:30,59,94` |
| 9 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | 8 と同じ | `… → v_proc_date → MRT_LARGE_EXPOSURE_M.UPD_PROC_DATE` | 8 と同じ | 移送（`p_mode='SET'` のときは引数 `p_date` からの編集） | `plsql/prc_mrt_large_exposure.sql:30,60,95` |
| 10 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `SEQ_CTL_RUN_ID.NEXTVAL`（`START_RUN` の戻り値） | `SEQ_CTL_RUN_ID → START_RUN → v_run_id → MRT_LARGE_EXPOSURE_M.INS_RUN_ID` | そのまま。失敗すると NULL で登録が失敗する。D28 | システム値 | `plsql/pkg_ctl_common.sql:125,130,136-140`、`plsql/prc_mrt_large_exposure.sql:29,61,96` |
| 11 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | `SYSTIMESTAMP → MRT_LARGE_EXPOSURE_M.UPD_TS` | そのまま | システム値 | `plsql/prc_mrt_large_exposure.sql:62,97` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 前段（`D05_030`） | 与信グループは当日分を `MERGE` するだけで、受信に無くなった行を消さない（有効終了日も変えない）。有効開始日が変わると別の行になる B3B4 | キー: グループコード・顧客番号・有効開始日 | `plsql/prc_dwh_credit_group.sql:44,46-59` |
| 前段（`D06_020`） | 当日の貸出残高日次は 3.13 の行の絞り込みのとおり D10B6 | 3.13 のとおり | — |
| `M01_010`-0〜6 | 3.17 の `M01_010`-0〜6 と同じ D6B38 | 3.17 のとおり | `plsql/prc_loan_month_end.sql:37-43,48-49,104-116` |
| `M01_020` | 保全配分の行（出力の行は決めず、5 の値だけを決める）。担保は担保種類マスタとの内部結合、保証は保証会社・有効期間で絞り、充当額 0 の行は登録しない | 5 の 5〜9 のとおり | `plsql/prc_collateral_alloc.sql:81-84,127-131,161` |
| `M03_040`-1 | 対象月の行を全部消す | `BASE_MONTH = v_base_month` | `plsql/prc_mrt_large_exposure.sql:39-40` |
| `M03_040`-2 | 対象月の月末残高と与信グループを、顧客番号だけで内部結合する。グループに属さない顧客の貸出は落ちる。同じ顧客の履歴が複数行あると貸出の行が増え、複数のグループに属す顧客は、それぞれのグループに入る。対象月が 0 行でも止まらない D24B46B50B3B4D9 | `g.CUST_NO = m.CUST_NO`、`m.BASE_MONTH = v_base_month` | `plsql/prc_mrt_large_exposure.sql:79-81,84` |
| `M03_040`-3 | 貸出ごとの保証の充当額と外部結合する（貸出ごとにまとめてあるので、行は増えない） | `gr.loan_no = m.LOAN_NO` | `plsql/prc_mrt_large_exposure.sql:64-72,82-83` |
| `M03_040`-4 | グループコードでまとめる（貸出の行 → グループの行）。自己資本比のしきい値での絞り込みは無い B50 | `GROUP BY g.GROUP_CD` | `plsql/prc_mrt_large_exposure.sql:85,98` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D24、D28、B50、U41、B37、U30、D9、U15、B3、B4 ／ 関わる番号（行の有無）: D24、B46、B50、B38、B3、B4、D6、D9、D10、B6、D35

### 3.22 MRT_BRANCH_KPI_M（店別KPI月次）

- **作るジョブとサブプログラム**: 3.17 と同じ流れの `M03_050` `PRC_MRT_BRANCH_KPI`。同じジョブネットのほかの 4 本とは同時に動く。読む月は 3.17 と同じで、月末営業日の夜の `PROC_MONTH`。読むのは、その月の `DWH_LOAN_MONTH_END` と、最新の状態の `DWH_LOAN_CONTRACT`、それに `DWH_DEPOSIT_BALANCE` のうち対象月でいちばん遅い基準日（ふつうは同じ夜の `D07_010` が入れた月末営業日）の行。根拠: `jobnet/CDWH_MONTH_END.txt:12,111-117`、`plsql/prc_mrt_branch_kpi.sql:28-31,40-44`
- **出力の単位と並び順**: 基準月・店番ごとに 1 行（主キー `ddl/05_mrt.sql:216`）。並び順は無い
- **レイアウト**: テーブル（`ddl/05_mrt.sql:203-217`）。対象月の行を `DELETE` してから登録する
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  F04[/"ln_contract.dat（CDWHR04）"/] --> S04[("STG_LN_CONTRACT")]
  S04 --> P0610["D06_010<br/>PKG_DWH_LOAN_CONTRACT.RUN"] --> LC[("DWH_LOAN_CONTRACT")]
  F05[/"ln_balance.dat（CDWHR05）"/] --> LB[("DWH_LOAN_BALANCE_DAILY（3.13）")]
  DD[("DWH_DELINQUENCY_DAILY（3.14）")] --> PM01
  F10[/"acc_balance.dat（CDWHR10）"/] --> S10[("STG_ACC_BALANCE")]
  S10 --> P0710["D07_010<br/>PRC_DWH_DEPOSIT_BALANCE"] --> DB[("DWH_DEPOSIT_BALANCE")]
  LB --> PM01["M01_010<br/>PRC_LOAN_MONTH_END"]
  LC --> PM01
  PM01 --> ME[("DWH_LOAN_MONTH_END")]
  CAL[("MST_CALENDAR")] --> P01["D01_010<br/>PRC_SET_PROC_DATE"] --> CTL[("CTL_PROC_DATE")]
  ME --> PM03["M03_050<br/>PRC_MRT_BRANCH_KPI"]
  LC --> PM03
  DB --> PM03
  CTL --> PM03
  SYS(["SYSTIMESTAMP・SEQ_CTL_RUN_ID"]) --> PM03
  PM03 --> OUT[("MRT_BRANCH_KPI_M")]
```

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日）、`MST_CALENDAR.MONTH_END_BIZ_FLG`（月末営業日フラグ（1:その月の最終営業日）） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_MONTH（月次処理の対象月（月初日）。D01_010） → GET_PROC_MONTH → v_base_month → MRT_BRANCH_KPI_M.BASE_MONTH` | 3.17 の 1 と同じ | 編集 | `plsql/prc_set_proc_date.sql:39-44,61-65,84-87`、`plsql/pkg_ctl_common.sql:86-89`、`plsql/prc_mrt_branch_kpi.sql:30,56,109` |
| 2 | `BRANCH_CD` | 店番 | `VARCHAR2(4)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）、無ければ受信ファイル `acc_balance.dat`（HULFT `CDWHR10`、勘定系）の項目（位置【不明】） | 貸出: `受信ファイル ln_contract.dat → STG_LN_CONTRACT.BRANCH_CD（取扱店番） → DWH_LOAN_CONTRACT.BRANCH_CD（取扱店番。3.12） → DWH_LOAN_MONTH_END.BRANCH_CD（取扱店番。M01_010） → MRT_BRANCH_KPI_M.BRANCH_CD`。新規実行: `… → DWH_LOAN_CONTRACT.BRANCH_CD（M03_050 が直接読む） → MRT_BRANCH_KPI_M.BRANCH_CD`。預金: `受信ファイル acc_balance.dat → STG_ACC_BALANCE.BRANCH_CD（店番） → DWH_DEPOSIT_BALANCE.BRANCH_CD（店番。D07_010） → MRT_BRANCH_KPI_M.BRANCH_CD` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl`・`acc_balance.ctl` が渡されていない）。2. 3.12 の `BRANCH_CD` の行のとおり。預金は `D07_010` でそのまま入る。3. `M01_010`: そのまま。4. `M03_050`: 貸出・新規実行・預金のそれぞれで、まとめるキーにする。5. 店番で完全外部結合し、`COALESCE(貸出, 新規実行, 預金)` で最初に値のあるもの | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_loan_month_end.sql:84`、`plsql/prc_dwh_deposit_balance.sql:46`、`plsql/prc_mrt_branch_kpi.sql:57,71,77,81,86,90,94,97,103-107,110` |
| 3 | `LOAN_CNT` | 貸出件数 | `NUMBER(9)` | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の行（位置【不明】） | `受信ファイル ln_balance.dat → STG_LN_BALANCE → DWH_LOAN_BALANCE_DAILY の行（3.13） → DWH_LOAN_MONTH_END の行（M01_010） → MRT_BRANCH_KPI_M.LOAN_CNT` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl` が渡されていない）。2. `M01_010` の行の絞り込み（下の表）。3. `M03_050`: 対象月の行を店ごとに数える（`COUNT(*)`）。4. 無ければ 0（`NVL`） | 編集 | `plsql/prc_loan_month_end.sql:104-116`、`plsql/prc_mrt_branch_kpi.sql:58,72,75-77,98,111` |
| 4 | `LOAN_BAL` | 貸出残高（円） | `NUMBER(15)` | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】） | `受信ファイル ln_balance.dat → STG_LN_BALANCE.PRINCIPAL_BAL（元金残高（円）） → DWH_LOAN_BALANCE_WK → DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL（3.13） → DWH_LOAN_MONTH_END.PRINCIPAL_BAL（元金残高（円）。M01_010） → MRT_BRANCH_KPI_M.LOAN_BAL` | 1. 取り込み: 【不明】（同上）。2. 3.13 の `PRINCIPAL_BAL` の行のとおり（`TO_NUMBER` → `NVL(…, 0)`）。3. `M01_010`: そのまま。4. `M03_050`: 店ごとの合計（`SUM`。丸めなし。未収利息は入らない）。5. 無ければ 0（`NVL`） | 編集 | `plsql/prc_loan_month_end.sql:88,115`、`plsql/prc_mrt_branch_kpi.sql:59,73,99,112` |
| 5 | `DELINQ_CNT` | 延滞件数 | `NUMBER(9)` | 3.17 の 4 と同じ入口（延滞区分） | `… → DWH_DELINQUENCY_DAILY.DELINQ_CLASS（延滞区分。3.14） → DWH_LOAN_MONTH_END.DELINQ_CLASS（延滞区分。M01_010） → MRT_BRANCH_KPI_M.DELINQ_CNT`（3.17 の 4 の (a) の道すじ） | 1. 3.17 の 4 の 1〜3 (a) のとおり（延滞状況日次に行の無い貸出は `'0'`）。2. `M03_050`: 延滞区分が `'0'` でない行を店ごとに数える（`SUM(CASE … 1 ELSE 0)`）。3. 無ければ 0（`NVL`）。D14B24U17D7B8B9 | 編集 | `plsql/prc_loan_month_end.sql:91,112-114`、`plsql/prc_mrt_branch_kpi.sql:60,74,100,113` |
| 6 | `DELINQ_RATE` | 延滞率（%、件数ベース） | `NUMBER(7,4)` | 3・5 の入口 | `3 の値・5 の値 → MRT_BRANCH_KPI_M.DELINQ_RATE` | 1. 3・5 のとおり。2. `M03_050`: 3 が 0 なら NULL（`NULLIF`）。3. 5 ÷ 2 の値 × 100。4. 小数点以下 4 桁で四捨五入（`ROUND(…, 4)`）。5. NULL なら 0（`NVL`）。D14B24U17D7B8B9 | 編集 | `plsql/prc_mrt_branch_kpi.sql:61,114` |
| 7 | `NEW_LOAN_AMT` | 当月新規実行額（円） | `NUMBER(15)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）、対象月の `MST_CALENDAR`（`PROC_MONTH`） | `受信ファイル ln_contract.dat → STG_LN_CONTRACT.CONTRACT_YMD（契約日（YYYYMMDD））・CONTRACT_AMT（契約金額（円）） → DWH_LOAN_CONTRACT.CONTRACT_DATE（契約日）・CONTRACT_AMT（契約金額（円）。3.12） → MRT_BRANCH_KPI_M.NEW_LOAN_AMT` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）。2. 3.12 の `CONTRACT_DATE`（`TO_DATE(…, 'YYYYMMDD')`）・`CONTRACT_AMT`（書式なしの `TO_NUMBER`）の行のとおり。3. `M03_050`: 最新の状態の契約のうち、契約日が `v_base_month` 以上 `ADD_MONTHS(v_base_month, 1)` 未満のものを、契約の店番ごとに合計する（`SUM`。契約状態では絞らず、契約金額が NULL の契約は入らない）。4. 無ければ 0（`NVL`）。丸めなし。B49B7 | 編集 | `plsql/prc_mrt_branch_kpi.sql:31,62,79-87,101,115` |
| 8 | `DEPOSIT_BAL` | 預金残高（円） | `NUMBER(15)` | 受信ファイル `acc_balance.dat`（HULFT `CDWHR10`、勘定系）の項目（位置【不明】）、処理日の `MST_CALENDAR.NEXT_BIZ_DATE` | `受信ファイル acc_balance.dat → STG_ACC_BALANCE.BALANCE（残高（円））・CLOSE_YMD（解約日（YYYYMMDD）） → DWH_DEPOSIT_BALANCE.BALANCE（残高（円）。D07_010 の PRC_DWH_DEPOSIT_BALANCE） → MRT_BRANCH_KPI_M.DEPOSIT_BAL` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/acc_balance.ctl` が渡されていない）。2. `D07_010`: 当日分（`PROC_DATE = 処理日`）で解約日が NULL の口座だけを、基準日 = 処理日として入れる。残高は `NVL(TO_NUMBER(BALANCE), 0)`。3. `M03_050`: 対象月（`v_base_month` 以上 `ADD_MONTHS(v_base_month, 1)` 未満）の預金残高のうち、いちばん遅い基準日（`MAX(BASE_DATE)`）を求める。4. その日の行を店番ごとに合計（`SUM`）。5. 店番で突き合わせ（完全外部結合）、無ければ 0（`NVL`）。丸めなし。B14B15B17U10B51（B74） | 編集 | `plsql/prc_dwh_deposit_balance.sql:35-36,44,49,56-57`、`plsql/prc_mrt_branch_kpi.sql:31,40-44,63,88-95,102,106-107,116` |
| 9 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE（処理日。D01_010 の PRC_SET_PROC_DATE） → GET_PROC_DATE → v_proc_date → MRT_BRANCH_KPI_M.INS_PROC_DATE` | 3.17 の 9 と同じ（月末営業日） | 移送（`p_mode='SET'` のときは引数 `p_date` からの編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:70-73`、`plsql/prc_mrt_branch_kpi.sql:29,64,117` |
| 10 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | 9 と同じ | `… → v_proc_date → MRT_BRANCH_KPI_M.UPD_PROC_DATE` | 9 と同じ | 移送（`p_mode='SET'` のときは引数 `p_date` からの編集） | `plsql/prc_mrt_branch_kpi.sql:29,65,118` |
| 11 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `SEQ_CTL_RUN_ID.NEXTVAL`（`START_RUN` の戻り値） | `SEQ_CTL_RUN_ID → START_RUN → v_run_id → MRT_BRANCH_KPI_M.INS_RUN_ID` | そのまま。失敗すると NULL で登録が失敗する。D28 | システム値 | `plsql/pkg_ctl_common.sql:125,130,136-140`、`plsql/prc_mrt_branch_kpi.sql:28,66,119` |
| 12 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | `SYSTIMESTAMP → MRT_BRANCH_KPI_M.UPD_TS` | そのまま | システム値 | `plsql/prc_mrt_branch_kpi.sql:67,120` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 前段（`D06_020`） | 当日の貸出残高日次は 3.13 の行の絞り込みのとおり D10B6 | 3.13 のとおり | — |
| 前段（`D07_010`） | 預金残高日次は、当日分で解約日が NULL の口座だけ（当日のパーティションを空にしてから入れる）B15U10 | `PROC_DATE = v_proc_date AND CLOSE_YMD IS NULL` | `plsql/prc_dwh_deposit_balance.sql:35-36,56-57` |
| `M01_010`-0〜6 | 3.17 の `M01_010`-0〜6 と同じ D6B38 | 3.17 のとおり | `plsql/prc_loan_month_end.sql:37-43,48-49,104-116` |
| `M03_050`-1 | 対象月の行を全部消す | `BASE_MONTH = v_base_month` | `plsql/prc_mrt_branch_kpi.sql:36-37` |
| `M03_050`-2 | 貸出: 対象月の月末残高を店ごとにまとめる。0 行でも止まらない B46 | `me.BASE_MONTH = v_base_month`、`GROUP BY me.BRANCH_CD` | `plsql/prc_mrt_branch_kpi.sql:75-77` |
| `M03_050`-3 | 新規実行: 契約日が対象月にある契約を店ごとにまとめる（契約状態や月末残高の有無では絞らない）B49B7 | 契約日の条件、`GROUP BY lc.BRANCH_CD` | `plsql/prc_mrt_branch_kpi.sql:83-86` |
| `M03_050`-4 | 預金: 対象月のいちばん遅い基準日の行だけを店ごとにまとめる。対象月の行が無ければ、基準日が NULL になって 1 行も当たらない B51 | `db.BASE_DATE = v_dep_date`、`GROUP BY db.BRANCH_CD` | `plsql/prc_mrt_branch_kpi.sql:40-44,92-94` |
| `M03_050`-5 | 3 つを店番で完全外部結合する。どれか 1 つにでも店番があれば 1 行になる（預金だけの店、新規実行だけの店も行になる） | `n.branch_cd = l.branch_cd`、`d.branch_cd = COALESCE(l.branch_cd, n.branch_cd)` | `plsql/prc_mrt_branch_kpi.sql:103-107` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D28、B49、B51、B14、B15、B17、U10、D14、B24、U17、D7、B7、B8、B9、B74 ／ 関わる番号（行の有無）: B46、B49、B51、B15、U10、B38、D6、D10、B6、B7、U54

### 3.23 MRT_CUSTOMER_MSK（分析用顧客（マスク済み））

- **作るジョブとサブプログラム**: `JN_D09_MRT_DAILY` の `D09_040`（`run_plsql.sh PRC_MRT_ANALYTICS_MASK`、`env=JOB_ID=D09_040`）→ `PRC_MRT_ANALYTICS_MASK`（`TRUNCATE` → `DWH_CUST_KEY_MAP` への払い出し → `MRT_CUSTOMER_MSK` への `INSERT ... SELECT`）。前段は同じジョブネットの `D09_020`（`PRC_MRT_CUSTOMER_EXPOSURE`）だけ（`ar=(f=D09_020,t=D09_040)`）。債務者区分を作る月次の `CDWH_MONTH_RPT` / `JN_M02_RATING` の `M02_040`（`PKG_OBLIGOR_RATING`。`sd=1,*3`・`st=1,18:00`）とは結ばれていない（`jobnet/CDWH_DAILY.txt:455,495,500-501`、`jobnet/CDWH_MONTH_RPT.txt:11-12,78-79`、`plsql/prc_mrt_analytics_mask.sql:2-133`）
- **出力の単位と並び順**: 処理日に現在の版（`CURRENT_FLG='1'`）がある顧客 1 人につき 1 行（主キー `CUST_KEY`）。毎日作り直す（前の日の行は残らない）。並び順の指定は無い（テーブル）（`ddl/05_mrt.sql:307`、`plsql/prc_mrt_analytics_mask.sql:39,122`）
- **レイアウト**: テーブル（`ddl/05_mrt.sql:292-308`）。顧客番号・氏名・住所・電話番号は持たない（`plsql/prc_mrt_analytics_mask.sql:10-14`）
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  CAL[("MST_CALENDAR")] --> D01["D01_010<br/>PRC_SET_PROC_DATE"] --> CPD[("CTL_PROC_DATE")]
  F01[/"cif_customer.dat<br/>CDWHR01"/] --> SCU[("STG_CIF_CUSTOMER")] --> J51["D05_010<br/>PKG_DWH_CUSTOMER.RUN"] --> CU[("DWH_CUSTOMER")]
  F02[/"cif_address.dat<br/>CDWHR02"/] --> SAD[("STG_CIF_ADDRESS")] --> J52["D05_020<br/>PRC_DWH_CUSTOMER_CONTACT"] --> CT[("DWH_CUSTOMER_CONTACT")]
  MCD[("MST_CODE")] --> J52
  F04[/"ln_contract.dat<br/>CDWHR04"/] --> SC[("STG_LN_CONTRACT")] --> J61["D06_010<br/>PKG_DWH_LOAN_CONTRACT.RUN"] --> LC[("DWH_LOAN_CONTRACT")]
  F05[/"ln_balance.dat<br/>CDWHR05"/] --> SB[("STG_LN_BALANCE")] --> J62["D06_020<br/>PRC_DWH_LOAN_BALANCE"] --> BD[("DWH_LOAN_BALANCE_DAILY")]
  F06[/"ln_repay_sched.dat / ln_repay_result.dat<br/>CDWHR06 / CDWHR07"/] --> SRS[("STG_LN_REPAY_SCHED / STG_LN_REPAY_RESULT")] --> J64["D06_030 / D06_040<br/>PRC_DWH_REPAY_RESULT / PRC_DWH_REPAY_SCHEDULE"] --> RS[("DWH_REPAY_SCHEDULE")]
  F10[/"acc_balance.dat<br/>CDWHR10"/] --> SAB[("STG_ACC_BALANCE")] --> J71["D07_010<br/>PRC_DWH_DEPOSIT_BALANCE"] --> DB[("DWH_DEPOSIT_BALANCE")]
  RS --> D08["D08_010<br/>PKG_DELINQ_CALC"]
  LC --> D08
  D08 --> DD[("DWH_DELINQUENCY_DAILY")]
  LC --> D092["D09_020<br/>PRC_MRT_CUSTOMER_EXPOSURE"]
  BD --> D092
  DB --> D092
  DD --> D092
  D092 --> CE[("MRT_CUSTOMER_EXPOSURE")]
  BD --> M01["M01_010（月末）<br/>PRC_LOAN_MONTH_END"]
  LC --> M01
  DD --> M01
  M01 --> ME[("DWH_LOAN_MONTH_END")]
  F12[/"sin_rating.csv<br/>CDWHR12"/] --> EXT[("STG_SIN_RATING_EXT")] --> M02L["M02_020<br/>PRC_STG_SIN_RATING_LOAD"] --> SSR[("STG_SIN_RATING")]
  ME --> M02["M02_040（第3運用日）<br/>PKG_OBLIGOR_RATING.BUILD_RATING"]
  SSR --> M02
  M02 --> OR[("DWH_OBLIGOR_RATING")]
  OR --> M02
  GUID(["SYS_GUID()"]) --> D094["D09_040<br/>PRC_MRT_ANALYTICS_MASK"]
  CU --> D094
  CT --> D094
  CE --> D094
  OR --> D094
  D094 --> KM[("DWH_CUST_KEY_MAP")]
  KM --> D094
  CPD --> D094
  SEQ(["SEQ_CTL_RUN_ID / SYSTIMESTAMP"]) --> D094
  D094 --> OUT[("MRT_CUSTOMER_MSK")]
```

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `CUST_KEY` | 顧客キー（仮名） | VARCHAR2(32) NOT NULL | `SYS_GUID()`（その顧客が初めて現在の顧客として現れた日の `D09_040` の実行時） | `SYS_GUID() → DWH_CUST_KEY_MAP.CUST_KEY（顧客キー（仮名）。払い出した日の D09_040） → MRT_CUSTOMER_MSK.CUST_KEY` | 1. 対応表に `CUST_NO` が無い現在の顧客だけ、`RAWTOHEX(SYS_GUID())`（16 バイトの値を 32 文字の 16 進の文字にする）を払い出して対応表に登録する。以後は変えない。2. `DWH_CUSTOMER.CUST_NO = DWH_CUST_KEY_MAP.CUST_NO`（文字どうし）の内部結合で、その顧客のキーをそのまま移送 U13 | システム値 → 編集 | `plsql/prc_mrt_analytics_mask.sql:50-64,93,111-112`、`ddl/04_dwh.sql:572-577` |
| 2 | `CUST_KBN` | 個人法人区分 | VARCHAR2(1) NOT NULL | 受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】） | `受信ファイル cif_customer.dat → STG_CIF_CUSTOMER.CUST_KBN（個人法人区分（1:法人 2:個人 3:個人事業主）） → DWH_CUSTOMER.CUST_KBN（個人法人区分。D05_010） → MRT_CUSTOMER_MSK.CUST_KBN` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/cif_customer.ctl` が渡されていない）。2. `PKG_DWH_CUSTOMER.RUN` が新しい版を登録するときだけそのまま移送（変化の判定に入らないので、区分だけが変わっても今の版は古い区分のまま）。3. 現在の版の値をそのまま移送 D5 | 移送【推測】（取り込みでの編集は【不明】） | `ddl/03_stg.sql:30`、`plsql/pkg_dwh_customer.sql:87-97,117,136`、`plsql/prc_mrt_analytics_mask.sql:94` |
| 3 | `AGE_BAND` | 年齢帯（10歳刻み） | VARCHAR2(3) | 受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】）2 つ（生年月日・個人法人区分）と、#1 の処理日（`MST_CALENDAR.NEXT_BIZ_DATE`） | `受信ファイル cif_customer.dat → STG_CIF_CUSTOMER.BIRTH_YMD（生年月日・設立日（YYYYMMDD）） → DWH_CUSTOMER.BIRTH_DATE（生年月日・設立日。D05_010） → MRT_CUSTOMER_MSK.AGE_BAND`。条件に `STG_CIF_CUSTOMER.CUST_KBN → DWH_CUSTOMER.CUST_KBN`。基準に `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE → GET_PROC_DATE → v_proc_date` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/cif_customer.ctl` が渡されていない）。2. `PKG_DWH_CUSTOMER.RUN` が `TO_DATE(BIRTH_YMD,'YYYYMMDD')`（新しい版の登録。変換できない値はエラー）。3. `PRC_MRT_ANALYTICS_MASK` で、個人法人区分が `'1'` でなく、かつ生年月日が NULL でないときだけ: (a) `MONTHS_BETWEEN(処理日, BIRTH_DATE)`（月の差。小数あり）、(b) ÷ 120、(c) `TRUNC`（0 の方向へ切り捨て）、(d) × 10、(e) `TO_CHAR`（書式なし。例: 45 歳 → `'40'`）。それ以外（法人 `'1'`、生年月日 NULL）は NULL。`'3'`（個人事業主）も個人として年齢帯を出す D5U10U23U48 | 編集 | `ddl/03_stg.sql:30,33`、`plsql/pkg_dwh_customer.sql:120,139`、`plsql/prc_mrt_analytics_mask.sql:23,33,95-98` |
| 4 | `GENDER_CD` | 性別コード | VARCHAR2(1) | 受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】） | `受信ファイル cif_customer.dat → STG_CIF_CUSTOMER.GENDER_CD（性別コード） → DWH_CUSTOMER.GENDER_CD（性別コード。D05_010） → MRT_CUSTOMER_MSK.GENDER_CD` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/cif_customer.ctl` が渡されていない）。2. 新しい版の登録でそのまま移送。3. そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） | `ddl/03_stg.sql:34`、`plsql/pkg_dwh_customer.sql:121,140`、`plsql/prc_mrt_analytics_mask.sql:99` |
| 5 | `PREFECTURE_CD` | 都道府県コード | VARCHAR2(2) | `MST_CODE.CODE_VALUE`（コード値）。探す鍵は受信ファイル `cif_address.dat`（HULFT `CDWHR02`、顧客管理）の項目（位置【不明】） | `受信ファイル cif_address.dat → STG_CIF_ADDRESS.ADDRESS1（住所1（都道府県・市区町村）） → MST_CODE（CODE_TYPE（コード種別）='PREF'、CODE_NAME（名称）で前方一致） → DWH_CUSTOMER_CONTACT.PREFECTURE_CD（都道府県コード。D05_020） → MRT_CUSTOMER_MSK.PREFECTURE_CD`。結合の鍵に `STG_CIF_ADDRESS.ADDR_SEQ（住所連番（01:主たる住所）） → DWH_CUSTOMER_CONTACT.ADDR_SEQ（住所連番（1:主たる住所））` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/cif_address.ctl` が渡されていない）。2. `PRC_DWH_CUSTOMER_CONTACT` の `MERGE`（登録・更新）で、`CODE_TYPE='PREF'` かつ `VALID_FLG`（有効フラグ）`='1'` かつ `ADDRESS1 LIKE CODE_NAME || '%'` の行の `CODE_VALUE` の最小値（`MIN`）を入れる。当たらなければ NULL、3 文字以上のコード値が当たるとエラー。住所連番は `TO_NUMBER(ADDR_SEQ)`。3. `PRC_MRT_ANALYTICS_MASK` が住所連番 1 の行を外部結合してそのまま移送（行が無ければ NULL） U11 | 編集 | `ddl/03_stg.sql:62,64`、`plsql/prc_dwh_customer_contact.sql:47,49-53,63,66,80`、`plsql/prc_mrt_analytics_mask.sql:100,113-115` |
| 6 | `INDUSTRY_CD` | 業種コード | VARCHAR2(4) | 受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】） | `受信ファイル cif_customer.dat → STG_CIF_CUSTOMER.INDUSTRY_CD（業種コード） → DWH_CUSTOMER.INDUSTRY_CD（業種コード。D05_010） → MRT_CUSTOMER_MSK.INDUSTRY_CD` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/cif_customer.ctl` が渡されていない）。2. 新しい版の登録でそのまま移送。3. そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） | `ddl/03_stg.sql:35`、`plsql/pkg_dwh_customer.sql:122,141`、`plsql/prc_mrt_analytics_mask.sql:101` |
| 7 | `MAIN_BRANCH_CD` | 主管店番 | VARCHAR2(4) | 受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】） | `受信ファイル cif_customer.dat → STG_CIF_CUSTOMER.MAIN_BRANCH_CD（主管店番） → DWH_CUSTOMER.MAIN_BRANCH_CD（主管店番。D05_010） → MRT_CUSTOMER_MSK.MAIN_BRANCH_CD` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/cif_customer.ctl` が渡されていない）。2. 新しい版の登録でそのまま移送。3. そのまま移送 | 移送【推測】（取り込みでの編集は【不明】） | `ddl/03_stg.sql:36`、`plsql/pkg_dwh_customer.sql:123,142`、`plsql/prc_mrt_analytics_mask.sql:102` |
| 8 | `LOAN_BAL` | 貸出残高（円） | NUMBER(15) NOT NULL | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）。顧客への結び付けに受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | `受信ファイル ln_balance.dat → STG_LN_BALANCE.PRINCIPAL_BAL（元金残高（円）） → DWH_LOAN_BALANCE_WK.PRINCIPAL_BAL → DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL（元金残高（円）。D06_020） → MRT_CUSTOMER_EXPOSURE.PRINCIPAL_BAL（貸出元金残高（円）。D09_020） → MRT_CUSTOMER_MSK.LOAN_BAL`。顧客の鍵: `受信ファイル ln_contract.dat → STG_LN_CONTRACT.CUST_NO（顧客番号） → DWH_LOAN_CONTRACT.CUST_NO（顧客番号。NUMBER(10)） → MRT_CUSTOMER_EXPOSURE.CUST_NO（顧客番号）` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl`・`ln_contract.ctl` が渡されていない）。2. 3.13（DWH_LOAN_BALANCE_DAILY）の `PRINCIPAL_BAL` の行のとおり（`NVL(TO_NUMBER(PRINCIPAL_BAL),0)` → 作業表 → パーティション交換）。3. （顧客の鍵）3.12（DWH_LOAN_CONTRACT）の `CUST_NO` の行のとおり、文字から数値へ暗黙に変換（先頭のゼロが消える）。4. `PRC_MRT_CUSTOMER_EXPOSURE` が、当日の残高を契約と `LOAN_NO` で内部結合し、`LPAD(TO_CHAR(lc.CUST_NO),10,'0')`（左ゼロ埋め 10 桁の文字）ごとに `SUM(PRINCIPAL_BAL)`。丸めなし。5. `PRC_MRT_ANALYTICS_MASK` が `MRT_CUSTOMER_EXPOSURE.CUST_NO = DWH_CUSTOMER.CUST_NO`（文字どうし）かつ基準日 = 処理日 で外部結合し、`NVL(PRINCIPAL_BAL,0)`（貸出の無い顧客、結び付かない顧客は 0） U20D9D10B6 | 編集 | `plsql/prc_dwh_loan_balance.sql:56,71-72`、`plsql/pkg_dwh_loan_contract.sql:59,79,98`、`plsql/prc_mrt_customer_exposure.sql:59,61,63-65,69-70,83`、`plsql/prc_mrt_analytics_mask.sql:103,116-118` |
| 9 | `DEPOSIT_BAL` | 預金残高（円） | NUMBER(15) NOT NULL | 受信ファイル `acc_balance.dat`（HULFT `CDWHR10`、勘定系）の項目（位置【不明】）。どの顧客に入るかに #8 の顧客の鍵（受信ファイル `ln_contract.dat`） | `受信ファイル acc_balance.dat → STG_ACC_BALANCE.BALANCE（残高（円）） → DWH_DEPOSIT_BALANCE.BALANCE（残高（円）。D07_010） → MRT_CUSTOMER_EXPOSURE.DEPOSIT_BAL（預金残高（円）。D09_020） → MRT_CUSTOMER_MSK.DEPOSIT_BAL`。顧客の鍵: `STG_ACC_BALANCE.CUST_NO（顧客番号） → DWH_DEPOSIT_BALANCE.CUST_NO（顧客番号）` と #8 の `MRT_CUSTOMER_EXPOSURE.CUST_NO` | 1. 取り込み: 【不明】（制御ファイル `/cdwh/ctl/acc_balance.ctl` が渡されていない）。2. `PRC_DWH_DEPOSIT_BALANCE` が、解約日（`CLOSE_YMD`）が NULL の口座だけ、`NVL(TO_NUMBER(BALANCE),0)` で当日パーティションに入れる（小数は `NUMBER(15)` に入るときに整数へ丸め【推測】）。顧客番号はそのまま移送。3. `PRC_MRT_CUSTOMER_EXPOSURE` が、基準日 = 処理日 の残高を顧客番号ごとに `SUM`。4. 貸出の顧客（#8 の左ゼロ埋め 10 桁の顧客番号）に文字どうしで外部結合し、`NVL(deposit_bal,0)`（貸出のある顧客だけが行になる）。5. `PRC_MRT_ANALYTICS_MASK` が #8 と同じ結合で `NVL(DEPOSIT_BAL,0)`（貸出の無い顧客は預金があっても 0）。丸めなし D16U20U20B14B15B17U10D9 | 編集 | `ddl/03_stg.sql:250-251,253`、`plsql/prc_dwh_deposit_balance.sql:44,48-49,55-57`、`plsql/prc_mrt_customer_exposure.sql:72-79,84,91-93`、`plsql/prc_mrt_analytics_mask.sql:104,116-118` |
| 10 | `OBLIGOR_CLASS` | 直近の債務者区分 | VARCHAR2(2) | 主: `sin_rating.csv`（`/cdwh/recv/sin/`、HULFT `CDWHR12`、審査システム）の 3 列め `OBLIGOR_CLASS`（債務者区分）。代わり: 前月の `DWH_OBLIGOR_RATING.OBLIGOR_CLASS`（同じ道すじを前の月にさかのぼる）、または固定値 `'10'`。補正の条件に、3.14 の `DELINQ_3M_FLG` の入口（受信ファイル `ln_repay_sched.dat`・`ln_repay_result.dat`・`ln_contract.dat`、処理日）と、受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）（条件変更フラグ）。読む月を決めるのは `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））と `M02_040` が流れた時点 | `sin_rating.csv → STG_SIN_RATING_EXT.OBLIGOR_CLASS（債務者区分） → STG_SIN_RATING.OBLIGOR_CLASS（債務者区分。M02_020） → sin.sin_class → base.base_class → DWH_OBLIGOR_RATING.OBLIGOR_CLASS（債務者区分（補正後）。M02_040、BASE_MONTH（基準月（月初日））= 対象月） → MRT_CUSTOMER_MSK.OBLIGOR_CLASS（D09_040）`。補正の条件: `… → DWH_DELINQUENCY_DAILY.DELINQ_3M_FLG（月末営業日の分。D08_010） → DWH_LOAN_MONTH_END.DELINQ_3M_FLG（三月以上延滞フラグ。M01_010） → target.flg_3m`、`受信ファイル ln_contract.dat → STG_LN_CONTRACT.RESTRUCT_FLG（条件変更フラグ（1:貸出条件緩和あり）） → DWH_LOAN_CONTRACT.RESTRUCT_FLG（条件変更フラグ。D06_010） → DWH_LOAN_MONTH_END.RESTRUCT_FLG（条件変更フラグ。M01_010） → target.flg_restr`。顧客の鍵: `受信ファイル ln_contract.dat → STG_LN_CONTRACT.CUST_NO → DWH_LOAN_CONTRACT.CUST_NO（NUMBER(10)） → DWH_LOAN_MONTH_END.CUST_NO（顧客番号。LPAD 10 桁） → DWH_OBLIGOR_RATING.CUST_NO（顧客番号）`、`sin_rating.csv → STG_SIN_RATING.CUST_NO` | 1. `PRC_STG_SIN_RATING_LOAD`（`M02_020`）が `STG_SIN_RATING` を `TRUNCATE` し、外部表の行のうち、基準年月 = 対象月（`TO_CHAR(PROC_MONTH,'YYYYMM')`）、顧客番号が 10 桁の数字、債務者区分が `MST_OBLIGOR_CLASS` にある行だけを、そのまま移送で入れる（`LOAD_SEQ` は `ROWNUM`）。2. `PRC_LOAN_MONTH_END`（`M01_010`、月末営業日）が、当日の残高を起点に `DWH_LOAN_MONTH_END` を作る。顧客番号は `LPAD(TO_CHAR(lc.CUST_NO),10,'0')`、三月以上延滞フラグは月末営業日の延滞状況日次を `LOAN_NO` で外部結合して `NVL(DELINQ_3M_FLG,'0')`（延滞状況日次の `CUST_NO` は使わない）、条件変更フラグは契約の値（`NVL(RESTRUCT_FLG,'0')` 済み）。3. `PKG_OBLIGOR_RATING.BUILD_RATING`（`M02_040`、対象月 = `PROC_MONTH`）が、月末残高の顧客ごとに `MAX(DELINQ_3M_FLG)`・`MAX(RESTRUCT_FLG)` を取る。4. 補正前の区分 = `COALESCE(当月の自己査定の区分（同じ顧客が複数なら LOAD_SEQ の大きい行）, 前月の補正後の区分, '10')`。5. 補正前が `'10'`・`'20'` で、三月以上延滞フラグか条件変更フラグが `'1'` なら `'30'`、それ以外は補正前のまま。6. `PRC_MRT_ANALYTICS_MASK` が、`DWH_OBLIGOR_RATING` の全部の行の `MAX(BASE_MONTH)` を「最新月」とし、その月の行を `CUST_NO`（文字どうし）で外部結合してそのまま移送（行が無い顧客は NULL）。最新月は処理日と比べないので、処理日が月 N のとき、その月の第 3 運用日の `M02_040` が確定するより前は N−2 月の区分、確定した後は N−1 月の区分を読む【推測】（同じ日の `M02_040` と `D09_040` の前後はジョブ定義で決まらない） U22B41B42B43U16D2B1B2U1U31U34D13D14B24U17U48D7D9B8B9 | 移送【推測】（自己査定の区分がそのまま入る顧客。取り込みは外部表の定義のとおり） → 編集（前月の引き継ぎ・`'10'`・`'30'` への補正が当たる顧客） | `ddl/03_stg.sql:303-327`、`plsql/prc_stg_sin_rating_load.sql:31,35,39-58`、`plsql/prc_loan_month_end.sql:37-43,83,92-93,104-116`、`plsql/pkg_obligor_rating.sql:31-33,65-136,154,167`、`plsql/prc_set_proc_date.sql:84-87`、`plsql/prc_mrt_analytics_mask.sql:69-71,105,119-121`、`jobnet/CDWH_MONTH_RPT.txt:11-12`、`jobnet/CDWH_DAILY.txt:28,455` |
| 11 | `INS_PROC_DATE` | 登録処理日 | DATE NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE（D01_010 の PRC_SET_PROC_DATE） → GET_PROC_DATE → v_proc_date → MRT_CUSTOMER_MSK.INS_PROC_DATE` | 3.14 の `BASE_DATE` の行の 1・2 のとおり。そのまま移送 | 移送（`SET` で手で流したときは編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/prc_mrt_analytics_mask.sql:33,106` |
| 12 | `UPD_PROC_DATE` | 更新処理日 | DATE NOT NULL | #11 と同じ | #11 と同じ → `MRT_CUSTOMER_MSK.UPD_PROC_DATE` | #11 と同じ。そのまま移送（更新は無い） | 移送（`SET` で手で流したときは編集） | `plsql/prc_mrt_analytics_mask.sql:107` |
| 13 | `INS_RUN_ID` | 登録実行ID | NUMBER(12) NOT NULL | シーケンス `SEQ_CTL_RUN_ID` | `SEQ_CTL_RUN_ID.NEXTVAL → START_RUN の戻り値 → v_run_id → MRT_CUSTOMER_MSK.INS_RUN_ID` | 1. `START_RUN` がシーケンスの次の値を返す（失敗したときは NULL）。2. そのまま移送 D28 | システム値 | `plsql/pkg_ctl_common.sql:115-141`、`plsql/prc_mrt_analytics_mask.sql:32,108` |
| 14 | `UPD_TS` | 更新日時 | TIMESTAMP NOT NULL | `SYSTIMESTAMP` | `SYSTIMESTAMP → MRT_CUSTOMER_MSK.UPD_TS` | 登録の文を実行した時点の日時 | システム値 | `plsql/prc_mrt_analytics_mask.sql:109` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 0. 表を空にする | `TRUNCATE`（DDL で確定。後の登録で止まると空のまま残る） D17D28 | — | `plsql/prc_mrt_analytics_mask.sql:39` |
| 1. 上流: 顧客の版（D05_010） | 受信に無くなった顧客の版は閉じられず、現在の顧客として残る。受信の中の重なりは主キーのエラーで止まる U12U9 | `CUST_NO`、`CURRENT_FLG='1'` | `plsql/pkg_dwh_customer.sql:63-104,109-156` |
| 2. 増える（対応表） | 対応表に無い現在の顧客の分だけ `DWH_CUST_KEY_MAP` に登録する（同じ顧客番号の現在の版が 2 行あると主キーのエラー） U13 | `CURRENT_FLG='1' AND NOT EXISTS (km.CUST_NO = c.CUST_NO)` | `plsql/prc_mrt_analytics_mask.sql:50-64` |
| 3. 減る | 現在の版の顧客だけを読む | `c.CURRENT_FLG = '1'` | `plsql/prc_mrt_analytics_mask.sql:122` |
| 4. 結合（対応表） | 内部結合。段 2 の後なので、ふつうは落ちる顧客は無い | `km.CUST_NO = c.CUST_NO` | `plsql/prc_mrt_analytics_mask.sql:111-112` |
| 5. 結合（連絡先） | 住所連番 1 の連絡先を外部結合（行は増えない。主キー `CUST_NO, ADDR_SEQ`【推測】） | `ct.CUST_NO = c.CUST_NO AND ct.ADDR_SEQ = 1` | `plsql/prc_mrt_analytics_mask.sql:113-115` |
| 6. 結合（顧客別与信） | 当日の顧客別与信残高を外部結合（行は増えない。主キー `BASE_DATE, CUST_NO`）。`MRT_CUSTOMER_EXPOSURE` は、当日の残高を契約と内部結合した貸出のある顧客だけを持つ | `ce.BASE_DATE = 処理日 AND ce.CUST_NO = c.CUST_NO` | `plsql/prc_mrt_analytics_mask.sql:116-118`、`plsql/prc_mrt_customer_exposure.sql:63-70`、`ddl/05_mrt.sql:244` |
| 7. 結合（債務者区分） | 最新月の債務者区分を外部結合（行は増えない。主キー `BASE_MONTH, CUST_NO`）。最新月の月末残高に貸出が無かった顧客は NULL B44B38U13 | `r.BASE_MONTH = MAX(BASE_MONTH) AND r.CUST_NO = c.CUST_NO` | `plsql/prc_mrt_analytics_mask.sql:69-71,119-121`、`plsql/pkg_obligor_rating.sql:65-73,106-110`、`ddl/04_dwh.sql:482` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D16、D28、U20、U13、U20、U22、U23、D5、U10、U11、B14、B15、B17、U10、B41、B42、B43、U16、D2、B1、B2、U1、U31、U34、D13、D14、B24、U17、U48、D7、D9、D10、B6、B8、B9 ／ 関わる番号（行の有無）: D28、D17、U13、U9、U12、B44、B38、U13

### 3.24 RPT_DELINQ_DAILY_LIST（延滞先日報）

- **作るジョブとサブプログラム**: `D10_010`（延滞先日報）の `PRC_RPT_DELINQ_DAILY_LIST`（延滞先日報作成）。当日分を `DELETE` してから `INSERT … SELECT`（`plsql/prc_rpt_delinq_daily_list.sql:43-44,56-90`）。上流は `D05_010`（`PKG_DWH_CUSTOMER`）、`D05_020`（`PRC_DWH_CUSTOMER_CONTACT`）、`D06_010`（`PKG_DWH_LOAN_CONTRACT`）、`D06_020`（`PRC_DWH_LOAN_BALANCE`）、`D06_030`（`PRC_DWH_REPAY_RESULT`）、`D06_040`（`PRC_DWH_REPAY_SCHEDULE`）、`D08_010`（`PKG_DELINQ_CALC`）。読む側は 3.1・3.2 の `PKG_FILE_EXPORT.write_delinq_daily` と帳票ロール（`ddl/08_grant.sql:30`）。
- **出力の単位と並び順**: 処理日の延滞状況日次の行（延滞している実行中の貸出）1 件につき 1 行。主キーは `BASE_DATE`・`LOAN_NO`（`ddl/06_rpt.sql:26`）。並びは指定なし（書き出す側が並べる）。
- **レイアウト**: テーブル（`ddl/06_rpt.sql:8-27`）。
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  CAL[(MST_CALENDAR<br/>カレンダー)] --> D01[D01_010<br/>PRC_SET_PROC_DATE] --> PD[(CTL_PROC_DATE<br/>処理日付管理)]
  F04[/ln_contract.dat<br/>貸出契約ファイル/] --> S04[(STG_LN_CONTRACT)] --> D0610[D06_010<br/>PKG_DWH_LOAN_CONTRACT.RUN] --> LC[(DWH_LOAN_CONTRACT<br/>貸出契約)]
  F06[/ln_repay_sched.dat<br/>返済予定ファイル/] --> S06[(STG_LN_REPAY_SCHED)] --> D0640[D06_040<br/>PRC_DWH_REPAY_SCHEDULE]
  F07[/ln_repay_result.dat<br/>返済実績ファイル/] --> S07[(STG_LN_REPAY_RESULT)] --> D0630[D06_030<br/>PRC_DWH_REPAY_RESULT] --> RR[(DWH_REPAY_RESULT<br/>返済実績)] --> D0640
  D0640 --> RS[(DWH_REPAY_SCHEDULE<br/>返済予定)]
  F05[/ln_balance.dat<br/>貸出残高ファイル/] --> S05[(STG_LN_BALANCE)] --> D0620[D06_020<br/>PRC_DWH_LOAN_BALANCE] --> LB[(DWH_LOAN_BALANCE_DAILY<br/>貸出残高日次)]
  F01[/cif_customer.dat<br/>顧客基本ファイル/] --> S01[(STG_CIF_CUSTOMER)] --> D0510[D05_010<br/>PKG_DWH_CUSTOMER.RUN] --> CU[(DWH_CUSTOMER<br/>顧客（履歴）)]
  F02[/cif_address.dat<br/>顧客住所・連絡先ファイル/] --> S02[(STG_CIF_ADDRESS)] --> D0520[D05_020<br/>PRC_DWH_CUSTOMER_CONTACT] --> CT[(DWH_CUSTOMER_CONTACT<br/>顧客連絡先)]
  RS --> D0810[D08_010<br/>PKG_DELINQ_CALC.CALC_DELINQUENCY]
  LC --> D0810
  DC[(MST_DELINQ_CLASS<br/>延滞区分マスタ)] --> D0810
  PD --> D0810 --> DD[(DWH_DELINQUENCY_DAILY<br/>延滞状況日次)]
  DD --> D1010[D10_010<br/>PRC_RPT_DELINQ_DAILY_LIST]
  CU --> D1010
  CT --> D1010
  LB --> D1010
  PR[(MST_PRODUCT<br/>融資商品マスタ)] --> D1010
  PD --> D1010
  SEQ([SEQ_CTL_RUN_ID・SYSTIMESTAMP]) --> D1010
  D1010 --> RD[(RPT_DELINQ_DAILY_LIST<br/>延滞先日報)]
```

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_DATE` | 基準日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D08_010） → `DWH_DELINQUENCY_DAILY.BASE_DATE`（基準日） → `RPT_DELINQ_DAILY_LIST.BASE_DATE` | 1. 前回の処理日の行の翌営業日を、そのまま処理日にする（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集）。 2. 3.14（`DWH_DELINQUENCY_DAILY`）の `BASE_DATE` の行のとおり（処理日をそのまま入れる）。 3. 抜き出す条件 `d.BASE_DATE = 処理日` の行の値をそのまま移送（処理日と同じ値）。 | 移送（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:66-78`、`plsql/pkg_delinq_calc.sql:97,132,145`、`plsql/prc_rpt_delinq_daily_list.sql:33,61,90` |
| 2 | `BRANCH_CD` | 取扱店番 | `VARCHAR2(4)` NOT NULL | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.BRANCH_CD`（取扱店番） → `DWH_LOAN_CONTRACT.BRANCH_CD`（取扱店番。D06_010 の `PKG_DWH_LOAN_CONTRACT.RUN`） → `DWH_DELINQUENCY_DAILY.BRANCH_CD`（取扱店番。D08_010 の `PKG_DELINQ_CALC.CALC_DELINQUENCY`） → `RPT_DELINQ_DAILY_LIST.BRANCH_CD` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）。 2. 処理日の行を店ごとにそのまま `MERGE`（店の `MERGE` がエラーになると、その店は前の値のまま）。 3. 3.14（`DWH_DELINQUENCY_DAILY`）の `BRANCH_CD` の行のとおり（そのまま）。 4. そのまま。 D6 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/pkg_dwh_loan_contract.sql:60,74-75,80,98,105-107`、`plsql/pkg_delinq_calc.sql:85,100`、`plsql/prc_rpt_delinq_daily_list.sql:62` |
| 3 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` NOT NULL | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.LOAN_NO`（貸出番号） → `DWH_REPAY_SCHEDULE.LOAN_NO`（貸出番号。D06_040 の `PRC_DWH_REPAY_SCHEDULE`） → `DWH_DELINQUENCY_DAILY.LOAN_NO`（貸出番号。D08_010。`DWH_LOAN_CONTRACT.LOAN_NO`（貸出番号）と一致する行だけ） → `RPT_DELINQ_DAILY_LIST.LOAN_NO` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_repay_sched.ctl` が渡されていない）。 2. `MERGE` のキーとしてそのまま入れる。 3. 3.14（`DWH_DELINQUENCY_DAILY`）の `LOAN_NO` の行のとおり（未収の回を貸出ごとにまとめたキー）。 4. そのまま。 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_dwh_repay_schedule.sql:39,44-47,59`、`plsql/pkg_delinq_calc.sql:72,79,83,93-94,98`、`plsql/prc_rpt_delinq_daily_list.sql:63` |
| 4 | `CUST_NO` | 顧客番号 | `VARCHAR2(10)` NOT NULL | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.CUST_NO`（顧客番号。`VARCHAR2(10)`） → `DWH_LOAN_CONTRACT.CUST_NO`（顧客番号。`NUMBER(10)`。D06_010） → `DWH_DELINQUENCY_DAILY.CUST_NO`（顧客番号。`VARCHAR2(10)`。D08_010） → `RPT_DELINQ_DAILY_LIST.CUST_NO` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）。 2. `NUMBER(10)` の列に入れるので、文字から数値へ暗黙に変換され、先頭のゼロが消える（数字でない文字があればエラーで、その店ごと捨てられる）。 3. 3.14（`DWH_DELINQUENCY_DAILY`）の `CUST_NO` の行のとおり（数値から文字へ暗黙に変換。書式を指定しないので先頭にゼロは付かないと考えられる【推測】）。 4. そのまま。顧客の表の顧客番号（「10桁、先頭ゼロあり」。`ddl/03_stg.sql:29`）とは、先頭がゼロの番号で形が違う。 D9D9D6 | 編集 | `ddl/03_stg.sql:29,96`、`plsql/pkg_dwh_loan_contract.sql:59,79,98,105-107`、`ddl/04_dwh.sql:116,278`、`plsql/pkg_delinq_calc.sql:84,99`、`plsql/prc_rpt_delinq_daily_list.sql:64` |
| 5 | `CUST_NAME_KANJI` | 氏名・名称 | `VARCHAR2(120)` | 受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】）。結び付けるキーは #4 の入口（`ln_contract.dat` の顧客番号） | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.CUST_NAME_KANJI`（氏名・名称（漢字）） → `DWH_CUSTOMER.CUST_NAME_KANJI`（氏名・名称（漢字）。D05_010 の `PKG_DWH_CUSTOMER.RUN`） → 顧客番号（延滞状況日次の `DWH_DELINQUENCY_DAILY.CUST_NO`（顧客番号））と現在フラグ `'1'` で外部結合 → `RPT_DELINQ_DAILY_LIST.CUST_NAME_KANJI` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/cif_customer.ctl` が渡されていない）。 2. 3.10（`DWH_CUSTOMER`）の `CUST_NAME_KANJI` の行のとおり（属性が変わった顧客・新しい顧客の新しい版にそのまま入れ、現在フラグ `'1'`）。 3. 延滞状況日次の顧客番号（#4 の値）と、顧客（履歴）の現在の行を外部結合し、あればそのまま、無ければ NULL。結合は文字どうしの比べ（`VARCHAR2(10)` どうし）。顧客の側の顧客番号は「10桁、先頭ゼロあり」のまま入る（`ddl/03_stg.sql:29`）が、延滞状況日次の顧客番号は契約の数値の列を通って先頭のゼロが落ちていると考えられる【推測】ので、先頭がゼロの顧客番号では結び付かず NULL になると考えられる【推測】。 D9D9B30 | 移送【推測】（取り込みでの編集は【不明】。結び付かなければ NULL） | `plsql/pkg_dwh_customer.sql:118,137,153-156`、`plsql/prc_rpt_delinq_daily_list.sql:65,79-81`、`ddl/04_dwh.sql:9,278` |
| 6 | `TEL_NO` | 電話番号 | `VARCHAR2(15)` | 受信ファイル `cif_address.dat`（HULFT `CDWHR02`、顧客管理）の項目（位置【不明】）。結び付けるキーは #4 の入口 | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.TEL_NO`（電話番号） → `DWH_CUSTOMER_CONTACT.TEL_NO`（電話番号）（D05_020 の `PRC_DWH_CUSTOMER_CONTACT`） → 顧客番号（延滞状況日次の `DWH_DELINQUENCY_DAILY.CUST_NO`（顧客番号））と住所連番 1 で外部結合 → `RPT_DELINQ_DAILY_LIST.TEL_NO` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/cif_address.ctl` が渡されていない）。 2. 3.11（`DWH_CUSTOMER_CONTACT`）の `TEL_NO` の行のとおり（そのまま `MERGE`。キーの住所連番は `TO_NUMBER(STG_CIF_ADDRESS.ADDR_SEQ)`）。 3. 延滞状況日次の顧客番号と住所連番 1 で外部結合し、あればそのまま、無ければ NULL。結合は文字どうしの比べ（`VARCHAR2(10)` どうし）。顧客の側の顧客番号は「10桁、先頭ゼロあり」のまま入る（`ddl/03_stg.sql:29`）が、延滞状況日次の顧客番号は契約の数値の列を通って先頭のゼロが落ちていると考えられる【推測】ので、先頭がゼロの顧客番号では結び付かず NULL になると考えられる【推測】。 D9D9B30 | 移送【推測】（取り込みでの編集は【不明】。結び付かなければ NULL） | `plsql/prc_dwh_customer_contact.sql:46-47,56,63,69,81`、`plsql/prc_rpt_delinq_daily_list.sql:66,82-84` |
| 7 | `ADDRESS` | 住所 | `VARCHAR2(400)` | 受信ファイル `cif_address.dat`（HULFT `CDWHR02`、顧客管理）の項目（位置【不明】）（住所1・住所2 の 2 項目）。結び付けるキーは #4 の入口 | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.ADDRESS1`（住所1（都道府県・市区町村））・`STG_CIF_ADDRESS.ADDRESS2`（住所2（番地・建物）） → `DWH_CUSTOMER_CONTACT.ADDRESS1`（住所1）・`DWH_CUSTOMER_CONTACT.ADDRESS2`（住所2）（D05_020 の `PRC_DWH_CUSTOMER_CONTACT`） → 顧客番号（延滞状況日次の `DWH_DELINQUENCY_DAILY.CUST_NO`（顧客番号））と住所連番 1 で外部結合 → `RPT_DELINQ_DAILY_LIST.ADDRESS` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/cif_address.ctl` が渡されていない）。 2. 3.11 の `ADDRESS1`・`ADDRESS2` の行のとおり（そのまま `MERGE`）。 3. 延滞状況日次の顧客番号と住所連番 1 で外部結合する。結合は文字どうしの比べ（`VARCHAR2(10)` どうし）。顧客の側の顧客番号は「10桁、先頭ゼロあり」のまま入る（`ddl/03_stg.sql:29`）が、延滞状況日次の顧客番号は契約の数値の列を通って先頭のゼロが落ちていると考えられる【推測】ので、先頭がゼロの顧客番号では結び付かず NULL になると考えられる【推測】。 4. 住所1、半角空白 1 つ、住所2 の順につなぐ。NULL は空の文字として扱われるので、結び付かないときや両方 NULL のときは半角空白 1 つ。最大 401 文字になり、入れ先の 400 文字を超えるとエラー。 D18B29D9D9B30 | 編集 | `plsql/prc_dwh_customer_contact.sql:54-55,67-68,80`、`plsql/prc_rpt_delinq_daily_list.sql:67,82-84`、`ddl/04_dwh.sql:60-61`、`ddl/06_rpt.sql:15` |
| 8 | `PRODUCT_NAME` | 商品名 | `VARCHAR2(80)` | `MST_PRODUCT.PRODUCT_NAME`（商品名。マスタ）。引くキーは 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）（融資商品コード） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.PRODUCT_CD`（融資商品コード） → `DWH_LOAN_CONTRACT.PRODUCT_CD`（融資商品コード。D06_010） → `DWH_DELINQUENCY_DAILY.PRODUCT_CD`（融資商品コード。D08_010） → `MST_PRODUCT.PRODUCT_CD`（融資商品コード）で結合 → `MST_PRODUCT.PRODUCT_NAME`（商品名） → `RPT_DELINQ_DAILY_LIST.PRODUCT_NAME` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）（キー）。 2. キーの融資商品コードをそのまま `MERGE`（`DWH_LOAN_CONTRACT` は `MST_PRODUCT` への外部キーを持つ）。 3. 3.14（`DWH_DELINQUENCY_DAILY`）の `PRODUCT_CD` の行のとおり（そのまま）。 4. 融資商品マスタを商品コードで外部結合し、商品名をそのまま入れる。無ければ NULL だが、契約の商品コードは外部キーでマスタにあるので、ふつうは見つかる【推測】。 D6 | 移送 | `plsql/pkg_dwh_loan_contract.sql:61,81,98`、`ddl/04_dwh.sql:134`、`plsql/pkg_delinq_calc.sql:86,101`、`plsql/prc_rpt_delinq_daily_list.sql:68,88-89`、`ddl/01_mst.sql:31` |
| 9 | `DELINQ_DAYS` | 延滞日数 | `NUMBER(5)` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行）、受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）（約定日） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.DUE_YMD`（約定日（YYYYMMDD）） → `DWH_REPAY_SCHEDULE.DUE_DATE`（約定日。D06_040） → `DWH_DELINQUENCY_DAILY.OLDEST_DUE_DATE`（最も古い未収の約定日。D08_010）、`MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D08_010） → `DWH_DELINQUENCY_DAILY.DELINQ_DAYS`（延滞日数） → `RPT_DELINQ_DAILY_LIST.DELINQ_DAYS` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_repay_sched.ctl` が渡されていない）。 2. `TO_DATE(DUE_YMD, 'YYYYMMDD')` で日付にして `MERGE`。 3. 前回の処理日の行の翌営業日を、そのまま処理日にする（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集）。 4. 3.14（`DWH_DELINQUENCY_DAILY`）の `DELINQ_DAYS` の行のとおり（約定日が処理日より前で未収額が正の回の約定日の最小を取り、処理日から引く。丸めなし）。 5. そのまま。 U48B8 | 編集 | `plsql/prc_dwh_repay_schedule.sql:41,49,59`、`plsql/pkg_delinq_calc.sql:73,77-79,90,103`、`plsql/prc_rpt_delinq_daily_list.sql:69` |
| 10 | `DELINQ_CLASS` | 延滞区分 | `VARCHAR2(1)` NOT NULL | `MST_DELINQ_CLASS.DELINQ_CLASS`（延滞区分。マスタ）。選ぶ値は #9 の入口 | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.DUE_YMD`（約定日（YYYYMMDD）） → `DWH_REPAY_SCHEDULE.DUE_DATE`（約定日。D06_040） → `DWH_DELINQUENCY_DAILY.OLDEST_DUE_DATE`（最も古い未収の約定日。D08_010）、`MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D08_010） → `DWH_DELINQUENCY_DAILY.DELINQ_DAYS`（延滞日数） → 延滞月数（`DWH_DELINQUENCY_DAILY.DELINQ_MONTHS`） → `MST_DELINQ_CLASS.FROM_MONTHS`（延滞月数（以上））・`TO_MONTHS`（延滞月数（未満。NULL は上限なし））の範囲で選ぶ → `MST_DELINQ_CLASS.DELINQ_CLASS`（延滞区分） → `DWH_DELINQUENCY_DAILY.DELINQ_CLASS`（延滞区分） → `RPT_DELINQ_DAILY_LIST.DELINQ_CLASS` | 1. #9 の 1〜4 と同じ。 2. 3.14（`DWH_DELINQUENCY_DAILY`）の `DELINQ_CLASS` の行のとおり（延滞日数を 30 で割って `TRUNC` で切り捨てた延滞月数が、マスタの以上〜未満の範囲に入る区分を選ぶ）。 3. そのまま。 D12U48 | 編集 | `plsql/pkg_delinq_calc.sql:91,105,114-116`、`plsql/prc_rpt_delinq_daily_list.sql:70` |
| 11 | `UNPAID_PRINCIPAL` | 未収元金（円） | `NUMBER(15)` NOT NULL | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）（約定元金）、受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】）（入金元金） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.SCHED_PRINCIPAL`（約定元金（円）） → `DWH_REPAY_SCHEDULE.SCHED_PRINCIPAL`（約定元金（円））（D06_040 の手順 1）、受信ファイル `ln_repay_result.dat` → `STG_LN_REPAY_RESULT.PAY_PRINCIPAL`（入金元金（円）） → `DWH_REPAY_RESULT.PAY_PRINCIPAL`（入金元金（円））（D06_030 の `PRC_DWH_REPAY_RESULT`） → `DWH_REPAY_SCHEDULE.PAID_PRINCIPAL`（入金済元金（円））（D06_040 の手順 2-3） → `DWH_DELINQUENCY_DAILY.UNPAID_PRINCIPAL`（未収元金（円））（D08_010） → `RPT_DELINQ_DAILY_LIST.UNPAID_PRINCIPAL` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_repay_sched.ctl` が渡されていない）。取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_repay_result.ctl` が渡されていない）。 2. 約定元金を `NVL(TO_NUMBER(…), 0)` で数にして `MERGE`。 3. 入金元金を `NVL(TO_NUMBER(…), 0)` で数にして登録。 4. 返済実績を貸出番号・回次ごとに `SUM` し、約定日が処理日 + 31 日以内の回の入金済元金に入れる（返済実績が無い回は NULL）。 5. 3.14（`DWH_DELINQUENCY_DAILY`）の `UNPAID_PRINCIPAL` の行のとおり（約定日 < 処理日・未収額 > 0 の回について、約定元金 − `NVL(入金済元金, 0)` を貸出ごとに `SUM`。丸めなし）。 6. そのまま。 U17B8 | 編集 | `plsql/prc_dwh_repay_schedule.sql:42,50,59,75-83,87`、`plsql/prc_dwh_repay_result.sql:43,52-53`、`plsql/pkg_delinq_calc.sql:74,77-79,106`、`plsql/prc_rpt_delinq_daily_list.sql:71` |
| 12 | `UNPAID_INTEREST` | 未収利息（円） | `NUMBER(15)` NOT NULL | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）（約定利息）、受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】）（入金利息） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.SCHED_INTEREST`（約定利息（円）） → `DWH_REPAY_SCHEDULE.SCHED_INTEREST`（約定利息（円））（D06_040 の手順 1）、受信ファイル `ln_repay_result.dat` → `STG_LN_REPAY_RESULT.PAY_INTEREST`（入金利息（円）） → `DWH_REPAY_RESULT.PAY_INTEREST`（入金利息（円））（D06_030 の `PRC_DWH_REPAY_RESULT`） → `DWH_REPAY_SCHEDULE.PAID_INTEREST`（入金済利息（円））（D06_040 の手順 2-3） → `DWH_DELINQUENCY_DAILY.UNPAID_INTEREST`（未収利息（円））（D08_010） → `RPT_DELINQ_DAILY_LIST.UNPAID_INTEREST` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_repay_sched.ctl` が渡されていない）。取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_repay_result.ctl` が渡されていない）。 2. 約定利息を `NVL(TO_NUMBER(…), 0)` で数にして `MERGE`。 3. 入金利息を `NVL(TO_NUMBER(…), 0)` で数にして登録。 4. 返済実績を貸出番号・回次ごとに `SUM` し、約定日が処理日 + 31 日以内の回の入金済利息に入れる（返済実績が無い回は NULL）。 5. 3.14（`DWH_DELINQUENCY_DAILY`）の `UNPAID_INTEREST` の行のとおり（#11 と同じ回について、約定利息 − `NVL(入金済利息, 0)` を貸出ごとに `SUM`。丸めなし）。 6. そのまま。 U17B8 | 編集 | `plsql/prc_dwh_repay_schedule.sql:43,51,59,75-83,88`、`plsql/prc_dwh_repay_result.sql:44,52-53`、`plsql/pkg_delinq_calc.sql:75,77-79,107`、`plsql/prc_rpt_delinq_daily_list.sql:72` |
| 13 | `PRINCIPAL_BAL` | 元金残高（円） | `NUMBER(15)` NOT NULL | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）、固定値 `0` | 受信ファイル `ln_balance.dat` → `STG_LN_BALANCE.PRINCIPAL_BAL`（元金残高（円）） → `DWH_LOAN_BALANCE_WK.PRINCIPAL_BAL`（元金残高（円）。D06_020 の `PRC_DWH_LOAN_BALANCE`） → `DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL`（元金残高（円）。パーティション交換） → 処理日・貸出番号で外部結合 → `RPT_DELINQ_DAILY_LIST.PRINCIPAL_BAL` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl` が渡されていない）。 2. 3.13（`DWH_LOAN_BALANCE_DAILY`）の `PRINCIPAL_BAL` の行のとおり（`NVL(TO_NUMBER(…), 0)` で数にして作業表に入れ、当日パーティションと交換。基準日が処理日と違う行が 1 行でもあれば止まる）。 3. `NVL(元金残高, 0)`。処理日・同じ貸出番号の行が無ければ 0。 B31B6D10 | 編集 | `plsql/prc_dwh_loan_balance.sql:38-46,56,64-65,71-72`、`plsql/prc_rpt_delinq_daily_list.sql:73,85-87` |
| 14 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D10_010 の `v_proc_date`） → `RPT_DELINQ_DAILY_LIST.INS_PROC_DATE` | 1. 前回の処理日の行の翌営業日を、そのまま処理日にする（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集）。 2. そのまま。 | 移送（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:66-78`、`plsql/prc_rpt_delinq_daily_list.sql:33,74` |
| 15 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D10_010 の `v_proc_date`） → `RPT_DELINQ_DAILY_LIST.UPD_PROC_DATE` | 1. 前回の処理日の行の翌営業日を、そのまま処理日にする（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集）。 2. そのまま（登録だけで更新は無いので登録処理日と同じ）。 | 移送（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:66-78`、`plsql/prc_rpt_delinq_daily_list.sql:33,75` |
| 16 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | システム値（シーケンス `SEQ_CTL_RUN_ID` の値） | `SEQ_CTL_RUN_ID.NEXTVAL` → `PKG_CTL_COMMON.START_RUN` の戻り値（D10_010 の `v_run_id`） → `RPT_DELINQ_DAILY_LIST.INS_RUN_ID` | 1. `START_RUN` がシーケンスの次の値を取り、実行管理に記録して返す。失敗すると NULL を返し、`NOT NULL` の違反でエラーになる。 2. そのまま。 D28 | システム値 | `plsql/pkg_ctl_common.sql:125,135-140`、`plsql/prc_rpt_delinq_daily_list.sql:32,76` |
| 17 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | システム値（`SYSTIMESTAMP`） | `SYSTIMESTAMP`（D10_010） → `RPT_DELINQ_DAILY_LIST.UPD_TS` | 1. そのまま。 | システム値 | `plsql/prc_rpt_delinq_daily_list.sql:77` |

`INSERT` の列の並び（`plsql/prc_rpt_delinq_daily_list.sql:57-60`）と値の並び（`:61-77`）を 1 つずつ対にして 17 組とも合う。DDL の列も 17（`ddl/06_rpt.sql:9-25`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 1. 受信・取り込み（D02_020・D03_020・D04_020） | 受信ファイルの行を STG_ の表に入れる。取り込み方（`APPEND`／`TRUNCATE`、`WHEN` で読み飛ばす行）は【不明】（制御ファイルが渡されていない）。読む側はどれも `PROC_DATE = 処理日` の行だけを使う | `PROC_DATE = 処理日` | `shell/load_cif.sh:60-63`、`shell/load_loan.sh:61-65`、`shell/load_acc.sh:62`、`plsql/pkg_dwh_loan_contract.sql:74`、`plsql/prc_dwh_repay_schedule.sql:45`、`plsql/prc_dwh_repay_result.sql:53` |
| 2. 貸出契約（D06_010） | 店ごとに `MERGE`。店の `MERGE` がエラーになると `WHEN OTHERS THEN NULL` で捨て、その店の当日の契約は反映されない（前の値のまま）。全件ファイルに無くなった契約も消さない D6 | 店番ごと、キー `LOAN_NO` | `plsql/pkg_dwh_loan_contract.sql:50-53,56-77,105-107` |
| 3. 返済実績（D06_030） | 当日分を全部登録する（同じキーの行を確かめない） | `PROC_DATE = 処理日` | `plsql/prc_dwh_repay_result.sql:35-53` |
| 4. 返済予定（D06_040） | 回ごとに `MERGE`（キー `LOAN_NO`・`SCHED_NO`）。入金済額・未収額は約定日が処理日 + 31 日以内の回だけ計算し直す。返済実績が 1 行も無い回は、入金済額と未収額が NULL になる（`約定額 − NULL` は NULL）。当日のファイルに無くなった回は消さない D7B8 | `t.LOAN_NO = s.LOAN_NO AND t.SCHED_NO = s.SCHED_NO`、`sc.DUE_DATE <= 処理日 + 31` | `plsql/prc_dwh_repay_schedule.sql:37-62,67-92` |
| 5. 延滞状況日次（D08_010）: 未収の回 | 減る: 約定日が処理日より前で、未収額が 0 より大きい回だけ。未収額が NULL の回（4 の返済実績が無い回）は外れる【事実】。未収額は入金損害金を含まない D7B9 | `s.DUE_DATE < 処理日 AND s.UNPAID_AMT > 0` | `plsql/pkg_delinq_calc.sql:76-78` |
| 6. 延滞状況日次: まとめ | まとまる: 回 1 件 1 行 → 貸出 1 件 1 行 | `GROUP BY s.LOAN_NO` | `plsql/pkg_delinq_calc.sql:79` |
| 7. 延滞状況日次: 契約 | 減る: 契約の状態が `'10'`（実行中）の貸出だけ（内部結合）B24 | `lc.LOAN_NO = u.loan_no AND lc.STATUS_CD = '10'` | `plsql/pkg_delinq_calc.sql:93-95` |
| 8. 延滞状況日次: 延滞区分 | 減る・増える: 延滞区分マスタの範囲と内部結合。範囲に隙間があれば行が落ち、重なれば 2 行になって主キーの重複でエラー D14 | `c.delinq_months_calc >= dc.FROM_MONTHS AND (dc.TO_MONTHS IS NULL OR c.delinq_months_calc < dc.TO_MONTHS)` | `plsql/pkg_delinq_calc.sql:114-116` |
| 9. 延滞状況日次: 当日パーティション | 当日パーティションを切り捨ててから入れる | 処理日 | `plsql/pkg_delinq_calc.sql:37-38,135` |
| 10. 延滞先日報（D10_010）: 起点 | 減る: 延滞状況日次の処理日の行だけ。等号なので処理日に時刻が入ると 1 行も合わない U48 | `d.BASE_DATE = 処理日` | `plsql/prc_rpt_delinq_daily_list.sql:90` |
| 11. 延滞先日報: 顧客（履歴）を外部結合 | 減らない。現在フラグ `'1'` の行が顧客に 2 行以上あれば増え、主キーの重複でエラー U13。顧客番号の形の違い（3.24 の #4）で結び付かない行も外されない | `cu.CUST_NO = d.CUST_NO AND cu.CURRENT_FLG = '1'` | `plsql/prc_rpt_delinq_daily_list.sql:79-81` |
| 12. 延滞先日報: 顧客連絡先・貸出残高日次・融資商品マスタを外部結合 | 減らない・増えない（主キーで 1 行以下） | `ct.CUST_NO = d.CUST_NO AND ct.ADDR_SEQ = 1`、`bl.BASE_DATE = 処理日 AND bl.LOAN_NO = d.LOAN_NO`、`pr.PRODUCT_CD = d.PRODUCT_CD` | `plsql/prc_rpt_delinq_daily_list.sql:82-89`、`ddl/04_dwh.sql:70,168`、`ddl/01_mst.sql:39` |
| 13. 延滞先日報: 死亡・解散 | 外さない（督促リストとは違い、死亡・解散フラグで外す条件は無い）B32 | — | `plsql/prc_rpt_delinq_daily_list.sql:78-90` |
| 14. 延滞先日報: 削除 | 登録の前に当日分の既存行を全部消す。過去の処理日の行は消さずに残る U45 | `BASE_DATE = 処理日` | `plsql/prc_rpt_delinq_daily_list.sql:43-44` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D6、D9、B30、D18、B29、U48、B8、D12、U17、B31、B6、D10、D28 ／ 関わる番号（行の有無）: D6、D7、B8、B9、B24、D14、U48、U13、B32、U45

### 3.25 RPT_COLLECTION_NOTICE（督促リスト）

- **作るジョブとサブプログラム**: `D10_020`（督促リスト）の `PRC_RPT_COLLECTION_NOTICE`（督促リスト作成）。当日分を `DELETE` してから `INSERT … SELECT`（`plsql/prc_rpt_collection_notice.sql:43-44,50-80`）。もとの `MRT_COLLECTION_LIST`（督促対象）は `D09_030` の `PRC_MRT_COLLECTION_LIST`（督促対象抽出）が `TRUNCATE` してから作る（`plsql/prc_mrt_collection_list.sql:45,56-116`。番号の割り当てに無い中間なので、下の表で編集を全部書いた）。そのほかの上流は `D05_010`、`D05_020`、`D06_010`、`D06_030`、`D06_040`、`D07_010`（`PRC_DWH_DEPOSIT_BALANCE`）、`D08_010`。読む側は 3.3 の `PKG_FILE_EXPORT.write_collection` と帳票ロール（`ddl/08_grant.sql:31`）。
- **出力の単位と並び順**: 処理日の督促対象の行（延滞状況日次の全件）のうち、顧客の現在の行の死亡・解散フラグが `'1'` でないもの 1 件につき 1 行。主キーは `BASE_DATE`・`LOAN_NO`（`ddl/06_rpt.sql:65`）。並びは指定なし。
- **レイアウト**: テーブル（`ddl/06_rpt.sql:47-66`）。
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  CAL[(MST_CALENDAR<br/>カレンダー)] --> D01[D01_010<br/>PRC_SET_PROC_DATE] --> PD[(CTL_PROC_DATE<br/>処理日付管理)]
  F04[/ln_contract.dat<br/>貸出契約ファイル/] --> S04[(STG_LN_CONTRACT)] --> D0610[D06_010<br/>PKG_DWH_LOAN_CONTRACT.RUN] --> LC[(DWH_LOAN_CONTRACT<br/>貸出契約)]
  F06[/ln_repay_sched.dat<br/>返済予定ファイル/] --> S06[(STG_LN_REPAY_SCHED)] --> D0640[D06_040<br/>PRC_DWH_REPAY_SCHEDULE]
  F07[/ln_repay_result.dat<br/>返済実績ファイル/] --> S07[(STG_LN_REPAY_RESULT)] --> D0630[D06_030<br/>PRC_DWH_REPAY_RESULT] --> RR[(DWH_REPAY_RESULT<br/>返済実績)] --> D0640
  D0640 --> RS[(DWH_REPAY_SCHEDULE<br/>返済予定)]
  F10[/acc_balance.dat<br/>預金残高ファイル/] --> S10[(STG_ACC_BALANCE)] --> D0710[D07_010<br/>PRC_DWH_DEPOSIT_BALANCE] --> DB[(DWH_DEPOSIT_BALANCE<br/>預金残高日次)]
  F01[/cif_customer.dat<br/>顧客基本ファイル/] --> S01[(STG_CIF_CUSTOMER)] --> D0510[D05_010<br/>PKG_DWH_CUSTOMER.RUN] --> CU[(DWH_CUSTOMER<br/>顧客（履歴）)]
  F02[/cif_address.dat<br/>顧客住所・連絡先ファイル/] --> S02[(STG_CIF_ADDRESS)] --> D0520[D05_020<br/>PRC_DWH_CUSTOMER_CONTACT] --> CT[(DWH_CUSTOMER_CONTACT<br/>顧客連絡先)]
  RS --> D0810[D08_010<br/>PKG_DELINQ_CALC.CALC_DELINQUENCY]
  LC --> D0810
  DC[(MST_DELINQ_CLASS<br/>延滞区分マスタ)] --> D0810
  PD --> D0810 --> DD[(DWH_DELINQUENCY_DAILY<br/>延滞状況日次)]
  DD --> D0930[D09_030<br/>PRC_MRT_COLLECTION_LIST]
  RR --> D0930
  DB --> D0930
  PRM[(CTL_PARAM<br/>パラメータ)] --> D0930
  PD --> D0930 --> ML[(MRT_COLLECTION_LIST<br/>督促対象)]
  ML --> D1020[D10_020<br/>PRC_RPT_COLLECTION_NOTICE]
  CU --> D1020
  CT --> D1020
  PD --> D1020
  SEQ([SEQ_CTL_RUN_ID・SYSTIMESTAMP]) --> D1020
  D1020 --> RC[(RPT_COLLECTION_NOTICE<br/>督促リスト)]
```

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_DATE` | 基準日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D09_030） → `MRT_COLLECTION_LIST.BASE_DATE`（基準日） → `RPT_COLLECTION_NOTICE.BASE_DATE` | 1. 前回の処理日の行の翌営業日を、そのまま処理日にする（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集）。 2. D09_030 が処理日の変数をそのまま入れる（延滞状況日次の基準日ではなく処理日の変数）。 3. 抜き出す条件 `ml.BASE_DATE = 処理日` の行の値をそのまま移送。 | 移送（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:66-78`、`plsql/prc_mrt_collection_list.sql:32,91,116`、`plsql/prc_rpt_collection_notice.sql:33,55,79` |
| 2 | `BRANCH_CD` | 取扱店番 | `VARCHAR2(4)` NOT NULL | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.BRANCH_CD`（取扱店番） → `DWH_LOAN_CONTRACT.BRANCH_CD`（取扱店番。D06_010 の `PKG_DWH_LOAN_CONTRACT.RUN`） → `DWH_DELINQUENCY_DAILY.BRANCH_CD`（取扱店番。D08_010 の `PKG_DELINQ_CALC.CALC_DELINQUENCY`） → `MRT_COLLECTION_LIST.BRANCH_CD`（取扱店番。D09_030 の `PRC_MRT_COLLECTION_LIST`） → `RPT_COLLECTION_NOTICE.BRANCH_CD` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）。 2. 処理日の行を店ごとにそのまま `MERGE`（店の `MERGE` がエラーになると、その店は前の値のまま）。 3. 3.14（`DWH_DELINQUENCY_DAILY`）の `BRANCH_CD` の行のとおり（そのまま）。 4. そのまま（D09_030）。 5. そのまま（D10_020）。 D6 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/pkg_dwh_loan_contract.sql:60,74-75,80,98,105-107`、`plsql/pkg_delinq_calc.sql:85,100`、`plsql/prc_mrt_collection_list.sql:94`、`plsql/prc_rpt_collection_notice.sql:56` |
| 3 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` NOT NULL | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.LOAN_NO`（貸出番号） → `DWH_REPAY_SCHEDULE.LOAN_NO`（貸出番号。D06_040 の `PRC_DWH_REPAY_SCHEDULE`） → `DWH_DELINQUENCY_DAILY.LOAN_NO`（貸出番号。D08_010。`DWH_LOAN_CONTRACT.LOAN_NO`（貸出番号）と一致する行だけ） → `MRT_COLLECTION_LIST.LOAN_NO`（貸出番号。D09_030 の `PRC_MRT_COLLECTION_LIST`） → `RPT_COLLECTION_NOTICE.LOAN_NO` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_repay_sched.ctl` が渡されていない）。 2. `MERGE` のキーとしてそのまま入れる。 3. 3.14（`DWH_DELINQUENCY_DAILY`）の `LOAN_NO` の行のとおり。 4. そのまま（D09_030）。 5. そのまま（D10_020）。 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_dwh_repay_schedule.sql:39,44-47,59`、`plsql/pkg_delinq_calc.sql:72,79,83,93-94,98`、`plsql/prc_mrt_collection_list.sql:92`、`plsql/prc_rpt_collection_notice.sql:57` |
| 4 | `CUST_NAME_KANJI` | 氏名・名称（漢字） | `VARCHAR2(120)` | 受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】）。結び付けるキーは 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）（顧客番号） | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.CUST_NAME_KANJI`（氏名・名称（漢字）） → `DWH_CUSTOMER.CUST_NAME_KANJI`（氏名・名称（漢字）。D05_010 の `PKG_DWH_CUSTOMER.RUN`） → 顧客番号（`MRT_COLLECTION_LIST.CUST_NO`（顧客番号。`DWH_DELINQUENCY_DAILY.CUST_NO` を D09_030 がそのまま写したもの））と現在フラグ `'1'` で外部結合 → `RPT_COLLECTION_NOTICE.CUST_NAME_KANJI` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/cif_customer.ctl` が渡されていない）。 2. 3.10（`DWH_CUSTOMER`）の `CUST_NAME_KANJI` の行のとおり（新しい版にそのまま入れ、現在フラグ `'1'`）。 3. 結び付けるキーは、3.24 の #4（`CUST_NO`）と同じ道すじで作られた延滞状況日次の顧客番号を、D09_030 が `MRT_COLLECTION_LIST.CUST_NO` にそのまま写したもの（`prc_mrt_collection_list.sql:93`）。 4. 督促対象の顧客番号と、顧客（履歴）の現在の行を外部結合し、あればそのまま、無ければ NULL。結合は文字どうしの比べ（`VARCHAR2(10)` どうし）。顧客の側の顧客番号は「10桁、先頭ゼロあり」のまま入る（`ddl/03_stg.sql:29`）が、延滞状況日次の顧客番号は契約の数値の列を通って先頭のゼロが落ちていると考えられる【推測】ので、先頭がゼロの顧客番号では結び付かず NULL になると考えられる【推測】。 D9D9B30 | 移送【推測】（取り込みでの編集は【不明】。結び付かなければ NULL） | `plsql/pkg_dwh_customer.sql:118,137,153-156`、`plsql/prc_rpt_collection_notice.sql:58`、`plsql/prc_mrt_collection_list.sql:93`、`plsql/prc_rpt_collection_notice.sql:73-75` |
| 5 | `CUST_NAME_KANA` | 氏名・名称（カナ） | `VARCHAR2(120)` | 受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】）。結び付けるキーは 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）（顧客番号） | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.CUST_NAME_KANA`（氏名・名称（カナ）） → `DWH_CUSTOMER.CUST_NAME_KANA`（氏名・名称（カナ）。D05_010 の `PKG_DWH_CUSTOMER.RUN`） → 顧客番号（`MRT_COLLECTION_LIST.CUST_NO`（顧客番号。`DWH_DELINQUENCY_DAILY.CUST_NO` を D09_030 がそのまま写したもの））と現在フラグ `'1'` で外部結合 → `RPT_COLLECTION_NOTICE.CUST_NAME_KANA` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/cif_customer.ctl` が渡されていない）。 2. 3.10（`DWH_CUSTOMER`）の `CUST_NAME_KANA` の行のとおり（新しい版にそのまま入れ、現在フラグ `'1'`）。 3. 結び付けるキーは、3.24 の #4（`CUST_NO`）と同じ道すじで作られた延滞状況日次の顧客番号を、D09_030 が `MRT_COLLECTION_LIST.CUST_NO` にそのまま写したもの（`prc_mrt_collection_list.sql:93`）。 4. 督促対象の顧客番号と、顧客（履歴）の現在の行を外部結合し、あればそのまま、無ければ NULL。結合は文字どうしの比べ（`VARCHAR2(10)` どうし）。顧客の側の顧客番号は「10桁、先頭ゼロあり」のまま入る（`ddl/03_stg.sql:29`）が、延滞状況日次の顧客番号は契約の数値の列を通って先頭のゼロが落ちていると考えられる【推測】ので、先頭がゼロの顧客番号では結び付かず NULL になると考えられる【推測】。 D9D9B30 | 移送【推測】（取り込みでの編集は【不明】。結び付かなければ NULL） | `plsql/pkg_dwh_customer.sql:119,138,153-156`、`plsql/prc_rpt_collection_notice.sql:59`、`plsql/prc_mrt_collection_list.sql:93`、`plsql/prc_rpt_collection_notice.sql:73-75` |
| 6 | `TEL_NO` | 電話番号 | `VARCHAR2(15)` | 受信ファイル `cif_address.dat`（HULFT `CDWHR02`、顧客管理）の項目（位置【不明】）。結び付けるキーは 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）（顧客番号） | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.TEL_NO`（電話番号） → `DWH_CUSTOMER_CONTACT.TEL_NO`（電話番号）（D05_020 の `PRC_DWH_CUSTOMER_CONTACT`） → 顧客番号（`MRT_COLLECTION_LIST.CUST_NO`（顧客番号。`DWH_DELINQUENCY_DAILY.CUST_NO` を D09_030 がそのまま写したもの））と住所連番 1 で外部結合 → `RPT_COLLECTION_NOTICE.TEL_NO` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/cif_address.ctl` が渡されていない）。 2. 3.11（`DWH_CUSTOMER_CONTACT`）の `TEL_NO` の行のとおり（そのまま `MERGE`）。 3. 督促対象の顧客番号（`CUST_NAME_KANJI` の行の 3 と同じ）と住所連番 1 で外部結合し、あればそのまま、無ければ NULL。結合は文字どうしの比べ（`VARCHAR2(10)` どうし）。顧客の側の顧客番号は「10桁、先頭ゼロあり」のまま入る（`ddl/03_stg.sql:29`）が、延滞状況日次の顧客番号は契約の数値の列を通って先頭のゼロが落ちていると考えられる【推測】ので、先頭がゼロの顧客番号では結び付かず NULL になると考えられる【推測】。 D9D9B30 | 移送【推測】（取り込みでの編集は【不明】。結び付かなければ NULL） | `plsql/prc_dwh_customer_contact.sql:46-47,56,63,69,81`、`plsql/prc_rpt_collection_notice.sql:60`、`plsql/prc_mrt_collection_list.sql:93`、`plsql/prc_rpt_collection_notice.sql:76-78` |
| 7 | `MOBILE_NO` | 携帯電話番号 | `VARCHAR2(15)` | 受信ファイル `cif_address.dat`（HULFT `CDWHR02`、顧客管理）の項目（位置【不明】）。結び付けるキーは 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）（顧客番号） | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.MOBILE_NO`（携帯電話番号） → `DWH_CUSTOMER_CONTACT.MOBILE_NO`（携帯電話番号）（D05_020 の `PRC_DWH_CUSTOMER_CONTACT`） → 顧客番号（`MRT_COLLECTION_LIST.CUST_NO`（顧客番号。`DWH_DELINQUENCY_DAILY.CUST_NO` を D09_030 がそのまま写したもの））と住所連番 1 で外部結合 → `RPT_COLLECTION_NOTICE.MOBILE_NO` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/cif_address.ctl` が渡されていない）。 2. 3.11（`DWH_CUSTOMER_CONTACT`）の `MOBILE_NO` の行のとおり（そのまま `MERGE`）。 3. 督促対象の顧客番号（`CUST_NAME_KANJI` の行の 3 と同じ）と住所連番 1 で外部結合し、あればそのまま、無ければ NULL。結合は文字どうしの比べ（`VARCHAR2(10)` どうし）。顧客の側の顧客番号は「10桁、先頭ゼロあり」のまま入る（`ddl/03_stg.sql:29`）が、延滞状況日次の顧客番号は契約の数値の列を通って先頭のゼロが落ちていると考えられる【推測】ので、先頭がゼロの顧客番号では結び付かず NULL になると考えられる【推測】。 D9D9B30 | 移送【推測】（取り込みでの編集は【不明】。結び付かなければ NULL） | `plsql/prc_dwh_customer_contact.sql:46-47,57,63,70,81`、`plsql/prc_rpt_collection_notice.sql:61`、`plsql/prc_mrt_collection_list.sql:93`、`plsql/prc_rpt_collection_notice.sql:76-78` |
| 8 | `ADDRESS` | 住所 | `VARCHAR2(400)` | 受信ファイル `cif_address.dat`（HULFT `CDWHR02`、顧客管理）の項目（位置【不明】）（住所1・住所2 の 2 項目）。結び付けるキーは 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）（顧客番号） | 受信ファイル `cif_address.dat` → `STG_CIF_ADDRESS.ADDRESS1`（住所1（都道府県・市区町村））・`STG_CIF_ADDRESS.ADDRESS2`（住所2（番地・建物）） → `DWH_CUSTOMER_CONTACT.ADDRESS1`（住所1）・`DWH_CUSTOMER_CONTACT.ADDRESS2`（住所2）（D05_020 の `PRC_DWH_CUSTOMER_CONTACT`） → 顧客番号（`MRT_COLLECTION_LIST.CUST_NO`（顧客番号。`DWH_DELINQUENCY_DAILY.CUST_NO` を D09_030 がそのまま写したもの））と住所連番 1 で外部結合 → `RPT_COLLECTION_NOTICE.ADDRESS` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/cif_address.ctl` が渡されていない）。 2. 3.11 の `ADDRESS1`・`ADDRESS2` の行のとおり（そのまま `MERGE`）。 3. 督促対象の顧客番号と住所連番 1 で外部結合する。結合は文字どうしの比べ（`VARCHAR2(10)` どうし）。顧客の側の顧客番号は「10桁、先頭ゼロあり」のまま入る（`ddl/03_stg.sql:29`）が、延滞状況日次の顧客番号は契約の数値の列を通って先頭のゼロが落ちていると考えられる【推測】ので、先頭がゼロの顧客番号では結び付かず NULL になると考えられる【推測】。 4. 住所1、半角空白 1 つ、住所2 の順につなぐ（3.24 の #7 と同じ式）。結び付かないときや両方 NULL のときは半角空白 1 つ。最大 401 文字で、400 文字を超えるとエラー。 D18B29D9D9B30 | 編集 | `plsql/prc_dwh_customer_contact.sql:54-55,67-68,80`、`plsql/prc_mrt_collection_list.sql:93`、`plsql/prc_rpt_collection_notice.sql:62,76-78`、`ddl/04_dwh.sql:60-61`、`ddl/06_rpt.sql:55` |
| 9 | `OLDEST_DUE_DATE` | 最も古い未収の約定日 | `DATE` NOT NULL | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）（約定日） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.DUE_YMD`（約定日（YYYYMMDD）） → `DWH_REPAY_SCHEDULE.DUE_DATE`（約定日。D06_040） → `DWH_DELINQUENCY_DAILY.OLDEST_DUE_DATE`（最も古い未収の約定日。D08_010） → `MRT_COLLECTION_LIST.OLDEST_DUE_DATE`（最も古い未収の約定日。D09_030 の `PRC_MRT_COLLECTION_LIST`） → `RPT_COLLECTION_NOTICE.OLDEST_DUE_DATE` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_repay_sched.ctl` が渡されていない）。 2. `TO_DATE(DUE_YMD, 'YYYYMMDD')` で日付にして `MERGE`。 3. 3.14（`DWH_DELINQUENCY_DAILY`）の `OLDEST_DUE_DATE` の行のとおり（約定日が処理日より前で未収額が正の回に絞り、貸出ごとに `MIN`）。 4. そのまま（D09_030）。 5. そのまま（D10_020）。 B8 | 編集 | `plsql/prc_dwh_repay_schedule.sql:41,49,59`、`plsql/pkg_delinq_calc.sql:73,77-79,102`、`plsql/prc_mrt_collection_list.sql:95`、`plsql/prc_rpt_collection_notice.sql:63` |
| 10 | `UNPAID_AMT` | 未収額（円） | `NUMBER(15)` NOT NULL | 受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）（約定元金・約定利息）、受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】）（入金元金・入金利息） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.SCHED_PRINCIPAL`（約定元金（円）） → `DWH_REPAY_SCHEDULE.SCHED_PRINCIPAL`（約定元金（円））（D06_040 の手順 1）、受信ファイル `ln_repay_result.dat` → `STG_LN_REPAY_RESULT.PAY_PRINCIPAL`（入金元金（円）） → `DWH_REPAY_RESULT.PAY_PRINCIPAL`（入金元金（円））（D06_030 の `PRC_DWH_REPAY_RESULT`） → `DWH_REPAY_SCHEDULE.PAID_PRINCIPAL`（入金済元金（円））（D06_040 の手順 2-3） → `DWH_DELINQUENCY_DAILY.UNPAID_PRINCIPAL`（未収元金（円））（D08_010）、受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.SCHED_INTEREST`（約定利息（円）） → `DWH_REPAY_SCHEDULE.SCHED_INTEREST`（約定利息（円））（D06_040 の手順 1）、受信ファイル `ln_repay_result.dat` → `STG_LN_REPAY_RESULT.PAY_INTEREST`（入金利息（円）） → `DWH_REPAY_RESULT.PAY_INTEREST`（入金利息（円））（D06_030 の `PRC_DWH_REPAY_RESULT`） → `DWH_REPAY_SCHEDULE.PAID_INTEREST`（入金済利息（円））（D06_040 の手順 2-3） → `DWH_DELINQUENCY_DAILY.UNPAID_INTEREST`（未収利息（円））（D08_010） → `MRT_COLLECTION_LIST.UNPAID_AMT`（未収額（円）。D09_030 の `PRC_MRT_COLLECTION_LIST`） → `RPT_COLLECTION_NOTICE.UNPAID_AMT` | 1. 3.24 の #11（`UNPAID_PRINCIPAL`）の 1〜5 と、#12（`UNPAID_INTEREST`）の 1〜5 のとおり（3.14（`DWH_DELINQUENCY_DAILY`）の `UNPAID_PRINCIPAL` の行のとおり、同 `UNPAID_INTEREST` の行のとおり）。 2. 未収元金に未収利息を足す（D09_030。丸めなし）。 3. そのまま（D10_020）。 U17B8 | 編集 | `plsql/prc_dwh_repay_schedule.sql:42-43,50-51,75-83,87-88`、`plsql/prc_dwh_repay_result.sql:43-44`、`plsql/pkg_delinq_calc.sql:74-79,106-107`、`plsql/prc_mrt_collection_list.sql:97`、`plsql/prc_rpt_collection_notice.sql:64` |
| 11 | `COLLECTION_STAGE` | 督促段階 | `VARCHAR2(1)` NOT NULL | `CTL_PARAM.PARAM_VALUE`（値。群 `COLLECTION` のキー `STAGE2_DAYS`・`STAGE3_DAYS`・`STAGE4_DAYS`）、固定値 `'1'`〜`'4'`、延滞日数の入口（3.24 の #9 と同じ: `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行）、受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）） | 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.DUE_YMD`（約定日（YYYYMMDD）） → `DWH_REPAY_SCHEDULE.DUE_DATE`（約定日。D06_040） → `DWH_DELINQUENCY_DAILY.OLDEST_DUE_DATE`（最も古い未収の約定日。D08_010）、`MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D08_010） → `DWH_DELINQUENCY_DAILY.DELINQ_DAYS`（延滞日数）、`CTL_PARAM.PARAM_VALUE`（値） → `GET_PARAM`（D09_030） → 境界日数の変数 → `MRT_COLLECTION_LIST.COLLECTION_STAGE`（督促段階（1:電話 2:文書 3:訪問 4:本部移管）。D09_030 の `PRC_MRT_COLLECTION_LIST`） → `RPT_COLLECTION_NOTICE.COLLECTION_STAGE` | 1. 延滞日数は 3.24 の #9 の 1〜4 のとおり（3.14（`DWH_DELINQUENCY_DAILY`）の `DELINQ_DAYS` の行のとおり）。 2. パラメータの 3 つの値を `TO_NUMBER` で数にする。 3. 延滞日数が `STAGE4_DAYS` 以上なら `'4'`、そうでなく `STAGE3_DAYS` 以上なら `'3'`、そうでなく `STAGE2_DAYS` 以上なら `'2'`、それ以外は `'1'`（パラメータが NULL の段は当たらない）。 4. そのまま（D10_020）。 U19U48 | 編集 | `plsql/pkg_ctl_common.sql:98-111`、`plsql/prc_mrt_collection_list.sql:35-37,96,98-103`、`plsql/prc_rpt_collection_notice.sql:65`、`plsql/00_param.sql:24-26` |
| 12 | `PAY_ACC_NO` | 引落口座番号 | `VARCHAR2(10)` | 受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】）（引落口座番号。選ぶ順に入金日・取引通番も使う）、処理日（`MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行）） | 受信ファイル `ln_repay_result.dat` → `STG_LN_REPAY_RESULT.PAY_ACC_NO`（引落口座番号）・`PAY_YMD`（入金日（YYYYMMDD））・`TXN_SEQ`（取引通番） → `DWH_REPAY_RESULT.PAY_ACC_NO`（引落口座番号）・`PAY_DATE`（入金日）・`TXN_SEQ`（取引通番）（D06_030） → 貸出ごとの最新の 1 行（D09_030 の `PRC_MRT_COLLECTION_LIST` の `last_pay`） → `MRT_COLLECTION_LIST.PAY_ACC_NO`（引落口座番号。D09_030 の `PRC_MRT_COLLECTION_LIST`） → `RPT_COLLECTION_NOTICE.PAY_ACC_NO` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_repay_result.ctl` が渡されていない）。 2. 引落口座番号・取引通番はそのまま、入金日は `TO_DATE(PAY_YMD, 'YYYYMMDD')` で日付にして登録（D06_030）。 3. 入金日が `ADD_MONTHS(TRUNC(処理日, 'MM'), -12)` 以後で、貸出番号が当日の延滞状況にある返済実績に絞る（D09_030）。 4. 貸出番号ごとに、入金日の降順、取引通番の降順（文字の順）で 1 番の行を選ぶ。 5. その行の引落口座番号を、延滞状況日次の貸出番号で外部結合する。該当が無ければ NULL。 6. そのまま（D10_020。NULL ならそのまま）。 B26U21 | 編集 | `plsql/prc_dwh_repay_result.sql:39,42,46,52-53`、`plsql/prc_mrt_collection_list.sql:40,72-90,104,111-112`、`plsql/prc_rpt_collection_notice.sql:66` |
| 13 | `DEPOSIT_BAL` | 引落口座残高（円） | `NUMBER(15)` | 受信ファイル `acc_balance.dat`（HULFT `CDWHR10`、勘定系）の項目（位置【不明】）（残高）。結び付けるキーは #12 の入口（引落口座番号） | 受信ファイル `acc_balance.dat` → `STG_ACC_BALANCE.BALANCE`（残高（円））（キー `STG_ACC_BALANCE.ACC_NO`（口座番号（店番＋科目＋口座））、条件 `CLOSE_YMD`（解約日（YYYYMMDD））） → `DWH_DEPOSIT_BALANCE.BALANCE`（残高（円）。D07_010 の `PRC_DWH_DEPOSIT_BALANCE`） → 処理日・`DWH_DEPOSIT_BALANCE.ACC_NO`（口座番号）= #12 の口座番号で外部結合 → `MRT_COLLECTION_LIST.DEPOSIT_BAL`（引落口座残高（円）。D09_030 の `PRC_MRT_COLLECTION_LIST`） → `RPT_COLLECTION_NOTICE.DEPOSIT_BAL` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/acc_balance.ctl` が渡されていない）。 2. 解約日が NULL の口座だけを、`NVL(TO_NUMBER(BALANCE), 0)` で数にして当日パーティションに入れる（D07_010）。 3. 処理日で、口座番号が #12 の引落口座番号の行を外部結合し、残高をそのまま入れる。無ければ NULL（`NVL` は無い）（D09_030）。 4. そのまま（D10_020。NULL ならそのまま）。 B26U21B14B15U10 | 編集 | `plsql/prc_dwh_deposit_balance.sql:44-49,55-57`、`plsql/prc_mrt_collection_list.sql:105,113-115`、`plsql/prc_rpt_collection_notice.sql:67`、`ddl/04_dwh.sql:418` |
| 14 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D10_020 の `v_proc_date`） → `RPT_COLLECTION_NOTICE.INS_PROC_DATE` | 1. 前回の処理日の行の翌営業日を、そのまま処理日にする（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集）。 2. そのまま。 | 移送（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:66-78`、`plsql/prc_rpt_collection_notice.sql:33,68` |
| 15 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日） → `CTL_PROC_DATE.PROC_DATE`（処理日。D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE`（D10_020 の `v_proc_date`） → `RPT_COLLECTION_NOTICE.UPD_PROC_DATE` | 1. 前回の処理日の行の翌営業日を、そのまま処理日にする（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集）。 2. そのまま（登録処理日と同じ）。 | 移送（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:66-78`、`plsql/prc_rpt_collection_notice.sql:33,69` |
| 16 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | システム値（シーケンス `SEQ_CTL_RUN_ID` の値） | `SEQ_CTL_RUN_ID.NEXTVAL` → `PKG_CTL_COMMON.START_RUN` の戻り値（D10_020 の `v_run_id`） → `RPT_COLLECTION_NOTICE.INS_RUN_ID` | 1. `START_RUN` がシーケンスの次の値を取り、実行管理に記録して返す。失敗すると NULL を返し、`NOT NULL` の違反でエラーになる。 2. そのまま。 D28 | システム値 | `plsql/pkg_ctl_common.sql:125,135-140`、`plsql/prc_rpt_collection_notice.sql:32,70` |
| 17 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | システム値（`SYSTIMESTAMP`） | `SYSTIMESTAMP`（D10_020） → `RPT_COLLECTION_NOTICE.UPD_TS` | 1. そのまま。 | システム値 | `plsql/prc_rpt_collection_notice.sql:71` |

`INSERT` の列の並び（`plsql/prc_rpt_collection_notice.sql:51-54`）と値の並び（`:55-71`）を 1 つずつ対にして 17 組とも合う。DDL の列も 17（`ddl/06_rpt.sql:48-64`）。中間の `MRT_COLLECTION_LIST` は、`INSERT` の列（`plsql/prc_mrt_collection_list.sql:57-70`）と値（`:91-109`）が 14 組とも合う（DDL `ddl/05_mrt.sql:260-273`）。そのうち `CUST_NO`（顧客番号）は結合にだけ使い、`DELINQ_DAYS`（延滞日数）・`INS_PROC_DATE`・`UPD_PROC_DATE`・`INS_RUN_ID`・`UPD_TS` は督促リストに写さない。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 1. 受信・取り込み（D02_020・D03_020・D04_020） | 受信ファイルの行を STG_ の表に入れる。取り込み方（`APPEND`／`TRUNCATE`、`WHEN` で読み飛ばす行）は【不明】（制御ファイルが渡されていない）。読む側はどれも `PROC_DATE = 処理日` の行だけを使う | `PROC_DATE = 処理日` | `shell/load_cif.sh:60-63`、`shell/load_loan.sh:61-65`、`shell/load_acc.sh:62`、`plsql/pkg_dwh_loan_contract.sql:74`、`plsql/prc_dwh_repay_schedule.sql:45`、`plsql/prc_dwh_repay_result.sql:53` |
| 2. 貸出契約（D06_010） | 店ごとに `MERGE`。店の `MERGE` がエラーになると `WHEN OTHERS THEN NULL` で捨て、その店の当日の契約は反映されない（前の値のまま）。全件ファイルに無くなった契約も消さない D6 | 店番ごと、キー `LOAN_NO` | `plsql/pkg_dwh_loan_contract.sql:50-53,56-77,105-107` |
| 3. 返済実績（D06_030） | 当日分を全部登録する（同じキーの行を確かめない） | `PROC_DATE = 処理日` | `plsql/prc_dwh_repay_result.sql:35-53` |
| 4. 返済予定（D06_040） | 回ごとに `MERGE`（キー `LOAN_NO`・`SCHED_NO`）。入金済額・未収額は約定日が処理日 + 31 日以内の回だけ計算し直す。返済実績が 1 行も無い回は、入金済額と未収額が NULL になる（`約定額 − NULL` は NULL）。当日のファイルに無くなった回は消さない D7B8 | `t.LOAN_NO = s.LOAN_NO AND t.SCHED_NO = s.SCHED_NO`、`sc.DUE_DATE <= 処理日 + 31` | `plsql/prc_dwh_repay_schedule.sql:37-62,67-92` |
| 5. 延滞状況日次（D08_010）: 未収の回 | 減る: 約定日が処理日より前で、未収額が 0 より大きい回だけ。未収額が NULL の回（4 の返済実績が無い回）は外れる【事実】。未収額は入金損害金を含まない D7B9 | `s.DUE_DATE < 処理日 AND s.UNPAID_AMT > 0` | `plsql/pkg_delinq_calc.sql:76-78` |
| 6. 延滞状況日次: まとめ | まとまる: 回 1 件 1 行 → 貸出 1 件 1 行 | `GROUP BY s.LOAN_NO` | `plsql/pkg_delinq_calc.sql:79` |
| 7. 延滞状況日次: 契約 | 減る: 契約の状態が `'10'`（実行中）の貸出だけ（内部結合）B24 | `lc.LOAN_NO = u.loan_no AND lc.STATUS_CD = '10'` | `plsql/pkg_delinq_calc.sql:93-95` |
| 8. 延滞状況日次: 延滞区分 | 減る・増える: 延滞区分マスタの範囲と内部結合。範囲に隙間があれば行が落ち、重なれば 2 行になって主キーの重複でエラー D14 | `c.delinq_months_calc >= dc.FROM_MONTHS AND (dc.TO_MONTHS IS NULL OR c.delinq_months_calc < dc.TO_MONTHS)` | `plsql/pkg_delinq_calc.sql:114-116` |
| 9. 延滞状況日次: 当日パーティション | 当日パーティションを切り捨ててから入れる | 処理日 | `plsql/pkg_delinq_calc.sql:37-38,135` |
| 10. 督促対象（D09_030）: 前回分 | 表の全件を `TRUNCATE` で消す（当日分だけ持つ） | — | `plsql/prc_mrt_collection_list.sql:45` |
| 11. 督促対象: 引落口座の別の流れ | 減る: 返済実績を入金日が処理月の月初日の 12 か月前の月初日以後で、当日の延滞状況にある貸出だけに絞る。まとまる: 貸出ごとに最新の 1 行 B26U21 | `rr.PAY_DATE >= ADD_MONTHS(TRUNC(処理日,'MM'),-12) AND rr.LOAN_NO IN (当日の延滞状況)`、`ROW_NUMBER() … = 1` | `plsql/prc_mrt_collection_list.sql:40,72-90` |
| 12. 督促対象: 起点 | 減る: 延滞状況日次の処理日の行だけ。延滞日数などで外す条件は無く、全件が入る B25 | `d.BASE_DATE = 処理日` | `plsql/prc_mrt_collection_list.sql:110,116` |
| 13. 督促対象: 引落口座・預金残高を外部結合 | 増えない（11 の結果は貸出 1 件に 1 行以下、預金残高は主キー `BASE_DATE, ACC_NO`） | `lp.loan_no = d.LOAN_NO`、`db.BASE_DATE = 処理日 AND db.ACC_NO = lp.pay_acc_no` | `plsql/prc_mrt_collection_list.sql:111-115`、`ddl/04_dwh.sql:418` |
| 14. 督促リスト（D10_020）: 起点 | 減る: 督促対象の処理日の行だけ U48 | `ml.BASE_DATE = 処理日` | `plsql/prc_rpt_collection_notice.sql:79` |
| 15. 督促リスト: 顧客（履歴）・顧客連絡先を外部結合 | 減らない。現在の行が 2 行以上ある顧客がいれば増え、主キーの重複でエラー U13 | `cu.CUST_NO = ml.CUST_NO AND cu.CURRENT_FLG = '1'`、`ct.CUST_NO = ml.CUST_NO AND ct.ADDR_SEQ = 1` | `plsql/prc_rpt_collection_notice.sql:73-78` |
| 16. 督促リスト: 死亡・解散を外す | 減る: 現在の行の死亡・解散フラグが `'1'` の行を外す。現在の行が見つからない行は `NVL` で `'0'` になり残る。督促対象の顧客番号は先頭のゼロが落ちていると考えられる【推測】ので、先頭がゼロの顧客は死亡・解散でも外れずに載ると考えられる【推測】D9D9B30 | `NVL(cu.DECEASED_FLG, '0') <> '1'` | `plsql/prc_rpt_collection_notice.sql:80`、`plsql/prc_mrt_collection_list.sql:93`、`plsql/pkg_delinq_calc.sql:84,99` |
| 17. 督促リスト: 削除 | 登録の前に当日分の既存行を全部消す。過去の処理日の行は残る U45 | `BASE_DATE = 処理日` | `plsql/prc_rpt_collection_notice.sql:43-44` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D6、D9、B30、D18、B29、B8、U17、U19、U48、B26、U21、B14、B15、U10、D28 ／ 関わる番号（行の有無）: D6、D7、B8、B9、B24、D14、B26、U21、B25、U48、U13、D9、B30、U45、D30

### 3.26 RPT_RISK_LOAN_M（リスク管理債権（当局向け））

- **作るジョブとサブプログラム**: `M04_010`（`PKG_RPT_RISK_LOAN.RUN('M04_010')`、`jobnet/CDWH_MONTH_RPT.txt:137-143`）。`RUN`（`plsql/pkg_rpt_risk_loan.sql:153-191`）が `delete_month`（`:42-49`）で対象月の行を消し、`check_rating`（`:55-83`。警告だけ）の後、`insert_report`（`:88-148`）で登録する。前段: `M01_010` `PRC_LOAN_MONTH_END`（`DWH_LOAN_MONTH_END`）、`M02_040` `PKG_OBLIGOR_RATING`（`DWH_OBLIGOR_RATING`）。どちらの終わりも JP1 では待たない（下の「行の絞り込み」の最後の段）。
- **出力の単位と並び順**: 対象月 1 つにつき、法人個人区分ごとに 1 行と、合計行（`CORP_INDIV_KBN = '0'`）1 行（`GROUP BY ROLLUP`。`:126,146`）。主キー `(BASE_MONTH, CORP_INDIV_KBN)`（`ddl/06_rpt.sql:99`）。並び順は無し。
- **レイアウト**: —
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  F1[/ln_balance.dat CDWHR05/] --> S1[(STG_LN_BALANCE)]
  F2[/ln_contract.dat CDWHR04/] --> S2[(STG_LN_CONTRACT)]
  F3[/ln_repay_sched.dat CDWHR06/] --> S3[(STG_LN_REPAY_SCHED)]
  F4[/ln_repay_result.dat CDWHR07/] --> S4[(STG_LN_REPAY_RESULT)]
  F5[/sin_rating.csv CDWHR12/] --> S5[(STG_SIN_RATING_EXT)]
  S1 --> J1[D06_020 PRC_DWH_LOAN_BALANCE] --> D1[(DWH_LOAN_BALANCE_DAILY)]
  S2 --> J2[D06_010 PKG_DWH_LOAN_CONTRACT.RUN] --> D2[(DWH_LOAN_CONTRACT)]
  S4 --> J3[D06_030 PRC_DWH_REPAY_RESULT] --> D3[(DWH_REPAY_RESULT)]
  S3 --> J4[D06_040 PRC_DWH_REPAY_SCHEDULE]
  D3 --> J4 --> D4[(DWH_REPAY_SCHEDULE)]
  D4 --> J5[D08_010 PKG_DELINQ_CALC]
  D2 --> J5
  M1[(MST_DELINQ_CLASS)] --> J5 --> D5[(DWH_DELINQUENCY_DAILY)]
  D1 --> J6[M01_010 PRC_LOAN_MONTH_END]
  D2 --> J6
  D5 --> J6
  M2[(MST_PRODUCT)] --> J6
  J6 --> D6[(DWH_LOAN_MONTH_END)]
  S5 --> J7[M02_020 PRC_STG_SIN_RATING_LOAD] --> D7[(STG_SIN_RATING)]
  D7 --> J8[M02_040 PKG_OBLIGOR_RATING.BUILD_RATING]
  D6 --> J8 --> D8[(DWH_OBLIGOR_RATING)]
  D8 --> J9[M04_010 PKG_RPT_RISK_LOAN.insert_report]
  D6 --> J9
  M3[(MST_OBLIGOR_CLASS)] --> J9
  A1([処理日・対象月 CTL_PROC_DATE]) --> J9
  A2([実行ID START_RUN・SYSTIMESTAMP]) --> J9
  J9 --> R1[(RPT_RISK_LOAN_M)]
```

#### 道すじの記号（この節の表で使う。どれも入口から書いてある）

- 【BAL】 `受信ファイル ln_balance.dat → STG_LN_BALANCE.PRINCIPAL_BAL（元金残高（円））・ACCRUED_INT（未収利息（円）） → DWH_LOAN_BALANCE_WK.PRINCIPAL_BAL・ACCRUED_INT（D06_020 PRC_DWH_LOAN_BALANCE） → DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL・ACCRUED_INT（同、当日パーティションの交換） → DWH_LOAN_MONTH_END.PRINCIPAL_BAL・ACCRUED_INT（M01_010 PRC_LOAN_MONTH_END） → loan_disc.claim_amt（M04_010 insert_report）`
- 【CUST】 `受信ファイル ln_contract.dat → STG_LN_CONTRACT.CUST_NO（顧客番号、VARCHAR2(10)） → DWH_LOAN_CONTRACT.CUST_NO（顧客番号、NUMBER(10)。D06_010 PKG_DWH_LOAN_CONTRACT.RUN） → DWH_LOAN_MONTH_END.CUST_NO（顧客番号。M01_010）`
- 【CORP】 `受信ファイル ln_contract.dat → STG_LN_CONTRACT.PRODUCT_CD（融資商品コード） → DWH_LOAN_CONTRACT.PRODUCT_CD（D06_010） → MST_PRODUCT.CORP_INDIV_KBN（法人個人区分（1:法人 2:個人）。PRODUCT_CD で引く） → DWH_LOAN_MONTH_END.CORP_INDIV_KBN（法人個人区分。M01_010） → loan_disc.corp_kbn（M04_010）`
- 【DLQ】 `受信ファイル ln_repay_sched.dat → STG_LN_REPAY_SCHED.DUE_YMD（約定日（YYYYMMDD））・SCHED_PRINCIPAL（約定元金（円））・SCHED_INTEREST（約定利息（円）） → DWH_REPAY_SCHEDULE.DUE_DATE・SCHED_PRINCIPAL・SCHED_INTEREST（D06_040 PRC_DWH_REPAY_SCHEDULE、1 回目の MERGE）`、`受信ファイル ln_repay_result.dat → STG_LN_REPAY_RESULT.PAY_PRINCIPAL（入金元金（円））・PAY_INTEREST（入金利息（円）） → DWH_REPAY_RESULT.PAY_PRINCIPAL・PAY_INTEREST（D06_030 PRC_DWH_REPAY_RESULT）`、この 2 つ → `DWH_REPAY_SCHEDULE.UNPAID_AMT（未収額（円）。D06_040 の 2 回目の MERGE）`、これと `受信ファイル ln_contract.dat → STG_LN_CONTRACT.STATUS_CD（契約状態） → DWH_LOAN_CONTRACT.STATUS_CD（D06_010）`・`MST_DELINQ_CLASS`・処理日 → `DWH_DELINQUENCY_DAILY.DELINQ_3M_FLG（三月以上延滞フラグ（1:該当）。D08_010 PKG_DELINQ_CALC） → DWH_LOAN_MONTH_END.DELINQ_3M_FLG（三月以上延滞フラグ。M01_010） → loan_disc.dlq3m_flg（M04_010）`
- 【RST】 `受信ファイル ln_contract.dat → STG_LN_CONTRACT.RESTRUCT_FLG（条件変更フラグ（1:貸出条件緩和あり）） → DWH_LOAN_CONTRACT.RESTRUCT_FLG（D06_010） → DWH_LOAN_MONTH_END.RESTRUCT_FLG（条件変更フラグ。M01_010） → loan_disc.rst_flg（M04_010）`
- 【CLS】 `sin_rating.csv（/cdwh/recv/sin/） → /cdwh/recv/sin_rating.csv（M02_020 load_sin.sh の cp -p） → STG_SIN_RATING_EXT.CUST_NO（顧客番号）・OBLIGOR_CLASS（債務者区分）（外部表） → STG_SIN_RATING.CUST_NO・OBLIGOR_CLASS・LOAD_SEQ（取込レコード番号）（M02_020 PRC_STG_SIN_RATING_LOAD） → DWH_OBLIGOR_RATING.OBLIGOR_CLASS（債務者区分（補正後）。M02_040 PKG_OBLIGOR_RATING.BUILD_RATING）`。BUILD_RATING には【CUST】【DLQ】【RST】の `DWH_LOAN_MONTH_END` の列と、前月の `DWH_OBLIGOR_RATING.OBLIGOR_CLASS`（前月に同じ道すじで作った値）が合流する
- 【DISC】 【CLS】の当月・前月の `DWH_OBLIGOR_RATING.OBLIGOR_CLASS` → `MST_OBLIGOR_CLASS.DISCLOSURE_CLASS（開示債権区分（1:破産更生等 2:危険 3:要管理 4:正常））` で引く → `loan_disc.disc_cls（M04_010 insert_report）`。`DWH_OBLIGOR_RATING.CUST_NO` との突き合わせは【CUST】の `DWH_LOAN_MONTH_END.CUST_NO`
- 【DATE】 `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE（D01_010 の PRC_SET_PROC_DATE） → GET_PROC_DATE`
- 【MONTH】 `MST_CALENDAR.MONTH_END_BIZ_FLG・新しい処理日 → CTL_PROC_DATE.PROC_MONTH（D01_010 の PRC_SET_PROC_DATE。月末営業日の日だけ変わる） → GET_PROC_MONTH`

#### 編集の記号（同じ編集が何度も出るので、この節の表ではこの記号で指す。中身は通った順）

- 〈債権額〉: (1) 取り込み【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl` が渡されていない）。(2) 3.13（DWH_LOAN_BALANCE_DAILY）の `PRINCIPAL_BAL`・`ACCRUED_INT` の行のとおり（`TO_NUMBER(…)` → `NVL(…,0)`、作業表に入れて当日パーティションと交換）。(3) `PRC_LOAN_MONTH_END` が処理日（＝月末営業日）の行の値をそのまま移す（`plsql/prc_loan_month_end.sql:88-89,115`）。(4) 貸出ごとに `PRINCIPAL_BAL + ACCRUED_INT`（丸めなし）（`plsql/pkg_rpt_risk_loan.sql:104`）。
- 〈顧客番号〉: (1) 取り込み【不明】（`/cdwh/ctl/ln_contract.ctl`）。(2) 3.12（DWH_LOAN_CONTRACT）の `CUST_NO` の行のとおり（文字を `NUMBER(10)` の列に入れるので暗黙に数値になり、先頭の 0 が消える）。(3) `LPAD(TO_CHAR(…),10,'0')` で 10 桁の文字に戻す（`plsql/prc_loan_month_end.sql:83`）D9D6。
- 〈延滞フラグ〉（貸出ごと）: (1) 取り込み【不明】（`/cdwh/ctl/ln_repay_sched.ctl`・`ln_repay_result.ctl`・`ln_contract.ctl`）。(2) `DWH_REPAY_SCHEDULE.DUE_DATE = TO_DATE(DUE_YMD,'YYYYMMDD')`、`SCHED_PRINCIPAL`・`SCHED_INTEREST = NVL(TO_NUMBER(…),0)`（`plsql/prc_dwh_repay_schedule.sql:41-43`）。(3) `DWH_REPAY_RESULT.PAY_PRINCIPAL`・`PAY_INTEREST = NVL(TO_NUMBER(…),0)`（`plsql/prc_dwh_repay_result.sql:43-44`）。(4) 約定日 ≦ 処理日 + 31 の回だけ、`UNPAID_AMT = (SCHED_PRINCIPAL + SCHED_INTEREST) − (同じ貸出・回次の PAY_PRINCIPAL の全行の合計 + PAY_INTEREST の全行の合計)`。返済実績が 1 行も無い回は NULL（`plsql/prc_dwh_repay_schedule.sql:73,75-83,89`）。(5) `PKG_DELINQ_CALC`: `DUE_DATE < 処理日 AND UNPAID_AMT > 0` の回の `MIN(DUE_DATE)` を貸出ごとに取り（`plsql/pkg_delinq_calc.sql:70-80`）、契約状態 `'10'` の契約とだけ結び（`:93-95`）、延滞日数 = 処理日 − 最も古い約定日（`:90`）、`>= 90` なら `'1'`、それ以外は `'0'`（`:108`）。延滞区分マスタの範囲に当たらない貸出は行ができない（`:114-116`）。ここまで 3.14（DWH_DELINQUENCY_DAILY）の `DELINQ_3M_FLG` の行のとおり。(6) `PRC_LOAN_MONTH_END` が、処理日（月末営業日）の延滞状況日次を貸出番号で外部結合し（`plsql/prc_loan_month_end.sql:112-114`）、無ければ `NVL(…,'0')`（`:92`）D13D14B24U17U48D7B8B9D6。
- 〈条件変更フラグ〉（貸出ごと）: (1) 取り込み【不明】（`/cdwh/ctl/ln_contract.ctl`）。(2) 3.12 の `RESTRUCT_FLG` の行のとおり（`NVL(…,'0')`）。(3) `PRC_LOAN_MONTH_END` がそのまま移す（`plsql/prc_loan_month_end.sql:93`）D6B42。
- 〈債務者区分〉（顧客ごと。`DWH_OBLIGOR_RATING.OBLIGOR_CLASS`）: (1) 外部表 `STG_SIN_RATING_EXT` が `sin_rating.csv` を読む（シフト JIS、見出し 1 行を飛ばす、カンマ区切り。`ddl/03_stg.sql:303-327`）。(2) `PRC_STG_SIN_RATING_LOAD` が `BASE_YM` = 対象月、`CUST_NO` が 10 桁の数字、`OBLIGOR_CLASS` が `MST_OBLIGOR_CLASS` にある行だけを、値はそのまま `STG_SIN_RATING` に入れ、`LOAD_SEQ` に `ROWNUM` を振る（`plsql/prc_stg_sin_rating_load.sql:35,43-58`）。(3) `BUILD_RATING`: 同じ顧客の行が複数あれば `LOAD_SEQ` の大きい行（`plsql/pkg_obligor_rating.sql:74-89`）。(4) 対象先は当月の `DWH_LOAN_MONTH_END` にいる顧客。顧客ごとに、その貸出の〈延滞フラグ〉の `MAX`、〈条件変更フラグ〉の `MAX`（`:65-73`）。(5) `COALESCE(査定の区分, 前月の DWH_OBLIGOR_RATING.OBLIGOR_CLASS, 固定値 '10')`（`:90-96,104`）。(6) (5) が `'10'`・`'20'` で、(4) のどちらかが `'1'` なら固定値 `'30'`、それ以外は (5)（`:115-120`）B41B42B43U16B1。
- 〈開示債権区分〉（貸出ごと）: (1) 〈顧客番号〉〈債務者区分〉。(2) 当月の `DWH_OBLIGOR_RATING` に顧客があれば、その区分の `MST_OBLIGOR_CLASS.DISCLOSURE_CLASS`、無く前月にあれば前月の区分の `DISCLOSURE_CLASS`、どちらも無ければ固定値 `'4'`（`c_default_disc`。`plsql/pkg_rpt_risk_loan.sql:37,107-122`）B52U38。

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` NOT NULL | `MST_CALENDAR.MONTH_END_BIZ_FLG` と新しい処理日（`MST_CALENDAR.NEXT_BIZ_DATE`） | 【MONTH】 → `v_month` → `p_month` → `RPT_RISK_LOAN_M.BASE_MONTH`（M04_010） | 1. 月末営業日の日に、新しい処理日を `TRUNC(…,'MM')`（それ以外の日は前の値のまま）（`plsql/prc_set_proc_date.sql:84-87`）。2. `GET_PROC_MONTH` で読み（`plsql/pkg_ctl_common.sql:82-90`）、そのまま入れる | 編集 | `plsql/pkg_rpt_risk_loan.sql:125,166,181` |
| 2 | `CORP_INDIV_KBN` | 法人個人区分（0:合計） | `VARCHAR2(1)` NOT NULL | `MST_PRODUCT.CORP_INDIV_KBN`（法人個人区分（1:法人 2:個人））（マスタ）、受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）`PRODUCT_CD`、固定値 `'0'` | 【CORP】 → `GROUP BY ROLLUP` → `RPT_RISK_LOAN_M.CORP_INDIV_KBN` | 1. 取り込み【不明】（`/cdwh/ctl/ln_contract.ctl`）。2. 3.12 の `PRODUCT_CD` の行のとおり（移送）。3. `PRC_LOAN_MONTH_END` が融資商品マスタを内部結合して `MST_PRODUCT.CORP_INDIV_KBN` を入れる（`plsql/prc_loan_month_end.sql:86,107-108`）。4. 法人個人区分でまとめ、区分ごとの行はその値、`ROLLUP` の合計行（`GROUPING = 1`）は固定値 `'0'`（`plsql/pkg_rpt_risk_loan.sql:126,146`）U42D6 | 移送【推測】（取り込みでの編集は【不明】）／固定値（合計行） | `plsql/pkg_rpt_risk_loan.sql:103,126,146` |
| 3 | `BANKRUPT_ETC_AMT` | 破産更生債権及びこれらに準ずる債権（円） | `NUMBER(15)` NOT NULL | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）`PRINCIPAL_BAL`・`ACCRUED_INT`、`sin_rating.csv`（`/cdwh/recv/sin/`、HULFT `CDWHR12`、審査システム）の 1 列目 `CUST_NO`・3 列目 `OBLIGOR_CLASS`、受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）`CUST_NO`・`RESTRUCT_FLG`・`STATUS_CD`・`PRODUCT_CD`、受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）`DUE_YMD`・`SCHED_PRINCIPAL`・`SCHED_INTEREST`、受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】）`PAY_PRINCIPAL`・`PAY_INTEREST`、`MST_OBLIGOR_CLASS.DISCLOSURE_CLASS`・`MST_DELINQ_CLASS`・`MST_PRODUCT.CORP_INDIV_KBN`（マスタ）、固定値 `'10'`・`'30'`・`'4'` | 【BAL】、【DISC】（【CLS】【CUST】【DLQ】【RST】を含む）、【CORP】（まとめる単位） → `RPT_RISK_LOAN_M.BANKRUPT_ETC_AMT` | 1. 〈債権額〉。2. 〈開示債権区分〉。3. 開示債権区分が `'1'` の貸出の債権額を、法人個人区分ごと（と合計行）に `SUM`。それ以外の貸出は 0 を足す（`plsql/pkg_rpt_risk_loan.sql:127,146`）（B69） | 編集 | `plsql/pkg_rpt_risk_loan.sql:104,107-123,127,146` |
| 4 | `DOUBTFUL_AMT` | 危険債権（円） | `NUMBER(15)` NOT NULL | #3 と同じもの（受信ファイル `ln_balance.dat`・`ln_contract.dat`・`ln_repay_sched.dat`・`ln_repay_result.dat`（HULFT `CDWHR05`・`04`・`06`・`07`、融資システム）の上の項目、`sin_rating.csv`（HULFT `CDWHR12`、審査システム）の `CUST_NO`・`OBLIGOR_CLASS`、上のマスタ 3 つ、固定値 `'10'`・`'30'`・`'4'`） | 【BAL】、【DISC】、【CORP】 → `RPT_RISK_LOAN_M.DOUBTFUL_AMT` | 1. 〈債権額〉。2. 〈開示債権区分〉。3. 開示債権区分が `'2'` の貸出の債権額を `SUM`（`:128`）（B69） | 編集 | `plsql/pkg_rpt_risk_loan.sql:104,107-123,128,146` |
| 5 | `DELINQ_3M_AMT` | 三月以上延滞債権（円） | `NUMBER(15)` NOT NULL | #3 と同じもの（同上） | 【BAL】、【DISC】、【DLQ】、【CORP】 → `RPT_RISK_LOAN_M.DELINQ_3M_AMT` | 1. 〈債権額〉。2. 〈開示債権区分〉。3. 〈延滞フラグ〉（債務者の単位ではなく、その貸出のフラグ）。4. 開示債権区分が `'3'`・`'4'` で、延滞フラグが `'1'` の貸出の債権額を `SUM`（`:129-131`）（B69） | 編集 | `plsql/pkg_rpt_risk_loan.sql:104-105,107-123,129-131,146` |
| 6 | `RESTRUCT_AMT` | 貸出条件緩和債権（円） | `NUMBER(15)` NOT NULL | #3 と同じもの（同上） | 【BAL】、【DISC】、【DLQ】、【RST】、【CORP】 → `RPT_RISK_LOAN_M.RESTRUCT_AMT` | 1. 〈債権額〉。2. 〈開示債権区分〉。3. 〈延滞フラグ〉。4. 〈条件変更フラグ〉（その貸出のフラグ）。5. 開示債権区分が `'3'`・`'4'`、延滞フラグが `'1'` でない、条件変更フラグが `'1'` の貸出の債権額を `SUM`（`:132-135`）（B69） | 編集 | `plsql/pkg_rpt_risk_loan.sql:104-106,107-123,132-135,146` |
| 7 | `NORMAL_AMT` | 正常債権（円） | `NUMBER(15)` NOT NULL | #3 と同じもの（同上） | 【BAL】、【DISC】、【DLQ】、【RST】、【CORP】 → `RPT_RISK_LOAN_M.NORMAL_AMT` | 1〜4. #6 と同じ。5. 開示債権区分が `'3'`・`'4'`、延滞フラグも条件変更フラグも `'1'` でない貸出の債権額を `SUM`（`:136-139`）。要管理先（開示債権区分 `'3'`）の貸出でも、その貸出に延滞・条件変更のフラグが無ければここに入る（B69） | 編集 | `plsql/pkg_rpt_risk_loan.sql:104-106,107-123,136-139,146` |
| 8 | `TOTAL_AMT` | 合計（円） | `NUMBER(15)` NOT NULL | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）`PRINCIPAL_BAL`・`ACCRUED_INT`（まとめる単位は `MST_PRODUCT.CORP_INDIV_KBN` と `ln_contract.dat` の `PRODUCT_CD`） | 【BAL】、【CORP】 → `RPT_RISK_LOAN_M.TOTAL_AMT` | 1. 〈債権額〉。2. 区分によらず全部の貸出の債権額を `SUM`（`:140`）（B70） | 編集 | `plsql/pkg_rpt_risk_loan.sql:104,140,146` |
| 9 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（`CAL_DATE` が前回の処理日の行） | 【DATE】 → `v_proc_date` → `p_proc_date` → `RPT_RISK_LOAN_M.INS_PROC_DATE` | そのまま（`plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:66-74`） | 移送 | `plsql/pkg_rpt_risk_loan.sql:141,165,181` |
| 10 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | 同上 | 同上 → `RPT_RISK_LOAN_M.UPD_PROC_DATE` | そのまま | 移送 | `:142,165,181` |
| 11 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `PKG_CTL_COMMON.START_RUN` の戻り値（実行ID） | `START_RUN → v_run_id → p_run_id → RPT_RISK_LOAN_M.INS_RUN_ID` | そのまま（`START_RUN` が失敗すると NULL で、登録はエラー） | システム値 | `:143,164,181` |
| 12 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | `SYSTIMESTAMP → RPT_RISK_LOAN_M.UPD_TS` | — | システム値 | `:144` |

DDL の 12 列（`ddl/06_rpt.sql:87-98`）と照らして漏れは無い。`INSERT` の列の並び（`:97-99`）と値の並び（`:125-144`）を対にして確かめた。各金額の「関わる番号」は、項目の欄に書いた〈…〉の記号の中の番号をすべて含む。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 貸出の月末残高を作る（M01_010） | 処理日（月末営業日）の残高の行を起点に、契約・融資商品マスタと内部結合（無ければ落ちる）、顧客の現在の行と延滞状況日次は外部結合。元金残高 0 で契約状態 `'10'` 以外の貸出を外す。先にパーティションを `TRUNCATE` するので、失敗すると空のまま残るD17B38U31U13B6 | `b.BASE_DATE = 処理日`、`NOT (PRINCIPAL_BAL = 0 AND STATUS_CD <> '10')` | `plsql/prc_loan_month_end.sql:48-49,104-116` |
| 月末営業日の確かめ（M01_010） | 処理日の月と対象月が違えば登録しない（-20121） | `GET_PROC_MONTH <> TRUNC(処理日,'MM')` | `plsql/prc_loan_month_end.sql:37-43` |
| 対象月の既存行を消す | 減る（対象月の行を全部） | `BASE_MONTH = 対象月` | `plsql/pkg_rpt_risk_loan.sql:47-48,175` |
| 対象月の貸出を読む | 減る（ほかの月を外す） | `me.BASE_MONTH = 対象月` | `:123` |
| 債務者区分を結ぶ | 行は変わらない（外部結合。`DWH_OBLIGOR_RATING` の主キーが `(BASE_MONTH, CUST_NO)` なので 2 行にならない） | `CUST_NO`、当月・前月 | `:113-122`、`ddl/04_dwh.sql:482` |
| まとめる | まとまる（貸出 1 行 → 法人個人区分 1 行）。増える（合計行 1 行）U42 | `GROUP BY ROLLUP (corp_kbn)` | `:146` |
| 対象月の貸出が 0 行 | 0 行になるか、合計行だけ 1 行できるかは【不明】B53 | — | `:146` |
| 前段との順序（JP1） | `JN_M04_RPT_REG`（21:00 開始）と `JN_M02_RATING` の間に矢印が無く、`CDWH_MONTH_END` の終わりも待たない。`DWH_LOAN_MONTH_END` ができていれば行は変わらない（できていなければ上の段のとおり 0 行または【不明】）。`DWH_OBLIGOR_RATING` の当月分が未作成、または `M02_040` が実行中（`TRUNCATE` は確定済み・登録は未確定）なら、行は同じで金額の振り分けが前月の区分か `'4'` になる（値は 〈開示債権区分〉）U38U37D17D2 | `ar=` が無い、`st=1,21:00` | `jobnet/CDWH_MONTH_RPT.txt:5-6,11-12,16-19,125-126`、`plsql/pkg_obligor_rating.sql:157-158,169` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: U38、B42、B52、U42、B41、B42、B43、U16、B1、D13、D14、B24、U17、U48、D6、D7、D9、B8、B9、B69、B70 ／ 関わる番号（行の有無）: D17、B38、U31、U13、B6、U38、U42、B53、U37、D2

### 3.27 RPT_SELF_ASSESS_M（自己査定集計（当局向け））

- **作るジョブとサブプログラム**: `M04_020`（`PRC_RPT_SELF_ASSESS`、`jobnet/CDWH_MONTH_RPT.txt:150-156`）。対象月の `MRT_PROVISION_BASE_M` を数え、0 件なら警告 `RPT0201` を残して続ける（`plsql/prc_rpt_self_assess.sql:35-46`）。対象月の行を消して（`:50-51`）、登録する（`:56-73`）。前段: `M02_050` `PKG_MRT_PROVISION_BASE`（`MRT_PROVISION_BASE_M`）、その前に `M02_040`（`DWH_OBLIGOR_RATING`）、`M01_010`・`M01_020`（`DWH_LOAN_MONTH_END`・`DWH_COLLATERAL_ALLOC`）。どれの終わりも JP1 では待たない。
- **出力の単位と並び順**: 対象月 1 つ・債務者区分 1 つにつき 1 行（主キー `(BASE_MONTH, OBLIGOR_CLASS)`、`ddl/06_rpt.sql:127`）。並び順は無し。
- **レイアウト**: —
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  D6[(DWH_LOAN_MONTH_END)] --> J10[M01_020 PRC_COLLATERAL_ALLOC]
  F6[/ln_collateral.dat CDWHR08/] --> S6[(STG_LN_COLLATERAL)] --> J11[D06_050 PRC_DWH_COLLATERAL] --> D9[(DWH_COLLATERAL)]
  F7[/ln_guarantee.dat CDWHR09/] --> S7[(STG_LN_GUARANTEE)] --> J12[D06_060 PRC_DWH_GUARANTEE] --> D10[(DWH_GUARANTEE)]
  D9 --> J10
  D10 --> J10
  M4[(MST_COLLATERAL_TYPE)] --> J10
  J10 --> D11[(DWH_COLLATERAL_ALLOC)]
  D6 --> J13[M02_050 PKG_MRT_PROVISION_BASE.BUILD_BASE]
  D11 --> J13
  D8[(DWH_OBLIGOR_RATING)] --> J13
  M5[(MST_PROVISION_RATE)] --> J13
  J13 --> D12[(MRT_PROVISION_BASE_M)]
  D12 --> J14[M04_020 PRC_RPT_SELF_ASSESS]
  A1([処理日・対象月 CTL_PROC_DATE]) --> J14
  A2([実行ID START_RUN・SYSTIMESTAMP]) --> J14
  J14 --> R2[(RPT_SELF_ASSESS_M)]
```

`DWH_LOAN_MONTH_END` と `DWH_OBLIGOR_RATING` までの上流は 3.26 の図のとおり。

#### 道すじの記号（この節の表で使う）

- 【BAL】【CUST】【DLQ】【RST】【CLS】【DATE】【MONTH】: 3.26 の定義のとおり（入口から `DWH_LOAN_MONTH_END`・`DWH_OBLIGOR_RATING`・処理日・対象月まで）。
- 【SEC】 `受信ファイル ln_collateral.dat → STG_LN_COLLATERAL.COLLATERAL_NO（担保番号）・LOAN_NO（貸出番号）・COLLATERAL_TYPE_CD（担保種類コード）・APPRAISAL_AMT（評価額（円））・SENIOR_CLAIM_AMT（先順位債権額（円）） → DWH_COLLATERAL（D06_050 PRC_DWH_COLLATERAL）`、`MST_COLLATERAL_TYPE.HAIRCUT_RATE（掛目）・PRIORITY（保全充当順位）`、`受信ファイル ln_guarantee.dat → STG_LN_GUARANTEE.GUARANTEE_NO（保証番号）・LOAN_NO・GUARANTOR_KBN（保証人区分）・GUARANTEE_AMT（保証金額（円））・EFF_FROM_YMD・EFF_TO_YMD → DWH_GUARANTEE（D06_060 PRC_DWH_GUARANTEE）`、【BAL】の `DWH_LOAN_MONTH_END`、【MONTH】 → `DWH_COLLATERAL_ALLOC.ALLOC_AMT（M01_020 PRC_COLLATERAL_ALLOC）` → `secured.secured_amt`（M02_050）
- 【PB】 `MRT_PROVISION_BASE_M`（M02_050 PKG_MRT_PROVISION_BASE.BUILD_BASE）の各列 → `RPT_SELF_ASSESS_M`（M04_020）
- 【CLS2】 【CLS】の当月の `DWH_OBLIGOR_RATING.OBLIGOR_CLASS`（`CUST_NO` は【CUST】で突き合わせ） → `MRT_PROVISION_BASE_M.OBLIGOR_CLASS`（M02_050）
- 【RATE】 `MST_PROVISION_RATE.PROVISION_RATE（引当率）・RATE_BASIS（算定基礎（1:未保全額 2:債権額））・APPLY_FROM・APPLY_TO`（M02_050 が【CLS2】の区分と対象月の末日で引く）

#### 編集の記号

- 〈債権額〉〈顧客番号〉〈延滞フラグ〉〈条件変更フラグ〉〈債務者区分〉: 3.26 の定義のとおり（中の番号も同じ）。
- 〈引当の区分〉（顧客ごと）: (1) 〈顧客番号〉〈債務者区分〉。(2) 当月の `DWH_OBLIGOR_RATING` を顧客番号で外部結合し、無ければ固定値 `'10'`（`c_default_cls`。前月は見ない）（`plsql/pkg_mrt_provision_base.sql:31,76,80-82`）。
- 〈保全額〉（貸出ごと）: (1) 取り込み【不明】（`/cdwh/ctl/ln_collateral.ctl`・`ln_guarantee.ctl`）。(2) `DWH_COLLATERAL.APPRAISAL_AMT`・`SENIOR_CLAIM_AMT = TO_NUMBER(…)`（`plsql/prc_dwh_collateral.sql:48,51`）、`DWH_GUARANTEE.GUARANTEE_AMT = TO_NUMBER(…)`、`EFF_FROM`・`EFF_TO = TO_DATE(…,'YYYYMMDD')`（`plsql/prc_dwh_guarantee.sql:50,52-53`）。(3) `PRC_COLLATERAL_ALLOC`: 債権額 = `PRINCIPAL_BAL + ACCRUED_INT`（`plsql/prc_collateral_alloc.sql:65-71`）。(4) 担保ごとの処分可能見込額 = `FLOOR(GREATEST(NVL(APPRAISAL_AMT,0) × HAIRCUT_RATE − NVL(SENIOR_CLAIM_AMT,0), 0))`（掛けて引いた後に円未満切り捨て）（`:78-79`）。(5) 貸出ごとに `PRIORITY`・担保番号の順に累計し、担保の充当額 = `LEAST(処分可能見込額, GREATEST(債権額 − (累計 − 処分可能見込額), 0))`（`:86-106`）。(6) 保証は保証人区分 `'1'`（保証会社）で、保証開始日 ≦ 対象月の暦の末日 ≦ 保証終了日（NULL は制限なし）のものだけ。残り = 債権額 − 担保の充当額の合計、保証番号の順に累計し、保証の充当額 = `LEAST(NVL(GUARANTEE_AMT,0), GREATEST(残り − (累計 − 保証金額), 0))`（`:115-141`）。(7) 充当額が 0 より大きい行だけを `DWH_COLLATERAL_ALLOC` に入れる（`:161`）。(8) `BUILD_BASE`: 貸出ごとに `ALLOC_AMT` を `SUM`（担保・保証の両方）（`plsql/pkg_mrt_provision_base.sql:60-67`）、無ければ `NVL(…,0)`（`:73`）B37U30U31。
- 〈引当額〉（貸出ごと）: (1) 〈債権額〉（`me.PRINCIPAL_BAL + me.ACCRUED_INT`、`plsql/pkg_mrt_provision_base.sql:72`）、〈保全額〉、未保全額 = 債権額 − 保全額（`:74-75`）。(2) 〈引当の区分〉と対象月の末日（`LAST_DAY`）で `MST_PROVISION_RATE` を内部結合（`:44,98-100`）。(3) `ROUND((RATE_BASIS = '2' なら債権額、それ以外は未保全額) × PROVISION_RATE)`（円未満を四捨五入）（`:93-96`）。率はマスタの `NUMBER(5,2)` に入った値（小数 2 桁に丸まっていると考えられる【推測】）D21D22D23U35D21。

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` NOT NULL | `MST_CALENDAR.MONTH_END_BIZ_FLG` と新しい処理日（`MST_CALENDAR.NEXT_BIZ_DATE`） | 【MONTH】 → `v_month` → `RPT_SELF_ASSESS_M.BASE_MONTH`（M04_020） | 1. 月末営業日の日に、新しい処理日を `TRUNC(…,'MM')`（`plsql/prc_set_proc_date.sql:84-87`）。2. そのまま入れる | 編集 | `plsql/prc_rpt_self_assess.sql:32,60` |
| 2 | `OBLIGOR_CLASS` | 債務者区分 | `VARCHAR2(2)` NOT NULL | `sin_rating.csv`（`/cdwh/recv/sin/`、HULFT `CDWHR12`、審査システム）の 1 列目 `CUST_NO`・3 列目 `OBLIGOR_CLASS`、受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）`CUST_NO`・`RESTRUCT_FLG`・`STATUS_CD`、受信ファイル `ln_repay_sched.dat`（HULFT `CDWHR06`、融資システム）の項目（位置【不明】）`DUE_YMD`・`SCHED_PRINCIPAL`・`SCHED_INTEREST`、受信ファイル `ln_repay_result.dat`（HULFT `CDWHR07`、融資システム）の項目（位置【不明】）`PAY_PRINCIPAL`・`PAY_INTEREST`、`MST_OBLIGOR_CLASS`・`MST_DELINQ_CLASS`・`MST_PROVISION_RATE`（行の有無）（マスタ）、固定値 `'10'`・`'30'` | 【CLS】（【CUST】【DLQ】【RST】を含む） → 【CLS2】 → `MRT_PROVISION_BASE_M.OBLIGOR_CLASS` → `RPT_SELF_ASSESS_M.OBLIGOR_CLASS` | 1. 〈債務者区分〉。2. 〈引当の区分〉。3. `MRT_PROVISION_BASE_M` は顧客と区分でまとめた値をそのまま（`plsql/pkg_mrt_provision_base.sql:105,116-117`）。4. 区分でまとめた値をそのまま（`plsql/prc_rpt_self_assess.sql:61,73`）（B69） | 編集 | `plsql/pkg_mrt_provision_base.sql:76,105`、`plsql/prc_rpt_self_assess.sql:61,73` |
| 3 | `CUST_CNT` | 先数 | `NUMBER(9)` NOT NULL | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）`CUST_NO`（と #2 の入口全部。区分ごとに数えるため）、受信ファイル `ln_balance.dat`（HULFT `CDWHR05`）の行の有無、`MST_PROVISION_RATE`（行の有無） | 【CUST】 → `MRT_PROVISION_BASE_M.CUST_NO`（M02_050） → 行数 → `RPT_SELF_ASSESS_M.CUST_CNT` | 1. 〈顧客番号〉。2. `MRT_PROVISION_BASE_M` に、引当率が当たった顧客が 1 行ずつ入る（`plsql/pkg_mrt_provision_base.sql:98-100,104,116-117`）。3. 区分ごとに `COUNT(*)`（`plsql/prc_rpt_self_assess.sql:62`）B45B44（B69） | 編集 | `plsql/prc_rpt_self_assess.sql:62,73` |
| 4 | `LOAN_BAL` | 債権額（円） | `NUMBER(15)` NOT NULL | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）`PRINCIPAL_BAL`・`ACCRUED_INT`（まとめる単位は #2 の入口全部、`MST_PROVISION_RATE` は行の有無） | 【BAL】 → 【PB】（`MRT_PROVISION_BASE_M.LOAN_BAL`（債権額（円））） → `RPT_SELF_ASSESS_M.LOAN_BAL` | 1. 〈債権額〉の (1)〜(3)、続けて貸出ごとに `PRINCIPAL_BAL + ACCRUED_INT`（`plsql/pkg_mrt_provision_base.sql:72`）。2. 引当率が当たる貸出だけ（`:98-100`）を、顧客ごとに `SUM`（`:106`）。3. 区分ごとに `SUM`（`plsql/prc_rpt_self_assess.sql:63`）（B69）（B70） | 編集 | `plsql/pkg_mrt_provision_base.sql:72,106`、`plsql/prc_rpt_self_assess.sql:63` |
| 5 | `SECURED_AMT` | 保全額（円） | `NUMBER(15)` NOT NULL | 受信ファイル `ln_collateral.dat`（HULFT `CDWHR08`、融資システム）の項目（位置【不明】）`COLLATERAL_NO`・`LOAN_NO`・`COLLATERAL_TYPE_CD`・`APPRAISAL_AMT`・`SENIOR_CLAIM_AMT`、受信ファイル `ln_guarantee.dat`（HULFT `CDWHR09`、融資システム）の項目（位置【不明】）`GUARANTEE_NO`・`LOAN_NO`・`GUARANTOR_KBN`・`GUARANTEE_AMT`・`EFF_FROM_YMD`・`EFF_TO_YMD`、受信ファイル `ln_balance.dat`（HULFT `CDWHR05`）の `PRINCIPAL_BAL`・`ACCRUED_INT`、`MST_COLLATERAL_TYPE.HAIRCUT_RATE`・`PRIORITY`（マスタ）、`MST_CALENDAR.MONTH_END_BIZ_FLG`（対象月）、固定値 `'1'`（保証会社）（まとめる単位は #2 の入口全部） | 【SEC】 → 【PB】（`MRT_PROVISION_BASE_M.SECURED_AMT`（保全額（円））） → `RPT_SELF_ASSESS_M.SECURED_AMT` | 1. 〈保全額〉。2. 引当率が当たる貸出だけを顧客ごとに `SUM`（`plsql/pkg_mrt_provision_base.sql:107`）。3. 区分ごとに `SUM`（`plsql/prc_rpt_self_assess.sql:64`）（B71） | 編集 | `plsql/prc_collateral_alloc.sql:65-161`、`plsql/pkg_mrt_provision_base.sql:60-67,73,107`、`plsql/prc_rpt_self_assess.sql:64` |
| 6 | `UNSECURED_AMT` | 未保全額（円） | `NUMBER(15)` NOT NULL | #4 と #5 の入口全部 | 【BAL】、【SEC】 → 【PB】（`MRT_PROVISION_BASE_M.UNSECURED_AMT`（未保全額（円））） → `RPT_SELF_ASSESS_M.UNSECURED_AMT` | 1. 〈債権額〉。2. 〈保全額〉。3. 貸出ごとに 債権額 − 保全額（`plsql/pkg_mrt_provision_base.sql:74-75`）。4. 引当率が当たる貸出だけを顧客ごとに `SUM`（`:108`）。5. 区分ごとに `SUM`（`plsql/prc_rpt_self_assess.sql:65`）（B71） | 編集 | `plsql/pkg_mrt_provision_base.sql:74-75,108`、`plsql/prc_rpt_self_assess.sql:65` |
| 7 | `PROVISION_AMT` | 引当額（円） | `NUMBER(15)` NOT NULL | #4 と #5 の入口全部、`MST_PROVISION_RATE.PROVISION_RATE`・`RATE_BASIS`・`APPLY_FROM`・`APPLY_TO`（マスタ）、#2 の入口全部（区分で率を選ぶ） | 【BAL】、【SEC】、【CLS2】、【RATE】 → 【PB】（`MRT_PROVISION_BASE_M.PROVISION_AMT`（引当額（円））） → `RPT_SELF_ASSESS_M.PROVISION_AMT` | 1. 〈引当額〉（貸出ごとに丸めた額）。2. 顧客ごとに `SUM`（`plsql/pkg_mrt_provision_base.sql:110`）。3. 区分ごとに `SUM`（`plsql/prc_rpt_self_assess.sql:66`）（B71） | 編集 | `plsql/pkg_mrt_provision_base.sql:93-96,110`、`plsql/prc_rpt_self_assess.sql:66` |
| 8 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（`CAL_DATE` が前回の処理日の行） | 【DATE】 → `v_proc_date` → `RPT_SELF_ASSESS_M.INS_PROC_DATE` | そのまま | 移送 | `plsql/prc_rpt_self_assess.sql:31,67` |
| 9 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | 同上 | 同上 → `RPT_SELF_ASSESS_M.UPD_PROC_DATE` | そのまま | 移送 | `:31,68` |
| 10 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `PKG_CTL_COMMON.START_RUN` の戻り値（実行ID） | `START_RUN → v_run_id → RPT_SELF_ASSESS_M.INS_RUN_ID` | そのまま | システム値 | `:30,69` |
| 11 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | `SYSTIMESTAMP → RPT_SELF_ASSESS_M.UPD_TS` | — | システム値 | `:70` |

DDL の 11 列（`ddl/06_rpt.sql:116-126`）と照らして漏れは無い。列の並び（`:57-59`）と値の並び（`:60-70`）を対にして確かめた。#4〜#7 の「関わる番号」には、〈債権額〉〈保全額〉〈引当額〉と、まとめる単位の〈債務者区分〉〈引当の区分〉の中の番号がすべて関わる。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 3.26 の「貸出の月末残高を作る」「月末営業日の確かめ」の段 | 3.26 の表のとおりD17B38U31U13B6 | — | 3.26 |
| 保全配分を作る（M01_020） | 担保・保証 1 件 1 行。充当額 0 の行は入れない（値の側では 0 として扱われる）。先にパーティションを `TRUNCATE`D17 | `alloc_amt > 0`、保証は `GUARANTOR_KBN = '1'` と有効期間 | `plsql/prc_collateral_alloc.sql:38-39,127-131,161` |
| 債務者区分（M02_040） | 当月の `DWH_LOAN_MONTH_END` にいる顧客だけ 1 行ずつ（貸出の無い査定先は入らない）。パーティションを `TRUNCATE` してから登録B44 | `GROUP BY me.CUST_NO` | `plsql/pkg_obligor_rating.sql:65-73,157-158` |
| 引当基礎集計（M02_050） | パーティションを `TRUNCATE`。貸出 1 行 → 顧客 1 行にまとまる。引当率が対象月の末日に当たらない区分の顧客は落ちる（警告 `PRV001` だけ）。率の適用期間が重なると貸出が 2 行になる（主キー違反の前にまとめるので、値が 2 倍）B45U35 | `JOIN MST_PROVISION_RATE`（区分、`LAST_DAY(対象月) BETWEEN APPLY_FROM AND APPLY_TO`）、`GROUP BY cust_no, obligor_cls` | `plsql/pkg_mrt_provision_base.sql:97-100,115-117,139-140,154-162` |
| 対象月の既存行を消す | 減る | `BASE_MONTH = 対象月` | `plsql/prc_rpt_self_assess.sql:50-51` |
| 対象月の引当基礎を読む | 減る | `pb.BASE_MONTH = 対象月` | `:72` |
| まとめる | まとまる（顧客 1 行 → 債務者区分 1 行） | `GROUP BY pb.OBLIGOR_CLASS` | `:73` |
| 引当基礎が 0 件 | 0 行で正常に終わる（警告 `RPT0201` だけ）。CSV は見出しだけで送られるB53 | `v_in_cnt = 0` | `:42-46,73` |
| 前段との順序（JP1） | `JN_M04_RPT_REG`（21:00 開始）は `JN_M02_RATING` を待たない。`M02_050` が未実行（`M02_030` が不一致で止まった、受信待ちが長い、など）なら対象月の引当基礎は 0 件、`M02_050` の実行中は `TRUNCATE` が確定済みで登録が未確定なので 0 件に見え、0 行になる【推測】（`TRUNCATE` は DDL で暗黙に確定する、という製品の動きとして）。`M02_040` 実行中に `M02_050` が動くことは無い（`M02_040` → `M02_050` の矢印）U38U37D17D2 | `ar=` が無い、`st=1,21:00` | `jobnet/CDWH_MONTH_RPT.txt:5-6,11-12,16-19,33,125-126`、`plsql/pkg_mrt_provision_base.sql:139-140,164` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D21、D22、D23、B41、B42、B43、B44、B45、U35、U16、D21、B1、B37、U30、U31、D13、D14、B24、U17、U48、D6、D7、D9、B8、B9、B42、B69、B70、B71 ／ 関わる番号（行の有無）: D17、B38、U31、U13、B6、B44、B45、U35、U37、U38、B53、D2

### 3.28 RPT_LARGE_EXPOSURE_M（大口信用供与等（当局向け））

- **作るジョブとサブプログラム**: `CDWH_MONTH_RPT` / `JN_M04_RPT_REG` / `M04_030`（大口信用供与等）→ `run_plsql.sh` → `PRC_RPT_LARGE_EXPOSURE('M04_030')`（`jobnet/CDWH_MONTH_RPT.txt:163,169`）。前段は `M03_040` の `PRC_MRT_LARGE_EXPOSURE`（`MRT_LARGE_EXPOSURE_M` は 3.21）、`M01_010` の `PRC_LOAN_MONTH_END`、`M01_020` の `PRC_COLLATERAL_ALLOC`、`D05_030` の `PRC_DWH_CREDIT_GROUP`、`D06_050` の `PRC_DWH_COLLATERAL`、`D06_060` の `PRC_DWH_GUARANTEE`（流れの図は 3.6）。`JN_M04_RPT_REG` と `CDWH_MONTH_END` の間に待ち合わせは無い（`ar=` は別のルートジョブネットにまたがらない。棚卸しの 11.）。
- **出力の単位と並び順**: 対象月・与信グループ 1 つにつき 1 行（主キー `BASE_MONTH, GROUP_CD`。`ddl/06_rpt.sql:154`）。対象月の行を先に全部消してから入れ直す（`plsql/prc_rpt_large_exposure.sql:55-56`）。並び順は無い（後ろの 3.6 が並べ直す）。
- **レイアウト**: テーブルなので無し。
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  MLE[(MRT_LARGE_EXPOSURE_M<br/>大口与信月次<br/>3.21)]
  CG[(DWH_CREDIT_GROUP<br/>与信グループ（履歴）)]
  CP[(CTL_PARAM<br/>パラメータ<br/>LARGE_EXP_REPORT_PCT・LIMIT_PCT)]
  PD[(CTL_PROC_DATE<br/>処理日付管理)]
  RUNID([START_RUN の戻り値・SYSTIMESTAMP<br/>システム値])
  M430[M04_030<br/>PRC_RPT_LARGE_EXPOSURE]
  RLE[(RPT_LARGE_EXPOSURE_M<br/>大口信用供与等（当局向け）)]
  ERR[(CTL_ERROR_LOG<br/>エラーログ<br/>警告 RPT0301)]
  MLE --> M430
  CG --> M430
  CP --> M430
  PD --> M430
  RUNID --> M430
  M430 --> RLE
  M430 -.上限超過のとき.-> ERR
```

（`MRT_LARGE_EXPOSURE_M` より前の入口からの流れは 3.6 の図のとおり）

#### 項目ごとの移送と編集

略記は 3.6 と同じ。M03_040・M04_030 の `v_run_id` は `PKG_CTL_COMMON.START_RUN` の戻り値（`SEQ_CTL_RUN_ID.NEXTVAL`。失敗すると例外を出さずに NULL）（`plsql/pkg_ctl_common.sql:125,135-140`）。

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE`（暦日）が前回の処理日の行）と、新しい処理日の行の `MST_CALENDAR.MONTH_END_BIZ_FLG`（月末営業日フラグ（1:その月の最終営業日）） | `MST_CALENDAR.NEXT_BIZ_DATE` → `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））（D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_MONTH` → `v_base_month` → `MRT_LARGE_EXPOSURE_M.BASE_MONTH`（基準月（月初日））（M03_040。3.21） → `RPT_LARGE_EXPOSURE_M.BASE_MONTH`（M04_030） | 1. 月末営業日（新しい処理日のフラグが `'1'`）に、新しい処理日を `TRUNC(…, 'MM')` で月初日にして `PROC_MONTH` に入れる（それ以外の日は前の値のまま）。2. M03_040 で `GET_PROC_MONTH` の値をそのまま入れる（3.21 の `BASE_MONTH` の行のとおり）。3. M04_030 で、`le.BASE_MONTH = GET_PROC_MONTH` の行のその列をそのまま移送 | 編集 | `plsql/prc_set_proc_date.sql:39-44,62-65,84-87`、`plsql/pkg_ctl_common.sql:82-94`、`plsql/prc_mrt_large_exposure.sql:31,52,87`、`plsql/prc_rpt_large_exposure.sql:39,63,66,86` |
| 2 | `GROUP_CD` | グループコード | `VARCHAR2(8)` NOT NULL | 受信ファイル `cif_group.dat`（HULFT `CDWHR03`、顧客管理）の項目（位置【不明】） | 受信ファイル `cif_group.dat` → `STG_CIF_GROUP.GROUP_CD`（グループコード） → `DWH_CREDIT_GROUP.GROUP_CD`（グループコード）（D05_030） → `MRT_LARGE_EXPOSURE_M.GROUP_CD`（グループコード）（M03_040。3.21） → `RPT_LARGE_EXPOSURE_M.GROUP_CD`（M04_030） | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/cif_group.ctl` が渡されていない）。2. D05_030 で、当日分（`PROC_DATE = 処理日`）の行を `GROUP_CD, CUST_NO, EFF_FROM` で `MERGE`。登録のときそのまま入れる（更新ではキーなので変わらない）。3. M03_040 で、月末残高の顧客番号と `DWH_CREDIT_GROUP.CUST_NO` で結合し（有効期間は見ない）、`GROUP_CD` でまとめる（3.21 の `GROUP_CD` の行のとおり）。4. M04_030 でそのまま移送 | 移送【推測】（取り込みでの編集は【不明】） | `plsql/prc_dwh_credit_group.sql:37,44,46,53-57`、`plsql/prc_mrt_large_exposure.sql:75,80-81,85,88`、`plsql/prc_rpt_large_exposure.sql:67` |
| 3 | `GROUP_NAME` | グループ名 | `VARCHAR2(120)` | 受信ファイル `cif_group.dat`（HULFT `CDWHR03`、顧客管理）の項目（位置【不明】）。行を選ぶのに、同じファイルの有効開始日・有効終了日の項目と、対象月（1 の入口） | 受信ファイル `cif_group.dat` → `STG_CIF_GROUP.GROUP_NAME`（グループ名）、`STG_CIF_GROUP.EFF_FROM_YMD`（有効開始日（YYYYMMDD））、`STG_CIF_GROUP.EFF_TO_YMD`（有効終了日（YYYYMMDD、空欄は無期限）） → `DWH_CREDIT_GROUP.GROUP_NAME`（グループ名）、`DWH_CREDIT_GROUP.EFF_FROM`（有効開始日）、`DWH_CREDIT_GROUP.EFF_TO`（有効終了日（無期限は 9999-12-31））（D05_030） → `RPT_LARGE_EXPOSURE_M.GROUP_NAME`（M04_030） | 1. 取り込みでの編集は【不明】（制御ファイルが渡されていない）。2. D05_030 で、グループ名はそのまま入れる（登録・更新とも。更新では最新の受信の値で上書き）。有効開始日は `TO_DATE(EFF_FROM_YMD, 'YYYYMMDD')`、有効終了日は `TO_DATE(EFF_TO_YMD, 'YYYYMMDD')`、NULL なら 9999-12-31。3. M04_030 で、対象月の暦の末日 `LAST_DAY(PROC_MONTH)` が `EFF_FROM`〜`EFF_TO` に入る行に絞る。4. `GROUP_CD` ごとに `MAX(GROUP_NAME)`（文字の大小で最大）。5. `MRT_LARGE_EXPOSURE_M.GROUP_CD` と外部結合。月末日に有効な行が無いグループは NULL。M03_040 は有効期間を見ずにグループを作るので、M03_040 にあって名前が NULL になるグループがありうる。`DWH_CREDIT_GROUP` は M04_030 が動く日（翌月の第 3 運用日【不明】）の内容で読む。B4U10（D34） | 編集 | `plsql/prc_dwh_credit_group.sql:39-41,46,48-49,57`、`plsql/prc_rpt_large_exposure.sql:40,68,78-85`、`ddl/04_dwh.sql:93` |
| 4 | `CUST_CNT` | 構成先数 | `NUMBER(5)` NOT NULL | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）と、`cif_group.dat`（HULFT `CDWHR03`、顧客管理）の項目（位置【不明】）。行を決めるのに `ln_balance.dat`（HULFT `CDWHR05`）の項目と `MST_PRODUCT`（融資商品マスタ）、`STG_LN_CONTRACT.STATUS_CD` の入口（`ln_contract.dat`） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.CUST_NO`（顧客番号。`VARCHAR2(10)`） → `DWH_LOAN_CONTRACT.CUST_NO`（顧客番号。`NUMBER(10)`）（D06_010。3.12） → `DWH_LOAN_MONTH_END.CUST_NO`（顧客番号。`VARCHAR2(10)`）（M01_010） → 結合の相手: 受信ファイル `cif_group.dat` → `STG_CIF_GROUP.CUST_NO`（顧客番号） → `DWH_CREDIT_GROUP.CUST_NO`（顧客番号。`VARCHAR2(10)`）（D05_030） → `MRT_LARGE_EXPOSURE_M.CUST_CNT`（構成先数）（M03_040。3.21） → `RPT_LARGE_EXPOSURE_M.CUST_CNT`（M04_030） | 1. 取り込みでの編集は【不明】。2. D06_010 で、文字の顧客番号を `NUMBER(10)` の列に入れるので暗黙に数へ変わる（先頭のゼロが消える）（3.12 の `CUST_NO` の行のとおり）。3. M01_010 で `LPAD(TO_CHAR(CUST_NO), 10, '0')`（書式なしで文字にし、左を 0 で埋めて 10 桁）。4. M03_040 で、`DWH_CREDIT_GROUP.CUST_NO`（受信のまま。0 埋めはしていない）と文字どうしで等しい行と内部結合（有効期間を見ない）。5. `GROUP_CD` ごとに `COUNT(DISTINCT m.CUST_NO)`（対象月の月末残高に貸出がある構成先の数。貸出の無い構成先は数えない）（3.21 の `CUST_CNT` の行のとおり）。6. M04_030 でそのまま移送。D24B3D9B38 | 編集 | `plsql/pkg_dwh_loan_contract.sql:59,79,98`、`ddl/04_dwh.sql:116`、`plsql/prc_loan_month_end.sql:83,64`、`plsql/prc_dwh_credit_group.sql:38,57`、`ddl/04_dwh.sql:90`、`plsql/prc_mrt_large_exposure.sql:76,80-81,85,89`、`plsql/prc_rpt_large_exposure.sql:69` |
| 5 | `EXPOSURE_AMT` | 与信額（円） | `NUMBER(15)` NOT NULL | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）、`ln_collateral.dat`（HULFT `CDWHR08`、融資システム）の項目（位置【不明】）、`ln_guarantee.dat`（HULFT `CDWHR09`、融資システム）の項目（位置【不明】）、`MST_COLLATERAL_TYPE.HAIRCUT_RATE`（掛目（評価額に乗じる率。例: 70% は 0.7000））、`MST_COLLATERAL_TYPE.PRIORITY`（保全充当順位）。グループに付けるのに 4 の入口 | 貸出残高: 受信ファイル `ln_balance.dat` → `STG_LN_BALANCE.PRINCIPAL_BAL`（元金残高（円））・`STG_LN_BALANCE.ACCRUED_INT`（未収利息（円）） → `DWH_LOAN_BALANCE_WK` → `DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL`（元金残高（円））・`ACCRUED_INT`（未収利息（円））（D06_020。3.13） → `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`（元金残高（円））・`ACCRUED_INT`（未収利息（円））（M01_010） → `MRT_LARGE_EXPOSURE_M.LOAN_BAL`（貸出残高（円））。保証額: 受信ファイル `ln_collateral.dat` → `STG_LN_COLLATERAL.APPRAISAL_AMT`（評価額（円））・`SENIOR_CLAIM_AMT`（先順位債権額（円））・`COLLATERAL_TYPE_CD`（担保種類コード）・`COLLATERAL_NO`（担保番号）・`LOAN_NO`（貸出番号） → `DWH_COLLATERAL.APPRAISAL_AMT`（評価額（円））ほか（D06_050）。受信ファイル `ln_guarantee.dat` → `STG_LN_GUARANTEE.GUARANTEE_AMT`（保証金額（円））・`GUARANTOR_KBN`（保証人区分（1:保証会社 2:個人 3:法人））・`EFF_FROM_YMD`（保証開始日（YYYYMMDD））・`EFF_TO_YMD`（保証終了日（YYYYMMDD））・`GUARANTEE_NO`（保証番号）・`LOAN_NO`（貸出番号） → `DWH_GUARANTEE.GUARANTEE_AMT`（保証金額（円））ほか（D06_060） → `DWH_COLLATERAL_ALLOC.ALLOC_AMT`（充当額（円））（M01_020） → `MRT_LARGE_EXPOSURE_M.GUARANTEE_BAL`（保証会社保証額（円））。差: `MRT_LARGE_EXPOSURE_M.EXPOSURE_AMT`（与信額（円））（M03_040。3.21） → `RPT_LARGE_EXPOSURE_M.EXPOSURE_AMT`（M04_030） | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl`・`ln_collateral.ctl`・`ln_guarantee.ctl` が渡されていない）。2. D06_020 で元金残高・未収利息を `NVL(TO_NUMBER(…), 0)`（書式なし）にする（3.13 の行のとおり）。D06_050 で評価額・先順位債権額を `TO_NUMBER(…)`（書式なし。NULL は NULL）。D06_060 で保証金額を `TO_NUMBER(…)`、保証開始日・終了日を `TO_DATE(…, 'YYYYMMDD')`（NULL は NULL）。3. M01_010 で月末営業日の残高をそのまま移送（行の絞り込みは下の段 6〜10）。4. M01_020 で貸出ごとに 債権額 ＝ 元金残高 ＋ 未収利息。5. 担保ごとに 処分可能見込額 ＝ `FLOOR(GREATEST(NVL(評価額,0) × 掛目 − NVL(先順位債権額,0), 0))`（掛目を掛けて先順位債権額を引いた後で円未満を切り捨て）。6. 貸出ごとに担保を 保全充当順位・担保番号 の順に並べ、処分可能見込額を累計し、担保の充当額 ＝ `LEAST(処分可能見込額, GREATEST(債権額 − (累計 − 処分可能見込額), 0))`。貸出ごとに担保の充当額を合計。7. 保証会社（`GUARANTOR_KBN='1'`）で、保証開始日（NULL は 0001-01-01）≦ 対象月の暦の末日 ≦ 保証終了日（NULL は 9999-12-31）の保証について、残り ＝ 債権額 − 担保の充当額の合計（無ければ 0）。保証番号の順に `NVL(保証金額,0)` を累計し、保証の充当額 ＝ `LEAST(NVL(保証金額,0), GREATEST(残り − (累計 − NVL(保証金額,0)), 0))`。充当額が 0 より大きい行だけを充当区分 `'2'` で登録（担保の行は `'1'`）。8. M03_040 で、対象月・充当区分 `'2'` の充当額を貸出ごとに `SUM`（担保の充当額 `'1'` は控除しない）。月末残高の各行に 元金残高 ＋ 未収利息 と、その貸出の保証充当額（無ければ `NVL` で 0）を付け、グループと結合した行（有効期間を見ない。同じグループに同じ顧客の履歴が 2 行以上あると重ねて足す）をグループごとに `SUM` して 貸出残高・保証会社保証額 にする。与信額 ＝ 貸出残高 − 保証会社保証額（丸めなし）（3.21 の `LOAN_BAL`・`GUARANTEE_BAL`・`EXPOSURE_AMT` の行のとおり）。9. M04_030 でそのまま移送。D24B3B4D9B37B38U30（B67） | 編集 | `plsql/prc_dwh_loan_balance.sql:54-57,64-65,71-72`、`plsql/prc_dwh_collateral.sql:44-54,73-74`、`plsql/prc_dwh_guarantee.sql:45-55,74-75`、`plsql/prc_loan_month_end.sql:69-70,88-89`、`plsql/prc_collateral_alloc.sql:33,65-149,150-161`、`plsql/prc_mrt_large_exposure.sql:64-72,77-78,82-83,90-92`、`plsql/prc_rpt_large_exposure.sql:70` |
| 6 | `CAPITAL_RATIO` | 自己資本に対する比率（%） | `NUMBER(7,4)` NOT NULL | 5 の入口と、`CTL_PARAM.PARAM_VALUE`（値）（`PARAM_GROUP='REPORT'`、`PARAM_KEY='CAPITAL_AMT'`。初期値 `'180000000000'`、備考「自己資本額（円）。大口与信の比率の分母」） | 5 の道すじの M03_040 の 貸出残高 − 保証会社保証額、`CTL_PARAM.PARAM_VALUE` → `GET_PARAM('REPORT','CAPITAL_AMT')` → `v_capital_amt` → `MRT_LARGE_EXPOSURE_M.CAPITAL_RATIO`（自己資本に対する比率（%））（M03_040。3.21） → `RPT_LARGE_EXPOSURE_M.CAPITAL_RATIO`（M04_030） | 1〜8. 5 の 1〜8 と同じ（与信額 ＝ 貸出残高 − 保証会社保証額）。9. M03_040 で、`CTL_PARAM` の文字の値を `TO_NUMBER`（書式なし。値は M03_040 が動く月末営業日の内容）。10. (貸出残高 − 保証会社保証額) ÷ 自己資本額 × 100 を、`ROUND(…, 4)` で小数点以下 4 桁に四捨五入（3.21 の `CAPITAL_RATIO` の行のとおり）。自己資本額が NULL なら NULL で `NOT NULL` の違反、0 なら 0 で割るエラー、比率が 1,000% 以上なら列の桁（`NUMBER(7,4)`）を超えてエラー。11. M04_030 でそのまま移送（同じ型・桁）。D24U41B3B4D9B37B38U30 | 編集 | 5 の根拠、`plsql/pkg_ctl_common.sql:98-111`、`plsql/00_param.sql:21`、`plsql/prc_mrt_large_exposure.sql:34,58,93`、`ddl/05_mrt.sql:183`、`plsql/prc_rpt_large_exposure.sql:71`、`ddl/06_rpt.sql:148` |
| 7 | `LIMIT_EXCEED_FLG` | 行内上限超過フラグ | `CHAR(1)` NOT NULL | 6 の入口と、`CTL_PARAM.PARAM_VALUE`（値）（`REPORT`／`LARGE_EXP_LIMIT_PCT`。初期値 `'25'`、備考「行内上限（自己資本比 %）」） | 6 の道すじの `MRT_LARGE_EXPOSURE_M.CAPITAL_RATIO`、`CTL_PARAM.PARAM_VALUE` → `GET_PARAM('REPORT','LARGE_EXP_LIMIT_PCT')` → `v_limit_pct` → `RPT_LARGE_EXPOSURE_M.LIMIT_EXCEED_FLG`（M04_030） | 1〜10. 6 の 1〜10 と同じ（比率は M03_040 で小数 4 桁に丸めた値）。11. M04_030 で、`CTL_PARAM` の文字の値を `TO_NUMBER`（値は M04_030 が動く日の内容）。12. `CAPITAL_RATIO >= 行内上限` なら `'1'`、それ以外は `'0'`（行内上限が NULL なら比べた結果が真にならず `'0'`）。ちょうど上限と同じ比率も `'1'`。D25B54D24U41B3B4D9B37B38U30（U55） | 編集 | `plsql/00_param.sql:23`、`plsql/prc_rpt_large_exposure.sql:45,72` |
| 8 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE` → `CTL_PROC_DATE.PROC_DATE`（処理日）（D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_DATE` → `RPT_LARGE_EXPOSURE_M.INS_PROC_DATE`（M04_030） | そのまま移送（M04_030 が動く日の処理日。月末営業日ではない） | 移送（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:66-78`、`plsql/prc_rpt_large_exposure.sql:38,73` |
| 9 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | 8 と同じ | 8 と同じ → `RPT_LARGE_EXPOSURE_M.UPD_PROC_DATE` | そのまま移送 | 移送（同上） | `plsql/prc_rpt_large_exposure.sql:38,74` |
| 10 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `SEQ_CTL_RUN_ID.NEXTVAL`（シーケンス） | `PKG_CTL_COMMON.START_RUN` の戻り値 → `v_run_id` → `RPT_LARGE_EXPOSURE_M.INS_RUN_ID` | そのまま入れる。`START_RUN` が失敗すると NULL で、登録する行があれば `ORA-01400` でエラーD28 | システム値 | `plsql/pkg_ctl_common.sql:125,135-140`、`plsql/prc_rpt_large_exposure.sql:37,75` |
| 11 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | `SYSTIMESTAMP` → `RPT_LARGE_EXPOSURE_M.UPD_TS` | そのまま入れる | システム値 | `plsql/prc_rpt_large_exposure.sql:76` |

DDL の列 11（`ddl/06_rpt.sql:143-153`）、`INSERT` の列 11（`plsql/prc_rpt_large_exposure.sql:63-65`）、値 11（`:66-76`）を対にして照らした。既定値・値なしの列は無い。`MRT_LARGE_EXPOSURE_M.LOAN_BAL`・`GUARANTEE_BAL` は使わない。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 受信と取り込み: `cif_group.dat`・`ln_contract.dat`・`ln_balance.dat`・`ln_collateral.dat`・`ln_guarantee.dat`（と `cif_customer.dat`）が STG_ の表に入る。取り込み方・読み飛ばしは【不明】U2 | 制御ファイルが渡されていない | `shell/load_cif.sh:60-63`、`shell/load_loan.sh:61-65` |
| 2 | `DWH_CREDIT_GROUP`: 当日分を `GROUP_CD, CUST_NO, EFF_FROM` で `MERGE`。受信に無くなった行は消さずに残る。有効開始日を直すと別の行になる。受信に同じキーが 2 行あるか、日付に変換できない値があると文がエラー。`START_RUN` が失敗し登録が 1 行でもあると `ORA-01400`。D28B3B4U9U10 | `PROC_DATE = 処理日`、`ON (GROUP_CD, CUST_NO, EFF_FROM)` | `plsql/prc_dwh_credit_group.sql:26,39-40,44,46-59` |
| 3 | `DWH_COLLATERAL`・`DWH_GUARANTEE`: 当日分を担保番号・保証番号で `MERGE` し、当日分に無い番号の行を消す。当日分が 0 行ならエラーで止まる。D28U15U2 | `PROC_DATE = 処理日`、`NOT EXISTS` | `plsql/prc_dwh_collateral.sql:32-38,56,81-85`、`plsql/prc_dwh_guarantee.sql:33-39,57,82-86` |
| 4 | `DWH_LOAN_CONTRACT`・`DWH_LOAN_BALANCE_DAILY`・`DWH_CUSTOMER` の行の決まりは 3.12・3.13・3.10 の表のとおり | — | 3.12・3.13・3.10 |
| 5 | `DWH_LOAN_MONTH_END`: 対象月のパーティションを空にしてから入れる（DDL で確定するので、後の登録が失敗すると空のまま残る）。D17D28 | `TRUNCATE_FOR('DWH_LOAN_MONTH_END', 対象月)` | `plsql/prc_loan_month_end.sql:48-49,124` |
| 6 | 減る: 月末営業日の残高の行だけ | `b.BASE_DATE = 処理日` | `plsql/prc_loan_month_end.sql:115` |
| 7 | 減る: 契約の無い残高の行を外す（内部結合） | `lc.LOAN_NO = b.LOAN_NO` | `plsql/prc_loan_month_end.sql:105-106` |
| 8 | 変わらない: 融資商品マスタと内部結合（外部キーがあるので落ちない） | `mp.PRODUCT_CD = lc.PRODUCT_CD` | `plsql/prc_loan_month_end.sql:107-108`、`ddl/04_dwh.sql:134` |
| 9 | 変わらない（増えうる）: 顧客の現在の行と外部結合。現在の行が 2 行あると同じ貸出が 2 行になり主キー違反で全体が止まるU13 | `cu.CUST_NO = LPAD(TO_CHAR(lc.CUST_NO),10,'0')`、`CURRENT_FLG='1'` | `plsql/prc_loan_month_end.sql:109-111`、`ddl/04_dwh.sql:520` |
| 10 | 減る: 元金残高 0 かつ契約状態 `'10'` 以外を外すB38 | `NOT (PRINCIPAL_BAL = 0 AND STATUS_CD <> '10')` | `plsql/prc_loan_month_end.sql:116` |
| 11 | `DWH_COLLATERAL_ALLOC`: 対象月のパーティションを空にしてから入れる。担保は貸出と内部結合（担保 1 件 1 行）、保証は保証会社・対象月の暦の末日に有効なものだけ（保証 1 件 1 行）、2 つを `UNION ALL`、充当額 0 以下を外す。D17D28B37 | `ALLOC_KBN`、`GUARANTOR_KBN='1'`、有効期間、`alloc_amt > 0` | `plsql/prc_collateral_alloc.sql:38-39,81-84,127-131,143-149,161` |
| 12 | `MRT_LARGE_EXPOSURE_M`: 対象月の行を消してから入れる。保証額は対象月・`'2'` を貸出ごとに 1 行にまとめる。月末残高を対象月に絞り、顧客番号だけで `DWH_CREDIT_GROUP` と内部結合（どのグループにも当たらない顧客の貸出は外れる。1 顧客に当たる履歴の行・グループの数だけ貸出の行が重なる。有効期間を見ない）、保証額と外部結合、`GROUP_CD` でまとめる。自己資本比では絞らない（3.21 の表のとおり）。D24D28B46B50U41D9 | `BASE_MONTH = 対象月`、`ALLOC_KBN='2'`、`g.CUST_NO = m.CUST_NO`、`GROUP BY g.GROUP_CD` | `plsql/prc_mrt_large_exposure.sql:39-40,64-86` |
| 13 | `RPT_LARGE_EXPOSURE_M`: 対象月の行を全部消す（入力が 0 件でも消して 0 行で正常に終わる）B53 | `BASE_MONTH = 対象月` | `plsql/prc_rpt_large_exposure.sql:48-51,55-56` |
| 14 | 減る: 対象月で、比率が報告基準以上のグループだけ（報告基準が NULL なら 0 行）D25U41 | `le.BASE_MONTH = 対象月`、`le.CAPITAL_RATIO >= TO_NUMBER(LARGE_EXP_REPORT_PCT)`（初期値 `'10'`） | `plsql/prc_rpt_large_exposure.sql:44,86-87`、`plsql/00_param.sql:22` |
| 15 | 増えない: `DWH_CREDIT_GROUP` を対象月の末日に有効な行に絞って `GROUP_CD` ごとに 1 行にし、外部結合。全体を確定（例外なら `ROLLBACK`）。`START_RUN` が失敗し登録する行があれば `ORA-01400` で 0 行D28 | `v_month_end BETWEEN EFF_FROM AND EFF_TO`、`GROUP BY GROUP_CD`、`gn.grp_cd = le.GROUP_CD` | `plsql/prc_rpt_large_exposure.sql:78-85,107,109-113` |

（上限超過のグループがあると、警告 `RPT0301` を `CTL_ERROR_LOG` に書く。行は変わらない。`plsql/prc_rpt_large_exposure.sql:92-103`）

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: B3、B4、U10、D9、B37、B38、U30、D24、U41、D25、B54、D28、B67、U55、D34 ／ 関わる番号（行の有無）: D28、B3、B4、U9、U10、D28、D9、U15、U2、D17、D28、B37、B38、U13、D24、D28、B46、B50、U41、B53、D25、D28、U55

### 3.29 RPT_PROVISION_M（引当金算定基礎）

- **作るジョブとサブプログラム**: `M04_050`（`PRC_RPT_PROVISION`、`jobnet/CDWH_MONTH_RPT.txt:189-195`）。対象月の引当基礎に出てくる区分に、対象月の末日で有効な引当率が無ければ -20501 で止める（`plsql/prc_rpt_provision.sql:36,48-62`）。対象月の行を消して（`:66-67`）、登録する（`:71-94`）。前段は 3.27 と同じ（`M02_050` ほか。JP1 では待たない）。
- **出力の単位と並び順**: 対象月 1 つ・債務者区分 1 つにつき 1 行（主キー `(BASE_MONTH, OBLIGOR_CLASS)`、`ddl/06_rpt.sql:180`）。並び順は無し。
- **レイアウト**: —
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  D12[(MRT_PROVISION_BASE_M)] --> J15[M04_050 PRC_RPT_PROVISION]
  M5[(MST_PROVISION_RATE)] --> J15
  A1([処理日・対象月 CTL_PROC_DATE]) --> J15
  A2([実行ID START_RUN・SYSTIMESTAMP]) --> J15
  J15 --> R3[(RPT_PROVISION_M)]
```

`MRT_PROVISION_BASE_M` までの上流は 3.27 の図（とその前の 3.26 の図）のとおり。`MST_PROVISION_RATE` は `M02_050` と `M04_050` の 2 か所で別々に読まれる。

#### 道すじの記号と編集の記号

- 道すじ【BAL】【CUST】【DLQ】【RST】【CLS】【DATE】【MONTH】は 3.26、【SEC】【PB】【CLS2】【RATE】は 3.27 の定義のとおり（【PB】の行き先はここでは `RPT_PROVISION_M`（M04_050））。
- 編集〈債権額〉〈顧客番号〉〈延滞フラグ〉〈条件変更フラグ〉〈債務者区分〉は 3.26、〈引当の区分〉〈保全額〉〈引当額〉は 3.27 の定義のとおり（中の番号も同じ）。

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` NOT NULL | `MST_CALENDAR.MONTH_END_BIZ_FLG` と新しい処理日（`MST_CALENDAR.NEXT_BIZ_DATE`） | 【MONTH】 → `v_month` → `RPT_PROVISION_M.BASE_MONTH`（M04_050） | 1. 月末営業日の日に、新しい処理日を `TRUNC(…,'MM')`（`plsql/prc_set_proc_date.sql:84-87`）。2. そのまま入れる | 編集 | `plsql/prc_rpt_provision.sql:35,75` |
| 2 | `OBLIGOR_CLASS` | 債務者区分 | `VARCHAR2(2)` NOT NULL | 3.27 の #2 と同じもの（`sin_rating.csv`（`/cdwh/recv/sin/`、HULFT `CDWHR12`、審査システム）の 1 列目 `CUST_NO`・3 列目 `OBLIGOR_CLASS`、受信ファイル `ln_contract.dat`（HULFT `CDWHR04`）・`ln_repay_sched.dat`（`CDWHR06`）・`ln_repay_result.dat`（`CDWHR07`）（融資システム）の項目（位置【不明】）`CUST_NO`・`RESTRUCT_FLG`・`STATUS_CD`・`DUE_YMD`・`SCHED_PRINCIPAL`・`SCHED_INTEREST`・`PAY_PRINCIPAL`・`PAY_INTEREST`、`MST_OBLIGOR_CLASS`・`MST_DELINQ_CLASS`・`MST_PROVISION_RATE`（行の有無）、固定値 `'10'`・`'30'`） | 【CLS】 → 【CLS2】 → `MRT_PROVISION_BASE_M.OBLIGOR_CLASS` → `RPT_PROVISION_M.OBLIGOR_CLASS` | 1. 〈債務者区分〉。2. 〈引当の区分〉。3. `MRT_PROVISION_BASE_M` のまとめた値をそのまま。4. 区分でまとめた値をそのまま（`plsql/prc_rpt_provision.sql:76,85,91`）（B69） | 編集 | `plsql/pkg_mrt_provision_base.sql:76,105`、`plsql/prc_rpt_provision.sql:76,85,91` |
| 3 | `LOAN_BAL` | 債権額（円） | `NUMBER(15)` NOT NULL | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）`PRINCIPAL_BAL`・`ACCRUED_INT`（まとめる単位は #2 の入口全部、`MST_PROVISION_RATE` は行の有無） | 【BAL】 → 【PB】（`MRT_PROVISION_BASE_M.LOAN_BAL`） → `RPT_PROVISION_M.LOAN_BAL` | 1. 〈債権額〉の (1)〜(3)、続けて貸出ごとに `PRINCIPAL_BAL + ACCRUED_INT`（`plsql/pkg_mrt_provision_base.sql:72`）。2. 引当率が当たる貸出だけを顧客ごとに `SUM`（`:106`）。3. 区分ごとに `SUM`（`plsql/prc_rpt_provision.sql:86`）（B69） | 編集 | `plsql/pkg_mrt_provision_base.sql:72,106`、`plsql/prc_rpt_provision.sql:77,86` |
| 4 | `UNSECURED_AMT` | 未保全額（円） | `NUMBER(15)` NOT NULL | 3.27 の #4 と #5 の入口全部（受信ファイル `ln_balance.dat`（`CDWHR05`）・`ln_collateral.dat`（`CDWHR08`）・`ln_guarantee.dat`（`CDWHR09`）（融資システム）の項目（位置【不明】）、`MST_COLLATERAL_TYPE.HAIRCUT_RATE`・`PRIORITY`、対象月、固定値 `'1'`） | 【BAL】、【SEC】 → 【PB】（`MRT_PROVISION_BASE_M.UNSECURED_AMT`） → `RPT_PROVISION_M.UNSECURED_AMT` | 1. 〈債権額〉。2. 〈保全額〉。3. 貸出ごとに 債権額 − 保全額（`plsql/pkg_mrt_provision_base.sql:74-75`）。4. 顧客ごとに `SUM`（`:108`）。5. 区分ごとに `SUM`（`plsql/prc_rpt_provision.sql:87`） | 編集 | `plsql/pkg_mrt_provision_base.sql:74-75,108`、`plsql/prc_rpt_provision.sql:78,87` |
| 5 | `PROVISION_RATE` | 引当率 | `NUMBER(7,5)` NOT NULL | `MST_PROVISION_RATE.PROVISION_RATE`（引当率（小数で保持。例: 0.85% は 0.0085））・`APPLY_FROM`・`APPLY_TO`（マスタ）、対象月（`MST_CALENDAR.MONTH_END_BIZ_FLG` と新しい処理日） | `MST_PROVISION_RATE.PROVISION_RATE（NUMBER(5,2)） → RPT_PROVISION_M.PROVISION_RATE（M04_050）`。`MRT_PROVISION_BASE_M.PROVISION_RATE` は通らない | 1. 区分（#2）が同じで、対象月の末日（`LAST_DAY`）が `APPLY_FROM`〜`APPLY_TO` に入るマスタの行を内部結合（`plsql/prc_rpt_provision.sql:36,92-94`）。2. その行の率をそのまま入れる（`:79`）。マスタの列が `NUMBER(5,2)` なので、入っている率は小数 2 桁までと考えられ（初期値 0.0021・0.0085・0.1250 は 0.00・0.01・0.13）【推測】、`NUMBER(7,5)` に移すときに値は変わらない。`M02_050` が引当額の計算に使った率（同じマスタをその時点で読んだもの）とは別に読み直すD21D21B55（B71） | 移送 | `plsql/prc_rpt_provision.sql:36,79,92-94`、`ddl/01_mst.sql:107,117`、`plsql/00_param.sql:105-110`、`ddl/06_rpt.sql:174` |
| 6 | `PROVISION_AMT` | 引当額（円） | `NUMBER(15)` NOT NULL | 3.27 の #7 の入口全部（受信ファイル `ln_balance.dat`・`ln_collateral.dat`・`ln_guarantee.dat`・`ln_contract.dat`・`ln_repay_sched.dat`・`ln_repay_result.dat`（融資システム）の上の項目、`sin_rating.csv`（審査システム）の `CUST_NO`・`OBLIGOR_CLASS`、`MST_PROVISION_RATE.PROVISION_RATE`・`RATE_BASIS`・`APPLY_FROM`・`APPLY_TO`、`MST_COLLATERAL_TYPE`、`MST_OBLIGOR_CLASS`、`MST_DELINQ_CLASS`、固定値） | 【BAL】、【SEC】、【CLS2】、【RATE】 → 【PB】（`MRT_PROVISION_BASE_M.PROVISION_AMT`） → `RPT_PROVISION_M.PROVISION_AMT` | 1. 〈引当額〉（貸出ごとに丸めた額）。2. 顧客ごとに `SUM`（`plsql/pkg_mrt_provision_base.sql:110`）。3. 区分ごとに `SUM`（`plsql/prc_rpt_provision.sql:88`）。#3〜#5 から計算し直した値ではないB55（B71） | 編集 | `plsql/pkg_mrt_provision_base.sql:93-96,110`、`plsql/prc_rpt_provision.sql:80,88` |
| 7 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（`CAL_DATE` が前回の処理日の行） | 【DATE】 → `v_proc_date` → `RPT_PROVISION_M.INS_PROC_DATE` | そのまま | 移送 | `plsql/prc_rpt_provision.sql:34,81` |
| 8 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | 同上 | 同上 → `RPT_PROVISION_M.UPD_PROC_DATE` | そのまま | 移送 | `:34,82` |
| 9 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `PKG_CTL_COMMON.START_RUN` の戻り値（実行ID） | `START_RUN → v_run_id → RPT_PROVISION_M.INS_RUN_ID` | そのまま | システム値 | `:33,83` |
| 10 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | `SYSTIMESTAMP → RPT_PROVISION_M.UPD_TS` | — | システム値 | `:84` |

DDL の 10 列（`ddl/06_rpt.sql:170-179`）と照らして漏れは無い。列の並び（`:72-74`）と値の並び（`:75-84`）を対にして確かめた。#3・#4・#6 の「関わる番号」には、3.27 の同じ列と同じ番号がすべて関わる。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 3.27 の「貸出の月末残高」〜「引当基礎集計（M02_050）」の段 | 3.27 の表のとおりD17B38U31U13B6B44B45U35 | — | 3.27 |
| 引当率の確かめ | 対象月の引当基礎の区分に、月末日で有効な率が 1 つでも無ければ、何も書かずに止まる（-20501）。引当基礎は率の当たった区分だけなので、`M02_050` の後にマスタが変わったときだけ起きる【推測】 | `NOT EXISTS MST_PROVISION_RATE` | `plsql/prc_rpt_provision.sql:48-62`、`plsql/pkg_mrt_provision_base.sql:98-100` |
| 対象月の既存行を消す | 減る | `BASE_MONTH = 対象月` | `plsql/prc_rpt_provision.sql:66-67` |
| 対象月の引当基礎をまとめる | まとまる（顧客 1 行 → 債務者区分 1 行） | `GROUP BY pb.OBLIGOR_CLASS` | `:85-91` |
| 引当率と結ぶ | 区分 1 行につき率 1 行。月末日に有効な行が 2 行あると 2 行になり主キー違反で止まるB55 | `JOIN MST_PROVISION_RATE`（区分、`v_month_end BETWEEN APPLY_FROM AND APPLY_TO`） | `:92-94`、`ddl/01_mst.sql:110` |
| 引当基礎が 0 件 | 率の確かめは 0 区分なので通り、0 行で正常に終わる（警告なし）。CSV は見出しだけで送られるB53 | — | `:48-62,85-94` |
| 前段との順序（JP1） | 3.27 の同じ段のとおり（`M02_050` 未実行・実行中なら 0 行【推測】）U38U37D17D2 | `ar=` が無い | `jobnet/CDWH_MONTH_RPT.txt:5-6,16-19,125-126` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D21、B55、D21、D22、D23、B41、B42、B43、U35、U16、B1、B37、U30、U31、D13、D14、B24、U17、U48、D6、D7、D9、B8、B9、B42、B69、B71 ／ 関わる番号（行の有無）: D17、B38、U31、U13、B6、B44、B45、U35、U37、U38、B53、B55、D2

### 3.30 RPT_INDUSTRY_LOAN_M（業種別貸出金（当局向け））

- **作るジョブとサブプログラム**: `CDWH_MONTH_RPT` / `JN_M04_RPT_REG` / `M04_040`（業種別貸出金）→ `run_plsql.sh` → `PRC_RPT_INDUSTRY_LOAN('M04_040')`（`jobnet/CDWH_MONTH_RPT.txt:176,182`）。前段は `M03_030` の `PRC_MRT_INDUSTRY_EXPOSURE`（`MRT_INDUSTRY_EXPOSURE_M` は 3.20）、`M01_010` の `PRC_LOAN_MONTH_END`、日次の `D05_010`・`D06_010`・`D06_020`（流れの図は 3.7）。
- **出力の単位と並び順**: 対象月・報告用業種区分 1 つにつき 1 行（法人個人区分をまたいでまとめる。主キー `BASE_MONTH, REPORT_INDUSTRY_CD`。`ddl/06_rpt.sql:204`）。対象月の行を先に全部消してから入れ直す（`plsql/prc_rpt_industry_loan.sql:47-48`）。並び順は無い。
- **レイアウト**: テーブルなので無し。
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  MIE[(MRT_INDUSTRY_EXPOSURE_M<br/>業種別与信月次<br/>3.20)]
  MI[(MST_INDUSTRY<br/>業種コードマスタ)]
  PD[(CTL_PROC_DATE<br/>処理日付管理)]
  CONST([定数 '999'・'その他・分類不能'・1000000<br/>固定値])
  RUNID([START_RUN の戻り値・SYSTIMESTAMP<br/>システム値])
  M440[M04_040<br/>PRC_RPT_INDUSTRY_LOAN]
  RIL[(RPT_INDUSTRY_LOAN_M<br/>業種別貸出金（当局向け）)]
  MIE --> M440
  MI --> M440
  PD --> M440
  CONST --> M440
  RUNID --> M440
  M440 --> RIL
```

（`MRT_INDUSTRY_EXPOSURE_M` より前の入口からの流れは 3.7 の図のとおり）

#### 項目ごとの移送と編集

略記は 3.6 と同じ。

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日）と `MST_CALENDAR.MONTH_END_BIZ_FLG`（月末営業日フラグ（1:その月の最終営業日）） | `MST_CALENDAR.NEXT_BIZ_DATE` → `CTL_PROC_DATE.PROC_MONTH`（D01_010 の `PRC_SET_PROC_DATE`） → `GET_PROC_MONTH` → `v_month` → `RPT_INDUSTRY_LOAN_M.BASE_MONTH`（M04_040） | 1. 月末営業日に新しい処理日を `TRUNC(…, 'MM')` で月初日にして `PROC_MONTH` に入れる。2. M04_040 で `GET_PROC_MONTH` の値をそのまま入れる（`MRT_INDUSTRY_EXPOSURE_M.BASE_MONTH` からではない） | 編集 | `plsql/prc_set_proc_date.sql:39-44,84-87`、`plsql/pkg_ctl_common.sql:82-94`、`plsql/prc_rpt_industry_loan.sql:37,58` |
| 2 | `REPORT_INDUSTRY_CD` | 報告用業種区分 | `VARCHAR2(3)` NOT NULL | `MST_INDUSTRY.REPORT_INDUSTRY_CD`（報告用業種区分）、当たらなければ定数 `c_other_ind_cd`（`'999'`）。引くキーは受信ファイル `cif_customer.dat`（HULFT `CDWHR01`、顧客管理）の項目（位置【不明】）、顧客に付けるのに `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】） | 受信ファイル `cif_customer.dat` → `STG_CIF_CUSTOMER.INDUSTRY_CD`（業種コード） → `DWH_CUSTOMER.INDUSTRY_CD`（業種コード）（D05_010。3.10） → `DWH_LOAN_MONTH_END.INDUSTRY_CD`（業種コード）（M01_010。結合のキーは受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.CUST_NO` → `DWH_LOAN_CONTRACT.CUST_NO`（3.12） → `LPAD(TO_CHAR(…),10,'0')`） → `MST_INDUSTRY.INDUSTRY_CD`（業種コード）で引く → `MRT_INDUSTRY_EXPOSURE_M.REPORT_INDUSTRY_CD`（報告用業種区分）（M03_030。3.20） → `RPT_INDUSTRY_LOAN_M.REPORT_INDUSTRY_CD`（M04_040） | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/cif_customer.ctl` が渡されていない）。2. D05_010 で業種コードをそのまま入れる（3.10 の `INDUSTRY_CD` の行のとおり）。3. M01_010 で、契約の顧客番号を `LPAD(TO_CHAR(…), 10, '0')` にして `DWH_CUSTOMER` の現在の行（`CURRENT_FLG='1'`）と外部結合し、業種コードを移送（現在の行が無ければ NULL）。4. M03_030 で `MST_INDUSTRY` を業種コードで外部結合し、当たれば報告用業種区分、業種コードが NULL か当たらなければ `NVL` で `'999'`。この値と法人個人区分でまとめる（3.20 の `REPORT_INDUSTRY_CD` の行のとおり）。5. M04_040 で、対象月の行を報告用業種区分でまとめ、その値をそのまま入れる。U40U13D9 | 移送（マスタの値）／固定値（`'999'`。業種が無い・当たらないとき） | `plsql/pkg_dwh_customer.sql:122,141`、`plsql/prc_loan_month_end.sql:83,87,109-111`、`plsql/prc_mrt_industry_exposure.sql:19,59,69-70,72`、`plsql/prc_rpt_industry_loan.sql:59,69,74` |
| 3 | `INDUSTRY_NAME` | 報告用業種名 | `VARCHAR2(100)` NOT NULL | 区分が `'999'` のとき: 定数 `c_unclass_name`（`'その他・分類不能'`）。それ以外: `MST_INDUSTRY.REPORT_INDUSTRY_NAME`（報告用業種名）。区分は 2 の入口から | 2 の道すじの `MRT_INDUSTRY_EXPOSURE_M.REPORT_INDUSTRY_CD` → （`'999'` 以外）`MST_INDUSTRY.REPORT_INDUSTRY_NAME` → `RPT_INDUSTRY_LOAN_M.INDUSTRY_NAME`（M04_040） | 1〜4. 2 の 1〜4 と同じ（区分が決まる）。5. M04_040 で、区分が `'999'` なら `'その他・分類不能'` を入れる（マスタに `'999'` の行があっても、その名前は使わない）。6. それ以外は、`MST_INDUSTRY` を報告用業種区分ごとにまとめた `MAX(REPORT_INDUSTRY_NAME)` を、区分で外部結合して入れる。マスタに無い区分は NULL になり、`NOT NULL` の違反で登録がエラーになる（M03_030 の後にマスタが直されたときに起こりうる【推測】。M03_030 の区分はマスタか `'999'` から来るため）。マスタの値は M04_040 が動く日の内容。U40U13D9 | 固定値（`'999'` のとき）／編集（それ以外。`MAX`） | `plsql/prc_rpt_industry_loan.sql:22-23,60-62,75-81`、`ddl/01_mst.sql:58`、`ddl/06_rpt.sql:197` |
| 4 | `CUST_CNT` | 先数 | `NUMBER(9)` NOT NULL | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（位置【不明】）。まとめるキーに 2 の入口と `MST_PRODUCT.CORP_INDIV_KBN`（法人個人区分（1:法人 2:個人））。行を決めるのに `ln_balance.dat`（HULFT `CDWHR05`）の項目 | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.CUST_NO`（顧客番号） → `DWH_LOAN_CONTRACT.CUST_NO`（顧客番号）（D06_010。3.12） → `DWH_LOAN_MONTH_END.CUST_NO`（顧客番号）（M01_010）、`MST_PRODUCT.CORP_INDIV_KBN` → `DWH_LOAN_MONTH_END.CORP_INDIV_KBN`（法人個人区分）（M01_010） → `MRT_INDUSTRY_EXPOSURE_M.CUST_CNT`（先数）（M03_030。3.20） → `RPT_INDUSTRY_LOAN_M.CUST_CNT`（M04_040） | 1. 取り込みでの編集は【不明】。2. D06_010 で数へ暗黙の変換（3.12 のとおり）。3. M01_010 で `LPAD(TO_CHAR(…), 10, '0')`。法人個人区分は融資商品マスタの値をそのまま入れる（顧客の区分ではない）。4. M03_030 で、報告用業種区分・法人個人区分ごとに `COUNT(DISTINCT CUST_NO)`（3.20 の `CUST_CNT` の行のとおり）。5. M04_040 で、報告用業種区分ごとに `SUM(CUST_CNT)`（法人と個人の行を足す）。同じ顧客が法人向けと個人向けの両方の商品の貸出を持つと、2 回数える。U40B38U13D9（B68） | 編集 | `plsql/pkg_dwh_loan_contract.sql:59,79,98`、`plsql/prc_loan_month_end.sql:83,86,107-108`、`plsql/prc_mrt_industry_exposure.sql:60-61,72-73`、`plsql/prc_rpt_industry_loan.sql:63,70,74` |
| 5 | `LOAN_BAL` | 貸出金残高（百万円、切り捨て） | `NUMBER(15)` NOT NULL | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）。まとめるキーに 2 の入口。換算に定数 `c_unit`（`1000000`） | 受信ファイル `ln_balance.dat` → `STG_LN_BALANCE.PRINCIPAL_BAL`（元金残高（円）） → `DWH_LOAN_BALANCE_WK` → `DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL`（元金残高（円））（D06_020。3.13） → `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`（元金残高（円））（M01_010） → `MRT_INDUSTRY_EXPOSURE_M.PRINCIPAL_BAL`（元金残高（円））（M03_030。3.20） → `RPT_INDUSTRY_LOAN_M.LOAN_BAL`（M04_040） | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl` が渡されていない）。2. D06_020 で `NVL(TO_NUMBER(…), 0)`（3.13 のとおり）。3. M01_010 で月末営業日の値をそのまま移送。4. M03_030 で、報告用業種区分・法人個人区分ごとに `SUM`（円。未収利息は入れない）（3.20 の `PRINCIPAL_BAL` の行のとおり）。5. M04_040 で、報告用業種区分ごとに `SUM`（円）。6. 1,000,000 で割り、`TRUNC` で小数部を切り捨てる（0 の側へ。合計してから区分ごとに 1 回だけ切り捨てるので、区分の値を足しても全体の合計の切り捨てとは合わないことがある）。U40U13D9（B67） | 編集 | `plsql/prc_dwh_loan_balance.sql:56,64-65,71-72`、`plsql/prc_loan_month_end.sql:69,88`、`plsql/prc_mrt_industry_exposure.sql:52,63,72-73`、`plsql/prc_rpt_industry_loan.sql:25,64,71,74` |
| 6 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE` → `CTL_PROC_DATE.PROC_DATE`（処理日）（D01_010） → `GET_PROC_DATE` → `RPT_INDUSTRY_LOAN_M.INS_PROC_DATE`（M04_040） | そのまま移送（M04_040 が動く日の処理日） | 移送（`p_mode='SET'` で手で流したときは引数 `p_date` からの編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/prc_rpt_industry_loan.sql:36,65` |
| 7 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | 6 と同じ | 6 と同じ → `RPT_INDUSTRY_LOAN_M.UPD_PROC_DATE` | そのまま移送 | 移送（同上） | `plsql/prc_rpt_industry_loan.sql:36,66` |
| 8 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `SEQ_CTL_RUN_ID.NEXTVAL`（シーケンス） | `PKG_CTL_COMMON.START_RUN` の戻り値 → `v_run_id` → `RPT_INDUSTRY_LOAN_M.INS_RUN_ID` | そのまま入れる。`START_RUN` が失敗すると NULL で、登録する行があれば `ORA-01400`D28 | システム値 | `plsql/pkg_ctl_common.sql:125,135-140`、`plsql/prc_rpt_industry_loan.sql:35,67` |
| 9 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | `SYSTIMESTAMP` → `RPT_INDUSTRY_LOAN_M.UPD_TS` | そのまま入れる | システム値 | `plsql/prc_rpt_industry_loan.sql:68` |

DDL の列 9（`ddl/06_rpt.sql:195-203`）、`INSERT` の列 9（`plsql/prc_rpt_industry_loan.sql:55-57`）、値 9（`:58-68`）を対にして照らした。既定値・値なしの列は無い。`MRT_INDUSTRY_EXPOSURE_M.LOAN_CNT`（件数）は使わない。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 受信と取り込み: `cif_customer.dat`・`ln_contract.dat`・`ln_balance.dat` が STG_ の表に入る。取り込み方は【不明】 | 制御ファイルが渡されていない | `shell/load_cif.sh:60-63`、`shell/load_loan.sh:61-65` |
| 2 | `DWH_CUSTOMER`・`DWH_LOAN_CONTRACT`・`DWH_LOAN_BALANCE_DAILY` の行の決まりは 3.10・3.12・3.13 の表のとおり | — | 3.10・3.12・3.13 |
| 3 | `DWH_LOAN_MONTH_END`: 3.28 の段 5〜10 と同じ（パーティションを空にしてから入れる、月末営業日の残高、契約と内部結合、商品と内部結合、顧客の現在の行と外部結合（2 行あると止まる）、元金残高 0 かつ `'10'` 以外を外す）。D17D28B38U13 | 3.28 の段 5〜10 | `plsql/prc_loan_month_end.sql:48-49,104-116` |
| 4 | `MRT_INDUSTRY_EXPOSURE_M`: 対象月の行を消してから入れる。月末残高を対象月に絞る | `BASE_MONTH = 対象月` | `plsql/prc_mrt_industry_exposure.sql:34-35,71` |
| 5 | 変わらない: 業種コードマスタと外部結合（主キーなので増えない） | `mi.INDUSTRY_CD = me.INDUSTRY_CD` | `plsql/prc_mrt_industry_exposure.sql:69-70`、`ddl/01_mst.sql:60` |
| 6 | まとまる: 報告用業種区分（当たらなければ `'999'`）・法人個人区分ごと。業種が無い・当たらない貸出は `'999'` の行にまとまる（3.20 の表のとおり）。D28B46U40D9 | `NVL(mi.REPORT_INDUSTRY_CD, '999'), me.CORP_INDIV_KBN` | `plsql/prc_mrt_industry_exposure.sql:72-73` |
| 7 | `RPT_INDUSTRY_LOAN_M`: 対象月の行を全部消す（入力が 0 件でも消して 0 行で正常に終わる）B53 | `BASE_MONTH = 対象月` | `plsql/prc_rpt_industry_loan.sql:40-43,47-48` |
| 8 | 減る: 対象月の行だけ | `ie.BASE_MONTH = 対象月` | `plsql/prc_rpt_industry_loan.sql:73` |
| 9 | まとまる: 報告用業種区分ごと（法人個人区分が消える） | `GROUP BY ie.REPORT_INDUSTRY_CD` | `plsql/prc_rpt_industry_loan.sql:74` |
| 10 | 増えない: 業種コードマスタを報告用業種区分ごとに 1 行にして外部結合。名前が NULL になる区分（`'999'` 以外）があると登録全体がエラーで 0 行。全体を確定（例外なら `ROLLBACK`）。`START_RUN` が失敗し登録する行があれば `ORA-01400` で 0 行D28 | `GROUP BY mi.REPORT_INDUSTRY_CD`、`nm.rpt_cd = ag.rpt_cd` | `plsql/prc_rpt_industry_loan.sql:75-81,86,88-92` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: D9、B38、U13、U40、D28、B67、B68 ／ 関わる番号（行の有無）: D9、D17、D28、B38、U13、D28、B46、U40、B53、D28

### 3.31 RPT_MGMT_MONTHLY（経営会議月報）

- **作るジョブとサブプログラム**: ジョブネット `CDWH_MONTH_RPT`（月次 当局向け報告・経営月報。`sd=1,*3`、18:00。`*3` の読み方は【不明】）→ `JN_M05_RPT_MGMT`（経営月報作成・送信）→ ジョブ `M05_010`（経営会議月報）→ `run_plsql.sh` → `PRC_RPT_MGMT_MONTHLY('M05_010')`（経営会議月報作成）（`jobnet/CDWH_MONTH_RPT.txt:11-13,251-262`、`shell/run_plsql.sh:33,46-57`、`plsql/prc_rpt_mgmt_monthly.sql:24-149`）。
  - **ジョブの順序（前提）**: `JN_M05_RPT_MGMT` は同じルートの `JN_M04_RPT_REG`（当局向け報告作成・送信、21:00 開始）の後に `ar=` でつながる（`jobnet/CDWH_MONTH_RPT.txt:16`）。`JN_M04_RPT_REG` の中で `M04_010`（`PKG_RPT_RISK_LOAN`、`RPT_RISK_LOAN_M` を作る）は `M04_060` → `M04_070` → `M04_080` の先行なので（`jobnet/CDWH_MONTH_RPT.txt:130,135-136`）、`M05_010` が動くときは `M04_010` が終わっている【事実】（先行が異常で終わると後続が動かないのは `RPT_MGMT_MONTHLY/30-detail-design.md` の 4. の「ジョブ（JP1）」が引く `jp1-unit-definition.md` による）。一方、`MRT_LOAN_PORTFOLIO_M`・`MRT_DELINQ_SUMMARY_M`・`MRT_BRANCH_KPI_M` を作る `M03_020`・`M03_010`・`M03_050` は別のルートジョブネット `CDWH_MONTH_END`（月末営業日に `month_check.sh` が `ajsentry` で登録。`jobnet/CDWH_MONTH_END.txt:9,50-124`、`shell/month_check.sh:29-31`）にあり、`CDWH_MONTH_RPT` との間に `ar=` は無い。月末営業日の月次集計が第 3 運用日【不明】の `M05_010` より前に終わっている前提と考えられる【推測】（暦の順だけで前提を満たす。棚卸しの 11.、`MRT_MONTHLY/30-detail-design.md` の 5. の #12）。`JN_M02_RATING`（`DWH_OBLIGOR_RATING` を作る）と `JN_M04_RPT_REG` の間にも `ar=` が無い（`jobnet/CDWH_MONTH_RPT.txt:16-19`）。
- **出力の単位と並び順**: 先に `BASE_MONTH = 対象月` の行を全部消し、`MST_REPORT_ITEM`（報告項目マスタ）の `REPORT_ID = 'MGMT01'` の 1 行につき 1 行を登録する（初期値では 5 行。本番の行数は【不明】）。並びの指定は無く、読む側の `PKG_FILE_EXPORT` は `ORDER BY ITEM_CD` で読み直す（`plsql/prc_rpt_mgmt_monthly.sql:96-97,122,129`、`plsql/pkg_file_export.sql:284`）。
- **レイアウト**: テーブルなので該当しない。
- **置き場所**: —

#### 流れの図

```mermaid
flowchart LR
  F_LB[/ln_balance.dat<br/>CDWHR05/] --> S_LB[(STG_LN_BALANCE)]
  F_LC[/ln_contract.dat<br/>CDWHR04/] --> S_LC[(STG_LN_CONTRACT)]
  F_RS[/ln_repay_sched.dat<br/>CDWHR06/] --> S_RS[(STG_LN_REPAY_SCHED)]
  F_RR[/ln_repay_result.dat<br/>CDWHR07/] --> S_RR[(STG_LN_REPAY_RESULT)]
  F_AB[/acc_balance.dat<br/>CDWHR10/] --> S_AB[(STG_ACC_BALANCE)]
  F_SR[/sin_rating.csv<br/>CDWHR12/] --> S_SE[(STG_SIN_RATING_EXT<br/>外部表)]
  S_LB --> P_LB[D06_020<br/>PRC_DWH_LOAN_BALANCE] --> T_LBD[(DWH_LOAN_BALANCE_DAILY<br/>3.13)]
  S_LC --> P_LC[D06_010<br/>PKG_DWH_LOAN_CONTRACT.RUN] --> T_LC[(DWH_LOAN_CONTRACT<br/>3.12)]
  S_RR --> P_RR[D06_030<br/>PRC_DWH_REPAY_RESULT] --> T_RR[(DWH_REPAY_RESULT)]
  S_RS --> P_RS[D06_040<br/>PRC_DWH_REPAY_SCHEDULE]
  T_RR --> P_RS --> T_RS[(DWH_REPAY_SCHEDULE)]
  T_RS --> P_DC[D08_010<br/>PKG_DELINQ_CALC.RUN]
  T_LC --> P_DC
  MDC[(MST_DELINQ_CLASS)] --> P_DC --> T_DD[(DWH_DELINQUENCY_DAILY<br/>3.14)]
  S_AB --> P_DB[D07_010<br/>PRC_DWH_DEPOSIT_BALANCE] --> T_DB[(DWH_DEPOSIT_BALANCE)]
  T_LBD --> P_ME[M01_010<br/>PRC_LOAN_MONTH_END]
  T_LC --> P_ME
  T_DD --> P_ME
  MPR[(MST_PRODUCT)] --> P_ME --> T_ME[(DWH_LOAN_MONTH_END)]
  S_SE --> P_SL[M02_020<br/>PRC_STG_SIN_RATING_LOAD] --> S_SR[(STG_SIN_RATING)]
  S_SR --> P_OR[M02_040<br/>PKG_OBLIGOR_RATING.RUN]
  T_ME --> P_OR --> T_OR[(DWH_OBLIGOR_RATING)]
  T_ME --> P_LP[M03_020<br/>PRC_MRT_LOAN_PORTFOLIO_M] --> LP[(MRT_LOAN_PORTFOLIO_M<br/>3.18)]
  T_LC --> P_LP
  T_ME --> P_DS[M03_010<br/>PRC_MRT_DELINQ_SUMMARY_M] --> DS[(MRT_DELINQ_SUMMARY_M<br/>3.17)]
  T_ME --> P_BK[M03_050<br/>PRC_MRT_BRANCH_KPI] --> BK[(MRT_BRANCH_KPI_M<br/>3.22)]
  T_DB --> P_BK
  T_ME --> P_RL[M04_010<br/>PKG_RPT_RISK_LOAN.RUN]
  T_OR --> P_RL
  MOC[(MST_OBLIGOR_CLASS)] --> P_RL --> RL[(RPT_RISK_LOAN_M<br/>3.26)]
  CAL[(MST_CALENDAR)] --> P_SD[D01_010<br/>PRC_SET_PROC_DATE] --> CPD[(CTL_PROC_DATE)]
  MRI[(MST_REPORT_ITEM)] --> RMM[M05_010<br/>PRC_RPT_MGMT_MONTHLY]
  LP --> RMM
  DS --> RMM
  BK --> RMM
  RL --> RMM
  CPD --> RMM
  OLD[(RPT_MGMT_MONTHLY<br/>前月・前年同月の行)] --> RMM
  SYS([SEQ_CTL_RUN_ID・SYSTIMESTAMP]) --> RMM
  RMM --> OUT[(RPT_MGMT_MONTHLY<br/>経営会議月報)]
```

（受信ファイルから STG_ の 11 表への取り込みは SQL*Loader（`load_loan.sh`・`load_acc.sh`）。処理日 `CTL_PROC_DATE` は図の全部の処理が読むが、矢印は `M05_010` にだけ描いた）

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行）と、新しい処理日の行の `MST_CALENDAR.MONTH_END_BIZ_FLG`（月末営業日フラグ（1:その月の最終営業日）） | `MST_CALENDAR.NEXT_BIZ_DATE`・`MONTH_END_BIZ_FLG` → `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））（D01_010 の `PRC_SET_PROC_DATE`）→ `GET_PROC_MONTH` → `v_month` → `RPT_MGMT_MONTHLY.BASE_MONTH` | 1. D01_010: 新しい処理日（翌営業日）の月末営業日フラグが `'1'` の日だけ、新しい処理日を `TRUNC(…,'MM')` して対象月に入れる。それ以外の日は前の値のまま（`p_mode='SET'` で手で流したときは引数 `p_date` の日付で同じ判定）。2. `M05_010`: `GET_PROC_MONTH` の値をそのまま入れる。B2 | 編集 | `plsql/prc_set_proc_date.sql:39-44,54,62-65,84-87`、`plsql/pkg_ctl_common.sql:82-94`、`plsql/prc_rpt_mgmt_monthly.sql:48,106`、`ddl/06_rpt.sql:218` |
| 2 | `ITEM_CD` | 項目コード | `VARCHAR2(20)` NOT NULL | `MST_REPORT_ITEM.ITEM_CD`（項目コード）（主管部署が保守。初期値は `plsql/00_param.sql:143-147` の 5 行: `LOAN_BAL_TOTAL`・`NEW_LOAN_AMT`・`DELINQ_RATE`・`DEPOSIT_BAL_TOTAL`・`DISCLOSURE_RATIO`） | `MST_REPORT_ITEM.ITEM_CD`（`REPORT_ID = 'MGMT01'` の行）→ `RPT_MGMT_MONTHLY.ITEM_CD` | そのまま移送 | 移送 | `plsql/prc_rpt_mgmt_monthly.sql:29,107,122,129`、`ddl/01_mst.sql:160` |
| 3 | `ITEM_NAME` | 項目名 | `VARCHAR2(200)` NOT NULL | `MST_REPORT_ITEM.ITEM_NAME`（項目名）（初期値は `'貸出残高合計'` など。`plsql/00_param.sql:143-147`） | `MST_REPORT_ITEM.ITEM_NAME` → `RPT_MGMT_MONTHLY.ITEM_NAME` | そのまま移送（`M05_010` が流れたときのマスタの名前） | 移送 | `plsql/prc_rpt_mgmt_monthly.sql:108`、`ddl/01_mst.sql:161` |
| 4 | `CURR_VALUE`（`ITEM_CD = 'LOAN_BAL_TOTAL'`） | 当月値 | `NUMBER(18,4)` | 受信ファイル `ln_balance.dat`（HULFT `CDWHR05`、融資システム）の項目（位置【不明】）。行の有無を決めるもの: `ln_contract.dat`（`CDWHR04`、融資システム）の項目（貸出番号・契約状態・融資商品コード。位置【不明】）、`MST_PRODUCT`、処理日・対象月（`MST_CALENDAR`） | 受信ファイル `ln_balance.dat` → `STG_LN_BALANCE.PRINCIPAL_BAL`（元金残高（円））→ `DWH_LOAN_BALANCE_WK.PRINCIPAL_BAL`（元金残高（円））（D06_020 `PRC_DWH_LOAN_BALANCE`）→ `DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL`（元金残高（円））（パーティション交換）→ `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`（元金残高（円））（M01_010 `PRC_LOAN_MONTH_END`）→ `MRT_LOAN_PORTFOLIO_M.PRINCIPAL_BAL`（元金残高（円））（M03_020）→ `v_loan_bal` → `RPT_MGMT_MONTHLY.CURR_VALUE` | 1. 3.18 の `PRINCIPAL_BAL` の行のとおり（取り込みは【不明】（制御ファイル `/cdwh/ctl/ln_balance.ctl` が渡されていない）→ `TO_NUMBER`・`NVL(…,0)` → 交換でそのまま → 月末営業日の行を貸出ごとにそのまま → 店・商品・法人個人区分ごとに `SUM`）。2. `M05_010`: `MRT_LOAN_PORTFOLIO_M` の `BASE_MONTH = 対象月` の全行を `SUM` する。行が無ければ NULL。丸め無し（円）。3. `CASE` で `ITEM_CD = 'LOAN_BAL_TOTAL'` の行に入れる。整数部が 14 桁を超えると登録でエラー。B59B46D17B38U13D6D10B6B7U2（B72）（B74） | 編集 | `shell/load_loan.sh:62-65`、`plsql/prc_dwh_loan_balance.sql:56,64-65,71-72`、`plsql/prc_loan_month_end.sql:69,88,104-116`、`plsql/prc_mrt_loan_portfolio_m.sql:53,66,77-80`、`plsql/prc_rpt_mgmt_monthly.sql:59,62-64,110` |
| 4 | `CURR_VALUE`（`ITEM_CD = 'NEW_LOAN_AMT'`） | 当月値 | `NUMBER(18,4)` | 受信ファイル `ln_contract.dat`（HULFT `CDWHR04`、融資システム）の項目（契約金額・契約日。位置【不明】）。行の有無を決めるもの: `ln_balance.dat`（`CDWHR05`）、`MST_PRODUCT`、処理日・対象月（`MST_CALENDAR`） | 受信ファイル `ln_contract.dat` → `STG_LN_CONTRACT.CONTRACT_AMT`（契約金額（円））・`CONTRACT_YMD`（契約日（YYYYMMDD））→ `DWH_LOAN_CONTRACT.CONTRACT_AMT`（契約金額（円））・`CONTRACT_DATE`（契約日）（D06_010 `PKG_DWH_LOAN_CONTRACT.RUN`）→ `DWH_LOAN_MONTH_END.NEW_LOAN_FLG`（当月新規実行フラグ）（M01_010）と `DWH_LOAN_CONTRACT.CONTRACT_AMT` → `MRT_LOAN_PORTFOLIO_M.NEW_LOAN_AMT`（当月新規実行額（円））（M03_020）→ `v_new_loan` → `RPT_MGMT_MONTHLY.CURR_VALUE` | 1. 3.18 の `NEW_LOAN_AMT` の行のとおり（取り込みは【不明】（制御ファイル `/cdwh/ctl/ln_contract.ctl` が渡されていない）→ 契約金額は `TO_NUMBER`、契約日は `TO_DATE(…,'YYYYMMDD')` → 契約日が対象月の中なら当月新規実行フラグ `'1'` → フラグ `'1'` の貸出の契約金額を店・商品・法人個人区分ごとに `SUM`、NULL なら 0）。2. `M05_010`: `BASE_MONTH = 対象月` の全行を `SUM`。行が無ければ NULL。丸め無し（円）。3. `CASE` で `'NEW_LOAN_AMT'` の行に入れる。B59B46B49D17B38B39U13D6D10B6B7U2（B72）（B74） | 編集 | `shell/load_loan.sh:62-65`、`plsql/pkg_dwh_loan_contract.sql:62,64,73-77,82,84,98-99`、`plsql/prc_loan_month_end.sql:94-99,104-116`、`plsql/prc_mrt_loan_portfolio_m.sql:55,69,75-80`、`plsql/prc_rpt_mgmt_monthly.sql:60,62-64,111` |
| 4 | `CURR_VALUE`（`ITEM_CD = 'DELINQ_RATE'`） | 当月値 | `NUMBER(18,4)` | 分子: 受信ファイル `ln_repay_sched.dat`（`CDWHR06`）・`ln_repay_result.dat`（`CDWHR07`）・`ln_contract.dat`（`CDWHR04`）の項目（いずれも融資システム、位置【不明】）、`MST_DELINQ_CLASS`、処理日（`MST_CALENDAR.NEXT_BIZ_DATE`）。分母: `ln_balance.dat`（`CDWHR05`）・`ln_contract.dat` の行、`MST_PRODUCT`、対象月 | 分子: 受信ファイル `ln_repay_sched.dat` → `STG_LN_REPAY_SCHED.DUE_YMD`（約定日（YYYYMMDD））・`SCHED_PRINCIPAL`（約定元金（円））・`SCHED_INTEREST`（約定利息（円））→ `DWH_REPAY_SCHEDULE.DUE_DATE`（約定日）・`UNPAID_AMT`（未収額（円））（D06_040）、受信ファイル `ln_repay_result.dat` → `STG_LN_REPAY_RESULT.PAY_PRINCIPAL`（入金元金（円））・`PAY_INTEREST`（入金利息（円））→ `DWH_REPAY_RESULT`（D06_030）→ 同 → `DWH_DELINQUENCY_DAILY.DELINQ_CLASS`（延滞区分）（D08_010 `PKG_DELINQ_CALC`。契約は `DWH_LOAN_CONTRACT.STATUS_CD`（契約状態））→ `DWH_LOAN_MONTH_END.DELINQ_CLASS`（延滞区分）（M01_010）→ `MRT_DELINQ_SUMMARY_M.LOAN_CNT`（件数）（M03_010）→ `v_delinq_cnt`。分母: `DWH_LOAN_MONTH_END` の行（上の `LOAN_BAL_TOTAL` の道すじ）→ `MRT_LOAN_PORTFOLIO_M.LOAN_CNT`（件数）（M03_020）→ `v_loan_cnt`。→ `v_delinq_rate` → `RPT_MGMT_MONTHLY.CURR_VALUE` | 1. 3.17 の `LOAN_CNT` の行のとおり（3.14 の `DELINQ_CLASS` の行のとおり延滞区分を決め → 月末残高では延滞状況の行が無ければ `'0'` → 対象月・`DELINQ_CLASS <> '0'` の貸出を店・商品・延滞区分ごとに `COUNT(*)`、組が無ければ 0）。2. 3.18 の `LOAN_CNT` の行のとおり（対象月の月末残高を店・商品・法人個人区分ごとに `COUNT(*)`）。3. `M05_010`: 延滞集計月次の対象月の `LOAN_CNT` を `SUM`（`v_delinq_cnt`）、貸出ポートフォリオ月次の対象月の `LOAN_CNT` を `SUM`（`v_loan_cnt`）。4. `v_loan_cnt` が NULL か 0 なら NULL。5. それ以外は `NVL(v_delinq_cnt, 0)` ÷ `v_loan_cnt` × 100 を小数点以下 4 桁で四捨五入（`ROUND(…,4)`。途中の丸め無し）。6. `CASE` で `'DELINQ_RATE'` の行に入れる。B57B59B46B48D17B38U13D14B24U17D6D7D10B6B7B8U2（B72）（B74） | 編集 | `plsql/pkg_delinq_calc.sql:61,77-79,93-95,105,114-116`、`plsql/prc_loan_month_end.sql:91,112-114`、`plsql/prc_mrt_delinq_summary_m.sql:66,68-73,97,105-109`、`plsql/prc_mrt_loan_portfolio_m.sql:65,77-80`、`plsql/prc_rpt_mgmt_monthly.sql:61,67-77,112` |
| 4 | `CURR_VALUE`（`ITEM_CD = 'DEPOSIT_BAL_TOTAL'`） | 当月値 | `NUMBER(18,4)` | 受信ファイル `acc_balance.dat`（HULFT `CDWHR10`、勘定系）の項目（残高・店番・解約日。位置【不明】）。どの日の残高かを決めるもの: 処理日（`MST_CALENDAR.NEXT_BIZ_DATE`）と対象月 | 受信ファイル `acc_balance.dat` → `STG_ACC_BALANCE.BALANCE`（残高（円））→ `DWH_DEPOSIT_BALANCE.BALANCE`（残高（円））（各営業日の D07_010 `PRC_DWH_DEPOSIT_BALANCE`。`BASE_DATE` はその日の処理日）→ `MRT_BRANCH_KPI_M.DEPOSIT_BAL`（預金残高（円））（M03_050）→ `v_deposit_bal` → `RPT_MGMT_MONTHLY.CURR_VALUE` | 1. 3.22 の `DEPOSIT_BAL` の行のとおり（取り込みは【不明】（制御ファイル `/cdwh/ctl/acc_balance.ctl` が渡されていない）→ 解約日の無い口座だけ `NVL(TO_NUMBER(…),0)` で登録 → 対象月の預金残高のいちばん遅い基準日の行を店ごとに `SUM`、無ければ 0）。2. `M05_010`: `MRT_BRANCH_KPI_M` の対象月の全行を `SUM`。行が無ければ NULL。丸め無し（円）。対象月の預金残高が 1 行も無くても、貸出の行で店の行ができていれば 0 になり NULL にはならない（`prc_mrt_branch_kpi.sql:102`）。3. `CASE` で `'DEPOSIT_BAL_TOTAL'` の行に入れる。B59B51B14B15B17U10U2（B72）（B74） | 編集 | `shell/load_acc.sh:94`、`plsql/prc_dwh_deposit_balance.sql:44,46,49,55-57`、`plsql/prc_mrt_branch_kpi.sql:40-44,88-94,102,106-107,116`、`plsql/prc_rpt_mgmt_monthly.sql:80-83,113` |
| 4 | `CURR_VALUE`（`ITEM_CD = 'DISCLOSURE_RATIO'`） | 当月値 | `NUMBER(18,4)` | 受信ファイル `ln_balance.dat`（`CDWHR05`。元金残高・未収利息）、`ln_contract.dat`（`CDWHR04`。顧客番号・条件変更フラグ・融資商品コード・契約状態）、`ln_repay_sched.dat`（`CDWHR06`）・`ln_repay_result.dat`（`CDWHR07`）（三月以上延滞フラグのもと）の項目（いずれも融資システム、位置【不明】）、`sin_rating.csv`（`/cdwh/recv/sin/`、HULFT `CDWHR12`、審査システム）の債務者区分（外部表の定義の順の列）、`MST_OBLIGOR_CLASS.DISCLOSURE_CLASS`（開示債権区分）、`MST_PRODUCT.CORP_INDIV_KBN`（法人個人区分）、`MST_DELINQ_CLASS`、定数 `'4'`・`'0'`、処理日・対象月 | 受信ファイル `ln_balance.dat` → `STG_LN_BALANCE.PRINCIPAL_BAL`（元金残高（円））・`ACCRUED_INT`（未収利息（円））→ `DWH_LOAN_BALANCE_DAILY`（3.13）→ `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`・`ACCRUED_INT`（M01_010）。`ln_repay_sched.dat`・`ln_repay_result.dat` → … → `DWH_DELINQUENCY_DAILY.DELINQ_3M_FLG`（三月以上延滞フラグ（1:該当））（3.14）→ `DWH_LOAN_MONTH_END.DELINQ_3M_FLG`。`ln_contract.dat` → `STG_LN_CONTRACT.RESTRUCT_FLG`（条件変更フラグ（1:貸出条件緩和あり））・`CUST_NO`（顧客番号）→ `DWH_LOAN_CONTRACT`（3.12）→ `DWH_LOAN_MONTH_END.RESTRUCT_FLG`（条件変更フラグ）・`CUST_NO`（顧客番号）。`sin_rating.csv` → `STG_SIN_RATING_EXT.OBLIGOR_CLASS`（債務者区分）→ `STG_SIN_RATING.OBLIGOR_CLASS`（債務者区分）（M02_020）→ `DWH_OBLIGOR_RATING.OBLIGOR_CLASS`（債務者区分（補正後））（M02_040。当月と前月）→ `MST_OBLIGOR_CLASS.DISCLOSURE_CLASS` → `RPT_RISK_LOAN_M.BANKRUPT_ETC_AMT`（破産更生債権及びこれらに準ずる債権（円））・`DOUBTFUL_AMT`（危険債権（円））・`DELINQ_3M_AMT`（三月以上延滞債権（円））・`RESTRUCT_AMT`（貸出条件緩和債権（円））・`TOTAL_AMT`（合計（円））の合計行（`CORP_INDIV_KBN = '0'`）（M04_010）→ `v_disc_ratio` → `RPT_MGMT_MONTHLY.CURR_VALUE` | 1. 3.26 の `BANKRUPT_ETC_AMT`・`DOUBTFUL_AMT`・`DELINQ_3M_AMT`・`RESTRUCT_AMT`・`TOTAL_AMT` の行と、合計行の `CORP_INDIV_KBN`（`'0'`）の行のとおり（貸出ごとに 元金残高 ＋ 未収利息 → 開示債権区分を当月の債務者区分 → 前月 → `'4'` の順で決める → 区分とフラグで振り分けて `GROUP BY ROLLUP` で合計。丸め無し）。2. `M05_010`: `RPT_RISK_LOAN_M` の `BASE_MONTH = 対象月` かつ `CORP_INDIV_KBN = '0'` の行を選ぶ。3. 4 列を足す（4 列とも `NOT NULL`）。4. `TOTAL_AMT` が 0 なら NULL（`NULLIF`）。5. 3 ÷ 4 × 100 を小数点以下 4 桁で四捨五入（`ROUND(…,4)`）。6. `MAX` を取る（当たる行は 0 か 1 行。0 行なら NULL）。7. `CASE` で `'DISCLOSURE_RATIO'` の行に入れる。`NORMAL_AMT`（正常債権（円））は使わない。B59B42B52U42B53B41B42B43U16D17B38U13D13D14B24U17U48D6D7D10B6B7B8B1U2（B72）（B74） | 編集 | `ddl/03_stg.sql:303-327`、`plsql/prc_stg_sin_rating_load.sql:39-58`、`plsql/prc_loan_month_end.sql:69-70,73-74,83,88-89,92-93`、`plsql/pkg_rpt_risk_loan.sql:102-146`、`plsql/prc_rpt_mgmt_monthly.sql:85-92,114`、`ddl/06_rpt.sql:89-92` |
| 4 | `CURR_VALUE`（上の 5 つ以外の `ITEM_CD`） | 当月値 | `NUMBER(18,4)` | 無し（`MST_REPORT_ITEM` に足された別の項目コード） | — | `CASE` に `ELSE` が無いので NULL が入る。警告の判定にもかからない。B59（B72）（B74） | 値なし | `plsql/prc_rpt_mgmt_monthly.sql:109-115,134` |
| 5 | `PREV_VALUE` | 前月値 | `NUMBER(18,4)` | `RPT_MGMT_MONTHLY.CURR_VALUE`（当月値）の前月の行（前の月の `M05_010` が登録した値。その値の入口と編集は、前の月の回の上の `CURR_VALUE` の行） | 前の月の回の `RPT_MGMT_MONTHLY.CURR_VALUE`（`BASE_MONTH = ADD_MONTHS(対象月, -1)`、同じ `ITEM_CD`）→ `RPT_MGMT_MONTHLY.PREV_VALUE` | 1. 外部結合で前月の行を探し、当月値をそのまま写す。2. 前月の行が無ければ NULL（初めての月、前月の `M05_010` が流れていない、前月のマスタに同じ項目コードが無い）。前月を後から流し直しても、作り済みの当月の行は変わらない。B58 | 移送 | `plsql/prc_rpt_mgmt_monthly.sql:100,116,123-125` |
| 6 | `YOY_VALUE` | 前年同月値 | `NUMBER(18,4)` | `RPT_MGMT_MONTHLY.CURR_VALUE`（当月値）の 12 か月前の行（12 か月前の `M05_010` が登録した値） | 12 か月前の回の `RPT_MGMT_MONTHLY.CURR_VALUE`（`BASE_MONTH = ADD_MONTHS(対象月, -12)`、同じ `ITEM_CD`）→ `RPT_MGMT_MONTHLY.YOY_VALUE` | 1. 外部結合で前年同月の行を探し、当月値をそのまま写す。2. 行が無ければ NULL。B58 | 移送 | `plsql/prc_rpt_mgmt_monthly.sql:117,126-128` |
| 7 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日）（`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE` → `CTL_PROC_DATE.PROC_DATE`（処理日）（D01_010 の `PRC_SET_PROC_DATE`）→ `GET_PROC_DATE` → `v_proc_date` → `RPT_MGMT_MONTHLY.INS_PROC_DATE` | そのまま移送（`p_mode='SET'` で手で流したときは引数 `p_date` を `TO_DATE(…,'YYYYMMDD')` した値）。`M05_010` が動いた時点の処理日 | 移送（`SET` で流したときは編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:66-78`、`plsql/prc_rpt_mgmt_monthly.sql:47,118` |
| 8 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | 同上 | 同上 → `RPT_MGMT_MONTHLY.UPD_PROC_DATE` | 同上（登録のときも登録処理日と同じ値） | 移送（`SET` で流したときは編集） | `plsql/prc_rpt_mgmt_monthly.sql:47,119` |
| 9 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | システム値（シーケンス `SEQ_CTL_RUN_ID`） | `SEQ_CTL_RUN_ID.NEXTVAL` → `PKG_CTL_COMMON.START_RUN` の戻り値 → `v_run_id` → `RPT_MGMT_MONTHLY.INS_RUN_ID` | そのまま入れる。`START_RUN` が失敗すると NULL で、登録が `NOT NULL` 違反（ORA-01400）になる。D28 | システム値 | `plsql/pkg_ctl_common.sql:125,136-140`、`plsql/prc_rpt_mgmt_monthly.sql:46,120` |
| 10 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | システム値（`SYSTIMESTAMP`） | `SYSTIMESTAMP` → `RPT_MGMT_MONTHLY.UPD_TS` | そのまま入れる | システム値 | `plsql/prc_rpt_mgmt_monthly.sql:121` |

DDL の 10 列（`ddl/06_rpt.sql:218-227`）を全部載せた。既定値の列は無い。`CURR_VALUE` は項目コードで入口が変わるので 6 行に分けた（項目の数は 10）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 前段（3.18・3.17・3.22・3.26） | 月末残高（`DWH_LOAN_MONTH_END`）は、処理日の貸出残高のうち契約があり、「元金残高 0 かつ契約状態 `'10'` 以外」でない貸出（減る）。そこから貸出ポートフォリオ月次（店・商品・法人個人区分）、延滞集計月次（店・商品・延滞区分。延滞のある貸出だけ）、リスク管理債権（法人個人区分＋合計行）にまとまる。店別KPI月次は貸出・新規実行・月末営業日の預金のどれかがある店ごと。各段の詳しい条件は 3.18・3.17・3.22・3.26 の「行の絞り込みと単位の変わり目」のとおり。B38U13B46 | 3.x のとおり | `plsql/prc_loan_month_end.sql:104-116`、`plsql/prc_mrt_loan_portfolio_m.sql:77-80`、`plsql/prc_mrt_delinq_summary_m.sql:68-73,105-109`、`plsql/prc_mrt_branch_kpi.sql:75-77,92-94,103-107`、`plsql/pkg_rpt_risk_loan.sql:123,146` |
| 1 | 対象月の既存の行を全部消す（項目コードで絞らない） | `BASE_MONTH = 対象月` | `plsql/prc_rpt_mgmt_monthly.sql:96-97` |
| 2 | 貸出ポートフォリオ月次の対象月の行が、全体で 1 つの値（貸出残高合計・新規実行額・貸出件数）にまとまる | `BASE_MONTH = 対象月`、`SUM` | `plsql/prc_rpt_mgmt_monthly.sql:59-64` |
| 3 | 延滞集計月次の対象月の行が、1 つの値（延滞件数）にまとまる | `BASE_MONTH = 対象月`、`SUM` | `plsql/prc_rpt_mgmt_monthly.sql:67-70` |
| 4 | 店別KPI月次の対象月の行が、1 つの値（預金残高合計）にまとまる | `BASE_MONTH = 対象月`、`SUM` | `plsql/prc_rpt_mgmt_monthly.sql:80-83` |
| 5 | リスク管理債権の対象月の行のうち、合計行だけを使う（法人・個人の行は外す） | `BASE_MONTH = 対象月`、`CORP_INDIV_KBN = '0'`（主キー `(BASE_MONTH, CORP_INDIV_KBN)` なので 0 か 1 行） | `plsql/prc_rpt_mgmt_monthly.sql:87-92`、`ddl/06_rpt.sql:99` |
| 6 | 報告項目マスタの行を `MGMT01` に絞る。1 項目 1 行になる（同じ `ITEM_CD` が 2 行あると登録で主キー違反、0 行なら月報は 0 行）U44 | `REPORT_ID = 'MGMT01'` | `plsql/prc_rpt_mgmt_monthly.sql:122,129`、`ddl/01_mst.sql:165`、`ddl/06_rpt.sql:228` |
| 7 | 前月・前年同月の行を外部結合でつなぐ。主キー `(BASE_MONTH, ITEM_CD)` なので行は増えない | `ITEM_CD`、`ADD_MONTHS(対象月, -1)`・`-12` | `plsql/prc_rpt_mgmt_monthly.sql:123-128`、`ddl/06_rpt.sql:228` |
| 8 | 削除と登録を `:142` で一緒に確定する。途中で例外になれば取り消して前の内容のまま残る（`START_RUN` の失敗で `INS_RUN_ID` が NULL のときを含む）D28 | `COMMIT` / `ROLLBACK` | `plsql/prc_rpt_mgmt_monthly.sql:120,142,144-148` |

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: B1、B2、U2、D28、B57、B58、B59、B46、B48、B49、B51、B42、B52、U42、B53、B41、B42、B43、U16、D17、B38、B39、U13、D13、D14、B24、U17、U48、B14、B15、B17、U10、D6、D7、D10、B6、B7、B8、B72、B74 ／ 関わる番号（行の有無）: D28、U44

### 3.32 受信ファイル 11 本（`/cdwh/recv/{cif,loan,acc}/*.dat`）（顧客基本ファイルほか【推測】。入口への書き戻し）

- **作るジョブとサブプログラム**: ジョブネット `JN_D11_END`（日次終了）のジョブ `D11_030`（受信ファイル退避）→ シェル `archive_recv.sh`（受信ファイル退避）。PL/SQL は呼ばない（`jobnet/CDWH_DAILY.txt:627`、`shell/archive_recv.sh:1-68`）。
- **出力の単位と並び順**: 受信ファイル 1 本を 1 つの退避ファイル `<名前>.dat.gz` にする（中身は変えずに `gzip` で圧縮するだけ）。処理の順はフォルダ `cif` → `loan` → `acc`、フォルダの中はシェルのワイルドカード `*.dat` が並べる順（`shell/archive_recv.sh:37-38`）。順に意味は無い。
- **レイアウト**: 退避ファイルは `gzip -c <受信ファイル>` の出力で、名前は `basename <受信ファイル>` に `.gz` を付けたもの（`cif_customer.dat.gz` など）。中身は受信ファイルのまま（受信ファイルのレイアウトは渡されていない。棚卸しの 1.）。同じ名前の退避ファイルがあれば `>` で上書きする【事実】（`shell/archive_recv.sh:40`）。圧縮できたら元の受信ファイルを `rm -f` で消す（同）。
- **置き場所**: `${CDWH_ARCHIVE}/<処理日>/` ＝ `/cdwh/archive/<処理日 YYYYMMDD>/`（`shell/archive_recv.sh:25,30-31`、`shell/batch.env:42`）。フォルダ名の処理日は `get_proc_date`（`CTL_PROC_DATE.PROC_DATE`（処理日）を `TO_CHAR(…, 'YYYYMMDD')`。`shell/batch.env:94-96`）。退避フォルダは、更新日時が `ARCHIVE_KEEP_DAYS`（31）日より古いものを、名前が 8 桁の数字のものに限って `rm -rf` で消す（`shell/archive_recv.sh:57-66`、`shell/batch.env:49`）。元の置き場所 `/cdwh/recv/{cif,loan,acc}/` は HULFT の集信管理情報の `FILENAME=` と同じ（`data/hulft/hulft_rcv.prm:6,22,38,54,70,86,102,118,134,150,166`）。

#### 流れの図

```mermaid
flowchart LR
  HUL([HULFT の集信<br/>CDWHR01〜11]) --> RCV[/"受信ファイル 11 本<br/>/cdwh/recv/{cif,loan,acc}/*.dat"/]
  PD[(CTL_PROC_DATE<br/>処理日付管理)] --> AR
  RCV --> AR[D11_030 受信ファイル退避<br/>archive_recv.sh]
  AR -->|gzip -c して置く| GZ[/"退避ファイル【推測】<br/>/cdwh/archive/処理日/名前.dat.gz"/]
  AR -->|rm -f| DEL([元の受信ファイルを削除])
  AR -->|31 日より古いフォルダを rm -rf| OLD([古い退避フォルダを削除])
```

#### 項目ごとの移送と編集

無し（ファイルの中身は変えず、そのまま `gzip` で圧縮して `/cdwh/archive/<処理日>/` に置き、元を削除するだけ）。

#### 対象のファイルと条件

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 1. 処理日を取る | 処理日が 8 桁の数字でなければ、何もせずに 4（警告）で終わる | `get_proc_date` の値が `^[0-9]{8}$` | `shell/archive_recv.sh:25-29` |
| 2. 退避フォルダを作る | `/cdwh/archive/<処理日>/` を作る。作れなければ 4 で終わる | `mkdir -p` | `shell/archive_recv.sh:30-31` |
| 3. 対象のファイル | `/cdwh/recv/cif`・`loan`・`acc` の 3 フォルダにある、名前が `.dat` で終わるふつうのファイルを全部対象にする。取込のシェルが読んだ 11 本の名前（`load_cif.sh` などの `FILES`）とは照らさない。`sin`（自己査定）のフォルダは対象にしない | `for SUB in cif loan acc` → `"${CDWH_RECV}/${SUB}"/*.dat`、`[ -f ]` | `shell/archive_recv.sh:7-8,37-39`、`shell/load_cif.sh:25,41` |
| 4. 圧縮して置く・元を消す | 圧縮が成功したときだけ元を消す。失敗したファイルは元のまま残し、警告のログを出して終了コードを 4 にし、次のファイルへ進む | `gzip -c … > … && rm -f …` | `shell/archive_recv.sh:40-45` |
| 5. 古い退避フォルダを消す | `/cdwh/archive` の直下の、名前が 8 桁の数字で、更新日時が 31 日より古いフォルダを中身ごと消す（退避ファイルの最終の行き先） | `find -mindepth 1 -maxdepth 1 -type d -regex '.*/[0-9]{8}' -mtime +31` | `shell/archive_recv.sh:57-66`、`shell/batch.env:49` |

- 取込（`D02_020`・`D03_020`・`D04_020`）と退避（`D11_030`）は、同じフォルダを別々の時刻に見る。取込は決まった名前を読み（`shell/load_cif.sh:41`）、退避はその夜の `D11_030` の時点にある `*.dat` を全部移す。間に届いたファイル（次の回の集信など）があれば、それも退避して消すことになる【事実】（ワイルドカードの評価。`checklist-shell-job.md` の「同じファイルの指定を離れた 2 か所で別々に評価していないか」）。届く時刻は HULFT と送り元の運用で決まり、入力からは分からない【不明】。
- 返済実績のファイル `ln_repay_result.dat` は HULFT で追記（`TRANSMODE=MOD`）で受ける（`data/hulft/hulft_rcv.prm:102,106`）。段 4 で圧縮に失敗して元が残ると、次の回の集信はその後ろに足されると考えられる【推測】（追記の意味から）。
- 自己査定結果 `/cdwh/recv/sin/sin_rating.csv` と、その写し `/cdwh/recv/sin_rating.csv` を退避・削除する処理は、入力のどこにも無い【事実】（`load_sin.sh` は写すだけ。`shell/load_sin.sh:47`。`archive_recv.sh` は `sin` を対象にしない。`shell/archive_recv.sh:7-8`）。

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: 無し ／ 関わる番号（行の有無）: 無し

### 3.33 受信完了フラグ 12 本（`*.end`）（受信完了フラグ【推測】。入口への書き戻し）

- **作るジョブとサブプログラム**: 日次の 11 本（`cif`・`loan`・`acc`）はジョブ `D11_030`（受信ファイル退避）→ `archive_recv.sh`（`shell/archive_recv.sh:47-51`）。月次の 1 本（`sin`）はジョブネット `JN_M02_RATING`（債務者区分・引当基礎）のジョブ `M02_020`（自己査定取込）→ `load_sin.sh`（自己査定ファイル取込）（`shell/load_sin.sh:79-82`、`jobnet/CDWH_MONTH_RPT.txt:48`）。PL/SQL は呼ばない（`load_sin.sh` は途中で `run_plsql.sh` を呼ぶが、フラグの削除はシェルが行う）。
- **出力の単位と並び順**: フラグ 1 本を消す（削除だけ）。並び順は無い。
- **レイアウト**: 該当なし（削除だけ。フラグは HULFT の集信後ジョブが `touch` で作る空のファイル。`data/hulft/hulft_job.prm:3,8,15,22,29,36,43,50,57,64,71,78,85`）。
- **置き場所**: `/cdwh/recv/cif/{cif_customer,cif_address,cif_group}.end`、`/cdwh/recv/loan/{ln_contract,ln_balance,ln_repay_sched,ln_repay_result,ln_collateral,ln_guarantee}.end`、`/cdwh/recv/acc/{acc_balance,acc_txn}.end`、`/cdwh/recv/sin/sin_rating.end`（`data/hulft/hulft_job.prm:8-85`）。読むのは `recv_wait.sh`（受信待ち）で、フォルダの `*.end` の数だけを数える（棚卸しの 3.）。

#### 流れの図

```mermaid
flowchart LR
  HJ([HULFT の集信後ジョブ<br/>JCDWHR01〜12 の touch]) --> FD[/"受信完了フラグ 11 本<br/>/cdwh/recv/{cif,loan,acc}/*.end"/]
  HJ --> FS[/"受信完了フラグ<br/>/cdwh/recv/sin/sin_rating.end"/]
  FD --> AR[D11_030 受信ファイル退避<br/>archive_recv.sh]
  FS --> LS[M02_020 自己査定取込<br/>load_sin.sh]
  RP[run_plsql.sh<br/>PRC_STG_SIN_RATING_LOAD<br/>自己査定結果取込] -->|0 で戻ったときだけ| LS
  AR -->|rm -f| D1([削除])
  LS -->|rm -f| D2([削除])
```

#### 項目ごとの移送と編集

無し（削除だけ）。

#### 対象のファイルと条件

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| 1. 日次: 処理日を取る | 処理日が取れなければ、フラグも消さずに 4 で終わる（3.32 の段 1・2 と同じ。退避フォルダが作れないときも消さない） | 3.32 の段 1・2 | `shell/archive_recv.sh:25-31` |
| 2. 日次: 対象のフラグ | `cif`・`loan`・`acc` の各フォルダで、受信ファイルの退避（3.32 の段 3・4）を終えた後に、名前が `.end` で終わるふつうのファイルを全部消す。受信ファイルの退避が失敗したかどうかに関わらず消す。HULFT が作る 11 本の名前とは照らさない | `"${CDWH_RECV}/${SUB}"/*.end`、`[ -f ]` | `shell/archive_recv.sh:37,47-51` |
| 3. 日次: 消せないとき | 警告のログを出して終了コードを 4 にし、次へ進む | `rm -f` が 0 以外 | `shell/archive_recv.sh:50` |
| 4. 月次: 消すかどうか | 受信ファイルがあり、行数の記録（`CTL_FILE_RECV` の `MERGE`）が成功し、`run_plsql.sh PRC_STG_SIN_RATING_LOAD` が 0 で戻ったときだけ消す。途中で失敗すると 8 で終わり、フラグは残る | `shell/load_sin.sh:36-39,47-50,66-69,72-77` | `shell/load_sin.sh:79-82` |
| 5. 月次: 消せないとき | 警告のログだけを出し、0 で終わる | `rm -f` が 0 以外 | `shell/load_sin.sh:80-82,85` |

- 日次のフラグは、受信の照合（`D02_030` など）や取込の成否と関係なく、`JN_D11_END` まで進んだ夜に消える。`D11_030` が動かなかった夜はフラグが残る（そのときの次の回の動きは `PKG_FILE_RECV_CHECK` の `30-detail-design.md` の 5. の #3）。
- `recv_wait.sh` は `*.end` の数だけを見るので、3.32 の注と同じく、`D11_030` の時点で届いていた次の回のフラグも消える【事実】（`shell/archive_recv.sh:48`）。届く時刻は【不明】。

#### データによる検算

サンプルデータ（テーブルのデータ・入出力ファイルの実物）が無いので検算していない（照合していない）。

関わる番号（値）: 無し ／ 関わる番号（行の有無）: 無し

### 3.34 `CTL_JOB_RUN`（実行管理。運用向けの出力）

- **作るジョブとサブプログラム**: `run_plsql.sh` を使う 43 ジョブ（棚卸しの 3.）と、`day_start.sh`（`D01_010`）・`load_sin.sh`（`M02_020`）が入れ子で呼ぶ `run_plsql.sh` から動く PL/SQL のプログラム 40 本が、`PKG_CTL_COMMON.START_RUN`（実行開始）で登録し、`END_RUN`（正常終了）か `FAIL_RUN`（異常終了（エラーログにも残す））で更新する（`plsql/pkg_ctl_common.sql:115-193`）。40 本は `PKG_CTL_COMMON.START_RUN` を呼ぶファイルを数えた数（`plsql/` の 40 ファイル。パッケージ 8 本と単独プロシージャ 32 本）。シェルだけのジョブ（`recv_wait.sh`・`load_cif.sh`・`load_loan.sh`・`load_acc.sh`・`send_verify.sh`・`send_file.sh`・`month_check.sh`・`gather_stats.sh`・`archive_recv.sh`・`purge_log.sh`・`day_end.sh`・`notify.sh`）は書かない【事実】。
- **出力の単位と並び順**: プログラムの実行 1 回で 1 行。並び順は無い。読むのは `day_end.sh`（日次終了。`D11_050`）で、処理日の行のうち `STATUS <> 'N'` の数を数え、1 件以上なら `PROGRAM_ID`・`STATUS`・`RUN_ID` を `RUN_ID` の順にログへ出す（`shell/day_end.sh:27-28,39-40`）。
- **レイアウト**: 該当なし（テーブル。`ddl/02_ctl.sql:27-40`）。
- **置き場所**: —

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `RUN_ID` | 実行ID | `NUMBER(12)` `NOT NULL`、主キー | シーケンス `SEQ_CTL_RUN_ID`（システム値） | `SEQ_CTL_RUN_ID.NEXTVAL → v_run_id → CTL_JOB_RUN.RUN_ID` | 1. `START_RUN` が次の値を取ってそのまま入れる。2. 更新では触らない | システム値 | `plsql/pkg_ctl_common.sql:125,130`、`ddl/02_ctl.sql:28,38,134` |
| 2 | `PROGRAM_ID` | プログラムID | `VARCHAR2(30)` `NOT NULL` | 各プログラムの定数 `c_program_id`（固定値。プログラムごとに違う。値は各個別の `40-dataflow.md` の `START_RUN` に渡す値の節。例: `PKG_FILE_RECV_CHECK` の 2.4 の #1、`PKG_FILE_EXPORT` の 2.12 の #1） | `c_program_id → START_RUN の p_program_id → CTL_JOB_RUN.PROGRAM_ID`（同じ値を `PKG_CTL_COMMON.g_program_id` にも入れる） | 1. プログラムが定数を渡す。2. `START_RUN` が `SUBSTR(p_program_id, 1, 30)` で先頭 30 文字を取る（定数はどれも 30 文字以内）。3. 更新では触らない | 固定値 → 編集 | `plsql/pkg_ctl_common.sql:123,130`、`ddl/02_ctl.sql:29` |
| 3 | `JOB_ID` | ジョブID | `VARCHAR2(30)` | ジョブ定義の `env="JOB_ID=<ジョブ名>"`（固定値。ジョブ定義に書かれた値）。環境変数 `JOB_ID` が無ければ `run_plsql.sh` の定数 `'MANUAL'` | `env=JOB_ID → run_plsql.sh の JOB_ID_VAL → 呼び出し文の 1 番目の実引数 → プログラムの p_job_id → START_RUN の p_job_id → CTL_JOB_RUN.JOB_ID` | 1. `run_plsql.sh` が `${JOB_ID:-MANUAL}` を取る。2. `^[A-Za-z0-9_]{1,30}$` に合わなければ 8 で終わり、行は作られない。3. 単一引用符で囲んで 1 番目の実引数にする。4. プログラムはそのまま `START_RUN` に渡す。5. `START_RUN` が `SUBSTR(p_job_id, 1, 30)` で先頭 30 文字を取る。6. 更新では触らない。`D01_010`（`day_start.sh`）と `M02_020`（`load_sin.sh`）は入れ子の `run_plsql.sh` なので、ジョブの `env=` が子に引き継がれると考えられる【推測】（引き継がれなければ `'MANUAL'`）U8 | 固定値 → 編集 | `shell/run_plsql.sh:33,40-43,49,53-57`、`plsql/pkg_ctl_common.sql:130`、`ddl/02_ctl.sql:30` |
| 4 | `PROC_DATE` | 処理日 | `DATE` `NOT NULL` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE（処理日）（D01_010 の PRC_SET_PROC_DATE） → GET_PROC_DATE → CTL_JOB_RUN.PROC_DATE` | 1. `PRC_SET_PROC_DATE` が翌営業日をそのまま処理日にする（`p_mode='SET'` で手で流したときは引数 `p_date` を `TO_DATE(…, 'YYYYMMDD')`）。2. `START_RUN` の中の `GET_PROC_DATE` が `SYSTEM_ID = 'CDWH'` の行の値をそのまま返し、そのまま入れる。3. 更新では触らない。`PRC_SET_PROC_DATE` 自身の行は、処理日を進める前に `START_RUN` を呼ぶので、進める前の処理日になるB65。月次のプログラムの行も、その時点の日次の処理日になる（対象月ではない） | 移送（`SET` で手で流したときは編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_ctl_common.sql:70-73,130`、`ddl/02_ctl.sql:31` |
| 5 | `START_TS` | 開始日時 | `TIMESTAMP` `NOT NULL` | `SYSTIMESTAMP`（システム値） | `SYSTIMESTAMP → CTL_JOB_RUN.START_TS` | 1. `START_RUN` を呼んだ時刻を入れる（時間帯つきの値を時間帯の無い列に入れる暗黙の変換。どの時間帯の時刻になるかは【不明】）U52。2. 更新では触らない | システム値 | `plsql/pkg_ctl_common.sql:130`、`ddl/02_ctl.sql:32` |
| 6 | `END_TS` | 終了日時 | `TIMESTAMP` | 登録: 定数 NULL ／ 更新: `SYSTIMESTAMP` | `NULL → CTL_JOB_RUN.END_TS`、`SYSTIMESTAMP → END_RUN／FAIL_RUN → CTL_JOB_RUN.END_TS` | 1. 登録のときは NULL。2. `END_RUN` か `FAIL_RUN` が呼ばれた時刻に更新する（暗黙の変換は #5 と同じ）U52 | 固定値 → システム値（更新） | `plsql/pkg_ctl_common.sql:130,155,177`、`ddl/02_ctl.sql:33` |
| 7 | `STATUS` | 状態（R:実行中 N:正常 E:異常） | `VARCHAR2(1)` `NOT NULL` | 定数 `'R'`・`'N'`・`'E'` | `'R' → CTL_JOB_RUN.STATUS`、`'N'（END_RUN）／'E'（FAIL_RUN） → CTL_JOB_RUN.STATUS` | 1. 登録のときは `'R'`。2. プログラムが正常に終わる所で `END_RUN` を呼ぶと `'N'`、例外部で `FAIL_RUN` を呼ぶと `'E'`。今の状態は確かめない。どこで `END_RUN`・`FAIL_RUN` を呼ぶかはプログラムごとに違う（各個別の `40-dataflow.md` の `END_RUN`・`FAIL_RUN` に渡す値の節）。`PKG_DWH_LOAN_CONTRACT.RUN` は店ごとのエラーを捨てて `END_RUN` を呼ぶので `'N'` になるD6 | 固定値 → 固定値（更新） | `plsql/pkg_ctl_common.sql:131,154,177`、`ddl/02_ctl.sql:34,48` |
| 8 | `IN_CNT` | 入力件数 | `NUMBER(12)` | 登録: 定数 NULL ／ 更新: プログラムが数えた入力件数（プログラムごとに違う。各個別の `40-dataflow.md` の `END_RUN` の `p_in_cnt` の行。例: `PKG_FILE_RECV_CHECK` の 2.4 の #4、`PKG_FILE_EXPORT` の 2.12 の #9） | `NULL → CTL_JOB_RUN.IN_CNT`、`各プログラムの件数 → END_RUN の p_in_cnt → CTL_JOB_RUN.IN_CNT` | 1. 登録のときは NULL。2. `END_RUN` が引数の値をそのまま入れる。3. `FAIL_RUN` は触らない（異常の行は NULL のまま）。数え方（`COUNT(*)`、`SQL%ROWCOUNT`、定数 1 など）はプログラムごとに違うB11B27U18B44B1 | 固定値 → 編集（更新）（`PRC_SET_PROC_DATE` は 固定値 → 固定値（更新）。定数 1） | `plsql/pkg_ctl_common.sql:131,156`、`ddl/02_ctl.sql:35` |
| 9 | `OUT_CNT` | 出力件数 | `NUMBER(12)` | 登録: 定数 NULL ／ 更新: プログラムが数えた出力件数（プログラムごとに違う。各個別の `40-dataflow.md` の `END_RUN` の `p_out_cnt` の行） | `NULL → CTL_JOB_RUN.OUT_CNT`、`各プログラムの件数 → END_RUN の p_out_cnt → CTL_JOB_RUN.OUT_CNT` | #8 と同じ（数え方はプログラムごとに違う）B11B27U18B44 | 固定値 → 編集（更新）（`PRC_SET_PROC_DATE` は 固定値 → 固定値（更新）） | `plsql/pkg_ctl_common.sql:131,157`、`ddl/02_ctl.sql:36` |
| 10 | `MESSAGE` | メッセージ | `VARCHAR2(1000)`（文字数の単位） | 登録: 定数 NULL ／ 更新: プログラムの例外部の `SQLERRM`（システム値。`PKG_FILE_RECV_CHECK` の不一致のときだけプログラムが組み立てた文） | `NULL → CTL_JOB_RUN.MESSAGE`、`SQLERRM（または組み立てた文） → FAIL_RUN の p_message → CTL_JOB_RUN.MESSAGE` | 1. 登録のときは NULL。2. `FAIL_RUN` が `SUBSTR(p_message, 1, 1000)` で先頭 1000 文字を取って入れる。3. `END_RUN` は触らない。組み立てた文の形は `PKG_FILE_RECV_CHECK` の `40-dataflow.md` の 2.4 の #7 | 固定値 → 編集（更新） | `plsql/pkg_ctl_common.sql:131,179`、`plsql/pkg_file_recv_check.sql:148-150,161`、`ddl/02_ctl.sql:6,37` |

INSERT の列 10 個（`plsql/pkg_ctl_common.sql:127-128`）と値 10 個（:130-131）、DDL の 10 列（`ddl/02_ctl.sql:28-37`）を 1 つずつ対にして照らした。漏れと入れ違いは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| `run_plsql.sh` の検査 | プログラム ID・ジョブ ID の形が合わなければ、`sqlplus` を起動せず行は作られない | `^(PKG\|PRC)_[A-Z0-9_]{1,26}$`、`^[A-Za-z0-9_]{1,30}$` | `shell/run_plsql.sh:36-43` |
| `START_RUN` | 呼ぶたびに 1 行増える。同じプログラム・同じ処理日の行が前にあっても別の行として増える | 無し（`INSERT` だけ） | `plsql/pkg_ctl_common.sql:126-133` |
| `START_RUN` が失敗 | 行は増えず NULL を返す。呼んだプログラムは本処理を続け、後の `END_RUN`・`FAIL_RUN` は 0 行の更新になるD28D28D28D28D28D28D28D28D28D28D28D28 | 例外のとき | `plsql/pkg_ctl_common.sql:136-140,158,180` |
| `END_RUN`・`FAIL_RUN` | 1 行を書き換える。`p_run_id` が NULL か無い値なら 0 行（エラーにならない） | `RUN_ID = p_run_id` | `plsql/pkg_ctl_common.sql:158,180` |

関わる番号（値）: U8、B65、U52、D6、B11、B27、U18、B44、B1 ／ 関わる番号（行の有無）: D28

### 3.35 `CTL_ERROR_LOG`（エラーログ。運用向けの出力）

- **作るジョブとサブプログラム**: (A) `PKG_CTL_COMMON.LOG_ERROR`（エラーログ（表とログファイルの両方に書く））。呼ぶのは `FAIL_RUN`（40 本の例外部から）、`PKG_PARTITION_UTIL`、各プログラム（`LOG_ERROR` を書いたファイルは `pkg_ctl_common.sql` を除いて 20）（`plsql/pkg_ctl_common.sql:197-255`）。(B) `PRC_DWH_DEPOSIT_TXN`（入出金明細蓄積。ジョブ `D07_020`）が直接 `INSERT ... SELECT` する（`plsql/prc_dwh_deposit_txn.sql:76-91`）。
- **出力の単位と並び順**: (A) `LOG_ERROR` の呼び出し 1 回で 1 行。(B) 当日分の `STG_ACC_TXN`（入出金明細（受信））のうち取引金額が正しくない明細 1 件で 1 行。並び順は無い（`LOG_ID` はシーケンスの順）。バッチの中で読む処理は無い（運用ロールの参照だけ。`ddl/08_grant.sql:40`）。
- **レイアウト**: 該当なし（テーブル。`ddl/02_ctl.sql:95-117`）。
- **置き場所**: —

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `LOG_ID` | ログID | `NUMBER(12)` `NOT NULL`、主キー | シーケンス `SEQ_CTL_LOG_ID`（システム値） | (A)(B) とも `SEQ_CTL_LOG_ID.NEXTVAL → CTL_ERROR_LOG.LOG_ID` | そのまま入れる | システム値 | `plsql/pkg_ctl_common.sql:222`、`plsql/prc_dwh_deposit_txn.sql:79`、`ddl/02_ctl.sql:96,135` |
| 2-A | `RUN_ID` | 実行ID | `NUMBER(12)`、`CTL_JOB_RUN` への外部キー | `SEQ_CTL_RUN_ID`（`START_RUN` が返した実行ID。システム値） | `SEQ_CTL_RUN_ID → START_RUN の戻り値 → プログラムの v_run_id → LOG_ERROR の p_run_id → CTL_ERROR_LOG.RUN_ID`。`p_run_id` が NULL（`PKG_PARTITION_UTIL` からなど）なら `START_RUN → PKG_CTL_COMMON.g_run_id（セッションの間残る） → CTL_ERROR_LOG.RUN_ID` | 1. `NVL(p_run_id, g_run_id)`。2. 両方 NULL（`START_RUN` が失敗した）なら NULL が入る。`CTL_JOB_RUN` に無い値なら外部キーで登録が失敗し、行は増えない | システム値 → 編集 | `plsql/pkg_ctl_common.sql:124,134,214,222`、`ddl/02_ctl.sql:97,105` |
| 2-B | `RUN_ID` | 実行ID | 同上 | `SEQ_CTL_RUN_ID`（システム値） | `SEQ_CTL_RUN_ID → START_RUN の戻り値 → v_run_id → CTL_ERROR_LOG.RUN_ID` | そのまま入れる（`START_RUN` が失敗していれば NULL） | システム値 | `plsql/prc_dwh_deposit_txn.sql:33,80` |
| 3-A | `PROGRAM_ID` | プログラムID | `VARCHAR2(30)` `NOT NULL` | 各プログラムの定数 `c_program_id`（固定値。プログラムごとに違う）。セッションで `START_RUN` が呼ばれていなければ定数 `'UNKNOWN'` | `c_program_id → START_RUN の p_program_id → PKG_CTL_COMMON.g_program_id（セッションの間残る） → CTL_ERROR_LOG.PROGRAM_ID` | 1. `START_RUN` が `SUBSTR(p_program_id, 1, 30)` を `g_program_id` に入れる。2. `LOG_ERROR` が `NVL(g_program_id, 'UNKNOWN')`。`LOG_ERROR` の引数の実行ID からは引かない | 固定値 → 編集 | `plsql/pkg_ctl_common.sql:123,216,222`、`ddl/02_ctl.sql:98` |
| 3-B | `PROGRAM_ID` | プログラムID | 同上 | 定数 `c_program_id`（`'PRC_DWH_DEPOSIT_TXN'`） | `c_program_id → CTL_ERROR_LOG.PROGRAM_ID` | そのまま入れる | 固定値 | `plsql/prc_dwh_deposit_txn.sql:22,81` |
| 4 | `LOG_TS` | 記録日時 | `TIMESTAMP` `NOT NULL` | `SYSTIMESTAMP`（システム値） | (A) `SYSTIMESTAMP → v_log_ts → CTL_ERROR_LOG.LOG_TS`（ログファイルの 1 項目めと同じ値）／(B) `SYSTIMESTAMP → CTL_ERROR_LOG.LOG_TS` | そのまま入れる（時間帯つきの値を時間帯の無い列に入れる暗黙の変換。どの時間帯の時刻になるかは【不明】）U52 | システム値 | `plsql/pkg_ctl_common.sql:208,222`、`plsql/prc_dwh_deposit_txn.sql:82`、`ddl/02_ctl.sql:99` |
| 5-A | `SEVERITY` | 重要度（I:情報 W:警告 E:エラー） | `VARCHAR2(1)` `NOT NULL` | 呼ぶ側の定数（固定値。プログラムごとに違う。`FAIL_RUN` からは `'E'`） | `呼ぶ側の定数 → LOG_ERROR の p_severity → CTL_ERROR_LOG.SEVERITY` | `SUBSTR(p_severity, 1, 1)` で先頭 1 文字を取る。I・W・E かは確かめない | 固定値 → 編集 | `plsql/pkg_ctl_common.sql:188,223`、`ddl/02_ctl.sql:100` |
| 5-B | `SEVERITY` | 同上 | 同上 | 定数 `'W'` | `'W' → CTL_ERROR_LOG.SEVERITY` | そのまま | 固定値 | `plsql/prc_dwh_deposit_txn.sql:83` |
| 6-A | `ERR_CODE` | エラーコード | `VARCHAR2(10)` | 呼ぶ側の定数（固定値。プログラムごとに違う。`PKG_FILE_EXPORT` は NULL）。`FAIL_RUN` からは `SQLERRM`（システム値）の先頭 9 文字か定数 `'FAIL'` | `呼ぶ側の定数 → LOG_ERROR の p_err_code → CTL_ERROR_LOG.ERR_CODE`、`SQLERRM → FAIL_RUN の p_message → v_err_code → LOG_ERROR → CTL_ERROR_LOG.ERR_CODE` | 1. `FAIL_RUN` からは、メッセージが `'ORA-'` で始まれば `SUBSTR(p_message, 1, 9)`、そうでなければ `'FAIL'`。2. `LOG_ERROR` が `SUBSTR(p_err_code, 1, 10)` で先頭 10 文字を取る | 固定値 → 編集（`FAIL_RUN` からは システム値 → 編集） | `plsql/pkg_ctl_common.sql:183-188,223`、`plsql/pkg_file_export.sql:109`、`ddl/02_ctl.sql:101` |
| 6-B | `ERR_CODE` | 同上 | 同上 | 定数 `c_err_code`（`'TXN001'`） | `c_err_code → CTL_ERROR_LOG.ERR_CODE` | そのまま | 固定値 | `plsql/prc_dwh_deposit_txn.sql:23,84` |
| 7-A | `ERR_MSG` | エラーメッセージ | `VARCHAR2(4000)`（文字数の単位） | 呼ぶ側が渡す文（プログラムごとに違う。各個別の `40-dataflow.md` の `LOG_ERROR` に渡す値の節。例: `PKG_FILE_RECV_CHECK` の 2.5、`PKG_FILE_EXPORT` の 2.12 の #6、`DWH_DEPOSIT` の 2.4）。`FAIL_RUN` からは `SQLERRM`（システム値。`PKG_FILE_RECV_CHECK` の不一致のときは組み立てた文） | `呼ぶ側の文 → LOG_ERROR の p_err_msg → CTL_ERROR_LOG.ERR_MSG`、`SQLERRM → FAIL_RUN の p_message → LOG_ERROR → CTL_ERROR_LOG.ERR_MSG` | 1. 呼ぶ側で定数と値をつなぐ（プログラムごと）。2. `LOG_ERROR` が `SUBSTR(p_err_msg, 1, 4000)` で先頭 4000 文字を取る。CR・LF は置き換えない。バイトの上限で入らないときは登録が失敗して行が増えないと考えられる【推測】 | 編集（`FAIL_RUN` からは システム値 → 編集） | `plsql/pkg_ctl_common.sql:188,224`、`ddl/02_ctl.sql:6,102` |
| 7-B | `ERR_MSG` | 同上 | 同上 | 定数 `c_err_msg`（`'取引金額が数値でないため取り込みませんでした'`） | `c_err_msg → CTL_ERROR_LOG.ERR_MSG` | そのまま | 固定値 | `plsql/prc_dwh_deposit_txn.sql:24,85` |
| 8-A | `KEY_INFO` | 対象キー | `VARCHAR2(400)` | 呼ぶ側が渡す文（プログラムごとに違う。各個別の `40-dataflow.md` の `LOG_ERROR` に渡す値の節）。`FAIL_RUN` からは定数 NULL。`PRC_DWH_DEPOSIT_TXN` の先頭 100 件の行は、受信ファイル `acc_txn.dat`（HULFT `CDWHR11`、勘定系）の項目（位置【不明】） | `呼ぶ側の文 → LOG_ERROR の p_key_info → CTL_ERROR_LOG.KEY_INFO`。`PRC_DWH_DEPOSIT_TXN` の行は `受信ファイル acc_txn.dat → STG_ACC_TXN.ACC_NO（口座番号）・COUNTERPARTY_NAME（相手先名）・TXN_AMT（取引金額（円）） → 'ACC_NO=…' の連結 → LOG_ERROR → CTL_ERROR_LOG.KEY_INFO` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/acc_txn.ctl` が渡されていない。`PRC_DWH_DEPOSIT_TXN` の行だけ）。2. 呼ぶ側で定数と値をつなぐ。3. `LOG_ERROR` が `SUBSTR(p_key_info, 1, 400)` で先頭 400 文字を取るB10 | 編集（`FAIL_RUN` からは 固定値（NULL）） | `plsql/pkg_ctl_common.sql:188,224`、`plsql/prc_dwh_deposit_txn.sql:106-108`、`ddl/02_ctl.sql:103` |
| 8-B | `KEY_INFO` | 同上 | 同上 | 受信ファイル `acc_txn.dat`（HULFT `CDWHR11`、勘定系）の項目（位置【不明】） | `受信ファイル acc_txn.dat → STG_ACC_TXN.ACC_NO（口座番号）・COUNTERPARTY_NAME（相手先名）・TXN_AMT（取引金額（円）） → CTL_ERROR_LOG.KEY_INFO` | 1. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/acc_txn.ctl` が渡されていない）。2. `'ACC_NO=' \|\| ACC_NO \|\| ' NAME=' \|\| COUNTERPARTY_NAME \|\| ' AMT=' \|\| TXN_AMT` とつなぐ（NULL の列は空になる）。3. `SUBSTR(…, 1, 400)` で先頭 400 文字を取るB10 | 編集 | `plsql/prc_dwh_deposit_txn.sql:86-87`、`ddl/02_ctl.sql:103` |

(A) は INSERT の列 8 個（`plsql/pkg_ctl_common.sql:220`）と値 8 個（:222-224）、(B) は列 8 個（`plsql/prc_dwh_deposit_txn.sql:77`）と値 8 個（:79-87）を、DDL の 8 列（`ddl/02_ctl.sql:96-103`）と 1 つずつ対にして照らした。漏れと入れ違いは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| (A) `LOG_ERROR` | 呼ぶたびに 1 行増える（自律トランザクションで確定。呼んだ側が後で取り消しても残る）。重要度での振り分けは無い | 無し | `plsql/pkg_ctl_common.sql:205,219-226` |
| (A) 登録が失敗 | 行は増えず、ログファイルへの追記に進むU50 | `SEVERITY` が NULL、外部キー違反、桁の超過、など | `plsql/pkg_ctl_common.sql:227-230` |
| (A) 握りつぶしで呼ばれない | `PKG_DWH_LOAN_CONTRACT.RUN` の店ごとのエラーは `WHEN OTHERS THEN NULL` で捨てられ、行は増えないD6 | 店ごとの `MERGE` のエラー | `plsql/pkg_dwh_loan_contract.sql:105-107` |
| (B) 当日分 | 当日分の明細だけ | `STG_ACC_TXN.PROC_DATE = 処理日`（`PROC_DATE` はシェルが制御ファイルに埋めた処理日が入ると考えられる【推測】） | `plsql/prc_dwh_deposit_txn.sql:34,89` |
| (B) 取引金額が正しくない明細だけ | 明細 1 件で 1 行。上限なし。空白が NULL になるかは制御ファイル次第U10 | `TXN_AMT IS NULL OR VALIDATE_CONVERSION(TXN_AMT AS NUMBER) = 0` | `plsql/prc_dwh_deposit_txn.sql:90-91` |
| (B) の後の (A) | 同じ明細のうち `LOAD_SEQ` の昇順で先頭 100 件を、`LOG_ERROR` でもう 1 行ずつ足し、さらに件数の行を 1 行足す。重要度 `'W'`・コード `'TXN001'` の行数は「除外件数＋min(除外件数, 100)＋1」になるD11U16 | `ORDER BY LOAD_SEQ FETCH FIRST 100 ROWS ONLY`、`v_reject_cnt > 0` | `plsql/prc_dwh_deposit_txn.sql:97-111` |

関わる番号（値）: U52、B10 ／ 関わる番号（行の有無）: U50、D6、D11、U10、U16、D33

### 3.36 `CTL_FILE_RECV`（受信ファイル管理。運用向けの出力）

- **作るジョブとサブプログラム**: 登録・更新はシェルの `run_sql` の `MERGE`（個別の設計書を作っていない処理）。`D02_020`（`load_cif.sh`）・`D03_020`（`load_loan.sh`）・`D04_020`（`load_acc.sh`）は関数 `load_one` の中で受信ファイルごとに 1 回（`shell/load_cif.sh:72-82`、`shell/load_loan.sh:74-84`、`shell/load_acc.sh:74-84`）、`M02_020`（`load_sin.sh`）は 1 回（`shell/load_sin.sh:55-65`）。続く件数照合のジョブ（`D02_030`・`D03_030`・`D04_030`・`M02_030`）の `PKG_FILE_RECV_CHECK.RUN`（受信ファイル件数照合）が同じ行を更新する（`plsql/pkg_file_recv_check.sql:122-128`）。
- **出力の単位と並び順**: 受信ファイル 1 本・処理日 1 つで 1 行（主キー `(FILE_ID, PROC_DATE)`。`ddl/02_ctl.sql:62`）。日次は 1 日 11 行、月次の自己査定は 1 行。並び順は無い。読むのは `PKG_FILE_RECV_CHECK.RUN` だけ（棚卸しの 6.）。
- **レイアウト**: 該当なし（テーブル。`ddl/02_ctl.sql:53-72`）。シェルの `MERGE` は `run_sql`（`sqlplus -s -L "${CDWH_CONN}"`、`WHENEVER SQLERROR EXIT 8 ROLLBACK`、文の後に `COMMIT;`、最後は `EXIT 0`）で流す（`shell/batch.env:81-91`）。
- **置き場所**: —

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `FILE_ID` | ファイルID | `VARCHAR2(20)` `NOT NULL` | シェルの定数（`load_cif/loan/acc`: 変数 `FILES` の `:` の後ろ、`CIF_CUSTOMER`・`CIF_ADDRESS`・`CIF_GROUP`・`LN_CONTRACT`・`LN_BALANCE`・`LN_REPAY_SCHED`・`LN_REPAY_RESULT`・`LN_COLLATERAL`・`LN_GUARANTEE`・`ACC_BALANCE`・`ACC_TXN`／`load_sin`: `'SIN_RATING'`） | `FILES の定数 → load_one の file_id → MERGE の s.fid → CTL_FILE_RECV.FILE_ID` | 1. `${ENTRY##*:}` で `:` の後ろを取る（定数のまま）。2. 登録のときだけ入れる。一致したときはキーなので変えない。3. `RUN` は条件にだけ使う（変更なし） | 固定値 | `shell/load_cif.sh:25,40,74,79,91`、`shell/load_loan.sh:26-27`、`shell/load_acc.sh:27`、`shell/load_sin.sh:57,62`、`plsql/pkg_file_recv_check.sql:126` |
| 2 | `PROC_DATE` | 処理日 | `DATE` `NOT NULL` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE（処理日）（D01_010 の PRC_SET_PROC_DATE） → get_proc_date → シェルの PROC_DATE → MERGE の s.pdt → CTL_FILE_RECV.PROC_DATE` | 1. `PRC_SET_PROC_DATE` が翌営業日をそのまま処理日にする（`SET` で手で流したときは `TO_DATE(p_date, 'YYYYMMDD')`）。2. `get_proc_date` が `TO_CHAR(PROC_DATE, 'YYYYMMDD')` で文字にする。3. `tr -d '[:space:]'` で空白を除く。4. 8 桁の数字でなければ記録せず 8 で終わる。5. `TO_DATE('<YYYYMMDD>', 'YYYYMMDD')` で日付に戻す（時刻の部分は落ちる）。6. `RUN` は条件にだけ使う（変更なし） | 編集 | `plsql/prc_set_proc_date.sql:39-44,54,80`、`shell/batch.env:94-96`、`shell/load_cif.sh:29-33,74`、`shell/load_sin.sh:24-29,57` |
| 3 | `FILE_NAME` | ファイル名 | `VARCHAR2(200)` `NOT NULL` | `load_cif/loan/acc`: シェルの定数（変数 `FILES` の `:` の前のファイル名の頭と、`CDWH_RECV`＝`/cdwh/recv`、フォルダ名 `cif`/`loan`/`acc`）／`load_sin`: 定数 `'sin_rating.csv'` | `FILES の定数 → data="${RECV_DIR}/${base}.dat" → basename → CTL_FILE_RECV.FILE_NAME` | 1. `${RECV_DIR}/${base}.dat` とつなぐ。2. `basename` でパスを落とし `<名前>.dat` にする。3. 登録・更新とも同じ値。4. `RUN` は触らない（変更なし） | 固定値 → 編集（`load_sin` は 固定値） | `shell/load_cif.sh:25-26,41,77,80`、`shell/batch.env:38`、`shell/load_sin.sh:60,63` |
| 4 | `RECV_TS` | 受信日時 | `TIMESTAMP` | 受信ファイルの更新日時（`date -r`。システム値）。`load_sin` は `/cdwh/recv/sin/sin_rating.csv` の更新日時 | `受信ファイルの更新日時 → recv_ts（'YYYYMMDDHHMMSS'） → TO_TIMESTAMP → CTL_FILE_RECV.RECV_TS` | 1. `date -r <ファイル> '+%Y%m%d%H%M%S'` で文字にする（取込の後に取る）。2. `TO_TIMESTAMP(…, 'YYYYMMDDHH24MISS')` で戻す。HULFT が集信した時刻かどうかは【不明】。3. `RUN` は触らない | システム値 → 編集 | `shell/load_cif.sh:71,77,80`、`shell/load_sin.sh:54,60,63` |
| 5 | `TRAILER_CNT` | トレーラ件数 | `NUMBER(12)` | `load_cif/loan/acc`: 受信ファイル `<名前>.dat`（HULFT `CDWHR01`〜`11`、顧客管理・融資システム・勘定系）の最後の行 `T,<件数>`／`load_sin`: 受信ファイル `sin_rating.csv`（`/cdwh/recv/sin/`、HULFT `CDWHR12`、審査システム）の行数 | `受信ファイルの最後の行 → trailer → cnt → MERGE → CTL_FILE_RECV.TRAILER_CNT`／`sin_rating.csv → wc -l → CNT → MERGE → CTL_FILE_RECV.TRAILER_CNT` | `load_cif/loan/acc`: 1. `tail -1` で最後の行を取り、`tr -d '\r'` で CR を除く。2. `^T,([0-9]+)$` に合わなければ記録せず 8 で終わる。3. 数字の部分を取り、`$((10#…))` で 10 進の数にする（先頭の 0 を落とす）。`load_sin`: 1. `wc -l` の数（改行の数）から 1 を引く。2. 負なら 0。共通: 4. `RUN` は触らない（`RETURNING` で読むだけ）D2U3U4 | 編集 | `shell/load_cif.sh:51-57,78,81`、`shell/load_sin.sh:42-46,61,64`、`plsql/pkg_file_recv_check.sql:128`、`data/hulft/hulft_rcv.prm:6-182` |
| 6 | `LOADED_CNT` | 取込件数 | `NUMBER(12)` | シェル: 定数 NULL ／ `RUN`: `STG_<表>` の当日の行の数。行のもとは受信ファイル `<名前>.dat`（HULFT `CDWHR01`〜`11`）の行（取り込みは【不明】）、`SIN_RATING` は `sin_rating.csv` の行のうち `PRC_STG_SIN_RATING_LOAD` が入れた行 | `NULL → CTL_FILE_RECV.LOADED_CNT`、`受信ファイル <名前>.dat → STG_xxx の行（PROC_DATE（処理日）） → COUNT_STG → v_loaded_cnt → CTL_FILE_RECV.LOADED_CNT`、`sin_rating.csv → STG_SIN_RATING_EXT → STG_SIN_RATING の行（M02_020 の PRC_STG_SIN_RATING_LOAD） → COUNT_STG → CTL_FILE_RECV.LOADED_CNT` | 1. シェルは NULL を入れる（登録・更新とも）。2. 取り込みでの編集は【不明】（制御ファイル `/cdwh/ctl/<名前>.ctl` が渡されていない。STG_ の `PROC_DATE` はシェルが制御ファイルに埋めた処理日が入ると考えられる【推測】）。`STG_SIN_RATING` は対象月・顧客番号 10 桁・債務者区分がマスタにある行だけ（`PKG_FILE_RECV_CHECK` の `40-dataflow.md` の 2.3）。3. `RUN` の `COUNT_STG` が、ファイル ID に対応する STG 表の `PROC_DATE = 処理日`（`GET_PROC_DATE`）の行を `COUNT(*)` で数えて入れるD2U2 | 固定値 → 編集（更新） | `shell/load_cif.sh:78,81`、`plsql/pkg_file_recv_check.sql:53-87,109,119,123`、`plsql/prc_stg_sin_rating_load.sql:54-58` |
| 7 | `CHECK_STATUS` | 照合結果（0:未照合 1:一致 9:不一致） | `VARCHAR2(1)` `NOT NULL` | シェル: 定数 `'0'` ／ `RUN`: #5 の `TRAILER_CNT` と #6 の取込件数 | `'0' → CTL_FILE_RECV.CHECK_STATUS`、`TRAILER_CNT・v_loaded_cnt → CASE → CTL_FILE_RECV.CHECK_STATUS` | 1. シェルは `'0'`。2. `RUN` が `TRAILER_CNT = 取込件数` なら `'1'`、それ以外（どちらかが NULL を含む）は `'9'` にする。`'9'` の行は `RCV001` を記録し、群の照合を確定した後に異常で終わる（3.35）D2U2U3U4 | 固定値 → 編集（更新） | `shell/load_cif.sh:78,81`、`plsql/pkg_file_recv_check.sql:124,134-138,146-151` |
| 8 | `UPD_TS` | 更新日時 | `TIMESTAMP` `NOT NULL` | `SYSTIMESTAMP`（システム値） | `SYSTIMESTAMP（シェルの MERGE） → CTL_FILE_RECV.UPD_TS → SYSTIMESTAMP（RUN の更新）で上書き` | シェルの `MERGE` の時刻を、`RUN` の更新の時刻で上書きする | システム値 → システム値（更新） | `shell/load_cif.sh:78,81`、`plsql/pkg_file_recv_check.sql:125` |

シェルの `MERGE` の `INSERT` の列 8 個と値 8 個（`shell/load_cif.sh:79-81`）、`UPDATE` の `SET` 6 個（:77-78）を DDL の 8 列（`ddl/02_ctl.sql:54-61`）と照らした。`load_loan.sh`・`load_acc.sh` は同じ文（`shell/load_loan.sh:75-84`、`shell/load_acc.sh:75-84`）、`load_sin.sh` は値の出どころだけが違う（`shell/load_sin.sh:56-65`）。漏れは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| シェルの手前の検査 | 受信ファイルが無いか空、トレーラ行の形が違う、`sqlldr` が 0 以外で終わった、のどれかなら、そのファイルの行は記録せず、そのシェルは 8 で終わる（後のファイルも記録しない）。`load_sin.sh` はファイルが無いか空、写せないときに記録しない | `[ ! -s ]`、`^T,([0-9]+)$`、`rc -ne 0`、`cp -p` の失敗 | `shell/load_cif.sh:45-48,52-55,65-68,90-92`、`shell/load_sin.sh:36-39,47-50` |
| シェルの `MERGE` | 受信ファイル 1 本につき 1 行を足すか、同じキーの行を上書きする（`LOADED_CNT` を NULL、`CHECK_STATUS` を `'0'` に戻す） | `FILE_ID`・`PROC_DATE` | `shell/load_cif.sh:73-81` |
| `RUN` の更新 | 群に属するファイル ID の、処理日の行だけを更新する。行が無ければ足さず `RCV002` を記録する | `FILE_ID = <ファイル ID>`、`PROC_DATE = GET_PROC_DATE`（時刻を含む値で比べる） | `plsql/pkg_file_recv_check.sql:41-48,109,122-133` |
| `RUN` の確定 | 不一致があっても照合結果を確定してから異常で終わる。不一致以外の例外では取り消す | `COMMIT` の後に -20101／`ROLLBACK` | `plsql/pkg_file_recv_check.sql:146-151,154-162` |

関わる番号（値）: D2、U2、U3、U4 ／ 関わる番号（行の有無）: 無し

### 3.37 `CTL_FILE_SEND`（送信ファイル管理。運用向けの出力）

- **作るジョブとサブプログラム**: 登録・更新は `PKG_FILE_EXPORT.register_file`（`D10_030`・`M04_060`・`M05_020` の `PKG_FILE_EXPORT.RUN`（ファイル書き出し）から。`plsql/pkg_file_export.sql:89-111,297-371`）。送信の結果は `send_file.sh`（ファイル送信。`D10_050`・`M04_080`・`M05_030`）の `run_sql` の `UPDATE`（個別の設計書 `PKG_FILE_EXPORT` に含まれるシェル。`shell/send_file.sh:91-93`）。
- **出力の単位と並び順**: 送信ファイル 1 本・処理日 1 つで 1 行（主キー `(FILE_ID, PROC_DATE)`。`ddl/02_ctl.sql:83`）。`DAILY` は 2 行、`MONTHLY_REG` は 5 行、`MONTHLY_MGMT` は 1 行。共有フォルダの `延滞先一覧_<処理日>.csv` は登録しない（`plsql/pkg_file_export.sql:324`）。並び順は無い（`send_verify.sh`・`send_file.sh` は `FILE_ID` の順に読む）。
- **レイアウト**: 該当なし（テーブル。`ddl/02_ctl.sql:74-93`）。
- **置き場所**: —

#### 項目ごとの移送と編集

| # | 出力の項目 | 論理名 | 型・桁 | 入口（もとのデータ） | 通る道すじ | 編集の内容（通った順） | 区分 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `FILE_ID` | ファイルID | `VARCHAR2(20)` `NOT NULL` | `RUN` が `register_file` に渡す定数（`'DELINQ_DAILY_LIST'`・`'COLLECTION_NOTICE'`・`'RISK_LOAN'`・`'SELF_ASSESS'`・`'LARGE_EXPOSURE'`・`'INDUSTRY_LOAN'`・`'PROVISION'`・`'MGMT_MONTHLY'`） | `定数 → register_file の p_file_id → CTL_FILE_SEND.FILE_ID` | 登録のときだけ入れる。一致したときはキーなので変えない。`send_file.sh` は触らない | 固定値 | `plsql/pkg_file_export.sql:97,107-108,321,328,334,338,342,346,350,356`、`shell/send_file.sh:91` |
| 2 | `PROC_DATE` | 処理日 | `DATE` `NOT NULL` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が前回の処理日の行） | `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE（処理日）（D01_010 の PRC_SET_PROC_DATE） → GET_PROC_DATE → g_proc_date → CTL_FILE_SEND.PROC_DATE` | 1. `PRC_SET_PROC_DATE` が翌営業日をそのまま処理日にする（`SET` のときは `TO_DATE(p_date, 'YYYYMMDD')`）。2. そのまま入れる（月次のファイルも対象月ではなく処理日）。3. `send_file.sh` は条件にだけ使う（変更なし） | 移送（`SET` で手で流したときは編集） | `plsql/prc_set_proc_date.sql:39-44,54,80`、`plsql/pkg_file_export.sql:97,108,311`、`shell/send_file.sh:92` |
| 3 | `FILE_NAME` | ファイル名 | `VARCHAR2(200)` `NOT NULL` | 定数の接頭辞（`'delinq_daily_list_'` など）と、日次は `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日）、月次は `MST_CALENDAR.MONTH_END_BIZ_FLG`（月末営業日フラグ（1:その月の最終営業日））と新しい処理日 | 日次: `MST_CALENDAR.NEXT_BIZ_DATE → CTL_PROC_DATE.PROC_DATE → GET_PROC_DATE → g_proc_date → v_ymd → v_file → CTL_FILE_SEND.FILE_NAME`。月次: `MST_CALENDAR.MONTH_END_BIZ_FLG・新しい処理日 → CTL_PROC_DATE.PROC_MONTH（月次処理の対象月（月初日））（D01_010 の PRC_SET_PROC_DATE） → GET_PROC_MONTH → g_month → v_ym → v_file → CTL_FILE_SEND.FILE_NAME` | 1. 月次の対象月は、新しい処理日の月末営業日フラグが `'1'` の日に新しい処理日を `TRUNC(…, 'MM')` した値（それ以外の日は前の値のまま）。2. 処理日を `TO_CHAR(…, 'YYYYMMDD')`、対象月を `TO_CHAR(…, 'YYYYMM')` にする。3. `<接頭辞> \|\| <2 の文字> \|\| '.csv'` とつなぐ。4. 登録・更新とも同じ値。5. `send_file.sh` は条件にだけ使う（変更なし） | 編集 | `plsql/prc_set_proc_date.sql:84-87`、`plsql/pkg_file_export.sql:100,108,312-314,319,326,332,336,340,344,348,354` |
| 4 | `CREATE_TS` | 作成日時 | `TIMESTAMP` | `SYSTIMESTAMP`（システム値） | `SYSTIMESTAMP → CTL_FILE_SEND.CREATE_TS` | 登録・更新とも `register_file` を呼んだ時刻（ファイルを閉じた後）。`send_file.sh` は触らない | システム値 | `plsql/pkg_file_export.sql:101,108` |
| 5 | `RECORD_CNT` | 出力件数 | `NUMBER(12)` | `RPT_` 表の行（`DAILY`: `RPT_DELINQ_DAILY_LIST`（延滞先日報）・`RPT_COLLECTION_NOTICE`（督促リスト）の `BASE_DATE = 処理日` の行。月次: `RPT_RISK_LOAN_M`・`RPT_SELF_ASSESS_M`・`RPT_LARGE_EXPOSURE_M`・`RPT_INDUSTRY_LOAN_M`・`RPT_PROVISION_M`・`RPT_MGMT_MONTHLY` の `BASE_MONTH = 対象月` の行）。行のもとの入口は 3.1〜3.9 のとおり | `RPT_xxx の行（3.24〜3.31） → write_* のループ → p_cnt → register_file の p_cnt → CTL_FILE_SEND.RECORD_CNT` | 1. `write_*` が 0 を入れる。2. 明細を 1 行書くごとに 1 を足す（見出し行は数えない）。3. そのまま入れる。行の絞り込みは 3.24〜3.31 の各表の行の絞り込みのとおり。4. `send_file.sh` は触らない | 編集 | `plsql/pkg_file_export.sql:102,108,120,124-126,133,149-150,173-174,195-196,217-218,239-240,260-261,282-283` |
| 6 | `SEND_STATUS` | 送信状態（0:未送信 1:送信済 9:送信失敗） | `VARCHAR2(1)` `NOT NULL` | 定数 `'0'`、`send_file.sh` の定数 `1`・`9` | `'0' → CTL_FILE_SEND.SEND_STATUS`、`utlsend の終了ステータス → STATUS（1／9） → UPDATE → CTL_FILE_SEND.SEND_STATUS` | 1. `register_file` が登録・更新とも `'0'`。2. `send_file.sh` が、`utlsend -f <CDWHS01〜08> -file /cdwh/send/<ファイル名> -sync -w 1800` の終了ステータスが 0 なら `'1'`、0 以外なら `'9'` にする | 固定値 → 固定値（更新） | `plsql/pkg_file_export.sql:103,108`、`shell/send_file.sh:77-80,86-87,91` |
| 7 | `SEND_TS` | 送信日時 | `TIMESTAMP` | 定数 NULL、`SYSTIMESTAMP`（システム値） | `NULL → CTL_FILE_SEND.SEND_TS`、`SYSTIMESTAMP → UPDATE → CTL_FILE_SEND.SEND_TS` | 1. `register_file` が登録・更新とも NULL。2. `send_file.sh` が送った時刻（送れなかった `'9'` のときも）を入れる | 固定値 → システム値（更新） | `plsql/pkg_file_export.sql:104,108`、`shell/send_file.sh:91` |
| 8 | `UPD_TS` | 更新日時 | `TIMESTAMP` `NOT NULL` | `SYSTIMESTAMP`（システム値） | `SYSTIMESTAMP（register_file） → CTL_FILE_SEND.UPD_TS → SYSTIMESTAMP（send_file.sh）で上書き` | — | システム値 → システム値（更新） | `plsql/pkg_file_export.sql:105,108`、`shell/send_file.sh:91` |

`register_file` の `INSERT` の列 8 個と値 8 個（`plsql/pkg_file_export.sql:107-108`）、`UPDATE` の `SET` 6 個（:100-105）、`send_file.sh` の `SET` 3 個（`shell/send_file.sh:91`）を DDL の 8 列（`ddl/02_ctl.sql:75-82`）と照らした。漏れは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか | 条件・キー | 根拠 |
|---|---|---|---|
| `register_file` | 書き出したファイル 1 本で 1 行を足すか、同じキーの行を上書きする（送信状態を未送信に戻す） | `FILE_ID`・`PROC_DATE` | `plsql/pkg_file_export.sql:96-108` |
| `RUN` の確定 | 全部のファイルを書いて登録した後に 1 回だけ確定する。途中でエラー（共有フォルダへの書き出しの失敗を含む）が起きると、その回の登録はすべて取り消されるB34 | `COMMIT`／例外部の `ROLLBACK` | `plsql/pkg_file_export.sql:324,363,365-370` |
| `send_file.sh` が読む | 処理日の未送信の行だけ | `PROC_DATE = TO_DATE('<処理日>', 'YYYYMMDD') AND SEND_STATUS = '0'` | `shell/send_file.sh:56-57` |
| 種類で選ぶ | 種類とファイル名の頭の組が合う行だけを送り、更新する | `file_id_of` が空でない | `shell/send_file.sh:36-48,68-69` |
| ファイル名の形 | 形が合わない行は送らず、更新もしない（失敗に数える） | `^[a-z_]+_[0-9]{6,8}\.csv$` | `shell/send_file.sh:71-75` |
| 送信結果の更新 | 送ったファイルの行を 1 行ずつ更新し、そのたびに確定する | `PROC_DATE = 処理日 AND FILE_NAME = <送ったファイル名>` | `shell/send_file.sh:91-93` |

関わる番号（値）: 無し ／ 関わる番号（行の有無）: B34

## 4. 出力に使われない入力

- `MST_BRANCH`（店舗マスタ）: どの PL/SQL もシェルも読まない。`DWH_LOAN_CONTRACT` の外部キー（`ddl/04_dwh.sql:133`）の検査にだけ使われる（値は入らないが、無い店番の行があると登録がエラーになり、D6 により店ごと捨てられる）。ほかには照会用ビュー（`ddl/07_view.sql:45,78`）が読む。条件にだけ使う【事実】
- `MST_PRODUCT`（商品マスタ）: `DWH_LOAN_CONTRACT` の外部キーの検査（条件）に加えて、月末残高（`PRC_LOAN_MONTH_END`）と延滞先日報（`PRC_RPT_DELINQ_DAILY_LIST`）が値に使う。使われない入力ではない
- `MST_OBLIGOR_CLASS`（債務者区分マスタ）: 自己査定結果の取り込み（`PRC_STG_SIN_RATING_LOAD`）では区分の検査（条件）にだけ使い、リスク管理債権（`PKG_RPT_RISK_LOAN`）では開示債権区分を取る（値）
- `acc_txn.dat`（勘定系ファイルのうち入出金明細）: `DWH_DEPOSIT_TXN`（3.15）まで入るが、その表を読む処理はサブシステムの中に無い（`prc_purge_history.sql` が古いパーティションを消すだけ）。最終的な出力 9 本のどれにもつながらない【事実】
- 中間の表の列のうち、後ろで使われないもの: `MRT_LARGE_EXPOSURE_M.LOAN_BAL`・`GUARANTEE_BAL`（`M04_030` は使わない）、`MRT_INDUSTRY_EXPOSURE_M.LOAN_CNT`（`M04_040` は使わない）。分析ロールが読む可能性はある【推測】
- `DWH_DELINQUENCY_DAILY` は `M01_010`（月末残高）が読むが、延滞の列は月末残高の延滞区分などに使う。延滞集計月次などの項目は 3.17 以降に書いた

## 5. たどれなかった所

入口まで全くたどれなかった項目は無い（0）。ただし、受信ファイルから STG_ の表までの取り込みは、SQL*Loader の制御ファイルが入力に無い（`shell/load_cif.sh:11,60-61` などが `/cdwh/ctl/<ファイル>.ctl` の `__PROC_DATE__` を置き換えて使う）ので、そこから先（受信ファイルの何項目めか、取り込みで編集・型の変換があるか）は【不明】である。自己査定結果（`sin_rating.csv`）は外部表の定義（`ddl/03_stg.sql:303-330`）があるので、列の位置まで分かる。

| 出力 | 項目 | どこまでたどれたか | 何があればたどれるか |
|---|---|---|---|
| 顧客ファイルを通る出力（3.10・3.11・3.23 と、氏名・電話番号・住所を持つ 3.1〜3.3・3.24・3.25） | `cif_customer.dat`・`cif_address.dat` から来る項目 | `STG_CIF_CUSTOMER`・`STG_CIF_ADDRESS` の列まで | 制御ファイル `cif_customer.ctl`・`cif_address.ctl`（列の位置・型・変換） |
| 与信グループを通る出力（3.21・3.28・3.6） | `cif_group.dat` から来る項目（グループ番号・グループ名・有効期間） | `STG_CIF_GROUP` の列まで | 制御ファイル `cif_group.ctl` |
| 融資ファイルを通る出力（3.12〜3.14・3.16〜3.22・3.24〜3.31 と 3.1〜3.9） | `ln_contract.dat`・`ln_balance.dat`・`ln_repay_sched.dat`・`ln_repay_result.dat`・`ln_collateral.dat`・`ln_guarantee.dat` から来る項目 | `STG_LN_*` の列まで | 制御ファイル `ln_*.ctl` 6 本 |
| 勘定系ファイルを通る出力（3.15・3.22・3.31・3.9、督促リストの預金残高 3.25・3.3） | `acc_balance.dat`・`acc_txn.dat` から来る項目 | `STG_ACC_BALANCE`・`STG_ACC_TXN` の列まで | 制御ファイル `acc_balance.ctl`・`acc_txn.ctl` |
| すべての出力 | 「当日分」の目印 `STG_*.PROC_DATE` | 取り込みのシェルが処理日を制御ファイルの `__PROC_DATE__` に埋める所まで（`shell/load_cif.sh:29,60`。制御ファイルの中でどの列に入るかは【不明】） | 同じく制御ファイル |

項目の数は 2.2 の表の下の計を見る（STG_ まで: 最終的な出力 66、【不明】の表 166）。サンプルデータが無いので、どの出力も値での照合はしていない（照合していない）。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 3 全体の設計書） |
