# MRT_MONTHLY 概要

> もとにした文書: `20-basic-design.md`、`30-detail-design.md`、`40-dataflow.md`。
> 対象: まとまり 13「月次の集計（MRT）」。`PRC_MRT_DELINQ_SUMMARY_M`、`PRC_MRT_LOAN_PORTFOLIO_M`、`PRC_MRT_INDUSTRY_EXPOSURE`、`PRC_MRT_LARGE_EXPOSURE`、`PRC_MRT_BRANCH_KPI`（単独プロシージャ 5 本。パッケージは無い）。

## 1. このパッケージは何をするか

月末営業日の夜、月末で確定した貸出の残高（貸出月末残高）を主な材料に、経営会議の月報と当局向けの報告のもとになる集計表を 5 つ作る。延滞の状況と当月の発生・解消（延滞集計）、店・商品・法人個人別の残高と平均金利（貸出ポートフォリオ）、報告用業種別の先数と残高（業種別与信）、与信グループごとの与信額と自己資本に対する比率（大口与信）、店ごとの貸出・延滞・新規実行・預金の指標（店別KPI）である。5 本とも、対象月の行を消してから集計し直して入れる。作った表は、経営会議月報・業種別貸出金・大口信用供与等を作る月次の報告処理が読む。

## 2. 全体の中での位置

```mermaid
flowchart LR
  J[JN_M03_MRT_MONTHLY<br/>月次集計<br/>M03_010〜050]
  SH[run_plsql.sh]
  M01[JN_M01_MONTH_START<br/>月次開始（月末残高・保全）]
  ME[(DWH_LOAN_MONTH_END<br/>貸出月末残高<br/>DWH_COLLATERAL_ALLOC<br/>保全配分（月次）)]
  DAY[(日次で更新される表<br/>貸出契約・延滞履歴<br/>与信グループ・預金残高日次)]
  MST[(MST_INDUSTRY<br/>CTL_PARAM)]
  CORE[MRT_MONTHLY<br/>月次の集計 5 本]
  OUT[(MRT_ の 5 表<br/>延滞集計・ポートフォリオ<br/>業種別与信・大口与信・店別KPI)]
  MGMT[PRC_RPT_MGMT_MONTHLY<br/>経営会議月報作成]
  REG[PRC_RPT_INDUSTRY_LOAN<br/>PRC_RPT_LARGE_EXPOSURE<br/>当局向け]

  M01 --> ME
  J --> SH --> CORE
  ME --> CORE
  DAY --> CORE
  MST --> CORE
  CORE --> OUT
  OUT --> MGMT
  OUT --> REG
```

- いつ動くか: 月末営業日。日次の最後の月末判定（`D11_010`）が `CDWH_MONTH_END`（月次 月末処理（月末判定から起動））を実行登録し、`JN_M01_MONTH_START` の後に 5 ジョブが同時に動く可能性がある（`20-basic-design.md` の 2.）。
- 前に動くもの: `PRC_LOAN_MONTH_END`（貸出月末残高確定）、`PRC_COLLATERAL_ALLOC`（保全配分）。その日までの日次の処理（契約・延滞履歴・与信グループ・預金残高の更新）。
- 後に動くもの: 翌月の第 3 運用日の `JN_M04_RPT_REG`（当局向け報告作成・送信）と `JN_M05_RPT_MGMT`（経営月報作成・送信）。月末処理の終わりは JP1 の定義では待たない（引き継ぎ資料による。`30-detail-design.md` の 5. の #12）。

## 3. 構成

