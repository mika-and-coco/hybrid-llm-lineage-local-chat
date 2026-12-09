# PKG_FILE_RECV_CHECK 概要

> 対象: まとまり 3「処理日と受信の照合・自己査定の取込」。`PRC_SET_PROC_DATE`、`PKG_FILE_RECV_CHECK`、`PRC_STG_SIN_RATING_LOAD`（起動シェル `day_start.sh`・`recv_wait.sh`・`load_cif.sh`・`load_loan.sh`・`load_acc.sh`・`load_sin.sh` を含む）。
> もとにした文書: `20-basic-design.md`、`30-detail-design.md`、`40-dataflow.md`。

## 1. このパッケージは何をするか

このまとまりは、夜間バッチの入口を受け持つ。毎晩の最初に、営業日カレンダーに従って処理日を 1 営業日進め、月末営業日には月次の対象月を切り替える。続いて、顧客管理・融資システム・勘定系から HULFT で届く受信ファイルがそろうのを待ち、SQL*Loader で取込用の表（STG_）に入れ、送り元がトレーラに書いた件数と取り込んだ件数を照合して、合わなければバッチを止める。月に 1 回は、審査システムの自己査定結果（CSV）を外部表から対象月の分だけ取り込み、同じ照合をかける。照合の結果は受信ファイル管理の表に残り、取り込んだ表は後ろの統合処理と債務者区分の判定が使う。

## 2. 全体の中での位置

```mermaid
flowchart LR
  JP1[JP1 CDWH_DAILY 19:30〜<br/>CDWH_MONTH_RPT 18:00〜] --> SH[day_start.sh / recv_wait.sh<br/>load_*.sh / run_plsql.sh]
  CAL[(MST_CALENDAR<br/>営業日カレンダー)] --> G
  HULFT[/HULFT の集信<br/>受信ファイル・受信完了フラグ/] --> SH
  SH --> G[まとまり 3<br/>PRC_SET_PROC_DATE<br/>PKG_FILE_RECV_CHECK<br/>PRC_STG_SIN_RATING_LOAD]
  G --> PD[(CTL_PROC_DATE<br/>処理日付管理)]
  G --> FR[(CTL_FILE_RECV<br/>受信ファイル管理)]
  G --> STG[(STG_ の 12 表<br/>取込)]
  PD --> ALL[全プログラム・全シェル]
  STG --> DWH[統合処理 JN_D05〜D07<br/>債務者区分 M02_040]
  G --> CC[PKG_CTL_COMMON<br/>実行管理・エラーログ]
```

- いつ動くか: 毎日 19:30 に始まる `CDWH_DAILY`（日次バッチ 融資・延滞管理）の最初（処理日の更新）と、20:30・21:00・21:30 に始まる受信・取込・照合。月 1 回、18:00 に始まる `CDWH_MONTH_RPT`（月次 当局向け報告・経営月報）の最初（自己査定結果の受信・取込・照合）。実際の実行日はカレンダーの定義次第で【不明】。
- 前に動くもの: HULFT の集信と集信後ジョブ（受信ファイルとフラグを置く）。前の日の日次終了の受信ファイル退避（フラグを消す）。
- 後に動くもの: 日次は顧客・貸出・預金の統合（`JN_D05_DWH_CUST`〜`JN_D07_DWH_ACC`）以降の全部。月次は債務者区分（`M02_040`）。処理日と対象月は、すべてのプログラムとシェルが読む。

## 3. 構成

| 部品 | 数 | 中身 |
|---|---:|---|
| 公開サブプログラム | 1 | `PKG_FILE_RECV_CHECK.RUN`（入口） |
| 非公開サブプログラム | 2 | `FILE_LIST`（群に属するファイル ID）、`COUNT_STG`（ファイル ID に対応する STG 表の当日件数） |
| 単独のプロシージャ | 2 | `PRC_SET_PROC_DATE`（処理日付更新）、`PRC_STG_SIN_RATING_LOAD`（自己査定結果取込） |
| 起動シェル | 6 | `day_start.sh`、`recv_wait.sh`、`load_cif.sh`、`load_loan.sh`、`load_acc.sh`、`load_sin.sh`（共通の `run_plsql.sh`・`batch.env` を使う） |
| パッケージ変数・定数 | 3 | 定数 `c_program_id`（3 本に 1 つずつ）。パッケージ変数は無い。ほかに型 `t_file_list` |
| 読むテーブル・ファイル | 17 | テーブル 17: `CTL_PROC_DATE`、`MST_CALENDAR`、`CTL_FILE_RECV`、STG_ の 12 表（件数だけ）、`STG_SIN_RATING_EXT`、`MST_OBLIGOR_CLASS`。ほかにシェルが読むファイル（受信ファイル 11 本、`sin_rating.csv`、受信完了フラグ、制御ファイル） |
| 書くテーブル・ファイル | 14 | テーブル 14: `CTL_PROC_DATE`、`CTL_FILE_RECV`、`STG_SIN_RATING`、STG_ の 11 表（SQL*Loader）。ほかに共通部品経由で `CTL_JOB_RUN`・`CTL_ERROR_LOG`、シェルが書くファイル 7 件（`40-dataflow.md` の 2.6） |
| 呼び出す外の部品 | 3 | `PKG_CTL_COMMON`（実行管理共通）、SQL*Loader（`sqlldr`）、外部表（`ORACLE_LOADER`） |

