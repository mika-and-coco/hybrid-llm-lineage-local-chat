# RPT_MGMT_MONTHLY データフロー

> 対象: `PRC_RPT_MGMT_MONTHLY`。`plsql/prc_rpt_mgmt_monthly.sql`。根拠は「ファイル名:行番号」。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> 関連: 手順は `30-detail-design.md`、サブシステム全体のつながりは `overall/30-dataflow.md`。

## 1. このパッケージのデータの流れ

```mermaid
flowchart LR
  ARG([p_job_id<br/>ジョブID])
  CPD[(CTL_PROC_DATE<br/>処理日付管理)]
  MRI[(MST_REPORT_ITEM<br/>報告項目マスタ)]
  LP[(MRT_LOAN_PORTFOLIO_M<br/>貸出ポートフォリオ月次)]
  DS[(MRT_DELINQ_SUMMARY_M<br/>延滞集計月次)]
  BK[(MRT_BRANCH_KPI_M<br/>店別KPI月次)]
  RL[(RPT_RISK_LOAN_M<br/>リスク管理債権（当局向け）)]
  OLD[(RPT_MGMT_MONTHLY<br/>前月・前年同月の行)]
  P[PRC_RPT_MGMT_MONTHLY<br/>経営会議月報作成]
  OUT[(RPT_MGMT_MONTHLY<br/>経営会議月報)]
  CTL[PKG_CTL_COMMON<br/>実行管理共通]
  ARG --> P
  CPD -->|GET_PROC_DATE / GET_PROC_MONTH| P
  MRI --> P
  LP --> P
  DS --> P
  BK --> P
  RL --> P
  OLD --> P
  P -->|DELETE・INSERT| OUT
  P -->|START_RUN / END_RUN / FAIL_RUN / LOG_ERROR| CTL
```

### 1.1 受け取るもの

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / 定数 / システムの値） | 使うサブプログラム | 用意する側 |
|---|---|---|---|---|
| `p_job_id` | ジョブID | 引数 | `PRC_RPT_MGMT_MONTHLY` | `run_plsql.sh` が環境変数 `JOB_ID`（ジョブ `M05_010` の `env=`）から渡す（`shell/run_plsql.sh:33,49`、`jobnet/CDWH_MONTH_RPT.txt:257`） |
| `CTL_PROC_DATE.PROC_DATE` | 処理日 | テーブル（`PKG_CTL_COMMON.GET_PROC_DATE` の戻り値） | 同 | `PRC_SET_PROC_DATE`（処理日付更新） |
| `CTL_PROC_DATE.PROC_MONTH` | 月次処理の対象月（月初日） | テーブル（`PKG_CTL_COMMON.GET_PROC_MONTH` の戻り値） | 同 | `PRC_SET_PROC_DATE`（月末営業日に進める。`plsql/prc_set_proc_date.sql:84-86`） |
| `MST_REPORT_ITEM` | 報告項目マスタ | テーブル | 同 | 導入用の `00_param.sql`（初期値）。本番での保守は【不明】 |
| `MRT_LOAN_PORTFOLIO_M` | 貸出ポートフォリオ月次 | テーブル | 同 | `PRC_MRT_LOAN_PORTFOLIO_M`（ジョブ `M03_020`、`CDWH_MONTH_END`） |
| `MRT_DELINQ_SUMMARY_M` | 延滞集計月次 | テーブル | 同 | `PRC_MRT_DELINQ_SUMMARY_M`（ジョブ `M03_010`、`CDWH_MONTH_END`） |
| `MRT_BRANCH_KPI_M` | 店別KPI月次 | テーブル | 同 | `PRC_MRT_BRANCH_KPI`（ジョブ `M03_050`、`CDWH_MONTH_END`） |
| `RPT_RISK_LOAN_M` | リスク管理債権（当局向け） | テーブル | 同 | `PKG_RPT_RISK_LOAN`（ジョブ `M04_010`、先行の `JN_M04_RPT_REG`） |
| `RPT_MGMT_MONTHLY`（前月・前年同月の行） | 経営会議月報 | テーブル | 同 | このプロシージャ自身（前の月の実行） |
| `c_program_id`（`'PRC_RPT_MGMT_MONTHLY'`） | プログラムID【推測】 | 定数 | 同 | — |
| `c_report_id`（`'MGMT01'`） | 報告ID【推測】 | 定数 | 同 | — |
| `START_RUN` の戻り値 | 実行ID | システムの値（シーケンス `SEQ_CTL_RUN_ID`。`plsql/pkg_ctl_common.sql:125`） | 同 | `PKG_CTL_COMMON` |
| `SYSTIMESTAMP` | — | システムの値 | 同 | — |

