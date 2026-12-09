# PKG_RPT_RISK_LOAN データフロー

> 対象: `PKG_RPT_RISK_LOAN`、`PRC_RPT_SELF_ASSESS`、`PRC_RPT_LARGE_EXPOSURE`、`PRC_RPT_INDUSTRY_LOAN`、`PRC_RPT_PROVISION`（まとまり 14「当局向け報告」）。ソースは `plsql/pkg_rpt_risk_loan.sql`、`plsql/prc_rpt_self_assess.sql`、`plsql/prc_rpt_large_exposure.sql`、`plsql/prc_rpt_industry_loan.sql`、`plsql/prc_rpt_provision.sql`。根拠は「ファイル名:行番号」。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> 関連: 手順は `30-detail-design.md`、サブシステム全体のつながりは `overall/30-dataflow.md`。

このまとまりの入口は、5 本が `PKG_CTL_COMMON`（実行管理共通）から受け取る処理日・対象月・実行ID・パラメータと、読む表である。処理日と対象月は `CTL_PROC_DATE`（処理日付管理）の列を `GET_PROC_DATE`・`GET_PROC_MONTH` がそのまま返すので（`plsql/pkg_ctl_common.sql:70-73,86-89`）、ここでは `CTL_PROC_DATE` の列からの移送として書く。

## 1. このパッケージのデータの流れ

```mermaid
flowchart LR
  PD([CTL_PROC_DATE<br/>処理日付管理<br/>処理日・対象月])
  RID([START_RUN の戻り値<br/>実行ID])
  PRM[(CTL_PARAM<br/>パラメータ)]
  LME[(DWH_LOAN_MONTH_END<br/>貸出月末残高)]
  ORT[(DWH_OBLIGOR_RATING<br/>債務者区分（月次）)]
  MOC[(MST_OBLIGOR_CLASS<br/>債務者区分マスタ)]
  PBM[(MRT_PROVISION_BASE_M<br/>引当基礎集計)]
  LEM[(MRT_LARGE_EXPOSURE_M<br/>大口与信月次)]
  CGR[(DWH_CREDIT_GROUP<br/>与信グループ（履歴）)]
  IEM[(MRT_INDUSTRY_EXPOSURE_M<br/>業種別与信月次)]
  MIN[(MST_INDUSTRY<br/>業種コードマスタ)]
  MPR[(MST_PROVISION_RATE<br/>引当率マスタ)]

  P1[PKG_RPT_RISK_LOAN.RUN]
  P2[PRC_RPT_SELF_ASSESS]
  P3[PRC_RPT_LARGE_EXPOSURE]
  P4[PRC_RPT_INDUSTRY_LOAN]
  P5[PRC_RPT_PROVISION]

  O1[(RPT_RISK_LOAN_M<br/>リスク管理債権（当局向け）)]
  O2[(RPT_SELF_ASSESS_M<br/>自己査定集計（当局向け）)]
  O3[(RPT_LARGE_EXPOSURE_M<br/>大口信用供与等（当局向け）)]
  O4[(RPT_INDUSTRY_LOAN_M<br/>業種別貸出金（当局向け）)]
  O5[(RPT_PROVISION_M<br/>引当金算定基礎)]
  LOG[(CTL_JOB_RUN・CTL_ERROR_LOG<br/>PKG_CTL_COMMON 経由)]

  PD --> P1 & P2 & P3 & P4 & P5
  RID --> P1 & P2 & P3 & P4 & P5
  LME --> P1
  ORT --> P1
  MOC --> P1
  PBM --> P2 & P5
  PRM --> P3
  LEM --> P3
  CGR --> P3
  IEM --> P4
  MIN --> P4
  MPR --> P5
  P1 --> O1
  P2 --> O2
  P3 --> O3
  P4 --> O4
  P5 --> O5
  P1 & P2 & P3 & P4 & P5 --> LOG
```

### 1.1 受け取るもの

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / 定数 / システムの値） | 使うサブプログラム | 用意する側 |
|---|---|---|---|---|
| `p_job_id` | ジョブID | 引数 | 5 本の入口（`START_RUN` に渡すだけ） | `run_plsql.sh` が環境変数 `JOB_ID`（JP1 の `env=`）から渡す（`shell/run_plsql.sh:33,49`） |
| `CTL_PROC_DATE.PROC_DATE` | 処理日 | テーブル（`GET_PROC_DATE` 経由） | 5 本 | `PRC_SET_PROC_DATE`（棚卸しの 6.） |
| `CTL_PROC_DATE.PROC_MONTH` | 月次処理の対象月（月初日） | テーブル（`GET_PROC_MONTH` 経由） | 5 本 | `PRC_SET_PROC_DATE`。月末営業日に当月の月初日へ進む（`plsql/prc_set_proc_date.sql:11-12,84-86`） |
| `START_RUN` の戻り値 | 実行ID（`SEQ_CTL_RUN_ID` の値） | システムの値 | 5 本 | `PKG_CTL_COMMON.START_RUN`（`plsql/pkg_ctl_common.sql:125`） |
| `CTL_PARAM`（`REPORT`/`LARGE_EXP_REPORT_PCT`、`REPORT`/`LARGE_EXP_LIMIT_PCT`） | パラメータ | テーブル（`GET_PARAM` 経由） | `PRC_RPT_LARGE_EXPOSURE` | 初期値の SQL（`plsql/00_param.sql:22-23`）。以後の保守は運用ロール（`ddl/08_grant.sql:44`）【推測】 |
| `DWH_LOAN_MONTH_END` | 貸出月末残高 | テーブル | `RUN`、`check_rating`、`insert_report` | `PRC_LOAN_MONTH_END`（`CDWH_MONTH_END`） |
| `DWH_OBLIGOR_RATING` | 債務者区分（月次） | テーブル（当月と前月） | `check_rating`、`insert_report` | `PKG_OBLIGOR_RATING`（`JN_M02_RATING` の `M02_040`） |
| `MST_OBLIGOR_CLASS` | 債務者区分マスタ | テーブル | `insert_report` | 初期値の SQL（`plsql/00_param.sql:84-97`）。以後の保守は【不明】 |
| `MRT_PROVISION_BASE_M` | 引当基礎集計 | テーブル | `PRC_RPT_SELF_ASSESS`、`PRC_RPT_PROVISION` | `PKG_MRT_PROVISION_BASE`（`JN_M02_RATING` の `M02_050`） |
| `MRT_LARGE_EXPOSURE_M` | 大口与信月次 | テーブル | `PRC_RPT_LARGE_EXPOSURE` | `PRC_MRT_LARGE_EXPOSURE`（`JN_M03_MRT_MONTHLY`） |
| `DWH_CREDIT_GROUP` | 与信グループ（履歴） | テーブル | `PRC_RPT_LARGE_EXPOSURE` | `PRC_DWH_CREDIT_GROUP`（日次） |
| `MRT_INDUSTRY_EXPOSURE_M` | 業種別与信月次 | テーブル | `PRC_RPT_INDUSTRY_LOAN` | `PRC_MRT_INDUSTRY_EXPOSURE`（`JN_M03_MRT_MONTHLY`） |
| `MST_INDUSTRY` | 業種コードマスタ | テーブル | `PRC_RPT_INDUSTRY_LOAN` | 入力に作る処理が無い【不明】 |
| `MST_PROVISION_RATE` | 引当率マスタ | テーブル | `PRC_RPT_PROVISION` | 初期値の SQL（`plsql/00_param.sql:103-116`）。以後の保守は【不明】 |
| `c_default_disc` | 区分が決められない先に使う開示債権区分（正常） | 定数 `'4'` | `insert_report` | `plsql/pkg_rpt_risk_loan.sql:36-37` |
| `c_unclass_cd`・`c_unclass_name` | 分類不能の報告用業種区分と名称 | 定数 `'999'`・`'その他・分類不能'` | `PRC_RPT_INDUSTRY_LOAN` | `plsql/prc_rpt_industry_loan.sql:21-23` |
| `c_unit` | 百万円 | 定数 `1000000` | `PRC_RPT_INDUSTRY_LOAN` | `plsql/prc_rpt_industry_loan.sql:24-25` |
| `SYSTIMESTAMP` | — | システムの値 | 5 本 | — |

