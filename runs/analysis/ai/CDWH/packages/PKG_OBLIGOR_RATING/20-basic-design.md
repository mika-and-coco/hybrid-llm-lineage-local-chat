# PKG_OBLIGOR_RATING 基本設計書（まとまり 12「債務者区分と引当」）

> 対象: `PKG_OBLIGOR_RATING`、`PKG_MRT_PROVISION_BASE`、`PRC_MRT_OBLIGOR_MIGRATION`。
> もとにした文書: `30-detail-design.md`、`40-dataflow.md`、`01-inventory.md`。詳しい根拠は各文書にある。
> 表記: 【事実】/【推測】/【不明】/【データ】。

## 1. 機能の一覧

| 機能 ID | 機能の名前 | 何をするか（1〜2 文） | 入口のサブプログラム | 呼ぶジョブ | 詳細設計書の節 |
|---|---|---|---|---|---|
| F1 | 債務者区分判定 | 月末残高にいる顧客ごとに、自己査定結果（無ければ前月の区分、それも無ければ正常先）に三月以上延滞・条件緩和の補正をかけて、月末基準の債務者区分を作る | `PKG_OBLIGOR_RATING.RUN`（入口）。部品は `BUILD_RATING`（債務者区分の作成） | `M02_040`（債務者区分） | 3.1、3.2 |
| F2 | 引当基礎集計 | 債務者ごとに債権額・保全額・未保全額を集め、債務者区分の引当率を掛けて引当額を求める | `PKG_MRT_PROVISION_BASE.RUN`（入口）。部品は `BUILD_BASE`（引当基礎の作成） | `M02_050`（引当基礎） | 3.3、3.4 |
| F3 | 債務者区分遷移集計 | 前月と当月の債務者区分の組み合わせごとに、先数と当月の債権額を数える | `PRC_MRT_OBLIGOR_MIGRATION`（単独プロシージャ） | `M02_060`（区分遷移） | 3.5 |

機能 ID は、F1・F2 を仕様部の順（各パッケージの公開サブプログラムは `RUN` の 1 本だけ）、F3 を単独プロシージャとして続けて付けた。

## 2. 起動のされ方

| 機能 | ジョブネット / ジョブ | いつ | 起動シェル | 渡る引数（JP1 → シェル → PL/SQL） | 先行ジョブ |
|---|---|---|---|---|---|
| F1 | `CDWH_MONTH_RPT`（月次 当局向け報告・経営月報）/ `JN_M02_RATING`（債務者区分・引当基礎）/ `M02_040` | ルートが `sd=1,*3; st=1,18:00;`、1 か月ごと。`*3` の読み方は【不明】（引き継ぎ資料による「毎月の第 3 運用日」）。`JN_M02_RATING` は先行が無く、ルートの開始とともに動くと考えられる【推測】 | `run_plsql.sh` | `prm="PKG_OBLIGOR_RATING"`、`env="JOB_ID=M02_040"` → `PKG_OBLIGOR_RATING.RUN('M02_040')` | `M02_030`（件数照合）。その前に `M02_010`（受信待ち）・`M02_020`（自己査定取込） |
| F2 | 同 / `M02_050` | F1 の後 | `run_plsql.sh` | `prm="PKG_MRT_PROVISION_BASE"`、`env="JOB_ID=M02_050"` → `PKG_MRT_PROVISION_BASE.RUN('M02_050')` | `M02_040` |
| F3 | 同 / `M02_060` | F1 の後。F2 と同時に動く可能性がある | `run_plsql.sh` | `prm="PRC_MRT_OBLIGOR_MIGRATION"`、`env="JOB_ID=M02_060"` → `PRC_MRT_OBLIGOR_MIGRATION('M02_060')` | `M02_040` |

- 対象月は引数では渡らず、3 本とも `CTL_PROC_DATE.PROC_MONTH`（月次処理の対象月（月初日））から取る。この値は月末営業日に当月の月初日へ進み、次の月末営業日まで変わらないので、翌月の第 3 運用日に流れると前月が対象月になる【推測】（`*3` を第 3 運用日と読んだ場合。30-detail-design.md の 3.2）。
- 根拠: `jobnet/CDWH_MONTH_RPT.txt:11-13,20-111`、`shell/run_plsql.sh:31-57`、棚卸しの 2.3・3.。

## 3. 機能ごとの設計

