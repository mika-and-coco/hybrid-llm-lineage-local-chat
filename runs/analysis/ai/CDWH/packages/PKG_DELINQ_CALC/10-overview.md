# PKG_DELINQ_CALC 概要

> 対象: `PKG_DELINQ_CALC`、`PRC_DELINQ_HISTORY`。
> もとにした文書: `20-basic-design.md`、`30-detail-design.md`、`40-dataflow.md`。

## 1. このパッケージは何をするか

毎日の夜間バッチで、返済予定・貸出契約・延滞区分マスタを受け取り、処理日に約定日を過ぎて未収が残っている実行中の貸出を洗い出す。貸出ごとに延滞日数・延滞月数・延滞区分・未収元金・未収利息・三月以上延滞フラグを求め、処理日の延滞状況として 1 貸出 1 行で作り直す（`PKG_DELINQ_CALC`）。続けて、その延滞状況をもとに延滞履歴を更新し、延滞の発生・継続・解消を 1 回の延滞につき 1 行で残す（`PRC_DELINQ_HISTORY`）。作った延滞状況と延滞履歴は、日次・月次の延滞集計、督促対象の抽出、延滞先日報、月末の確定に渡る。

## 2. 全体の中での位置

```mermaid
flowchart LR
  J1[D08_010<br/>延滞日数・区分] --> RUN[PKG_DELINQ_CALC<br/>延滞日数・延滞区分計算]
  J2[D08_020<br/>延滞履歴] --> HIS[PRC_DELINQ_HISTORY<br/>延滞履歴更新]
  LN[JN_D06_DWH_LOAN<br/>融資統合] --> RS[(DWH_REPAY_SCHEDULE<br/>返済予定)]
  LN --> LC[(DWH_LOAN_CONTRACT<br/>貸出契約)]
  DC[(MST_DELINQ_CLASS<br/>延滞区分マスタ<br/>主管部署が画面で保守)]
  RS --> RUN
  LC --> RUN
  DC --> RUN
  RUN --> DD[(DWH_DELINQUENCY_DAILY<br/>延滞状況日次)]
  DD --> HIS
  LC --> HIS
  HIS --> DH[(DWH_DELINQ_HISTORY<br/>延滞履歴)]
  DD --> DOWN[日次集計・延滞先日報・月末確定・照会ビュー]
  DH --> MON[PRC_MRT_DELINQ_SUMMARY_M<br/>延滞集計（月次）]
```

- いつ動くか: 日次。`CDWH_DAILY`（日次バッチ 融資・延滞管理、19:30 開始）の中の `JN_D08_DELINQ`（延滞計算）で、`D08_010` → `D08_020` の順。実際の実行日はカレンダー（渡されていない）による【不明】。
- 前に動くもの: `JN_D06_DWH_LOAN`（融資統合。貸出契約・返済予定を作る）と `JN_D07_DWH_ACC`（預金統合）。処理日は `JN_D01_START`（日次開始）が進める。
- 後に動くもの: `JN_D09_MRT_DAILY`（日次集計）、その後の `JN_D10_RPT_DAILY`（日次帳票・送信）。月次の `PRC_LOAN_MONTH_END`・`PRC_MRT_DELINQ_SUMMARY_M` も読む。

## 3. 構成

| 部品 | 数 | 中身 |
|---|---:|---|
| 公開サブプログラム | 1 | `PKG_DELINQ_CALC.RUN`（入口）。ほかに単独のプロシージャ `PRC_DELINQ_HISTORY`（延滞履歴更新）が 1 本 |
| 非公開サブプログラム | 2 | `PREPARE_PARTITION`（当日パーティションの準備）、`CALC_DELINQUENCY`（延滞状況の作成） |
| パッケージ変数・定数 | 2 | 定数 `c_program_id`・`c_table_name`。パッケージ変数（状態）は無し |
| 読むテーブル・ファイル | 6 | `CTL_PROC_DATE`（共通部品経由）、`DWH_REPAY_SCHEDULE`、`DWH_LOAN_CONTRACT`、`MST_DELINQ_CLASS`、`DWH_DELINQUENCY_DAILY`、`DWH_DELINQ_HISTORY`（後ろの 2 つは書く表でもある） |
| 書くテーブル・ファイル | 2 | `DWH_DELINQUENCY_DAILY`（処理日の分を切り捨てて登録）、`DWH_DELINQ_HISTORY`（登録・更新） |
| 呼び出す外の部品 | 2 | `PKG_CTL_COMMON`（実行管理共通。4 本）、`PKG_PARTITION_UTIL`（パーティション操作共通。2 本） |

