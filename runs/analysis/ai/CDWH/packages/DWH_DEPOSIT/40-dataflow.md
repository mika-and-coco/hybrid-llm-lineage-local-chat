# DWH_DEPOSIT データフロー

> 対象: まとまり 6「預金の統合」。`plsql/prc_dwh_deposit_balance.sql`（`PRC_DWH_DEPOSIT_BALANCE`）、`plsql/prc_dwh_deposit_txn.sql`（`PRC_DWH_DEPOSIT_TXN`）。呼び出し先の記録の部品は `plsql/pkg_ctl_common.sql`、`plsql/pkg_partition_util.sql` を読んで書いた。根拠は「ファイル名:行番号」。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> 関連: 手順は `30-detail-design.md`、サブシステム全体のつながりは `overall/30-dataflow.md`。

## 1. このパッケージのデータの流れ

```mermaid
flowchart LR
  ARG([p_job_id<br/>ジョブID]) --> BAL
  ARG --> TXN
  PD[(CTL_PROC_DATE<br/>処理日付管理)] -->|GET_PROC_DATE| BAL
  PD -->|GET_PROC_DATE| TXN
  SB[(STG_ACC_BALANCE<br/>預金残高（受信）)] --> BAL[PRC_DWH_DEPOSIT_BALANCE<br/>預金残高日次反映]
  ST[(STG_ACC_TXN<br/>入出金明細（受信）)] --> TXN[PRC_DWH_DEPOSIT_TXN<br/>入出金明細蓄積]
  SYS([SYSTIMESTAMP・SEQ_CTL_LOG_ID・実行ID]) --> BAL
  SYS --> TXN
  BAL -->|当日パーティションを切り捨てて登録| DB[(DWH_DEPOSIT_BALANCE<br/>預金残高日次)]
  TXN -->|同じキーを削除して登録| DT[(DWH_DEPOSIT_TXN<br/>入出金明細)]
  TXN -->|除外の行を登録| EL[(CTL_ERROR_LOG<br/>エラーログ)]
  BAL -.->|LOG_ERROR 経由| EL
  TXN -.->|LOG_ERROR 経由| EL
  BAL -.->|LOG_ERROR 経由| LF[/cdwh_&lt;処理日&gt;.log<br/>エラーログファイル/]
  TXN -.->|LOG_ERROR 経由| LF
  BAL -.->|START_RUN・END_RUN・FAIL_RUN 経由| JR[(CTL_JOB_RUN<br/>実行管理)]
  TXN -.-> JR
```

（実線はこの 2 本が直接書くもの、点線は `PKG_CTL_COMMON`（実行管理共通）・`PKG_PARTITION_UTIL`（パーティション操作共通）の部品に値を渡して書かせるもの）

### 1.1 受け取るもの

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / 定数 / システムの値） | 使うサブプログラム | 用意する側 |
|---|---|---|---|---|
| `p_job_id` | ジョブID【推測】 | 引数 | 2 本とも | `run_plsql.sh` が環境変数 `JOB_ID`（JP1 の `env="JOB_ID=D07_010"` / `"JOB_ID=D07_020"`）から渡す（`shell/run_plsql.sh:33,49`、`jobnet/CDWH_DAILY.txt:392,405`） |
| `CTL_PROC_DATE.PROC_DATE` | 処理日 | テーブル（`PKG_CTL_COMMON.GET_PROC_DATE` で読む） | 2 本とも | `PRC_SET_PROC_DATE`（処理日付更新）（ジョブ `D01_010`）（`output/CDWH/01-inventory.md` の 6.） |
| `STG_ACC_BALANCE` | 預金残高（受信） | テーブル | `PRC_DWH_DEPOSIT_BALANCE` | `load_acc.sh`（勘定系ファイル取込）の SQL*Loader（ジョブ `D04_020`。ダイレクト・パス）。もとは勘定系の `acc_balance.dat`（預金残高ファイル）（`shell/load_acc.sh:27,94`） |
| `STG_ACC_TXN` | 入出金明細（受信） | テーブル | `PRC_DWH_DEPOSIT_TXN` | `load_acc.sh` の SQL*Loader（ジョブ `D04_020`）。もとは勘定系の `acc_txn.dat`（入出金明細ファイル）（`shell/load_acc.sh:27,96`） |
| `SYSTIMESTAMP` | — | システムの値 | 2 本とも | Oracle |
| 実行ID（`START_RUN` の戻り値） | 実行ID | システムの値（`SEQ_CTL_RUN_ID` の値。`plsql/pkg_ctl_common.sql:125`） | 2 本とも | `PKG_CTL_COMMON.START_RUN`（実行開始） |
| `SEQ_CTL_LOG_ID` | ログIDの採番【推測】 | システムの値（シーケンス。`ddl/02_ctl.sql:135`） | `PRC_DWH_DEPOSIT_TXN` | — |
| `c_program_id`、`c_err_code`、`c_err_msg`、`c_log_max`、`c_table_name`、`'W'` | — | 定数 | 2 本（`30-detail-design.md` の 2.） | — |

