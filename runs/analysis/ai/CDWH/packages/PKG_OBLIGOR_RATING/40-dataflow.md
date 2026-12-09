# PKG_OBLIGOR_RATING データフロー（まとまり 12「債務者区分と引当」）

> 対象: `PKG_OBLIGOR_RATING`、`PKG_MRT_PROVISION_BASE`、`PRC_MRT_OBLIGOR_MIGRATION`（`plsql/pkg_obligor_rating.sql`、`plsql/pkg_mrt_provision_base.sql`、`plsql/prc_mrt_obligor_migration.sql`）。根拠は「ファイル名:行番号」（`input/CDWH/` からの相対）。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> 関連: 手順は `30-detail-design.md`、サブシステム全体のつながりは `overall/30-dataflow.md`。
> 入口: この組の入口は、3 本が受け取る引数 `p_job_id` と、3 本が読む表（`CTL_PROC_DATE` を含む）である。処理日・対象月は `PKG_CTL_COMMON.GET_PROC_DATE`・`GET_PROC_MONTH` が `CTL_PROC_DATE` から読む値なので、`CTL_PROC_DATE` の列からの「移送」として書く。

## 1. このパッケージのデータの流れ

```mermaid
flowchart LR
  JOB([p_job_id<br/>ジョブID])
  CPD[(CTL_PROC_DATE<br/>処理日付管理)]
  SIN[(STG_SIN_RATING<br/>自己査定結果（取込）)]
  LME[(DWH_LOAN_MONTH_END<br/>貸出月末残高)]
  CAL[(DWH_COLLATERAL_ALLOC<br/>保全配分（月次）)]
  MPR[(MST_PROVISION_RATE<br/>引当率マスタ)]
  SYS([SYSTIMESTAMP])
  OBL[PKG_OBLIGOR_RATING.RUN<br/>BUILD_RATING]
  PRV[PKG_MRT_PROVISION_BASE.RUN<br/>BUILD_BASE]
  MIG[PRC_MRT_OBLIGOR_MIGRATION<br/>債務者区分遷移集計]
  DOR[(DWH_OBLIGOR_RATING<br/>債務者区分（月次）)]
  MPB[(MRT_PROVISION_BASE_M<br/>引当基礎集計)]
  MOM[(MRT_OBLIGOR_MIGRATION_M<br/>債務者区分遷移)]
  CTL[(CTL_JOB_RUN・CTL_ERROR_LOG<br/>実行管理・エラーログ)]
  LOG[/cdwh_処理日.log/]
  JOB --> OBL & PRV & MIG
  CPD --> OBL & PRV & MIG
  SYS --> OBL & PRV & MIG
  SIN --> OBL
  LME --> OBL & PRV & MIG
  DOR -- 前月 --> OBL
  OBL --> DOR
  DOR -- 当月 --> PRV
  CAL --> PRV
  MPR --> PRV
  PRV --> MPB
  DOR -- 前月・当月 --> MIG
  MIG --> MOM
  OBL & PRV & MIG -. PKG_CTL_COMMON 経由 .-> CTL
  OBL & PRV & MIG -. PKG_CTL_COMMON 経由 .-> LOG
```

### 1.1 受け取るもの

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / 定数 / システムの値） | 使うサブプログラム | 用意する側 |
|---|---|---|---|---|
| `p_job_id` | ジョブ ID【推測】 | 引数 | 3 本の入口（`PKG_OBLIGOR_RATING.RUN`、`PKG_MRT_PROVISION_BASE.RUN`、`PRC_MRT_OBLIGOR_MIGRATION`） | `run_plsql.sh`（環境変数 `JOB_ID`。ジョブの `env=`） |
| `CTL_PROC_DATE` | 処理日付管理 | テーブル（`PROC_DATE`、`PROC_MONTH` を `PKG_CTL_COMMON` 経由で読む） | 3 本の入口 | `PRC_SET_PROC_DATE`（日次 `D01_010`） |
| `STG_SIN_RATING` | 自己査定結果（取込） | テーブル | `PKG_OBLIGOR_RATING.BUILD_RATING`、`RUN`（件数） | `PRC_STG_SIN_RATING_LOAD`（`M02_020`） |
| `DWH_LOAN_MONTH_END` | 貸出月末残高 | テーブル | `BUILD_RATING`、`PKG_MRT_PROVISION_BASE.BUILD_BASE`・`RUN`（件数）、`PRC_MRT_OBLIGOR_MIGRATION` | `PRC_LOAN_MONTH_END`（`M01_010`、`CDWH_MONTH_END`） |
| `DWH_OBLIGOR_RATING` | 債務者区分（月次） | テーブル（前月分を `BUILD_RATING`、当月分を `BUILD_BASE`、両月を `PRC_MRT_OBLIGOR_MIGRATION` が読む） | 同左 | この組の `PKG_OBLIGOR_RATING`（前月分は前月の実行） |
| `DWH_COLLATERAL_ALLOC` | 保全配分（月次） | テーブル | `BUILD_BASE` | `PRC_COLLATERAL_ALLOC`（`M01_020`、`CDWH_MONTH_END`） |
| `MST_PROVISION_RATE` | 引当率マスタ | テーブル | `BUILD_BASE` | 主管部署が画面で保守（引き継ぎ資料による。`docs/README.md:35`）。初期値は `plsql/00_param.sql:103-116` |
| `c_class_normal` ほかの定数 | 30-detail-design.md の 2. | 定数 | `BUILD_RATING`、`BUILD_BASE` | ソース |
| `SYSTIMESTAMP` | — | システムの値 | 3 本の登録 | Oracle |

