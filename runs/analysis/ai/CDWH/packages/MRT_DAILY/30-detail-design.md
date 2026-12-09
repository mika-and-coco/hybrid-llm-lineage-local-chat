# MRT_DAILY（日次の集計（MRT）） 詳細設計書

> 対象: `PRC_MRT_DELINQ_SUMMARY_D`、`PRC_MRT_CUSTOMER_EXPOSURE`、`PRC_MRT_COLLECTION_LIST`、`PRC_MRT_ANALYTICS_MASK`。パッケージを含まない単独プロシージャ 4 本の組で、仕様部は無い。本体は `plsql/prc_mrt_delinq_summary_d.sql`（90 行）、`plsql/prc_mrt_customer_exposure.sql`（105 行）、`plsql/prc_mrt_collection_list.sql`（128 行）、`plsql/prc_mrt_analytics_mask.sql`（134 行）。根拠は「ファイル名:行番号」（`plsql/` は省いて書く）。
> 表記: 【事実】/【推測】/【不明】/【データ】。
> 関連: 概要は `10-overview.md`、機能の単位の説明は `20-basic-design.md`、項目の移送と編集は `40-dataflow.md`。
> 組の名前 `MRT_DAILY` は、棚卸しの「10. 個別の設計書を作る対象」の 8.「日次の集計（MRT）」に付けた出力フォルダの名前である（`01-inventory.md` の 10.）。4 本はどれもジョブネット `JN_D09_MRT_DAILY`（日次集計）から呼ばれる。

## 1. サブプログラムの一覧

| 名前 | 公開 / 非公開 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `PRC_MRT_DELINQ_SUMMARY_D`（延滞集計（日次）） | 単独 | `PROCEDURE` | 当日の延滞状況を店・商品・延滞区分で集計し、`MRT_DELINQ_SUMMARY_D`（延滞集計日次）の当日パーティションを作り直す | ジョブ `D09_010`（延滞集計）→ `run_plsql.sh` | `prc_mrt_delinq_summary_d.sql:2-89` |
| `PRC_MRT_CUSTOMER_EXPOSURE`（顧客別与信残高集計） | 単独 | `PROCEDURE` | 貸出のある顧客ごとに貸出件数・元金残高・預金残高・預貸相殺後残高・最大延滞日数を求め、`MRT_CUSTOMER_EXPOSURE`（顧客別与信残高）を作り直す | ジョブ `D09_020`（顧客別与信）→ `run_plsql.sh` | `prc_mrt_customer_exposure.sql:2-104` |
| `PRC_MRT_COLLECTION_LIST`（督促対象抽出） | 単独 | `PROCEDURE` | 当日の延滞状況の全件に督促段階・最新の引落口座・その口座の当日残高を付け、`MRT_COLLECTION_LIST`（督促対象）を作り直す | ジョブ `D09_030`（督促対象）→ `run_plsql.sh` | `prc_mrt_collection_list.sql:2-127` |
| `PRC_MRT_ANALYTICS_MASK`（分析用顧客の作成（マスク）） | 単独 | `PROCEDURE` | 新しい現在の顧客に仮名キーを払い出し、顧客番号を仮名キーに置き換えた `MRT_CUSTOMER_MSK`（分析用顧客（マスク済み））を作り直す | ジョブ `D09_040`（分析用顧客）→ `run_plsql.sh` | `prc_mrt_analytics_mask.sql:2-133` |

本数: 公開 0、非公開 0、単独 4、計 4。

## 2. パッケージの状態

パッケージではないので、パッケージ変数・初期化部は無い。各プロシージャのローカルの定数と変数を挙げる（呼ぶたびに作り直されるので、呼び出しをまたいで値は残らない）。型・カーソルの宣言は 4 本とも無い。

| 変数・定数 | 型と初期値 | 意味 | 設定する所 | 読む所 |
|---|---|---|---|---|
| `c_program_id`（4 本とも） | `CONSTANT VARCHAR2(30)`。値はそれぞれのプロシージャ名 | 実行管理に記録するプログラムID【推測】 | `prc_mrt_delinq_summary_d.sql:18`、`prc_mrt_customer_exposure.sql:19`、`prc_mrt_collection_list.sql:20`、`prc_mrt_analytics_mask.sql:22` | 各本の `START_RUN` の呼び出し（`:26`、`:26`、`:31`、`:32`） |
| `c_table_name`（延滞集計（日次）だけ） | `CONSTANT VARCHAR2(30) := 'MRT_DELINQ_SUMMARY_D'` | パーティション操作の対象表 | `prc_mrt_delinq_summary_d.sql:19` | `prc_mrt_delinq_summary_d.sql:32-33` |
| `c_kbn_corp`（分析用顧客だけ） | `CONSTANT VARCHAR2(1) := '1'` | 法人を表す個人法人区分の値【推測】（名前から。コード値の定義は入力に無い） | `prc_mrt_analytics_mask.sql:23` | `prc_mrt_analytics_mask.sql:96` |
| `v_run_id`（4 本とも） | `NUMBER`、初期値なし（NULL） | 実行ID | `START_RUN` の戻り値（`:26`、`:26`、`:31`、`:32`） | 登録の `INS_RUN_ID`、`END_RUN`、`FAIL_RUN` |
| `v_proc_date`（4 本とも） | `DATE`、初期値なし | 処理日 | `PKG_CTL_COMMON.GET_PROC_DATE`（`:27`、`:27`、`:32`、`:33`） | 抽出条件、登録の基準日・監査列 |
| `v_in_cnt`（4 本とも） | `NUMBER := 0` | 入力件数 | 各本の `SELECT COUNT(*)`（`prc_mrt_delinq_summary_d.sql:36-39`、`prc_mrt_customer_exposure.sql:35-38`、`prc_mrt_collection_list.sql:48-51`、`prc_mrt_analytics_mask.sql:42-45`） | `END_RUN` |
| `v_out_cnt`（4 本とも） | `NUMBER := 0` | 出力件数 | 登録直後の `SQL%ROWCOUNT`（`prc_mrt_delinq_summary_d.sql:80`、`prc_mrt_customer_exposure.sql:95`、`prc_mrt_collection_list.sql:118`、`prc_mrt_analytics_mask.sql:124`） | `END_RUN` |
| `v_result_from`（督促対象だけ） | `DATE`、初期値なし | 返済実績を見る範囲の下限日 | `prc_mrt_collection_list.sql:40` | `prc_mrt_collection_list.sql:82` |
| `v_stage2_days`・`v_stage3_days`・`v_stage4_days`（督促対象だけ） | `NUMBER`、初期値なし | 督促段階 2・3・4 の下限日数 | `prc_mrt_collection_list.sql:35-37` | `prc_mrt_collection_list.sql:99-101` |
| `v_rate_month`（分析用顧客だけ） | `DATE`、初期値なし | 債務者区分の最新月 | `prc_mrt_analytics_mask.sql:69-71` | `prc_mrt_analytics_mask.sql:120` |
| `v_key_cnt`（分析用顧客だけ） | `NUMBER := 0` | 仮名キーを払い出した件数 | `prc_mrt_analytics_mask.sql:66` | `prc_mrt_analytics_mask.sql:127` |

