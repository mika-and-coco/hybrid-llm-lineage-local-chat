# PKG_OBLIGOR_RATING 概要（まとまり 12「債務者区分と引当」）

> 対象: `PKG_OBLIGOR_RATING`（債務者区分判定）、`PKG_MRT_PROVISION_BASE`（引当基礎集計）、`PRC_MRT_OBLIGOR_MIGRATION`（債務者区分遷移集計）。
> もとにした文書: `20-basic-design.md`、`30-detail-design.md`、`40-dataflow.md`。
> 表記: 【事実】/【推測】/【不明】/【データ】。

## 1. このパッケージは何をするか

月に 1 回、審査システムから届いた自己査定結果と、月末に確定した貸出の残高・延滞の状態を受け取ります。まず、月末に貸出のある顧客ごとに債務者区分を決めます。自己査定の区分を使い、査定が無ければ前月の区分、それも無ければ正常先とし、正常先・その他要注意先で三月以上延滞か条件緩和のある先は要管理先に引き上げます。次に、その区分と担保・保証の充当額、引当率マスタから、債務者ごとの債権額・保全額・未保全額・引当額を求めます。あわせて、前月から当月への区分の移り変わりを、区分の組み合わせごとの先数と債権額で数えます。結果は月次の 3 つの表に入り、当局向け報告と分析の土台になります。

## 2. 全体の中での位置

```mermaid
flowchart LR
  JP1[JN_M02_RATING<br/>債務者区分・引当基礎<br/>M02_040→M02_050・M02_060]
  SH[run_plsql.sh]
  SIN[(STG_SIN_RATING<br/>自己査定結果（取込）)]
  LME[(DWH_LOAN_MONTH_END<br/>貸出月末残高)]
  CAL[(DWH_COLLATERAL_ALLOC<br/>保全配分（月次）)]
  MPR[(MST_PROVISION_RATE<br/>引当率マスタ)]
  ME[CDWH_MONTH_END<br/>月末処理 M01_010・M01_020]
  THIS[まとまり 12<br/>PKG_OBLIGOR_RATING<br/>PKG_MRT_PROVISION_BASE<br/>PRC_MRT_OBLIGOR_MIGRATION]
  DOR[(DWH_OBLIGOR_RATING<br/>債務者区分（月次）)]
  MPB[(MRT_PROVISION_BASE_M<br/>引当基礎集計)]
  MOM[(MRT_OBLIGOR_MIGRATION_M<br/>債務者区分遷移)]
  M04[JN_M04_RPT_REG<br/>当局向け報告作成・送信]
  JP1 --> SH --> THIS
  ME --> LME & CAL
  SIN & LME & CAL & MPR --> THIS
  THIS --> DOR & MPB & MOM
  DOR & MPB --> M04
```

- いつ動くか: ルートジョブネット `CDWH_MONTH_RPT`（月次 当局向け報告・経営月報）の `sd=1,*3; st=1,18:00;`。`*3` の読み方は【不明】で、引き継ぎ資料は「毎月の第 3 運用日」とする。対象月は処理日付管理の対象月（月末営業日に切り替わる）で、その日には前月が対象月になると考えられる【推測】。
- 前に動くもの: 同じジョブネットの `M02_010`（受信待ち）→ `M02_020`（自己査定取込）→ `M02_030`（件数照合）。月末営業日の `CDWH_MONTH_END` の `M01_010`（貸出月末残高）・`M01_020`（保全配分）。`CDWH_MONTH_END` の終わりは JP1 の定義では待たない。
- 後に動くもの: `JN_M04_RPT_REG` の `M04_010`・`M04_020`・`M04_050`（21:00 開始。`JN_M02_RATING` との間に `ar=` は無い）、日次の `D09_040`（最新の債務者区分を読む）、翌月の債務者区分判定（前月の区分を引き継ぐ）。

## 3. 構成

| 部品 | 数 | 中身 |
|---|---:|---|
| 公開サブプログラム | 2 | `PKG_OBLIGOR_RATING.RUN`、`PKG_MRT_PROVISION_BASE.RUN`（ほかに単独プロシージャ `PRC_MRT_OBLIGOR_MIGRATION` が 1 本） |
| 非公開サブプログラム | 2 | `PKG_OBLIGOR_RATING.BUILD_RATING`、`PKG_MRT_PROVISION_BASE.BUILD_BASE` |
| パッケージ変数・定数 | 13 | パッケージ変数は 0。定数は `PKG_OBLIGOR_RATING` 8、`PKG_MRT_PROVISION_BASE` 4、`PRC_MRT_OBLIGOR_MIGRATION` 1（`30-detail-design.md` の 2.） |
| 読むテーブル・ファイル | 6 | `STG_SIN_RATING`、`DWH_LOAN_MONTH_END`、`DWH_COLLATERAL_ALLOC`、`MST_PROVISION_RATE`、`DWH_OBLIGOR_RATING`（前月・当月）、`CTL_PROC_DATE`（`PKG_CTL_COMMON` 経由） |
| 書くテーブル・ファイル | 6 | `DWH_OBLIGOR_RATING`、`MRT_PROVISION_BASE_M`、`MRT_OBLIGOR_MIGRATION_M`、`CTL_JOB_RUN`・`CTL_ERROR_LOG`・`/cdwh/log/cdwh_<処理日>.log`（後ろの 3 つは `PKG_CTL_COMMON` 経由） |
| 呼び出す外の部品 | 2 | `PKG_CTL_COMMON`（実行管理共通）、`PKG_PARTITION_UTIL`（パーティション操作共通） |

