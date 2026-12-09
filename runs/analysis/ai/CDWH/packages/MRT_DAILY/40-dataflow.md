# MRT_DAILY（日次の集計（MRT）） データフロー

> 対象: `plsql/prc_mrt_delinq_summary_d.sql`、`plsql/prc_mrt_customer_exposure.sql`、`plsql/prc_mrt_collection_list.sql`、`plsql/prc_mrt_analytics_mask.sql`（単独プロシージャ 4 本）。根拠は「ファイル名:行番号」（`plsql/` は省いて書く）。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> 関連: 手順は `30-detail-design.md`、サブシステム全体のつながりは `overall/30-dataflow.md`。
> 入口: 4 本が受け取る値は引数 `p_job_id` と、テーブルの値である。処理日は `PKG_CTL_COMMON.GET_PROC_DATE` が `CTL_PROC_DATE.PROC_DATE`（処理日）から返す値なので、この組では `CTL_PROC_DATE.PROC_DATE` からの「移送」として数える。実行ID は `PKG_CTL_COMMON.START_RUN` がシーケンス `SEQ_CTL_RUN_ID` から払い出す値（`pkg_ctl_common.sql:125`）なので「システム値」とする。

## 1. このパッケージのデータの流れ

```mermaid
flowchart LR
  JOB([p_job_id<br/>ジョブID]) --> S1 & S2 & S3 & S4
  PD[(CTL_PROC_DATE<br/>処理日付管理)] --> S1 & S2 & S3 & S4
  PRM[(CTL_PARAM<br/>パラメータ)] --> S3
  DD[(DWH_DELINQUENCY_DAILY<br/>延滞状況日次)] --> S1 & S2 & S3
  LB[(DWH_LOAN_BALANCE_DAILY<br/>貸出残高日次)] --> S1 & S2
  LC[(DWH_LOAN_CONTRACT<br/>貸出契約)] --> S2
  DB[(DWH_DEPOSIT_BALANCE<br/>預金残高日次)] --> S2 & S3
  RR[(DWH_REPAY_RESULT<br/>返済実績)] --> S3
  CU[(DWH_CUSTOMER<br/>顧客（履歴）)] --> S4
  CT[(DWH_CUSTOMER_CONTACT<br/>顧客連絡先)] --> S4
  ORT[(DWH_OBLIGOR_RATING<br/>債務者区分（月次）)] --> S4
  S1[PRC_MRT_DELINQ_SUMMARY_D<br/>延滞集計（日次）] --> O1[(MRT_DELINQ_SUMMARY_D<br/>延滞集計日次)]
  S2[PRC_MRT_CUSTOMER_EXPOSURE<br/>顧客別与信残高集計] --> O2[(MRT_CUSTOMER_EXPOSURE<br/>顧客別与信残高)]
  S3[PRC_MRT_COLLECTION_LIST<br/>督促対象抽出] --> O3[(MRT_COLLECTION_LIST<br/>督促対象)]
  O2 --> S4
  KM[(DWH_CUST_KEY_MAP<br/>顧客キー対応表)] --> S4
  S4[PRC_MRT_ANALYTICS_MASK<br/>分析用顧客の作成（マスク）] --> KM
  S4 --> O5[(MRT_CUSTOMER_MSK<br/>分析用顧客（マスク済み）)]
  S1 & S2 & S3 & S4 --> CTL([PKG_CTL_COMMON<br/>実行管理共通への引数])
  S1 --> PU([PKG_PARTITION_UTIL<br/>パーティション操作共通への引数])
```

