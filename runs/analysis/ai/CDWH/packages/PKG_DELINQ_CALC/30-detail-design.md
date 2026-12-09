# PKG_DELINQ_CALC 詳細設計書

> 対象: `PKG_DELINQ_CALC`、`PRC_DELINQ_HISTORY`。`plsql/pkg_delinq_calc.sql`（157 行。仕様部 `:2-22`、本体 `:25-156`）、`plsql/prc_delinq_history.sql`（122 行。単独のプロシージャ `:2-121`）。根拠は「ファイル名:行番号」（`plsql/` は省いて書く）。
> 表記: 【事実】/【推測】/【不明】/【データ】。
> 関連: 概要は `10-overview.md`、機能の単位の説明は `20-basic-design.md`、項目の移送と編集は `40-dataflow.md`。

## 1. サブプログラムの一覧

| 名前 | 公開 / 非公開 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `PREPARE_PARTITION`（当日パーティションの準備） | 非公開 | `PROCEDURE` | `DWH_DELINQUENCY_DAILY`（延滞状況日次）の処理日のパーティションを確保して空にする | `RUN` | `pkg_delinq_calc.sql:34-39` |
| `CALC_DELINQUENCY`（延滞状況の作成） | 非公開 | `PROCEDURE` | 約定日を過ぎた未収の回を貸出ごとにまとめ、延滞日数・延滞月数・延滞区分などを求めて `DWH_DELINQUENCY_DAILY` に登録する | `RUN` | `pkg_delinq_calc.sql:45-119` |
| `RUN`（入口） | 公開 | `PROCEDURE` | 実行の記録を始め、上の 2 本を順に呼んで確定し、件数を記録する | ジョブ `D08_010`（延滞日数・区分）→ `run_plsql.sh` | `pkg_delinq_calc.sql:20`（仕様部）、`:124-154`（本体） |
| `PRC_DELINQ_HISTORY`（延滞履歴更新） | 単独 | `PROCEDURE` | 当日の延滞状況から、延滞の発生・継続・解消を `DWH_DELINQ_HISTORY`（延滞履歴）に反映する | ジョブ `D08_020`（延滞履歴）→ `run_plsql.sh` | `prc_delinq_history.sql:2-121` |

本数: 公開 1、非公開 2、単独 1、計 4。

## 2. パッケージの状態

| 変数・定数 | 型と初期値 | 意味 | 設定する所 | 読む所 |
|---|---|---|---|---|
| `c_program_id`（プログラムID【推測】） | `CONSTANT VARCHAR2(30) := 'PKG_DELINQ_CALC'` | 実行の記録に渡すプログラムの名前 | `pkg_delinq_calc.sql:28` | `RUN` `:131` |
| `c_table_name`（対象テーブル名【推測】） | `CONSTANT VARCHAR2(30) := 'DWH_DELINQUENCY_DAILY'` | パーティションを操作する表の名前 | `pkg_delinq_calc.sql:29` | `PREPARE_PARTITION` `:37-38` |

- パッケージ変数（定数でないもの）: 無し【事実】（本体の宣言部は `:28-29` の定数 2 つだけ）。セッションの中で持ち越す状態は無い。
- 型、カーソル: 無し。
- 初期化部: 無し（本体は `:156` の `END PKG_DELINQ_CALC;` で終わり、`BEGIN` の初期化部が無い）。
- `PRC_DELINQ_HISTORY` はパッケージではないので、パッケージの状態は持たない。局所の定数 `c_program_id`（`'PRC_DELINQ_HISTORY'`、`prc_delinq_history.sql:19`）と局所の変数 5 つ（`:21-25`）は 3.4 に書く。

## 3. サブプログラムの詳細

### 3.1 PREPARE_PARTITION（非公開）

- **目的**: `DWH_DELINQUENCY_DAILY`（延滞状況日次）の処理日のパーティションを確保し、中身を空にする。同じ処理日でもう一度流したときに、前回の行を残さないためと考えられる【推測】（コメントは「確保して空にする」。`pkg_delinq_calc.sql:32`）。
- **呼び出し元**: `RUN`（`pkg_delinq_calc.sql:135`）。引数に処理日 `v_proc_date` が渡る。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_proc_date`（処理日【推測】） | `DATE` | IN | 対象のパーティションを決める日付 | このサブプログラムでは検査しない。値の扱いは呼び出し先の `PKG_PARTITION_UTIL` による（この組の範囲外） |

- **処理の流れ**:
  1. `PKG_PARTITION_UTIL.ENSURE_PARTITION`（パーティションの確保）に、表名 `c_table_name`（`'DWH_DELINQUENCY_DAILY'`）と `p_proc_date` を渡す（`pkg_delinq_calc.sql:37`）。呼び出し先は `LOCK TABLE DWH_DELINQUENCY_DAILY PARTITION FOR (DATE '<処理日>') IN SHARE MODE` を動的 SQL で流す【事実】（`pkg_partition_util.sql:80-81`。中の動きは呼び出し先の設計書に書く）。
  2. `PKG_PARTITION_UTIL.TRUNCATE_FOR`（パーティションの切り捨て）に、同じ表名と日付を渡す（`pkg_delinq_calc.sql:38`）。呼び出し先は `ALTER TABLE DWH_DELINQUENCY_DAILY TRUNCATE PARTITION FOR (DATE '<処理日>') UPDATE INDEXES` を流す。パーティションが無いエラー（ORA-02149）だけは呼び出し先が捕まえて記録し、先へ進む【事実】（`pkg_partition_util.sql:92-97`）。
- **業務の規則**: 無し（表名は定数。日付は引数のまま渡す）。
- **トランザクション**: 2 の `TRUNCATE` は DDL なので、実行の前に暗黙に確定し、エラー無く終われば後にも確定する【事実】（`product-behavior.md` の「Oracle の SQL と PL/SQL」）。このサブプログラムが終わった時点で、処理日のパーティションは空の状態で確定している。後の `ROLLBACK`（`pkg_delinq_calc.sql:151`）では戻らない。
- **エラーのときの動き**: 例外部は無い。呼び出し先で捕まえられなかった例外は、そのまま `RUN` の例外部（`pkg_delinq_calc.sql:149-153`）へ出る。
- **再実行**: 同じ日付でもう一度呼ぶと、また空にする。何度呼んでも同じ結果になる。

### 3.2 CALC_DELINQUENCY（非公開）

- **目的**: 返済予定のうち約定日を過ぎて未収が残る回を貸出ごとにまとめ、実行中の契約と延滞区分マスタに結び付けて、処理日の延滞状況を 1 貸出 1 行で `DWH_DELINQUENCY_DAILY`（延滞状況日次）に登録する（コメント `pkg_delinq_calc.sql:41-44`）。
- **呼び出し元**: `RUN`（`pkg_delinq_calc.sql:145`）。`v_proc_date`、`v_run_id` を渡し、`v_out_cnt` で件数を受け取る。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_proc_date`（処理日【推測】） | `DATE` | IN | 延滞を判定する基準の日 | 検査しない。NULL なら `s.DUE_DATE < NULL` がどの行でも真にならず、0 件の登録で正常に戻る【事実】（`:77`）。時刻を含むときの動きは 5 の #14 |
  | `p_run_id`（実行ID【推測】） | `NUMBER` | IN | 登録する行の `INS_RUN_ID` | 検査しない。NULL のとき、登録する行が 1 行でもあれば、`INS_RUN_ID` が `NOT NULL`（`ddl/04_dwh.sql:290`）なのでエラーになる【事実】（5 の #13） |
  | `p_out_cnt`（出力件数【推測】） | `NUMBER` | OUT | 登録した行の数 | `SQL%ROWCOUNT` を入れる（`:118`） |

