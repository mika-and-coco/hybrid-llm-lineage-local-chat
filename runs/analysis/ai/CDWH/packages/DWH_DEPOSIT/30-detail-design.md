# DWH_DEPOSIT 詳細設計書

> 対象: まとまり 6「預金の統合」。`PRC_DWH_DEPOSIT_BALANCE`（`plsql/prc_dwh_deposit_balance.sql`、68 行）、`PRC_DWH_DEPOSIT_TXN`（`plsql/prc_dwh_deposit_txn.sql`、121 行）。どちらも単独のプロシージャで、仕様部は無い。根拠は「ファイル名:行番号」。
> 表記: 【事実】/【推測】/【不明】/【データ】。
> 関連: 概要は `10-overview.md`、機能の単位の説明は `20-basic-design.md`、項目の移送と編集は `40-dataflow.md`。

## 1. サブプログラムの一覧

| 名前 | 公開 / 非公開 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `PRC_DWH_DEPOSIT_BALANCE`（預金残高日次反映） | 単独 | `PROCEDURE` | 当日分の `STG_ACC_BALANCE`（預金残高（受信））のうち解約日の無い口座を、`DWH_DEPOSIT_BALANCE`（預金残高日次）の当日パーティションを切り捨ててから入れる | ジョブ `D07_010`（預金残高）→ `run_plsql.sh` | `plsql/prc_dwh_deposit_balance.sql:15-66` |
| `PRC_DWH_DEPOSIT_TXN`（入出金明細蓄積） | 単独 | `PROCEDURE` | 当日分の `STG_ACC_TXN`（入出金明細（受信））と同じキーの行を `DWH_DEPOSIT_TXN`（入出金明細）から消し、取引金額が数値の行を入れ、数値でない行を `CTL_ERROR_LOG`（エラーログ）に記録する | ジョブ `D07_020`（入出金明細）→ `run_plsql.sh` | `plsql/prc_dwh_deposit_txn.sql:18-119` |

本数: 公開 0、非公開 0、単独 2、計 2。

## 2. パッケージの状態

パッケージに入っていない単独のプロシージャ 2 本なので、パッケージ変数、型、パッケージのカーソル、初期化部は無い【事実】。各プロシージャの中で宣言している定数と変数は次のとおり（呼ぶたびに初期値から始まる）。

| 変数・定数 | 型と初期値 | 意味 | 設定する所 | 読む所 |
|---|---|---|---|---|
| `PRC_DWH_DEPOSIT_BALANCE.c_program_id` | `CONSTANT VARCHAR2(30) := 'PRC_DWH_DEPOSIT_BALANCE'` | プログラムID | `plsql/prc_dwh_deposit_balance.sql:19` | `:26` |
| `PRC_DWH_DEPOSIT_BALANCE.c_table_name` | `CONSTANT VARCHAR2(30) := 'DWH_DEPOSIT_BALANCE'` | パーティション操作の対象の表名 | `:20` | `:35-36` |
| `PRC_DWH_DEPOSIT_BALANCE.v_run_id` | `NUMBER`（初期値なし） | 実行ID | `:26` | `:53,60,64` |
| `PRC_DWH_DEPOSIT_BALANCE.v_proc_date` | `DATE`（初期値なし） | 処理日 | `:27` | `:31,35,36,44,51,52,56` |
| `PRC_DWH_DEPOSIT_BALANCE.v_in_cnt` | `NUMBER := 0` | 入力件数 | `:28-31` | `:60` |
| `PRC_DWH_DEPOSIT_BALANCE.v_out_cnt` | `NUMBER := 0` | 出力件数 | `:58` | `:60` |
| `PRC_DWH_DEPOSIT_TXN.c_program_id` | `CONSTANT VARCHAR2(30) := 'PRC_DWH_DEPOSIT_TXN'` | プログラムID | `plsql/prc_dwh_deposit_txn.sql:22` | `:33,81` |
| `PRC_DWH_DEPOSIT_TXN.c_err_code` | `CONSTANT VARCHAR2(10) := 'TXN001'` | 除外のエラーコード | `:23` | `:84,106,110` |
| `PRC_DWH_DEPOSIT_TXN.c_err_msg` | `CONSTANT VARCHAR2(100) := '取引金額が数値でないため取り込みませんでした'` | 除外のメッセージ | `:24` | `:85,106` |
| `PRC_DWH_DEPOSIT_TXN.c_log_max` | `CONSTANT PLS_INTEGER := 100` | ログに 1 行ずつ出す上限 | `:25` | `:104` |
| `PRC_DWH_DEPOSIT_TXN.v_run_id` | `NUMBER`（初期値なし） | 実行ID | `:33` | `:66,80,106,110,113,117` |
| `PRC_DWH_DEPOSIT_TXN.v_proc_date` | `DATE`（初期値なし） | 処理日 | `:34` | `:38,46,64,65,69,89,100` |
| `PRC_DWH_DEPOSIT_TXN.v_in_cnt` | `NUMBER := 0` | 入力件数 | `:35-38` | `:113` |
| `PRC_DWH_DEPOSIT_TXN.v_del_cnt` | `NUMBER := 0` | 削除件数【推測】（名前と `SQL%ROWCOUNT` を入れる所から） | `:47` | どこからも読まない【事実】（5. の #10） |
| `PRC_DWH_DEPOSIT_TXN.v_out_cnt` | `NUMBER := 0` | 出力件数 | `:72` | `:113` |
| `PRC_DWH_DEPOSIT_TXN.v_reject_cnt` | `NUMBER := 0` | 除外件数【推測】（名前と、除外行の `INSERT` の件数を入れる所から） | `:92` | `:97,111` |