### 1.1 受け取るもの

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / 定数 / システムの値） | 使うサブプログラム | 用意する側 |
|---|---|---|---|---|
| `p_job_id` | 【不明】（ジョブID【推測】。引数なので一覧に載せず、名前とコメント `shell/run_plsql.sh:10` から） | 引数 | 4 本とも | `run_plsql.sh` が環境変数 `JOB_ID`（ジョブ定義の `env=`）から渡す |
| `CTL_PROC_DATE` | 処理日付管理 | テーブル（`GET_PROC_DATE` 経由） | 4 本とも | `PRC_SET_PROC_DATE`（`D01_010`） |
| `CTL_PARAM` | パラメータ | テーブル（`GET_PARAM` 経由） | `PRC_MRT_COLLECTION_LIST` | ジョブからは更新されない（初期値は `00_param.sql`、運用ロールに `INSERT`・`UPDATE` 権限。`ddl/08_grant.sql:44`） |
| `DWH_DELINQUENCY_DAILY` | 延滞状況日次 | テーブル | 延滞集計（日次）、顧客別与信残高集計、督促対象抽出 | `PKG_DELINQ_CALC.CALC_DELINQUENCY`（`JN_D08_DELINQ`） |
| `DWH_LOAN_BALANCE_DAILY` | 貸出残高日次 | テーブル | 延滞集計（日次）、顧客別与信残高集計 | `PRC_DWH_LOAN_BALANCE`（`JN_D06_DWH_LOAN`） |
| `DWH_LOAN_CONTRACT` | 貸出契約 | テーブル | 顧客別与信残高集計 | `PKG_DWH_LOAN_CONTRACT.RUN`（`JN_D06_DWH_LOAN`） |
| `DWH_DEPOSIT_BALANCE` | 預金残高日次 | テーブル | 顧客別与信残高集計、督促対象抽出 | `PRC_DWH_DEPOSIT_BALANCE`（`JN_D07_DWH_ACC`） |
| `DWH_REPAY_RESULT` | 返済実績 | テーブル | 督促対象抽出 | `PRC_DWH_REPAY_RESULT`（`JN_D06_DWH_LOAN`） |
| `DWH_CUSTOMER` | 顧客（履歴） | テーブル | 分析用顧客の作成（マスク） | `PKG_DWH_CUSTOMER.RUN`（`JN_D05_DWH_CUST`） |
| `DWH_CUSTOMER_CONTACT` | 顧客連絡先 | テーブル | 分析用顧客の作成（マスク） | `PRC_DWH_CUSTOMER_CONTACT`（`JN_D05_DWH_CUST`） |
| `DWH_OBLIGOR_RATING` | 債務者区分（月次） | テーブル | 分析用顧客の作成（マスク） | `PKG_OBLIGOR_RATING.BUILD_RATING`（月次の `JN_M02_RATING`） |
| `DWH_CUST_KEY_MAP` | 顧客キー対応表 | テーブル（自分で書いて読む） | 分析用顧客の作成（マスク） | この組の `PRC_MRT_ANALYTICS_MASK` 自身 |
| `MRT_CUSTOMER_EXPOSURE` | 顧客別与信残高 | テーブル（組の中で書いて読む） | 分析用顧客の作成（マスク） | この組の `PRC_MRT_CUSTOMER_EXPOSURE`（`D09_020`） |
| `SEQ_CTL_RUN_ID` の値 | 【不明】（シーケンス。DDL にコメントが無い） | システムの値（`START_RUN` の戻り値） | 4 本とも | `PKG_CTL_COMMON.START_RUN` |
| `SYSTIMESTAMP`、`SYS_GUID()` | — | システムの値 | 4 本とも（`SYS_GUID()` は分析用顧客だけ） | Oracle |
| `c_program_id`、`c_table_name`、`c_kbn_corp` | — | 定数 | 30-detail-design.md の 2. | ソースの定数 |

用意する側は棚卸しの「6. テーブルとファイルごとの操作」（`01-inventory.md` の 6.）による。

### 1.2 書き出すもの

| # | 名前 | 論理名 | 種類 | 操作（登録 / 更新 / 削除 / ファイル出力 / 戻り値） | サブプログラム | 項目数 | 受け取る側 |
|---:|---|---|---|---|---|---:|---|
| 1 | `MRT_DELINQ_SUMMARY_D` | 延滞集計日次 | テーブル（日のパーティション） | 削除（当日パーティションの切り捨て）・登録 | `PRC_MRT_DELINQ_SUMMARY_D` | 12 | バッチからは読まれない。分析ロールに `SELECT` 付与（`ddl/08_grant.sql:18`）。保存期間切れは `PRC_PURGE_HISTORY`（棚卸しの 6.） |
| 2 | `MRT_CUSTOMER_EXPOSURE` | 顧客別与信残高 | テーブル | 削除（`TRUNCATE`）・登録 | `PRC_MRT_CUSTOMER_EXPOSURE` | 11 | `PRC_MRT_ANALYTICS_MASK`（この組） |
| 3 | `MRT_COLLECTION_LIST` | 督促対象 | テーブル | 削除（`TRUNCATE`）・登録 | `PRC_MRT_COLLECTION_LIST` | 14 | `PRC_RPT_COLLECTION_NOTICE`（`D10_020`） |
| 4 | `DWH_CUST_KEY_MAP` | 顧客キー対応表 | テーブル | 登録（対応表に無い顧客だけ） | `PRC_MRT_ANALYTICS_MASK` | 3 | `PRC_MRT_ANALYTICS_MASK` 自身（次の回からも） |
| 5 | `MRT_CUSTOMER_MSK` | 分析用顧客（マスク済み） | テーブル | 削除（`TRUNCATE`）・登録 | `PRC_MRT_ANALYTICS_MASK` | 14 | バッチからは読まれない。分析ロールに `SELECT` 付与（`ddl/08_grant.sql:25`） |
| 6 | `PKG_CTL_COMMON` の `START_RUN`・`END_RUN`・`FAIL_RUN` への引数 | 実行開始・正常終了・異常終了（エラーログにも残す） | 引数（外へ渡す値） | 戻り値・引数 | 4 本とも | 7（1 本あたり） | `PKG_CTL_COMMON` が `CTL_JOB_RUN`（実行管理）・`CTL_ERROR_LOG`（エラーログ）・ログファイルに書く |
| 7 | `PKG_PARTITION_UTIL` の `ENSURE_PARTITION`・`TRUNCATE_FOR` への引数 | パーティションの確保・パーティションの切り捨て | 引数（外へ渡す値） | 引数 | `PRC_MRT_DELINQ_SUMMARY_D` | 4 | `PKG_PARTITION_UTIL` が #1 の表のパーティションを操作し、実行した文を `CTL_ERROR_LOG` に重要度 `I` で残す（`pkg_partition_util.sql:68`） |

