# PKG_PARTITION_UTIL 概要

> 対象: `PKG_PARTITION_UTIL`（パーティション操作共通）と `PRC_PURGE_HISTORY`（保存期間切れ削除）。棚卸しのまとまり 2「パーティション操作と保存期間切れ削除」。
> もとにした文書: `20-basic-design.md`、`30-detail-design.md`、`40-dataflow.md`。
> 表記: 【事実】/【推測】/【不明】/【データ】。

## 1. このパッケージは何をするか

日付で分けた表（パーティション表）について、表名と日付を受け取り、その日のパーティションを用意する、空にする、作業表と入れ替える、という 3 つの操作を、ほかのプログラムの部品として行います。もう 1 つの操作として、処理日から保存期間をさかのぼった日より前のパーティションを、切り捨ててから削除します。月に 1 回のジョブで動く `PRC_PURGE_HISTORY` が、パラメータの表（`CTL_PARAM` の群 `PURGE`）に登録された表と保存期間（例 `400D`、`13M`）を読み、表ごとにこの削除を呼びます。流した文と結果は、実行管理共通（`PKG_CTL_COMMON`）を通して、エラーログの表とログファイルに残ります。

## 2. 全体の中での位置

```mermaid
flowchart LR
  JP1["CDWH_MONTH_PURGE / JN_M06_PURGE<br/>ジョブ M06_010 パーティション削除"]
  SH["run_plsql.sh<br/>PL/SQL を呼ぶ共通のシェル"]
  PRM[("CTL_PARAM<br/>パラメータ 群 PURGE")]
  PD[("CTL_PROC_DATE<br/>処理日付管理")]
  PUR["PRC_PURGE_HISTORY<br/>保存期間切れ削除"]
  PU["PKG_PARTITION_UTIL<br/>パーティション操作共通"]
  OTH["ほかのまとまりの 8 本<br/>日次・月次の登録処理"]
  OPS(["運用ロール ROLE_CDWH_OPS<br/>手作業"])
  TGT[("日次・月次のパーティション表<br/>初期値では削除の対象 6 表")]
  LOG[("CTL_ERROR_LOG・ログファイル<br/>CTL_JOB_RUN<br/>PKG_CTL_COMMON 経由")]
  NEXT["M06_020 統計情報"]
  JP1 --> SH --> PUR
  PRM --> PUR
  PUR --> PU
  PD --> PU
  OTH --> PU
  OPS -.-> PU
  PU --> TGT
  PU --> LOG
  PUR --> LOG
  PUR --> NEXT
```

- いつ動くか: 削除は、`CDWH_MONTH_PURGE`（月次 保存期間切れ削除）の `M06_010` で月に 1 回、22:00（`sd=1,*5`。引き継ぎ資料は「毎月第 5 運用日」。`*5` の読み方は【不明】）。用意・切り捨て・交換は、呼ぶ側のジョブ（日次・月次）の中で動く。
- 前に動くもの: 削除の前に、処理日が `CTL_PROC_DATE` に入っていること（日次の処理日更新との前後は【不明】）。用意・切り捨て・交換は、呼ぶ側の処理の途中。
- 後に動くもの: `M06_020`（統計情報）。異常で終わったときは `R_JN_M06_PURGE`（異常通知）が動くと考えられる【推測】。

## 3. 構成

| 部品 | 数 | 中身 |
|---|---:|---|
| 公開サブプログラム | 4 | `ENSURE_PARTITION`（パーティションの確保）、`TRUNCATE_FOR`（パーティションの切り捨て）、`EXCHANGE_FOR`（パーティションの交換）、`TRUNCATE_OLD`（保存期間切れパーティションの削除） |
| 非公開サブプログラム | 2 | `DATE_LITERAL`（日付を `DATE 'YYYY-MM-DD'` の文字列にする）、`EXEC_DDL`（文を記録してから流す）。論理名は【不明】 |
| 単独のプロシージャ | 1 | `PRC_PURGE_HISTORY`（保存期間切れ削除） |
| パッケージ変数・定数 | 2 | 定数 `c_log_code`（`'PRT001'`）、例外 `e_no_partition`（ORA-02149）。値の変わる変数は無し |
| 読むテーブル・ファイル | 3 | `CTL_PARAM`（`PRC_PURGE_HISTORY`）、`CTL_PROC_DATE`（`GET_PROC_DATE` 経由）、辞書 `USER_TAB_PARTITIONS` |
| 書くテーブル・ファイル | — | 引数で指定された表のパーティション（ほかのまとまりから 8 表、削除は群 `PURGE` の行で決まり、初期値では 6 表）。表に行を登録・更新する文は無く、記録は `PKG_CTL_COMMON` が `CTL_ERROR_LOG`・`CTL_JOB_RUN`・ログファイルに書く |
| 呼び出す外の部品 | 1 | `PKG_CTL_COMMON`（`GET_PROC_DATE`、`LOG_ERROR`、`START_RUN`、`END_RUN`、`FAIL_RUN`） |