- **処理の流れ**: 1 つの `INSERT ... SELECT` 文（`pkg_delinq_calc.sql:52-116`）で行う。`WITH` 句が 2 つある。
  1. `WITH` 句 `unpaid`（`:70-80`）: `DWH_REPAY_SCHEDULE`（返済予定）を入口に、`DUE_DATE`（約定日）が `p_proc_date` より前（`<`）で、かつ `UNPAID_AMT`（未収額（円））が 0 より大きい回を選ぶ（`:77-78`）。`LOAN_NO`（貸出番号）でまとめ、1 貸出 1 行にする（`:79`）。行ごとに次を求める。
     - `oldest_due` = `DUE_DATE` の最小（`:73`）
     - `unpaid_prin` = 回ごとの「`SCHED_PRINCIPAL`（約定元金（円））− `NVL(PAID_PRINCIPAL, 0)`（入金済元金（円）。NULL は 0）」の合計（`:74`）
     - `unpaid_int` = 回ごとの「`SCHED_INTEREST`（約定利息（円））− `NVL(PAID_INTEREST, 0)`（入金済利息（円）。NULL は 0）」の合計（`:75`）
  2. `WITH` 句 `calc`（`:81-96`）: `unpaid` を入口に、`DWH_LOAN_CONTRACT`（貸出契約）と `LOAN_NO` で内部結合し、`STATUS_CD`（契約状態）が `'10'`（実行中。`ddl/04_dwh.sql:150`）の契約だけを残す（`:93-95`）。契約が無い貸出、実行中でない貸出は、ここで落ちる。1 貸出 1 行のまま（`LOAN_NO` は契約の主キー。`ddl/04_dwh.sql:132`）。行ごとに次を求める。
     - `delinq_days_calc` = `p_proc_date − oldest_due`（`:90`）
     - `delinq_months_calc` = `TRUNC((p_proc_date − oldest_due) / 30)`（`:91`）
     - 契約の `CUST_NO`（顧客番号）、`BRANCH_CD`（取扱店番）、`PRODUCT_CD`（融資商品コード）を持ってくる（`:84-86`）
  3. 本体の `SELECT`（`:97-116`）: `calc` を `MST_DELINQ_CLASS`（延滞区分マスタ）と内部結合し、`delinq_months_calc` が `FROM_MONTHS`（延滞月数（以上））以上で、かつ `TO_MONTHS`（延滞月数（未満。NULL は上限なし））が NULL か `TO_MONTHS` より小さい区分を結び付ける（`:114-116`）。当たる区分が無い貸出は落ち、2 つ以上当たる貸出は区分の数だけ行が増える。
  4. 3 の行を `DWH_DELINQUENCY_DAILY` に登録する（`:52-69`）。項目は `40-dataflow.md` の 2.2。並び順の指定（`ORDER BY`）は無い。
  5. 登録した行の数（`SQL%ROWCOUNT`）を `p_out_cnt` に入れる（`:118`）。
- **業務の規則**:
  - 延滞している回の判定（`:77-78`）

    | 条件 | 結果 |
    |---|---|
    | `DUE_DATE < p_proc_date` かつ `UNPAID_AMT > 0` | 延滞している回として数える |
    | `DUE_DATE >= p_proc_date`（処理日が約定日の回を含む） | 数えない |
    | `UNPAID_AMT` が 0 以下、または NULL | 数えない（NULL との比較は真にならない） |

    `FULLY_PAID_FLG`（完済フラグ（1:入金済））は条件に使っていない【事実】。未収の判定は `UNPAID_AMT`、金額は約定額と入金済額の差、と別の列を使う（5 の #11）。
  - 延滞日数（`:90`）: 処理日 − 最も古い未収の約定日。日付どうしの引き算で、丸めは無い【事実】。両方の日付に時刻が入っていなければ整数の日数になる。時刻が入るかは【不明】（5 の #14）。
  - 延滞月数（`:91`）: 1 手順ずつ書く。
    1. 処理日 − 最も古い未収の約定日 を求める。
    2. 1 を 30 で割る。
    3. 2 を `TRUNC` で小数点以下を切り捨てる（0 桁）。
    暦の月（応当日）では数えていない【事実】。引き継ぎ資料は「延滞月数は約定日の応当日で数える」と書く（`docs/README.md:47`。5 の #1）。
  - 延滞区分（`:114-116`）: `FROM_MONTHS <= 延滞月数` かつ（`TO_MONTHS` が NULL または `延滞月数 < TO_MONTHS`）の区分。区分の範囲はマスタの値で決まり、ソースには書かれていない。初期値の SQL の値なら次のとおり【事実】（`00_param.sql:68-72`。本番の値が同じかは【不明】）。

    | 延滞月数 | 延滞区分 | 区分名 |
    |---|---|---|
    | 0（延滞日数 1〜29 日） | `'1'` | 1か月未満 |
    | 1〜2（30〜89 日） | `'2'` | 1か月以上3か月未満 |
    | 3〜5（90〜179 日） | `'3'` | 3か月以上6か月未満 |
    | 6 以上（180 日〜） | `'4'` | 6か月以上 |

    区分 `'0'`（延滞なし）は `FROM_MONTHS = 0`、`TO_MONTHS = 0` なので「0 以上かつ 0 未満」となり、どの貸出にも当たらない【事実】（`00_param.sql:64,68`）。日数は、延滞日数が整数のときの値。
  - 三月以上延滞フラグ（`:108`）

    | 条件 | 値 |
    |---|---|
    | `delinq_days_calc >= 90` | `'1'` |
    | それ以外 | `'0'` |

    日数で判定している【事実】。延滞月数を `TRUNC(日数 / 30)` で求めているので、このソースの中では「延滞月数 3 以上」と同じ境目になる。引き継ぎ資料は「三月以上延滞は延滞月数 3 以上」とし、延滞月数を応当日で数えるとする（`docs/README.md:47`。5 の #2）。
