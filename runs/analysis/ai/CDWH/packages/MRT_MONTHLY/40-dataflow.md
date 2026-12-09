# MRT_MONTHLY データフロー

> 対象: `plsql/prc_mrt_delinq_summary_m.sql`、`plsql/prc_mrt_loan_portfolio_m.sql`、`plsql/prc_mrt_industry_exposure.sql`、`plsql/prc_mrt_large_exposure.sql`、`plsql/prc_mrt_branch_kpi.sql`（単独プロシージャ 5 本）。実行の記録は、5 本が呼ぶ `plsql/pkg_ctl_common.sql` の行も引く。根拠は「ファイル名:行番号」（`input/CDWH/` からの相対パス）。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> 関連: 手順は `30-detail-design.md`、サブシステム全体のつながりは `overall/30-dataflow.md`。

## 1. このパッケージのデータの流れ

```mermaid
flowchart LR
  ME[(DWH_LOAN_MONTH_END<br/>貸出月末残高)]
  DH[(DWH_DELINQ_HISTORY<br/>延滞履歴)]
  LC[(DWH_LOAN_CONTRACT<br/>貸出契約)]
  MI[(MST_INDUSTRY<br/>業種コードマスタ)]
  CA[(DWH_COLLATERAL_ALLOC<br/>保全配分（月次）)]
  CG[(DWH_CREDIT_GROUP<br/>与信グループ（履歴）)]
  DB[(DWH_DEPOSIT_BALANCE<br/>預金残高日次)]
  CP[(CTL_PARAM<br/>パラメータ)]
  PD[(CTL_PROC_DATE<br/>処理日付管理)]
  JOB([p_job_id<br/>ジョブID【推測】])

  P1[PRC_MRT_DELINQ_SUMMARY_M<br/>延滞集計（月次）]
  P2[PRC_MRT_LOAN_PORTFOLIO_M<br/>貸出ポートフォリオ集計]
  P3[PRC_MRT_INDUSTRY_EXPOSURE<br/>業種別与信集計]
  P4[PRC_MRT_LARGE_EXPOSURE<br/>大口与信集計]
  P5[PRC_MRT_BRANCH_KPI<br/>店別KPI集計]

  O1[(MRT_DELINQ_SUMMARY_M<br/>延滞集計月次)]
  O2[(MRT_LOAN_PORTFOLIO_M<br/>貸出ポートフォリオ月次)]
  O3[(MRT_INDUSTRY_EXPOSURE_M<br/>業種別与信月次)]
  O4[(MRT_LARGE_EXPOSURE_M<br/>大口与信月次)]
  O5[(MRT_BRANCH_KPI_M<br/>店別KPI月次)]
  RUN[(CTL_JOB_RUN<br/>実行管理)]
  ERR[(CTL_ERROR_LOG<br/>エラーログ)]
  LOG[/cdwh_処理日.log/]

  ME --> P1 & P2 & P3 & P4 & P5
  DH --> P1
  LC --> P1 & P2 & P5
  MI --> P3
  CA --> P4
  CG --> P4
  CP --> P4
  DB --> P5
  PD --> P1 & P2 & P3 & P4 & P5
  JOB --> P1 & P2 & P3 & P4 & P5
  P1 --> O1
  P2 --> O2
  P3 --> O3
  P4 --> O4
  P5 --> O5
  P1 & P2 & P3 & P4 & P5 -.PKG_CTL_COMMON 経由.-> RUN
  P1 & P2 & P3 & P4 & P5 -.異常のとき.-> ERR & LOG
```

### 1.1 受け取るもの

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / 定数 / システムの値） | 使うサブプログラム | 用意する側 |
|---|---|---|---|---|
| `p_job_id` | ジョブID【推測】 | 引数 | 5 本とも | `run_plsql.sh` が環境変数 `JOB_ID`（ジョブの `env=JOB_ID=M03_0x0`）を渡す（`shell/run_plsql.sh:33,49`、`jobnet/CDWH_MONTH_END.txt:65,78,91,104,117`） |
| `CTL_PROC_DATE` | 処理日付管理 | テーブル（`PKG_CTL_COMMON.GET_PROC_DATE`・`GET_PROC_MONTH` で読む） | 5 本とも | `PRC_SET_PROC_DATE`（処理日付更新）（ジョブ `D01_010`） |
| `DWH_LOAN_MONTH_END` | 貸出月末残高 | テーブル（月のパーティション） | 5 本とも | `PRC_LOAN_MONTH_END`（貸出月末残高確定）（ジョブ `M01_010`） |
| `DWH_DELINQ_HISTORY` | 延滞履歴 | テーブル | `PRC_MRT_DELINQ_SUMMARY_M` | `PRC_DELINQ_HISTORY`（延滞履歴更新）（ジョブ `D08_020`） |
| `DWH_LOAN_CONTRACT` | 貸出契約 | テーブル | `PRC_MRT_DELINQ_SUMMARY_M`、`PRC_MRT_LOAN_PORTFOLIO_M`、`PRC_MRT_BRANCH_KPI` | `PKG_DWH_LOAN_CONTRACT`（貸出契約統合）（ジョブ `D06_010`） |
| `MST_INDUSTRY` | 業種コードマスタ | テーブル | `PRC_MRT_INDUSTRY_EXPOSURE` | 入力に作る処理が無い（渡されていない） |
| `DWH_COLLATERAL_ALLOC` | 保全配分（月次） | テーブル（月のパーティション） | `PRC_MRT_LARGE_EXPOSURE` | `PRC_COLLATERAL_ALLOC`（保全配分）（ジョブ `M01_020`） |
| `DWH_CREDIT_GROUP` | 与信グループ（履歴） | テーブル | `PRC_MRT_LARGE_EXPOSURE` | `PRC_DWH_CREDIT_GROUP`（与信グループ統合）（ジョブ `D05_030`） |
| `CTL_PARAM`（`REPORT`／`CAPITAL_AMT`） | パラメータ | テーブル（`PKG_CTL_COMMON.GET_PARAM` で読む） | `PRC_MRT_LARGE_EXPOSURE` | 初期値は `00_param.sql`（`plsql/00_param.sql:21`）。運用ロールが更新できる（`ddl/08_grant.sql:44`） |
| `DWH_DEPOSIT_BALANCE` | 預金残高日次 | テーブル（日のパーティション） | `PRC_MRT_BRANCH_KPI` | `PRC_DWH_DEPOSIT_BALANCE`（預金残高日次反映）（ジョブ `D07_010`） |
| `c_program_id` | プログラムID【推測】 | 定数 | 5 本とも | 各ソースの宣言 |
| `c_other_ind_cd` | その他の報告用業種区分【推測】 | 定数 `'999'` | `PRC_MRT_INDUSTRY_EXPOSURE` | `plsql/prc_mrt_industry_exposure.sql:19` |
| `SYSTIMESTAMP` | — | システムの値 | 5 本とも | Oracle |
| `START_RUN` の戻り値 | 実行ID | システムの値（シーケンス `SEQ_CTL_RUN_ID` の値。`plsql/pkg_ctl_common.sql:125`） | 5 本とも | `PKG_CTL_COMMON` |

