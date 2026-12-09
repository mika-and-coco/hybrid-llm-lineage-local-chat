# PKG_DELINQ_CALC データフロー

> 対象: `PKG_DELINQ_CALC`、`PRC_DELINQ_HISTORY`。`plsql/pkg_delinq_calc.sql`、`plsql/prc_delinq_history.sql`。根拠は「ファイル名:行番号」（`plsql/` は省いて書く）。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> 関連: 手順は `30-detail-design.md`、サブシステム全体のつながりは `overall/30-dataflow.md`。

この組の入口は、ジョブから渡る引数 `p_job_id` と、各プログラムが読むテーブルである。処理日は `PKG_CTL_COMMON.GET_PROC_DATE` が `CTL_PROC_DATE.PROC_DATE` を読んで返す値なので、移送元を `CTL_PROC_DATE.PROC_DATE` と書く。

## 1. このパッケージのデータの流れ

```mermaid
flowchart LR
  JOB([p_job_id<br/>ジョブID]) --> RUN
  PD[(CTL_PROC_DATE<br/>処理日付管理)] -->|GET_PROC_DATE| RUN
  RS[(DWH_REPAY_SCHEDULE<br/>返済予定)] --> RUN
  RS --> CALC
  LC[(DWH_LOAN_CONTRACT<br/>貸出契約)] --> CALC
  DC[(MST_DELINQ_CLASS<br/>延滞区分マスタ)] --> CALC
  RUN[PKG_DELINQ_CALC.RUN<br/>入口] --> PREP[PREPARE_PARTITION<br/>当日パーティションの準備]
  RUN --> CALC[CALC_DELINQUENCY<br/>延滞状況の作成]
  PREP -->|切り捨て| DD[(DWH_DELINQUENCY_DAILY<br/>延滞状況日次)]
  CALC -->|登録| DD
  DD --> HIS[PRC_DELINQ_HISTORY<br/>延滞履歴更新]
  LC --> HIS
  PD -->|GET_PROC_DATE| HIS
  JOB2([p_job_id<br/>ジョブID]) --> HIS
  HIS -->|MERGE・UPDATE| DH[(DWH_DELINQ_HISTORY<br/>延滞履歴)]
  DH --> HIS
  RUN -->|START_RUN・END_RUN・FAIL_RUN| CTL([PKG_CTL_COMMON<br/>実行管理共通])
  HIS -->|START_RUN・END_RUN・FAIL_RUN| CTL
```

### 1.1 受け取るもの

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / 定数 / システムの値） | 使うサブプログラム | 用意する側 |
|---|---|---|---|---|
| `p_job_id` | ジョブID【推測】 | 引数 | `RUN`、`PRC_DELINQ_HISTORY` | `run_plsql.sh` が環境変数 `JOB_ID`（ジョブ定義の `env=`。`D08_010` / `D08_020`）を渡す。無ければ `'MANUAL'`（`shell/run_plsql.sh:33,49`） |
| `CTL_PROC_DATE` | 処理日付管理 | テーブル（`PKG_CTL_COMMON.GET_PROC_DATE` 経由で `PROC_DATE` を読む） | `RUN`、`PRC_DELINQ_HISTORY` | `PRC_SET_PROC_DATE`（ジョブ `D01_010`。棚卸しの 6） |
| `DWH_REPAY_SCHEDULE` | 返済予定 | テーブル | `RUN`（入力件数）、`CALC_DELINQUENCY` | `PRC_DWH_REPAY_SCHEDULE`（ジョブ `D06_040`、`JN_D06_DWH_LOAN` の中。棚卸しの 6） |
| `DWH_LOAN_CONTRACT` | 貸出契約 | テーブル | `CALC_DELINQUENCY`、`PRC_DELINQ_HISTORY` | `PKG_DWH_LOAN_CONTRACT.RUN`（ジョブ `D06_010`。棚卸しの 6） |
| `MST_DELINQ_CLASS` | 延滞区分マスタ | テーブル | `CALC_DELINQUENCY` | 主管部署が画面で保守（引き継ぎ資料による。`docs/README.md:35`）。初期値は `00_param.sql:66-78` |
| `DWH_DELINQUENCY_DAILY` | 延滞状況日次 | テーブル | `PRC_DELINQ_HISTORY` | この組の `CALC_DELINQUENCY`（同じ `JN_D08_DELINQ` の先行ジョブ `D08_010`） |
| `DWH_DELINQ_HISTORY` | 延滞履歴 | テーブル（自分で書く表を突き合わせに読む） | `PRC_DELINQ_HISTORY` | この組の `PRC_DELINQ_HISTORY`（前の日までの実行） |
| `c_program_id` | プログラムID【推測】 | 定数（`'PKG_DELINQ_CALC'` / `'PRC_DELINQ_HISTORY'`） | `RUN`、`PRC_DELINQ_HISTORY` | ソース（`pkg_delinq_calc.sql:28`、`prc_delinq_history.sql:19`） |
| `c_table_name` | 対象テーブル名【推測】 | 定数（`'DWH_DELINQUENCY_DAILY'`） | `PREPARE_PARTITION` | ソース（`pkg_delinq_calc.sql:29`） |
| `SYSTIMESTAMP` | — | システムの値 | `CALC_DELINQUENCY`、`PRC_DELINQ_HISTORY` | DB サーバー |
| 実行 ID | 実行ID【推測】 | システムの値（`START_RUN` が返すシーケンス `SEQ_CTL_RUN_ID` の値。`pkg_ctl_common.sql:125`） | `RUN`、`CALC_DELINQUENCY`、`PRC_DELINQ_HISTORY` | `PKG_CTL_COMMON.START_RUN` |

