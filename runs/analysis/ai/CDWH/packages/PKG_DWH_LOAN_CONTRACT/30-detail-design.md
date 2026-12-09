# PKG_DWH_LOAN_CONTRACT 詳細設計書

> 対象: まとまり 5「貸出の統合」。`plsql/pkg_dwh_loan_contract.sql`（121 行。仕様部 `:16-22`、本体 `:25-119`）、`plsql/prc_dwh_loan_balance.sql`（81 行）、`plsql/prc_dwh_repay_result.sql`（64 行）、`plsql/prc_dwh_repay_schedule.sql`（106 行）、`plsql/prc_dwh_collateral.sql`（98 行）、`plsql/prc_dwh_guarantee.sql`（99 行）。パッケージ `PKG_DWH_LOAN_CONTRACT`（貸出契約統合）に、単独のプロシージャ `PRC_DWH_LOAN_BALANCE`（貸出残高日次反映）、`PRC_DWH_REPAY_RESULT`（返済実績蓄積）、`PRC_DWH_REPAY_SCHEDULE`（返済予定反映・未収額計算）、`PRC_DWH_COLLATERAL`（担保統合）、`PRC_DWH_GUARANTEE`（保証統合）を加えた 1 組。根拠は「ファイル名:行番号」（`plsql/` などのフォルダ名は、紛れないときは省く）。
> 表記: 【事実】/【推測】/【不明】/【データ】。
> 関連: 概要は `10-overview.md`、機能の単位の説明は `20-basic-design.md`、項目の移送と編集は `40-dataflow.md`。
> そのほかに読んだもの: `output/CDWH/01-inventory.md`、`jobnet/CDWH_DAILY.txt`、`shell/run_plsql.sh`、`shell/batch.env`、`shell/load_loan.sh`、`ddl/03_stg.sql`、`ddl/04_dwh.sql`、`data/hulft/hulft_rcv.prm`、`docs/README.md`（引き継ぎ資料。設計書ではない）、呼び出し先の `plsql/pkg_ctl_common.sql`、`plsql/pkg_partition_util.sql`、後続が未収額を使う所だけ `plsql/pkg_delinq_calc.sql:66-82,136-142`。

## 1. サブプログラムの一覧

| 名前 | 公開 / 非公開 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `PKG_DWH_LOAN_CONTRACT.RUN`（入口） | 公開 | `PROCEDURE` | 当日分の `STG_LN_CONTRACT`（貸出契約（受信））を取扱店ごとに `DWH_LOAN_CONTRACT`（貸出契約）へ `MERGE` し、店ごとに確定する | ジョブ `D06_010`（貸出契約） | `pkg_dwh_loan_contract.sql:31-118`（仕様部 `:19-21`） |
| `PRC_DWH_LOAN_BALANCE`（貸出残高日次反映） | 単独 | `PROCEDURE` | 当日分の `STG_LN_BALANCE`（貸出残高（受信））から作業表 `DWH_LOAN_BALANCE_WK` を作り、`DWH_LOAN_BALANCE_DAILY` の当日パーティションと交換する | ジョブ `D06_020`（貸出残高） | `prc_dwh_loan_balance.sql:16-79` |
| `PRC_DWH_REPAY_RESULT`（返済実績蓄積） | 単独 | `PROCEDURE` | 当日分の `STG_LN_REPAY_RESULT`（返済実績（受信））を型変換して `DWH_REPAY_RESULT`（返済実績）に追加する | ジョブ `D06_030`（返済実績） | `prc_dwh_repay_result.sql:16-62` |
| `PRC_DWH_REPAY_SCHEDULE`（返済予定反映・未収額計算） | 単独 | `PROCEDURE` | 当日分の `STG_LN_REPAY_SCHED`（返済予定（受信））を `DWH_REPAY_SCHEDULE`（返済予定）へ `MERGE` し、`DWH_REPAY_RESULT` の合計から入金済額・未収額・完済フラグを入れ直す | ジョブ `D06_040`（返済予定・未収） | `prc_dwh_repay_schedule.sql:17-104` |
| `PRC_DWH_COLLATERAL`（担保統合） | 単独 | `PROCEDURE` | 当日分の `STG_LN_COLLATERAL`（担保（受信））を `DWH_COLLATERAL`（担保）へ `MERGE` し、当日分に無い担保を消す | ジョブ `D06_050`（担保） | `prc_dwh_collateral.sql:16-96` |
| `PRC_DWH_GUARANTEE`（保証統合） | 単独 | `PROCEDURE` | 当日分の `STG_LN_GUARANTEE`（保証（受信））を `DWH_GUARANTEE`（保証）へ `MERGE` し、当日分に無い保証を消す | ジョブ `D06_060`（保証） | `prc_dwh_guarantee.sql:17-97` |

本数: 公開 1、非公開 0、単独 5、計 6。

## 2. パッケージの状態

| 変数・定数 | 型と初期値 | 意味 | 設定する所 | 読む所 |
|---|---|---|---|---|
| `PKG_DWH_LOAN_CONTRACT` の `c_program_id`（プログラムID【推測】） | `CONSTANT VARCHAR2(30) := 'PKG_DWH_LOAN_CONTRACT'` | 実行管理に渡すプログラム ID | 宣言（`pkg_dwh_loan_contract.sql:27`） | `RUN`（`:41`） |

- パッケージ変数（セッションをまたいで残る状態）: 無し。`PKG_DWH_LOAN_CONTRACT` の本体にあるのは上の定数 1 つだけで、ほかの値は `RUN` の中の局所変数（`:35-39`）である【事実】。
- 型、明示カーソル、初期化部: 無し（`:25-119`）。`RUN` の店のループは暗黙のカーソルの `FOR` ループ（`:50-53`）。
- 単独の 5 本は、パッケージに入っていないので状態を持たない。各本の定数 `c_program_id`（と `PRC_DWH_LOAN_BALANCE` の `c_daily_tab`・`c_work_tab`）は局所の定数である（`prc_dwh_loan_balance.sql:20-22`、`prc_dwh_repay_result.sql:20`、`prc_dwh_repay_schedule.sql:21`、`prc_dwh_collateral.sql:20`、`prc_dwh_guarantee.sql:21`）。
- 呼び出し先の `PKG_CTL_COMMON`（実行管理共通）は、パッケージ変数 `g_run_id`・`g_program_id` を持ち、`START_RUN` で入れる（`pkg_ctl_common.sql:61-62,123-124,134`）。この組の 6 本は、`START_RUN` を最初に呼ぶので、`LOG_ERROR` の `PROGRAM_ID` には、その回のプログラム ID が入る【推測】（`pkg_ctl_common.sql:216`。同じセッションで続けて呼ぶ所は、この組には無い）。

## 3. サブプログラムの詳細

6 本に共通する骨組み（各節では、違う所だけを書く）:

1. `PKG_CTL_COMMON.START_RUN`（実行開始）に、プログラム ID と引数の `p_job_id` を渡し、実行 ID を `v_run_id` に受け取る。`START_RUN` は自律トランザクションで `CTL_JOB_RUN`（実行管理）に状態 `'R'` の行を登録して確定する。失敗すると、`WHEN OTHERS` で `DBMS_OUTPUT` に出して NULL を返し、エラーは上がらない（`pkg_ctl_common.sql:115-141`）【事実】。
2. `PKG_CTL_COMMON.GET_PROC_DATE`（処理日）で `CTL_PROC_DATE`（処理日付管理）の `PROC_DATE`（`SYSTEM_ID='CDWH'`）を `v_proc_date` に読む。行が無ければ `-20001` を上げる（`pkg_ctl_common.sql:66-78`）。
3. 業務の処理（各節）。STG_ の表は、どれも `PROC_DATE = v_proc_date` の行だけを読む。
4. 正常に終われば `PKG_CTL_COMMON.END_RUN`（正常終了）に入力件数と出力件数を渡す。`END_RUN` は自律トランザクションで `CTL_JOB_RUN` を状態 `'N'` に更新し、失敗しても `DBMS_OUTPUT` に出すだけでエラーは上げない（`pkg_ctl_common.sql:145-164`）。
5. 例外部は `WHEN OTHERS THEN ROLLBACK; PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM); RAISE;`。`FAIL_RUN`（異常終了）は `CTL_JOB_RUN` を状態 `'E'` にし、`CTL_ERROR_LOG`（エラーログ）とログファイルにも書く。`FAIL_RUN` 自身の失敗は握りつぶす（`pkg_ctl_common.sql:168-193`）。`RAISE` で元のエラーがそのまま呼び出し元に上がる。

