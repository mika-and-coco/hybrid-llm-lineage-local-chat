# MRT_MONTHLY 基本設計書

> もとにした文書: `30-detail-design.md`、`40-dataflow.md`、`01-inventory.md`。詳しい根拠は各文書にある。
> 表記: 【事実】/【推測】/【不明】/【データ】。
> 対象: まとまり 13「月次の集計（MRT）」。`PRC_MRT_DELINQ_SUMMARY_M`、`PRC_MRT_LOAN_PORTFOLIO_M`、`PRC_MRT_INDUSTRY_EXPOSURE`、`PRC_MRT_LARGE_EXPOSURE`、`PRC_MRT_BRANCH_KPI`（単独プロシージャ 5 本。パッケージは無い）。

## 1. 機能の一覧

パッケージの仕様部が無いので、機能 ID はジョブの番号の順（`M03_010`〜`M03_050`）に付けた。

| 機能 ID | 機能の名前 | 何をするか（1〜2 文） | 入口のサブプログラム | 呼ぶジョブ | 詳細設計書の節 |
|---|---|---|---|---|---|
| F1 | 延滞集計（月次） | 月末に延滞している貸出を店・商品・延滞区分ごとに件数と元金残高で数え、当月の延滞の発生・解消の件数と並べる | `PRC_MRT_DELINQ_SUMMARY_M` | `M03_010`（延滞集計） | 3.1、3.2 |
| F2 | 貸出ポートフォリオ集計 | 月末残高を店・商品・法人個人別に集計し、残高加重平均金利と当月新規実行額を求める | `PRC_MRT_LOAN_PORTFOLIO_M` | `M03_020`（ポートフォリオ） | 3.1、3.3 |
| F3 | 業種別与信集計 | 月末残高を報告用業種区分・法人個人別に、先数・件数・元金残高で集計する。業種の当たらない貸出は `'999'` に寄せる | `PRC_MRT_INDUSTRY_EXPOSURE` | `M03_030`（業種別与信） | 3.1、3.4 |
| F4 | 大口与信集計 | 与信グループごとに月末の貸出残高と保証会社保証額を合計し、与信額と自己資本に対する比率を求める | `PRC_MRT_LARGE_EXPOSURE` | `M03_040`（大口与信） | 3.1、3.5 |
| F5 | 店別KPI集計 | 店ごとの貸出件数・貸出残高・延滞件数・延滞率・当月新規実行額・月末営業日の預金残高を集計する | `PRC_MRT_BRANCH_KPI` | `M03_050`（店別KPI） | 3.1、3.6 |

5 本とも同じ骨組み（対象月の行を消す → 集計して入れる → 確定する）で書かれている（`30-detail-design.md` の 3.1）。

## 2. 起動のされ方

| 機能 | ジョブネット / ジョブ | いつ | 起動シェル | 渡る引数（JP1 → シェル → PL/SQL） | 先行ジョブ |
|---|---|---|---|---|---|
| F1 | `CDWH_MONTH_END`（月次 月末処理（月末判定から起動））/ `JN_M03_MRT_MONTHLY`（月次集計）/ `M03_010` | 月末営業日。日次の `D11_010`（月末判定）が月末フラグ `'1'` の日に `CDWH_MONTH_END` を実行登録する（スケジュールは定義しない。`01-inventory.md` の 2.3） | `run_plsql.sh` | `prm="PRC_MRT_DELINQ_SUMMARY_M"`、`env="JOB_ID=M03_010"` → `PRC_MRT_DELINQ_SUMMARY_M('M03_010')` | `JN_M01_MONTH_START`（月次開始（月末残高・保全））（ジョブネットの単位） |
| F2 | 同 / `M03_020` | 同 | `run_plsql.sh` | `prm="PRC_MRT_LOAN_PORTFOLIO_M"`、`JOB_ID=M03_020` → `PRC_MRT_LOAN_PORTFOLIO_M('M03_020')` | 同 |
| F3 | 同 / `M03_030` | 同 | `run_plsql.sh` | `prm="PRC_MRT_INDUSTRY_EXPOSURE"`、`JOB_ID=M03_030` → `PRC_MRT_INDUSTRY_EXPOSURE('M03_030')` | 同 |
| F4 | 同 / `M03_040` | 同 | `run_plsql.sh` | `prm="PRC_MRT_LARGE_EXPOSURE"`、`JOB_ID=M03_040` → `PRC_MRT_LARGE_EXPOSURE('M03_040')` | 同 |
| F5 | 同 / `M03_050` | 同 | `run_plsql.sh` | `prm="PRC_MRT_BRANCH_KPI"`、`JOB_ID=M03_050` → `PRC_MRT_BRANCH_KPI('M03_050')` | 同 |