### 呼び出し関係

```mermaid
flowchart LR
  SH["run_plsql.sh"] --> PUR["PRC_PURGE_HISTORY"]
  PUR --> OLD["TRUNCATE_OLD"]
  OTH["ほかのまとまりの 8 本"] --> ENS["ENSURE_PARTITION"]
  OTH --> TRF["TRUNCATE_FOR"]
  OTH --> EXF["EXCHANGE_FOR"]
  ENS --> DL["DATE_LITERAL"]
  TRF --> DL
  EXF --> DL
  ENS --> EX["EXEC_DDL"]
  TRF --> EX
  EXF --> EX
  OLD --> EX
  EX --> LOG["PKG_CTL_COMMON.LOG_ERROR"]
  TRF --> LOG
  EXF --> LOG
  OLD --> LOG
  OLD --> GPD["PKG_CTL_COMMON.GET_PROC_DATE"]
  PUR --> RUN["PKG_CTL_COMMON.START_RUN / END_RUN / FAIL_RUN"]
  PUR --> LOG
```

## 4. 処理の流れ

`PRC_PURGE_HISTORY`（月次の削除）:

1. 実行の記録を始める。
2. `CTL_PARAM` の群 `PURGE` の行をキー（表名）の順に読み、値を数と単位（`D` 日 / `M` 月）に分けて検査する。おかしければ止める。
3. 表ごとに `TRUNCATE_OLD` を呼ぶ。
4. 行が 1 件も無ければ警告を記録する（止めない）。
5. 実行の記録を閉じる。エラーなら異常として閉じ、エラーを上げ直す。

`TRUNCATE_OLD`（1 表の削除）:

1. 処理日から保存期間をさかのぼって下限日を決める。
2. その表の、インターバルで作られたパーティションの名前と上限値を全部読む。
3. 上限値が下限日以前のパーティションを、切り捨ててから削除する。
4. 削除した数を記録する。

`ENSURE_PARTITION`・`TRUNCATE_FOR`・`EXCHANGE_FOR`（部品）:

1. 表名と日付（と作業表名）から文を組み立てる。
2. 文を記録してから流す。
3. パーティションが無いとき（`TRUNCATE_FOR`・`EXCHANGE_FOR`）は、記録だけして正常に戻る。

## 5. 知っておくべきこと

- 削除は DDL なので、1 文ごとに確定します。途中で止まっても、それまでに消したパーティションは戻りません。1 つの表で止まると、キーの順で後ろの表は処理されず、ジョブは異常で終わります（`30-detail-design.md` の 5. の #5）。
- 保存期間の値が `D` か `M` の 1 文字だけだと、検査をすり抜けて何も消さずに正常で終わります（5. の #1）。群 `PURGE` の行が無い、表名の綴りが違う、といったときも正常で終わります（5. の #6）。
- 保存期間は暦日・暦月で数え、処理日 − N 日の日から処理日までが残ります。削除は月 1 回なので、直前には 1 か月分ほど多く残ります【推測】（5. の #4）。
- `EXCHANGE_FOR` は、パーティションが無いと交換を省いて正常に戻り、呼ぶ側も正常で終わります（5. の #2）。
- 表名・作業表名は検査されずに文に連結され、持ち主 `CDWH` の権限で動きます【推測】。運用ロールはパッケージを直接呼べ、削除の対象を決める `CTL_PARAM` も書き換えられます（5. の #7）。
- 本番で削除の対象になる表は `CTL_PARAM` の値で決まり、入力からは分かりません。初期値には月次の 4 表（`DWH_LOAN_MONTH_END` など）が入っていません（5. の #8）。
- 引き継ぎ資料と `PRC_PURGE_HISTORY` の見出しは「切り捨てる」と書きますが、実際はパーティションを削除まで行います（5. の #3）。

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
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 2） |