呼び出し先の `PKG_CTL_COMMON`（実行管理共通）が持つパッケージ変数 `g_run_id`・`g_program_id` は、このまとまりの動きに関係する。`START_RUN`（実行開始）が `g_program_id` にプログラムID を入れ、`g_run_id` をいったん NULL にしてから、行を入れて確定できたときだけ実行ID を入れる（`plsql/pkg_ctl_common.sql:123-124,134`）。`LOG_ERROR`（エラーログ（表とログファイルの両方に書く））は、実行ID が渡されなければ `g_run_id` を、プログラムID はいつも `g_program_id` を使う（`plsql/pkg_ctl_common.sql:214,216`）。`PKG_PARTITION_UTIL`（パーティション操作共通）が実行ID を渡さずに `LOG_ERROR` を呼ぶ記録（3.1 の手順 4・5）は、この値で実行ID とプログラムID が決まる【事実】。

## 3. サブプログラムの詳細

### 3.1 PRC_DWH_DEPOSIT_BALANCE（単独）

- **目的**: 勘定系から毎日全件で届く預金残高を、口座ごとの日次残高として `DWH_DEPOSIT_BALANCE`（預金残高日次）の当日パーティションに入れる。解約済み（解約日あり）の口座は入れない。当日パーティションを切り捨ててから入れるので、同じ処理日で流し直せる（見出しのコメント。`plsql/prc_dwh_deposit_balance.sql:4-11`）。
- **呼び出し元**: ジョブネット `JN_D07_DWH_ACC`（預金統合）のジョブ `D07_010`（預金残高）→ `run_plsql.sh`（ジョブから PL/SQL のプログラムを呼ぶ共通のシェル）。JP1 の定義は `sc="/cdwh/bin/run_plsql.sh"`、`prm="PRC_DWH_DEPOSIT_BALANCE"`、`env="JOB_ID=D07_010"`（`jobnet/CDWH_DAILY.txt:390-392`）。シェルは `$1` をプログラムID とし、環境変数 `JOB_ID`（無ければ `'MANUAL'`）を 1 番目の引数にして `PRC_DWH_DEPOSIT_BALANCE('D07_010')` を組み立て、`sqlplus` の無名ブロックで呼ぶ（`shell/run_plsql.sh:31-33,49,55-56,69-71`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id` | `VARCHAR2` | IN | ジョブID【推測】（`START_RUN` の `p_job_id` に渡し、`CTL_JOB_RUN.JOB_ID`（ジョブID）に入る） | 中身を検査しない。`START_RUN` で 30 文字に切り詰めて入る（`plsql/pkg_ctl_common.sql:130`）。シェル側で `^[A-Za-z0-9_]{1,30}$` に合わなければ呼ぶ前に 8 で終わる（`shell/run_plsql.sh:40-43`） |

  戻り値は無い（`PROCEDURE`）。

- **処理の流れ**:
  1. `PKG_CTL_COMMON.START_RUN`（実行開始）に `c_program_id` と `p_job_id` を渡し、実行ID を `v_run_id` に受け取る（`plsql/prc_dwh_deposit_balance.sql:26`）。`START_RUN` は自律トランザクションで `CTL_JOB_RUN`（実行管理）に状態 `'R'` の行を入れて確定し、失敗すると例外を外に出さずに NULL を返す（`plsql/pkg_ctl_common.sql:120,126-140`）。
  2. `PKG_CTL_COMMON.GET_PROC_DATE`（処理日）で `CTL_PROC_DATE.PROC_DATE`（処理日）を `v_proc_date` に受け取る（`:27`）。行が無ければ -20001 の例外になる（`plsql/pkg_ctl_common.sql:75-77`）。
  3. `STG_ACC_BALANCE` のうち `PROC_DATE = v_proc_date` の行を数えて `v_in_cnt` に入れる（`:28-31`）。解約日の有無にかかわらず数える。
  4. `PKG_PARTITION_UTIL.ENSURE_PARTITION`（パーティションの確保）に `'DWH_DEPOSIT_BALANCE'` と `v_proc_date` を渡す（`:35`）。中で `LOCK TABLE DWH_DEPOSIT_BALANCE PARTITION FOR (DATE '<処理日>') IN SHARE MODE` を組み立て、文を `LOG_ERROR` に重要度 `'I'`・コード `'PRT001'` で記録してから `EXECUTE IMMEDIATE` で流す（`plsql/pkg_partition_util.sql:58,63-70,80-81`）。この文で当日のパーティションが作られる（インターバル・パーティション）と、部品のコメントは書いている（`plsql/pkg_partition_util.sql:20`）。パーティションが作られることは製品の標準の動きとして考えられる【推測】（参考資料に無い）。
  5. `PKG_PARTITION_UTIL.TRUNCATE_FOR`（パーティションの切り捨て）に同じ値を渡す（`:36`）。中で `ALTER TABLE DWH_DEPOSIT_BALANCE TRUNCATE PARTITION FOR (DATE '<処理日>') UPDATE INDEXES` を、同じく記録してから流す（`plsql/pkg_partition_util.sql:92-93`）。パーティションが無いエラー（ORA-02149）だけは捕まえて、重要度 `'I'` の記録を残して戻る（`plsql/pkg_partition_util.sql:94-97`）。
  6. `STG_ACC_BALANCE` から `PROC_DATE = v_proc_date` かつ `CLOSE_YMD IS NULL` の行を選び、`INSERT /*+ APPEND */` で `DWH_DEPOSIT_BALANCE` に 1 口座 1 行で登録する（`:40-57`）。並び順の指定は無い。項目は `40-dataflow.md` の 2.1。
  7. 登録した行数（`SQL%ROWCOUNT`）を `v_out_cnt` に入れ（`:58`）、確定する（`:59`）。
  8. `PKG_CTL_COMMON.END_RUN`（正常終了）に `v_run_id`、`v_in_cnt`、`v_out_cnt` を渡す（`:60`）。`CTL_JOB_RUN` の状態を `'N'` にし、件数を入れる（自律トランザクション。`plsql/pkg_ctl_common.sql:151-159`）。
- **業務の規則**:

  | 判定 | 条件 | 結果 | 根拠 |
  |---|---|---|---|
  | 当日分か | `STG_ACC_BALANCE.PROC_DATE = 処理日` | 当日分だけを数え、入れる | `:31,56` |
  | 解約済みか | `CLOSE_YMD`（解約日（YYYYMMDD））が NULL | NULL なら入れる。NULL でなければ入れない（行が作られない。残高 0 の行にもならない） | `:57` |
  | 残高の値 | `BALANCE`（残高（円））を `TO_NUMBER` で数値にし、NULL なら 0 | 数値にできない文字なら、文全体がエラーになる（行を飛ばす作りではない） | `:49` |

  - `CLOSE_YMD` に空白だけが入っている場合に NULL になるかは、取り込みの制御ファイル（渡されていない）次第で【不明】（5. の #13）。
  - 入力件数 `v_in_cnt` は解約済みの口座を含み、出力件数 `v_out_cnt` は含まない。したがって `CTL_JOB_RUN` の入力件数と出力件数の差は、解約日のある行の数になる【事実】（`:28-31,56-58`）。
  - 当日分の `STG_ACC_BALANCE` が 0 件でも、パーティションを切り捨てた後に 0 件を入れて正常に終わる【事実】（`:35-60` に件数の判定が無い）。件数の照合は前のジョブ `D04_030`（`PKG_FILE_RECV_CHECK`（受信ファイル件数照合））が行う（`output/CDWH/01-inventory.md` の 3.）。
  - 計算は無い（丸めも無い）。`TO_NUMBER` の結果を `NUMBER(15)` の列に入れるので、小数があれば列の桁に合わせて丸められると考えられる【推測】（製品の標準の動きとして。参考資料に無い）。
- **トランザクション**:
  - 手順 4 の `LOCK TABLE` は確定しない。手順 5 の `TRUNCATE` は DDL なので、実行の前に暗黙に確定し、エラー無く終われば後にも確定する（`product-behavior.md` の「Oracle の SQL と PL/SQL」）。切り捨ては後ろの `ROLLBACK` では戻らない【事実】（同）。
  - 手順 6 の登録は手順 7 の `COMMIT` で確定する（`:59`）。
  - 途中で止まったときに確定している範囲: 手順 5 より前なら、`DWH_DEPOSIT_BALANCE` は変わらない。手順 5 の後、手順 7 より前なら、当日パーティションは空のまま残る（登録は取り消される）。手順 7 の後なら、当日分は入っている。
  - `START_RUN`・`END_RUN`・`LOG_ERROR` の記録は自律トランザクションで、この処理の確定や取り消しにかかわらず残る（`plsql/pkg_ctl_common.sql:120,151,205`）。
- **エラーのときの動き**:

  | 段 | 受けるエラー | その後 | 呼び出し元に伝わるか |
  |---|---|---|---|
  | 本体のブロック（`:25-65`） | すべて（`WHEN OTHERS`） | `ROLLBACK` → `PKG_CTL_COMMON.FAIL_RUN`（異常終了（エラーログにも残す））に `v_run_id` と `SQLERRM` を渡す → `RAISE` で上げ直す（`:61-65`） | 伝わる。`sqlplus` の `WHENEVER SQLERROR EXIT 8 ROLLBACK` が働き 8 で終わる（`shell/run_plsql.sh:65`、`product-behavior.md` の「SQL*Plus」）。シェルは接続エラーの文字がログに無ければ 8 を返す（`shell/run_plsql.sh:84-91`）。JP1 は `wth=0; tho=4;` なので異常終了【事実】（`jobnet/CDWH_DAILY.txt:395-397`、`jp1-unit-definition.md`） |
  | `TRUNCATE_FOR` の中（`plsql/pkg_partition_util.sql:94-97`） | ORA-02149 だけ | 記録を残して戻り、手順 6 へ進む | 伝わらない（ほかのエラーは本体へ伝わる） |

  - `FAIL_RUN` は `CTL_JOB_RUN` を状態 `'E'` にし、メッセージの先頭が `ORA-` なら先頭 9 文字を、そうでなければ `'FAIL'` をエラーコードにして、`LOG_ERROR` に重要度 `'E'` で記録する。`FAIL_RUN` 自身の失敗は外に出さない（`plsql/pkg_ctl_common.sql:176-192`）。
  - `START_RUN` が失敗して `v_run_id` が NULL のとき、手順 6 で 1 行でも入れようとすると、`INS_RUN_ID`（登録実行ID）が `NOT NULL` なので文がエラーになる【事実】（`ddl/04_dwh.sql:416`）。このときは手順 5 の切り捨てが確定した後なので、当日パーティションは空になる。`FAIL_RUN` は `RUN_ID = NULL` を更新するので 1 行も当たらず、`CTL_JOB_RUN` に異常の記録は残らない（`plsql/pkg_ctl_common.sql:176-180`）（5. の #2）。
  - 手順 2 で処理日が取れないとき（-20001）は、`START_RUN` もその中の `GET_PROC_DATE` で失敗して NULL を返しているので（`plsql/pkg_ctl_common.sql:130,136-140`）、同じく `CTL_JOB_RUN` に記録は残らず、`CTL_ERROR_LOG` に実行ID が NULL の行だけが残る【事実】（`plsql/pkg_ctl_common.sql:124,214`）。
- **再実行**: 同じ処理日で流し直すと、手順 5 で当日パーティションを切り捨ててから入れ直すので、同じ内容になり、重ならない【事実】（`:35-57`。見出しのコメントも同じ。`:11`）。引き継ぎ資料も「同じ処理日で流し直してよい作り」としている（引き継ぎ資料による。`docs/README.md:161`）。`CTL_JOB_RUN` には実行ごとに新しい行が増え、`CTL_ERROR_LOG` とエラーログファイルには手順 4・5 の記録（重要度 `'I'`）が実行ごとに足される【事実】。

### 3.2 PRC_DWH_DEPOSIT_TXN（単独）

- **目的**: 勘定系から毎日届く当日分の入出金明細を `DWH_DEPOSIT_TXN`（入出金明細）に蓄積する。取引金額が数値にならない行は入れずに、エラーログ（重要度 W、コード TXN001）に記録する。再実行に備え、`STG_ACC_TXN` にあるキー（取引日・口座番号・取引通番）の行を先に消してから入れる（見出しのコメント。`plsql/prc_dwh_deposit_txn.sql:4-13`）。
- **呼び出し元**: ジョブネット `JN_D07_DWH_ACC`（預金統合）のジョブ `D07_020`（入出金明細）→ `run_plsql.sh`。JP1 の定義は `prm="PRC_DWH_DEPOSIT_TXN"`、`env="JOB_ID=D07_020"`（`jobnet/CDWH_DAILY.txt:403-405`）。シェルが `PRC_DWH_DEPOSIT_TXN('D07_020')` を組み立てて呼ぶ（`shell/run_plsql.sh:31-33,49,55-56,69-71`）。`D07_010` と `D07_020` は `ar=` で結ばれておらず、同時に動く可能性がある（`jobnet/CDWH_DAILY.txt:384-385`、`jp1-unit-definition.md`）。2 本が書く表は `CTL_JOB_RUN`・`CTL_ERROR_LOG` のほかは重ならない【事実】。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id` | `VARCHAR2` | IN | ジョブID【推測】（3.1 と同じ） | 3.1 と同じ |

  戻り値は無い（`PROCEDURE`）。