4 本は `DBMS_OUTPUT.PUT_LINE` を自分では呼ばない。呼ぶ `PKG_CTL_COMMON` が失敗したときに出す行は、`run_plsql.sh` の `sqlplus` の出力として `/cdwh/log/<プログラムID>_YYYYMMDD_HHMMSS.log` に上書きで入る（`shell/run_plsql.sh:59,63,66`）が、書いているのは `PKG_CTL_COMMON` なので、ここには載せない。

## 2. 書き出すものごとの移送と編集

### 2.1 MRT_DELINQ_SUMMARY_D（削除・登録、PRC_MRT_DELINQ_SUMMARY_D、prc_mrt_delinq_summary_d.sql:32-33,45-78）

- **対象の行**: `DWH_DELINQUENCY_DAILY` の `BASE_DATE = 処理日` の行を、`BRANCH_CD`・`PRODUCT_CD`・`DELINQ_CLASS` の組ごとにまとめて 1 行（`:71-78`）。登録の前に、処理日のパーティションを切り捨てる（`:33`）。
- **並び順**: 指定なし。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_DATE` | 基準日 | DATE | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:27,59` |
| 2 | `BRANCH_CD` | 店番 | VARCHAR2(4) | `DWH_DELINQUENCY_DAILY.BRANCH_CD`（取扱店番） | 移送 | まとめのキー | — | `:60,76` |
| 3 | `PRODUCT_CD` | 融資商品コード | VARCHAR2(6) | `DWH_DELINQUENCY_DAILY.PRODUCT_CD`（融資商品コード） | 移送 | まとめのキー | — | `:61,77` |
| 4 | `DELINQ_CLASS` | 延滞区分 | VARCHAR2(1) | `DWH_DELINQUENCY_DAILY.DELINQ_CLASS`（延滞区分） | 移送 | まとめのキー | — | `:62,78` |
| 5 | `LOAN_CNT` | 件数 | NUMBER(9) | `DWH_DELINQUENCY_DAILY` の行 | 編集 | 組ごとに行を数える（`COUNT(*)`） | — | `:63` |
| 6 | `UNPAID_PRINCIPAL` | 未収元金（円） | NUMBER(15) | `DWH_DELINQUENCY_DAILY.UNPAID_PRINCIPAL`（未収元金（円）） | 編集 | 組ごとに合計する。丸めなし | — | `:64` |
| 7 | `UNPAID_INTEREST` | 未収利息（円） | NUMBER(15) | `DWH_DELINQUENCY_DAILY.UNPAID_INTEREST`（未収利息（円）） | 編集 | 組ごとに合計する。丸めなし | — | `:65` |
| 8 | `PRINCIPAL_BAL` | 元金残高（円） | NUMBER(15) | `DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL`（元金残高（円）） | 編集 | 1. 当日・同じ貸出番号の残高を外部結合する。2. 無ければ 0 にする（`NVL`）。3. 組ごとに合計する | — | `:66,72-74` |
| 9 | `INS_PROC_DATE` | 登録処理日 | DATE | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:67` |
| 10 | `UPD_PROC_DATE` | 更新処理日 | DATE | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:68` |
| 11 | `INS_RUN_ID` | 登録実行ID | NUMBER(12) | `START_RUN` の戻り値（`SEQ_CTL_RUN_ID`） | システム値 | `START_RUN` が失敗すると NULL で、`NOT NULL` の違反で登録が止まる（30-detail-design.md の 5. の #2） | — | `:26,69` |
| 12 | `UPD_TS` | 更新日時 | TIMESTAMP | `SYSTIMESTAMP` | システム値 | — | — | `:70` |

DDL の列は 12（`ddl/05_mrt.sql:9-20`）で、`INSERT` の列の並び（`:46-57`）と値の並び（`:59-70`）は 1 つずつ対になって合う。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 減る: 処理日の延滞状況だけ | `d.BASE_DATE = 処理日` | `:75` |
| 2 | 増えない: 貸出残高を外部結合（貸出残高の主キーが `BASE_DATE, LOAN_NO` なので 1 件に 1 行以下） | `b.BASE_DATE = 処理日 AND b.LOAN_NO = d.LOAN_NO` | `:72-74`、`ddl/04_dwh.sql:168` |
| 3 | まとまる: 貸出 1 件 1 行 → 店・商品・延滞区分ごとに 1 行 | `GROUP BY d.BRANCH_CD, d.PRODUCT_CD, d.DELINQ_CLASS` | `:76-78` |

### 2.2 MRT_CUSTOMER_EXPOSURE（削除・登録、PRC_MRT_CUSTOMER_EXPOSURE、prc_mrt_customer_exposure.sql:32,44-93）