### 1.2 書き出すもの

| # | 名前 | 論理名 | 種類 | 操作（登録 / 更新 / 削除 / ファイル出力 / 戻り値） | サブプログラム | 項目数 | 受け取る側 |
|---:|---|---|---|---|---|---:|---|
| 1 | `DWH_DELINQUENCY_DAILY`（処理日のパーティション） | 延滞状況日次 | テーブル | 削除（パーティションの切り捨て。`PKG_PARTITION_UTIL.TRUNCATE_FOR` 経由） | `PREPARE_PARTITION` | 16（行ごと消す） | 同じ表の 2 を入れる前の準備 |
| 2 | `DWH_DELINQUENCY_DAILY` | 延滞状況日次 | テーブル | 登録 | `CALC_DELINQUENCY` | 16 | `PRC_DELINQ_HISTORY`（この組）、`PRC_MRT_DELINQ_SUMMARY_D`、`PRC_MRT_CUSTOMER_EXPOSURE`、`PRC_MRT_COLLECTION_LIST`、`PRC_RPT_DELINQ_DAILY_LIST`、`PRC_LOAN_MONTH_END`、ビュー `V_DELINQ_CURRENT`（棚卸しの 6） |
| 3 | `DWH_DELINQ_HISTORY` | 延滞履歴 | テーブル | 更新（`MERGE` の一致したとき。継続） | `PRC_DELINQ_HISTORY` | 10 | `PRC_MRT_DELINQ_SUMMARY_M`（棚卸しの 6）、翌日以降の `PRC_DELINQ_HISTORY` |
| 4 | `DWH_DELINQ_HISTORY` | 延滞履歴 | テーブル | 登録（`MERGE` の一致しないとき。発生） | `PRC_DELINQ_HISTORY` | 10 | 同上 |
| 5 | `DWH_DELINQ_HISTORY` | 延滞履歴 | テーブル | 更新（解消） | `PRC_DELINQ_HISTORY` | 10 | 同上 |
| 6 | `PKG_CTL_COMMON` の `START_RUN`・`END_RUN`・`FAIL_RUN` に渡す値（`PKG_DELINQ_CALC`） | 実行管理共通 | 引数（呼び出し先が `CTL_JOB_RUN`・`CTL_ERROR_LOG` に書く） | 戻り値（呼び出し先への引数） | `RUN` | 7 | `PKG_CTL_COMMON`（実行管理）、日次終了の確認 `day_end.sh`（棚卸しの 3） |
| 7 | `PKG_CTL_COMMON` の `START_RUN`・`END_RUN`・`FAIL_RUN` に渡す値（`PRC_DELINQ_HISTORY`） | 実行管理共通 | 同上 | 戻り値（呼び出し先への引数） | `PRC_DELINQ_HISTORY` | 7 | 同上 |

- `CALC_DELINQUENCY` の OUT 引数 `p_out_cnt` は `RUN` の中だけで使い、6 の出力件数になる（`pkg_delinq_calc.sql:118,145,148`）。外へは返らない。
- `DBMS_OUTPUT.PUT_LINE`: この組の中には無い。呼び出し先の `PKG_CTL_COMMON` が失敗したときに出す行は、`run_plsql.sh` のログファイル（`/cdwh/log/<プログラムID>_<日時>.log`、上書きで新しく作る。`shell/run_plsql.sh:59,63`）に入るが、この組が書くものではない。

