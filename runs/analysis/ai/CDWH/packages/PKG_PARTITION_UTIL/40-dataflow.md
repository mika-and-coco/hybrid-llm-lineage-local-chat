# PKG_PARTITION_UTIL データフロー

> 対象: `PKG_PARTITION_UTIL`（パーティション操作共通）と `PRC_PURGE_HISTORY`（保存期間切れ削除）。ファイルは `plsql/pkg_partition_util.sql`、`plsql/prc_purge_history.sql`。根拠は「ファイル名:行番号」（パスは `input/CDWH/` からの相対）。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> 関連: 手順は `30-detail-design.md`、サブシステム全体のつながりは `overall/30-dataflow.md`。
> 範囲: このまとまりの入口は、`PRC_PURGE_HISTORY` の引数と、`PKG_PARTITION_UTIL` の公開 4 本の引数（ほかのまとまりから呼ばれるもの）。`PRC_PURGE_HISTORY` から `TRUNCATE_OLD` への受け渡しは、まとまりの中の流れとして 2.1 にまとめて書く。

## 1. このパッケージのデータの流れ

```mermaid
flowchart LR
  JOB(["引数 p_job_id<br/>ジョブID"])
  PRM[("CTL_PARAM<br/>パラメータ<br/>群 PURGE")]
  PD[("CTL_PROC_DATE<br/>処理日付管理<br/>GET_PROC_DATE 経由")]
  DICT[("USER_TAB_PARTITIONS<br/>パーティションの辞書")]
  ARG(["引数 表名・日付・作業表名<br/>ほかのまとまりから"])
  PUR["PRC_PURGE_HISTORY<br/>保存期間切れ削除"]
  OLD["TRUNCATE_OLD<br/>保存期間切れパーティションの削除"]
  ENS["ENSURE_PARTITION / TRUNCATE_FOR / EXCHANGE_FOR"]
  EXE["EXEC_DDL"]
  TGT[("引数で指定された表の<br/>パーティション")]
  LOG(["PKG_CTL_COMMON.LOG_ERROR の引数<br/>→ CTL_ERROR_LOG・cdwh_処理日.log"])
  RUN(["START_RUN / END_RUN / FAIL_RUN の引数<br/>→ CTL_JOB_RUN"])
  JOB --> PUR
  PRM --> PUR
  PUR --> OLD
  PD --> OLD
  DICT --> OLD
  ARG --> ENS
  OLD --> EXE
  ENS --> EXE
  EXE --> TGT
  EXE --> LOG
  OLD --> LOG
  ENS --> LOG
  PUR --> LOG
  PUR --> RUN
```

