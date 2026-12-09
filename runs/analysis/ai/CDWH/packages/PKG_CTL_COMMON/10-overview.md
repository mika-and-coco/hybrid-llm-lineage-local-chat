# PKG_CTL_COMMON 概要

> 対象: まとまり 1「実行管理共通」`PKG_CTL_COMMON`（`plsql/pkg_ctl_common.sql`、258 行）。
> もとにした文書: `20-basic-design.md`、`30-detail-design.md`、`40-dataflow.md`。

## 1. このパッケージは何をするか

`PKG_CTL_COMMON`（実行管理共通）は、CDWH のほぼすべてのプログラムが使う共通の部品である。処理日付管理とパラメータの表から、その日の処理日・月次の対象月・業務パラメータを読んで返す。あわせて、プログラムの実行ごとに開始・正常終了・異常終了を実行管理の表に記録し、情報・警告・エラーをエラーログの表とログファイルに残す。記録の部品は呼び出し元とは別に確定し、失敗しても例外を出さないので、記録が書けないことで本処理は止まらない（その代わり、記録が欠けることがある）。

## 2. 全体の中での位置

```mermaid
flowchart LR
  JP1[JP1 のジョブ 45 本<br/>CDWH_DAILY ほか 4 ジョブネット]
  SH[run_plsql.sh<br/>PL/SQL のプログラムを呼ぶ共通のシェル]
  PG[各プログラム 40 ファイル<br/>PKG_ 8 本・PRC_ 32 本]
  PU[PKG_PARTITION_UTIL<br/>パーティション操作共通]
  CTL[PKG_CTL_COMMON<br/>実行管理共通]
  SPD[PRC_SET_PROC_DATE<br/>処理日付更新]
  PD[(CTL_PROC_DATE<br/>処理日付管理)]
  PR[(CTL_PARAM<br/>パラメータ)]
  JR[(CTL_JOB_RUN<br/>実行管理)]
  EL[(CTL_ERROR_LOG<br/>エラーログ)]
  LF[/cdwh_処理日.log<br/>エラーログファイル/]
  DE[day_end.sh D11_050<br/>日次終了確認]
  JP1 --> SH --> PG --> CTL
  PU --> CTL
  SPD --> PD
  PD --> CTL
  PR --> CTL
  CTL --> JR
  CTL --> EL
  CTL --> LF
  JR --> DE
```

- いつ動くか: 単独では動かない。各プログラムの最初（実行開始）、途中（処理日・対象月・パラメータの取得、エラーログ）、最後（正常終了）、例外部（異常終了）で呼ばれる（`20-basic-design.md` の 2.）。
- 前に動くもの: `PRC_SET_PROC_DATE`（処理日付更新。ジョブ `D01_010` 処理日更新）が処理日付管理を進めておく。パラメータは導入用の `00_param.sql` で入れ、ジョブからは流れない。
- 後に動くもの: `day_end.sh`（日次終了。ジョブ `D11_050` 日次終了確認）が、実行管理の処理日の行のうち正常でないものを数える。エラーログの表とファイルは運用担当が見る。ログファイルは `purge_log.sh`（ログ削除）が 90 日で消す。

## 3. 構成

| 部品 | 数 | 中身 |
|---|---:|---|
| 公開サブプログラム | 7 | `GET_PROC_DATE`（処理日）、`GET_PROC_MONTH`（月次の対象月）、`GET_PARAM`（パラメータ）、`START_RUN`（実行開始）、`END_RUN`（正常終了）、`FAIL_RUN`（異常終了（エラーログにも残す））、`LOG_ERROR`（エラーログ（表とログファイルの両方に書く）） |
| 非公開サブプログラム | 0 | 無し |
| パッケージ変数・定数 | 4 | 定数 `c_system_id`（`'CDWH'`）、`c_log_dir`（`'DIR_CDWH_LOG'`）。変数 `g_run_id`、`g_program_id`（セッションで最後に開始した実行の実行 ID とプログラム ID） |
| 読むテーブル・ファイル | 2 | `CTL_PROC_DATE`（処理日付管理）、`CTL_PARAM`（パラメータ） |
| 書くテーブル・ファイル | 4 | `CTL_JOB_RUN`（実行管理）、`CTL_ERROR_LOG`（エラーログ）、`/cdwh/log/cdwh_<処理日>.log`（エラーログファイル【推測】）、`/cdwh/log/<プログラムID>_<日時>.log`（プログラム実行ログ【推測】。失敗したときの `DBMS_OUTPUT` の行） |
| 呼び出す外の部品 | 4 | シーケンス `SEQ_CTL_RUN_ID`・`SEQ_CTL_LOG_ID`、組み込みの `UTL_FILE`（ファイル書き出し）・`DBMS_OUTPUT`（`sqlplus` への出力） |