## 2. 書き出すものごとの移送と編集

### 2.1 DWH_DELINQUENCY_DAILY 処理日のパーティション（削除、PREPARE_PARTITION、`pkg_delinq_calc.sql:37-38`）

- **対象の行**: `BASE_DATE`（基準日）が処理日のパーティションに入る行すべて。パーティションは日ごと（`INTERVAL (NUMTODSINTERVAL(1, 'DAY'))`。`ddl/04_dwh.sql:295`）。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | （処理日のパーティションの全行・全項目） | 延滞状況日次 | — | `CTL_PROC_DATE.PROC_DATE`（処理日）、定数 `'DWH_DELINQUENCY_DAILY'` | — | `ALTER TABLE DWH_DELINQUENCY_DAILY TRUNCATE PARTITION FOR (DATE '<処理日>') UPDATE INDEXES` で行を消す（呼び出し先が日付を `YYYY-MM-DD` の文字にして組み立てる。`pkg_partition_util.sql:58,92-93`） | パーティションが無いとき（ORA-02149）は消さずに記録して進む（`pkg_partition_util.sql:94-97`） | `pkg_delinq_calc.sql:29,37-38` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 切り捨て | 処理日のパーティションの行が 0 になる | 処理日 | `pkg_delinq_calc.sql:38` |

### 2.2 DWH_DELINQUENCY_DAILY（登録、CALC_DELINQUENCY、`pkg_delinq_calc.sql:52-116`）

- **対象の行**: 約定日が処理日より前で未収額が正の回を持ち、契約の状態が `'10'`（実行中）で、延滞月数が延滞区分マスタの範囲に当たる貸出。1 貸出 1 行（区分の範囲が重なれば区分の数だけ。30-detail-design.md の 3.2 の手順 3）。
- **並び順**: 指定なし（`ORDER BY` が無い）。
- **レイアウト**: テーブルなので無し。