### 1.2 書き出すもの

| # | 名前 | 論理名 | 種類 | 操作（登録 / 更新 / 削除 / ファイル出力 / 戻り値） | サブプログラム | 項目数 | 受け取る側 |
|---:|---|---|---|---|---|---:|---|
| 1 | `DWH_OBLIGOR_RATING` | 債務者区分（月次） | テーブル（月のパーティション） | 削除（対象月のパーティションの切り捨て）→ 登録 | `PKG_OBLIGOR_RATING.RUN`・`BUILD_RATING` | 12 | この組の `PKG_MRT_PROVISION_BASE`・`PRC_MRT_OBLIGOR_MIGRATION`、翌月の `PKG_OBLIGOR_RATING`、`PKG_RPT_RISK_LOAN`（`M04_010`）、`PRC_MRT_ANALYTICS_MASK`（日次 `D09_040`。最新の月を読む。`plsql/prc_mrt_analytics_mask.sql:69-71,119-121`） |
| 2 | `MRT_PROVISION_BASE_M` | 引当基礎集計 | テーブル（月のパーティション） | 削除（対象月のパーティションの切り捨て）→ 登録 | `PKG_MRT_PROVISION_BASE.RUN`・`BUILD_BASE` | 12 | `PRC_RPT_SELF_ASSESS`（`M04_020`）、`PRC_RPT_PROVISION`（`M04_050`） |
| 3 | `MRT_OBLIGOR_MIGRATION_M` | 債務者区分遷移 | テーブル | 削除（対象月の行）→ 登録 | `PRC_MRT_OBLIGOR_MIGRATION` | 9 | 入力の中に読む処理は無い。`ROLE_CDWH_ANALYST` に `SELECT` を付与（`ddl/08_grant.sql:21`） |
| 4 | `CTL_JOB_RUN` | 実行管理 | テーブル | 登録・更新（`PKG_CTL_COMMON` 経由） | 3 本の入口 | 10 | `day_end.sh`（棚卸しの 6.） |
| 5 | `CTL_ERROR_LOG` | エラーログ | テーブル | 登録（`PKG_CTL_COMMON.LOG_ERROR` 経由） | 3 本の入口（警告・異常）、`PKG_PARTITION_UTIL`（実行した文の記録） | 8 | 入力の中に読む処理は無い |
| 6 | `/cdwh/log/cdwh_<処理日>.log` | — | ファイル（`DIR_CDWH_LOG`） | ファイル出力（追記。`PKG_CTL_COMMON.LOG_ERROR` 経由） | 5 と同じ | 6 | 運用担当【推測】 |

`run_plsql.sh` の `sqlplus` の出力（`/cdwh/log/<プログラムID>_YYYYMMDD_HHMMSS.log`。`shell/run_plsql.sh:59,63`）に入る `DBMS_OUTPUT` の行は、この組の 3 本は出さない。呼び出し先の `PKG_CTL_COMMON` が、記録に失敗したときだけ出す（`plsql/pkg_ctl_common.sql:139,163,192,230,249,254`）。OUT 引数・戻り値で外へ返す値は無い（入口は 3 本とも `p_job_id` だけを受け取る）。

## 2. 書き出すものごとの移送と編集

### 2.1 DWH_OBLIGOR_RATING（登録、PKG_OBLIGOR_RATING.BUILD_RATING、`plsql/pkg_obligor_rating.sql:51-136`）

