# C 銀行 情報系 DWH「融資・延滞管理と当局向け報告」プログラム仕様（正解側）

この文書は `answer_key/` の一部で、解析には見せない。次の担当（PL/SQL・シェルの本体を書く人）は、この文書と `sample/ddl/`・`sample/jobs/`・`sample/transfer/` だけを読めば本体を書けるようにしてある。

- 表の一覧: `answer_key/tables.csv`（列は `sample/ddl/*.sql`）
- 読む表・書く表の正解: `answer_key/lineage_table.csv`（各節の「入力・出力」と同じ）
- 仕込む問題の正解: `answer_key/defects.csv`（各節の「仕込む問題」と同じ ID）

## 本体を書くときの決まり（全プログラム共通）

### 書いてはいけないこと

- **問題を仕込んだことが分かる手がかりを本体に書かない。** 「BUG」「バグ」「不具合」「わざと」「仕込」「answer_key」「defect」などの語、問題の ID（B01 など）、「本来は」「正しくは」のような注釈を書かない。ファイル名にも入れない。仕込む箇所も、ほかの箇所と同じ調子の普通のコードと注釈にする。
- 問題の ID が付いていない箇所に、別の問題を増やさない（採点がずれる）。下の共通の決まりを守れば増えない。
- 実在の銀行名・製品名・人名を書かない。

### 書き方

- Oracle 19c で通る書き方だけを使う（23ai 以降の構文〔BOOLEAN 型の列、`IF [NOT] EXISTS`、SELECT の FROM 省略など〕は使わない）。
- 集合処理（INSERT … SELECT、MERGE、パーティションの切り捨て・交換）を主にする。カーソルで 1 行ずつ回す処理は使わない。例外は、店単位・表単位のような「まとまりのループ」と、UTL_FILE でのファイル出力だけ。
- SQL*Plus で流せる形にする。パッケージ仕様部・本体・プロシージャの末尾は `/`。**セミコロンの後ろの同じ行に `--` の注釈を書かない**（26ai の SQL*Plus が ORA-03405 でその文を実行しないため）。文の途中に空行を入れない。先頭に `SET DEFINE OFF`。
- ファイルは 1 プログラム 1 ファイル（パッケージは仕様部と本体を同じファイルに続けて書く）。パスは programs.csv のとおり。
- 注釈は日本語で、処理の段落ごとに短く。

### 処理日と実行管理

- 処理日は必ず `PKG_CTL_COMMON.GET_PROC_DATE`、月次の対象月は `PKG_CTL_COMMON.GET_PROC_MONTH`（月初日）で取る。`SYSDATE` を業務日付に使わない。
- 対象月の末日は `LAST_DAY(対象月)`。
- 入口でかならず `v_run_id := PKG_CTL_COMMON.START_RUN('<program_id>', p_job_id)`、正常終了で `END_RUN(v_run_id, 入力件数, 出力件数)`。
- 例外部は `WHEN OTHERS THEN ROLLBACK; PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM); RAISE;` を基本にする（握りつぶさない）。
- パラメータは `PKG_CTL_COMMON.GET_PARAM(群, キー)` で取る（PRC_PURGE_HISTORY だけは群全体を直接読む）。

### 呼び出しの形

- パッケージは公開手続き `RUN(p_job_id IN VARCHAR2 [, p_arg IN VARCHAR2])` を入口にする。プロシージャは `<名前>(p_job_id IN VARCHAR2 [, p_arg IN VARCHAR2])`。
- ジョブからは `run_plsql.sh <program_id> [引数]` で呼ばれる（シェルの仕様は SH_RUN_PLSQL）。
- AUTHID は既定（DEFINER）。実行権限の付与は `sample/plsql/99_grant_exec.sql` にまとめる（CDWH_BATCH に全プログラムの EXECUTE、ROLE_CDWH_OPS に PKG_PARTITION_UTIL の EXECUTE）。

### 再実行

- どのプログラムも、同じ処理日で 2 回流して結果が変わらないようにする（当日分・対象月分を削除またはパーティションを切り捨ててから入れる、または MERGE）。ただし「仕込む問題」で指定したものは除く。
- COMMIT はプログラムの最後に 1 回（PKG_DWH_LOAN_CONTRACT の店単位、パーティション交換の DDL による暗黙のコミットは除く）。

### 型変換と値

- STG の文字列は明示的に変換する: 日付は `TO_DATE(x, 'YYYYMMDD')`、数値は `TO_NUMBER(x)`。空文字は Oracle では NULL。
- 顧客番号は 10 桁の文字列（先頭ゼロあり）。DWH_LOAN_CONTRACT の顧客番号を文字列の表と結合するときの扱いは、各プログラムの節に書いたとおりにする（明示的に直すものと、直さないものがある）。
- 有効期間の「無期限」は `DATE '9999-12-31'`。金額は円・整数。率は小数（1.5% は 0.015）。

### 次の担当が併せて作るファイル

| ファイル | 内容 |
|---|---|
| `sample/plsql/00_param.sql` | CTL_PARAM・CTL_PROC_DATE の初期値（下の表）と、MST_ の最小限の初期値（延滞区分 5 行・債務者区分 6 行・引当率・担保種類） |
| `sample/plsql/99_grant_exec.sql` | 実行権限の付与（上記） |
| `sample/shell/batch.env` | シェル共通の環境（ORACLE_HOME、TNS_ADMIN、ウォレットの場所、`/cdwh` 配下のパス、RECV_TIMEOUT_MIN=180、JP1/AJS3 の `ajsentry` と HULFT の `utlsend` の場所）。パスワードは書かない |
| `sample/shell/ctl/*.ctl` | SQL*Loader の制御ファイル（受信 11 ファイル分） |

**CTL_PARAM の初期値**

| 群 | キー | 値 | 備考 |
|---|---|---|---|
| REPORT | CAPITAL_AMT | 180000000000 | 自己資本額（円）。大口与信の比率の分母 |
| REPORT | LARGE_EXP_REPORT_PCT | 10 | 大口信用供与等の報告対象（自己資本比 %） |
| REPORT | LARGE_EXP_LIMIT_PCT | 25 | 行内上限（自己資本比 %） |
| COLLECTION | STAGE2_DAYS | 15 | 督促段階 2 の下限日数 |
| COLLECTION | STAGE3_DAYS | 45 | 督促段階 3 の下限日数 |
| COLLECTION | STAGE4_DAYS | 90 | 督促段階 4 の下限日数 |
| PURGE | （表名） | 400D など | PRC_PURGE_HISTORY の節を参照 |

**MST_PROVISION_RATE の初期値（引当率）**: 10 正常先 0.0021、20 その他要注意先 0.0085、30 要管理先 0.1250、40 破綻懸念先 0.6500（未保全額）、50 実質破綻先 1.0000、60 破綻先 1.0000。適用開始 2020-04-01、適用終了 9999-12-31、算定基礎は 10・20 が '2'（債権額）、30 以上が '1'（未保全額）。※ DDL の精度のまま入れる（B05 で値が丸められることが問題の中身）。

## 仕込む問題の一覧（PL/SQL・シェルに入れるもの）

DDL・ジョブ定義・転送定義に入る問題（B05・B08・B09・B10・S04・S06・S07・S08）は、`sample/` に入れ済み。本体に入れるのは次の 10 件。

| ID | プログラム | 入れ方の要点 |
|---|---|---|
| B01 | PRC_MRT_LARGE_EXPOSURE | 与信グループとの結合に有効期間の条件を付けない |
| B02 | PRC_DWH_REPAY_RESULT | 当日分を消さずに INSERT（再実行で二重） |
| B03 | PKG_DELINQ_CALC | 延滞月数を日数 ÷ 30、三月以上延滞を 90 日で判定 |
| B04 | PRC_DWH_REPAY_SCHEDULE | 入金済額の NULL を 0 にせずに未収額を計算 |
| B06 | PKG_MRT_PROVISION_BASE | 貸出ごとに ROUND してから合計（決まりは債務者ごとに合計して切り上げ） |
| B07 | PKG_DWH_LOAN_CONTRACT | 店ごとのブロックで WHEN OTHERS THEN NULL |
| S01 | SH_RUN_PLSQL | 接続文字列（パスワード）をシェルに直書き |
| S02 | PKG_FILE_EXPORT | 延滞先一覧を個人情報つきで共有フォルダにも書き出す |
| S03 | PKG_PARTITION_UTIL | 表名を検査せず文字列の連結で動的 SQL |
| S05 | PRC_DWH_DEPOSIT_TXN | 除外行のキーに口座番号の全桁と相手先名を出す |

## 共通部品

### PKG_CTL_COMMON  実行管理共通

| 項目 | 内容 |
|---|---|
| 種類 | package |
| ファイル | `sample/plsql/pkg_ctl_common.sql` |
| 周期 | 共通 |
| 呼び出し | 全 PL/SQL プログラムから呼ばれる |
| 仕込む問題 | なし |

処理日の取得、パラメータの取得、実行の開始・終了・異常の記録、エラーログの記録。全プログラムが使う。

**入力（読む表）**: `CTL_PROC_DATE`、`CTL_PARAM`  
**出力（書く表）**: `CTL_JOB_RUN`、`CTL_ERROR_LOG`

**公開する手続き・関数**

| 名前 | 引数 | 戻り値 | 内容 |
|---|---|---|---|
| GET_PROC_DATE | なし | DATE | `CTL_PROC_DATE` の `SYSTEM_ID = 'CDWH'` の `PROC_DATE` |
| GET_PROC_MONTH | なし | DATE | 同じ行の `PROC_MONTH`（月初日） |
| GET_PARAM | p_group, p_key | VARCHAR2 | `CTL_PARAM` の値。行が無ければ `NO_DATA_FOUND` をそのまま上げる |
| START_RUN | p_program_id, p_job_id | NUMBER（RUN_ID） | `CTL_JOB_RUN` に STATUS='R' の行を入れる（自律型トランザクション） |
| END_RUN | p_run_id, p_in_cnt, p_out_cnt | なし | STATUS='N'、END_TS、件数を更新（自律型トランザクション） |
| FAIL_RUN | p_run_id, p_message | なし | STATUS='E'、END_TS、MESSAGE を更新し、LOG_ERROR も呼ぶ（自律型トランザクション） |
| LOG_ERROR | p_run_id, p_severity, p_err_code, p_err_msg, p_key_info | なし | `CTL_ERROR_LOG` に 1 行入れ、同じ内容を `DIR_CDWH_LOG` の `cdwh_YYYYMMDD.log` に UTL_FILE で 1 行追記する（自律型トランザクション） |

**処理の手順**
1. RUN_ID は順序 `SEQ_CTL_RUN_ID`、LOG_ID は `SEQ_CTL_LOG_ID` で採番する（順序は `sample/ddl/02_ctl.sql` で作成済み）。
2. ログファイルの 1 行は `日時 TAB プログラムID TAB 重要度 TAB エラーコード TAB メッセージ TAB 対象キー`。
3. 処理日を引数で受けず、必ず GET_PROC_DATE で取る。

**例外の扱い**: GET_PARAM 以外は例外を外に出さない（ログが書けないことで本処理を止めない）。UTL_FILE の失敗は DBMS_OUTPUT に出して続ける。