用意する側は `01-inventory.md` の 6. による。

### 1.2 書き出すもの

| # | 名前 | 論理名 | 種類 | 操作（登録 / 更新 / 削除 / ファイル出力 / 戻り値） | サブプログラム | 項目数 | 受け取る側 |
|---:|---|---|---|---|---|---:|---|
| 1 | `MRT_DELINQ_SUMMARY_M` | 延滞集計月次 | テーブル | 削除（対象月）・登録 | `PRC_MRT_DELINQ_SUMMARY_M` | 12 | `PRC_RPT_MGMT_MONTHLY`（経営会議月報作成）、分析ロール（`ddl/08_grant.sql:19`） |
| 2 | `MRT_LOAN_PORTFOLIO_M` | 貸出ポートフォリオ月次 | テーブル | 削除（対象月）・登録 | `PRC_MRT_LOAN_PORTFOLIO_M` | 12 | `PRC_RPT_MGMT_MONTHLY`、分析ロール（`ddl/08_grant.sql:20`） |
| 3 | `MRT_INDUSTRY_EXPOSURE_M` | 業種別与信月次 | テーブル | 削除（対象月）・登録 | `PRC_MRT_INDUSTRY_EXPOSURE` | 10 | `PRC_RPT_INDUSTRY_LOAN`（業種別貸出金作成（当局向け））、分析ロール（`ddl/08_grant.sql:22`） |
| 4 | `MRT_LARGE_EXPOSURE_M` | 大口与信月次 | テーブル | 削除（対象月）・登録 | `PRC_MRT_LARGE_EXPOSURE` | 11 | `PRC_RPT_LARGE_EXPOSURE`（大口信用供与等作成（当局向け））、分析ロール（`ddl/08_grant.sql:23`） |
| 5 | `MRT_BRANCH_KPI_M` | 店別KPI月次 | テーブル | 削除（対象月）・登録 | `PRC_MRT_BRANCH_KPI` | 12 | `PRC_RPT_MGMT_MONTHLY`、分析ロール（`ddl/08_grant.sql:24`） |
| 6 | `CTL_JOB_RUN` | 実行管理 | テーブル（運用向けの出力） | 登録・更新（`PKG_CTL_COMMON` 経由） | 5 本とも | 10 | `day_end.sh`、運用ロール（`01-inventory.md` の 6.） |
| 7 | `CTL_ERROR_LOG` | エラーログ | テーブル（運用向けの出力） | 登録（異常のときだけ。`FAIL_RUN` → `LOG_ERROR` 経由） | 5 本とも | 8 | 運用ロール（`ddl/08_grant.sql:40`） |
| 8 | `/cdwh/log/cdwh_<処理日>.log` | 【不明】（ログファイル） | ファイル（運用向けの出力） | ファイル出力（追記。異常のときだけ。`LOG_ERROR` 経由） | 5 本とも | 6 | 運用担当【推測】 |

受け取る側は `01-inventory.md` の 4.・6.・7. による。OUT 引数・戻り値は 5 本とも無い【事実】（引数は `p_job_id IN` だけ。各 `:3`）。

5 本は `DBMS_OUTPUT.PUT_LINE` を自分では呼ばない【事実】。`START_RUN`・`END_RUN`・`FAIL_RUN`・`LOG_ERROR` が自分の失敗を `DBMS_OUTPUT` に出し（`plsql/pkg_ctl_common.sql:139,163,192,230,249,254`）、`run_plsql.sh` がそれを `/cdwh/log/<プログラムID>_<日時>.log` に上書きで受ける（`shell/run_plsql.sh:59,63,66`。リダイレクトは `>`）。中身は `PKG_CTL_COMMON` の設計書で扱う。

## 2. 書き出すものごとの移送と編集

