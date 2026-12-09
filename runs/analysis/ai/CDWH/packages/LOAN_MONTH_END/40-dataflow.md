# LOAN_MONTH_END データフロー

> 対象: まとまり 11「月末の確定」。`PRC_LOAN_MONTH_END`（貸出月末残高確定。`input/CDWH/plsql/prc_loan_month_end.sql`）、`PRC_COLLATERAL_ALLOC`（保全配分。`input/CDWH/plsql/prc_collateral_alloc.sql`）、`month_check.sh`（月末判定。`input/CDWH/shell/month_check.sh`）。根拠は「ファイル名:行番号」（`plsql/`・`shell/`・`ddl/`・`jobnet/` は `input/CDWH/` の下）。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> 関連: 手順は `30-detail-design.md`、サブシステム全体のつながりは `overall/30-dataflow.md`。

## 1. このパッケージのデータの流れ

```mermaid
flowchart LR
  PD[(CTL_PROC_DATE<br/>処理日付管理)]
  JOB([p_job_id<br/>ジョブID])
  LBD[(DWH_LOAN_BALANCE_DAILY<br/>貸出残高日次)]
  LC[(DWH_LOAN_CONTRACT<br/>貸出契約)]
  MP[(MST_PRODUCT<br/>融資商品マスタ)]
  CU[(DWH_CUSTOMER<br/>顧客（履歴）)]
  DD[(DWH_DELINQUENCY_DAILY<br/>延滞状況日次)]
  CO[(DWH_COLLATERAL<br/>担保)]
  CT[(MST_COLLATERAL_TYPE<br/>担保種類マスタ)]
  GU[(DWH_GUARANTEE<br/>保証)]
  MC[month_check.sh<br/>月末判定]
  LME[PRC_LOAN_MONTH_END<br/>貸出月末残高確定]
  CAL[PRC_COLLATERAL_ALLOC<br/>保全配分]
  ME[(DWH_LOAN_MONTH_END<br/>貸出月末残高)]
  CA[(DWH_COLLATERAL_ALLOC<br/>保全配分（月次）)]
  RUN[(CTL_JOB_RUN<br/>実行管理<br/>PKG_CTL_COMMON 経由)]
  AJS([ajsentry -n<br/>CDWH_MONTH_END の登録])
  LOG[/shell_YYYYMMDD.log<br/>シェルのログ/]
  PD --> MC --> AJS
  MC --> LOG
  PD --> LME
  JOB --> LME
  LBD --> LME
  LC --> LME
  MP --> LME
  CU --> LME
  DD --> LME
  LME --> ME
  PD --> CAL
  JOB --> CAL
  ME --> CAL
  CO --> CAL
  CT --> CAL
  GU --> CAL
  CAL --> CA
  LME --> RUN
  CAL --> RUN
```