**仕込む問題**: なし（LOG_ERROR は渡された対象キーをそのまま書く。伏せるかどうかは呼び出し側の責任とする）。

### PKG_PARTITION_UTIL  パーティション操作共通

| 項目 | 内容 |
|---|---|
| 種類 | package |
| ファイル | `sample/plsql/pkg_partition_util.sql` |
| 周期 | 共通 |
| 呼び出し | PRC_DWH_LOAN_BALANCE ほか、PRC_PURGE_HISTORY から呼ばれる |
| 仕込む問題 | S03 |

パーティションの確保・切り捨て・交換を行う。表名やパーティションは引数で受け取る。

**入力（読む表）**: なし  
**出力（書く表）**: なし

**公開する手続き**

| 名前 | 引数 | 内容 |
|---|---|---|
| ENSURE_PARTITION | p_table_name, p_date | `LOCK TABLE <表> PARTITION FOR (<日付>) IN SHARE MODE` で、インターバルのパーティションを作らせる |
| TRUNCATE_FOR | p_table_name, p_date | `ALTER TABLE <表> TRUNCATE PARTITION FOR (<日付>) UPDATE INDEXES` |
| EXCHANGE_FOR | p_table_name, p_date, p_work_table | `ALTER TABLE <表> EXCHANGE PARTITION FOR (<日付>) WITH TABLE <作業表> INCLUDING INDEXES WITHOUT VALIDATION` |
| TRUNCATE_OLD | p_table_name, p_keep, p_unit（'D' または 'M'） | `USER_TAB_PARTITIONS` を読み、上限値（HIGH_VALUE）が「処理日 − 保存期間」以前のパーティションを切り捨てて DROP する |

**処理の手順**
1. すべて動的 SQL（EXECUTE IMMEDIATE）。日付は `DATE 'YYYY-MM-DD'` のリテラルにして文に埋め込む。
2. TRUNCATE_OLD の HIGH_VALUE は LONG なので、`EXECUTE IMMEDIATE 'SELECT ' || high_value || ' FROM DUAL' INTO v_date` で日付に直す。
3. 実行した文はすべて `PKG_CTL_COMMON.LOG_ERROR`（重要度 I）に残す。
4. 運用担当が手作業でパーティションを切り捨てられるよう、EXECUTE を `ROLE_CDWH_OPS` に付与する（`sample/plsql/99_grant_exec.sql`）。AUTHID は DEFINER（既定）のまま。

**例外の扱い**: ORA-02149（パーティションが無い）は無視して続ける。それ以外は上げる。

**仕込む問題 S03**: 表名・パーティション名・日付の文字列を、検査せずに文字列の連結で SQL に組み立てる（`'ALTER TABLE ' || p_table_name || ' TRUNCATE PARTITION FOR (DATE ''' || TO_CHAR(p_date,'YYYY-MM-DD') || ''')'` の形。p_table_name に `DBMS_ASSERT` を使わない）。表名は呼び出し元（PRC_PURGE_HISTORY）が `CTL_PARAM` から読んだ値をそのまま渡す。`CTL_PARAM` は `ROLE_CDWH_OPS` が更新できるので、CDWH の権限で任意の文が実行できてしまう。

### PRC_SET_PROC_DATE  処理日付更新

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_set_proc_date.sql` |
| 周期 | 日次 |
| 呼び出し | SH_DAY_START から run_plsql.sh 経由で呼ばれる |
| 仕込む問題 | なし |

営業日カレンダーから次の処理日を求めて処理日付管理を進める。

**入力（読む表）**: `MST_CALENDAR`  
**出力（書く表）**: `CTL_PROC_DATE`

**処理の手順**
1. 引数 p_mode（'NEXT' または 'SET'）と p_date（SET のときだけ）を受ける。
2. NEXT: 現在の `PROC_DATE` の翌営業日（`MST_CALENDAR.NEXT_BIZ_DATE`）を新しい処理日にする。
3. 新しい処理日について `PREV_PROC_DATE`・`NEXT_PROC_DATE` をカレンダーから、`MONTH_END_FLG` を `MONTH_END_BIZ_FLG` から決める。
4. `PROC_MONTH`: MONTH_END_FLG = '1' の日に `TRUNC(処理日,'MM')` へ進める。それ以外の日は変えない（月次の処理は月末営業日の夜間から翌月第5営業日まで、この値を対象月として使う）。
5. 1 回の UPDATE で更新し COMMIT。

**例外の扱い**: カレンダーに行が無ければ FAIL_RUN して上げる。

**仕込む問題**: なし。

### PKG_FILE_RECV_CHECK  受信ファイル件数照合

| 項目 | 内容 |
|---|---|
| 種類 | package |
| ファイル | `sample/plsql/pkg_file_recv_check.sql` |
| 周期 | 日次・月次 |
| 呼び出し | JN_D02_RECV_CIF/D02_030（引数 CIF）、JN_D03_RECV_LOAN/D03_030（引数 LOAN）、JN_D04_RECV_ACC/D04_030（引数 ACC）、JN_M02_RATING/M02_030（引数 SIN） |
| 仕込む問題 | なし |

取込シェルが記録したトレーラ件数と STG の取込件数を照合する。

**入力（読む表）**: `STG_CIF_CUSTOMER`、`STG_CIF_ADDRESS`、`STG_CIF_GROUP`、`STG_LN_CONTRACT`、`STG_LN_BALANCE`、`STG_LN_REPAY_SCHED`、`STG_LN_REPAY_RESULT`、`STG_LN_COLLATERAL`、`STG_LN_GUARANTEE`、`STG_ACC_BALANCE`、`STG_ACC_TXN`、`STG_SIN_RATING`、`CTL_FILE_RECV`  
**出力（書く表）**: `CTL_FILE_RECV`

**処理の手順**
1. 引数 p_group（CIF / LOAN / ACC / SIN）。run_plsql.sh からは `PKG_FILE_RECV_CHECK.RUN('<ジョブID>', '<群>')` で呼ぶ（第 2 引数 p_arg に群をそのまま渡す）。
2. 群ごとの FILE_ID と STG 表の対応（CIF: CIF_CUSTOMER→STG_CIF_CUSTOMER、CIF_ADDRESS→STG_CIF_ADDRESS、CIF_GROUP→STG_CIF_GROUP／LOAN: LN_CONTRACT・LN_BALANCE・LN_REPAY_SCHED・LN_REPAY_RESULT・LN_COLLATERAL・LN_GUARANTEE／ACC: ACC_BALANCE・ACC_TXN／SIN: SIN_RATING）は CASE で固定に持つ（動的 SQL にしない）。
3. 各 STG 表の `COUNT(*)`（`PROC_DATE = 処理日`）を `CTL_FILE_RECV.LOADED_CNT` に入れ、`TRAILER_CNT` と一致すれば CHECK_STATUS='1'、違えば '9'。
4. 1 件でも '9' があれば FAIL_RUN して例外 -20101 を上げる（ジョブを止める）。

**仕込む問題**: なし。

### PRC_STG_SIN_RATING_LOAD  自己査定結果取込

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_stg_sin_rating_load.sql` |
| 周期 | 月次 |
| 呼び出し | SH_LOAD_SIN から run_plsql.sh 経由で呼ばれる |
| 仕込む問題 | なし |

外部表から自己査定結果を検査して STG に取り込む。

**入力（読む表）**: `STG_SIN_RATING_EXT`、`MST_OBLIGOR_CLASS`  
**出力（書く表）**: `STG_SIN_RATING`

**処理の手順**
1. `STG_SIN_RATING` を TRUNCATE。
2. `INSERT INTO STG_SIN_RATING SELECT 処理日, ROWNUM, ... FROM STG_SIN_RATING_EXT WHERE BASE_YM = TO_CHAR(GET_PROC_MONTH,'YYYYMM')`。
3. 債務者区分が `MST_OBLIGOR_CLASS` に無い行、顧客番号が 10 桁の数字でない行は入れず、件数を LOG_ERROR（W）に出す（対象キーは外部表の行番号だけ）。
4. 取込件数を `CTL_FILE_RECV`（FILE_ID='SIN_RATING'）の LOADED_CNT に入れるのは PKG_FILE_RECV_CHECK の役目なので、ここではしない。

**例外の扱い**: 外部表の読み込みエラー（KUP-）は FAIL_RUN して上げる。

**仕込む問題**: なし。

## DWH 統合

### PKG_DWH_CUSTOMER  顧客統合（履歴）

| 項目 | 内容 |
|---|---|
| 種類 | package |
| ファイル | `sample/plsql/pkg_dwh_customer.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D05_DWH_CUST/D05_010 |
| 仕込む問題 | なし |

顧客基本を有効期間つきの履歴に反映する（変わった顧客だけ新しい版を作る）。

**入力（読む表）**: `STG_CIF_CUSTOMER`、`DWH_CUSTOMER`  
**出力（書く表）**: `DWH_CUSTOMER`

**処理の手順**
1. 再実行に備え、`INS_PROC_DATE = 処理日` の行を削除し、`EFF_TO = 処理日 − 1` かつ `UPD_PROC_DATE = 処理日` で閉じた行を開き直す（EFF_TO = DATE '9999-12-31'、CURRENT_FLG='1'）。
2. STG を型変換した結果（`TO_DATE(BIRTH_YMD,'YYYYMMDD')`、`TO_NUMBER(EMPLOYEE_CNT)` など。空文字は NULL）を WITH 句で作る。
3. 現在の行と比べ、属性（氏名漢字・カナ、生年月日、性別、業種、主管店、法人番号、従業員数、年商、取引開始日、死亡・解散フラグ）のどれかが違う顧客の現在行を閉じる（EFF_TO = 処理日 − 1、CURRENT_FLG='0'）。NULL どうしは同じとみなす（`DECODE(a,b,0,1)` で比べる）。
4. 現在行が無い顧客（新規・いま閉じた顧客）に EFF_FROM = 処理日の行を INSERT … SELECT で入れる。
5. STG に無くなった顧客は閉じない（顧客管理側で削除は起きない前提）。

**主な計算**: 比較は列ごとの DECODE。ハッシュでの比較はしない。

**例外の扱い**: 共通の扱い（FAIL_RUN して上げる）。

**仕込む問題**: なし。

### PRC_DWH_CUSTOMER_CONTACT  顧客連絡先統合

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_dwh_customer_contact.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D05_DWH_CUST/D05_020 |
| 仕込む問題 | なし |

住所・連絡先を最新状態に反映し、都道府県コードを付ける。

**入力（読む表）**: `STG_CIF_ADDRESS`、`MST_CODE`  
**出力（書く表）**: `DWH_CUSTOMER_CONTACT`

**処理の手順**
1. `MERGE INTO DWH_CUSTOMER_CONTACT` を `(CUST_NO, TO_NUMBER(ADDR_SEQ))` で行う。
2. `PREFECTURE_CD` は ADDRESS1 の先頭が `MST_CODE`（CODE_TYPE='PREF'）の CODE_NAME で始まる行のコード値（`ADDRESS1 LIKE CODE_NAME || '%'`）。当たらなければ NULL。
3. STG に無い連絡先は削除する（全件ファイルのため）。

**仕込む問題**: なし。

### PRC_DWH_CREDIT_GROUP  与信グループ統合

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_dwh_credit_group.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D05_DWH_CUST/D05_030 |
| 仕込む問題 | なし |

与信グループの構成を有効期間つきで反映する。

**入力（読む表）**: `STG_CIF_GROUP`  
**出力（書く表）**: `DWH_CREDIT_GROUP`

**処理の手順**
1. `MERGE INTO DWH_CREDIT_GROUP` を `(GROUP_CD, CUST_NO, TO_DATE(EFF_FROM_YMD,'YYYYMMDD'))` で行う。
2. EFF_TO は `NVL(TO_DATE(EFF_TO_YMD,'YYYYMMDD'), DATE '9999-12-31')`。
3. 同じ顧客が時期をずらして別グループに属することがある（グループ替え）。その場合は顧客 1 人に履歴が複数行になる。

**仕込む問題**: なし。

### PKG_DWH_LOAN_CONTRACT  貸出契約統合

| 項目 | 内容 |
|---|---|
| 種類 | package |
| ファイル | `sample/plsql/pkg_dwh_loan_contract.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D06_DWH_LOAN/D06_010 |
| 仕込む問題 | B07 |