### 1.1 受け取るもの

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / 定数 / システムの値） | 使うサブプログラム | 用意する側 |
|---|---|---|---|---|
| `PRC_PURGE_HISTORY.p_job_id` | ジョブID（見出し `plsql/prc_purge_history.sql:8`） | 引数 | `PRC_PURGE_HISTORY` | `run_plsql.sh` が環境変数 `JOB_ID`（ジョブの `env="JOB_ID=M06_010"`）から渡す。無ければ `MANUAL`（`shell/run_plsql.sh:33,49`、`jobnet/CDWH_MONTH_PURGE.txt:26`） |
| `CTL_PARAM.PARAM_GROUP` | パラメータ群 | テーブル（条件にだけ使う） | `PRC_PURGE_HISTORY` | 初期値の SQL `00_param.sql` の `MERGE`。運用ロールも登録・更新できる（`plsql/00_param.sql:19-38`、`ddl/08_grant.sql:44`） |
| `CTL_PARAM.PARAM_KEY` | キー | テーブル | `PRC_PURGE_HISTORY` → `TRUNCATE_OLD` | 同上 |
| `CTL_PARAM.PARAM_VALUE` | 値 | テーブル | `PRC_PURGE_HISTORY` | 同上 |
| `CTL_PROC_DATE.PROC_DATE` | 処理日 | テーブル（`PKG_CTL_COMMON.GET_PROC_DATE` の戻り値として） | `TRUNCATE_OLD` | `PRC_SET_PROC_DATE`（棚卸しの 6.） |
| `USER_TAB_PARTITIONS.PARTITION_NAME` | パーティション名【推測】 | システムの値（Oracle の辞書） | `TRUNCATE_OLD` | Oracle（インターバルで作られたパーティション） |
| `USER_TAB_PARTITIONS.HIGH_VALUE` | 上限値【推測】 | システムの値（Oracle の辞書） | `TRUNCATE_OLD`（判定にだけ使う） | 同上 |
| `TRUNCATE_OLD.p_table_name`・`p_keep`・`p_unit` | 表名・保存期間の数・単位【推測】 | 引数 | `TRUNCATE_OLD` | `PRC_PURGE_HISTORY`（`plsql/prc_purge_history.sql:64`）。運用ロールが手で呼ぶこともできる（`plsql/99_grant_exec.sql:65`） |
| `ENSURE_PARTITION`・`TRUNCATE_FOR` の `p_table_name`・`p_date` | 表名・日付【推測】 | 引数 | `ENSURE_PARTITION`、`TRUNCATE_FOR` | ほかのまとまりの 8 本・7 本が定数の表名と、処理日か対象月を渡す（`30-detail-design.md` の 3.3、3.4） |
| `EXCHANGE_FOR` の `p_table_name`・`p_date`・`p_work_table` | 表名・日付・作業表名【推測】 | 引数 | `EXCHANGE_FOR` | `PRC_DWH_LOAN_BALANCE` が `DWH_LOAN_BALANCE_DAILY`、処理日、`DWH_LOAN_BALANCE_WK` を渡す（`plsql/prc_dwh_loan_balance.sql:21-22,72`） |
| `c_log_code`、`c_program_id` | ログのエラーコード【推測】、プログラムID【推測】 | 定数 | 全部 | ソース（`plsql/pkg_partition_util.sql:47`、`plsql/prc_purge_history.sql:24`） |
| `SQLERRM` | エラーメッセージ【推測】 | システムの値 | `PRC_PURGE_HISTORY` の例外部 | Oracle |

### 1.2 書き出すもの

| # | 名前 | 論理名 | 種類 | 操作（登録 / 更新 / 削除 / ファイル出力 / 戻り値） | サブプログラム | 項目数 | 受け取る側 |
|---:|---|---|---|---|---|---:|---|
| 1 | `TRUNCATE_OLD` が組み立てる DDL（`TRUNCATE PARTITION`・`DROP PARTITION`） | 引数で指定された表のパーティション | テーブル（パーティション） | 削除（パーティションの行を全部消し、パーティションを消す） | `TRUNCATE_OLD`（`EXEC_DDL` 経由） | 2 | その表を読む処理（初期値の 6 表なら棚卸しの 6.） |
| 2 | `ENSURE_PARTITION` が組み立てる `LOCK TABLE` | 同上 | テーブル（パーティション） | （パーティションを作らせる【推測】。行は変えない） | `ENSURE_PARTITION` | 2 | 呼ぶ側の処理 |
| 3 | `TRUNCATE_FOR` が組み立てる DDL | 同上 | テーブル（パーティション） | 削除（パーティションの行を全部消す） | `TRUNCATE_FOR` | 2 | 呼ぶ側の処理（この後に同じパーティションへ登録する） |
| 4 | `EXCHANGE_FOR` が組み立てる DDL | 同上と作業表 | テーブル（パーティション） | 交換（パーティションと作業表の中身を入れ替える） | `EXCHANGE_FOR` | 3 | 呼ぶ側の処理 |
| 5 | `PKG_CTL_COMMON.LOG_ERROR` の引数（`PKG_PARTITION_UTIL` の 5 か所） | エラーログ（表とログファイルの両方に書く） | 外へ渡す値 | 戻り値（呼び出しの引数） | `EXEC_DDL`、`TRUNCATE_FOR`、`EXCHANGE_FOR`、`TRUNCATE_OLD` | 25（5 か所 × 5 引数） | `PKG_CTL_COMMON.LOG_ERROR` → `CTL_ERROR_LOG`（エラーログ）、`DIR_CDWH_LOG` の `cdwh_<処理日>.log` |
| 6 | `PKG_CTL_COMMON.LOG_ERROR` の引数（`PRC_PURGE_HISTORY` の 2 か所） | 同上 | 外へ渡す値 | 戻り値（呼び出しの引数） | `PRC_PURGE_HISTORY` | 10（2 か所 × 5 引数） | 同上 |
| 7 | `PKG_CTL_COMMON.START_RUN` の引数 | 実行開始 | 外へ渡す値 | 戻り値（呼び出しの引数） | `PRC_PURGE_HISTORY` | 2 | `CTL_JOB_RUN`（実行管理）の登録 |
| 8 | `PKG_CTL_COMMON.END_RUN` の引数 | 正常終了 | 外へ渡す値 | 戻り値（呼び出しの引数） | `PRC_PURGE_HISTORY` | 3 | `CTL_JOB_RUN` の更新 |
| 9 | `PKG_CTL_COMMON.FAIL_RUN` の引数 | 異常終了（エラーログにも残す） | 外へ渡す値 | 戻り値（呼び出しの引数） | `PRC_PURGE_HISTORY` | 2 | `CTL_JOB_RUN` の更新と `CTL_ERROR_LOG` |