用意する側は棚卸しの 6.（テーブルとファイルごとの操作）による。

### 1.2 書き出すもの

| # | 名前 | 論理名 | 種類 | 操作（登録 / 更新 / 削除 / ファイル出力 / 戻り値） | サブプログラム | 項目数 | 受け取る側 |
|---:|---|---|---|---|---|---:|---|
| 1 | `RPT_RISK_LOAN_M` | リスク管理債権（当局向け） | テーブル | 削除（対象月）・登録 | `delete_month`、`insert_report` | 12 | `PKG_FILE_EXPORT.write_risk_loan`、`PRC_RPT_MGMT_MONTHLY` |
| 2 | `RPT_SELF_ASSESS_M` | 自己査定集計（当局向け） | テーブル | 削除（対象月）・登録 | `PRC_RPT_SELF_ASSESS` | 11 | `PKG_FILE_EXPORT.write_self_assess` |
| 3 | `RPT_LARGE_EXPOSURE_M` | 大口信用供与等（当局向け） | テーブル | 削除（対象月）・登録 | `PRC_RPT_LARGE_EXPOSURE` | 11 | `PKG_FILE_EXPORT.write_large_exposure` |
| 4 | `RPT_INDUSTRY_LOAN_M` | 業種別貸出金（当局向け） | テーブル | 削除（対象月）・登録 | `PRC_RPT_INDUSTRY_LOAN` | 9 | `PKG_FILE_EXPORT.write_industry_loan` |
| 5 | `RPT_PROVISION_M` | 引当金算定基礎 | テーブル | 削除（対象月）・登録 | `PRC_RPT_PROVISION` | 10 | `PKG_FILE_EXPORT.write_provision` |
| 6 | `PKG_CTL_COMMON.START_RUN`・`END_RUN`・`FAIL_RUN` に渡す値（`CTL_JOB_RUN`（実行管理）と `CTL_ERROR_LOG`（エラーログ）に入る） | — | 引数（呼び出し先へ渡す） | 戻り値以外の外への受け渡し | 5 本の入口 | 7 | `PKG_CTL_COMMON` |
| 7 | `PKG_CTL_COMMON.LOG_ERROR` に渡す警告（`CTL_ERROR_LOG` と `/cdwh/log/cdwh_<処理日>.log` に入る） | — | 引数（呼び出し先へ渡す） | 戻り値以外の外への受け渡し | `check_rating`、`PRC_RPT_SELF_ASSESS`、`PRC_RPT_LARGE_EXPOSURE` | 5 | `PKG_CTL_COMMON` |
| 8 | 外へ出す例外 | — | 例外 | 戻り値（例外） | 5 本の入口（`RAISE`）、`PRC_RPT_PROVISION`（`-20501`） | 2 | `run_plsql.sh` の `sqlplus`（終了コード 8 とログファイル） |

受け取る側は棚卸しの 6. と 7. による。`DBMS_OUTPUT.PUT_LINE` は 5 本のソースに無い（呼び出し先の `PKG_CTL_COMMON` が失敗したときに出す行は、`PKG_CTL_COMMON` の設計書で扱う）。

## 2. 書き出すものごとの移送と編集

### 2.1 RPT_RISK_LOAN_M（削除・登録、delete_month・insert_report、`plsql/pkg_rpt_risk_loan.sql:47-48,96-146`）