- **対象の行**: 当日の貸出残高の行があり、貸出契約に同じ貸出番号がある貸出の顧客ごとに 1 行。登録の前に表の全件を消す（`:32`）。
- **並び順**: 指定なし。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_DATE` | 基準日 | DATE | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:27,80` |
| 2 | `CUST_NO` | 顧客番号 | VARCHAR2(10) | `DWH_LOAN_CONTRACT.CUST_NO`（顧客番号、`NUMBER(10)`） | 編集 | 1. `TO_CHAR` で文字にする（書式なし）。2. `LPAD(…, 10, '0')` で左を `'0'` で埋めて 10 桁にする。3. まとめのキーにする | — | `:59,70,81` |
| 3 | `LOAN_CNT` | 貸出件数 | NUMBER(5) | `DWH_LOAN_BALANCE_DAILY` の行（貸出契約と内部結合した後） | 編集 | 顧客ごとに行を数える（`COUNT(*)`） | — | `:60,82` |
| 4 | `PRINCIPAL_BAL` | 貸出元金残高（円） | NUMBER(15) | `DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL`（元金残高（円）） | 編集 | 顧客ごとに合計する。丸めなし | — | `:61,83` |
| 5 | `DEPOSIT_BAL` | 預金残高（円） | NUMBER(15) | `DWH_DEPOSIT_BALANCE.BALANCE`（残高（円）） | 編集 | 1. 処理日の預金残高を `DWH_DEPOSIT_BALANCE.CUST_NO` ごとに合計する。2. #2 の顧客番号と文字で比べて外部結合する。3. 無ければ 0 にする（`NVL`） | — | `:72-79,84,92-93` |
| 6 | `NET_EXPOSURE` | 預貸相殺後残高（円） | NUMBER(15) | `DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL`（元金残高（円））、`DWH_DEPOSIT_BALANCE.BALANCE`（残高（円）） | 編集 | 1. #4 の合計から、#5 の 1〜3 で求めた預金残高（無ければ 0）を引く。2. 0 より小さければ 0 にする（`GREATEST(…, 0)`）。丸めなし | — | `:85` |
| 7 | `MAX_DELINQ_DAYS` | 最大延滞日数 | NUMBER(5) | `DWH_DELINQUENCY_DAILY.DELINQ_DAYS`（延滞日数） | 編集 | 1. 当日・同じ貸出番号の延滞状況を外部結合する。2. 無ければ 0 にする（`NVL`）。3. 顧客ごとに最大を取る | — | `:62,66-68,86` |
| 8 | `INS_PROC_DATE` | 登録処理日 | DATE | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:87` |
| 9 | `UPD_PROC_DATE` | 更新処理日 | DATE | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:88` |
| 10 | `INS_RUN_ID` | 登録実行ID | NUMBER(12) | `START_RUN` の戻り値（`SEQ_CTL_RUN_ID`） | システム値 | 2.1 の #11 と同じ | — | `:26,89` |
| 11 | `UPD_TS` | 更新日時 | TIMESTAMP | `SYSTIMESTAMP` | システム値 | — | — | `:90` |

DDL の列は 11（`ddl/05_mrt.sql:233-243`）で、`INSERT` の列の並び（`:45-55`）と値の並び（`:80-90`）は 1 つずつ対になって合う。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 減る: 処理日の貸出残高だけ | `b.BASE_DATE = 処理日` | `:69` |
| 2 | 減る: 貸出契約に無い貸出番号の残高が落ちる（内部結合。貸出契約の主キーは `LOAN_NO` なので増えない） | `lc.LOAN_NO = b.LOAN_NO` | `:64-65`、`ddl/04_dwh.sql:132` |
| 3 | 増えない: 延滞状況を外部結合（主キー `BASE_DATE, LOAN_NO`） | `dd.BASE_DATE = 処理日 AND dd.LOAN_NO = b.LOAN_NO` | `:66-68`、`ddl/04_dwh.sql:292` |
| 4 | まとまる: 貸出 1 件 1 行 → 顧客 1 人 1 行 | `GROUP BY LPAD(TO_CHAR(lc.CUST_NO), 10, '0')` | `:70` |
| 5 | まとまる（別の流れ）: 預金口座 1 件 1 行 → 顧客 1 人 1 行 | `db.BASE_DATE = 処理日`、`GROUP BY db.CUST_NO` | `:76-78` |
| 6 | 増えない・減らない: 4 に 5 を外部結合。5 にだけある顧客（貸出の無い顧客）は入らない | `d.cust_no = l.cust_no` | `:91-93` |

### 2.3 MRT_COLLECTION_LIST（削除・登録、PRC_MRT_COLLECTION_LIST、prc_mrt_collection_list.sql:45,56-116）