### 3.1 F1 債務者区分判定

- **目的**: 引当や当局向け報告の土台になる、月末基準の債務者区分（補正後）を作る。
- **入力**:
  - `STG_SIN_RATING`（自己査定結果（取込））: 当月の自己査定の区分と査定日。
  - `DWH_LOAN_MONTH_END`（貸出月末残高）: 対象にする顧客と、三月以上延滞フラグ・条件変更フラグ。
  - `DWH_OBLIGOR_RATING`（債務者区分（月次））の前月分: 自己査定が無い先が引き継ぐ区分。
  - `CTL_PROC_DATE`（処理日付管理）: 処理日と対象月。
  - 引数 `p_job_id`: 実行の記録に書くジョブ ID。
- **処理の概要**:
  1. 実行の記録を始め、処理日と対象月を取る。
  2. `DWH_OBLIGOR_RATING` の対象月のパーティションを確保し、空にする（この時点で確定する）。
  3. 当月の自己査定結果の行数を入力件数として数える。
  4. 当月の月末残高にいる顧客ごとに、補正前の区分を「自己査定 → 前月の区分 → 正常先」の順で決める。
  5. 補正前が正常先・その他要注意先で、三月以上延滞か条件緩和（貸出の条件変更フラグ）がある先を要管理先にし、補正理由を付ける。
  6. 1 先 1 行で登録して確定し、実行の記録を閉じる。
- **出力**: `DWH_OBLIGOR_RATING` の対象月のパーティション。月末残高にいる顧客 1 先 1 行。項目は `40-dataflow.md` の 2.1。実行の記録とログは 2.4〜2.6。
- **主な業務の規則**: 補正前の区分の決め方、補正の条件、補正理由の順は `30-detail-design.md` の 3.1 の表 A・B・C。自己査定が無い先は前月の「補正後」の区分を引き継ぐ（30-detail-design.md の 5. の #5）。条件緩和の判定には自己査定の条件緩和区分を使わない（同 #6）。
- **前提と後続**: 先に、`CDWH_MONTH_END` の `M01_010`（貸出月末残高確定）で対象月の `DWH_LOAN_MONTH_END` が、`M02_020` で当月の `STG_SIN_RATING` ができていること。前月の `DWH_OBLIGOR_RATING` は前月の実行で作られる。`CDWH_MONTH_END` の終わりは JP1 の定義では待たない（30-detail-design.md の 5. の #13）。後続は F2、F3、`JN_M04_RPT_REG` の `M04_010`（`PKG_RPT_RISK_LOAN`（リスク管理債権作成（当局向け）））、日次の `D09_040`（`PRC_MRT_ANALYTICS_MASK`（分析用顧客の作成（マスク））。最新の月を読む）、翌月の F1。

### 3.2 F2 引当基礎集計

- **目的**: 債務者ごとの債権額・保全額・未保全額と引当額を、当局向け報告の基礎として作る。
- **入力**:
  - `DWH_LOAN_MONTH_END`: 貸出ごとの元金残高と未収利息（債権額）。
  - `DWH_COLLATERAL_ALLOC`（保全配分（月次））: 貸出ごとの担保・保証の充当額（保全額）。
  - `DWH_OBLIGOR_RATING` の当月分: 債務者区分（F1 の結果）。
  - `MST_PROVISION_RATE`（引当率マスタ）: 区分ごとの引当率と算定基礎（対象月の末日に有効な行）。
  - `CTL_PROC_DATE`、引数 `p_job_id`: F1 と同じ。
- **処理の概要**:
  1. 実行の記録を始め、処理日と対象月を取る。
  2. `MRT_PROVISION_BASE_M` の対象月のパーティションを確保し、空にする（この時点で確定する）。
  3. 月末残高の貸出の数と債務者の数を数える。
  4. 貸出ごとに債権額・保全額・未保全額を求め、債務者区分（無ければ正常先）に当たる引当率を当てる。
  5. 算定基礎が債権額の区分は債権額に、それ以外は未保全額に率を掛け、貸出ごとに四捨五入して引当額にする。
  6. 債務者ごとに合計して 1 行にし、登録する。
  7. 引当率が当たらずに落ちた債務者があれば警告を残す。確定して実行の記録を閉じる。