### 呼び出し関係

```mermaid
flowchart LR
  DS[day_start.sh] --> RP[run_plsql.sh]
  LS[load_sin.sh] --> RP
  JOB[JP1 の件数照合 4 ジョブ] --> RP
  RP --> SPD[PRC_SET_PROC_DATE]
  RP --> RUN[PKG_FILE_RECV_CHECK.RUN]
  RP --> SIN[PRC_STG_SIN_RATING_LOAD]
  RUN --> FL[FILE_LIST]
  RUN --> CS[COUNT_STG]
  SPD --> CC[PKG_CTL_COMMON]
  RUN --> CC
  SIN --> CC
  RW[recv_wait.sh]
  LD[load_cif / load_loan / load_acc] --> SQLLDR[sqlldr]
```

## 4. 処理の流れ

`PRC_SET_PROC_DATE`（`D01_010`、`day_start.sh` から `NEXT`）:

1. 今の処理日のカレンダーの行から翌営業日を取る。
2. 新しい処理日のカレンダーの行から前後の営業日と月末営業日フラグを取り、営業日でなければ止める。
3. 処理日付管理を更新し、月末営業日なら対象月を当月にする。確定する。
4. シェルが作業フォルダ `/cdwh/work/<処理日>` を作る。

`PKG_FILE_RECV_CHECK.RUN`（`D02_030`・`D03_030`・`D04_030`・`M02_030`）:

1. 群から照合するファイルの並びを決める。
2. ファイルごとに STG 表の処理日の行数を数え、受信ファイル管理のトレーラ件数と比べて、取込件数と照合結果を書く。
3. 全部を終えてから確定する。
4. 不一致か記録の無いファイルが 1 本でもあれば異常で止める。

`PRC_STG_SIN_RATING_LOAD`（`M02_020`、`load_sin.sh` から）:

1. シェルが CSV の行数を数えて受信ファイル管理に記録し、外部表の場所に写す。
2. 取込先を空にし、対象月で、顧客番号が 10 桁の数字で、債務者区分がマスタにある行だけを入れる。
3. 外れた行の数と行番号、0 件を警告のログに残し、確定する。
4. シェルが受信完了フラグを消す。

シェルだけの機能（`recv_wait.sh` の受信待ち、`load_cif.sh` などの SQL*Loader の取込）は `20-basic-design.md` の 3.4・3.5。

## 5. 知っておくべきこと

- 処理日の更新は流し直すとさらに 1 営業日進む。`D01_010` が処理日を確定した後にシェルで失敗した回を、そのまま流し直すと 1 日分が飛ぶ（`30-detail-design.md` の 5. の 1）。
- 自己査定結果の照合は、ファイルの全部の行の数と、対象月で検査に合った行の数を比べる。取込が警告で済ませた除外の行や、対象月以外の行が 1 行でもあると、件数照合は異常で止まる（同 5. の 2）。
- 受信完了フラグも受信ファイルも名前に日付が無い。前の日に日次終了まで流れずフラグが残ると、次の日は新しいファイルを待たずに前の日のファイルを取り込み、件数照合も通る（同 5. の 3）。
- SQL*Loader の制御ファイルが渡されていないので、STG_ の 11 表の項目、取り込み方、見出し・トレーラの扱いは分からない。件数照合の数え方が正しいかも、これ次第である（同 5. の 8）。
- `run_plsql.sh` は平文のパスワードで接続している（ウォレットを使わない）（同 5. の 4）。
- 取込のプロシージャは `TRUNCATE` で先に確定するので、取り込みでエラーになると `STG_SIN_RATING` は空のまま残る（`30-detail-design.md` の 3.5）。
- 月次の取込は 18:00 に始まり最大 180 分受信を待つので、19:30 の日次の処理日の更新と重なると、照合の処理日がずれると考えられる【推測】（同 5. の 7）。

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
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 3） |