- 5 ジョブの間に実行順序（`ar=`）は無く、同時に動く可能性がある【事実】（`30-detail-design.md` の 4. の「ジョブ（JP1）」）。
- 対象月は引数では渡らず、5 本とも `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））を読む。月末営業日に当月の月初日へ進む（`30-detail-design.md` の 3.1）。

## 3. 機能ごとの設計

### 3.1 F1 延滞集計（月次）

- **目的**: 月末の延滞の状況と、当月の延滞の発生・解消の件数を、店・商品・延滞区分の単位で残す。
- **入力**: `DWH_LOAN_MONTH_END`（貸出月末残高）（月末の延滞区分・元金残高）、`DWH_DELINQ_HISTORY`（延滞履歴）（延滞の開始日・解消日・最大延滞区分）、`DWH_LOAN_CONTRACT`（貸出契約）（発生・解消の店・商品）、`CTL_PROC_DATE`（処理日付管理）（対象月・処理日）。
- **処理の概要**:
  1. 対象月の行を消す。
  2. 月末に延滞している貸出を、店・商品・延滞区分ごとに数え、元金残高を合計する。
  3. 当月に延滞が始まった・解消した延滞履歴を、契約の店・商品と最大延滞区分ごとに数える。
  4. 2 と 3 を同じ店・商品・区分で突き合わせ、片方にしかない組も 1 行にして登録する。
  5. 確定し、実行の記録に件数を残す。
- **出力**: `MRT_DELINQ_SUMMARY_M`（延滞集計月次）。1 店・1 商品・1 延滞区分 1 行。項目は `40-dataflow.md` の 2.1。
- **主な業務の規則**: 件数・元金残高は月末の延滞区分の行に、新規・解消は最大延滞区分の行に数える。店・商品も、件数は月末残高の値、新規・解消は契約の最新状態の値で取る。同じ月に始まって解消した延滞は、新規と解消の両方に数える（`30-detail-design.md` の 3.2）。
- **前提と後続**: 前提は `PRC_LOAN_MONTH_END`（貸出月末残高確定）（`M01_010`）と、日次の延滞履歴・契約の更新。後続は `PRC_RPT_MGMT_MONTHLY`（経営会議月報作成）（`M05_010`）。

### 3.2 F2 貸出ポートフォリオ集計

- **目的**: 月末の貸出の構成を、店・商品・法人個人別の件数・残高・平均金利・新規実行額で残す。
- **入力**: `DWH_LOAN_MONTH_END`（元金残高・適用金利・当月新規実行フラグ）、`DWH_LOAN_CONTRACT`（契約金額）、`CTL_PROC_DATE`。
- **処理の概要**:
  1. 対象月の行を消す。
  2. 月末残高の貸出に契約を付け、店・商品・法人個人区分ごとにまとめる。
  3. 件数と元金残高を数え、残高で重みを付けた平均金利を求める。
  4. 当月新規実行フラグの立った貸出の契約金額を合計する。
  5. 登録して確定し、実行の記録に件数を残す。
- **出力**: `MRT_LOAN_PORTFOLIO_M`（貸出ポートフォリオ月次）。1 店・1 商品・1 法人個人区分 1 行。項目は `40-dataflow.md` の 2.2。
- **主な業務の規則**: 平均金利 = Σ（元金残高 × 適用金利）÷ Σ 元金残高、小数点以下 5 桁で四捨五入。元金残高の合計が 0 なら NULL。適用金利が NULL の貸出は分母にだけ入る（`30-detail-design.md` の 3.3）。
- **前提と後続**: 前提は `M01_010`。後続は `PRC_RPT_MGMT_MONTHLY`。

### 3.3 F3 業種別与信集計

- **目的**: 月末の貸出を、報告用の業種区分と法人個人区分の単位で、先数・件数・元金残高にまとめる。
- **入力**: `DWH_LOAN_MONTH_END`（業種コード・顧客番号・元金残高）、`MST_INDUSTRY`（業種コードマスタ）（業種コード → 報告用業種区分）、`CTL_PROC_DATE`。
- **処理の概要**:
  1. 対象月の行を消す。
  2. 月末残高の貸出の業種コードでマスタを引き、報告用業種区分を決める。業種コードが無い・マスタに当たらない貸出は `'999'` にする。
  3. 報告用業種区分・法人個人区分ごとに、異なる顧客の数、貸出の数、元金残高の合計を出す。
  4. 登録して確定し、実行の記録に件数を残す。
- **出力**: `MRT_INDUSTRY_EXPOSURE_M`（業種別与信月次）。1 報告用業種区分・1 法人個人区分 1 行。項目は `40-dataflow.md` の 2.3。
- **主な業務の規則**: 先数は行ごとに異なる顧客を数えるので、行を足すと全体の顧客数より多くなりうる（`30-detail-design.md` の 3.4）。
- **前提と後続**: 前提は `M01_010`。後続は `PRC_RPT_INDUSTRY_LOAN`（業種別貸出金作成（当局向け））（`M04_040`）。

### 3.4 F4 大口与信集計

- **目的**: 与信グループごとの与信額と、自己資本に対する比率を残す。
- **入力**: `DWH_LOAN_MONTH_END`（元金残高・未収利息・顧客番号）、`DWH_CREDIT_GROUP`（与信グループ（履歴））（顧客 → グループ）、`DWH_COLLATERAL_ALLOC`（保全配分（月次））（保証会社保証の充当額）、`CTL_PARAM`（パラメータ）（自己資本額）、`CTL_PROC_DATE`。
- **処理の概要**:
  1. 自己資本額をパラメータから読む。
  2. 対象月の行を消す。
  3. 貸出ごとに、保証会社保証の充当額を合計する。
  4. 月末残高の貸出を、顧客番号でグループに当て、グループごとに構成先数・貸出残高（元金残高＋未収利息）・保証額を合計する。
  5. 与信額（貸出残高 − 保証額）と、自己資本に対する比率を求めて登録する。
  6. 確定し、実行の記録に件数を残す。
- **出力**: `MRT_LARGE_EXPOSURE_M`（大口与信月次）。1 グループ 1 行。項目は `40-dataflow.md` の 2.4。
- **主な業務の規則**: 比率 = 与信額 ÷ 自己資本額 × 100、小数点以下 4 桁で四捨五入。グループは顧客番号だけで当て、有効期間を見ない（履歴が重なると重ねて足す）。しきい値で絞らない。グループに属さない顧客は入らない（`30-detail-design.md` の 3.5、5. の #1、#7）。
- **前提と後続**: 前提は `M01_010`、`PRC_COLLATERAL_ALLOC`（保全配分）（`M01_020`）、日次の与信グループの更新。後続は `PRC_RPT_LARGE_EXPOSURE`（大口信用供与等作成（当局向け））（`M04_030`）。

### 3.5 F5 店別KPI集計

- **目的**: 店ごとの貸出・延滞・新規実行・預金の指標を 1 行に残す。
- **入力**: `DWH_LOAN_MONTH_END`（件数・元金残高・延滞区分）、`DWH_LOAN_CONTRACT`（契約日・契約金額）、`DWH_DEPOSIT_BALANCE`（預金残高日次）（月末営業日の残高）、`CTL_PROC_DATE`。
- **処理の概要**:
  1. 対象月の行を消す。
  2. 対象月の預金残高があるいちばん遅い日を、月末営業日とする。
  3. 店ごとに、月末残高の件数・元金残高・延滞件数を数える。
  4. 店ごとに、契約日が対象月の契約の契約金額を合計する。
  5. 店ごとに、月末営業日の預金残高を合計する。
  6. 3〜5 を店番で突き合わせ、どれかがある店を 1 行にし、延滞率を求めて登録する。確定し、実行の記録に件数を残す。
- **出力**: `MRT_BRANCH_KPI_M`（店別KPI月次）。1 店 1 行。項目は `40-dataflow.md` の 2.5。
- **主な業務の規則**: 延滞率 = 延滞件数 ÷ 貸出件数 × 100、小数点以下 4 桁で四捨五入、貸出件数 0 なら 0。当月新規実行額は契約日で選び、F2 の決め方（当月新規実行フラグ）と違う。対象月の預金残高が無ければ全店 0（`30-detail-design.md` の 3.6、5. の #6、#8）。
- **前提と後続**: 前提は `M01_010`、日次の契約・預金残高の更新。後続は `PRC_RPT_MGMT_MONTHLY`。

## 4. データ

### 4.1 機能とデータの対応

| 機能 | `MRT_DELINQ_SUMMARY_M` | `MRT_LOAN_PORTFOLIO_M` | `MRT_INDUSTRY_EXPOSURE_M` | `MRT_LARGE_EXPOSURE_M` | `MRT_BRANCH_KPI_M` | `DWH_LOAN_MONTH_END` | `DWH_DELINQ_HISTORY` | `DWH_LOAN_CONTRACT` | `MST_INDUSTRY` | `DWH_COLLATERAL_ALLOC` | `DWH_CREDIT_GROUP` | `DWH_DEPOSIT_BALANCE` | `CTL_PARAM` | `CTL_PROC_DATE` | `CTL_JOB_RUN` | `CTL_ERROR_LOG` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | C D | | | | | R | R | R | | | | | | R | C U | C |
| F2 | | C D | | | | R | | R | | | | | | R | C U | C |
| F3 | | | C D | | | R | | | R | | | | | R | C U | C |
| F4 | | | | C D | | R | | | | R | R | | R | R | C U | C |
| F5 | | | | | C D | R | | R | | | | R | | R | C U | C |

`CTL_PROC_DATE`・`CTL_PARAM` の読み取りと、`CTL_JOB_RUN`・`CTL_ERROR_LOG` の書き込みは、`PKG_CTL_COMMON`（実行管理共通）を通して行う。`CTL_ERROR_LOG` は異常のときだけ。ほかにログファイル `/cdwh/log/cdwh_<処理日>.log` に異常のとき追記する（`40-dataflow.md` の 2.8）。

### 4.2 使うテーブルとファイル

| 名前 | 論理名 | 役割 | 主キー・一意制約 | DDL・レイアウト |
|---|---|---|---|---|
| `MRT_DELINQ_SUMMARY_M` | 延滞集計月次 | F1 の出力 | `BASE_MONTH, BRANCH_CD, PRODUCT_CD, DELINQ_CLASS` | `ddl/05_mrt.sql:39-66` |
| `MRT_LOAN_PORTFOLIO_M` | 貸出ポートフォリオ月次 | F2 の出力 | `BASE_MONTH, BRANCH_CD, PRODUCT_CD, CORP_INDIV_KBN` | `ddl/05_mrt.sql:68-95` |
| `MRT_INDUSTRY_EXPOSURE_M` | 業種別与信月次 | F3 の出力 | `BASE_MONTH, REPORT_INDUSTRY_CD, CORP_INDIV_KBN` | `ddl/05_mrt.sql:151-174` |
| `MRT_LARGE_EXPOSURE_M` | 大口与信月次 | F4 の出力 | `BASE_MONTH, GROUP_CD` | `ddl/05_mrt.sql:176-201` |
| `MRT_BRANCH_KPI_M` | 店別KPI月次 | F5 の出力 | `BASE_MONTH, BRANCH_CD` | `ddl/05_mrt.sql:203-230` |
| `DWH_LOAN_MONTH_END` | 貸出月末残高 | 5 機能の主な入力（月のパーティション） | `BASE_MONTH, LOAN_NO` | `ddl/04_dwh.sql:501-543` |
| `DWH_DELINQ_HISTORY` | 延滞履歴 | F1 の入力 | `LOAN_NO, DELINQ_START_DATE` | `ddl/04_dwh.sql:316-339` |
| `DWH_LOAN_CONTRACT` | 貸出契約 | F1・F2・F5 の入力（最新状態） | `LOAN_NO` | `ddl/04_dwh.sql:114-155` |
| `MST_INDUSTRY` | 業種コードマスタ | F3 の入力 | `INDUSTRY_CD` | `ddl/01_mst.sql:52-69` |
| `DWH_COLLATERAL_ALLOC` | 保全配分（月次） | F4 の入力（月のパーティション） | `BASE_MONTH, LOAN_NO, ALLOC_KBN, SOURCE_NO` | `ddl/04_dwh.sql:545-570` |
| `DWH_CREDIT_GROUP` | 与信グループ（履歴） | F4 の入力（有効期間つきの履歴） | `GROUP_CD, CUST_NO, EFF_FROM` | `ddl/04_dwh.sql:88-112` |
| `DWH_DEPOSIT_BALANCE` | 預金残高日次 | F5 の入力（日のパーティション、60 日保存） | `BASE_DATE, ACC_NO` | `ddl/04_dwh.sql:406-434` |
| `CTL_PARAM` | パラメータ | F4 の自己資本額 | `PARAM_GROUP, PARAM_KEY` | `ddl/02_ctl.sql:119-132` |
| `CTL_PROC_DATE` | 処理日付管理 | 対象月・処理日 | `SYSTEM_ID` | `ddl/02_ctl.sql:8-25` |
| `CTL_JOB_RUN` | 実行管理 | 実行の記録 | `RUN_ID` | `ddl/02_ctl.sql:27-51` |
| `CTL_ERROR_LOG` | エラーログ | 異常の記録 | `LOG_ID` | `ddl/02_ctl.sql:95-117` |
| `/cdwh/log/cdwh_<処理日>.log` | 【不明】（ログファイル） | 異常の記録（追記） | — | レイアウトの資料は無い。`40-dataflow.md` の 2.8 |

## 5. 外とのつながり

| 相手 | 向き（呼ぶ / 受け取る / 渡す） | 何を | 根拠 |
|---|---|---|---|
| `PKG_CTL_COMMON`（実行管理共通） | 呼ぶ | 処理日・対象月・自己資本額の取得、実行の開始・正常・異常の記録 | `30-detail-design.md` の 3.1、3.5 |
| `run_plsql.sh`（ジョブから PL/SQL のプログラムを呼ぶ共通のシェル） | 受け取る | ジョブ ID（引数）。終了コードを JP1 に返す | `30-detail-design.md` の 3.1 |
| `PRC_LOAN_MONTH_END`、`PRC_COLLATERAL_ALLOC`、`PRC_DELINQ_HISTORY`、`PKG_DWH_LOAN_CONTRACT`、`PRC_DWH_CREDIT_GROUP`、`PRC_DWH_DEPOSIT_BALANCE` | 受け取る（表を読む） | 月末残高、保全配分、延滞履歴、契約、与信グループ、預金残高 | `40-dataflow.md` の 1.1 |
| `MST_INDUSTRY` を作る処理 | 受け取る | 業種コードマスタ | 渡されていない |
| `PRC_RPT_MGMT_MONTHLY`、`PRC_RPT_INDUSTRY_LOAN`、`PRC_RPT_LARGE_EXPOSURE` | 渡す（表を読まれる） | 5 つの集計表 | `40-dataflow.md` の 1.2 |
| 分析ロール `ROLE_CDWH_ANALYST` | 渡す（参照の権限） | 5 つの集計表 | `ddl/08_grant.sql:19-20,22-24` |

DB リンク、ディレクトリオブジェクトへの直接の読み書き、ファイルの送受信は無い（ログファイルは `PKG_CTL_COMMON` が書く）【事実】。

## 6. エラーの扱い

### 6.1 終了コードの伝わり方

| 機能 | PL/SQL の例外 | sqlplus の終了コード | シェルの戻り値 | JP1 の判定 | 途切れている所 |
|---|---|---|---|---|---|
| F1〜F5 | 本体の `WHEN OTHERS` で受け、取り消し → 異常の記録 → 上げ直し | `WHENEVER SQLERROR EXIT 8 ROLLBACK` で 8 | 8（ログに接続エラーの文字があれば 12） | `wth=0; tho=4;` で 8・12 は異常 | 無し。ただし実行の記録（`START_RUN`・`END_RUN`・`FAIL_RUN`）の失敗は伝わらない（`30-detail-design.md` の 3.1） |
| F1〜F5 | 例外なし | `EXIT 0` で 0 | 0 | 正常 | — |

起き得る主なエラー: 処理日付管理の行が無い（-20001、5 機能）、自己資本額のパラメータが無い・数にできない・NULL・0（F4）、`START_RUN` の失敗で登録実行 ID が NULL（5 機能、登録する行があるとき）、比率の桁あふれ（F4、比率 1000% 以上）（`30-detail-design.md` の 3.1、3.5）。

### 6.2 エラーメッセージとログ

| 出す所 | 番号・メッセージ | どんなとき | 出力先 |
|---|---|---|---|
| `FAIL_RUN` | `SQLERRM`（先頭 1000 文字） | 本体で例外が起きたとき | `CTL_JOB_RUN.MESSAGE`（状態 `'E'`） |
| `FAIL_RUN` → `LOG_ERROR` | エラーコード（`ORA-nnnnn` か `FAIL`）と `SQLERRM` | 同上 | `CTL_ERROR_LOG`、`/cdwh/log/cdwh_<処理日>.log`（追記） |
| `PKG_CTL_COMMON` の各サブプログラム | `START_RUN 失敗: ...` など | 実行の記録自体が失敗したとき | `DBMS_OUTPUT` → `/cdwh/log/<プログラムID>_<日時>.log` |
| `run_plsql.sh` | `異常終了 <プログラムID> RC=... ORA-...`、`DB に接続できません ...` | `sqlplus` が 0 以外で終わったとき | 標準出力（JP1）と `/cdwh/log/shell_<日付>.log` |

## 7. 止まったときと再実行

| 機能 | 途中で止まったときに確定している範囲 | そのまま流し直したときに起きること |
|---|---|---|
| F1〜F5 | 何も確定していない。対象月の削除と登録は 1 回の確定にまとまっていて、例外部で取り消すので、前の回の行がそのまま残る。実行の記録だけは、開始（状態 `'R'`）と異常（状態 `'E'`）が別に確定している | 同じ日なら、対象月の行を消して入れ直し、同じ内容の行ができる（登録実行 ID・更新日時は新しい値）。別の日に流すと、対象月は同じでも、最新状態の表（契約、延滞履歴、与信グループ、業種コードマスタ、パラメータ）をその日の内容で読み、登録処理日も変わる。60 日を過ぎると F5 の預金残高が 0 になると考えられる【推測】（`30-detail-design.md` の 3.2〜3.6 の「再実行」、5. の #9） |

5 機能は互いに独立していて、1 つが止まってもほかの機能の結果には影響しない【事実】（書く表が別で、互いの出力を読まない）。止まったジョブだけを流し直せる【推測】（再実行の手順は入力に無い）。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書） |
