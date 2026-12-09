# PKG_FILE_RECV_CHECK 詳細設計書

> 対象: まとまり 3「処理日と受信の照合・自己査定の取込」。`PRC_SET_PROC_DATE`、`PKG_FILE_RECV_CHECK`、`PRC_STG_SIN_RATING_LOAD`。ソースは `plsql/prc_set_proc_date.sql`（105 行）、`plsql/pkg_file_recv_check.sql`（166 行。仕様部 :19-26、本体 :29-164）、`plsql/prc_stg_sin_rating_load.sql`（98 行）。棚卸し（`01-inventory.md` の 10.）に従い、起動シェル `day_start.sh`、`recv_wait.sh`、`load_cif.sh`、`load_loan.sh`、`load_acc.sh`、`load_sin.sh` もここに書く（共通の `run_plsql.sh`・`batch.env` は呼び出し方だけ書く）。根拠は「ファイル名:行番号」。
> 表記: 【事実】/【推測】/【不明】/【データ】。
> 関連: 概要は `10-overview.md`、機能の単位の説明は `20-basic-design.md`、項目の移送と編集は `40-dataflow.md`。

## 1. サブプログラムの一覧

| 名前 | 公開 / 非公開 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `PRC_SET_PROC_DATE`（処理日付更新） | 単独 | `PROCEDURE` | 営業日カレンダーから新しい処理日を決め、`CTL_PROC_DATE`（処理日付管理）を 1 回の `UPDATE` で進める | `day_start.sh`（日次開始）→ `run_plsql.sh` | `plsql/prc_set_proc_date.sql:17-103` |
| `PKG_FILE_RECV_CHECK.RUN`（入口） | 公開 | `PROCEDURE` | 群に属するファイルごとに STG 表の当日件数を数え、`CTL_FILE_RECV`（受信ファイル管理）のトレーラ件数と照合し、不一致があれば異常で終わる | `run_plsql.sh`（ジョブ `D02_030`・`D03_030`・`D04_030`・`M02_030`） | `plsql/pkg_file_recv_check.sql:91-163`（仕様部 :22-25） |
| `PKG_FILE_RECV_CHECK.FILE_LIST`（群に属するファイル ID） | 非公開 | `FUNCTION` | 群の名前から、照合するファイル ID の並びを固定で返す | `RUN` | `plsql/pkg_file_recv_check.sql:36-49` |
| `PKG_FILE_RECV_CHECK.COUNT_STG`（ファイル ID に対応する STG 表の当日件数） | 非公開 | `FUNCTION` | ファイル ID に対応する STG 表の、処理日の行数を返す | `RUN` | `plsql/pkg_file_recv_check.sql:53-87` |
| `PRC_STG_SIN_RATING_LOAD`（自己査定結果取込） | 単独 | `PROCEDURE` | 外部表 `STG_SIN_RATING_EXT`（自己査定結果（外部表））から対象月の正しい行を `STG_SIN_RATING`（自己査定結果（取込））へ入れ替えで取り込む | `load_sin.sh`（自己査定ファイル取込）→ `run_plsql.sh` | `plsql/prc_stg_sin_rating_load.sql:16-96` |

本数: 公開 1、非公開 2、単独 2、計 5。

このまとまりで書くシェル（3.6〜3.9。PL/SQL ではないので本数に数えない）:

| シェル | 論理名 | ジョブ | 役割 | 行番号 |
|---|---|---|---|---|
| `day_start.sh` | 日次開始 | `D01_010`（処理日更新） | `PRC_SET_PROC_DATE` を `NEXT` で呼び、作業フォルダを作る | `shell/day_start.sh:1-44` |
| `recv_wait.sh` | 受信待ち | `D02_010`・`D03_010`・`D04_010`・`M02_010`（受信待ち） | 群のフォルダの受信完了フラグ `*.end` が決まった数になるまで待つ | `shell/recv_wait.sh:1-58` |
| `load_cif.sh`・`load_loan.sh`・`load_acc.sh` | 顧客ファイル取込・融資ファイル取込・勘定系ファイル取込 | `D02_020`・`D03_020`・`D04_020`（取込） | 受信ファイルを SQL*Loader で STG 表に入れ、トレーラ件数を `CTL_FILE_RECV` に記録する | `shell/load_cif.sh:1-94`、`shell/load_loan.sh:1-96`、`shell/load_acc.sh:1-100` |
| `load_sin.sh` | 自己査定ファイル取込 | `M02_020`（自己査定取込） | CSV の行数を記録し、外部表の場所に写して `PRC_STG_SIN_RATING_LOAD` を呼ぶ | `shell/load_sin.sh:1-85` |

## 2. パッケージの状態

| 変数・定数 | 型と初期値 | 意味 | 設定する所 | 読む所 |
|---|---|---|---|---|
| `PKG_FILE_RECV_CHECK.c_program_id` | `CONSTANT VARCHAR2(30) := 'PKG_FILE_RECV_CHECK'` | 実行管理に記録するプログラム ID | 宣言 `plsql/pkg_file_recv_check.sql:31` | `RUN` :108 |
| `PKG_FILE_RECV_CHECK.t_file_list` | 型 `TABLE OF VARCHAR2(20)`（入れ子表） | ファイル ID の並び | 宣言 :32 | `FILE_LIST` :38、`RUN` :99 |
| `PRC_SET_PROC_DATE.c_program_id` | `CONSTANT VARCHAR2(30) := 'PRC_SET_PROC_DATE'` | 同上 | `plsql/prc_set_proc_date.sql:23` | :33 |
| `PRC_STG_SIN_RATING_LOAD.c_program_id` | `CONSTANT VARCHAR2(30) := 'PRC_STG_SIN_RATING_LOAD'` | 同上 | `plsql/prc_stg_sin_rating_load.sql:20` | :29 |

- パッケージ変数（セッションの間残る値）: 無し【事実】（`plsql/pkg_file_recv_check.sql:29-32` の本体の宣言部は定数と型だけ）。
- カーソル: 無し。初期化部: 無し（本体は :164 の `END` で終わり、`BEGIN` の初期化部が無い）。
- 呼び出し先の `PKG_CTL_COMMON`（実行管理共通）は、セッションの間 `g_run_id`・`g_program_id` を持つ（`plsql/pkg_ctl_common.sql:61-62`）。このまとまりの 3 本は、どれも最初に `START_RUN` を呼ぶので、その値は呼んだプログラムのものに置き換わる（:123-134）。

## 3. サブプログラムの詳細

### 3.1 PRC_SET_PROC_DATE（単独）