### 1.1 受け取るもの

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / 定数 / システムの値） | 使うサブプログラム | 用意する側 |
|---|---|---|---|---|
| `p_job_id` | ジョブID【推測】 | 引数 | `PRC_LOAN_MONTH_END`、`PRC_COLLATERAL_ALLOC` | `run_plsql.sh` が環境変数 `JOB_ID`（ジョブの `env=`。`M01_010` / `M01_020`）を渡す（`shell/run_plsql.sh:33,49`） |
| `CTL_PROC_DATE` | 処理日付管理 | テーブル（`PKG_CTL_COMMON.GET_PROC_DATE`・`GET_PROC_MONTH` 経由、シェルは `run_sql` で直接） | 3 つとも | `PRC_SET_PROC_DATE`（日次の `D01_010`） |
| `DWH_LOAN_BALANCE_DAILY` | 貸出残高日次 | テーブル | `PRC_LOAN_MONTH_END` | `PRC_DWH_LOAN_BALANCE`（`D06_020`） |
| `DWH_LOAN_CONTRACT` | 貸出契約 | テーブル | `PRC_LOAN_MONTH_END` | `PKG_DWH_LOAN_CONTRACT.RUN`（`D06_010`） |
| `MST_PRODUCT` | 融資商品マスタ | テーブル | `PRC_LOAN_MONTH_END` | 主管部署が保守（初期値は `00_param.sql`。棚卸しの 7.） |
| `DWH_CUSTOMER` | 顧客（履歴） | テーブル | `PRC_LOAN_MONTH_END` | `PKG_DWH_CUSTOMER.RUN`（`D05_010`） |
| `DWH_DELINQUENCY_DAILY` | 延滞状況日次 | テーブル | `PRC_LOAN_MONTH_END` | `PKG_DELINQ_CALC.RUN`（`D08_010`） |
| `DWH_LOAN_MONTH_END` | 貸出月末残高 | テーブル | `PRC_COLLATERAL_ALLOC` | このまとまりの `PRC_LOAN_MONTH_END`（`M01_010`） |
| `DWH_COLLATERAL` | 担保 | テーブル | `PRC_COLLATERAL_ALLOC` | `PRC_DWH_COLLATERAL`（`D06_050`） |
| `MST_COLLATERAL_TYPE` | 担保種類マスタ | テーブル | `PRC_COLLATERAL_ALLOC` | 主管部署が保守（初期値は `plsql/00_param.sql:122-135`） |
| `DWH_GUARANTEE` | 保証 | テーブル | `PRC_COLLATERAL_ALLOC` | `PRC_DWH_GUARANTEE`（`D06_060`） |
| `PKG_CTL_COMMON.START_RUN` の戻り値 | 実行開始 | システムの値（`SEQ_CTL_RUN_ID.NEXTVAL`。失敗時は NULL。`plsql/pkg_ctl_common.sql:125,140`） | 2 本 | `PKG_CTL_COMMON` |
| `SYSTIMESTAMP` | — | システムの値 | 2 本 | Oracle |
| 定数 `c_program_id`、`c_table_name`、`'1'`、`'2'`、`'0'`、`'10'` | — | 定数 | 2 本 | ソース |

### 1.2 書き出すもの

| # | 名前 | 論理名 | 種類 | 操作（登録 / 更新 / 削除 / ファイル出力 / 戻り値） | サブプログラム | 項目数 | 受け取る側 |
|---:|---|---|---|---|---|---:|---|
| 1 | `DWH_LOAN_MONTH_END` | 貸出月末残高 | テーブル（月のパーティション） | 削除（対象月のパーティションを切り捨て）→ 登録 | `PRC_LOAN_MONTH_END` | 18 | `PRC_COLLATERAL_ALLOC`、`PKG_OBLIGOR_RATING`、`PKG_MRT_PROVISION_BASE`、`PKG_RPT_RISK_LOAN`、`PRC_MRT_*` の 6 本（棚卸しの 6.） |
| 2 | `DWH_COLLATERAL_ALLOC` | 保全配分（月次） | テーブル（月のパーティション） | 削除（対象月のパーティションを切り捨て）→ 登録 | `PRC_COLLATERAL_ALLOC` | 10 | `PKG_MRT_PROVISION_BASE.BUILD_BASE`、`PRC_MRT_LARGE_EXPOSURE`（棚卸しの 6.） |
| 3 | `PKG_CTL_COMMON` への引数（実行の記録） | 実行管理 | サブプログラムへの引数（`PKG_CTL_COMMON` が `CTL_JOB_RUN`・`CTL_ERROR_LOG` に書く） | 戻り値（外へ渡す値） | 2 本 | 7 | `day_end.sh`（`CTL_JOB_RUN` を数える）、運用担当 |
| 4 | `/cdwh/log/shell_YYYYMMDD.log` と標準出力 | シェルのログ【推測】 | ファイル | ファイル出力（追記） | `month_check.sh` | 4 | JP1/AJS3（標準出力）、運用担当 |
| 5 | `ajsentry` の呼び出し | 月末処理の登録【推測】 | コマンドの引数 | 戻り値（外へ渡す値） | `month_check.sh` | 2 | JP1/AJS3（`CDWH_MONTH_END` が動く） |

パーティションの切り捨ては `PKG_PARTITION_UTIL` に表名と対象月を渡して行う（`plsql/prc_loan_month_end.sql:48-49`、`plsql/prc_collateral_alloc.sql:38-39`）。`run_plsql.sh` が書く実行ログ（`/cdwh/log/<プログラムID>_YYYYMMDD_HHMMSS.log`）はシェルの出力で、PL/SQL の 2 本は `DBMS_OUTPUT` に何も出さない（自分の行に `PUT_LINE` は無い）。