項目数の計: 51（2 + 2 + 2 + 3 + 25 + 10 + 2 + 3 + 2）。

- このまとまりが `INSERT`・`UPDATE`・`DELETE`・`MERGE` で直接書く表は無い【事実】（`plsql/pkg_partition_util.sql:45-187`、`plsql/prc_purge_history.sql:20-84`）。表への記録は `PKG_CTL_COMMON` が行う。どの列にどの引数が入るかは `PKG_CTL_COMMON` のソース（`plsql/pkg_ctl_common.sql:126-132,153-158,176-188,219-242`）で決まり、`PKG_CTL_COMMON` の設計書の範囲である。ここでは、このまとまりが渡す値までを書く。
- 例外で呼び出し元へ返すメッセージ（-20141・-20601・-20602 と、上げ直した Oracle のエラー）は、`sqlplus` の出力として `run_plsql.sh` のログ `/cdwh/log/PRC_PURGE_HISTORY_<日時>.log` に入る【推測】（`shell/run_plsql.sh:59,63` で標準出力と標準エラーをそのファイルへ上書きでリダイレクトする。エラーの文面が出ることは製品の標準の動き）。`20-basic-design.md` の 6.2 に一覧を置く。
- `DBMS_OUTPUT.PUT_LINE` は、このまとまりには無い【事実】。

## 2. 書き出すものごとの移送と編集

### 2.1 保存期間切れパーティションの切り捨て・削除（削除、`TRUNCATE_OLD`、`plsql/pkg_partition_util.sql:161-176`）

- **対象の行**: `USER_TAB_PARTITIONS` のうち、`TABLE_NAME = UPPER(p_table_name)` かつ `INTERVAL = 'YES'` のパーティション 1 件ごとに、上限値が下限日以前なら、`TRUNCATE PARTITION` と `DROP PARTITION` の 2 文を流す（`:147-150,161-168`）。パーティションの行は全部消える（列ごとの編集は無い）。
- **並び順**: `PARTITION_POSITION` の順（`:150`）。結果は並びに頼らない【推測】。
- **レイアウト**: 文の形は `ALTER TABLE <表名> TRUNCATE PARTITION <パーティション名> UPDATE INDEXES`、続けて `ALTER TABLE <表名> DROP PARTITION <パーティション名> UPDATE INDEXES`（`:165-168`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 文の中の表名 | 表名【推測】 | 文字列（引数 `VARCHAR2`。`CTL_PARAM.PARAM_KEY` は `VARCHAR2(60)`） | `CTL_PARAM.PARAM_KEY`（キー） → `TRUNCATE_OLD.p_table_name` | 移送 | `PARAM_KEY` をそのまま `TRUNCATE_OLD` に渡し（`plsql/prc_purge_history.sql:64`）、そのまま文に連結する（`TRIM`・`UPPER` をしない）。辞書を引く条件にだけ `UPPER` を通す（`:149`） | 下限日の判定に当たったパーティションがあるとき | `plsql/pkg_partition_util.sql:149,165,167`、`plsql/prc_purge_history.sql:40-43,64` |
| 2 | 文の中のパーティション名 | パーティション名【推測】 | 文字列（`v_names` は `VARCHAR2(128)`） | `USER_TAB_PARTITIONS.PARTITION_NAME` | 移送 | 一覧を読んで `v_names` に入れ（`:152,156`）、そのまま文に連結する | `v_high_date <= v_cutoff`（下の「行の絞り込み」） | `plsql/pkg_partition_util.sql:148,152,156,165-168` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1. 群 `PURGE` の行 | 表を選ぶ。1 行 = 1 表 | `PARAM_GROUP = 'PURGE'`、`PARAM_KEY` の順 | `plsql/prc_purge_history.sql:40-43` |
| 2. 保存期間の値の分解（編集） | `PARAM_VALUE` を `UPPER(TRIM())` し、最後の 1 文字を単位 `v_unit`、残りを `TO_NUMBER` して数 `v_keep` にする。単位が `D`・`M` 以外、数字 1〜4 桁でない、0 以下なら止める（`30-detail-design.md` の 3.7 の判定の表） | `CTL_PARAM.PARAM_VALUE`（値） | `plsql/prc_purge_history.sql:47-58` |
| 3. 下限日（編集） | `D`: `GET_PROC_DATE − v_keep`。`M`: `ADD_MONTHS(GET_PROC_DATE, −v_keep)`。丸めは無し | `CTL_PROC_DATE.PROC_DATE`（処理日）、`v_keep`、`v_unit` | `plsql/pkg_partition_util.sql:139-145` |
| 4. パーティションの一覧 | その表のインターバルのパーティションだけに減る（`P_INIT` などは外れる【推測】） | `TABLE_NAME = UPPER(表名)`、`INTERVAL = 'YES'` | `plsql/pkg_partition_util.sql:147-150` |
| 5. 下限日の判定 | 上限値（`HIGH_VALUE` の文字列を `SELECT ... FROM DUAL` で日付にしたもの）が下限日以前のものだけに減る | `v_high_date <= v_cutoff` | `plsql/pkg_partition_util.sql:162-163` |
| 6. ORA-02149 | 記録して数えずに次へ進む | `e_no_partition` | `plsql/pkg_partition_util.sql:170-173` |