- **対象の行**: `DWH_DELINQUENCY_DAILY` の `BASE_DATE = 処理日` の行の全件。貸出 1 件 1 行。登録の前に表の全件を消す（`:45`）。
- **並び順**: 指定なし。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_DATE` | 基準日 | DATE | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:32,91` |
| 2 | `LOAN_NO` | 貸出番号 | VARCHAR2(14) | `DWH_DELINQUENCY_DAILY.LOAN_NO`（貸出番号） | 移送 | — | — | `:92` |
| 3 | `CUST_NO` | 顧客番号 | VARCHAR2(10) | `DWH_DELINQUENCY_DAILY.CUST_NO`（顧客番号） | 移送 | — | — | `:93` |
| 4 | `BRANCH_CD` | 取扱店番 | VARCHAR2(4) | `DWH_DELINQUENCY_DAILY.BRANCH_CD`（取扱店番） | 移送 | — | — | `:94` |
| 5 | `OLDEST_DUE_DATE` | 最も古い未収の約定日 | DATE | `DWH_DELINQUENCY_DAILY.OLDEST_DUE_DATE`（最も古い未収の約定日） | 移送 | — | — | `:95` |
| 6 | `DELINQ_DAYS` | 延滞日数 | NUMBER(5) | `DWH_DELINQUENCY_DAILY.DELINQ_DAYS`（延滞日数） | 移送 | — | — | `:96` |
| 7 | `UNPAID_AMT` | 未収額（円） | NUMBER(15) | `DWH_DELINQUENCY_DAILY.UNPAID_PRINCIPAL`（未収元金（円））、`DWH_DELINQUENCY_DAILY.UNPAID_INTEREST`（未収利息（円）） | 編集 | 未収元金に未収利息を足す。丸めなし | — | `:97` |
| 8 | `COLLECTION_STAGE` | 督促段階（1:電話 2:文書 3:訪問 4:本部移管） | VARCHAR2(1) | `DWH_DELINQUENCY_DAILY.DELINQ_DAYS`（延滞日数）、`CTL_PARAM.PARAM_VALUE`（値。群 `COLLECTION` のキー `STAGE4_DAYS`・`STAGE3_DAYS`・`STAGE2_DAYS`） | 編集 | 1. パラメータの 3 つの値を `TO_NUMBER` で数にする。2. 延滞日数が `STAGE4_DAYS` 以上なら `'4'`。3. そうでなく `STAGE3_DAYS` 以上なら `'3'`。4. そうでなく `STAGE2_DAYS` 以上なら `'2'`。5. それ以外は `'1'`。パラメータが NULL の段は当たらない（30-detail-design.md の 3.3） | — | `:35-37,98-103` |
| 9 | `PAY_ACC_NO` | 引落口座番号 | VARCHAR2(10) | `DWH_REPAY_RESULT.PAY_ACC_NO`（引落口座番号） | 編集 | 1. 処理月の月初日の 12 か月前の月初日以後の入金日で、当日の延滞状況にある貸出の返済実績を選ぶ。2. 貸出番号ごとに、入金日の降順、取引通番の降順で 1 番の行を選ぶ。3. その行の引落口座番号を外部結合で付ける。該当が無ければ NULL | — | `:40,72-90,104,111-112` |
| 10 | `DEPOSIT_BAL` | 引落口座残高（円） | NUMBER(15) | `DWH_DEPOSIT_BALANCE.BALANCE`（残高（円）） | 編集 | 1. 処理日の預金残高のうち、`ACC_NO`（口座番号）が #9 の引落口座番号の行を外部結合する。2. 無ければ NULL（`NVL` は無い） | — | `:105,113-115` |
| 11 | `INS_PROC_DATE` | 登録処理日 | DATE | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:106` |
| 12 | `UPD_PROC_DATE` | 更新処理日 | DATE | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:107` |
| 13 | `INS_RUN_ID` | 登録実行ID | NUMBER(12) | `START_RUN` の戻り値（`SEQ_CTL_RUN_ID`） | システム値 | 2.1 の #11 と同じ | — | `:31,108` |
| 14 | `UPD_TS` | 更新日時 | TIMESTAMP | `SYSTIMESTAMP` | システム値 | — | — | `:109` |

#9 と #10 は、もとの値をそのまま写すが、どの行の値を写すかを選ぶ手順（最新の 1 行、結合）があるので「編集」とした。DDL の列は 14（`ddl/05_mrt.sql:260-273`）で、`INSERT` の列の並び（`:57-70`）と値の並び（`:91-109`）は 1 つずつ対になって合う。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 減る（別の流れ）: 返済実績を 13 か月の範囲で、当日の延滞状況にある貸出だけに絞る | `rr.PAY_DATE >= v_result_from AND rr.LOAN_NO IN (当日の延滞状況の LOAN_NO)` | `:81-87` |
| 2 | まとまる（別の流れ）: 入金 1 件 1 行 → 貸出 1 件 1 行（最新の 1 行） | `ROW_NUMBER() OVER (PARTITION BY LOAN_NO ORDER BY PAY_DATE DESC, TXN_SEQ DESC) = 1` | `:79-80,89` |
| 3 | 減る: 処理日の延滞状況だけ | `d.BASE_DATE = 処理日` | `:116` |
| 4 | 増えない: 2 の結果を外部結合（貸出 1 件に 1 行以下） | `lp.loan_no = d.LOAN_NO` | `:111-112` |
| 5 | 増えない: 預金残高を外部結合（主キー `BASE_DATE, ACC_NO`） | `db.BASE_DATE = 処理日 AND db.ACC_NO = lp.pay_acc_no` | `:113-115`、`ddl/04_dwh.sql:418` |