- **処理の流れ**:
  1. `START_RUN` に `c_program_id` と `p_job_id` を渡し、実行ID を `v_run_id` に受け取る（`plsql/prc_dwh_deposit_txn.sql:33`）。
  2. `GET_PROC_DATE` で処理日を `v_proc_date` に受け取る（`:34`）。
  3. `STG_ACC_TXN` のうち `PROC_DATE = v_proc_date` の行を数えて `v_in_cnt` に入れる（`:35-38`）。取引金額の正しさにかかわらず数える。
  4. `DWH_DEPOSIT_TXN` から、(`TXN_DATE`, `ACC_NO`, `TXN_SEQ`) が、当日分の `STG_ACC_TXN` の (`TO_DATE(TXN_YMD, 'YYYYMMDD')`, `ACC_NO`, `TXN_SEQ`) のどれかと一致する行を削除する（`:42-46`）。取引金額が数値でない行のキーも削除の対象に入る【事実】（副問い合わせに取引金額の条件が無い。`:44-46`）。`TXN_YMD` に日付にならない値があれば、`TO_DATE` で文全体がエラーになる。削除した行数を `v_del_cnt` に入れる（`:47`）が、どこでも使わない。
  5. 当日分の `STG_ACC_TXN` のうち、`TXN_AMT IS NOT NULL` かつ `VALIDATE_CONVERSION(TXN_AMT AS NUMBER) = 1` の行を、`DWH_DEPOSIT_TXN` に 1 明細 1 行で登録する（`:51-71`）。並び順の指定は無い。項目は `40-dataflow.md` の 2.2。登録した行数を `v_out_cnt` に入れる（`:72`）。
  6. 当日分の `STG_ACC_TXN` のうち、`TXN_AMT IS NULL` または `VALIDATE_CONVERSION(TXN_AMT AS NUMBER) = 0` の行を、`CTL_ERROR_LOG` に 1 行ずつ直接登録する（重要度 `'W'`、コード `'TXN001'`）（`:76-91`）。項目は `40-dataflow.md` の 2.3。登録した行数を `v_reject_cnt` に入れる（`:92`）。
  7. 確定する（`:93`）。手順 4〜6 は 1 つのトランザクションで、ここで一度に確定する。
  8. `v_reject_cnt > 0` のときだけ（`:97`）、次を行う。
     - 手順 6 と同じ条件の行を `LOAD_SEQ`（取込レコード番号）の昇順に並べ、先頭 `c_log_max`（100）行を読むカーソルのループで（`:98-105`）、1 行ごとに `PKG_CTL_COMMON.LOG_ERROR` を重要度 `'W'`、コード `'TXN001'`、メッセージ `c_err_msg`、対象キー `'ACC_NO=' || ACC_NO || ' NAME=' || COUNTERPARTY_NAME || ' AMT=' || TXN_AMT` で呼ぶ（`:106-108`）。並び順は、どの 100 行を出すかを決めるのに使う。
     - ループの後に `LOG_ERROR` を 1 回、メッセージ `'取引金額が数値でない行を <v_reject_cnt> 件除外しました'`、対象キー NULL で呼ぶ（`:110-111`）。
     - `LOG_ERROR` は、`CTL_ERROR_LOG` への登録と、`DIR_CDWH_LOG`（ログ）の `cdwh_<処理日>.log`（エラーログファイル【推測】）への追記の両方を、自律トランザクションで行う（`plsql/pkg_ctl_common.sql:205,218-226,233-243`）。したがって先頭 100 行までは、手順 6 の行と合わせて `CTL_ERROR_LOG` に同じ内容が 2 行ずつ入る【事実】（5. の #1）。
  9. `END_RUN` に `v_run_id`、`v_in_cnt`、`v_out_cnt` を渡す（`:113`）。除外件数と削除件数は渡さない。
