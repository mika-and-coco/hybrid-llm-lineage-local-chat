# PKG_DWH_LOAN_CONTRACT データフロー

> 対象: まとまり 5「貸出の統合」。`plsql/pkg_dwh_loan_contract.sql`、`plsql/prc_dwh_loan_balance.sql`、`plsql/prc_dwh_repay_result.sql`、`plsql/prc_dwh_repay_schedule.sql`、`plsql/prc_dwh_collateral.sql`、`plsql/prc_dwh_guarantee.sql`（`PKG_DWH_LOAN_CONTRACT`、`PRC_DWH_LOAN_BALANCE`、`PRC_DWH_REPAY_RESULT`、`PRC_DWH_REPAY_SCHEDULE`、`PRC_DWH_COLLATERAL`、`PRC_DWH_GUARANTEE`）。根拠は「ファイル名:行番号」。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> 関連: 手順は `30-detail-design.md`、サブシステム全体のつながりは `overall/30-dataflow.md`。
> 入口: この組の入口は、ジョブから渡る引数 `p_job_id`、STG_ の 6 表、`PKG_CTL_COMMON.GET_PROC_DATE` が返す処理日（`CTL_PROC_DATE.PROC_DATE`）、`PKG_CTL_COMMON.START_RUN` が返す実行 ID である。処理日は表の値を変えずに使うので「移送」、実行 ID は `START_RUN` の中でシーケンス `SEQ_CTL_RUN_ID` から取る値なので「システム値」とする（`pkg_ctl_common.sql:70-74,125`）。

## 1. このパッケージのデータの流れ

```mermaid
flowchart LR
  JOB("p_job_id<br/>ジョブID")
  PD("CTL_PROC_DATE.PROC_DATE<br/>処理日")
  RID("START_RUN の戻り値<br/>実行ID")
  S1[(STG_LN_CONTRACT<br/>貸出契約（受信）)]
  S2[(STG_LN_BALANCE<br/>貸出残高（受信）)]
  S3[(STG_LN_REPAY_RESULT<br/>返済実績（受信）)]
  S4[(STG_LN_REPAY_SCHED<br/>返済予定（受信）)]
  S5[(STG_LN_COLLATERAL<br/>担保（受信）)]
  S6[(STG_LN_GUARANTEE<br/>保証（受信）)]
  P1[PKG_DWH_LOAN_CONTRACT.RUN<br/>D06_010]
  P2[PRC_DWH_LOAN_BALANCE<br/>D06_020]
  P3[PRC_DWH_REPAY_RESULT<br/>D06_030]
  P4[PRC_DWH_REPAY_SCHEDULE<br/>D06_040]
  P5[PRC_DWH_COLLATERAL<br/>D06_050]
  P6[PRC_DWH_GUARANTEE<br/>D06_060]
  T1[(DWH_LOAN_CONTRACT<br/>貸出契約)]
  T2[(DWH_LOAN_BALANCE_WK<br/>貸出残高（交換用作業表）)]
  T3[(DWH_LOAN_BALANCE_DAILY<br/>貸出残高日次)]
  T4[(DWH_REPAY_RESULT<br/>返済実績)]
  T5[(DWH_REPAY_SCHEDULE<br/>返済予定)]
  T6[(DWH_COLLATERAL<br/>担保)]
  T7[(DWH_GUARANTEE<br/>保証)]
  CTL("PKG_CTL_COMMON へ渡す値<br/>実行の記録・ログ")
  S1 --> P1 --> T1
  S2 --> P2 --> T2
  T2 -->|パーティション交換| T3
  S3 --> P3 --> T4
  S4 --> P4
  T4 --> P4
  P4 --> T5
  S5 --> P5 --> T6
  S6 --> P6 --> T7
  JOB --> CTL
  PD --> P1
  RID --> P1
  P1 & P2 & P3 & P4 & P5 & P6 --> CTL
```

（処理日と実行 ID は 6 本すべてが使う。図では `P1` にだけ線を引いた）

### 1.1 受け取るもの

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / 定数 / システムの値） | 使うサブプログラム | 用意する側 |
|---|---|---|---|---|
| `p_job_id` | ジョブID【推測】（`CTL_JOB_RUN.JOB_ID` に入るため） | 引数 | 6 本すべて | ジョブ `D06_010`〜`D06_060` の `env="JOB_ID=…"` → `run_plsql.sh`（`jobnet/CDWH_DAILY.txt:307,320,333,346,359,372`、`shell/run_plsql.sh:33,49`） |
| `CTL_PROC_DATE.PROC_DATE` | 処理日 | テーブル（`PKG_CTL_COMMON.GET_PROC_DATE` で読む） | 6 本すべて | `PRC_SET_PROC_DATE`（ジョブ `D01_010`。棚卸しの 3.） |
| `START_RUN` の戻り値 | 実行ID | システムの値（`SEQ_CTL_RUN_ID.NEXTVAL`。失敗すると NULL） | 6 本すべて | `PKG_CTL_COMMON.START_RUN`（`pkg_ctl_common.sql:125,135,140`） |
| `SYSTIMESTAMP` | — | システムの値 | 6 本すべて（更新日時） | Oracle |
| `STG_LN_CONTRACT` | 貸出契約（受信） | テーブル | `RUN` | `load_loan.sh`（ジョブ `D03_020`）。融資システムの `ln_contract.dat`（棚卸しの 6.・7.） |
| `STG_LN_BALANCE` | 貸出残高（受信） | テーブル | `PRC_DWH_LOAN_BALANCE` | 同上（`ln_balance.dat`） |
| `STG_LN_REPAY_RESULT` | 返済実績（受信） | テーブル | `PRC_DWH_REPAY_RESULT` | 同上（`ln_repay_result.dat`） |
| `STG_LN_REPAY_SCHED` | 返済予定（受信） | テーブル | `PRC_DWH_REPAY_SCHEDULE` | 同上（`ln_repay_sched.dat`） |
| `STG_LN_COLLATERAL` | 担保（受信） | テーブル | `PRC_DWH_COLLATERAL` | 同上（`ln_collateral.dat`） |
| `STG_LN_GUARANTEE` | 保証（受信） | テーブル | `PRC_DWH_GUARANTEE` | 同上（`ln_guarantee.dat`） |
| `DWH_REPAY_RESULT` | 返済実績 | テーブル | `PRC_DWH_REPAY_SCHEDULE`（読む） | この組の `PRC_DWH_REPAY_RESULT`（ジョブ `D06_030`。前日までの分を含む） |
| `DWH_REPAY_SCHEDULE` | 返済予定 | テーブル | `PRC_DWH_REPAY_SCHEDULE`（2 回目の `MERGE` のもととして読む） | この組の `PRC_DWH_REPAY_SCHEDULE` 自身 |
| `c_program_id`（各本）、`'I'`、`'LNC001'` など | — | 定数 | 6 本すべて（実行の記録・ログ） | ソース |