### 2.4 DWH_CUST_KEY_MAP（登録、PRC_MRT_ANALYTICS_MASK、prc_mrt_analytics_mask.sql:50-64）

- **対象の行**: `DWH_CUSTOMER` の `CURRENT_FLG = '1'` の行のうち、`DWH_CUST_KEY_MAP` に同じ `CUST_NO` が無いもの。顧客 1 人 1 行（現在の行が 1 人 1 行である前提。30-detail-design.md の 5. の #11）。既にある行は触らない。
- **並び順**: 指定なし。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `CUST_NO` | 顧客番号 | VARCHAR2(10) | `DWH_CUSTOMER.CUST_NO`（顧客番号） | 移送 | — | 対応表に無い現在の顧客だけ | `:55,59-64` |
| 2 | `CUST_KEY` | 顧客キー（仮名） | VARCHAR2(32) | `SYS_GUID()` | システム値 → 編集 | `SYS_GUID()`（16 バイトの値）を `RAWTOHEX` で 16 進の文字（32 文字）にする | 同上 | `:56` |
| 3 | `ISSUE_DATE` | 払出日 | DATE | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | 同上 | `:33,57` |

DDL の列は 3（`ddl/04_dwh.sql:573-575`）で、`INSERT` の列の並び（`:51-53`）と値の並び（`:55-57`）は合う。既にある行の値は「変更なし」（更新の文は無い）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 減る: 現在の行だけ | `c.CURRENT_FLG = '1'` | `:59` |
| 2 | 減る: 対応表に既にある顧客を外す | `NOT EXISTS (… km.CUST_NO = c.CUST_NO)` | `:60-64` |

### 2.5 MRT_CUSTOMER_MSK（削除・登録、PRC_MRT_ANALYTICS_MASK、prc_mrt_analytics_mask.sql:39,77-122）