### 2.2 パーティションの確保（`LOCK TABLE`、`ENSURE_PARTITION`、`plsql/pkg_partition_util.sql:80-81`）

- **対象の行**: 呼ばれるたびに 1 文。行は変えない。
- **並び順**: 無し。
- **レイアウト**: `LOCK TABLE <表名> PARTITION FOR (DATE '<YYYY-MM-DD>') IN SHARE MODE`。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 文の中の表名 | 表名【推測】 | 文字列 | `ENSURE_PARTITION.p_table_name` | 移送 | そのまま連結する | 無し | `plsql/pkg_partition_util.sql:80` |
| 2 | 文の中の日付リテラル | 日付【推測】 | 文字列 `DATE 'YYYY-MM-DD'` | `ENSURE_PARTITION.p_date` | 編集 | `DATE_LITERAL` で `TO_CHAR(p_date, 'YYYY-MM-DD')` にし、`DATE '…'` で囲む（時刻は落ちる） | 無し | `plsql/pkg_partition_util.sql:58,81` |

#### 行の絞り込みと単位の変わり目

無し。

### 2.3 パーティションの切り捨て（削除、`TRUNCATE_FOR`、`plsql/pkg_partition_util.sql:92-93`）

- **対象の行**: 指定日を含むパーティションの行を全部消す。列ごとの編集は無い。
- **並び順**: 無し。
- **レイアウト**: `ALTER TABLE <表名> TRUNCATE PARTITION FOR (DATE '<YYYY-MM-DD>') UPDATE INDEXES`。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 文の中の表名 | 表名【推測】 | 文字列 | `TRUNCATE_FOR.p_table_name` | 移送 | そのまま連結する | 無し | `plsql/pkg_partition_util.sql:92` |
| 2 | 文の中の日付リテラル | 日付【推測】 | 文字列 `DATE 'YYYY-MM-DD'` | `TRUNCATE_FOR.p_date` | 編集 | 2.2 の #2 と同じ（`DATE_LITERAL`） | 無し | `plsql/pkg_partition_util.sql:58,93` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| ORA-02149 | 切り捨てずに記録して正常に戻る | `e_no_partition` | `plsql/pkg_partition_util.sql:94-97` |

### 2.4 パーティションの交換（交換、`EXCHANGE_FOR`、`plsql/pkg_partition_util.sql:109-112`）