- **目的**: `MST_CALENDAR`（営業日カレンダー）に従って、`CTL_PROC_DATE`（処理日付管理）の処理日・前回処理日・次回処理日・月末処理日フラグ・月次処理の対象月を進める（見出し `plsql/prc_set_proc_date.sql:4-12`）。
- **呼び出し元**: ジョブ `D01_010`（処理日更新）→ `day_start.sh`（日次開始）→ `run_plsql.sh PRC_SET_PROC_DATE NEXT`（`shell/day_start.sh:20`）→ `PRC_SET_PROC_DATE('<JOB_ID>', 'NEXT')`（位置で渡す。`shell/run_plsql.sh:49-57`）。1 番目の `JOB_ID` は環境変数で、ジョブの `env="JOB_ID=D01_010"`（`jobnet/CDWH_DAILY.txt:67`）が `day_start.sh` から子の `run_plsql.sh` に引き継がれると考えられる【推測】（環境変数が子のプロセスに渡るという、OS の標準の動きとして。`day_start.sh` は `JOB_ID` を書き換えていない）。`p_mode='SET'` で呼ぶジョブは無い（見出しは「障害時の手修正用」。:7）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id` | `VARCHAR2` | IN | ジョブ ID（実行管理に記録） | 使うのは `START_RUN` だけ（:33）。NULL でも先へ進む |
  | `p_mode` | `VARCHAR2`、既定 `'NEXT'` | IN | 処理モード | `UPPER(TRIM(NVL(p_mode,'NEXT')))`（:34）。NULL は `NEXT`。`NEXT`・`SET` 以外は -20103（:55-56） |
  | `p_date` | `VARCHAR2`、既定 NULL | IN | `SET` のときの処理日（YYYYMMDD） | `SET` で NULL なら -20103（:51-53）。形が違えば `TO_DATE` のエラー（:54）が例外部へ |

- **処理の流れ**:
  1. `PKG_CTL_COMMON.START_RUN('PRC_SET_PROC_DATE', p_job_id)` で実行管理に開始を記録し、実行 ID を受け取る（:33）。このとき `CTL_JOB_RUN.PROC_DATE` には更新前の処理日が入る【事実】（`plsql/pkg_ctl_common.sql:130` が `GET_PROC_DATE` を使う）。
  2. モードを決める（:34）。
  3. `NEXT` のとき: `PKG_CTL_COMMON.GET_PROC_DATE` で今の処理日を取り（:39）、`MST_CALENDAR` の `CAL_DATE` がその日の行から `NEXT_BIZ_DATE`（翌営業日）を新しい処理日にする（:41-44）。行が無ければ -20102「営業日カレンダーに行がありません: <日付>」（:45-48）。
  4. `SET` のとき: `p_date` が NULL なら -20103（:51-53）。`TO_DATE(p_date, 'YYYYMMDD')` を新しい処理日にする（:54）。
  5. ほかのモードは -20103「処理モードが不正です」（:55-56）。
  6. `MST_CALENDAR` の `CAL_DATE` が新しい処理日の行から、`BIZ_DAY_FLG`・`PREV_BIZ_DATE`・`NEXT_BIZ_DATE`・`MONTH_END_BIZ_FLG` を取る（:61-65）。行が無ければ -20102（:66-69）。
  7. `BIZ_DAY_FLG <> '1'` なら -20104「営業日ではありません」（:71-74）。
  8. `CTL_PROC_DATE` の `SYSTEM_ID = 'CDWH'` の行を 1 回の `UPDATE` で更新する（:79-89）。項目は `40-dataflow.md` の 2.1。
  9. 更新が 0 行なら -20105（:90-92）。
  10. `COMMIT`（:93）。
  11. `LOG_ERROR(v_run_id, 'I', 'DAT001', '処理日を更新しました: <新しい処理日> 月末=<フラグ>', v_mode)` を記録する（:94-96）。重要度は `I`（情報）。
  12. `END_RUN(v_run_id, 1, 1)` で正常終了を記録する（:97）。件数は固定の 1・1。
- **業務の規則**:

  | 判定 | 結果 | 根拠 |
  |---|---|---|
  | モード `NEXT` | 今の処理日のカレンダーの翌営業日を新しい処理日にする | :38-49 |
  | モード `SET` | 引数の日を新しい処理日にする（今の処理日とのつながりは見ない） | :50-54 |
  | 新しい処理日が営業日でない（`BIZ_DAY_FLG <> '1'`） | -20104 で止める | :71-74 |
  | 新しい処理日の `MONTH_END_BIZ_FLG = '1'`（月末営業日） | `PROC_MONTH` を新しい処理日の月初日（`TRUNC(v_new_date, 'MM')`）にする | :84-85 |
  | それ以外 | `PROC_MONTH` は変えない（翌月第 5 営業日まで前月を対象月とする、と見出しにある :11-12） | :86 |

  - 前回処理日（`PREV_PROC_DATE`）は、更新前の処理日ではなく、新しい処理日のカレンダーの前営業日である【事実】（:62-63,81）。`NEXT` で 1 営業日ずつ進めていれば同じ日になるが、`SET` では食い違いうる。
  - `MST_CALENDAR` の 4 列はどれも `NOT NULL`（`ddl/01_mst.sql:123-126`）なので、NULL との比較になる経路は無い。
  - `CAL_DATE = v_cur_date` の比較は日付の完全一致である。処理日に時刻が入っていると行が見つからず -20102 になる【推測】（`CTL_PROC_DATE.PROC_DATE` は `DATE` 型で、このプロシージャが入れる値はカレンダーの値か `TO_DATE` の値なので、時刻は入らないと考えられる）。
- **トランザクション**: 確定は手順 10 の 1 回（:93）。`START_RUN`・`LOG_ERROR`・`END_RUN`・`FAIL_RUN` は自律トランザクション（`plsql/pkg_ctl_common.sql:120,151,173,205`）で、この確定とは別に確定する。手順 10 より前に止まれば `CTL_PROC_DATE` は変わらない（例外部の `ROLLBACK` :100）。手順 10 の後（手順 11・12）で止まることは、`LOG_ERROR`・`END_RUN` が例外を外へ出さない（`plsql/pkg_ctl_common.sql:160-163,251-254`）ので、ふつうは起きない。
- **エラーのときの動き**:

  | 段 | 受けるエラー | その後 |
  |---|---|---|
  | :40-49 の入れ子のブロック | `NO_DATA_FOUND` だけ | -20102 に付け替えて外の例外部へ |
  | :61-70 の入れ子のブロック | `NO_DATA_FOUND` だけ | -20102 に付け替えて外の例外部へ |
  | 外の例外部（:98-102） | `WHEN OTHERS`（-20102〜-20105、`TO_DATE` の誤り、`GET_PROC_DATE` の -20001 など全部） | `ROLLBACK` → `FAIL_RUN(v_run_id, SQLERRM)` → `RAISE` で呼び出し元へ上げる |

  上げた例外は `run_plsql.sh` の `WHENEVER SQLERROR EXIT 8 ROLLBACK`（`shell/run_plsql.sh:65`）で終了コード 8 になり、`day_start.sh` は 0 以外を受けて 8 で終わる（`shell/day_start.sh:21-25`）。`START_RUN` が失敗して NULL を返したときも先へ進み、`END_RUN`・`FAIL_RUN` は 0 行の更新になる（`plsql/pkg_ctl_common.sql:136-140,153-158`。共通部品の動き）。
- **再実行**: `NEXT` は「今の処理日の翌営業日」に進めるので、確定（:93）の後にもう一度流すと、さらに 1 営業日進む【事実】（:39-44 が毎回 `CTL_PROC_DATE` の今の値から求める）。`day_start.sh` は PL/SQL の確定の後に処理日の取得（`shell/day_start.sh:28-32`）と作業フォルダの作成（:36-40）を行い、どちらかで失敗すると 8 で終わる。そのジョブをそのまま流し直すと、処理日が 2 営業日進む（5. の 1）。確定の前に止まった回の再実行は、同じ結果になる。

### 3.2 PKG_FILE_RECV_CHECK.FILE_LIST（非公開）

- **目的**: 群の名前から、照合するファイル ID の並びを返す（`plsql/pkg_file_recv_check.sql:33-49`）。
- **呼び出し元**: `RUN`（:111）。引数は `UPPER(TRIM(p_arg))`。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_group` | `VARCHAR2` | IN | 群（`CIF` / `LOAN` / `ACC` / `SIN`） | NULL やほかの値は `ELSE` で空の並びを返す（:47）。`RUN` が -20100 にする |
  | 戻り値 | `t_file_list` | — | ファイル ID の並び | — |

- **処理の流れ**: `CASE` 式で次の並びを返す（:41-48）。SQL、確定、例外部は無い。

  | 群 | 返す並び（この順） | 個数 | 根拠 |
  |---|---|---:|---|
  | `CIF` | `CIF_CUSTOMER`、`CIF_ADDRESS`、`CIF_GROUP` | 3 | :42 |
  | `LOAN` | `LN_CONTRACT`、`LN_BALANCE`、`LN_REPAY_SCHED`、`LN_REPAY_RESULT`、`LN_COLLATERAL`、`LN_GUARANTEE` | 6 | :43-44 |
  | `ACC` | `ACC_BALANCE`、`ACC_TXN` | 2 | :45 |
  | `SIN` | `SIN_RATING` | 1 | :46 |
  | ほか | 空 | 0 | :47 |

  個数は `recv_wait.sh` の待つ数（3 / 6 / 2 / 1。`shell/recv_wait.sh:29-32`）、取込シェルのファイル ID（`shell/load_cif.sh:25`、`shell/load_loan.sh:26-27`、`shell/load_acc.sh:27`、`shell/load_sin.sh:57`）、HULFT の集信後ジョブが作るフラグの数（cif 3、loan 6、acc 2、sin 1。`data/hulft/hulft_job.prm` の `touch` の行）と、名前も数もそろっている【事実】。
- **業務の規則**: 上の表。
- **トランザクション**: 無し。
- **エラーのときの動き**: 無し（例外部が無く、起こす文も無い）。
- **再実行**: 状態を持たないので、何度呼んでも同じ。

### 3.3 PKG_FILE_RECV_CHECK.COUNT_STG（非公開）