- **トランザクション**: このサブプログラムは確定も取り消しもしない。確定は `RUN` の `COMMIT`（`pkg_delinq_calc.sql:147`）。
- **エラーのときの動き**: 例外部は無い。次のようなエラーは、そのまま `RUN` の例外部へ出る。
  - 延滞区分マスタの範囲が重なり、同じ貸出が 2 行になると、主キー（`BASE_DATE`、`LOAN_NO`。`ddl/04_dwh.sql:292`）の重複でエラーになる【事実】（5 の #4）。
  - `p_run_id` が NULL のまま 1 行でも登録すると、`NOT NULL` の違反でエラーになる【事実】（5 の #13）。
  - `CUST_NO` の数値を文字の列に入れるときの暗黙の変換（`ddl/04_dwh.sql:116,278`）。10 桁以内の数値なので桁あふれのエラーにはならないと考えられる【推測】（`NUMBER(10)` の値は 10 文字以内）。
- **再実行**: `RUN` から呼ばれる限り、先に `PREPARE_PARTITION` で当日分を空にしているので、重ならない。単独で 2 回呼ぶと主キーの重複でエラーになる【事実】（`ddl/04_dwh.sql:292`）が、非公開なのでジョブからは単独で呼べない。

### 3.3 RUN（公開）

- **目的**: 延滞状況日次を作る処理の入口。実行の記録を始め、当日パーティションを空にし、入力件数を数え、延滞状況を登録して確定し、件数を記録する。
- **呼び出し元**: ジョブ `D08_010`（延滞日数・区分。`jobnet/CDWH_DAILY.txt:420-432`）→ `run_plsql.sh`（`prm="PKG_DELINQ_CALC"`、`env="JOB_ID=D08_010"`。`:424-426`）→ `PKG_DELINQ_CALC.RUN('D08_010')`（`shell/run_plsql.sh:33,49,53-54,69-71`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id`（ジョブID【推測】） | `VARCHAR2` | IN | 実行の記録に残すジョブの名前 | このプロシージャでは検査せず、`START_RUN` にそのまま渡す（`:131`）。シェルが `^[A-Za-z0-9_]{1,30}$` の形だけを通し、環境変数 `JOB_ID` が無ければ `'MANUAL'` を渡す（`shell/run_plsql.sh:33,40-43`） |

- **処理の流れ**:
  1. `PKG_CTL_COMMON.START_RUN`（実行開始）に `c_program_id` と `p_job_id` を渡し、実行 ID を `v_run_id` に受け取る（`pkg_delinq_calc.sql:131`）。`START_RUN` は自律トランザクションで `CTL_JOB_RUN`（実行管理）に行を足して確定する。失敗すると例外を上げずに NULL を返す【事実】（`pkg_ctl_common.sql:120,136-140`）。
  2. `PKG_CTL_COMMON.GET_PROC_DATE`（処理日）で `CTL_PROC_DATE`（処理日付管理）の `PROC_DATE`（処理日）を `v_proc_date` に受け取る（`pkg_delinq_calc.sql:132`）。行が無ければ `ORA-20001` が上がる【事実】（`pkg_ctl_common.sql:75-77`）。
  3. `PREPARE_PARTITION(v_proc_date)` を呼ぶ（`pkg_delinq_calc.sql:135`。3.1）。
  4. 入力件数を数える（`:138-142`）。`DWH_REPAY_SCHEDULE`（返済予定）の、`DUE_DATE < v_proc_date` かつ `UNPAID_AMT > 0` の行の数を `v_in_cnt`（入力件数。コメント `:137`）に入れる。条件は 3.2 の手順 1 と同じだが、数えるのは「回」の数で、貸出の数でも登録した行の数でもない【事実】（5 の #12）。`COUNT(*)` なので行が無くても 0 が入り、`NO_DATA_FOUND` は起きない。
  5. `CALC_DELINQUENCY(v_proc_date, v_run_id, v_out_cnt)` を呼ぶ（`:145`。3.2）。
  6. `COMMIT` で確定する（`:147`）。
  7. `PKG_CTL_COMMON.END_RUN`（正常終了）に `v_run_id`、`v_in_cnt`、`v_out_cnt` を渡す（`:148`）。渡す値は `40-dataflow.md` の 2.6。
- **業務の規則**: 無し（判定と計算は 3.2）。
- **トランザクション**:

  | 時点 | 確定している範囲 |
  |---|---|
  | 手順 1 の後 | `CTL_JOB_RUN` の開始の行（自律トランザクション。`pkg_ctl_common.sql:120,133`） |
  | 手順 3 の後 | 加えて、処理日のパーティションが空になったこと（`TRUNCATE` は DDL で暗黙に確定。`product-behavior.md` の「Oracle の SQL と PL/SQL」） |
  | 手順 5 で止まったとき | 手順 3 までの確定のまま。登録の途中の行は例外部の `ROLLBACK`（`pkg_delinq_calc.sql:151`）で取り消される。処理日のパーティションは空のまま残る |
  | 手順 6 の後 | 処理日の延滞状況がすべて確定 |
  | 手順 7 | `CTL_JOB_RUN` の終了の更新（自律トランザクション。`pkg_ctl_common.sql:151,159`） |

- **エラーのときの動き**: 例外部は 1 段だけ（`pkg_delinq_calc.sql:149-153`）。

  | ブロック | 受けるエラー | その後 |
  |---|---|---|
  | `RUN` の本体（`:130-148`） | `WHEN OTHERS`（すべて） | `ROLLBACK`（`:151`）→ `PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM)`（`:152`）→ `RAISE` で同じ例外を上げ直す（`:153`）。呼び出し元（`run_plsql.sh` の `sqlplus`）に伝わる |

  - `FAIL_RUN` は自律トランザクションで `CTL_JOB_RUN` を異常にし、`CTL_ERROR_LOG`（エラーログ）にも残す。`FAIL_RUN` 自身の失敗は握りつぶす【事実】（`pkg_ctl_common.sql:173-192`）。
  - 上げ直した例外は、`sqlplus` の `WHENEVER SQLERROR EXIT 8 ROLLBACK` で終了コード 8 になる【事実】（`shell/run_plsql.sh:65`、`product-behavior.md` の「SQL*Plus」）。シェルは 8 を返し、JP1 の判定（`wth=0`、`tho=4`）で異常終了になる（`jobnet/CDWH_DAILY.txt:429-431`、`jp1-unit-definition.md` の「終了コードの判定」）。後続の `D08_020` は実行されない【事実】（`jp1-unit-definition.md` の「終わり方と、後続・リカバリー・リトライ」）。
  - 手順 1 の `START_RUN` が失敗して `v_run_id` が NULL のとき: 1 行でも登録する行があれば手順 5 が `NOT NULL` の違反で失敗し、例外部へ進む。`FAIL_RUN(NULL, …)` は `RUN_ID = NULL` の条件で 0 行の更新になり、`CTL_JOB_RUN` に異常が残らない【事実】（`pkg_ctl_common.sql:176-180`）。登録する行が 0 行なら正常に終わり、`END_RUN(NULL, …)` も 0 行の更新になる（5 の #13）。
- **再実行**: 同じ処理日でもう一度流すと、手順 3 で処理日のパーティションを空にしてから入れ直すので、その時点の返済予定・契約・マスタから作り直した結果になる。前回の行は残らない。`CTL_JOB_RUN` には実行ごとに別の行が足される【推測】（`START_RUN` がシーケンスの値で毎回新しい行を `INSERT` するため。`pkg_ctl_common.sql:125-132`）。

### 3.4 PRC_DELINQ_HISTORY（単独）

- **目的**: 当日の延滞状況日次をもとに、延滞履歴を更新する。延滞が始まった貸出は新しい履歴の行を作り、続いている貸出は最大延滞日数・最大延滞区分を更新し、当日の延滞状況から消えた貸出は履歴を閉じて解消区分を入れる（見出し `prc_delinq_history.sql:6-18`）。
- **呼び出し元**: ジョブ `D08_020`（延滞履歴。`jobnet/CDWH_DAILY.txt:433-445`）→ `run_plsql.sh`（`prm="PRC_DELINQ_HISTORY"`、`env="JOB_ID=D08_020"`。`:437-439`）→ `PRC_DELINQ_HISTORY('D08_020')`（`shell/run_plsql.sh:55-56`）。先行は `D08_010`（`jobnet/CDWH_DAILY.txt:419`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id`（ジョブID【推測】） | `VARCHAR2` | IN | 実行の記録に残すジョブの名前 | 3.3 と同じ（検査せず `START_RUN` に渡す。`:27`） |

  局所の定数・変数:

  | 名前 | 型と初期値 | 意味 | 設定する所 | 読む所 |
  |---|---|---|---|---|
  | `c_program_id`（プログラムID【推測】） | `CONSTANT VARCHAR2(30) := 'PRC_DELINQ_HISTORY'` | 実行の記録に渡す名前 | `:19` | `:27` |
  | `v_run_id`（実行ID【推測】） | `NUMBER` | 実行 ID | `:27` | `:80`、`:115`、`:119` |
  | `v_proc_date`（処理日【推測】） | `DATE` | 処理日 | `:28` | `:34`、`:48`、`:56`、`:78-79`、`:92`、`:102`、`:108` |
  | `v_in_cnt`（入力件数） | `NUMBER := 0` | 当日の延滞状況の行数（コメント `:30`） | `:31-34` | `:115` |
  | `v_merge_cnt`（発生・継続の件数【推測】） | `NUMBER := 0` | `MERGE` が触った行の数 | `:84` | `:115` |
  | `v_cure_cnt`（解消の件数【推測】） | `NUMBER := 0` | 解消の `UPDATE` が触った行の数 | `:112` | `:115` |