- **対象の行**: 先に `BASE_MONTH = 対象月` の行を全部消す（`:47-48`）。登録は、対象月の `DWH_LOAN_MONTH_END` の貸出を、法人個人区分ごとに 1 行と、全体の合計 1 行（法人個人区分 `'0'`）にまとめたもの（`:123,145-146`）。法人個人区分が `'1'`・`'2'` の 2 種類なら 3 行になる【推測】（値の一覧は貸出月末残高の定義に無い）。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））（`GET_PROC_MONTH` → `v_month` → `p_month`） | 移送 | そのまま | 全行 | `plsql/pkg_rpt_risk_loan.sql:125,166,181` |
| 2 | `CORP_INDIV_KBN` | 法人個人区分（0:合計） | `VARCHAR2(1)` NOT NULL | `DWH_LOAN_MONTH_END.CORP_INDIV_KBN`（法人個人区分） | 移送 | まとめた単位の値をそのまま | 法人個人区分ごとの行（`GROUPING(corp_kbn) = 0`） | `plsql/pkg_rpt_risk_loan.sql:103,126` |
| 2' | 同上 | 同上 | 同上 | 定数 `'0'` | 固定値 | `'0'` を入れる | 合計行（`GROUPING(corp_kbn) = 1`） | `plsql/pkg_rpt_risk_loan.sql:126` |
| 3 | `BANKRUPT_ETC_AMT` | 破産更生債権及びこれらに準ずる債権（円） | `NUMBER(15)` NOT NULL | `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`（元金残高（円））、`ACCRUED_INT`（未収利息（円））、開示債権区分（`MST_OBLIGOR_CLASS.DISCLOSURE_CLASS` か定数 `'4'`） | 編集 | (1) 貸出ごとに `PRINCIPAL_BAL + ACCRUED_INT`。(2) 開示債権区分を決める（`30-detail-design.md` の 3.4 表 1）。(3) 区分 `'1'` の貸出の (1) を合計し、ほかは 0 として足す。丸め無し | 行の単位（法人個人区分ごと／全体）で合計 | `plsql/pkg_rpt_risk_loan.sql:104,107-111,127` |
| 4 | `DOUBTFUL_AMT` | 危険債権（円） | `NUMBER(15)` NOT NULL | 3 と同じ | 編集 | 3 の (1)(2) の後、区分 `'2'` の貸出の (1) を合計 | 同上 | `plsql/pkg_rpt_risk_loan.sql:128` |
| 5 | `DELINQ_3M_AMT` | 三月以上延滞債権（円） | `NUMBER(15)` NOT NULL | 3 と同じ ＋ `DWH_LOAN_MONTH_END.DELINQ_3M_FLG`（三月以上延滞フラグ） | 編集 | 3 の (1)(2) の後、区分 `'3'`・`'4'` で三月以上延滞フラグ `'1'` の貸出の (1) を合計 | 同上 | `plsql/pkg_rpt_risk_loan.sql:105,129-131` |
| 6 | `RESTRUCT_AMT` | 貸出条件緩和債権（円） | `NUMBER(15)` NOT NULL | 5 と同じ ＋ `DWH_LOAN_MONTH_END.RESTRUCT_FLG`（条件変更フラグ） | 編集 | 3 の (1)(2) の後、区分 `'3'`・`'4'` で三月以上延滞フラグが `'1'` でなく、条件変更フラグ `'1'` の貸出の (1) を合計 | 同上 | `plsql/pkg_rpt_risk_loan.sql:106,132-135` |
| 7 | `NORMAL_AMT` | 正常債権（円） | `NUMBER(15)` NOT NULL | 6 と同じ | 編集 | 3 の (1)(2) の後、区分 `'3'`・`'4'` で 2 つのフラグがどちらも `'1'` でない貸出の (1) を合計 | 同上 | `plsql/pkg_rpt_risk_loan.sql:136-139` |
| 8 | `TOTAL_AMT` | 合計（円） | `NUMBER(15)` NOT NULL | `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`、`ACCRUED_INT` | 編集 | 3 の (1) を区分にかかわらず全部合計 | 同上 | `plsql/pkg_rpt_risk_loan.sql:140` |
| 9 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日）（`GET_PROC_DATE` → `v_proc_date` → `p_proc_date`） | 移送 | そのまま | 全行 | `plsql/pkg_rpt_risk_loan.sql:141,165,181` |
| 10 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま（登録の時の値。更新は無い） | 全行 | `plsql/pkg_rpt_risk_loan.sql:142` |
| 11 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `START_RUN` の戻り値（`SEQ_CTL_RUN_ID.NEXTVAL`） | システム値 | そのまま。`START_RUN` が失敗すると NULL で、`NOT NULL` 違反になる（`30-detail-design.md` の 5. #10） | 全行 | `plsql/pkg_rpt_risk_loan.sql:143,164`、`plsql/pkg_ctl_common.sql:125,140` |
| 12 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | そのまま | 全行 | `plsql/pkg_rpt_risk_loan.sql:144` |

DDL の列 12 個（`ddl/06_rpt.sql:87-98`）と `INSERT` の列の並び 12 個（`plsql/pkg_rpt_risk_loan.sql:97-99`）、値の並び 12 個（`:125-144`）を 1 つずつ照らし、漏れと順の入れ替わりが無いことを確かめた。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 減る: 対象月の貸出だけ | `me.BASE_MONTH = p_month` | `plsql/pkg_rpt_risk_loan.sql:123` |
| 2 | 増えない: 当月・前月の債務者区分と債務者区分マスタを外部結合。どれも主キーで 1 行に決まるので、貸出 1 件 1 行のまま | `(BASE_MONTH, CUST_NO)`、`OBLIGOR_CLASS` | `plsql/pkg_rpt_risk_loan.sql:113-122`、`ddl/04_dwh.sql:482`、`ddl/01_mst.sql:94` |
| 3 | まとまる: 法人個人区分ごと＋全体の合計 | `GROUP BY ROLLUP (corp_kbn)` | `plsql/pkg_rpt_risk_loan.sql:146` |

### 2.2 RPT_SELF_ASSESS_M（削除・登録、PRC_RPT_SELF_ASSESS、`plsql/prc_rpt_self_assess.sql:50-73`）