### 1.2 書き出すもの

| # | 名前 | 論理名 | 種類 | 操作（登録 / 更新 / 削除 / ファイル出力 / 戻り値） | サブプログラム | 項目数 | 受け取る側 |
|---:|---|---|---|---|---|---:|---|
| 1 | `RPT_MGMT_MONTHLY` | 経営会議月報 | テーブル | 削除（対象月の行）・登録 | `PRC_RPT_MGMT_MONTHLY` | 10 | `PKG_FILE_EXPORT`（ファイル書き出し）の `RUN('M05_020', 'MONTHLY_MGMT')` が対象月の行を読み、`mgmt_monthly_<対象月>.csv` に書く（`plsql/pkg_file_export.sql:280-284,352-356`）。翌月・翌年のこのプロシージャが前月・前年同月の値として読む。帳票ロールに参照権限（`ddl/08_grant.sql:37`） |
| 2 | `PKG_CTL_COMMON` の 4 つのサブプログラムに渡す値（`CTL_JOB_RUN`（実行管理）、`CTL_ERROR_LOG`（エラーログ）、`DIR_CDWH_LOG` の `cdwh_<処理日>.log` に入る） | — | 呼び出しの引数（運用向けの出力） | 戻り値（呼び出し先が登録・更新・ファイル出力） | `PRC_RPT_MGMT_MONTHLY` | 12 | `day_end.sh` など、`CTL_JOB_RUN` を読む側（`PKG_CTL_COMMON` の設計書を参照） |

`DBMS_OUTPUT.PUT_LINE` はこのプロシージャには無い（呼び先の `PKG_CTL_COMMON` が失敗のときに使う）。

## 2. 書き出すものごとの移送と編集

### 2.1 RPT_MGMT_MONTHLY（削除・登録、PRC_RPT_MGMT_MONTHLY、`plsql/prc_rpt_mgmt_monthly.sql:96-129`）