- **業務の規則**:

  | 判定 | 条件 | 結果 | 根拠 |
  |---|---|---|---|
  | 当日分か | `STG_ACC_TXN.PROC_DATE = 処理日` | 当日分だけを数え、消し、入れ、記録する | `:38,46,69,89,100` |
  | 取引金額が正しいか | `TXN_AMT IS NOT NULL` かつ `VALIDATE_CONVERSION(TXN_AMT AS NUMBER) = 1` | `DWH_DEPOSIT_TXN` に登録する | `:70-71` |
  | 取引金額が正しくないか | `TXN_AMT IS NULL` または `VALIDATE_CONVERSION(TXN_AMT AS NUMBER) = 0` | 登録せず、`CTL_ERROR_LOG` に記録する。先頭 100 行はエラーログファイルにも出す | `:90-91,101-104` |
  | 除外があったか | `v_reject_cnt > 0` | 手順 8 を行う。ジョブの終わり方は変わらない（正常） | `:97` |

  - 上の 2 つの条件は、NULL でない値について `VALIDATE_CONVERSION` が 1 か 0 を返すなら、当日分の行をちょうど 2 つに分ける。そのとき「登録した行数＋記録した行数＝入力件数」になる【推測】（`VALIDATE_CONVERSION` の戻り値は参考資料に無い。製品の標準の動きとして）。
  - 取引金額のほかに、`BALANCE_AFTER`（取引後残高（円））は検査せずに `TO_NUMBER` し（`:60`）、`TXN_YMD`（取引日（YYYYMMDD））も検査せずに `TO_DATE` する（`:44,55`）。数値・日付にならない値が 1 行でもあれば、手順 4 か 5 の文全体がエラーになり、例外部で取り消して異常終了する【事実】（5. の #5・#6）。
  - 取引金額が数値として通っても、`NUMBER(15)` の列に入らない値（指数表記で桁が大きいもの）は登録の文がエラーになると考えられる【推測】（製品の標準の動きとして。`ddl/04_dwh.sql:441`）（5. の #11）。
  - 計算は無い（丸めも無い）。