- **対象の行**: 先に `BASE_MONTH = 対象月` の行を全部消す（`:50-51`）。登録は、対象月の `MRT_PROVISION_BASE_M` を債務者区分ごとに 1 行（`:71-73`）。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日）） | 移送 | そのまま | 全行 | `plsql/prc_rpt_self_assess.sql:32,60` |
| 2 | `OBLIGOR_CLASS` | 債務者区分 | `VARCHAR2(2)` NOT NULL | `MRT_PROVISION_BASE_M.OBLIGOR_CLASS`（債務者区分） | 移送 | まとめた単位の値をそのまま | 全行 | `plsql/prc_rpt_self_assess.sql:61,73` |
| 3 | `CUST_CNT` | 先数 | `NUMBER(9)` NOT NULL | `MRT_PROVISION_BASE_M` の行 | 編集 | 債務者区分ごとの行数（`COUNT(*)`）。引当基礎集計は債務者ごとに 1 行 | 全行 | `plsql/prc_rpt_self_assess.sql:54,62` |
| 4 | `LOAN_BAL` | 債権額（円） | `NUMBER(15)` NOT NULL | `MRT_PROVISION_BASE_M.LOAN_BAL`（債権額（円）） | 編集 | 債務者区分ごとに合計。丸め無し | 全行 | `plsql/prc_rpt_self_assess.sql:63` |
| 5 | `SECURED_AMT` | 保全額（円） | `NUMBER(15)` NOT NULL | `MRT_PROVISION_BASE_M.SECURED_AMT`（保全額（円）） | 編集 | 同上 | 全行 | `plsql/prc_rpt_self_assess.sql:64` |
| 6 | `UNSECURED_AMT` | 未保全額（円） | `NUMBER(15)` NOT NULL | `MRT_PROVISION_BASE_M.UNSECURED_AMT`（未保全額（円）） | 編集 | 同上 | 全行 | `plsql/prc_rpt_self_assess.sql:65` |
| 7 | `PROVISION_AMT` | 引当額（円） | `NUMBER(15)` NOT NULL | `MRT_PROVISION_BASE_M.PROVISION_AMT`（引当額（円）） | 編集 | 同上 | 全行 | `plsql/prc_rpt_self_assess.sql:66` |
| 8 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | 全行 | `plsql/prc_rpt_self_assess.sql:31,67` |
| 9 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | 全行 | `plsql/prc_rpt_self_assess.sql:68` |
| 10 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `START_RUN` の戻り値 | システム値 | そのまま（NULL のときは 2.1 の #11 と同じ） | 全行 | `plsql/prc_rpt_self_assess.sql:30,69` |
| 11 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | そのまま | 全行 | `plsql/prc_rpt_self_assess.sql:70` |

DDL の列 11 個（`ddl/06_rpt.sql:116-126`）、`INSERT` の列 11 個（`plsql/prc_rpt_self_assess.sql:57-59`）、値 11 個（`:60-70`）を照らした。漏れは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 減る: 対象月の債務者だけ | `pb.BASE_MONTH = v_month` | `plsql/prc_rpt_self_assess.sql:72` |
| 2 | まとまる: 債務者区分ごと | `GROUP BY pb.OBLIGOR_CLASS` | `plsql/prc_rpt_self_assess.sql:73` |

### 2.3 RPT_LARGE_EXPOSURE_M（削除・登録、PRC_RPT_LARGE_EXPOSURE、`plsql/prc_rpt_large_exposure.sql:55-87`）