- **目的**: ファイル ID に対応する STG 表の、処理日の行数を返す（`plsql/pkg_file_recv_check.sql:50-87`）。
- **呼び出し元**: `RUN` のループ（:119）。引数はファイル ID と、`GET_PROC_DATE` の処理日。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_file_id` | `VARCHAR2` | IN | ファイル ID | `CASE` 文に `ELSE` が無い（:60-85）。当たらない値は `CASE_NOT_FOUND` のエラーになる【推測】（`ELSE` の無い `CASE` 文の、PL/SQL の標準の動きとして）。ただし `FILE_LIST` が返す 12 個はすべて `WHEN` にあるので、`RUN` から呼ぶ限り起きない【事実】 |
  | `p_proc_date` | `DATE` | IN | 処理日 | NULL なら、`PROC_DATE = NULL` はどの行にも当たらず 0 を返す。`GET_PROC_DATE` は NULL を返さない（`CTL_PROC_DATE.PROC_DATE` は `NOT NULL`。`ddl/02_ctl.sql:10`） |
  | 戻り値 | `NUMBER` | — | 行数 | `COUNT(*)` は行が無くても 0 を返すので NULL にならない |

- **処理の流れ**: 同じ形のかたまりが 12 個並ぶ（`rules-design.md` の「同じ形のかたまりが並ぶ処理」）。型は最初のかたまり（:61-62）から書く。
  - 型:
    1. `p_file_id` が `<ファイル ID>` のとき（:61）、
    2. `SELECT COUNT(*) INTO v_cnt FROM <STG 表> WHERE PROC_DATE = p_proc_date`（:62）。並び順は無い（件数だけ）。
    3. `CASE` を抜けて `v_cnt` を返す（:85-86）。
  - かたまりごとに変わる所: `<ファイル ID>`、`<STG 表>`。

  | # | 項目 | 行の範囲 | かたまりごとに変わる所の値 | 型との違い |
  |---:|---|---|---|---|
  | 1 | 顧客基本 | :61-62 | `CIF_CUSTOMER` / `STG_CIF_CUSTOMER`（顧客基本（受信）） | 無し |
  | 2 | 顧客住所・連絡先 | :63-64 | `CIF_ADDRESS` / `STG_CIF_ADDRESS`（顧客住所・連絡先（受信）） | 無し |
  | 3 | 与信グループ | :65-66 | `CIF_GROUP` / `STG_CIF_GROUP`（与信グループ（受信）） | 無し |
  | 4 | 貸出契約 | :67-68 | `LN_CONTRACT` / `STG_LN_CONTRACT`（貸出契約（受信）） | 無し |
  | 5 | 貸出残高 | :69-70 | `LN_BALANCE` / `STG_LN_BALANCE`（貸出残高（受信）） | 無し |
  | 6 | 返済予定 | :71-72 | `LN_REPAY_SCHED` / `STG_LN_REPAY_SCHED`（返済予定（受信）） | 無し |
  | 7 | 返済実績 | :73-74 | `LN_REPAY_RESULT` / `STG_LN_REPAY_RESULT`（返済実績（受信）） | 無し |
  | 8 | 担保 | :75-76 | `LN_COLLATERAL` / `STG_LN_COLLATERAL`（担保（受信）） | 無し |
  | 9 | 保証 | :77-78 | `LN_GUARANTEE` / `STG_LN_GUARANTEE`（保証（受信）） | 無し |
  | 10 | 預金残高 | :79-80 | `ACC_BALANCE` / `STG_ACC_BALANCE`（預金残高（受信）） | 無し |
  | 11 | 入出金明細 | :81-82 | `ACC_TXN` / `STG_ACC_TXN`（入出金明細（受信）） | 無し |
  | 12 | 自己査定結果 | :83-84 | `SIN_RATING` / `STG_SIN_RATING`（自己査定結果（取込）） | 無し |

- **業務の規則**: どの表も `PROC_DATE`（処理日）が引数の日の行だけを数える。12 表とも `PROC_DATE DATE NOT NULL` の列を持つ（`ddl/03_stg.sql:9` ほか、`STG_SIN_RATING` は :330）。SQL*Loader で入る 11 表の `PROC_DATE` に何が入るかは、制御ファイルが渡されていないので【不明】（`load_*.sh` は制御ファイルの `__PROC_DATE__` を処理日に置き換えている。`shell/load_cif.sh:60`。そこで `PROC_DATE` に入れていると考えられる【推測】）。
- **トランザクション**: 読むだけ。
- **エラーのときの動き**: 例外部は無い。表が無い、権限が無いなどのエラーは `RUN` の例外部へそのまま出る。
- **再実行**: 読むだけなので影響しない。

### 3.4 PKG_FILE_RECV_CHECK.RUN（公開）

- **目的**: 取込シェルが `CTL_FILE_RECV`（受信ファイル管理）に記録したトレーラ件数と、STG 表の取込件数を照合し、照合結果を残す。不一致が 1 件でもあればジョブを異常で終わらせる（見出し `plsql/pkg_file_recv_check.sql:5-7`）。
- **呼び出し元**: 4 つのジョブから `run_plsql.sh` 経由で、`PKG_FILE_RECV_CHECK.RUN('<JOB_ID>', '<群>')` の形で位置で渡す（`shell/run_plsql.sh:49-54`）。

  | ジョブ | `prm=` | 呼ぶ文 | 先行 | 根拠 |
  |---|---|---|---|---|
  | `D02_030`（件数照合） | `PKG_FILE_RECV_CHECK CIF` | `PKG_FILE_RECV_CHECK.RUN('D02_030', 'CIF')` | `D02_020`（取込）`load_cif.sh` | `jobnet/CDWH_DAILY.txt:115-127,89` |
  | `D03_030`（件数照合） | `PKG_FILE_RECV_CHECK LOAN` | `PKG_FILE_RECV_CHECK.RUN('D03_030', 'LOAN')` | `D03_020`（取込）`load_loan.sh` | `jobnet/CDWH_DAILY.txt:169-181,143` |
  | `D04_030`（件数照合） | `PKG_FILE_RECV_CHECK ACC` | `PKG_FILE_RECV_CHECK.RUN('D04_030', 'ACC')` | `D04_020`（取込）`load_acc.sh` | `jobnet/CDWH_DAILY.txt:223-235,197` |
  | `M02_030`（件数照合） | `PKG_FILE_RECV_CHECK SIN` | `PKG_FILE_RECV_CHECK.RUN('M02_030', 'SIN')` | `M02_020`（自己査定取込）`load_sin.sh` | `jobnet/CDWH_MONTH_RPT.txt:60-72,31` |

- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id` | `VARCHAR2` | IN | ジョブ ID | `START_RUN` に渡すだけ（:108） |
  | `p_arg` | `VARCHAR2` | IN | 群 | 前後の空白を除いて大文字にする（:110）。NULL や 4 つ以外の値は -20100「照合する群の指定が不正です: <p_arg>」（:112-114） |

- **処理の流れ**:
  1. `START_RUN('PKG_FILE_RECV_CHECK', p_job_id)` で開始を記録する（:108）。
  2. `GET_PROC_DATE` で処理日を取る（:109）。
  3. 群を `UPPER(TRIM(p_arg))` にし（:110）、`FILE_LIST` でファイル ID の並びを得る（:111）。空なら -20100（:112-114）。
  4. 並びの順に、ファイルごとに次を行う（:118-142）。
     1. `COUNT_STG` で STG 表の処理日の行数を数え、取込件数にする（:119）。
     2. 前の回の値が残らないよう、トレーラ件数と照合結果の変数を NULL にする（:120-121）。
     3. `CTL_FILE_RECV` の `FILE_ID = <ファイル ID>` かつ `PROC_DATE = 処理日` の行を更新し、`TRAILER_CNT` と更新後の `CHECK_STATUS` を受け取る（:122-128）。項目は `40-dataflow.md` の 2.2。主キーが `(FILE_ID, PROC_DATE)`（`ddl/02_ctl.sql:62`）なので、当たるのは 0 行か 1 行で、`RETURNING ... INTO` が複数行で失敗することは無い【事実】。
     4. 更新が 0 行なら、不一致の数に 1 を足し、`LOG_ERROR(v_run_id, 'E', 'RCV002', '受信ファイル管理に当日の記録がありません', 'FILE_ID=<ファイル ID>')` を記録する（:129-133）。
     5. 更新した行の照合結果が `'9'` なら、不一致の数に 1 を足し、`LOG_ERROR(v_run_id, 'E', 'RCV001', 'トレーラ件数と取込件数が一致しません（トレーラ <n> 件、取込 <n> 件）', 'FILE_ID=<ファイル ID>')` を記録する（:134-138）。
     6. 入力件数に `NVL(トレーラ件数, 0)` を、出力件数に取込件数を足す（:140-141）。
  5. ループの後で `COMMIT` する（:146）。不一致でも照合結果を残すため（:143-145 のコメント）。
  6. 不一致の数が 1 以上なら、メッセージ「受信ファイルの件数照合で不一致があります（群 <群>、<n> ファイル）」を作り（:148-149）、`FAIL_RUN` で異常終了を記録して（:150）、-20101 を上げる（:151）。
  7. 不一致が無ければ `END_RUN(v_run_id, 入力件数, 出力件数)` で正常終了を記録する（:153）。このとき入力件数（トレーラ件数の和）と出力件数（取込件数の和）は等しい。