- **対象の行**: 指定日のパーティションの行と、作業表の行を全部入れ替える【推測】（交換の意味から）。列ごとの編集は無く、作業表の列の値がそのままパーティションの値になる【推測】。作業表に何を入れるかは呼ぶ側（`PRC_DWH_LOAN_BALANCE`）の設計書の範囲。
- **並び順**: 無し。
- **レイアウト**: `ALTER TABLE <表名> EXCHANGE PARTITION FOR (DATE '<YYYY-MM-DD>') WITH TABLE <作業表名> INCLUDING INDEXES WITHOUT VALIDATION`。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 文の中の表名 | 表名【推測】 | 文字列 | `EXCHANGE_FOR.p_table_name` | 移送 | そのまま連結する | 無し | `plsql/pkg_partition_util.sql:109` |
| 2 | 文の中の日付リテラル | 日付【推測】 | 文字列 `DATE 'YYYY-MM-DD'` | `EXCHANGE_FOR.p_date` | 編集 | 2.2 の #2 と同じ（`DATE_LITERAL`） | 無し | `plsql/pkg_partition_util.sql:58,110` |
| 3 | 文の中の作業表名 | 作業表名【推測】 | 文字列 | `EXCHANGE_FOR.p_work_table` | 移送 | そのまま連結する | 無し | `plsql/pkg_partition_util.sql:111` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 範囲の検査 | `WITHOUT VALIDATION` なので、作業表の行がパーティションの範囲に入るかで行を外さない【推測】 | — | `plsql/pkg_partition_util.sql:112` |
| ORA-02149 | 交換せずに記録して正常に戻る（作業表の行は表に入らない） | `e_no_partition` | `plsql/pkg_partition_util.sql:113-116` |

### 2.5 PKG_CTL_COMMON.LOG_ERROR の引数（`PKG_PARTITION_UTIL` の 5 か所）

- **対象の行**: 呼び出し 1 回で 1 件の記録。どの呼び出しも、`p_run_id` は NULL を渡す。`LOG_ERROR` は NULL のとき、そのセッションで最後に `START_RUN` した実行ID を使い、プログラムID もそのセッションで開始したプログラムにする（`plsql/pkg_ctl_common.sql:213-216`）。`PRC_PURGE_HISTORY` から呼ばれたときは、その実行の ID と `PRC_PURGE_HISTORY` になる【事実】（`plsql/prc_purge_history.sql:35`、`plsql/pkg_ctl_common.sql:123-134`）。運用ロールが手で呼んだときなど、同じセッションで `START_RUN` していなければ、実行ID は NULL、プログラムID は `UNKNOWN` になる【事実】（`plsql/pkg_ctl_common.sql:214,216`）。
- **並び順**: 起きた順。
- **レイアウト**: 表の列とログファイルの書式は `PKG_CTL_COMMON` が決める（`plsql/pkg_ctl_common.sql:219-242`）。

呼び出しの場所:

- （A）`EXEC_DDL`（`plsql/pkg_partition_util.sql:68`）。DDL・`LOCK TABLE` を流すたびに、流す前に 1 件。
- （B）`TRUNCATE_FOR` の ORA-02149（`:96-97`）。
- （C）`EXCHANGE_FOR` の ORA-02149（`:115-116`）。
- （D）`TRUNCATE_OLD` の ORA-02149（`:172-173`）。
- （E）`TRUNCATE_OLD` の終わり（`:177-179`）。正常の道で 1 表に 1 件。