- **出力**: `MRT_PROVISION_BASE_M` の対象月のパーティション。引当率が当たる債務者 1 先 1 行。項目は `40-dataflow.md` の 2.2。警告は 2.5・2.6。
- **主な業務の規則**: 計算の順と丸めは `30-detail-design.md` の 3.3 の「業務の規則」1〜6。どの区分を債権額で計算するかはマスタの算定基礎で決まる。引当率の列が小数 2 桁であること（30-detail-design.md の 5. の #1）、丸め方と計算の単位が引き継ぎ資料と違うこと（同 #2・#3）、率が当たらない債務者は警告だけで落ちること（同 #9）に注意。
- **前提と後続**: 先に F1 と、`CDWH_MONTH_END` の `M01_020`（保全配分）が終わっていること。後続は `JN_M04_RPT_REG` の `M04_020`（`PRC_RPT_SELF_ASSESS`（自己査定集計作成（当局向け）））と `M04_050`（`PRC_RPT_PROVISION`（引当金算定基礎作成））。`JN_M04_RPT_REG` とは `ar=` で結ばれていない（同 #13）。

### 3.3 F3 債務者区分遷移集計

- **目的**: 前月から当月に、どの区分からどの区分へ何先・いくらの債権が移ったかを数える。
- **入力**:
  - `DWH_OBLIGOR_RATING` の前月分と当月分: 区分の組み合わせ。
  - `DWH_LOAN_MONTH_END` の当月分: 先ごとの債権額。
  - `CTL_PROC_DATE`、引数 `p_job_id`: F1 と同じ。
- **処理の概要**:
  1. 実行の記録を始め、処理日・対象月・前月を取る。
  2. `MRT_OBLIGOR_MIGRATION_M` の対象月の行を消す（確定はまだしない）。
  3. 前月・当月の区分の行数を入力件数として数える。
  4. 前月と当月の区分を顧客で突き合わせ、前月に無い先は遷移元 `'00'`、当月に無い先は遷移先 `'99'` とする。
  5. 組み合わせごとに先数と当月の債権額の合計を出して登録する。
  6. 消したことと登録したことをまとめて確定し、実行の記録を閉じる。
- **出力**: `MRT_OBLIGOR_MIGRATION_M` の対象月の行。区分の組み合わせ 1 組 1 行。項目は `40-dataflow.md` の 2.3。
- **主な業務の規則**: `30-detail-design.md` の 3.5 の表。区分は補正後の区分を使う。遷移先 `'99'` の先の債権額は 0。
- **前提と後続**: 先に F1 が終わっていること（前月分は前月の実行）。後続のプログラムは入力の中に無く、分析ロールが参照する（`ddl/08_grant.sql:21`）。

## 4. データ

### 4.1 機能とデータの対応

| 機能 | `STG_SIN_RATING` | `DWH_LOAN_MONTH_END` | `DWH_COLLATERAL_ALLOC` | `MST_PROVISION_RATE` | `DWH_OBLIGOR_RATING` | `MRT_PROVISION_BASE_M` | `MRT_OBLIGOR_MIGRATION_M` | `CTL_PROC_DATE` | `CTL_JOB_RUN` | `CTL_ERROR_LOG` |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | R | R | — | — | R（前月）、D（対象月のパーティションの切り捨て）、C | — | — | R | C、U | C |
| F2 | — | R | R | R | R（当月） | D（対象月のパーティションの切り捨て）、C | — | R | C、U | C |
| F3 | — | R | — | — | R（前月・当月） | — | D、C | R | C、U | C（異常のとき） |

`CTL_JOB_RUN`・`CTL_ERROR_LOG` と、ログファイル `/cdwh/log/cdwh_<処理日>.log` への書き込みは、`PKG_CTL_COMMON`（実行管理共通）を通して行う。F1・F2 の `CTL_ERROR_LOG` への記録には、`PKG_PARTITION_UTIL`（パーティション操作共通）が実行した文の記録（重要度 `'I'`）を含む。

### 4.2 使うテーブルとファイル

