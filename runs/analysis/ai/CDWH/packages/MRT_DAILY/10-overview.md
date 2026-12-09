# MRT_DAILY（日次の集計（MRT）） 概要

> もとにした文書: `20-basic-design.md`、`30-detail-design.md`、`40-dataflow.md`。
> 対象: `PRC_MRT_DELINQ_SUMMARY_D`、`PRC_MRT_CUSTOMER_EXPOSURE`、`PRC_MRT_COLLECTION_LIST`、`PRC_MRT_ANALYTICS_MASK`（単独プロシージャ 4 本の組。パッケージは無い）。

## 1. このパッケージは何をするか

毎日の夜間バッチの「日次集計」で、統合済みの延滞状況・貸出残高・貸出契約・預金残高・返済実績・顧客の表を受け取る。それをもとに、店・融資商品・延滞区分ごとの延滞の集計、貸出のある顧客ごとの与信残高、延滞している貸出ごとの督促段階と引落口座、分析担当向けに顧客番号を仮名キーに置き換えた顧客表の 4 つを、その日の分として作り直す。督促対象は翌段の督促リスト作成に渡り、延滞の集計と分析用顧客は分析担当が読む。4 本とも前回分を消してから入れ直す作りで、同じ処理日なら流し直せる。

## 2. 全体の中での位置

```mermaid
flowchart LR
  J[JN_D09_MRT_DAILY 日次集計<br/>run_plsql.sh] --> G
  P[(延滞状況日次・貸出残高日次<br/>貸出契約・預金残高日次<br/>返済実績)] --> G
  C[(顧客（履歴）・顧客連絡先<br/>債務者区分（月次）)] --> G
  PRM[(CTL_PARAM パラメータ)] --> G
  G[MRT_DAILY<br/>F1 延滞集計（日次）<br/>F2 顧客別与信残高集計<br/>F3 督促対象抽出<br/>F4 分析用顧客の作成（マスク）]
  G --> O1[(MRT_DELINQ_SUMMARY_D<br/>延滞集計日次)]
  G --> O3[(MRT_COLLECTION_LIST<br/>督促対象)]
  G --> O5[(MRT_CUSTOMER_MSK<br/>分析用顧客（マスク済み）)]
  G <--> KM[(DWH_CUST_KEY_MAP 顧客キー対応表<br/>MRT_CUSTOMER_EXPOSURE 顧客別与信残高)]
  O3 --> R[PRC_RPT_COLLECTION_NOTICE<br/>督促リスト作成 D10_020]
  O1 --> A[分析ロール]
  O5 --> A
```

- いつ動くか: 日次。`CDWH_DAILY`（日次バッチ 融資・延滞管理。19:30 開始）の中の `JN_D09_MRT_DAILY`（日次集計）で動く。実際の実行日はカレンダーが渡されていないので【不明】。
- 前に動くもの: `JN_D08_DELINQ`（延滞計算）。そのさらに前に顧客・貸出・預金の統合（`JN_D05`〜`JN_D07`）。ジョブネットの中では、F4 は F2 の後。F1・F2・F3 は同時に動く可能性がある。
- 後に動くもの: `JN_D10_RPT_DAILY`（日次帳票・送信）。異常で終わったときは `R_JN_D09_MRT_DAILY`（異常通知）。

## 3. 構成

| 部品 | 数 | 中身 |
|---|---:|---|
| 公開サブプログラム | 0 | パッケージではないので無し。単独プロシージャが 4 本（`PRC_MRT_DELINQ_SUMMARY_D`、`PRC_MRT_CUSTOMER_EXPOSURE`、`PRC_MRT_COLLECTION_LIST`、`PRC_MRT_ANALYTICS_MASK`） |
| 非公開サブプログラム | 0 | 無し |
| パッケージ変数・定数 | 0 | パッケージ変数は無し。ローカルの定数・変数は `30-detail-design.md` の 2. |
| 読むテーブル・ファイル | 12 | `CTL_PROC_DATE`、`CTL_PARAM`、`DWH_DELINQUENCY_DAILY`、`DWH_LOAN_BALANCE_DAILY`、`DWH_LOAN_CONTRACT`、`DWH_DEPOSIT_BALANCE`、`DWH_REPAY_RESULT`、`DWH_CUSTOMER`、`DWH_CUSTOMER_CONTACT`、`DWH_OBLIGOR_RATING`、`DWH_CUST_KEY_MAP`、`MRT_CUSTOMER_EXPOSURE`（後ろ 2 つは組の中で書いて読む） |
| 書くテーブル・ファイル | 5 | `MRT_DELINQ_SUMMARY_D`、`MRT_CUSTOMER_EXPOSURE`、`MRT_COLLECTION_LIST`、`DWH_CUST_KEY_MAP`、`MRT_CUSTOMER_MSK` |
| 呼び出す外の部品 | 2 | `PKG_CTL_COMMON`（実行管理共通）、`PKG_PARTITION_UTIL`（パーティション操作共通） |