### 1.2 書き出すもの

| # | 名前 | 論理名 | 種類 | 操作（登録 / 更新 / 削除 / ファイル出力 / 戻り値） | サブプログラム | 項目数 | 受け取る側 |
|---:|---|---|---|---|---|---:|---|
| 1 | `DWH_DEPOSIT_BALANCE` | 預金残高日次 | テーブル（日のパーティション） | 削除（当日パーティションの切り捨て）・登録 | `PRC_DWH_DEPOSIT_BALANCE` | 11 | `PRC_MRT_BRANCH_KPI`（店別KPI集計）、`PRC_MRT_COLLECTION_LIST`（督促対象抽出）、`PRC_MRT_CUSTOMER_EXPOSURE`（顧客別与信残高集計）。`PRC_PURGE_HISTORY`（保存期間切れ削除）が古いパーティションを消す（`output/CDWH/01-inventory.md` の 6.） |
| 2 | `DWH_DEPOSIT_TXN` | 入出金明細 | テーブル（月のパーティション） | 削除・登録 | `PRC_DWH_DEPOSIT_TXN` | 13 | 入力の中には読む処理が無い。`PRC_PURGE_HISTORY` が古いパーティションを消す（同） |
| 3 | `CTL_ERROR_LOG` | エラーログ | テーブル | 登録（直接） | `PRC_DWH_DEPOSIT_TXN` | 8 | 運用担当（`ROLE_CDWH_OPS` に `SELECT`。`ddl/08_grant.sql:40`） |
| 4 | `CTL_ERROR_LOG` | エラーログ | テーブル | 登録（`PKG_CTL_COMMON.LOG_ERROR` 経由） | 2 本とも | 8 | 同上 |
| 5 | `cdwh_<処理日>.log`（`DIR_CDWH_LOG` = `/cdwh/log`） | エラーログファイル【推測】 | ファイル | ファイル出力（追記。`LOG_ERROR` 経由） | 2 本とも | 6 | 運用担当（引き継ぎ資料による。`docs/README.md:158`）。`purge_log.sh` が 90 日で消す |
| 6 | `CTL_JOB_RUN` | 実行管理 | テーブル | 登録・更新（`START_RUN`・`END_RUN`・`FAIL_RUN` 経由） | 2 本とも | 10 | `day_end.sh`（`D11_050`）が状態を数える（`output/CDWH/01-inventory.md` の 3.） |

OUT 引数と戻り値は無い。`DBMS_OUTPUT` は 2 本には無い（呼ぶ先の `PKG_CTL_COMMON` が、自身の失敗のときだけ出す。`plsql/pkg_ctl_common.sql:139,163,192,230,249,254`）。

## 2. 書き出すものごとの移送と編集

### 2.1 DWH_DEPOSIT_BALANCE（削除・登録、PRC_DWH_DEPOSIT_BALANCE、`plsql/prc_dwh_deposit_balance.sql:35-57`）