- **業務の規則**:

  | 状況 | `CHECK_STATUS` | 不一致に数えるか | ログ | 根拠 |
  |---|---|---|---|---|
  | `CTL_FILE_RECV` に当日の行が無い | （更新しない） | 数える | `E` `RCV002` | :129-133 |
  | `TRAILER_CNT = 取込件数` | `'1'`（一致） | 数えない | 無し | :124 |
  | `TRAILER_CNT <> 取込件数` | `'9'`（不一致） | 数える | `E` `RCV001` | :124,134-138 |
  | `TRAILER_CNT` が NULL | `'9'`（NULL との比較は真にならないので `ELSE`） | 数える | `E` `RCV001`（トレーラの所は空になる） | :124,137 |

  - 1 ファイルでも不一致があれば、群全体を異常にする。ほかのファイルの照合も最後まで行い、結果を全部残してから止める（:118-152）。
  - 群 `SIN` のトレーラ件数は、`load_sin.sh` が CSV の行数から見出しの 1 行を引いた数を入れる（`shell/load_sin.sh:42-46,61,64`）。ファイルの全部の行（どの基準年月の行も、債務者区分や顧客番号が正しくない行も）を数える。一方、取込件数は `STG_SIN_RATING` の行数で、`PRC_STG_SIN_RATING_LOAD` が対象月の正しい行だけを入れたものである（`plsql/prc_stg_sin_rating_load.sql:54-58`）。そのため、対象月以外の行や除外した行が 1 行でもあると、`M02_030` は不一致で異常になる【事実】（5. の 2）。
- **トランザクション**: 確定は手順 5 の 1 回（:146）。そこまでの `UPDATE` は全部のファイルの分がまとめて確定する。手順 5 より前にエラーで止まると、例外部の `ROLLBACK`（:160）で、それまでのファイルの `UPDATE` も取り消される。`LOG_ERROR`・`FAIL_RUN`・`END_RUN` は自律トランザクションで、この確定とは別に残る（`plsql/pkg_ctl_common.sql:151,173,205`）。
- **エラーのときの動き**:

  | 段 | 受けるエラー | その後 | 呼び出し元に伝わるか |
  |---|---|---|---|
  | 例外部（:154-162） | -20101（不一致。手順 6 で自分が上げたもの） | `ROLLBACK` も `FAIL_RUN` もせず、そのまま `RAISE`（:157-159）。`FAIL_RUN` は手順 6 で済んでいる | 伝わる |
  | 同上 | ほかのすべて（-20100、`GET_PROC_DATE` の -20001、`COUNT_STG` や `UPDATE` の失敗など） | `ROLLBACK` → `FAIL_RUN(v_run_id, SQLERRM)` → `RAISE`（:160-162） | 伝わる |

  伝わった例外は `run_plsql.sh` の `WHENEVER SQLERROR EXIT 8 ROLLBACK` で終了コード 8 になる（`shell/run_plsql.sh:65,89-91`）。-20101 で `FAIL_RUN` が残すメッセージは `ORA-` で始まらないので、エラーログのエラーコードは `'FAIL'` になる（`plsql/pkg_ctl_common.sql:183-187`）。
- **再実行**: 同じ処理日で流し直すと、同じ行を同じ値で更新し直す（`LOADED_CNT`・`CHECK_STATUS`・`UPD_TS`。:122-125）。STG 表と `CTL_FILE_RECV` が変わっていなければ結果は同じで、二重の登録にはならない【事実】。不一致を直すには、先に取込シェルを流し直す必要がある（取込シェルが `TRAILER_CNT` を入れ直し、`LOADED_CNT` を NULL、`CHECK_STATUS` を `'0'` に戻す。`shell/load_cif.sh:76-78`）。

### 3.5 PRC_STG_SIN_RATING_LOAD（単独）

- **目的**: 審査システムから届いた自己査定結果（外部表）を検査し、対象月の行を `STG_SIN_RATING`（自己査定結果（取込））に取り込む（見出し `plsql/prc_stg_sin_rating_load.sql:4-11`）。
- **呼び出し元**: ジョブ `M02_020`（自己査定取込）→ `load_sin.sh`（自己査定ファイル取込）→ `run_plsql.sh PRC_STG_SIN_RATING_LOAD`（`shell/load_sin.sh:72`）→ `PRC_STG_SIN_RATING_LOAD('<JOB_ID>')`。`JOB_ID` の引き継ぎは 3.1 と同じ【推測】。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id` | `VARCHAR2` | IN | ジョブ ID | `START_RUN` に渡すだけ（:29） |

- **処理の流れ**:
  1. `START_RUN('PRC_STG_SIN_RATING_LOAD', p_job_id)`（:29）。
  2. 処理日を `GET_PROC_DATE` で（:30）、基準年月を `TO_CHAR(GET_PROC_MONTH, 'YYYYMM')` で決める（:31）。`GET_PROC_MONTH` は `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））を返す（`plsql/pkg_ctl_common.sql:86-90`）。
  3. `EXECUTE IMMEDIATE 'TRUNCATE TABLE STG_SIN_RATING'` で取込先を空にする（:35）。
  4. `STG_SIN_RATING_EXT` から、次の 3 つの条件をすべて満たす行を `STG_SIN_RATING` に入れる（:39-58）。項目は `40-dataflow.md` の 2.3。並び順（`ORDER BY`）は無い。
     - `BASE_YM`（基準年月）が手順 2 の基準年月と等しい（:54）
     - `CUST_NO`（顧客番号）が `^[0-9]{10}$`（ちょうど 10 桁の数字）に合う（:55）
     - `OBLIGOR_CLASS`（債務者区分）が `MST_OBLIGOR_CLASS`（債務者区分マスタ）にある（:56-58）
  5. 入れた行数を出力件数にする（:59）。
  6. 外部表をもう一度読み、基準年月が対象月の行について、行数（入力件数）、上の 2 つの検査（顧客番号、債務者区分）のどちらかに外れた行数（除外件数）、外れた行の外部表の行番号を `,` でつないだもの（最大 380 文字）を求める（:63-78）。行番号は、外部表を条件なしで読んだときの `ROWNUM`（:76-77）で、見出しを除いたデータ行の通番になると考えられる【推測】（`SKIP 1` で見出しを読み飛ばす。`ddl/03_stg.sql:321`。`ROWNUM` は読んだ順に振られるが、外部表がファイルの順に読まれることは参考資料で確かめていない）。
  7. 除外件数が 1 以上なら `LOG_ERROR(v_run_id, 'W', 'SIN001', '債務者区分または顧客番号が不正な行を取り込みませんでした（<n> 件）', 'EXT_ROW=<行番号の並び>')`（:79-83）。
  8. 出力件数が 0 なら `LOG_ERROR(v_run_id, 'W', 'SIN002', '対象月の自己査定結果が 0 件です', 'BASE_YM=<基準年月>')`（:84-87）。
  9. `COMMIT`（:88）、`END_RUN(v_run_id, 入力件数, 出力件数)`（:89）。
