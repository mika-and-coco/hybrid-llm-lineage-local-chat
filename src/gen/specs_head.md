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
