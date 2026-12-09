# DWH_DEPOSIT 概要

> 対象: まとまり 6「預金の統合」。`PRC_DWH_DEPOSIT_BALANCE`（預金残高日次反映）、`PRC_DWH_DEPOSIT_TXN`（入出金明細蓄積）。
> もとにした文書: `20-basic-design.md`、`30-detail-design.md`、`40-dataflow.md`。

## 1. このパッケージは何をするか

このまとまりは、パッケージではなく単独のプロシージャ 2 本である。勘定系から毎日届く預金残高と入出金明細を、取り込み用の表（受信）から受け取り、DWH の表に入れる。預金残高は、解約日の無い口座だけを、処理日の分として入れ直す（その日の分を切り捨ててから入れる）。入出金明細は、同じキーの明細を消してから積み上げ、取引金額が数値でない明細は入れずにエラーログに残す。入れた預金残高は、日次・月次の集計（督促対象、顧客別与信残高、店別KPI）が読む。

## 2. 全体の中での位置

```mermaid
flowchart LR
  J[JP1 JN_D07_DWH_ACC 預金統合<br/>D07_010 / D07_020] --> SH[run_plsql.sh]
  LA[load_acc.sh<br/>勘定系ファイル取込 D04_020] --> SB[(STG_ACC_BALANCE<br/>預金残高（受信）)]
  LA --> ST[(STG_ACC_TXN<br/>入出金明細（受信）)]
  SH --> BAL[PRC_DWH_DEPOSIT_BALANCE<br/>預金残高日次反映]
  SH --> TXN[PRC_DWH_DEPOSIT_TXN<br/>入出金明細蓄積]
  SB --> BAL
  ST --> TXN
  BAL --> DB[(DWH_DEPOSIT_BALANCE<br/>預金残高日次)]
  TXN --> DT[(DWH_DEPOSIT_TXN<br/>入出金明細)]
  TXN --> EL[(CTL_ERROR_LOG<br/>エラーログ)]
  DB --> MRT[PRC_MRT_COLLECTION_LIST・<br/>PRC_MRT_CUSTOMER_EXPOSURE・<br/>PRC_MRT_BRANCH_KPI]
```

- いつ動くか: 日次バッチ `CDWH_DAILY`（日次バッチ 融資・延滞管理）の中で、毎日（19:30 開始のジョブネットの途中。実際の実行日はカレンダーが渡されていないので【不明】）。2 本は同時に動く可能性がある。
- 前に動くもの: `JN_D04_RECV_ACC`（勘定系ファイル受信・取込。取込と件数照合）と `JN_D05_DWH_CUST`（顧客統合）。
- 後に動くもの: `JN_D08_DELINQ`（延滞計算）。異常終了すると後続は動かない。

## 3. 構成

| 部品 | 数 | 中身 |
|---|---:|---|
| 公開サブプログラム | 0 | パッケージではない。単独のプロシージャが 2 本（`PRC_DWH_DEPOSIT_BALANCE`、`PRC_DWH_DEPOSIT_TXN`） |
| 非公開サブプログラム | 0 | — |
| パッケージ変数・定数 | 0 | パッケージ変数は無い。プロシージャの中の定数は 6（`c_program_id` 2、`c_table_name`、`c_err_code`、`c_err_msg`、`c_log_max`）（`30-detail-design.md` の 2.） |
| 読むテーブル・ファイル | 3 | `STG_ACC_BALANCE`、`STG_ACC_TXN`、`CTL_PROC_DATE`（処理日付管理。部品経由） |
| 書くテーブル・ファイル | 5 | `DWH_DEPOSIT_BALANCE`、`DWH_DEPOSIT_TXN`、`CTL_ERROR_LOG`（直接と部品経由）、`CTL_JOB_RUN`（実行管理。部品経由）、`/cdwh/log/cdwh_<処理日>.log`（エラーログファイル【推測】。部品経由） |
| 呼び出す外の部品 | 2 | `PKG_CTL_COMMON`（実行管理共通）、`PKG_PARTITION_UTIL`（パーティション操作共通） |

### 呼び出し関係

```mermaid
flowchart LR
  SH[run_plsql.sh] --> BAL[PRC_DWH_DEPOSIT_BALANCE]
  SH --> TXN[PRC_DWH_DEPOSIT_TXN]
  BAL --> CC[PKG_CTL_COMMON<br/>START_RUN・GET_PROC_DATE・END_RUN・FAIL_RUN]
  TXN --> CC
  TXN --> LE[PKG_CTL_COMMON.LOG_ERROR]
  BAL --> PU[PKG_PARTITION_UTIL<br/>ENSURE_PARTITION・TRUNCATE_FOR]
  PU --> LE
  CC --> LE
```

## 4. 処理の流れ

`PRC_DWH_DEPOSIT_BALANCE`（預金残高日次反映）:

1. 実行の開始を記録し、処理日を取り、受け取った当日分を数える。
2. 預金残高日次の処理日のパーティションを用意して、切り捨てる（ここで確定する）。
3. 解約日の無い口座を 1 口座 1 行で入れ、確定する。
4. 正常終了を記録する。エラーなら取り消して異常終了を記録し、エラーを返す。

`PRC_DWH_DEPOSIT_TXN`（入出金明細蓄積）:

1. 実行の開始を記録し、処理日を取り、受け取った当日分を数える。
2. 当日分と同じキーの明細を消し、取引金額が数値の明細を入れる。
3. 取引金額が数値でない明細をエラーログに記録し、ここまでを一度に確定する。
4. 除外があれば、先頭 100 件と件数をエラーログファイルにも出す。
5. 正常終了を記録する。エラーなら取り消して異常終了を記録し、エラーを返す。

## 5. 知っておくべきこと

- 預金残高は、処理日のパーティションを切り捨ててから入れる。切り捨ては取り消せないので、途中で止まるとその日の分は空のまま残る。同じ処理日で流し直せば入れ直せる（`30-detail-design.md` の 3.1）。
- 入出金明細は、取引金額が数値でない明細があってもジョブは正常で終わる。除外は実行の記録の件数に出ず、エラーログ（重要度 W、コード TXN001）を見ないと分からない（`30-detail-design.md` の 5. の #4）。
- 除外の先頭 100 件は、エラーログの表に 2 回入る（見出しのコメントは「ログファイルにも出す」）（同 #1。不具合の可能性）。
- 除外の記録の対象キーに、口座番号と相手先名がそのまま入る。エラーログは運用ロールが読める（同 #3）。
- 取引後残高・取引日・預金残高は検査せずに変換するので、変換できない値が 1 件でもあると、その日の分の全部が異常終了になる（同 #5・#6・#7）。
- 実行の記録を始める部品が失敗すると、本処理が「登録実行ID が空」のエラーで止まり、実行の記録にも残らない（同 #2。不具合の可能性）。
- 入出金明細を読む処理は入力の中に無い（`01-inventory.md` の 7.）。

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
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 6「預金の統合」） |