- **業務の規則**:

  | 外部表の行 | 扱い | ログ | 入力件数に入るか | 根拠 |
  |---|---|---|---|---|
  | 基準年月が対象月と違う | 取り込まない | 無し | 入らない | :54,78 |
  | 対象月で、顧客番号が 10 桁の数字でない | 取り込まない | `W` `SIN001` にまとめて件数と行番号 | 入る | :55,70,79-83 |
  | 対象月で、債務者区分がマスタに無い | 取り込まない | 同上 | 入る | :56-58,71-73 |
  | 対象月で、両方の検査に合う | 取り込む | 無し | 入る | :39-58 |

  - 前回債務者区分（`PREV_OBLIGOR_CLASS`）、査定日、条件緩和区分などは検査しない（:47-52）。
  - 入力件数（:63）は対象月の行の数で、ファイルの全部の行の数ではない。行が 1 行も無いとき、`COUNT(*)` は 0、除外件数の `SUM` は NULL になり、`IF v_reject_cnt > 0` は真にならない（:79）。
  - 外部表の側で読めない行（区切りの誤り、列の長さを超える値など）があると、`REJECT LIMIT 0`（`ddl/03_stg.sql:327`）のため、1 行で文全体がエラーになると考えられる【推測】（外部表の拒否の上限の動きは参考資料に無い）。たとえば顧客番号が 11 桁以上の行は、外部表の列が `VARCHAR2(10)`（:304）なので、手順 4 の検査に来る前に読み込みのエラーになると考えられる【推測】。例外部のコメントも「外部表の読み込みエラー（ORA-29913 / KUP-）もここで記録して上げる」としている（:92）。
  - ファイルはシフト JIS（`CHARACTERSET JA16SJIS`。`ddl/03_stg.sql:318`）として読まれる。データベースの文字コードへの変換は外部表の機能による【推測】。
  - 基準年月は `PROC_MONTH` から取る。`PROC_MONTH` は月末営業日に当月の月初日に進む（3.1）。引き継ぎ資料によると自己査定結果は翌月第 3 営業日に届く（`docs/README.md:25`）ので、そのとき `PROC_MONTH` は前月を指している【推測】（カレンダーと実行日による）。
- **トランザクション**: 手順 3 の `TRUNCATE` は DDL なので、実行の前後に暗黙に確定する【事実】（`product-behavior.md` の「Oracle の SQL と PL/SQL」）。手順 4 の登録は手順 9 の `COMMIT`（:88）で確定する。手順 4〜8 でエラーになると、例外部の `ROLLBACK`（:93）で登録は取り消されるが、`TRUNCATE` は戻らないので、`STG_SIN_RATING` は空のまま残る。
- **エラーのときの動き**:

  | 段 | 受けるエラー | その後 |
  |---|---|---|
  | 例外部（:90-95） | `WHEN OTHERS`（外部表の読み込みエラー、`TRUNCATE` の失敗、`GET_PROC_DATE` の -20001 など全部） | `ROLLBACK` → `FAIL_RUN(v_run_id, SQLERRM)` → `RAISE` |

  上げた例外は `run_plsql.sh` で 8 になり（`shell/run_plsql.sh:65`）、`load_sin.sh` は 0 以外を受けて 8 で終わる（`shell/load_sin.sh:73-77`）。除外行（`SIN001`）と 0 件（`SIN002`）は警告の記録だけで、プロシージャは正常に終わる。
- **再実行**: 先に `TRUNCATE` するので、何度流しても `STG_SIN_RATING` はその回の取り込み結果だけになり、二重にはならない【事実】（:35）。処理日が変わった後に流すと、`PROC_DATE` は新しい処理日で入る。

### 3.6 day_start.sh（シェル）

- **目的**: 処理日を翌営業日に進め、当日の作業フォルダを作る（`shell/day_start.sh:4`）。
- **呼び出し元**: ジョブ `D01_010`（処理日更新）。`prm=` は無い（`jobnet/CDWH_DAILY.txt:62-73`）。
- **処理の流れ**:
  1. `batch.env`（夜間バッチのシェル共通の環境）を読む。読めなければ 8（:15）。
  2. `run_plsql.sh PRC_SET_PROC_DATE NEXT` を呼ぶ（:20）。0 以外なら 8（:21-25）。
  3. `get_proc_date`（`CTL_PROC_DATE` を `TO_CHAR(PROC_DATE, 'YYYYMMDD')` で読む。`shell/batch.env:94-96`）で新しい処理日を取り、空白を除く。8 桁の数字でなければ 8（:28-32）。
  4. `/cdwh/work/<処理日>` を `mkdir -p` で作る。作れなければ 8（:36-40）。
  5. 0 で終わる（:44）。
- **エラーのときの動き**: どの失敗も 8。`run_plsql.sh` の 12（接続できない）も 8 に変える（:22-24）。
- **再実行**: 3.1 の「再実行」のとおり、手順 2 が済んだ後の失敗から流し直すと、処理日がもう 1 営業日進む。

### 3.7 recv_wait.sh（シェル）

- **目的**: 群のフォルダの受信完了フラグ（`*.end`）が決まった数だけそろうまで待つ（`shell/recv_wait.sh:4-8`）。
- **呼び出し元**: `D02_010`（`prm="CIF"`）、`D03_010`（`"LOAN"`）、`D04_010`（`"ACC"`）、`M02_010`（`"SIN"`）（`jobnet/CDWH_DAILY.txt:95,149,203`、`jobnet/CDWH_MONTH_RPT.txt:40`）。
- **処理の流れ**:
  1. `batch.env` を読む（:23）。
  2. 群からフォルダと数を決める: `CIF` は `/cdwh/recv/cif` で 3、`LOAN` は `/cdwh/recv/loan` で 6、`ACC` は `/cdwh/recv/acc` で 2、`SIN` は `/cdwh/recv/sin` で 1（:28-32。`CDWH_RECV=/cdwh/recv` は `shell/batch.env:38`）。ほかは 8（:33-35）。
  3. フォルダが無ければ 8（:37-40）。
  4. 上限を `RECV_TIMEOUT_MIN`（180 分。`shell/batch.env:46`）× 60 秒にする（:43）。
  5. フォルダの直下にある `*.end` の数を数え（:47）、数以上なら 0 で終わる（:48-51）。上限を過ぎたら、着いたフラグの名前を出して 8 で終わる（:52-56）。どちらでもなければ `RECV_POLL_SEC`（60 秒。`shell/batch.env:47`）待って 5 へ戻る（:57）。
- **業務の規則**: 数えるのは名前を問わず `*.end` の数で、数以上でそろったとみなす（:47-48）。フラグは日付の付かない名前で、HULFT の集信後ジョブが `touch` で作る（`data/hulft/hulft_job.prm:82-86` ほか）。cif・loan・acc のフラグは日次終了の受信ファイル退避（`archive_recv.sh`。ジョブ `D11_030`）が消し（`shell/archive_recv.sh:48-51`）、sin のフラグは `load_sin.sh` が消す（`shell/load_sin.sh:80-82`）。前日のフラグが消えずに残っていると、着いたかどうかを見ずにすぐ 0 で終わる（5. の 3）。
- **エラーのときの動き**: 群の誤り、フォルダが無い、時間切れは 8。`find` のエラーは捨てている（`2>/dev/null`。:47）。
- **再実行**: 状態を持たない。フラグがそろっていればすぐ終わる。

### 3.8 load_cif.sh・load_loan.sh・load_acc.sh（シェル）

3 本は同じ形を写したシェルで、`diff` で比べた違いは、見出しのコメント、取り込むファイルの並び `FILES`、受信フォルダ `RECV_DIR`、ログの文言、`load_acc.sh` の `acc_balance` だけ `direct=true` を付ける分岐（`shell/load_acc.sh:93-97`。理由はコメントに「約 200 万行あるので」とある :26）である。手順は `load_cif.sh` の行で書く。

- **目的**: 受信ファイルを SQL*Loader で STG 表に取り込み、トレーラ件数を `CTL_FILE_RECV` に記録する。件数の照合は次のジョブ（`PKG_FILE_RECV_CHECK`）が行う（`shell/load_cif.sh:4-6`）。
- **呼び出し元**: `D02_020`、`D03_020`、`D04_020`。`prm=` は無い（`jobnet/CDWH_DAILY.txt:103-114,157-168,211-222`）。
- **処理の流れ**:
  1. `batch.env` を読む（:22）。
  2. `get_proc_date` で処理日を取り、8 桁の数字でなければ 8（:29-33）。`/cdwh/work/<処理日>` を作る（:34-35）。
  3. `FILES` の並びの順に、ファイルごとに `load_one` を呼ぶ。1 つでも失敗すれば、そこで 8 で終わる（:90-92）。並びは、cif が `cif_customer`・`cif_address`・`cif_group`（:25）、loan が `ln_contract`・`ln_balance`・`ln_repay_sched`・`ln_repay_result`・`ln_collateral`・`ln_guarantee`（`shell/load_loan.sh:26-27`）、acc が `acc_balance`・`acc_txn`（`shell/load_acc.sh:27`）。
  4. `load_one` の中（:39-86）:
     1. `/cdwh/recv/<群>/<名前>.dat` が無いか空なら 8（:45-48）。
     2. 最後の行を読み、`\r` を除き、`T,<数字>` の形でなければ 8。数字を 10 進の件数にする（:51-57）。
     3. `/cdwh/ctl/<名前>.ctl` の `__PROC_DATE__` を処理日に置き換えて `/cdwh/work/<処理日>/<名前>.ctl` に書く（:60）。
     4. `sqlldr userid="${CDWH_CONN_OWN}"`（表の持ち主の接続。`shell/batch.env:31`）で、上の制御ファイルと受信ファイルを取り込む。ログと不良は `/cdwh/log/<名前>_<処理日>.log`・`.bad`、`errors=0`（:61-63）。終了コードが 0 以外なら 8（:64-69）。SQL*Loader は行の拒否・読み飛ばし・中断があると 2 を返すので、拒否や読み飛ばしが 1 行でもあれば 8 になる【事実】（`product-behavior.md` の「SQL*Loader」）。
     5. 受信ファイルの更新日時を取り（:71）、`run_sql` で `CTL_FILE_RECV` に `MERGE` して `COMMIT` する（:72-82）。項目は `40-dataflow.md` の 2.2。失敗すれば 8。