- **対象の行**: 対象月の `DWH_LOAN_MONTH_END` にいる顧客 1 先 1 行。その前に、`RUN` が対象月のパーティションを切り捨てる（`:157-158`）。
- **並び順**: 指定なし。後ろの処理は並び順に頼っていない（読む側は主キーで結合する）。
- **レイアウト**: テーブルなので該当しない。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））。`GET_PROC_MONTH` → `v_base_month` → `p_base_month` | 移送 | そのまま | — | `:112,154,167`、`plsql/pkg_ctl_common.sql:86-90` |
| 2 | `CUST_NO` | 顧客番号 | `VARCHAR2(10)` | `DWH_LOAN_MONTH_END.CUST_NO`（顧客番号） | 移送 | 対象月の行を `CUST_NO` でまとめた値をそのまま | — | `:67,72,113` |
| 3 | `OBLIGOR_CLASS` | 債務者区分（補正後） | `VARCHAR2(2)` | `STG_SIN_RATING.OBLIGOR_CLASS`（債務者区分）、`DWH_OBLIGOR_RATING.OBLIGOR_CLASS`（前月。債務者区分（補正後））、定数 `'10'`・`'30'`、`DWH_LOAN_MONTH_END.DELINQ_3M_FLG`（三月以上延滞フラグ）・`RESTRUCT_FLG`（条件変更フラグ） | 編集 | (1) 補正前の区分 = 当月の自己査定の区分 → 無ければ前月の補正後の区分 → 無ければ `'10'`（`COALESCE`）。(2) 補正前の区分が `'10'`・`'20'` で、先の三月以上延滞フラグか条件変更フラグ（どちらも先の貸出の最大値）が `'1'` なら `'30'`、それ以外は補正前の区分のまま。30-detail-design.md の 3.1 表 A・表 B | — | `:68-69,81,93,104,115-120` |
| 4 | `SIN_OBLIGOR_CLASS` | 自己査定上の債務者区分 | `VARCHAR2(2)` | `STG_SIN_RATING.OBLIGOR_CLASS`（債務者区分） | 移送 | 当月（`BASE_YM` = 対象月の `YYYYMM`）の行のうち、先ごとに `LOAD_SEQ` の最も大きい行の値をそのまま。当月の自己査定結果が無い先は NULL | — | `:81,83-88,102,121` |
| 5 | `ADJUST_REASON` | 補正理由（01:三月以上延滞 02:条件緩和 03:査定なし） | `VARCHAR2(2)` | 定数 `'01'`・`'02'`・`'03'`、`STG_SIN_RATING` の有無、`DWH_LOAN_MONTH_END.DELINQ_3M_FLG`・`RESTRUCT_FLG` | 編集 | 補正前の区分が `'10'`・`'20'` で三月以上延滞フラグが `'1'` なら `'01'` → 同じく条件変更フラグが `'1'` なら `'02'` → それ以外は、当月の自己査定結果が無ければ `'03'`、有れば NULL。30-detail-design.md の 3.1 表 C | — | `:105,122-128` |
| 6 | `DELINQ_3M_FLG` | 三月以上延滞フラグ | `CHAR(1)` | `DWH_LOAN_MONTH_END.DELINQ_3M_FLG`（三月以上延滞フラグ） | 編集 | 先の貸出の最大値（`MAX`） | — | `:68,100,129` |
| 7 | `RESTRUCT_FLG` | 条件緩和フラグ | `CHAR(1)` | `DWH_LOAN_MONTH_END.RESTRUCT_FLG`（条件変更フラグ） | 編集 | 先の貸出の最大値（`MAX`） | — | `:69,101,130` |
| 8 | `ASSESS_DATE` | 査定日 | `DATE` | `STG_SIN_RATING.ASSESS_YMD`（査定日（YYYYMMDD）） | 編集 | 4 と同じ行の値を `TO_DATE(..., 'YYYYMMDD')` で日付にする。当月の自己査定結果が無い先、`ASSESS_YMD` が NULL の先は NULL。形が違う値はエラー（30-detail-design.md の 5. の #11） | — | `:82,103,131` |
| 9 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日）。`GET_PROC_DATE` → `v_proc_date` → `p_proc_date` | 移送 | そのまま | — | `:132,153,167`、`plsql/pkg_ctl_common.sql:70-74` |
| 10 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま（9 と同じ値） | — | `:133` |
| 11 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `PKG_CTL_COMMON.START_RUN` の戻り値（`SEQ_CTL_RUN_ID.NEXTVAL`。失敗したときは NULL） | システム値 | そのまま。NULL ならエラー（30-detail-design.md の 3.2） | — | `:134,152`、`plsql/pkg_ctl_common.sql:125,135,140` |
| 12 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | そのまま | — | `:135` |