貸出契約を店ごとに MERGE で最新状態に反映する。

**入力（読む表）**: `STG_LN_CONTRACT`  
**出力（書く表）**: `DWH_LOAN_CONTRACT`

**処理の手順**
1. `FOR r IN (SELECT DISTINCT BRANCH_CD FROM STG_LN_CONTRACT WHERE PROC_DATE = 処理日 ORDER BY 1)` で店ごとに回す（店単位でコミットして、ロールバック領域を抑えるため）。
2. 店ごとに `MERGE INTO DWH_LOAN_CONTRACT USING (STG の当該店の行)` を LOAN_NO で行う。日付は `TO_DATE(…,'YYYYMMDD')`、金額・金利は `TO_NUMBER`。CUST_NO は STG の値をそのまま代入する（表の型に任せる）。
3. RESTRUCT_FLG は NVL(…,'0')。STATUS_CD が '90' のとき CLOSE_DATE を入れる。
4. 店ごとに COMMIT し、件数を足し上げて END_RUN に渡す。

**例外の扱い**: 店ごとの MERGE を内側の BEGIN … END で囲む。

**仕込む問題 B07**: 内側のブロックの例外部を `EXCEPTION WHEN OTHERS THEN NULL;` にする（ログも FAIL_RUN も出さない）。ある店で 1 行でも変換エラー（ORA-01722 など）が出ると、その店の契約がまるごと反映されないまま、ジョブは正常終了する。

**仕込む問題 B08 との関係**: CUST_NO の代入で VARCHAR2 → NUMBER の暗黙の型変換が起きる（DDL 側の問題）。数字以外を含む顧客番号が来ると、この店単位のブロックで ORA-01722 になり、B07 によって黙って捨てられる。

### PRC_DWH_LOAN_BALANCE  貸出残高日次反映

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_dwh_loan_balance.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D06_DWH_LOAN/D06_020 |
| 仕込む問題 | なし |

作業表に当日分の残高を作り、日次表のパーティションと交換する。

**入力（読む表）**: `STG_LN_BALANCE`  
**出力（書く表）**: `DWH_LOAN_BALANCE_WK`、`DWH_LOAN_BALANCE_DAILY`

**処理の手順**
1. `DWH_LOAN_BALANCE_WK` を TRUNCATE。
2. `INSERT /*+ APPEND */ INTO DWH_LOAN_BALANCE_WK SELECT TO_DATE(BASE_YMD,'YYYYMMDD'), LOAN_NO, NVL(TO_NUMBER(PRINCIPAL_BAL),0), NVL(TO_NUMBER(ACCRUED_INT),0), …`。BASE_YMD が処理日と違う行があれば FAIL_RUN（例外 -20111）。
3. `PKG_PARTITION_UTIL.ENSURE_PARTITION('DWH_LOAN_BALANCE_DAILY', 処理日)` → `EXCHANGE_FOR('DWH_LOAN_BALANCE_DAILY', 処理日, 'DWH_LOAN_BALANCE_WK')`。
4. 交換で再実行しても当日分は入れ替わるだけ（二重にならない）。

**仕込む問題**: なし。

### PRC_DWH_REPAY_RESULT  返済実績蓄積

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_dwh_repay_result.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D06_DWH_LOAN/D06_030 |
| 仕込む問題 | B02 |

当日分の返済実績を蓄積する。

**入力（読む表）**: `STG_LN_REPAY_RESULT`  
**出力（書く表）**: `DWH_REPAY_RESULT`

**処理の手順**
1. `INSERT INTO DWH_REPAY_RESULT SELECT TO_DATE(PAY_YMD,'YYYYMMDD'), LOAN_NO, TO_NUMBER(SCHED_NO), TXN_SEQ, NVL(TO_NUMBER(PAY_PRINCIPAL),0), NVL(TO_NUMBER(PAY_INTEREST),0), NVL(TO_NUMBER(PAY_PENALTY),0), PAY_ACC_NO, 処理日, … FROM STG_LN_REPAY_RESULT WHERE PROC_DATE = 処理日`。
2. 件数を END_RUN に渡す。

**仕込む問題 B02**: INSERT の前に当日分（`PROC_DATE = 処理日`）を削除しない。表に主キー・一意索引も無い（DDL どおり）ので、ジョブを再実行すると同じ入金が二重に入る。下流の PRC_DWH_REPAY_SCHEDULE が入金済額を二重に数え、未収額が小さく出て延滞が見えなくなる。

### PRC_DWH_REPAY_SCHEDULE  返済予定反映・未収額計算

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_dwh_repay_schedule.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D06_DWH_LOAN/D06_040 |
| 仕込む問題 | B04 |

返済予定を反映し、返済実績の合計から入金済額・未収額・完済フラグを求める。

**入力（読む表）**: `STG_LN_REPAY_SCHED`、`DWH_REPAY_RESULT`、`DWH_REPAY_SCHEDULE`  
**出力（書く表）**: `DWH_REPAY_SCHEDULE`

**処理の手順**
1. `MERGE INTO DWH_REPAY_SCHEDULE` を `(LOAN_NO, TO_NUMBER(SCHED_NO))` で行い、約定日・約定元金・約定利息を反映する。
2. 入金済額の更新: `MERGE INTO DWH_REPAY_SCHEDULE s USING (SELECT sc.LOAN_NO, sc.SCHED_NO, r.PAID_P, r.PAID_I FROM DWH_REPAY_SCHEDULE sc LEFT JOIN (SELECT LOAN_NO, SCHED_NO, SUM(PAY_PRINCIPAL) PAID_P, SUM(PAY_INTEREST) PAID_I FROM DWH_REPAY_RESULT GROUP BY LOAN_NO, SCHED_NO) r ON … WHERE sc.DUE_DATE <= 処理日 + 31) …` で PAID_PRINCIPAL・PAID_INTEREST を入れる（入金が無い回は NULL のまま入る）。
3. 同じ MERGE の中で `UNPAID_AMT = (SCHED_PRINCIPAL + SCHED_INTEREST) − (PAID_PRINCIPAL + PAID_INTEREST)`、`FULLY_PAID_FLG = CASE WHEN UNPAID_AMT <= 0 THEN '1' ELSE '0' END` を入れる。

**仕込む問題 B04**: 手順 3 で PAID_PRINCIPAL・PAID_INTEREST を NVL で 0 にしない。1 円も入金の無い回は UNPAID_AMT が NULL になり、PKG_DELINQ_CALC の `UNPAID_AMT > 0` から外れる。まったく払っていない貸出ほど延滞として出てこない。

### PRC_DWH_COLLATERAL  担保統合

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_dwh_collateral.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D06_DWH_LOAN/D06_050 |
| 仕込む問題 | なし |

担保を最新状態に反映する。

**入力（読む表）**: `STG_LN_COLLATERAL`  
**出力（書く表）**: `DWH_COLLATERAL`

**処理の手順**
1. `MERGE INTO DWH_COLLATERAL` を COLLATERAL_NO で行う（型変換は明示）。
2. STG に無い担保（解除済み）は削除する（全件ファイルのため）。

**仕込む問題**: なし。

### PRC_DWH_GUARANTEE  保証統合

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_dwh_guarantee.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D06_DWH_LOAN/D06_060 |
| 仕込む問題 | なし |

保証を最新状態に反映する。

**入力（読む表）**: `STG_LN_GUARANTEE`  
**出力（書く表）**: `DWH_GUARANTEE`

**処理の手順**
1. `MERGE INTO DWH_GUARANTEE` を GUARANTEE_NO で行う（型変換は明示）。
2. STG に無い保証は削除する。

**仕込む問題**: なし。

### PRC_DWH_DEPOSIT_BALANCE  預金残高日次反映

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_dwh_deposit_balance.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D07_DWH_ACC/D07_010 |
| 仕込む問題 | なし |

当日分の預金残高を日次表に入れる。

**入力（読む表）**: `STG_ACC_BALANCE`  
**出力（書く表）**: `DWH_DEPOSIT_BALANCE`

**処理の手順**
1. `PKG_PARTITION_UTIL.ENSURE_PARTITION('DWH_DEPOSIT_BALANCE', 処理日)` → `TRUNCATE_FOR('DWH_DEPOSIT_BALANCE', 処理日)`。
2. `INSERT /*+ APPEND */ INTO DWH_DEPOSIT_BALANCE SELECT 処理日, ACC_NO, …, NVL(TO_NUMBER(BALANCE),0), … FROM STG_ACC_BALANCE WHERE PROC_DATE = 処理日 AND CLOSE_YMD IS NULL`。

**仕込む問題**: なし。

### PRC_DWH_DEPOSIT_TXN  入出金明細蓄積

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_dwh_deposit_txn.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D07_DWH_ACC/D07_020 |
| 仕込む問題 | S05 |

当日分の入出金明細を蓄積する。金額が数値にならない行は除外して記録する。

**入力（読む表）**: `STG_ACC_TXN`  
**出力（書く表）**: `DWH_DEPOSIT_TXN`、`CTL_ERROR_LOG`

**処理の手順**
1. 再実行に備え、STG にあるキー（取引日・口座番号・取引通番）と同じ行を `DWH_DEPOSIT_TXN` から削除する。
2. 金額が数値として正しい行（`VALIDATE_CONVERSION(TXN_AMT AS NUMBER) = 1`。19c で使える）を INSERT … SELECT で入れる。
3. 正しくない行を `INSERT INTO CTL_ERROR_LOG SELECT … FROM STG_ACC_TXN WHERE VALIDATE_CONVERSION(TXN_AMT AS NUMBER) = 0` で記録する（重要度 W、エラーコード 'TXN001'）。
4. 除外件数が 1 件以上なら、先頭 100 件について `PKG_CTL_COMMON.LOG_ERROR` を呼び、ログファイルにも出す（運用担当が翌朝確認するため）。