### 1.2 書き出すもの

| # | 名前 | 論理名 | 種類 | 操作（登録 / 更新 / 削除 / ファイル出力 / 戻り値） | サブプログラム | 項目数 | 受け取る側 |
|---:|---|---|---|---|---|---:|---|
| 1 | `DWH_LOAN_CONTRACT` | 貸出契約 | テーブル | 登録・更新（`MERGE`） | `RUN` | 17 | `PKG_DELINQ_CALC.CALC_DELINQUENCY`、`PRC_DELINQ_HISTORY`、`PRC_LOAN_MONTH_END`、`PRC_MRT_BRANCH_KPI`、`PRC_MRT_CUSTOMER_EXPOSURE`、`PRC_MRT_DELINQ_SUMMARY_M`、`PRC_MRT_LOAN_PORTFOLIO_M`、ビュー `V_LOAN_CURRENT`（棚卸しの 6.） |
| 2 | `DWH_LOAN_BALANCE_WK` | 貸出残高（交換用作業表） | テーブル | 削除（`TRUNCATE`）・登録 | `PRC_DWH_LOAN_BALANCE` | 10 | 3 の交換の相手（交換の後は前の当日パーティションの行が入る） |
| 3 | `DWH_LOAN_BALANCE_DAILY` | 貸出残高日次 | テーブル（日のパーティション） | 当日パーティションの入れ替え（パーティション交換） | `PRC_DWH_LOAN_BALANCE`（`PKG_PARTITION_UTIL.EXCHANGE_FOR` を呼ぶ） | 10 | `PRC_LOAN_MONTH_END`、`PRC_MRT_CUSTOMER_EXPOSURE`、`PRC_MRT_DELINQ_SUMMARY_D`、`PRC_RPT_DELINQ_DAILY_LIST`、`V_LOAN_CURRENT`（棚卸しの 6.） |
| 4 | `DWH_REPAY_RESULT` | 返済実績 | テーブル（月のパーティション） | 登録 | `PRC_DWH_REPAY_RESULT` | 13 | この組の `PRC_DWH_REPAY_SCHEDULE`、`PRC_MRT_COLLECTION_LIST`（棚卸しの 6.） |
| 5 | `DWH_REPAY_SCHEDULE` | 返済予定 | テーブル | 登録・更新（`MERGE` 2 回） | `PRC_DWH_REPAY_SCHEDULE` | 13 | `PKG_DELINQ_CALC`（`CALC_DELINQUENCY`・`RUN`。棚卸しの 6.） |
| 6 | `DWH_COLLATERAL` | 担保 | テーブル | 登録・更新（`MERGE`）・削除 | `PRC_DWH_COLLATERAL` | 13 | `PRC_COLLATERAL_ALLOC`（棚卸しの 6.） |
| 7 | `DWH_GUARANTEE` | 保証 | テーブル | 登録・更新（`MERGE`）・削除 | `PRC_DWH_GUARANTEE` | 13 | `PRC_COLLATERAL_ALLOC`（棚卸しの 6.） |
| 8 | `PKG_CTL_COMMON` の `START_RUN`・`END_RUN`・`FAIL_RUN`・`LOG_ERROR` へ渡す値 | 実行の記録・ログ【推測】 | 引数（呼び出し先が `CTL_JOB_RUN`・`CTL_ERROR_LOG`・ログファイルに書く） | 戻り値に当たる、外へ渡す値 | 6 本すべて | 12 | `PKG_CTL_COMMON`（書き先の項目の中身は `PKG_CTL_COMMON` の設計書の範囲） |

テーブルの項目は計 89、渡す値は 12。このほか、エラーのときは `RAISE` で元のエラーが `sqlplus` に上がり、`run_plsql.sh` のログファイルに入る（`shell/run_plsql.sh:59,63`。2.8 の注）。この組は `DBMS_OUTPUT.PUT_LINE` を直接は呼ばない。

## 2. 書き出すものごとの移送と編集

### 2.1 DWH_LOAN_CONTRACT（登録・更新、PKG_DWH_LOAN_CONTRACT.RUN、`pkg_dwh_loan_contract.sql:56-101`）

