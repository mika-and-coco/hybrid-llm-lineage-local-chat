# PKG_DWH_LOAN_CONTRACT 概要

> 対象: まとまり 5「貸出の統合」。`PKG_DWH_LOAN_CONTRACT`（貸出契約統合）、`PRC_DWH_LOAN_BALANCE`（貸出残高日次反映）、`PRC_DWH_REPAY_RESULT`（返済実績蓄積）、`PRC_DWH_REPAY_SCHEDULE`（返済予定反映・未収額計算）、`PRC_DWH_COLLATERAL`（担保統合）、`PRC_DWH_GUARANTEE`（保証統合）。
> もとにした文書: `20-basic-design.md`、`30-detail-design.md`、`40-dataflow.md`。

## 1. このパッケージは何をするか

融資システムから毎日届く貸出の 6 種類のデータ（契約、残高、返済実績、返済予定、担保、保証）を、取り込み済みの受信用の表から受け取ります。日付や金額を文字から日付・数値に変え、DWH の表に最新の状態で反映します。契約・担保・保証は突き合わせて更新・登録し（担保と保証は当日分に無いものを消します）、残高は日ごとのパーティションを入れ替え、返済実績は追加し、返済予定には返済実績の合計から入金済額・未収額・完済フラグを入れます。できた表は、後に続く延滞の計算、日次・月次の集計、帳票、月末の残高確定と保全配分が読みます。

## 2. 全体の中での位置

```mermaid
flowchart LR
  JOB("JP1 JN_D06_DWH_LOAN<br/>融資統合 D06_010〜060")
  SH[run_plsql.sh]
  LD[load_loan.sh<br/>融資ファイル取込 D03_020]
  STG[(STG_LN_ の 6 表<br/>貸出の受信データ)]
  CTL[(CTL_PROC_DATE<br/>処理日付管理)]
  ME[貸出の統合<br/>PKG_DWH_LOAN_CONTRACT ほか 5 本]
  DWH1[(DWH_LOAN_CONTRACT<br/>貸出契約)]
  DWH2[(DWH_LOAN_BALANCE_DAILY<br/>貸出残高日次)]
  DWH3[(DWH_REPAY_RESULT・DWH_REPAY_SCHEDULE<br/>返済実績・返済予定)]
  DWH4[(DWH_COLLATERAL・DWH_GUARANTEE<br/>担保・保証)]
  NEXT1[JN_D08_DELINQ 延滞計算<br/>日次集計・帳票]
  NEXT2[月末処理<br/>月末残高・保全配分]
  JOB --> SH --> ME
  LD --> STG --> ME
  CTL --> ME
  ME --> DWH1 & DWH2 & DWH3 & DWH4
  DWH1 & DWH2 & DWH3 --> NEXT1
  DWH1 & DWH2 & DWH4 --> NEXT2
```

- いつ動くか: 毎日の夜間バッチ `CDWH_DAILY`（日次バッチ 融資・延滞管理）の中で、`JN_D06_DWH_LOAN`（融資統合）として動きます（休業日の扱いはカレンダーによる【不明】）。
- 前に動くもの: `JN_D03_RECV_LOAN`（融資ファイル受信・取込。受信、取込、件数照合）と `JN_D05_DWH_CUST`（顧客統合）。ジョブネットの中では `D06_010`（貸出契約）が最初で、その後に残高・返済実績・担保・保証が同時に動く可能性があり、返済予定・未収（`D06_040`）は返済実績（`D06_030`）の後です。
- 後に動くもの: `JN_D08_DELINQ`（延滞計算）。月末には `CDWH_MONTH_END` の月末残高と保全配分が、この組の表を読みます。

## 3. 構成

| 部品 | 数 | 中身 |
|---|---:|---|
| 公開サブプログラム | 1 | `PKG_DWH_LOAN_CONTRACT.RUN`（入口） |
| 非公開サブプログラム | 0 | — |
| 単独のプロシージャ | 5 | `PRC_DWH_LOAN_BALANCE`、`PRC_DWH_REPAY_RESULT`、`PRC_DWH_REPAY_SCHEDULE`、`PRC_DWH_COLLATERAL`、`PRC_DWH_GUARANTEE` |
| パッケージ変数・定数 | 1 | 定数 `c_program_id` だけ（パッケージ変数は無い） |
| 読むテーブル・ファイル | 9 | STG_LN_ の 6 表、`DWH_REPAY_RESULT`、`DWH_REPAY_SCHEDULE`（返済予定の再計算で読む）、`CTL_PROC_DATE`（呼び出し先を通して） |
| 書くテーブル・ファイル | 7 | `DWH_LOAN_CONTRACT`、`DWH_LOAN_BALANCE_WK`、`DWH_LOAN_BALANCE_DAILY`、`DWH_REPAY_RESULT`、`DWH_REPAY_SCHEDULE`、`DWH_COLLATERAL`、`DWH_GUARANTEE`（実行の記録は呼び出し先が書く） |
| 呼び出す外の部品 | 2 | `PKG_CTL_COMMON`（実行管理共通）、`PKG_PARTITION_UTIL`（パーティション操作共通。残高だけ） |