- **対象の行**: 先に `BASE_MONTH = 対象月` の行を全部消す（`:96-97`）。その後、`MST_REPORT_ITEM` の `REPORT_ID = 'MGMT01'` の 1 行につき 1 行を登録する（`:122,129`）。初期値では 5 行（`plsql/00_param.sql:143-147`。本番の行数は【不明】）。
- **並び順**: 指定なし。受け取る側の `PKG_FILE_EXPORT` は `ORDER BY ITEM_CD` で読み直す（`plsql/pkg_file_export.sql:284`）ので、この登録の順には頼っていない【事実】。
- **レイアウト**: テーブルなので該当しない。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` `NOT NULL` | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））（`GET_PROC_MONTH` → `v_month`） | 移送 | そのまま入れる | 全行 | `plsql/prc_rpt_mgmt_monthly.sql:48,106`、`ddl/06_rpt.sql:218` |
| 2 | `ITEM_CD` | 項目コード | `VARCHAR2(20)` `NOT NULL` | `MST_REPORT_ITEM.ITEM_CD`（項目コード） | 移送 | そのまま入れる | 全行 | `:107`、`ddl/06_rpt.sql:219`、`ddl/01_mst.sql:160` |
| 3 | `ITEM_NAME` | 項目名 | `VARCHAR2(200)` `NOT NULL` | `MST_REPORT_ITEM.ITEM_NAME`（項目名） | 移送 | そのまま入れる（実行のときのマスタの名前） | 全行 | `:108`、`ddl/06_rpt.sql:220`、`ddl/01_mst.sql:161` |
| 4 | `CURR_VALUE` | 当月値 | `NUMBER(18,4)` | `ITEM_CD = 'LOAN_BAL_TOTAL'`: `MRT_LOAN_PORTFOLIO_M.PRINCIPAL_BAL`（元金残高（円）） | 編集 | 1. `BASE_MONTH = 対象月` の行を合計する（`SUM`）。2. 行が無ければ NULL。丸め無し（円） | `ITEM_CD = 'LOAN_BAL_TOTAL'` | `:59,62-64,110` |
| 4 | 同 | 同 | 同 | `ITEM_CD = 'NEW_LOAN_AMT'`: `MRT_LOAN_PORTFOLIO_M.NEW_LOAN_AMT`（当月新規実行額（円）） | 編集 | 1. `BASE_MONTH = 対象月` の行を合計する。2. 行が無ければ NULL。丸め無し（円） | `ITEM_CD = 'NEW_LOAN_AMT'` | `:60,62-64,111` |
| 4 | 同 | 同 | 同 | `ITEM_CD = 'DELINQ_RATE'`: `MRT_DELINQ_SUMMARY_M.LOAN_CNT`（件数）と `MRT_LOAN_PORTFOLIO_M.LOAN_CNT`（件数） | 編集 | `30-detail-design.md` の 3.1「業務の規則」の表 1・計算 1 のとおり: 1. 貸出ポートフォリオ月次の対象月の件数を合計（分母）。2. 延滞集計月次の対象月の件数を合計し、NULL なら 0（分子）。3. 分母が NULL か 0 なら NULL。4. それ以外は 分子 ÷ 分母 × 100 を小数点以下 4 桁で四捨五入 | `ITEM_CD = 'DELINQ_RATE'` | `:61,67-77,112` |
| 4 | 同 | 同 | 同 | `ITEM_CD = 'DEPOSIT_BAL_TOTAL'`: `MRT_BRANCH_KPI_M.DEPOSIT_BAL`（預金残高（円）） | 編集 | 1. `BASE_MONTH = 対象月` の行を合計する。2. 行が無ければ NULL。丸め無し（円） | `ITEM_CD = 'DEPOSIT_BAL_TOTAL'` | `:80-83,113` |
| 4 | 同 | 同 | 同 | `ITEM_CD = 'DISCLOSURE_RATIO'`: `RPT_RISK_LOAN_M` の `BANKRUPT_ETC_AMT`（破産更生債権及びこれらに準ずる債権（円））、`DOUBTFUL_AMT`（危険債権（円））、`DELINQ_3M_AMT`（三月以上延滞債権（円））、`RESTRUCT_AMT`（貸出条件緩和債権（円））、`TOTAL_AMT`（合計（円）） | 編集 | `30-detail-design.md` の 3.1 の計算 2 のとおり: 1. `BASE_MONTH = 対象月` かつ `CORP_INDIV_KBN = '0'` の行を選ぶ。2. 4 列を足す。3. `TOTAL_AMT` が 0 なら NULL。4. 2 ÷ 3 × 100 を小数点以下 4 桁で四捨五入。5. `MAX` を取る（0 行なら NULL） | `ITEM_CD = 'DISCLOSURE_RATIO'` | `:87-92,114` |
| 4 | 同 | 同 | 同 | 無し | 値なし | 上の 5 つ以外の項目コードは `CASE` に `ELSE` が無いので NULL が入る | 上の 5 つ以外の `ITEM_CD` | `:109-115` |
| 5 | `PREV_VALUE` | 前月値 | `NUMBER(18,4)` | `RPT_MGMT_MONTHLY.CURR_VALUE`（当月値）（`BASE_MONTH = ADD_MONTHS(対象月, -1)`、同じ `ITEM_CD` の行） | 移送 | 前月の行の当月値をそのまま写す。前月の行が無ければ NULL（外部結合） | 全行 | `:116,123-125` |
| 6 | `YOY_VALUE` | 前年同月値 | `NUMBER(18,4)` | `RPT_MGMT_MONTHLY.CURR_VALUE`（当月値）（`BASE_MONTH = ADD_MONTHS(対象月, -12)`、同じ `ITEM_CD` の行） | 移送 | 前年同月の行の当月値をそのまま写す。行が無ければ NULL（外部結合） | 全行 | `:117,126-128` |
| 7 | `INS_PROC_DATE` | 登録処理日 | `DATE` `NOT NULL` | `CTL_PROC_DATE.PROC_DATE`（処理日）（`GET_PROC_DATE` → `v_proc_date`） | 移送 | そのまま入れる | 全行 | `:47,118`、`ddl/06_rpt.sql:224` |
| 8 | `UPD_PROC_DATE` | 更新処理日 | `DATE` `NOT NULL` | 同上 | 移送 | そのまま入れる（登録のときも登録処理日と同じ値） | 全行 | `:47,119`、`ddl/06_rpt.sql:225` |
| 9 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` `NOT NULL` | `PKG_CTL_COMMON.START_RUN` の戻り値（シーケンス `SEQ_CTL_RUN_ID` の値。失敗なら NULL） | システム値 | そのまま入れる。NULL だと `NOT NULL` 違反でエラー（`30-detail-design.md` の 5. の #1） | 全行 | `:46,120`、`plsql/pkg_ctl_common.sql:125,140`、`ddl/06_rpt.sql:226` |
| 10 | `UPD_TS` | 更新日時 | `TIMESTAMP` `NOT NULL` | `SYSTIMESTAMP` | システム値 | そのまま入れる | 全行 | `:121`、`ddl/06_rpt.sql:227` |