引数の論理名は、`LOG_ERROR` が入れる先の `CTL_ERROR_LOG` の列のコメントから付けた【推測】（`plsql/pkg_ctl_common.sql:219-224`、`ddl/02_ctl.sql:111-117`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| A1 | `p_run_id` | 実行ID【推測】 | `NUMBER` | 定数 NULL | 固定値 | NULL を渡す（`LOG_ERROR` の中で、セッションの実行ID に置き換わる） | DDL を流すたび | `plsql/pkg_partition_util.sql:68` |
| A2 | `p_severity` | 重要度【推測】 | `VARCHAR2` | 定数 `'I'` | 固定値 | — | 同上 | `:68` |
| A3 | `p_err_code` | エラーコード【推測】 | `VARCHAR2` | 定数 `c_log_code`（`'PRT001'`） | 固定値 | — | 同上 | `:47,68` |
| A4 | `p_err_msg` | エラーメッセージ【推測】 | `VARCHAR2` | `EXEC_DDL.p_sql`（2.1〜2.4 で組み立てた文） | 移送 | 組み立てた文をそのまま渡す（実行の前） | 同上 | `:68` |
| A5 | `p_key_info` | 対象キー【推測】 | `VARCHAR2` | 定数 NULL | 固定値 | — | 同上 | `:68` |
| B1 | `p_run_id` | 実行ID【推測】 | `NUMBER` | 定数 NULL | 固定値 | A1 と同じ | `TRUNCATE_FOR` で ORA-02149 | `:96` |
| B2 | `p_severity` | 重要度【推測】 | `VARCHAR2` | 定数 `'I'` | 固定値 | — | 同上 | `:96` |
| B3 | `p_err_code` | エラーコード【推測】 | `VARCHAR2` | 定数 `'PRT001'` | 固定値 | — | 同上 | `:47,96` |
| B4 | `p_err_msg` | エラーメッセージ【推測】 | `VARCHAR2` | 定数 `'パーティションなし（切り捨て省略）'` | 固定値 | — | 同上 | `:97` |
| B5 | `p_key_info` | 対象キー【推測】 | `VARCHAR2` | `TRUNCATE_FOR.p_table_name`、`p_date` | 編集 | `p_table_name || ' ' || TO_CHAR(p_date, 'YYYY-MM-DD')` | 同上 | `:97` |
| C1 | `p_run_id` | 実行ID【推測】 | `NUMBER` | 定数 NULL | 固定値 | A1 と同じ | `EXCHANGE_FOR` で ORA-02149 | `:115` |
| C2 | `p_severity` | 重要度【推測】 | `VARCHAR2` | 定数 `'I'` | 固定値 | — | 同上 | `:115` |
| C3 | `p_err_code` | エラーコード【推測】 | `VARCHAR2` | 定数 `'PRT001'` | 固定値 | — | 同上 | `:47,115` |
| C4 | `p_err_msg` | エラーメッセージ【推測】 | `VARCHAR2` | 定数 `'パーティションなし（交換省略）'` | 固定値 | — | 同上 | `:116` |
| C5 | `p_key_info` | 対象キー【推測】 | `VARCHAR2` | `EXCHANGE_FOR.p_table_name`、`p_date` | 編集 | `p_table_name || ' ' || TO_CHAR(p_date, 'YYYY-MM-DD')`（作業表名は入らない） | 同上 | `:116` |
| D1 | `p_run_id` | 実行ID【推測】 | `NUMBER` | 定数 NULL | 固定値 | A1 と同じ | `TRUNCATE_OLD` の切り捨て・削除で ORA-02149 | `:172` |
| D2 | `p_severity` | 重要度【推測】 | `VARCHAR2` | 定数 `'I'` | 固定値 | — | 同上 | `:172` |
| D3 | `p_err_code` | エラーコード【推測】 | `VARCHAR2` | 定数 `'PRT001'` | 固定値 | — | 同上 | `:47,172` |
| D4 | `p_err_msg` | エラーメッセージ【推測】 | `VARCHAR2` | 定数 `'パーティションなし（削除省略）'` | 固定値 | — | 同上 | `:173` |
| D5 | `p_key_info` | 対象キー【推測】 | `VARCHAR2` | `TRUNCATE_OLD.p_table_name`（← `CTL_PARAM.PARAM_KEY`）、`USER_TAB_PARTITIONS.PARTITION_NAME` | 編集 | `p_table_name || ' ' || v_names(i)` | 同上 | `:173` |
| E1 | `p_run_id` | 実行ID【推測】 | `NUMBER` | 定数 NULL | 固定値 | A1 と同じ | `TRUNCATE_OLD` が最後まで進んだとき | `:177` |
| E2 | `p_severity` | 重要度【推測】 | `VARCHAR2` | 定数 `'I'` | 固定値 | — | 同上 | `:177` |
| E3 | `p_err_code` | エラーコード【推測】 | `VARCHAR2` | 定数 `'PRT001'` | 固定値 | — | 同上 | `:47,177` |
| E4 | `p_err_msg` | エラーメッセージ【推測】 | `VARCHAR2` | `v_drop_cnt`（削除した数）、`v_cutoff`（下限日 ← `CTL_PROC_DATE.PROC_DATE`、`p_keep`、`p_unit`） | 編集 | `'保存期間切れ削除 ' || v_drop_cnt || ' パーティション（下限日 ' || TO_CHAR(v_cutoff, 'YYYY-MM-DD') || '）'`。`v_drop_cnt` は 0 から始め、切り捨てと削除の両方が通ったパーティションごとに 1 を足す（`:136,169`）。数を文字にする所は暗黙の変換（整数なので書式に左右されない【推測】）。下限日が NULL なら `（下限日 ）` になる | 同上 | `:136,139-145,169,178` |
| E5 | `p_key_info` | 対象キー【推測】 | `VARCHAR2` | `TRUNCATE_OLD.p_table_name`（← `CTL_PARAM.PARAM_KEY`） | 移送 | そのまま渡す | 同上 | `:179` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| （A）の件数 | DDL・`LOCK TABLE` 1 文につき 1 件。`TRUNCATE_OLD` は削除するパーティション 1 つにつき 2 件（切り捨てと削除） | — | `plsql/pkg_partition_util.sql:165-168` |
| （E）の有無 | `TRUNCATE_OLD` が例外で抜けたときは書かれない | `:180-185` へ進んだとき | `plsql/pkg_partition_util.sql:177-185` |