- **対象の行**: 当日分（`STG_ACC_BALANCE.PROC_DATE = 処理日`）で、`CLOSE_YMD IS NULL` の行。`STG_ACC_BALANCE` の 1 行を 1 行として登録する（`:55-57`）。登録の前に、`DWH_DEPOSIT_BALANCE` の処理日のパーティションを丸ごと切り捨てる（`:35-36`）。
- **並び順**: 指定なし。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_DATE` | 基準日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日）（`GET_PROC_DATE` → `v_proc_date`） | 移送 | — | — | `:27,44`、`ddl/04_dwh.sql:407` |
| 2 | `ACC_NO` | 口座番号 | `VARCHAR2(10)` NOT NULL | `STG_ACC_BALANCE.ACC_NO`（口座番号（店番＋科目＋口座）） | 移送 | — | — | `:45`、`ddl/04_dwh.sql:408` |
| 3 | `BRANCH_CD` | 店番 | `VARCHAR2(4)` NOT NULL | `STG_ACC_BALANCE.BRANCH_CD`（店番） | 移送 | — | — | `:46`、`ddl/04_dwh.sql:409` |
| 4 | `SUBJECT_CD` | 科目コード | `VARCHAR2(2)` NOT NULL | `STG_ACC_BALANCE.SUBJECT_CD`（科目コード（01:普通 02:当座 03:定期 04:貯蓄）） | 移送 | — | — | `:47`、`ddl/04_dwh.sql:410` |
| 5 | `CUST_NO` | 顧客番号 | `VARCHAR2(10)` NOT NULL | `STG_ACC_BALANCE.CUST_NO`（顧客番号） | 移送 | — | — | `:48`、`ddl/04_dwh.sql:411` |
| 6 | `BALANCE` | 残高（円） | `NUMBER(15)` NOT NULL | `STG_ACC_BALANCE.BALANCE`（残高（円）。`VARCHAR2(15)`） | 編集 | (1) `TO_NUMBER` で文字を数値にする（書式なし）。数値にならなければ文全体がエラー。(2) 結果が NULL（もとが NULL）なら 0 にする（`NVL`）。小数があれば列の桁で丸められると考えられる【推測】 | — | `:49`、`ddl/03_stg.sql:251`、`ddl/04_dwh.sql:412` |
| 7 | `DORMANT_FLG` | 睡眠フラグ | `CHAR(1)` | `STG_ACC_BALANCE.DORMANT_FLG`（睡眠フラグ。`VARCHAR2(1)`） | 移送 | — | — | `:50`、`ddl/03_stg.sql:254`、`ddl/04_dwh.sql:413` |
| 8 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:51`、`ddl/04_dwh.sql:414` |
| 9 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:52`、`ddl/04_dwh.sql:415` |
| 10 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | 実行ID（`START_RUN` が `SEQ_CTL_RUN_ID.NEXTVAL` で採って返す値 → `v_run_id`） | システム値 | `START_RUN` が失敗すると NULL になり、`NOT NULL` の違反で文がエラーになる（`30-detail-design.md` の 5. の #2） | — | `:26,53`、`plsql/pkg_ctl_common.sql:125,135,140`、`ddl/04_dwh.sql:416` |
| 11 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | — | — | `:54`、`ddl/04_dwh.sql:417` |

DDL の列 11（`ddl/04_dwh.sql:407-417`）と `INSERT` の列の並び 11（`:41-42`）、値の並び 11（`:44-54`）を 1 つずつ対にして照らし、順と数が合うことを確かめた。漏れは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | `DWH_DEPOSIT_BALANCE` の処理日のパーティションの行がすべて消える | `BASE_DATE` が処理日のパーティション | `:35-36`、`plsql/pkg_partition_util.sql:92-93` |
| 2 | `STG_ACC_BALANCE` のほかの処理日の行が外れる（減る） | `PROC_DATE = 処理日` | `:56` |
| 3 | 解約日のある行が外れる（減る） | `CLOSE_YMD IS NULL` | `:57` |
| — | まとまる所、増える所は無い。`STG_ACC_BALANCE` の 1 行が 1 行になる。同じ処理日に同じ `ACC_NO` が 2 行あれば主キー（`BASE_DATE`, `ACC_NO`）の違反で文がエラーになる【事実】 | — | `ddl/04_dwh.sql:418` |

### 2.2 DWH_DEPOSIT_TXN（削除・登録、PRC_DWH_DEPOSIT_TXN、`plsql/prc_dwh_deposit_txn.sql:42-71`）

- **対象の行**: 削除は、`DWH_DEPOSIT_TXN` のうち、当日分の `STG_ACC_TXN` のどれかと (取引日, 口座番号, 取引通番) が一致する行（取引金額の正しさにかかわらず）（`:42-46`）。登録は、当日分の `STG_ACC_TXN` のうち、取引金額が NULL でなく数値に変換できる行。1 明細 1 行（`:68-71`）。
- **並び順**: 指定なし。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `TXN_DATE` | 取引日 | `DATE` NOT NULL | `STG_ACC_TXN.TXN_YMD`（取引日（YYYYMMDD）。`VARCHAR2(8)`） | 編集 | `TO_DATE(TXN_YMD, 'YYYYMMDD')` で日付にする（時刻は 0 時）。日付にならなければ文全体がエラー（削除の文が先にエラーになる。`:44`） | — | `:55`、`ddl/03_stg.sql:272`、`ddl/04_dwh.sql:437` |
| 2 | `ACC_NO` | 口座番号 | `VARCHAR2(10)` NOT NULL | `STG_ACC_TXN.ACC_NO`（口座番号） | 移送 | — | — | `:56`、`ddl/04_dwh.sql:438` |
| 3 | `TXN_SEQ` | 取引通番 | `VARCHAR2(10)` NOT NULL | `STG_ACC_TXN.TXN_SEQ`（取引通番） | 移送 | — | — | `:57`、`ddl/04_dwh.sql:439` |
| 4 | `DR_CR_KBN` | 入出金区分（1:入金 2:出金） | `VARCHAR2(1)` NOT NULL | `STG_ACC_TXN.DR_CR_KBN`（入出金区分（1:入金 2:出金）） | 移送 | 値の検査は無い | — | `:58`、`ddl/04_dwh.sql:440` |
| 5 | `TXN_AMT` | 取引金額（円） | `NUMBER(15)` NOT NULL | `STG_ACC_TXN.TXN_AMT`（取引金額（円）。`VARCHAR2(15)`） | 編集 | `TO_NUMBER` で文字を数値にする（書式なし）。行は `TXN_AMT IS NOT NULL` かつ `VALIDATE_CONVERSION(TXN_AMT AS NUMBER) = 1` に限る。小数は列の桁で丸められ、15 桁を超える値はエラーになると考えられる【推測】 | 取引金額が正しい行だけ | `:59,70-71`、`ddl/03_stg.sql:275`、`ddl/04_dwh.sql:441` |
| 6 | `BALANCE_AFTER` | 取引後残高（円） | `NUMBER(15)` | `STG_ACC_TXN.BALANCE_AFTER`（取引後残高（円）。`VARCHAR2(15)`） | 編集 | `TO_NUMBER` で文字を数値にする（書式なし、検査なし）。NULL は NULL のまま。数値にならなければ文全体がエラー | — | `:60`、`ddl/03_stg.sql:276`、`ddl/04_dwh.sql:442` |
| 7 | `TXN_CD` | 取引コード | `VARCHAR2(3)` | `STG_ACC_TXN.TXN_CD`（取引コード） | 移送 | — | — | `:61`、`ddl/04_dwh.sql:443` |
| 8 | `COUNTERPARTY_NAME` | 相手先名 | `VARCHAR2(120)` | `STG_ACC_TXN.COUNTERPARTY_NAME`（相手先名） | 移送 | — | — | `:62`、`ddl/04_dwh.sql:444` |
| 9 | `MEMO` | 摘要 | `VARCHAR2(60)` | `STG_ACC_TXN.MEMO`（摘要） | 移送 | — | — | `:63`、`ddl/04_dwh.sql:445` |
| 10 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日）（`v_proc_date`） | 移送 | 同じキーの行が前の処理日に入っていても、消して入れ直すので今回の処理日になる | — | `:34,64`、`ddl/04_dwh.sql:446` |
| 11 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:65`、`ddl/04_dwh.sql:447` |
| 12 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | 実行ID（`START_RUN` の戻り値 → `v_run_id`） | システム値 | `START_RUN` が失敗すると NULL になり、登録が 1 行でもあれば `NOT NULL` の違反でエラー | — | `:33,66`、`ddl/04_dwh.sql:448` |
| 13 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | — | — | `:67`、`ddl/04_dwh.sql:449` |