## 2. 書き出すものごとの移送と編集

### 2.1 DWH_LOAN_MONTH_END（登録、PRC_LOAN_MONTH_END、`plsql/prc_loan_month_end.sql:61-116`）

- **対象の行**: 基準日（処理日）の `DWH_LOAN_BALANCE_DAILY`（貸出残高日次）の行のうち、`DWH_LOAN_CONTRACT`（貸出契約）がある貸出で、「元金残高 0 かつ契約状態が `'10'` 以外」でないもの。貸出 1 件 1 行（:104-116）。登録の前に対象月のパーティションを空にする（:49）。
- **並び順**: 指定なし。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日）（`GET_PROC_DATE` → `v_base_date`） | 編集 | `TRUNC(v_base_date, 'MM')` で月初日にする（`v_base_month`）。`PROC_MONTH` と同じであることを確かめた後の値 | — | `plsql/prc_loan_month_end.sql:37-38,40,62,81` |
| 2 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` | `DWH_LOAN_BALANCE_DAILY.LOAN_NO`（貸出番号） | 移送 | — | — | :63,82 |
| 3 | `CUST_NO` | 顧客番号 | `VARCHAR2(10)` | `DWH_LOAN_CONTRACT.CUST_NO`（顧客番号。`NUMBER(10)`） | 編集 | `TO_CHAR` で書式なしに文字にし、`LPAD(..., 10, '0')` で左に 0 を詰めて 10 桁にする | — | :64,83 |
| 4 | `BRANCH_CD` | 取扱店番 | `VARCHAR2(4)` | `DWH_LOAN_CONTRACT.BRANCH_CD`（取扱店番） | 移送 | — | — | :65,84 |
| 5 | `PRODUCT_CD` | 融資商品コード | `VARCHAR2(6)` | `DWH_LOAN_CONTRACT.PRODUCT_CD`（融資商品コード） | 移送 | — | — | :66,85 |
| 6 | `CORP_INDIV_KBN` | 法人個人区分 | `VARCHAR2(1)` | `MST_PRODUCT.CORP_INDIV_KBN`（法人個人区分（1:法人 2:個人）） | 移送 | 商品の区分を写す（顧客の `CUST_KBN`（個人法人区分）ではない） | — | :67,86,107-108 |
| 7 | `INDUSTRY_CD` | 業種コード | `VARCHAR2(4)` | `DWH_CUSTOMER.INDUSTRY_CD`（業種コード）（`CURRENT_FLG = '1'` の行） | 移送 | 外部結合で、現在の行が無い顧客は NULL | 顧客番号を 10 桁にして一致、現在の行 | :68,87,109-111 |
| 8 | `PRINCIPAL_BAL` | 元金残高（円） | `NUMBER(15)` | `DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL`（元金残高（円）） | 移送 | — | — | :69,88 |
| 9 | `ACCRUED_INT` | 未収利息（円） | `NUMBER(15)` | `DWH_LOAN_BALANCE_DAILY.ACCRUED_INT`（未収利息（円）） | 移送 | — | — | :70,89 |
| 10 | `RATE` | 適用金利（%） | `NUMBER(7,5)` | `DWH_LOAN_CONTRACT.RATE`（適用金利（%）） | 移送 | — | — | :71,90 |
| 11 | `DELINQ_CLASS` | 延滞区分 | `VARCHAR2(1)` | `DWH_DELINQUENCY_DAILY.DELINQ_CLASS`（延滞区分）（基準日の行） | 編集 | 外部結合で行が無ければ `NVL` で `'0'` | 基準日・貸出番号で一致 | :72,91,112-114 |
| 12 | `DELINQ_3M_FLG` | 三月以上延滞フラグ | `CHAR(1)` | `DWH_DELINQUENCY_DAILY.DELINQ_3M_FLG`（三月以上延滞フラグ（1:該当）） | 編集 | 同上（行が無ければ `'0'`） | 同上 | :73,92,112-114 |
| 13 | `RESTRUCT_FLG` | 条件変更フラグ | `CHAR(1)` | `DWH_LOAN_CONTRACT.RESTRUCT_FLG`（条件変更フラグ（1:貸出条件緩和あり）） | 移送 | — | — | :74,93 |
| 14 | `NEW_LOAN_FLG` | 当月新規実行フラグ | `CHAR(1)` | `DWH_LOAN_CONTRACT.CONTRACT_DATE`（契約日）、`v_base_month` | 編集 | 契約日が `v_base_month` 以上かつ `ADD_MONTHS(v_base_month, 1)` 未満なら `'1'`、それ以外（NULL を含む）は `'0'`（`30-detail-design.md` の 3.1 の判定表） | — | :75,94-99 |
| 15 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日）（`v_base_date`） | 移送 | — | — | :76,100 |
| 16 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | 同上 | 移送 | — | — | :77,101 |
| 17 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `START_RUN` の戻り値（`v_run_id`。`SEQ_CTL_RUN_ID.NEXTVAL`） | システム値 | `START_RUN` が失敗すると NULL で、列が `NOT NULL` なので ORA-01400 になる（`30-detail-design.md` の 5. の #2） | — | :78,102、`plsql/pkg_ctl_common.sql:125` |
| 18 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | `TIMESTAMP` 列に入る | — | :79,103 |

DDL の列は 18（`ddl/04_dwh.sql:502-519`）で、`INSERT` の列の並び 18（:62-79）と値の並び 18（:81-103）を 1 つずつ対にして照らし、順と数が合うことを確かめた。既定値・値なしの列は無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 減る | `DWH_LOAN_BALANCE_DAILY` を基準日の行に絞る | :115 |
| 2 | 減る | `DWH_LOAN_CONTRACT` との内部結合。契約の無い残高の行は落ちる | :105-106 |
| 3 | 変わらない | `MST_PRODUCT` との内部結合（外部キーがあるので落ちない。`ddl/04_dwh.sql:134`） | :107-108 |
| 4 | 変わらない（増えうる） | `DWH_CUSTOMER` との外部結合。現在の行が 1 顧客に 2 行あれば増え、主キー違反になる | :109-111 |
| 5 | 変わらない | `DWH_DELINQUENCY_DAILY` との外部結合（基準日・貸出番号が主キー） | :112-114 |
| 6 | 減る | 元金残高 0 かつ契約状態 `'10'` 以外を外す | :116 |

入力件数 `v_in_cnt` は段 1 の行数（:52-55）、出力件数 `v_out_cnt` は段 6 の後の行数（:118）で、差は段 2 と段 6 で落ちた行の数になる。

### 2.2 DWH_COLLATERAL_ALLOC（登録、PRC_COLLATERAL_ALLOC、`plsql/prc_collateral_alloc.sql:53-161`）

- **対象の行**: 対象月の `DWH_LOAN_MONTH_END` の貸出に付く担保（`DWH_COLLATERAL`）と、保証会社の保証（`DWH_GUARANTEE` の `GUARANTOR_KBN = '1'` で、対象月の暦の末日に有効なもの）のうち、充当額が 0 より大きいもの。担保 1 件・保証 1 件ごとに 1 行（:143-161）。登録の前に対象月のパーティションを空にする（:39）。
- **並び順**: 指定なし。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_MONTH` | 基準月（月初日） | `DATE` | `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））（`GET_PROC_MONTH` → `v_base_month`） | 移送 | — | — | `plsql/prc_collateral_alloc.sql:32,54,150` |
| 2 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` | `DWH_LOAN_MONTH_END.LOAN_NO`（貸出番号）（`claim.loan_no`） | 移送 | — | — | :55,67,74,101,117,136,144,147,151 |
| 3 | `ALLOC_KBN` | 充当区分（1:担保 2:保証） | `VARCHAR2(1)` | 定数 | 固定値 | 担保の行は `'1'`、保証の行は `'2'` | 担保 / 保証 | :56,144,147,152 |
| 4 | `SOURCE_NO` | 担保番号または保証番号 | `VARCHAR2(12)` | 担保の行: `DWH_COLLATERAL.COLLATERAL_NO`（担保番号）。保証の行: `DWH_GUARANTEE.GUARANTEE_NO`（保証番号） | 移送 | — | 担保 / 保証 | :57,76,119,153 |
| 5 | `ALLOC_SEQ` | 充当順 | `NUMBER(3)` | 担保の行: `MST_COLLATERAL_TYPE.PRIORITY`（保全充当順位）、`DWH_COLLATERAL.COLLATERAL_NO`。保証の行: `DWH_GUARANTEE.GUARANTEE_NO` | 編集 | 担保: 貸出ごとに `PRIORITY` 昇順、`COLLATERAL_NO` 昇順に `ROW_NUMBER()` で 1 から振る。保証: 貸出ごとに `GUARANTEE_NO` 昇順に 1 から振る。どちらも充当額 0 の行を含めて振った後で 0 の行を外すので、番号が飛ぶことがある | 担保 / 保証 | :58,92-93,121-122,154,161 |
| 6 | `ALLOC_AMT` | 充当額（円） | `NUMBER(15)` | 担保の行: `DWH_LOAN_MONTH_END.PRINCIPAL_BAL`（元金残高（円））・`ACCRUED_INT`（未収利息（円））、`DWH_COLLATERAL.APPRAISAL_AMT`（評価額（円））・`SENIOR_CLAIM_AMT`（先順位債権額（円））、`MST_COLLATERAL_TYPE.HAIRCUT_RATE`（掛目（評価額に乗じる率。例: 70% は 0.7000））。保証の行: 上の債権額と担保の充当額の合計、`DWH_GUARANTEE.GUARANTEE_AMT`（保証金額（円）） | 編集 | 担保は `30-detail-design.md` の 3.2 の計算 1〜7（債権額 = 元金残高＋未収利息。処分可能見込額 = `FLOOR(GREATEST(NVL(評価額,0)×掛目 − NVL(先順位債権額,0), 0))`。充当額 = `LEAST(処分可能見込額, GREATEST(債権額 − 前の担保の処分可能見込額の合計, 0))`）。保証は同じ節の計算 8〜13（残り = 債権額 − 担保の充当額の合計（無ければ 0）。充当額 = `LEAST(NVL(保証金額,0), GREATEST(残り − 前の保証の保証金額の合計, 0))`）。0 以下の行は登録しない | 担保 / 保証 | :59,68,78-79,94-96,104-105,111,118,120,123-125,139-140,155,161 |
| 7 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日）（`v_proc_date`） | 移送 | — | — | :31,60,156 |
| 8 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | 同上 | 移送 | — | — | :31,61,157 |
| 9 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `START_RUN` の戻り値（`v_run_id`。`SEQ_CTL_RUN_ID.NEXTVAL`） | システム値 | 2.1 の #17 と同じ（失敗時は NULL で ORA-01400） | — | :30,62,158 |
| 10 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | — | — | :63,159 |