`v_base_month` は `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））、`v_proc_date` は `CTL_PROC_DATE.PROC_DATE`（処理日）、`v_run_id` は `START_RUN` の戻り値（`SEQ_CTL_RUN_ID` の値。`START_RUN` が失敗すると NULL）である（`30-detail-design.md` の 3.1 の手順 1〜3）。

### 2.1 MRT_DELINQ_SUMMARY_M（登録、PRC_MRT_DELINQ_SUMMARY_M、plsql/prc_mrt_delinq_summary_m.sql:47-109）

- **対象の行**: 月末に延滞している貸出（`DELINQ_CLASS <> '0'`）の店・商品・延滞区分の組と、当月に延滞が始まったか解消した貸出の店・商品・最大延滞区分の組を合わせた、1 組 1 行（`30-detail-design.md` の 3.2）。
- **並び順**: 指定なし。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日）） | 移送 | そのまま | — | `:29,48,93` |
| 2 | `BRANCH_CD` | 店番 | `VARCHAR2(4)` | `DWH_LOAN_MONTH_END.BRANCH_CD`（取扱店番）、無ければ `DWH_LOAN_CONTRACT.BRANCH_CD`（取扱店番） | 移送 | `COALESCE(月末の延滞の組の店番, 発生・解消の組の店番)` | 月末の延滞の組があればその値、無ければ発生・解消の組の値 | `:49,63,77,94` |
| 3 | `PRODUCT_CD` | 融資商品コード | `VARCHAR2(6)` | `DWH_LOAN_MONTH_END.PRODUCT_CD`（融資商品コード）、無ければ `DWH_LOAN_CONTRACT.PRODUCT_CD`（融資商品コード） | 移送 | `COALESCE` で 2 と同じ | 2 と同じ | `:50,64,78,95` |
| 4 | `DELINQ_CLASS` | 延滞区分 | `VARCHAR2(1)` | `DWH_LOAN_MONTH_END.DELINQ_CLASS`（延滞区分）、無ければ `DWH_DELINQ_HISTORY.MAX_DELINQ_CLASS`（最大延滞区分） | 移送 | `COALESCE` で 2 と同じ | 2 と同じ | `:51,65,79,96` |
| 5 | `LOAN_CNT` | 件数 | `NUMBER(9)` | `DWH_LOAN_MONTH_END` の行 | 編集 | 1. 対象月・`DELINQ_CLASS <> '0'` の行を、店・商品・延滞区分ごとに数える（`COUNT(*)`）。2. 組が無ければ 0（`NVL`） | — | `:52,66,69-73,97` |
| 6 | `PRINCIPAL_BAL` | 元金残高（円） | `NUMBER(15)` | `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`（元金残高（円）） | 編集 | 1. 5 と同じ行の合計（`SUM`）。2. 組が無ければ 0（`NVL`） | — | `:53,67,98` |
| 7 | `NEW_DELINQ_CNT` | 当月新規延滞件数 | `NUMBER(9)` | `DWH_DELINQ_HISTORY.DELINQ_START_DATE`（延滞開始日） | 編集 | 1. `DWH_DELINQ_HISTORY` と `DWH_LOAN_CONTRACT` を `LOAN_NO` で結合した行のうち、開始日か解消日が対象月の中にある行を、契約の店・商品と最大延滞区分ごとにまとめる。2. 開始日が `v_base_month` 以上 `ADD_MONTHS(v_base_month, 1)` 未満の行を数える（`SUM(CASE ... 1 ELSE 0)`）。3. 組が無ければ 0（`NVL`） | — | `:54,80-81,84-91,99` |
| 8 | `CURED_CNT` | 当月解消件数 | `NUMBER(9)` | `DWH_DELINQ_HISTORY.DELINQ_END_DATE`（延滞解消日（継続中は NULL）） | 編集 | 1. 7 の 1 と同じ行。2. 解消日が対象月の中にある行を数える。解消日が NULL の行は数えない。3. 組が無ければ 0（`NVL`） | — | `:55,82-83,100` |
| 9 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | — | `:28,56,101` |
| 10 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | — | `:28,57,102` |
| 11 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `START_RUN` の戻り値（`SEQ_CTL_RUN_ID.NEXTVAL`） | システム値 | そのまま。`START_RUN` が失敗すると NULL になり、`NOT NULL` の違反で登録が失敗する（`30-detail-design.md` の 3.1） | — | `:27,58,103`、`plsql/pkg_ctl_common.sql:125,140` |
| 12 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | そのまま | — | `:59,104` |

DDL の列（`ddl/05_mrt.sql:40-51`）12 と、`INSERT` の列（`:48-59`）12、値（`:93-104`）12 を 1 つずつ対にして照らし、漏れも順のずれも無かった。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| `month_end` | 減る（対象月以外、延滞なしを外す）→ まとまる（1 店・1 商品・1 延滞区分） | `BASE_MONTH = v_base_month`、`DELINQ_CLASS <> '0'` / `BRANCH_CD, PRODUCT_CD, DELINQ_CLASS` | `:68-73` |
| `movement` の結合 | 減る（契約が無い延滞履歴を外す。`LOAN_NO` は契約の主キーなので増えない） | `lc.LOAN_NO = h.LOAN_NO`（内部結合） | `:84-86`、`ddl/04_dwh.sql:132` |
| `movement` の絞り込み | 減る（開始日も解消日も対象月の外の行を外す）→ まとまる（1 店・1 商品・1 最大延滞区分） | `:87-88` の `OR` / `lc.BRANCH_CD, lc.PRODUCT_CD, h.MAX_DELINQ_CLASS` | `:87-91` |
| 完全外部結合 | 増える（片方にしかない組も 1 行にする） | 店・商品・区分の 3 つが等しい | `:105-109` |

### 2.2 MRT_LOAN_PORTFOLIO_M（登録、PRC_MRT_LOAN_PORTFOLIO_M、plsql/prc_mrt_loan_portfolio_m.sql:47-80）

- **対象の行**: 対象月の月末残高の、1 店・1 商品・1 法人個人区分 1 行（`30-detail-design.md` の 3.3）。
- **並び順**: 指定なし。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日）） | 移送 | そのまま | — | `:28,48,61` |
| 2 | `BRANCH_CD` | 店番 | `VARCHAR2(4)` | `DWH_LOAN_MONTH_END.BRANCH_CD`（取扱店番） | 移送 | まとめるキー | — | `:49,62,78` |
| 3 | `PRODUCT_CD` | 融資商品コード | `VARCHAR2(6)` | `DWH_LOAN_MONTH_END.PRODUCT_CD`（融資商品コード） | 移送 | まとめるキー | — | `:50,63,79` |
| 4 | `CORP_INDIV_KBN` | 法人個人区分 | `VARCHAR2(1)` | `DWH_LOAN_MONTH_END.CORP_INDIV_KBN`（法人個人区分） | 移送 | まとめるキー | — | `:51,64,80` |
| 5 | `LOAN_CNT` | 件数 | `NUMBER(9)` | `DWH_LOAN_MONTH_END` の行 | 編集 | まとまりの行数（`COUNT(*)`） | — | `:52,65` |
| 6 | `PRINCIPAL_BAL` | 元金残高（円） | `NUMBER(15)` | `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`（元金残高（円）） | 編集 | まとまりの合計（`SUM`） | — | `:53,66` |
| 7 | `AVG_RATE` | 残高加重平均金利（%） | `NUMBER(7,5)`（NULL 可） | `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`（元金残高（円））、`DWH_LOAN_MONTH_END.RATE`（適用金利（%）） | 編集 | 1. 行ごとに 元金残高 × 適用金利。2. 1 をまとまりで合計（適用金利が NULL の行は入らない）。3. 元金残高をまとまりで合計（全行が入る）。4. 3 が 0 なら NULL（`NULLIF`）。5. 2 ÷ 4。6. 小数点以下 5 桁で四捨五入（`ROUND(, 5)`） | 3 が 0、または全行の適用金利が NULL なら NULL | `:54,67-68` |
| 8 | `NEW_LOAN_AMT` | 当月新規実行額（円） | `NUMBER(15)` | `DWH_LOAN_CONTRACT.CONTRACT_AMT`（契約金額（円））、`DWH_LOAN_MONTH_END.NEW_LOAN_FLG`（当月新規実行フラグ） | 編集 | 1. 当月新規実行フラグが `'1'` の行だけ契約金額を取る（ほかは NULL）。2. まとまりで合計（`SUM`）。3. NULL なら 0（`NVL`） | 契約が無い行（外部結合で NULL）、契約金額が NULL の行は合計に入らない | `:55,69,75-76` |
| 9 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | — | `:27,56,70` |
| 10 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | — | `:27,57,71` |
| 11 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `START_RUN` の戻り値（`SEQ_CTL_RUN_ID.NEXTVAL`） | システム値 | 2.1 の 11 と同じ | — | `:26,58,72` |
| 12 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | そのまま | — | `:59,73` |

DDL の列（`ddl/05_mrt.sql:69-80`）12 と、`INSERT` の列（`:48-59`）12、値（`:61-73`）12 を対にして照らし、漏れも順のずれも無かった。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 絞り込み | 減る（対象月以外を外す） | `me.BASE_MONTH = v_base_month` | `:77` |
| 外部結合 | 変わらない（契約が無くても残る。`LOAN_NO` は契約の主キーなので増えない） | `lc.LOAN_NO = me.LOAN_NO` | `:75-76`、`ddl/04_dwh.sql:132` |
| 集計 | まとまる（1 店・1 商品・1 法人個人区分） | `BRANCH_CD, PRODUCT_CD, CORP_INDIV_KBN` | `:78-80` |

### 2.3 MRT_INDUSTRY_EXPOSURE_M（登録、PRC_MRT_INDUSTRY_EXPOSURE、plsql/prc_mrt_industry_exposure.sql:46-73）

- **対象の行**: 対象月の月末残高の、1 報告用業種区分・1 法人個人区分 1 行（`30-detail-design.md` の 3.4）。
- **並び順**: 指定なし。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日）） | 移送 | そのまま | — | `:29,47,58` |
| 2 | `REPORT_INDUSTRY_CD` | 報告用業種区分 | `VARCHAR2(3)` | `MST_INDUSTRY.REPORT_INDUSTRY_CD`（報告用業種区分）、無ければ定数 `c_other_ind_cd`（`'999'`） | 移送 / 固定値 | `DWH_LOAN_MONTH_END.INDUSTRY_CD`（業種コード）で `MST_INDUSTRY` を引き、当たればその報告用業種区分（移送）、業種コードが NULL か当たらなければ `'999'`（固定値）（`NVL`）。まとめるキー | 当たるかどうか（`30-detail-design.md` の 3.4 の表） | `:19,48,59,69-70,72` |
| 3 | `CORP_INDIV_KBN` | 法人個人区分 | `VARCHAR2(1)` | `DWH_LOAN_MONTH_END.CORP_INDIV_KBN`（法人個人区分） | 移送 | まとめるキー | — | `:49,60,73` |
| 4 | `CUST_CNT` | 先数 | `NUMBER(9)` | `DWH_LOAN_MONTH_END.CUST_NO`（顧客番号） | 編集 | まとまりの中の異なる顧客番号の数（`COUNT(DISTINCT)`） | — | `:50,61` |
| 5 | `LOAN_CNT` | 件数 | `NUMBER(9)` | `DWH_LOAN_MONTH_END` の行 | 編集 | まとまりの行数（`COUNT(*)`） | — | `:51,62` |
| 6 | `PRINCIPAL_BAL` | 元金残高（円） | `NUMBER(15)` | `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`（元金残高（円）） | 編集 | まとまりの合計（`SUM`） | — | `:52,63` |
| 7 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | — | `:28,53,64` |
| 8 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | — | `:28,54,65` |
| 9 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `START_RUN` の戻り値（`SEQ_CTL_RUN_ID.NEXTVAL`） | システム値 | 2.1 の 11 と同じ | — | `:27,55,66` |
| 10 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | そのまま | — | `:56,67` |

DDL の列（`ddl/05_mrt.sql:152-161`）10 と、`INSERT` の列（`:47-56`）10、値（`:58-67`）10 を対にして照らし、漏れも順のずれも無かった。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 絞り込み | 減る（対象月以外を外す） | `me.BASE_MONTH = v_base_month` | `:71` |
| 外部結合 | 変わらない（当たらなくても残る。`INDUSTRY_CD` はマスタの主キーなので増えない） | `mi.INDUSTRY_CD = me.INDUSTRY_CD` | `:69-70`、`ddl/01_mst.sql:60` |
| 集計 | まとまる（1 報告用業種区分・1 法人個人区分） | `NVL(mi.REPORT_INDUSTRY_CD, '999'), me.CORP_INDIV_KBN` | `:72-73` |

### 2.4 MRT_LARGE_EXPOSURE_M（登録、PRC_MRT_LARGE_EXPOSURE、plsql/prc_mrt_large_exposure.sql:51-98）

- **対象の行**: 対象月の月末残高の貸出を持つ顧客が、`DWH_CREDIT_GROUP` で当たったグループの、1 グループ 1 行。有効期間は見ない（`30-detail-design.md` の 3.5）。
- **並び順**: 指定なし。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日）） | 移送 | そのまま | — | `:31,52,87` |
| 2 | `GROUP_CD` | グループコード | `VARCHAR2(8)` | `DWH_CREDIT_GROUP.GROUP_CD`（グループコード） | 移送 | まとめるキー | — | `:53,75,85,88` |
| 3 | `CUST_CNT` | 構成先数 | `NUMBER(5)` | `DWH_LOAN_MONTH_END.CUST_NO`（顧客番号） | 編集 | グループの中の、対象月の月末残高に貸出がある異なる顧客番号の数（`COUNT(DISTINCT)`）。貸出の無い構成先は数えない | — | `:54,76,89` |
| 4 | `LOAN_BAL` | 貸出残高（円） | `NUMBER(15)` | `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`（元金残高（円））、`DWH_LOAN_MONTH_END.ACCRUED_INT`（未収利息（円）） | 編集 | 1. 行ごとに 元金残高 ＋ 未収利息。2. グループで合計（`SUM`）。グループ・顧客の結合の行が重なると重ねて足す（`30-detail-design.md` の 3.5） | — | `:55,77,90` |
| 5 | `GUARANTEE_BAL` | 保証会社保証額（円） | `NUMBER(15)` | `DWH_COLLATERAL_ALLOC.ALLOC_AMT`（充当額（円）） | 編集 | 1. 対象月・充当区分 `'2'` の充当額を貸出ごとに合計。2. 貸出に付け、無ければ 0（`NVL`）。3. グループで合計（`SUM`）。重なりは 4 と同じ | — | `:56,66-71,78,82-83,91` |
| 6 | `EXPOSURE_AMT` | 与信額（円） | `NUMBER(15)` | 4、5 | 編集 | 4 − 5。丸めなし | — | `:57,92` |
| 7 | `CAPITAL_RATIO` | 自己資本に対する比率（%） | `NUMBER(7,4)` | 4、5、`CTL_PARAM.PARAM_VALUE`（値）（`REPORT`／`CAPITAL_AMT`） | 編集 | 1. 自己資本額の文字列を数にする（`TO_NUMBER`）。2. (4 − 5) ÷ 1 × 100。3. 小数点以下 4 桁で四捨五入（`ROUND(, 4)`） | 自己資本額が NULL なら NULL（`NOT NULL` の違反で失敗）、0 なら 0 で割るエラー | `:34,58,93` |
| 8 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | — | `:30,59,94` |
| 9 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | — | `:30,60,95` |
| 10 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `START_RUN` の戻り値（`SEQ_CTL_RUN_ID.NEXTVAL`） | システム値 | 2.1 の 11 と同じ | — | `:29,61,96` |
| 11 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | そのまま | — | `:62,97` |

DDL の列（`ddl/05_mrt.sql:177-187`）11 と、`INSERT` の列（`:52-62`）11、値（`:87-97`）11 を対にして照らし、漏れも順のずれも無かった。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| `grt` | 減る（対象月以外、担保（`'1'`）を外す）→ まとまる（1 貸出） | `BASE_MONTH = v_base_month`、`ALLOC_KBN = '2'` / `LOAN_NO` | `:68-71` |
| `grp` の絞り込み | 減る（対象月以外を外す） | `m.BASE_MONTH = v_base_month` | `:84` |
| グループとの結合 | 減る（どのグループにも当たらない顧客の貸出を外す）・増える（1 顧客に当たる履歴の行・グループの数だけ貸出の行が重なる） | `g.CUST_NO = m.CUST_NO`（内部結合。有効期間の条件なし） | `:80-81`、`ddl/04_dwh.sql:99` |
| 保証との結合 | 変わらない（`grt` は 1 貸出 1 行） | `gr.loan_no = m.LOAN_NO`（外部結合） | `:82-83` |
| 集計 | まとまる（1 グループ） | `g.GROUP_CD` | `:85` |

### 2.5 MRT_BRANCH_KPI_M（登録、PRC_MRT_BRANCH_KPI、plsql/prc_mrt_branch_kpi.sql:55-121）

- **対象の行**: 対象月の月末残高・対象月の契約・月末営業日の預金残高のどれかがある店の、1 店 1 行（`30-detail-design.md` の 3.6）。
- **並び順**: 指定なし。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日）） | 移送 | そのまま | — | `:30,56,109` |
| 2 | `BRANCH_CD` | 店番 | `VARCHAR2(4)` | `DWH_LOAN_MONTH_END.BRANCH_CD`（取扱店番）、無ければ `DWH_LOAN_CONTRACT.BRANCH_CD`（取扱店番）、無ければ `DWH_DEPOSIT_BALANCE.BRANCH_CD`（店番） | 移送 | `COALESCE` で最初に値のあるもの | 貸出 → 新規実行 → 預金の順 | `:57,71,81,90,97,110` |
| 3 | `LOAN_CNT` | 貸出件数 | `NUMBER(9)` | `DWH_LOAN_MONTH_END` の行 | 編集 | 1. 対象月の行を店ごとに数える（`COUNT(*)`）。2. 無ければ 0（`NVL`） | — | `:58,72,98,111` |
| 4 | `LOAN_BAL` | 貸出残高（円） | `NUMBER(15)` | `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`（元金残高（円）） | 編集 | 1. 店ごとの合計（`SUM`）。2. 無ければ 0（`NVL`） | — | `:59,73,99,112` |
| 5 | `DELINQ_CNT` | 延滞件数 | `NUMBER(9)` | `DWH_LOAN_MONTH_END.DELINQ_CLASS`（延滞区分） | 編集 | 1. 延滞区分が `'0'` でない行を店ごとに数える（`SUM(CASE ... 1 ELSE 0)`）。2. 無ければ 0（`NVL`） | — | `:60,74,100,113` |
| 6 | `DELINQ_RATE` | 延滞率（%、件数ベース） | `NUMBER(7,4)` | 3、5 | 編集 | 1. 3 が 0 なら NULL（`NULLIF`）。2. 5 ÷ 1 × 100。3. 小数点以下 4 桁で四捨五入（`ROUND(, 4)`）。4. NULL なら 0（`NVL`） | 3 が 0 なら 0 | `:61,114` |
| 7 | `NEW_LOAN_AMT` | 当月新規実行額（円） | `NUMBER(15)` | `DWH_LOAN_CONTRACT.CONTRACT_AMT`（契約金額（円））、`DWH_LOAN_CONTRACT.CONTRACT_DATE`（契約日） | 編集 | 1. 契約日が `v_base_month` 以上 `ADD_MONTHS(v_base_month, 1)` 未満の契約を、契約の店番ごとに合計（`SUM`。契約金額が NULL の契約は入らない）。2. 無ければ 0（`NVL`） | 契約状態では絞らない | `:62,81-86,101,115` |
| 8 | `DEPOSIT_BAL` | 預金残高（円） | `NUMBER(15)` | `DWH_DEPOSIT_BALANCE.BALANCE`（残高（円）） | 編集 | 1. 対象月の預金残高のいちばん遅い基準日（`MAX(BASE_DATE)`）を求める。2. その日の行を店ごとに合計（`SUM`）。3. 無ければ 0（`NVL`） | 対象月の預金残高が無ければ全店 0 | `:40-44,63,90-94,102,116` |
| 9 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | — | `:29,64,117` |
| 10 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | — | `:29,65,118` |
| 11 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `START_RUN` の戻り値（`SEQ_CTL_RUN_ID.NEXTVAL`） | システム値 | 2.1 の 11 と同じ | — | `:28,66,119` |
| 12 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | そのまま | — | `:67,120` |

DDL の列（`ddl/05_mrt.sql:204-215`）12 と、`INSERT` の列（`:56-67`）12、値（`:109-120`）12 を対にして照らし、漏れも順のずれも無かった。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| `loan` | 減る（対象月以外を外す）→ まとまる（1 店） | `BASE_MONTH = v_base_month` / `BRANCH_CD` | `:75-77` |
| `new_loan` | 減る（契約日が対象月の外、契約日が NULL の契約を外す）→ まとまる（1 店） | `CONTRACT_DATE` の範囲 / `BRANCH_CD` | `:83-86` |
| `deposit` | 減る（月末営業日以外を外す）→ まとまる（1 店） | `BASE_DATE = v_dep_date` / `BRANCH_CD` | `:92-94` |
| `merged` | 増える（3 つのどれかにある店を 1 行にする） | 店番が等しい（完全外部結合 2 回） | `:103-107` |

### 2.6 CTL_JOB_RUN（登録・更新、PKG_CTL_COMMON の START_RUN・END_RUN・FAIL_RUN 経由、plsql/pkg_ctl_common.sql:126-132,153-158,176-180）

- **対象の行**: 1 回の実行につき 1 行。`START_RUN` で登録し、正常なら `END_RUN`、異常なら `FAIL_RUN` で更新する。どれも自律トランザクションで確定する。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。
- 5 本から渡す値は、プログラム ID（`c_program_id`）、ジョブ ID（`p_job_id`）、入力件数（`v_in_cnt`）、出力件数（`v_out_cnt`）、メッセージ（`SQLERRM`）である。書き方の詳しい所は `PKG_CTL_COMMON` の設計書で扱う。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `RUN_ID` | 実行ID | `NUMBER(12)` | `SEQ_CTL_RUN_ID.NEXTVAL` | システム値 | そのまま | — | `plsql/pkg_ctl_common.sql:125,130` |
| 2 | `PROGRAM_ID` | プログラムID | `VARCHAR2(30)` | 定数 `c_program_id` | 固定値 → 編集 | 先頭 30 文字（`SUBSTR`。5 本の名前はどれも 30 文字以内なので変わらない） | — | 各 `:18`（`plsql/prc_mrt_large_exposure.sql:20`）、`plsql/pkg_ctl_common.sql:123` |
| 3 | `JOB_ID` | ジョブID | `VARCHAR2(30)` | 引数 `p_job_id` | 移送 → 編集 | 先頭 30 文字（`SUBSTR`） | — | `plsql/pkg_ctl_common.sql:130` |
| 4 | `PROC_DATE` | 処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | `GET_PROC_DATE` の値 | — | `plsql/pkg_ctl_common.sql:130` |
| 5 | `START_TS` | 開始日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | そのまま | — | `plsql/pkg_ctl_common.sql:130` |
| 6 | `END_TS` | 終了日時 | `TIMESTAMP` | 登録時は NULL、更新時は `SYSTIMESTAMP` | 固定値 → システム値（更新） | 登録時 NULL。`END_RUN` か `FAIL_RUN` で更新 | — | `plsql/pkg_ctl_common.sql:130,155,178` |
| 7 | `STATUS` | 状態（R:実行中 N:正常 E:異常） | `VARCHAR2(1)` | 定数 | 固定値 → 固定値（更新） | 登録時 `'R'`。正常なら `'N'`、異常なら `'E'` | 正常 / 異常 | `plsql/pkg_ctl_common.sql:131,154,177` |
| 8 | `IN_CNT` | 入力件数 | `NUMBER(12)` | 登録時 NULL、更新時 `v_in_cnt`（対象月の `DWH_LOAN_MONTH_END` の行数） | 固定値 → 編集（更新） | 正常のときだけ入る。異常のときは NULL のまま | 正常のとき | 各 `:39-42`（3.1 の手順 6）、`plsql/pkg_ctl_common.sql:131,156` |
| 9 | `OUT_CNT` | 出力件数 | `NUMBER(12)` | 登録時 NULL、更新時 `v_out_cnt`（登録した行数） | 固定値 → 編集（更新） | 正常のときだけ入る | 正常のとき | 各 `:111`（3.1 の手順 8）、`plsql/pkg_ctl_common.sql:131,157` |
| 10 | `MESSAGE` | メッセージ | `VARCHAR2(1000)` | 登録時 NULL、異常時 `SQLERRM` | 固定値 → 編集（更新） | 先頭 1000 文字（`SUBSTR`） | 異常のとき | 各 `:118`、`plsql/pkg_ctl_common.sql:131,179` |

DDL の列（`ddl/02_ctl.sql:28-37`）10 と照らした。`START_RUN` が失敗したときはこの行が無く、`END_RUN`・`FAIL_RUN` の更新は 0 行になる（`30-detail-design.md` の 3.1）。

#### 行の絞り込みと単位の変わり目

無し（1 実行 1 行）。

### 2.7 CTL_ERROR_LOG（登録、FAIL_RUN → LOG_ERROR 経由、plsql/pkg_ctl_common.sql:219-225）

- **対象の行**: 異常のとき、1 回の実行につき 1 行。
- **並び順**: 無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `LOG_ID` | ログID | `NUMBER(12)` | `SEQ_CTL_LOG_ID.NEXTVAL` | システム値 | そのまま | — | `plsql/pkg_ctl_common.sql:222` |
| 2 | `RUN_ID` | 実行ID | `NUMBER(12)` | `v_run_id`（NULL ならセッションの `g_run_id`） | システム値 | `NVL(p_run_id, g_run_id)` | — | `plsql/pkg_ctl_common.sql:214` |
| 3 | `PROGRAM_ID` | プログラムID | `VARCHAR2(30)` | `START_RUN` で控えた `c_program_id` | 固定値 → 編集 | 無ければ `'UNKNOWN'`（`NVL`） | — | `plsql/pkg_ctl_common.sql:123,216` |
| 4 | `LOG_TS` | 記録日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | そのまま | — | `plsql/pkg_ctl_common.sql:208` |
| 5 | `SEVERITY` | 重要度（I:情報 W:警告 E:エラー） | `VARCHAR2(1)` | 定数 `'E'` | 固定値 | そのまま | — | `plsql/pkg_ctl_common.sql:188,223` |
| 6 | `ERR_CODE` | エラーコード | `VARCHAR2(10)` | `SQLERRM` | 編集 | 1. `'ORA-'` で始まれば先頭 9 文字、ほかは `'FAIL'`。2. 先頭 10 文字 | — | `plsql/pkg_ctl_common.sql:183-187,223` |
| 7 | `ERR_MSG` | エラーメッセージ | `VARCHAR2(4000)` | `SQLERRM` | 移送 → 編集 | 先頭 4000 文字 | — | `plsql/pkg_ctl_common.sql:188,224` |
| 8 | `KEY_INFO` | 対象キー | `VARCHAR2(400)` | 定数 NULL | 固定値 | NULL | — | `plsql/pkg_ctl_common.sql:188,224` |

DDL の列（`ddl/02_ctl.sql:96-103`）8 と照らした。

#### 行の絞り込みと単位の変わり目

無し。

### 2.8 /cdwh/log/cdwh_<処理日>.log（ファイル出力、LOG_ERROR 経由、plsql/pkg_ctl_common.sql:234-243）

- **対象の行**: 異常のとき、1 回の実行につき 1 行を追記する（`UTL_FILE.FOPEN(..., 'a', ...)`）。
- **並び順**: 書いた順。
- **レイアウト**: 区切りはタブ（`CHR(9)`）、囲み無し、見出し・トレーラー無し。改行は `UTL_FILE.PUT_LINE` が付ける。文字コードは【不明】（DB の文字コードによる）。ファイル名は `cdwh_` ＋ 処理日（`YYYYMMDD`）＋ `.log`。フォルダは `DIR_CDWH_LOG` = `/cdwh/log`（`ddl/00_directory.sql:12`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1 項目め | 記録日時【推測】 | 文字 | `SYSTIMESTAMP` | システム値 → 編集 | `TO_CHAR(, 'YYYY-MM-DD HH24:MI:SS.FF3')` | — | `plsql/pkg_ctl_common.sql:235` |
| 2 | 2 項目め | プログラムID【推測】 | 文字 | 2.7 の 3 と同じ | 固定値 → 編集 | 2.7 の 3 と同じ | — | `plsql/pkg_ctl_common.sql:236` |
| 3 | 3 項目め | 重要度【推測】 | 文字 | 定数 `'E'` | 固定値 | そのまま | — | `plsql/pkg_ctl_common.sql:237` |
| 4 | 4 項目め | エラーコード【推測】 | 文字 | 2.7 の 6 の 1 の値 | 編集 | 2.7 の 6 の 1 | — | `plsql/pkg_ctl_common.sql:238` |
| 5 | 5 項目め | エラーメッセージ【推測】 | 文字 | `SQLERRM` | 移送 → 編集 | 先頭 4000 文字、CR・LF を空白に置き換え | — | `plsql/pkg_ctl_common.sql:239` |
| 6 | 6 項目め | 対象キー【推測】 | 文字 | 定数 NULL | 固定値 | 空 | — | `plsql/pkg_ctl_common.sql:240` |

連結の順（`plsql/pkg_ctl_common.sql:235-240`）と照らした。

#### 行の絞り込みと単位の変わり目

無し。

## 3. 書き出しに使われない入力

| 入力 | 使われない項目 | 条件にだけ使う項目 |
|---|---|---|
| `DWH_LOAN_MONTH_END` | `DELINQ_3M_FLG`、`RESTRUCT_FLG`、`INS_PROC_DATE`、`UPD_PROC_DATE`、`INS_RUN_ID`、`UPD_TS`。`INDUSTRY_CD` は 2.3 だけ、`ACCRUED_INT` は 2.4 だけ、`RATE` は 2.2 だけ、`NEW_LOAN_FLG` は 2.2 だけ | `BASE_MONTH`（5 本とも）、`LOAN_NO`（結合のキー。2.2、2.4）、`CUST_NO`（結合のキー。2.4）、`DELINQ_CLASS`（2.1 の絞り込み、2.5 の数え分け） |
| `DWH_DELINQ_HISTORY` | `MAX_DELINQ_DAYS`、`CURE_KBN`、登録・更新の管理項目 | `LOAN_NO`（結合のキー） |
| `DWH_LOAN_CONTRACT` | `CUST_NO`、`MATURITY_DATE`、`RATE`、`REPAY_METHOD`、`REPAY_DAY`、`RESTRUCT_FLG`、`STATUS_CD`、`CLOSE_DATE`、管理項目 | `LOAN_NO`（結合のキー）、`CONTRACT_DATE`（2.5 の絞り込み） |
| `MST_INDUSTRY` | `INDUSTRY_NAME`、`MAJOR_CD`、`MIDDLE_CD`、`REPORT_INDUSTRY_NAME`、`UPD_TS` | `INDUSTRY_CD`（結合のキー） |
| `DWH_COLLATERAL_ALLOC` | `SOURCE_NO`、`ALLOC_SEQ`、管理項目 | `BASE_MONTH`、`ALLOC_KBN`、`LOAN_NO` |
| `DWH_CREDIT_GROUP` | `EFF_FROM`、`EFF_TO`（有効期間を見ていない。`30-detail-design.md` の 5. の #1）、`GROUP_NAME`、`ROLE_KBN`、管理項目 | `CUST_NO`（結合のキー） |
| `DWH_DEPOSIT_BALANCE` | `ACC_NO`、`CUST_NO`、`DORMANT_FLG`、`SUBJECT_CD`、管理項目。科目でも睡眠フラグでも絞らず、その日の全口座の残高を合計する【事実】（`plsql/prc_mrt_branch_kpi.sql:90-94`） | `BASE_DATE` |
| `CTL_PROC_DATE` | `PREV_PROC_DATE`、`NEXT_PROC_DATE`、`MONTH_END_FLG`、`UPD_TS` | `SYSTEM_ID`（`PKG_CTL_COMMON` の中の条件） |
| `CTL_PARAM` | `REMARKS`、`UPD_TS`。`REPORT` 群のほかのキー（`LARGE_EXP_REPORT_PCT`、`LARGE_EXP_LIMIT_PCT`）も読まない | `PARAM_GROUP`、`PARAM_KEY` |

## 4. サンプルデータで確かめたこと

無し（テーブルのデータが渡されていない。`01-inventory.md` の 7. の「サンプルデータ」）。

### 4.1 検算

無し。

### 4.2 データで分かったこと

無し。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書） |