列の並び（`:53-68`）と値の並び（`:97-112`）を 1 つずつ対にして照らした。16 列と 16 値で、順はそろっている。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_DATE` | 基準日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | `GET_PROC_DATE` の値（`v_proc_date` → `p_proc_date`）をそのまま入れる | — | `pkg_delinq_calc.sql:53,97,132,145` |
| 2 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` | `DWH_REPAY_SCHEDULE.LOAN_NO`（貸出番号） | 移送 | `unpaid` のまとめのキーを、`calc` を通してそのまま入れる | — | `pkg_delinq_calc.sql:54,72,79,83,98` |
| 3 | `CUST_NO` | 顧客番号 | `VARCHAR2(10)` | `DWH_LOAN_CONTRACT.CUST_NO`（顧客番号。`NUMBER(10)`） | 編集 | 1. 契約の `CUST_NO`（数値）を取る。2. 文字の列に入れるので、数値から文字へ暗黙に変換される。書式を指定しない変換なので、先頭のゼロは付かないと考えられる【推測】（30-detail-design.md の 5 の #3） | — | `pkg_delinq_calc.sql:55,84,99`、`ddl/04_dwh.sql:116,278` |
| 4 | `BRANCH_CD` | 取扱店番 | `VARCHAR2(4)` | `DWH_LOAN_CONTRACT.BRANCH_CD`（取扱店番） | 移送 | そのまま入れる（どちらも `VARCHAR2(4)`） | — | `pkg_delinq_calc.sql:56,85,100`、`ddl/04_dwh.sql:117,279` |
| 5 | `PRODUCT_CD` | 融資商品コード | `VARCHAR2(6)` | `DWH_LOAN_CONTRACT.PRODUCT_CD`（融資商品コード） | 移送 | そのまま入れる（どちらも `VARCHAR2(6)`） | — | `pkg_delinq_calc.sql:57,86,101`、`ddl/04_dwh.sql:118,280` |
| 6 | `OLDEST_DUE_DATE` | 最も古い未収の約定日 | `DATE` | `DWH_REPAY_SCHEDULE.DUE_DATE`（約定日） | 編集 | 1. 約定日が処理日より前で未収額が正の回に絞る。2. 貸出ごとに `MIN` を取る | — | `pkg_delinq_calc.sql:58,73,77-79,87,102` |
| 7 | `DELINQ_DAYS` | 延滞日数 | `NUMBER(5)` | `CTL_PROC_DATE.PROC_DATE`（処理日）、`DWH_REPAY_SCHEDULE.DUE_DATE`（約定日） | 編集 | 1. 6 の値を求める。2. 処理日 − 6 の値（丸めなし）。時刻が入るときの扱いは 30-detail-design.md の 5 の #14 | — | `pkg_delinq_calc.sql:59,90,103` |
| 8 | `DELINQ_MONTHS` | 延滞月数 | `NUMBER(3)` | 同上 | 編集 | 1. 処理日 − 6 の値。2. 30 で割る。3. `TRUNC` で小数点以下を切り捨てる（0 桁） | — | `pkg_delinq_calc.sql:60,91,104` |
| 9 | `DELINQ_CLASS` | 延滞区分 | `VARCHAR2(1)` | `MST_DELINQ_CLASS.DELINQ_CLASS`（延滞区分） | 編集 | 1. 8 の値を求める。2. `FROM_MONTHS`（延滞月数（以上））≦ 8 の値、かつ（`TO_MONTHS`（延滞月数（未満。NULL は上限なし））が NULL または 8 の値 < `TO_MONTHS`）の区分を結合で選ぶ。3. 選んだ区分の `DELINQ_CLASS` を入れる | 当たる区分が無い貸出は行ごと落ちる | `pkg_delinq_calc.sql:61,105,114-116` |
| 10 | `UNPAID_PRINCIPAL` | 未収元金（円） | `NUMBER(15)` | `DWH_REPAY_SCHEDULE.SCHED_PRINCIPAL`（約定元金（円））、`DWH_REPAY_SCHEDULE.PAID_PRINCIPAL`（入金済元金（円）） | 編集 | 1. 約定日が処理日より前で未収額が正の回に絞る。2. 回ごとに `SCHED_PRINCIPAL − NVL(PAID_PRINCIPAL, 0)`。3. 貸出ごとに `SUM`。丸めなし | — | `pkg_delinq_calc.sql:62,74,77-79,88,106` |
| 11 | `UNPAID_INTEREST` | 未収利息（円） | `NUMBER(15)` | `DWH_REPAY_SCHEDULE.SCHED_INTEREST`（約定利息（円））、`DWH_REPAY_SCHEDULE.PAID_INTEREST`（入金済利息（円）） | 編集 | 1. 10 と同じ回に絞る。2. 回ごとに `SCHED_INTEREST − NVL(PAID_INTEREST, 0)`。3. 貸出ごとに `SUM`。丸めなし | — | `pkg_delinq_calc.sql:63,75,77-79,89,107` |
| 12 | `DELINQ_3M_FLG` | 三月以上延滞フラグ（1:該当） | `CHAR(1)` | 7 の計算の値 | 編集 | 7 の値（丸める前の計算の値）が 90 以上なら `'1'`、それ以外は `'0'` | — | `pkg_delinq_calc.sql:64,108` |
| 13 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま入れる | — | `pkg_delinq_calc.sql:65,109` |
| 14 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま入れる | — | `pkg_delinq_calc.sql:66,110` |
| 15 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | 実行 ID（`START_RUN` が返すシーケンスの値） | システム値 | `v_run_id` → `p_run_id` をそのまま入れる。`START_RUN` が失敗すると NULL で、`NOT NULL` の違反になる（30-detail-design.md の 5 の #13） | — | `pkg_delinq_calc.sql:67,111,131,145`、`pkg_ctl_common.sql:125,135` |
| 16 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | そのまま入れる | — | `pkg_delinq_calc.sql:68,112` |

DDL の列（`ddl/04_dwh.sql:276-291` の 16 列）と照らし、漏れは無い。既定値・値なしの項目は無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| `unpaid` の絞り込み | 行が減る（返済予定の回のうち、延滞している回だけ残る） | `DUE_DATE < 処理日` かつ `UNPAID_AMT > 0` | `pkg_delinq_calc.sql:77-78` |
| `unpaid` のまとめ | まとまる（回 → 1 貸出 1 行） | `LOAN_NO` | `pkg_delinq_calc.sql:79` |
| 契約との結合 | 行が減る（契約が無い貸出、状態が `'10'` でない貸出が落ちる）。1 貸出 1 行のまま | `LOAN_NO`、`STATUS_CD = '10'` | `pkg_delinq_calc.sql:93-95` |
| 延滞区分マスタとの結合 | 行が減る（範囲に当たらない貸出）／増える（範囲が重なると 1 貸出が複数行。主キーの重複でエラー） | 延滞月数とマスタの範囲 | `pkg_delinq_calc.sql:114-116`、`ddl/04_dwh.sql:292` |

### 2.3 DWH_DELINQ_HISTORY（更新・継続、PRC_DELINQ_HISTORY、`prc_delinq_history.sql:41-57`）