| 名前 | 論理名 | 役割 | 主キー・一意制約 | DDL・レイアウト |
|---|---|---|---|---|
| `STG_SIN_RATING` | 自己査定結果（取込） | F1 の入力 | 無し | `ddl/03_stg.sql:329-340` |
| `DWH_LOAN_MONTH_END` | 貸出月末残高 | F1〜F3 の入力 | `BASE_MONTH`、`LOAN_NO`（月のパーティション） | `ddl/04_dwh.sql:501-524` |
| `DWH_COLLATERAL_ALLOC` | 保全配分（月次） | F2 の入力 | `BASE_MONTH`、`LOAN_NO`、`ALLOC_KBN`、`SOURCE_NO`（月のパーティション） | `ddl/04_dwh.sql:545-559` |
| `MST_PROVISION_RATE` | 引当率マスタ | F2 の入力 | `OBLIGOR_CLASS`、`APPLY_FROM`。外部キー `OBLIGOR_CLASS` → `MST_OBLIGOR_CLASS` | `ddl/01_mst.sql:103-112` |
| `DWH_OBLIGOR_RATING` | 債務者区分（月次） | F1 の出力。F1（前月）・F2・F3 の入力 | `BASE_MONTH`、`CUST_NO`（月のパーティション）。外部キー `OBLIGOR_CLASS` → `MST_OBLIGOR_CLASS` | `ddl/04_dwh.sql:469-486` |
| `MRT_PROVISION_BASE_M` | 引当基礎集計 | F2 の出力 | `BASE_MONTH`、`CUST_NO`（月のパーティション） | `ddl/05_mrt.sql:97-113` |
| `MRT_OBLIGOR_MIGRATION_M` | 債務者区分遷移 | F3 の出力 | `BASE_MONTH`、`FROM_CLASS`、`TO_CLASS`（パーティションなし） | `ddl/05_mrt.sql:128-139` |
| `CTL_PROC_DATE` | 処理日付管理 | 処理日・対象月 | `SYSTEM_ID` | `ddl/02_ctl.sql:8-17` |
| `CTL_JOB_RUN` | 実行管理 | 実行の記録 | `RUN_ID` | `ddl/02_ctl.sql:27-39` |
| `CTL_ERROR_LOG` | エラーログ | 警告・異常・実行した文の記録 | `LOG_ID`。外部キー `RUN_ID` → `CTL_JOB_RUN` | `ddl/02_ctl.sql:95-106` |
| `/cdwh/log/cdwh_<処理日>.log` | — | 警告・異常・実行した文の記録（ファイル） | — | `40-dataflow.md` の 2.6 |

## 5. 外とのつながり

| 相手 | 向き（呼ぶ / 受け取る / 渡す） | 何を | 根拠 |
|---|---|---|---|
| `PKG_CTL_COMMON`（実行管理共通） | 呼ぶ | `START_RUN`（実行開始）、`GET_PROC_DATE`（処理日）、`GET_PROC_MONTH`（月次の対象月）、`END_RUN`（正常終了）、`FAIL_RUN`（異常終了（エラーログにも残す））、`LOG_ERROR`（エラーログ（表とログファイルの両方に書く））（F2 の警告） | `plsql/pkg_obligor_rating.sql:152-154,170,174`、`plsql/pkg_mrt_provision_base.sql:134-136,155,165,169`、`plsql/prc_mrt_obligor_migration.sql:27-29,105,109` |
| `PKG_PARTITION_UTIL`（パーティション操作共通） | 呼ぶ | `ENSURE_PARTITION`（パーティションの確保）、`TRUNCATE_FOR`（パーティションの切り捨て）（F1・F2） | `plsql/pkg_obligor_rating.sql:157-158`、`plsql/pkg_mrt_provision_base.sql:139-140` |
| `run_plsql.sh`（ジョブから PL/SQL のプログラムを呼ぶ共通のシェル） | 受け取る | 呼び出し（`p_job_id`）。終了コードを JP1 に返す | `shell/run_plsql.sh:45-91` |
| ディレクトリオブジェクト `DIR_CDWH_LOG`（`/cdwh/log`） | 渡す（`PKG_CTL_COMMON.LOG_ERROR` が書く） | ログファイル `cdwh_<処理日>.log` | `ddl/00_directory.sql:12`、`plsql/pkg_ctl_common.sql:234-243` |
| DB リンク | — | 無し | — |

## 6. エラーの扱い

### 6.1 終了コードの伝わり方