DDL の列（`ddl/04_dwh.sql:470-481`）12 列と照らし、漏れは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| `target` | 対象月の貸出だけを読み（減る）、顧客ごとに 1 行にまとめる（まとまる） | `BASE_MONTH = 対象月`、`GROUP BY CUST_NO` | `:70-72` |
| `sin` | 対象月の自己査定結果だけを読み（減る）、顧客ごとに `LOAD_SEQ` の最も大きい 1 行だけを残す（減る） | `BASE_YM = TO_CHAR(対象月, 'YYYYMM')`、`ROW_NUMBER() ... = 1` | `:83-88` |
| `prev` | 前月の行だけを読む（減る） | `BASE_MONTH = ADD_MONTHS(対象月, -1)` | `:95` |
| `base` | `target` を起点に外部結合する。`target` にいない先の自己査定結果・前月の区分は落ちる（減る）。行は増えない | `CUST_NO` の `LEFT JOIN` | `:106-110` |

### 2.2 MRT_PROVISION_BASE_M（登録、PKG_MRT_PROVISION_BASE.BUILD_BASE、`plsql/pkg_mrt_provision_base.sql:46-117`）

- **対象の行**: 対象月の `DWH_LOAN_MONTH_END` にいる債務者のうち、債務者区分に当たる引当率が対象月の末日に有る債務者 1 先 1 行。その前に、`RUN` が対象月のパーティションを切り捨てる（`:139-140`）。
- **並び順**: 指定なし。後ろの処理は並び順に頼っていない【推測】（読む側のソースはこの組の外）。
- **レイアウト**: テーブルなので該当しない。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日）） | 移送 | そのまま | — | `:103,136,151` |
| 2 | `CUST_NO` | 顧客番号 | `VARCHAR2(10)` | `DWH_LOAN_MONTH_END.CUST_NO`（顧客番号） | 移送 | 債務者ごとにまとめた値をそのまま | — | `:70,104,116` |
| 3 | `OBLIGOR_CLASS` | 債務者区分 | `VARCHAR2(2)` | `DWH_OBLIGOR_RATING.OBLIGOR_CLASS`（債務者区分（補正後））、定数 `'10'` | 編集 | 対象月の区分。その先の行が無ければ `'10'`（`NVL`） | — | `:76,80-82,105,117` |
| 4 | `LOAN_BAL` | 債権額（円） | `NUMBER(15)` | `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`（元金残高（円））、`ACCRUED_INT`（未収利息（円）） | 編集 | (1) 貸出ごとに `PRINCIPAL_BAL + ACCRUED_INT`。(2) 債務者ごとに合計（`SUM`）。丸めなし | 引当率が当たる貸出だけ | `:72,89,106` |
| 5 | `SECURED_AMT` | 保全額（円） | `NUMBER(15)` | `DWH_COLLATERAL_ALLOC.ALLOC_AMT`（充当額（円）） | 編集 | (1) 貸出ごとに対象月の充当額を合計（担保・保証の両方）。(2) 保全配分が無い貸出は 0（`NVL`）。(3) 債務者ごとに合計 | 同上 | `:63,73,90,107` |
| 6 | `UNSECURED_AMT` | 未保全額（円） | `NUMBER(15)` | `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`・`ACCRUED_INT`、`DWH_COLLATERAL_ALLOC.ALLOC_AMT` | 編集 | (1) 貸出ごとに `PRINCIPAL_BAL + ACCRUED_INT − 保全額（5 の (2)）`。(2) 債務者ごとに合計。丸めなし | 同上 | `:74-75,91,108` |
| 7 | `PROVISION_RATE` | 適用引当率 | `NUMBER(7,5)` | `MST_PROVISION_RATE.PROVISION_RATE`（引当率（小数で保持。例: 0.85% は 0.0085）） | 編集 | (1) 貸出ごとに、区分が同じで対象月の末日が適用期間に入る行の率。(2) 債務者ごとに最大値（`MAX`）。マスタの列が `NUMBER(5,2)` なので、入るのは小数 2 桁の値【推測】（30-detail-design.md の 5. の #1） | 同上 | `:92,98-100,109`、`ddl/01_mst.sql:107` |
| 8 | `PROVISION_AMT` | 引当額（円） | `NUMBER(15)` | `MST_PROVISION_RATE.RATE_BASIS`（算定基礎（1:未保全額 2:債権額））・`PROVISION_RATE`、4 の (1)、6 の (1) | 編集 | (1) 貸出ごとに、算定基礎が `'2'` なら債権額、それ以外なら未保全額を選ぶ。(2) (1) × 率。(3) `ROUND` で 0 桁に四捨五入（貸出ごと）。(4) 債務者ごとに合計。30-detail-design.md の 3.3 の「業務の規則」5・6 | 同上 | `:93-96,110` |
| 9 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | — | `:111,135,151` |
| 10 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま（9 と同じ値） | — | `:112` |
| 11 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `PKG_CTL_COMMON.START_RUN` の戻り値 | システム値 | そのまま。NULL ならエラー | — | `:113,134` |
| 12 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | そのまま | — | `:114` |