DDL の列 13（`ddl/04_dwh.sql:437-449`）と `INSERT` の列の並び 13（`:52-53`）、値の並び 13（`:55-67`）を 1 つずつ対にして照らし、順と数が合うことを確かめた。漏れは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | `DWH_DEPOSIT_TXN` の、当日分の `STG_ACC_TXN` と同じキーの行が消える（取引金額が正しくない行のキーも含む。処理日をまたいで、同じキーなら消える） | (`TXN_DATE`, `ACC_NO`, `TXN_SEQ`) = (`TO_DATE(TXN_YMD,'YYYYMMDD')`, `ACC_NO`, `TXN_SEQ`) | `:42-46` |
| 2 | `STG_ACC_TXN` のほかの処理日の行が外れる（減る） | `PROC_DATE = 処理日` | `:69` |
| 3 | 取引金額が NULL か数値にならない行が外れる（減る）。外れた行は 2.3 に行く | `TXN_AMT IS NOT NULL AND VALIDATE_CONVERSION(TXN_AMT AS NUMBER) = 1` | `:70-71` |
| — | まとまる所、増える所は無い。同じキーが当日分に 2 行以上あれば主キーの違反で文がエラーになる【事実】 | — | `ddl/04_dwh.sql:450` |

### 2.3 CTL_ERROR_LOG（登録（直接）、PRC_DWH_DEPOSIT_TXN、`plsql/prc_dwh_deposit_txn.sql:76-91`）