### 呼び出し関係

```mermaid
flowchart LR
  SH[run_plsql.sh] --> RUN[PKG_DELINQ_CALC.RUN<br/>入口]
  SH --> HIS[PRC_DELINQ_HISTORY<br/>延滞履歴更新]
  RUN --> PREP[PREPARE_PARTITION<br/>当日パーティションの準備]
  RUN --> CALC[CALC_DELINQUENCY<br/>延滞状況の作成]
  PREP --> PU[PKG_PARTITION_UTIL<br/>ENSURE_PARTITION・TRUNCATE_FOR]
  RUN --> CTL[PKG_CTL_COMMON<br/>START_RUN・GET_PROC_DATE・END_RUN・FAIL_RUN]
  HIS --> CTL
```

## 4. 処理の流れ

`PKG_DELINQ_CALC.RUN`（ジョブ `D08_010`）:

1. 実行の記録を始め、処理日を取る。
2. 延滞状況日次の処理日のパーティションを空にする（ここで確定する）。
3. 約定日を過ぎて未収が残る回を貸出ごとにまとめ、実行中の契約に絞り、延滞日数・延滞月数（日数 ÷ 30 を切り捨て）・延滞区分・三月以上延滞フラグを求めて登録する。
4. 確定し、件数を実行の記録に残す。

`PRC_DELINQ_HISTORY`（ジョブ `D08_020`）:

1. 実行の記録を始め、処理日を取る。
2. 処理日に延滞している貸出は、継続中の履歴があれば最大延滞日数・最大延滞区分を更新し、無ければ新しい履歴を登録する。
3. 継続中の履歴のうち処理日の延滞状況に無い貸出は、解消日と解消区分を入れて閉じる。
4. 確定し、件数を実行の記録に残す。

## 5. 知っておくべきこと

- 延滞月数は「延滞日数 ÷ 30 を切り捨て」、三月以上延滞フラグは「延滞日数 90 日以上」で決めている。引き継ぎ資料は「延滞月数は応当日で数える」と書いており、食い違っている（`30-detail-design.md` の 5 の #1・#2）。
- 延滞状況日次の顧客番号は、貸出契約の数値の顧客番号を文字の列に入れたもので、先頭のゼロが落ちていると考えられる【推測】（同 #3）。
- 延滞区分マスタの範囲に当たらない貸出は、延滞状況日次から黙って落ち、延滞履歴では「解消」扱いになる。範囲が重なるとジョブが異常終了する（同 #4）。
- `PKG_DELINQ_CALC` は、処理日のパーティションを空にした時点で確定する。その後で失敗すると、処理日の延滞状況日次は空のまま残る（ジョブは異常終了し、後続は動かない）。流し直せば作り直す（`20-basic-design.md` の 7）。
- `PRC_DELINQ_HISTORY` は、延滞状況日次が 0 件でも止まらず、継続中の履歴をすべて解消にする（`30-detail-design.md` の 5 の #5）。
- いったん解消した貸出が同じ約定日の回で再び延滞になると、延滞履歴の主キーの重複でジョブが異常終了する（同 #6）。
- 解消区分は完済 `'4'`・条件変更 `'2'`・それ以外は入金 `'1'` だけで、償却 `'3'` は入らない（同 #7〜#9）。
- 実行開始の記録に失敗すると、エラーになっても実行の記録に異常が残らないことがある（同 #13）。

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
| 2026-12-08 | 初版（ステップ 2 個別の設計書） |