DDL の列（`ddl/05_mrt.sql:98-109`）12 列と照らし、漏れは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| `secured` | 対象月の保全配分だけを読み（減る）、貸出ごとにまとめる（まとまる） | `BASE_MONTH = 対象月`、`GROUP BY LOAN_NO` | `:65-66` |
| `loan` | 対象月の貸出だけを読む（減る）。保全配分・債務者区分は外部結合で、貸出の行は減りも増えもしない（区分は主キーで 1 先 1 行） | `BASE_MONTH = 対象月`、`LOAN_NO`・`CUST_NO` の `LEFT JOIN` | `:78-83`、`ddl/04_dwh.sql:482` |
| `loan_prov` | 引当率と内部結合する。当たる率が無い貸出は落ちる（減る）。当たる率が 2 行以上あれば貸出の行が増える（増える） | `OBLIGOR_CLASS` が同じ、`LAST_DAY(対象月) BETWEEN APPLY_FROM AND APPLY_TO` | `:98-100` |
| 最後の `SELECT` | 債務者ごとに 1 行にまとめる（まとまる） | `GROUP BY cust_no, obligor_cls` | `:116-117` |

### 2.3 MRT_OBLIGOR_MIGRATION_M（登録、PRC_MRT_OBLIGOR_MIGRATION、`plsql/prc_mrt_obligor_migration.sql:47-100`）

- **対象の行**: 前月と対象月の区分の組み合わせ（遷移元・遷移先）1 組 1 行。その前に、対象月の行を `DELETE` する（`:35-36`）。
- **並び順**: 指定なし。
- **レイアウト**: テーブルなので該当しない。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日）） | 移送 | そのまま | — | `:29,87` |
| 2 | `FROM_CLASS` | 前月の債務者区分（新規は 00） | `VARCHAR2(2)` | `DWH_OBLIGOR_RATING.OBLIGOR_CLASS`（前月。債務者区分（補正後））、定数 `'00'` | 編集 | 前月の区分。前月の行が無い先は `'00'`（`NVL`）。この値でまとめる | — | `:60,62,80,88,99` |
| 3 | `TO_CLASS` | 当月の債務者区分（解消は 99） | `VARCHAR2(2)` | `DWH_OBLIGOR_RATING.OBLIGOR_CLASS`（対象月）、定数 `'99'` | 編集 | 対象月の区分。対象月の行が無い先は `'99'`（`NVL`）。この値でまとめる | — | `:66,68,81,89,100` |
| 4 | `CUST_CNT` | 先数 | `NUMBER(9)` | `DWH_OBLIGOR_RATING` の前月・対象月の行（完全外部結合した 1 先 1 行） | 編集 | 組み合わせごとの行数（`COUNT(*)`） | — | `:79-85,90` |
| 5 | `LOAN_BAL` | 当月債権額（円） | `NUMBER(15)` | `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`（元金残高（円））・`ACCRUED_INT`（未収利息（円）） | 編集 | (1) 対象月の貸出を先ごとに `SUM(PRINCIPAL_BAL + ACCRUED_INT)`。(2) 対象月の区分が有る先の顧客番号で結合。(3) 組み合わせごとに合計。(4) 合計が NULL（遷移先 `'99'` だけの組など）なら 0（`NVL`）。丸めなし | — | `:73,82,91,97-98` |
| 6 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま | — | `:28,92` |
| 7 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま（6 と同じ値） | — | `:93` |
| 8 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `PKG_CTL_COMMON.START_RUN` の戻り値 | システム値 | そのまま。NULL ならエラー | — | `:27,94` |
| 9 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | そのまま | — | `:95` |

DDL の列（`ddl/05_mrt.sql:129-137`）9 列と照らし、漏れは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| `prev_r`・`curr_r` | それぞれ前月・対象月の区分だけを読む（減る） | `BASE_MONTH = 前月` / `= 対象月` | `:62,68` |
| `cust_bal` | 対象月の貸出を顧客ごとにまとめる（まとまる） | `GROUP BY CUST_NO` | `:75-76` |
| `pair` | 前月と対象月を完全外部結合し、どちらかにいる先を 1 先 1 行にする（増える：片方にしかいない先も残る） | `CUST_NO` の `FULL OUTER JOIN` | `:83-85` |
| 最後の `SELECT` | 債権額を外部結合し（行は変わらない）、組み合わせごとにまとめる（まとまる） | `curr_cust_no` の `LEFT JOIN`、`GROUP BY from_cls, to_cls` | `:97-100` |

### 2.4 CTL_JOB_RUN（登録・更新、3 本の入口から PKG_CTL_COMMON 経由、`plsql/pkg_ctl_common.sql:126-132,153-158,176-180`）

