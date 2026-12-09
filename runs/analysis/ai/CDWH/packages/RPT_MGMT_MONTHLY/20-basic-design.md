# RPT_MGMT_MONTHLY 基本設計書

> 対象: `PRC_RPT_MGMT_MONTHLY`（`plsql/prc_rpt_mgmt_monthly.sql`、単独のプロシージャ）。
> もとにした文書: `30-detail-design.md`、`40-dataflow.md`、`01-inventory.md`。詳しい根拠は各文書にある。
> 表記: 【事実】/【推測】/【不明】/【データ】。

## 1. 機能の一覧

パッケージではないので、単独のプロシージャ 1 本を 1 つの機能とする。

| 機能 ID | 機能の名前 | 何をするか（1〜2 文） | 入口のサブプログラム | 呼ぶジョブ | 詳細設計書の節 |
|---|---|---|---|---|---|
| F1 | 経営会議月報作成 | 対象月の主要指標（貸出残高合計、新規実行額、延滞率、預金残高合計、開示債権比率）の当月値を月次の集計表から求め、前月・前年同月の値と並べて `RPT_MGMT_MONTHLY`（経営会議月報）を作り直す | `PRC_RPT_MGMT_MONTHLY`（経営会議月報作成） | `M05_010`（経営会議月報） | 3.1 |

## 2. 起動のされ方

| 機能 | ジョブネット / ジョブ | いつ | 起動シェル | 渡る引数（JP1 → シェル → PL/SQL） | 先行ジョブ |
|---|---|---|---|---|---|
| F1 | `CDWH_MONTH_RPT`（月次 当局向け報告・経営月報）/ `JN_M05_RPT_MGMT`（経営月報作成・送信）/ `M05_010`（経営会議月報） | 月 1 回。ルートは `sd=1,*3`・`st=1,18:00`・`cy=1,(1,m)`。`*3` の読み方は【不明】（引き継ぎ資料による「第 3 運用日」）。`JN_M05_RPT_MGMT` は `JN_M04_RPT_REG`（21:00 開始）の後に動く | `run_plsql.sh`（ジョブから PL/SQL のプログラムを呼ぶ共通のシェル） | `env="JOB_ID=M05_010"`、`prm="PRC_RPT_MGMT_MONTHLY"` → `PRC_RPT_MGMT_MONTHLY('M05_010')` | ジョブネット `JN_M04_RPT_REG`（当局向け報告作成・送信）。ジョブネットの中では先頭 |

## 3. 機能ごとの設計

### 3.1 F1 経営会議月報作成

- **目的**: 経営会議向けの主要指標を、当月・前月・前年同月の 3 つの値を並べた形で、1 項目 1 行の表にする。
- **入力**:
  - 引数 `p_job_id`（ジョブID）: 実行管理の記録に渡すだけ。
  - `CTL_PROC_DATE`（処理日付管理）: 対象月（月次処理の対象月）と処理日。
  - `MST_REPORT_ITEM`（報告項目マスタ）: 報告 ID `MGMT01` の項目の一覧（作る行の元と、項目名）。
  - `MRT_LOAN_PORTFOLIO_M`（貸出ポートフォリオ月次）: 貸出残高合計、新規実行額、延滞率の分母（貸出件数）。
  - `MRT_DELINQ_SUMMARY_M`（延滞集計月次）: 延滞率の分子（延滞件数）。
  - `MRT_BRANCH_KPI_M`（店別KPI月次）: 預金残高合計。
  - `RPT_RISK_LOAN_M`（リスク管理債権（当局向け））の合計行: 開示債権比率。
  - `RPT_MGMT_MONTHLY`（経営会議月報）の前月・前年同月の行: 前月値・前年同月値。
- **処理の概要**:
  1. 実行の開始を実行管理に記録し、処理日と対象月を取る。
  2. 対象月の貸出残高・新規実行額・貸出件数・延滞件数・預金残高を、月次の集計表から全店合計で求める。
  3. 延滞率（延滞件数 ÷ 貸出件数 × 100）と、開示債権比率（開示債権 4 区分の合計 ÷ 合計 × 100）を、小数点以下 4 桁で四捨五入して求める。
  4. 対象月の月報の行を全部消す。
  5. 報告項目マスタの項目ごとに、当月値と、月報に登録済みの前月・前年同月の当月値を並べて登録する。
  6. 貸出残高合計・預金残高合計・開示債権比率のどれかが求められなければ、警告をエラーログに残す（処理は続ける）。
  7. 確定し、入力件数（項目の数）と出力件数（登録した行数）を実行管理に記録する。
- **出力**: `RPT_MGMT_MONTHLY` に、対象月について報告項目 1 つにつき 1 行（初期値のマスタでは 5 行）。項目は `40-dataflow.md` の 2.1。実行管理とエラーログへ渡す値は `40-dataflow.md` の 2.2。
- **主な業務の規則**:
  - 当月値は項目コードで選ぶ。決まった 5 つ以外の項目コードは当月値が空になる（`30-detail-design.md` の 3.1 の表 2）。
  - 延滞率は、貸出件数が無いか 0 なら空、延滞件数が無ければ 0 件として計算する（同 表 1・計算 1）。
  - 開示債権比率は、合計行（法人個人区分 `'0'`）だけを使い、合計が 0 なら空（同 計算 2）。
  - 前月値・前年同月値は計算し直さず、月報に登録済みの値を写す。無ければ空（同 3.1 の「再実行」）。
  - 金額は円、率は % のまま、同じ当月値の列に入る。
