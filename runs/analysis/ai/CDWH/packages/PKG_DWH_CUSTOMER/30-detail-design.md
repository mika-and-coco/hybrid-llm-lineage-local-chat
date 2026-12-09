# PKG_DWH_CUSTOMER 詳細設計書

> 対象: まとまり 4「顧客の統合」。`PKG_DWH_CUSTOMER`（顧客統合（履歴））、`PRC_DWH_CUSTOMER_CONTACT`（顧客連絡先統合）、`PRC_DWH_CREDIT_GROUP`（与信グループ統合）。ソースは `plsql/pkg_dwh_customer.sql`（171 行。仕様部 `:17-23`、本体 `:26-169`）、`plsql/prc_dwh_customer_contact.sql`（107 行）、`plsql/prc_dwh_credit_group.sql`（70 行）。根拠は「ファイル名:行番号」（`input/CDWH/` からの道）。
> 表記: 【事実】/【推測】/【不明】/【データ】。
> 関連: 概要は `10-overview.md`、機能の単位の説明は `20-basic-design.md`、項目の移送と編集は `40-dataflow.md`。

## 1. サブプログラムの一覧

| 名前 | 公開 / 非公開 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `PKG_DWH_CUSTOMER.RUN`（入口） | 公開 | `PROCEDURE` | 顧客基本（受信）の当日分を、顧客（履歴）`DWH_CUSTOMER` に有効期間つきの版として反映する（当日分の戻し → 変わった顧客の版を閉じる → 新しい版を入れる） | ジョブ `D05_010`（顧客履歴）→ `run_plsql.sh` | `plsql/pkg_dwh_customer.sql:20-22`（仕様部）、`:33-168`（本体） |
| `PRC_DWH_CUSTOMER_CONTACT`（顧客連絡先統合） | 単独 | `PROCEDURE` | 顧客住所・連絡先（受信）の当日分で、顧客連絡先 `DWH_CUSTOMER_CONTACT` を最新の状態に入れ替え（MERGE と削除）、都道府県コードを付ける | ジョブ `D05_020`（顧客連絡先）→ `run_plsql.sh` | `plsql/prc_dwh_customer_contact.sql:18-105` |
| `PRC_DWH_CREDIT_GROUP`（与信グループ統合） | 単独 | `PROCEDURE` | 与信グループ（受信）の当日分を、与信グループ（履歴）`DWH_CREDIT_GROUP` に MERGE する | ジョブ `D05_030`（与信グループ）→ `run_plsql.sh` | `plsql/prc_dwh_credit_group.sql:16-68` |

本数: 公開 1、非公開 0、単独 2、計 3。

## 2. パッケージの状態

| 変数・定数 | 型と初期値 | 意味 | 設定する所 | 読む所 |
|---|---|---|---|---|
| `c_program_id`（プログラムID【推測】） | `CONSTANT VARCHAR2(30) := 'PKG_DWH_CUSTOMER'` | 実行管理に記録するプログラム ID | 宣言だけ（`plsql/pkg_dwh_customer.sql:28`） | `RUN` の `START_RUN` 呼び出し（`:43`） |
| `c_max_date`（無期限の日【推測】） | `CONSTANT DATE := DATE '9999-12-31'` | 現在の版の有効終了日 | 宣言だけ（`:29`） | `RUN` の開き直し（`:55`）、新しい版の登録（`:134`） |

- パッケージ変数（定数でないもの）、型、カーソル、初期化部: 無し【事実】（`plsql/pkg_dwh_customer.sql:26-169` に宣言は上の 2 つの定数だけ）。セッションをまたいで残る状態は無い。
- 単独の 2 本は、それぞれの中だけで使う定数 `c_program_id`（`plsql/prc_dwh_customer_contact.sql:22`、`plsql/prc_dwh_credit_group.sql:20`）と局所変数を持つ。パッケージの状態ではないので、3 節の各サブプログラムに書く。
- 呼び出し先 `PKG_CTL_COMMON`（実行管理共通）はパッケージ変数 `g_run_id`・`g_program_id` を持ち、`START_RUN` が設定し、`LOG_ERROR` が読む（`plsql/pkg_ctl_common.sql:61-62,123-124,134,214-216`）。このまとまりの 3 本はそれを直接読み書きしない。

## 3. サブプログラムの詳細

### 3.1 PKG_DWH_CUSTOMER.RUN（公開）