- **対象の行**: 当日分の `STG_ACC_TXN` のうち、`TXN_AMT IS NULL` または `VALIDATE_CONVERSION(TXN_AMT AS NUMBER) = 0` の行。除外した明細 1 件を 1 行にする（全件。上限なし）（`:88-91`）。
- **並び順**: 指定なし（`LOG_ID` はシーケンスで振るので、振られる順は【不明】）。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `LOG_ID` | ログID | `NUMBER(12)` NOT NULL | `SEQ_CTL_LOG_ID.NEXTVAL` | システム値 | — | — | `:79`、`ddl/02_ctl.sql:96,135` |
| 2 | `RUN_ID` | 実行ID | `NUMBER(12)` | 実行ID（`START_RUN` の戻り値 → `v_run_id`） | システム値 | `START_RUN` が失敗すると NULL が入る（列は NULL を許す）。外部キー `FK_CTL_ERROR_LOG_01` で `CTL_JOB_RUN` を指す | — | `:80`、`ddl/02_ctl.sql:97,105` |
| 3 | `PROGRAM_ID` | プログラムID | `VARCHAR2(30)` NOT NULL | 定数 `c_program_id`（`'PRC_DWH_DEPOSIT_TXN'`） | 固定値 | — | — | `:22,81`、`ddl/02_ctl.sql:98` |
| 4 | `LOG_TS` | 記録日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | — | — | `:82`、`ddl/02_ctl.sql:99` |
| 5 | `SEVERITY` | 重要度（I:情報 W:警告 E:エラー） | `VARCHAR2(1)` NOT NULL | 定数 `'W'` | 固定値 | — | — | `:83`、`ddl/02_ctl.sql:100` |
| 6 | `ERR_CODE` | エラーコード | `VARCHAR2(10)` | 定数 `c_err_code`（`'TXN001'`） | 固定値 | — | — | `:23,84`、`ddl/02_ctl.sql:101` |
| 7 | `ERR_MSG` | エラーメッセージ | `VARCHAR2(4000)` | 定数 `c_err_msg`（`'取引金額が数値でないため取り込みませんでした'`） | 固定値 | — | — | `:24,85`、`ddl/02_ctl.sql:102` |
| 8 | `KEY_INFO` | 対象キー | `VARCHAR2(400)` | `STG_ACC_TXN.ACC_NO`（口座番号）、`COUNTERPARTY_NAME`（相手先名）、`TXN_AMT`（取引金額（円）） | 編集 | (1) `'ACC_NO=' \|\| ACC_NO \|\| ' NAME=' \|\| COUNTERPARTY_NAME \|\| ' AMT=' \|\| TXN_AMT` と連結する（NULL の列は空になる）。(2) 先頭から 400 文字で切る（`SUBSTR(..., 1, 400)`。最大 163 文字なので切られない） | — | `:86-87`、`ddl/02_ctl.sql:103` |

DDL の列 8（`ddl/02_ctl.sql:96-103`）と列の並び 8（`:77`）、値の並び 8（`:79-87`）を 1 つずつ対にして照らし、順と数が合うことを確かめた。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 当日分だけ（減る） | `PROC_DATE = 処理日` | `:89` |
| 2 | 取引金額が正しくない行だけ（減る）。2.2 の段 3 と互いに否定の条件 | `TXN_AMT IS NULL OR VALIDATE_CONVERSION(TXN_AMT AS NUMBER) = 0` | `:90-91` |

### 2.4 CTL_ERROR_LOG（登録（`PKG_CTL_COMMON.LOG_ERROR` 経由）、2 本、`plsql/pkg_ctl_common.sql:218-226`）