- **対象の行**: `DWH_CUSTOMER` の `CURRENT_FLG = '1'` の行のうち、`DWH_CUST_KEY_MAP` に顧客番号がある行（2.4 で払い出した後なので、現在の顧客は全員が当たる）。顧客 1 人 1 行。登録の前に表の全件を消す（`:39`）。
- **並び順**: 指定なし。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `CUST_KEY` | 顧客キー（仮名） | VARCHAR2(32) | `DWH_CUST_KEY_MAP.CUST_KEY`（顧客キー（仮名）） | 移送 | 顧客番号で内部結合して写す（2.4 で今回払い出した値を含む） | — | `:93,111-112` |
| 2 | `CUST_KBN` | 個人法人区分 | VARCHAR2(1) | `DWH_CUSTOMER.CUST_KBN`（個人法人区分） | 移送 | — | — | `:94` |
| 3 | `AGE_BAND` | 年齢帯（10歳刻み） | VARCHAR2(3) | `DWH_CUSTOMER.BIRTH_DATE`（生年月日・設立日）、`CTL_PROC_DATE.PROC_DATE`（処理日） | 編集 | 1. `MONTHS_BETWEEN(処理日, BIRTH_DATE)` で月数を求める。2. 120 で割る。3. `TRUNC` で小数を切り捨てる。4. 10 を掛ける。5. `TO_CHAR` で書式なしに文字にする | `CUST_KBN <> '1'` かつ `BIRTH_DATE IS NOT NULL`。それ以外は NULL（`CASE` に `ELSE` が無い） | `:23,95-98` |
| 4 | `GENDER_CD` | 性別コード | VARCHAR2(1) | `DWH_CUSTOMER.GENDER_CD`（性別コード） | 移送 | — | — | `:99` |
| 5 | `PREFECTURE_CD` | 都道府県コード | VARCHAR2(2) | `DWH_CUSTOMER_CONTACT.PREFECTURE_CD`（都道府県コード） | 移送 | 主たる住所（`ADDR_SEQ = 1`）の行を外部結合して写す。行が無ければ NULL | — | `:100,113-115` |
| 6 | `INDUSTRY_CD` | 業種コード | VARCHAR2(4) | `DWH_CUSTOMER.INDUSTRY_CD`（業種コード） | 移送 | — | — | `:101` |
| 7 | `MAIN_BRANCH_CD` | 主管店番 | VARCHAR2(4) | `DWH_CUSTOMER.MAIN_BRANCH_CD`（主管店番） | 移送 | — | — | `:102` |
| 8 | `LOAN_BAL` | 貸出残高（円） | NUMBER(15) | `MRT_CUSTOMER_EXPOSURE.PRINCIPAL_BAL`（貸出元金残高（円）） | 編集 | 1. 処理日・同じ顧客番号の顧客別与信残高を外部結合する（顧客番号は文字のまま比べる）。2. 無ければ 0 にする（`NVL`） | — | `:103,116-118` |
| 9 | `DEPOSIT_BAL` | 預金残高（円） | NUMBER(15) | `MRT_CUSTOMER_EXPOSURE.DEPOSIT_BAL`（預金残高（円）） | 編集 | #8 の 1 と同じ行から取り、無ければ 0 にする（`NVL`）。顧客別与信残高は貸出のある顧客だけを持つので、貸出の無い顧客は 0 になる（30-detail-design.md の 5. の #1） | — | `:104,116-118` |
| 10 | `OBLIGOR_CLASS` | 直近の債務者区分 | VARCHAR2(2) | `DWH_OBLIGOR_RATING.OBLIGOR_CLASS`（債務者区分（補正後）） | 移送 | 1. `DWH_OBLIGOR_RATING` の `BASE_MONTH` の最大を最新月とする。2. その月・同じ顧客番号の行を外部結合して写す。無ければ NULL | — | `:69-71,105,119-121` |
| 11 | `INS_PROC_DATE` | 登録処理日 | DATE | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:106` |
| 12 | `UPD_PROC_DATE` | 更新処理日 | DATE | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | — | `:107` |
| 13 | `INS_RUN_ID` | 登録実行ID | NUMBER(12) | `START_RUN` の戻り値（`SEQ_CTL_RUN_ID`） | システム値 | 2.1 の #11 と同じ | — | `:32,108` |
| 14 | `UPD_TS` | 更新日時 | TIMESTAMP | `SYSTIMESTAMP` | システム値 | — | — | `:109` |

#5・#10 は値を変えずに写すが、どの行から写すかの条件があり、行が無ければ NULL になる。値そのものは変えないので「移送」とした。DDL の列は 14（`ddl/05_mrt.sql:293-306`）で、`INSERT` の列の並び（`:78-91`）と値の並び（`:93-109`）は 1 つずつ対になって合う。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1 | 減る: 現在の行だけ | `c.CURRENT_FLG = '1'` | `:122` |
| 2 | 減らない: 対応表を内部結合（2.4 の後なので全員が当たる。対応表の主キーは `CUST_NO`） | `km.CUST_NO = c.CUST_NO` | `:111-112`、`ddl/04_dwh.sql:576` |
| 3 | 増えない: 顧客連絡先（主キー `CUST_NO, ADDR_SEQ`）、顧客別与信残高（主キー `BASE_DATE, CUST_NO`）、債務者区分（主キー `BASE_MONTH, CUST_NO`）をそれぞれ 1 行以下で外部結合 | `ADDR_SEQ = 1`、`BASE_DATE = 処理日`、`BASE_MONTH = 最新月` | `:113-121`、`ddl/04_dwh.sql:70,482`、`ddl/05_mrt.sql:244` |

### 2.6 PKG_CTL_COMMON への引数（戻り値・引数、4 本とも）

4 本とも同じ 3 つの呼び出しで、7 つの値を渡す。プロシージャごとに違う所は「編集の内容」に書いた。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `START_RUN` の `p_program_id` | 【不明】（プログラムID【推測】） | VARCHAR2 | 定数 `c_program_id`（プロシージャ名） | 固定値 | — | 毎回 | `prc_mrt_delinq_summary_d.sql:18,26`、`prc_mrt_customer_exposure.sql:19,26`、`prc_mrt_collection_list.sql:20,31`、`prc_mrt_analytics_mask.sql:22,32` |
| 2 | `START_RUN` の `p_job_id` | 【不明】（ジョブID【推測】） | VARCHAR2 | 引数 `p_job_id` | 移送 | — | 毎回 | 同上 |
| 3 | `END_RUN` の `p_run_id` | 【不明】（実行ID【推測】） | NUMBER | `START_RUN` の戻り値 | システム値 | — | 正常に終わったとき | `prc_mrt_delinq_summary_d.sql:83`、`prc_mrt_customer_exposure.sql:98`、`prc_mrt_collection_list.sql:121`、`prc_mrt_analytics_mask.sql:127` |
| 4 | `END_RUN` の `p_in_cnt` | 【不明】（入力件数【推測】） | NUMBER | 延滞集計（日次）・督促対象抽出: `DWH_DELINQUENCY_DAILY` の処理日の行。顧客別与信残高集計: `DWH_LOAN_BALANCE_DAILY` の処理日の行。分析用顧客の作成（マスク）: `DWH_CUSTOMER` の `CURRENT_FLG = '1'` の行 | 編集 | 行を数える（`COUNT(*)`） | 同上 | `prc_mrt_delinq_summary_d.sql:36-39`、`prc_mrt_customer_exposure.sql:35-38`、`prc_mrt_collection_list.sql:48-51`、`prc_mrt_analytics_mask.sql:42-45` |
| 5 | `END_RUN` の `p_out_cnt` | 【不明】（出力件数【推測】） | NUMBER | 登録の `SQL%ROWCOUNT` | 編集 | 延滞集計（日次）・顧客別与信残高集計・督促対象抽出: 登録した行数。分析用顧客の作成（マスク）: 1. `DWH_CUST_KEY_MAP` に払い出した行数と、2. `MRT_CUSTOMER_MSK` に登録した行数を足す（30-detail-design.md の 5. の #5） | 同上 | `prc_mrt_delinq_summary_d.sql:80`、`prc_mrt_customer_exposure.sql:95`、`prc_mrt_collection_list.sql:118`、`prc_mrt_analytics_mask.sql:66,124,127` |
| 6 | `FAIL_RUN` の `p_run_id` | 【不明】（実行ID【推測】） | NUMBER | `START_RUN` の戻り値 | システム値 | `START_RUN` が失敗していれば NULL | 例外が起きたとき | `prc_mrt_delinq_summary_d.sql:87`、`prc_mrt_customer_exposure.sql:102`、`prc_mrt_collection_list.sql:125`、`prc_mrt_analytics_mask.sql:131` |
| 7 | `FAIL_RUN` の `p_message` | 【不明】（メッセージ【推測】） | VARCHAR2 | `SQLERRM` | システム値 | — | 同上 | 同上 |

`PKG_CTL_COMMON` がこれらの値を `CTL_JOB_RUN` と `CTL_ERROR_LOG` のどの列に入れるかは、`PKG_CTL_COMMON` の設計書で扱う（読む範囲の外）。

### 2.7 PKG_PARTITION_UTIL への引数（引数、PRC_MRT_DELINQ_SUMMARY_D、prc_mrt_delinq_summary_d.sql:32-33）

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `ENSURE_PARTITION` の `p_table_name` | 【不明】（表名【推測】） | VARCHAR2 | 定数 `c_table_name`（`'MRT_DELINQ_SUMMARY_D'`） | 固定値 | — | 毎回 | `:19,32` |
| 2 | `ENSURE_PARTITION` の `p_date` | 【不明】（日付【推測】） | DATE | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | 毎回 | `:27,32` |
| 3 | `TRUNCATE_FOR` の `p_table_name` | 【不明】（表名【推測】） | VARCHAR2 | 定数 `c_table_name`（`'MRT_DELINQ_SUMMARY_D'`） | 固定値 | — | 毎回 | `:19,33` |
| 4 | `TRUNCATE_FOR` の `p_date` | 【不明】（日付【推測】） | DATE | `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送 | — | 毎回 | `:27,33` |