### 呼び出し関係

```mermaid
flowchart LR
  SH[run_plsql.sh] --> PG[各プログラム 40 ファイル]
  PG --> GD[GET_PROC_DATE]
  PG --> GM[GET_PROC_MONTH]
  PG --> GP[GET_PARAM]
  PG --> SR[START_RUN]
  PG --> ER[END_RUN]
  PG --> FR[FAIL_RUN]
  PG --> LE[LOG_ERROR]
  PU[PKG_PARTITION_UTIL] --> GD
  PU --> LE
  SR --> GD
  FR --> LE
  LE --> GD
  LE --> UF[UTL_FILE]
```

## 4. 処理の流れ

`GET_PROC_DATE`・`GET_PROC_MONTH`:
1. 処理日付管理から、システム `CDWH` の処理日（または対象月）を読む。
2. 返す。行が無ければ -20001 で止める。

`GET_PARAM`:
1. パラメータの表から、群とキーの合う値を読む。
2. 返す。行が無ければ ORA-01403 がそのまま上がる。

`START_RUN`:
1. セッションにプログラム ID を覚える。
2. 新しい実行 ID で、実行管理に状態「実行中」の行を足し、すぐに確定する。
3. 実行 ID を覚えて返す。失敗したら NULL を返す（止めない）。

`END_RUN`:
1. 実行管理の行を状態「正常」にし、終了日時と件数を入れ、すぐに確定する。失敗しても止めない。

`FAIL_RUN`:
1. 実行管理の行を状態「異常」にし、メッセージを入れ、すぐに確定する。
2. メッセージの先頭から `ORA-` の番号（無ければ `FAIL`）をエラーコードにして、`LOG_ERROR` を重要度 `E` で呼ぶ。失敗しても止めない。

`LOG_ERROR`:
1. 実行 ID（無ければセッションのもの）とプログラム ID（セッションのもの）を決める。
2. エラーログの表に 1 行足して確定する。
3. `cdwh_<処理日>.log` に 1 行追記する。どちらが失敗しても止めない。

## 5. 知っておくべきこと

- 記録の部品（`START_RUN`・`END_RUN`・`FAIL_RUN`・`LOG_ERROR`）は、呼び出し元とは別に確定する自律トランザクションで、失敗しても例外を出さない。失敗は `sqlplus` の出力ファイルにしか出ない（`30-detail-design.md` の 3.4〜3.7）。
- `START_RUN` が失敗すると NULL を返し、本処理はそのまま続く。この実行の行は実行管理に残らず、日次終了確認でも見えない（`30-detail-design.md` の 5. の #2）。
- 流し直すと実行管理の行が増えるだけで、前の「異常」の行は残る。日次終了確認は処理日の行を数えるので、流し直しが正常に終わっても異常で終わる（`30-detail-design.md` の 5. の #1）。
- 実行管理の処理日は、`START_RUN` を呼んだ時点で確定している処理日である。処理日を進める `PRC_SET_PROC_DATE` の実行の行は、前の処理日の行になる（`30-detail-design.md` の 5. の #3）。
- `LOG_ERROR` は実行 ID を渡されなければセッションの実行 ID を使い、プログラム ID はいつもセッションのもの（無ければ `UNKNOWN`）を使う。`PKG_PARTITION_UTIL` はこれに頼っている（`30-detail-design.md` の 3.7）。
- ログファイルの名前の日付は処理日で、同じ処理日のすべてのプログラムが同じファイルに追記する。同時に動くジョブが書いたときの動きは【不明】（`30-detail-design.md` の 5. の #5）。
- 表とファイルで切り詰め方が違い、ファイルでは対象キーの改行を置き換えない（`30-detail-design.md` の 5. の #7）。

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
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 1「実行管理共通」） |