- **対象の行**: この 2 本が `LOG_ERROR` に記録させる行。`LOG_ERROR` 1 回で 1 行を登録し、自律トランザクションで確定する（`plsql/pkg_ctl_common.sql:205,226`）。呼び出しは次の表のとおり。

  | 呼ぶ所 | いつ | 回数 | 重要度 | コード | メッセージ | 対象キー | 根拠 |
  |---|---|---|---|---|---|---|---|
  | `PRC_DWH_DEPOSIT_BALANCE` → `ENSURE_PARTITION` → `EXEC_DDL` | 毎回 | 1 | `'I'` | `'PRT001'` | 実行する `LOCK TABLE ...` の文 | NULL | `plsql/prc_dwh_deposit_balance.sql:35`、`plsql/pkg_partition_util.sql:47,68,80-81` |
  | `PRC_DWH_DEPOSIT_BALANCE` → `TRUNCATE_FOR` → `EXEC_DDL` | 毎回 | 1 | `'I'` | `'PRT001'` | 実行する `ALTER TABLE ... TRUNCATE PARTITION ...` の文 | NULL | `:36`、`plsql/pkg_partition_util.sql:68,92-93` |
  | `PRC_DWH_DEPOSIT_BALANCE` → `TRUNCATE_FOR` の例外部 | パーティションが無い（ORA-02149）とき | 1 | `'I'` | `'PRT001'` | `'パーティションなし（切り捨て省略）'` | `'DWH_DEPOSIT_BALANCE <処理日 YYYY-MM-DD>'` | `plsql/pkg_partition_util.sql:94-97` |
  | `PRC_DWH_DEPOSIT_TXN` 手順 8 のループ | 除外があったとき | 除外の行のうち `LOAD_SEQ` の昇順で先頭 100 行まで | `'W'` | `'TXN001'` | `c_err_msg` | `'ACC_NO=' \|\| ACC_NO \|\| ' NAME=' \|\| COUNTERPARTY_NAME \|\| ' AMT=' \|\| TXN_AMT` | `plsql/prc_dwh_deposit_txn.sql:97-109` |
  | `PRC_DWH_DEPOSIT_TXN` 手順 8 の後 | 除外があったとき | 1 | `'W'` | `'TXN001'` | `'取引金額が数値でない行を ' \|\| v_reject_cnt \|\| ' 件除外しました'` | NULL | `:110-111` |
  | 2 本の例外部 → `FAIL_RUN` | エラーのとき | 1 | `'E'` | メッセージの先頭が `ORA-` なら先頭 9 文字、そうでなければ `'FAIL'` | `SQLERRM` | NULL | `plsql/prc_dwh_deposit_balance.sql:64`、`plsql/prc_dwh_deposit_txn.sql:117`、`plsql/pkg_ctl_common.sql:183-188` |

- **並び順**: 指定なし。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `LOG_ID` | ログID | `NUMBER(12)` NOT NULL | `SEQ_CTL_LOG_ID.NEXTVAL` | システム値 | — | — | `plsql/pkg_ctl_common.sql:222` |
| 2 | `RUN_ID` | 実行ID | `NUMBER(12)` | 渡した実行ID（`v_run_id`）。`PKG_PARTITION_UTIL` からは NULL が渡るので `PKG_CTL_COMMON.g_run_id`（`START_RUN` が入れた実行ID） | システム値 | `NVL(p_run_id, g_run_id)` | — | `plsql/pkg_ctl_common.sql:134,214`、`plsql/pkg_partition_util.sql:68` |
| 3 | `PROGRAM_ID` | プログラムID | `VARCHAR2(30)` NOT NULL | `PKG_CTL_COMMON.g_program_id`（`START_RUN` に渡した `c_program_id`） | 固定値 → 編集 | `START_RUN` で 30 文字に切って保持（`:123`）。`LOG_ERROR` で NULL なら `'UNKNOWN'`（`:216`） | — | `plsql/pkg_ctl_common.sql:123,216` |
| 4 | `LOG_TS` | 記録日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | — | — | `plsql/pkg_ctl_common.sql:208,222` |
| 5 | `SEVERITY` | 重要度（I:情報 W:警告 E:エラー） | `VARCHAR2(1)` NOT NULL | 上の表の「重要度」 | 固定値 → 編集 | 先頭 1 文字（`SUBSTR(..., 1, 1)`） | — | `plsql/pkg_ctl_common.sql:223` |
| 6 | `ERR_CODE` | エラーコード | `VARCHAR2(10)` | 上の表の「コード」 | 固定値 → 編集（`FAIL_RUN` のときは システム値 → 編集） | 先頭 10 文字 | — | `plsql/pkg_ctl_common.sql:223` |
| 7 | `ERR_MSG` | エラーメッセージ | `VARCHAR2(4000)` | 上の表の「メッセージ」 | 固定値 → 編集（件数の行は 編集、`FAIL_RUN` と `PRT001` は システム値・引数 → 編集） | 先頭 4000 文字 | — | `plsql/pkg_ctl_common.sql:224` |
| 8 | `KEY_INFO` | 対象キー | `VARCHAR2(400)` | 上の表の「対象キー」（手順 8 のループは `STG_ACC_TXN.ACC_NO`・`COUNTERPARTY_NAME`・`TXN_AMT`） | 編集（NULL の行は 値なし） | (1) 呼ぶ側で連結（2.3 の #8 と同じ形。ここでは切らない）。(2) `LOG_ERROR` で先頭 400 文字に切る | — | `plsql/prc_dwh_deposit_txn.sql:107-108`、`plsql/pkg_ctl_common.sql:224` |