- **目的**: 顧客管理から毎日全件で届く顧客基本を、顧客（履歴）`DWH_CUSTOMER` に反映する。属性が変わった顧客だけ今の版を前日で閉じ、処理日から有効な新しい版を作る。新しい顧客には最初の版を作る（見出し `plsql/pkg_dwh_customer.sql:5-7`）。
- **呼び出し元**: ジョブ `D05_010`（顧客履歴）→ `run_plsql.sh`（ジョブから PL/SQL のプログラムを呼ぶ共通のシェル）が `PKG_DWH_CUSTOMER.RUN('D05_010')` を組み立てて実行する（`jobnet/CDWH_DAILY.txt:246-258`、`shell/run_plsql.sh:31-57,63-74`）。1 番目の実引数は環境変数 `JOB_ID`（`env="JOB_ID=D05_010"`。`jobnet/CDWH_DAILY.txt:252`）の値で、無ければ `'MANUAL'`（`shell/run_plsql.sh:33`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id`（ジョブID【推測】） | `VARCHAR2` | IN | 実行管理に記録するジョブ ID | 中身を検査せず `START_RUN` に渡すだけ（`:43`）。シェルが `^[A-Za-z0-9_]{1,30}$` の形だけを通す（`shell/run_plsql.sh:40-43`） |

  戻り値は無い（`PROCEDURE`）。

- **処理の流れ**:
  1. 実行管理に開始を記録し、実行 ID を受け取る。`PKG_CTL_COMMON.START_RUN('PKG_DWH_CUSTOMER', p_job_id)`（`:43`）。失敗しても例外にならず NULL が返る（`plsql/pkg_ctl_common.sql:136-140`）。
  2. 処理日を取る。`PKG_CTL_COMMON.GET_PROC_DATE`（`CTL_PROC_DATE`（処理日付管理）の `SYSTEM_ID='CDWH'` の `PROC_DATE`。`:44`、`plsql/pkg_ctl_common.sql:66-78`）。行が無ければ -20001 の例外。
  3. 入力件数を数える。`STG_CIF_CUSTOMER`（顧客基本（受信））の `PROC_DATE = 処理日` の行数を `v_in_cnt` に入れる（`:45-48`）。件数での判定は無い（0 件でも先へ進む）。
  4. 再実行に備えた戻し（その 1）: `DWH_CUSTOMER` から `INS_PROC_DATE = 処理日` の行（この処理日に作った版）を消す（`:52-53`）。
  5. 再実行に備えた戻し（その 2）: `DWH_CUSTOMER` の `EFF_TO = 処理日 − 1` かつ `UPD_PROC_DATE = 処理日` の行（この処理日に閉じた版）を、`EFF_TO = 9999-12-31`、`CURRENT_FLG = '1'`、`UPD_TS = SYSTIMESTAMP` に戻す（`:54-59`）。`UPD_PROC_DATE` は戻さない（処理日のまま残る）。
  6. 属性が変わった顧客の今の版を閉じる（`MERGE`。`:63-104`）。
     - 入口 `src`: `STG_CIF_CUSTOMER` の `PROC_DATE = 処理日` の行。`BIRTH_YMD`・`OPEN_YMD` を `TO_DATE(…, 'YYYYMMDD')` で日付に、`EMPLOYEE_CNT`・`ANNUAL_SALES` を `TO_NUMBER` で数値にする（`:65-80`）。`CUST_KBN` は選んでいない（`:66-77`）。
     - `src` と `DWH_CUSTOMER` の `CURRENT_FLG = '1'` の行を `CUST_NO` で結合し（`:84-86`）、下の 11 の比べる列のどれか 1 つでも違う行を残す（`:87-97`）。結果の列は `CUST_NO`、`EFF_FROM`（`:81-82`）。
     - `ON (d.CUST_NO = chg.CUST_NO AND d.EFF_FROM = chg.EFF_FROM)` に当たった行（その顧客の今の版）を、`EFF_TO = 処理日 − 1`、`CURRENT_FLG = '0'`、`UPD_PROC_DATE = 処理日`、`UPD_TS = SYSTIMESTAMP` に更新する（`:99-104`）。`WHEN NOT MATCHED` は無い。
     - 更新した行数を `v_close_cnt` に入れる（`:105`）。
  7. 今の版が無い顧客に新しい版を入れる（`INSERT ... SELECT`。`:109-156`）。入口 `src` は手順 6 と同じ形で、`CUST_KBN` を加えたもの（`:115-131`）。`DWH_CUSTOMER` に同じ `CUST_NO` で `CURRENT_FLG = '1'` の行が無い顧客だけを登録する（`:153-156`）。手順 6 で閉じた顧客と、初めて届いた顧客が当たる。項目は `40-dataflow.md` の 2.1。登録した行数を `v_ins_cnt` に入れる（`:157`）。
  8. 確定する（`COMMIT`。`:158`）。
  9. 情報のログを書く。`PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'I', 'CUS001', '顧客履歴を反映しました（閉じた版 <v_close_cnt> 件、新しい版 <v_ins_cnt> 件）', NULL)`（`:159-161`）。
  10. 実行管理に正常終了を記録する。`END_RUN(v_run_id, v_in_cnt, v_close_cnt + v_ins_cnt)`（`:162`）。

  手順 6 の比べる列（同じ形の条件が 11 個並ぶ。`DECODE(src.<列>, c.<列>, 0, 1) = 1` を `OR` でつなぐ）を 1 つずつ照らした結果:

  | # | 比べる列（`src` 側 / `c` 側） | 行 | 型との違い |
  |---:|---|---|---|
  | 1 | `CUST_NAME_KANJI` / `CUST_NAME_KANJI` | `:87` | 無し |
  | 2 | `CUST_NAME_KANA` / `CUST_NAME_KANA` | `:88` | 無し |
  | 3 | `BIRTH_DATE` / `BIRTH_DATE` | `:89` | 無し |
  | 4 | `GENDER_CD` / `GENDER_CD` | `:90` | 無し |
  | 5 | `INDUSTRY_CD` / `INDUSTRY_CD` | `:91` | 無し |
  | 6 | `MAIN_BRANCH_CD` / `MAIN_BRANCH_CD` | `:92` | 無し |
  | 7 | `CORP_NO` / `CORP_NO` | `:93` | 無し |
  | 8 | `EMPLOYEE_CNT` / `EMPLOYEE_CNT` | `:94` | 無し |
  | 9 | `ANNUAL_SALES` / `ANNUAL_SALES` | `:95` | 無し |
  | 10 | `OPEN_DATE` / `OPEN_DATE` | `:96` | 無し |
  | 11 | `DECEASED_FLG` / `DECEASED_FLG` | `:97` | 無し |

  11 個とも、両側が同じ列で、`0, 1` と `= 1` の向きも同じ。ただし `DWH_CUSTOMER` の属性の列（`CUST_KBN` から `DECEASED_FLG` までの 12 列。`ddl/04_dwh.sql:13-24`）のうち、`CUST_KBN`（個人法人区分）だけが比べる列に無い（5 節の #1）。
  手順 6 と手順 7 の入口 `src`（同じ形の `WITH` 句が 2 つ）を 1 行ずつ見比べると、違いは手順 7 にだけ `s.CUST_KBN` がある所（`:117`）だけで、変換の式と条件は同じ（`:66-79` と `:116-130`）。

- **業務の規則**:

  | 判定 | 条件 | 結果 | 根拠 |
  |---|---|---|---|
  | 変わった顧客 | 今の版（`CURRENT_FLG='1'`）がある顧客で、上の 11 列のどれかが当日の受信と違う。`DECODE` は NULL どうしを同じとみなす（見出し `:11`） | 今の版を処理日 − 1 で閉じ、処理日から有効な新しい版を作る | `:84-104`、`:153-156` |
  | 変わっていない顧客 | 今の版があり、11 列がすべて同じ（`CUST_KBN` だけが違う場合も含む） | 何もしない | `:87-97` |
  | 新しい顧客 | 今の版が無い | 処理日から有効な最初の版を作る（`EFF_FROM` は処理日。取引開始日ではない） | `:133`、`:153-156` |
  | 受信に無くなった顧客 | `DWH_CUSTOMER` に今の版があり、当日の受信に無い | 何もしない（閉じない）。見出しは「顧客管理側で削除は起きない前提」とする | 見出し `:12`、`:84-86`（内部結合） |

  - 版の有効期間: 新しい版は `EFF_FROM = 処理日`、`EFF_TO = 9999-12-31`。閉じた版は `EFF_TO = 処理日 − 1`（暦の前日。前の処理日ではない）（`:101`、`:133-134`）。処理日が休業日をとばしても、期間は暦の上で切れ目なく続く【事実】。
  - 型の変換: `TO_DATE(BIRTH_YMD,'YYYYMMDD')`、`TO_DATE(OPEN_YMD,'YYYYMMDD')`、`TO_NUMBER(EMPLOYEE_CNT)`、`TO_NUMBER(ANNUAL_SALES)`（`:69,74-76`、`:120,125-127`）。変換できない値が 1 行でもあると、文がエラーになり処理全体が止まる【事実】。`TO_NUMBER` は書式を指定していないので、小数点の文字はセッションの NLS の設定で決まる【推測】（`batch.env` の `NLS_LANG=JAPANESE_JAPAN.AL32UTF8`。`shell/batch.env:19`）。
  - 計算・丸め: 無し。ただし `ANNUAL_SALES` は登録先が `NUMBER(15)`（小数部なし。`ddl/04_dwh.sql:22`）なので、受信に小数があると登録のときに丸まり、次の日の比べ（`:95`）で丸める前の値と違うと判定される【推測】（列の定義から。受信の値の形は制御ファイルが無く【不明】）。`EMPLOYEE_CNT`（`NUMBER(7)`）も同じ。
- **トランザクション**: 手順 4〜7 は 1 つのトランザクションで、手順 8 の `COMMIT`（`:158`）でまとめて確定する。途中でエラーになると例外部の `ROLLBACK`（`:165`）で手順 4〜7 の変更はすべて取り消される。`START_RUN`・`LOG_ERROR`・`END_RUN`・`FAIL_RUN` は自律トランザクションで、それぞれの中で確定する（`plsql/pkg_ctl_common.sql:120,151,173,205`）。シェルの SQL*Plus の `EXIT 0` での確定（`product-behavior.md` の「SQL*Plus」）は、`COMMIT` の後なので確定するものが残っていない。
- **エラーのときの動き**: ブロックは 1 段。

  | 段 | 受けるエラー | その後 |
  |---|---|---|
  | `RUN` の例外部（`:163-167`） | `WHEN OTHERS`（手順 2〜10 のすべてのエラー） | `ROLLBACK` → `FAIL_RUN(v_run_id, SQLERRM)` → `RAISE` で呼び出し元に上げ直す |

  - 上げ直した例外で `run_plsql.sh` の `WHENEVER SQLERROR EXIT 8 ROLLBACK` が働き、`sqlplus` は 8 で終わる（`shell/run_plsql.sh:65`、`product-behavior.md` の「SQL*Plus」）。シェルはログに接続エラーの文字が無ければ 8 を返し、JP1 は異常と判定する（`shell/run_plsql.sh:78-91`、`jobnet/CDWH_DAILY.txt:255-257`）。
  - `START_RUN` が失敗して `v_run_id` が NULL のときも処理は進む。手順 7 で 1 行でも登録すると `INS_RUN_ID`（`NOT NULL`。`ddl/04_dwh.sql:27`）に NULL を入れるのでエラーになる。登録が 0 行なら正常に終わり、`END_RUN(NULL, …)` は 1 行も更新しない（`plsql/pkg_ctl_common.sql:153-158`）ので、実行管理には今回の行が残らない（5 節の #2）。
  - `FAIL_RUN`・`LOG_ERROR`・`END_RUN` の中のエラーは、それぞれの中で `DBMS_OUTPUT` に出すだけで、呼び出し元に伝わらない（`plsql/pkg_ctl_common.sql:160-163,189-192,251-254`）。
  - 例外部の無い `SELECT INTO`: 手順 3 の `COUNT(*)` は行が無くても 1 行を返すので `NO_DATA_FOUND` は起きない【事実】。
  - 起こりうる主なエラー: 型の変換の失敗（上の業務の規則）、受信に同じ `CUST_NO` が 2 行あるとき（5 節の #5）。
- **再実行**: 同じ処理日でもう一度流すと、手順 4・5 でこの処理日に作った版を消し、この処理日に閉じた版を開き直してから、手順 6・7 をやり直す。受信の中身が同じなら、結果は 1 回目と同じ版の並びになる【事実】（`:50-59`）。違いは、開き直して閉じ直さなかった版の `UPD_PROC_DATE` が処理日のまま残ることと、`UPD_TS`・`INS_RUN_ID` が新しい値になること（`:54-59`、`:150-151`）。1 回目が途中で止まっていれば、確定した変更は無い（`:158`、`:165`）ので、手順 4・5 は空振りになる。

### 3.2 PRC_DWH_CUSTOMER_CONTACT（単独）

- **目的**: 顧客管理から毎日全件で届く顧客住所・連絡先を、顧客連絡先 `DWH_CUSTOMER_CONTACT` に最新の状態で反映し、住所1 から都道府県コードを付ける。全件ファイルなので、受信に無い連絡先は消す（見出し `plsql/prc_dwh_customer_contact.sql:5-8`）。
- **呼び出し元**: ジョブ `D05_020`（顧客連絡先）→ `run_plsql.sh` が `PRC_DWH_CUSTOMER_CONTACT('D05_020')` を実行する（`jobnet/CDWH_DAILY.txt:259-271`、`shell/run_plsql.sh:53-57`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id`（ジョブID【推測】） | `VARCHAR2` | IN | 実行管理に記録するジョブ ID | 3.1 と同じ（`START_RUN` に渡すだけ。`:29`） |