DDL の列（`ddl/06_rpt.sql:218-227`、10 列）と `INSERT` の列（`:103-105`、10 個）、`SELECT` の値（`:106-121`、10 個）を 1 つずつ対にして照らした。漏れは無く、順も合っている【事実】。既定値の列は無い。

`CURR_VALUE` の 4 行は同じ項目で、項目コードによって移送元が変わるため、条件ごとに行を分けた。項目の数は 10 である。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 対象月の既存の行を全部消す | `BASE_MONTH = 対象月` | `:96-97` |
| 2 | 貸出ポートフォリオ月次の対象月の行（店・商品・法人個人区分ごと）が、全体で 1 つの値にまとまる | `BASE_MONTH = 対象月`、`SUM` | `:59-64` |
| 3 | 延滞集計月次の対象月の行（店・商品・延滞区分ごと）が、1 つの値にまとまる | `BASE_MONTH = 対象月`、`SUM` | `:67-70` |
| 4 | 店別KPI月次の対象月の行（店ごと）が、1 つの値にまとまる | `BASE_MONTH = 対象月`、`SUM` | `:80-83` |
| 5 | リスク管理債権の対象月の行のうち、合計行（法人個人区分 `'0'`）だけを使う（法人・個人の行は外す） | `BASE_MONTH = 対象月`、`CORP_INDIV_KBN = '0'` | `:91-92` |
| 6 | 報告項目マスタの行を `MGMT01` に絞る。1 項目 1 行になる | `REPORT_ID = 'MGMT01'` | `:122,129` |
| 7 | 前月・前年同月の行を外部結合でつなぐ。主キーが `(BASE_MONTH, ITEM_CD)` なので行は増えない（マスタの `ITEM_CD` が重なると、段 6 の時点で同じ `ITEM_CD` の行が 2 行になり、登録で主キー違反） | `ITEM_CD`、`ADD_MONTHS(対象月, -1)`・`-12` | `:123-128`、`ddl/06_rpt.sql:228` |

### 2.2 PKG_CTL_COMMON に渡す値（戻り値、PRC_RPT_MGMT_MONTHLY、`plsql/prc_rpt_mgmt_monthly.sql:46,135-137,143,147`）