- **対象の行**: 1 回の実行で 1 行。`START_RUN` が登録し、正常なら `END_RUN`、異常なら `FAIL_RUN` が同じ行を更新する。
- **並び順・レイアウト**: 該当しない。
- 書くのは `PKG_CTL_COMMON` だが、この組が渡す値で決まる項目がある。値を渡す所: `plsql/pkg_obligor_rating.sql:152,170,174`、`plsql/pkg_mrt_provision_base.sql:134,165,169`、`plsql/prc_mrt_obligor_migration.sql:27,105,109`。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `RUN_ID` | 実行ID | `NUMBER(12)` | `SEQ_CTL_RUN_ID.NEXTVAL` | システム値 | 登録のとき。更新では変更なし | — | `plsql/pkg_ctl_common.sql:125,130` |
| 2 | `PROGRAM_ID` | プログラムID | `VARCHAR2(30)` | 定数 `c_program_id`（`'PKG_OBLIGOR_RATING'` / `'PKG_MRT_PROVISION_BASE'` / `'PRC_MRT_OBLIGOR_MIGRATION'`） | 固定値 → 編集 | 先頭 30 文字（`SUBSTR`）。更新では変更なし | — | `plsql/pkg_ctl_common.sql:123,130` |
| 3 | `JOB_ID` | ジョブID | `VARCHAR2(30)` | 引数 `p_job_id` | 移送 → 編集 | 先頭 30 文字（`SUBSTR`）。更新では変更なし | — | `plsql/pkg_ctl_common.sql:130` |
| 4 | `PROC_DATE` | 処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | 登録のとき。更新では変更なし | — | `plsql/pkg_ctl_common.sql:130` |
| 5 | `START_TS` | 開始日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | 登録のとき。更新では変更なし | — | `plsql/pkg_ctl_common.sql:130` |
| 6 | `END_TS` | 終了日時 | `TIMESTAMP` | NULL → `SYSTIMESTAMP` | 固定値 → システム値（更新） | 登録は NULL。`END_RUN`・`FAIL_RUN` で `SYSTIMESTAMP` | — | `plsql/pkg_ctl_common.sql:131,155,178` |
| 7 | `STATUS` | 状態（R:実行中 N:正常 E:異常） | `VARCHAR2(1)` | 定数 `'R'` → `'N'` / `'E'` | 固定値 → 固定値（更新） | 登録は `'R'`。正常なら `'N'`、異常なら `'E'` | 正常 / 異常 | `plsql/pkg_ctl_common.sql:131,154,177` |
| 8 | `IN_CNT` | 入力件数 | `NUMBER(12)` | NULL → この組の `v_in_cnt` | 固定値 → 編集（更新） | 登録は NULL。`END_RUN` で入力件数。`PKG_OBLIGOR_RATING` は当月の `STG_SIN_RATING` の行数、`PKG_MRT_PROVISION_BASE` は当月の `DWH_LOAN_MONTH_END` の行数、`PRC_MRT_OBLIGOR_MIGRATION` は前月・当月の `DWH_OBLIGOR_RATING` の行数（どれも `COUNT(*)`）。異常のときは NULL のまま | 正常のとき | `plsql/pkg_obligor_rating.sql:161-164`、`plsql/pkg_mrt_provision_base.sql:143-148`、`plsql/prc_mrt_obligor_migration.sql:39-42`、`plsql/pkg_ctl_common.sql:156` |
| 9 | `OUT_CNT` | 出力件数 | `NUMBER(12)` | NULL → この組の `v_out_cnt` | 固定値 → 編集（更新） | 登録は NULL。`END_RUN` で登録した行数（`SQL%ROWCOUNT`）。異常のときは NULL のまま | 正常のとき | `plsql/pkg_obligor_rating.sql:138`、`plsql/pkg_mrt_provision_base.sql:119`、`plsql/prc_mrt_obligor_migration.sql:102`、`plsql/pkg_ctl_common.sql:157` |
| 10 | `MESSAGE` | メッセージ | `VARCHAR2(1000)` | NULL → `SQLERRM` | 固定値 → システム値 → 編集（更新） | 登録は NULL。`FAIL_RUN` でエラーメッセージの先頭 1000 文字。正常のときは NULL のまま | 異常のとき | `plsql/pkg_ctl_common.sql:131,179`、`plsql/pkg_obligor_rating.sql:174` |

DDL の列（`ddl/02_ctl.sql:28-37`）10 列と照らし、漏れは無い。`START_RUN` が失敗したときは行が登録されず、`END_RUN`・`FAIL_RUN` の更新はどの行にも当たらない（30-detail-design.md の 3.2）。