- **対象の行**: 当日分（`PROC_DATE = 処理日`）の `STG_LN_CONTRACT` の 1 行が 1 契約 1 行になる。取扱店番ごとに分けて `MERGE` し、貸出番号 `LOAN_NO` が同じ行があれば更新、無ければ登録（`:73-77`）。
- **並び順**: 取扱店番の昇順に店ごとに処理する（`:50-53`）。表に入る行の順には意味は無い。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` NOT NULL | `STG_LN_CONTRACT.LOAN_NO`（貸出番号） | 移送（登録）／変更なし（更新） | 突き合わせのキー。更新では `SET` に無い | — | `:58,77,94,98` |
| 2 | `CUST_NO` | 顧客番号 | `NUMBER(10)` NOT NULL | `STG_LN_CONTRACT.CUST_NO`（顧客番号、`VARCHAR2(10)`） | 編集 | 文字の値を数値の列に入れるので、暗黙に数値へ変わる。先頭のゼロは消え、数字でない文字があればエラー（`30-detail-design.md` の 5. の #5） | — | `:59,79,98`、`ddl/03_stg.sql:96`、`ddl/04_dwh.sql:116` |
| 3 | `BRANCH_CD` | 取扱店番 | `VARCHAR2(4)` NOT NULL | `STG_LN_CONTRACT.BRANCH_CD`（取扱店番） | 移送 | `MST_BRANCH` の外部キー（無い店番はエラー） | — | `:60,80,98`、`ddl/04_dwh.sql:133` |
| 4 | `PRODUCT_CD` | 融資商品コード | `VARCHAR2(6)` NOT NULL | `STG_LN_CONTRACT.PRODUCT_CD`（融資商品コード） | 移送 | `MST_PRODUCT` の外部キー（無いコードはエラー） | — | `:61,81,98`、`ddl/04_dwh.sql:134` |
| 5 | `CONTRACT_DATE` | 契約日 | `DATE` | `STG_LN_CONTRACT.CONTRACT_YMD`（契約日（YYYYMMDD）） | 編集 | `TO_DATE(…, 'YYYYMMDD')`。NULL は NULL | — | `:62,82,98` |
| 6 | `MATURITY_DATE` | 最終期日 | `DATE` | `STG_LN_CONTRACT.MATURITY_YMD`（最終期日（YYYYMMDD）） | 編集 | `TO_DATE(…, 'YYYYMMDD')` | — | `:63,83,98` |
| 7 | `CONTRACT_AMT` | 契約金額（円） | `NUMBER(15)` | `STG_LN_CONTRACT.CONTRACT_AMT`（契約金額（円）） | 編集 | `TO_NUMBER(…)`（書式なし） | — | `:64,84,99` |
| 8 | `RATE` | 適用金利（%） | `NUMBER(7,5)` | `STG_LN_CONTRACT.RATE`（適用金利（%、小数点以下5桁）） | 編集 | `TO_NUMBER(…)`（書式なし）。小数点の文字はセッションの設定による【推測】。列の小数 5 桁に丸められて入る（`30-detail-design.md` の 5. の #6） | — | `:65,85,99`、`ddl/04_dwh.sql:122` |
| 9 | `REPAY_METHOD` | 返済方法 | `VARCHAR2(2)` | `STG_LN_CONTRACT.REPAY_METHOD`（返済方法） | 移送 | — | — | `:66,86,99` |
| 10 | `REPAY_DAY` | 約定返済日（31は月末） | `NUMBER(2)` | `STG_LN_CONTRACT.REPAY_DAY`（約定返済日（31は月末）） | 編集 | `TO_NUMBER(…)` | — | `:67,87,99` |
| 11 | `RESTRUCT_FLG` | 条件変更フラグ（1:貸出条件緩和あり） | `CHAR(1)` NOT NULL | `STG_LN_CONTRACT.RESTRUCT_FLG`（条件変更フラグ（1:貸出条件緩和あり）） | 編集 | `NVL(…, '0')`。NULL なら `'0'` | — | `:68,88,99` |
| 12 | `STATUS_CD` | 契約状態（10:実行中 90:完済 99:取消） | `VARCHAR2(2)` NOT NULL | `STG_LN_CONTRACT.STATUS_CD`（契約状態） | 移送 | NULL ならエラー（受信側は NULL を許す。`ddl/03_stg.sql:106`） | — | `:69,89,99` |
| 13 | `CLOSE_DATE` | 完済日 | `DATE` | `STG_LN_CONTRACT.CLOSE_YMD`（完済日（YYYYMMDD））、`STG_LN_CONTRACT.STATUS_CD` | 編集 | `STATUS_CD = '90'` なら `TO_DATE(CLOSE_YMD, 'YYYYMMDD')`、それ以外は NULL。更新でも NULL で上書きする | 契約状態で切り替え | `:70-72,90,100` |
| 14 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日。`v_proc_date`） | 移送（登録）／変更なし（更新） | — | — | `:42,96,100` |
| 15 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | 登録・更新とも処理日 | — | `:91,100` |
| 16 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `START_RUN` の戻り値（実行ID。`v_run_id`） | システム値（登録）／変更なし（更新） | `START_RUN` が失敗して NULL なら、登録はエラー（`30-detail-design.md` の 5. の #2） | — | `:41,96,100` |
| 17 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | 登録・更新とも | — | `:92,100` |

DDL の列（`ddl/04_dwh.sql:115-131`）17 列と照らして漏れは無い。`INSERT` の列の並び（`:94-96`）と値の並び（`:98-100`）を 1 つずつ対にして、順が合っていることを確かめた。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 当日分を読む | 減る（ほかの処理日の行を外す） | `PROC_DATE = 処理日` | `:52,74` |
| 店ごとに分ける | 単位が変わる（取扱店ごとに 1 回の `MERGE`） | `BRANCH_CD = r_br.BRANCH_CD` | `:50-53,75` |
| 店の `MERGE` が失敗 | 減る（その店の行が全部反映されない） | `WHEN OTHERS THEN NULL` | `:105-107` |
| 当日分に無い契約 | 変わらない（前の値のまま残る） | — | `:56-101` |

### 2.2 DWH_LOAN_BALANCE_WK（削除・登録、PRC_DWH_LOAN_BALANCE、`prc_dwh_loan_balance.sql:34,50-65`）

- **対象の行**: 先に全行を消し（`TRUNCATE`、`:34`）、当日分の `STG_LN_BALANCE` の 1 行を 1 貸出 1 行として登録する（`:64-65`）。基準日が処理日と違う行が 1 行でもあれば登録しない（`:38-46`）。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_DATE` | 基準日 | `DATE` NOT NULL | `STG_LN_BALANCE.BASE_YMD`（基準日（YYYYMMDD）） | 編集 | `TO_DATE(…, 'YYYYMMDD')`。基準日の確かめ（`:38-46`）を通った行だけなので、値は処理日と同じ日になる | — | `:54` |
| 2 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` NOT NULL | `STG_LN_BALANCE.LOAN_NO`（貸出番号） | 移送 | 主キーの一部（同じ貸出番号の 2 行はエラー） | — | `:55`、`ddl/04_dwh.sql:195` |
| 3 | `PRINCIPAL_BAL` | 元金残高（円） | `NUMBER(15)` NOT NULL | `STG_LN_BALANCE.PRINCIPAL_BAL`（元金残高（円）） | 編集 | `TO_NUMBER(…)` → `NVL(…, 0)`。空欄は 0 | — | `:56` |
| 4 | `ACCRUED_INT` | 未収利息（円） | `NUMBER(15)` NOT NULL | `STG_LN_BALANCE.ACCRUED_INT`（未収利息（円）） | 編集 | `TO_NUMBER(…)` → `NVL(…, 0)` | — | `:57` |
| 5 | `LAST_REPAY_DATE` | 最終入金日 | `DATE` | `STG_LN_BALANCE.LAST_REPAY_YMD`（最終入金日（YYYYMMDD）） | 編集 | `TO_DATE(…, 'YYYYMMDD')` | — | `:58` |
| 6 | `NEXT_DUE_DATE` | 次回約定日 | `DATE` | `STG_LN_BALANCE.NEXT_DUE_YMD`（次回約定日（YYYYMMDD）） | 編集 | `TO_DATE(…, 'YYYYMMDD')` | — | `:59` |
| 7 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:30,60` |
| 8 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:61` |
| 9 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `START_RUN` の戻り値（実行ID） | システム値 | NULL ならエラー | — | `:29,62` |
| 10 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | — | — | `:63` |

DDL の列（`ddl/04_dwh.sql:185-194`）10 列と照らして漏れは無い。列の並び（`:51-52`）と値の並び（`:54-63`）を対にして確かめた。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 作業表を空にする | 減る（全行） | `TRUNCATE` | `:34` |
| 当日分を読む | 減る | `PROC_DATE = 処理日` | `:42,65` |
| 基準日の確かめ | 1 行でも違えば 0 行（エラーで止まる）。当日分が 0 行のときは止まらない | `BASE_YMD <> 処理日` の行数 > 0 | `:38-46` |

### 2.3 DWH_LOAN_BALANCE_DAILY（当日パーティションの入れ替え、PRC_DWH_LOAN_BALANCE、`prc_dwh_loan_balance.sql:71-72`、`pkg_partition_util.sql:102-117`）

- **対象の行**: 処理日の日のパーティション（`PARTITION FOR (DATE '<処理日>')`）の行が、2.2 の作業表の行と入れ替わる。ほかの日のパーティションは変わらない【推測】（交換という文の意味から）。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_DATE` | 基準日 | `DATE` NOT NULL | `DWH_LOAN_BALANCE_WK.BASE_DATE`（基準日） | 編集 | 2.2 の #1 の値が交換でそのまま入る | 交換が行われたとき | `pkg_partition_util.sql:109-112` |
| 2 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` NOT NULL | `DWH_LOAN_BALANCE_WK.LOAN_NO`（貸出番号） | 移送 | 2.2 の #2 | 同上 | 同上 |
| 3 | `PRINCIPAL_BAL` | 元金残高（円） | `NUMBER(15)` NOT NULL | `DWH_LOAN_BALANCE_WK.PRINCIPAL_BAL`（元金残高（円）） | 編集 | 2.2 の #3 | 同上 | 同上 |
| 4 | `ACCRUED_INT` | 未収利息（円） | `NUMBER(15)` NOT NULL | `DWH_LOAN_BALANCE_WK.ACCRUED_INT`（未収利息（円）） | 編集 | 2.2 の #4 | 同上 | 同上 |
| 5 | `LAST_REPAY_DATE` | 最終入金日 | `DATE` | `DWH_LOAN_BALANCE_WK.LAST_REPAY_DATE`（最終入金日） | 編集 | 2.2 の #5 | 同上 | 同上 |
| 6 | `NEXT_DUE_DATE` | 次回約定日 | `DATE` | `DWH_LOAN_BALANCE_WK.NEXT_DUE_DATE`（次回約定日） | 編集 | 2.2 の #6 | 同上 | 同上 |
| 7 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `DWH_LOAN_BALANCE_WK.INS_PROC_DATE`（登録処理日） | 移送 | 2.2 の #7（処理日） | 同上 | 同上 |
| 8 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `DWH_LOAN_BALANCE_WK.UPD_PROC_DATE`（更新処理日） | 移送 | 2.2 の #8（処理日） | 同上 | 同上 |
| 9 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `DWH_LOAN_BALANCE_WK.INS_RUN_ID`（登録実行ID） | システム値 | 2.2 の #9 | 同上 | 同上 |
| 10 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `DWH_LOAN_BALANCE_WK.UPD_TS`（更新日時） | システム値 | 2.2 の #10（作業表に登録した時刻。交換の時刻ではない） | 同上 | 同上 |

DDL の列（`ddl/04_dwh.sql:158-167`）10 列と照らして漏れは無い。作業表と同じ列の並びと型である（`ddl/04_dwh.sql:185-194`）。区分は、この組の入口（STG_）から数えたもので、2.2 と同じにした。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| パーティションの交換 | 当日パーティションの行が全部入れ替わる（前の行は作業表に移る）【推測】 | `PARTITION FOR (DATE '<処理日>')`、`WITHOUT VALIDATION` | `pkg_partition_util.sql:109-112` |
| 当日パーティションが無い（ORA-02149） | 入れ替わらない（エラーにならない） | — | `pkg_partition_util.sql:113-116` |

### 2.4 DWH_REPAY_RESULT（登録、PRC_DWH_REPAY_RESULT、`prc_dwh_repay_result.sql:35-53`）

- **対象の行**: 当日分の `STG_LN_REPAY_RESULT` の 1 行が、入金 1 件 1 行として追加される（`:52-53`）。前の行は消さない。
- **並び順**: 無し。入金日 `PAY_DATE` の月でパーティションに分かれる（`ddl/04_dwh.sql:256-257`）。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `PAY_DATE` | 入金日 | `DATE` NOT NULL | `STG_LN_REPAY_RESULT.PAY_YMD`（入金日（YYYYMMDD）） | 編集 | `TO_DATE(…, 'YYYYMMDD')` | — | `:39` |
| 2 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` NOT NULL | `STG_LN_REPAY_RESULT.LOAN_NO`（貸出番号） | 移送 | — | — | `:40` |
| 3 | `SCHED_NO` | 回次 | `NUMBER(4)` NOT NULL | `STG_LN_REPAY_RESULT.SCHED_NO`（回次） | 編集 | `TO_NUMBER(…)` | — | `:41` |
| 4 | `TXN_SEQ` | 取引通番 | `VARCHAR2(10)` NOT NULL | `STG_LN_REPAY_RESULT.TXN_SEQ`（取引通番） | 移送 | — | — | `:42` |
| 5 | `PAY_PRINCIPAL` | 入金元金（円） | `NUMBER(15)` NOT NULL | `STG_LN_REPAY_RESULT.PAY_PRINCIPAL`（入金元金（円）） | 編集 | `TO_NUMBER(…)` → `NVL(…, 0)` | — | `:43` |
| 6 | `PAY_INTEREST` | 入金利息（円） | `NUMBER(15)` NOT NULL | `STG_LN_REPAY_RESULT.PAY_INTEREST`（入金利息（円）） | 編集 | `TO_NUMBER(…)` → `NVL(…, 0)` | — | `:44` |
| 7 | `PAY_PENALTY` | 入金損害金（円） | `NUMBER(15)` NOT NULL | `STG_LN_REPAY_RESULT.PAY_PENALTY`（入金損害金（円）） | 編集 | `TO_NUMBER(…)` → `NVL(…, 0)` | — | `:45` |
| 8 | `PAY_ACC_NO` | 引落口座番号 | `VARCHAR2(10)` | `STG_LN_REPAY_RESULT.PAY_ACC_NO`（引落口座番号） | 移送 | — | — | `:46` |
| 9 | `PROC_DATE` | 処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日。`v_proc_date`） | 移送 | `STG_LN_REPAY_RESULT.PROC_DATE` ではなく変数を入れるが、絞り込みで同じ値になる | — | `:47,53` |
| 10 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:48` |
| 11 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:49` |
| 12 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `START_RUN` の戻り値（実行ID） | システム値 | NULL ならエラー | — | `:50` |
| 13 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | — | — | `:51` |