DDL の列は 10（`ddl/04_dwh.sql:546-555`）で、`INSERT` の列の並び 10（:54-63）と値の並び 10（:150-159）を 1 つずつ対にして照らし、順と数が合うことを確かめた。`all_alloc` の 2 つの `SELECT` の列の並び（`loan_no, alloc_kbn, source_no, alloc_order, alloc_amt`。:144、:147）も同じ順である。既定値・値なしの列は無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 減る | `DWH_LOAN_MONTH_END` を対象月の行に絞る（貸出 1 件 1 行の `claim`） | :69-70 |
| 2 | 増える / 減る（担保） | `DWH_COLLATERAL` と `LOAN_NO` で内部結合。担保 1 件 1 行になり、担保の無い貸出は担保の行を持たない | :81-82 |
| 3 | 変わらない（担保） | `MST_COLLATERAL_TYPE` と内部結合（`DWH_COLLATERAL` に外部キーがあるので落ちない。`ddl/04_dwh.sql:356`） | :83-84 |
| 4 | まとまる（担保） | 貸出ごとに担保の充当額を合計（`col_total`） | :108-114 |
| 5 | 増える / 減る（保証） | `DWH_GUARANTEE` と内部結合。保証会社（`'1'`）で、対象月の暦の末日に有効な保証だけ、保証 1 件 1 行 | :127-131 |
| 6 | 変わらない（保証） | `col_total` と外部結合（担保の無い貸出は合計 0 として扱う） | :118,132-133 |
| 7 | 増える | 担保の行と保証の行を `UNION ALL` で並べる | :143-149 |
| 8 | 減る | 充当額が 0 以下の行を外す | :161 |