- **業務の規則**: 制御ファイルが渡されていないので、取り込み方（`APPEND`/`TRUNCATE` など）、見出し・トレーラの行を読み飛ばすか、`PROC_DATE`・`LOAD_SEQ` の入れ方は【不明】。引き継ぎ資料は「SQL*Loader（TRUNCATE で全件入れ替え）」とし（`docs/README.md:31`）、受信ファイルは各行の先頭 1 文字が H・D・T の区分だとする（`docs/README.md:151`。引き継ぎ資料による）。
- **エラーのときの動き**: どの失敗も 8。ファイルの途中で止まると、前のファイルの取り込みと `CTL_FILE_RECV` の記録は確定したまま残る（ファイルごとに `sqlldr` と `COMMIT` を行うため。:61-63,82）。
- **再実行**: 最初のファイルからやり直す。前の回に取り込んだファイルの STG 表が二重になるかは、制御ファイルの取り込み方による【不明】。`CTL_FILE_RECV` は `MERGE` なので二重にはならず、照合結果は `'0'`（未照合）に戻る（:76-78）。

### 3.9 load_sin.sh（シェル）

- **目的**: 審査システムから届いた自己査定結果（CSV）を外部表の場所に置き、行数を受信ファイル管理に記録してから `PRC_STG_SIN_RATING_LOAD` を呼ぶ。取り込めたら受信完了フラグを消す（`shell/load_sin.sh:4-7`）。
- **呼び出し元**: ジョブ `M02_020`（自己査定取込）。`prm=` は無い（`jobnet/CDWH_MONTH_RPT.txt:48-59`）。
- **処理の流れ**:
  1. `batch.env` を読む（:21）。
  2. 処理日（`get_proc_date`）と対象月（`get_proc_month`）を取り、8 桁・6 桁の数字でなければ 8（:24-29）。対象月はログに出すだけで、取込の条件には使わない（:34。条件はプロシージャが自分で `GET_PROC_MONTH` から決める）。
  3. `/cdwh/recv/sin/sin_rating.csv` が無いか空なら 8（:31,36-39）。
  4. `wc -l` の行数から 1 を引いて件数にする（負なら 0）（:42-46）。
  5. `/cdwh/recv/sin_rating.csv` に `cp -p` で写す。失敗すれば 8（:33,47-50）。外部表は `DIR_CDWH_RECV`（`/cdwh/recv`。`ddl/00_directory.sql:8`）の `sin_rating.csv` を読むので（`ddl/03_stg.sql:315,325`）、写した先と外部表の読む場所は同じフォルダである【事実】。
  6. ファイルの更新日時を取り（:54）、`CTL_FILE_RECV` に `FILE_ID='SIN_RATING'` で `MERGE` して `COMMIT` する（:55-69）。項目は `40-dataflow.md` の 2.2。失敗すれば 8。
  7. `run_plsql.sh PRC_STG_SIN_RATING_LOAD` を呼ぶ。0 以外なら 8（:72-77）。
  8. `/cdwh/recv/sin/sin_rating.end` を `rm -f` で消す。消せなくても警告のログだけで先へ進む（:80-82）。
  9. 0 で終わる（:85）。
- **業務の規則**: 件数は `wc -l`（改行の数）から 1 を引いた数で、見出しの 1 行だけを除き、基準年月や中身は問わない（:42-43）。ファイルを外部表の場所に写した後の元のファイル（`/cdwh/recv/sin/sin_rating.csv`）と写し（`/cdwh/recv/sin_rating.csv`）は、どの処理も消さない（`archive_recv.sh` は sin を対象にしない。`shell/archive_recv.sh:7-8`）。HULFT は次の月の集信で置き換える（`TRANSMODE=REP`。`data/hulft/hulft_rcv.prm:186`）。
- **エラーのときの動き**: どの失敗も 8。フラグを消せないときだけ警告の記録で 0。
- **再実行**: 手順 7 までで失敗したときは、フラグが残っているので、そのまま流し直せる。`CTL_FILE_RECV` は `MERGE` で上書きし、`STG_SIN_RATING` は `TRUNCATE` から入れ直す。手順 8 まで済んだ後に次のジョブ `M02_030` が異常になったとき、`M02_010`（受信待ち）から流し直すと、フラグが無いので新しいフラグを待ち続け、180 分で時間切れになる【事実】（`shell/recv_wait.sh:46-56`）。

## 4. 確認した点