### 呼び出し関係

```mermaid
flowchart LR
  SH[run_plsql.sh]
  P1[PKG_DWH_LOAN_CONTRACT.RUN]
  P2[PRC_DWH_LOAN_BALANCE]
  P3[PRC_DWH_REPAY_RESULT]
  P4[PRC_DWH_REPAY_SCHEDULE]
  P5[PRC_DWH_COLLATERAL]
  P6[PRC_DWH_GUARANTEE]
  CC[PKG_CTL_COMMON<br/>START_RUN・GET_PROC_DATE・END_RUN・FAIL_RUN・LOG_ERROR]
  PU[PKG_PARTITION_UTIL<br/>ENSURE_PARTITION・EXCHANGE_FOR]
  SH --> P1 & P2 & P3 & P4 & P5 & P6
  P1 & P2 & P3 & P4 & P5 & P6 --> CC
  P2 --> PU
  PU --> CC
```

## 4. 処理の流れ

`PKG_DWH_LOAN_CONTRACT.RUN`（貸出契約、`D06_010`）:
1. 実行の記録を始め、処理日を読む。
2. 当日の契約に出てくる取扱店を、店番の順に 1 つずつ取り出す。
3. 店ごとに、契約を貸出番号で突き合わせて更新・登録し、確定する。エラーの店は飛ばす。
4. 店の数と件数をログに書き、記録を正常で閉じる。

`PRC_DWH_LOAN_BALANCE`（貸出残高、`D06_020`）:
1. 作業表を空にし、当日の残高の基準日が処理日と合うかを確かめる（合わなければ止める）。
2. 当日の残高を作業表に入れて確定する。
3. 日次の表の当日パーティションと作業表を入れ替える。

`PRC_DWH_REPAY_RESULT`（返済実績、`D06_030`）:
1. 当日の返済実績を型を変えて追加し、確定する。

`PRC_DWH_REPAY_SCHEDULE`（返済予定・未収、`D06_040`）:
1. 当日の返済予定を貸出番号・回次で突き合わせて更新・登録する。
2. 約定日が処理日 + 31 日以内の回について、返済実績の合計から入金済額・未収額・完済フラグを入れ直す。
3. 確定し、件数をログに書く。

`PRC_DWH_COLLATERAL`（担保、`D06_050`）・`PRC_DWH_GUARANTEE`（保証、`D06_060`）:
1. 当日分が 0 件なら止める。
2. 番号で突き合わせて更新・登録する。
3. 当日分に無い行を消し、確定し、件数をログに書く。

## 5. 知っておくべきこと

- 貸出契約は、店の処理でエラーが起きても、その店を黙って飛ばし、ジョブは正常に終わります。記録も残りません（`30-detail-design.md` の 5. の #1・#2）。
- 返済実績が 1 件も無い回は、未収額が空（NULL）になります。延滞の計算は未収額が 0 より大きい回だけを数えるので、まったく入金の無い回が延滞に入らないと考えられます【推測】（同 #3）。
- 返済実績は消してから入れる作りではなく、同じ処理日で流し直すと 2 重になり、入金済額も 2 倍で計算されます。引き継ぎ資料の「流し直してよい作り」と食い違います（同 #4）。
- `DWH_LOAN_CONTRACT` の顧客番号だけが数値の型で、先頭のゼロが消えます（同 #5）。
- 貸出残高は、当日分が 0 件でも止まらず、当日の残高が空になります（同 #8）。担保・保証は 0 件で止めます。
- 担保・保証は当日分に無いものを消しますが、契約と返済予定は、当日分に無くなっても消さずに残します（同 #9・#10）。
- 金利などの数値の変換は書式を指定しておらず、受信ファイルの書き方（レイアウトは渡されていない）とセッションの設定に頼っています（同 #6）。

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
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 5「貸出の統合」） |