入力件数 `v_in_cnt` は段 1 の行数（貸出の数。:42-45）、出力件数 `v_out_cnt` は段 8 の後の行数（担保・保証の数。:163）で、単位が違う。

### 2.3 PKG_CTL_COMMON への引数（戻り値として外へ渡す値、2 本、`plsql/prc_loan_month_end.sql:30,121,125`、`plsql/prc_collateral_alloc.sql:30,166,170`）

- **対象の行**: 実行 1 回ごとに `START_RUN` を 1 回、正常なら `END_RUN`、例外なら `FAIL_RUN` を 1 回呼ぶ。`CTL_JOB_RUN`（実行管理）のどの列に入るかは `PKG_CTL_COMMON` の側の処理（`plsql/pkg_ctl_common.sql:126-132,153-158,176-180`）で、このまとまりの範囲は渡す値までとする。
- **並び順**: 無し。
- **レイアウト**: 無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `START_RUN` の `p_program_id` | プログラムID【推測】 | `VARCHAR2` | 定数 `c_program_id`（`'PRC_LOAN_MONTH_END'` / `'PRC_COLLATERAL_ALLOC'`） | 固定値 | — | 開始時 | `plsql/prc_loan_month_end.sql:21,30`、`plsql/prc_collateral_alloc.sql:20,30` |
| 2 | `START_RUN` の `p_job_id` | ジョブID【推測】 | `VARCHAR2` | 引数 `p_job_id` | 移送 | — | 開始時 | 同上 |
| 3 | `END_RUN` の `p_run_id` | 実行ID【推測】 | `NUMBER` | `START_RUN` の戻り値 | システム値 | — | 正常時 | `plsql/prc_loan_month_end.sql:121`、`plsql/prc_collateral_alloc.sql:166` |
| 4 | `END_RUN` の `p_in_cnt` | 入力件数【推測】 | `NUMBER` | `PRC_LOAN_MONTH_END`: 基準日の `DWH_LOAN_BALANCE_DAILY` の行。`PRC_COLLATERAL_ALLOC`: 対象月の `DWH_LOAN_MONTH_END` の行 | 編集 | `COUNT(*)` で数える | 正常時 | `plsql/prc_loan_month_end.sql:52-55`、`plsql/prc_collateral_alloc.sql:42-45` |
| 5 | `END_RUN` の `p_out_cnt` | 出力件数【推測】 | `NUMBER` | `INSERT` の行数 | 編集 | `SQL%ROWCOUNT` | 正常時 | `plsql/prc_loan_month_end.sql:118`、`plsql/prc_collateral_alloc.sql:163` |
| 6 | `FAIL_RUN` の `p_run_id` | 実行ID【推測】 | `NUMBER` | `START_RUN` の戻り値 | システム値 | — | 例外時 | `plsql/prc_loan_month_end.sql:125`、`plsql/prc_collateral_alloc.sql:170` |
| 7 | `FAIL_RUN` の `p_message` | メッセージ【推測】 | `VARCHAR2` | `SQLERRM` | システム値 | — | 例外時 | 同上 |