- **対象の行**: 先に `BASE_MONTH = 対象月` の行を全部消す（`:55-56`）。登録は、対象月の `MRT_LARGE_EXPOSURE_M` のうち、自己資本に対する比率が報告基準以上のグループごとに 1 行（`:86-87`）。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` NOT NULL | `MRT_LARGE_EXPOSURE_M.BASE_MONTH`（基準月（月初日）） | 移送 | そのまま。条件で対象月（`CTL_PROC_DATE.PROC_MONTH`）と同じ値の行だけを読む | 全行 | `plsql/prc_rpt_large_exposure.sql:66,86` |
| 2 | `GROUP_CD` | グループコード | `VARCHAR2(8)` NOT NULL | `MRT_LARGE_EXPOSURE_M.GROUP_CD`（グループコード） | 移送 | そのまま | 全行 | `plsql/prc_rpt_large_exposure.sql:67` |
| 3 | `GROUP_NAME` | グループ名 | `VARCHAR2(120)` | `DWH_CREDIT_GROUP.GROUP_NAME`（グループ名） | 編集 | (1) `DWH_CREDIT_GROUP` のうち、対象月の末日（`LAST_DAY(PROC_MONTH)`）が `EFF_FROM`〜`EFF_TO` に入る行に絞る。(2) `GROUP_CD` ごとに `MAX(GROUP_NAME)`。(3) グループコードで外部結合 | 月末日に有効な行が無いグループは NULL | `plsql/prc_rpt_large_exposure.sql:40,68,78-85` |
| 4 | `CUST_CNT` | 構成先数 | `NUMBER(5)` NOT NULL | `MRT_LARGE_EXPOSURE_M.CUST_CNT`（構成先数） | 移送 | そのまま | 全行 | `plsql/prc_rpt_large_exposure.sql:69` |
| 5 | `EXPOSURE_AMT` | 与信額（円） | `NUMBER(15)` NOT NULL | `MRT_LARGE_EXPOSURE_M.EXPOSURE_AMT`（与信額（円）） | 移送 | そのまま | 全行 | `plsql/prc_rpt_large_exposure.sql:70` |
| 6 | `CAPITAL_RATIO` | 自己資本に対する比率（%） | `NUMBER(7,4)` NOT NULL | `MRT_LARGE_EXPOSURE_M.CAPITAL_RATIO`（自己資本に対する比率（%）） | 移送 | そのまま（同じ型・桁） | 全行 | `plsql/prc_rpt_large_exposure.sql:71`、`ddl/05_mrt.sql:183` |
| 7 | `LIMIT_EXCEED_FLG` | 行内上限超過フラグ | `CHAR(1)` NOT NULL | `MRT_LARGE_EXPOSURE_M.CAPITAL_RATIO`、`CTL_PARAM.PARAM_VALUE`（値）（`REPORT`/`LARGE_EXP_LIMIT_PCT`） | 編集 | (1) パラメータを `TO_NUMBER`。(2) `CAPITAL_RATIO >= (1)` なら `'1'`、それ以外は `'0'`（(1) が NULL なら `'0'`） | 全行 | `plsql/prc_rpt_large_exposure.sql:45,72` |
| 8 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | 全行 | `plsql/prc_rpt_large_exposure.sql:38,73` |
| 9 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | 全行 | `plsql/prc_rpt_large_exposure.sql:74` |
| 10 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `START_RUN` の戻り値 | システム値 | そのまま | 全行 | `plsql/prc_rpt_large_exposure.sql:37,75` |
| 11 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | そのまま | 全行 | `plsql/prc_rpt_large_exposure.sql:76` |

DDL の列 11 個（`ddl/06_rpt.sql:143-153`）、`INSERT` の列 11 個（`plsql/prc_rpt_large_exposure.sql:63-65`）、値 11 個（`:66-76`）を照らした。漏れは無い。`MRT_LARGE_EXPOSURE_M` の `LOAN_BAL`（貸出残高（円））と `GUARANTEE_BAL`（保証会社保証額（円））は使わない（3.）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 減る: 対象月のグループだけ | `le.BASE_MONTH = v_month` | `plsql/prc_rpt_large_exposure.sql:86` |
| 2 | 減る: 報告基準以上のグループだけ | `le.CAPITAL_RATIO >= TO_NUMBER(LARGE_EXP_REPORT_PCT)` | `plsql/prc_rpt_large_exposure.sql:44,87` |
| 3 | まとまる（結合する側）: 与信グループ（履歴）を月末日に有効な行に絞り、グループコードごとに 1 行 | `v_month_end BETWEEN EFF_FROM AND EFF_TO`、`GROUP BY GROUP_CD` | `plsql/prc_rpt_large_exposure.sql:82-83` |
| 4 | 増えない: 3 を外部結合。3 はグループコードごとに 1 行なので、グループ 1 件 1 行のまま | `gn.grp_cd = le.GROUP_CD` | `plsql/prc_rpt_large_exposure.sql:85` |

### 2.4 RPT_INDUSTRY_LOAN_M（削除・登録、PRC_RPT_INDUSTRY_LOAN、`plsql/prc_rpt_industry_loan.sql:47-81`）

- **対象の行**: 先に `BASE_MONTH = 対象月` の行を全部消す（`:47-48`）。登録は、対象月の `MRT_INDUSTRY_EXPOSURE_M` を報告用業種区分ごとに 1 行（法人個人区分をまたいでまとめる）（`:69-74`）。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日）） | 移送 | そのまま | 全行 | `plsql/prc_rpt_industry_loan.sql:37,58` |
| 2 | `REPORT_INDUSTRY_CD` | 報告用業種区分 | `VARCHAR2(3)` NOT NULL | `MRT_INDUSTRY_EXPOSURE_M.REPORT_INDUSTRY_CD`（報告用業種区分） | 移送 | まとめた単位の値をそのまま | 全行 | `plsql/prc_rpt_industry_loan.sql:59,69,74` |
| 3 | `INDUSTRY_NAME` | 報告用業種名 | `VARCHAR2(100)` NOT NULL | 定数 `c_unclass_name`（`'その他・分類不能'`） | 固定値 | `'その他・分類不能'` を入れる | 報告用業種区分が `'999'` | `plsql/prc_rpt_industry_loan.sql:22-23,60` |
| 3' | 同上 | 同上 | 同上 | `MST_INDUSTRY.REPORT_INDUSTRY_NAME`（報告用業種名） | 編集 | (1) `MST_INDUSTRY` を報告用業種区分ごとにまとめて `MAX(REPORT_INDUSTRY_NAME)`。(2) 報告用業種区分で外部結合。マスタに無い区分は NULL になり、`NOT NULL` 違反で登録がエラーになる（`30-detail-design.md` の 3.7） | 報告用業種区分が `'999'` 以外 | `plsql/prc_rpt_industry_loan.sql:61,75-81` |
| 4 | `CUST_CNT` | 先数 | `NUMBER(9)` NOT NULL | `MRT_INDUSTRY_EXPOSURE_M.CUST_CNT`（先数） | 編集 | 報告用業種区分ごとに合計（法人・個人の行を足す） | 全行 | `plsql/prc_rpt_industry_loan.sql:63,70` |
| 5 | `LOAN_BAL` | 貸出金残高（百万円、切り捨て） | `NUMBER(15)` NOT NULL | `MRT_INDUSTRY_EXPOSURE_M.PRINCIPAL_BAL`（元金残高（円）） | 編集 | (1) 報告用業種区分ごとに合計（円）。(2) 1,000,000 で割る。(3) `TRUNC` で小数部を切り捨て（0 の側へ） | 全行 | `plsql/prc_rpt_industry_loan.sql:25,64,71` |
| 6 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | 全行 | `plsql/prc_rpt_industry_loan.sql:36,65` |
| 7 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | 全行 | `plsql/prc_rpt_industry_loan.sql:66` |
| 8 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `START_RUN` の戻り値 | システム値 | そのまま | 全行 | `plsql/prc_rpt_industry_loan.sql:35,67` |
| 9 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | そのまま | 全行 | `plsql/prc_rpt_industry_loan.sql:68` |

DDL の列 9 個（`ddl/06_rpt.sql:195-203`）、`INSERT` の列 9 個（`plsql/prc_rpt_industry_loan.sql:55-57`）、値 9 個（`:58-68`）を照らした。漏れは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 減る: 対象月の行だけ | `ie.BASE_MONTH = v_month` | `plsql/prc_rpt_industry_loan.sql:73` |
| 2 | まとまる: 報告用業種区分ごと（法人個人区分が消える） | `GROUP BY ie.REPORT_INDUSTRY_CD` | `plsql/prc_rpt_industry_loan.sql:74` |
| 3 | まとまる（結合する側）: 業種コードマスタを報告用業種区分ごとに 1 行 | `GROUP BY mi.REPORT_INDUSTRY_CD` | `plsql/prc_rpt_industry_loan.sql:79` |
| 4 | 増えない: 3 を外部結合。区分ごとに 1 行同士 | `nm.rpt_cd = ag.rpt_cd` | `plsql/prc_rpt_industry_loan.sql:81` |

### 2.5 RPT_PROVISION_M（削除・登録、PRC_RPT_PROVISION、`plsql/prc_rpt_provision.sql:66-94`）

- **対象の行**: 先に `BASE_MONTH = 対象月` の行を全部消す（`:66-67`）。登録は、対象月の `MRT_PROVISION_BASE_M` を債務者区分ごとに 1 行にまとめ、月末日に有効な引当率がある区分だけ（内部結合）（`:85-94`）。率の無い区分があるときは、削除より前に `-20501` で止まるので、登録まで進まない（`:48-62`）。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日）） | 移送 | そのまま | 全行 | `plsql/prc_rpt_provision.sql:35,75` |
| 2 | `OBLIGOR_CLASS` | 債務者区分 | `VARCHAR2(2)` NOT NULL | `MRT_PROVISION_BASE_M.OBLIGOR_CLASS`（債務者区分） | 移送 | まとめた単位の値をそのまま | 全行 | `plsql/prc_rpt_provision.sql:76,85,91` |
| 3 | `LOAN_BAL` | 債権額（円） | `NUMBER(15)` NOT NULL | `MRT_PROVISION_BASE_M.LOAN_BAL`（債権額（円）） | 編集 | 債務者区分ごとに合計。丸め無し | 全行 | `plsql/prc_rpt_provision.sql:77,86` |
| 4 | `UNSECURED_AMT` | 未保全額（円） | `NUMBER(15)` NOT NULL | `MRT_PROVISION_BASE_M.UNSECURED_AMT`（未保全額（円）） | 編集 | 同上 | 全行 | `plsql/prc_rpt_provision.sql:78,87` |
| 5 | `PROVISION_RATE` | 引当率 | `NUMBER(7,5)` NOT NULL | `MST_PROVISION_RATE.PROVISION_RATE`（引当率（小数で保持。例: 0.85% は 0.0085）） | 移送 | 区分が同じで、対象月の末日（`LAST_DAY(PROC_MONTH)`）が `APPLY_FROM`〜`APPLY_TO` に入るマスタの行の値をそのまま。マスタ側が `NUMBER(5,2)` なので、小数 3 桁目より下は持たないと考えられる【推測】（`30-detail-design.md` の 5. #8） | 全行 | `plsql/prc_rpt_provision.sql:36,79,92-94`、`ddl/01_mst.sql:107` |
| 6 | `PROVISION_AMT` | 引当額（円） | `NUMBER(15)` NOT NULL | `MRT_PROVISION_BASE_M.PROVISION_AMT`（引当額（円）） | 編集 | 債務者区分ごとに合計。5 の引当率を掛けて計算し直すことはしない | 全行 | `plsql/prc_rpt_provision.sql:80,88` |
| 7 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | 全行 | `plsql/prc_rpt_provision.sql:34,81` |
| 8 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | 全行 | `plsql/prc_rpt_provision.sql:82` |
| 9 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `START_RUN` の戻り値 | システム値 | そのまま | 全行 | `plsql/prc_rpt_provision.sql:33,83` |
| 10 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | そのまま | 全行 | `plsql/prc_rpt_provision.sql:84` |

DDL の列 10 個（`ddl/06_rpt.sql:170-179`）、`INSERT` の列 10 個（`plsql/prc_rpt_provision.sql:72-74`）、値 10 個（`:75-84`）を照らした。漏れは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 減る: 対象月の債務者だけ | `pb.BASE_MONTH = v_month` | `plsql/prc_rpt_provision.sql:90` |
| 2 | まとまる: 債務者区分ごと | `GROUP BY pb.OBLIGOR_CLASS` | `plsql/prc_rpt_provision.sql:91` |
| 3 | 減る（理屈の上で）: 引当率の行が無い区分は内部結合で落ちる。ただし手前の確認で止まるので、ここで落ちる区分は無い | `pr.OBLIGOR_CLASS = sm.cls_cd` かつ月末日が適用期間内 | `plsql/prc_rpt_provision.sql:48-62,92-94` |
| 4 | 増える（条件がそろうとき）: 月末日に有効な引当率の行が同じ区分に 2 行以上あると、その区分が 2 行以上になり、主キー違反でエラー | `MST_PROVISION_RATE` の主キーは `(OBLIGOR_CLASS, APPLY_FROM)` | `ddl/01_mst.sql:110`、`ddl/06_rpt.sql:180` |

### 2.6 実行管理への引き渡し（戻り値以外の外への受け渡し、5 本の入口、`plsql/pkg_rpt_risk_loan.sql:164,185,189` ほか）

- **対象の行**: 実行のたびに `START_RUN` 1 回、正常なら `END_RUN` 1 回、異常なら `FAIL_RUN` 1 回。書き込むのは `PKG_CTL_COMMON` で、`CTL_JOB_RUN` の 1 行を登録・更新し、`FAIL_RUN` は `CTL_ERROR_LOG` にも 1 行書く（`plsql/pkg_ctl_common.sql:126-132,153-158,176-188`）。表の項目の移送と編集は `PKG_CTL_COMMON` の設計書で扱い、ここでは渡す値だけを書く。
- **並び順**: 無し。
- **レイアウト**: 無し（引数）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `START_RUN.p_program_id` | プログラムID【推測】 | `VARCHAR2` | 定数 `c_program_id`（プログラムの名前と同じ文字列） | 固定値 | そのまま | 実行の始め | `plsql/pkg_rpt_risk_loan.sql:35,164`、`plsql/prc_rpt_self_assess.sql:20,30`、`plsql/prc_rpt_large_exposure.sql:23,37`、`plsql/prc_rpt_industry_loan.sql:20,35`、`plsql/prc_rpt_provision.sql:21,33` |
| 2 | `START_RUN.p_job_id` | ジョブID | `VARCHAR2` | 引数 `p_job_id` | 移送 | そのまま | 実行の始め | 同上の行 |
| 3 | `END_RUN.p_run_id` | 実行ID | `NUMBER` | `START_RUN` の戻り値 | システム値 | そのまま | 確定の後 | `plsql/pkg_rpt_risk_loan.sql:185`、`plsql/prc_rpt_self_assess.sql:79`、`plsql/prc_rpt_large_exposure.sql:108`、`plsql/prc_rpt_industry_loan.sql:87`、`plsql/prc_rpt_provision.sql:100` |
| 4 | `END_RUN.p_in_cnt` | 入力件数 | `NUMBER` | `RUN`: `DWH_LOAN_MONTH_END` の対象月の件数。`PRC_RPT_SELF_ASSESS`・`PRC_RPT_PROVISION`: `MRT_PROVISION_BASE_M` の対象月の件数。`PRC_RPT_LARGE_EXPOSURE`: `MRT_LARGE_EXPOSURE_M` の対象月の件数（報告基準で絞る前）。`PRC_RPT_INDUSTRY_LOAN`: `MRT_INDUSTRY_EXPOSURE_M` の対象月の件数（法人個人別の行数） | 編集 | `COUNT(*)` | 確定の後 | `plsql/pkg_rpt_risk_loan.sql:169-172`、`plsql/prc_rpt_self_assess.sql:35-38`、`plsql/prc_rpt_large_exposure.sql:48-51`、`plsql/prc_rpt_industry_loan.sql:40-43`、`plsql/prc_rpt_provision.sql:39-42` |
| 5 | `END_RUN.p_out_cnt` | 出力件数 | `NUMBER` | 登録の `SQL%ROWCOUNT` | 編集 | 登録した行数をそのまま | 確定の後 | `plsql/pkg_rpt_risk_loan.sql:147`、`plsql/prc_rpt_self_assess.sql:74`、`plsql/prc_rpt_large_exposure.sql:88`、`plsql/prc_rpt_industry_loan.sql:82`、`plsql/prc_rpt_provision.sql:95` |
| 6 | `FAIL_RUN.p_run_id` | 実行ID | `NUMBER` | `START_RUN` の戻り値（`START_RUN` より前で止まったときは NULL） | システム値 | そのまま | 例外のとき | `plsql/pkg_rpt_risk_loan.sql:189` ほか 4 本の例外部 |
| 7 | `FAIL_RUN.p_message` | メッセージ | `VARCHAR2` | `SQLERRM` | システム値 | そのまま（`FAIL_RUN` が 1,000 文字で切って `MESSAGE` に入れる。`plsql/pkg_ctl_common.sql:179`） | 例外のとき | 同上 |

### 2.7 警告（戻り値以外の外への受け渡し、`PKG_CTL_COMMON.LOG_ERROR` に渡す値）

- **対象の行**: 次の 3 つの場合に 1 回ずつ。`LOG_ERROR` が `CTL_ERROR_LOG` に 1 行登録し、`DIR_CDWH_LOG`（`/cdwh/log`）の `cdwh_<処理日>.log` に 1 行追記する（`plsql/pkg_ctl_common.sql:219-225,234-243`）。ログファイルの行の形は `PKG_CTL_COMMON` の設計書で扱う。

  | 警告 | 出すプログラム | 出す条件 | 根拠 |
  |---|---|---|---|
  | `RPT0101` | `PKG_RPT_RISK_LOAN.check_rating` | 当月の債務者区分が無い顧客が 1 人以上 | `plsql/pkg_rpt_risk_loan.sql:77-82` |
  | `RPT0201` | `PRC_RPT_SELF_ASSESS` | 対象月の引当基礎集計が 0 件 | `plsql/prc_rpt_self_assess.sql:42-46` |
  | `RPT0301` | `PRC_RPT_LARGE_EXPOSURE` | 報告に載せたグループのうち行内上限以上が 1 件以上 | `plsql/prc_rpt_large_exposure.sql:98-103` |

- **並び順**: 無し。
- **レイアウト**: 無し（引数）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `p_run_id` | 実行ID | `NUMBER` | `START_RUN` の戻り値 | システム値 | そのまま | 3 つとも | `plsql/pkg_rpt_risk_loan.sql:78`、`plsql/prc_rpt_self_assess.sql:43`、`plsql/prc_rpt_large_exposure.sql:99` |
| 2 | `p_severity` | 重要度【推測】 | `VARCHAR2` | 定数 `'W'` | 固定値 | そのまま | 3 つとも | 同上 |
| 3 | `p_err_code` | エラーコード【推測】 | `VARCHAR2` | 定数 `'RPT0101'`・`'RPT0201'`・`'RPT0301'` | 固定値 | そのまま | 警告ごと | 同上 |
| 4 | `p_err_msg` | エラーメッセージ【推測】 | `VARCHAR2` | `RPT0101`: 前月の区分を使った先の数、正常として扱った先の数（3.3）。`RPT0201`: 固定の文 `'対象月の引当基礎集計がありません'`。`RPT0301`: 行内上限の値（`CTL_PARAM` の値を `TO_NUMBER` したもの）とグループ数 | `RPT0101`・`RPT0301` は編集、`RPT0201` は固定値 | `RPT0101`: `'当月の債務者区分が無い先があります（前月の区分を使用 ' ‖ 件数 ‖ ' 先、正常として扱った先 ' ‖ 件数 ‖ ' 先）'`。`RPT0301`: `'行内上限（自己資本比 ' ‖ 上限 ‖ '%）を超えるグループがあります（' ‖ 件数 ‖ ' グループ）'`。数値は暗黙に文字へ変換（`30-detail-design.md` の 4. の「暗黙の動作」） | 警告ごと | `plsql/pkg_rpt_risk_loan.sql:79-80`、`plsql/prc_rpt_self_assess.sql:44`、`plsql/prc_rpt_large_exposure.sql:100-101` |
| 5 | `p_key_info` | 対象キー【推測】 | `VARCHAR2` | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日）） | 編集 | `'BASE_MONTH=' ‖ TO_CHAR(対象月, 'YYYYMM')` | 3 つとも | `plsql/pkg_rpt_risk_loan.sql:81`、`plsql/prc_rpt_self_assess.sql:45`、`plsql/prc_rpt_large_exposure.sql:102` |

（表の「‖」は SQL の連結 `||` を表す。）引数の論理名は、`LOG_ERROR` の列（`CTL_ERROR_LOG` の `SEVERITY`・`ERR_CODE`・`ERR_MSG`・`KEY_INFO`）に入ることから付けた【推測】（`plsql/pkg_ctl_common.sql:219-225`）。

### 2.8 外へ出す例外（戻り値（例外）、5 本の入口）

- **対象の行**: 5 本の入口の例外部が、受けた例外を `RAISE` でそのまま出す（`plsql/pkg_rpt_risk_loan.sql:190`、`plsql/prc_rpt_self_assess.sql:84`、`plsql/prc_rpt_large_exposure.sql:113`、`plsql/prc_rpt_industry_loan.sql:92`、`plsql/prc_rpt_provision.sql:105`）。このまとまりが自分で作る例外は `PRC_RPT_PROVISION` の `-20501` だけ。
- **受け取る側**: `run_plsql.sh` の `sqlplus` が終了コード 8 で終わり（`shell/run_plsql.sh:65`）、エラーの文はログファイル `/cdwh/log/<プログラムID>_YYYYMMDD_HHMMSS.log` に入る（`shell/run_plsql.sh:59,63`）。シェルはその中の最初の `ORA-nnnnn` の行を自分のログに出す（`shell/run_plsql.sh:89-90`）。
- **レイアウト**: `sqlplus` のエラー表示の形は【不明】（製品の表示の形。参考資料に無い）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | エラー番号 | エラー番号【推測】 | 数値 | 定数 `-20501` | 固定値 | そのまま | 月末日に有効な引当率が無い区分が 1 つ以上（`PRC_RPT_PROVISION`）。ほかの例外は受けた番号のまま | `plsql/prc_rpt_provision.sql:59` |
| 2 | メッセージ | メッセージ【推測】 | 文字列 | `LAST_DAY(CTL_PROC_DATE.PROC_MONTH)`、率の無い区分の数 | 編集 | `'月末日（' ‖ TO_CHAR(月末日, 'YYYY-MM-DD') ‖ '）に有効な引当率が無い債務者区分があります（' ‖ 区分の数 ‖ ' 区分）'` | 同上 | `plsql/prc_rpt_provision.sql:60-61` |

## 3. 書き出しに使われない入力

| 入力 | 使われ方 | 根拠 |
|---|---|---|
| `DWH_LOAN_MONTH_END.LOAN_NO`（貸出番号） | `loan_disc` で選ぶが、どの出力にも使わない | `plsql/pkg_rpt_risk_loan.sql:102` |
| `DWH_LOAN_MONTH_END.CUST_NO`（顧客番号） | 債務者区分（月次）との結合の条件と、警告の件数を数えるのにだけ使う | `plsql/pkg_rpt_risk_loan.sql:66,71,74,115,120` |
| `DWH_LOAN_MONTH_END.BASE_MONTH`（基準月（月初日）） | 対象月の絞り込みにだけ使う | `plsql/pkg_rpt_risk_loan.sql:68,123,172` |
| `DWH_OBLIGOR_RATING.CUST_NO`・`BASE_MONTH`・`OBLIGOR_CLASS` | 結合の条件と、区分の有無の判定（`IS NOT NULL`）にだけ使う。区分そのものは `MST_OBLIGOR_CLASS` の開示債権区分に置き換えて使う | `plsql/pkg_rpt_risk_loan.sql:69-75,108-122` |
| `DWH_OBLIGOR_RATING.DELINQ_3M_FLG`・`RESTRUCT_FLG` ほかの列 | 読まない（同じ名前のフラグは貸出月末残高の側を使う） | `plsql/pkg_rpt_risk_loan.sql:100-123` |
| `MST_OBLIGOR_CLASS.OBLIGOR_CLASS` | 結合の条件にだけ使う | `plsql/pkg_rpt_risk_loan.sql:117,122` |
| `MRT_PROVISION_BASE_M.CUST_NO` | 読まない（行数で先数を数える） | `plsql/prc_rpt_self_assess.sql:62` |
| `MRT_PROVISION_BASE_M.PROVISION_RATE`（適用引当率） | 読まない。`RPT_PROVISION_M.PROVISION_RATE` はマスタから取る | `plsql/prc_rpt_provision.sql:79,85-91` |
| `MRT_PROVISION_BASE_M.SECURED_AMT`（保全額（円）） | `PRC_RPT_PROVISION` では読まない（`PRC_RPT_SELF_ASSESS` は使う） | `plsql/prc_rpt_provision.sql:85-91` |
| `MRT_LARGE_EXPOSURE_M.LOAN_BAL`・`GUARANTEE_BAL` | 読まない | `plsql/prc_rpt_large_exposure.sql:66-87` |
| `MRT_LARGE_EXPOSURE_M.CAPITAL_RATIO` | 出力に移送するほか、報告に載せる条件、超過フラグ、超過グループの数に使う | `plsql/prc_rpt_large_exposure.sql:71-72,87,96-97` |
| `CTL_PARAM`（`LARGE_EXP_REPORT_PCT`） | 報告に載せる条件にだけ使う | `plsql/prc_rpt_large_exposure.sql:44,87,96` |
| `DWH_CREDIT_GROUP.EFF_FROM`・`EFF_TO` | 月末日に有効な行の絞り込みにだけ使う | `plsql/prc_rpt_large_exposure.sql:82` |
| `MRT_INDUSTRY_EXPOSURE_M.CORP_INDIV_KBN`・`LOAN_CNT` | 読まない（法人個人区分は合計で消える） | `plsql/prc_rpt_industry_loan.sql:69-74` |
| `MST_INDUSTRY.INDUSTRY_CD` ほか | `REPORT_INDUSTRY_CD` と `REPORT_INDUSTRY_NAME` だけを読む | `plsql/prc_rpt_industry_loan.sql:76-79` |
| `MST_PROVISION_RATE.APPLY_FROM`・`APPLY_TO` | 月末日に有効な行の絞り込みと、率の有無の確認にだけ使う | `plsql/prc_rpt_provision.sql:57,94` |
| `MST_PROVISION_RATE.RATE_BASIS`（算定基礎（1:未保全額 2:債権額）） | 読まない | `plsql/prc_rpt_provision.sql:53-57,92-94` |

## 4. サンプルデータで確かめたこと

無し（テーブルのデータは渡されていない。`input/CDWH/data/` は HULFT の管理情報のパラメーターファイルだけで、このまとまりが読み書きする表やファイルのデータではない）。

### 4.1 検算

無し。

### 4.2 データで分かったこと

無し。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 14「当局向け報告」） |
