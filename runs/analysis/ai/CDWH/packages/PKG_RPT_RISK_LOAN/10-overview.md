# PKG_RPT_RISK_LOAN 概要

> もとにした文書: `20-basic-design.md`、`30-detail-design.md`、`40-dataflow.md`。
> 対象: `PKG_RPT_RISK_LOAN`、`PRC_RPT_SELF_ASSESS`、`PRC_RPT_LARGE_EXPOSURE`、`PRC_RPT_INDUSTRY_LOAN`、`PRC_RPT_PROVISION`（まとまり 14「当局向け報告」）。

## 1. このパッケージは何をするか

月に 1 回、月次の対象月について、当局向けの報告と引当金算定基礎の 5 つの表を作り直すまとまりである。入力は、月末の貸出残高と債務者区分、引当基礎集計、大口与信・業種別与信の月次集計、それに債務者区分・業種・引当率のマスタとパラメータである。リスク管理債権は貸出ごとに開示債権区分（債務者区分から決める、開示用の債権の区分）と延滞・条件のフラグで 5 つの債権に分けて法人個人別と合計を作り、ほかの 4 つは月次集計を区分ごとにまとめ直したり、基準で抜き出したりする。どれも対象月の行を消してから作り直し、できた表は後の書き出しのジョブ（`PKG_FILE_EXPORT`）がファイルにする【推測】（書き出しの中身はそちらの設計書）。

## 2. 全体の中での位置

```mermaid
flowchart LR
  JOB[JN_M04_RPT_REG<br/>M04_010〜M04_050<br/>run_plsql.sh]
  LME[(DWH_LOAN_MONTH_END<br/>貸出月末残高)]
  ORT[(DWH_OBLIGOR_RATING<br/>債務者区分（月次）)]
  PBM[(MRT_PROVISION_BASE_M<br/>引当基礎集計)]
  MRT[(MRT_LARGE_EXPOSURE_M<br/>MRT_INDUSTRY_EXPOSURE_M)]
  MST[(マスタ・パラメータ<br/>MST_OBLIGOR_CLASS ほか)]
  ME[CDWH_MONTH_END<br/>月末処理・月次集計]
  M02[JN_M02_RATING<br/>債務者区分・引当基礎]
  CORE[当局向け報告<br/>PKG_RPT_RISK_LOAN と<br/>単独プロシージャ 4 本]
  RPT[(RPT_ の 5 表<br/>リスク管理債権 ほか)]
  EXP[M04_060 PKG_FILE_EXPORT<br/>書き出し → 件数確認 → 送信]
  MGMT[PRC_RPT_MGMT_MONTHLY<br/>経営会議月報]

  JOB --> CORE
  ME --> LME
  ME --> MRT
  M02 --> ORT
  M02 --> PBM
  LME --> CORE
  ORT --> CORE
  PBM --> CORE
  MRT --> CORE
  MST --> CORE
  CORE --> RPT
  RPT --> EXP
  RPT --> MGMT
```

- いつ動くか: 月 1 回、ルートジョブネット `CDWH_MONTH_RPT`（月次 当局向け報告・経営月報）の中の `JN_M04_RPT_REG`（当局向け報告作成・送信）が 21:00 に始まり、5 つのジョブが同時に動く。実行日の `*3` の読み方は【不明】（引き継ぎ資料による説明は「毎月の第 3 運用日」）。
- 前に動くもの: `CDWH_MONTH_END`（月末の貸出残高、大口与信・業種別与信の月次集計）。同じルートジョブネットの `JN_M02_RATING`（債務者区分と引当基礎集計）。どちらもジョブの定義では待たない（`30-detail-design.md` の 5. #1）。
- 後に動くもの: `M04_060`（書き出し）→ `M04_070`（件数確認）→ `M04_080`（送信）。`JN_M05_RPT_MGMT` の経営会議月報がリスク管理債権の合計行を読む。

## 3. 構成

| 部品 | 数 | 中身 |
|---|---:|---|
| 公開サブプログラム | 1 | `PKG_RPT_RISK_LOAN.RUN`（入口） |
| 非公開サブプログラム | 3 | `delete_month`、`check_rating`、`insert_report`（論理名はどれも【不明】） |
| 単独プロシージャ | 4 | `PRC_RPT_SELF_ASSESS`、`PRC_RPT_LARGE_EXPOSURE`、`PRC_RPT_INDUSTRY_LOAN`、`PRC_RPT_PROVISION` |
| パッケージ変数・定数 | 2 | 定数 `c_program_id`、`c_default_disc`（`'4'`）。パッケージ変数は無い |
| 読むテーブル・ファイル | 11 | `DWH_LOAN_MONTH_END`、`DWH_OBLIGOR_RATING`、`MST_OBLIGOR_CLASS`、`MRT_PROVISION_BASE_M`、`MRT_LARGE_EXPOSURE_M`、`DWH_CREDIT_GROUP`、`MRT_INDUSTRY_EXPOSURE_M`、`MST_INDUSTRY`、`MST_PROVISION_RATE`、`CTL_PARAM`・`CTL_PROC_DATE`（この 2 つは `PKG_CTL_COMMON` を通して読む） |
| 書くテーブル・ファイル | 5 | `RPT_RISK_LOAN_M`、`RPT_SELF_ASSESS_M`、`RPT_LARGE_EXPOSURE_M`、`RPT_INDUSTRY_LOAN_M`、`RPT_PROVISION_M`（ほかに `PKG_CTL_COMMON` を通して実行管理・エラーログ・ログファイルに書く） |
| 呼び出す外の部品 | 1 | `PKG_CTL_COMMON`（実行管理共通）の 7 本（`START_RUN`、`GET_PROC_DATE`、`GET_PROC_MONTH`、`GET_PARAM`、`END_RUN`、`FAIL_RUN`、`LOG_ERROR`） |