### 呼び出し関係

```mermaid
flowchart LR
  SH[run_plsql.sh] --> F1[PRC_MRT_DELINQ_SUMMARY_D]
  SH --> F2[PRC_MRT_CUSTOMER_EXPOSURE]
  SH --> F3[PRC_MRT_COLLECTION_LIST]
  SH --> F4[PRC_MRT_ANALYTICS_MASK]
  F1 & F2 & F3 & F4 --> CC[PKG_CTL_COMMON<br/>START_RUN・GET_PROC_DATE・END_RUN・FAIL_RUN]
  F3 --> GP[PKG_CTL_COMMON.GET_PARAM]
  F1 --> PU[PKG_PARTITION_UTIL<br/>ENSURE_PARTITION・TRUNCATE_FOR]
```

## 4. 処理の流れ

`PRC_MRT_DELINQ_SUMMARY_D`（延滞集計（日次））

1. 実行管理に開始を記録し、処理日を得る。
2. 延滞集計日次の当日パーティションを作らせて空にする。
3. 当日の延滞状況に元金残高を付け、店・融資商品・延滞区分ごとに件数と金額を合計して登録する。
4. 確定し、正常終了を記録する。

`PRC_MRT_CUSTOMER_EXPOSURE`（顧客別与信残高集計）

1. 実行管理に開始を記録し、処理日を得る。顧客別与信残高を全件消す。
2. 当日の貸出を顧客ごとにまとめ、件数・元金残高・最大延滞日数を求める。
3. 当日の預金残高を顧客ごとに合計して付け、預貸相殺後残高を求めて登録する（貸出のある顧客だけ）。
4. 確定し、正常終了を記録する。

`PRC_MRT_COLLECTION_LIST`（督促対象抽出）

1. 実行管理に開始を記録し、処理日と督促段階の境界日数を得る。督促対象を全件消す。
2. 貸出ごとに、直近 13 か月の返済実績から最新の引落口座を探す。
3. 当日の延滞状況の全件に、未収額・督促段階・引落口座・その口座の当日残高を付けて登録する。
4. 確定し、正常終了を記録する。

`PRC_MRT_ANALYTICS_MASK`（分析用顧客の作成（マスク））

1. 実行管理に開始を記録し、処理日を得る。分析用顧客を全件消す。
2. 対応表に無い現在の顧客に仮名キーを払い出す。
3. 現在の顧客ごとに、仮名キー・属性・年齢帯・残高・最新月の債務者区分を登録する。
4. 確定し、正常終了を記録する。

## 5. 知っておくべきこと

- 4 本とも、前回分を `TRUNCATE`（DDL）で消してから登録する。消した後で止まると、表（延滞集計日次は当日パーティション）は空のまま確定し、取り消しでは戻らない（`30-detail-design.md` の 5. の #6）。
- 分析用顧客の預金残高は顧客別与信残高から取るので、貸出が無く預金だけある顧客は 0 になる（5. の #1）。
- 実行管理の開始の記録（`START_RUN`）に失敗すると、もとの理由ではなく `INS_RUN_ID` の NULL の違反で異常終了する。登録が 0 行なら正常で終わり、実行管理に記録が残らない（5. の #2）。
- 督促対象は当日の延滞状況の全件で、督促段階の境界日数は `CTL_PARAM` の値で決まる。本番の値は入力に無い【不明】（5. の #3・#8）。
- 顧客別与信残高と分析用顧客は、貸出契約の数値の顧客番号を左ゼロ埋めの 10 桁にして、ほかの表の文字の顧客番号と結び付ける。ほかの表が同じ形でなければ、エラーにならずに残高が 0 になる（5. の #9・#12）。
- 分析用顧客の債務者区分は、債務者区分の表の最新月を取る。月次の区分を作る日には、その処理が終わっているかどうかで前月と当月のどちらが入るかが変わる【不明】（5. の #13）。
- 分析ロールには `SELECT ANY TABLE` も付与されており、顧客キー対応表から仮名キーを顧客番号に戻せる権限がある（5. の #7）。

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
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 8「日次の集計（MRT）」） |