## 3. 書き出しに使われない入力

- `DWH_DELINQUENCY_DAILY.BASE_DATE`、`DWH_LOAN_BALANCE_DAILY.BASE_DATE`、`DWH_DEPOSIT_BALANCE.BASE_DATE`: 処理日で絞る条件にだけ使う。
- `DWH_LOAN_BALANCE_DAILY.LOAN_NO`、`DWH_LOAN_CONTRACT.LOAN_NO`、`DWH_DELINQUENCY_DAILY.LOAN_NO`（延滞集計日次と顧客別与信残高で）、`DWH_REPAY_RESULT.LOAN_NO`: 結合の条件にだけ使う（督促対象では `DWH_DELINQUENCY_DAILY.LOAN_NO` を書き出しにも使う）。
- `DWH_DEPOSIT_BALANCE.CUST_NO`: 顧客別与信残高で、預金をまとめるキーと結合の条件にだけ使う。`DWH_DEPOSIT_BALANCE.ACC_NO`: 督促対象で、結合の条件にだけ使う。
- `DWH_REPAY_RESULT.PAY_DATE`・`TXN_SEQ`: 範囲の条件と、最新の 1 行を選ぶ並び順にだけ使う。
- `DWH_CUSTOMER.CURRENT_FLG`: 現在の行を選ぶ条件にだけ使う。`DWH_CUSTOMER.CUST_NO`: 対応表・顧客連絡先・顧客別与信残高・債務者区分との結合の条件と、`DWH_CUST_KEY_MAP.CUST_NO` への移送に使い、`MRT_CUSTOMER_MSK` には書き出さない。
- `DWH_CUSTOMER_CONTACT.ADDR_SEQ`・`CUST_NO`、`DWH_OBLIGOR_RATING.BASE_MONTH`・`CUST_NO`、`MRT_CUSTOMER_EXPOSURE.BASE_DATE`・`CUST_NO`、`DWH_CUST_KEY_MAP.CUST_NO`: 結合の条件にだけ使う。
- `CTL_PARAM.PARAM_GROUP`・`PARAM_KEY`: パラメータを選ぶ条件にだけ使う（`GET_PARAM` の中。`pkg_ctl_common.sql:108-109`）。
- 読む表のほかの列（`DWH_CUSTOMER` の氏名・名称、法人番号ほか、`DWH_CUSTOMER_CONTACT` の住所・電話番号ほか）は、この組では読まない。

## 4. サンプルデータで確かめたこと

無し（サンプルデータは渡されていない）。

### 4.1 検算

無し（サンプルデータが無いので照合していない）。

### 4.2 データで分かったこと

無し。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 8「日次の集計（MRT）」） |