- **対象の行**: `START_RUN` は毎回 1 回、`END_RUN` は正常のとき 1 回、`FAIL_RUN` は例外のとき 1 回、`LOG_ERROR` は警告の条件（`30-detail-design.md` の 3.1 の表 3）に当たるとき 1 回。
- **並び順**: 該当しない。
- **レイアウト**: 呼び出しの引数なので該当しない。テーブルとファイルのどの列に入るかは `PKG_CTL_COMMON` の設計書による（`CTL_JOB_RUN` への登録・更新は `plsql/pkg_ctl_common.sql:126-132,153-158,176-180`、`CTL_ERROR_LOG` とログファイルは `plsql/pkg_ctl_common.sql:219-243`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `START_RUN` の `p_program_id` | プログラムID | `VARCHAR2` | 定数 `c_program_id` = `'PRC_RPT_MGMT_MONTHLY'` | 固定値 | そのまま渡す | 毎回 | `:28,46` |
| 2 | `START_RUN` の `p_job_id` | ジョブID | `VARCHAR2` | 引数 `p_job_id` | 移送 | そのまま渡す | 毎回 | `:25,46` |
| 3 | `END_RUN` の `p_run_id` | 実行ID | `NUMBER` | `START_RUN` の戻り値 | システム値 | そのまま渡す | 正常のとき | `:46,143` |
| 4 | `END_RUN` の `p_in_cnt` | 入力件数 | `NUMBER` | `MST_REPORT_ITEM` の `REPORT_ID = 'MGMT01'` の行数 | 編集 | `COUNT(*)` で数える | 正常のとき | `:51-54,143` |
| 5 | `END_RUN` の `p_out_cnt` | 出力件数 | `NUMBER` | 手順 10 の `INSERT` の行数 | システム値 | `SQL%ROWCOUNT` をそのまま渡す | 正常のとき | `:130,143` |
| 6 | `FAIL_RUN` の `p_run_id` | 実行ID | `NUMBER` | `START_RUN` の戻り値（失敗なら NULL） | システム値 | そのまま渡す | 例外のとき | `:147` |
| 7 | `FAIL_RUN` の `p_message` | メッセージ | `VARCHAR2` | `SQLERRM` | システム値 | そのまま渡す | 例外のとき | `:147` |
| 8 | `LOG_ERROR` の `p_run_id` | 実行ID | `NUMBER` | `START_RUN` の戻り値 | システム値 | そのまま渡す | 警告のとき | `:135` |
| 9 | `LOG_ERROR` の `p_severity` | 重要度（I:情報 W:警告 E:エラー） | `VARCHAR2` | `'W'` | 固定値 | そのまま渡す | 警告のとき | `:135` |
| 10 | `LOG_ERROR` の `p_err_code` | エラーコード | `VARCHAR2` | `'RPT0801'` | 固定値 | そのまま渡す | 警告のとき | `:135` |
| 11 | `LOG_ERROR` の `p_err_msg` | エラーメッセージ | `VARCHAR2` | `'当月値が求められない項目があります（前段の月次集計・リスク管理債権を確認してください）'` | 固定値 | そのまま渡す | 警告のとき | `:136` |
| 12 | `LOG_ERROR` の `p_key_info` | 対象キー | `VARCHAR2` | `CTL_PROC_DATE.PROC_MONTH`（`v_month`） | 編集 | `'BASE_MONTH='` と `TO_CHAR(対象月, 'YYYYMM')` をつなぐ | 警告のとき | `:137` |

引数の論理名は、渡す先の列（`CTL_JOB_RUN`・`CTL_ERROR_LOG`）の論理名をもとにした（`ddl/02_ctl.sql:42-51,110-117`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 報告項目マスタの `MGMT01` の行数が 1 つの件数にまとまる | `REPORT_ID = 'MGMT01'`、`COUNT(*)` | `:51-54` |

## 3. 書き出しに使われない入力

- `MRT_LOAN_PORTFOLIO_M` の `BRANCH_CD`・`PRODUCT_CD`・`CORP_INDIV_KBN`・`AVG_RATE` ほか、合計した 3 列以外は使わない。`BASE_MONTH` は条件にだけ使う（`:64`）。
- `MRT_DELINQ_SUMMARY_M` は `LOAN_CNT` だけを使う。`BASE_MONTH` は条件にだけ使う（`:70`）。`PRINCIPAL_BAL`・`NEW_DELINQ_CNT`・`CURED_CNT` などは使わない。
- `MRT_BRANCH_KPI_M` は `DEPOSIT_BAL` だけを使う。`BASE_MONTH` は条件にだけ使う（`:83`）。同じ表の `LOAN_BAL`・`DELINQ_CNT`・`DELINQ_RATE`・`NEW_LOAN_AMT` は使わない。
- `RPT_RISK_LOAN_M` の `NORMAL_AMT` は使わない。`BASE_MONTH`・`CORP_INDIV_KBN` は条件にだけ使う（`:91-92`）。
- `MST_REPORT_ITEM` の `REPORT_ID` は条件にだけ使う（`:54,129`）。`ITEM_NO`・`ITEM_FORMAT`・`UNIT_KBN`・`UPD_TS` は使わない。
- `RPT_MGMT_MONTHLY`（前月・前年同月の行）は `CURR_VALUE` だけを使い、`BASE_MONTH`・`ITEM_CD` は結合の条件にだけ使う（`:123-128`）。

## 4. サンプルデータで確かめたこと

無し（テーブルのデータが渡されていない。`01-inventory.md` の 7.「サンプルデータ」）。

### 4.1 検算

無し。

### 4.2 データで分かったこと

無し。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 新規作成 |