- **処理の流れ**:
  1. `PKG_CTL_COMMON.START_RUN` に `c_program_id`、`p_job_id` を渡し、`v_run_id` を受け取る（`prc_delinq_history.sql:27`）。失敗すると NULL が返る（3.3 の手順 1 と同じ）。
  2. `PKG_CTL_COMMON.GET_PROC_DATE` で `v_proc_date` を受け取る（`:28`）。
  3. 入力件数を数える（`:31-34`）。`DWH_DELINQUENCY_DAILY`（延滞状況日次）の `BASE_DATE`（基準日）が `v_proc_date` の行の数を `v_in_cnt` に入れる。
  4. 発生・継続（`MERGE`。`:41-82`）。
     - 入口: `DWH_DELINQUENCY_DAILY` の `BASE_DATE = v_proc_date` の行の `LOAN_NO`、`OLDEST_DUE_DATE`（最も古い未収の約定日）、`DELINQ_DAYS`（延滞日数）、`DELINQ_CLASS`（延滞区分）（`:42-49`）。主キーが `BASE_DATE`、`LOAN_NO` なので、1 貸出 1 行（`ddl/04_dwh.sql:292`）。
     - 突き合わせ: `DWH_DELINQ_HISTORY`（延滞履歴）の行のうち、`LOAN_NO` が同じで `DELINQ_END_DATE`（延滞解消日（継続中は NULL））が NULL の行（`:50-51`）。
     - 一致したとき（継続中の履歴がある）: `MAX_DELINQ_DAYS`（最大延滞日数）、`MAX_DELINQ_CLASS`（最大延滞区分）、`UPD_PROC_DATE`、`UPD_TS` を更新する（`:52-57`）。項目は `40-dataflow.md` の 2.3。
     - 一致しないとき（継続中の履歴が無い）: 新しい履歴の行を登録する（`:58-82`）。延滞開始日は「最も古い未収の約定日 + 1 日」。項目は `40-dataflow.md` の 2.4。
     - `MERGE` が触った行の数（更新と登録の合計）を `v_merge_cnt` に入れる（`:84`）。
  5. 解消（`UPDATE`。`:91-110`）。
     - 対象: `DWH_DELINQ_HISTORY` のうち `DELINQ_END_DATE` が NULL で、`DWH_DELINQUENCY_DAILY` の `BASE_DATE = v_proc_date` に同じ `LOAN_NO` の行が無いもの（`:104-110`）。手順 4 で登録・更新した行は、当日の延滞状況にある貸出なので、ここには当たらない。
     - `DELINQ_END_DATE` に処理日、`CURE_KBN`（解消区分）に契約の状態から決めた値、`UPD_PROC_DATE`、`UPD_TS` を入れる（`:92-103`）。項目は `40-dataflow.md` の 2.5。
     - 触った行の数を `v_cure_cnt` に入れる（`:112`）。
  6. `COMMIT` で確定する（`:114`）。
  7. `PKG_CTL_COMMON.END_RUN` に `v_run_id`、`v_in_cnt`、`v_merge_cnt + v_cure_cnt` を渡す（`:115`）。