#### 行の絞り込みと単位の変わり目

無し。

### 2.4 シェルのログ（ファイル出力、month_check.sh、`shell/month_check.sh:24,30,34,38`）

- **対象の行**: `log_msg` を呼ぶたびに 1 行。フラグを読めないとき（:24）、登録するとき（:30）、登録できないとき（:34）、月末営業日でないとき（:38）。1 回の実行で 1〜2 行。
- **並び順**: 書いた順。
- **レイアウト**: `log_msg` が `"<日時> [<重要度>] <シェル名> <メッセージ>"` の 1 行を標準出力（JP1/AJS3 が受け取る）に出し、`${CDWH_LOG}/shell_$(date '+%Y%m%d').log`（`/cdwh/log/shell_YYYYMMDD.log`）に追記する（`>>`）。ログファイルに書けないときのエラーは捨てる（`2>/dev/null`）（`shell/batch.env:40,68-75`）。日付は `date` の日付で、処理日ではない。区切りは空白。文字コードは【不明】（`NLS_LANG=JAPANESE_JAPAN.AL32UTF8` は Oracle の設定で、シェルの文字コードは決めない。`shell/batch.env:19`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1 項目め | 日時【推測】 | 文字 19 桁 | `date` コマンド | システム値 → 編集 | `'+%Y-%m-%d %H:%M:%S'` の形にする | — | `shell/batch.env:72` |
| 2 | 2 項目め | 重要度【推測】 | 文字 | 定数 `E` / `I` | 固定値 → 編集 | `[` と `]` で囲む | — | `shell/batch.env:72`、`shell/month_check.sh:24,30,34,38` |
| 3 | 3 項目め | シェル名【推測】 | 文字 | 定数 `PROG_NAME=month_check.sh` | 固定値 | — | — | `shell/month_check.sh:16`、`shell/batch.env:72` |
| 4 | 4 項目め | メッセージ【推測】 | 文字 | 定数の文と、変数 `FLG`・`MONTH_END_UNIT`・`RC` | 固定値 / 編集 | :24 は `月末フラグを読めません（<FLG>）`、:30 は `月末営業日のため月末処理を即時実行登録します（/CDWH/CDWH_MONTH_END）`、:34 は `月末処理を即時実行登録できません（/CDWH/CDWH_MONTH_END、RC=<終了コード>）`、:38 は `月末営業日ではありません` | どの場合か | `shell/month_check.sh:24,30,34,38` |