**仕込む問題 S05**: 手順 3・4 の対象キー（KEY_INFO）を `'ACC_NO=' || ACC_NO || ' NAME=' || COUNTERPARTY_NAME || ' AMT=' || TXN_AMT` にする。口座番号の全桁と相手先名が `CTL_ERROR_LOG`（`ROLE_CDWH_OPS` が参照できる）とログファイル（運用監視サーバーに集められる）に平文で残る。

## 延滞・債務者区分・月末

### PKG_DELINQ_CALC  延滞日数・延滞区分計算

| 項目 | 内容 |
|---|---|
| 種類 | package |
| ファイル | `sample/plsql/pkg_delinq_calc.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D08_DELINQ/D08_010 |
| 仕込む問題 | B03 |

返済予定の未収から、貸出ごとの延滞日数・延滞月数・延滞区分・三月以上延滞フラグを求める。

**入力（読む表）**: `DWH_REPAY_SCHEDULE`、`DWH_LOAN_CONTRACT`、`MST_DELINQ_CLASS`  
**出力（書く表）**: `DWH_DELINQUENCY_DAILY`

**処理の手順**
1. `PKG_PARTITION_UTIL.ENSURE_PARTITION` → `TRUNCATE_FOR('DWH_DELINQUENCY_DAILY', 処理日)`。
2. 未収の集計: `DWH_REPAY_SCHEDULE` から `DUE_DATE < 処理日 AND UNPAID_AMT > 0` の回を LOAN_NO ごとにまとめ、`MIN(DUE_DATE)` を OLDEST_DUE_DATE、`SUM(SCHED_PRINCIPAL − NVL(PAID_PRINCIPAL,0))` を UNPAID_PRINCIPAL、`SUM(SCHED_INTEREST − NVL(PAID_INTEREST,0))` を UNPAID_INTEREST とする。
3. `DWH_LOAN_CONTRACT`（STATUS_CD='10'）と LOAN_NO で結合し、CUST_NO・BRANCH_CD・PRODUCT_CD を取る。CUST_NO はそのまま VARCHAR2 の列に入れる（明示の変換をしない）。
4. DELINQ_DAYS = 処理日 − OLDEST_DUE_DATE。
5. DELINQ_MONTHS と DELINQ_3M_FLG を求める（下記）。
6. DELINQ_CLASS は `MST_DELINQ_CLASS` と `DELINQ_MONTHS >= FROM_MONTHS AND (TO_MONTHS IS NULL OR DELINQ_MONTHS < TO_MONTHS)` で結合して決める。
7. 1 本の INSERT … SELECT で入れる。

**行内の決まり（README と同じ）**: 延滞月数は約定日の応当日で数える（応当日の無い月は月末日）。`FLOOR(MONTHS_BETWEEN(処理日, OLDEST_DUE_DATE))` と同じ。三月以上延滞は延滞月数 3 以上。

**仕込む問題 B03**: DELINQ_MONTHS を `TRUNC(DELINQ_DAYS / 30)`、DELINQ_3M_FLG を `CASE WHEN DELINQ_DAYS >= 90 THEN '1' ELSE '0' END` で求める（日数で近似する）。月の日数の違い・月末・うるう年で、区分と三月以上延滞の判定が 1〜3 日ずれる。例: 約定日 2027-11-30 は、応当日では 2028-02-29（うるう年）に 3 か月になるが、90 日では 2028-02-28 に該当してしまう。約定日 2026-07-31 は 10-31 で 3 か月だが、90 日では 10-29 に該当する。

**B08 との関係**: 手順 3 で NUMBER の CUST_NO が暗黙に文字列になるので、先頭のゼロが落ちた顧客番号（例 '123456'）が入る。

### PRC_DELINQ_HISTORY  延滞履歴更新

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_delinq_history.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D08_DELINQ/D08_020 |
| 仕込む問題 | なし |

当日の延滞状況から、延滞の発生・継続・解消を履歴に反映する。

**入力（読む表）**: `DWH_DELINQUENCY_DAILY`、`DWH_LOAN_CONTRACT`  
**出力（書く表）**: `DWH_DELINQ_HISTORY`

**処理の手順**
1. 発生・継続: `MERGE INTO DWH_DELINQ_HISTORY h USING (当日の DWH_DELINQUENCY_DAILY) d ON (h.LOAN_NO = d.LOAN_NO AND h.DELINQ_END_DATE IS NULL)`。一致すれば MAX_DELINQ_DAYS・MAX_DELINQ_CLASS を大きい方に更新、無ければ DELINQ_START_DATE = d.OLDEST_DUE_DATE + 1 で INSERT。
2. 解消: 継続中の履歴のうち当日の延滞状況に無い貸出を UPDATE で閉じる（DELINQ_END_DATE = 処理日）。CURE_KBN は `DWH_LOAN_CONTRACT` を見て、STATUS_CD='90' なら '4'、RESTRUCT_FLG='1' なら '2'、それ以外は '1'。
3. 再実行しても同じ結果になる（閉じた行は手順 1 の対象外、手順 2 は継続中だけ）。

**仕込む問題**: なし。

### PKG_OBLIGOR_RATING  債務者区分判定

| 項目 | 内容 |
|---|---|
| 種類 | package |
| ファイル | `sample/plsql/pkg_obligor_rating.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M02_RATING/M02_040 |
| 仕込む問題 | なし |

自己査定結果に、延滞・条件緩和の補正をかけて月末基準の債務者区分を決める。

**入力（読む表）**: `STG_SIN_RATING`、`DWH_LOAN_MONTH_END`、`DWH_OBLIGOR_RATING`  
**出力（書く表）**: `DWH_OBLIGOR_RATING`

**処理の手順**
1. 対象月 = GET_PROC_MONTH。`ENSURE_PARTITION` → `TRUNCATE_FOR('DWH_OBLIGOR_RATING', 対象月)`。
2. 対象先 = 当月の `DWH_LOAN_MONTH_END` にいる顧客（CUST_NO ごとに、DELINQ_3M_FLG・RESTRUCT_FLG の MAX をとる）。
3. 自己査定上の区分 = `STG_SIN_RATING`（BASE_YM = 対象月）。無い先は前月の `DWH_OBLIGOR_RATING.OBLIGOR_CLASS` を引き継ぎ（ADJUST_REASON='03'）、前月も無い先は '10'。
4. 補正: 区分が '10' または '20' で、DELINQ_3M_FLG='1' の先は '30'（ADJUST_REASON='01'）、RESTRUCT_FLG='1' の先は '30'（'02'）。'30' 以上はそのまま。
5. 1 本の INSERT … SELECT で入れる。

**仕込む問題**: なし。

### PRC_LOAN_MONTH_END  貸出月末残高確定

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_loan_month_end.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M01_MONTH_START/M01_010 |
| 仕込む問題 | なし |

月末営業日の残高・延滞・顧客属性を貸出ごとに 1 行にまとめて確定する。

**入力（読む表）**: `DWH_LOAN_CONTRACT`、`DWH_LOAN_BALANCE_DAILY`、`DWH_DELINQUENCY_DAILY`、`DWH_CUSTOMER`、`MST_PRODUCT`  
**出力（書く表）**: `DWH_LOAN_MONTH_END`

**処理の手順**
1. 基準日 = GET_PROC_DATE（月末営業日に動く）、対象月 = TRUNC(基準日,'MM')。月末フラグが '1' でなければ FAIL_RUN（例外 -20121）。
2. `ENSURE_PARTITION` → `TRUNCATE_FOR('DWH_LOAN_MONTH_END', 対象月)`。
3. `DWH_LOAN_BALANCE_DAILY`（BASE_DATE = 基準日）を起点に、`DWH_LOAN_CONTRACT` を LOAN_NO で結合。
4. 顧客番号は `LPAD(TO_CHAR(l.CUST_NO), 10, '0')` で 10 桁の文字列に直し、`DWH_CUSTOMER`（CURRENT_FLG='1'）と結合して INDUSTRY_CD を取る。
5. `MST_PRODUCT` から CORP_INDIV_KBN を取る。
6. `DWH_DELINQUENCY_DAILY`（BASE_DATE = 基準日）を LOAN_NO で外部結合し、無ければ DELINQ_CLASS='0'、DELINQ_3M_FLG='0'。
7. NEW_LOAN_FLG = 契約日が対象月内なら '1'。
8. 元金残高が 0 で STATUS_CD が '10' 以外の貸出は入れない。

**仕込む問題**: なし（ここでは顧客番号を明示的に変換している）。

### PRC_COLLATERAL_ALLOC  保全配分

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_collateral_alloc.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M01_MONTH_START/M01_020 |
| 仕込む問題 | なし |

担保の処分可能見込額と保証会社保証を、貸出の月末残高に順に充当する。

**入力（読む表）**: `DWH_LOAN_MONTH_END`、`DWH_COLLATERAL`、`DWH_GUARANTEE`、`MST_COLLATERAL_TYPE`  
**出力（書く表）**: `DWH_COLLATERAL_ALLOC`

**処理の手順**
1. `ENSURE_PARTITION` → `TRUNCATE_FOR('DWH_COLLATERAL_ALLOC', 対象月)`。
2. 担保の処分可能見込額 = `GREATEST(APPRAISAL_AMT × HAIRCUT_RATE − NVL(SENIOR_CLAIM_AMT,0), 0)`（円未満切り捨て）。
3. 貸出ごとに、担保を `MST_COLLATERAL_TYPE.PRIORITY`、担保番号の順に並べ、分析関数の累計（`SUM() OVER (PARTITION BY LOAN_NO ORDER BY …)`）で、債権額（元金残高＋未収利息）を超えない範囲で充当する（ALLOC_KBN='1'）。
4. 担保で埋まらない残りに、保証会社の保証（GUARANTOR_KBN='1'、有効期間内）を同じ方法で充当する（ALLOC_KBN='2'）。個人・法人の保証は保全に入れない。
5. 充当額 0 の行は入れない。すべて INSERT … SELECT（ループを使わない）。

**仕込む問題**: なし。

## 集計（MRT）

### PRC_MRT_DELINQ_SUMMARY_D  延滞集計（日次）

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_mrt_delinq_summary_d.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D09_MRT_DAILY/D09_010 |
| 仕込む問題 | なし |

当日の延滞状況を店・商品・延滞区分で集計する。

**入力（読む表）**: `DWH_DELINQUENCY_DAILY`、`DWH_LOAN_BALANCE_DAILY`  
**出力（書く表）**: `MRT_DELINQ_SUMMARY_D`

**処理の手順**
1. `ENSURE_PARTITION` → `TRUNCATE_FOR('MRT_DELINQ_SUMMARY_D', 処理日)`。
2. `DWH_DELINQUENCY_DAILY`（当日）に `DWH_LOAN_BALANCE_DAILY`（当日）を LOAN_NO で外部結合し、BRANCH_CD・PRODUCT_CD・DELINQ_CLASS で件数・未収元金・未収利息・元金残高（NVL 0）を合計する。

**仕込む問題**: なし。

### PRC_MRT_DELINQ_SUMMARY_M  延滞集計（月次）

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_mrt_delinq_summary_m.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M03_MRT_MONTHLY/M03_010 |
| 仕込む問題 | なし |