### 2.5 CTL_ERROR_LOG（登録、PKG_CTL_COMMON.LOG_ERROR 経由、`plsql/pkg_ctl_common.sql:219-225`）

- **対象の行**: `LOG_ERROR` の呼び出し 1 回で 1 行。この組から呼ばれるのは次の 4 つである。

  | 記録する所 | 重要度 | コード | メッセージ | 対象キー | いつ | 根拠 |
  |---|---|---|---|---|---|---|
  | `PKG_PARTITION_UTIL.EXEC_DDL`（2 本のパッケージの `ENSURE_PARTITION`・`TRUNCATE_FOR`） | `'I'` | `'PRT001'` | 実行する文（`LOCK TABLE ...`、`ALTER TABLE ... TRUNCATE PARTITION ...`） | NULL | 文を実行する前に毎回 | `plsql/pkg_partition_util.sql:47,68` |
  | `PKG_PARTITION_UTIL.TRUNCATE_FOR` | `'I'` | `'PRT001'` | `パーティションなし（切り捨て省略）` | `<表名> <対象月 YYYY-MM-DD>` | ORA-02149 のとき | `plsql/pkg_partition_util.sql:96-97` |
  | `PKG_MRT_PROVISION_BASE.RUN` | `'W'` | `'PRV001'` | `引当率が見つからない債務者区分があります。対象外の債務者数=<月末残高の債務者数 − 登録した債務者数>` | `BASE_MONTH=<対象月 YYYYMM>` | 登録した債務者数が少ないとき | `plsql/pkg_mrt_provision_base.sql:154-162` |
  | `PKG_CTL_COMMON.FAIL_RUN`（3 本の例外部） | `'E'` | `SQLERRM` が `ORA-` で始まれば先頭 9 文字、それ以外は `'FAIL'` | `SQLERRM` | NULL | 異常のとき | `plsql/pkg_ctl_common.sql:183-188` |

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `LOG_ID` | ログID | `NUMBER(12)` | `SEQ_CTL_LOG_ID.NEXTVAL` | システム値 | そのまま | — | `plsql/pkg_ctl_common.sql:222` |
| 2 | `RUN_ID` | 実行ID | `NUMBER(12)` | 渡された実行 ID。NULL なら `g_run_id`（`START_RUN` の実行 ID） | システム値 → 編集 | `NVL(p_run_id, g_run_id)`。`PKG_PARTITION_UTIL` からは NULL が渡るので `g_run_id` | — | `plsql/pkg_ctl_common.sql:214,222` |
| 3 | `PROGRAM_ID` | プログラムID | `VARCHAR2(30)` | `g_program_id`（`START_RUN` に渡した `c_program_id`） | 固定値 → 編集 | `NVL(g_program_id, 'UNKNOWN')` | — | `plsql/pkg_ctl_common.sql:216,222` |
| 4 | `LOG_TS` | 記録日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | そのまま | — | `plsql/pkg_ctl_common.sql:208,222` |
| 5 | `SEVERITY` | 重要度（I:情報 W:警告 E:エラー） | `VARCHAR2(1)` | 上の表の重要度 | 固定値 → 編集 | 先頭 1 文字 | — | `plsql/pkg_ctl_common.sql:223` |
| 6 | `ERR_CODE` | エラーコード | `VARCHAR2(10)` | 上の表のコード | 固定値（`FAIL_RUN` はシステム値 → 編集） | 先頭 10 文字 | — | `plsql/pkg_ctl_common.sql:223` |
| 7 | `ERR_MSG` | エラーメッセージ | `VARCHAR2(4000)` | 上の表のメッセージ | 編集 | 先頭 4000 文字 | — | `plsql/pkg_ctl_common.sql:224` |
| 8 | `KEY_INFO` | 対象キー | `VARCHAR2(400)` | 上の表の対象キー | 編集 | 先頭 400 文字 | — | `plsql/pkg_ctl_common.sql:224` |

DDL の列（`ddl/02_ctl.sql:96-103`）8 列と照らし、漏れは無い。

### 2.6 /cdwh/log/cdwh_<処理日>.log（ファイル出力、PKG_CTL_COMMON.LOG_ERROR 経由、`plsql/pkg_ctl_common.sql:233-243`）