- **前提と後続**:
  - 前提: `CDWH_MONTH_END`（月次 月末処理）の `PRC_MRT_LOAN_PORTFOLIO_M`・`PRC_MRT_DELINQ_SUMMARY_M`・`PRC_MRT_BRANCH_KPI` が対象月の行を作り終えていること（JP1 の定義では待たない。引き継ぎ資料による「暦の順で前提を満たす」`docs/README.md:136`）。`JN_M04_RPT_REG` の `PKG_RPT_RISK_LOAN` が対象月のリスク管理債権を作り終えていること（`ar=` で待つ）。前月・前年同月の月報が作られていること。
  - 後続: `M05_020`（書き出し）の `PKG_FILE_EXPORT`（ファイル書き出し）が対象月の行を `mgmt_monthly_<対象月>.csv` に書き、`M05_030`（送信）の `send_file.sh`（ファイル送信）が送る。翌月・翌年の自分自身が前月値・前年同月値として読む。

## 4. データ

### 4.1 機能とデータの対応

| 機能 | `CTL_PROC_DATE` | `MST_REPORT_ITEM` | `MRT_LOAN_PORTFOLIO_M` | `MRT_DELINQ_SUMMARY_M` | `MRT_BRANCH_KPI_M` | `RPT_RISK_LOAN_M` | `RPT_MGMT_MONTHLY` | `CTL_JOB_RUN` | `CTL_ERROR_LOG` |
|---|---|---|---|---|---|---|---|---|---|
| F1 | R（`PKG_CTL_COMMON` 経由） | R | R | R | R | R | C・R・D | C・U（`PKG_CTL_COMMON` 経由） | C（`PKG_CTL_COMMON` 経由、警告か例外のとき） |

### 4.2 使うテーブルとファイル

| 名前 | 論理名 | 役割 | 主キー・一意制約 | DDL・レイアウト |
|---|---|---|---|---|
| `RPT_MGMT_MONTHLY` | 経営会議月報 | 出力。前月・前年同月の値の入力にもなる | `PK_RPT_MGMT_MONTHLY (BASE_MONTH, ITEM_CD)` | `ddl/06_rpt.sql:217-240` |
| `MST_REPORT_ITEM` | 報告項目マスタ | 作る項目の一覧 | `PK_MST_REPORT_ITEM (REPORT_ID, ITEM_NO)`（`ITEM_CD` は一意でない） | `ddl/01_mst.sql:157-174` |
| `MRT_LOAN_PORTFOLIO_M` | 貸出ポートフォリオ月次 | 貸出残高・新規実行額・貸出件数 | `PK_MRT_LOAN_PORTFOLIO_M (BASE_MONTH, BRANCH_CD, PRODUCT_CD, CORP_INDIV_KBN)` | `ddl/05_mrt.sql:68-95` |
| `MRT_DELINQ_SUMMARY_M` | 延滞集計月次 | 延滞件数 | `PK_MRT_DELINQ_SUMMARY_M (BASE_MONTH, BRANCH_CD, PRODUCT_CD, DELINQ_CLASS)` | `ddl/05_mrt.sql:39-66` |
| `MRT_BRANCH_KPI_M` | 店別KPI月次 | 預金残高 | `PK_MRT_BRANCH_KPI_M (BASE_MONTH, BRANCH_CD)` | `ddl/05_mrt.sql:203-230` |
| `RPT_RISK_LOAN_M` | リスク管理債権（当局向け） | 開示債権比率 | `PK_RPT_RISK_LOAN_M (BASE_MONTH, CORP_INDIV_KBN)` | `ddl/06_rpt.sql:86-113` |
| `CTL_PROC_DATE` | 処理日付管理 | 処理日・対象月 | `PK_CTL_PROC_DATE (SYSTEM_ID)` | `ddl/02_ctl.sql:7-25` |
| `CTL_JOB_RUN` | 実行管理 | 実行の記録（`PKG_CTL_COMMON` が書く） | （`PKG_CTL_COMMON` の設計書を参照） | `ddl/02_ctl.sql:27-51` |
| `CTL_ERROR_LOG` | エラーログ | 警告・エラーの記録（`PKG_CTL_COMMON` が書く） | （同） | `ddl/02_ctl.sql:95-117` |
| `cdwh_<処理日>.log`（`DIR_CDWH_LOG` = `/cdwh/log`） | — | 警告・エラーのログファイル（`PKG_CTL_COMMON.LOG_ERROR` が追記） | — | `ddl/00_directory.sql:12` |

## 5. 外とのつながり