### 呼び出し関係

```mermaid
flowchart LR
  SH[run_plsql.sh]
  RUN[PKG_RPT_RISK_LOAN.RUN]
  DM[delete_month]
  CR[check_rating]
  IR[insert_report]
  SA[PRC_RPT_SELF_ASSESS]
  LE[PRC_RPT_LARGE_EXPOSURE]
  IL[PRC_RPT_INDUSTRY_LOAN]
  PV[PRC_RPT_PROVISION]
  CTL[PKG_CTL_COMMON<br/>START_RUN・GET_PROC_DATE・GET_PROC_MONTH<br/>END_RUN・FAIL_RUN・LOG_ERROR・GET_PARAM]

  SH --> RUN
  SH --> SA
  SH --> LE
  SH --> IL
  SH --> PV
  RUN --> DM
  RUN --> CR
  RUN --> IR
  RUN --> CTL
  CR --> CTL
  SA --> CTL
  LE --> CTL
  IL --> CTL
  PV --> CTL
```

（`GET_PARAM` を呼ぶのは `PRC_RPT_LARGE_EXPOSURE` だけ、`LOG_ERROR` を直接呼ぶのは `check_rating`・`PRC_RPT_SELF_ASSESS`・`PRC_RPT_LARGE_EXPOSURE` だけ。）

## 4. 処理の流れ

5 つの入口に共通の骨組み: 実行管理に開始を記録して処理日と対象月を得る → 入力件数を数える → 対象月の行を消す → 作って登録する → 確定して正常終了を記録する。エラーのときは取り消して異常を記録し、例外をそのまま外へ出す（ジョブは異常終了）。

- `PKG_RPT_RISK_LOAN.RUN`（リスク管理債権）
  1. 開始を記録し、処理日・対象月を得て、対象月の貸出の件数を数える。
  2. 対象月の行を消す。
  3. 当月の債務者区分が無い顧客を数え、あれば警告を残す。
  4. 貸出ごとに開示債権区分を決め、5 つの債権に分けて法人個人別と合計の行を登録する。
  5. 確定し、正常終了を記録する。
- `PRC_RPT_SELF_ASSESS`（自己査定集計）
  1. 開始を記録し、引当基礎集計の件数を数える。0 件なら警告を残す。
  2. 対象月の行を消し、債務者区分ごとに先数と金額を合計して登録する。
  3. 確定し、正常終了を記録する。
- `PRC_RPT_LARGE_EXPOSURE`（大口信用供与等）
  1. 開始を記録し、報告基準と行内上限をパラメータから読む。
  2. 対象月の行を消し、報告基準以上のグループにグループ名と超過フラグを付けて登録する。
  3. 行内上限以上のグループがあれば警告を残し、確定して正常終了を記録する。
- `PRC_RPT_INDUSTRY_LOAN`（業種別貸出金）
  1. 開始を記録し、対象月の行を消す。
  2. 報告用業種区分ごとに先数と残高を合計し、残高を百万円未満切り捨てにして業種名を付けて登録する。
  3. 確定し、正常終了を記録する。
- `PRC_RPT_PROVISION`（引当金算定基礎）
  1. 開始を記録し、月末日に有効な引当率が無い区分があればエラーで止める。
  2. 対象月の行を消し、債務者区分ごとに金額を合計して引当率を付けて登録する。
  3. 確定し、正常終了を記録する。

## 5. 知っておくべきこと

1. 前提のデータを作る `JN_M02_RATING` との順序をジョブの定義で待たない。21:00 に債務者区分や引当基礎集計ができていなくても、5 つのうち 4 つは警告だけ、または警告も無く正常に終わり、書き出しと送信へ進むと考えられる【推測】（`30-detail-design.md` の 5. #1・#5）。
2. リスク管理債権の三月以上延滞・貸出条件緩和の判定は、貸出ごとのフラグで行い、要管理先の貸出でもフラグが無ければ正常債権に入る。条件緩和の判定に使う列の論理名は「条件変更フラグ」で、コメントの言葉と違う（5. #2）。
3. 当月の債務者区分が無い顧客は、前月の区分、それも無ければ正常として数え、警告を残すだけで正常に終わる（5. #3）。
4. 警告（`RPT0101`・`RPT0201`・`RPT0301`）は実行管理のエラーログとログファイルにだけ残り、ジョブの終わり方には出ない（`20-basic-design.md` の 6.）。
5. 引当金算定基礎の引当率は引当率マスタの値を写すだけで、引当額は引当基礎集計の額の合計である。マスタの率の列が小数 2 桁までの定義なので、率が丸めて入っている可能性がある【推測】（5. #8・#9）。
6. 大口信用供与等は、パラメータの値が空だとエラーにならずに 0 行で終わる。行内上限の判定は「以上」で、ちょうど上限のグループも超過になる（5. #6・#7）。
7. 5 つとも対象月の行を消してから作り直すので、何度流しても行は重ならない。失敗したときは取り消されて前の回の行が残る（`20-basic-design.md` の 7.）。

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
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 14「当局向け報告」） |