| 項目 | 結果 |
|---|---|
| トランザクション | `PRC_SET_PROC_DATE` は `COMMIT` 1 回（`plsql/prc_set_proc_date.sql:93`）。`RUN` はループの後に 1 回（`plsql/pkg_file_recv_check.sql:146`）。ループの中の確定は無い。`PRC_STG_SIN_RATING_LOAD` は `TRUNCATE` の暗黙の確定（:35）と `COMMIT`（:88）。`SAVEPOINT` 無し。`PRAGMA AUTONOMOUS_TRANSACTION` はこの 3 本には無く、呼び出す `PKG_CTL_COMMON` の 4 本にある（`plsql/pkg_ctl_common.sql:120,151,173,205`）。確定を呼び出し元に任せている所は無い（`run_plsql.sh` の `EXIT 0` で確定する残りも無い）。シェルの `run_sql` の `MERGE` は文の中で `COMMIT` する（`shell/load_cif.sh:82`、`shell/load_sin.sh:65`） |
| 例外 | 3 本とも `WHEN OTHERS` で `ROLLBACK` → `FAIL_RUN` → `RAISE`（`RUN` は -20101 だけ `RAISE` のみ）。握りつぶす所は無い。`RAISE_APPLICATION_ERROR` は -20100・-20101（`RUN`）、-20102〜-20105（`PRC_SET_PROC_DATE`）。例外部の無い `SELECT INTO` は `COUNT_STG` の 12 か所（`COUNT(*)` なので `NO_DATA_FOUND` は起きない）と `PRC_STG_SIN_RATING_LOAD` :63-68（集計なので必ず 1 行）。`PRC_SET_PROC_DATE` の 2 つの `SELECT INTO` は `NO_DATA_FOUND` を受ける入れ子のブロックがある。`CAL_DATE` が主キー（`ddl/01_mst.sql:129`）なので `TOO_MANY_ROWS` は起きない。明示カーソル無し |
| 状態 | パッケージ変数無し、初期化部無し（2.）。`RUN` のループの変数は、トレーラ件数と照合結果を毎回 NULL に戻す（:120-121）。取込件数は毎回 `COUNT_STG` の値で上書きする（:119） |
| 再帰 | 無し |
| 動的 SQL | `PRC_STG_SIN_RATING_LOAD` の `EXECUTE IMMEDIATE 'TRUNCATE TABLE STG_SIN_RATING'`（:35）。文は定数で、組み立てに使う値は無い |
| 暗黙の動作 | 日付と文字の変換はどれも書式を指定している（`TO_CHAR(..., 'YYYY-MM-DD')`、`'YYYYMM'`、`TO_DATE(p_date, 'YYYYMMDD')`）。`LOG_ERROR` のメッセージで数値を文字に連結する所（`plsql/pkg_file_recv_check.sql:137-138,149`、`plsql/prc_stg_sin_rating_load.sql:81`）は数値の暗黙の変換で、`NLS_DATE_FORMAT` には頼らない。NULL: `NVL(v_trailer_cnt, 0)`（:140）、`TRAILER_CNT` が NULL なら `'9'`（:124）、除外件数の `SUM` が NULL のとき警告を出さない（:64,79）。`SYSDATE` は使わず、日付は `CTL_PROC_DATE` から取る。`UPD_TS` は `SYSTIMESTAMP` |
| 計算 | 丸め無し。件数の足し算だけ（`plsql/pkg_file_recv_check.sql:140-141`）。`LISTAGG` の結果は `SUBSTR(..., 1, 380)`（:67）、さらに `LOG_ERROR` が `KEY_INFO` を 400 文字で切る（`plsql/pkg_ctl_common.sql:224`）。`v_message` は `VARCHAR2(400)`（:106）で、群の名前と件数だけなので超えない |
| 同じ形のかたまり | `COUNT_STG` の 12 かたまりを型と照らした（3.3）。方法: `grep -c "WHERE PROC_DATE = p_proc_date"` が 12 でかたまりの数と合うことを確かめ、`WHEN` のファイル ID と `FROM` の表名の対を 12 組とも目で読んで、表名が `STG_` ＋ ファイル ID になっていることを確かめた。違いは無し。取込シェル 3 本も `diff` で比べ、違いは 3.8 に書いた所だけ。棚卸しに「型との違いの候補」は挙がっていない |
| 問い合わせの書き方 | 階層の問い合わせ、`WITH`、`UNION` は無い。`PRC_STG_SIN_RATING_LOAD` の検査の条件は、登録（:54-58）と除外の数え方（:70-75,78）で同じ 3 つを 2 回書いている。2 つを見比べ、条件の式と向き（`REGEXP_LIKE(..., '^[0-9]{10}$')`、`EXISTS ... oc.OBLIGOR_CLASS = ...`、`BASE_YM = v_base_ym`）が同じことを確かめた。通らない処理（定数で成り立たない条件、コメントにされた行）は無し |
| 性能と排他 | `BULK COLLECT`・`FORALL`・カーソルループ無し。`RUN` のループは最大 6 回で、1 回ごとに STG 表を `PROC_DATE` で数える（全件を読むかは索引次第。STG 表に索引の定義は無い。`ddl/03_stg.sql` に `CREATE INDEX` が無い）。`FOR UPDATE`・`LOCK TABLE` 無し。`PRC_STG_SIN_RATING_LOAD` は外部表を 2 回読む（:53,77） |
| 権限と外とのやり取り | `AUTHID` の指定無し（3 本とも）。指定が無いときは定義者権限になると考えられる【推測】（製品の標準の動きとして）。DB リンク、`UTL_FILE`、`UTL_HTTP`、`DBMS_SCHEDULER` などは無い（ログファイルの書き出しは `PKG_CTL_COMMON.LOG_ERROR` が `DIR_CDWH_LOG` に行う）。外部表 `STG_SIN_RATING_EXT` の読む先は `DIR_CDWH_RECV`＝`/cdwh/recv`、不良とログは `DIR_CDWH_LOG`＝`/cdwh/log` の `sin_rating.bad`・`sin_rating.log`（`ddl/03_stg.sql:315,319-320`、`ddl/00_directory.sql:8,12`）。`CDWH` には `DIR_CDWH_RECV` の `READ`、`DIR_CDWH_LOG` の `READ, WRITE` が付く（:15,17）。不良・ログのファイルを毎回上書きするか追記するかは【不明】（外部表の動きは参考資料に無い）。トリガー、シノニム、ビュー、一時テーブルは、このまとまりが読み書きする表には無い（`ddl/03_stg.sql`、`ddl/02_ctl.sql`、`ddl/01_mst.sql` の該当の表に `GLOBAL TEMPORARY` もトリガーも無い） |
| 起動シェル | 呼び出し: `run_plsql.sh` が `sqlplus -s -L` に `WHENEVER OSERROR EXIT 8`、`WHENEVER SQLERROR EXIT 8 ROLLBACK`、`ALTER SESSION SET CURRENT_SCHEMA = CDWH`、`BEGIN <呼ぶ文>; END;`、`EXIT 0` を渡す（`shell/run_plsql.sh:63-74`）。引数は位置で渡し、単一引用符は 2 つに重ねる（:48-57）。終了コード: `sqlplus` の値をパイプなしで受け（:63,75）、0 なら 0、接続エラーの文字があれば 12、それ以外は 8（:78-91）。エラーでも 0 を返す経路は無い。接続は `run_plsql.sh` の中に平文で書いた接続文字列 `CONNECT_STR`（:24。値は写さない）で、`batch.env` の「パスワードはシェルに書かない」（`shell/batch.env:5-6`）と食い違う（5. の 4）。`run_sql` と `sqlldr` はウォレットの別名（`shell/batch.env:30-31`）。処理日は全シェルが `get_proc_date` で `CTL_PROC_DATE` から取り、`date` は作業フォルダの名前以外（ログの時刻、受信ファイルの更新日時）にしか使わない。同じファイルを 2 か所で評価する所: `load_sin.sh` は行数を数える（:42）のと写す（:47）のが別で、間にファイルが置き換わると違うものを指す（HULFT の集信は `recv_wait.sh` がフラグを見た後なので、ふつうは起きない【推測】）。多重起動の防止は無い。入力が無いとき: 受信ファイルが無い・空なら 8（`shell/load_cif.sh:45-48`、`shell/load_sin.sh:36-39`） |
| ジョブ（JP1） | 終了判定は 13 ジョブ（`D01_010`、`D02_010`〜`D04_030` の 9、`M02_010`〜`M02_030` の 3）とも `jd=cod; wth=0; tho=4;`。0 は正常、1〜4 は警告、5 以上は異常【事実】（`jp1-unit-definition.md`）。このまとまりのシェルが返すのは 0・8・12 で、警告に入る値は無い。異常で後続（同じジョブネットの次のジョブ、次のネストジョブネット）は動かない【事実】（同）。`abr=`・`ha=` は無い（`abr=` 省略は `n`。`ha=` は「指定なし」）。各ネストジョブネットの後ろに `ty=rj` の `R_JN_D01_START`〜`R_JN_D04_RECV_ACC`、`R_JN_M02_RATING`（異常通知 `notify.sh`）がある（`jobnet/CDWH_DAILY.txt:46-49,664-695`、`jobnet/CDWH_MONTH_RPT.txt:17,291`）。`ty=rj` は参考資料に無いので種類は【不明】。開始時刻: `CDWH_DAILY` 19:30（`jobnet/CDWH_DAILY.txt:28`）、`JN_D02_RECV_CIF` 20:30・`JN_D03_RECV_LOAN` 21:00・`JN_D04_RECV_ACC` 21:30（:83,137,191）、`CDWH_MONTH_RPT` 18:00（`jobnet/CDWH_MONTH_RPT.txt:12`）。`JN_M02_RATING` は `CDWH_DAILY` の `D01_010` と順序で結ばれておらず、受信待ちが長引くと処理日の更新と重なりうる（5. の 7）。`etm=` は参考資料に無いので【不明】。実行ユーザーは `cdwhbat`、ホストはルートの `ex="cdwh-bat01"` を継ぐと考えられる【推測】 |

## 5. 人の判断が要る所