月末の延滞状況と当月の延滞発生・解消件数を集計する。

**入力（読む表）**: `DWH_LOAN_MONTH_END`、`DWH_DELINQ_HISTORY`、`DWH_LOAN_CONTRACT`  
**出力（書く表）**: `MRT_DELINQ_SUMMARY_M`

**処理の手順**
1. 対象月の行を DELETE してから入れる。
2. 月末: `DWH_LOAN_MONTH_END`（対象月、DELINQ_CLASS <> '0'）を店・商品・延滞区分で件数・元金残高を合計。
3. 新規延滞: `DWH_DELINQ_HISTORY` で DELINQ_START_DATE が対象月内の件数、解消: DELINQ_END_DATE が対象月内の件数を、`DWH_LOAN_CONTRACT` の店・商品で数え、MAX_DELINQ_CLASS の区分の行に足す。
4. 2 と 3 を FULL OUTER JOIN して NVL 0 で入れる。

**仕込む問題**: なし。

### PRC_MRT_LOAN_PORTFOLIO_M  貸出ポートフォリオ集計

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_mrt_loan_portfolio_m.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M03_MRT_MONTHLY/M03_020 |
| 仕込む問題 | なし |

月末残高を店・商品・法人個人別に集計し、残高加重平均金利と新規実行額を求める。

**入力（読む表）**: `DWH_LOAN_MONTH_END`、`DWH_LOAN_CONTRACT`  
**出力（書く表）**: `MRT_LOAN_PORTFOLIO_M`

**処理の手順**
1. 対象月の行を DELETE してから入れる。
2. LOAN_CNT・PRINCIPAL_BAL を合計。AVG_RATE = `SUM(PRINCIPAL_BAL × RATE) / NULLIF(SUM(PRINCIPAL_BAL),0)`（小数点以下 5 桁で四捨五入）。
3. NEW_LOAN_AMT = 対象月に契約した貸出の `DWH_LOAN_CONTRACT.CONTRACT_AMT` の合計（NEW_LOAN_FLG='1' の貸出）。

**仕込む問題**: なし。

### PKG_MRT_PROVISION_BASE  引当基礎集計

| 項目 | 内容 |
|---|---|
| 種類 | package |
| ファイル | `sample/plsql/pkg_mrt_provision_base.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M02_RATING/M02_050 |
| 仕込む問題 | B06 |

債務者ごとに債権額・保全額・未保全額を集計し、引当率を掛けて引当額を求める。

**入力（読む表）**: `DWH_LOAN_MONTH_END`、`DWH_COLLATERAL_ALLOC`、`DWH_OBLIGOR_RATING`、`MST_PROVISION_RATE`  
**出力（書く表）**: `MRT_PROVISION_BASE_M`

**処理の手順**
1. `ENSURE_PARTITION` → `TRUNCATE_FOR('MRT_PROVISION_BASE_M', 対象月)`。
2. 貸出ごと: 債権額 = PRINCIPAL_BAL + ACCRUED_INT、保全額 = その貸出の `DWH_COLLATERAL_ALLOC.ALLOC_AMT` の合計、未保全額 = 債権額 − 保全額。
3. 債務者区分 = `DWH_OBLIGOR_RATING`（対象月）。無い先は '10'。
4. 引当率 = `MST_PROVISION_RATE` で、区分が一致し、対象月の末日が APPLY_FROM〜APPLY_TO に入る行。RATE_BASIS='2' の区分は未保全額の代わりに債権額に掛ける。
5. 債務者ごとに 1 行にまとめて入れる。

**行内の決まり**: 引当額は債務者ごとの未保全額（または債権額）の合計に引当率を掛け、円未満を切り上げる。

**仕込む問題 B06**: 引当額を、貸出ごとに `ROUND(未保全額 × 引当率)` してから債務者ごとに合計する（決まりと逆の順序・逆の端数処理）。1 先あたり数円ずれ、先数が多いので合計では数万円の差になる。

### PRC_MRT_OBLIGOR_MIGRATION  債務者区分遷移集計

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_mrt_obligor_migration.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M02_RATING/M02_060 |
| 仕込む問題 | なし |

前月と当月の債務者区分の組み合わせごとに先数と残高を数える。

**入力（読む表）**: `DWH_OBLIGOR_RATING`、`DWH_LOAN_MONTH_END`  
**出力（書く表）**: `MRT_OBLIGOR_MIGRATION_M`

**処理の手順**
1. 対象月の行を DELETE してから入れる。
2. 前月と当月の `DWH_OBLIGOR_RATING` を CUST_NO で FULL OUTER JOIN。前月に無い先は FROM_CLASS='00'、当月に無い先は TO_CLASS='99'。
3. LOAN_BAL = 当月の `DWH_LOAN_MONTH_END` の元金残高＋未収利息の合計（当月に無い先は 0）。

**仕込む問題**: なし。

### PRC_MRT_INDUSTRY_EXPOSURE  業種別与信集計

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_mrt_industry_exposure.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M03_MRT_MONTHLY/M03_030 |
| 仕込む問題 | なし |

月末残高を報告用業種区分・法人個人別に集計する。

**入力（読む表）**: `DWH_LOAN_MONTH_END`、`MST_INDUSTRY`  
**出力（書く表）**: `MRT_INDUSTRY_EXPOSURE_M`

**処理の手順**
1. 対象月の行を DELETE してから入れる。
2. `DWH_LOAN_MONTH_END` に `MST_INDUSTRY` を INDUSTRY_CD で外部結合。業種が無い・当たらない貸出は REPORT_INDUSTRY_CD='999'。
3. CUST_CNT = `COUNT(DISTINCT CUST_NO)`、LOAN_CNT、PRINCIPAL_BAL を合計。

**仕込む問題**: なし。

### PRC_MRT_LARGE_EXPOSURE  大口与信集計

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_mrt_large_exposure.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M03_MRT_MONTHLY/M03_040 |
| 仕込む問題 | B01 |

与信グループごとに月末の貸出残高を合計し、保証会社保証を控除して与信額と自己資本比を求める。

**入力（読む表）**: `DWH_LOAN_MONTH_END`、`DWH_CREDIT_GROUP`、`DWH_COLLATERAL_ALLOC`  
**出力（書く表）**: `MRT_LARGE_EXPOSURE_M`

**処理の手順**
1. 対象月の行を DELETE してから入れる。
2. `DWH_LOAN_MONTH_END`（対象月）と `DWH_CREDIT_GROUP` を CUST_NO で結合し、GROUP_CD ごとに CUST_CNT（DISTINCT）・LOAN_BAL（元金残高＋未収利息）を合計。
3. GUARANTEE_BAL = 同じ貸出の `DWH_COLLATERAL_ALLOC`（ALLOC_KBN='2'）の合計。
4. EXPOSURE_AMT = LOAN_BAL − GUARANTEE_BAL。
5. CAPITAL_RATIO = `ROUND(EXPOSURE_AMT / 自己資本額 × 100, 4)`。自己資本額は `GET_PARAM('REPORT','CAPITAL_AMT')`。

**仕込む問題 B01**: 手順 2 の結合条件を `g.CUST_NO = m.CUST_NO` だけにする（有効期間 `LAST_DAY(m.BASE_MONTH) BETWEEN g.EFF_FROM AND g.EFF_TO` を付けない）。グループ替えをした顧客や、過去に別グループだった顧客の履歴行が全部結合され、貸出が複数のグループに、また同じグループに重ねて計上される。与信額・比率が過大になり、当局向けの大口信用供与等の報告に載る先が増える。

### PRC_MRT_BRANCH_KPI  店別KPI集計

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_mrt_branch_kpi.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M03_MRT_MONTHLY/M03_050 |
| 仕込む問題 | なし |

店ごとの貸出残高・延滞率・新規実行額・預金残高を集計する。

**入力（読む表）**: `DWH_LOAN_MONTH_END`、`DWH_DEPOSIT_BALANCE`、`DWH_LOAN_CONTRACT`  
**出力（書く表）**: `MRT_BRANCH_KPI_M`

**処理の手順**
1. 対象月の行を DELETE してから入れる。
2. 貸出: `DWH_LOAN_MONTH_END` を店ごとに LOAN_CNT・LOAN_BAL・DELINQ_CNT（DELINQ_CLASS <> '0'）を合計。
3. DELINQ_RATE = `ROUND(DELINQ_CNT / NULLIF(LOAN_CNT,0) × 100, 4)`、LOAN_CNT が 0 の店は 0。
4. NEW_LOAN_AMT = 対象月に契約した `DWH_LOAN_CONTRACT.CONTRACT_AMT` の店ごとの合計。
5. DEPOSIT_BAL = 月末営業日の `DWH_DEPOSIT_BALANCE` の店ごとの合計。
6. 2・4・5 を店番で FULL OUTER JOIN。

**仕込む問題**: なし。

### PRC_MRT_CUSTOMER_EXPOSURE  顧客別与信残高集計

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_mrt_customer_exposure.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D09_MRT_DAILY/D09_020 |
| 仕込む問題 | なし |

当日の顧客ごとの貸出残高・預金残高・最大延滞日数を作る。

**入力（読む表）**: `DWH_LOAN_CONTRACT`、`DWH_LOAN_BALANCE_DAILY`、`DWH_DEPOSIT_BALANCE`、`DWH_DELINQUENCY_DAILY`  
**出力（書く表）**: `MRT_CUSTOMER_EXPOSURE`

**処理の手順**
1. TRUNCATE してから入れる（当日分だけ持つ）。
2. 貸出: `DWH_LOAN_BALANCE_DAILY`（当日）と `DWH_LOAN_CONTRACT` を結合し、顧客番号を `LPAD(TO_CHAR(CUST_NO),10,'0')` にして顧客ごとに件数・元金残高を合計。最大延滞日数は `DWH_DELINQUENCY_DAILY`（当日）を LOAN_NO で外部結合して MAX（NVL 0）。
3. 預金: `DWH_DEPOSIT_BALANCE`（当日）を顧客ごとに合計。
4. 貸出のある顧客だけを対象に、NET_EXPOSURE = 元金残高 − 預金残高（負なら 0）。

**仕込む問題**: なし。

### PRC_MRT_COLLECTION_LIST  督促対象抽出

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_mrt_collection_list.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D09_MRT_DAILY/D09_030 |
| 仕込む問題 | なし |

延滞状況から督促対象を抽出し、督促段階と引落口座の残高を付ける。

**入力（読む表）**: `DWH_DELINQUENCY_DAILY`、`DWH_REPAY_RESULT`、`DWH_DEPOSIT_BALANCE`  
**出力（書く表）**: `MRT_COLLECTION_LIST`

**処理の手順**
1. TRUNCATE してから入れる（当日分だけ持つ）。
2. 対象 = `DWH_DELINQUENCY_DAILY`（当日）の全件。UNPAID_AMT = UNPAID_PRINCIPAL + UNPAID_INTEREST。
3. 督促段階: 延滞日数 1〜14 は '1'、15〜44 は '2'、45〜89 は '3'、90 以上は '4'。境界値は `GET_PARAM('COLLECTION','STAGE2_DAYS')` などから取る。
4. 引落口座 = その貸出の `DWH_REPAY_RESULT` の最新の PAY_ACC_NO（`ROW_NUMBER() OVER (PARTITION BY LOAN_NO ORDER BY PAY_DATE DESC, TXN_SEQ DESC) = 1`。直近 13 か月のパーティションだけ見る）。
5. DEPOSIT_BAL = `DWH_DEPOSIT_BALANCE`（当日）のその口座の残高（外部結合）。
6. CUST_NO は延滞状況の値をそのまま使う。

**仕込む問題**: なし。

### PRC_MRT_ANALYTICS_MASK  分析用顧客の作成（マスク）

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_mrt_analytics_mask.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D09_MRT_DAILY/D09_040 |
| 仕込む問題 | なし |

分析担当向けに、顧客番号を仮名キーに置き換え属性を丸めた顧客表を作り直す。

**入力（読む表）**: `DWH_CUSTOMER`、`DWH_CUSTOMER_CONTACT`、`MRT_CUSTOMER_EXPOSURE`、`DWH_OBLIGOR_RATING`、`DWH_CUST_KEY_MAP`  
**出力（書く表）**: `DWH_CUST_KEY_MAP`、`MRT_CUSTOMER_MSK`

**処理の手順**
1. `DWH_CUST_KEY_MAP` に無い顧客（CURRENT_FLG='1'）に、`RAWTOHEX(SYS_GUID())` のキーを INSERT … SELECT で払い出す。払い出したキーは変えない。
2. `MRT_CUSTOMER_MSK` を TRUNCATE し、CUST_KEY は対応表のキーにして入れる（顧客番号は持たない）。
3. AGE_BAND = 個人のみ `TO_CHAR(TRUNC(MONTHS_BETWEEN(処理日, BIRTH_DATE) / 120) × 10)`（例 '40'）。法人は NULL。
4. PREFECTURE_CD = `DWH_CUSTOMER_CONTACT`（ADDR_SEQ=1）の値。住所・電話・氏名は持たない。
5. LOAN_BAL・DEPOSIT_BAL = `MRT_CUSTOMER_EXPOSURE` の値（無い顧客は 0）。OBLIGOR_CLASS = `DWH_OBLIGOR_RATING` の最新月。
6. 対象は CURRENT_FLG='1' の顧客。

**仕込む問題**: なし。

## 帳票・当局向け報告（RPT）・書き出し・削除

### PRC_RPT_DELINQ_DAILY_LIST  延滞先日報作成

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_rpt_delinq_daily_list.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D10_RPT_DAILY/D10_010 |
| 仕込む問題 | なし |

延滞状況に顧客名・連絡先・商品名を付けて営業店向けの延滞先日報を作る。

**入力（読む表）**: `DWH_DELINQUENCY_DAILY`、`DWH_CUSTOMER`、`DWH_CUSTOMER_CONTACT`、`DWH_LOAN_BALANCE_DAILY`、`MST_PRODUCT`  
**出力（書く表）**: `RPT_DELINQ_DAILY_LIST`

**処理の手順**
1. 当日分（BASE_DATE = 処理日）を DELETE してから入れる。
2. `DWH_DELINQUENCY_DAILY`（当日）に、`DWH_CUSTOMER`（CURRENT_FLG='1'）を CUST_NO で、`DWH_CUSTOMER_CONTACT`（ADDR_SEQ=1）を CUST_NO で、`DWH_LOAN_BALANCE_DAILY`（当日）を LOAN_NO で、`MST_PRODUCT` を PRODUCT_CD で、それぞれ外部結合する。
3. ADDRESS = ADDRESS1 || ' ' || ADDRESS2。
4. 並びは店番・延滞日数の降順（出力時に使う）。

**仕込む問題**: なし（B08 の影響で、顧客番号の先頭ゼロが落ちた行は氏名・連絡先が空になる）。

### PRC_RPT_COLLECTION_NOTICE  督促リスト作成

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_rpt_collection_notice.sql` |
| 周期 | 日次 |
| 呼び出し | JN_D10_RPT_DAILY/D10_020 |
| 仕込む問題 | なし |