手順 8 のループの行は、2.3 で同じ明細について入れた行と、`LOG_ID`・`LOG_TS` のほかは同じ値になる【事実】（`30-detail-design.md` の 5. の #1）。

### 2.5 cdwh_<処理日>.log（ファイル出力（追記）、2 本（`LOG_ERROR` 経由）、`plsql/pkg_ctl_common.sql:233-243`）

- **対象の行**: 2.4 の呼び出し 1 回につき 1 行（2.4 の表と同じ。表への登録に失敗しても、ファイルへの追記は別に行う。`plsql/pkg_ctl_common.sql:218-250`）。
- **並び順**: 書いた順に後ろへ足す。
- **レイアウト**: ディレクトリオブジェクト `DIR_CDWH_LOG`（ログ）= `/cdwh/log`（`ddl/00_directory.sql:11-12`）。ファイル名は `'cdwh_' || TO_CHAR(GET_PROC_DATE, 'YYYYMMDD') || '.log'`（処理日ごと。`plsql/pkg_ctl_common.sql:234`）。追記 `'a'`、1 行の最大 32767 バイト（`:241`）。区切りはタブ（`CHR(9)`）、囲みなし、見出し・トレーラーなし。改行は `UTL_FILE.PUT_LINE` が付ける。文字コードはデータベースの文字コードによる【不明】（入力に無い）。`/cdwh/log` の 90 日を過ぎたファイルは `purge_log.sh` が消す（`shell/purge_log.sh:22-25`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1 項目め | 記録日時【推測】（`CTL_ERROR_LOG.LOG_TS` と同じ値から） | 文字（23 文字） | `SYSTIMESTAMP` | システム値 → 編集 | `TO_CHAR(..., 'YYYY-MM-DD HH24:MI:SS.FF3')` | — | `plsql/pkg_ctl_common.sql:208,235` |
| 2 | 2 項目め | プログラムID【推測】 | 文字 | `g_program_id`（なければ `'UNKNOWN'`） | 固定値 → 編集 | 2.4 の #3 と同じ | — | `:216,236` |
| 3 | 3 項目め | 重要度【推測】 | 文字 | 2.4 の表の「重要度」 | 固定値 | 切らずにそのまま | — | `:237` |
| 4 | 4 項目め | エラーコード【推測】 | 文字 | 2.4 の表の「コード」 | 固定値（`FAIL_RUN` のときは システム値 → 編集） | 切らずにそのまま | — | `:238` |
| 5 | 5 項目め | エラーメッセージ【推測】 | 文字（4000 まで） | 2.4 の表の「メッセージ」 | 固定値 → 編集（2.4 の #7 と同じ分け方） | (1) 先頭 4000 文字。(2) CR を空白に。(3) LF を空白に | — | `:239` |
| 6 | 6 項目め | 対象キー【推測】 | 文字（400 まで） | 2.4 の表の「対象キー」 | 編集（NULL の行は 値なし。空のまま） | 先頭 400 文字 | — | `:240` |

（項目は `v_line` を組み立てる連結の並び `:235-240` を区切って数えた。6 項目）

### 2.6 CTL_JOB_RUN（登録・更新（`START_RUN`・`END_RUN`・`FAIL_RUN` 経由）、2 本、`plsql/pkg_ctl_common.sql:126-132,153-158,176-180`）

