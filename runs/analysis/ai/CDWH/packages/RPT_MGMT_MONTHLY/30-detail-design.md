# RPT_MGMT_MONTHLY 詳細設計書

> 対象: `PRC_RPT_MGMT_MONTHLY`。`plsql/prc_rpt_mgmt_monthly.sql`（150 行。パッケージに入っていない単独のプロシージャで、仕様部は無い）。根拠は「ファイル名:行番号」。
> 表記: 【事実】/【推測】/【不明】/【データ】。
> 関連: 概要は `10-overview.md`、機能の単位の説明は `20-basic-design.md`、項目の移送と編集は `40-dataflow.md`。

## 1. サブプログラムの一覧

| 名前 | 公開 / 非公開 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `PRC_RPT_MGMT_MONTHLY`（経営会議月報作成） | 単独 | `PROCEDURE` | 対象月の主要指標 5 項目の当月値を月次の集計表から求め、前月・前年同月の値と並べて `RPT_MGMT_MONTHLY`（経営会議月報）に作り直す | ジョブ `M05_010`（経営会議月報）→ `run_plsql.sh`（ジョブから PL/SQL のプログラムを呼ぶ共通のシェル） | `plsql/prc_rpt_mgmt_monthly.sql:24-149` |

本数: 公開 0、非公開 0、単独 1、計 1。

## 2. パッケージの状態

パッケージではないので、パッケージ変数・型・カーソル・初期化部は無い。プロシージャの中の定数と変数は次のとおり（どれも 1 回の呼び出しの中だけのもの）。

| 変数・定数 | 型と初期値 | 意味 | 設定する所 | 読む所 |
|---|---|---|---|---|
| `c_program_id` | `CONSTANT VARCHAR2(30) := 'PRC_RPT_MGMT_MONTHLY'` | プログラムID【推測】（`CTL_JOB_RUN.PROGRAM_ID` に渡す） | `:28` | `:46` |
| `c_report_id` | `CONSTANT VARCHAR2(10) := 'MGMT01'` | 報告ID【推測】（`MST_REPORT_ITEM.REPORT_ID` と比べる。見出しのコメントも「報告項目マスタ REPORT_ID='MGMT01'」`:5`） | `:29` | `:54`、`:129` |
| `v_run_id` | `NUMBER`（初期値なし） | 実行ID | `:46` | `:120`、`:135`、`:143`、`:147` |
| `v_proc_date` | `DATE` | 処理日 | `:47` | `:118-119` |
| `v_month` | `DATE` | 月次の対象月（月初日） | `:48` | `:64`、`:70`、`:83`、`:91`、`:97`、`:106`、`:124`、`:127`、`:137` |
| `v_loan_bal` | `NUMBER` | 貸出残高合計 | `:59-62` | `:110`、`:134` |
| `v_new_loan` | `NUMBER` | 新規実行額 | `:60-62` | `:111` |
| `v_loan_cnt` | `NUMBER` | 貸出件数 | `:61-62` | `:73`、`:76` |
| `v_delinq_cnt` | `NUMBER` | 延滞件数 | `:67-68` | `:76` |
| `v_delinq_rate` | `NUMBER` | 延滞率 | `:74`、`:76` | `:112` |
| `v_deposit_bal` | `NUMBER` | 預金残高合計 | `:80-81` | `:113`、`:134` |
| `v_disc_ratio` | `NUMBER` | 開示債権比率 | `:87-89` | `:114`、`:134` |
| `v_item_cnt` | `NUMBER := 0` | 入力件数（報告項目の数）（`:50` のコメント） | `:51-52` | `:143` |
| `v_out_cnt` | `NUMBER := 0` | 出力件数【推測】（登録した行の数） | `:130` | `:143` |

宣言した変数は、どれも値を入れ、どれも読んでいる【事実】（上の表）。

## 3. サブプログラムの詳細

### 3.1 PRC_RPT_MGMT_MONTHLY（単独）