| 機能 | PL/SQL の例外 | sqlplus の終了コード | シェルの戻り値 | JP1 の判定 | 途切れている所 |
|---|---|---|---|---|---|
| F1・F2・F3 | すべての例外を `WHEN OTHERS` で受け、`ROLLBACK` → `FAIL_RUN` → `RAISE` で上げ直す | 8（`WHENEVER SQLERROR EXIT 8 ROLLBACK`） | 接続エラーの文字がログにあれば 12、それ以外は 8 | `wth=0; tho=4;` で異常。後続は動かず、`R_JN_M02_RATING`（異常通知）が動くと考えられる【推測】 | 無し（例外は上げ直される） |
| F1・F2・F3（実行の記録を始められないとき） | `START_RUN` は例外を出さず NULL を返す。その後の登録で `INS_RUN_ID` の `NOT NULL` 違反になり、上の行と同じ経路で上がる | 8 | 8 | 異常 | 実行の記録は残らない（30-detail-design.md の 5. の #4） |
| F2（引当率が当たらない債務者があるとき） | 例外にならない。警告 `PRV001` を記録するだけ | 0 | 0 | 正常 | 警告は JP1 に伝わらない（30-detail-design.md の 5. の #9） |
| F1・F2・F3（記録の失敗） | `END_RUN`・`FAIL_RUN`・`LOG_ERROR` の失敗は例外にならず、`DBMS_OUTPUT` に出すだけ | 変わらない | 変わらない | 変わらない | 記録の失敗は `run_plsql.sh` のログファイルにだけ残る |

根拠: 30-detail-design.md の 3.2・3.4・3.5 の「エラーのときの動き」、`shell/run_plsql.sh:63-91`、`jobnet/CDWH_MONTH_RPT.txt:82-84,95-97,108-110`。

### 6.2 エラーメッセージとログ

| 出す所 | 番号・メッセージ | どんなとき | 出力先 |
|---|---|---|---|
| `PKG_MRT_PROVISION_BASE.RUN` | `PRV001`（重要度 `'W'`）「引当率が見つからない債務者区分があります。対象外の債務者数=<数>」、対象キー「BASE_MONTH=<YYYYMM>」 | 登録した債務者の数が月末残高の債務者の数より少ないとき | `CTL_ERROR_LOG`、`/cdwh/log/cdwh_<処理日>.log` |
| 3 本の例外部（`FAIL_RUN`） | `ORA-nnnnn`（メッセージの先頭 9 文字）または `FAIL`（重要度 `'E'`）、メッセージは `SQLERRM` | 例外のとき | `CTL_JOB_RUN.MESSAGE`、`CTL_ERROR_LOG`、`/cdwh/log/cdwh_<処理日>.log` |
| `PKG_PARTITION_UTIL`（F1・F2） | `PRT001`（重要度 `'I'`）、実行する文、または「パーティションなし（切り捨て省略）」 | パーティションを確保・切り捨てるたび | `CTL_ERROR_LOG`、`/cdwh/log/cdwh_<処理日>.log` |
| `PKG_CTL_COMMON.GET_PROC_DATE`・`GET_PROC_MONTH` | -20001「CTL_PROC_DATE に SYSTEM_ID=CDWH の行がありません」 | 処理日付管理の行が無いとき | 例外として上がり、上の `FAIL_RUN` の行になる |
| `run_plsql.sh` | 開始・正常終了・異常終了・接続エラーのメッセージ | 毎回 | `/cdwh/log/shell_<日付>.log`（`log_msg`）、`sqlplus` の出力は `/cdwh/log/<プログラムID>_YYYYMMDD_HHMMSS.log` |

## 7. 止まったときと再実行

| 機能 | 途中で止まったときに確定している範囲 | そのまま流し直したときに起きること |
|---|---|---|
| F1 | 対象月のパーティションを空にしたこと（DDL の暗黙の確定）。登録は取り消され、対象月は空のまま残る。実行の記録・ログは残る | 対象月のパーティションを空にしてから作り直す。入力が同じなら同じ行ができる。F2・F3・`JN_M04_RPT_REG`・翌月の F1 は自動では流し直されない【推測】 |
| F2 | F1 と同じ（対象月のパーティションは空のまま。止まる前に出た警告は残る） | 対象月のパーティションを空にしてから作り直す。その時点の区分・保全配分・引当率で作られる |
| F3 | 何も確定していない（`DELETE` も取り消され、対象月の行は流す前のまま）。実行の記録・ログは残る | 対象月の行を消してから作り直す。入力が同じなら同じ行ができる |

再実行の正しい手順（後続をどこまで流し直すか）はソースから決められない（30-detail-design.md の 5. の #14）。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 12） |