- **業務の規則**:
  - 発生・継続・解消の判定

    | 当日の延滞状況に貸出があるか | 継続中の履歴（解消日が NULL）があるか | 結果 | 根拠 |
    |---|---|---|---|
    | ある | ある | 継続。最大延滞日数・最大延滞区分を、今の値と当日の値の大きい方にする | `:50-57` |
    | ある | 無い | 発生。新しい履歴を作る（延滞開始日 = 最も古い未収の約定日 + 1） | `:58-82` |
    | 無い | ある | 解消。解消日 = 処理日、解消区分を入れる | `:91-110` |
    | 無い | 無い | 何もしない | — |

  - 最大延滞区分（`:55`）は `GREATEST` で大きい方を取る。`MAX_DELINQ_CLASS` と `DELINQ_CLASS` はどちらも `VARCHAR2(1)`（`ddl/04_dwh.sql:284,321`）なので、文字として比べる【事実】。区分が `'0'`〜`'4'` の 1 文字なら、数の大きさと同じ順になる。
  - 最大延滞日数（`:54`）は `GREATEST` で大きい方を取る。延滞日数が前の日より減った日（古い回が入金されたなど）も、最大は下がらない。
  - 解消区分（`:93-101`）。貸出番号で `DWH_LOAN_CONTRACT`（貸出契約）を 1 行引いて、上から順に判定する。

    | 判定の順 | 条件 | 解消区分 |
    |---:|---|---|
    | 1 | `STATUS_CD = '90'`（完済） | `'4'`（完済） |
    | 2 | `RESTRUCT_FLG = '1'`（貸出条件緩和あり） | `'2'`（条件変更） |
    | 3 | それ以外（`STATUS_CD` が `'10'`・`'99'` など、`RESTRUCT_FLG` が `'1'` でない） | `'1'`（入金） |
    | — | 契約の行が無い | NULL（スカラー副問い合わせが行を返さないため） |

    `'3'`（償却）を入れる判定は無い【事実】（DDL のコメントには `3:償却` がある。`ddl/04_dwh.sql:335`。5 の #7）。
  - 延滞開始日（`:73`）: `OLDEST_DUE_DATE + 1`。約定日の翌日を延滞の始まりとしている。最も古い未収の回だけが入金され、後の回が未収のまま残ったときは、継続として扱い、延滞開始日は変えない（`MATCHED` の `SET` に `DELINQ_START_DATE` が無い。`:53-57`）。
- **トランザクション**: 確定は手順 6 の 1 回だけ（`:114`）。手順 4・5 の途中で止まると、例外部の `ROLLBACK`（`:118`）で手順 4・5 の変更はすべて取り消される。確定しているのは `CTL_JOB_RUN` の記録だけ（自律トランザクション）。
- **エラーのときの動き**: 例外部は 1 段だけ（`:116-120`）。

  | ブロック | 受けるエラー | その後 |
  |---|---|---|
  | プロシージャの本体（`:26-115`） | `WHEN OTHERS`（すべて） | `ROLLBACK`（`:118`）→ `FAIL_RUN(v_run_id, SQLERRM)`（`:119`）→ `RAISE`（`:120`）。終了コード 8 で JP1 は異常終了（3.3 と同じ） |

  - 起こりうるエラー: 手順 4 の登録で、閉じた履歴に同じ `LOAN_NO` と同じ延滞開始日の行があると、主キー（`LOAN_NO`、`DELINQ_START_DATE`。`ddl/04_dwh.sql:327`）の重複でエラーになる【事実】（5 の #6）。手順 1 で `v_run_id` が NULL のとき、手順 4 で 1 行でも登録すると `INS_RUN_ID` の `NOT NULL`（`ddl/04_dwh.sql:325`）でエラーになる（5 の #13）。
  - 解消区分の副問い合わせは `LOAN_NO`（契約の主キー）で引くので、2 行以上は返らない【事実】（`ddl/04_dwh.sql:132`）。
- **再実行**: 同じ処理日で、延滞状況日次が変わらないまま 2 回流すと、2 回目は 1 回目に登録・更新した行が「継続」に当たって同じ値で更新され、解消の対象は無い。履歴の中身は変わらず、`UPD_TS` と記録の件数だけが変わる。延滞状況日次を作り直した（`D08_010` を流し直した）後に流すと、次のことが起きる。
  - 1 回目に「発生」で登録した貸出が、作り直した延滞状況に無ければ、2 回目に「解消」で閉じる（延滞開始日 ≦ 解消日 = 処理日の行が残る）。
  - 1 回目に「解消」で閉じた貸出が、作り直した延滞状況にあれば、2 回目に「発生」で登録しようとし、延滞開始日が前の行と同じなら主キーの重複でエラーになる（5 の #6）。

## 4. 確認した点