- **対象の行**: 当日の延滞状況日次にある貸出の、継続中（`DELINQ_END_DATE` が NULL）の履歴の行。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

`MERGE` の入口の `d` は、`DWH_DELINQUENCY_DAILY` の `BASE_DATE = 処理日` の行（`:42-49`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` | — | 変更なし | `SET` に無い（突き合わせのキー） | — | `prc_delinq_history.sql:50,53-57` |
| 2 | `DELINQ_START_DATE` | 延滞開始日 | `DATE` | — | 変更なし | `SET` に無い | — | `prc_delinq_history.sql:53-57` |
| 3 | `DELINQ_END_DATE` | 延滞解消日（継続中は NULL） | `DATE` | — | 変更なし | `SET` に無い（NULL のまま） | — | `prc_delinq_history.sql:51,53-57` |
| 4 | `MAX_DELINQ_DAYS` | 最大延滞日数 | `NUMBER(5)` | `DWH_DELINQ_HISTORY.MAX_DELINQ_DAYS`（最大延滞日数）、`DWH_DELINQUENCY_DAILY.DELINQ_DAYS`（延滞日数） | 編集 | `GREATEST(今の値, 当日の延滞日数)` | — | `prc_delinq_history.sql:54` |
| 5 | `MAX_DELINQ_CLASS` | 最大延滞区分 | `VARCHAR2(1)` | `DWH_DELINQ_HISTORY.MAX_DELINQ_CLASS`（最大延滞区分）、`DWH_DELINQUENCY_DAILY.DELINQ_CLASS`（延滞区分） | 編集 | `GREATEST(今の値, 当日の延滞区分)`。文字として比べる | — | `prc_delinq_history.sql:55` |
| 6 | `CURE_KBN` | 解消区分（1:入金 2:条件変更 3:償却 4:完済） | `VARCHAR2(1)` | — | 変更なし | `SET` に無い（継続中の行なので NULL のまま【推測】。登録のときは NULL。2.4 の 6） | — | `prc_delinq_history.sql:53-57` |
| 7 | `INS_PROC_DATE` | 登録処理日 | `DATE` | — | 変更なし | `SET` に無い | — | `prc_delinq_history.sql:53-57` |
| 8 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま入れる | — | `prc_delinq_history.sql:28,56` |
| 9 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | — | 変更なし | `SET` に無い | — | `prc_delinq_history.sql:53-57` |
| 10 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | そのまま入れる | — | `prc_delinq_history.sql:57` |

DDL の列（`ddl/04_dwh.sql:317-326` の 10 列）と照らし、漏れは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 入口 | 延滞状況日次の処理日の行だけ（1 貸出 1 行） | `BASE_DATE = 処理日` | `prc_delinq_history.sql:48` |
| 突き合わせ | 継続中の履歴がある貸出だけ更新に進む | `LOAN_NO` が同じ、`DELINQ_END_DATE IS NULL` | `prc_delinq_history.sql:50-52` |

### 2.4 DWH_DELINQ_HISTORY（登録・発生、PRC_DELINQ_HISTORY、`prc_delinq_history.sql:58-82`）

- **対象の行**: 当日の延滞状況日次にあり、継続中の履歴が無い貸出。1 貸出 1 行。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

列の並び（`:60-69`）と値の並び（`:72-81`）を 1 つずつ対にして照らした。10 列と 10 値で、順はそろっている。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` | `DWH_DELINQUENCY_DAILY.LOAN_NO`（貸出番号） | 移送 | そのまま入れる | — | `prc_delinq_history.sql:60,72` |
| 2 | `DELINQ_START_DATE` | 延滞開始日 | `DATE` | `DWH_DELINQUENCY_DAILY.OLDEST_DUE_DATE`（最も古い未収の約定日） | 編集 | 最も古い未収の約定日 + 1（日） | — | `prc_delinq_history.sql:61,73` |
| 3 | `DELINQ_END_DATE` | 延滞解消日（継続中は NULL） | `DATE` | `NULL` | 固定値 | NULL を入れる | — | `prc_delinq_history.sql:62,74` |
| 4 | `MAX_DELINQ_DAYS` | 最大延滞日数 | `NUMBER(5)` | `DWH_DELINQUENCY_DAILY.DELINQ_DAYS`（延滞日数） | 移送 | そのまま入れる | — | `prc_delinq_history.sql:63,75` |
| 5 | `MAX_DELINQ_CLASS` | 最大延滞区分 | `VARCHAR2(1)` | `DWH_DELINQUENCY_DAILY.DELINQ_CLASS`（延滞区分） | 移送 | そのまま入れる | — | `prc_delinq_history.sql:64,76` |
| 6 | `CURE_KBN` | 解消区分（1:入金 2:条件変更 3:償却 4:完済） | `VARCHAR2(1)` | `NULL` | 固定値 | NULL を入れる | — | `prc_delinq_history.sql:65,77` |
| 7 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま入れる | — | `prc_delinq_history.sql:66,78` |
| 8 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま入れる | — | `prc_delinq_history.sql:67,79` |
| 9 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | 実行 ID（`START_RUN` が返すシーケンスの値） | システム値 | そのまま入れる。NULL なら `NOT NULL` の違反（30-detail-design.md の 5 の #13） | — | `prc_delinq_history.sql:27,68,80` |
| 10 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | そのまま入れる | — | `prc_delinq_history.sql:69,81` |