宣言して値を入れていない変数、入れて使っていない変数は無い（4 本とも、上の表の「設定する所」と「読む所」の両方がある）。

## 3. サブプログラムの詳細

4 本は同じ骨組み（実行開始 → 処理日 → 前回分を消す → 入力件数 → `INSERT ... SELECT` → 確定 → 正常終了、例外部で取り消し → 異常終了の記録 → 再送出）を持つ。ただし 1 本のソースの中に写して並べたかたまりではなく、別々のファイルなので、`rules-design.md` の「同じ形のかたまり」の型と一覧は作らず、1 本ずつ書く。骨組みの違い（前回分の消し方、消す前に読む値、件数の数え方）は各節の手順に書いた。

### 3.1 PRC_MRT_DELINQ_SUMMARY_D（単独）

- **目的**: 当日の延滞状況を、店・融資商品・延滞区分ごとに件数と金額で集計する（見出し `prc_mrt_delinq_summary_d.sql:8-11`）。
- **呼び出し元**: `CDWH_DAILY`（日次バッチ 融資・延滞管理）→ `JN_D09_MRT_DAILY`（日次集計）→ `D09_010`（延滞集計）→ `/cdwh/bin/run_plsql.sh`（ジョブから PL/SQL のプログラムを呼ぶ共通のシェル）`PRC_MRT_DELINQ_SUMMARY_D` → `PRC_MRT_DELINQ_SUMMARY_D('D09_010')`。第 1 引数は環境変数 `JOB_ID` の値（`jobnet/CDWH_DAILY.txt:460-462`、`shell/run_plsql.sh:33,49,55-56,69-71`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id` | `VARCHAR2` | IN | ジョブID。`START_RUN` に渡すだけ | 処理には使わない。シェルが `^[A-Za-z0-9_]{1,30}$` だけを通す（`shell/run_plsql.sh:40-43`）。環境変数が無ければ `'MANUAL'`（`shell/run_plsql.sh:33`） |

- **処理の流れ**:
  1. `PKG_CTL_COMMON.START_RUN`（実行開始）にプログラムID とジョブID を渡し、実行ID を受け取る（`:26`）。失敗しても例外にはならず NULL が返る（`pkg_ctl_common.sql:136-140`）。
  2. `PKG_CTL_COMMON.GET_PROC_DATE`（処理日）で処理日を得る（`:27`）。`CTL_PROC_DATE`（処理日付管理）に行が無ければ ORA-20001 が上がる（`pkg_ctl_common.sql:75-77`）。
  3. `PKG_PARTITION_UTIL.ENSURE_PARTITION`（パーティションの確保）で、`MRT_DELINQ_SUMMARY_D` の処理日のパーティションを作らせる（`:32`）。中身は `LOCK TABLE MRT_DELINQ_SUMMARY_D PARTITION FOR (DATE '<処理日>') IN SHARE MODE` を実行する（`pkg_partition_util.sql:80-81`）。実行する前に、文を `PKG_CTL_COMMON.LOG_ERROR` に重要度 `I` で残す（`pkg_partition_util.sql:68`）。
  4. `PKG_PARTITION_UTIL.TRUNCATE_FOR`（パーティションの切り捨て）で、処理日のパーティションを空にする（`:33`）。中身は `ALTER TABLE MRT_DELINQ_SUMMARY_D TRUNCATE PARTITION FOR (DATE '<処理日>') UPDATE INDEXES`（`pkg_partition_util.sql:92-93`）。パーティションが無いとき（ORA-02149）はログを残して読み飛ばす（`pkg_partition_util.sql:94-97`）。
  5. 入力件数として、`DWH_DELINQUENCY_DAILY`（延滞状況日次）の `BASE_DATE = 処理日` の行数を数える（`:36-39`）。
  6. `DWH_DELINQUENCY_DAILY` の `BASE_DATE = 処理日` の行に、`DWH_LOAN_BALANCE_DAILY`（貸出残高日次）を `BASE_DATE = 処理日` かつ `LOAN_NO` が同じ行で外部結合し、`BRANCH_CD`・`PRODUCT_CD`・`DELINQ_CLASS` でまとめて `MRT_DELINQ_SUMMARY_D` に登録する（`:45-78`）。並び順の指定は無い。項目は `40-dataflow.md` の 2.1。
  7. 登録件数を出力件数にする（`:80`）。
  8. 確定する（`:82`）。
  9. `PKG_CTL_COMMON.END_RUN`（正常終了）に実行ID・入力件数・出力件数を渡す（`:83`）。
- **業務の規則**:

  | 規則 | 中身 | 根拠 |
  |---|---|---|
  | 集計の単位 | 延滞状況の `BRANCH_CD`（取扱店番）・`PRODUCT_CD`（融資商品コード）・`DELINQ_CLASS`（延滞区分）の組ごとに 1 行。主キー（`BASE_DATE, BRANCH_CD, PRODUCT_CD, DELINQ_CLASS`）と同じなので、重なりは起きない | `:76-78`、`ddl/05_mrt.sql:21` |
  | 件数 | 組ごとの延滞状況の行数（貸出 1 件 1 行。延滞状況の主キーは `BASE_DATE, LOAN_NO`） | `:63`、`ddl/04_dwh.sql:292` |
  | 未収元金・未収利息 | 組ごとの合計。丸めは無い。もとの列は `NOT NULL` なので NULL は混ざらない | `:64-65`、`ddl/04_dwh.sql:285-286` |
  | 元金残高 | 当日の貸出残高を外部結合し、残高が無い貸出は 0 として合計する | `:66,72-74`（コメント `:43`） |

- **トランザクション**: 手順 4 の `TRUNCATE PARTITION` は DDL なので、その前に暗黙に確定し、エラー無く終われば後にも確定する【事実】（`product-behavior.md` の「Oracle の SQL と PL/SQL」）。手順 3 の `LOCK TABLE` の共有ロックは、この確定で離されると考えられる【推測】（確定でロックが離れるのは製品の標準の動きとして）。手順 6 の登録は手順 8 の `COMMIT` で確定する（`:82`）。手順 6〜8 の間で止まると、当日パーティションは空のまま確定している（手順 4 の切り捨ては戻らない）。`START_RUN`・`END_RUN`・`FAIL_RUN`・`LOG_ERROR` は自律トランザクション（`PRAGMA AUTONOMOUS_TRANSACTION`。呼び出し側の確定・取り消しと切り離して自分だけ確定する書き方）で、この処理の確定・取り消しに影響しない（`pkg_ctl_common.sql:120,151,173,205`）。
- **エラーのときの動き**: ブロックは 1 段。

  | ブロック | 受けるエラー | 受けた後 |
  |---|---|---|
  | 本体（`:25-88`） | `WHEN OTHERS`（すべて） | `ROLLBACK`（`:86`）→ `FAIL_RUN(v_run_id, SQLERRM)`（`:87`）→ `RAISE` で再送出（`:88`）。呼び出し元の `sqlplus` に伝わる |

  `FAIL_RUN` は実行管理の状態を `'E'` にし、エラーログに残す。自分の中の失敗は外に出さない（`pkg_ctl_common.sql:176-192`）。`v_run_id` が NULL のとき（手順 1 が失敗したとき）は、`UPDATE` が 0 行になり、実行管理の記録は残らない（`pkg_ctl_common.sql:176-180`）。`START_RUN` が NULL を返したまま進むと、手順 6 で `INS_RUN_ID`（`NOT NULL`。`ddl/05_mrt.sql:19`）に NULL を入れるので、集計する行が 1 行でもあれば ORA-01400 で異常終了する。延滞状況が 0 行なら登録が 0 行で正常に終わり、実行管理には記録が無いまま終わる（5. の #2）。例外部の無い `SELECT INTO` は `COUNT(*)` だけで、`NO_DATA_FOUND` は起きない（`:36-39`）。
- **再実行**: 同じ処理日でもう一度流すと、手順 4 で当日パーティションを空にしてから入れ直すので、行は重ならない。処理日は `CTL_PROC_DATE` から取るので、処理日が進んだ後に前の日の分を作り直すことはできない（引数で日付を受け取らない。`:2-4,27`）。

### 3.2 PRC_MRT_CUSTOMER_EXPOSURE（単独）

- **目的**: 当日の顧客ごとの貸出件数・元金残高・預金残高・預貸相殺後残高・最大延滞日数を作る。当日分だけ持つ（見出し `prc_mrt_customer_exposure.sql:8-11`）。
- **呼び出し元**: `CDWH_DAILY` → `JN_D09_MRT_DAILY` → `D09_020`（顧客別与信）→ `/cdwh/bin/run_plsql.sh` `PRC_MRT_CUSTOMER_EXPOSURE` → `PRC_MRT_CUSTOMER_EXPOSURE('D09_020')`（`jobnet/CDWH_DAILY.txt:473-475`、`shell/run_plsql.sh:49,55-56`）。
- **引数と戻り値**: 3.1 と同じ `p_job_id IN VARCHAR2` 1 つ（`:2-4`）。処理には使わない。
- **処理の流れ**:
  1. `START_RUN` で実行ID を受け取る（`:26`）。
  2. `GET_PROC_DATE` で処理日を得る（`:27`）。
  3. `EXECUTE IMMEDIATE 'TRUNCATE TABLE MRT_CUSTOMER_EXPOSURE'` で表を空にする（`:32`）。文は定数で、組み立てに使う値は無い。
  4. 入力件数として、`DWH_LOAN_BALANCE_DAILY` の `BASE_DATE = 処理日` の行数を数える（`:35-38`）。
  5. `WITH` 句の `loan`（`:57-71`）: `DWH_LOAN_BALANCE_DAILY` の `BASE_DATE = 処理日` の行（貸出 1 件 1 行）に、`DWH_LOAN_CONTRACT`（貸出契約）を `LOAN_NO` で内部結合し、`DWH_DELINQUENCY_DAILY` を `BASE_DATE = 処理日` かつ `LOAN_NO` で外部結合する。`LPAD(TO_CHAR(DWH_LOAN_CONTRACT.CUST_NO), 10, '0')` ごとにまとめ、件数・元金残高の合計・延滞日数の最大を求める。単位は顧客 1 人 1 行。
  6. `WITH` 句の `deposit`（`:72-79`）: `DWH_DEPOSIT_BALANCE`（預金残高日次）の `BASE_DATE = 処理日` の行（口座 1 件 1 行）を、`CUST_NO` ごとにまとめて残高を合計する。単位は顧客 1 人 1 行。
  7. `loan` に `deposit` を顧客番号で外部結合し、`MRT_CUSTOMER_EXPOSURE` に登録する（`:44-93`）。貸出の無い顧客（`deposit` にだけある顧客）は入らない（コメント `:42`）。並び順の指定は無い。項目は `40-dataflow.md` の 2.2。
  8. 登録件数を出力件数にする（`:95`）。確定する（`:97`）。`END_RUN` に実行ID・入力件数・出力件数を渡す（`:98`）。
- **業務の規則**:

  | 規則 | 中身 | 根拠 |
  |---|---|---|
  | 対象の顧客 | 当日の貸出残高の行があり、貸出契約に同じ貸出番号がある貸出の顧客だけ。貸出契約に無い貸出の残高は内部結合で落ちる | `:63-69`（コメント `:42`） |
  | 顧客番号の形 | 貸出契約の `CUST_NO` は `NUMBER(10)` なので、文字にして左を `'0'` で埋めて 10 桁にする。預金の側は `DWH_DEPOSIT_BALANCE.CUST_NO`（`VARCHAR2(10)`）をそのまま使い、両者を文字のまま比べる | `:59,70,74,93`、`ddl/04_dwh.sql:116,411`（更新履歴 `:17`） |
  | 貸出件数 | 顧客ごとの当日の貸出残高の行数 | `:60` |
  | 元金残高 | 顧客ごとの当日の元金残高の合計。丸めは無い | `:61` |
  | 最大延滞日数 | 当日の延滞状況の延滞日数の最大。延滞状況の行が無い貸出は 0 として比べる | `:62,66-68` |
  | 預金残高 | 当日の預金残高の顧客ごとの合計。預金の行が無い顧客は 0 | `:75,84` |
  | 預貸相殺後残高 | 1. 元金残高の合計から預金残高（無ければ 0）を引く。2. 結果が 0 より小さければ 0 にする（`GREATEST(…, 0)`）。丸めは無い | `:85` |

- **トランザクション**: 手順 3 の `TRUNCATE` は DDL なので、その前後で暗黙に確定する【事実】（`product-behavior.md` の「Oracle の SQL と PL/SQL」）。手順 7 の登録は `:97` の `COMMIT` で確定する。手順 4〜8 の間で止まると、表は空のまま確定している。
- **エラーのときの動き**: 3.1 と同じ 1 段の `WHEN OTHERS`（`:99-103`）。`ROLLBACK` → `FAIL_RUN` → `RAISE`。`START_RUN` が NULL を返したときに `INS_RUN_ID`（`NOT NULL`。`ddl/05_mrt.sql:242`）で止まる点も 3.1 と同じ（5. の #2）。主キー（`BASE_DATE, CUST_NO`）は `loan` のまとめのキーと同じなので、重なりで止まることは無い（`:70`、`ddl/05_mrt.sql:244`）。`LOAN_CNT`・`MAX_DELINQ_DAYS` は `NUMBER(5)` で、顧客 1 人の貸出が 99,999 件を超えるか延滞日数が 99,999 日を超えると桁あふれで止まる（`ddl/05_mrt.sql:235,239`。延滞日数のもとの列も `NUMBER(5)`。`ddl/04_dwh.sql:282`）。
- **再実行**: 手順 3 で全件を消してから入れ直すので、行は重ならない。表は当日分だけを持つので、前の日の値は残らない（`ddl/05_mrt.sql:246`）。

### 3.3 PRC_MRT_COLLECTION_LIST（単独）

- **目的**: 当日の延滞状況から督促対象を抽出し、督促段階と、引落口座・引落口座の当日残高を付ける。当日分だけ持つ（見出し `prc_mrt_collection_list.sql:8-11`）。
- **呼び出し元**: `CDWH_DAILY` → `JN_D09_MRT_DAILY` → `D09_030`（督促対象）→ `/cdwh/bin/run_plsql.sh` `PRC_MRT_COLLECTION_LIST` → `PRC_MRT_COLLECTION_LIST('D09_030')`（`jobnet/CDWH_DAILY.txt:486-488`、`shell/run_plsql.sh:49,55-56`）。
- **引数と戻り値**: 3.1 と同じ `p_job_id IN VARCHAR2` 1 つ（`:2-4`）。処理には使わない。
- **処理の流れ**:
  1. `START_RUN` で実行ID を受け取る（`:31`）。
  2. `GET_PROC_DATE` で処理日を得る（`:32`）。
  3. `PKG_CTL_COMMON.GET_PARAM`（パラメータ）で `CTL_PARAM`（パラメータ）の群 `COLLECTION` のキー `STAGE2_DAYS`・`STAGE3_DAYS`・`STAGE4_DAYS` を読み、それぞれ `TO_NUMBER` で数にする（`:35-37`）。行が無ければ `NO_DATA_FOUND` が上がる（`pkg_ctl_common.sql:24,105-110`）。数にできない値なら `TO_NUMBER` がエラーになる。値が NULL なら NULL のまま進む（`PARAM_VALUE` は NULL を許す。`ddl/02_ctl.sql:122`）。
  4. 返済実績を見る範囲の下限日を、`ADD_MONTHS(TRUNC(処理日, 'MM'), -12)`（処理月の月初日の 12 か月前の月初日）にする（`:40`）。処理月を含めて 13 か月分になる（コメント `:39`）。
  5. `EXECUTE IMMEDIATE 'TRUNCATE TABLE MRT_COLLECTION_LIST'` で表を空にする（`:45`）。文は定数。
  6. 入力件数として、`DWH_DELINQUENCY_DAILY` の `BASE_DATE = 処理日` の行数を数える（`:48-51`）。
  7. `WITH` 句の `last_pay`（`:72-90`）: `DWH_REPAY_RESULT`（返済実績）のうち、`PAY_DATE >= 手順 4 の下限日` で、`LOAN_NO` が当日の延滞状況にある行を、`LOAN_NO` ごとに `PAY_DATE` の降順、`TXN_SEQ` の降順で番号を振り、1 番の行の `PAY_ACC_NO` を取る。単位は貸出 1 件 1 行。
  8. `DWH_DELINQUENCY_DAILY` の `BASE_DATE = 処理日` の行（貸出 1 件 1 行）に、`last_pay` を `LOAN_NO` で外部結合し、さらに `DWH_DEPOSIT_BALANCE` を `BASE_DATE = 処理日` かつ `ACC_NO = last_pay の PAY_ACC_NO` で外部結合して、`MRT_COLLECTION_LIST` に登録する（`:56-116`）。延滞状況の行を条件で外す所は無く、全件が入る。並び順の指定は無い。項目は `40-dataflow.md` の 2.3。
  9. 登録件数を出力件数にする（`:118`）。確定する（`:120`）。`END_RUN` を呼ぶ（`:121`）。
- **業務の規則**:

  督促段階（`:98-103`）。上の行から順に当てはめ、最初に当たった値にする。

  | 条件 | 督促段階 |
  |---|---|
  | `DELINQ_DAYS >= v_stage4_days` | `'4'` |
  | `DELINQ_DAYS >= v_stage3_days` | `'3'` |
  | `DELINQ_DAYS >= v_stage2_days` | `'2'` |
  | 上のどれでもない | `'1'` |

  - 境界の日数はパラメータの値で決まる。初期値の SQL では `STAGE2_DAYS = 15`、`STAGE3_DAYS = 45`、`STAGE4_DAYS = 90`（`00_param.sql:24-26`）。本番の値は【不明】（初期値の SQL はジョブからは流れない。`01-inventory.md` の 9.）。初期値のとおりなら、延滞日数 1〜14 が `'1'`、15〜44 が `'2'`、45〜89 が `'3'`、90 以上が `'4'`。
  - どれかの値が NULL なら、その行の比べ方は真にならず、次の行へ進む（`'4'` が NULL なら 90 日以上でも `'3'` 以下になる）。3 つの大小の順を確かめる所は無い（5. の #8）。
  - 督促段階の意味は DDL のコメントで「1:電話 2:文書 3:訪問 4:本部移管」（`ddl/05_mrt.sql:284`）。
  - 未収額は、未収元金と未収利息を足す。丸めは無い（`:97`）。
  - 引落口座は、13 か月の範囲の返済実績のうち最新の 1 行の `PAY_ACC_NO`。最新の行の `PAY_ACC_NO` が NULL なら、それより前の行に口座があっても NULL になる（`:79-80,89`、`ddl/04_dwh.sql:249`。5. の #4）。範囲に返済実績が無い貸出も NULL。
  - 引落口座残高は、引落口座の当日の預金残高。引落口座が NULL のとき、当日の預金残高に口座が無いときは NULL（`:105,113-115`）。
- **トランザクション**: 手順 5 の `TRUNCATE` で、その前後に暗黙に確定する【事実】（`product-behavior.md`）。手順 3 のパラメータの読み込みは手順 5 より前なので、手順 3 で止まったときは前回の行（前の処理日の分）が残る。手順 6〜9 の間で止まると、表は空のまま確定している。登録は `:120` で確定する。
- **エラーのときの動き**: 3.1 と同じ 1 段の `WHEN OTHERS`（`:122-126`）。`GET_PARAM` の `NO_DATA_FOUND` と `TO_NUMBER` のエラーもここで受けて、`FAIL_RUN` → `RAISE` で異常終了になる。`INS_RUN_ID` の NULL で止まる点は 3.1 と同じ（`ddl/05_mrt.sql:272`。5. の #2）。主キー（`BASE_DATE, LOAN_NO`）は、延滞状況の主キーと同じで、`last_pay` は貸出 1 件 1 行（`rn = 1`）、預金残高は `BASE_DATE, ACC_NO` が主キーなので、結合で行は増えない（`ddl/05_mrt.sql:274`、`ddl/04_dwh.sql:292,418`）。
- **再実行**: 手順 5 で全件を消してから入れ直すので、行は重ならない。パラメータを直して流し直せば、その値で作り直される。

### 3.4 PRC_MRT_ANALYTICS_MASK（単独）

- **目的**: 分析担当向けに、顧客番号を仮名キーに置き換え、属性を丸めた顧客表 `MRT_CUSTOMER_MSK` を作り直す。氏名・住所・電話番号・顧客番号は持たない。仮名キーは `DWH_CUST_KEY_MAP`（顧客キー対応表）で払い出し、一度払い出したキーは変えない（見出し `prc_mrt_analytics_mask.sql:8-14`）。
- **呼び出し元**: `CDWH_DAILY` → `JN_D09_MRT_DAILY` → `D09_040`（分析用顧客）→ `/cdwh/bin/run_plsql.sh` `PRC_MRT_ANALYTICS_MASK` → `PRC_MRT_ANALYTICS_MASK('D09_040')`（`jobnet/CDWH_DAILY.txt:499-501`、`shell/run_plsql.sh:49,55-56`）。`D09_020` が正常に終わってから動く（`jobnet/CDWH_DAILY.txt:455`）。
- **引数と戻り値**: 3.1 と同じ `p_job_id IN VARCHAR2` 1 つ（`:2-4`）。処理には使わない。
- **処理の流れ**:
  1. `START_RUN` で実行ID を受け取る（`:32`）。
  2. `GET_PROC_DATE` で処理日を得る（`:33`）。
  3. `EXECUTE IMMEDIATE 'TRUNCATE TABLE MRT_CUSTOMER_MSK'` で表を空にする（`:39`）。コメントは「TRUNCATE は暗黙のコミットを伴うため、更新の前に行う」（`:37`）。
  4. 入力件数として、`DWH_CUSTOMER`（顧客（履歴））の `CURRENT_FLG = '1'` の行数を数える（`:42-45`）。
  5. `DWH_CUSTOMER` の `CURRENT_FLG = '1'` の行のうち、`DWH_CUST_KEY_MAP` に同じ `CUST_NO` が無いものについて、`DWH_CUST_KEY_MAP` に顧客番号・仮名キー（`RAWTOHEX(SYS_GUID())`）・払出日（処理日）を登録する（`:50-64`）。項目は `40-dataflow.md` の 2.4。
  6. 払い出した件数を `v_key_cnt` に入れる（`:66`）。
  7. `DWH_OBLIGOR_RATING`（債務者区分（月次））の `BASE_MONTH` の最大を、債務者区分の最新月とする（`:69-71`）。条件は無く、表の全部の行から最大を取る。行が無ければ NULL。
  8. `DWH_CUSTOMER` の `CURRENT_FLG = '1'` の行に、`DWH_CUST_KEY_MAP` を `CUST_NO` で内部結合し、`DWH_CUSTOMER_CONTACT`（顧客連絡先）を `CUST_NO` かつ `ADDR_SEQ = 1`（主たる住所）で、`MRT_CUSTOMER_EXPOSURE` を `BASE_DATE = 処理日` かつ `CUST_NO` で、`DWH_OBLIGOR_RATING` を `BASE_MONTH = 手順 7 の月` かつ `CUST_NO` で、それぞれ外部結合して、`MRT_CUSTOMER_MSK` に登録する（`:77-122`）。並び順の指定は無い。項目は `40-dataflow.md` の 2.5。
  9. 登録件数を `v_out_cnt` に入れる（`:124`）。確定する（`:126`）。`END_RUN` に、入力件数と、払い出した件数と登録件数を足した数を渡す（`:127`）。
- **業務の規則**:

  | 規則 | 中身 | 根拠 |
  |---|---|---|
  | 対象の顧客 | `DWH_CUSTOMER` の現在の行（`CURRENT_FLG = '1'`）全部。貸出や預金の有無は問わない | `:59,122` |
  | 仮名キーの払い出し | 対応表に無い顧客だけに、`SYS_GUID()` を 16 進の文字（32 文字）にした値を払い出す。払い出し済みの顧客のキーは変えない。対応表の行を消す所は無いので、現在の行でなくなった顧客の行も残る | `:55-64`、`ddl/04_dwh.sql:572-579` |
  | 年齢帯 | 個人法人区分が `'1'` でなく、生年月日・設立日が NULL でないときだけ求める。それ以外は NULL。手順は 1. `MONTHS_BETWEEN(処理日, BIRTH_DATE)` で月数を求める。2. 120 で割る。3. `TRUNC` で小数を切り捨てる。4. 10 を掛ける。5. `TO_CHAR` で書式を指定せずに文字にする（例: 月数 455 → 3.79… → 3 → 30 → `'30'`） | `:95-98`（コメント `:75`、更新履歴 `:20`） |
  | 法人と個人の見分け | 定数 `c_kbn_corp = '1'` と等しくなければ個人として扱う。`'1'` 以外のコードの中身は入力に無い【不明】 | `:23,96` |
  | 都道府県 | 主たる住所（`ADDR_SEQ = 1`）の都道府県コード。主たる住所の行が無ければ NULL | `:100,113-115`（コメント `:75`） |
  | 貸出残高・預金残高 | 当日の顧客別与信残高の元金残高・預金残高。顧客別与信残高に行が無ければ 0。顧客別与信残高は貸出のある顧客だけを持つ（3.2）ので、貸出の無い顧客は預金があっても預金残高 0 になる（5. の #1） | `:103-104,116-118`、`prc_mrt_customer_exposure.sql:42,91-93` |
  | 債務者区分 | 手順 7 の最新月の債務者区分（補正後）。その月に行が無い顧客は NULL | `:105,119-121` |

- **トランザクション**: 手順 3 の `TRUNCATE` で、その前後に暗黙に確定する【事実】（`product-behavior.md`）。手順 5 の仮名キーの登録と手順 8 の登録は、`:126` の `COMMIT` でいっしょに確定する。手順 4〜9 の間で止まると、`:130` の `ROLLBACK` で仮名キーの登録も取り消され、`MRT_CUSTOMER_MSK` は空のまま確定している。
- **エラーのときの動き**: 3.1 と同じ 1 段の `WHEN OTHERS`（`:128-132`）。`ROLLBACK` → `FAIL_RUN` → `RAISE`。`START_RUN` が NULL を返したときは、手順 5 は通り（`DWH_CUST_KEY_MAP` に実行ID の列は無い。`ddl/04_dwh.sql:572-577`）、手順 8 の `INS_RUN_ID`（`NOT NULL`。`ddl/05_mrt.sql:305`）で止まって、手順 5 も取り消される（5. の #2）。`DWH_CUSTOMER` の主キーは `CUST_NO, EFF_FROM` で、同じ顧客番号の現在の行が 2 行以上あることを止める制約は無い（`ddl/04_dwh.sql:29`）。2 行以上あると、手順 5 で同じ顧客番号を 2 回登録して `DWH_CUST_KEY_MAP` の主キー（`CUST_NO`）の重なりで止まる（`ddl/04_dwh.sql:576`）。払い出し済みの顧客なら、手順 8 で同じ仮名キーの行が 2 行になり、`MRT_CUSTOMER_MSK` の主キー（`CUST_KEY`）の重なりで止まる（`ddl/05_mrt.sql:307`。5. の #11）。`SELECT MAX(...) INTO`（`:69-71`）は行が無くても 1 行を返すので、`NO_DATA_FOUND` は起きない。
- **再実行**: 手順 3 で全件を消してから入れ直すので、`MRT_CUSTOMER_MSK` の行は重ならない。`DWH_CUST_KEY_MAP` は対応表に無い顧客にだけ払い出すので、流し直しても払い出し済みのキーは変わらず、行も重ならない。

## 4. 確認した点

| 項目 | 結果 |
|---|---|
| トランザクション | 4 本とも、登録の後に 1 回だけ `COMMIT`（`prc_mrt_delinq_summary_d.sql:82`、`prc_mrt_customer_exposure.sql:97`、`prc_mrt_collection_list.sql:120`、`prc_mrt_analytics_mask.sql:126`）。ループの中の確定、`SAVEPOINT` は無い。その前に DDL（`TRUNCATE PARTITION`・`TRUNCATE TABLE`）で暗黙に確定する（3.1〜3.4 の「トランザクション」）。この 4 本に `PRAGMA AUTONOMOUS_TRANSACTION` は無い。呼ぶ `PKG_CTL_COMMON` の 4 本は自律トランザクション（`pkg_ctl_common.sql:120,151,173,205`）。確定を呼び出し元に任せている所は無い。正常に戻った後のシェルの `EXIT 0` も確定するが、確定する変更は残っていない（`shell/run_plsql.sh:73`、`product-behavior.md` の「SQL*Plus」） |
| 例外 | 4 本とも 1 段の `WHEN OTHERS` → `ROLLBACK` → `FAIL_RUN` → `RAISE` で、握りつぶす所は無い。明示カーソル、`RAISE_APPLICATION_ERROR` は無い。例外部の無い `SELECT INTO` は `COUNT(*)` 4 か所と `MAX` 1 か所（`prc_mrt_analytics_mask.sql:69-71`）で、どれも行が無くても 1 行を返す。`GET_PARAM` は行が無いと `NO_DATA_FOUND` を上げる（`prc_mrt_collection_list.sql:35-37`）。呼ぶ `START_RUN` は失敗を握りつぶして NULL を返す（`pkg_ctl_common.sql:136-140`。5. の #2） |
| 状態 | パッケージ変数は無い。呼ぶ `PKG_CTL_COMMON` のパッケージ変数 `g_run_id`・`g_program_id` は `START_RUN` が入れ、`LOG_ERROR` が使う（`pkg_ctl_common.sql:61-62,123-124,134,214-216`）。ジョブごとに別の `sqlplus` のセッションなので、ほかのジョブの値は混ざらない【推測】（`run_plsql.sh` がジョブごとに `sqlplus` を起動するため。`shell/run_plsql.sh:63`） |
| 再帰 | 無し |
| 動的 SQL | `EXECUTE IMMEDIATE` の定数の文が 3 か所（`TRUNCATE TABLE MRT_CUSTOMER_EXPOSURE` `prc_mrt_customer_exposure.sql:32`、`TRUNCATE TABLE MRT_COLLECTION_LIST` `prc_mrt_collection_list.sql:45`、`TRUNCATE TABLE MRT_CUSTOMER_MSK` `prc_mrt_analytics_mask.sql:39`）。ほかに、`PKG_PARTITION_UTIL` が表名の定数 `MRT_DELINQ_SUMMARY_D` と処理日で組み立てる `LOCK TABLE ... PARTITION FOR` と `ALTER TABLE ... TRUNCATE PARTITION FOR`（`prc_mrt_delinq_summary_d.sql:19,32-33`、`pkg_partition_util.sql:80-81,92-93`）。棚卸しの動的 SQL の表（`01-inventory.md` の 5.）の #3〜#5 と合う |
| 暗黙の動作 | 数値と文字の比べ方: 貸出契約の `CUST_NO`（`NUMBER(10)`）は `TO_CHAR` で明示して文字にし、`LPAD` で 10 桁にしてから、文字の `CUST_NO` と比べる（`prc_mrt_customer_exposure.sql:59,93`、`prc_mrt_analytics_mask.sql:118`）。暗黙の型変換は無い。比べる相手（`DWH_DEPOSIT_BALANCE.CUST_NO`・`DWH_CUSTOMER.CUST_NO`）が先頭ゼロつきの 10 桁で入っていれば合う。引き継ぎ資料に「顧客番号は 10 桁の文字列（先頭ゼロあり）」とある（引き継ぎ資料による。`docs/README.md:46`）が、ソースでは確かめられない（5. の #9・#12）。`TO_CHAR` を書式なしで数値に使う所は年齢帯（`prc_mrt_analytics_mask.sql:97`）で、整数なので NLS の設定に左右されないと考えられる【推測】。`SYSTIMESTAMP`（時間帯つき）を `TIMESTAMP` の列に入れる所は 4 本とも（`UPD_TS`）。NULL の扱い: 元金残高・預金残高・延滞日数・貸出残高に `NVL(…, 0)` がある（`prc_mrt_delinq_summary_d.sql:66`、`prc_mrt_customer_exposure.sql:62,84,85`、`prc_mrt_analytics_mask.sql:103-104`）。督促段階のパラメータが NULL のときの比べ方は 3.3。日付: すべて `CTL_PROC_DATE` の処理日を使い、`SYSDATE` は使わない。`SYSTIMESTAMP` は監査列 `UPD_TS` だけ。処理日に時刻が入っているかは【不明】（入っていれば `BASE_DATE = 処理日` の比べ方は時刻まで一致した行だけになる） |
| 計算 | 丸めは無い（`ROUND`・`TRUNC`・`CEIL`・`FLOOR` の数値の丸めは年齢帯の `TRUNC` だけ。`prc_mrt_analytics_mask.sql:97`）。日付の `TRUNC(…, 'MM')` は月初日にする（`prc_mrt_collection_list.sql:40`）。桁: 件数の `LOAN_CNT` は延滞集計日次が `NUMBER(9)`、顧客別与信残高が `NUMBER(5)`（`ddl/05_mrt.sql:13,235`）。金額は入れる側・もとの側とも `NUMBER(15)` で、合計が 15 桁を超えると桁あふれで止まる。年齢帯は `VARCHAR2(3)`（`ddl/05_mrt.sql:295`）で、`TO_CHAR` の結果は 100 歳台までで 3 文字に収まる |
| 問い合わせの書き方 | 階層の問い合わせ、`UNION` は無い。`WITH` 句は顧客別与信残高に 2 つ（`loan`: 当日の貸出残高を入口に顧客 1 人 1 行、`deposit`: 当日の預金残高を入口に顧客 1 人 1 行。`prc_mrt_customer_exposure.sql:57-79`）、督促対象に 1 つ（`last_pay`: 13 か月の返済実績を入口に貸出 1 件 1 行。`prc_mrt_collection_list.sql:72-90`）。分析関数は `ROW_NUMBER()`（`prc_mrt_collection_list.sql:79-80`）。`TXN_SEQ` は `VARCHAR2(10)`（`ddl/04_dwh.sql:245`）なので、降順は文字の順になる（5. の #10）。動かない処理（定数だけで成り立たない条件、コメントにされた文）は無い |
| 性能と排他 | カーソルループ、`BULK COLLECT`・`FORALL` は無く、4 本とも 1 文の `INSERT ... SELECT`。`ENSURE_PARTITION` が `LOCK TABLE ... IN SHARE MODE` を取る（`pkg_partition_util.sql:80-81`）。`SELECT ... FOR UPDATE`、`NOWAIT` は無い。`DWH_CUSTOMER` の現在の行、`DWH_OBLIGOR_RATING`（`MAX` は全パーティション）を毎回全部読む（`prc_mrt_analytics_mask.sql:42-45,58-59,69-71,110,122`） |
| 権限と外とのやり取り | `AUTHID` の指定は無い（指定なし）。DB リンク、`UTL_FILE`、`UTL_HTTP`、`DBMS_SCHEDULER`、メールは、この 4 本には無い（呼ぶ `LOG_ERROR` が `UTL_FILE` でログファイルに追記する。`pkg_ctl_common.sql:241`）。トリガー、シノニムは入力に無い（棚卸しの 4.）。一時テーブルは使わない（読み書きする表はどれも `CREATE TABLE` の通常の表。`ddl/04_dwh.sql`、`ddl/05_mrt.sql`）。実行権限は `CDWH_BATCH` に付与（`99_grant_exec.sql:40,48-50`）。`MRT_DELINQ_SUMMARY_D` と `MRT_CUSTOMER_MSK` は分析ロールに `SELECT` を付与（`ddl/08_grant.sql:18,25`）。同じ分析ロールに `SELECT ANY TABLE` も付与されている（`ddl/08_grant.sql:28`。5. の #7） |
| 起動シェル | `run_plsql.sh` が `sqlplus -s -L` で `WHENEVER SQLERROR EXIT 8 ROLLBACK` を置いて `BEGIN <プロシージャ>('<JOB_ID>'); END;` を流し、正常なら `EXIT 0`（`shell/run_plsql.sh:63-74`）。終了コードは 0 正常、8 異常、接続エラーの文言がログにあれば 12（`shell/run_plsql.sh:78-91`）。接続はシェルの変数 `CONNECT_STR` の平文の接続文字列で行う（`shell/run_plsql.sh:24,63`。値は写さない） |
| ジョブ（JP1） | `D09_010`〜`D09_040` は `jd=cod; wth=0; tho=4;` で、0 が正常、1〜4 が警告、5 以上が異常（`jobnet/CDWH_DAILY.txt:465-467,478-480,491-493,504-506`、`jp1-unit-definition.md` の「終了コードの判定」）。シェルの 8・12 は異常になる。`ar=` は `D09_020 → D09_040` の 1 本だけで、`D09_010`・`D09_020`・`D09_030` は同時に動く可能性がある（`jobnet/CDWH_DAILY.txt:455`、`jp1-unit-definition.md` の「ジョブネットのパラメーター」）。`D09_020` が異常終了すると `D09_040` は実行されない【事実】（`jp1-unit-definition.md` の「終わり方と、後続・リカバリー・リトライ」）。`etm=120` は参考資料に無く【不明】（引き継ぎ資料は「実行打ち切り時間」。`docs/README.md:133`）。`abr=` の指定は無いので自動リトライはしない【事実】（省略時は `n`。`jp1-unit-definition.md`）。`JN_D09_MRT_DAILY` の後に `R_JN_D09_MRT_DAILY`（異常通知）が `ar=` でつながり、`notify.sh`（異常通知）を呼ぶ（`jobnet/CDWH_DAILY.txt:54,728-735`）。`ty=rj` は参考資料に無く【不明】（引き継ぎ資料は「リカバリー UNIX ジョブ」。`docs/README.md:118`）。後続は `JN_D10_RPT_DAILY`（日次帳票・送信）（`jobnet/CDWH_DAILY.txt:44`） |

`docs/README.md` の行番号は、この文書の作成時に読んだ行で書いた。

## 5. 人の判断が要る所

| # | 種類 | 内容 | 根拠 | 確かめる相手・資料 |
|---:|---|---|---|---|
| 1 | 不具合の可能性 | `MRT_CUSTOMER_MSK.DEPOSIT_BAL`（預金残高（円））は `MRT_CUSTOMER_EXPOSURE` から取るが、`MRT_CUSTOMER_EXPOSURE` は貸出のある顧客だけを持つ。貸出が無く預金だけある顧客は、`NVL` で預金残高 0 になる。エラーにはならず、分析用顧客の預金残高の合計は、当日の預金残高の合計より小さくなる。同じ顧客の `LOAN_BAL` が 0 なのは、貸出が無いので値として合う | `prc_mrt_analytics_mask.sql:104,116-118`、`prc_mrt_customer_exposure.sql:42,63-69,91-93`、`ddl/05_mrt.sql:318` | 分析担当の利用部門、情報系 DWH の主管部署 |
| 2 | 不具合の可能性 | `PKG_CTL_COMMON.START_RUN` は失敗すると NULL を返し、4 本ともそのまま進む。登録する行が 1 行でもあれば、`INS_RUN_ID`（`NOT NULL`）に NULL を入れて ORA-01400 で異常終了する（もとの失敗の理由は `DBMS_OUTPUT` に出るだけ）。`FAIL_RUN(NULL, …)` は実行管理を 0 行更新するので、実行管理に記録は残らない。登録する行が 0 行なら正常に終わり、実行管理に記録が無いまま後続へ進む。延滞集計（日次）・顧客別与信残高・督促対象は、止まった時点で表やパーティションが空になっている（#6） | `prc_mrt_delinq_summary_d.sql:26,69,86-88`、`prc_mrt_customer_exposure.sql:26,89`、`prc_mrt_collection_list.sql:31,108`、`prc_mrt_analytics_mask.sql:32,108`、`pkg_ctl_common.sql:136-140,176-180`、`ddl/05_mrt.sql:19,242,272,305` | 情報系 DWH の開発・保守担当 |
| 3 | 業務の意図 | 督促対象は、当日の延滞状況の全件を入れる。延滞日数の下限などで外す条件は無く、`STAGE2_DAYS` 未満の延滞（初期値なら 1〜14 日）も督促段階 `'1'`（電話）で入る。見出しの「督促対象を抽出」が全件を指すのかは、ソースからは決められない | `prc_mrt_collection_list.sql:10,98-103,110-116`、`ddl/05_mrt.sql:284` | 融資管理・督促の主管部署 |
| 4 | 業務の意図 | 引落口座は、13 か月の範囲の返済実績のうち最新の 1 行の `PAY_ACC_NO` を取る。最新の行の `PAY_ACC_NO` が NULL（列は NULL を許す）なら、それより前の行に口座があっても引落口座・引落口座残高は NULL になる。13 か月より前にしか返済実績が無い貸出も NULL | `prc_mrt_collection_list.sql:40,74-89,104-105`、`ddl/04_dwh.sql:249` | 融資管理・督促の主管部署 |
| 5 | 業務の意図 | `PRC_MRT_ANALYTICS_MASK` は `END_RUN` の出力件数に、`DWH_CUST_KEY_MAP` に払い出した件数と `MRT_CUSTOMER_MSK` に登録した件数を足した数を渡す。実行管理の出力件数は、`MRT_CUSTOMER_MSK` の件数とは一致しない（新しい顧客がいた日は多くなる）。入力件数は現在の顧客数で、`MRT_CUSTOMER_MSK` の件数とは、対応表に無かった顧客がいないときに一致する | `prc_mrt_analytics_mask.sql:66,124,127` | 運用担当（実行管理の件数を何と照らしているか） |
| 6 | 業務の意図 | 4 本とも、前回分を DDL（`TRUNCATE`）で消してから登録するので、消した後で止まると、表（延滞集計日次は当日パーティション）は空のまま確定する。`ROLLBACK` では戻らない。督促対象だけは、パラメータを読む所（`TRUNCATE` より前）で止まれば前回の行が残る。`JN_D09_MRT_DAILY` が異常で止まると `JN_D10_RPT_DAILY` は動かないので、空の表がその日の帳票に使われることは無い。一方、分析ロールが読む `MRT_DELINQ_SUMMARY_D`・`MRT_CUSTOMER_MSK` は、再実行までは空のまま見える。分析用顧客のコメントは、暗黙の確定を承知している（`:37`） | `prc_mrt_delinq_summary_d.sql:33,86`、`prc_mrt_customer_exposure.sql:32,101`、`prc_mrt_collection_list.sql:35-37,45,124`、`prc_mrt_analytics_mask.sql:37-39,130`、`ddl/08_grant.sql:18,25`、`product-behavior.md` の「Oracle の SQL と PL/SQL」 | 分析担当の利用部門、運用担当 |
| 7 | 業務の意図 | `MRT_CUSTOMER_MSK` は顧客番号を持たない作りだが、同じ分析ロールに `SELECT ANY TABLE` が付与されており、権限の上では `DWH_CUST_KEY_MAP`（顧客番号と仮名キーの対応）と `DWH_CUSTOMER` も読める。仮名キーから顧客番号に戻せる状態が意図どおりか | `prc_mrt_analytics_mask.sql:10-14`、`ddl/08_grant.sql:25,28`、`ddl/04_dwh.sql:572-579` | DBA、情報セキュリティの担当 |
| 8 | 不明 | 督促段階の境界日数は `CTL_PARAM` の値で決まる。初期値の SQL では 15・45・90 だが、本番の値は入力に無い。値が NULL なら、その段階に当たる行は無くなり 1 つ下の段階になる（`STAGE4_DAYS` が NULL なら `'4'` は出ない）。3 つの大小の順を確かめる所は無い。行が無い、数にできない値のときは異常終了し、前回の督促対象が残る | `prc_mrt_collection_list.sql:35-37,98-103`、`pkg_ctl_common.sql:105-110`、`ddl/02_ctl.sql:122`、`00_param.sql:24-26` | 運用担当（本番の `CTL_PARAM`） |
| 9 | 不明 | 顧客別与信残高の預金残高は、`LPAD(TO_CHAR(DWH_LOAN_CONTRACT.CUST_NO), 10, '0')` と `DWH_DEPOSIT_BALANCE.CUST_NO` を文字で比べて結び付ける。預金の側の顧客番号が先頭ゼロつきの 10 桁でなければ結び付かず、エラーにはならずに預金残高 0、預貸相殺後残高は元金残高と同じになる。引き継ぎ資料は 10 桁の先頭ゼロありとしている（引き継ぎ資料による） | `prc_mrt_customer_exposure.sql:59,74,84-85,93`、`ddl/04_dwh.sql:116,411`、`docs/README.md:46` | 勘定系の連携ファイルの仕様、預金残高を作る `PRC_DWH_DEPOSIT_BALANCE` の設計書 |
| 10 | 不明 | 引落口座を選ぶ並び順の `TXN_SEQ`（取引通番）は `VARCHAR2(10)` で、降順は文字の順になる。同じ入金日に複数の行があり、取引通番の桁がそろっていない（`'9'` と `'10'` など）と、数の順で最新の行と違う行を選ぶ。入金日も取引通番も同じ行が 2 行以上あると、どちらを選ぶかは決まらない（返済実績に主キーは無い） | `prc_mrt_collection_list.sql:79-80`、`ddl/04_dwh.sql:241-257` | 融資システムの連携ファイルの仕様（取引通番の形） |
| 11 | 不明 | 分析用顧客は、`DWH_CUSTOMER` で同じ顧客番号の現在の行（`CURRENT_FLG = '1'`）が 1 行だけであることを前提にしている。2 行以上あると、`DWH_CUST_KEY_MAP` か `MRT_CUSTOMER_MSK` の主キーの重なりで異常終了する。表の制約は、同じ顧客番号の現在の行が 2 行あることを止めない | `prc_mrt_analytics_mask.sql:55-64,110-112,122`、`ddl/04_dwh.sql:29,576`、`ddl/05_mrt.sql:307` | 顧客の統合（`PKG_DWH_CUSTOMER`）の設計書 |
| 12 | 不明 | 分析用顧客の預金残高・貸出残高は、`MRT_CUSTOMER_EXPOSURE.CUST_NO`（左ゼロ埋め 10 桁）と `DWH_CUSTOMER.CUST_NO` を文字で比べて結び付ける。顧客の側が先頭ゼロつきの 10 桁でなければ結び付かず、エラーにはならずに 0 になる（#9 と同じ前提） | `prc_mrt_analytics_mask.sql:103-104,116-118`、`prc_mrt_customer_exposure.sql:59`、`ddl/04_dwh.sql:9`、`docs/README.md:46` | 顧客管理の連携ファイルの仕様 |
| 13 | 不明 | 債務者区分の最新月は、`DWH_OBLIGOR_RATING` の全部の行の `BASE_MONTH` の最大で、処理日との前後は見ない。債務者区分は月次の `CDWH_MONTH_RPT`（月次 当局向け報告・経営月報。第 3 運用日 18:00 開始）の `JN_M02_RATING`（債務者区分・引当基礎）が作り、日次の `D09_040` はそれを待たない。その日に `D09_040` が動いた時点で新しい月の行が確定しているかどうかで、前月と当月のどちらの区分が入るかが変わる | `prc_mrt_analytics_mask.sql:69-71,119-121`、`01-inventory.md` の 2.3、`jobnet/CDWH_DAILY.txt:455` | JP1 の運用担当（第 3 運用日の実際の流れる時刻） |
| 14 | 不明 | 年齢帯を求めない法人の判定は、個人法人区分が `'1'` かどうかだけで、`'1'` 以外はすべて個人として扱う。`DWH_CUSTOMER.CUST_KBN` のコード値の定義は入力に無い（似た区分の `MST_PRODUCT.CORP_INDIV_KBN` は「1:法人 2:個人」。`ddl/01_mst.sql:45`） | `prc_mrt_analytics_mask.sql:23,95-98`、`ddl/04_dwh.sql:38` | 顧客管理のコード定義 |
| 15 | 不明 | `R_JN_D09_MRT_DAILY` の `ty=rj` と、`D09_010`〜`D09_040` の `etm=120` は、JP1 の参考資料に無い。引き継ぎ資料はリカバリー UNIX ジョブ、実行打ち切り時間（分）としている（引き継ぎ資料による）。打ち切られたときの終了コードと判定、通知が動く条件は入力からは決められない | `jobnet/CDWH_DAILY.txt:463,476,489,502,728-735`、`docs/README.md:118,133` | JP1 の運用担当、JP1/AJS3 の説明書 |

種類ごとの件数: 不具合の可能性 2、業務の意図 5、不明 8（計 15）。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 8「日次の集計（MRT）」） |