- **対象の行**: 2.5 と同じ呼び出し 1 回で 1 行。
- **並び順**: 書いた順（追記）。
- **レイアウト**: タブ区切り、囲みなし、見出し・トレーラーなし。`UTL_FILE.FOPEN(..., 'a', 32767)` で追記し、ファイルが無ければ作られる【推測】（製品の標準の動きとして）。ファイル名は `cdwh_` ＋ 処理日の `YYYYMMDD` ＋ `.log`。置き場所は `DIR_CDWH_LOG` = `/cdwh/log`（`ddl/00_directory.sql:12`）。文字コード・改行は【不明】（データベースとサーバーの設定による）。書けなかったときは `DBMS_OUTPUT` に出すだけで処理は続く（`plsql/pkg_ctl_common.sql:244-250`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1 項目め | 記録日時【推測】 | 文字 | `SYSTIMESTAMP` | システム値 → 編集 | `TO_CHAR(..., 'YYYY-MM-DD HH24:MI:SS.FF3')` | — | `plsql/pkg_ctl_common.sql:235` |
| 2 | 2 項目め | プログラムID【推測】 | 文字 | 2.5 の 3 と同じ | 固定値 → 編集 | 2.5 の 3 と同じ | — | `:236` |
| 3 | 3 項目め | 重要度【推測】 | 文字 | 2.5 の上の表の重要度 | 固定値 | 切り詰めない | — | `:237` |
| 4 | 4 項目め | エラーコード【推測】 | 文字 | 2.5 の上の表のコード | 固定値（`FAIL_RUN` はシステム値 → 編集） | 切り詰めない | — | `:238` |
| 5 | 5 項目め | エラーメッセージ【推測】 | 文字 | 2.5 の上の表のメッセージ | 編集 | 先頭 4000 文字、CR と LF を空白に置き換える | — | `:239` |
| 6 | 6 項目め | 対象キー【推測】 | 文字 | 2.5 の上の表の対象キー | 編集 | 先頭 400 文字 | — | `:240` |

項目数は `v_line` を作る連結（`:235-240`）の `CHR(9)` で区切った数と照らした（6 項目）。論理名は、ソースのコメント「日時 TAB プログラムID TAB 重要度 TAB コード TAB メッセージ TAB 対象キー」（`:232`）と `CTL_ERROR_LOG` の列の論理名をもとにした【推測】。

## 3. 書き出しに使われない入力

| 入力 | 使われ方 | 根拠 |
|---|---|---|
| `STG_SIN_RATING.PROC_DATE`・`PREV_OBLIGOR_CLASS`・`ASSESSOR_ID`・`RESTRUCT_KBN`・`REMARKS` | 読まない | `plsql/pkg_obligor_rating.sql:80-86` |
| `STG_SIN_RATING.LOAD_SEQ` | 先ごとに 1 行を選ぶ並びにだけ使う | `:83-84` |
| `STG_SIN_RATING.BASE_YM` | 条件にだけ使う | `:86,164` |
| `DWH_LOAN_MONTH_END.BASE_MONTH` | 条件にだけ使う（3 本） | `plsql/pkg_obligor_rating.sql:71`、`plsql/pkg_mrt_provision_base.sql:83,148`、`plsql/prc_mrt_obligor_migration.sql:75` |
| `DWH_LOAN_MONTH_END.LOAN_NO` | 保全配分との結合にだけ使う（`PKG_MRT_PROVISION_BASE`）。件数の数え方には効く | `plsql/pkg_mrt_provision_base.sql:71,79` |
| `DWH_LOAN_MONTH_END` のそのほかの列（`BRANCH_CD`・`PRODUCT_CD`・`CORP_INDIV_KBN`・`INDUSTRY_CD`・`RATE`・`DELINQ_CLASS`・`NEW_LOAN_FLG` など） | 読まない | 3 本のソース |
| `DWH_COLLATERAL_ALLOC.BASE_MONTH`・`LOAN_NO` | 条件と結合にだけ使う。`ALLOC_KBN`・`SOURCE_NO`・`ALLOC_SEQ` は読まない | `plsql/pkg_mrt_provision_base.sql:62-66` |
| `DWH_OBLIGOR_RATING.BASE_MONTH`・`CUST_NO` | 条件と結合にだけ使う。`OBLIGOR_CLASS` 以外の列は読まない | `plsql/pkg_obligor_rating.sql:92-95`、`plsql/pkg_mrt_provision_base.sql:80-82`、`plsql/prc_mrt_obligor_migration.sql:59-68` |
| `MST_PROVISION_RATE.OBLIGOR_CLASS`・`APPLY_FROM`・`APPLY_TO` | 結合の条件にだけ使う | `plsql/pkg_mrt_provision_base.sql:99-100` |
| `MST_PROVISION_RATE.RATE_BASIS` | 率を掛ける金額を選ぶのに使う（2.2 の 8 に効く） | `:93` |

## 4. サンプルデータで確かめたこと

無し（このまとまりが読み書きするテーブルのサンプルデータは渡されていない。棚卸しの「サンプルデータ」）。

### 4.1 検算

無し（入力のデータも出力のデータも無い）。

### 4.2 データで分かったこと

無し。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 12） |
