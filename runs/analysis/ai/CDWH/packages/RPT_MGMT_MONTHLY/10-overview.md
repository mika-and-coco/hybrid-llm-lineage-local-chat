# RPT_MGMT_MONTHLY 概要

> 対象: `PRC_RPT_MGMT_MONTHLY`（`plsql/prc_rpt_mgmt_monthly.sql`、単独のプロシージャ 150 行）。
> もとにした文書: `20-basic-design.md`、`30-detail-design.md`、`40-dataflow.md`。

## 1. このパッケージは何をするか

月に 1 回、月次の集計表（貸出ポートフォリオ月次、延滞集計月次、店別KPI月次）と当局向けのリスク管理債権の合計行を受け取ります。そこから、経営会議向けの主要指標 5 つ（貸出残高合計、新規実行額、延滞率、預金残高合計、開示債権比率）の対象月の値を全店合計で求め、率は小数点以下 4 桁で四捨五入します。求めた当月値に、同じ表に登録済みの前月・前年同月の当月値を並べ、対象月の分を消してから 1 項目 1 行で `RPT_MGMT_MONTHLY`（経営会議月報）に登録し直します。登録した行は、後続のジョブが CSV ファイルに書き出し、経営管理システムへ送ります（送り先は HULFT の配信管理情報のコメントによる。`data/hulft/hulft_snd.prm:83,91`）。

## 2. 全体の中での位置

```mermaid
flowchart LR
  JOB[M05_010 経営会議月報<br/>run_plsql.sh]
  M03[CDWH_MONTH_END<br/>月次の集計 M03_010・020・050]
  M04[JN_M04_RPT_REG<br/>PKG_RPT_RISK_LOAN]
  MST[(MST_REPORT_ITEM<br/>報告項目マスタ)]
  MRT[(MRT_LOAN_PORTFOLIO_M・<br/>MRT_DELINQ_SUMMARY_M・<br/>MRT_BRANCH_KPI_M)]
  RL[(RPT_RISK_LOAN_M<br/>リスク管理債権（当局向け）)]
  P[PRC_RPT_MGMT_MONTHLY<br/>経営会議月報作成]
  OUT[(RPT_MGMT_MONTHLY<br/>経営会議月報)]
  EXP[M05_020 書き出し<br/>PKG_FILE_EXPORT]
  SND[M05_030 送信<br/>send_file.sh]
  JOB --> P
  M03 --> MRT --> P
  M04 --> RL --> P
  MST --> P
  P --> OUT
  OUT -->|前月・前年同月| P
  OUT --> EXP --> SND
```

- いつ動くか: 月 1 回、`CDWH_MONTH_RPT`（月次 当局向け報告・経営月報）の中で、`JN_M04_RPT_REG`（当局向け報告作成・送信、21:00 開始）が終わった後。実行日 `sd=1,*3` の読み方は【不明】（引き継ぎ資料による「第 3 運用日」）。
- 前に動くもの: `JN_M04_RPT_REG`（`ar=` で待つ）。月次の集計表を作る `CDWH_MONTH_END`（月次 月末処理）は、JP1 の定義では待たない。
- 後に動くもの: `M05_020`（書き出し、`PKG_FILE_EXPORT`）→ `M05_030`（送信、`send_file.sh`）。翌月・翌年の自分自身。

## 3. 構成

| 部品 | 数 | 中身 |
|---|---:|---|
| 公開サブプログラム | 0 | パッケージではない。単独のプロシージャ `PRC_RPT_MGMT_MONTHLY` が 1 本 |
| 非公開サブプログラム | 0 | 無し |
| パッケージ変数・定数 | 0 | 無し（プロシージャの中の定数 2、変数 12。`30-detail-design.md` の 2.） |
| 読むテーブル・ファイル | 7 | `CTL_PROC_DATE`（`PKG_CTL_COMMON` 経由）、`MST_REPORT_ITEM`、`MRT_LOAN_PORTFOLIO_M`、`MRT_DELINQ_SUMMARY_M`、`MRT_BRANCH_KPI_M`、`RPT_RISK_LOAN_M`、`RPT_MGMT_MONTHLY`（前月・前年同月） |
| 書くテーブル・ファイル | 1 | `RPT_MGMT_MONTHLY`（削除・登録）。ほかに `PKG_CTL_COMMON` 経由で `CTL_JOB_RUN`、`CTL_ERROR_LOG`、ログファイル |
| 呼び出す外の部品 | 6 | `PKG_CTL_COMMON` の `START_RUN`、`GET_PROC_DATE`、`GET_PROC_MONTH`、`LOG_ERROR`、`END_RUN`、`FAIL_RUN` |

### 呼び出し関係

```mermaid
flowchart LR
  SH[run_plsql.sh] --> P[PRC_RPT_MGMT_MONTHLY<br/>経営会議月報作成]
  P --> S[PKG_CTL_COMMON.START_RUN<br/>実行開始]
  P --> D[PKG_CTL_COMMON.GET_PROC_DATE<br/>処理日]
  P --> M[PKG_CTL_COMMON.GET_PROC_MONTH<br/>月次の対象月]
  P --> L[PKG_CTL_COMMON.LOG_ERROR<br/>エラーログ（表とログファイルの両方に書く）]
  P --> E[PKG_CTL_COMMON.END_RUN<br/>正常終了]
  P --> F[PKG_CTL_COMMON.FAIL_RUN<br/>異常終了（エラーログにも残す）]
```

## 4. 処理の流れ

`PRC_RPT_MGMT_MONTHLY`:

1. 実行の開始を記録し、処理日と対象月を取る。
2. 月次の集計表とリスク管理債権から、5 つの指標の当月値を求める（延滞率・開示債権比率は 4 桁で四捨五入）。
3. 対象月の月報の行を消し、報告項目ごとに当月値・前月値・前年同月値を並べて登録する。
4. 貸出残高合計・預金残高合計・開示債権比率のどれかが求められなければ、警告をエラーログに残す。
5. 確定し、実行の終了を記録する。エラーなら取り消して異常で終わる。

## 5. 知っておくべきこと

- 当月値が欠けても、警告をエラーログに残すだけで正常に終わり、そのまま書き出し・送信まで進む（`30-detail-design.md` の 5. の #2）。
- 延滞集計月次に対象月の行が無いと、延滞率は 0% として計算され、警告も出ない（同 #3）。
- 前月値・前年同月値は計算し直さず、月報に登録済みの値を写す。前月を流し直しても、作り済みの後の月の前月値は古いまま残る（同 #4）。
- 当月値を決める項目コードは 5 つに決め打ちで、報告項目マスタに項目を足しても当月値は空になる（同 #5）。
- 金額（円）と率（%）が同じ当月値の列に入る。単位は報告項目マスタの単位区分で見分ける作り【推測】で、このプロシージャは単位を変えない（同 3.1 の「業務の規則」）。
- 実行管理の開始の記録に失敗すると、登録が `NOT NULL` 違反で止まり、もとの原因が見えにくい（同 #1）。

## 6. 設計書の案内

| 知りたいこと | 読む文書 |
|---|---|
| 機能の一覧、起動のされ方、エラーと再実行 | `20-basic-design.md` |
| サブプログラムの中の手順、業務の規則、判断が要る所 | `30-detail-design.md` |
| 書き出す項目が、もとは何で、どう編集されたか | `40-dataflow.md` |
| サブシステム全体の中でのつながり | `overall/10-system-overview.md`、`overall/30-dataflow.md` |

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 新規作成 |