- **処理の流れ**:
  1. `START_RUN('PRC_DWH_CUSTOMER_CONTACT', p_job_id)` で実行 ID を受け取る（`:29`）。処理日を `GET_PROC_DATE` で取る（`:30`）。
  2. `STG_CIF_ADDRESS`（顧客住所・連絡先（受信））の `PROC_DATE = 処理日` の行数を `v_in_cnt` に入れる（`:34-37`）。
  3. 0 件なら `RAISE_APPLICATION_ERROR(-20131, 'STG_CIF_ADDRESS に当日分がありません')`（`:38-40`）。当日の受信が無いまま全件を消さないための確かめ（コメント `:32`）。
  4. 連絡先を反映する（`MERGE INTO DWH_CUSTOMER_CONTACT`。`:44-83`）。
     - 入口: `STG_CIF_ADDRESS` の `PROC_DATE = 処理日` の行。`ADDR_SEQ` を `TO_NUMBER` で数値にする（`:47`）。都道府県コードは、`MST_CODE`（汎用コードマスタ）の `CODE_TYPE = 'PREF'`、`VALID_FLG = '1'` の行のうち、`ADDRESS1 LIKE CODE_NAME || '%'`（住所1 が名称で始まる）行の `CODE_VALUE` の最小値（`MIN`）。当たる行が無ければ NULL（`:49-53`、見出し `:12-13`）。
     - キー: `CUST_NO` と `ADDR_SEQ`（`:63`）。
     - 当たれば、連絡先の 8 列と `UPD_PROC_DATE`・`UPD_TS` を更新する（`:64-74`）。値が変わったかどうかは見ず、当たった行はすべて更新する。
     - 当たらなければ登録する（`:75-83`）。項目は `40-dataflow.md` の 2.2。
     - 登録と更新の行数の和を `v_merge_cnt` に入れる（`:84`）。
  5. 受信に無くなった連絡先を消す（`:88-93`）。`DWH_CUSTOMER_CONTACT` の全行のうち、`STG_CIF_ADDRESS` の当日分に同じ `CUST_NO` と `TO_NUMBER(ADDR_SEQ)` の行が無いものを消す。消した行数を `v_del_cnt` に入れる（`:94`）。
  6. `COMMIT`（`:95`）。
  7. `LOG_ERROR(v_run_id, 'I', 'CNT001', '顧客連絡先を反映しました（反映 <v_merge_cnt> 件、削除 <v_del_cnt> 件）', NULL)`（`:96-98`）。
  8. `END_RUN(v_run_id, v_in_cnt, v_merge_cnt + v_del_cnt)`（`:99`）。