### 2.6 PKG_CTL_COMMON.LOG_ERROR の引数（`PRC_PURGE_HISTORY` の 2 か所）

- **対象の行**: （F）群 `PURGE` の 1 行ごとに、値の検査を通った後、`TRUNCATE_OLD` を呼ぶ前に 1 件（`plsql/prc_purge_history.sql:61-63`）。（G）群 `PURGE` の行が 1 件も無いときに 1 件（`:70-73`）。
- **並び順**: （F）は `PARAM_KEY` の順。
- **レイアウト**: 2.5 と同じく `PKG_CTL_COMMON` が決める。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| F1 | `p_run_id` | 実行ID【推測】 | `NUMBER` | `START_RUN` の戻り値 `v_run_id` | 移送 | そのまま渡す（`START_RUN` が失敗したときは NULL） | 群 `PURGE` の行ごと | `plsql/prc_purge_history.sql:35,61` |
| F2 | `p_severity` | 重要度【推測】 | `VARCHAR2` | 定数 `'I'` | 固定値 | — | 同上 | `:61` |
| F3 | `p_err_code` | エラーコード【推測】 | `VARCHAR2` | 定数 NULL | 固定値 | NULL を渡す | 同上 | `:61` |
| F4 | `p_err_msg` | エラーメッセージ【推測】 | `VARCHAR2` | `CTL_PARAM.PARAM_VALUE`（値） | 編集 | 2.1 の「行の絞り込み」の段 2 で作った `v_keep` と `v_unit` を、`'保存期間切れのパーティションを切り捨てます（保存期間 ' || v_keep || v_unit || '）'` の形に連結する（例 `400D` は `400D`、` 060d ` は `60D`）。`v_keep` を文字にする所は暗黙の変換 | 同上 | `:47-48,54,62` |
| F5 | `p_key_info` | 対象キー【推測】 | `VARCHAR2` | `CTL_PARAM.PARAM_KEY`（キー） | 移送 | そのまま渡す | 同上 | `:63` |
| G1 | `p_run_id` | 実行ID【推測】 | `NUMBER` | `START_RUN` の戻り値 `v_run_id` | 移送 | そのまま渡す | 群 `PURGE` の行が 0 件 | `:35,71` |
| G2 | `p_severity` | 重要度【推測】 | `VARCHAR2` | 定数 `'W'` | 固定値 | — | 同上 | `:71` |
| G3 | `p_err_code` | エラーコード【推測】 | `VARCHAR2` | 定数 `'PRG0101'` | 固定値 | — | 同上 | `:71` |
| G4 | `p_err_msg` | エラーメッセージ【推測】 | `VARCHAR2` | 定数 `'保存期間の登録（CTL_PARAM の群 PURGE）がありません'` | 固定値 | — | 同上 | `:72` |
| G5 | `p_key_info` | 対象キー【推測】 | `VARCHAR2` | 定数 NULL | 固定値 | — | 同上 | `:72` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 値の検査で止まった行 | （F）は書かれない（-20601・-20602 は記録の前に起きる） | `plsql/prc_purge_history.sql:49-58` | `plsql/prc_purge_history.sql:49-63` |