| 項目 | 結果 |
|---|---|
| トランザクション | `COMMIT`: `pkg_delinq_calc.sql:147`、`prc_delinq_history.sql:114`。`ROLLBACK`: `pkg_delinq_calc.sql:151`、`prc_delinq_history.sql:118`（どちらも例外部）。`SAVEPOINT`: 無し。ループの中の確定: 無し。`PRAGMA AUTONOMOUS_TRANSACTION`: この組の中には無し（呼び出し先の `START_RUN`・`END_RUN`・`FAIL_RUN` が自律。`pkg_ctl_common.sql:120,151,173`）。暗黙の確定: `PREPARE_PARTITION` の `TRUNCATE`（`pkg_delinq_calc.sql:38`、`product-behavior.md`）。確定を呼び出し元に任せる所: 無し（どちらも自分で確定する。正常なら `run_plsql.sh` の `EXIT 0` でも確定する。`shell/run_plsql.sh:73`） |
| 例外 | `WHEN OTHERS` → `ROLLBACK` → `FAIL_RUN` → `RAISE` の 1 段が 2 か所（`pkg_delinq_calc.sql:149-153`、`prc_delinq_history.sql:116-120`）。握りつぶしは無い。入れ子のブロック: 無し。明示カーソル: 無し。`RAISE_APPLICATION_ERROR`: この組の中には無し（呼び出し先の `GET_PROC_DATE` が `-20001`。`pkg_ctl_common.sql:77`）。例外部の無い `SELECT INTO`: `pkg_delinq_calc.sql:138-142`、`prc_delinq_history.sql:31-34` の 2 つ。どちらも `COUNT(*)` なので `NO_DATA_FOUND`・`TOO_MANY_ROWS` は起きない。スカラー副問い合わせ（`prc_delinq_history.sql:93-101`）は行が無いと NULL、主キーで引くので 2 行にならない |
| 状態 | パッケージ変数: 無し（定数 2 つだけ。`pkg_delinq_calc.sql:28-29`）。初期化部: 無し。呼び出し先の `PKG_CTL_COMMON` は `g_run_id`・`g_program_id` を持つが（`pkg_ctl_common.sql:61-62`）、この組は読まない |
| 再帰 | 無し（`RUN` → `PREPARE_PARTITION`・`CALC_DELINQUENCY` の一方向だけ。`PRC_DELINQ_HISTORY` は自分を呼ばない） |
| 動的 SQL | この組の中には無し。呼び出し先の `ENSURE_PARTITION`・`TRUNCATE_FOR` が、表名 `'DWH_DELINQUENCY_DAILY'`（定数。`pkg_delinq_calc.sql:29`）と処理日で `LOCK TABLE ... PARTITION FOR` と `ALTER TABLE ... TRUNCATE PARTITION FOR` を組み立てる（`pkg_partition_util.sql:80-81,92-93`） |
| 暗黙の動作 | (1) `DWH_LOAN_CONTRACT.CUST_NO`（`NUMBER(10)`。`ddl/04_dwh.sql:116`）を `DWH_DELINQUENCY_DAILY.CUST_NO`（`VARCHAR2(10)`。`:278`）に入れるので、数値から文字への変換が起きる（`pkg_delinq_calc.sql:84,99`。5 の #3）。(2) 日付の引き算（`:90-91`）は、時刻が入れば小数になる（5 の #14）。日付を文字と連結する所は無い。(3) NULL: `NVL(PAID_PRINCIPAL, 0)`・`NVL(PAID_INTEREST, 0)`（`:74-75`）。`SCHED_PRINCIPAL`・`SCHED_INTEREST` は `NOT NULL`（`ddl/04_dwh.sql:213-214`）なので、合計は NULL にならない。`UNPAID_AMT` が NULL の回は `> 0` が真にならず外れる。`TO_MONTHS IS NULL` を上限なしとして扱う（`:116`）。`GREATEST` の両方は `NOT NULL` の列（`ddl/04_dwh.sql:282,284,320,321`）なので NULL にならない。(4) `SYSDATE` と処理日: 判定と日付の項目はすべて処理日（`GET_PROC_DATE`）を使い、`SYSTIMESTAMP` は `UPD_TS` にだけ使う（`pkg_delinq_calc.sql:112`、`prc_delinq_history.sql:57,81,103`）。日付をまたいで流れても判定は変わらない |
| 計算 | 丸め: `TRUNC((処理日 − 最も古い約定日) / 30)`（切り捨て、0 桁。`pkg_delinq_calc.sql:91`）の 1 か所。延滞日数は丸めない（`:90`）。未収元金・未収利息は回ごとの差の合計で、丸めは無い（`:74-75`）。桁: `DELINQ_DAYS` は `NUMBER(5)`、`DELINQ_MONTHS` は `NUMBER(3)`（`ddl/04_dwh.sql:282-283`）。99999 日、999 か月を超えると入らないが、約 273 年、約 82 年の延滞に当たる【事実】（桁から計算）。未収元金・未収利息は `NUMBER(15)` の列の差の合計を `NUMBER(15)` に入れる。数値を文字にする書式（`TO_CHAR`）: 無し |
| 問い合わせの書き方 | `WITH` 句 2 つ（`unpaid`: 返済予定の回 → 1 貸出 1 行。`calc`: `unpaid` → 実行中の契約と結合、1 貸出 1 行。`pkg_delinq_calc.sql:70-96`）。内部結合 2 つ（契約 `:93-95`、延滞区分マスタ `:114-116`）で行が落ちる・増える所は 3.2 の手順 2・3。`CONNECT BY`: 無し。`UNION`: 無し。`ORDER BY`: 無し（後ろの処理が並びに頼る所も無い）。動かない処理（定数だけで成り立たない条件、コメントにされた行）: 無し。区分 `'0'` が範囲に当たらないのはマスタの値によるもので、ソースの定数ではない（3.2） |
| 性能と排他 | `BULK COLLECT`・`FORALL`・カーソルループ: 無し（集合の文だけ）。返済予定は、入力件数の `COUNT`（`pkg_delinq_calc.sql:138-142`）と登録（`:76-79`）で同じ条件を 2 回読む。`DUE_DATE` に索引がある（`ddl/04_dwh.sql:225`）。`PRC_DELINQ_HISTORY` の解消の `UPDATE` は、継続中の履歴ごとに延滞状況日次の `NOT EXISTS` と契約のスカラー副問い合わせを評価する（`prc_delinq_history.sql:93-110`）。`SELECT ... FOR UPDATE`・`NOWAIT`: 無し。`LOCK TABLE`: 呼び出し先の `ENSURE_PARTITION` が `IN SHARE MODE` で取る（`pkg_partition_util.sql:80-81`） |
| 権限と外とのやり取り | `AUTHID` の指定なし（`pkg_delinq_calc.sql:2,25`、`prc_delinq_history.sql:2`）。権限付与の SQL は「プログラムはすべて定義者権限（AUTHID の指定なし）」と書く（`99_grant_exec.sql:8`）。実行権限は `CDWH_BATCH` に付与（`99_grant_exec.sql:35-36`）。DB リンク・`UTL_FILE`・`UTL_HTTP`・`DBMS_SCHEDULER`・`DBMS_LOCK`・メール: 無し。トリガー: 入力に無い（棚卸し 11 の照合「トリガー・シノニム無しは一致」）。ビュー: `V_DELINQ_CURRENT`（当日の延滞状況）が `DWH_DELINQUENCY_DAILY` を読む（`ddl/07_view.sql:58-79`。この組は読まない）。一時テーブル: 無し |
| 起動シェル | どちらも `run_plsql.sh`。`batch.env` を読み（`shell/run_plsql.sh:21`）、`sqlplus -s -L` で接続して（`:63`）、`WHENEVER SQLERROR EXIT 8 ROLLBACK`（`:65`）、`ALTER SESSION SET CURRENT_SCHEMA = CDWH`（`:68`）、`BEGIN <呼び出し文>; END;`（`:69-71`）、`EXIT 0`（`:73`）。終了コードは 0 / 8 / 12（接続エラーの文字がログにあれば 12。`:78-91`）。接続の文字列は平文で書かれている（`shell/run_plsql.sh:24`、変数 `CONNECT_STR`。値は写さない。棚卸しの 1・11） |
| ジョブ（JP1） | `JN_D08_DELINQ`（延滞計算）の中に `D08_010` → `D08_020` の順（`jobnet/CDWH_DAILY.txt:413-446`、`ar=(f=D08_010,t=D08_020)` `:419`）。どちらも `jd=cod; wth=0; tho=4;`（0 正常、1〜4 警告、5 以上異常。`:429-431,442-444`）。`etm=120`（`:427,440`）は参考資料に無く【不明】（引き継ぎ資料は「実行打ち切り時間」。`docs/README.md:133`）。`abr=` は指定なし。`JN_D08_DELINQ` の先行は `JN_D06_DWH_LOAN`（融資統合）と `JN_D07_DWH_ACC`（預金統合）（`:41-42`）、後続は `JN_D09_MRT_DAILY`（日次集計）（`:43`）。異常のときは `R_JN_D08_DELINQ`（異常通知、`ty=rj`）が `notify.sh JN_D08_DELINQ` を呼ぶ（`:53,720-727`）。`ty=rj` の種類は参考資料に無く【不明】（棚卸しの 2） |