| 相手 | 向き（呼ぶ / 受け取る / 渡す） | 何を | 根拠 |
|---|---|---|---|
| `PKG_CTL_COMMON`（実行管理共通） | 呼ぶ | `START_RUN`（実行開始）、`GET_PROC_DATE`（処理日）、`GET_PROC_MONTH`（月次の対象月）、`LOG_ERROR`（エラーログ（表とログファイルの両方に書く））、`END_RUN`（正常終了）、`FAIL_RUN`（異常終了（エラーログにも残す）） | `plsql/prc_rpt_mgmt_monthly.sql:46-48,135,143,147` |
| `PRC_MRT_LOAN_PORTFOLIO_M`、`PRC_MRT_DELINQ_SUMMARY_M`、`PRC_MRT_BRANCH_KPI`、`PKG_RPT_RISK_LOAN` | 受け取る | 対象月の月次の集計表の行 | `01-inventory.md` の 6. |
| `PKG_FILE_EXPORT`（ファイル書き出し） | 渡す | 対象月の月報の行（`mgmt_monthly_<対象月>.csv` になる） | `plsql/pkg_file_export.sql:280-284,352-356` |
| `run_plsql.sh` | 受け取る | ジョブ ID（引数） | `shell/run_plsql.sh:33,48-57` |

DB リンク、ディレクトリオブジェクトを直接使う所は無い（ログファイルは `PKG_CTL_COMMON` が書く）。

## 6. エラーの扱い

### 6.1 終了コードの伝わり方

| 機能 | PL/SQL の例外 | sqlplus の終了コード | シェルの戻り値 | JP1 の判定 | 途切れている所 |
|---|---|---|---|---|---|
| F1（正常） | 無し | 0（`EXIT 0`） | 0 | 正常 | — |
| F1（警告 `RPT0801`） | 無し（エラーログに残すだけ） | 0 | 0 | 正常 | 警告がジョブの終わり方に出ない。後続の書き出し・送信がそのまま動く（`30-detail-design.md` の 5. の #2） |
| F1（例外） | `WHEN OTHERS` で取り消し、`FAIL_RUN` の後に出し直す | 8（`WHENEVER SQLERROR EXIT 8 ROLLBACK`） | 8（接続エラーの文字がログにあれば 12） | 異常（`tho=4`）。後続の `M05_020`・`M05_030` は動かない。`R_JN_M05_RPT_MGMT`（異常通知）が動くと考えられる【推測】（`ty=rj` は【不明】） | 無し（例外は握りつぶさない） |
| F1（`START_RUN` の失敗） | `START_RUN` は例外を出さず NULL を返す。その後の登録で ORA-01400 | 8 | 8 | 異常 | もとの原因が `DBMS_OUTPUT` にしか出ず、`CTL_JOB_RUN` に行が残らない（同 #1） |

### 6.2 エラーメッセージとログ

| 出す所 | 番号・メッセージ | どんなとき | 出力先 |
|---|---|---|---|
| `plsql/prc_rpt_mgmt_monthly.sql:135-137` | 重要度 `W`、`RPT0801`「当月値が求められない項目があります（前段の月次集計・リスク管理債権を確認してください）」、対象キー `BASE_MONTH=<YYYYMM>` | 貸出残高合計・預金残高合計・開示債権比率のどれかが NULL | `CTL_ERROR_LOG`、`/cdwh/log/cdwh_<処理日>.log`（`PKG_CTL_COMMON.LOG_ERROR`） |
| `plsql/prc_rpt_mgmt_monthly.sql:147` | `SQLERRM`（コードは先頭の `ORA-nnnnn`、無ければ `FAIL`） | 例外のとき | `CTL_JOB_RUN.MESSAGE`、`CTL_ERROR_LOG`、同じログファイル（`PKG_CTL_COMMON.FAIL_RUN`） |
| `PKG_CTL_COMMON.GET_PROC_DATE`・`GET_PROC_MONTH` | `-20001`「CTL_PROC_DATE に SYSTEM_ID=CDWH の行がありません」 | 処理日付管理の行が無い | 例外として上へ（上の行の例外の扱いになる） |
| `run_plsql.sh` | 開始・正常終了・異常終了の行 | 毎回 | `/cdwh/log/shell_<日付>.log`（`log_msg`）、SQL*Plus の出力は `/cdwh/log/PRC_RPT_MGMT_MONTHLY_<日時>.log`（`shell/run_plsql.sh:59-60,79,90`、`shell/batch.env:68-74`） |

## 7. 止まったときと再実行

| 機能 | 途中で止まったときに確定している範囲 | そのまま流し直したときに起きること |
|---|---|---|
| F1 | 確定は最後の 1 回だけなので、例外で止まったときは月報の削除・登録は取り消され、前の内容のまま残る。実行管理の開始の記録と、警告・エラーの記録は、自律トランザクションで確定済み | 対象月の行を消してから作り直すので重ならない。当月値はその時点の集計表で求め直す。前月値・前年同月値はその時点で月報に入っている値になる。前月を流し直しても、作り済みの後の月の前月値・前年同月値は変わらない（`30-detail-design.md` の 3.1 の「再実行」、5. の #4）。実行管理には実行ごとに新しい行が足される |

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 新規作成 |