- **業務の規則**:

  | 判定 | 条件 | 結果 | 根拠 |
  |---|---|---|---|
  | 当日の受信が無い | 当日分が 0 件 | エラー（-20131）で止める。`DWH_CUSTOMER_CONTACT` は触らない | `:38-40` |
  | 受信にある連絡先 | `CUST_NO`・`ADDR_SEQ` が `DWH_CUSTOMER_CONTACT` にある / 無い | 更新 / 登録 | `:63-83` |
  | 受信に無い連絡先 | `DWH_CUSTOMER_CONTACT` にあり、当日の受信に無い | 削除 | `:88-93` |
  | 都道府県コード | 住所1 が有効な `PREF` の名称で始まる行がある / 無い | その `CODE_VALUE` の最小値 / NULL | `:49-53` |

  - 当日分が 1 件でもあれば手順 5 は動くので、受信が途中で切れていると、届かなかった連絡先はすべて消える。件数の照合は前のジョブネットの `D02_030`（件数照合。`PKG_FILE_RECV_CHECK`（受信ファイル件数照合））が行う（棚卸しの 3. の表）。
  - 都道府県の名称を `LIKE` の型にしているので、`CODE_NAME` に `%` や `_` があると、それも型の文字として働く【事実】（`:53`）。
  - `MST_CODE` の `PREF` の行は、初期値の SQL（`plsql/00_param.sql`）に無い（`grep` で `PREF` も `MST_CODE` も見つからない。`MST_CODE` の初期値そのものが無い）。本番に行があるかは【不明】（5 節の #7）。