| # | 種類 | 内容 | 根拠 | 確かめる相手・資料 |
|---:|---|---|---|---|
| 1 | 不具合の可能性 | `day_start.sh`（日次開始）は、`PRC_SET_PROC_DATE`（処理日付更新）が処理日を進めて確定した後に、処理日の取得と作業フォルダの作成を行い、失敗すると 8 で終わる。`PRC_SET_PROC_DATE` の `NEXT` は毎回「今の処理日の翌営業日」に進めるので、`D01_010`（処理日更新）をそのまま流し直すと処理日がもう 1 営業日進み、1 日分の処理が飛ぶ。引き継ぎ資料は「プログラムは同じ処理日で流し直してよい作り」としており（資料のとおりなら）、ソースと食い違う。 | `plsql/prc_set_proc_date.sql:39-44,93`、`shell/day_start.sh:20-40`、`docs/README.md:161` | 運用担当（`D01_010` の再実行の手順、手で `SET` に戻しているか） |
| 2 | 不具合の可能性 | 群 `SIN` の照合では、トレーラ件数がファイルの行数−1（全部の基準年月、除外した行を含む）、取込件数が `STG_SIN_RATING` の行数（対象月で検査に合った行だけ）なので、`PRC_STG_SIN_RATING_LOAD` が警告（`W` `SIN001`）として除外した行や、対象月以外の行が 1 行でもあると、`M02_030`（件数照合）は必ず不一致（`RCV001`）で異常になり、`JN_M02_RATING`（債務者区分・引当基礎）の後続（`M02_040` 以降）が動かない。除外を警告にとどめた取込と、照合とで扱いが食い違って見える。 | `shell/load_sin.sh:42-46,61`、`plsql/prc_stg_sin_rating_load.sql:54-59,79-83`、`plsql/pkg_file_recv_check.sql:83-84,124,134-138,147-151` | 審査システムの担当・業務部門（ファイルに対象月以外の行や不正な行が入ることがあるか、入ったときに止めるのが意図か） |
| 3 | 不具合の可能性 | 受信完了フラグは日付の付かない名前で、`recv_wait.sh`（受信待ち）は名前を問わず `*.end` の数だけを見る。cif・loan・acc のフラグは日次終了の `D11_030`（受信ファイル退避）でしか消えないので、前の日が `JN_D11_END` まで進まなかった（または `archive_recv.sh` が消せずに警告で終わった）とき、次の日の受信待ちは新しいファイルが着く前にすぐ終わり、取込は残っている前の日のファイル（名前に日付が無い）を新しい処理日で取り込む。トレーラ件数とは合うので、件数照合では気づけない。前提の状況はソースの外の運用で決まる。 | `shell/recv_wait.sh:5-8,47-48`、`shell/archive_recv.sh:48-51`、`shell/load_cif.sh:10,41,51-57`、`data/hulft/hulft_job.prm:82-86` | 運用担当（前の日が止まったときにフラグと受信ファイルを片づける手順があるか） |
| 4 | 不具合の可能性 | `run_plsql.sh` は接続の利用者とパスワードを平文で書いた `CONNECT_STR` で接続し、ウォレットを使っていない。共通ファイルの見出しと引き継ぎ資料は「パスワードはこのファイルにもシェルにも書かない」としている（資料のとおりなら食い違う）。値は写さない。 | `shell/run_plsql.sh:24,63`、`shell/batch.env:5-6`、`docs/README.md:10` | 基盤管理者・セキュリティ担当 |
| 5 | 業務の意図 | `PRC_STG_SIN_RATING_LOAD` は基準年月が対象月でない行を、ログにも件数にも出さずに読み飛ばす（入力件数は対象月の行の数）。対象月の行が 0 件でも警告（`SIN002`）だけで正常に終わり、見出しだけのファイルならトレーラ件数も 0 なので件数照合も通り、債務者区分の判定へ進む。 | `plsql/prc_stg_sin_rating_load.sql:54,63,78,84-87`、`shell/load_sin.sh:42-46` | 業務部門（自己査定結果が 0 件の月を止めずに進めてよいか） |
| 6 | 業務の意図 | `PRC_SET_PROC_DATE` の `SET` は、新しい処理日が月末営業日のときだけ `PROC_MONTH`（月次処理の対象月）を変え、それ以外は今の値のまま残す。前回処理日も、更新前の処理日ではなくカレンダーの前営業日を入れる。障害で前の月の日に戻したときなどに、処理日と対象月・前回処理日の組が実際に流した順と合わなくなりうる。 | `plsql/prc_set_proc_date.sql:50-54,81,84-87` | 運用担当（`SET` の使い方と、使った後の確かめ方） |
| 7 | 不明 | `CDWH_MONTH_RPT`（月次 当局向け報告・経営月報）は 18:00 に始まり、`M02_010`（受信待ち）は最大 180 分待つ。`CDWH_DAILY` の `D01_010` は 19:30 に処理日を進める。両者は `ar=` で結ばれていないので、`load_sin.sh` が `CTL_FILE_RECV` を書いた（:24,57）後で `M02_030` が処理日を取る（`plsql/pkg_file_recv_check.sql:109`）までの間に処理日が変わると、照合は当日の記録が無い（`RCV002`）で異常になると考えられる【推測】。`STG_SIN_RATING` の `PROC_DATE` と `CTL_FILE_RECV` の `PROC_DATE` が別の日になることもありうる。実際の実行日と自己査定結果の届く時刻はカレンダーと運用で決まる。 | `jobnet/CDWH_MONTH_RPT.txt:11-13`、`jobnet/CDWH_DAILY.txt:27-29`、`shell/batch.env:46`、`shell/load_sin.sh:24,57`、`plsql/prc_stg_sin_rating_load.sql:30` | JP1 の運用担当（第 3 運用日の自己査定結果の到着時刻、重なったときの扱い） |
| 8 | 不明 | `load_cif.sh`・`load_loan.sh`・`load_acc.sh` は `sqlldr` の終了コードが 0 以外なら 8 にし、SQL*Loader は読み飛ばしがあるだけでも 2 を返す。引き継ぎ資料は受信ファイルに見出し（H）とトレーラ（T）の行があるとする。制御ファイルがそれらを `WHEN` で読み飛ばしていれば毎回 2 が返って 8 になると考えられ、取り込んでいれば（トレーラ件数がデータの行だけを数えるなら）STG 表の件数がトレーラ件数より多くなると考えられる【推測】。今の動きが成り立つ制御ファイルの書き方はソースから決められない。制御ファイルが渡されていないので、見出し・トレーラの扱い、取り込み方（`APPEND`/`TRUNCATE`）、`PROC_DATE` の入れ方が分からず、`COUNT_STG` の数え方が正しいかを決められない。 | `shell/load_cif.sh:51-69`、`product-behavior.md` の「SQL*Loader」、`docs/README.md:31,151`、`plsql/pkg_file_recv_check.sql:62` | DBA・運用担当（`/cdwh/ctl/*.ctl` の中身） |
| 9 | 不明 | 返済実績のファイル `ln_repay_result.dat` は HULFT で追加（`TRANSMODE=MOD`）で集信する。同じ日に 2 回届くとファイルの途中にもトレーラの行が入り、`load_loan.sh` は最後の行のトレーラ件数だけを記録する。そのとき STG 表の件数と照合がどうなるかは、制御ファイルが無いので分からない。 | `data/hulft/hulft_rcv.prm:106`、`shell/load_loan.sh:53-59` | 運用担当・融資システムの担当 |
| 10 | 不明 | `load_sin.sh` のトレーラ件数は `wc -l`（改行の数）−1 で数える。最後の行に改行が無い、末尾に空の行がある、項目の中に改行がある、などのとき、外部表が読む行の数とずれ、件数照合が不一致になると考えられる【推測】。審査システムのファイルの形が分からない。 | `shell/load_sin.sh:42-43`、`ddl/03_stg.sql:317,322` | 審査システムの担当 |
| 11 | 不明 | 外部表は `REJECT LIMIT 0` なので、読めない行（顧客番号が 11 桁以上など）が 1 行でもあると、`PRC_STG_SIN_RATING_LOAD` の検査（警告で除外）に来る前に文全体がエラーになり、`M02_020` は異常で終わると考えられる【推測】（外部表の拒否の動きは参考資料に無い）。どの誤りが警告の除外になり、どの誤りがジョブの異常になるかの線引きが意図どおりかは、外部表の動きを確かめないと決まらない。 | `ddl/03_stg.sql:304,327`、`plsql/prc_stg_sin_rating_load.sql:55,92` | DBA |
| 12 | 不明 | `load_sin.sh` は取込が終わると受信完了フラグを消す。次の `M02_030` が異常になったとき、`M02_010` から流し直すと新しいフラグを待って時間切れになり、`M02_020` から流し直す必要がある。再実行をどのジョブから行う手順になっているかは、ソースの外にある。 | `shell/load_sin.sh:80-82`、`shell/recv_wait.sh:46-56`、`jobnet/CDWH_MONTH_RPT.txt:30-32` | JP1 の運用担当 |
| 13 | 不明 | `PRC_SET_PROC_DATE` の `SET`（障害時の手修正用）を呼ぶジョブは無い。誰がどう流すか（`run_plsql.sh PRC_SET_PROC_DATE SET <日付>` と手で打つのか）は入力に無い。 | `plsql/prc_set_proc_date.sql:7,50-54`、`shell/day_start.sh:20` | 運用担当 |
| 14 | 不明 | `day_start.sh`・`load_sin.sh` から入れ子で呼ぶ `run_plsql.sh` の `JOB_ID` は、ジョブの `env=` が子のシェルに引き継がれると考えられる【推測】。引き継がれないと `'MANUAL'` になり、実行管理の `JOB_ID` がジョブ名で残らない。 | `shell/run_plsql.sh:33`、`jobnet/CDWH_DAILY.txt:67`、`jobnet/CDWH_MONTH_RPT.txt:53` | JP1 の運用担当（ジョブの環境変数の渡り方） |

種類別の件数: 不具合の可能性 4、業務の意図 2、不明 8、計 14。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 3） |