#### 行の絞り込みと単位の変わり目

無し。

### 2.5 ajsentry の呼び出し（戻り値として外へ渡す値、month_check.sh、`shell/month_check.sh:31`）

- **対象の行**: `MONTH_END_FLG = '1'` のときだけ、1 回呼ぶ（:29-31）。
- **並び順**: 無し。
- **レイアウト**: 無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1 番目の引数 `-n` | 【不明】（見出しは「即時実行登録」） | 文字 | 定数 | 固定値 | — | フラグ `'1'` | `shell/month_check.sh:31` |
| 2 | 2 番目の引数 | 登録するユニット【推測】 | 文字 | 定数 `MONTH_END_UNIT=/CDWH/CDWH_MONTH_END` | 固定値 | — | フラグ `'1'` | `shell/month_check.sh:19,31` |

#### 行の絞り込みと単位の変わり目

無し。

## 3. 書き出しに使われない入力

| 入力 | 使われ方 |
|---|---|
| `CTL_PROC_DATE.PROC_MONTH`（`PRC_LOAN_MONTH_END`） | 月末営業日かの判定にだけ使う（`plsql/prc_loan_month_end.sql:40`）。登録する値は処理日から作る |
| `CTL_PROC_DATE.MONTH_END_FLG`（`month_check.sh`） | 登録するかの判定にだけ使う（`shell/month_check.sh:22,29`） |
| `DWH_LOAN_CONTRACT.STATUS_CD`（契約状態（10:実行中 90:完済 99:取消）） | 対象外にする条件にだけ使う（`plsql/prc_loan_month_end.sql:116`） |
| `DWH_LOAN_CONTRACT.LOAN_NO`、`MST_PRODUCT.PRODUCT_CD`、`DWH_CUSTOMER.CUST_NO`・`CURRENT_FLG`、`DWH_DELINQUENCY_DAILY.BASE_DATE`・`LOAN_NO`、`DWH_LOAN_BALANCE_DAILY.BASE_DATE` | 結合と絞り込みの条件にだけ使う（:104-115） |
| `DWH_COLLATERAL.LOAN_NO`、`COLLATERAL_TYPE_CD`（担保種類コード）、`MST_COLLATERAL_TYPE.COLLATERAL_TYPE_CD` | 結合の条件にだけ使う（`plsql/prc_collateral_alloc.sql:81-84`） |
| `DWH_GUARANTEE.LOAN_NO`、`GUARANTOR_KBN`、`EFF_FROM`（保証開始日）、`EFF_TO`（保証終了日） | 結合と絞り込みの条件にだけ使う（:127-131） |
| `DWH_COLLATERAL.PRIORITY_RANK`（順位）、`APPRAISAL_DATE`（評価日）ほかの列 | 読まない |

## 4. サンプルデータで確かめたこと

無し（テーブルのデータが渡されていない。棚卸しの「サンプルデータ」）。

### 4.1 検算

無し。

### 4.2 データで分かったこと

無し。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 11「月末の確定」） |