- **トランザクション**: 手順 4・5 を 1 つのトランザクションで行い、手順 6 で確定する。エラーなら例外部の `ROLLBACK`（`:102`）で両方とも取り消す。
- **エラーのときの動き**: ブロックは 1 段。例外部 `WHEN OTHERS`（`:100-104`）が、手順 3 の -20131 も含めて受け、`ROLLBACK` → `FAIL_RUN(v_run_id, SQLERRM)` → `RAISE`。シェルの終了コードは 3.1 と同じく 8。`FAIL_RUN` が記録するエラーコードは、`SQLERRM` が `ORA-` で始まるので先頭 9 文字（-20131 なら `ORA-20131`）になる（`plsql/pkg_ctl_common.sql:183-187`）。`START_RUN` が NULL を返したときは、手順 4 で 1 行でも登録すると `INS_RUN_ID` の `NOT NULL`（`ddl/04_dwh.sql:68`）でエラーになる。
- **再実行**: 同じ処理日でもう一度流すと、同じ受信で `MERGE` と削除をやり直すだけで、結果の行の並びは同じになる【事実】。`UPD_PROC_DATE`・`UPD_TS` は全行が新しくなる（`:73-74`）。

### 3.3 PRC_DWH_CREDIT_GROUP（単独）

- **目的**: 顧客管理から毎日全件で届く与信グループを、与信グループ（履歴）`DWH_CREDIT_GROUP` に有効期間つきで反映する。同じ顧客が時期をずらして別のグループに属するときは、顧客 1 人に複数の行になる（見出し `plsql/prc_dwh_credit_group.sql:5-11`）。
- **呼び出し元**: ジョブ `D05_030`（与信グループ）→ `run_plsql.sh` が `PRC_DWH_CREDIT_GROUP('D05_030')` を実行する（`jobnet/CDWH_DAILY.txt:272-284`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id`（ジョブID【推測】） | `VARCHAR2` | IN | 実行管理に記録するジョブ ID | 3.1 と同じ（`:26`） |

- **処理の流れ**:
  1. `START_RUN('PRC_DWH_CREDIT_GROUP', p_job_id)`、`GET_PROC_DATE`（`:26-27`）。
  2. `STG_CIF_GROUP`（与信グループ（受信））の `PROC_DATE = 処理日` の行数を `v_in_cnt` に入れる（`:28-31`）。件数での判定は無い。
  3. `MERGE INTO DWH_CREDIT_GROUP`（`:35-59`）。
     - 入口: `STG_CIF_GROUP` の当日分。`EFF_FROM = TO_DATE(EFF_FROM_YMD, 'YYYYMMDD')`、`EFF_TO = NVL(TO_DATE(EFF_TO_YMD, 'YYYYMMDD'), DATE '9999-12-31')`（`:39-40`）。
     - キー: `GROUP_CD`、`CUST_NO`、`EFF_FROM`（`:46`）。
     - 当たれば `EFF_TO`、`GROUP_NAME`、`ROLE_KBN`、`UPD_PROC_DATE`、`UPD_TS` を更新し（`:47-52`）、当たらなければ登録する（`:53-59`）。項目は `40-dataflow.md` の 2.3。
     - 登録と更新の行数の和を `v_out_cnt` に入れる（`:60`）。
  4. `COMMIT`（`:61`）。
  5. `END_RUN(v_run_id, v_in_cnt, v_out_cnt)`（`:62`）。情報のログ（`LOG_ERROR`）は書かない（3.1・3.2 と違う）。
- **業務の規則**:

  | 判定 | 条件 | 結果 | 根拠 |
  |---|---|---|---|
  | 受信にある行 | `GROUP_CD`・`CUST_NO`・有効開始日が同じ行がある / 無い | 有効終了日・グループ名・親子区分を更新 / 登録 | `:46-59` |
  | 有効終了日が空 | `EFF_TO_YMD` が NULL | 9999-12-31 にする | `:40`、見出し `:12` |
  | 受信に無くなった行 | `DWH_CREDIT_GROUP` にあり、当日の受信に無い | 何もしない（消さず、閉じない） | `:35-59` に削除も更新も無い |

  - 同じ顧客の期間の重なり（同時に 2 つのグループに属する）を確かめる処理は無い【事実】。
  - 受信の有効開始日が後から直されると、キーが変わるので新しい行として登録され、もとの行は残る【事実】（`:46`）。
- **トランザクション**: 手順 3 だけを手順 4 で確定する。エラーなら例外部の `ROLLBACK`（`:65`）。
- **エラーのときの動き**: 例外部 `WHEN OTHERS`（`:63-67`）で `ROLLBACK` → `FAIL_RUN` → `RAISE`。終了コードは 3.1 と同じ。`START_RUN` が NULL を返したときの `INS_RUN_ID`（`NOT NULL`。`ddl/04_dwh.sql:97`）も 3.2 と同じ。
- **再実行**: 同じ受信でもう一度流しても、`MERGE` の結果の行の並びは同じ【事実】。`UPD_PROC_DATE`・`UPD_TS` は当たった行すべてで新しくなる（`:51-52`）。

## 4. 確認した点

| 項目 | 結果 |
|---|---|
| トランザクション | 3 本とも、主の処理の後に 1 回だけ `COMMIT`（`plsql/pkg_dwh_customer.sql:158`、`plsql/prc_dwh_customer_contact.sql:95`、`plsql/prc_dwh_credit_group.sql:61`）、例外部で `ROLLBACK`（`:165`、`:102`、`:65`）。ループの中の確定は無い。`SAVEPOINT` は無い。`PRAGMA AUTONOMOUS_TRANSACTION` はこの 3 本には無く、呼び出し先の `PKG_CTL_COMMON` の 4 本にある（`plsql/pkg_ctl_common.sql:120,151,173,205`）。確定を呼び出し元に任せている所は無い |
| 例外 | 3 本とも `WHEN OTHERS` で `ROLLBACK` → `FAIL_RUN` → `RAISE`。握りつぶしは無い。入れ子のブロックは無い。`RAISE_APPLICATION_ERROR` は -20131（`plsql/prc_dwh_customer_contact.sql:39`）だけ。例外部の無い `SELECT INTO` は `COUNT(*)` の 3 か所だけで、`NO_DATA_FOUND` は起きない。明示カーソルは無い。呼び出し先の `GET_PROC_DATE` は行が無いと -20001（`plsql/pkg_ctl_common.sql:76-77`）。`START_RUN` は失敗を NULL で返す（3.1 のエラーのときの動き、5 節の #2） |
| 状態 | パッケージ変数は無い。定数 2 つ（2 節）。初期化部は無い |
| 再帰 | 無し |
| 動的 SQL | 無し（`EXECUTE IMMEDIATE`、`DBMS_SQL`、`OPEN ... FOR` は 3 本とも無い） |
| 暗黙の動作 | 文字から日付・数値への変換は、書式つきの `TO_DATE(…,'YYYYMMDD')` と書式なしの `TO_NUMBER`（`plsql/pkg_dwh_customer.sql:69,74-76,120,125-127`、`plsql/prc_dwh_customer_contact.sql:47,93`、`plsql/prc_dwh_credit_group.sql:39-40`）。`NLS_DATE_FORMAT` に頼る所は無い。NULL: `DECODE` の比べは NULL どうしを同じとみなす（`:87-97`）。都道府県コードは当たらなければ NULL（`MIN` は行が無いと NULL）。有効終了日は `NVL` で 9999-12-31。日付は処理日（`CTL_PROC_DATE`）だけを使い、`SYSDATE` は使わない。`SYSTIMESTAMP` は `UPD_TS` にだけ入る |
| 計算 | 丸めの関数は無い。日付の引き算 `v_proc_date - 1`（`plsql/pkg_dwh_customer.sql:58,101`）だけ。桁: `STG_CIF_ADDRESS.ADDR_SEQ` `VARCHAR2(2)` → `NUMBER(2)`（`ddl/03_stg.sql:48`、`ddl/04_dwh.sql:57`）、`EMPLOYEE_CNT` `VARCHAR2(7)` → `NUMBER(7)`、`ANNUAL_SALES` `VARCHAR2(15)` → `NUMBER(15)`（`ddl/03_stg.sql:20-21`、`ddl/04_dwh.sql:21-22`）で、整数なら桁は足りる。`MST_CODE.CODE_VALUE` `VARCHAR2(20)` → `PREFECTURE_CD` `VARCHAR2(2)`（`ddl/01_mst.sql:142`、`ddl/04_dwh.sql:59`）は、3 文字以上のコード値が当たるとエラーになる（5 節の #7） |
| 問い合わせの書き方 | 階層の問い合わせ、`UNION` は無い。`WITH` 句は `RUN` の 2 か所で、どちらも `src`（`STG_CIF_CUSTOMER` の当日分を 1 受信行 1 行で型をそろえたもの。`:65-80`、`:115-131`）。動かない処理（定数だけで成り立たない条件、コメントにされた行）は無い。`ORDER BY` は無く、後ろが並び順に頼る所も無い |
| 性能と排他 | `BULK COLLECT`・`FORALL`・カーソルループは無く、すべて集合の SQL。`FOR UPDATE`・`LOCK TABLE` は無い。`RUN` の手順 4・5 の条件の列（`INS_PROC_DATE`、`EFF_TO`・`UPD_PROC_DATE`）に索引が無い（索引は `CUST_NO, CURRENT_FLG` と `MAIN_BRANCH_CD` だけ。`ddl/04_dwh.sql:31-32`）ので、履歴が増えるほど毎日の全件の読みが重くなる【推測】。`PRC_DWH_CUSTOMER_CONTACT` の削除は `DWH_CUSTOMER_CONTACT` の全行について受信を相関の副問い合わせで探す（`:88-93`）。STG_ の 3 表に主キー・索引は無い（`ddl/03_stg.sql:8-25,44-57,72-81`） |
| 権限と外とのやり取り | 3 本とも `AUTHID` の指定が無い（`plsql/pkg_dwh_customer.sql:17-18,26-27`、`plsql/prc_dwh_customer_contact.sql:18-21`、`plsql/prc_dwh_credit_group.sql:16-19`）。指定が無いので定義者（`CDWH`）の権限で動くと考えられる【推測】（製品の標準の動きとして）。`CDWH_BATCH` に 3 本の `EXECUTE` が付いている（`plsql/99_grant_exec.sql:24-26`）。DB リンク、`UTL_FILE`（この 3 本からは直接使わない。`LOG_ERROR` の中で使う）、`DBMS_SCHEDULER` などは無い。トリガー・シノニムは無い（棚卸しの 11. の照合）。書く 3 表のうち `DWH_CUSTOMER_CONTACT` は `PUBLIC` に `SELECT` が付いている（`ddl/08_grant.sql:16`。5 節の #9）。`DWH_CUSTOMER` と `DWH_CUSTOMER_CONTACT` は照会用ビュー `V_CUSTOMER_MASKED`（照会用顧客（氏名をマスク））が読む（`ddl/07_view.sql:9-25`）。一時テーブル、マテリアライズドビューは無い |
| 起動シェル | `run_plsql.sh` が `batch.env`（夜間バッチのシェル共通の環境）を読み（`shell/run_plsql.sh:21`）、`sqlplus -s -L $CONNECT_STR` で接続して `WHENEVER OSERROR EXIT 8`、`WHENEVER SQLERROR EXIT 8 ROLLBACK`、`SET SERVEROUTPUT ON`、`ALTER SESSION SET CURRENT_SCHEMA = CDWH`、`BEGIN <呼び出し文>; END;`、`EXIT 0` を流す（`:63-74`）。出力は `/cdwh/log/<プログラムID>_<日時>.log` に上書きで書く（`:59,63`）。終了コードは 0（正常）、12（ログに接続エラーの文字）、8（ほか）（`:78-91`）。接続文字列 `CONNECT_STR` は利用者とパスワードを平文で持つ（`shell/run_plsql.sh:24`。値は写さない）。`batch.env` はウォレットの別名を用意しているが、`run_plsql.sh` は使っていない（`shell/batch.env:25-31`） |
| ジョブ（JP1） | ネストジョブネット `JN_D05_DWH_CUST`（顧客統合）の中に `D05_010` → `D05_020`、`D05_010` → `D05_030`（`jobnet/CDWH_DAILY.txt:237-285`）。`D05_020` と `D05_030` は互いに `ar=` で結ばれていないので、同時に動く可能性がある（`jp1-unit-definition.md`）。3 つとも `jd=cod; wth=0; tho=4;` で、0 が正常、1〜4 が警告、5 以上が異常（同）。`run_plsql.sh` が返す 8・12 は異常。`abr=` は無く、省略時は自動リトライしない（同）。`etm=120` は参考資料に無い（5 節の #10）。`JN_D05_DWH_CUST` は `JN_D02_RECV_CIF`（顧客ファイル受信・取込）の後に動き、`JN_D06_DWH_LOAN`（融資統合）と `JN_D07_DWH_ACC`（預金統合）の先行である（`jobnet/CDWH_DAILY.txt:36,38,40`）。異常終了すると後続は動かない（`jp1-unit-definition.md`）。`R_JN_D05_DWH_CUST`（異常通知。`ty=rj`）が `notify.sh JN_D05_DWH_CUST` を呼ぶ（`jobnet/CDWH_DAILY.txt:696-703`）が、`ty=rj` の種類は参考資料に無く【不明】（棚卸しの 2.）。`D05_020`・`D05_030` は `DWH_CUSTOMER` を読まないが、`D05_010` が異常なら動かない |

## 5. 人の判断が要る所

| # | 種類 | 内容 | 根拠 | 確かめる相手・資料 |
|---:|---|---|---|---|
| 1 | 不具合の可能性 | `PKG_DWH_CUSTOMER.RUN` は、属性の変化を 11 列で判定し、`CUST_KBN`（個人法人区分）を比べていない（比べる入口 `src` にも選んでいない）。新しい版の登録では `CUST_KBN` を入れている。見出しは「属性が変わった顧客だけ現在の行を閉じ」とする。このため、個人法人区分だけが変わった顧客は、今の版に古い区分が残り続ける。ほかの属性が変わった日に、新しい版で初めて新しい区分が入り、その版の有効開始日は区分が変わった日ではなく、その日になる。`DWH_CUSTOMER` を読む 5 本と照会用ビューが古い区分を読む | `plsql/pkg_dwh_customer.sql:5-7,66-77,87-97,117,136`、`ddl/04_dwh.sql:13` | 顧客管理の業務担当（区分の変更が起きるか、履歴に残す必要があるか） |
| 2 | 不具合の可能性 | 3 本とも、`START_RUN` が失敗して実行 ID が NULL で返っても先へ進む。登録が 1 行でもあれば `INS_RUN_ID` の `NOT NULL` でエラーになり（ジョブは異常）、登録が 0 行なら正常に終わるが、実行管理（`CTL_JOB_RUN`）に今回の行が無い。日次終了の `day_end.sh` は `STATUS <> 'N'` の行を数えるので、記録の無い実行は見つけられない【推測】（棚卸しの 3.） | `plsql/pkg_ctl_common.sql:136-140,153-158`、`plsql/pkg_dwh_customer.sql:43,150`、`plsql/prc_dwh_customer_contact.sql:29,82`、`plsql/prc_dwh_credit_group.sql:26,58`、`ddl/04_dwh.sql:27,68,97` | 運用担当（`START_RUN` の失敗の扱い） |
| 3 | 業務の意図 | `PRC_DWH_CREDIT_GROUP` は、受信に無くなった与信グループの行を消しも閉じもしない。見出しは「毎日全件」とし、同じ全件の `PRC_DWH_CUSTOMER_CONTACT` は無くなった行を消す。顧客管理が、グループから外れた行を有効終了日つきで送り続けるのでなければ、外れた顧客が有効終了日 9999-12-31 のまま残り、大口与信集計（`PRC_MRT_LARGE_EXPOSURE`）と大口信用供与等作成（`PRC_RPT_LARGE_EXPOSURE`）がグループに含めて読む【推測】（読む側は棚卸しの 6.） | `plsql/prc_dwh_credit_group.sql:5-6,35-59`、`plsql/prc_dwh_customer_contact.sql:7-8,88-93` | 顧客管理の業務担当（外れた行の送り方）、融資企画（大口の集計） |
| 4 | 業務の意図 | `PRC_DWH_CREDIT_GROUP` のキーに有効開始日が入っているので、顧客管理が有効開始日を後から直すと、直した行が別の行として登録され、もとの行も残る。同じ顧客・同じグループで期間が重なる行ができても、確かめる処理は無い | `plsql/prc_dwh_credit_group.sql:46,53-59` | 顧客管理の業務担当 |
| 5 | 不明 | STG_ の 3 表には主キーも一意の制約も無く、3 本とも受信の中の重なりを除いていない。受信に同じキー（顧客番号、顧客番号と住所連番、グループ・顧客・有効開始日）が 2 行あると、登録では主キーの重複のエラー（ORA-00001）になる【事実】。更新側で同じ行に 2 回当たる `MERGE` は、製品の標準の動きとしてエラー（ORA-30926）になると考えられる【推測】。どちらもジョブは異常で止まる。`STG_CIF_ADDRESS.ADDR_SEQ` は文字なので、`'1'` と `'01'` は数値にすると同じキーになる。上流が重なりを送らないか、取込の制御ファイルで除いているかは、制御ファイルが渡されておらず分からない | `ddl/03_stg.sql:8-25,44-57,72-81`、`ddl/04_dwh.sql:29,70,99`、`plsql/pkg_dwh_customer.sql:84-86,109-156`、`plsql/prc_dwh_customer_contact.sql:47,63`、`plsql/prc_dwh_credit_group.sql:46` | 顧客管理（ファイルの仕様）、取込の制御ファイル（`/cdwh/ctl/cif_*.ctl`） |
| 6 | 不明 | 受信の文字の項目を `TO_DATE(…,'YYYYMMDD')`・`TO_NUMBER` で変換している。日付として正しくない値（`00000000` など）や、空白、数字以外が 1 行でもあると、その文がエラーになりジョブ全体が止まる。与信グループの有効終了日は、空欄が NULL で届くときだけ 9999-12-31 になり、空白の並びで届くと変換のエラーになると考えられる【推測】（`TO_DATE` の動きから）。空欄・空白がどう取り込まれるかは制御ファイル次第。年商に小数が届くと、毎日変わったと判定される（3.1 の業務の規則）【推測】 | `plsql/pkg_dwh_customer.sql:69,74-76,95,120,125-127`、`plsql/prc_dwh_customer_contact.sql:47,93`、`plsql/prc_dwh_credit_group.sql:39-40,12`、`ddl/03_stg.sql:90`、`ddl/04_dwh.sql:22` | 顧客管理（ファイルの仕様）、取込の制御ファイル |
| 7 | 不明 | 都道府県コードは `MST_CODE` の `CODE_TYPE='PREF'` の行で決めるが、初期値の SQL に `PREF` の行が無い。本番に行が無ければ、全件の都道府県コードがエラー無く NULL になり、それを読む分析用顧客（`MRT_CUSTOMER_MSK`）・照会用ビューも NULL になる【推測】。また、コード値の列は `VARCHAR2(20)`、入れ先は `VARCHAR2(2)` なので、3 文字以上のコード値が当たるとエラーで止まる。複数の名称に当たるときは、コード値の小さい方（文字の比べ）を採る | `plsql/prc_dwh_customer_contact.sql:12-13,49-53`、`plsql/00_param.sql`（`PREF` の行が無い）、`ddl/01_mst.sql:142-143`、`ddl/04_dwh.sql:59` | 主管部署（`MST_CODE` の保守。引き継ぎ資料による。`docs/README.md:35`） |
| 8 | 不明 | `PKG_DWH_CUSTOMER.RUN` は受信に無くなった顧客の版を閉じない。見出しは「顧客管理側で削除は起きない前提」とする。前提が今も成り立つか（解約・名寄せでの番号の統合など）はソースの外にある | `plsql/pkg_dwh_customer.sql:12`、`:84-86` | 顧客管理の業務担当 |
| 9 | 業務の意図 | 書き先の `DWH_CUSTOMER_CONTACT`（電話番号、携帯電話番号、メールアドレス、住所を持つ）に `PUBLIC` の `SELECT` が付いている。照会画面には氏名をマスクしたビューを見せるという引き継ぎ資料の説明（`docs/README.md:88`）と合わない | `ddl/08_grant.sql:16`、`ddl/04_dwh.sql:55-69` | DBA、情報セキュリティの担当 |
| 10 | 不明 | 3 つのジョブの `etm=120` は JP1 の参考資料に無い。引き継ぎ資料は「実行打ち切り時間」と書く。超えたときのジョブの終わり方と、確定前に打ち切られたときの扱いは JP1 の運用担当に確かめる | `jobnet/CDWH_DAILY.txt:253,266,279`、`docs/README.md:133`（引き継ぎ資料による） | JP1 の運用担当 |

種類ごとの件数: 不具合の可能性 2、業務の意図 3、不明 5（計 10）。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 4「顧客の統合」） |