- **対象の行**: 1 回の実行につき 1 行。`START_RUN` が登録し、正常なら `END_RUN`、エラーなら `FAIL_RUN` が `RUN_ID` で更新する。どれも自律トランザクションで確定する。`START_RUN` が失敗すると行は無く、後の更新も 1 行も当たらない（`30-detail-design.md` の 5. の #2）。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `RUN_ID` | 実行ID | `NUMBER(12)` NOT NULL | `SEQ_CTL_RUN_ID.NEXTVAL` | システム値 | — | — | `plsql/pkg_ctl_common.sql:125,130` |
| 2 | `PROGRAM_ID` | プログラムID | `VARCHAR2(30)` NOT NULL | 定数 `c_program_id` | 固定値 → 編集 | 30 文字に切る | — | `:123,130`、`plsql/prc_dwh_deposit_balance.sql:26`、`plsql/prc_dwh_deposit_txn.sql:33` |
| 3 | `JOB_ID` | ジョブID | `VARCHAR2(30)` | 引数 `p_job_id`（`'D07_010'` / `'D07_020'`） | 移送 → 編集 | 30 文字に切る | — | `:130` |
| 4 | `PROC_DATE` | 処理日 | `DATE` NOT NULL | `CTL_PROC_DATE.PROC_DATE`（`GET_PROC_DATE`） | 移送 | — | — | `:130` |
| 5 | `START_TS` | 開始日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | — | — | `:130` |
| 6 | `END_TS` | 終了日時 | `TIMESTAMP` | NULL → `SYSTIMESTAMP` | 固定値 → システム値（更新） | 登録時は NULL、`END_RUN`・`FAIL_RUN` で更新 | — | `:130,155,178` |
| 7 | `STATUS` | 状態（R:実行中 N:正常 E:異常） | `VARCHAR2(1)` NOT NULL | 定数 | 固定値 → 固定値（更新） | 登録時 `'R'`、`END_RUN` で `'N'`、`FAIL_RUN` で `'E'` | 正常 / エラー | `:131,154,177` |
| 8 | `IN_CNT` | 入力件数 | `NUMBER(12)` | `v_in_cnt`（当日分の `STG_ACC_BALANCE` / `STG_ACC_TXN` の `COUNT(*)`） | 固定値 → 編集（更新） | 登録時 NULL、`END_RUN` で件数。エラーのときは NULL のまま | 正常のとき | `:131,156`、`plsql/prc_dwh_deposit_balance.sql:28-31`、`plsql/prc_dwh_deposit_txn.sql:35-38` |
| 9 | `OUT_CNT` | 出力件数 | `NUMBER(12)` | `v_out_cnt`（`DWH_DEPOSIT_BALANCE` / `DWH_DEPOSIT_TXN` に登録した行数 `SQL%ROWCOUNT`） | 固定値 → 編集（更新） | 登録時 NULL、`END_RUN` で件数。除外件数・削除件数は入らない | 正常のとき | `:131,157`、`plsql/prc_dwh_deposit_balance.sql:58`、`plsql/prc_dwh_deposit_txn.sql:72` |
| 10 | `MESSAGE` | メッセージ | `VARCHAR2(1000)` | `SQLERRM` | 固定値 → システム値 → 編集（更新） | 登録時 NULL、`FAIL_RUN` で先頭 1000 文字。正常なら NULL のまま | エラーのとき | `:131,179` |

DDL の列 10（`ddl/02_ctl.sql:28-37`）と照らし、漏れが無いことを確かめた。登録の列の並び 10 と値の並び 10（`plsql/pkg_ctl_common.sql:127-131`）も順が合う。

## 3. 書き出しに使われない入力

| 入力 | 項目 | 使われ方 |
|---|---|---|
| `STG_ACC_BALANCE` | `PROC_DATE`（処理日） | 条件にだけ使う（`plsql/prc_dwh_deposit_balance.sql:31,56`） |
| `STG_ACC_BALANCE` | `CLOSE_YMD`（解約日（YYYYMMDD）） | 条件にだけ使う（`:57`） |
| `STG_ACC_BALANCE` | `LOAD_SEQ`（取込レコード番号）、`OPEN_YMD`（開設日（YYYYMMDD）） | 使わない |
| `STG_ACC_TXN` | `PROC_DATE`（処理日） | 条件にだけ使う（`plsql/prc_dwh_deposit_txn.sql:38,46,69,89,100`） |
| `STG_ACC_TXN` | `LOAD_SEQ`（取込レコード番号） | 手順 8 でログに出す 100 行を選ぶ並び順にだけ使う（`:103`） |
| `STG_ACC_TXN` | `TXN_AMT`（取引金額（円）） | 2.2 の #5 に入るほか、登録か除外かを分ける条件に使う（`:70-71,90-91`） |

## 4. サンプルデータで確かめたこと

無し（このまとまりが読み書きするテーブルのデータは渡されていない。`data/hulft/` は HULFT の管理情報で、テーブルのデータではない）。

### 4.1 検算

無し。

### 4.2 データで分かったこと

無し。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 6「預金の統合」） |