- **トランザクション**: 手順 4〜6 は手順 7 の `COMMIT` で一度に確定する（`:93`）。手順 7 より前に止まれば、例外部の `ROLLBACK` で削除も登録も取り消され、`DWH_DEPOSIT_TXN` は流す前のまま残る【事実】（`:115-116`）。手順 8 の記録は `LOG_ERROR` の自律トランザクションで、1 行ずつ確定する。手順 7 の後に止まったときは、`DWH_DEPOSIT_TXN` と手順 6 の記録は確定済みで、手順 8 の記録は止まるまでに書いた分だけ残る。
- **エラーのときの動き**:

  | 段 | 受けるエラー | その後 | 呼び出し元に伝わるか |
  |---|---|---|---|
  | 本体のブロック（`:32-118`） | すべて（`WHEN OTHERS`） | `ROLLBACK` → `FAIL_RUN`（`v_run_id`、`SQLERRM`）→ `RAISE`（`:114-118`） | 伝わる（3.1 と同じ。`sqlplus` は 8、シェルは 8、JP1 は異常終了） |
  | 手順 8 の `LOG_ERROR` の中（`plsql/pkg_ctl_common.sql:227-231,244-254`） | 表への記録の失敗、ファイルへの追記の失敗 | `DBMS_OUTPUT` に出して戻る（`run_plsql.sh` のログファイルに入る。`shell/run_plsql.sh:63,66`） | 伝わらない |

  - `START_RUN` が失敗して `v_run_id` が NULL のとき、手順 5 で 1 行でも登録しようとすると `INS_RUN_ID` の `NOT NULL`（`ddl/04_dwh.sql:448`）でエラーになり、手順 4 の削除ごと取り消されて異常終了する【事実】。登録する行が 0 件なら、エラーにならず正常に終わる（`CTL_ERROR_LOG.RUN_ID` は NULL を許すので手順 6 も通る。`ddl/02_ctl.sql:97`）（5. の #2）。
  - 当日分の `STG_ACC_TXN` に、同じ (取引日, 口座番号, 取引通番) の行が 2 行以上あり、どちらも取引金額が正しいと、`PK_DWH_DEPOSIT_TXN` に反して手順 5 がエラーになる【事実】（`ddl/04_dwh.sql:450`。`STG_ACC_TXN` には主キーも一意の制約も無い。`ddl/03_stg.sql:268-280`）（5. の #9）。
- **再実行**: 同じ処理日で流し直すと、手順 4 で当日分の `STG_ACC_TXN` のキーの行を消してから入れ直すので、`DWH_DEPOSIT_TXN` は重ならない【事実】（`:42-71`）。ただし次の点が起きる。
  - `CTL_ERROR_LOG` の除外の記録は消さないので、流すたびに同じ除外が足される（手順 6 と手順 8）【事実】（このプロシージャに `CTL_ERROR_LOG` を消す文は無い）（5. の #12）。
  - 前の回に正しい取引金額で入った行が、流し直したときの `STG_ACC_TXN` で取引金額が正しくなくなっていると、手順 4 で消され、手順 5 では入らない【事実】（5. の #14）。

## 4. 確認した点