DDL の列（10 列）と照らし、漏れは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 突き合わせ | 継続中の履歴が無い貸出だけ登録に進む | `LOAN_NO` が同じ、`DELINQ_END_DATE IS NULL` の行が無い | `prc_delinq_history.sql:50-51,58` |

### 2.5 DWH_DELINQ_HISTORY（更新・解消、PRC_DELINQ_HISTORY、`prc_delinq_history.sql:91-110`）

- **対象の行**: 継続中（`DELINQ_END_DATE` が NULL）の履歴のうち、当日の延滞状況日次に同じ貸出番号の行が無いもの。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` | — | 変更なし | `SET` に無い | — | `prc_delinq_history.sql:92-103` |
| 2 | `DELINQ_START_DATE` | 延滞開始日 | `DATE` | — | 変更なし | `SET` に無い | — | `prc_delinq_history.sql:92-103` |
| 3 | `DELINQ_END_DATE` | 延滞解消日（継続中は NULL） | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま入れる | — | `prc_delinq_history.sql:92` |
| 4 | `MAX_DELINQ_DAYS` | 最大延滞日数 | `NUMBER(5)` | — | 変更なし | `SET` に無い | — | `prc_delinq_history.sql:92-103` |
| 5 | `MAX_DELINQ_CLASS` | 最大延滞区分 | `VARCHAR2(1)` | — | 変更なし | `SET` に無い | — | `prc_delinq_history.sql:92-103` |
| 6 | `CURE_KBN` | 解消区分（1:入金 2:条件変更 3:償却 4:完済） | `VARCHAR2(1)` | `DWH_LOAN_CONTRACT.STATUS_CD`（契約状態）、`DWH_LOAN_CONTRACT.RESTRUCT_FLG`（条件変更フラグ） | 編集 | 貸出番号で契約を 1 行引き、上から順に: `STATUS_CD = '90'` なら `'4'`、`RESTRUCT_FLG = '1'` なら `'2'`、それ以外は `'1'`。契約が無ければ NULL（30-detail-design.md の 3.4 の判定の表） | — | `prc_delinq_history.sql:93-101` |
| 7 | `INS_PROC_DATE` | 登録処理日 | `DATE` | — | 変更なし | `SET` に無い | — | `prc_delinq_history.sql:92-103` |
| 8 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | そのまま入れる | — | `prc_delinq_history.sql:102` |
| 9 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | — | 変更なし | `SET` に無い | — | `prc_delinq_history.sql:92-103` |
| 10 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | そのまま入れる | — | `prc_delinq_history.sql:103` |

DDL の列（10 列）と照らし、漏れは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 継続中の履歴 | 解消日が NULL の行だけ | `DELINQ_END_DATE IS NULL` | `prc_delinq_history.sql:104` |
| 当日の延滞状況に無い | 当日の延滞状況日次にある貸出の行が外れる | `NOT EXISTS`（`BASE_DATE = 処理日`、`LOAN_NO` が同じ） | `prc_delinq_history.sql:105-110` |

### 2.6 PKG_CTL_COMMON に渡す値（PKG_DELINQ_CALC、戻り値（呼び出し先への引数）、RUN、`pkg_delinq_calc.sql:131,148,152`）

- **対象の行**: 1 回の実行につき、開始 1 回、正常終了か異常終了のどちらか 1 回。
- **並び順・レイアウト**: 無し。呼び出し先が `CTL_JOB_RUN`（実行管理）の `RUN_ID`・`PROGRAM_ID`・`JOB_ID`・`IN_CNT`・`OUT_CNT`・`MESSAGE` に書く（`pkg_ctl_common.sql:126-132,153-158,176-180`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `START_RUN` の `p_program_id` | プログラムID | `VARCHAR2` | 定数 `c_program_id`（`'PKG_DELINQ_CALC'`） | 固定値 | そのまま渡す | 毎回 | `pkg_delinq_calc.sql:28,131` |
| 2 | `START_RUN` の `p_job_id` | ジョブID | `VARCHAR2` | 引数 `p_job_id` | 移送 | そのまま渡す | 毎回 | `pkg_delinq_calc.sql:124,131` |
| 3 | `END_RUN` の `p_run_id` | 実行ID | `NUMBER` | 実行 ID（`START_RUN` の戻り値） | システム値 | そのまま渡す | 正常のとき | `pkg_delinq_calc.sql:131,148` |
| 4 | `END_RUN` の `p_in_cnt` | 入力件数 | `NUMBER` | `DWH_REPAY_SCHEDULE`（返済予定）の行の数 | 編集 | `DUE_DATE < 処理日` かつ `UNPAID_AMT > 0` の回の `COUNT(*)` | 正常のとき | `pkg_delinq_calc.sql:138-142,148` |
| 5 | `END_RUN` の `p_out_cnt` | 出力件数 | `NUMBER` | 2.2 の登録の行数 | 編集 | `SQL%ROWCOUNT` → `p_out_cnt` → `v_out_cnt` | 正常のとき | `pkg_delinq_calc.sql:118,145,148` |
| 6 | `FAIL_RUN` の `p_run_id` | 実行ID | `NUMBER` | 実行 ID（`START_RUN` の戻り値） | システム値 | そのまま渡す | 例外のとき | `pkg_delinq_calc.sql:152` |
| 7 | `FAIL_RUN` の `p_message` | メッセージ | `VARCHAR2` | `SQLERRM` | システム値 | そのまま渡す（呼び出し先が 1,000 文字で切る。`pkg_ctl_common.sql:179`） | 例外のとき | `pkg_delinq_calc.sql:152` |

#### 行の絞り込みと単位の変わり目

無し。

### 2.7 PKG_CTL_COMMON に渡す値（PRC_DELINQ_HISTORY、戻り値（呼び出し先への引数）、PRC_DELINQ_HISTORY、`prc_delinq_history.sql:27,115,119`）

- **対象の行・並び順・レイアウト**: 2.6 と同じ。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `START_RUN` の `p_program_id` | プログラムID | `VARCHAR2` | 定数 `c_program_id`（`'PRC_DELINQ_HISTORY'`） | 固定値 | そのまま渡す | 毎回 | `prc_delinq_history.sql:19,27` |
| 2 | `START_RUN` の `p_job_id` | ジョブID | `VARCHAR2` | 引数 `p_job_id` | 移送 | そのまま渡す | 毎回 | `prc_delinq_history.sql:3,27` |
| 3 | `END_RUN` の `p_run_id` | 実行ID | `NUMBER` | 実行 ID（`START_RUN` の戻り値） | システム値 | そのまま渡す | 正常のとき | `prc_delinq_history.sql:27,115` |
| 4 | `END_RUN` の `p_in_cnt` | 入力件数 | `NUMBER` | `DWH_DELINQUENCY_DAILY`（延滞状況日次）の行の数 | 編集 | `BASE_DATE = 処理日` の `COUNT(*)` | 正常のとき | `prc_delinq_history.sql:31-34,115` |
| 5 | `END_RUN` の `p_out_cnt` | 出力件数 | `NUMBER` | 2.3・2.4・2.5 の行数 | 編集 | 1. `MERGE` の `SQL%ROWCOUNT`（2.3 と 2.4 の合計）を `v_merge_cnt` に。2. 解消の `UPDATE` の `SQL%ROWCOUNT`（2.5）を `v_cure_cnt` に。3. 1 + 2 | 正常のとき | `prc_delinq_history.sql:84,112,115` |
| 6 | `FAIL_RUN` の `p_run_id` | 実行ID | `NUMBER` | 実行 ID（`START_RUN` の戻り値） | システム値 | そのまま渡す | 例外のとき | `prc_delinq_history.sql:119` |
| 7 | `FAIL_RUN` の `p_message` | メッセージ | `VARCHAR2` | `SQLERRM` | システム値 | そのまま渡す | 例外のとき | `prc_delinq_history.sql:119` |

#### 行の絞り込みと単位の変わり目

無し。

### 2.8 DWH_DELINQ_HISTORY の 1 行が通る順（日をまたいで）

同じ行が、発生の日に 2.4 で登録され、続く日に 2.3 で更新され、解消の日に 2.5 で更新される。同じ日の実行の中では、2.4・2.3 で触った行（当日の延滞状況にある貸出）は 2.5 には当たらない（`prc_delinq_history.sql:105-110`）。日をまたいだ通り方を、項目ごとに通った順に書く。

| # | 出力の項目 | 論理名 | 区分（通った順） |
|---:|---|---|---|
| 1 | `LOAN_NO` | 貸出番号 | 移送（登録）→ 変更なし |
| 2 | `DELINQ_START_DATE` | 延滞開始日 | 編集（登録）→ 変更なし |
| 3 | `DELINQ_END_DATE` | 延滞解消日（継続中は NULL） | 固定値（登録）→ 変更なし（継続）→ 移送（解消の更新） |
| 4 | `MAX_DELINQ_DAYS` | 最大延滞日数 | 移送（登録）→ 編集（継続の更新）→ 変更なし（解消） |
| 5 | `MAX_DELINQ_CLASS` | 最大延滞区分 | 移送（登録）→ 編集（継続の更新）→ 変更なし（解消） |
| 6 | `CURE_KBN` | 解消区分（1:入金 2:条件変更 3:償却 4:完済） | 固定値（登録）→ 変更なし（継続）→ 編集（解消の更新） |
| 7 | `INS_PROC_DATE` | 登録処理日 | 移送（登録）→ 変更なし |
| 8 | `UPD_PROC_DATE` | 更新処理日 | 移送（登録）→ 移送（継続の更新）→ 移送（解消の更新） |
| 9 | `INS_RUN_ID` | 登録実行ID | システム値（登録）→ 変更なし |
| 10 | `UPD_TS` | 更新日時 | システム値（登録）→ システム値（継続の更新）→ システム値（解消の更新） |

## 3. 書き出しに使われない入力

| 入力 | 項目 | 使われ方 |
|---|---|---|
| `DWH_REPAY_SCHEDULE` | `UNPAID_AMT`（未収額（円）） | 条件にだけ使う（`pkg_delinq_calc.sql:78,142`） |
| `DWH_REPAY_SCHEDULE` | `DUE_DATE`（約定日） | 条件と 2.2 の 6〜8 に使う |
| `DWH_REPAY_SCHEDULE` | `SCHED_NO`、`FULLY_PAID_FLG`、`INS_PROC_DATE`、`UPD_PROC_DATE`、`INS_RUN_ID`、`UPD_TS` | 使わない |
| `DWH_LOAN_CONTRACT` | `STATUS_CD`（契約状態） | `CALC_DELINQUENCY` では条件にだけ使う（`pkg_delinq_calc.sql:95`）。`PRC_DELINQ_HISTORY` では 2.5 の 6 に使う |
| `DWH_LOAN_CONTRACT` | `RESTRUCT_FLG`（条件変更フラグ） | 2.5 の 6 にだけ使う |
| `DWH_LOAN_CONTRACT` | `CONTRACT_DATE`、`MATURITY_DATE`、`CONTRACT_AMT`、`RATE`、`REPAY_METHOD`、`REPAY_DAY`、`CLOSE_DATE`、監査列 4 つ | 使わない |
| `MST_DELINQ_CLASS` | `FROM_MONTHS`、`TO_MONTHS` | 結合の条件にだけ使う（`pkg_delinq_calc.sql:115-116`） |
| `MST_DELINQ_CLASS` | `CLASS_NAME`、`SORT_NO`、`UPD_TS` | 使わない |
| `DWH_DELINQUENCY_DAILY` | `BASE_DATE` | `PRC_DELINQ_HISTORY` の条件にだけ使う（`prc_delinq_history.sql:34,48,108`） |
| `DWH_DELINQUENCY_DAILY` | `CUST_NO`、`BRANCH_CD`、`PRODUCT_CD`、`DELINQ_MONTHS`、`UNPAID_PRINCIPAL`、`UNPAID_INTEREST`、`DELINQ_3M_FLG`、監査列 4 つ | `PRC_DELINQ_HISTORY` は使わない（この組の後ろの処理が使う） |
| `DWH_DELINQ_HISTORY` | `LOAN_NO`、`DELINQ_END_DATE` | 突き合わせと条件に使う（`prc_delinq_history.sql:50-51,100,104,109`） |

## 4. サンプルデータで確かめたこと

無し（テーブルのデータが渡されていない。棚卸しの 7「サンプルデータ」）。

### 4.1 検算

無し。

### 4.2 データで分かったこと

無し。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書） |