DDL の列（`ddl/04_dwh.sql:242-254`）13 列と照らして漏れは無い。列の並び（`:36-37`）と値の並び（`:39-51`）を対にして確かめた。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 当日分を読む | 減る | `PROC_DATE = 処理日` | `:53` |
| 追加 | 増える（同じ処理日で流し直すと同じ行がもう一度増える） | 主キー・一意の制約なし | `:35`、`ddl/04_dwh.sql:241-259` |

### 2.5 DWH_REPAY_SCHEDULE（登録・更新、PRC_DWH_REPAY_SCHEDULE、`prc_dwh_repay_schedule.sql:37-92`）

- **対象の行**: 1 回目の `MERGE` は、当日分の `STG_LN_REPAY_SCHED` の 1 行が、貸出・回次 1 組 1 行になる（`:44-47`）。2 回目の `MERGE` は、`DWH_REPAY_SCHEDULE` のうち約定日が処理日 + 31 日以内の全部の行を更新する（`:74-85`）。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` NOT NULL | `STG_LN_REPAY_SCHED.LOAN_NO`（貸出番号） | 移送（登録）／変更なし（更新） | 突き合わせのキー | — | `:39,47,55,59` |
| 2 | `SCHED_NO` | 回次 | `NUMBER(4)` NOT NULL | `STG_LN_REPAY_SCHED.SCHED_NO`（回次） | 編集（登録）／変更なし（更新） | `TO_NUMBER(…)`。突き合わせのキー | — | `:40,47,59` |
| 3 | `DUE_DATE` | 約定日 | `DATE` NOT NULL | `STG_LN_REPAY_SCHED.DUE_YMD`（約定日（YYYYMMDD）） | 編集 | `TO_DATE(…, 'YYYYMMDD')`。登録・更新とも | 当日分にある回 | `:41,49,59` |
| 4 | `SCHED_PRINCIPAL` | 約定元金（円） | `NUMBER(15)` NOT NULL | `STG_LN_REPAY_SCHED.SCHED_PRINCIPAL`（約定元金（円）） | 編集 | `TO_NUMBER(…)` → `NVL(…, 0)` | 同上 | `:42,50,59` |
| 5 | `SCHED_INTEREST` | 約定利息（円） | `NUMBER(15)` NOT NULL | `STG_LN_REPAY_SCHED.SCHED_INTEREST`（約定利息（円）） | 編集 | `TO_NUMBER(…)` → `NVL(…, 0)` | 同上 | `:43,51,59` |
| 6 | `PAID_PRINCIPAL` | 入金済元金（円） | `NUMBER(15)` | 登録: 定数 NULL。更新: `DWH_REPAY_RESULT.PAY_PRINCIPAL`（入金元金（円）） | 固定値（登録）／変更なし（1 回目の更新） → 編集（更新） | 1 回目の `MERGE` の登録で NULL を入れる。2 回目の `MERGE` で、同じ貸出番号・回次の `DWH_REPAY_RESULT.PAY_PRINCIPAL` を全行合計して入れる。返済実績が 1 行も無ければ NULL | 更新は約定日 ≦ 処理日 + 31 日の回だけ。それより後の回は登録のときの NULL か前の値のまま | `:60,75-83,87` |
| 7 | `PAID_INTEREST` | 入金済利息（円） | `NUMBER(15)` | 登録: 定数 NULL。更新: `DWH_REPAY_RESULT.PAY_INTEREST`（入金利息（円）） | 固定値（登録）／変更なし（1 回目の更新） → 編集（更新） | #6 と同じで、合計するのは `PAY_INTEREST` | 同上 | `:60,78,88` |
| 8 | `UNPAID_AMT` | 未収額（円） | `NUMBER(15)` | 登録: 定数 NULL。更新: `DWH_REPAY_SCHEDULE.SCHED_PRINCIPAL`・`SCHED_INTEREST`（#4・#5 の値）、#6・#7 の合計 | 固定値（登録）／変更なし（1 回目の更新） → 編集（更新） | 1. 約定元金 + 約定利息。2. 入金元金の合計 + 入金利息の合計。3. 1 − 2。丸めなし。返済実績が無ければ NULL。入金が多ければ負の値 | 同上 | `:60,73,89` |
| 9 | `FULLY_PAID_FLG` | 完済フラグ（1:入金済） | `CHAR(1)` | 登録: 定数 NULL。更新: #8 の値 | 固定値（登録）／変更なし（1 回目の更新） → 編集（更新） | #8 ≦ 0 なら `'1'`、それ以外（正、NULL）は `'0'` | 同上 | `:60,90` |
| 10 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送（登録）／変更なし（更新） | — | — | `:29,61` |
| 11 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 → 移送（更新） | 1 回目の `MERGE` で登録・更新とも処理日。2 回目の `MERGE` で当たった行にも処理日 | — | `:52,61,91` |
| 12 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `START_RUN` の戻り値（実行ID） | システム値（登録）／変更なし（更新） | NULL なら登録はエラー | — | `:28,61` |
| 13 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 → システム値（更新） | 1 回目・2 回目の `MERGE` の両方で入れる | — | `:53,61,92` |

DDL の列（`ddl/04_dwh.sql:210-222`）13 列と照らして漏れは無い。1 回目の `MERGE` の列の並び（`:55-57`）と値の並び（`:59-61`）を対にして確かめた。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 当日の返済予定を読む | 減る | `PROC_DATE = 処理日` | `:45` |
| 返済実績をまとめる | まとまる（入金 1 件 1 行 → 貸出・回次 1 組 1 行） | `GROUP BY LOAN_NO, SCHED_NO`。日付で絞らない | `:75-80` |
| 再計算する回 | 減る（約定日が処理日 + 31 日より後の回を外す） | `DUE_DATE <= 処理日 + 31` | `:83` |
| 返済実績の無い回 | 行は残る（`LEFT JOIN`）。入金済額・未収額は NULL | `LEFT JOIN` | `:75-82` |
| 当日分に無い回 | 消えない（前の値のまま。#6〜#9 は 31 日以内なら計算し直す） | — | `:37-62` |

### 2.6 DWH_COLLATERAL（登録・更新・削除、PRC_DWH_COLLATERAL、`prc_dwh_collateral.sql:42-85`）

- **対象の行**: 当日分の `STG_LN_COLLATERAL` の 1 行が担保 1 件 1 行になる。担保番号で突き合わせて更新・登録し、当日分に無い担保番号の行を消す。当日分が 0 行なら何もせずエラーで止まる（`:36-38`）。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `COLLATERAL_NO` | 担保番号 | `VARCHAR2(12)` NOT NULL | `STG_LN_COLLATERAL.COLLATERAL_NO`（担保番号） | 移送（登録）／変更なし（更新） | 突き合わせのキー | — | `:44,56,69,73` |
| 2 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` NOT NULL | `STG_LN_COLLATERAL.LOAN_NO`（貸出番号） | 移送 | — | — | `:45,58,73` |
| 3 | `CUST_NO` | 顧客番号 | `VARCHAR2(10)` NOT NULL | `STG_LN_COLLATERAL.CUST_NO`（顧客番号） | 移送 | — | — | `:46,59,73` |
| 4 | `COLLATERAL_TYPE_CD` | 担保種類コード | `VARCHAR2(3)` NOT NULL | `STG_LN_COLLATERAL.COLLATERAL_TYPE_CD`（担保種類コード） | 移送 | `MST_COLLATERAL_TYPE` の外部キー（無いコードはエラー） | — | `:47,60,73`、`ddl/04_dwh.sql:356` |
| 5 | `APPRAISAL_AMT` | 評価額（円） | `NUMBER(15)` | `STG_LN_COLLATERAL.APPRAISAL_AMT`（評価額（円）） | 編集 | `TO_NUMBER(…)` | — | `:48,61,73` |
| 6 | `APPRAISAL_DATE` | 評価日 | `DATE` | `STG_LN_COLLATERAL.APPRAISAL_YMD`（評価日（YYYYMMDD）） | 編集 | `TO_DATE(…, 'YYYYMMDD')` | — | `:49,62,74` |
| 7 | `PRIORITY_RANK` | 順位 | `NUMBER(2)` | `STG_LN_COLLATERAL.PRIORITY_RANK`（順位） | 編集 | `TO_NUMBER(…)` | — | `:50,63,74` |
| 8 | `SENIOR_CLAIM_AMT` | 先順位債権額（円） | `NUMBER(15)` | `STG_LN_COLLATERAL.SENIOR_CLAIM_AMT`（先順位債権額（円）） | 編集 | `TO_NUMBER(…)` | — | `:51,64,74` |
| 9 | `LOCATION` | 物件所在地 | `VARCHAR2(200)` | `STG_LN_COLLATERAL.LOCATION`（物件所在地） | 移送 | — | — | `:52,65,74` |
| 10 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送（登録）／変更なし（更新） | — | — | `:28,75` |
| 11 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:66,75` |
| 12 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `START_RUN` の戻り値（実行ID） | システム値（登録）／変更なし（更新） | NULL なら登録はエラー | — | `:27,75` |
| 13 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | — | — | `:67,75` |

DDL の列（`ddl/04_dwh.sql:342-354`）13 列と照らして漏れは無い。列の並び（`:69-71`）と値の並び（`:73-75`）を対にして確かめた。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 当日分を読む | 減る | `PROC_DATE = 処理日` | `:54` |
| 当日分が 0 行 | 何も書かない（`-20132` で止まる） | `v_in_cnt = 0` | `:36-38` |
| 当日分に無い担保 | 減る（行を消す） | `NOT EXISTS`（当日分に同じ担保番号が無い） | `:81-85` |

### 2.7 DWH_GUARANTEE（登録・更新・削除、PRC_DWH_GUARANTEE、`prc_dwh_guarantee.sql:43-86`）

- **対象の行**: 当日分の `STG_LN_GUARANTEE` の 1 行が保証 1 件 1 行になる。保証番号で突き合わせて更新・登録し、当日分に無い保証番号の行を消す。保証人区分では絞らない。当日分が 0 行ならエラーで止まる（`:37-39`）。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `GUARANTEE_NO` | 保証番号 | `VARCHAR2(12)` NOT NULL | `STG_LN_GUARANTEE.GUARANTEE_NO`（保証番号） | 移送（登録）／変更なし（更新） | 突き合わせのキー | — | `:45,57,70,74` |
| 2 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` NOT NULL | `STG_LN_GUARANTEE.LOAN_NO`（貸出番号） | 移送 | — | — | `:46,59,74` |
| 3 | `GUARANTOR_KBN` | 保証人区分（1:保証会社 2:個人 3:法人） | `VARCHAR2(1)` NOT NULL | `STG_LN_GUARANTEE.GUARANTOR_KBN`（保証人区分） | 移送 | 値は確かめない | — | `:47,60,74` |
| 4 | `GUARANTOR_CUST_NO` | 保証人顧客番号 | `VARCHAR2(10)` | `STG_LN_GUARANTEE.GUARANTOR_CUST_NO`（保証人顧客番号） | 移送 | — | — | `:48,61,74` |
| 5 | `GUARANTOR_NAME` | 保証人氏名・名称 | `VARCHAR2(120)` | `STG_LN_GUARANTEE.GUARANTOR_NAME`（保証人氏名・名称） | 移送 | — | — | `:49,62,74` |
| 6 | `GUARANTEE_AMT` | 保証金額（円） | `NUMBER(15)` | `STG_LN_GUARANTEE.GUARANTEE_AMT`（保証金額（円）） | 編集 | `TO_NUMBER(…)` | — | `:50,63,75` |
| 7 | `GUARANTEE_CO_CD` | 保証会社コード | `VARCHAR2(4)` | `STG_LN_GUARANTEE.GUARANTEE_CO_CD`（保証会社コード） | 移送 | — | — | `:51,64,75` |
| 8 | `EFF_FROM` | 保証開始日 | `DATE` | `STG_LN_GUARANTEE.EFF_FROM_YMD`（保証開始日（YYYYMMDD）） | 編集 | `TO_DATE(…, 'YYYYMMDD')` | — | `:52,65,75` |
| 9 | `EFF_TO` | 保証終了日 | `DATE` | `STG_LN_GUARANTEE.EFF_TO_YMD`（保証終了日（YYYYMMDD）） | 編集 | `TO_DATE(…, 'YYYYMMDD')` | — | `:53,66,75` |
| 10 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送（登録）／変更なし（更新） | — | — | `:29,76` |
| 11 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:67,76` |
| 12 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `START_RUN` の戻り値（実行ID） | システム値（登録）／変更なし（更新） | NULL なら登録はエラー | — | `:28,76` |
| 13 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | — | — | `:68,76` |

DDL の列（`ddl/04_dwh.sql:375-387`）13 列と照らして漏れは無い。列の並び（`:70-72`）と値の並び（`:74-76`）を対にして確かめた。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 当日分を読む | 減る | `PROC_DATE = 処理日` | `:55` |
| 当日分が 0 行 | 何も書かない（`-20133` で止まる） | `v_in_cnt = 0` | `:37-39` |
| 当日分に無い保証 | 減る（行を消す） | `NOT EXISTS`（当日分に同じ保証番号が無い） | `:82-86` |

### 2.8 PKG_CTL_COMMON へ渡す値（戻り値に当たる、外へ渡す値。6 本すべて）

- **対象の行**: 1 回の実行につき、`START_RUN` 1 回、正常なら `END_RUN` 1 回、異常なら `FAIL_RUN` 1 回。`LOG_ERROR` は `RUN`・`PRC_DWH_REPAY_SCHEDULE`・`PRC_DWH_COLLATERAL`・`PRC_DWH_GUARANTEE` の 4 本が正常のときに 1 回。`PRC_DWH_LOAN_BALANCE` では、呼び出し先の `PKG_PARTITION_UTIL` も `LOG_ERROR` を呼ぶ（実行する文を重要度 `'I'`・コード `'PRT001'` で残す。`pkg_partition_util.sql:47,68`）。
- **並び順**: 無し。
- **レイアウト**: 引数なので無し。受け取った値を `CTL_JOB_RUN`・`CTL_ERROR_LOG`・ログファイル `cdwh_<処理日>.log` に書くのは `PKG_CTL_COMMON`（`pkg_ctl_common.sql:126-132,153-158,176-188,219-243`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `START_RUN` の `p_program_id` | プログラムID【推測】 | `VARCHAR2` | 定数 `c_program_id`（各本のプログラム ID） | 固定値 | 6 本それぞれの名前（`'PKG_DWH_LOAN_CONTRACT'` など） | — | `pkg_dwh_loan_contract.sql:27,41`、`prc_dwh_loan_balance.sql:20,29`、`prc_dwh_repay_result.sql:20,26`、`prc_dwh_repay_schedule.sql:21,28`、`prc_dwh_collateral.sql:20,27`、`prc_dwh_guarantee.sql:21,28` |
| 2 | `START_RUN` の `p_job_id` | ジョブID【推測】 | `VARCHAR2` | 引数 `p_job_id` | 移送 | — | — | 同上 |
| 3 | `END_RUN` の `p_run_id` | 実行ID | `NUMBER` | `START_RUN` の戻り値 | システム値 | — | 正常に終わったとき | `pkg_dwh_loan_contract.sql:112` ほか |
| 4 | `END_RUN` の `p_in_cnt` | 入力件数【推測】 | `NUMBER` | 当日分の STG_ 表 | 編集 | 当日分の行数（`COUNT(*)`）。表は本ごと: `STG_LN_CONTRACT`（`pkg_dwh_loan_contract.sql:43-46`）、`STG_LN_BALANCE`（`prc_dwh_loan_balance.sql:38-42`）、`STG_LN_REPAY_RESULT`（`prc_dwh_repay_result.sql:28-31`）、`STG_LN_REPAY_SCHED`（`prc_dwh_repay_schedule.sql:30-33`）、`STG_LN_COLLATERAL`（`prc_dwh_collateral.sql:32-35`）、`STG_LN_GUARANTEE`（`prc_dwh_guarantee.sql:33-36`） | 同上 | 左の行 |
| 5 | `END_RUN` の `p_out_cnt` | 出力件数【推測】 | `NUMBER` | 書いた行数（`SQL%ROWCOUNT`） | 編集 | `RUN`: 成功した店の `MERGE` の行数の和（`:102`）。`PRC_DWH_LOAN_BALANCE`: 作業表への登録の行数（`:66`）。`PRC_DWH_REPAY_RESULT`: 登録の行数（`:54`）。`PRC_DWH_REPAY_SCHEDULE`: 1 回目の `MERGE` の行数だけ（`:63,98`）。`PRC_DWH_COLLATERAL`・`PRC_DWH_GUARANTEE`: `MERGE` の行数 + 削除の行数（`prc_dwh_collateral.sql:77,86,90`、`prc_dwh_guarantee.sql:78,87,91`） | 同上 | 左の行 |
| 6 | `FAIL_RUN` の `p_run_id` | 実行ID | `NUMBER` | `START_RUN` の戻り値 | システム値 | — | 例外部に来たとき | `pkg_dwh_loan_contract.sql:116` ほか |
| 7 | `FAIL_RUN` の `p_message` | メッセージ【推測】 | `VARCHAR2` | `SQLERRM` | システム値 | 起きたエラーの文言 | 同上 | 同上 |
| 8 | `LOG_ERROR` の `p_run_id` | 実行ID | `NUMBER` | `START_RUN` の戻り値 | システム値 | — | 4 本が正常に進んだとき | `pkg_dwh_loan_contract.sql:110`、`prc_dwh_repay_schedule.sql:95`、`prc_dwh_collateral.sql:88`、`prc_dwh_guarantee.sql:89` |
| 9 | `LOG_ERROR` の `p_severity` | 重要度（I:情報 W:警告 E:エラー）【推測】 | `VARCHAR2` | 定数 `'I'` | 固定値 | — | 同上 | 同上 |
| 10 | `LOG_ERROR` の `p_err_code` | エラーコード【推測】 | `VARCHAR2` | 定数 | 固定値 | `'LNC001'`（`RUN`）、`'RPS001'`（返済予定）、`'COL001'`（担保）、`'GUA001'`（保証） | 同上 | 同上 |
| 11 | `LOG_ERROR` の `p_err_msg` | エラーメッセージ【推測】 | `VARCHAR2` | 定数の文言と、件数の変数 | 編集 | 文言と件数を連結する。`RUN`: 「貸出契約を反映しました（」、店の数、「 店、」、行数、「 件）」の順に連結（`:111`）。返済予定: 予定の行数と再計算の行数（`prc_dwh_repay_schedule.sql:96`）。担保・保証: 反映の行数と削除の行数（`prc_dwh_collateral.sql:89`、`prc_dwh_guarantee.sql:90`）。件数は数値から文字への暗黙の変換で、整数なので書式の影響は無いと考えられる【推測】 | 同上 | 同上 |
| 12 | `LOG_ERROR` の `p_key_info` | 対象キー【推測】 | `VARCHAR2` | 定数 NULL | 固定値 | — | 同上 | 同上 |

論理名は、受け取る側の `CTL_JOB_RUN`・`CTL_ERROR_LOG` の列のコメント（棚卸しの「論理名の一覧」）の言葉を引数に当てたので【推測】を付けた（実行ID は `CTL_JOB_RUN.RUN_ID` の論理名どおり）。`START_RUN`・`END_RUN`・`FAIL_RUN`・`LOG_ERROR` の引数の数（2・3・2・5）と照らして漏れは無い（`pkg_ctl_common.sql:115-118,145-149,168-171,197-203`）。

注: 例外部の `RAISE`（各本の例外部）で上がったエラーは `sqlplus` が受け、`/cdwh/log/<プログラムID>_<日時>.log` に書かれ（上書きで作るファイル。`shell/run_plsql.sh:59,63`）、`run_plsql.sh` が最初の `ORA-` の行を自分のログに写す（`:89-90`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| `RUN` の失敗した店 | 件数に入らない（`v_out_cnt`・`v_branch_cnt` に足さない） | `WHEN OTHERS THEN NULL` | `pkg_dwh_loan_contract.sql:102-107` |
| `v_run_id` が NULL | `END_RUN`・`FAIL_RUN` は 1 行も更新しない | `RUN_ID = NULL` | `pkg_ctl_common.sql:158,180` |

## 3. 書き出しに使われない入力

| 入力 | 項目 | 使われ方 |
|---|---|---|
| STG_ の 6 表 | `LOAD_SEQ`（取込レコード番号） | どこにも使わない |
| STG_ の 6 表 | `PROC_DATE`（処理日） | 当日分を選ぶ条件にだけ使う（書き出す処理日は `v_proc_date`） |
| `STG_LN_CONTRACT` | `UPD_YMD`（更新日（YYYYMMDD）） | どこにも使わない |
| `STG_LN_CONTRACT` | `CLOSE_YMD`（完済日（YYYYMMDD）） | 契約状態が `'90'` のときだけ使う（2.1 の #13） |
| `STG_LN_CONTRACT` | `BRANCH_CD`（取扱店番） | 書き出すほか、店のループの単位にも使う |
| `STG_LN_BALANCE` | `BASE_YMD`（基準日（YYYYMMDD）） | 書き出すほか、処理日との突き合わせの条件にも使う |
| `STG_LN_REPAY_SCHED` | `UPD_YMD`（更新日（YYYYMMDD）） | どこにも使わない |
| `DWH_REPAY_RESULT` | `PAY_DATE`、`TXN_SEQ`、`PAY_PENALTY`、`PAY_ACC_NO`、`PROC_DATE` ほか管理の列 | 返済予定の計算では使わない（使うのは `LOAN_NO`・`SCHED_NO`・`PAY_PRINCIPAL`・`PAY_INTEREST`。`prc_dwh_repay_schedule.sql:75-80`） |
| `DWH_REPAY_SCHEDULE`（2 回目の `MERGE` のもと） | `DUE_DATE` | 再計算する回を選ぶ条件にだけ使う（`:83`） |

## 4. サンプルデータで確かめたこと

無し（テーブルのデータも入出力ファイルの実物も渡されていない。`data/hulft/` は HULFT の管理情報で、テーブルのデータではない。棚卸しの「サンプルデータ」）。

### 4.1 検算

無し。

### 4.2 データで分かったこと

無し。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 5「貸出の統合」） |