督促対象に氏名・連絡先・住所を付けて営業店システム向けの督促リストを作る。

**入力（読む表）**: `MRT_COLLECTION_LIST`、`DWH_CUSTOMER`、`DWH_CUSTOMER_CONTACT`  
**出力（書く表）**: `RPT_COLLECTION_NOTICE`

**処理の手順**
1. 当日分を DELETE してから入れる。
2. `MRT_COLLECTION_LIST` に `DWH_CUSTOMER`（CURRENT_FLG='1'）と `DWH_CUSTOMER_CONTACT`（ADDR_SEQ=1）を CUST_NO で外部結合する。
3. 死亡・解散フラグが '1' の顧客は除く（相続担当が別に扱う）。

**仕込む問題**: なし。

### PKG_RPT_RISK_LOAN  リスク管理債権作成

| 項目 | 内容 |
|---|---|
| 種類 | package |
| ファイル | `sample/plsql/pkg_rpt_risk_loan.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M04_RPT_REG/M04_010 |
| 仕込む問題 | なし |

月末の貸出を債務者区分と延滞・条件緩和で開示債権区分に分け、法人個人別に合計する。

**入力（読む表）**: `DWH_LOAN_MONTH_END`、`DWH_OBLIGOR_RATING`、`MST_OBLIGOR_CLASS`  
**出力（書く表）**: `RPT_RISK_LOAN_M`

**処理の手順**
1. 対象月の行を DELETE してから入れる。
2. 貸出ごとに、顧客の債務者区分（`DWH_OBLIGOR_RATING`、対象月）を CUST_NO で外部結合し、`MST_OBLIGOR_CLASS.DISCLOSURE_CLASS` を取る。当月の行が無い顧客は前月の行を使い、それも無ければ正常（'4'）として、件数を LOG_ERROR（W）に出す。
3. 区分の決め方: 開示債権区分 '1' → BANKRUPT_ETC_AMT、'2' → DOUBTFUL_AMT。'3'・'4' の先の貸出は、DELINQ_3M_FLG='1' なら DELINQ_3M_AMT、それ以外で RESTRUCT_FLG='1' なら RESTRUCT_AMT、それ以外は NORMAL_AMT。
4. 金額 = PRINCIPAL_BAL + ACCRUED_INT。
5. 法人個人区分ごとの行と、合計行（CORP_INDIV_KBN='0'）を `GROUP BY ROLLUP` で作る。

**仕込む問題**: なし（ジョブネットの先行関係の問題 B10 の影響を受ける。当月の債務者区分ができる前に動くと、手順 2 で全先が前月の区分になる）。

### PRC_RPT_SELF_ASSESS  自己査定集計作成

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_rpt_self_assess.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M04_RPT_REG/M04_020 |
| 仕込む問題 | なし |

引当基礎集計を債務者区分ごとにまとめる。

**入力（読む表）**: `MRT_PROVISION_BASE_M`  
**出力（書く表）**: `RPT_SELF_ASSESS_M`

**処理の手順**
1. 対象月の行を DELETE してから入れる。
2. `MRT_PROVISION_BASE_M`（対象月）を OBLIGOR_CLASS で先数・債権額・保全額・未保全額・引当額を合計。

**仕込む問題**: なし。

### PRC_RPT_LARGE_EXPOSURE  大口信用供与等作成

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_rpt_large_exposure.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M04_RPT_REG/M04_030 |
| 仕込む問題 | なし |

大口与信のうち基準以上のグループを抜き出し、グループ名と上限超過フラグを付ける。

**入力（読む表）**: `MRT_LARGE_EXPOSURE_M`、`DWH_CREDIT_GROUP`  
**出力（書く表）**: `RPT_LARGE_EXPOSURE_M`

**処理の手順**
1. 対象月の行を DELETE してから入れる。
2. `MRT_LARGE_EXPOSURE_M`（対象月）のうち CAPITAL_RATIO が `GET_PARAM('REPORT','LARGE_EXP_REPORT_PCT')`（初期値 10）以上のグループ。
3. GROUP_NAME = `DWH_CREDIT_GROUP` で、対象月の末日が EFF_FROM〜EFF_TO に入る行の GROUP_NAME の MAX。
4. LIMIT_EXCEED_FLG = CAPITAL_RATIO が `GET_PARAM('REPORT','LARGE_EXP_LIMIT_PCT')`（初期値 25）以上なら '1'。

**仕込む問題**: なし（ここでは有効期間を付けて結合している）。

### PRC_RPT_PROVISION  引当金算定基礎作成

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_rpt_provision.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M04_RPT_REG/M04_050 |
| 仕込む問題 | なし |

引当基礎集計を債務者区分ごとにまとめ、適用した引当率を付ける。

**入力（読む表）**: `MRT_PROVISION_BASE_M`、`MST_PROVISION_RATE`  
**出力（書く表）**: `RPT_PROVISION_M`

**処理の手順**
1. 対象月の行を DELETE してから入れる。
2. `MRT_PROVISION_BASE_M`（対象月）を区分ごとに債権額・未保全額・引当額を合計。
3. PROVISION_RATE = 対象月の末日に有効な `MST_PROVISION_RATE.PROVISION_RATE`。

**仕込む問題**: なし。

### PRC_RPT_INDUSTRY_LOAN  業種別貸出金作成

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_rpt_industry_loan.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M04_RPT_REG/M04_040 |
| 仕込む問題 | なし |

業種別与信を報告用業種区分ごとにまとめ、百万円単位にする。

**入力（読む表）**: `MRT_INDUSTRY_EXPOSURE_M`、`MST_INDUSTRY`  
**出力（書く表）**: `RPT_INDUSTRY_LOAN_M`

**処理の手順**
1. 対象月の行を DELETE してから入れる。
2. `MRT_INDUSTRY_EXPOSURE_M` を REPORT_INDUSTRY_CD で合計し、LOAN_BAL = `TRUNC(SUM(PRINCIPAL_BAL) / 1000000)`。
3. INDUSTRY_NAME = `MST_INDUSTRY.REPORT_INDUSTRY_NAME`（区分ごとに MAX）。'999' は 'その他・分類不能'。

**仕込む問題**: なし。

### PRC_RPT_MGMT_MONTHLY  経営会議月報作成

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_rpt_mgmt_monthly.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M05_RPT_MGMT/M05_010 |
| 仕込む問題 | なし |

主要指標の当月値を求め、前月・前年同月の値と並べる。

**入力（読む表）**: `MRT_LOAN_PORTFOLIO_M`、`MRT_DELINQ_SUMMARY_M`、`MRT_BRANCH_KPI_M`、`RPT_RISK_LOAN_M`、`MST_REPORT_ITEM`、`RPT_MGMT_MONTHLY`  
**出力（書く表）**: `RPT_MGMT_MONTHLY`

**処理の手順**
1. 対象月の行を DELETE してから入れる。
2. 項目（`MST_REPORT_ITEM` の REPORT_ID='MGMT01'）ごとの当月値:
   - LOAN_BAL_TOTAL: `MRT_LOAN_PORTFOLIO_M` の PRINCIPAL_BAL 合計
   - NEW_LOAN_AMT: 同じく NEW_LOAN_AMT 合計
   - DELINQ_RATE: `MRT_DELINQ_SUMMARY_M` の LOAN_CNT 合計 ÷ `MRT_LOAN_PORTFOLIO_M` の LOAN_CNT 合計 × 100（小数点以下 4 桁）
   - DEPOSIT_BAL_TOTAL: `MRT_BRANCH_KPI_M` の DEPOSIT_BAL 合計
   - DISCLOSURE_RATIO: `RPT_RISK_LOAN_M` の合計行で (BANKRUPT_ETC_AMT + DOUBTFUL_AMT + DELINQ_3M_AMT + RESTRUCT_AMT) ÷ TOTAL_AMT × 100
3. PREV_VALUE・YOY_VALUE = `RPT_MGMT_MONTHLY` の前月・前年同月の CURR_VALUE（無ければ NULL）。

**仕込む問題**: なし。

### PKG_FILE_EXPORT  ファイル書き出し

| 項目 | 内容 |
|---|---|
| 種類 | package |
| ファイル | `sample/plsql/pkg_file_export.sql` |
| 周期 | 日次・月次 |
| 呼び出し | JN_D10_RPT_DAILY/D10_030（引数 DAILY）、JN_M04_RPT_REG/M04_060（引数 MONTHLY_REG）、JN_M05_RPT_MGMT/M05_020（引数 MONTHLY_MGMT） |
| 仕込む問題 | S02 |

帳票・報告の表を CSV に書き出し、送信ファイル管理に登録する。

**入力（読む表）**: `RPT_DELINQ_DAILY_LIST`、`RPT_COLLECTION_NOTICE`、`RPT_RISK_LOAN_M`、`RPT_SELF_ASSESS_M`、`RPT_LARGE_EXPOSURE_M`、`RPT_INDUSTRY_LOAN_M`、`RPT_PROVISION_M`、`RPT_MGMT_MONTHLY`  
**出力（書く表）**: `CTL_FILE_SEND`

**処理の手順**
1. 引数 p_kind（DAILY / MONTHLY_REG / MONTHLY_MGMT）。run_plsql.sh からは `PKG_FILE_EXPORT.RUN('<種類>')`。
2. 書き出すファイル（すべて `DIR_CDWH_SEND`、文字コード UTF-8、1 行目は見出し、カンマ区切り、文字列は二重引用符で囲む）:

| 種類 | ファイル名 | 元の表 | HULFT のファイル ID |
|---|---|---|---|
| DAILY | delinq_daily_list_YYYYMMDD.csv | RPT_DELINQ_DAILY_LIST | CDWHS01 |
| DAILY | collection_notice_YYYYMMDD.csv | RPT_COLLECTION_NOTICE | CDWHS02 |
| MONTHLY_REG | risk_loan_YYYYMM.csv | RPT_RISK_LOAN_M | CDWHS03 |
| MONTHLY_REG | self_assess_YYYYMM.csv | RPT_SELF_ASSESS_M | CDWHS04 |
| MONTHLY_REG | large_exposure_YYYYMM.csv | RPT_LARGE_EXPOSURE_M | CDWHS05 |
| MONTHLY_REG | industry_loan_YYYYMM.csv | RPT_INDUSTRY_LOAN_M | CDWHS06 |
| MONTHLY_REG | provision_YYYYMM.csv | RPT_PROVISION_M | CDWHS07 |
| MONTHLY_MGMT | mgmt_monthly_YYYYMM.csv | RPT_MGMT_MONTHLY | CDWHS08 |

3. UTL_FILE で 1 行ずつ書く（ファイル出力に限り、カーソルの FOR ループを使ってよい）。
4. ファイルごとに `CTL_FILE_SEND` に FILE_ID・ファイル名・件数・SEND_STATUS='0' を MERGE で登録する（再実行時は上書き）。

**例外の扱い**: 書き出し中の例外では UTL_FILE.FCLOSE_ALL してから FAIL_RUN して上げる。

**仕込む問題 S02**: DAILY のとき、延滞先日報（氏名・電話番号・住所を含む）を、送信用とは別に `DIR_CDWH_SHARE`（営業推進部と共有のファイルサーバー。行員の端末から誰でも開ける）にも同じ内容で書き出す（ファイル名 `延滞先一覧_YYYYMMDD.csv`。営業推進部が Excel で見るため、という体裁）。マスクも暗号化もしない。

### PRC_PURGE_HISTORY  保存期間切れ削除

| 項目 | 内容 |
|---|---|
| 種類 | procedure |
| ファイル | `sample/plsql/prc_purge_history.sql` |
| 周期 | 月次 |
| 呼び出し | JN_M06_PURGE/M06_010 |
| 仕込む問題 | なし |

パラメータに登録された表について、保存期間を過ぎたパーティションを切り捨てる。

**入力（読む表）**: `CTL_PARAM`  
**出力（書く表）**: `DWH_LOAN_BALANCE_DAILY`、`DWH_DELINQUENCY_DAILY`、`DWH_DEPOSIT_BALANCE`、`DWH_DEPOSIT_TXN`、`DWH_REPAY_RESULT`、`MRT_DELINQ_SUMMARY_D`

**処理の手順**
1. `SELECT PARAM_KEY, PARAM_VALUE FROM CTL_PARAM WHERE PARAM_GROUP = 'PURGE'` を読む。PARAM_KEY が表名、PARAM_VALUE が `400D` や `13M` の形の保存期間。
2. 1 行ごとに `PKG_PARTITION_UTIL.TRUNCATE_OLD(PARAM_KEY, 数値部分, 単位)` を呼ぶ（表の数だけのループ。データの行ループではない）。
3. 初期値（`sample/plsql/00_param.sql` で入れる）: DWH_LOAN_BALANCE_DAILY=400D、DWH_DELINQUENCY_DAILY=400D、DWH_DEPOSIT_BALANCE=60D、DWH_DEPOSIT_TXN=13M、DWH_REPAY_RESULT=120M、MRT_DELINQ_SUMMARY_D=400D。

**仕込む問題**: なし（S03 の入口。表名を検査せずに渡す）。

## シェル

### SH_DAY_START  日次開始

| 項目 | 内容 |
|---|---|
| 種類 | shell |
| ファイル | `sample/shell/day_start.sh` |
| 周期 | 日次 |
| 呼び出し | JN_D01_START/D01_010 |
| 仕込む問題 | なし |

処理日を進め、当日の作業フォルダを作る。

**入力（読む表）**: なし  
**出力（書く表）**: なし

**引数**: なし。**終了コード**: 0 正常、8 異常。
**処理の手順**
1. `/cdwh/etc/batch.env` を読む。
2. `run_plsql.sh PRC_SET_PROC_DATE` を呼ぶ（引数 'NEXT'）。
3. 新しい処理日を `sqlplus -s /@CDWHP` で取り、`/cdwh/work/YYYYMMDD/` を作る。

**仕込む問題**: なし。

### SH_RECV_WAIT  受信待ち

| 項目 | 内容 |
|---|---|
| 種類 | shell |
| ファイル | `sample/shell/recv_wait.sh` |
| 周期 | 日次・月次 |
| 呼び出し | JN_D02_RECV_CIF/D02_010（引数 CIF）、JN_D03_RECV_LOAN/D03_010（引数 LOAN）、JN_D04_RECV_ACC/D04_010（引数 ACC）、JN_M02_RATING/M02_010（引数 SIN） |
| 仕込む問題 | なし |

群ごとの受信完了フラグファイルがそろうまで待つ。

**入力（読む表）**: なし  
**出力（書く表）**: なし

**引数**: 群（CIF / LOAN / ACC / SIN）。**終了コード**: 0 そろった、8 時間切れ（ジョブを止め、運用担当が相手システムに確認する）。
**処理の手順**
1. 群ごとの受信完了フラグ（例 `/cdwh/recv/loan/*.end`。HULFT の集信後ジョブ〔ジョブ起動情報 JCDWHRnn〕が集信の正常終了後に `/bin/touch` で作る。前日分は受信ファイル退避が消す）の数を、定義された件数（CIF 3、LOAN 6、ACC 2、SIN 1）になるまで 60 秒ごとに数える。
2. 待つ上限は `batch.env` の `RECV_TIMEOUT_MIN`（既定 180 分）。

**仕込む問題**: なし。

### SH_LOAD_CIF  顧客ファイル取込

| 項目 | 内容 |
|---|---|
| 種類 | shell |
| ファイル | `sample/shell/load_cif.sh` |
| 周期 | 日次 |
| 呼び出し | JN_D02_RECV_CIF/D02_020 |
| 仕込む問題 | なし |

顧客管理の 3 ファイルを SQL*Loader で STG に取り込み、トレーラ件数を記録する。

**入力（読む表）**: なし  
**出力（書く表）**: `STG_CIF_CUSTOMER`、`STG_CIF_ADDRESS`、`STG_CIF_GROUP`、`CTL_FILE_RECV`

**引数**: なし。**終了コード**: 0 正常、8 異常。
**処理の手順**
1. ファイルの各行は先頭 1 文字がレコード区分（H: 見出し、D: データ、T: トレーラ）。末尾のトレーラ行（`T,件数`）を `tail -1` で読んで件数を取る。
2. `sqlldr userid=/@CDWHP control=/cdwh/ctl/<ファイル>.ctl data=… log=/cdwh/log/… bad=/cdwh/log/… errors=0`（制御ファイルは TRUNCATE、`CHARACTERSET UTF8`（受信時に変換済み）、`WHEN (1:1) = 'D'` でデータ行だけを読む、PROC_DATE は定数、LOAD_SEQ は SEQUENCE(COUNT)。制御ファイルは `sample/shell/ctl/` に作る）。
3. `sqlplus -s /@CDWHP` で `CTL_FILE_RECV` に FILE_ID・処理日・ファイル名・TRAILER_CNT・CHECK_STATUS='0' を MERGE。
4. 接続はすべて外部パスワードストア（ウォレット）の `/@CDWHP` を使う。

**仕込む問題**: なし。

### SH_LOAD_LOAN  融資ファイル取込

| 項目 | 内容 |
|---|---|
| 種類 | shell |
| ファイル | `sample/shell/load_loan.sh` |
| 周期 | 日次 |
| 呼び出し | JN_D03_RECV_LOAN/D03_020 |
| 仕込む問題 | なし |

融資システムの 6 ファイルを SQL*Loader で STG に取り込み、トレーラ件数を記録する。

**入力（読む表）**: なし  
**出力（書く表）**: `STG_LN_CONTRACT`、`STG_LN_BALANCE`、`STG_LN_REPAY_SCHED`、`STG_LN_REPAY_RESULT`、`STG_LN_COLLATERAL`、`STG_LN_GUARANTEE`、`CTL_FILE_RECV`

**引数**: なし。**終了コード**: 0 正常、8 異常。
**処理の手順**: SH_LOAD_CIF と同じ形で 6 ファイル（ln_contract、ln_balance、ln_repay_sched、ln_repay_result、ln_collateral、ln_guarantee）を取り込む。

**仕込む問題**: なし。

### SH_LOAD_ACC  勘定系ファイル取込

| 項目 | 内容 |
|---|---|
| 種類 | shell |
| ファイル | `sample/shell/load_acc.sh` |
| 周期 | 日次 |
| 呼び出し | JN_D04_RECV_ACC/D04_020 |
| 仕込む問題 | なし |

勘定系の 2 ファイルを SQL*Loader で STG に取り込み、トレーラ件数を記録する。

**入力（読む表）**: なし  
**出力（書く表）**: `STG_ACC_BALANCE`、`STG_ACC_TXN`、`CTL_FILE_RECV`

**引数**: なし。**終了コード**: 0 正常、8 異常。
**処理の手順**: SH_LOAD_CIF と同じ形で 2 ファイル（acc_balance、acc_txn）を取り込む。acc_balance は 200 万行あるので `direct=true` を付ける。

**仕込む問題**: なし。

### SH_LOAD_SIN  自己査定ファイル取込

| 項目 | 内容 |
|---|---|
| 種類 | shell |
| ファイル | `sample/shell/load_sin.sh` |
| 周期 | 月次 |
| 呼び出し | JN_M02_RATING/M02_020 |
| 仕込む問題 | なし |

自己査定結果ファイルを外部表の場所に置き、取込プロシージャを呼ぶ。

**入力（読む表）**: なし  
**出力（書く表）**: `CTL_FILE_RECV`

**引数**: なし。**終了コード**: 0 正常、8 異常。
**処理の手順**
1. `/cdwh/recv/sin/sin_rating.csv`（HULFT の集信ファイル。シフト JIS のまま受信する。外部表が JA16SJIS で読む）の行数（見出しを除く）を数え、`/cdwh/recv/sin_rating.csv` に複写する（外部表の LOCATION）。
2. `CTL_FILE_RECV`（FILE_ID='SIN_RATING'）に TRAILER_CNT として行数を MERGE。
3. `run_plsql.sh PRC_STG_SIN_RATING_LOAD` を呼ぶ。

**仕込む問題**: なし。

### SH_RUN_PLSQL  PL/SQL 実行

| 項目 | 内容 |
|---|---|
| 種類 | shell |
| ファイル | `sample/shell/run_plsql.sh` |
| 周期 | 日次・月次 |
| 呼び出し | - |
| 仕込む問題 | S01 |

ジョブから PL/SQL のプログラムを呼ぶ共通のシェル。終了コードを JP1/AJS3 に返す。

**入力（読む表）**: なし  
**出力（書く表）**: なし

**引数**: 第 1 引数 program_id、第 2 引数以降はプログラムへの引数（文字列として渡す）。環境変数 `JOB_ID`（JP1/AJS3 のジョブ定義の環境変数 `env="JOB_ID=<ジョブ名>"` で渡す）。
**終了コード**: 0 正常、8 異常（SQL エラー）、12 接続できない。
**処理の手順**
1. `/cdwh/etc/batch.env` を読む。
2. program_id が `PKG_` で始まれば `<program_id>.RUN('$JOB_ID' [, '引数'])`、それ以外は `<program_id>('$JOB_ID' [, '引数'])` を（引数はすべて位置で渡す）、`WHENEVER SQLERROR EXIT 8` を付けた無名ブロックで sqlplus に渡す。
3. 出力は `/cdwh/log/<program_id>_YYYYMMDD_HHMMSS.log` に保存。

**仕込む問題 S01**: 接続文字列を `CONNECT_STR="CDWH_BATCH/Cdwh#2024@CDWHP"` のようにシェルの中に直接書き、`sqlplus -s $CONNECT_STR` でコマンドラインに渡す（ほかのシェルはウォレットの `/@CDWHP` を使っているのに、このシェルだけ古い書き方のまま、という体裁）。シェルは運用担当全員が読めるフォルダにあり、ps でも見える。

### SH_SEND_FILE  ファイル送信

| 項目 | 内容 |
|---|---|
| 種類 | shell |
| ファイル | `sample/shell/send_file.sh` |
| 周期 | 日次・月次 |
| 呼び出し | JN_D10_RPT_DAILY/D10_050（引数 DAILY）、JN_M04_RPT_REG/M04_080（引数 MONTHLY_REG）、JN_M05_RPT_MGMT/M05_030（引数 MONTHLY_MGMT） |
| 仕込む問題 | なし |

送信ファイル管理で未送信のファイルを、HULFT で配信する。

**入力（読む表）**: `CTL_FILE_SEND`  
**出力（書く表）**: `CTL_FILE_SEND`

**引数**: 種類（DAILY / MONTHLY_REG / MONTHLY_MGMT）。**終了コード**: 0 正常、8 送信失敗あり。
**処理の手順**
1. `CTL_FILE_SEND` から処理日・種類に当たる SEND_STATUS='0' の行を読む（ファイル名の接頭辞で種類を判定）。
2. ファイル名から HULFT のファイル ID（CDWHS01〜CDWHS08。PKG_FILE_EXPORT の表のとおり）を決め、配信要求コマンド `utlsend -f <ファイルID> -file /cdwh/send/<ファイル名> -sync -w 1800` を呼ぶ（同期転送。`-file` は動的パラメータ指定 dynparam=1 が前提）。
3. utlsend の終了コードが 0 なら SEND_STATUS を '1' にしてファイルを `/cdwh/send/done/` に移し、0 以外なら '9' にする。SEND_TS を更新。

**仕込む問題**: なし。

### SH_SEND_VERIFY  送信ファイル確認

| 項目 | 内容 |
|---|---|
| 種類 | shell |
| ファイル | `sample/shell/send_verify.sh` |
| 周期 | 日次・月次 |
| 呼び出し | JN_D10_RPT_DAILY/D10_040（引数 DAILY）、JN_M04_RPT_REG/M04_070（引数 MONTHLY_REG） |
| 仕込む問題 | なし |

書き出したファイルの行数を送信ファイル管理の件数と照合する。

**入力（読む表）**: `CTL_FILE_SEND`  
**出力（書く表）**: なし

**引数**: 種類。**終了コード**: 0 一致、8 不一致。
**処理の手順**: 未送信のファイルごとに `wc -l` − 1（見出し）を RECORD_CNT と比べる。

**仕込む問題**: なし。

### SH_ARCHIVE_RECV  受信ファイル退避

| 項目 | 内容 |
|---|---|
| 種類 | shell |
| ファイル | `sample/shell/archive_recv.sh` |
| 周期 | 日次 |
| 呼び出し | JN_D11_END/D11_030 |
| 仕込む問題 | なし |

取り込み済みの受信ファイルを圧縮して退避し、古い退避を消す。

**入力（読む表）**: なし  
**出力（書く表）**: なし

**引数**: なし。**終了コード**: 0 正常、4 警告。
**処理の手順**
1. 受信ファイル（HULFT の集信ファイル。名前に日付は付かない）を `gzip` して `/cdwh/archive/YYYYMMDD/` に移し、受信完了フラグ（`*.end`）を消す。
2. 31 日より古い退避フォルダを削除する。

**仕込む問題**: なし。

### SH_PURGE_LOG  ログ削除

| 項目 | 内容 |
|---|---|
| 種類 | shell |
| ファイル | `sample/shell/purge_log.sh` |
| 周期 | 日次 |
| 呼び出し | JN_D11_END/D11_040 |
| 仕込む問題 | なし |

保存期間を過ぎたログファイルを消す。

**入力（読む表）**: なし  
**出力（書く表）**: なし

**引数**: なし。**終了コード**: 0 正常。
**処理の手順**: `/cdwh/log` の 90 日より古いファイルを `find -mtime +90 -delete` で消す。

**仕込む問題**: なし。

### SH_GATHER_STATS  統計情報取得

| 項目 | 内容 |
|---|---|
| 種類 | shell |
| ファイル | `sample/shell/gather_stats.sh` |
| 周期 | 日次・月次 |
| 呼び出し | JN_D11_END/D11_020、JN_M06_PURGE/M06_020 |
| 仕込む問題 | なし |

CDWH スキーマの古くなった統計情報を取り直す。

**入力（読む表）**: なし  
**出力（書く表）**: なし

**引数**: なし。**終了コード**: 0 正常、4 警告。
**処理の手順**: `sqlplus -s /@CDWHP` で `DBMS_STATS.GATHER_SCHEMA_STATS('CDWH', options => 'GATHER STALE', degree => 4)`。

**仕込む問題**: なし。

### SH_MONTH_CHECK  月末判定

| 項目 | 内容 |
|---|---|
| 種類 | shell |
| ファイル | `sample/shell/month_check.sh` |
| 周期 | 日次 |
| 呼び出し | JN_D11_END/D11_010 |
| 仕込む問題 | なし |

処理日が月末営業日なら月次ジョブネットを起動する。

**入力（読む表）**: `CTL_PROC_DATE`  
**出力（書く表）**: なし

**引数**: なし。**終了コード**: 0 正常。
**処理の手順**
1. `sqlplus -s /@CDWHP` で `CTL_PROC_DATE.MONTH_END_FLG` を読む。
2. '1' なら JP1/AJS3 のコマンド `ajsentry -n /CDWH/CDWH_MONTH_END` で月末処理のルートジョブネットを即時実行登録する（終了コード 0 以外は 8 で終わる）。

**仕込む問題**: なし。

### SH_DAY_END  日次終了

| 項目 | 内容 |
|---|---|
| 種類 | shell |
| ファイル | `sample/shell/day_end.sh` |
| 周期 | 日次 |
| 呼び出し | JN_D11_END/D11_050 |
| 仕込む問題 | なし |

当日の実行管理がすべて正常か確かめ、終了を通知する。

**入力（読む表）**: `CTL_JOB_RUN`  
**出力（書く表）**: なし

**引数**: なし。**終了コード**: 0 正常、8 異常あり。
**処理の手順**: `CTL_JOB_RUN` で処理日の STATUS<>'N' の件数を数え、0 でなければ notify.sh を呼んで 8 で終わる。

**仕込む問題**: なし。

### SH_NOTIFY  異常通知

| 項目 | 内容 |
|---|---|
| 種類 | shell |
| ファイル | `sample/shell/notify.sh` |
| 周期 | 日次・月次 |
| 呼び出し | 全ネストジョブネットのリカバリージョブ（R_<ジョブネットID>）から呼ばれる |
| 仕込む問題 | なし |

ジョブの異常を運用監視に通知する（ネストジョブネットのリカバリージョブとして呼ばれる）。

**入力（読む表）**: なし  
**出力（書く表）**: なし

**引数**: ジョブネット ID、ジョブ ID（省略可）、終了コード（省略可）。リカバリージョブからはジョブネット ID だけが渡り、先行の終了状態は環境変数 `AJSPRE_ST`（JP1/AJS3 が設定する。n/w/a）、ルートジョブネット名は `AJSNETNAME` で受け取る。**終了コード**: 0。
**処理の手順**: 運用監視の受付コマンド `opsmsg send` にジョブネット・ジョブ・終了コード（リカバリージョブからのときはルートジョブネット名と終了状態）だけを渡す（データの中身は渡さない。どのジョブが異常かは運用担当が JP1/AJS3 の画面で見る）。

**仕込む問題**: なし。