| 項目 | 結果 |
|---|---|
| トランザクション | `PRC_DWH_DEPOSIT_BALANCE`: `TRUNCATE`（`PKG_PARTITION_UTIL.TRUNCATE_FOR` の動的 DDL）で暗黙の確定、`COMMIT` 1 か所（`plsql/prc_dwh_deposit_balance.sql:36,59`）。`PRC_DWH_DEPOSIT_TXN`: `COMMIT` 1 か所（`plsql/prc_dwh_deposit_txn.sql:93`）。どちらも例外部で `ROLLBACK`（`plsql/prc_dwh_deposit_balance.sql:63`、`plsql/prc_dwh_deposit_txn.sql:116`）。`SAVEPOINT` は無し。ループの中の確定は無し（手順 8 のループの中の `LOG_ERROR` は自律トランザクション）。`PRAGMA AUTONOMOUS_TRANSACTION` は 2 本には無く、呼ぶ `START_RUN`・`END_RUN`・`FAIL_RUN`・`LOG_ERROR` にある（`plsql/pkg_ctl_common.sql:120,151,173,205`）。確定を呼び出し元に任せている所は無し（`run_plsql.sh` の `EXIT 0` の時点で未確定の変更は無い） |
| 例外 | どちらも `WHEN OTHERS` で `ROLLBACK` → `FAIL_RUN` → `RAISE`（上げ直す）。握りつぶしは 2 本には無い。呼ぶ先の `TRUNCATE_FOR` が ORA-02149 を、`PKG_CTL_COMMON` の記録用の 4 本がすべてのエラーを握りつぶす（`plsql/pkg_partition_util.sql:94-97`、`plsql/pkg_ctl_common.sql:136-140,160-163,189-192,251-254`）。`START_RUN` が握りつぶして NULL を返した結果、本体が `NOT NULL` の違反で止まる経路がある（3.1・3.2 のエラー、5. の #2）。入れ子のブロックは 2 本には無い。明示カーソルは無し（手順 8 は暗黙カーソルの `FOR` ループで、抜けると閉じる）。`RAISE_APPLICATION_ERROR` は 2 本には無い（`GET_PROC_DATE` の -20001 が通り抜けうる）。例外部の無い `SELECT INTO` は `COUNT(*)` の 2 か所（`plsql/prc_dwh_deposit_balance.sql:28-31`、`plsql/prc_dwh_deposit_txn.sql:35-38`）で、行が無くても 1 行を返すので `NO_DATA_FOUND`・`TOO_MANY_ROWS` は起きない |
| 状態 | 2 本にパッケージ変数・初期化部は無し。呼ぶ先の `PKG_CTL_COMMON.g_run_id`・`g_program_id` が、`PKG_PARTITION_UTIL` の記録の実行ID とプログラムID を決める（2.） |
| 再帰 | 無し |
| 動的 SQL | 2 本には無い。呼ぶ先の `PKG_PARTITION_UTIL.ENSURE_PARTITION`・`TRUNCATE_FOR` が、表名 `'DWH_DEPOSIT_BALANCE'`（定数。`plsql/prc_dwh_deposit_balance.sql:20`）と処理日で `LOCK TABLE ...`・`ALTER TABLE ... TRUNCATE PARTITION FOR ...` を組み立てて流す（`plsql/pkg_partition_util.sql:80-81,92-93`） |
| 暗黙の動作 | 文字から数値への変換は `TO_NUMBER`（`plsql/prc_dwh_deposit_balance.sql:49`、`plsql/prc_dwh_deposit_txn.sql:59-60`）と `VALIDATE_CONVERSION`（`:71,91,102`）で書式を指定していない。小数点の文字はセッションの NLS の設定で決まる。`NLS_LANG=JAPANESE_JAPAN.AL32UTF8`（`shell/batch.env:19`）から小数点は `.` と考えられる【推測】。日付は `TO_DATE(TXN_YMD, 'YYYYMMDD')` で書式を指定している（`NLS_DATE_FORMAT` に頼らない）。数値を文字と連結する所: 対象キーの `TXN_AMT` は文字の列なので変換は無い。除外件数のメッセージ（`plsql/prc_dwh_deposit_txn.sql:111`）は整数を書式なしで文字にする。NULL: `BALANCE` は `NVL` で 0（`plsql/prc_dwh_deposit_balance.sql:49`）、`BALANCE_AFTER` は NULL のまま入る（`plsql/prc_dwh_deposit_txn.sql:60`、列は NULL を許す。`ddl/04_dwh.sql:442`）。対象キーの連結で NULL の列は空になる（`'AMT='` で終わる）。`CLOSE_YMD IS NULL`（`plsql/prc_dwh_deposit_balance.sql:57`）は空白の扱いが制御ファイル次第（5. の #13）。`SYSDATE` は使わず、日付はすべて処理日（`GET_PROC_DATE`）。`SYSTIMESTAMP` は `UPD_TS`・`LOG_TS` だけで、日付をまたいで動いても結果の行は変わらない |
| 計算 | 計算・丸めは無し。桁: `STG_ACC_BALANCE.BALANCE`・`STG_ACC_TXN.TXN_AMT`・`BALANCE_AFTER` は `VARCHAR2(15)`、入れ先は `NUMBER(15)`（`ddl/03_stg.sql:251,275-276`、`ddl/04_dwh.sql:412,441-442`）。15 文字の数字は 15 桁に収まるが、指数表記では収まらない値がありうる（5. の #11）。`KEY_INFO` は 400 文字で切る（`plsql/prc_dwh_deposit_txn.sql:86-87`。`LOG_ERROR` も 400 で切る。`plsql/pkg_ctl_common.sql:224,240`）。口座番号 10＋相手先名 120＋取引金額 15 と固定の文字 18 で 163 文字なので、切られない【事実】（`ddl/03_stg.sql:271,275,278`） |
| 問い合わせの書き方 | `CONNECT BY`・`WITH`・`UNION` は無し。2 つだけ同じ形の所を 1 行ずつ見比べた: (1) 手順 6 の除外の条件（`plsql/prc_dwh_deposit_txn.sql:89-91`）と手順 8 のカーソルの条件（`:100-102`）は同じ。違いは、手順 8 だけ `ORDER BY LOAD_SEQ` と `FETCH FIRST c_log_max ROWS ONLY` があること（`:103-104`）と、対象キーを `SUBSTR(..., 1, 400)` で切らずに渡すこと（`:107-108`。`LOG_ERROR` の中で 400 に切る）で、どちらも上の「業務の規則」のとおりの意図と読める。(2) 手順 5 の登録の条件（`:70-71`）と手順 6 の除外の条件（`:90-91`）は、互いに否定の形になっている。通らない処理（定数だけで成り立たない条件、コメントにした行）は無し |
| 性能と排他 | `BULK COLLECT`・`FORALL` は無し。登録は `INSERT ... SELECT` の一括。`PRC_DWH_DEPOSIT_BALANCE` はダイレクト・パスの `APPEND` ヒント（`plsql/prc_dwh_deposit_balance.sql:40`。取り込み側の見出しのコメントでは約 200 万行。`shell/load_acc.sh:26`）。`PRC_DWH_DEPOSIT_TXN` の削除は、当日分の `STG_ACC_TXN` を副問い合わせにした `IN`（`:42-46`）。`LOCK TABLE ... PARTITION FOR ... IN SHARE MODE`（`NOWAIT` も `WAIT` も無し）を `ENSURE_PARTITION` で取る（`plsql/pkg_partition_util.sql:80-81`）。ほかのセッションが当日パーティションに相いれないロックを持っていれば待ち続けると考えられる【推測】（製品の標準の動きとして）。このロックは手順 5 の `TRUNCATE` の暗黙の確定で外れると考えられる【推測】（同）。`SELECT ... FOR UPDATE` は無し。手順 8 のループは最大 100 回で、1 回ごとに自律トランザクションで確定し、ファイルを開いて閉じる（`plsql/pkg_ctl_common.sql:241-243`） |
| 権限と外とのやり取り | `AUTHID` の指定は無い（`plsql/prc_dwh_deposit_balance.sql:15-18`、`plsql/prc_dwh_deposit_txn.sql:18-21`）。定義者権限になると考えられる【推測】（製品の標準の動きとして）。実行権限は `CDWH_BATCH` に付与（`plsql/99_grant_exec.sql:33-34`）。`run_plsql.sh` は `CURRENT_SCHEMA = CDWH` にしてから呼ぶ（`shell/run_plsql.sh:68`）。DB リンク・`UTL_HTTP`・`DBMS_SCHEDULER`・`DBMS_LOCK`・メールは無し。`UTL_FILE` は 2 本には無く、呼ぶ先の `LOG_ERROR` がディレクトリオブジェクト `DIR_CDWH_LOG`（`/cdwh/log`。`ddl/00_directory.sql:12`）の `cdwh_<処理日>.log` を追記 `'a'` で開く（`plsql/pkg_ctl_common.sql:59,234,241`）。同じ名前のファイルがあれば後ろに足し、無ければ作ると考えられる【推測】（製品の標準の動きとして）。`/cdwh/log` のファイルは `purge_log.sh` が 90 日を過ぎると消す（`shell/purge_log.sh:22-25`、`shell/batch.env:50`）。トリガー・シノニム・ビュー・マテリアライズドビューは、このまとまりの表には無い（`output/CDWH/01-inventory.md` の 4.・6.）。一時テーブルは無い（DDL で確かめた。`ddl/03_stg.sql:244,268`、`ddl/04_dwh.sql:406,436`、`ddl/02_ctl.sql:95`）。レイアウトの資料は無し |
| 起動シェル | `run_plsql.sh`（`shell/run_plsql.sh:1-91`）。`batch.env` を読めなければ 8（`:21`）。接続は `sqlplus -s -L $CONNECT_STR`（`:63`）。`CONNECT_STR` はシェルの中に平文で書いた接続の利用者とパスワードで、共通ファイルのウォレットの別名を使っていない（`:24`。値は写さない）。終了コードは 0（正常）・8（SQL エラーほか）・12（接続できない）（`:78-91`）。シェルのログは `/cdwh/log/<プログラムID>_<日時>.log`（`:59`） |
| ジョブ（JP1） | `D07_010`・`D07_020`。どちらも `ty=j`、`jd=cod; wth=0; tho=4;`、`un="cdwhbat"`（`jobnet/CDWH_DAILY.txt:386-411`）。0 が正常、5 以上が異常（`jp1-unit-definition.md`）。`run_plsql.sh` が返す 8・12 は異常【事実】。`etm=120` は参考資料に無く意味は【不明】（`:393,406`）。`abr=`（自動リトライ）・`ha=`（保留）の指定は無い。先行: `JN_D07_DWH_ACC` は `JN_D04_RECV_ACC`（勘定系ファイル受信・取込）と `JN_D05_DWH_CUST`（顧客統合）の後（`jobnet/CDWH_DAILY.txt:39-40`）、後続は `JN_D08_DELINQ`（延滞計算）（`:42`）。ジョブが異常終了すると後続は実行されない（`jp1-unit-definition.md`）。異常時は `R_JN_D07_DWH_ACC`（異常通知）が `notify.sh` を呼ぶが、`ty=rj` の種類と動く条件は【不明】（`jobnet/CDWH_DAILY.txt:52,712-718`） |