| 部品 | 数 | 中身 |
|---|---:|---|
| 公開サブプログラム | 0 | パッケージではない。入口は単独プロシージャ 5 本（`PRC_MRT_DELINQ_SUMMARY_M`、`PRC_MRT_LOAN_PORTFOLIO_M`、`PRC_MRT_INDUSTRY_EXPOSURE`、`PRC_MRT_LARGE_EXPOSURE`、`PRC_MRT_BRANCH_KPI`） |
| 非公開サブプログラム | 0 | 無し |
| パッケージ変数・定数 | 0 | パッケージ変数は無い。各プロシージャのローカルの定数・変数は `30-detail-design.md` の 2. |
| 読むテーブル・ファイル | 9 | `DWH_LOAN_MONTH_END`、`DWH_DELINQ_HISTORY`、`DWH_LOAN_CONTRACT`、`MST_INDUSTRY`、`DWH_COLLATERAL_ALLOC`、`DWH_CREDIT_GROUP`、`DWH_DEPOSIT_BALANCE`、`CTL_PARAM`、`CTL_PROC_DATE`（後ろの 2 つは `PKG_CTL_COMMON` を通して読む） |
| 書くテーブル・ファイル | 8 | `MRT_DELINQ_SUMMARY_M`、`MRT_LOAN_PORTFOLIO_M`、`MRT_INDUSTRY_EXPOSURE_M`、`MRT_LARGE_EXPOSURE_M`、`MRT_BRANCH_KPI_M`、運用向けの `CTL_JOB_RUN`・`CTL_ERROR_LOG`・`/cdwh/log/cdwh_<処理日>.log`（後ろの 3 つは `PKG_CTL_COMMON` を通して書く） |
| 呼び出す外の部品 | 1 | `PKG_CTL_COMMON`（実行管理共通）の `START_RUN`・`GET_PROC_DATE`・`GET_PROC_MONTH`・`GET_PARAM`・`END_RUN`・`FAIL_RUN` |

### 呼び出し関係

```mermaid
flowchart LR
  SH[run_plsql.sh]
  P1[PRC_MRT_DELINQ_SUMMARY_M]
  P2[PRC_MRT_LOAN_PORTFOLIO_M]
  P3[PRC_MRT_INDUSTRY_EXPOSURE]
  P4[PRC_MRT_LARGE_EXPOSURE]
  P5[PRC_MRT_BRANCH_KPI]
  C[PKG_CTL_COMMON<br/>START_RUN・GET_PROC_DATE・GET_PROC_MONTH<br/>END_RUN・FAIL_RUN]
  G[PKG_CTL_COMMON.GET_PARAM]
  SH --> P1 & P2 & P3 & P4 & P5
  P1 & P2 & P3 & P4 & P5 --> C
  P4 --> G
```

## 4. 処理の流れ

5 本とも同じ骨組みである（`30-detail-design.md` の 3.1）。

1. 実行の開始を記録し、処理日と対象月を読む（大口与信は自己資本額も、店別KPIは月末営業日も求める）。
2. 出力の表の、対象月の行を消す。
3. 貸出月末残高の対象月の行数を、入力件数として数える。
4. 1 つの `INSERT ... SELECT` で集計して登録する（集計の中身はプロシージャごと。`20-basic-design.md` の 3.）。
5. 確定し、実行の正常終了と件数を記録する。
6. 途中でエラーになったら、取り消して異常を記録し、エラーをシェルへ返す（ジョブは異常終了）。

## 5. 知っておくべきこと

- 大口与信は、履歴の表である与信グループを顧客番号だけで当てていて、有効期間を見ていない。抜けた構成先も数え、同じ顧客の履歴が重なると貸出残高・保証額を重ねて足す。結果は当局向けの大口信用供与等の報告のもとになる（`30-detail-design.md` の 5. の #1）。
- 実行の記録の開始（`START_RUN`）が失敗すると、登録実行 ID が空のまま進み、登録する行があればエラーで止まる。共通の部品の「ログが書けないことで本処理を止めない」という方針と合わない（同 #2）。
- 「当月新規実行額」は、貸出ポートフォリオ（月末残高の新規フラグで選ぶ）と店別KPI（契約日で選ぶ。取消の契約も入る）で決め方が違い、合計が合わないことがある（同 #6）。
- 延滞集計は、件数・元金残高を月末の延滞区分の行に、新規・解消を最大延滞区分の行に入れ、店・商品も別の表から取る。同じ行の数字が別の貸出の集まりを指す（同 #5）。
- 店別KPIの預金残高は、対象月の預金残高があるいちばん遅い日のもの。月末営業日の預金が入っていなくても、入力が 0 行でも、エラーにならない。ほかの 4 本も、貸出月末残高が 0 行なら空のまま正常終了する（同 #3、#8）。
- 同じ日に流し直すと同じ結果になるが、別の日に流し直すと、最新状態の表をその日の内容で読むので結果が変わることがある（同 #9）。
- 自己資本額（`CTL_PARAM` の `REPORT`／`CAPITAL_AMT`）が無い・空・0 だと大口与信は異常終了する。本番の値は入力からは分からない（同 #11）。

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