`v_run_id` が NULL のとき（1 の失敗）、4 と 5 は `RUN_ID = NULL` の更新になり、`CTL_JOB_RUN` の行は 1 行も更新されない【事実】（`pkg_ctl_common.sql:158,180`）。登録する行の `INS_RUN_ID`（登録実行ID）は全部の表で `NOT NULL` なので（`ddl/04_dwh.sql:130,166,193,221,253,353,386`）、`v_run_id` を登録する文は `NOT NULL` の違反でエラーになる。その後どうなるかは各節の「エラーのときの動き」に書く。

### 3.1 PKG_DWH_LOAN_CONTRACT.RUN（公開）

- **目的**: 融資システムから毎日全件で届く貸出契約を、`DWH_LOAN_CONTRACT`（貸出契約）に最新の状態で反映する（見出し `pkg_dwh_loan_contract.sql:5-6`）。ロールバック領域を抑えるため、取扱店ごとに確定する（見出し `:10,14`）。
- **呼び出し元**: ジョブ `D06_010`（貸出契約）→ `run_plsql.sh`（ジョブから PL/SQL のプログラムを呼ぶ共通のシェル）`PKG_DWH_LOAN_CONTRACT` → `PKG_DWH_LOAN_CONTRACT.RUN('D06_010')`。第 1 引数は環境変数 `JOB_ID`（ジョブの `env="JOB_ID=D06_010"`）で、無ければ `'MANUAL'`（`jobnet/CDWH_DAILY.txt:301-313`、`shell/run_plsql.sh:33,49,53-54`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id` | `VARCHAR2` | IN | ジョブID（実行管理に残すだけ） | 中身は確かめない。`START_RUN` が `SUBSTR(p_job_id, 1, 30)` で記録する（`pkg_ctl_common.sql:130`）。シェルが英数字と `_` の 1〜30 文字だけを通す（`shell/run_plsql.sh:40-43`） |

- **処理の流れ**:
  1. 共通の骨組みの 1・2（`:41-42`）。
  2. 入力件数: `STG_LN_CONTRACT` の当日分の行数を `v_in_cnt` に数える（`:43-46`）。
  3. 当日分の `STG_LN_CONTRACT` の取扱店番 `BRANCH_CD` を重ねずに取り出し、店番の昇順にくり返す（`SELECT DISTINCT BRANCH_CD ... ORDER BY 1`、`:50-54`）。店ごとに、次の 4〜6 を入れ子のブロック（`:55-108`）で行う。
  4. `MERGE INTO DWH_LOAN_CONTRACT`（`:56-101`）。もとは、当日分で、その店の `STG_LN_CONTRACT` の行（`:73-75`）。型を変えた値を作る（`:58-72`。項目は `40-dataflow.md` の 2.1）。貸出番号 `LOAN_NO` で突き合わせ（`:77`）、
     - ある行は更新する（`:78-92`）。`LOAN_NO`・`INS_PROC_DATE`（登録処理日）・`INS_RUN_ID`（登録実行ID）は触らない。
     - 無い行は登録する（`:93-101`）。
  5. `MERGE` で当たった行数（更新と登録の和）を `v_out_cnt` に足し、成功した店の数 `v_branch_cnt` に 1 を足し、`COMMIT` する（`:102-104`）。
  6. 4・5 のどこかでエラーが起きたら、`WHEN OTHERS THEN NULL` で何もせずに次の店へ進む（`:105-107`）。記録も件数の加算もしない。
  7. ループの後、`PKG_CTL_COMMON.LOG_ERROR`（エラーログ（表とログファイルの両方に書く））に、重要度 `'I'`、コード `'LNC001'`、`'貸出契約を反映しました（<v_branch_cnt> 店、<v_out_cnt> 件）'` を渡す（`:110-111`）。
  8. `END_RUN(v_run_id, v_in_cnt, v_out_cnt)`（`:112`）。
- **業務の規則**:

  | 判定 | 条件 | 結果 | 根拠 |
  |---|---|---|---|
  | 完済日を入れるか | `STATUS_CD = '90'`（契約状態 90:完済。`ddl/03_stg.sql:124`） | `CLOSE_YMD` を `TO_DATE(…, 'YYYYMMDD')` にして入れる | `:70-71` |
  | 同上 | それ以外（`'10'`・`'99'`・NULL・ほかの値） | NULL を入れる。更新のときも NULL で上書きする | `:72,90` |
  | 条件変更フラグ | `RESTRUCT_FLG` が NULL | `'0'` を入れる（`DWH_LOAN_CONTRACT.RESTRUCT_FLG` は `NOT NULL`。`ddl/04_dwh.sql:125`） | `:68` |
  | 当日分に無い契約 | 前日までに入った契約が当日の `STG_LN_CONTRACT` に無い | 何もしない（消さず、状態も変えない）。`DWH_LOAN_CONTRACT` の定義は「最新状態（完済・取消を含む）」（`ddl/04_dwh.sql:138`） | `:56-101` に `DELETE` が無い |

  計算と丸めは無し。型の変換は `TO_DATE`（書式を明示）と `TO_NUMBER`（書式なし）と、`CUST_NO` の暗黙の変換（`STG_LN_CONTRACT.CUST_NO` は `VARCHAR2(10)`、`DWH_LOAN_CONTRACT.CUST_NO` は `NUMBER(10)`。`ddl/03_stg.sql:96`、`ddl/04_dwh.sql:116`）。詳しくは `40-dataflow.md` の 2.1。
- **トランザクション**: 店ごとに `COMMIT`（`:104`）。途中で止まったときは、それまでに成功した店の分が確定している。店のループの外でエラーになると、外側の例外部の `ROLLBACK`（`:115`）が戻すのは、まだ確定していない変更だけである。`START_RUN`・`END_RUN`・`LOG_ERROR`・`FAIL_RUN` は自律トランザクションで、この確定とは別に確定する（`pkg_ctl_common.sql:120,151,173,205`）。
- **エラーのときの動き**:

  | 段 | 受けるエラー | その後 |
  |---|---|---|
  | 内側（店ごと、`:55-108`） | 4・5 で起きたすべてのエラー（`WHEN OTHERS`）。例: 数字でない `CUST_NO`・`CONTRACT_AMT`・`RATE`・`REPAY_DAY` の変換、日付でない `*_YMD`、`STATUS_CD` が NULL（`DWH_LOAN_CONTRACT.STATUS_CD` は `NOT NULL`。`ddl/04_dwh.sql:126` と `ddl/03_stg.sql:106`）、`MST_BRANCH`（店舗マスタ）・`MST_PRODUCT`（融資商品マスタ）に無いコード（外部キー `ddl/04_dwh.sql:133-134`）、桁あふれ、同じ店の当日分に同じ `LOAN_NO` が 2 行、`v_run_id` が NULL のときの新規の行（3. の冒頭） | 何もせず次の店へ（`:105-107`）。その店の `MERGE` の変更は、文が失敗したので残らないと考えられる【推測】（製品の標準の動きとして、失敗した文の変更はその文の分だけ取り消されるため。参考資料に無い）。記録は何も残らない |
  | 外側（`RUN` 全体、`:40-117`） | `GET_PROC_DATE` の `-20001`、件数の `SELECT`、店のカーソルの読み出しで起きたエラー。`START_RUN`・`LOG_ERROR`・`END_RUN` は自分でエラーを握りつぶすので、ここへは来ない | `ROLLBACK` → `FAIL_RUN` → `RAISE`（`:113-117`）。確定済みの店の分は残る |

  内側で握りつぶすので、失敗した店があっても `RUN` は正常に終わり、`END_RUN` で `CTL_JOB_RUN` は `'N'`（正常）になり、`sqlplus` は `EXIT 0` で 0 を返し、ジョブ `D06_010` は正常終了になる【事実】（`shell/run_plsql.sh:73,78-80`、`jobnet/CDWH_DAILY.txt:310-312`、`jp1-unit-definition.md` の「終了コードの判定」）。後続の `D06_020`〜`D06_060` も動く。失敗した店が分かる手がかりは、`LNC001` の店の数と当日分の店の数の差、`CTL_JOB_RUN` の `IN_CNT`（入力件数）と `OUT_CNT`（出力件数）の差だけである（5. の #1）。
- **再実行**: 同じ処理日で流し直すと、当日分を全部もう一度 `MERGE` する。同じ値で更新されるので行は重ならず、`UPD_TS`（更新日時）だけが変わる。`INS_PROC_DATE`・`INS_RUN_ID` は最初に登録した回の値のまま残る。前の回に失敗した店は、原因が直っていれば反映される【事実】（`:56-101`）。

### 3.2 PRC_DWH_LOAN_BALANCE（単独）

- **目的**: 当日分の貸出残高を作業表に作り、`DWH_LOAN_BALANCE_DAILY`（貸出残高日次）の当日パーティションと入れ替える（見出し `prc_dwh_loan_balance.sql:5-6`）。再実行しても当日分が入れ替わるだけで二重にならない作り（見出し `:10-11`）。
- **呼び出し元**: ジョブ `D06_020`（貸出残高）→ `run_plsql.sh` `PRC_DWH_LOAN_BALANCE` → `PRC_DWH_LOAN_BALANCE('D06_020')`（`jobnet/CDWH_DAILY.txt:314-326`、`shell/run_plsql.sh:55-56`）。先行は `D06_010`（`jobnet/CDWH_DAILY.txt:296`）。
- **引数と戻り値**: `p_job_id`（`VARCHAR2`、IN、ジョブID）。扱いは 3.1 と同じ（`:16-18`）。
- **処理の流れ**:
  1. 共通の骨組みの 1・2（`:29-30`）。
  2. `EXECUTE IMMEDIATE 'TRUNCATE TABLE DWH_LOAN_BALANCE_WK'` で作業表 `DWH_LOAN_BALANCE_WK`（貸出残高（交換用作業表））を空にする（`:34`）。文は定数（動的 SQL だが組み立てる値は無い）。
  3. 当日分の `STG_LN_BALANCE` の行数を `v_in_cnt` に、基準日 `BASE_YMD` が `TO_CHAR(v_proc_date, 'YYYYMMDD')` と違う行の数を `v_diff_cnt` に数える（`:38-42`）。
  4. `v_diff_cnt > 0` なら `RAISE_APPLICATION_ERROR(-20111, '貸出残高の基準日が処理日と一致しません（<件数> 件）')`（`:43-46`）。
  5. `INSERT /*+ APPEND */ INTO DWH_LOAN_BALANCE_WK`（`:50-65`）。もとは当日分の `STG_LN_BALANCE` の全行。項目は `40-dataflow.md` の 2.2。
  6. 登録した行数を `v_out_cnt` に入れ、`COMMIT`（`:66-67`）。
  7. `PKG_PARTITION_UTIL.ENSURE_PARTITION('DWH_LOAN_BALANCE_DAILY', v_proc_date)`（パーティションの確保。`:71`）。中身は `LOCK TABLE DWH_LOAN_BALANCE_DAILY PARTITION FOR (DATE '<処理日>') IN SHARE MODE` を実行する（`pkg_partition_util.sql:74-82`）。見出しのコメントは「指定日のパーティションを作らせる（インターバル）」（`pkg_partition_util.sql:20`）で、`DWH_LOAN_BALANCE_DAILY` は 1 日ごとのインターバル・パーティション表（`ddl/04_dwh.sql:170-171`）。この文で当日のパーティションが作られる【推測】（コメントによる。製品の動きは参考資料に無い）。
  8. `PKG_PARTITION_UTIL.EXCHANGE_FOR('DWH_LOAN_BALANCE_DAILY', v_proc_date, 'DWH_LOAN_BALANCE_WK')`（パーティションの交換。`:72`）。中身は `ALTER TABLE DWH_LOAN_BALANCE_DAILY EXCHANGE PARTITION FOR (DATE '<処理日>') WITH TABLE DWH_LOAN_BALANCE_WK INCLUDING INDEXES WITHOUT VALIDATION`（`pkg_partition_util.sql:102-112`）。作業表の行が当日パーティションの行になり、それまで当日パーティションにあった行が作業表に移る【推測】（交換という文の意味から。`WITHOUT VALIDATION` なので、行の基準日がそのパーティションの範囲かは確かめられない）。パーティションが無いエラー（ORA-02149）のときは、`LOG_ERROR` に「パーティションなし（交換省略）」と書いて、エラーにせずに戻る（`pkg_partition_util.sql:113-116`）。
  9. `END_RUN(v_run_id, v_in_cnt, v_out_cnt)`（`:73`）。
- **業務の規則**:

  | 判定 | 条件 | 結果 | 根拠 |
  |---|---|---|---|
  | 基準日の取り違え | 当日分に `BASE_YMD` が処理日（`YYYYMMDD`）と違う行が 1 行以上ある | `-20111` で止める。作業表は 2 で空になったまま、日次の表は変わらない | `:38-46` |
  | 同上 | 当日分が 0 行 | `SUM` が NULL を返し、`NULL > 0` は真にならないので止まらない。0 行の作業表と交換し、当日パーティションは空になる（5. の #8） | `:39,43` |
  | 元金残高・未収利息の空欄 | `PRINCIPAL_BAL`・`ACCRUED_INT` が NULL | 0 にする（`DWH_LOAN_BALANCE_WK` の列は `NOT NULL`。`ddl/04_dwh.sql:187-188`） | `:56-57` |

  計算と丸めは無し。
- **トランザクション**: 2 の `TRUNCATE` と 8 の交換は DDL なので、実行の前に暗黙に確定し、正常に終われば後にも確定する【事実】（`product-behavior.md` の「Oracle の SQL と PL/SQL」）。6 で作業表の登録を確定する。7 の `LOCK TABLE` の表ロックは、8 の DDL の前の暗黙の確定で外れる【推測】（製品の標準の動きとして）。途中で止まったときに確定している範囲:

  | 止まった所 | 作業表 | 日次の表の当日パーティション |
  |---|---|---|
  | 2 より前 | 前回の交換で移った行のまま | 変わらない |
  | 3〜5（`-20111` を含む） | 空（2 で確定） | 変わらない |
  | 7・8 | 当日分（6 で確定） | 変わらない【推測】（交換が失敗したため） |
  | 9 | 前の当日パーティションの行【推測】 | 当日分に入れ替わっている |

- **エラーのときの動き**: 例外部は共通の骨組みの 5（`:74-78`）。`-20111`、変換のエラー（数字でない残高、日付でない `*_YMD`）、当日分に同じ `LOAN_NO` が 2 行（作業表の主キー `PK_DWH_LOAN_BALANCE_WK`、`ddl/04_dwh.sql:195`）、`v_run_id` が NULL（作業表の `INS_RUN_ID` は `NOT NULL`）、DDL のエラーは、どれも呼び出し元に上がり、`sqlplus` が 8 で終わり、ジョブは異常終了になる【事実】（`shell/run_plsql.sh:65,89-91`、`product-behavior.md` の「SQL*Plus」）。ただし交換のときの ORA-02149 だけは `EXCHANGE_FOR` の中で握りつぶされ、正常終了になる（5. の #7）。
- **再実行**: 同じ処理日で流し直すと、作業表を空にして作り直し、当日パーティションと入れ替える。日次の表の当日分は新しい内容に置き換わり、行は重ならない【推測】（8 の交換の読み方による）。前の当日分は作業表に移り、次の回の 2 で消える。

### 3.3 PRC_DWH_REPAY_RESULT（単独）

- **目的**: 当日分の返済実績を型変換して `DWH_REPAY_RESULT`（返済実績）に蓄積する。入金額が空欄の項目は 0 円とする（見出し `prc_dwh_repay_result.sql:5-6,10`）。
- **呼び出し元**: ジョブ `D06_030`（返済実績）→ `run_plsql.sh` `PRC_DWH_REPAY_RESULT` → `PRC_DWH_REPAY_RESULT('D06_030')`（`jobnet/CDWH_DAILY.txt:327-339`）。先行は `D06_010`、後続は `D06_040`（`jobnet/CDWH_DAILY.txt:297-298`）。
- **引数と戻り値**: `p_job_id`（`VARCHAR2`、IN、ジョブID）。扱いは 3.1 と同じ（`:16-18`）。
- **処理の流れ**:
  1. 共通の骨組みの 1・2（`:26-27`）。
  2. 当日分の `STG_LN_REPAY_RESULT` の行数を `v_in_cnt` に数える（`:28-31`）。
  3. `INSERT INTO DWH_REPAY_RESULT ... SELECT ... FROM STG_LN_REPAY_RESULT WHERE PROC_DATE = v_proc_date`（`:35-53`）。前に入れた行を消す文は無い。項目は `40-dataflow.md` の 2.4。
  4. 登録した行数を `v_out_cnt` に入れ、`COMMIT`（`:54-55`）。
  5. `END_RUN(v_run_id, v_in_cnt, v_out_cnt)`（`:56`）。
- **業務の規則**: 入金元金・入金利息・入金損害金が NULL なら 0 にする（`:43-45`。`DWH_REPAY_RESULT` の 3 列は `NOT NULL`、`ddl/04_dwh.sql:246-248`）。当日分が 0 行でも止めずに 0 行を登録して正常に終わる（0 件の確かめが無い。`:28-56`）。計算と丸めは無し。
- **トランザクション**: 4 の `COMMIT` 1 回。登録は 1 つの文なので、途中で止まったときは何も残らないか、全部が確定しているかのどちらかである。
- **エラーのときの動き**: 例外部は共通の骨組みの 5（`:57-61`）。変換のエラー（数字でない `SCHED_NO`・金額、日付でない `PAY_YMD`）と `v_run_id` が NULL のときの `NOT NULL` 違反は、呼び出し元に上がり、ジョブは異常終了になる。`DWH_REPAY_RESULT` には主キーも一意の制約も無いので（`ddl/04_dwh.sql:241-259`）、同じ行を重ねて登録してもエラーにならない。
- **再実行**: 同じ処理日で流し直すと、当日分をもう一度そのまま追加する。消してから入れる処理が無く、主キーも無いので、当日分の返済実績が 2 重になる【事実】（`:35-53`、`ddl/04_dwh.sql:241-259`）。引き継ぎ資料は「プログラムは同じ処理日で流し直してよい作りにしています」と書くが（引き継ぎ資料による。`docs/README.md:161`）、このプロシージャはそうなっていない（5. の #4）。

### 3.4 PRC_DWH_REPAY_SCHEDULE（単独）

- **目的**: 返済予定（前後 3 か月分）を反映し、返済実績の合計から回次ごとの入金済額・未収額・完済フラグを求める（見出し `prc_dwh_repay_schedule.sql:5-7`）。入金済額・未収額は約定日が処理日 + 31 日以内の回だけ計算し直す。未収額は `PKG_DELINQ_CALC`（延滞日数・延滞区分計算）が延滞の判定に使う（見出し `:11-12`）。
- **呼び出し元**: ジョブ `D06_040`（返済予定・未収）→ `run_plsql.sh` `PRC_DWH_REPAY_SCHEDULE` → `PRC_DWH_REPAY_SCHEDULE('D06_040')`（`jobnet/CDWH_DAILY.txt:340-352`）。先行は `D06_030`（`jobnet/CDWH_DAILY.txt:298`）。
- **引数と戻り値**: `p_job_id`（`VARCHAR2`、IN、ジョブID）。扱いは 3.1 と同じ（`:17-19`）。
- **処理の流れ**:
  1. 共通の骨組みの 1・2（`:28-29`）。
  2. 当日分の `STG_LN_REPAY_SCHED` の行数を `v_in_cnt` に数える（`:30-33`）。
  3. 1 回目の `MERGE INTO DWH_REPAY_SCHEDULE`（`:37-62`）。もとは当日分の `STG_LN_REPAY_SCHED` の全行（`:39-45`）。貸出番号 `LOAN_NO` と回次 `SCHED_NO` で突き合わせ（`:47`）、
     - ある行は、約定日・約定元金・約定利息・更新処理日・更新日時を更新する（`:48-53`）。入金済額などは触らない。
     - 無い行は登録する。入金済元金・入金済利息・未収額・完済フラグは NULL で登録する（`:54-62`）。
     当たった行数を `v_sched_cnt` に入れる（`:63`）。
  4. 2 回目の `MERGE INTO DWH_REPAY_SCHEDULE`（`:67-92`）。もとの行は次のとおり作る（`:69-84`）。
     - `DWH_REPAY_RESULT` を `LOAN_NO`・`SCHED_NO` ごとにまとめ、`PAY_PRINCIPAL` の合計を `PAID_P`、`PAY_INTEREST` の合計を `PAID_I` とする。入金日や処理日で絞らず、表の全部の行を数える（`:75-80`）。
     - `DWH_REPAY_SCHEDULE` のうち約定日 `DUE_DATE <= v_proc_date + 31` の回（3 で登録・更新した行を含む）に、上のまとめを `LEFT JOIN` で付ける（`:74-83`）。約定日の下限は無いので、過去の回は全部対象になる。
     - 未収 `UNPAID` = （約定元金 + 約定利息）−（`PAID_P` + `PAID_I`）（`:73`）。
     `LOAN_NO`・`SCHED_NO` で突き合わせ（`:85`）、入金済元金・入金済利息・未収額・完済フラグ・更新処理日・更新日時を更新する（`:86-92`）。登録はしない。当たった行数を `v_paid_cnt` に入れる（`:93`）。
  5. `COMMIT`（`:94`）。
  6. `LOG_ERROR` に、重要度 `'I'`、コード `'RPS001'`、`'返済予定を反映しました（予定 <v_sched_cnt> 件、入金済額の再計算 <v_paid_cnt> 件）'` を渡す（`:95-97`）。
  7. `END_RUN(v_run_id, v_in_cnt, v_sched_cnt)`（`:98`）。出力件数は 1 回目の `MERGE` の行数で、2 回目の行数は入らない。
- **業務の規則**:

  計算（ソースの順のとおり。丸めは無い。金額はどれも `NUMBER(15)` の整数の円。`ddl/04_dwh.sql:213-217,246-247`）:
  1. 入金済元金 `PAID_P` = その回の `DWH_REPAY_RESULT.PAY_PRINCIPAL`（入金元金）の合計（`:77`）。
  2. 入金済利息 `PAID_I` = その回の `DWH_REPAY_RESULT.PAY_INTEREST`（入金利息）の合計（`:78`）。`PAY_PENALTY`（入金損害金）は足さない。
  3. 未収額 = `(SCHED_PRINCIPAL + SCHED_INTEREST) - (PAID_P + PAID_I)`（`:73`）。
  4. 完済フラグ（判定は下の表。`:90`）。

  | 回の状態 | `PAID_PRINCIPAL`・`PAID_INTEREST` | `UNPAID_AMT` | `FULLY_PAID_FLG` | 根拠 |
  |---|---|---|---|---|
  | 約定日が処理日 + 31 日以内で、返済実績が 1 行以上ある。未収 > 0 | 合計 | 正の値 | `'0'` | `:73,77-78,90` |
  | 同上で、未収 ≦ 0（ちょうど入金、または入金のほうが多い） | 合計 | 0 か負の値（負のまま入る） | `'1'` | 同上 |
  | 約定日が処理日 + 31 日以内で、返済実績が 1 行も無い | NULL（`LEFT JOIN` で合わない） | NULL（NULL を含む引き算） | `'0'`（`NULL <= 0` は真にならず `ELSE`） | `:73,75-82,90` |
  | 約定日が処理日 + 31 日より後 | 2 回目の `MERGE` で触らない。新しく登録した回は NULL、前から有る回は前の値のまま | 同左 | 同左 | `:60,83` |

  - 3 行目の NULL について: 後続の `PKG_DELINQ_CALC` は、約定日を過ぎた回のうち `UNPAID_AMT > 0` の回だけを延滞の計算に使う（`pkg_delinq_calc.sql:76-78,140-142`）。`NULL > 0` は真にならないので、返済実績が 1 行も無い回は延滞の計算から外れる（5. の #3）。
  - 当日の `STG_LN_REPAY_SCHED` に無くなった回（前後 3 か月の外に出た回、回次が変わった回）は消さない（`:37-62` に `DELETE` が無い）。
- **トランザクション**: 3 と 4 を 5 の `COMMIT` 1 回で確定する。途中で止まったときは、どちらの `MERGE` も残らない。
- **エラーのときの動き**: 例外部は共通の骨組みの 5（`:99-103`）。変換のエラー、当日分に同じ `LOAN_NO`・`SCHED_NO` の行が 2 行（1 回目の `MERGE` で同じ行を 2 回更新しようとしてエラーになると考えられる【推測】。製品の標準の動きとして）、`v_run_id` が NULL で新しい回を登録するとき（`INS_RUN_ID` は `NOT NULL`）は、呼び出し元に上がり、ジョブは異常終了になる。
- **再実行**: 同じ処理日で流し直すと、1 回目の `MERGE` は同じ値で更新し、2 回目は `DWH_REPAY_RESULT` の今の合計から計算し直すので、このプロシージャだけでは値は変わらない【事実】。ただし `DWH_REPAY_RESULT` が 2 重になっていれば（3.3 の再実行）、入金済額は 2 倍で計算される（5. の #4）。

### 3.5 PRC_DWH_COLLATERAL（単独）

- **目的**: 毎日全件で届く担保を `DWH_COLLATERAL`（担保）に最新の状態で反映し、当日分に無い担保（解除済み）を消す（見出し `prc_dwh_collateral.sql:5-7`）。
- **呼び出し元**: ジョブ `D06_050`（担保）→ `run_plsql.sh` `PRC_DWH_COLLATERAL` → `PRC_DWH_COLLATERAL('D06_050')`（`jobnet/CDWH_DAILY.txt:353-365`）。先行は `D06_010`（`jobnet/CDWH_DAILY.txt:299`）。
- **引数と戻り値**: `p_job_id`（`VARCHAR2`、IN、ジョブID）。扱いは 3.1 と同じ（`:16-18`）。
- **処理の流れ**:
  1. 共通の骨組みの 1・2（`:27-28`）。
  2. 当日分の `STG_LN_COLLATERAL` の行数を `v_in_cnt` に数える（`:32-35`）。
  3. 0 行なら `RAISE_APPLICATION_ERROR(-20132, 'STG_LN_COLLATERAL に当日分がありません')`（`:36-38`）。受信が無いまま全件を消さないため（コメント `:30`）。
  4. `MERGE INTO DWH_COLLATERAL`（`:42-76`）。もとは当日分の全行（`:44-54`）。担保番号 `COLLATERAL_NO` で突き合わせ（`:56`）、ある行は更新し（`:57-67`。`COLLATERAL_NO`・`INS_PROC_DATE`・`INS_RUN_ID` は触らない）、無い行は登録する（`:68-76`）。当たった行数を `v_merge_cnt` に入れる（`:77`）。
  5. `DELETE FROM DWH_COLLATERAL`。当日分の `STG_LN_COLLATERAL` に同じ担保番号が無い行を消す（`NOT EXISTS`、`:81-85`）。消した行数を `v_del_cnt` に入れる（`:86`）。
  6. `COMMIT`（`:87`）。
  7. `LOG_ERROR` に、重要度 `'I'`、コード `'COL001'`、`'担保を反映しました（反映 <v_merge_cnt> 件、削除 <v_del_cnt> 件）'` を渡す（`:88-89`）。
  8. `END_RUN(v_run_id, v_in_cnt, v_merge_cnt + v_del_cnt)`（`:90`）。
- **業務の規則**: 評価額・先順位債権額は円、順位は数値に変換する（見出し `:11`、`:48-51`）。当日分が 1 行でもあれば、残りの担保は当日分に無いものとして消す（受け取った行が全件かは、このプロシージャでは確かめない。5. の #13）。計算と丸めは無し。
- **トランザクション**: 4 と 5 を 6 の `COMMIT` 1 回で確定する。途中で止まったときは、どちらも残らない。
- **エラーのときの動き**: 例外部は共通の骨組みの 5（`:91-95`）。`-20132`、変換のエラー、`MST_COLLATERAL_TYPE`（担保種類マスタ）に無い担保種類コード（外部キー `ddl/04_dwh.sql:356`）、当日分に同じ担保番号が 2 行（【推測】は 3.4 と同じ）、`v_run_id` が NULL で新しい担保を登録するときは、呼び出し元に上がり、ジョブは異常終了になる。`DWH_COLLATERAL` を参照する外部キーは `ddl/` に無いので、5 の削除が外部キーで止まることは無い【事実】（`ddl/` の `FOREIGN KEY` を検索した結果）。
- **再実行**: 同じ処理日で流し直すと、同じ値で更新し、消す行は 0 になる。行は重ならない【事実】。

### 3.6 PRC_DWH_GUARANTEE（単独）

`PRC_DWH_COLLATERAL`（3.5）と同じ並びの処理で、表と列、エラー番号、ログのコードが違う。書かれたかたまりが 2 つだけなので型は作らず（`rules-design.md` の「同じ形のかたまりが並ぶ処理」）、1 行ずつ見比べた違いを挙げる。

- **目的**: 毎日全件で届く保証を `DWH_GUARANTEE`（保証）に最新の状態で反映し、当日分に無い保証を消す（見出し `prc_dwh_guarantee.sql:5-7`）。保証人区分は 1:保証会社 2:個人 3:法人で、保全配分で使うのは保証会社の保証だけだが、絞るのは `PRC_COLLATERAL_ALLOC`（保全配分）の側である（見出し `:11-12`）。このプロシージャは区分で絞らない（`:45-55`）。
- **呼び出し元**: ジョブ `D06_060`（保証）→ `run_plsql.sh` `PRC_DWH_GUARANTEE` → `PRC_DWH_GUARANTEE('D06_060')`（`jobnet/CDWH_DAILY.txt:366-378`）。先行は `D06_010`（`jobnet/CDWH_DAILY.txt:300`）。
- **引数と戻り値**: `p_job_id`（`VARCHAR2`、IN、ジョブID）（`:17-19`）。
- **処理の流れ**（3.5 の手順の番号で対応させる）:

  | 3.5 の手順 | `PRC_DWH_COLLATERAL` | `PRC_DWH_GUARANTEE` | 違い |
  |---|---|---|---|
  | 1 | `:27-28` | `:28-29` | 無し |
  | 2 | `STG_LN_COLLATERAL` を数える（`:32-35`） | `STG_LN_GUARANTEE` を数える（`:33-36`） | 表だけ |
  | 3 | `-20132`（`:36-38`） | `-20133, 'STG_LN_GUARANTEE に当日分がありません'`（`:37-39`） | 番号と文言だけ |
  | 4 | 担保番号で `MERGE`、型の変換 4 列（`:42-77`） | 保証番号 `GUARANTEE_NO` で `MERGE`、型の変換 3 列（金額 1、日付 2）（`:43-78`） | 表と列（`40-dataflow.md` の 2.7）。更新しない列（キー・`INS_PROC_DATE`・`INS_RUN_ID`）は同じ |
  | 5 | `NOT EXISTS` で消す（`:81-86`） | `NOT EXISTS` で消す（`:82-87`） | 表と列だけ。条件の数と向きは同じ |
  | 6 | `COMMIT`（`:87`） | `COMMIT`（`:88`） | 無し |
  | 7 | `'COL001'`、`'担保を反映しました…'`（`:88-89`） | `'GUA001'`、`'保証を反映しました…'`（`:89-90`） | コードと文言だけ |
  | 8 | `v_merge_cnt + v_del_cnt`（`:90`） | `v_merge_cnt + v_del_cnt`（`:91`） | 無し |
  | 例外部 | `:91-95` | `:92-96` | 無し |

  見比べた結果、表と列の名前、エラー番号、文言、ログのコードのほかに違いは無い。
- **業務の規則**: 保証金額は円、保証開始日・保証終了日は日付に変換する（`:50,52-53`）。`DWH_GUARANTEE` には外部キーが無い（`ddl/04_dwh.sql:374-389`）。ほかは 3.5 と同じ。
- **トランザクション**、**エラーのときの動き**、**再実行**: 3.5 と同じ（外部キーのエラーが無いことだけが違う）。

## 4. 確認した点

| 項目 | 結果 |
|---|---|
| トランザクション | `RUN` は店ごとに `COMMIT`（`pkg_dwh_loan_contract.sql:104`）。`PRC_DWH_LOAN_BALANCE` は `TRUNCATE`（`:34`）・`COMMIT`（`:67`）・交換の DDL（`pkg_partition_util.sql:109-112`）の 3 か所で確定。ほかの 4 本は最後に 1 回（`prc_dwh_repay_result.sql:55`、`prc_dwh_repay_schedule.sql:94`、`prc_dwh_collateral.sql:87`、`prc_dwh_guarantee.sql:88`）。例外部はどれも `ROLLBACK`。`SAVEPOINT` は無し。この組には `PRAGMA AUTONOMOUS_TRANSACTION` は無いが、呼び出し先の `PKG_CTL_COMMON` の 4 本は自律トランザクション（`pkg_ctl_common.sql:120,151,173,205`）。確定を呼び出し元に任せている所は無い（どれも自分で確定し、`run_plsql.sh` の `EXIT 0` の前に確定し終わっている。`shell/run_plsql.sh:73`） |
| 例外 | 6 本とも `WHEN OTHERS` で `ROLLBACK` → `FAIL_RUN` → `RAISE`。上げ直さない所は `RUN` の店ごとの `WHEN OTHERS THEN NULL`（`pkg_dwh_loan_contract.sql:105-107`）の 1 か所（5. の #1）。呼び出し先で握りつぶす所: `START_RUN`・`END_RUN`・`FAIL_RUN`・`LOG_ERROR`（`pkg_ctl_common.sql:136-140,160-163,189-192,251-254`）、`EXCHANGE_FOR` の ORA-02149（`pkg_partition_util.sql:113-116`）。`RAISE_APPLICATION_ERROR` は `-20111`（`prc_dwh_loan_balance.sql:44`）、`-20132`（`prc_dwh_collateral.sql:37`）、`-20133`（`prc_dwh_guarantee.sql:38`）。例外部の無い `SELECT INTO` は件数の `SELECT COUNT(*)` だけで、集計なので `NO_DATA_FOUND`・`TOO_MANY_ROWS` は起きない。`GET_PROC_DATE` の `SELECT INTO` は `NO_DATA_FOUND` だけを `-20001` にし、`TOO_MANY_ROWS` は捕まえない（`pkg_ctl_common.sql:70-77`。`CTL_PROC_DATE` の主キーは見ていないので、起き得るかは確かめていない）。入れ子のブロックは `RUN` の店ごとの 1 段だけ（3.1 の表）。明示カーソルは無し |
| 状態 | パッケージ変数は無し。初期化部も無し（2.） |
| 再帰 | 無し。6 本とも、自分自身やこの組のほかのものを呼ばない |
| 動的 SQL | `PRC_DWH_LOAN_BALANCE` の `EXECUTE IMMEDIATE 'TRUNCATE TABLE DWH_LOAN_BALANCE_WK'`（`:34`。定数）。呼び出し先の `PKG_PARTITION_UTIL` が、引数の表名（定数 `c_daily_tab`・`c_work_tab`、`prc_dwh_loan_balance.sql:21-22`）と処理日から `LOCK TABLE` と `ALTER TABLE ... EXCHANGE PARTITION` を組み立てて実行する（`pkg_partition_util.sql:58,80-81,109-112`）。先の表は `DWH_LOAN_BALANCE_DAILY` と `DWH_LOAN_BALANCE_WK` |
| 暗黙の動作 | (1) `STG_LN_CONTRACT.CUST_NO`（`VARCHAR2(10)`）を `DWH_LOAN_CONTRACT.CUST_NO`（`NUMBER(10)`）に入れるので文字から数値への暗黙の変換が起き、先頭のゼロが消え、数字でない値はエラーになる（`pkg_dwh_loan_contract.sql:59,79,98`、`ddl/03_stg.sql:96`、`ddl/04_dwh.sql:116`。5. の #5）。(2) `TO_NUMBER` は書式なしで、小数点の文字はセッションの `NLS_NUMERIC_CHARACTERS` で決まる。`batch.env` は `NLS_LANG=JAPANESE_JAPAN.AL32UTF8`（`shell/batch.env:19`）で、小数点は `.` になると考えられる【推測】（製品の標準の動きとして）。小数のある項目は `RATE` だけ（`pkg_dwh_loan_contract.sql:65`。5. の #6）。(3) `TO_DATE` はどれも書式 `'YYYYMMDD'` を明示しており、`NLS_DATE_FORMAT` には頼らない。(4) 日付を文字にするのは `TO_CHAR(v_proc_date, 'YYYYMMDD')`（`prc_dwh_loan_balance.sql:39`）で書式を明示。(5) NULL: `NVL` で 0 や `'0'` にする所（`pkg_dwh_loan_contract.sql:68`、`prc_dwh_loan_balance.sql:56-57`、`prc_dwh_repay_result.sql:43-45`、`prc_dwh_repay_schedule.sql:42-43`）。`LEFT JOIN` で合わない回の未収額が NULL になる所（`prc_dwh_repay_schedule.sql:73`。5. の #3）。`SUM` が 0 行で NULL を返し、基準日の確かめを通る所（`prc_dwh_loan_balance.sql:39,43`）。(6) `SYSDATE` は使わず、処理日 `v_proc_date` と、更新日時の `SYSTIMESTAMP` だけ |
| 計算 | 丸めは無し。計算は `PRC_DWH_REPAY_SCHEDULE` の合計と引き算だけ（`:73,77-78`）。桁: `SUM` の結果を `NUMBER(15)` に入れる（`ddl/04_dwh.sql:215-217`）。返済実績の 1 回分の合計が 15 桁を超えることは考えにくいが、あふれればエラー。`RATE` は `VARCHAR2(9)` から `NUMBER(7,5)`（整数部 2 桁）に入れるので、100 以上はエラー、小数 6 桁目以降は丸められる（`ddl/03_stg.sql:102`、`ddl/04_dwh.sql:122`）。`REPAY_DAY` は `VARCHAR2(2)` → `NUMBER(2)`、金額は `VARCHAR2(15)` → `NUMBER(15)` で、桁は合う。数値を文字にする書式は無し |
| 問い合わせの書き方 | `CONNECT BY`・`UNION` は無し。`WITH` 句は無し。`LEFT JOIN` は `PRC_DWH_REPAY_SCHEDULE` の 1 か所（`:75-82`）。`MERGE` の `USING` に、更新先と同じ `DWH_REPAY_SCHEDULE` を読む所がある（`:67,74`）。通らない処理・コメントにされた処理は無し |
| 性能と排他 | `BULK COLLECT`・`FORALL` は無し。`RUN` は店の数だけ `MERGE` と `COMMIT` をくり返し、店の一覧を読むカーソルを開いたまま確定する（`pkg_dwh_loan_contract.sql:50-108`）。`PRC_DWH_LOAN_BALANCE` は `INSERT /*+ APPEND */`（`:50`）と `LOCK TABLE ... IN SHARE MODE`（`pkg_partition_util.sql:80-81`）。`PRC_DWH_REPAY_SCHEDULE` の 2 回目の `MERGE` は、`DWH_REPAY_RESULT` の全行（10 年保存。`ddl/04_dwh.sql:260`）を毎回まとめ、約定日が処理日 + 31 日以内の全部の回（下限なし）を毎日更新する（`:75-83`）。見出しは「約定日が近い回に限定（処理時間短縮）」と書くが（`:15`）、過去の回はすべて対象に残る。`FOR UPDATE`・`NOWAIT` は無し。`D06_020`・`D06_030`・`D06_050`・`D06_060` は同時に動く可能性があるが（`jobnet/CDWH_DAILY.txt:296-300`）、書く表は互いに重ならない |
| 権限と外とのやり取り | `AUTHID` の指定は 6 本とも無し（`pkg_dwh_loan_contract.sql:16,25`、各プロシージャの `CREATE OR REPLACE PROCEDURE` の行）。DB リンク、`UTL_FILE`、`UTL_HTTP`、`DBMS_SCHEDULER`、メールは、この組には無し。ログファイルへの書き出しは呼び出し先の `LOG_ERROR` が行う（`pkg_ctl_common.sql:233-243`、ディレクトリオブジェクト `DIR_CDWH_LOG`、`:59`。中身は `PKG_CTL_COMMON` の設計書の範囲）。トリガー・シノニム・ビュー・マテリアライズドビュー・一時テーブルは、この組が読み書きする表には無い（`ddl/03_stg.sql`・`ddl/04_dwh.sql` の該当する表の定義） |
| 起動シェル | 6 本とも `run_plsql.sh`。`sqlplus -s -L $CONNECT_STR` で接続し（`shell/run_plsql.sh:63`。`CONNECT_STR` は同じファイルの `:24` に平文で書かれた接続文字列で、値は写さない。`batch.env` のウォレットは使わない）、`WHENEVER OSERROR EXIT 8`・`WHENEVER SQLERROR EXIT 8 ROLLBACK`・`ALTER SESSION SET CURRENT_SCHEMA = CDWH` の後で `BEGIN <呼び出し文>; END;`、最後に `EXIT 0`（`:64-73`）。PL/SQL のエラーは `WHENEVER SQLERROR` で 8 になり、取り消して終わる【事実】（`product-behavior.md` の「SQL*Plus」）。0 以外のとき、ログに接続エラーの文字があれば 12、無ければ 8 を返す（`:78-91`）。`SERVEROUTPUT ON` なので、`DBMS_OUTPUT` の行（呼び出し先が失敗したときの文言）は `/cdwh/log/<プログラムID>_<日時>.log` に入る（`:59,63,66`） |
| ジョブ（JP1） | `JN_D06_DWH_LOAN`（融資統合）の 6 ジョブ。`D06_010` の後に `D06_020`・`D06_030`・`D06_050`・`D06_060`、`D06_030` の後に `D06_040`（`jobnet/CDWH_DAILY.txt:296-300`）。どれも `jd=cod; wth=0; tho=4;` で、0 が正常、1〜4 が警告、5 以上が異常【事実】（`jobnet/CDWH_DAILY.txt:310-312` ほか、`jp1-unit-definition.md` の「終了コードの判定」）。`run_plsql.sh` が返すのは 0・8・12 なので、警告は無い。`abr=`・`ha=` は無し。`etm=120` は参考資料に無いパラメーターで意味は【不明】（5. の #12）。異常終了すると、`JN_D06_DWH_LOAN` は異常になり後続の `JN_D08_DELINQ` は動かない【事実】（`jobnet/CDWH_DAILY.txt:41`、`jp1-unit-definition.md` の「終わり方と、後続・リカバリー・リトライ」）。`R_JN_D06_DWH_LOAN`（異常通知、`ty=rj`）が `notify.sh JN_D06_DWH_LOAN` を呼ぶが、`ty=rj` の動きは【不明】（`jobnet/CDWH_DAILY.txt:51,704-711`、棚卸しの 2.） |

## 5. 人の判断が要る所

| # | 種類 | 内容 | 根拠 | 確かめる相手・資料 |
|---:|---|---|---|---|
| 1 | 不具合の可能性 | `PKG_DWH_LOAN_CONTRACT.RUN` は、店ごとの `MERGE` で起きたエラーを `WHEN OTHERS THEN NULL` で捨てて次の店へ進む。その店の当日の契約は 1 件も反映されず（変更が残らないのは【推測】。3.1）、`CTL_ERROR_LOG` にもログにも何も残らず、`CTL_JOB_RUN` は正常、ジョブ `D06_010` は正常終了になり、後続の `D06_020`〜`D06_060` と `JN_D08_DELINQ` 以降も前日の契約のまま動く。気づける手がかりは `LNC001` の店の数と `IN_CNT`・`OUT_CNT` の差だけで、日次終了確認 `day_end.sh` は `STATUS <> 'N'` だけを数える（棚卸しの 3.）ので拾わない。エラーになる例は 3.1 の表（変換、`STATUS_CD` の NULL、店舗・商品マスタに無いコード、同じ貸出番号の 2 行など） | `pkg_dwh_loan_contract.sql:55-108,110-112`、`ddl/04_dwh.sql:126,133-134` | 業務の担当（失敗した店を飛ばして続けるのが意図か）、運用担当（店の数の確かめ方） |
| 2 | 不具合の可能性 | `START_RUN` が失敗すると、エラーを上げずに NULL を返す。`RUN` はそのまま進み、新しい契約の登録では `INS_RUN_ID`（`NOT NULL`）に NULL を入れてエラーになるが、#1 の握りつぶしで店ごと捨てられる。その結果、新しい契約がある店はすべて反映されず、`END_RUN`・`FAIL_RUN` も `RUN_ID = NULL` で `CTL_JOB_RUN` を更新しないまま、ジョブは正常終了になる。ほかの 5 本では、行を登録する所でエラーになり異常終了する（新しい担保・保証・回が無い日の `PRC_DWH_COLLATERAL`・`PRC_DWH_GUARANTEE`・`PRC_DWH_REPAY_SCHEDULE` は、更新だけなのでエラーにならず正常に終わり、実行の記録だけが残らない） | `pkg_ctl_common.sql:136-140`、`pkg_dwh_loan_contract.sql:41,100,105-107`、`ddl/04_dwh.sql:130` | 運用担当、`PKG_CTL_COMMON` の担当 |
| 3 | 不具合の可能性 | `PRC_DWH_REPAY_SCHEDULE` は、返済実績が 1 行も無い回の入金済額・未収額を NULL にし、完済フラグを `'0'` にする。後続の `PKG_DELINQ_CALC` は `UNPAID_AMT > 0` の回だけを延滞の計算に使うので、約定日を過ぎても 1 円も入金の無い回は延滞として数えられない【推測】（`PKG_DELINQ_CALC` の当該の行だけを読んだ判断。延滞の計算全体は読んでいない）。同じ `PKG_DELINQ_CALC` は入金済額には `NVL(…, 0)` を付けており、入金済額の NULL は想定している | `prc_dwh_repay_schedule.sql:73,75-82,90`、`pkg_delinq_calc.sql:74-78,140-142` | 業務の担当（延滞管理）、`PKG_DELINQ_CALC` の担当 |
| 4 | 不具合の可能性 | `PRC_DWH_REPAY_RESULT` を同じ処理日で流し直すと、当日分の返済実績が 2 重に登録される（消す処理も主キーも無い）。続く `PRC_DWH_REPAY_SCHEDULE` は全行を合計するので入金済額が 2 倍になり、未収額が減り、完済フラグが誤って `'1'` になり得る。引き継ぎ資料は「プログラムは同じ処理日で流し直してよい作りにしています」と書いており（引き継ぎ資料による）、資料のとおりなら食い違う。受信ファイル `ln_repay_result.dat` は HULFT の登録モードが `TRANSMODE=MOD`（既存ファイルへの追加）である | `prc_dwh_repay_result.sql:35-53`、`ddl/04_dwh.sql:241-259`、`prc_dwh_repay_schedule.sql:75-80`、`docs/README.md:161`、`data/hulft/hulft_rcv.prm:106` | 運用担当（再実行の手順。2 重になったときの直し方）、業務の担当 |
| 5 | 不具合の可能性 | `DWH_LOAN_CONTRACT.CUST_NO` だけが `NUMBER(10)` で、受信の `CUST_NO` は `VARCHAR2(10)`。引き継ぎ資料は「顧客番号は 10 桁の文字列（先頭ゼロあり）」と書く（引き継ぎ資料による）。入れるときに暗黙に数値へ変わり、先頭のゼロが消える。数字でない文字があればエラーになり、#1 により店ごと捨てられる。ほかの表の `CUST_NO`（`DWH_COLLATERAL` など）は `VARCHAR2(10)` のまま入る | `pkg_dwh_loan_contract.sql:59,79,98`、`ddl/03_stg.sql:96`、`ddl/04_dwh.sql:116,344`、`docs/README.md:46` | DBA・業務の担当（定義の意図。結合する側の扱い） |
| 6 | 不明 | `TO_NUMBER(c.RATE)` は書式なしなので、受信の適用金利（「%、小数点以下5桁」）がどう書かれているか（小数点つきか、小数点を省いた 5 桁つきの整数か）で入る値が変わる。小数点つきなら、小数点の文字はセッションの設定で決まる（`NLS_LANG=JAPANESE_JAPAN.AL32UTF8` なら `.` と考えられる【推測】）。制御ファイルとレイアウトが渡されていないので決められない | `pkg_dwh_loan_contract.sql:65`、`ddl/03_stg.sql:102,120`、`shell/batch.env:19` | 融資システムの担当（ファイルのレイアウト）、DBA |
| 7 | 不具合の可能性 | `EXCHANGE_FOR` は、当日のパーティションが無いエラー（ORA-02149）を「パーティションなし（交換省略）」と `LOG_ERROR` に書くだけで握りつぶす。そのとき `PRC_DWH_LOAN_BALANCE` は正常に終わり、作業表の当日分は日次の表に入らない。直前の `ENSURE_PARTITION` で当日のパーティションが作られるなら、ふつうは起きない【推測】（3.2 の 7） | `pkg_partition_util.sql:113-116`、`prc_dwh_loan_balance.sql:71-73` | `PKG_PARTITION_UTIL` の担当、DBA |
| 8 | 業務の意図 | `PRC_DWH_LOAN_BALANCE` は、当日分の `STG_LN_BALANCE` が 0 行でも止まらず（基準日の確かめは `SUM` が NULL になり通る）、0 行の作業表と交換して当日の残高を空にし、正常に終わる。担保・保証は 0 行で止める（`-20132`・`-20133`）のに対し、残高には 0 行の確かめが無い。後続（延滞の集計、顧客別与信、延滞先日報、月末残高）は空の当日残高を読む | `prc_dwh_loan_balance.sql:38-46,50-72`、`prc_dwh_collateral.sql:36-38` | 業務の担当、運用担当（受信の件数照合 `D03_030` でどこまで防げるか） |
| 9 | 業務の意図 | `PKG_DWH_LOAN_CONTRACT.RUN` は、全件ファイルに無くなった契約を消さず、状態も変えない（担保・保証は消す）。融資システム側で消えた契約は、最後に届いた状態のまま `DWH_LOAN_CONTRACT` に残る。表の定義は「最新状態（完済・取消を含む）」 | `pkg_dwh_loan_contract.sql:56-101`、`ddl/04_dwh.sql:138`、`prc_dwh_collateral.sql:81-85` | 業務の担当、融資システムの担当（完済・取消の契約も全件ファイルに載り続けるか） |
| 10 | 業務の意図 | `PRC_DWH_REPAY_SCHEDULE` は、当日の返済予定（前後 3 か月分）に無くなった回を消さない。条件変更で回次が変わったり減ったりしたとき、古い回が残り、約定日を過ぎると未収のある回として扱われ得る。また、入金済額は約定日が処理日 + 31 日以内の回だけ計算し直すので、それより先の回への前払いは、その回が 31 日以内に入るまで入金済額に出ない | `prc_dwh_repay_schedule.sql:37-62,83` | 業務の担当、融資システムの担当（回次の付け直しの有無） |
| 11 | 業務の意図 | 未収額は約定元金と約定利息だけから計算し、入金損害金は含めない。入金が多いと未収額は負の値のまま入り、完済フラグは `'1'` になる | `prc_dwh_repay_schedule.sql:73,77-78,90` | 業務の担当（延滞管理） |
| 12 | 不明 | `D06_010`〜`D06_060` の `etm=120` は参考資料に無いパラメーターで、意味と、超えたときの終わり方が分からない（引き継ぎ資料は「実行打ち切り時間」と書く。引き継ぎ資料による）。`R_JN_D06_DWH_LOAN`（`ty=rj`）の動きも参考資料に無い | `jobnet/CDWH_DAILY.txt:308,704-711`、棚卸しの 2.2 | JP1 の運用担当 |
| 13 | 不明 | `PRC_DWH_COLLATERAL`・`PRC_DWH_GUARANTEE` は、当日分が 1 行でもあれば、残りを全部消す。受け取った行が全件そろっているかは、この 2 本では確かめず、前の件数照合（`D03_030`、`PKG_FILE_RECV_CHECK`）に頼っている【推測】。照合がトレーラの件数との比較なら、途中で切れたファイルでもトレーラが合えば通る | `prc_dwh_collateral.sql:36-38,81-85`、`prc_dwh_guarantee.sql:37-39,82-86`、`shell/load_loan.sh:52-58` | 運用担当、`PKG_FILE_RECV_CHECK` の担当 |
| 14 | 不明 | STG_ の 6 表への取り込み方（同じ処理日で取り込み直したときに前の行を消すか、追加するか）が、制御ファイルが渡されていないので分からない。追加なら、当日分に同じキーの行が重なり、`RUN` は店ごと捨て（#1）、残高は主キー違反で異常終了、返済予定・担保・保証は `MERGE` のエラーで異常終了、返済実績は 2 重に登録される | `shell/load_loan.sh:61-65`、棚卸しの 1.（制御ファイルが無い） | 運用担当、`load_loan.sh` の担当 |

件数: 不具合の可能性 6（#1・2・3・4・5・7）、業務の意図 4（#8・9・10・11）、不明 4（#6・12・13・14）、計 14。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 5「貸出の統合」） |