## 5. 人の判断が要る所

| # | 種類 | 内容 | 根拠 | 確かめる相手・資料 |
|---:|---|---|---|---|
| 1 | 不具合の可能性 | `PRC_DWH_DEPOSIT_TXN` の見出しのコメントは「除外した行は先頭 100 件をログファイルにも出す」だが、呼んでいる `LOG_ERROR` はログファイルと `CTL_ERROR_LOG` の両方に書く。手順 6 で除外の行を全部 `CTL_ERROR_LOG` に入れた後なので、先頭 100 行までは同じ内容の行が `CTL_ERROR_LOG` に 2 行ずつ入り、さらに件数の行が 1 行入る。`CTL_ERROR_LOG` の重要度 `'W'`・コード `'TXN001'` の行数は「除外件数＋min(除外件数, 100)＋1」になり、除外件数と合わない | `plsql/prc_dwh_deposit_txn.sql:13,76-92,97-111`、`plsql/pkg_ctl_common.sql:195,218-226,233-243` | 開発の担当、`CTL_ERROR_LOG` を見る運用担当 |
| 2 | 不具合の可能性 | `START_RUN` は失敗すると NULL を返し、本処理を止めない作り（コメント「ログが書けないことで本処理を止めない」）だが、2 本とも実行ID を `NOT NULL` の `INS_RUN_ID` に入れるので、1 行でも登録すると文がエラーになり異常終了する。`PRC_DWH_DEPOSIT_BALANCE` では当日パーティションの切り捨てが確定した後なので空のまま残る。どちらも `FAIL_RUN` が `RUN_ID = NULL` を更新して 1 行も当たらず、`CTL_JOB_RUN` に異常の記録が残らない。`PRC_DWH_DEPOSIT_TXN` は登録が 0 件ならエラーにならず、実行の記録が無いまま正常に終わる | `plsql/pkg_ctl_common.sql:11-12,136-140,176-180`、`plsql/prc_dwh_deposit_balance.sql:26,36,53`、`plsql/prc_dwh_deposit_txn.sql:33,66`、`ddl/04_dwh.sql:416,448` | 開発の担当 |
| 3 | 業務の意図 | 除外の記録の対象キーに、口座番号と相手先名（`COUNTERPARTY_NAME`）をそのまま入れている。`CTL_ERROR_LOG` は運用ロール `ROLE_CDWH_OPS`（引き継ぎ資料では運用担当と運用委託先が使う）に `SELECT` が付与され、エラーログファイルは `/cdwh/log` に 90 日残る。`CTL_ERROR_LOG` を消す処理は入力に無い（保存期間の初期値の 6 表に入っていない） | `plsql/prc_dwh_deposit_txn.sql:86-87,107-108`、`ddl/08_grant.sql:40`、`docs/README.md:158`（引き継ぎ資料による）、`shell/purge_log.sh:22-25`、`plsql/00_param.sql:27-32` | 情報セキュリティの担当、業務の主管部署 |
| 4 | 業務の意図 | 取引金額が数値でない行があっても、`PRC_DWH_DEPOSIT_TXN` は正常（終了コード 0）で終わる。`END_RUN` に渡すのは入力件数と登録件数だけで、除外件数は `CTL_JOB_RUN` に残らない（入力件数と出力件数の差でしか分からない）。除外があったことは `CTL_ERROR_LOG` とエラーログファイルの重要度 `'W'` だけで知らせる | `plsql/prc_dwh_deposit_txn.sql:92,97,113`、`plsql/pkg_ctl_common.sql:153-158` | 業務の主管部署、運用担当（翌朝の確認の手順） |
| 5 | 業務の意図 | 取引金額は検査して除外するが、取引後残高（`BALANCE_AFTER`）は検査せずに `TO_NUMBER` する。数値でない値が 1 行でもあると、当日分の全部が取り消されて異常終了する | `plsql/prc_dwh_deposit_txn.sql:60,70-71` | 業務の主管部署、勘定系の担当（取引後残高に数値以外が来るか） |
| 6 | 業務の意図 | 取引日（`TXN_YMD`）も検査せずに `TO_DATE(..., 'YYYYMMDD')` する。日付にならない値が 1 行でもあると、削除の文で異常終了する | `plsql/prc_dwh_deposit_txn.sql:44,55` | 同上 |
| 7 | 業務の意図 | `PRC_DWH_DEPOSIT_BALANCE` は残高が NULL の口座を残高 0 として入れ、数値にならない値が 1 行でもあれば異常終了する（当日パーティションは切り捨て後の空のまま）。入出金明細のように除外して記録する作りではない | `plsql/prc_dwh_deposit_balance.sql:36,49` | 業務の主管部署、勘定系の担当 |
| 8 | 業務の意図 | 解約日のある口座は `DWH_DEPOSIT_BALANCE` に行が作られない（残高 0 の行にもならない）。この表を読む `PRC_MRT_BRANCH_KPI`（店別KPI集計）、`PRC_MRT_COLLECTION_LIST`（督促対象抽出）、`PRC_MRT_CUSTOMER_EXPOSURE`（顧客別与信残高集計）からは、解約日に残高が残っていても見えない。解約日のある口座の残高の扱いが業務の決まりに合っているか | `plsql/prc_dwh_deposit_balance.sql:10,57`、`output/CDWH/01-inventory.md` の 6. | 業務の主管部署 |
| 9 | 不明 | 当日分の `STG_ACC_TXN` に同じ (取引日, 口座番号, 取引通番) の行が 2 行以上あると、主キーの違反で当日分の全部が取り消されて異常終了する。勘定系のファイルでキーが重ならないことが保証されているかは、入力に無い | `ddl/04_dwh.sql:450`、`ddl/03_stg.sql:268-280`、`plsql/prc_dwh_deposit_txn.sql:51-71` | 勘定系の担当（入出金明細ファイルの仕様） |
| 10 | 業務の意図 | `v_del_cnt`（削除件数【推測】）に削除した行数を入れているが、どこにも使わない（`END_RUN` にもログにも渡さない）。再実行で何行消したかは記録に残らない | `plsql/prc_dwh_deposit_txn.sql:29,47,113` | 開発の担当 |
| 11 | 業務の意図 | `VALIDATE_CONVERSION` で数値と判定されても、指数表記などで 15 桁を超える取引金額は `NUMBER(15)` の列に入らず、文がエラーになると考えられる【推測】。また小数のある値は丸めて入ると考えられる【推測】。取引金額・残高に小数や指数表記が来るか | `plsql/prc_dwh_deposit_txn.sql:59,71`、`plsql/prc_dwh_deposit_balance.sql:49`、`ddl/04_dwh.sql:412,441` | 勘定系の担当 |
| 12 | 業務の意図 | `PRC_DWH_DEPOSIT_TXN` を同じ処理日で流し直すと、`DWH_DEPOSIT_TXN` は重ならないが、`CTL_ERROR_LOG` とエラーログファイルの除外の記録は回数分だけ足される | `plsql/prc_dwh_deposit_txn.sql:76-91,97-111` | 運用担当 |
| 13 | 不明 | `STG_ACC_BALANCE.CLOSE_YMD` に空白（`'        '` など）が入ったとき NULL になるか、`STG_ACC_TXN.TXN_AMT` の空白が NULL になるかは、SQL*Loader の制御ファイル（渡されていない）次第。空白のまま入ると、解約日の無い口座が入らなくなる、空白の取引金額が数値でないとして除外される、などで結果が変わる | `plsql/prc_dwh_deposit_balance.sql:57`、`plsql/prc_dwh_deposit_txn.sql:70,90`、`shell/load_acc.sh:11,62` | 開発の担当（制御ファイル `/cdwh/ctl/acc_balance.ctl`・`acc_txn.ctl`） |
| 14 | 業務の意図 | 削除は当日分の `STG_ACC_TXN` の全部のキーで行い、取引金額が正しくない行のキーも含む。前の回に正しく入った行が、流し直したときの `STG_ACC_TXN` で取引金額が正しくなくなっていると、消えたまま入らない。また当日分のキーが前の処理日に入った行と同じなら、その行も消して入れ直す（登録処理日が今回の処理日に変わる） | `plsql/prc_dwh_deposit_txn.sql:42-46,51-71` | 業務の主管部署 |
| 15 | 不明 | ログファイルに出す「先頭 100 件」は `LOAD_SEQ`（取込レコード番号）の昇順で決まる。`LOAD_SEQ` がファイルの行の順に振られるかは、制御ファイル（渡されていない）次第 | `plsql/prc_dwh_deposit_txn.sql:103-104`、`ddl/03_stg.sql:283` | 開発の担当（制御ファイル） |
| 16 | 不明 | ジョブ `D07_010`・`D07_020` の `etm=120` の意味と、異常時の `R_JN_D07_DWH_ACC`（`ty=rj`）がいつ動くかは、参考資料に無い | `jobnet/CDWH_DAILY.txt:393,406,712-718` | JP1 の運用担当 |

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 6「預金の統合」） |