## 5. 人の判断が要る所

| # | 種類 | 内容 | 根拠 | 確かめる相手・資料 |
|---:|---|---|---|---|
| 1 | 不具合の可能性 | 延滞月数を「延滞日数 ÷ 30 を切り捨て」で求めている。引き継ぎ資料は「延滞月数は約定日の応当日で数える（応当日の無い月は月末日）」と書く。資料のとおりなら、月の日数によって延滞月数がずれる日があり（例: 約定日 1 月 31 日、処理日 4 月 30 日〔平年〕は延滞日数 89 日で、30 で割ると 2、資料の数え方では応当日〔4 月末日〕に当たるので 3 になると読める）、延滞区分（マスタの延滞月数の範囲で決まる）と、それを使う延滞集計・帳票も変わる。どちらが正しいかは、ソースだけでは決められない | `pkg_delinq_calc.sql:91,114-116`、`docs/README.md:47` | 融資の主管部署（延滞月数の定義）、引き継ぎ資料の作成者 |
| 2 | 不具合の可能性 | 三月以上延滞フラグを「延滞日数 90 日以上」で決めている。引き継ぎ資料は「三月以上延滞は延滞月数 3 以上」とし、延滞月数を応当日で数えるとする。このソースの延滞月数（日数 ÷ 30）とは境目が同じだが、資料の数え方とは、90 日の前後で食い違う日がある（#1 の例では、資料のとおりなら延滞月数 3 で該当、今の動きでは 89 日なので `'0'`）。このフラグは当局向けの三月以上延滞債権につながると考えられる【推測】（`DWH_LOAN_MONTH_END`・`DWH_OBLIGOR_RATING` に同じ名前の列がある。棚卸しの論理名の一覧） | `pkg_delinq_calc.sql:108`、`docs/README.md:47` | 融資の主管部署、当局報告の担当 |
| 3 | 不具合の可能性 | `DWH_DELINQUENCY_DAILY.CUST_NO`（`VARCHAR2(10)`）に、`DWH_LOAN_CONTRACT.CUST_NO`（`NUMBER(10)`）をそのまま入れている。数値には先頭のゼロが無い【事実】ので、引き継ぎ資料の「顧客番号は 10 桁の文字列（先頭ゼロあり）」の形にならず、先頭のゼロが落ちた文字列が入ると考えられる【推測】（製品の標準の動きとして、書式を指定しない数値から文字への変換は先頭にゼロを付けないため。参考資料に無い）。ほかの表の `CUST_NO` は `VARCHAR2`（棚卸しの 11）なので、延滞状況日次の顧客番号で顧客の表と結合する後ろの処理（延滞先日報など）で、先頭がゼロの顧客が結び付かないおそれがある。後ろの処理がどの列で結合しているかは、この組の範囲外 | `pkg_delinq_calc.sql:84,99`、`ddl/04_dwh.sql:116,278`、`docs/README.md:46` | DBA、後ろの処理（日次の集計・帳票）の設計書 |
| 4 | 不具合の可能性 | 延滞区分は、延滞区分マスタの範囲との内部結合で決める。マスタの範囲に隙間があると、その延滞月数の貸出は延滞状況日次から黙って落ち、エラーにも件数の記録にも出ない。落ちた貸出は、続く `PRC_DELINQ_HISTORY` で「当日の延滞状況に無い」として解消扱い（解消区分 `'1'` など）になる。範囲が重なると、同じ貸出が 2 行になり、主キーの重複でジョブが異常終了する。初期値の SQL の値では、延滞月数 0 以上に隙間も重なりも無い【事実】。マスタは主管部署が画面で保守する（引き継ぎ資料による。`docs/README.md:35`）ので、本番の値は【不明】 | `pkg_delinq_calc.sql:114-116`、`prc_delinq_history.sql:104-110`、`00_param.sql:68-72`、`ddl/04_dwh.sql:292` | 延滞区分マスタの主管部署（本番の値と、保守のときの検査の有無） |
| 5 | 業務の意図 | `PRC_DELINQ_HISTORY` は、当日の延滞状況日次が 0 件でも止まらず、継続中の履歴をすべて「解消」にする。延滞状況日次が 0 件になるのは、延滞が本当に無い日のほか、返済予定・契約・延滞区分マスタが空や異常な日もありうる。`PKG_DELINQ_CALC` も 0 件の登録で正常に終わる（件数の下限の検査は無い）。0 件のときに解消として閉じてよいか | `prc_delinq_history.sql:91-110`、`pkg_delinq_calc.sql:118,147-148` | 融資の主管部署、運用担当 |
| 6 | 不具合の可能性 | 延滞の発生で新しい履歴を登録するとき、延滞開始日は「最も古い未収の約定日 + 1」で、`MERGE` の突き合わせは継続中（解消日が NULL）の履歴だけを見る。いったん解消して閉じた貸出が、同じ約定日の回で再び延滞になると（入金の取り消し、契約の状態が実行中に戻った、#4 のマスタの隙間で一度落ちた、`D08_010` を作り直して流し直した、など）、閉じた行と同じ `LOAN_NO`・延滞開始日で登録しようとし、主キーの重複でジョブが異常終了する。流し直しても同じデータなら同じエラーになる | `prc_delinq_history.sql:50-51,58-82`、`ddl/04_dwh.sql:327` | 融資の主管部署（再延滞の扱い）、運用担当 |
| 7 | 業務の意図 | 解消区分の判定に `'3'`（償却）が無い。DDL のコメントには `1:入金 2:条件変更 3:償却 4:完済` とある。ソースの見出しは「完済 4、条件変更 2、それ以外は入金 1」と書き、ソースとは合う。償却で延滞が解消した貸出は、契約の状態によって `'1'`（入金）などになる | `prc_delinq_history.sql:89,94-98`、`ddl/04_dwh.sql:335` | 融資の主管部署 |
| 8 | 業務の意図 | 解消区分は、契約の状態が `'90'`（完済）でも条件変更フラグが `'1'` でもなければ、すべて `'1'`（入金）になる。契約の状態が `'99'`（取消）の貸出も `'1'` になる。契約の行が無いと NULL になる | `prc_delinq_history.sql:93-101`、`ddl/04_dwh.sql:150` | 融資の主管部署 |
| 9 | 業務の意図 | 解消区分は、条件変更フラグが `'1'` なら `'2'`（条件変更）になる。フラグは解消した日の契約の値で、いつ条件変更したかは見ない。入金で解消した貸出でも、過去に条件変更していれば `'2'` になる | `prc_delinq_history.sql:96`、`ddl/04_dwh.sql:149` | 融資の主管部署 |
| 10 | 業務の意図 | 延滞状況日次に載るのは、契約の状態が `'10'`（実行中）の貸出だけ。未収が残っていても、状態が `'90'`（完済）・`'99'`（取消）などになった貸出は延滞状況から外れ、履歴は「解消」で閉じる（`'90'` は解消区分 `'4'`、それ以外は #8） | `pkg_delinq_calc.sql:93-95`、`prc_delinq_history.sql:104-110` | 融資の主管部署 |
| 11 | 不明 | 延滞している回の判定は `UNPAID_AMT`（未収額（円））> 0 で行い、未収元金・未収利息は「約定額 − 入金済額」で別に計算する。`UNPAID_AMT` がどう計算されるかはこの組の外（`PRC_DWH_REPAY_SCHEDULE`）で、両者がいつも合うかは決められない。合わなければ、未収額は正なのに未収元金・未収利息が 0 や負になる行や、入金済額が約定額を超えた回が合計を減らすことがありうる。`FULLY_PAID_FLG`（完済フラグ）は使っていない | `pkg_delinq_calc.sql:74-78`、`ddl/04_dwh.sql:215-218` | `PRC_DWH_REPAY_SCHEDULE` の設計書（貸出の統合のまとまり）、融資の主管部署 |
| 12 | 不明 | `PKG_DELINQ_CALC` の実行の記録の入力件数は「延滞している回」の数、出力件数は「登録した貸出」の数で、単位が違う。`PRC_DELINQ_HISTORY` の出力件数は「`MERGE` が触った行（継続の更新と発生の登録）＋ 解消した行」で、延滞状況日次の行数（入力件数）とは別の数え方になる。運用でこれらの件数を照合しているかは、ソースからは決められない | `pkg_delinq_calc.sql:137-148`、`prc_delinq_history.sql:31-34,84,112,115` | 運用担当 |
| 13 | 不具合の可能性 | 実行開始（`START_RUN`）は失敗しても例外を上げず NULL を返す。そのとき `v_run_id` が NULL のまま進み、登録する行があれば `INS_RUN_ID` の `NOT NULL` でエラーになるが、`FAIL_RUN(NULL, …)` は 0 行の更新になり実行の記録に異常が残らない。登録する行が無ければ正常に終わり、実行の記録に行が無いままになる。日次終了の確認（`day_end.sh`）は実行の記録の異常の行を数えるので（棚卸しの 3）、行が無いことは見つからないと考えられる【推測】 | `pkg_delinq_calc.sql:131,111,148,152`、`prc_delinq_history.sql:27,80,115,119`、`pkg_ctl_common.sql:136-140,176-180`、`ddl/04_dwh.sql:290,325` | 運用担当、`PKG_CTL_COMMON` の設計書 |
| 14 | 不明 | 処理日（`CTL_PROC_DATE.PROC_DATE`）や約定日（`DUE_DATE`）に時刻が入っているかは、ソースからは決められない（`GET_PROC_DATE` は `TRUNC` せずに返す。`pkg_ctl_common.sql:70-74`）。時刻が入ると、延滞日数が小数になる。小数のまま `>= 90` の判定と延滞月数の計算に使い、`NUMBER(5)` の `DELINQ_DAYS` に入れるときに丸められると考えられる【推測】（製品の標準の動きとして、小数部の桁が 0 の数値の列には丸めた値が入るため。参考資料に無い）。そのとき、延滞日数の列の値と三月以上延滞フラグ・延滞月数の境目が合わない行が出る | `pkg_delinq_calc.sql:77,90-91,108`、`ddl/04_dwh.sql:212,282` | `PRC_SET_PROC_DATE`・`PRC_DWH_REPAY_SCHEDULE` の設計書、DBA |

種類別の件数: 不具合の可能性 6（#1、#2、#3、#4、#6、#13）、業務の意図 5（#5、#7、#8、#9、#10）、不明 3（#11、#12、#14）、計 14。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書） |