### 呼び出し関係

```mermaid
flowchart LR
  SH[run_plsql.sh]
  OR[PKG_OBLIGOR_RATING.RUN<br/>入口]
  BR[BUILD_RATING<br/>債務者区分の作成]
  PR[PKG_MRT_PROVISION_BASE.RUN<br/>入口]
  BB[BUILD_BASE<br/>引当基礎の作成]
  MG[PRC_MRT_OBLIGOR_MIGRATION<br/>債務者区分遷移集計]
  CC[PKG_CTL_COMMON<br/>START_RUN・GET_PROC_DATE・GET_PROC_MONTH<br/>END_RUN・FAIL_RUN・LOG_ERROR]
  PU[PKG_PARTITION_UTIL<br/>ENSURE_PARTITION・TRUNCATE_FOR]
  SH -- M02_040 --> OR
  SH -- M02_050 --> PR
  SH -- M02_060 --> MG
  OR --> BR
  PR --> BB
  OR & PR & MG --> CC
  OR & PR --> PU
```

## 4. 処理の流れ

`PKG_OBLIGOR_RATING.RUN`（`M02_040`）:
1. 実行の記録を始め、処理日と対象月を取る。
2. 対象月の `DWH_OBLIGOR_RATING` のパーティションを空にする（ここで確定する）。
3. 月末に貸出のある顧客ごとに、自己査定 → 前月 → 正常先の順で区分を決め、延滞・条件緩和の補正をかけて登録する。
4. 確定し、実行の記録を閉じる。

`PKG_MRT_PROVISION_BASE.RUN`（`M02_050`）:
1. 実行の記録を始め、対象月の `MRT_PROVISION_BASE_M` のパーティションを空にする（ここで確定する）。
2. 貸出ごとに債権額・保全額・未保全額を求め、区分の引当率を掛けて四捨五入する。
3. 債務者ごとに合計して登録する。
4. 引当率が当たらずに落ちた債務者があれば警告を残し、確定する。

`PRC_MRT_OBLIGOR_MIGRATION`（`M02_060`）:
1. 実行の記録を始め、対象月の `MRT_OBLIGOR_MIGRATION_M` の行を消す。
2. 前月と当月の区分を顧客で突き合わせ、新規は `'00'`、解消は `'99'` とする。
3. 組み合わせごとの先数と当月の債権額を登録し、消したことと合わせて確定する。

## 5. 知っておくべきこと

- 引当率マスタの率の列は小数 2 桁（`NUMBER(5,2)`）で、資料の「0.0085」のような 4 桁の率は丸められて入ると考えられる【推測】。初期値どおりなら正常先の引当額は 0 円になる（`30-detail-design.md` の 5. の #1）。
- 引当額の丸め（四捨五入）と計算の単位（貸出ごとに丸めて合計）が、引き継ぎ資料（切り上げ、合計に率を掛ける）と違う（同 #2・#3）。
- 債務者区分判定と引当基礎集計は、最初に対象月のパーティションを空にして確定する。途中で止まると、対象月は空のまま残る（`20-basic-design.md` の 7.）。実行の記録を始められないときも、空にした後で異常終了する（同 #4）。
- 査定の無い先は前月の「補正後」の区分を引き継ぐので、一度要管理先に引き上げられた先は、延滞が解消しても査定が届くまで要管理先のまま残る（同 #5）。条件緩和の判定は、自己査定の条件緩和区分ではなく、貸出の条件変更フラグで行う（同 #6）。
- 引当率が当たらない債務者は、警告を残すだけで引当基礎から落ち、ジョブは正常で終わる（同 #9）。率の適用期間が重なると二重に数えられる（同 #10）。
- このジョブネットは、月末処理（`CDWH_MONTH_END`）の終わりも、後に動く当局向け報告（21:00 開始）とのつながりも、JP1 の定義では持たない。受信待ちは最大 180 分なので、受信が遅れると当局向け報告が古い値を読む可能性がある【推測】（同 #13）。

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
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 12） |