- **目的**: 経営会議向けの主要指標（報告項目マスタの `REPORT_ID='MGMT01'` の項目）について、対象月の当月値を求め、同じ表に登録済みの前月・前年同月の当月値と並べて 1 項目 1 行で登録する（見出し `plsql/prc_rpt_mgmt_monthly.sql:4-6`）。
- **呼び出し元**: ジョブネット `CDWH_MONTH_RPT`（月次 当局向け報告・経営月報）→ `JN_M05_RPT_MGMT`（経営月報作成・送信）→ ジョブ `M05_010`（経営会議月報）。`sc="/cdwh/bin/run_plsql.sh"`、`prm="PRC_RPT_MGMT_MONTHLY"`、`env="JOB_ID=M05_010"`（`jobnet/CDWH_MONTH_RPT.txt:251-262`）。`run_plsql.sh` は `PRC_` で始まるプログラム ID をそのまま呼び、1 番目の引数に環境変数 `JOB_ID` の値（無ければ `'MANUAL'`）を文字列で渡す（`shell/run_plsql.sh:33,48-57`）。呼び出し文は `PRC_RPT_MGMT_MONTHLY('M05_010')` になる【事実】。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id` | `VARCHAR2` | IN | ジョブID（`:8`） | このプロシージャは検査せず `PKG_CTL_COMMON.START_RUN` にそのまま渡すだけ（`:46`）。シェルが英数字と `_` の 1〜30 文字だけを通す（`shell/run_plsql.sh:40-43`）。計算や対象の行には使わない |

  戻り値は無い（`PROCEDURE`）。

- **処理の流れ**:
  1. 実行の開始を記録する。`PKG_CTL_COMMON.START_RUN`（実行開始）に `c_program_id` と `p_job_id` を渡し、返った実行 ID を `v_run_id` に入れる（`:46`）。`START_RUN` は自律トランザクションで `CTL_JOB_RUN`（実行管理）に行を足して確定し、失敗したときは例外を出さずに NULL を返す（`plsql/pkg_ctl_common.sql:115-141`）。
  2. 処理日と対象月を取る。`PKG_CTL_COMMON.GET_PROC_DATE`（処理日）の値を `v_proc_date` に、`PKG_CTL_COMMON.GET_PROC_MONTH`（月次の対象月）の値を `v_month` に入れる（`:47-48`）。どちらも `CTL_PROC_DATE`（処理日付管理）の `SYSTEM_ID='CDWH'` の行の `PROC_DATE`・`PROC_MONTH` で、行が無ければ `-20001` のエラー（`plsql/pkg_ctl_common.sql:66-94`）。
  3. 入力件数を数える。`MST_REPORT_ITEM`（報告項目マスタ）の `REPORT_ID = 'MGMT01'` の行の数を `v_item_cnt` に入れる（`:51-54`）。
  4. 貸出の値を集める。`MRT_LOAN_PORTFOLIO_M`（貸出ポートフォリオ月次）の `BASE_MONTH = v_month` の行について、`PRINCIPAL_BAL`・`NEW_LOAN_AMT`・`LOAN_CNT` をそれぞれ合計し、`v_loan_bal`・`v_new_loan`・`v_loan_cnt` に入れる（`:59-64`）。条件に合う行が無いと、3 つとも NULL になる（集計関数だけの `SELECT` なので 1 行は返り、`NO_DATA_FOUND` にはならない）。
  5. 延滞件数を集める。`MRT_DELINQ_SUMMARY_M`（延滞集計月次）の `BASE_MONTH = v_month` の行の `LOAN_CNT` を合計し、`v_delinq_cnt` に入れる（`:67-70`）。行が無ければ NULL。
  6. 延滞率を計算する（`:73-77`）。判定と計算は「業務の規則」の表 1・計算 1 のとおり。
  7. 預金残高を集める。`MRT_BRANCH_KPI_M`（店別KPI月次）の `BASE_MONTH = v_month` の行の `DEPOSIT_BAL` を合計し、`v_deposit_bal` に入れる（`:80-83`）。行が無ければ NULL。
  8. 開示債権比率を計算する。`RPT_RISK_LOAN_M`（リスク管理債権（当局向け））の `BASE_MONTH = v_month` かつ `CORP_INDIV_KBN = '0'`（合計行）の行から、計算 2 の式で比率を出し、`MAX` を取って `v_disc_ratio` に入れる（`:87-92`）。主キーが `(BASE_MONTH, CORP_INDIV_KBN)` なので（`ddl/06_rpt.sql:99`）、当たる行は 0 行か 1 行で、`MAX` は 1 行の値をそのまま返すか、行が無ければ NULL を返す【事実】。
  9. 対象月の行を消す。`RPT_MGMT_MONTHLY` の `BASE_MONTH = v_month` の行を全部 `DELETE` する（`:96-97`）。項目コードで絞らないので、マスタから外れた項目の行も消える【事実】。
  10. 対象月の行を登録する。`MST_REPORT_ITEM` の `REPORT_ID = 'MGMT01'` の行ごとに 1 行を `INSERT ... SELECT` する（`:102-129`）。前月の行（`BASE_MONTH = ADD_MONTHS(v_month, -1)`）と前年同月の行（`ADD_MONTHS(v_month, -12)`）を、同じ `ITEM_CD` で `RPT_MGMT_MONTHLY` から外部結合して読む（`:123-128`）。並び順の指定は無い。項目は `40-dataflow.md` の 2.1。
  11. 登録した行数を `v_out_cnt` に入れる（`SQL%ROWCOUNT`、`:130`）。
  12. 当月値が欠けていれば警告を残す。`v_loan_bal`、`v_deposit_bal`、`v_disc_ratio` のどれかが NULL なら、`PKG_CTL_COMMON.LOG_ERROR`（エラーログ（表とログファイルの両方に書く））を重要度 `'W'`、コード `'RPT0801'` で呼ぶ（`:134-138`）。処理は止めない。渡す値は `40-dataflow.md` の 2.2。
  13. 確定する（`COMMIT`、`:142`）。
  14. 実行の終了を記録する。`PKG_CTL_COMMON.END_RUN`（正常終了）に `v_run_id`、`v_item_cnt`、`v_out_cnt` を渡す（`:143`）。

- **業務の規則**:

  表 1 延滞率の判定（`:73-77`）

  | `v_loan_cnt`（貸出件数の合計） | `v_delinq_rate` |
  |---|---|
  | NULL（貸出ポートフォリオ月次に対象月の行が無い）または 0 | NULL |
  | それ以外 | 計算 1 の値 |

  計算 1 延滞率（`:76`）。見出しのコメントは「%、件数ベース、小数点以下 4 桁」（`:15`）。
  1. `v_delinq_cnt` が NULL なら 0 にする（`NVL`）。延滞集計月次に対象月の行が無いときも 0 として計算が進む。
  2. 1 の値を `v_loan_cnt` で割る。
  3. 2 の値に 100 を掛ける。
  4. 3 の値を小数点以下 4 桁で四捨五入する（`ROUND(..., 4)`）。途中の丸めは無い。

  計算 2 開示債権比率（`:87-88`）。コメントは「（破産更生等＋危険＋三月以上延滞＋貸出条件緩和）÷ 合計 × 100」「合計行（法人個人区分 '0'）を使う」（`:85-86`）。見出しは「%、小数点以下 4 桁」（`:17`）。
  1. `BANKRUPT_ETC_AMT`（破産更生債権及びこれらに準ずる債権（円））、`DOUBTFUL_AMT`（危険債権（円））、`DELINQ_3M_AMT`（三月以上延滞債権（円））、`RESTRUCT_AMT`（貸出条件緩和債権（円））を足す。4 列とも `NOT NULL`（`ddl/06_rpt.sql:89-92`）なので NULL は混ざらない。
  2. `TOTAL_AMT`（合計（円））が 0 なら NULL にする（`NULLIF`）。
  3. 1 の値を 2 の値で割る（2 が NULL なら結果は NULL）。
  4. 3 の値に 100 を掛ける。
  5. 4 の値を小数点以下 4 桁で四捨五入する（`ROUND(..., 4)`）。
  6. 行ごとの 5 の値の `MAX` を取る（当たる行は 0 か 1 行。手順 8）。

  `NORMAL_AMT`（正常債権（円））は計算に使わない。分母は `TOTAL_AMT` の値そのもので、4 つの合計と正常債権の和との関係はこのプロシージャでは確かめない【事実】。

  表 2 当月値の選び方（`:109-115`）

  | `MST_REPORT_ITEM.ITEM_CD` | `CURR_VALUE` に入る値 |
  |---|---|
  | `'LOAN_BAL_TOTAL'` | `v_loan_bal`（手順 4） |
  | `'NEW_LOAN_AMT'` | `v_new_loan`（手順 4） |
  | `'DELINQ_RATE'` | `v_delinq_rate`（手順 6） |
  | `'DEPOSIT_BAL_TOTAL'` | `v_deposit_bal`（手順 7） |
  | `'DISCLOSURE_RATIO'` | `v_disc_ratio`（手順 8） |
  | 上のどれでもない | NULL（`CASE` に `ELSE` が無い） |

  表 3 警告の判定（`:134`）

  | 条件 | 動き |
  |---|---|
  | `v_loan_bal IS NULL` または `v_deposit_bal IS NULL` または `v_disc_ratio IS NULL` | `LOG_ERROR` で警告 `RPT0801` を残す。処理は続け、正常に終わる |
  | 上に当たらない（`v_new_loan` と `v_delinq_rate` だけが NULL の場合を含む） | 何もしない |

  `v_new_loan` は `v_loan_bal` と同じ `SELECT` で同じ表の `NOT NULL` の列（`ddl/05_mrt.sql:74,76`）を合計するので、NULL になるのは `v_loan_bal` が NULL のときと同じ【事実】。`v_delinq_rate` は、延滞集計月次が無くても手順 6 の 1 で 0 として計算されるので、延滞集計月次が無いことはこの判定では拾えない【事実】（5. の #3）。

  単位: 貸出残高合計・新規実行額・預金残高合計は円のまま、延滞率と開示債権比率は % の値（100 を掛けた後）で、同じ `CURR_VALUE` の列に入る。単位を切り替える処理は無い【事実】。マスタの初期値では単位区分が `'1'`（円）と `'5'`（%）になっている（`plsql/00_param.sql:143-147`。本番の値は【不明】）。

- **トランザクション**: 確定は `:142` の 1 か所だけ。手順 9 の `DELETE` と手順 10 の `INSERT` は同じトランザクションで、`:142` で一緒に確定する。`START_RUN`・`LOG_ERROR`・`END_RUN`・`FAIL_RUN` は自律トランザクションで、呼ばれた時点でそれぞれ確定する（`plsql/pkg_ctl_common.sql:120,151,173,205`）。手順 12 の警告は、`:142` より前に確定するので、後でエラーになっても残る【事実】。途中で止まったとき、`:142` より前なら月報の行は `ROLLBACK`（`:146`）で戻り、前の内容のまま残る。`:142` の後（`END_RUN` の中）で止まることは、`END_RUN` が例外を外へ出さない（`plsql/pkg_ctl_common.sql:160-163`）ので無い【事実】。
- **エラーのときの動き**: ブロックは 1 段だけ。

  | ブロック | 受けるエラー | その後 |
  |---|---|---|
  | 本体（`:42-143`）の例外部（`:144-148`） | `WHEN OTHERS`（すべて） | `ROLLBACK`（`:146`）→ `PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM)`（`:147`）→ `RAISE` で同じ例外を呼び出し元へ出し直す（`:148`）。呼び出し元の SQL*Plus は `WHENEVER SQLERROR EXIT 8 ROLLBACK` で 8 を返し（`shell/run_plsql.sh:65`、`product-behavior.md` の「SQL*Plus」）、`run_plsql.sh` は 8 で終わる（接続のエラーの文字がログにあれば 12。`shell/run_plsql.sh:84-91`） |

  起こり得るエラー:
  - `GET_PROC_DATE`・`GET_PROC_MONTH` の `-20001`（`CTL_PROC_DATE` の行が無い。`plsql/pkg_ctl_common.sql:76-77,92-93`）。
  - 手順 10 の主キー違反（`PK_RPT_MGMT_MONTHLY (BASE_MONTH, ITEM_CD)`、`ddl/06_rpt.sql:228`）。`MST_REPORT_ITEM` の主キーは `(REPORT_ID, ITEM_NO)`（`ddl/01_mst.sql:165`）で、`ITEM_CD` は一意ではないので、`MGMT01` に同じ `ITEM_CD` が 2 行あると起きる【事実】（5. の #7）。
  - 手順 10 の `NOT NULL` 違反。`INS_RUN_ID` は `NOT NULL`（`ddl/06_rpt.sql:226`）で、`START_RUN` が失敗して NULL を返すと、`MGMT01` の項目が 1 行でもあれば登録で ORA-01400 になる【事実】（5. の #1）。
  - 列の桁あふれ。`CURR_VALUE` は `NUMBER(18,4)`（整数部 14 桁。`ddl/06_rpt.sql:221`）。合計が 14 桁を超えると登録でエラーになる（「確認した点」の計算）。
  - `RAISE_APPLICATION_ERROR` をこのプロシージャ自身は呼ばない。例外部の無い `SELECT INTO` は 4 つ（`:51-54`、`:59-64`、`:67-70`、`:80-83`）と `:87-92` の計 5 つあるが、どれも集計関数だけの問い合わせなので必ず 1 行を返し、`NO_DATA_FOUND`・`TOO_MANY_ROWS` は起きない【事実】。

- **再実行**: 同じ対象月で流し直すと、手順 9 で対象月の行を消してから手順 10 で作り直すので、行が重なることは無い（見出し `:18`「何度流してもよい」）。当月値は、その時点の月次の集計表の内容で求め直される。前月値・前年同月値は、流し直した時点で `RPT_MGMT_MONTHLY` に入っている前月・前年同月の行の `CURR_VALUE` になる。逆に、前月の行を後から流し直しても、すでに作った当月の行の `PREV_VALUE` は変わらない（翌月の行の `PREV_VALUE` も同じ）【事実】（5. の #4）。`CTL_JOB_RUN` には実行ごとに新しい行が足される（`plsql/pkg_ctl_common.sql:126-132`）。

## 4. 確認した点

| 項目 | 結果 |
|---|---|
| トランザクション | `COMMIT` は `:142` の 1 か所、`ROLLBACK` は例外部の `:146`。`SAVEPOINT` 無し。ループ無し。このプロシージャ自身に `PRAGMA AUTONOMOUS_TRANSACTION` は無い。呼ぶ `PKG_CTL_COMMON` の 4 つ（`START_RUN`・`END_RUN`・`FAIL_RUN`・`LOG_ERROR`）は自律トランザクション（`plsql/pkg_ctl_common.sql:120,151,173,205`）。確定を呼び出し元に任せてはいない。正常のときはシェルの `EXIT 0`（`shell/run_plsql.sh:73`）の前に `:142` で確定済み |
| 例外 | `WHEN OTHERS` で `ROLLBACK` → `FAIL_RUN` → `RAISE`（`:144-148`）。握りつぶしは無い。入れ子のブロック無し。明示カーソル無し。`RAISE_APPLICATION_ERROR` は呼ばない（呼び先の `GET_PROC_DATE`・`GET_PROC_MONTH` に `-20001`）。例外部の無い `SELECT INTO` は 5 つで、どれも集計関数だけなので `NO_DATA_FOUND`・`TOO_MANY_ROWS` は起きない。`START_RUN` の失敗は例外にならず NULL が返り、`:120` の登録で ORA-01400 になる（5. の #1）。`FAIL_RUN` に NULL の実行 ID が渡ると、`CTL_JOB_RUN` の更新は 0 行になり（`plsql/pkg_ctl_common.sql:176-180`）、`LOG_ERROR` は `g_run_id`（`START_RUN` が NULL にしたまま。`plsql/pkg_ctl_common.sql:124`）を使うので `RUN_ID` が NULL のエラーログが残る |
| 状態 | パッケージ変数無し（単独のプロシージャ）。呼び先の `PKG_CTL_COMMON` のパッケージ変数 `g_run_id`・`g_program_id` を `START_RUN` が設定し、`LOG_ERROR` が読む（`plsql/pkg_ctl_common.sql:61-62,123-124,134,214,216`） |
| 再帰 | 無し |
| 動的 SQL | 無し（`EXECUTE IMMEDIATE`・`DBMS_SQL`・`OPEN ... FOR` は無い） |
| 暗黙の動作 | 日付と文字の暗黙の変換は無い（`:137` は `TO_CHAR(v_month, 'YYYYMM')` と書式を明示）。数値の暗黙の変換も無い。NULL の扱い: 合計は行が無いと NULL（手順 4・5・7）。延滞件数だけ `NVL(..., 0)`（`:76`）、ほかは NULL のまま `CURR_VALUE` に入る。外部結合で前月・前年同月の行が無ければ NULL（`:123-128`）。`SYSDATE` は使わず、日付は `CTL_PROC_DATE` から取る。`UPD_TS` だけ `SYSTIMESTAMP`（`:121`）。動いた時刻で結果が変わるのは、実行のときの `CTL_PROC_DATE` の値（5. の #6） |
| 計算 | 丸めは `ROUND(..., 4)` の 2 か所（`:76`、`:87-88`）。どちらも 100 を掛けた後に丸める。別々に丸めた値を足す所は無い。0 での割り算は、延滞率は `IF`（`:73`）、開示債権比率は `NULLIF`（`:88`）で避けている。桁: `CURR_VALUE`・`PREV_VALUE`・`YOY_VALUE` は `NUMBER(18,4)`（`ddl/06_rpt.sql:221-223`）で、整数部は 14 桁まで。元の列は `PRINCIPAL_BAL`・`NEW_LOAN_AMT`・`DEPOSIT_BAL` が `NUMBER(15)`（`ddl/05_mrt.sql:74,76,211`）で、合計が 14 桁（99,999,999,999,999 円）を超えると登録でエラーになる。率は 4 桁で丸めた後なので小数部はあふれない |
| 問い合わせの書き方 | 階層の問い合わせ無し。`WITH` 句無し。`UNION` 無し。外部結合 2 つ（`:123-128`）。結合先の `RPT_MGMT_MONTHLY` は主キーが `(BASE_MONTH, ITEM_CD)` なので、1 項目に前月・前年同月の行はそれぞれ多くて 1 行で、行は増えない。`MST_REPORT_ITEM` の `ITEM_CD` が一意でない場合は 5. の #7。動かない処理（定数だけで成り立たない条件、コメントにされた文）は無い。`INSERT` の列 10 個と `SELECT` の値 10 個（`:103-105` と `:106-121`）を 1 つずつ対にして照らし、順は合っている（`40-dataflow.md` の 2.1）。読む集計表の作り方を入力のソースで確かめた: `MRT_DELINQ_SUMMARY_M.LOAN_CNT` は延滞区分 `'0'` 以外の月末の貸出の数（`plsql/prc_mrt_delinq_summary_m.sql:62-73,97`）、`MRT_LOAN_PORTFOLIO_M` は店・商品・法人個人区分ごとで合計行は無い（`plsql/prc_mrt_loan_portfolio_m.sql:65,77-80`）、`RPT_RISK_LOAN_M` の `CORP_INDIV_KBN='0'` は `ROLLUP` の合計行（`plsql/pkg_rpt_risk_loan.sql:126,146`）。どちらも同じ月の `DWH_LOAN_MONTH_END` から作るので、手順 4・5 の合計で二重に数える所は無い |
| 性能と排他 | `BULK COLLECT`・`FORALL` 無し、ループ無し。`FOR UPDATE`・`LOCK TABLE` 無し。読む表はどれも月の行だけを条件で読む。`RPT_MGMT_MONTHLY` は消す処理（パーティションや保存期間）が入力に無く、月 5 行ずつ増える【推測】（初期値の `CTL_PARAM` の削除対象に無い。`plsql/00_param.sql:27-32`） |
| 権限と外とのやり取り | `AUTHID` の指定無し（`:24-27`）。省いたときの扱いは参考資料に無いので「指定なし」とする。DB リンク、`UTL_FILE`、`UTL_HTTP`、`DBMS_SCHEDULER`、メールはこのプロシージャには無い。`LOG_ERROR` が `UTL_FILE` で `DIR_CDWH_LOG`（`/cdwh/log`。`ddl/00_directory.sql:12`）の `cdwh_<処理日>.log` に追記する（`'a'`。`plsql/pkg_ctl_common.sql:234-241`）。実行権限は `CDWH_BATCH` に付与（`plsql/99_grant_exec.sql:58`）。`RPT_MGMT_MONTHLY` の `SELECT` は `ROLE_CDWH_REPORT`（帳票）に付与（`ddl/08_grant.sql:37`）。トリガー、シノニム、ビュー、一時テーブルで関係するものは DDL に無い（`RPT_MGMT_MONTHLY` を読むビューは `ddl/07_view.sql` に無い） |
| 起動シェル | `run_plsql.sh` が `batch.env` を読み（`shell/run_plsql.sh:21`）、`sqlplus -s -L` で接続して `WHENEVER OSERROR EXIT 8`・`WHENEVER SQLERROR EXIT 8 ROLLBACK`・`BEGIN PRC_RPT_MGMT_MONTHLY('M05_010'); END;`・`EXIT 0` を流す（`shell/run_plsql.sh:63-74`）。終了コードは 0 / 8 / 12（`shell/run_plsql.sh:78-91`）。接続文字列が平文で書かれている（変数 `CONNECT_STR`、`shell/run_plsql.sh:24`。値は写さない）。SQL*Plus の出力は `/cdwh/log/PRC_RPT_MGMT_MONTHLY_<日時>.log` に上書きで書く（`shell/run_plsql.sh:59,63`、`shell/batch.env:40`） |
| ジョブ（JP1） | `M05_010`（`jobnet/CDWH_MONTH_RPT.txt:251-262`）。`jd=cod; wth=0; tho=4;` で、0 が正常、1〜4 が警告、5 以上が異常（`jp1-unit-definition.md` の「終了コードの判定」）。シェルが返すのは 0・8・12 だけなので、警告で終わることは無い。異常で終わると後続の `M05_020`（書き出し）・`M05_030`（送信）は動かない（`jp1-unit-definition.md` の「終わり方と、後続・リカバリー・リトライ」）。`R_JN_M05_RPT_MGMT`（異常通知、`ty=rj`）の種類と動く条件は【不明】（`jobnet/CDWH_MONTH_RPT.txt:19,307-313`）。`etm=120`（`jobnet/CDWH_MONTH_RPT.txt:258`）は参考資料に無く【不明】。自動リトライ（`abr=`）・保留（`ha=`）の指定は無い |

## 5. 人の判断が要る所

| # | 種類 | 内容 | 根拠 | 確かめる相手・資料 |
|---:|---|---|---|---|
| 1 | 不具合の可能性 | `START_RUN` が失敗すると、例外を出さずに NULL を返し、`v_run_id` が NULL のまま進む。対象月の行を消した後の登録で、`INS_RUN_ID`（`NOT NULL`）に NULL を入れて ORA-01400 になり、例外部で取り消して異常終了する。ジョブのログに残るのは ORA-01400 で、もとの `START_RUN` の失敗は `DBMS_OUTPUT` にだけ出る。`CTL_JOB_RUN` にはこの実行の行が無く、`FAIL_RUN` の更新は 0 行になる。月報の行は前の内容のまま残る | `plsql/prc_rpt_mgmt_monthly.sql:46,120,144-148`、`plsql/pkg_ctl_common.sql:136-140,176-180`、`ddl/06_rpt.sql:226` | 開発の担当（実行管理の記録が取れないときに止める作りでよいか） |
| 2 | 業務の意図 | 当月値が欠けたときの警告 `RPT0801` は、エラーログ（表とログファイル）に重要度 `'W'` で残すだけで、プロシージャは確定して正常に終わり、シェルは 0 を返す。ジョブは正常で、後続の `M05_020`（書き出し）と `M05_030`（送信）がそのまま動き、当月値が空の行を含む経営会議月報のファイルが送られる | `plsql/prc_rpt_mgmt_monthly.sql:134-138,142-143`、`shell/run_plsql.sh:78-80`、`jobnet/CDWH_MONTH_RPT.txt:249-250` | 経営管理の担当・運用担当（欠けたまま送ってよいか、誰が警告を見るか） |
| 3 | 業務の意図 | 延滞件数は `NVL(..., 0)` で、延滞集計月次に対象月の行が 1 行も無いと 0 件として延滞率が計算される（延滞が 1 件も無い月と、延滞集計月次が作られていない月を区別できない）。延滞率と新規実行額は警告の判定にも入っていないので、延滞集計月次が無いまま流れると、延滞率 0 が警告無しで載る | `plsql/prc_rpt_mgmt_monthly.sql:67-70,76,134` | 経営管理の担当（延滞集計月次が無いときにも 0% で出してよいか） |
| 4 | 業務の意図 | 前月値・前年同月値は、計算し直さず、`RPT_MGMT_MONTHLY` に登録済みの前月・前年同月の当月値を写す。前月の行が無ければ NULL になる。前月を後から流し直しても、作り済みの当月の行の前月値は古いまま残る（流し直した月の当月値と、翌月の行の前月値が食い違う）。見出しは「何度流してもよい」としている | `plsql/prc_rpt_mgmt_monthly.sql:18,100,116-117,123-128` | 経営管理の担当（前月を直したとき、翌月以降も流し直す運用か） |
| 5 | 業務の意図 | 当月値を決める `CASE` は 5 つの項目コードだけを持ち、`ELSE` が無い。報告項目マスタの `MGMT01` に別の項目コードを足すと、その行は登録されるが当月値は NULL で、警告も出ない。項目を増やすにはプロシージャを直す必要がある | `plsql/prc_rpt_mgmt_monthly.sql:109-115,122,129,134` | 経営管理の担当・マスタの管理者 |
| 6 | 不明 | 対象月と処理日は、実行のときの `CTL_PROC_DATE` から取る。`M05_010` は `JN_M04_RPT_REG`（21:00 開始）の後に動き、同じ夜に `CDWH_DAILY`（19:30 開始）が処理日を進める【推測】ので、`INS_PROC_DATE`・`UPD_PROC_DATE` に入るのが、進める前と後のどちらの処理日になるかは実行の時刻による。対象月 `PROC_MONTH` は月末営業日にだけ進むので（`plsql/prc_set_proc_date.sql:84-86`）、第 3 運用日【不明】に流れる限り前月のままと考えられる【推測】 | `plsql/prc_rpt_mgmt_monthly.sql:47-48,118-119`、`jobnet/CDWH_MONTH_RPT.txt:11-13,16,126`、`jobnet/CDWH_DAILY.txt:27-28` | JP1 の運用担当（実行の履歴、カレンダー） |
| 7 | 不明 | 報告項目マスタの本番の値は入力に無い（初期値の SQL では `MGMT01` に 5 項目、項目コードは重ならない）。マスタの主キーは `(REPORT_ID, ITEM_NO)` で `ITEM_CD` は一意ではなく、同じ項目コードが 2 行あると登録で主キー違反になり異常終了する。0 行なら月報は 0 行になり、警告の判定にはかからない | `plsql/prc_rpt_mgmt_monthly.sql:51-54,102-129`、`plsql/00_param.sql:141-153`、`ddl/01_mst.sql:160,165`、`ddl/06_rpt.sql:228` | マスタの管理者・運用担当（本番の `MST_REPORT_ITEM` の中身） |
| 8 | 不明 | `M05_010` の `etm=120` と、異常のときに動くと考えられる `R_JN_M05_RPT_MGMT`（`ty=rj`）の動きは、参考資料に無い | `jobnet/CDWH_MONTH_RPT.txt:19,258,307-313` | JP1 の運用担当 |

種類別の件数: 業務の意図 4、不明 3、不具合の可能性 1、計 8。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 新規作成 |