### 2.7 PKG_CTL_COMMON.START_RUN の引数（`PRC_PURGE_HISTORY`、`plsql/prc_purge_history.sql:35`）

- **対象の行**: 実行 1 回で 1 件。
- **並び順**: 無し。
- **レイアウト**: `CTL_JOB_RUN` への登録は `PKG_CTL_COMMON` が行う（`plsql/pkg_ctl_common.sql:126-132`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `p_program_id` | プログラムID【推測】 | `VARCHAR2` | 定数 `c_program_id`（`'PRC_PURGE_HISTORY'`） | 固定値 | — | 毎回 | `plsql/prc_purge_history.sql:24,35` |
| 2 | `p_job_id` | ジョブID【推測】 | `VARCHAR2` | `PRC_PURGE_HISTORY.p_job_id` | 移送 | そのまま渡す | 毎回 | `:35` |

#### 行の絞り込みと単位の変わり目

無し。

### 2.8 PKG_CTL_COMMON.END_RUN の引数（`PRC_PURGE_HISTORY`、`plsql/prc_purge_history.sql:78`）

- **対象の行**: 正常の道で 1 件。
- **並び順**: 無し。
- **レイアウト**: `CTL_JOB_RUN` の更新は `PKG_CTL_COMMON` が行う（`plsql/pkg_ctl_common.sql:153-158`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `p_run_id` | 実行ID【推測】 | `NUMBER` | `START_RUN` の戻り値 `v_run_id` | 移送 | そのまま渡す | 正常の道 | `plsql/prc_purge_history.sql:35,78` |
| 2 | `p_in_cnt` | 入力件数【推測】 | `NUMBER` | `CTL_PARAM`（群 `PURGE` の行） | 編集 | 0 から始め（`:29`）、群 `PURGE` の行を 1 行読むたびに 1 を足す（`:44`）。数えるのは値の検査の前 | 同上 | `:29,44,78` |
| 3 | `p_out_cnt` | 出力件数【推測】 | `NUMBER` | `TRUNCATE_OLD` の呼び出し | 編集 | 0 から始め（`:30`）、`TRUNCATE_OLD` が正常に戻るたびに 1 を足す（`:65`）。消したパーティションの数ではなく、処理した表の数 | 同上 | `:30,65,78` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 件数 | 正常に終わるときは、途中のエラーで止まらないので `p_in_cnt` と `p_out_cnt` は同じ値になる | — | `plsql/prc_purge_history.sql:44,49-65,79-83` |

### 2.9 PKG_CTL_COMMON.FAIL_RUN の引数（`PRC_PURGE_HISTORY`、`plsql/prc_purge_history.sql:82`）

- **対象の行**: 例外の道で 1 件。
- **並び順**: 無し。
- **レイアウト**: `CTL_JOB_RUN` の更新と `CTL_ERROR_LOG` への記録は `PKG_CTL_COMMON` が行う（`plsql/pkg_ctl_common.sql:176-188`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `p_run_id` | 実行ID【推測】 | `NUMBER` | `START_RUN` の戻り値 `v_run_id` | 移送 | そのまま渡す | 例外の道 | `plsql/prc_purge_history.sql:35,82` |
| 2 | `p_message` | メッセージ【推測】 | `VARCHAR2` | `SQLERRM` | システム値 | そのまま渡す | 同上 | `:82` |

#### 行の絞り込みと単位の変わり目

無し。

## 3. 書き出しに使われない入力

- `CTL_PARAM.PARAM_GROUP`（パラメータ群）: 行を選ぶ条件にだけ使う（`plsql/prc_purge_history.sql:42`）。
- `USER_TAB_PARTITIONS.HIGH_VALUE`（上限値【推測】）: 削除するかの判定にだけ使う（`plsql/pkg_partition_util.sql:162-163`）。
- `TRUNCATE_OLD.p_keep`・`p_unit`: 下限日を決めるのに使い、下限日は判定と記録（2.5 の E4）に使う。
- `CTL_PARAM.REMARKS`（備考）、`CTL_PARAM.UPD_TS`（更新日時）: 読まない（`plsql/prc_purge_history.sql:40`）。

## 4. サンプルデータで確かめたこと

無し（テーブルのデータが渡されていない。`data/hulft/` は HULFT の管理情報で、このまとまりには関係しない）。

### 4.1 検算

無し。

### 4.2 データで分かったこと

無し。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 2） |
