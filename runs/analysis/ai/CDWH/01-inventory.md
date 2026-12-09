# CDWH 棚卸し

> 対象: `input/CDWH/` の 99 ファイル（うち `scan/` の 20 ファイルは照合にだけ使い、根拠にしない）。根拠は「ファイル名:行番号」。
> 表記: 【事実】ソースに書いてあること / 【推測】ソースから推した判断 / 【不明】ソースから決められないこと / 【データ】サンプルデータから分かったこと。
> モード: マルチ（パッケージ 10 本 1,981 行に、単独プロシージャ 32 本 3,391 行を加えた 5,372 行（`plsql/` 全体では初期値・権限の SQL を含めて 5,609 行）が 5,000 行を超えるため。サブプログラム・呼び出し・読み書きの抜き出しだけを 3 つに分けた）。

## 1. 渡された資産と、渡されていない資産

| 種類 | 渡されたもの（本数・行数） | 渡されていないもの | そのせいで分からないこと |
|---|---|---|---|
| ジョブネット（`jobnet/`） | 4 ファイル 1,262 行（ルートジョブネット 4、ネストジョブネット 17、UNIX ジョブ 63、`ty=rj` のユニット 17） | ジョブグループ `/CDWH` の定義（カレンダー）。引き継ぎ資料には `00_cdwh_group.ajs` があると書かれている（`docs/README.md:96`） | 休業日・運用日の決まり（`sh=1,ca`、`sd=1,*3`、`*5` が実際にどの日になるか）。実行の履歴 |
| 起動シェル（`shell/`） | 16 ファイル 1,108 行（シェル 15 本と共通ファイル `batch.env`） | SQL*Loader の制御ファイル 11 本（`/cdwh/ctl/<ファイル>.ctl`。`shell/load_cif.sh:60` などで読む）。運用監視の通知コマンド `opsmsg`、HULFT の `utlsend`、JP1 の `ajsentry` の中身 | STG_ の CIF・LN・ACC 11 表への取り込み方（`APPEND`/`TRUNCATE` など）、項目の位置と桁、`WHEN` で読み飛ばす行、`LOAD_SEQ` と `PROC_DATE` の入れ方 |
| PL/SQL（`plsql/`） | 44 ファイル 5,609 行（パッケージ 10 本 1,981 行、単独プロシージャ 32 本 3,391 行、初期値の SQL `00_param.sql` 155 行、権限の SQL `99_grant_exec.sql` 82 行） | 無し（呼び出し先は全部入力にある） | — |
| DDL（`ddl/`） | 10 ファイル 1,979 行（テーブル 66〔うち外部表 1〕、ビュー 3、シーケンス 2、ディレクトリオブジェクト 4） | 無し | — |
| レイアウト（`layout/`） | 無し | 受信ファイル 12 本・送信ファイル 8 本のレイアウト | 受信ファイルの項目の並び（制御ファイルも無いため）。送信ファイルは `PKG_FILE_EXPORT` のソースから読む |
| サンプルデータ（`data/`） | `data/hulft/` の 4 ファイル 532 行（HULFT の管理情報のパラメーターファイル。テーブルのデータではない） | テーブルのデータ、入出力ファイルの実物 | コード値の実際の値、検算 |
| 古い設計書（`docs/`） | `docs/README.md` 161 行（引き継ぎ資料。参考にとどめる） | — | — |
| 機械が作った一覧（`scan/`） | `scan/jp1/` 5 ファイル、`scan/shell/` 10 ファイル、`scan/plsql/` 5 ファイル | 無し | 無し（照合に使うだけで、設計書の根拠にしない。`scan/shell/` の `jobs.csv`・`graph.mmd`・`inventory.json` は `rules-scan.md` の表に無いので読んでいない） |

- 文字コード: `file -i` で `input/CDWH/` の全ファイルが UTF-8 か ASCII であることを確かめた。変換は要らない。ただし受信する自己査定結果のファイルはシフト JIS のまま届き、外部表が `CHARACTERSET JA16SJIS` で読む（`shell/load_sin.sh:12`、`ddl/03_stg.sql:318`）。
- 認証情報: `shell/run_plsql.sh:24` に、接続の利用者とパスワードが平文で書かれている（変数 `CONNECT_STR`。値は写さない）。同じ所の共通ファイルと引き継ぎ資料は「パスワードはシェルに書かない」としている（`shell/batch.env:5-6`、`docs/README.md:10`）。HULFT の暗号キーは `@KEY_<ファイルID>@` の差し込み用の文字になっている（`data/hulft/hulft_rcv.prm:3`）。
- `data/` の個人情報: `data/hulft/` は HULFT の管理情報で、顧客の値は入っていない（ホスト名・パス・ファイル ID だけ）。人に確かめる必要は無いと判断した。

## 2. ジョブネット

ルートジョブネット 4 つ（`CDWH_DAILY`（日次バッチ 融資・延滞管理）、`CDWH_MONTH_END`（月次 月末処理）、`CDWH_MONTH_RPT`（月次 当局向け報告・経営月報）、`CDWH_MONTH_PURGE`（月次 保存期間切れ削除））の配下に、ネストジョブネット 17、UNIX ジョブ（`ty=j`）63、`ty=rj` のユニット 17 がある。実行ホストはルートの `ex="cdwh-bat01"`（`jobnet/CDWH_DAILY.txt:32` ほか）で、配下のユニットには `ex=` が無い。配下がルートの値を継ぐかは参考資料に無いので【推測】とする（引き継ぎ資料は「下位のジョブはこれを引き継ぐ」と書く。`docs/README.md:126`）。

`ty=rj` は `jp1-unit-definition.md` の表に無いので、種類は【不明】とする。ユニットのコメントは「異常通知」、引き継ぎ資料は「リカバリー UNIX ジョブ」と書き（`docs/README.md:118`）、各ネストジョブネットを先行に持つ（`jobnet/CDWH_DAILY.txt:46-56`）。先行が異常終了したときだけ動くリカバリーのユニットだとすると、先行が正常なら動かない【推測】（参考資料の `ty=rn` の動きから推した。JP1 の運用担当に確かめる）。

### 2.1 階層と実行順序

`CDWH_DAILY`（矢印はネストジョブネットの間の `ar=`。`R_` の 11 ユニットは各ネストジョブネットから 1 本ずつ矢印を受ける。図では省く）:

```mermaid
flowchart LR
  D01[JN_D01_START<br/>日次開始] --> D02[JN_D02_RECV_CIF<br/>顧客ファイル受信・取込<br/>st=20:30]
  D01 --> D03[JN_D03_RECV_LOAN<br/>融資ファイル受信・取込<br/>st=21:00]
  D01 --> D04[JN_D04_RECV_ACC<br/>勘定系ファイル受信・取込<br/>st=21:30]
  D02 --> D05[JN_D05_DWH_CUST<br/>顧客統合]
  D03 --> D06[JN_D06_DWH_LOAN<br/>融資統合]
  D05 --> D06
  D04 --> D07[JN_D07_DWH_ACC<br/>預金統合]
  D05 --> D07
  D06 --> D08[JN_D08_DELINQ<br/>延滞計算]
  D07 --> D08
  D08 --> D09[JN_D09_MRT_DAILY<br/>日次集計]
  D09 --> D10[JN_D10_RPT_DAILY<br/>日次帳票・送信]
  D10 --> D11[JN_D11_END<br/>日次終了]
```

ネストジョブネットの中の順序（`CDWH_DAILY`）:

```mermaid
flowchart LR
  subgraph JN_D02_RECV_CIF
    D02_010[D02_010 受信待ち] --> D02_020[D02_020 取込] --> D02_030[D02_030 件数照合]
  end
  subgraph JN_D03_RECV_LOAN
    D03_010[D03_010 受信待ち] --> D03_020[D03_020 取込] --> D03_030[D03_030 件数照合]
  end
  subgraph JN_D04_RECV_ACC
    D04_010[D04_010 受信待ち] --> D04_020[D04_020 取込] --> D04_030[D04_030 件数照合]
  end
  subgraph JN_D05_DWH_CUST
    D05_010[D05_010 顧客履歴] --> D05_020[D05_020 顧客連絡先]
    D05_010 --> D05_030[D05_030 与信グループ]
  end
  subgraph JN_D06_DWH_LOAN
    D06_010[D06_010 貸出契約] --> D06_020[D06_020 貸出残高]
    D06_010 --> D06_030[D06_030 返済実績] --> D06_040[D06_040 返済予定・未収]
    D06_010 --> D06_050[D06_050 担保]
    D06_010 --> D06_060[D06_060 保証]
  end
  subgraph JN_D07_DWH_ACC
    D07_010[D07_010 預金残高]
    D07_020[D07_020 入出金明細]
  end
  subgraph JN_D08_DELINQ
    D08_010[D08_010 延滞日数・区分] --> D08_020[D08_020 延滞履歴]
  end
  subgraph JN_D09_MRT_DAILY
    D09_010[D09_010 延滞集計]
    D09_020[D09_020 顧客別与信] --> D09_040[D09_040 分析用顧客]
    D09_030[D09_030 督促対象]
  end
  subgraph JN_D10_RPT_DAILY
    D10_010[D10_010 延滞先日報] --> D10_030[D10_030 書き出し]
    D10_020[D10_020 督促リスト] --> D10_030
    D10_030 --> D10_040[D10_040 件数確認] --> D10_050[D10_050 送信]
  end
  subgraph JN_D11_END
    D11_010[D11_010 月末判定] --> D11_020[D11_020 統計情報]
    D11_010 --> D11_030[D11_030 受信ファイル退避]
    D11_010 --> D11_040[D11_040 ログ削除]
    D11_020 --> D11_050[D11_050 日次終了確認]
    D11_030 --> D11_050
    D11_040 --> D11_050
  end
```

（`JN_D01_START` は `D01_010` 処理日更新の 1 ジョブだけ。`D07_010` と `D07_020`、`D09_010`・`D09_020`・`D09_030` は `ar=` で結ばれておらず、同時に動く可能性がある。`jobnet/CDWH_DAILY.txt:384-385,451-455`）

`CDWH_MONTH_END`（スケジュールなし。`D11_010` の `month_check.sh` が `ajsentry -n` で登録する。`shell/month_check.sh:31`）:

```mermaid
flowchart LR
  M01[JN_M01_MONTH_START<br/>月次開始（月末残高・保全）<br/>eun=/CDWH/CDWH_DAILY/JN_D11_END] --> M03[JN_M03_MRT_MONTHLY<br/>月次集計]
  M01 -.-> RM01[R_JN_M01_MONTH_START]
  M03 -.-> RM03[R_JN_M03_MRT_MONTHLY]
  subgraph JN_M01_MONTH_START
    M01_010[M01_010 貸出月末残高] --> M01_020[M01_020 保全配分]
  end
  subgraph JN_M03_MRT_MONTHLY
    M03_010[M03_010 延滞集計]
    M03_020[M03_020 ポートフォリオ]
    M03_030[M03_030 業種別与信]
    M03_040[M03_040 大口与信]
    M03_050[M03_050 店別KPI]
  end
```

（`JN_M03_MRT_MONTHLY` の 5 ジョブは `ar=` が無く、同時に動く可能性がある。`jobnet/CDWH_MONTH_END.txt:50-124`）

`CDWH_MONTH_RPT`:

```mermaid
flowchart LR
  M02[JN_M02_RATING<br/>債務者区分・引当基礎]
  M04[JN_M04_RPT_REG<br/>当局向け報告作成・送信<br/>st=21:00] --> M05[JN_M05_RPT_MGMT<br/>経営月報作成・送信]
  subgraph JN_M02_RATING
    M02_010[M02_010 受信待ち] --> M02_020[M02_020 自己査定取込] --> M02_030[M02_030 件数照合] --> M02_040[M02_040 債務者区分]
    M02_040 --> M02_050[M02_050 引当基礎]
    M02_040 --> M02_060[M02_060 区分遷移]
  end
  subgraph JN_M04_RPT_REG
    M04_010[M04_010 リスク管理債権] --> M04_060[M04_060 書き出し]
    M04_020[M04_020 自己査定集計] --> M04_060
    M04_030[M04_030 大口信用供与等] --> M04_060
    M04_040[M04_040 業種別貸出金] --> M04_060
    M04_050[M04_050 引当金算定基礎] --> M04_060
    M04_060 --> M04_070[M04_070 件数確認] --> M04_080[M04_080 送信]
  end
  subgraph JN_M05_RPT_MGMT
    M05_010[M05_010 経営会議月報] --> M05_020[M05_020 書き出し] --> M05_030[M05_030 送信]
  end
```

（`JN_M02_RATING` と `JN_M04_RPT_REG` は `ar=` で結ばれていない。`jobnet/CDWH_MONTH_RPT.txt:16-19`。`R_` の 3 ユニットは図から省く）

`CDWH_MONTH_PURGE`:

```mermaid
flowchart LR
  subgraph JN_M06_PURGE
    M06_010[M06_010 パーティション削除] --> M06_020[M06_020 統計情報]
  end
  JN_M06_PURGE -.-> R_JN_M06_PURGE
```

- 矢印の数: `CDWH_DAILY` 49 本（ルートの直下 24、ネストジョブネットの中 25）、`CDWH_MONTH_END` 4 本、`CDWH_MONTH_RPT` 18 本、`CDWH_MONTH_PURGE` 2 本、計 73 本。関連の種類はすべて省略（`seq`）で、`con` は無い。
- 先行が無い（最初に動く）ネストジョブネット: `JN_D01_START`、`JN_M01_MONTH_START`、`JN_M02_RATING`、`JN_M04_RPT_REG`、`JN_M06_PURGE`。先行も後続も無いユニットは無い（`R_` も先行を持つ）。

### 2.2 ジョブの一覧

終了判定は 63 ジョブすべて `jd=cod; wth=0; tho=4;`。`jp1-unit-definition.md` の表の「`wth` と `tho` の両方」に当たり、0 が正常、1〜4 が警告、5 以上が異常【事実】。警告で終わったときに後続が動くことは【推測】（参考資料で確かめられていない）。自動リトライ（`abr=`）と保留（`ha=`）はどのジョブにも書かれていない（省略時は `abr=n`。`ha=` の省略時の値は参考資料に無いので「指定なし」）。`etm=`（63 ジョブ。受信待ちは 200、ほかは 120）は参考資料に無いパラメーターで、意味は【不明】（引き継ぎ資料は「実行打ち切り時間」と書く。`docs/README.md:133`）。

| ジョブネット | ジョブ | 実行するファイルと引数 | 実行ユーザー / ホスト | 終了判定としきい値 | 先行ジョブ | 根拠 |
|---|---|---|---|---|---|---|
| `JN_D01_START` | `D01_010`（処理日更新） | `/cdwh/bin/day_start.sh`、`env=JOB_ID=D01_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_DAILY.txt:62` |
| `JN_D02_RECV_CIF` | `D02_010`（受信待ち） | `/cdwh/bin/recv_wait.sh` `CIF`、`env=JOB_ID=D02_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_DAILY.txt:90` |
| `JN_D02_RECV_CIF` | `D02_020`（取込） | `/cdwh/bin/load_cif.sh`、`env=JOB_ID=D02_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D02_010` | `jobnet/CDWH_DAILY.txt:103` |
| `JN_D02_RECV_CIF` | `D02_030`（件数照合） | `/cdwh/bin/run_plsql.sh` `PKG_FILE_RECV_CHECK CIF`、`env=JOB_ID=D02_030` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D02_020` | `jobnet/CDWH_DAILY.txt:115` |
| `JN_D03_RECV_LOAN` | `D03_010`（受信待ち） | `/cdwh/bin/recv_wait.sh` `LOAN`、`env=JOB_ID=D03_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_DAILY.txt:144` |
| `JN_D03_RECV_LOAN` | `D03_020`（取込） | `/cdwh/bin/load_loan.sh`、`env=JOB_ID=D03_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D03_010` | `jobnet/CDWH_DAILY.txt:157` |
| `JN_D03_RECV_LOAN` | `D03_030`（件数照合） | `/cdwh/bin/run_plsql.sh` `PKG_FILE_RECV_CHECK LOAN`、`env=JOB_ID=D03_030` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D03_020` | `jobnet/CDWH_DAILY.txt:169` |
| `JN_D04_RECV_ACC` | `D04_010`（受信待ち） | `/cdwh/bin/recv_wait.sh` `ACC`、`env=JOB_ID=D04_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_DAILY.txt:198` |
| `JN_D04_RECV_ACC` | `D04_020`（取込） | `/cdwh/bin/load_acc.sh`、`env=JOB_ID=D04_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D04_010` | `jobnet/CDWH_DAILY.txt:211` |
| `JN_D04_RECV_ACC` | `D04_030`（件数照合） | `/cdwh/bin/run_plsql.sh` `PKG_FILE_RECV_CHECK ACC`、`env=JOB_ID=D04_030` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D04_020` | `jobnet/CDWH_DAILY.txt:223` |
| `JN_D05_DWH_CUST` | `D05_010`（顧客履歴） | `/cdwh/bin/run_plsql.sh` `PKG_DWH_CUSTOMER`、`env=JOB_ID=D05_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_DAILY.txt:246` |
| `JN_D05_DWH_CUST` | `D05_020`（顧客連絡先） | `/cdwh/bin/run_plsql.sh` `PRC_DWH_CUSTOMER_CONTACT`、`env=JOB_ID=D05_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D05_010` | `jobnet/CDWH_DAILY.txt:259` |
| `JN_D05_DWH_CUST` | `D05_030`（与信グループ） | `/cdwh/bin/run_plsql.sh` `PRC_DWH_CREDIT_GROUP`、`env=JOB_ID=D05_030` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D05_010` | `jobnet/CDWH_DAILY.txt:272` |
| `JN_D06_DWH_LOAN` | `D06_010`（貸出契約） | `/cdwh/bin/run_plsql.sh` `PKG_DWH_LOAN_CONTRACT`、`env=JOB_ID=D06_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_DAILY.txt:301` |
| `JN_D06_DWH_LOAN` | `D06_020`（貸出残高） | `/cdwh/bin/run_plsql.sh` `PRC_DWH_LOAN_BALANCE`、`env=JOB_ID=D06_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D06_010` | `jobnet/CDWH_DAILY.txt:314` |
| `JN_D06_DWH_LOAN` | `D06_030`（返済実績） | `/cdwh/bin/run_plsql.sh` `PRC_DWH_REPAY_RESULT`、`env=JOB_ID=D06_030` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D06_010` | `jobnet/CDWH_DAILY.txt:327` |
| `JN_D06_DWH_LOAN` | `D06_040`（返済予定・未収） | `/cdwh/bin/run_plsql.sh` `PRC_DWH_REPAY_SCHEDULE`、`env=JOB_ID=D06_040` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D06_030` | `jobnet/CDWH_DAILY.txt:340` |
| `JN_D06_DWH_LOAN` | `D06_050`（担保） | `/cdwh/bin/run_plsql.sh` `PRC_DWH_COLLATERAL`、`env=JOB_ID=D06_050` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D06_010` | `jobnet/CDWH_DAILY.txt:353` |
| `JN_D06_DWH_LOAN` | `D06_060`（保証） | `/cdwh/bin/run_plsql.sh` `PRC_DWH_GUARANTEE`、`env=JOB_ID=D06_060` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D06_010` | `jobnet/CDWH_DAILY.txt:366` |
| `JN_D07_DWH_ACC` | `D07_010`（預金残高） | `/cdwh/bin/run_plsql.sh` `PRC_DWH_DEPOSIT_BALANCE`、`env=JOB_ID=D07_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_DAILY.txt:386` |
| `JN_D07_DWH_ACC` | `D07_020`（入出金明細） | `/cdwh/bin/run_plsql.sh` `PRC_DWH_DEPOSIT_TXN`、`env=JOB_ID=D07_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_DAILY.txt:399` |
| `JN_D08_DELINQ` | `D08_010`（延滞日数・区分） | `/cdwh/bin/run_plsql.sh` `PKG_DELINQ_CALC`、`env=JOB_ID=D08_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_DAILY.txt:420` |
| `JN_D08_DELINQ` | `D08_020`（延滞履歴） | `/cdwh/bin/run_plsql.sh` `PRC_DELINQ_HISTORY`、`env=JOB_ID=D08_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D08_010` | `jobnet/CDWH_DAILY.txt:433` |
| `JN_D09_MRT_DAILY` | `D09_010`（延滞集計） | `/cdwh/bin/run_plsql.sh` `PRC_MRT_DELINQ_SUMMARY_D`、`env=JOB_ID=D09_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_DAILY.txt:456` |
| `JN_D09_MRT_DAILY` | `D09_020`（顧客別与信） | `/cdwh/bin/run_plsql.sh` `PRC_MRT_CUSTOMER_EXPOSURE`、`env=JOB_ID=D09_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_DAILY.txt:469` |
| `JN_D09_MRT_DAILY` | `D09_030`（督促対象） | `/cdwh/bin/run_plsql.sh` `PRC_MRT_COLLECTION_LIST`、`env=JOB_ID=D09_030` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_DAILY.txt:482` |
| `JN_D09_MRT_DAILY` | `D09_040`（分析用顧客） | `/cdwh/bin/run_plsql.sh` `PRC_MRT_ANALYTICS_MASK`、`env=JOB_ID=D09_040` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D09_020` | `jobnet/CDWH_DAILY.txt:495` |
| `JN_D10_RPT_DAILY` | `D10_010`（延滞先日報） | `/cdwh/bin/run_plsql.sh` `PRC_RPT_DELINQ_DAILY_LIST`、`env=JOB_ID=D10_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_DAILY.txt:522` |
| `JN_D10_RPT_DAILY` | `D10_020`（督促リスト） | `/cdwh/bin/run_plsql.sh` `PRC_RPT_COLLECTION_NOTICE`、`env=JOB_ID=D10_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_DAILY.txt:535` |
| `JN_D10_RPT_DAILY` | `D10_030`（書き出し） | `/cdwh/bin/run_plsql.sh` `PKG_FILE_EXPORT DAILY`、`env=JOB_ID=D10_030` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D10_010`、`D10_020` | `jobnet/CDWH_DAILY.txt:548` |
| `JN_D10_RPT_DAILY` | `D10_040`（件数確認） | `/cdwh/bin/send_verify.sh` `DAILY`、`env=JOB_ID=D10_040` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D10_030` | `jobnet/CDWH_DAILY.txt:561` |
| `JN_D10_RPT_DAILY` | `D10_050`（送信） | `/cdwh/bin/send_file.sh` `DAILY`、`env=JOB_ID=D10_050` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D10_040` | `jobnet/CDWH_DAILY.txt:574` |
| `JN_D11_END` | `D11_010`（月末判定） | `/cdwh/bin/month_check.sh`、`env=JOB_ID=D11_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_DAILY.txt:603` |
| `JN_D11_END` | `D11_020`（統計情報） | `/cdwh/bin/gather_stats.sh`、`env=JOB_ID=D11_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D11_010` | `jobnet/CDWH_DAILY.txt:615` |
| `JN_D11_END` | `D11_030`（受信ファイル退避） | `/cdwh/bin/archive_recv.sh`、`env=JOB_ID=D11_030` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D11_010` | `jobnet/CDWH_DAILY.txt:627` |
| `JN_D11_END` | `D11_040`（ログ削除） | `/cdwh/bin/purge_log.sh`、`env=JOB_ID=D11_040` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D11_010` | `jobnet/CDWH_DAILY.txt:639` |
| `JN_D11_END` | `D11_050`（日次終了確認） | `/cdwh/bin/day_end.sh`、`env=JOB_ID=D11_050` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `D11_020`、`D11_030`、`D11_040` | `jobnet/CDWH_DAILY.txt:651` |
| `CDWH_DAILY` | `R_JN_D01_START`（異常通知） | `/cdwh/bin/notify.sh` `JN_D01_START` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_D01_START` | `jobnet/CDWH_DAILY.txt:664` |
| `CDWH_DAILY` | `R_JN_D02_RECV_CIF`（異常通知） | `/cdwh/bin/notify.sh` `JN_D02_RECV_CIF` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_D02_RECV_CIF` | `jobnet/CDWH_DAILY.txt:672` |
| `CDWH_DAILY` | `R_JN_D03_RECV_LOAN`（異常通知） | `/cdwh/bin/notify.sh` `JN_D03_RECV_LOAN` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_D03_RECV_LOAN` | `jobnet/CDWH_DAILY.txt:680` |
| `CDWH_DAILY` | `R_JN_D04_RECV_ACC`（異常通知） | `/cdwh/bin/notify.sh` `JN_D04_RECV_ACC` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_D04_RECV_ACC` | `jobnet/CDWH_DAILY.txt:688` |
| `CDWH_DAILY` | `R_JN_D05_DWH_CUST`（異常通知） | `/cdwh/bin/notify.sh` `JN_D05_DWH_CUST` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_D05_DWH_CUST` | `jobnet/CDWH_DAILY.txt:696` |
| `CDWH_DAILY` | `R_JN_D06_DWH_LOAN`（異常通知） | `/cdwh/bin/notify.sh` `JN_D06_DWH_LOAN` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_D06_DWH_LOAN` | `jobnet/CDWH_DAILY.txt:704` |
| `CDWH_DAILY` | `R_JN_D07_DWH_ACC`（異常通知） | `/cdwh/bin/notify.sh` `JN_D07_DWH_ACC` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_D07_DWH_ACC` | `jobnet/CDWH_DAILY.txt:712` |
| `CDWH_DAILY` | `R_JN_D08_DELINQ`（異常通知） | `/cdwh/bin/notify.sh` `JN_D08_DELINQ` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_D08_DELINQ` | `jobnet/CDWH_DAILY.txt:720` |
| `CDWH_DAILY` | `R_JN_D09_MRT_DAILY`（異常通知） | `/cdwh/bin/notify.sh` `JN_D09_MRT_DAILY` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_D09_MRT_DAILY` | `jobnet/CDWH_DAILY.txt:728` |
| `CDWH_DAILY` | `R_JN_D10_RPT_DAILY`（異常通知） | `/cdwh/bin/notify.sh` `JN_D10_RPT_DAILY` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_D10_RPT_DAILY` | `jobnet/CDWH_DAILY.txt:736` |
| `CDWH_DAILY` | `R_JN_D11_END`（異常通知） | `/cdwh/bin/notify.sh` `JN_D11_END` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_D11_END` | `jobnet/CDWH_DAILY.txt:744` |
| `JN_M01_MONTH_START` | `M01_010`（貸出月末残高） | `/cdwh/bin/run_plsql.sh` `PRC_LOAN_MONTH_END`、`env=JOB_ID=M01_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_MONTH_END.txt:23` |
| `JN_M01_MONTH_START` | `M01_020`（保全配分） | `/cdwh/bin/run_plsql.sh` `PRC_COLLATERAL_ALLOC`、`env=JOB_ID=M01_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `M01_010` | `jobnet/CDWH_MONTH_END.txt:36` |
| `JN_M03_MRT_MONTHLY` | `M03_010`（延滞集計） | `/cdwh/bin/run_plsql.sh` `PRC_MRT_DELINQ_SUMMARY_M`、`env=JOB_ID=M03_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_MONTH_END.txt:59` |
| `JN_M03_MRT_MONTHLY` | `M03_020`（ポートフォリオ） | `/cdwh/bin/run_plsql.sh` `PRC_MRT_LOAN_PORTFOLIO_M`、`env=JOB_ID=M03_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_MONTH_END.txt:72` |
| `JN_M03_MRT_MONTHLY` | `M03_030`（業種別与信） | `/cdwh/bin/run_plsql.sh` `PRC_MRT_INDUSTRY_EXPOSURE`、`env=JOB_ID=M03_030` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_MONTH_END.txt:85` |
| `JN_M03_MRT_MONTHLY` | `M03_040`（大口与信） | `/cdwh/bin/run_plsql.sh` `PRC_MRT_LARGE_EXPOSURE`、`env=JOB_ID=M03_040` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_MONTH_END.txt:98` |
| `JN_M03_MRT_MONTHLY` | `M03_050`（店別KPI） | `/cdwh/bin/run_plsql.sh` `PRC_MRT_BRANCH_KPI`、`env=JOB_ID=M03_050` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_MONTH_END.txt:111` |
| `CDWH_MONTH_END` | `R_JN_M01_MONTH_START`（異常通知） | `/cdwh/bin/notify.sh` `JN_M01_MONTH_START` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_M01_MONTH_START` | `jobnet/CDWH_MONTH_END.txt:125` |
| `CDWH_MONTH_END` | `R_JN_M03_MRT_MONTHLY`（異常通知） | `/cdwh/bin/notify.sh` `JN_M03_MRT_MONTHLY` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_M03_MRT_MONTHLY` | `jobnet/CDWH_MONTH_END.txt:133` |
| `JN_M02_RATING` | `M02_010`（受信待ち） | `/cdwh/bin/recv_wait.sh` `SIN`、`env=JOB_ID=M02_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_MONTH_RPT.txt:35` |
| `JN_M02_RATING` | `M02_020`（自己査定取込） | `/cdwh/bin/load_sin.sh`、`env=JOB_ID=M02_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `M02_010` | `jobnet/CDWH_MONTH_RPT.txt:48` |
| `JN_M02_RATING` | `M02_030`（件数照合） | `/cdwh/bin/run_plsql.sh` `PKG_FILE_RECV_CHECK SIN`、`env=JOB_ID=M02_030` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `M02_020` | `jobnet/CDWH_MONTH_RPT.txt:60` |
| `JN_M02_RATING` | `M02_040`（債務者区分） | `/cdwh/bin/run_plsql.sh` `PKG_OBLIGOR_RATING`、`env=JOB_ID=M02_040` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `M02_030` | `jobnet/CDWH_MONTH_RPT.txt:73` |
| `JN_M02_RATING` | `M02_050`（引当基礎） | `/cdwh/bin/run_plsql.sh` `PKG_MRT_PROVISION_BASE`、`env=JOB_ID=M02_050` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `M02_040` | `jobnet/CDWH_MONTH_RPT.txt:86` |
| `JN_M02_RATING` | `M02_060`（区分遷移） | `/cdwh/bin/run_plsql.sh` `PRC_MRT_OBLIGOR_MIGRATION`、`env=JOB_ID=M02_060` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `M02_040` | `jobnet/CDWH_MONTH_RPT.txt:99` |
| `JN_M04_RPT_REG` | `M04_010`（リスク管理債権） | `/cdwh/bin/run_plsql.sh` `PKG_RPT_RISK_LOAN`、`env=JOB_ID=M04_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_MONTH_RPT.txt:137` |
| `JN_M04_RPT_REG` | `M04_020`（自己査定集計） | `/cdwh/bin/run_plsql.sh` `PRC_RPT_SELF_ASSESS`、`env=JOB_ID=M04_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_MONTH_RPT.txt:150` |
| `JN_M04_RPT_REG` | `M04_030`（大口信用供与等） | `/cdwh/bin/run_plsql.sh` `PRC_RPT_LARGE_EXPOSURE`、`env=JOB_ID=M04_030` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_MONTH_RPT.txt:163` |
| `JN_M04_RPT_REG` | `M04_040`（業種別貸出金） | `/cdwh/bin/run_plsql.sh` `PRC_RPT_INDUSTRY_LOAN`、`env=JOB_ID=M04_040` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_MONTH_RPT.txt:176` |
| `JN_M04_RPT_REG` | `M04_050`（引当金算定基礎） | `/cdwh/bin/run_plsql.sh` `PRC_RPT_PROVISION`、`env=JOB_ID=M04_050` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_MONTH_RPT.txt:189` |
| `JN_M04_RPT_REG` | `M04_060`（書き出し） | `/cdwh/bin/run_plsql.sh` `PKG_FILE_EXPORT MONTHLY_REG`、`env=JOB_ID=M04_060` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `M04_010`、`M04_020`、`M04_030`、`M04_040`、`M04_050` | `jobnet/CDWH_MONTH_RPT.txt:202` |
| `JN_M04_RPT_REG` | `M04_070`（件数確認） | `/cdwh/bin/send_verify.sh` `MONTHLY_REG`、`env=JOB_ID=M04_070` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `M04_060` | `jobnet/CDWH_MONTH_RPT.txt:215` |
| `JN_M04_RPT_REG` | `M04_080`（送信） | `/cdwh/bin/send_file.sh` `MONTHLY_REG`、`env=JOB_ID=M04_080` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `M04_070` | `jobnet/CDWH_MONTH_RPT.txt:228` |
| `JN_M05_RPT_MGMT` | `M05_010`（経営会議月報） | `/cdwh/bin/run_plsql.sh` `PRC_RPT_MGMT_MONTHLY`、`env=JOB_ID=M05_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_MONTH_RPT.txt:251` |
| `JN_M05_RPT_MGMT` | `M05_020`（書き出し） | `/cdwh/bin/run_plsql.sh` `PKG_FILE_EXPORT MONTHLY_MGMT`、`env=JOB_ID=M05_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `M05_010` | `jobnet/CDWH_MONTH_RPT.txt:264` |
| `JN_M05_RPT_MGMT` | `M05_030`（送信） | `/cdwh/bin/send_file.sh` `MONTHLY_MGMT`、`env=JOB_ID=M05_030` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `M05_020` | `jobnet/CDWH_MONTH_RPT.txt:277` |
| `CDWH_MONTH_RPT` | `R_JN_M02_RATING`（異常通知） | `/cdwh/bin/notify.sh` `JN_M02_RATING` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_M02_RATING` | `jobnet/CDWH_MONTH_RPT.txt:291` |
| `CDWH_MONTH_RPT` | `R_JN_M04_RPT_REG`（異常通知） | `/cdwh/bin/notify.sh` `JN_M04_RPT_REG` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_M04_RPT_REG` | `jobnet/CDWH_MONTH_RPT.txt:299` |
| `CDWH_MONTH_RPT` | `R_JN_M05_RPT_MGMT`（異常通知） | `/cdwh/bin/notify.sh` `JN_M05_RPT_MGMT` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_M05_RPT_MGMT` | `jobnet/CDWH_MONTH_RPT.txt:307` |
| `JN_M06_PURGE` | `M06_010`（パーティション削除） | `/cdwh/bin/run_plsql.sh` `PRC_PURGE_HISTORY`、`env=JOB_ID=M06_010` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | なし | `jobnet/CDWH_MONTH_PURGE.txt:20` |
| `JN_M06_PURGE` | `M06_020`（統計情報） | `/cdwh/bin/gather_stats.sh`、`env=JOB_ID=M06_020` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd=cod、wth=0、tho=4（0 正常、1〜4 警告、5 以上 異常） | `M06_010` | `jobnet/CDWH_MONTH_PURGE.txt:33` |
| `CDWH_MONTH_PURGE` | `R_JN_M06_PURGE`（異常通知） | `/cdwh/bin/notify.sh` `JN_M06_PURGE` | `cdwhbat` / `cdwh-bat01`（ルートの `ex=` を継ぐ【推測】） | jd 指定なし（【不明】`ty=rj` は参考資料に無い） | `JN_M06_PURGE` | `jobnet/CDWH_MONTH_PURGE.txt:46` |

- 実行ユーザーは全ユニット `un="cdwhbat"`。定義の所有者は `cdwhadm`（`unit=` の 3 つ目の値）。
- `env="JOB_ID=<ジョブ名>"` は 63 ジョブすべてにあり、`run_plsql.sh` がこれを PL/SQL の 1 番目の引数にする（3. の表）。`ty=rj` の 17 ユニットには `env=` が無い。
- 読み替えていないパラメーター（`jp1-unit-definition.md` に無いもの）: `el=`（21 ユニット）、`etm=`（63）、`sh=`（4。`sh=1,ca`）、`rg=`（4）、`ln=`（4。`ln=1,1`）、`de=`（4。`de=n`）、`eun=`（1。`JN_M01_MONTH_START` の `eun=/CDWH/CDWH_DAILY/JN_D11_END`、`jobnet/CDWH_MONTH_END.txt:22`）。意味は【不明】で、確かめる相手は JP1 の運用担当。引き継ぎ資料には説明がある（`docs/README.md:120-133`。参考にとどめる）。

### 2.3 スケジュール

| ジョブネット | 実行日 | 開始時刻 | 周期 | 根拠 |
|---|---|---|---|---|
| `CDWH_DAILY`（日次バッチ 融資・延滞管理） | `sd=1,en`（実行登録した日を実行日にする）。`sh=1,ca` は【不明】（休業日の扱いと考えられるが参考資料に無い） | 19:30 | 1 日ごと | `jobnet/CDWH_DAILY.txt:27-30` |
| `JN_D02_RECV_CIF`（顧客ファイル受信・取込） | `sd=1,en`。`ln=1,1`・`de=n` は【不明】 | 20:30 | 1 日ごと | `jobnet/CDWH_DAILY.txt:82-87` |
| `JN_D03_RECV_LOAN`（融資ファイル受信・取込） | 同上 | 21:00 | 1 日ごと | `jobnet/CDWH_DAILY.txt:136-141` |
| `JN_D04_RECV_ACC`（勘定系ファイル受信・取込） | 同上 | 21:30 | 1 日ごと | `jobnet/CDWH_DAILY.txt:190-195` |
| `CDWH_MONTH_END`（月次 月末処理） | `sd=0,ud`（スケジュールを定義しない）。`D11_010` の `month_check.sh` が月末フラグ `'1'` の日に `ajsentry -n /CDWH/CDWH_MONTH_END` で登録する（`shell/month_check.sh:19,29-31`） | なし | なし | `jobnet/CDWH_MONTH_END.txt:9` |
| `CDWH_MONTH_RPT`（月次 当局向け報告・経営月報） | `sd=1,*3`。`*3` の読み方は参考資料に無く【不明】（引き継ぎ資料は「第 3 運用日」。`docs/README.md:123`） | 18:00 | 1 か月ごと | `jobnet/CDWH_MONTH_RPT.txt:11-13` |
| `JN_M04_RPT_REG`（当局向け報告作成・送信） | `sd=1,*3`。`ln=1,1`・`de=n` は【不明】 | 21:00 | 1 か月ごと | `jobnet/CDWH_MONTH_RPT.txt:125-129` |
| `CDWH_MONTH_PURGE`（月次 保存期間切れ削除） | `sd=1,*5`（【不明】。引き継ぎ資料は「第 5 運用日」） | 22:00 | 1 か月ごと | `jobnet/CDWH_MONTH_PURGE.txt:7-9` |

ルール 8 つ。カレンダー（ジョブグループ `/CDWH` の定義）は渡されていないので、実際の実行日は【不明】。日次 19:30 開始の処理は日付をまたいで流れる可能性がある（受信待ちの上限は 180 分。`shell/batch.env:46`）。処理の中の日付はすべて `CTL_PROC_DATE` から取り、`date` コマンドの日付は作業フォルダ以外には使っていない【事実】（各シェルの `get_proc_date`。`shell/batch.env:94-96`）。

## 3. ジョブ → シェル → サブプログラムの対応

共通: すべてのシェルが `. /cdwh/etc/batch.env` を読み込む（`shell/run_plsql.sh:21` ほか 15 本）。`batch.env` は DB 接続の別名、フォルダ、関数 `log_msg`・`run_sql`・`get_proc_date`・`get_proc_month` を持つ（`shell/batch.env:16-101`）。`run_sql` は `sqlplus -s -L "${SQL_CONN:-${CDWH_CONN}}"` に `WHENEVER OSERROR EXIT 8`・`WHENEVER SQLERROR EXIT 8 ROLLBACK` を付け、最後は `EXIT 0`（`shell/batch.env:81-91`）。

`run_plsql.sh` を使う 43 ジョブ（引数の受け渡しは `prm=` → `$1`（プログラム ID）・`$2` 以降 → 呼び出し文。1 番目の実引数は環境変数 `JOB_ID`、無ければ `'MANUAL'`。`PKG_` は `.RUN(...)`、`PRC_` はそのものを呼ぶ。`shell/run_plsql.sh:31-57`）:

| ジョブ | シェル | 読み込む共通ファイル / SQL ファイル | 呼ぶサブプログラム | 引数の受け渡し（JP1 → シェル → PL/SQL） | 終了コードの決まり方 | 根拠 |
|---|---|---|---|---|---|---|
| `D02_030` | `run_plsql.sh` | `batch.env` | `PKG_FILE_RECV_CHECK`.`RUN` | prm=`PKG_FILE_RECV_CHECK CIF` → `PKG_FILE_RECV_CHECK.RUN('D02_030', 'CIF')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:120`、`shell/run_plsql.sh:46-57,63-74` |
| `D03_030` | `run_plsql.sh` | `batch.env` | `PKG_FILE_RECV_CHECK`.`RUN` | prm=`PKG_FILE_RECV_CHECK LOAN` → `PKG_FILE_RECV_CHECK.RUN('D03_030', 'LOAN')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:174`、`shell/run_plsql.sh:46-57,63-74` |
| `D04_030` | `run_plsql.sh` | `batch.env` | `PKG_FILE_RECV_CHECK`.`RUN` | prm=`PKG_FILE_RECV_CHECK ACC` → `PKG_FILE_RECV_CHECK.RUN('D04_030', 'ACC')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:228`、`shell/run_plsql.sh:46-57,63-74` |
| `D05_010` | `run_plsql.sh` | `batch.env` | `PKG_DWH_CUSTOMER`.`RUN` | prm=`PKG_DWH_CUSTOMER` → `PKG_DWH_CUSTOMER.RUN('D05_010')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:251`、`shell/run_plsql.sh:46-57,63-74` |
| `D05_020` | `run_plsql.sh` | `batch.env` | `PRC_DWH_CUSTOMER_CONTACT` | prm=`PRC_DWH_CUSTOMER_CONTACT` → `PRC_DWH_CUSTOMER_CONTACT('D05_020')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:264`、`shell/run_plsql.sh:46-57,63-74` |
| `D05_030` | `run_plsql.sh` | `batch.env` | `PRC_DWH_CREDIT_GROUP` | prm=`PRC_DWH_CREDIT_GROUP` → `PRC_DWH_CREDIT_GROUP('D05_030')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:277`、`shell/run_plsql.sh:46-57,63-74` |
| `D06_010` | `run_plsql.sh` | `batch.env` | `PKG_DWH_LOAN_CONTRACT`.`RUN` | prm=`PKG_DWH_LOAN_CONTRACT` → `PKG_DWH_LOAN_CONTRACT.RUN('D06_010')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:306`、`shell/run_plsql.sh:46-57,63-74` |
| `D06_020` | `run_plsql.sh` | `batch.env` | `PRC_DWH_LOAN_BALANCE` | prm=`PRC_DWH_LOAN_BALANCE` → `PRC_DWH_LOAN_BALANCE('D06_020')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:319`、`shell/run_plsql.sh:46-57,63-74` |
| `D06_030` | `run_plsql.sh` | `batch.env` | `PRC_DWH_REPAY_RESULT` | prm=`PRC_DWH_REPAY_RESULT` → `PRC_DWH_REPAY_RESULT('D06_030')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:332`、`shell/run_plsql.sh:46-57,63-74` |
| `D06_040` | `run_plsql.sh` | `batch.env` | `PRC_DWH_REPAY_SCHEDULE` | prm=`PRC_DWH_REPAY_SCHEDULE` → `PRC_DWH_REPAY_SCHEDULE('D06_040')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:345`、`shell/run_plsql.sh:46-57,63-74` |
| `D06_050` | `run_plsql.sh` | `batch.env` | `PRC_DWH_COLLATERAL` | prm=`PRC_DWH_COLLATERAL` → `PRC_DWH_COLLATERAL('D06_050')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:358`、`shell/run_plsql.sh:46-57,63-74` |
| `D06_060` | `run_plsql.sh` | `batch.env` | `PRC_DWH_GUARANTEE` | prm=`PRC_DWH_GUARANTEE` → `PRC_DWH_GUARANTEE('D06_060')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:371`、`shell/run_plsql.sh:46-57,63-74` |
| `D07_010` | `run_plsql.sh` | `batch.env` | `PRC_DWH_DEPOSIT_BALANCE` | prm=`PRC_DWH_DEPOSIT_BALANCE` → `PRC_DWH_DEPOSIT_BALANCE('D07_010')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:391`、`shell/run_plsql.sh:46-57,63-74` |
| `D07_020` | `run_plsql.sh` | `batch.env` | `PRC_DWH_DEPOSIT_TXN` | prm=`PRC_DWH_DEPOSIT_TXN` → `PRC_DWH_DEPOSIT_TXN('D07_020')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:404`、`shell/run_plsql.sh:46-57,63-74` |
| `D08_010` | `run_plsql.sh` | `batch.env` | `PKG_DELINQ_CALC`.`RUN` | prm=`PKG_DELINQ_CALC` → `PKG_DELINQ_CALC.RUN('D08_010')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:425`、`shell/run_plsql.sh:46-57,63-74` |
| `D08_020` | `run_plsql.sh` | `batch.env` | `PRC_DELINQ_HISTORY` | prm=`PRC_DELINQ_HISTORY` → `PRC_DELINQ_HISTORY('D08_020')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:438`、`shell/run_plsql.sh:46-57,63-74` |
| `D09_010` | `run_plsql.sh` | `batch.env` | `PRC_MRT_DELINQ_SUMMARY_D` | prm=`PRC_MRT_DELINQ_SUMMARY_D` → `PRC_MRT_DELINQ_SUMMARY_D('D09_010')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:461`、`shell/run_plsql.sh:46-57,63-74` |
| `D09_020` | `run_plsql.sh` | `batch.env` | `PRC_MRT_CUSTOMER_EXPOSURE` | prm=`PRC_MRT_CUSTOMER_EXPOSURE` → `PRC_MRT_CUSTOMER_EXPOSURE('D09_020')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:474`、`shell/run_plsql.sh:46-57,63-74` |
| `D09_030` | `run_plsql.sh` | `batch.env` | `PRC_MRT_COLLECTION_LIST` | prm=`PRC_MRT_COLLECTION_LIST` → `PRC_MRT_COLLECTION_LIST('D09_030')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:487`、`shell/run_plsql.sh:46-57,63-74` |
| `D09_040` | `run_plsql.sh` | `batch.env` | `PRC_MRT_ANALYTICS_MASK` | prm=`PRC_MRT_ANALYTICS_MASK` → `PRC_MRT_ANALYTICS_MASK('D09_040')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:500`、`shell/run_plsql.sh:46-57,63-74` |
| `D10_010` | `run_plsql.sh` | `batch.env` | `PRC_RPT_DELINQ_DAILY_LIST` | prm=`PRC_RPT_DELINQ_DAILY_LIST` → `PRC_RPT_DELINQ_DAILY_LIST('D10_010')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:527`、`shell/run_plsql.sh:46-57,63-74` |
| `D10_020` | `run_plsql.sh` | `batch.env` | `PRC_RPT_COLLECTION_NOTICE` | prm=`PRC_RPT_COLLECTION_NOTICE` → `PRC_RPT_COLLECTION_NOTICE('D10_020')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:540`、`shell/run_plsql.sh:46-57,63-74` |
| `D10_030` | `run_plsql.sh` | `batch.env` | `PKG_FILE_EXPORT`.`RUN` | prm=`PKG_FILE_EXPORT DAILY` → `PKG_FILE_EXPORT.RUN('D10_030', 'DAILY')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_DAILY.txt:553`、`shell/run_plsql.sh:46-57,63-74` |
| `M01_010` | `run_plsql.sh` | `batch.env` | `PRC_LOAN_MONTH_END` | prm=`PRC_LOAN_MONTH_END` → `PRC_LOAN_MONTH_END('M01_010')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_END.txt:28`、`shell/run_plsql.sh:46-57,63-74` |
| `M01_020` | `run_plsql.sh` | `batch.env` | `PRC_COLLATERAL_ALLOC` | prm=`PRC_COLLATERAL_ALLOC` → `PRC_COLLATERAL_ALLOC('M01_020')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_END.txt:41`、`shell/run_plsql.sh:46-57,63-74` |
| `M03_010` | `run_plsql.sh` | `batch.env` | `PRC_MRT_DELINQ_SUMMARY_M` | prm=`PRC_MRT_DELINQ_SUMMARY_M` → `PRC_MRT_DELINQ_SUMMARY_M('M03_010')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_END.txt:64`、`shell/run_plsql.sh:46-57,63-74` |
| `M03_020` | `run_plsql.sh` | `batch.env` | `PRC_MRT_LOAN_PORTFOLIO_M` | prm=`PRC_MRT_LOAN_PORTFOLIO_M` → `PRC_MRT_LOAN_PORTFOLIO_M('M03_020')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_END.txt:77`、`shell/run_plsql.sh:46-57,63-74` |
| `M03_030` | `run_plsql.sh` | `batch.env` | `PRC_MRT_INDUSTRY_EXPOSURE` | prm=`PRC_MRT_INDUSTRY_EXPOSURE` → `PRC_MRT_INDUSTRY_EXPOSURE('M03_030')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_END.txt:90`、`shell/run_plsql.sh:46-57,63-74` |
| `M03_040` | `run_plsql.sh` | `batch.env` | `PRC_MRT_LARGE_EXPOSURE` | prm=`PRC_MRT_LARGE_EXPOSURE` → `PRC_MRT_LARGE_EXPOSURE('M03_040')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_END.txt:103`、`shell/run_plsql.sh:46-57,63-74` |
| `M03_050` | `run_plsql.sh` | `batch.env` | `PRC_MRT_BRANCH_KPI` | prm=`PRC_MRT_BRANCH_KPI` → `PRC_MRT_BRANCH_KPI('M03_050')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_END.txt:116`、`shell/run_plsql.sh:46-57,63-74` |
| `M02_030` | `run_plsql.sh` | `batch.env` | `PKG_FILE_RECV_CHECK`.`RUN` | prm=`PKG_FILE_RECV_CHECK SIN` → `PKG_FILE_RECV_CHECK.RUN('M02_030', 'SIN')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_RPT.txt:65`、`shell/run_plsql.sh:46-57,63-74` |
| `M02_040` | `run_plsql.sh` | `batch.env` | `PKG_OBLIGOR_RATING`.`RUN` | prm=`PKG_OBLIGOR_RATING` → `PKG_OBLIGOR_RATING.RUN('M02_040')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_RPT.txt:78`、`shell/run_plsql.sh:46-57,63-74` |
| `M02_050` | `run_plsql.sh` | `batch.env` | `PKG_MRT_PROVISION_BASE`.`RUN` | prm=`PKG_MRT_PROVISION_BASE` → `PKG_MRT_PROVISION_BASE.RUN('M02_050')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_RPT.txt:91`、`shell/run_plsql.sh:46-57,63-74` |
| `M02_060` | `run_plsql.sh` | `batch.env` | `PRC_MRT_OBLIGOR_MIGRATION` | prm=`PRC_MRT_OBLIGOR_MIGRATION` → `PRC_MRT_OBLIGOR_MIGRATION('M02_060')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_RPT.txt:104`、`shell/run_plsql.sh:46-57,63-74` |
| `M04_010` | `run_plsql.sh` | `batch.env` | `PKG_RPT_RISK_LOAN`.`RUN` | prm=`PKG_RPT_RISK_LOAN` → `PKG_RPT_RISK_LOAN.RUN('M04_010')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_RPT.txt:142`、`shell/run_plsql.sh:46-57,63-74` |
| `M04_020` | `run_plsql.sh` | `batch.env` | `PRC_RPT_SELF_ASSESS` | prm=`PRC_RPT_SELF_ASSESS` → `PRC_RPT_SELF_ASSESS('M04_020')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_RPT.txt:155`、`shell/run_plsql.sh:46-57,63-74` |
| `M04_030` | `run_plsql.sh` | `batch.env` | `PRC_RPT_LARGE_EXPOSURE` | prm=`PRC_RPT_LARGE_EXPOSURE` → `PRC_RPT_LARGE_EXPOSURE('M04_030')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_RPT.txt:168`、`shell/run_plsql.sh:46-57,63-74` |
| `M04_040` | `run_plsql.sh` | `batch.env` | `PRC_RPT_INDUSTRY_LOAN` | prm=`PRC_RPT_INDUSTRY_LOAN` → `PRC_RPT_INDUSTRY_LOAN('M04_040')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_RPT.txt:181`、`shell/run_plsql.sh:46-57,63-74` |
| `M04_050` | `run_plsql.sh` | `batch.env` | `PRC_RPT_PROVISION` | prm=`PRC_RPT_PROVISION` → `PRC_RPT_PROVISION('M04_050')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_RPT.txt:194`、`shell/run_plsql.sh:46-57,63-74` |
| `M04_060` | `run_plsql.sh` | `batch.env` | `PKG_FILE_EXPORT`.`RUN` | prm=`PKG_FILE_EXPORT MONTHLY_REG` → `PKG_FILE_EXPORT.RUN('M04_060', 'MONTHLY_REG')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_RPT.txt:207`、`shell/run_plsql.sh:46-57,63-74` |
| `M05_010` | `run_plsql.sh` | `batch.env` | `PRC_RPT_MGMT_MONTHLY` | prm=`PRC_RPT_MGMT_MONTHLY` → `PRC_RPT_MGMT_MONTHLY('M05_010')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_RPT.txt:256`、`shell/run_plsql.sh:46-57,63-74` |
| `M05_020` | `run_plsql.sh` | `batch.env` | `PKG_FILE_EXPORT`.`RUN` | prm=`PKG_FILE_EXPORT MONTHLY_MGMT` → `PKG_FILE_EXPORT.RUN('M05_020', 'MONTHLY_MGMT')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_RPT.txt:269`、`shell/run_plsql.sh:46-57,63-74` |
| `M06_010` | `run_plsql.sh` | `batch.env` | `PRC_PURGE_HISTORY` | prm=`PRC_PURGE_HISTORY` → `PRC_PURGE_HISTORY('M06_010')`（位置で渡す。1 番目は環境変数 `JOB_ID`） | 0 / 8 / 12（下の注） | `jobnet/CDWH_MONTH_PURGE.txt:25`、`shell/run_plsql.sh:46-57,63-74` |

`run_plsql.sh` の終了コードの決まり方（上の 43 行に共通）:

- 接続は `sqlplus -s -L $CONNECT_STR`。`CONNECT_STR` は `run_plsql.sh` の中に平文で書いた接続文字列で、`batch.env` のウォレットの別名（`CDWH_CONN`）を使っていない【事実】（`shell/run_plsql.sh:24,63`。値は写さない）。
- SQL*Plus の中は `WHENEVER OSERROR EXIT 8`、`WHENEVER SQLERROR EXIT 8 ROLLBACK`、`BEGIN <呼び出し文>; END;`、`EXIT 0`（`shell/run_plsql.sh:64-73`）。PL/SQL ブロックのエラーで `WHENEVER SQLERROR` が働き、8 で終わる（`product-behavior.md` の「SQL*Plus」）。正常なら `EXIT 0` で確定して 0 で終わる（同）。
- `RC=$?` は `sqlplus` の終了コード（パイプは無い。出力はログファイルへのリダイレクト。`shell/run_plsql.sh:63,75`）。0 なら 0 を返す。0 以外のとき、ログに `ORA-01017` などの接続エラーの文字があれば 12、それ以外は 8（`shell/run_plsql.sh:78-91`）。接続に失敗したときの `sqlplus` の終了コードは参考資料で確かめられていない（`product-behavior.md` の「確かめられていないこと」）。0 以外になると考えられる【推測】。
- 引数の誤り、プログラム ID・ジョブ ID の形の誤りは 8（`shell/run_plsql.sh:27-43`）。`batch.env` を読めないときも 8（:21）。
- JP1 の判定（`wth=0; tho=4;`）では 0 が正常、8 と 12 は異常【事実】。返し得る値に 1〜4（警告）は無い。
- PL/SQL の例外は、どのプログラムも `WHEN OTHERS` で `ROLLBACK` → `PKG_CTL_COMMON.FAIL_RUN` → `RAISE` と上げ直す（4. の表）。例外を上げ直さない所は `PKG_DWH_LOAN_CONTRACT.RUN` の店ごとの `WHEN OTHERS THEN NULL`（`plsql/pkg_dwh_loan_contract.sql:105-107`）と、`PKG_CTL_COMMON` の 4 つの記録用サブプログラム（11. を参照）。

`run_plsql.sh` 以外のジョブ:

| ジョブ | シェル | 読み込む共通ファイル / SQL ファイル | 呼ぶサブプログラム | 引数の受け渡し（JP1 → シェル → PL/SQL） | 終了コードの決まり方 | 根拠 |
|---|---|---|---|---|---|---|
| `D01_010` | `day_start.sh` | `batch.env` | `run_plsql.sh` を入れ子で呼び、`PRC_SET_PROC_DATE` | 引数なし → `"${CDWH_BIN}/run_plsql.sh" PRC_SET_PROC_DATE NEXT` → `PRC_SET_PROC_DATE('<JOB_ID>', 'NEXT')`（位置で渡す。`JOB_ID` はジョブの `env=` の値 `D01_010` が子のシェルに渡ると考えられる【推測】）。そのあと `run_sql` で `CTL_PROC_DATE` を読み、`/cdwh/work/<処理日>` を作る | `run_plsql.sh` が 0 以外なら 8。処理日が 8 桁でなければ 8。フォルダを作れなければ 8。正常は 0 | `shell/day_start.sh:20-44` |
| `D02_010`、`D03_010`、`D04_010`、`M02_010` | `recv_wait.sh` | `batch.env` | 無し（ファイルの数を数えるだけ） | `prm="CIF"` / `"LOAN"` / `"ACC"` / `"SIN"` → `$1`。群ごとにフォルダ（`/cdwh/recv/cif` など）と数（3 / 6 / 2 / 1）を決め、`*.end` の数がそろうまで 60 秒ごとに数える。上限 180 分 | そろえば 0。群の誤り、フォルダが無い、時間切れは 8 | `shell/recv_wait.sh:25-58`、`shell/batch.env:46-47` |
| `D02_020`、`D03_020`、`D04_020` | `load_cif.sh`、`load_loan.sh`、`load_acc.sh` | `batch.env`、制御ファイル `/cdwh/ctl/<ファイル>.ctl`（渡されていない。`__PROC_DATE__` を処理日に置き換えて `/cdwh/work/<処理日>/` に写して使う） | 無し（SQL*Loader と、`run_sql` の `MERGE INTO CTL_FILE_RECV`） | 引数なし。ファイルごとに: トレーラ行 `T,<件数>` を読む → `sqlldr userid="${CDWH_CONN_OWN}" ... errors=0` → `CTL_FILE_RECV` に件数を `MERGE` して `COMMIT`。`load_acc.sh` の `acc_balance` だけ `direct=true` | `sqlldr` が 0 以外なら 8（2 の警告も 8 にする。`product-behavior.md` の「SQL*Loader」）。ファイルが無い・空、トレーラの形の誤り、`MERGE` の失敗も 8。正常は 0 | `shell/load_cif.sh:39-94`、`shell/load_loan.sh:41-96`、`shell/load_acc.sh:41-100` |
| `M02_020` | `load_sin.sh` | `batch.env` | `run_plsql.sh` を入れ子で呼び、`PRC_STG_SIN_RATING_LOAD` | 引数なし。`/cdwh/recv/sin/sin_rating.csv` の行数−1 を数え、`/cdwh/recv/sin_rating.csv` に `cp -p` → `CTL_FILE_RECV` に `MERGE` → `"${CDWH_BIN}/run_plsql.sh" PRC_STG_SIN_RATING_LOAD` → `PRC_STG_SIN_RATING_LOAD('<JOB_ID>')`（【推測】は `D01_010` と同じ）→ `sin_rating.end` を消す | 途中の失敗はどれも 8。フラグを消せないときは警告の記録だけで 0 | `shell/load_sin.sh:24-85` |
| `D10_040`、`M04_070` | `send_verify.sh` | `batch.env` | 無し（`run_sql` で `CTL_FILE_SEND` を読む） | `prm="DAILY"` / `"MONTHLY_REG"` → `$1`。処理日・未送信（`SEND_STATUS='0'`）の行のうち、種類ごとのファイル名の形に合うものについて、`/cdwh/send/<ファイル>` の行数−1 と `RECORD_CNT` を比べる | 1 件も照合できない、ファイルが無い、件数が違う、種類の誤りは 8。すべて一致で 0 | `shell/send_verify.sh:18-68` |
| `D10_050`、`M04_080`、`M05_030` | `send_file.sh` | `batch.env` | 無し（`run_sql` で `CTL_FILE_SEND` を読み、更新） | `prm="DAILY"` / `"MONTHLY_REG"` / `"MONTHLY_MGMT"` → `$1`。未送信のファイルを 1 つずつ `utlsend -f <CDWHS01〜08> -file /cdwh/send/<ファイル> -sync -w 1800` で送り、成功なら `SEND_STATUS='1'` にして `/cdwh/send/done` へ移す。失敗なら `'9'` | 1 件でも失敗（形の誤り、`utlsend` の 0 以外、記録の失敗）があれば 8。無ければ 0（送るものが 0 件でも 0） | `shell/send_file.sh:26-101`、`shell/batch.env:57,60` |
| `D11_010` | `month_check.sh` | `batch.env` | 無し | 引数なし。`CTL_PROC_DATE.MONTH_END_FLG` を読み、`'1'` なら `ajsentry -n /CDWH/CDWH_MONTH_END` | フラグが `0`/`1` でない、`ajsentry` が 0 以外なら 8。ほかは 0 | `shell/month_check.sh:19-41` |
| `D11_020`、`M06_020` | `gather_stats.sh` | `batch.env` | `DBMS_STATS.GATHER_SCHEMA_STATS('CDWH', options => 'GATHER STALE', degree => 4)`（`run_sql` を `SQL_CONN="${CDWH_CONN_OWN}"` で） | 引数なし | 失敗は 4（警告）。`batch.env` を読めないときも 4。正常は 0 | `shell/gather_stats.sh:17-35` |
| `D11_030` | `archive_recv.sh` | `batch.env` | 無し | 引数なし。`/cdwh/recv/{cif,loan,acc}/*.dat` を `gzip` して `/cdwh/archive/<処理日>/` に置き、元を消す。同じフォルダの `*.end` を消す。`-mtime +31` の古い退避フォルダを消す | 失敗があれば 4（警告）。処理日を取れないときも 4。ほかは 0 | `shell/archive_recv.sh:20-68` |
| `D11_040` | `purge_log.sh` | `batch.env` | 無し | 引数なし。`/cdwh/log` の `-mtime +90` のファイルを消す | いつも 0（`find -delete` の結果を見ない） | `shell/purge_log.sh:15-28` |
| `D11_050` | `day_end.sh` | `batch.env` | 無し（`run_sql` で `CTL_JOB_RUN` を読む）。異常があれば `notify.sh` を呼ぶ | 引数なし。処理日の `CTL_JOB_RUN` で `STATUS <> 'N'` の数を数える | 0 件なら 0。1 件以上、または読めないときは `notify.sh JN_D11_END D11_050 8` を呼んで 8 | `shell/day_end.sh:19-49` |
| `R_` の 17 ユニット（`ty=rj`） | `notify.sh` | `batch.env` | 無し（`opsmsg send`、失敗なら `logger`） | `prm="<ネストジョブネット名>"` → `$1`。環境変数 `AJSNETNAME`、`AJSPRE_ST` を読む（JP1 が設定するとシェルのコメントにある。`shell/notify.sh:13-14`。値の出どころは【不明】） | いつも 0（`batch.env` を読めないときも 0） | `shell/notify.sh:24-49`、`jobnet/CDWH_DAILY.txt:664-751` ほか |

- 返し得る値と JP1 の判定（`wth=0; tho=4;`）: 0 は正常、4（`gather_stats.sh`、`archive_recv.sh`）は警告、8・12 は異常。警告で後続が動くことは【推測】（`jp1-unit-definition.md`）。
- `send_verify.sh` は `MONTHLY_MGMT` の種類も受け付けるが（`shell/send_verify.sh:22`）、`JN_M05_RPT_MGMT` には件数確認のジョブが無く、どのジョブも `MONTHLY_MGMT` で呼ばない（`jobnet/CDWH_MONTH_RPT.txt:242-290`）。
- シェルが PL/SQL を直接実行している所（`run_sql` の文）は、4. の「パッケージに入っていない部品」に載せる。

## 4. パッケージとサブプログラム

抜き出しは 3 つのサブエージェントに分けた（パッケージ 10 本、単独プロシージャ 15 本、同 17 本）。行番号は抜き出しの結果で、要の所（`plsql/pkg_file_export.sql:297-330`、`plsql/pkg_dwh_loan_contract.sql:100-108`、`plsql/prc_purge_history.sql:36-66`）は自分で読み直した。

| パッケージ | サブプログラム | 公開 / 非公開 | 役割（1 行） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `PKG_CTL_COMMON`（実行管理共通） | `GET_PROC_DATE`（処理日） | 公開 | `CTL_PROC_DATE.PROC_DATE` を返す（無ければ -20001） | 全プログラム（`START_RUN`、`LOG_ERROR`、`PKG_PARTITION_UTIL.TRUNCATE_OLD` を含む） | `plsql/pkg_ctl_common.sql:66-78` |
| 同 | `GET_PROC_MONTH`（月次の対象月） | 公開 | `CTL_PROC_DATE.PROC_MONTH` を返す | 月次のプログラム、`PKG_FILE_EXPORT.RUN`、`PRC_STG_SIN_RATING_LOAD` | `plsql/pkg_ctl_common.sql:82-94` |
| 同 | `GET_PARAM`（パラメータ） | 公開 | `CTL_PARAM` の値を返す | `PRC_MRT_COLLECTION_LIST`、`PRC_MRT_LARGE_EXPOSURE`、`PRC_RPT_LARGE_EXPOSURE` | `plsql/pkg_ctl_common.sql:98-111` |
| 同 | `START_RUN`（実行開始） | 公開 | `CTL_JOB_RUN` に状態 `'R'` の行を足し、実行 ID を返す（自律トランザクション。失敗時は NULL を返す） | 全プログラム（42 本） | `plsql/pkg_ctl_common.sql:115-141` |
| 同 | `END_RUN`（正常終了） | 公開 | 状態を `'N'` にし件数を入れる（自律トランザクション） | 全プログラム | `plsql/pkg_ctl_common.sql:145-164` |
| 同 | `FAIL_RUN`（異常終了（エラーログにも残す）） | 公開 | 状態を `'E'` にし、`LOG_ERROR` を呼ぶ（自律トランザクション） | 全プログラムの例外部 | `plsql/pkg_ctl_common.sql:168-193` |
| 同 | `LOG_ERROR`（エラーログ（表とログファイルの両方に書く）） | 公開 | `CTL_ERROR_LOG` と `DIR_CDWH_LOG` の `cdwh_<処理日>.log` に書く（自律トランザクション） | `FAIL_RUN`、`PKG_PARTITION_UTIL`、各プログラム | `plsql/pkg_ctl_common.sql:197-255` |
| `PKG_DELINQ_CALC`（延滞日数・延滞区分計算） | `PREPARE_PARTITION`（当日パーティションの準備） | 非公開 | `PKG_PARTITION_UTIL.ENSURE_PARTITION`・`TRUNCATE_FOR` を呼ぶ | `RUN` | `plsql/pkg_delinq_calc.sql:34-39` |
| 同 | `CALC_DELINQUENCY`（延滞状況の作成） | 非公開 | `DWH_DELINQUENCY_DAILY` に `INSERT ... SELECT` | `RUN` | `plsql/pkg_delinq_calc.sql:45-119` |
| 同 | `RUN`（入口） | 公開 | 入口 | ジョブ `D08_010` | `plsql/pkg_delinq_calc.sql:124-154` |
| `PKG_DWH_CUSTOMER`（顧客統合（履歴）） | `RUN`（入口） | 公開 | 当日分の戻し → 変わった顧客の版を閉じる → 新しい版を入れる | ジョブ `D05_010` | `plsql/pkg_dwh_customer.sql:33-168` |
| `PKG_DWH_LOAN_CONTRACT`（貸出契約統合） | `RUN`（入口） | 公開 | 店ごとに `DWH_LOAN_CONTRACT` へ `MERGE` し、店ごとに確定 | ジョブ `D06_010` | `plsql/pkg_dwh_loan_contract.sql:31-118` |
| `PKG_FILE_EXPORT`（ファイル書き出し） | `q` | 非公開 | 文字列を二重引用符で囲む | `write_*` | `plsql/pkg_file_export.sql:47-51` |
| 同 | `n` | 非公開 | 数値を文字にする | `write_*` | `plsql/pkg_file_export.sql:54-61` |
| 同 | `d` | 非公開 | 日付を `YYYY-MM-DD` にする | `write_*` | `plsql/pkg_file_export.sql:64-68` |
| 同 | `open_csv` | 非公開 | ファイルを `'w'` で開き見出し行を書く | `write_*` | `plsql/pkg_file_export.sql:73-84` |
| 同 | `register_file` | 非公開 | `CTL_FILE_SEND` に `MERGE` | `RUN` | `plsql/pkg_file_export.sql:89-111` |
| 同 | `write_delinq_daily` | 非公開 | 延滞先日報の CSV | `RUN`（2 回: 送信用と共有フォルダ用） | `plsql/pkg_file_export.sql:116-136` |
| 同 | `write_collection` | 非公開 | 督促リストの CSV | `RUN` | `plsql/pkg_file_export.sql:141-161` |
| 同 | `write_risk_loan` | 非公開 | リスク管理債権の CSV | `RUN` | `plsql/pkg_file_export.sql:166-183` |
| 同 | `write_self_assess` | 非公開 | 自己査定集計の CSV | `RUN` | `plsql/pkg_file_export.sql:188-205` |
| 同 | `write_large_exposure` | 非公開 | 大口信用供与等の CSV | `RUN` | `plsql/pkg_file_export.sql:210-227` |
| 同 | `write_industry_loan` | 非公開 | 業種別貸出金の CSV | `RUN` | `plsql/pkg_file_export.sql:232-248` |
| 同 | `write_provision` | 非公開 | 引当金算定基礎の CSV | `RUN` | `plsql/pkg_file_export.sql:253-270` |
| 同 | `write_mgmt_monthly` | 非公開 | 経営会議月報の CSV | `RUN` | `plsql/pkg_file_export.sql:275-292` |
| 同 | `RUN`（入口） | 公開 | `p_arg`（`DAILY`/`MONTHLY_REG`/`MONTHLY_MGMT`）で書き出すファイルを切り替える | ジョブ `D10_030`、`M04_060`、`M05_020` | `plsql/pkg_file_export.sql:297-371` |
| `PKG_FILE_RECV_CHECK`（受信ファイル件数照合） | `FILE_LIST`（群に属するファイル ID） | 非公開 | 群ごとのファイル ID を固定で返す | `RUN` | `plsql/pkg_file_recv_check.sql:36-49` |
| 同 | `COUNT_STG`（ファイル ID に対応する STG 表の当日件数） | 非公開 | STG 表の件数を数える | `RUN` | `plsql/pkg_file_recv_check.sql:53-87` |
| 同 | `RUN`（入口） | 公開 | トレーラ件数と取込件数を照合し `CTL_FILE_RECV` に書く。不一致は確定してから -20101 | ジョブ `D02_030`、`D03_030`、`D04_030`、`M02_030` | `plsql/pkg_file_recv_check.sql:91-163` |
| `PKG_MRT_PROVISION_BASE`（引当基礎集計） | `BUILD_BASE`（引当基礎の作成） | 非公開 | 債務者ごとの引当額を `INSERT` | `RUN` | `plsql/pkg_mrt_provision_base.sql:37-120` |
| 同 | `RUN`（入口） | 公開 | 入口 | ジョブ `M02_050` | `plsql/pkg_mrt_provision_base.sql:125-171` |
| `PKG_OBLIGOR_RATING`（債務者区分判定） | `BUILD_RATING`（債務者区分の作成） | 非公開 | 査定 → 前月 → 正常先の順で区分を決め、補正して `INSERT` | `RUN` | `plsql/pkg_obligor_rating.sql:43-139` |
| 同 | `RUN`（入口） | 公開 | 入口 | ジョブ `M02_040` | `plsql/pkg_obligor_rating.sql:144-176` |
| `PKG_PARTITION_UTIL`（パーティション操作共通） | `DATE_LITERAL` | 非公開 | 日付を `DATE 'YYYY-MM-DD'` の文字列にする | `ENSURE_PARTITION`、`TRUNCATE_FOR`、`EXCHANGE_FOR` | `plsql/pkg_partition_util.sql:53-59` |
| 同 | `EXEC_DDL` | 非公開 | 文を記録してから `EXECUTE IMMEDIATE` | 公開の 4 本 | `plsql/pkg_partition_util.sql:63-70` |
| 同 | `ENSURE_PARTITION`（パーティションの確保） | 公開 | `LOCK TABLE ... PARTITION FOR` | `PKG_DELINQ_CALC`、`PKG_OBLIGOR_RATING`、`PKG_MRT_PROVISION_BASE`、`PRC_COLLATERAL_ALLOC`、`PRC_DWH_DEPOSIT_BALANCE`、`PRC_DWH_LOAN_BALANCE`、`PRC_LOAN_MONTH_END`、`PRC_MRT_DELINQ_SUMMARY_D` | `plsql/pkg_partition_util.sql:74-82` |
| 同 | `TRUNCATE_FOR`（パーティションの切り捨て） | 公開 | `ALTER TABLE ... TRUNCATE PARTITION FOR` | 上のうち `PRC_DWH_LOAN_BALANCE` を除く 7 本 | `plsql/pkg_partition_util.sql:86-98` |
| 同 | `EXCHANGE_FOR`（パーティションの交換） | 公開 | `ALTER TABLE ... EXCHANGE PARTITION FOR ... WITH TABLE` | `PRC_DWH_LOAN_BALANCE` | `plsql/pkg_partition_util.sql:102-117` |
| 同 | `TRUNCATE_OLD`（保存期間切れパーティションの削除） | 公開 | 保存期間を過ぎたパーティションを `TRUNCATE` してから `DROP` | `PRC_PURGE_HISTORY`。運用ロールにも実行権限がある（`plsql/99_grant_exec.sql:65`） | `plsql/pkg_partition_util.sql:121-186` |
| `PKG_RPT_RISK_LOAN`（リスク管理債権作成（当局向け）） | `delete_month` | 非公開 | 対象月の行を消す | `RUN` | `plsql/pkg_rpt_risk_loan.sql:42-49` |
| 同 | `check_rating` | 非公開 | 当月の債務者区分が無い顧客を数えて警告に残す | `RUN` | `plsql/pkg_rpt_risk_loan.sql:55-83` |
| 同 | `insert_report` | 非公開 | リスク管理債権を作る（法人個人別＋合計行） | `RUN` | `plsql/pkg_rpt_risk_loan.sql:88-148` |
| 同 | `RUN`（入口） | 公開 | 入口 | ジョブ `M04_010` | `plsql/pkg_rpt_risk_loan.sql:153-191` |

パッケージごとの本数と行数（表の行を数えた）:

| パッケージ | 公開 | 非公開 | 計 | 行数（ファイル） | 仕様部 / 本体 |
|---|---:|---:|---:|---:|---|
| `PKG_CTL_COMMON` | 7 | 0 | 7 | 258 | `:18-53` / `:56-256` |
| `PKG_DELINQ_CALC` | 1 | 2 | 3 | 157 | `:2-22` / `:25-156` |
| `PKG_DWH_CUSTOMER` | 1 | 0 | 1 | 171 | `:17-23` / `:26-169` |
| `PKG_DWH_LOAN_CONTRACT` | 1 | 0 | 1 | 121 | `:16-22` / `:25-119` |
| `PKG_FILE_EXPORT` | 1 | 13 | 14 | 373 | `:25-32` / `:34-372` |
| `PKG_FILE_RECV_CHECK` | 1 | 2 | 3 | 166 | `:19-26` / `:29-164` |
| `PKG_MRT_PROVISION_BASE` | 1 | 1 | 2 | 174 | `:2-23` / `:26-173` |
| `PKG_OBLIGOR_RATING` | 1 | 1 | 2 | 179 | `:2-21` / `:24-178` |
| `PKG_PARTITION_UTIL` | 4 | 2 | 6 | 189 | `:18-42` / `:45-187` |
| `PKG_RPT_RISK_LOAN` | 1 | 3 | 4 | 193 | `:25-31` / `:33-192` |
| 計 | 19 | 24 | 43 | 1,981 | — |

同じ名前で引数の違うサブプログラムは無い。パッケージの初期化部は 10 本とも無い。

パッケージに入っていない部品（トリガー、シノニム、マテリアライズドビュー、SQL*Loader の制御ファイルの中身は入力に無い。トリガーは `plsql/`・`ddl/` のどちらにも無い）:

| 名前 | 種類 | 対象（テーブルなど）と実体 | 動く条件・使われ方 | 書く先 / 読む先 | 根拠 |
|---|---|---|---|---|---|
| `PRC_SET_PROC_DATE`（処理日付更新） | PROCEDURE（単独。引数 `p_job_id`, `p_mode DEFAULT 'NEXT'`, `p_date DEFAULT NULL`） | — | `day_start.sh` から `NEXT` で。`p_mode='SET'` で任意の日を入れる入口がある（見出しは「障害時の手修正用」） | 書く `CTL_PROC_DATE` / 読む `MST_CALENDAR` | `plsql/prc_set_proc_date.sql:17-103` |
| `PRC_STG_SIN_RATING_LOAD`（自己査定結果取込） | PROCEDURE（単独） | — | `load_sin.sh` から | 書く `STG_SIN_RATING`（`TRUNCATE` → `INSERT`）/ 読む `STG_SIN_RATING_EXT`、`MST_OBLIGOR_CLASS` | `plsql/prc_stg_sin_rating_load.sql:16-96` |
| `PRC_DWH_CUSTOMER_CONTACT`（顧客連絡先統合） | PROCEDURE（単独） | — | ジョブ `D05_020` | 書く `DWH_CUSTOMER_CONTACT`（`MERGE`・`DELETE`）/ 読む `STG_CIF_ADDRESS`、`MST_CODE` | `plsql/prc_dwh_customer_contact.sql:18-105` |
| `PRC_DWH_CREDIT_GROUP`（与信グループ統合） | PROCEDURE（単独） | — | ジョブ `D05_030` | 書く `DWH_CREDIT_GROUP`（`MERGE`）/ 読む `STG_CIF_GROUP` | `plsql/prc_dwh_credit_group.sql:16-68` |
| `PRC_DWH_LOAN_BALANCE`（貸出残高日次反映） | PROCEDURE（単独） | — | ジョブ `D06_020` | 書く `DWH_LOAN_BALANCE_WK`（`TRUNCATE`・`INSERT`）、`DWH_LOAN_BALANCE_DAILY`（パーティション交換）/ 読む `STG_LN_BALANCE` | `plsql/prc_dwh_loan_balance.sql:16-79` |
| `PRC_DWH_REPAY_RESULT`（返済実績蓄積） | PROCEDURE（単独） | — | ジョブ `D06_030` | 書く `DWH_REPAY_RESULT`（`INSERT`）/ 読む `STG_LN_REPAY_RESULT` | `plsql/prc_dwh_repay_result.sql:16-62` |
| `PRC_DWH_REPAY_SCHEDULE`（返済予定反映・未収額計算） | PROCEDURE（単独） | — | ジョブ `D06_040` | 書く `DWH_REPAY_SCHEDULE`（`MERGE` 2 回）/ 読む `STG_LN_REPAY_SCHED`、`DWH_REPAY_RESULT` | `plsql/prc_dwh_repay_schedule.sql:17-104` |
| `PRC_DWH_COLLATERAL`（担保統合） | PROCEDURE（単独） | — | ジョブ `D06_050` | 書く `DWH_COLLATERAL`（`MERGE`・`DELETE`）/ 読む `STG_LN_COLLATERAL` | `plsql/prc_dwh_collateral.sql:16-96` |
| `PRC_DWH_GUARANTEE`（保証統合） | PROCEDURE（単独） | — | ジョブ `D06_060` | 書く `DWH_GUARANTEE`（`MERGE`・`DELETE`）/ 読む `STG_LN_GUARANTEE` | `plsql/prc_dwh_guarantee.sql:17-97` |
| `PRC_DWH_DEPOSIT_BALANCE`（預金残高日次反映） | PROCEDURE（単独） | — | ジョブ `D07_010` | 書く `DWH_DEPOSIT_BALANCE`（当日パーティション）/ 読む `STG_ACC_BALANCE` | `plsql/prc_dwh_deposit_balance.sql:15-66` |
| `PRC_DWH_DEPOSIT_TXN`（入出金明細蓄積） | PROCEDURE（単独） | — | ジョブ `D07_020` | 書く `DWH_DEPOSIT_TXN`（`DELETE`・`INSERT`）、`CTL_ERROR_LOG`（`INSERT`）/ 読む `STG_ACC_TXN` | `plsql/prc_dwh_deposit_txn.sql:18-119` |
| `PRC_DELINQ_HISTORY`（延滞履歴更新） | PROCEDURE（単独） | — | ジョブ `D08_020` | 書く `DWH_DELINQ_HISTORY`（`MERGE`・`UPDATE`）/ 読む `DWH_DELINQUENCY_DAILY`、`DWH_LOAN_CONTRACT` | `plsql/prc_delinq_history.sql:2-121` |
| `PRC_MRT_DELINQ_SUMMARY_D`（延滞集計（日次）） | PROCEDURE（単独） | — | ジョブ `D09_010` | 書く `MRT_DELINQ_SUMMARY_D`（当日パーティション）/ 読む `DWH_DELINQUENCY_DAILY`、`DWH_LOAN_BALANCE_DAILY` | `plsql/prc_mrt_delinq_summary_d.sql:2-89` |
| `PRC_MRT_CUSTOMER_EXPOSURE`（顧客別与信残高集計） | PROCEDURE（単独） | — | ジョブ `D09_020` | 書く `MRT_CUSTOMER_EXPOSURE`（`TRUNCATE`・`INSERT`）/ 読む `DWH_LOAN_BALANCE_DAILY`、`DWH_LOAN_CONTRACT`、`DWH_DELINQUENCY_DAILY`、`DWH_DEPOSIT_BALANCE` | `plsql/prc_mrt_customer_exposure.sql:2-104` |
| `PRC_MRT_COLLECTION_LIST`（督促対象抽出） | PROCEDURE（単独） | — | ジョブ `D09_030` | 書く `MRT_COLLECTION_LIST`（`TRUNCATE`・`INSERT`）/ 読む `DWH_DELINQUENCY_DAILY`、`DWH_REPAY_RESULT`、`DWH_DEPOSIT_BALANCE`、`CTL_PARAM`（`GET_PARAM`） | `plsql/prc_mrt_collection_list.sql:2-127` |
| `PRC_MRT_ANALYTICS_MASK`（分析用顧客の作成（マスク）） | PROCEDURE（単独） | — | ジョブ `D09_040` | 書く `MRT_CUSTOMER_MSK`（`TRUNCATE`・`INSERT`）、`DWH_CUST_KEY_MAP`（`INSERT`）/ 読む `DWH_CUSTOMER`、`DWH_CUST_KEY_MAP`、`DWH_OBLIGOR_RATING`、`DWH_CUSTOMER_CONTACT`、`MRT_CUSTOMER_EXPOSURE` | `plsql/prc_mrt_analytics_mask.sql:2-133` |
| `PRC_RPT_DELINQ_DAILY_LIST`（延滞先日報作成） | PROCEDURE（単独） | — | ジョブ `D10_010` | 書く `RPT_DELINQ_DAILY_LIST`（`DELETE`・`INSERT`）/ 読む `DWH_DELINQUENCY_DAILY`、`DWH_CUSTOMER`、`DWH_CUSTOMER_CONTACT`、`DWH_LOAN_BALANCE_DAILY`、`MST_PRODUCT` | `plsql/prc_rpt_delinq_daily_list.sql:18-102` |
| `PRC_RPT_COLLECTION_NOTICE`（督促リスト作成） | PROCEDURE（単独） | — | ジョブ `D10_020` | 書く `RPT_COLLECTION_NOTICE`（`DELETE`・`INSERT`）/ 読む `MRT_COLLECTION_LIST`、`DWH_CUSTOMER`、`DWH_CUSTOMER_CONTACT` | `plsql/prc_rpt_collection_notice.sql:18-100` |
| `PRC_LOAN_MONTH_END`（貸出月末残高確定） | PROCEDURE（単独） | — | ジョブ `M01_010` | 書く `DWH_LOAN_MONTH_END`（当月パーティション）/ 読む `DWH_LOAN_BALANCE_DAILY`、`DWH_LOAN_CONTRACT`、`MST_PRODUCT`、`DWH_CUSTOMER`、`DWH_DELINQUENCY_DAILY` | `plsql/prc_loan_month_end.sql:2-127` |
| `PRC_COLLATERAL_ALLOC`（保全配分） | PROCEDURE（単独） | — | ジョブ `M01_020` | 書く `DWH_COLLATERAL_ALLOC`（当月パーティション）/ 読む `DWH_LOAN_MONTH_END`、`DWH_COLLATERAL`、`MST_COLLATERAL_TYPE`、`DWH_GUARANTEE` | `plsql/prc_collateral_alloc.sql:2-172` |
| `PRC_MRT_DELINQ_SUMMARY_M`（延滞集計（月次）） | PROCEDURE（単独） | — | ジョブ `M03_010` | 書く `MRT_DELINQ_SUMMARY_M`（`DELETE`・`INSERT`）/ 読む `DWH_LOAN_MONTH_END`、`DWH_DELINQ_HISTORY`、`DWH_LOAN_CONTRACT` | `plsql/prc_mrt_delinq_summary_m.sql:2-120` |
| `PRC_MRT_LOAN_PORTFOLIO_M`（貸出ポートフォリオ集計） | PROCEDURE（単独） | — | ジョブ `M03_020` | 書く `MRT_LOAN_PORTFOLIO_M` / 読む `DWH_LOAN_MONTH_END`、`DWH_LOAN_CONTRACT` | `plsql/prc_mrt_loan_portfolio_m.sql:2-91` |
| `PRC_MRT_INDUSTRY_EXPOSURE`（業種別与信集計） | PROCEDURE（単独） | — | ジョブ `M03_030` | 書く `MRT_INDUSTRY_EXPOSURE_M` / 読む `DWH_LOAN_MONTH_END`、`MST_INDUSTRY` | `plsql/prc_mrt_industry_exposure.sql:2-84` |
| `PRC_MRT_LARGE_EXPOSURE`（大口与信集計） | PROCEDURE（単独） | — | ジョブ `M03_040` | 書く `MRT_LARGE_EXPOSURE_M` / 読む `DWH_LOAN_MONTH_END`、`DWH_COLLATERAL_ALLOC`、`DWH_CREDIT_GROUP`、`CTL_PARAM` | `plsql/prc_mrt_large_exposure.sql:2-109` |
| `PRC_MRT_BRANCH_KPI`（店別KPI集計） | PROCEDURE（単独） | — | ジョブ `M03_050` | 書く `MRT_BRANCH_KPI_M` / 読む `DWH_DEPOSIT_BALANCE`、`DWH_LOAN_MONTH_END`、`DWH_LOAN_CONTRACT` | `plsql/prc_mrt_branch_kpi.sql:2-132` |
| `PRC_MRT_OBLIGOR_MIGRATION`（債務者区分遷移集計） | PROCEDURE（単独） | — | ジョブ `M02_060` | 書く `MRT_OBLIGOR_MIGRATION_M` / 読む `DWH_OBLIGOR_RATING`、`DWH_LOAN_MONTH_END` | `plsql/prc_mrt_obligor_migration.sql:2-111` |
| `PRC_RPT_SELF_ASSESS`（自己査定集計作成（当局向け）） | PROCEDURE（単独） | — | ジョブ `M04_020` | 書く `RPT_SELF_ASSESS_M` / 読む `MRT_PROVISION_BASE_M` | `plsql/prc_rpt_self_assess.sql:16-85` |
| `PRC_RPT_LARGE_EXPOSURE`（大口信用供与等作成（当局向け）） | PROCEDURE（単独） | — | ジョブ `M04_030` | 書く `RPT_LARGE_EXPOSURE_M` / 読む `MRT_LARGE_EXPOSURE_M`、`DWH_CREDIT_GROUP`、`CTL_PARAM` | `plsql/prc_rpt_large_exposure.sql:19-114` |
| `PRC_RPT_INDUSTRY_LOAN`（業種別貸出金作成（当局向け）） | PROCEDURE（単独） | — | ジョブ `M04_040` | 書く `RPT_INDUSTRY_LOAN_M` / 読む `MRT_INDUSTRY_EXPOSURE_M`、`MST_INDUSTRY` | `plsql/prc_rpt_industry_loan.sql:16-93` |
| `PRC_RPT_PROVISION`（引当金算定基礎作成） | PROCEDURE（単独） | — | ジョブ `M04_050` | 書く `RPT_PROVISION_M` / 読む `MRT_PROVISION_BASE_M`、`MST_PROVISION_RATE` | `plsql/prc_rpt_provision.sql:17-106` |
| `PRC_RPT_MGMT_MONTHLY`（経営会議月報作成） | PROCEDURE（単独） | — | ジョブ `M05_010` | 書く `RPT_MGMT_MONTHLY`（`DELETE`・`INSERT`。前月・前年同月は自分を読む）/ 読む `MST_REPORT_ITEM`、`MRT_LOAN_PORTFOLIO_M`、`MRT_DELINQ_SUMMARY_M`、`MRT_BRANCH_KPI_M`、`RPT_RISK_LOAN_M` | `plsql/prc_rpt_mgmt_monthly.sql:24-149` |
| `PRC_PURGE_HISTORY`（保存期間切れ削除） | PROCEDURE（単独） | — | ジョブ `M06_010` | 読む `CTL_PARAM`（群 `PURGE`）。表ごとに `PKG_PARTITION_UTIL.TRUNCATE_OLD` を呼ぶ（5. の動的 SQL） | `plsql/prc_purge_history.sql:20-84` |
| `V_CUSTOMER_MASKED`（照会用顧客（氏名をマスク）） | ビュー | `DWH_CUSTOMER`（`CURRENT_FLG='1'`）＋ `DWH_CUSTOMER_CONTACT`（`ADDR_SEQ = 1`） | バッチからは読まれない。照会ロールに付与（`ddl/08_grant.sql:7`） | — | `ddl/07_view.sql:9-25` |
| `V_LOAN_CURRENT`（実行中の貸出と当日残高） | ビュー | `DWH_LOAN_CONTRACT`、`MST_BRANCH`、`MST_PRODUCT`、`CTL_PROC_DATE`、`DWH_LOAN_BALANCE_DAILY` | 同上（`ddl/08_grant.sql:8`） | — | `ddl/07_view.sql:29-54` |
| `V_DELINQ_CURRENT`（当日の延滞状況） | ビュー | `DWH_DELINQUENCY_DAILY`、`CTL_PROC_DATE`、`MST_DELINQ_CLASS`、`MST_BRANCH` | 同上（`ddl/08_grant.sql:9`） | — | `ddl/07_view.sql:58-79` |
| `STG_SIN_RATING_EXT`（自己査定結果（外部表）） | 外部表 | `DIR_CDWH_RECV:'sin_rating.csv'`（`/cdwh/recv/sin_rating.csv`）。`JA16SJIS`、`SKIP 1`、`REJECT LIMIT 0`。不良・ログは `DIR_CDWH_LOG` の `sin_rating.bad`・`sin_rating.log` | `PRC_STG_SIN_RATING_LOAD` が読む | 読む先: 上のファイル | `ddl/03_stg.sql:303-327` |
| `SEQ_CTL_RUN_ID`、`SEQ_CTL_LOG_ID` | シーケンス | — | `START_RUN`、`LOG_ERROR`、`PRC_DWH_DEPOSIT_TXN` が使う | — | `ddl/02_ctl.sql:134-135` |
| SQL*Loader の制御ファイル 11 本（`cif_customer.ctl` ほか） | 制御ファイル（渡されていない） | `/cdwh/ctl/<ファイル>.ctl` | `load_cif.sh`・`load_loan.sh`・`load_acc.sh` が `sed` で処理日を埋めて使う | 書く先は STG_ の 11 表と考えられる【推測】（表のコメント「…ファイルの取込先」。`ddl/03_stg.sql:26` ほか） | `shell/load_cif.sh:60-63` ほか |
| `run_sql` の文（シェルに直接書かれた SQL） | シェルの SQL | `CTL_PROC_DATE` の参照（全シェル）、`CTL_FILE_RECV` の `MERGE`（load_* 4 本）、`CTL_FILE_SEND` の参照・更新（send_* 2 本）、`CTL_JOB_RUN` の参照（day_end）、`DBMS_STATS`（gather_stats） | 各シェル | 6. の表 | `shell/batch.env:94-101`、`shell/load_cif.sh:72-82`、`shell/send_file.sh:56-57,91-93`、`shell/send_verify.sh:32-33`、`shell/day_end.sh:27-28,39-40`、`shell/month_check.sh:22`、`shell/gather_stats.sh:23-26` |
| `00_param.sql`、`99_grant_exec.sql` | SQL ファイル（導入時に人が流す） | `CTL_PARAM`・`CTL_PROC_DATE`・MST_ 6 表の初期値の `MERGE` / 権限の付与 | ジョブからは呼ばれない（9. を参照） | — | `plsql/00_param.sql:1-155`、`plsql/99_grant_exec.sql:1-82` |

単独プロシージャは 32 本 3,391 行（どれも 1 ファイル 1 本で、引数は `p_job_id IN VARCHAR2` だけ。例外は `PRC_SET_PROC_DATE`）。

## 5. 呼び出し関係

`PKG_CTL_COMMON`（実行管理共通）は 42 本すべてが呼ぶ（`START_RUN`・`GET_PROC_DATE`・`END_RUN`・`FAIL_RUN` ほか）ので、図では矢印を省き、下に 1 つだけ置く。

日次（`CDWH_DAILY`）:

```mermaid
flowchart LR
  JP1[JP1 ジョブ] --> RP[run_plsql.sh]
  JP1 --> DS[day_start.sh] --> RP
  RP --> SPD[PRC_SET_PROC_DATE<br/>処理日付更新]
  RP --> FRC[PKG_FILE_RECV_CHECK.RUN<br/>受信ファイル件数照合]
  RP --> CUS[PKG_DWH_CUSTOMER.RUN<br/>顧客統合（履歴）]
  RP --> CON[PRC_DWH_CUSTOMER_CONTACT<br/>顧客連絡先統合]
  RP --> CGR[PRC_DWH_CREDIT_GROUP<br/>与信グループ統合]
  RP --> LNC[PKG_DWH_LOAN_CONTRACT.RUN<br/>貸出契約統合]
  RP --> LNB[PRC_DWH_LOAN_BALANCE<br/>貸出残高日次反映]
  RP --> RPR[PRC_DWH_REPAY_RESULT<br/>返済実績蓄積]
  RP --> RPS[PRC_DWH_REPAY_SCHEDULE<br/>返済予定反映・未収額計算]
  RP --> COL[PRC_DWH_COLLATERAL<br/>担保統合]
  RP --> GUA[PRC_DWH_GUARANTEE<br/>保証統合]
  RP --> DPB[PRC_DWH_DEPOSIT_BALANCE<br/>預金残高日次反映]
  RP --> DPT[PRC_DWH_DEPOSIT_TXN<br/>入出金明細蓄積]
  RP --> DLC[PKG_DELINQ_CALC.RUN<br/>延滞日数・延滞区分計算]
  RP --> DLH[PRC_DELINQ_HISTORY<br/>延滞履歴更新]
  RP --> MSD[PRC_MRT_DELINQ_SUMMARY_D<br/>延滞集計（日次）]
  RP --> MCE[PRC_MRT_CUSTOMER_EXPOSURE<br/>顧客別与信残高集計]
  RP --> MCL[PRC_MRT_COLLECTION_LIST<br/>督促対象抽出]
  RP --> MAM[PRC_MRT_ANALYTICS_MASK<br/>分析用顧客の作成（マスク）]
  RP --> RDL[PRC_RPT_DELINQ_DAILY_LIST<br/>延滞先日報作成]
  RP --> RCN[PRC_RPT_COLLECTION_NOTICE<br/>督促リスト作成]
  RP --> FEX[PKG_FILE_EXPORT.RUN<br/>ファイル書き出し]
  DLC --> DLCP[PREPARE_PARTITION / CALC_DELINQUENCY]
  FEX --> FEXP[register_file / write_* 8 本 / open_csv / q / n / d]
  FRC --> FRCP[FILE_LIST / COUNT_STG]
  DLCP --> PU[PKG_PARTITION_UTIL<br/>パーティション操作共通<br/>ENSURE_PARTITION / TRUNCATE_FOR / EXCHANGE_FOR]
  LNB --> PU
  DPB --> PU
  MSD --> PU
  CTL[PKG_CTL_COMMON<br/>実行管理共通（全プログラムから）]
```

月次（`CDWH_MONTH_END`、`CDWH_MONTH_RPT`、`CDWH_MONTH_PURGE`）:

```mermaid
flowchart LR
  RP[run_plsql.sh] --> LME[PRC_LOAN_MONTH_END<br/>貸出月末残高確定]
  RP --> CAL[PRC_COLLATERAL_ALLOC<br/>保全配分]
  RP --> MDM[PRC_MRT_DELINQ_SUMMARY_M<br/>延滞集計（月次）]
  RP --> MLP[PRC_MRT_LOAN_PORTFOLIO_M<br/>貸出ポートフォリオ集計]
  RP --> MIE[PRC_MRT_INDUSTRY_EXPOSURE<br/>業種別与信集計]
  RP --> MLE[PRC_MRT_LARGE_EXPOSURE<br/>大口与信集計]
  RP --> MBK[PRC_MRT_BRANCH_KPI<br/>店別KPI集計]
  LS[load_sin.sh] --> RP
  RP --> SIN[PRC_STG_SIN_RATING_LOAD<br/>自己査定結果取込]
  RP --> FRC[PKG_FILE_RECV_CHECK.RUN]
  RP --> OBL[PKG_OBLIGOR_RATING.RUN<br/>債務者区分判定]
  RP --> PRV[PKG_MRT_PROVISION_BASE.RUN<br/>引当基礎集計]
  RP --> MOM[PRC_MRT_OBLIGOR_MIGRATION<br/>債務者区分遷移集計]
  RP --> RRL[PKG_RPT_RISK_LOAN.RUN<br/>リスク管理債権作成（当局向け）]
  RP --> RSA[PRC_RPT_SELF_ASSESS]
  RP --> RLE[PRC_RPT_LARGE_EXPOSURE]
  RP --> RIL[PRC_RPT_INDUSTRY_LOAN]
  RP --> RPV[PRC_RPT_PROVISION]
  RP --> RMM[PRC_RPT_MGMT_MONTHLY<br/>経営会議月報作成]
  RP --> FEX[PKG_FILE_EXPORT.RUN]
  RP --> PUR[PRC_PURGE_HISTORY<br/>保存期間切れ削除]
  OBL --> OBLP[BUILD_RATING]
  PRV --> PRVP[BUILD_BASE]
  RRL --> RRLP[delete_month / check_rating / insert_report]
  LME --> PU[PKG_PARTITION_UTIL<br/>ENSURE_PARTITION / TRUNCATE_FOR / TRUNCATE_OLD]
  CAL --> PU
  OBL --> PU
  PRV --> PU
  PUR --> PU
  CTL[PKG_CTL_COMMON<br/>実行管理共通（全プログラムから）]
```

パッケージの中の呼び出しは、`PKG_CTL_COMMON` の `START_RUN`・`LOG_ERROR` → `GET_PROC_DATE`、`FAIL_RUN` → `LOG_ERROR`、`PKG_PARTITION_UTIL` の公開 4 本 → `EXEC_DDL` → `PKG_CTL_COMMON.LOG_ERROR`（`plsql/pkg_ctl_common.sql:130,188,234`、`plsql/pkg_partition_util.sql:68`）。

再帰するサブプログラムは無し。

動的 SQL:

| # | 場所（サブプログラムと行） | 種類 | 組み立てた文の形（変わる所は `<当月>` のように書く） | 変わる所に入る値の出どころ（定数 / 引数 / テーブルの値） | 触るテーブル・呼ぶ先 | 根拠 |
|---:|---|---|---|---|---|---|
| 1 | `PRC_DWH_LOAN_BALANCE` :34 | `EXECUTE IMMEDIATE` | `TRUNCATE TABLE DWH_LOAN_BALANCE_WK` | 定数 | `DWH_LOAN_BALANCE_WK` | `plsql/prc_dwh_loan_balance.sql:34` |
| 2 | `PRC_STG_SIN_RATING_LOAD` :35 | `EXECUTE IMMEDIATE` | `TRUNCATE TABLE STG_SIN_RATING` | 定数 | `STG_SIN_RATING` | `plsql/prc_stg_sin_rating_load.sql:35` |
| 3 | `PRC_MRT_ANALYTICS_MASK` :39 | `EXECUTE IMMEDIATE` | `TRUNCATE TABLE MRT_CUSTOMER_MSK` | 定数 | `MRT_CUSTOMER_MSK` | `plsql/prc_mrt_analytics_mask.sql:39` |
| 4 | `PRC_MRT_COLLECTION_LIST` :45 | `EXECUTE IMMEDIATE` | `TRUNCATE TABLE MRT_COLLECTION_LIST` | 定数 | `MRT_COLLECTION_LIST` | `plsql/prc_mrt_collection_list.sql:45` |
| 5 | `PRC_MRT_CUSTOMER_EXPOSURE` :32 | `EXECUTE IMMEDIATE` | `TRUNCATE TABLE MRT_CUSTOMER_EXPOSURE` | 定数 | `MRT_CUSTOMER_EXPOSURE` | `plsql/prc_mrt_customer_exposure.sql:32` |
| 6 | `PKG_PARTITION_UTIL.ENSURE_PARTITION` :80-81（実行は `EXEC_DDL` :69） | `EXECUTE IMMEDIATE` | `LOCK TABLE <表名> PARTITION FOR (DATE '<処理日 / 対象月>') IN SHARE MODE` | 引数（呼ぶ側が定数の表名と `GET_PROC_DATE` / `GET_PROC_MONTH` を渡す） | 下の「表名を渡す呼び出し」の表 | `plsql/pkg_partition_util.sql:69,80-81` |
| 7 | `PKG_PARTITION_UTIL.TRUNCATE_FOR` :92-93 | `EXECUTE IMMEDIATE`（DDL） | `ALTER TABLE <表名> TRUNCATE PARTITION FOR (DATE '<日付>') UPDATE INDEXES` | 引数 | 同上 | `plsql/pkg_partition_util.sql:92-93` |
| 8 | `PKG_PARTITION_UTIL.EXCHANGE_FOR` :109-112 | `EXECUTE IMMEDIATE`（DDL） | `ALTER TABLE DWH_LOAN_BALANCE_DAILY EXCHANGE PARTITION FOR (DATE '<処理日>') WITH TABLE DWH_LOAN_BALANCE_WK INCLUDING INDEXES WITHOUT VALIDATION` | 引数（`PRC_DWH_LOAN_BALANCE` が定数で渡す。`plsql/prc_dwh_loan_balance.sql:21-22,72`） | `DWH_LOAN_BALANCE_DAILY`、`DWH_LOAN_BALANCE_WK` | `plsql/pkg_partition_util.sql:109-112` |
| 9 | `PKG_PARTITION_UTIL.TRUNCATE_OLD` :147-150 | `OPEN ... FOR`（文字列） | `SELECT PARTITION_NAME, HIGH_VALUE FROM USER_TAB_PARTITIONS WHERE TABLE_NAME = '<表名>' AND INTERVAL = 'YES' ORDER BY PARTITION_POSITION` | 表名はテーブルの値（`CTL_PARAM.PARAM_KEY`。`PRC_PURGE_HISTORY` から） | `USER_TAB_PARTITIONS` | `plsql/pkg_partition_util.sql:147-150` |
| 10 | `PKG_PARTITION_UTIL.TRUNCATE_OLD` :162 | `EXECUTE IMMEDIATE` | `SELECT <HIGH_VALUE> FROM DUAL` | 辞書の値（`USER_TAB_PARTITIONS.HIGH_VALUE`） | — | `plsql/pkg_partition_util.sql:162` |
| 11 | `PKG_PARTITION_UTIL.TRUNCATE_OLD` :165-168 | `EXECUTE IMMEDIATE`（DDL） | `ALTER TABLE <表名> TRUNCATE PARTITION <パーティション名> UPDATE INDEXES` → `ALTER TABLE <表名> DROP PARTITION <パーティション名> UPDATE INDEXES` | 表名はテーブルの値（`CTL_PARAM.PARAM_KEY`）、パーティション名は辞書の値 | 呼ぶ先の表は【不明】（`CTL_PARAM` の群 `PURGE` の行で決まる）。初期値の SQL には 6 表がある【事実】: `DWH_LOAN_BALANCE_DAILY`、`DWH_DELINQUENCY_DAILY`、`DWH_DEPOSIT_BALANCE`、`DWH_DEPOSIT_TXN`、`DWH_REPAY_RESULT`、`MRT_DELINQ_SUMMARY_D`（`plsql/00_param.sql:27-32`）。6 表とも入力に定義がある。本番の値が同じとは限らないので、これで全部とは書かない | `plsql/pkg_partition_util.sql:165-168`、`plsql/prc_purge_history.sql:40-64` |

表名を定数で `PKG_PARTITION_UTIL` に渡す呼び出し（6〜8 の「触るテーブル」）:

| 呼ぶ側 | 呼ぶ先 | 表名（定数） | 日付 | 根拠 |
|---|---|---|---|---|
| `PKG_DELINQ_CALC.PREPARE_PARTITION` | `ENSURE_PARTITION`、`TRUNCATE_FOR` | `DWH_DELINQUENCY_DAILY` | 処理日 | `plsql/pkg_delinq_calc.sql:29,37-38` |
| `PKG_OBLIGOR_RATING.RUN` | 同上 | `DWH_OBLIGOR_RATING` | 対象月 | `plsql/pkg_obligor_rating.sql:28,157-158` |
| `PKG_MRT_PROVISION_BASE.RUN` | 同上 | `MRT_PROVISION_BASE_M` | 対象月 | `plsql/pkg_mrt_provision_base.sql:30,139-140` |
| `PRC_COLLATERAL_ALLOC` | 同上 | `DWH_COLLATERAL_ALLOC` | 対象月 | `plsql/prc_collateral_alloc.sql:21,38-39` |
| `PRC_DWH_DEPOSIT_BALANCE` | 同上 | `DWH_DEPOSIT_BALANCE` | 処理日 | `plsql/prc_dwh_deposit_balance.sql:20,35-36` |
| `PRC_LOAN_MONTH_END` | 同上 | `DWH_LOAN_MONTH_END` | 対象月 | `plsql/prc_loan_month_end.sql:22,48-49` |
| `PRC_MRT_DELINQ_SUMMARY_D` | 同上 | `MRT_DELINQ_SUMMARY_D` | 処理日 | `plsql/prc_mrt_delinq_summary_d.sql:19,32-33` |
| `PRC_DWH_LOAN_BALANCE` | `ENSURE_PARTITION`、`EXCHANGE_FOR` | `DWH_LOAN_BALANCE_DAILY`（作業表 `DWH_LOAN_BALANCE_WK`） | 処理日 | `plsql/prc_dwh_loan_balance.sql:21-22,71-72` |

通らない呼び出し（定数だけで成り立たない条件の中、コメントにされた呼び出し）: 無し。

## 6. テーブルとファイルごとの操作

| テーブル | DDL の有無 | 登録 | 参照 | 更新 | 削除 | 根拠 |
|---|---|---|---|---|---|---|
| `CTL_PROC_DATE` | 有り | — | `PKG_CTL_COMMON.GET_PROC_DATE`・`GET_PROC_MONTH`、シェルの `get_proc_date`・`get_proc_month`・`month_check.sh`、ビュー 2 本 | `PRC_SET_PROC_DATE` | — | `plsql/pkg_ctl_common.sql:70-73,86-89`、`plsql/prc_set_proc_date.sql:79-89`、`shell/batch.env:94-101`、`shell/month_check.sh:22` |
| `CTL_JOB_RUN` | 有り | `PKG_CTL_COMMON.START_RUN` | `day_end.sh` | `END_RUN`、`FAIL_RUN` | — | `plsql/pkg_ctl_common.sql:126-132,153-158,176-180`、`shell/day_end.sh:27-28,39-40` |
| `CTL_FILE_RECV` | 有り | `load_cif.sh`・`load_loan.sh`・`load_acc.sh`・`load_sin.sh`（`MERGE`） | `PKG_FILE_RECV_CHECK.RUN`（`UPDATE ... RETURNING`） | 上のシェル（`MERGE`）、`PKG_FILE_RECV_CHECK.RUN` | — | `shell/load_cif.sh:72-82`、`shell/load_sin.sh:55-65`、`plsql/pkg_file_recv_check.sql:122-128` |
| `CTL_FILE_SEND` | 有り | `PKG_FILE_EXPORT.register_file`（`MERGE`） | `send_verify.sh`、`send_file.sh` | `register_file`（`MERGE`）、`send_file.sh` | — | `plsql/pkg_file_export.sql:96-108`、`shell/send_verify.sh:32-33`、`shell/send_file.sh:56-57,91-93` |
| `CTL_ERROR_LOG` | 有り | `PKG_CTL_COMMON.LOG_ERROR`、`PRC_DWH_DEPOSIT_TXN` | — | — | — | `plsql/pkg_ctl_common.sql:219-225`、`plsql/prc_dwh_deposit_txn.sql:76-91` |
| `CTL_PARAM` | 有り | （`00_param.sql` の `MERGE`。ジョブからは流れない） | `PKG_CTL_COMMON.GET_PARAM`、`PRC_PURGE_HISTORY` | — | — | `plsql/pkg_ctl_common.sql:105-109`、`plsql/prc_purge_history.sql:40-43` |
| `MST_BRANCH` | 有り | — | ビュー `V_LOAN_CURRENT`・`V_DELINQ_CURRENT` だけ | — | — | `ddl/07_view.sql:45,78` |
| `MST_PRODUCT` | 有り | — | `PRC_LOAN_MONTH_END`、`PRC_RPT_DELINQ_DAILY_LIST`、`V_LOAN_CURRENT` | — | — | `plsql/prc_loan_month_end.sql:107`、`plsql/prc_rpt_delinq_daily_list.sql:88` |
| `MST_INDUSTRY` | 有り | — | `PRC_MRT_INDUSTRY_EXPOSURE`、`PRC_RPT_INDUSTRY_LOAN` | — | — | `plsql/prc_mrt_industry_exposure.sql:69`、`plsql/prc_rpt_industry_loan.sql:78` |
| `MST_DELINQ_CLASS` | 有り | （`00_param.sql`） | `PKG_DELINQ_CALC.CALC_DELINQUENCY`、`V_DELINQ_CURRENT` | — | — | `plsql/pkg_delinq_calc.sql:114-116` |
| `MST_OBLIGOR_CLASS` | 有り | （`00_param.sql`） | `PKG_RPT_RISK_LOAN.insert_report`、`PRC_STG_SIN_RATING_LOAD` | — | — | `plsql/pkg_rpt_risk_loan.sql:116-122`、`plsql/prc_stg_sin_rating_load.sql:57,72` |
| `MST_PROVISION_RATE` | 有り | （`00_param.sql`） | `PKG_MRT_PROVISION_BASE.BUILD_BASE`、`PRC_RPT_PROVISION` | — | — | `plsql/pkg_mrt_provision_base.sql:98-100`、`plsql/prc_rpt_provision.sql:55-57,92-94` |
| `MST_CALENDAR` | 有り | — | `PRC_SET_PROC_DATE` | — | — | `plsql/prc_set_proc_date.sql:41-44,62-65` |
| `MST_CODE` | 有り | — | `PRC_DWH_CUSTOMER_CONTACT` | — | — | `plsql/prc_dwh_customer_contact.sql:49-53` |
| `MST_REPORT_ITEM` | 有り | （`00_param.sql`） | `PRC_RPT_MGMT_MONTHLY` | — | — | `plsql/prc_rpt_mgmt_monthly.sql:51-54,122` |
| `MST_COLLATERAL_TYPE` | 有り | （`00_param.sql`） | `PRC_COLLATERAL_ALLOC` | — | — | `plsql/prc_collateral_alloc.sql:83` |
| `STG_CIF_CUSTOMER` | 有り | SQL*Loader（`load_cif.sh`。制御ファイルは渡されていない） | `PKG_DWH_CUSTOMER.RUN`、`PKG_FILE_RECV_CHECK.COUNT_STG` | — | 【不明】（制御ファイル次第） | `shell/load_cif.sh:61`、`plsql/pkg_dwh_customer.sql:45-48`、`plsql/pkg_file_recv_check.sql:62` |
| `STG_CIF_ADDRESS` | 有り | 同上（`load_cif.sh`） | `PRC_DWH_CUSTOMER_CONTACT`、`COUNT_STG` | — | 【不明】 | `plsql/prc_dwh_customer_contact.sql:34-37`、`plsql/pkg_file_recv_check.sql:64` |
| `STG_CIF_GROUP` | 有り | 同上（`load_cif.sh`） | `PRC_DWH_CREDIT_GROUP`、`COUNT_STG` | — | 【不明】 | `plsql/prc_dwh_credit_group.sql:28-31`、`plsql/pkg_file_recv_check.sql:66` |
| `STG_LN_CONTRACT` | 有り | 同上（`load_loan.sh`） | `PKG_DWH_LOAN_CONTRACT.RUN`、`COUNT_STG` | — | 【不明】 | `plsql/pkg_dwh_loan_contract.sql:43-53,73-75`、`plsql/pkg_file_recv_check.sql:68` |
| `STG_LN_BALANCE` | 有り | 同上（`load_loan.sh`） | `PRC_DWH_LOAN_BALANCE`、`COUNT_STG` | — | 【不明】 | `plsql/prc_dwh_loan_balance.sql:38-42`、`plsql/pkg_file_recv_check.sql:70` |
| `STG_LN_REPAY_SCHED` | 有り | 同上（`load_loan.sh`） | `PRC_DWH_REPAY_SCHEDULE`、`COUNT_STG` | — | 【不明】 | `plsql/prc_dwh_repay_schedule.sql:30-33`、`plsql/pkg_file_recv_check.sql:72` |
| `STG_LN_REPAY_RESULT` | 有り | 同上（`load_loan.sh`） | `PRC_DWH_REPAY_RESULT`、`COUNT_STG` | — | 【不明】 | `plsql/prc_dwh_repay_result.sql:28-31`、`plsql/pkg_file_recv_check.sql:74` |
| `STG_LN_COLLATERAL` | 有り | 同上（`load_loan.sh`） | `PRC_DWH_COLLATERAL`、`COUNT_STG` | — | 【不明】 | `plsql/prc_dwh_collateral.sql:32-35`、`plsql/pkg_file_recv_check.sql:76` |
| `STG_LN_GUARANTEE` | 有り | 同上（`load_loan.sh`） | `PRC_DWH_GUARANTEE`、`COUNT_STG` | — | 【不明】 | `plsql/prc_dwh_guarantee.sql:33-36`、`plsql/pkg_file_recv_check.sql:78` |
| `STG_ACC_BALANCE` | 有り | 同上（`load_acc.sh`、ダイレクト・パス） | `PRC_DWH_DEPOSIT_BALANCE`、`COUNT_STG` | — | 【不明】 | `shell/load_acc.sh:94`、`plsql/prc_dwh_deposit_balance.sql:28-31`、`plsql/pkg_file_recv_check.sql:80` |
| `STG_ACC_TXN` | 有り | 同上（`load_acc.sh`） | `PRC_DWH_DEPOSIT_TXN`、`COUNT_STG` | — | 【不明】 | `plsql/prc_dwh_deposit_txn.sql:35-38`、`plsql/pkg_file_recv_check.sql:82` |
| `STG_SIN_RATING_EXT` | 有り（外部表） | —（ファイルを `load_sin.sh` が置く） | `PRC_STG_SIN_RATING_LOAD` | — | — | `plsql/prc_stg_sin_rating_load.sql:53,76-77` |
| `STG_SIN_RATING` | 有り | `PRC_STG_SIN_RATING_LOAD` | `PKG_OBLIGOR_RATING.BUILD_RATING`・`RUN`、`COUNT_STG` | — | `PRC_STG_SIN_RATING_LOAD`（`TRUNCATE`） | `plsql/prc_stg_sin_rating_load.sql:35,39-58`、`plsql/pkg_obligor_rating.sql:85-86,161-164` |
| `DWH_CUSTOMER` | 有り | `PKG_DWH_CUSTOMER.RUN` | 同、`PRC_LOAN_MONTH_END`、`PRC_MRT_ANALYTICS_MASK`、`PRC_RPT_DELINQ_DAILY_LIST`、`PRC_RPT_COLLECTION_NOTICE`、`V_CUSTOMER_MASKED` | `PKG_DWH_CUSTOMER.RUN`（`UPDATE`・`MERGE`） | `PKG_DWH_CUSTOMER.RUN`（当日登録分） | `plsql/pkg_dwh_customer.sql:52-156` |
| `DWH_CUSTOMER_CONTACT` | 有り | `PRC_DWH_CUSTOMER_CONTACT`（`MERGE`） | `PRC_MRT_ANALYTICS_MASK`、`PRC_RPT_DELINQ_DAILY_LIST`、`PRC_RPT_COLLECTION_NOTICE`、`V_CUSTOMER_MASKED` | `PRC_DWH_CUSTOMER_CONTACT`（`MERGE`） | `PRC_DWH_CUSTOMER_CONTACT` | `plsql/prc_dwh_customer_contact.sql:44-93` |
| `DWH_CREDIT_GROUP` | 有り | `PRC_DWH_CREDIT_GROUP`（`MERGE`） | `PRC_MRT_LARGE_EXPOSURE`、`PRC_RPT_LARGE_EXPOSURE` | `PRC_DWH_CREDIT_GROUP`（`MERGE`） | — | `plsql/prc_dwh_credit_group.sql:35-59` |
| `DWH_LOAN_CONTRACT` | 有り | `PKG_DWH_LOAN_CONTRACT.RUN`（`MERGE`） | `PKG_DELINQ_CALC.CALC_DELINQUENCY`、`PRC_DELINQ_HISTORY`、`PRC_LOAN_MONTH_END`、`PRC_MRT_BRANCH_KPI`、`PRC_MRT_CUSTOMER_EXPOSURE`、`PRC_MRT_DELINQ_SUMMARY_M`、`PRC_MRT_LOAN_PORTFOLIO_M`、`V_LOAN_CURRENT` | 同（`MERGE`） | — | `plsql/pkg_dwh_loan_contract.sql:56-101` |
| `DWH_LOAN_BALANCE_DAILY` | 有り（日のパーティション） | `PRC_DWH_LOAN_BALANCE`（パーティション交換） | `PRC_LOAN_MONTH_END`、`PRC_MRT_CUSTOMER_EXPOSURE`、`PRC_MRT_DELINQ_SUMMARY_D`、`PRC_RPT_DELINQ_DAILY_LIST`、`V_LOAN_CURRENT` | — | `PRC_PURGE_HISTORY`（初期値の場合。5. の #11） | `plsql/prc_dwh_loan_balance.sql:71-72` |
| `DWH_LOAN_BALANCE_WK` | 有り | `PRC_DWH_LOAN_BALANCE` | （交換の相手） | — | `PRC_DWH_LOAN_BALANCE`（`TRUNCATE`） | `plsql/prc_dwh_loan_balance.sql:34,50-65` |
| `DWH_REPAY_SCHEDULE` | 有り | `PRC_DWH_REPAY_SCHEDULE`（`MERGE`） | 同、`PKG_DELINQ_CALC.CALC_DELINQUENCY`・`RUN` | 同（`MERGE` 2 回） | — | `plsql/prc_dwh_repay_schedule.sql:37-92`、`plsql/pkg_delinq_calc.sql:76,138-142` |
| `DWH_REPAY_RESULT` | 有り（月のパーティション） | `PRC_DWH_REPAY_RESULT` | `PRC_DWH_REPAY_SCHEDULE`、`PRC_MRT_COLLECTION_LIST` | — | `PRC_PURGE_HISTORY`（初期値の場合） | `plsql/prc_dwh_repay_result.sql:35-53` |
| `DWH_DELINQUENCY_DAILY` | 有り（日のパーティション） | `PKG_DELINQ_CALC.CALC_DELINQUENCY` | `PRC_DELINQ_HISTORY`、`PRC_LOAN_MONTH_END`、`PRC_MRT_COLLECTION_LIST`、`PRC_MRT_CUSTOMER_EXPOSURE`、`PRC_MRT_DELINQ_SUMMARY_D`、`PRC_RPT_DELINQ_DAILY_LIST`、`V_DELINQ_CURRENT` | — | `PKG_DELINQ_CALC.PREPARE_PARTITION`（当日パーティション）、`PRC_PURGE_HISTORY`（初期値の場合） | `plsql/pkg_delinq_calc.sql:37-38,52-116` |
| `DWH_DELINQ_HISTORY` | 有り | `PRC_DELINQ_HISTORY`（`MERGE`） | `PRC_MRT_DELINQ_SUMMARY_M` | `PRC_DELINQ_HISTORY`（`MERGE`・`UPDATE`） | — | `plsql/prc_delinq_history.sql:41-110` |
| `DWH_COLLATERAL` | 有り | `PRC_DWH_COLLATERAL`（`MERGE`） | `PRC_COLLATERAL_ALLOC` | 同（`MERGE`） | `PRC_DWH_COLLATERAL` | `plsql/prc_dwh_collateral.sql:42-85` |
| `DWH_GUARANTEE` | 有り | `PRC_DWH_GUARANTEE`（`MERGE`） | `PRC_COLLATERAL_ALLOC` | 同（`MERGE`） | `PRC_DWH_GUARANTEE` | `plsql/prc_dwh_guarantee.sql:43-86` |
| `DWH_DEPOSIT_BALANCE` | 有り（日のパーティション） | `PRC_DWH_DEPOSIT_BALANCE` | `PRC_MRT_BRANCH_KPI`、`PRC_MRT_COLLECTION_LIST`、`PRC_MRT_CUSTOMER_EXPOSURE` | — | `PRC_DWH_DEPOSIT_BALANCE`（当日パーティション）、`PRC_PURGE_HISTORY`（初期値の場合） | `plsql/prc_dwh_deposit_balance.sql:35-57` |
| `DWH_DEPOSIT_TXN` | 有り（月のパーティション） | `PRC_DWH_DEPOSIT_TXN` | — | — | `PRC_DWH_DEPOSIT_TXN`（同じキーの行）、`PRC_PURGE_HISTORY`（初期値の場合） | `plsql/prc_dwh_deposit_txn.sql:42-71` |
| `DWH_OBLIGOR_RATING` | 有り（月のパーティション） | `PKG_OBLIGOR_RATING.BUILD_RATING` | 同（前月分）、`PKG_MRT_PROVISION_BASE.BUILD_BASE`、`PKG_RPT_RISK_LOAN`、`PRC_MRT_ANALYTICS_MASK`、`PRC_MRT_OBLIGOR_MIGRATION` | — | `PKG_OBLIGOR_RATING.RUN`（当月パーティション） | `plsql/pkg_obligor_rating.sql:51-136,157-158` |
| `DWH_LOAN_MONTH_END` | 有り（月のパーティション） | `PRC_LOAN_MONTH_END` | `PRC_COLLATERAL_ALLOC`、`PKG_OBLIGOR_RATING`、`PKG_MRT_PROVISION_BASE`、`PKG_RPT_RISK_LOAN`、`PRC_MRT_*` の 6 本（`DELINQ_SUMMARY_M`、`LOAN_PORTFOLIO_M`、`INDUSTRY_EXPOSURE`、`LARGE_EXPOSURE`、`BRANCH_KPI`、`OBLIGOR_MIGRATION`） | — | `PRC_LOAN_MONTH_END`（当月パーティション） | `plsql/prc_loan_month_end.sql:48-116` |
| `DWH_COLLATERAL_ALLOC` | 有り（月のパーティション） | `PRC_COLLATERAL_ALLOC` | `PKG_MRT_PROVISION_BASE.BUILD_BASE`、`PRC_MRT_LARGE_EXPOSURE` | — | `PRC_COLLATERAL_ALLOC`（当月パーティション） | `plsql/prc_collateral_alloc.sql:38-161` |
| `DWH_CUST_KEY_MAP` | 有り | `PRC_MRT_ANALYTICS_MASK`（対応表に無い顧客だけ） | 同 | — | — | `plsql/prc_mrt_analytics_mask.sql:50-64,111` |
| `MRT_DELINQ_SUMMARY_D` | 有り（日のパーティション） | `PRC_MRT_DELINQ_SUMMARY_D` | — | — | 同（当日パーティション）、`PRC_PURGE_HISTORY`（初期値の場合） | `plsql/prc_mrt_delinq_summary_d.sql:32-78` |
| `MRT_DELINQ_SUMMARY_M` | 有り | `PRC_MRT_DELINQ_SUMMARY_M` | `PRC_RPT_MGMT_MONTHLY` | — | `PRC_MRT_DELINQ_SUMMARY_M`（対象月） | `plsql/prc_mrt_delinq_summary_m.sql:35-109` |
| `MRT_LOAN_PORTFOLIO_M` | 有り | `PRC_MRT_LOAN_PORTFOLIO_M` | `PRC_RPT_MGMT_MONTHLY` | — | 同（対象月） | `plsql/prc_mrt_loan_portfolio_m.sql:33-80` |
| `MRT_PROVISION_BASE_M` | 有り（月のパーティション） | `PKG_MRT_PROVISION_BASE.BUILD_BASE` | `PRC_RPT_SELF_ASSESS`、`PRC_RPT_PROVISION` | — | `PKG_MRT_PROVISION_BASE.RUN`（当月パーティション） | `plsql/pkg_mrt_provision_base.sql:46-117,139-140` |
| `MRT_OBLIGOR_MIGRATION_M` | 有り | `PRC_MRT_OBLIGOR_MIGRATION` | — | — | 同（対象月） | `plsql/prc_mrt_obligor_migration.sql:35-100` |
| `MRT_INDUSTRY_EXPOSURE_M` | 有り | `PRC_MRT_INDUSTRY_EXPOSURE` | `PRC_RPT_INDUSTRY_LOAN` | — | 同（対象月） | `plsql/prc_mrt_industry_exposure.sql:34-73` |
| `MRT_LARGE_EXPOSURE_M` | 有り | `PRC_MRT_LARGE_EXPOSURE` | `PRC_RPT_LARGE_EXPOSURE` | — | 同（対象月） | `plsql/prc_mrt_large_exposure.sql:39-98` |
| `MRT_BRANCH_KPI_M` | 有り | `PRC_MRT_BRANCH_KPI` | `PRC_RPT_MGMT_MONTHLY` | — | 同（対象月） | `plsql/prc_mrt_branch_kpi.sql:36-121` |
| `MRT_CUSTOMER_EXPOSURE` | 有り | `PRC_MRT_CUSTOMER_EXPOSURE` | `PRC_MRT_ANALYTICS_MASK` | — | `PRC_MRT_CUSTOMER_EXPOSURE`（`TRUNCATE`） | `plsql/prc_mrt_customer_exposure.sql:32-93` |
| `MRT_COLLECTION_LIST` | 有り | `PRC_MRT_COLLECTION_LIST` | `PRC_RPT_COLLECTION_NOTICE` | — | `PRC_MRT_COLLECTION_LIST`（`TRUNCATE`） | `plsql/prc_mrt_collection_list.sql:45-116` |
| `MRT_CUSTOMER_MSK` | 有り | `PRC_MRT_ANALYTICS_MASK` | — | — | `PRC_MRT_ANALYTICS_MASK`（`TRUNCATE`） | `plsql/prc_mrt_analytics_mask.sql:39,77-122` |
| `RPT_DELINQ_DAILY_LIST` | 有り | `PRC_RPT_DELINQ_DAILY_LIST` | `PKG_FILE_EXPORT.write_delinq_daily` | — | `PRC_RPT_DELINQ_DAILY_LIST`（当日） | `plsql/prc_rpt_delinq_daily_list.sql:43-90`、`plsql/pkg_file_export.sql:124-126` |
| `RPT_COLLECTION_NOTICE` | 有り | `PRC_RPT_COLLECTION_NOTICE` | `PKG_FILE_EXPORT.write_collection` | — | `PRC_RPT_COLLECTION_NOTICE`（当日） | `plsql/prc_rpt_collection_notice.sql:43-80`、`plsql/pkg_file_export.sql:149-151` |
| `RPT_RISK_LOAN_M` | 有り | `PKG_RPT_RISK_LOAN.insert_report` | `PKG_FILE_EXPORT.write_risk_loan`、`PRC_RPT_MGMT_MONTHLY` | — | `PKG_RPT_RISK_LOAN.delete_month` | `plsql/pkg_rpt_risk_loan.sql:47-48,96-146` |
| `RPT_SELF_ASSESS_M` | 有り | `PRC_RPT_SELF_ASSESS` | `PKG_FILE_EXPORT.write_self_assess` | — | `PRC_RPT_SELF_ASSESS`（対象月） | `plsql/prc_rpt_self_assess.sql:50-73` |
| `RPT_LARGE_EXPOSURE_M` | 有り | `PRC_RPT_LARGE_EXPOSURE` | `PKG_FILE_EXPORT.write_large_exposure` | — | `PRC_RPT_LARGE_EXPOSURE`（対象月） | `plsql/prc_rpt_large_exposure.sql:55-87` |
| `RPT_PROVISION_M` | 有り | `PRC_RPT_PROVISION` | `PKG_FILE_EXPORT.write_provision` | — | `PRC_RPT_PROVISION`（対象月） | `plsql/prc_rpt_provision.sql:66-94` |
| `RPT_INDUSTRY_LOAN_M` | 有り | `PRC_RPT_INDUSTRY_LOAN` | `PKG_FILE_EXPORT.write_industry_loan` | — | `PRC_RPT_INDUSTRY_LOAN`（対象月） | `plsql/prc_rpt_industry_loan.sql:47-81` |
| `RPT_MGMT_MONTHLY` | 有り | `PRC_RPT_MGMT_MONTHLY` | 同（前月・前年同月）、`PKG_FILE_EXPORT.write_mgmt_monthly` | — | `PRC_RPT_MGMT_MONTHLY`（対象月） | `plsql/prc_rpt_mgmt_monthly.sql:96-129` |

（66 表。名前を組み立てるテーブルは無い。DB リンクは無い。シノニムは無い。ビュー 3 本の行は 4. を参照）

PL/SQL がファイルを読み書きするディレクトリオブジェクト:

| ディレクトリオブジェクト | サーバー上のフォルダ（定義） | 使うサブプログラムと向き（読む / 書く） | ファイル名の決まり | 同じファイルを扱うシェルと、シェルが見るフォルダ | 同じフォルダか | 根拠 |
|---|---|---|---|---|---|---|
| `DIR_CDWH_RECV` | `/cdwh/recv` | 外部表 `STG_SIN_RATING_EXT`（`PRC_STG_SIN_RATING_LOAD` が読む） | `sin_rating.csv`（固定） | `load_sin.sh` が `${CDWH_RECV}/sin_rating.csv` に写す（`CDWH_RECV=/cdwh/recv`） | 同じ | `ddl/00_directory.sql:8`、`ddl/03_stg.sql:315,325`、`shell/load_sin.sh:33,47`、`shell/batch.env:38` |
| `DIR_CDWH_SEND` | `/cdwh/send` | `PKG_FILE_EXPORT`（書く。`'w'`） | `delinq_daily_list_<処理日>.csv`、`collection_notice_<処理日>.csv`、`risk_loan_<対象月>.csv`、`self_assess_<対象月>.csv`、`large_exposure_<対象月>.csv`、`industry_loan_<対象月>.csv`、`provision_<対象月>.csv`、`mgmt_monthly_<対象月>.csv` | `send_verify.sh`・`send_file.sh` が `${CDWH_SEND}/<ファイル>`（`/cdwh/send`）を見る。送ったら `/cdwh/send/done` へ移す | 同じ | `ddl/00_directory.sql:10`、`plsql/pkg_file_export.sql:319-356`、`shell/send_file.sh:31,77,83`、`shell/batch.env:39` |
| `DIR_CDWH_SHARE` | `/mnt/share/eigyo/cdwh` | `PKG_FILE_EXPORT`（書く） | `延滞先一覧_<処理日>.csv` | 扱うシェルは無い | 比べられない（シェルが扱わない） | `ddl/00_directory.sql:14`、`plsql/pkg_file_export.sql:324` |
| `DIR_CDWH_LOG` | `/cdwh/log` | `PKG_CTL_COMMON.LOG_ERROR`（書く。追記 `'a'`）、外部表の不良・ログ | `cdwh_<処理日>.log`、`sin_rating.bad`、`sin_rating.log` | `purge_log.sh` が `${CDWH_LOG}`（`/cdwh/log`）の 90 日超を消す。シェルのログ `shell_<日付>.log` もここ | 同じ | `ddl/00_directory.sql:12`、`plsql/pkg_ctl_common.sql:59,234-247`、`ddl/03_stg.sql:319-320`、`shell/purge_log.sh:22-25` |

フォルダへの権限（`ddl/00_directory.sql:15-18`）: `DIR_CDWH_RECV` は `CDWH` に `READ`、ほかの 3 つは `READ, WRITE`。

シェルが扱うファイル（PL/SQL は扱わない）: 受信ファイル 11 本（`/cdwh/recv/{cif,loan,acc}/<名前>.dat`）と受信完了フラグ 12 本（`*.end`）、自己査定結果 `/cdwh/recv/sin/sin_rating.csv`、制御ファイルの写し `/cdwh/work/<処理日>/<名前>.ctl`、SQL*Loader のログと不良（`/cdwh/log/<名前>_<処理日>.log`・`.bad`）、退避 `/cdwh/archive/<処理日>/<名前>.dat.gz`、`run_plsql.sh` のログ `/cdwh/log/<プログラムID>_<日時>.log`（`shell/load_cif.sh:41-63`、`shell/archive_recv.sh:30-51`、`shell/run_plsql.sh:59`）。受信ファイルの置き場所は HULFT の集信管理情報の `FILENAME=` と同じ（`data/hulft/hulft_rcv.prm:6` ほか 12 件）。

## 7. 最終的な出力と中間のデータ

最終的な出力 9、【不明】 22、入口への書き戻し 2。

分け方の補足（`stage-inventory.md` の 6 の表で決まらない所を、こう決めた）: 中でも読まれるテーブルのうち、ロールや `PUBLIC` への `SELECT` の付与（`ddl/08_grant.sql`）、照会用ビューからの参照、見出しのコメントの「〜に送る」のいずれかがあるものは「外からも読まれそう」として【不明】にし、無いものは中間にした。`ROLE_CDWH_ANALYST` への `GRANT SELECT ANY TABLE`（`ddl/08_grant.sql:28`）は全表に当たるので、この判断には使っていない。

| 名前 | 種類 | 区分 | 作るサブプログラム | 読む側 | レイアウトの資料 | 根拠 |
|---|---|---|---|---|---|---|
| `delinq_daily_list_<処理日>.csv`（延滞先日報ファイル【推測】） | ファイル（HULFT `CDWHS01` で営業店システムへ。送信後 `/cdwh/send/done`） | 最終的な出力 | `PKG_FILE_EXPORT.write_delinq_daily` | 営業店システム（`brn-app01`） | 無し（見出し行がソースにある） | `plsql/pkg_file_export.sql:116-136,319-321`、`shell/send_file.sh:38`、`data/hulft/hulft_snd.prm:7-16` |
| `延滞先一覧_<処理日>.csv`（延滞先一覧【推測】） | ファイル（共有フォルダ `/mnt/share/eigyo/cdwh`） | 最終的な出力 | `PKG_FILE_EXPORT.write_delinq_daily`（上と同じ内容） | 営業推進部（コメント。`plsql/pkg_file_export.sql:23,323`） | 無し | `plsql/pkg_file_export.sql:324` |
| `collection_notice_<処理日>.csv`（督促リストファイル【推測】） | ファイル（`CDWHS02`、営業店システム） | 最終的な出力 | `PKG_FILE_EXPORT.write_collection` | 営業店システム（`brn-app02`） | 無し | `plsql/pkg_file_export.sql:141-161,326-328`、`data/hulft/hulft_snd.prm:18-26` |
| `risk_loan_<対象月>.csv`（リスク管理債権ファイル【推測】） | ファイル（`CDWHS03`、当局報告システム） | 最終的な出力 | `PKG_FILE_EXPORT.write_risk_loan` | 当局報告システム | 無し | `plsql/pkg_file_export.sql:166-183,332-334` |
| `self_assess_<対象月>.csv`（自己査定集計ファイル【推測】） | ファイル（`CDWHS04`、当局報告システム） | 最終的な出力 | `PKG_FILE_EXPORT.write_self_assess` | 当局報告システム | 無し | `plsql/pkg_file_export.sql:188-205,336-338` |
| `large_exposure_<対象月>.csv`（大口信用供与等ファイル【推測】） | ファイル（`CDWHS05`、当局報告システム） | 最終的な出力 | `PKG_FILE_EXPORT.write_large_exposure` | 当局報告システム | 無し | `plsql/pkg_file_export.sql:210-227,340-342` |
| `industry_loan_<対象月>.csv`（業種別貸出金ファイル【推測】） | ファイル（`CDWHS06`、当局報告システム） | 最終的な出力 | `PKG_FILE_EXPORT.write_industry_loan` | 当局報告システム | 無し | `plsql/pkg_file_export.sql:232-248,344-346` |
| `provision_<対象月>.csv`（引当金算定基礎ファイル【推測】） | ファイル（`CDWHS07`、リスク管理システム） | 最終的な出力 | `PKG_FILE_EXPORT.write_provision` | リスク管理システム | 無し | `plsql/pkg_file_export.sql:253-270,348-350` |
| `mgmt_monthly_<対象月>.csv`（経営会議月報ファイル【推測】） | ファイル（`CDWHS08`、経営管理システム） | 最終的な出力 | `PKG_FILE_EXPORT.write_mgmt_monthly` | 経営管理システム | 無し | `plsql/pkg_file_export.sql:275-292,354-356` |
| `DWH_CUSTOMER`（顧客（履歴）） | テーブル | 【不明】（照会用ビューから読まれる） | `PKG_DWH_CUSTOMER.RUN` | 中の 5 本、`V_CUSTOMER_MASKED`（照会ロール） | — | `ddl/07_view.sql:21`、`ddl/08_grant.sql:7` |
| `DWH_CUSTOMER_CONTACT`（顧客連絡先） | テーブル | 【不明】（`PUBLIC` に付与） | `PRC_DWH_CUSTOMER_CONTACT` | 中の 3 本、`V_CUSTOMER_MASKED`、`PUBLIC` | — | `ddl/08_grant.sql:16` |
| `DWH_LOAN_CONTRACT`（貸出契約） | テーブル | 【不明】（照会用ビュー） | `PKG_DWH_LOAN_CONTRACT.RUN` | 中の 7 本、`V_LOAN_CURRENT` | — | `ddl/07_view.sql:44` |
| `DWH_LOAN_BALANCE_DAILY`（貸出残高日次） | テーブル | 【不明】（照会用ビュー） | `PRC_DWH_LOAN_BALANCE` | 中の 4 本、`V_LOAN_CURRENT` | — | `ddl/07_view.sql:51` |
| `DWH_DELINQUENCY_DAILY`（延滞状況日次） | テーブル | 【不明】（照会用ビュー） | `PKG_DELINQ_CALC` | 中の 6 本、`V_DELINQ_CURRENT` | — | `ddl/07_view.sql:72` |
| `DWH_DEPOSIT_TXN`（入出金明細） | テーブル | 【不明】（書くだけ） | `PRC_DWH_DEPOSIT_TXN` | 入力の中に無し | — | 6. の表 |
| `MRT_DELINQ_SUMMARY_D`（延滞集計日次） | テーブル | 【不明】（書くだけ。分析ロールに付与） | `PRC_MRT_DELINQ_SUMMARY_D` | 入力の中に無し | — | `ddl/08_grant.sql:18` |
| `MRT_DELINQ_SUMMARY_M`（延滞集計月次） | テーブル | 【不明】（分析ロール） | `PRC_MRT_DELINQ_SUMMARY_M` | `PRC_RPT_MGMT_MONTHLY` | — | `ddl/08_grant.sql:19` |
| `MRT_LOAN_PORTFOLIO_M`（貸出ポートフォリオ月次） | テーブル | 【不明】（分析ロール） | `PRC_MRT_LOAN_PORTFOLIO_M` | `PRC_RPT_MGMT_MONTHLY` | — | `ddl/08_grant.sql:20` |
| `MRT_OBLIGOR_MIGRATION_M`（債務者区分遷移） | テーブル | 【不明】（書くだけ。分析ロール） | `PRC_MRT_OBLIGOR_MIGRATION` | 入力の中に無し | — | `ddl/08_grant.sql:21` |
| `MRT_INDUSTRY_EXPOSURE_M`（業種別与信月次） | テーブル | 【不明】（分析ロール） | `PRC_MRT_INDUSTRY_EXPOSURE` | `PRC_RPT_INDUSTRY_LOAN` | — | `ddl/08_grant.sql:22` |
| `MRT_LARGE_EXPOSURE_M`（大口与信月次） | テーブル | 【不明】（分析ロール） | `PRC_MRT_LARGE_EXPOSURE` | `PRC_RPT_LARGE_EXPOSURE` | — | `ddl/08_grant.sql:23` |
| `MRT_BRANCH_KPI_M`（店別KPI月次） | テーブル | 【不明】（分析ロール） | `PRC_MRT_BRANCH_KPI` | `PRC_RPT_MGMT_MONTHLY` | — | `ddl/08_grant.sql:24` |
| `MRT_CUSTOMER_MSK`（分析用顧客（マスク済み）） | テーブル | 【不明】（書くだけ。分析ロール） | `PRC_MRT_ANALYTICS_MASK` | 入力の中に無し | — | `ddl/08_grant.sql:25` |
| `RPT_DELINQ_DAILY_LIST`（延滞先日報） | テーブル | 【不明】（帳票ロール） | `PRC_RPT_DELINQ_DAILY_LIST` | `PKG_FILE_EXPORT` | — | `ddl/08_grant.sql:30` |
| `RPT_COLLECTION_NOTICE`（督促リスト） | テーブル | 【不明】（帳票ロール。コメント「営業店システムに送る」） | `PRC_RPT_COLLECTION_NOTICE` | `PKG_FILE_EXPORT` | — | `ddl/08_grant.sql:31`、`ddl/06_rpt.sql:67` |
| `RPT_RISK_LOAN_M`（リスク管理債権（当局向け）） | テーブル | 【不明】（帳票ロール） | `PKG_RPT_RISK_LOAN` | `PKG_FILE_EXPORT`、`PRC_RPT_MGMT_MONTHLY` | — | `ddl/08_grant.sql:32` |
| `RPT_SELF_ASSESS_M`（自己査定集計（当局向け）） | テーブル | 【不明】（帳票ロール） | `PRC_RPT_SELF_ASSESS` | `PKG_FILE_EXPORT` | — | `ddl/08_grant.sql:33` |
| `RPT_LARGE_EXPOSURE_M`（大口信用供与等（当局向け）） | テーブル | 【不明】（帳票ロール） | `PRC_RPT_LARGE_EXPOSURE` | `PKG_FILE_EXPORT` | — | `ddl/08_grant.sql:34` |
| `RPT_PROVISION_M`（引当金算定基礎） | テーブル | 【不明】（帳票ロール） | `PRC_RPT_PROVISION` | `PKG_FILE_EXPORT` | — | `ddl/08_grant.sql:35` |
| `RPT_INDUSTRY_LOAN_M`（業種別貸出金（当局向け）） | テーブル | 【不明】（帳票ロール） | `PRC_RPT_INDUSTRY_LOAN` | `PKG_FILE_EXPORT` | — | `ddl/08_grant.sql:36` |
| `RPT_MGMT_MONTHLY`（経営会議月報） | テーブル | 【不明】（帳票ロール） | `PRC_RPT_MGMT_MONTHLY` | 同、`PKG_FILE_EXPORT` | — | `ddl/08_grant.sql:37` |
| 受信ファイル 11 本（`/cdwh/recv/{cif,loan,acc}/*.dat`） | ファイル | 入口への書き戻し（圧縮して `/cdwh/archive/<処理日>/` に移し、元を消す） | `archive_recv.sh` | — | — | `shell/archive_recv.sh:37-46` |
| 受信完了フラグ 12 本（`*.end`） | ファイル | 入口への書き戻し（削除） | `archive_recv.sh`（cif・loan・acc）、`load_sin.sh`（sin） | `recv_wait.sh` | — | `shell/archive_recv.sh:48-51`、`shell/load_sin.sh:80` |
| `STG_` の 13 表（外部表を除く 12 表） | テーブル | 中間 | SQL*Loader（11 表）、`PRC_STG_SIN_RATING_LOAD`（`STG_SIN_RATING`） | 6. の表 | — | 6. の表 |
| `DWH_CREDIT_GROUP`、`DWH_REPAY_SCHEDULE`、`DWH_REPAY_RESULT`、`DWH_DELINQ_HISTORY`、`DWH_COLLATERAL`、`DWH_GUARANTEE`、`DWH_DEPOSIT_BALANCE`、`DWH_OBLIGOR_RATING`、`DWH_LOAN_MONTH_END`、`DWH_COLLATERAL_ALLOC`、`DWH_LOAN_BALANCE_WK`、`DWH_CUST_KEY_MAP` | テーブル | 中間 | 6. の表 | 6. の表 | — | 6. の表 |
| `MRT_PROVISION_BASE_M`、`MRT_CUSTOMER_EXPOSURE`、`MRT_COLLECTION_LIST` | テーブル | 中間 | 6. の表 | 6. の表 | — | 6. の表 |
| `CTL_PROC_DATE`（処理日付管理） | テーブル | 中間（処理の制御に使う値） | `PRC_SET_PROC_DATE` | 全プログラム・全シェル | — | 6. の表 |
| `/cdwh/recv/sin_rating.csv`、`/cdwh/work/<処理日>/*.ctl` | ファイル | 中間 | `load_sin.sh`（`cp -p`）、load_* 3 本（`sed`） | 外部表、`sqlldr` | — | `shell/load_sin.sh:47`、`shell/load_cif.sh:60` |

（`STG_` は 12 表、`DWH_` 中間 12 表、`MRT_` 中間 3、`CTL_PROC_DATE`。`STG_SIN_RATING_EXT` は入口）

運用向けの出力（ログ、エラーの記録、実行の記録）:

| 名前 | 種類 | 書く処理（渡されていない部品なら、その名前） | 根拠 |
|---|---|---|---|
| `CTL_JOB_RUN`（実行管理） | テーブル | `PKG_CTL_COMMON.START_RUN`・`END_RUN`・`FAIL_RUN` | `plsql/pkg_ctl_common.sql:126-180` |
| `CTL_ERROR_LOG`（エラーログ） | テーブル | `PKG_CTL_COMMON.LOG_ERROR`、`PRC_DWH_DEPOSIT_TXN` | `plsql/pkg_ctl_common.sql:219-225`、`plsql/prc_dwh_deposit_txn.sql:76-91` |
| `CTL_FILE_RECV`（受信ファイル管理） | テーブル（照合にも使う） | load_* 4 本、`PKG_FILE_RECV_CHECK.RUN` | 6. の表 |
| `CTL_FILE_SEND`（送信ファイル管理） | テーブル（送信の対象を決めるのにも使う） | `PKG_FILE_EXPORT.register_file`、`send_file.sh` | 6. の表 |
| `/cdwh/log/cdwh_<処理日>.log` | ファイル | `PKG_CTL_COMMON.LOG_ERROR`（`UTL_FILE`） | `plsql/pkg_ctl_common.sql:234-247` |
| `/cdwh/log/shell_<日付>.log` と標準出力 | ファイル | `batch.env` の `log_msg`（全シェル） | `shell/batch.env:68-75` |
| `/cdwh/log/<プログラムID>_<日時>.log` | ファイル（`sqlplus` の出力。`SET SERVEROUTPUT ON` なので `DBMS_OUTPUT` も入る） | `run_plsql.sh` | `shell/run_plsql.sh:59,63,66` |
| `/cdwh/log/<名前>_<処理日>.log`・`.bad` | ファイル | `sqlldr`（load_* 3 本） | `shell/load_cif.sh:62` |
| `/cdwh/log/sin_rating.log`・`sin_rating.bad` | ファイル | 外部表 `STG_SIN_RATING_EXT` | `ddl/03_stg.sql:319-320` |
| 運用監視への通知・syslog | 外部（`opsmsg`、`logger`。渡されていない） | `notify.sh` | `shell/notify.sh:43-46` |

入口（サブシステムが受け取るテーブルやファイル）:

| 名前 | 種類 | 誰が用意するか | 読むサブプログラム | レイアウトの資料 | 根拠 |
|---|---|---|---|---|---|
| `cif_customer.dat`、`cif_address.dat`、`cif_group.dat` | ファイル（`/cdwh/recv/cif/`、HULFT `CDWHR01`〜`03`、置き換え） | 顧客管理（`cif-bat01`） | `load_cif.sh` → `STG_CIF_*` | 無し（制御ファイルも渡されていない） | `shell/load_cif.sh:25`、`data/hulft/hulft_rcv.prm:5-51` |
| `ln_contract.dat`、`ln_balance.dat`、`ln_repay_sched.dat`、`ln_repay_result.dat`、`ln_collateral.dat`、`ln_guarantee.dat` | ファイル（`/cdwh/recv/loan/`、`CDWHR04`〜`09`。`ln_repay_result` だけ `TRANSMODE=MOD`） | 融資システム（`loan-bat01`） | `load_loan.sh` → `STG_LN_*` | 無し | `shell/load_loan.sh:26-27`、`data/hulft/hulft_rcv.prm:53-147` |
| `acc_balance.dat`、`acc_txn.dat` | ファイル（`/cdwh/recv/acc/`、`CDWHR10`・`11`） | 勘定系（`core-gw01`） | `load_acc.sh` → `STG_ACC_*` | 無し | `shell/load_acc.sh:27`、`data/hulft/hulft_rcv.prm:149-179` |
| `sin_rating.csv` | ファイル（`/cdwh/recv/sin/`、`CDWHR12`。シフト JIS、見出しつき CSV） | 審査システム（`sin-app01`） | `load_sin.sh` → 外部表 → `PRC_STG_SIN_RATING_LOAD` | 無し（外部表の定義に列がある） | `shell/load_sin.sh:31`、`ddl/03_stg.sql:303-327` |
| 受信完了フラグ `*.end` 12 本 | ファイル | HULFT の集信後ジョブ（`touch`） | `recv_wait.sh` | — | `data/hulft/hulft_job.prm:5-87` |
| `MST_PRODUCT`、`MST_INDUSTRY`、`MST_DELINQ_CLASS`、`MST_OBLIGOR_CLASS`、`MST_PROVISION_RATE`、`MST_CALENDAR`、`MST_CODE`、`MST_REPORT_ITEM`、`MST_COLLATERAL_TYPE`、`MST_BRANCH` | テーブル | 主管部署が画面で保守（引き継ぎ資料。`docs/README.md:35`）。初期値は `00_param.sql` | 6. の表 | — | 6. の表 |
| `CTL_PARAM`（パラメータ） | テーブル | 初期値は `00_param.sql`。運用ロールに `INSERT`・`UPDATE` あり（`ddl/08_grant.sql:44`） | `GET_PARAM`、`PRC_PURGE_HISTORY` | — | 6. の表 |

### 論理名の一覧

論理名を、ここで 1 回だけ決める。後のステップの設計書は、すべてこの表のとおりに、物理名と論理名を並べて書く。この文書のほかの節でも、同じ形で書く。

ジョブとプログラムの論理名（ジョブネット、ジョブ、シェル、パッケージ、サブプログラム）。ジョブネットとジョブは JP1 の定義の `cm=`、シェルは見出しの「概要」の最初の文、パッケージ・プロシージャ・サブプログラムはソースのコメントから取った。コメントに名前が無い非公開のサブプログラムは【不明】とし、役割を括弧に添えた:

| 物理名 | 種類 | 論理名 | 出どころ（定義 / コメント / 【推測】 / 【不明】） | 根拠 |
|---|---|---|---|---|
| `CDWH_DAILY` | ジョブネット | 日次バッチ 融資・延滞管理 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:4` |
| `JN_D01_START` | ジョブネット | 日次開始 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:60` |
| `D01_010` | ジョブ | 処理日更新 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:65` |
| `JN_D02_RECV_CIF` | ジョブネット | 顧客ファイル受信・取込 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:78` |
| `D02_010` | ジョブ | 受信待ち | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:93` |
| `D02_020` | ジョブ | 取込 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:106` |
| `D02_030` | ジョブ | 件数照合 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:118` |
| `JN_D03_RECV_LOAN` | ジョブネット | 融資ファイル受信・取込 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:132` |
| `D03_010` | ジョブ | 受信待ち | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:147` |
| `D03_020` | ジョブ | 取込 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:160` |
| `D03_030` | ジョブ | 件数照合 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:172` |
| `JN_D04_RECV_ACC` | ジョブネット | 勘定系ファイル受信・取込 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:186` |
| `D04_010` | ジョブ | 受信待ち | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:201` |
| `D04_020` | ジョブ | 取込 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:214` |
| `D04_030` | ジョブ | 件数照合 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:226` |
| `JN_D05_DWH_CUST` | ジョブネット | 顧客統合 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:240` |
| `D05_010` | ジョブ | 顧客履歴 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:249` |
| `D05_020` | ジョブ | 顧客連絡先 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:262` |
| `D05_030` | ジョブ | 与信グループ | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:275` |
| `JN_D06_DWH_LOAN` | ジョブネット | 融資統合 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:289` |
| `D06_010` | ジョブ | 貸出契約 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:304` |
| `D06_020` | ジョブ | 貸出残高 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:317` |
| `D06_030` | ジョブ | 返済実績 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:330` |
| `D06_040` | ジョブ | 返済予定・未収 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:343` |
| `D06_050` | ジョブ | 担保 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:356` |
| `D06_060` | ジョブ | 保証 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:369` |
| `JN_D07_DWH_ACC` | ジョブネット | 預金統合 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:383` |
| `D07_010` | ジョブ | 預金残高 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:389` |
| `D07_020` | ジョブ | 入出金明細 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:402` |
| `JN_D08_DELINQ` | ジョブネット | 延滞計算 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:416` |
| `D08_010` | ジョブ | 延滞日数・区分 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:423` |
| `D08_020` | ジョブ | 延滞履歴 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:436` |
| `JN_D09_MRT_DAILY` | ジョブネット | 日次集計 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:450` |
| `D09_010` | ジョブ | 延滞集計 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:459` |
| `D09_020` | ジョブ | 顧客別与信 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:472` |
| `D09_030` | ジョブ | 督促対象 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:485` |
| `D09_040` | ジョブ | 分析用顧客 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:498` |
| `JN_D10_RPT_DAILY` | ジョブネット | 日次帳票・送信 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:512` |
| `D10_010` | ジョブ | 延滞先日報 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:525` |
| `D10_020` | ジョブ | 督促リスト | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:538` |
| `D10_030` | ジョブ | 書き出し | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:551` |
| `D10_040` | ジョブ | 件数確認 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:564` |
| `D10_050` | ジョブ | 送信 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:577` |
| `JN_D11_END` | ジョブネット | 日次終了 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:591` |
| `D11_010` | ジョブ | 月末判定 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:606` |
| `D11_020` | ジョブ | 統計情報 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:618` |
| `D11_030` | ジョブ | 受信ファイル退避 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:630` |
| `D11_040` | ジョブ | ログ削除 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:642` |
| `D11_050` | ジョブ | 日次終了確認 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:654` |
| `R_JN_D01_START` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:667` |
| `R_JN_D02_RECV_CIF` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:675` |
| `R_JN_D03_RECV_LOAN` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:683` |
| `R_JN_D04_RECV_ACC` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:691` |
| `R_JN_D05_DWH_CUST` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:699` |
| `R_JN_D06_DWH_LOAN` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:707` |
| `R_JN_D07_DWH_ACC` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:715` |
| `R_JN_D08_DELINQ` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:723` |
| `R_JN_D09_MRT_DAILY` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:731` |
| `R_JN_D10_RPT_DAILY` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:739` |
| `R_JN_D11_END` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_DAILY.txt:747` |
| `CDWH_MONTH_END` | ジョブネット | 月次 月末処理（月末判定から起動） | 定義（`cm=`） | `jobnet/CDWH_MONTH_END.txt:4` |
| `JN_M01_MONTH_START` | ジョブネット | 月次開始（月末残高・保全） | 定義（`cm=`） | `jobnet/CDWH_MONTH_END.txt:18` |
| `M01_010` | ジョブ | 貸出月末残高 | 定義（`cm=`） | `jobnet/CDWH_MONTH_END.txt:26` |
| `M01_020` | ジョブ | 保全配分 | 定義（`cm=`） | `jobnet/CDWH_MONTH_END.txt:39` |
| `JN_M03_MRT_MONTHLY` | ジョブネット | 月次集計 | 定義（`cm=`） | `jobnet/CDWH_MONTH_END.txt:53` |
| `M03_010` | ジョブ | 延滞集計 | 定義（`cm=`） | `jobnet/CDWH_MONTH_END.txt:62` |
| `M03_020` | ジョブ | ポートフォリオ | 定義（`cm=`） | `jobnet/CDWH_MONTH_END.txt:75` |
| `M03_030` | ジョブ | 業種別与信 | 定義（`cm=`） | `jobnet/CDWH_MONTH_END.txt:88` |
| `M03_040` | ジョブ | 大口与信 | 定義（`cm=`） | `jobnet/CDWH_MONTH_END.txt:101` |
| `M03_050` | ジョブ | 店別KPI | 定義（`cm=`） | `jobnet/CDWH_MONTH_END.txt:114` |
| `R_JN_M01_MONTH_START` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_MONTH_END.txt:128` |
| `R_JN_M03_MRT_MONTHLY` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_MONTH_END.txt:136` |
| `CDWH_MONTH_RPT` | ジョブネット | 月次 当局向け報告・経営月報 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:4` |
| `JN_M02_RATING` | ジョブネット | 債務者区分・引当基礎 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:23` |
| `M02_010` | ジョブ | 受信待ち | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:38` |
| `M02_020` | ジョブ | 自己査定取込 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:51` |
| `M02_030` | ジョブ | 件数照合 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:63` |
| `M02_040` | ジョブ | 債務者区分 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:76` |
| `M02_050` | ジョブ | 引当基礎 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:89` |
| `M02_060` | ジョブ | 区分遷移 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:102` |
| `JN_M04_RPT_REG` | ジョブネット | 当局向け報告作成・送信 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:116` |
| `M04_010` | ジョブ | リスク管理債権 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:140` |
| `M04_020` | ジョブ | 自己査定集計 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:153` |
| `M04_030` | ジョブ | 大口信用供与等 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:166` |
| `M04_040` | ジョブ | 業種別貸出金 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:179` |
| `M04_050` | ジョブ | 引当金算定基礎 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:192` |
| `M04_060` | ジョブ | 書き出し | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:205` |
| `M04_070` | ジョブ | 件数確認 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:218` |
| `M04_080` | ジョブ | 送信 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:231` |
| `JN_M05_RPT_MGMT` | ジョブネット | 経営月報作成・送信 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:245` |
| `M05_010` | ジョブ | 経営会議月報 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:254` |
| `M05_020` | ジョブ | 書き出し | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:267` |
| `M05_030` | ジョブ | 送信 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:280` |
| `R_JN_M02_RATING` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:294` |
| `R_JN_M04_RPT_REG` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:302` |
| `R_JN_M05_RPT_MGMT` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_MONTH_RPT.txt:310` |
| `CDWH_MONTH_PURGE` | ジョブネット | 月次 保存期間切れ削除 | 定義（`cm=`） | `jobnet/CDWH_MONTH_PURGE.txt:4` |
| `JN_M06_PURGE` | ジョブネット | 保存期間切れ削除 | 定義（`cm=`） | `jobnet/CDWH_MONTH_PURGE.txt:16` |
| `M06_010` | ジョブ | パーティション削除 | 定義（`cm=`） | `jobnet/CDWH_MONTH_PURGE.txt:23` |
| `M06_020` | ジョブ | 統計情報 | 定義（`cm=`） | `jobnet/CDWH_MONTH_PURGE.txt:36` |
| `R_JN_M06_PURGE` | ジョブ（ty=rj） | 異常通知 | 定義（`cm=`） | `jobnet/CDWH_MONTH_PURGE.txt:49` |
| `archive_recv.sh` | シェル | 受信ファイル退避 | コメント（見出しの「概要」） | `shell/archive_recv.sh:4` |
| `batch.env` | シェル（共通の環境） | 夜間バッチのシェル共通の環境 | コメント（見出しの「概要」） | `shell/batch.env:3` |
| `day_end.sh` | シェル | 日次終了 | コメント（見出しの「概要」） | `shell/day_end.sh:4` |
| `day_start.sh` | シェル | 日次開始 | コメント（見出しの「概要」） | `shell/day_start.sh:4` |
| `gather_stats.sh` | シェル | 統計情報取得 | コメント（見出しの「概要」） | `shell/gather_stats.sh:4` |
| `load_acc.sh` | シェル | 勘定系ファイル取込 | コメント（見出しの「概要」） | `shell/load_acc.sh:4` |
| `load_cif.sh` | シェル | 顧客ファイル取込 | コメント（見出しの「概要」） | `shell/load_cif.sh:4` |
| `load_loan.sh` | シェル | 融資ファイル取込 | コメント（見出しの「概要」） | `shell/load_loan.sh:4` |
| `load_sin.sh` | シェル | 自己査定ファイル取込 | コメント（見出しの「概要」） | `shell/load_sin.sh:4` |
| `month_check.sh` | シェル | 月末判定 | コメント（見出しの「概要」） | `shell/month_check.sh:4` |
| `notify.sh` | シェル | 異常通知 | コメント（見出しの「概要」） | `shell/notify.sh:4` |
| `purge_log.sh` | シェル | ログ削除 | コメント（見出しの「概要」） | `shell/purge_log.sh:4` |
| `recv_wait.sh` | シェル | 受信待ち | コメント（見出しの「概要」） | `shell/recv_wait.sh:4` |
| `run_plsql.sh` | シェル | ジョブから PL/SQL のプログラムを呼ぶ共通のシェル | コメント（見出しの「概要」） | `shell/run_plsql.sh:4` |
| `send_file.sh` | シェル | ファイル送信 | コメント（見出しの「概要」） | `shell/send_file.sh:4` |
| `send_verify.sh` | シェル | 送信ファイル確認 | コメント（見出しの「概要」） | `shell/send_verify.sh:4` |
| `PKG_CTL_COMMON` | パッケージ | 実行管理共通 | コメント | `plsql/pkg_ctl_common.sql:4` |
| `PKG_CTL_COMMON.GET_PROC_DATE` | サブプログラム | 処理日 | コメント | `plsql/pkg_ctl_common.sql:66` |
| `PKG_CTL_COMMON.GET_PROC_MONTH` | サブプログラム | 月次の対象月 | コメント | `plsql/pkg_ctl_common.sql:82` |
| `PKG_CTL_COMMON.GET_PARAM` | サブプログラム | パラメータ | コメント | `plsql/pkg_ctl_common.sql:98` |
| `PKG_CTL_COMMON.START_RUN` | サブプログラム | 実行開始 | コメント | `plsql/pkg_ctl_common.sql:115` |
| `PKG_CTL_COMMON.END_RUN` | サブプログラム | 正常終了 | コメント | `plsql/pkg_ctl_common.sql:145` |
| `PKG_CTL_COMMON.FAIL_RUN` | サブプログラム | 異常終了（エラーログにも残す） | コメント | `plsql/pkg_ctl_common.sql:168` |
| `PKG_CTL_COMMON.LOG_ERROR` | サブプログラム | エラーログ（表とログファイルの両方に書く） | コメント | `plsql/pkg_ctl_common.sql:197` |
| `PKG_DELINQ_CALC` | パッケージ | 延滞日数・延滞区分計算 | コメント | `plsql/pkg_delinq_calc.sql:6` |
| `PKG_DELINQ_CALC.PREPARE_PARTITION` | サブプログラム | 当日パーティションの準備 | コメント | `plsql/pkg_delinq_calc.sql:34` |
| `PKG_DELINQ_CALC.CALC_DELINQUENCY` | サブプログラム | 延滞状況の作成 | コメント | `plsql/pkg_delinq_calc.sql:45` |
| `PKG_DELINQ_CALC.RUN` | サブプログラム | 入口 | コメント | `plsql/pkg_delinq_calc.sql:124` |
| `PKG_DWH_CUSTOMER` | パッケージ | 顧客統合（履歴） | コメント | `plsql/pkg_dwh_customer.sql:4` |
| `PKG_DWH_CUSTOMER.RUN` | サブプログラム | 入口 | コメント | `plsql/pkg_dwh_customer.sql:33` |
| `PKG_DWH_LOAN_CONTRACT` | パッケージ | 貸出契約統合 | コメント | `plsql/pkg_dwh_loan_contract.sql:4` |
| `PKG_DWH_LOAN_CONTRACT.RUN` | サブプログラム | 入口 | コメント | `plsql/pkg_dwh_loan_contract.sql:31` |
| `PKG_FILE_EXPORT` | パッケージ | ファイル書き出し | コメント | `plsql/pkg_file_export.sql:4` |
| `PKG_FILE_EXPORT.q` | サブプログラム | 【不明】（役割: 文字列を二重引用符で囲む） | 【不明】 | `plsql/pkg_file_export.sql:47` |
| `PKG_FILE_EXPORT.n` | サブプログラム | 【不明】（役割: 数値を文字にする） | 【不明】 | `plsql/pkg_file_export.sql:54` |
| `PKG_FILE_EXPORT.d` | サブプログラム | 【不明】（役割: 日付を `YYYY-MM-DD` にする） | 【不明】 | `plsql/pkg_file_export.sql:64` |
| `PKG_FILE_EXPORT.open_csv` | サブプログラム | 【不明】（役割: ファイルを `'w'` で開き見出し行を書く） | 【不明】 | `plsql/pkg_file_export.sql:73` |
| `PKG_FILE_EXPORT.register_file` | サブプログラム | 【不明】（役割: `CTL_FILE_SEND` に `MERGE`） | 【不明】 | `plsql/pkg_file_export.sql:89` |
| `PKG_FILE_EXPORT.write_delinq_daily` | サブプログラム | 【不明】（役割: 延滞先日報の CSV） | 【不明】 | `plsql/pkg_file_export.sql:116` |
| `PKG_FILE_EXPORT.write_collection` | サブプログラム | 【不明】（役割: 督促リストの CSV） | 【不明】 | `plsql/pkg_file_export.sql:141` |
| `PKG_FILE_EXPORT.write_risk_loan` | サブプログラム | 【不明】（役割: リスク管理債権の CSV） | 【不明】 | `plsql/pkg_file_export.sql:166` |
| `PKG_FILE_EXPORT.write_self_assess` | サブプログラム | 【不明】（役割: 自己査定集計の CSV） | 【不明】 | `plsql/pkg_file_export.sql:188` |
| `PKG_FILE_EXPORT.write_large_exposure` | サブプログラム | 【不明】（役割: 大口信用供与等の CSV） | 【不明】 | `plsql/pkg_file_export.sql:210` |
| `PKG_FILE_EXPORT.write_industry_loan` | サブプログラム | 【不明】（役割: 業種別貸出金の CSV） | 【不明】 | `plsql/pkg_file_export.sql:232` |
| `PKG_FILE_EXPORT.write_provision` | サブプログラム | 【不明】（役割: 引当金算定基礎の CSV） | 【不明】 | `plsql/pkg_file_export.sql:253` |
| `PKG_FILE_EXPORT.write_mgmt_monthly` | サブプログラム | 【不明】（役割: 経営会議月報の CSV） | 【不明】 | `plsql/pkg_file_export.sql:275` |
| `PKG_FILE_EXPORT.RUN` | サブプログラム | 入口 | コメント | `plsql/pkg_file_export.sql:297` |
| `PKG_FILE_RECV_CHECK` | パッケージ | 受信ファイル件数照合 | コメント | `plsql/pkg_file_recv_check.sql:4` |
| `PKG_FILE_RECV_CHECK.FILE_LIST` | サブプログラム | 群に属するファイル ID | コメント | `plsql/pkg_file_recv_check.sql:36` |
| `PKG_FILE_RECV_CHECK.COUNT_STG` | サブプログラム | ファイル ID に対応する STG 表の当日件数 | コメント | `plsql/pkg_file_recv_check.sql:53` |
| `PKG_FILE_RECV_CHECK.RUN` | サブプログラム | 入口 | コメント | `plsql/pkg_file_recv_check.sql:91` |
| `PKG_MRT_PROVISION_BASE` | パッケージ | 引当基礎集計 | コメント | `plsql/pkg_mrt_provision_base.sql:6` |
| `PKG_MRT_PROVISION_BASE.BUILD_BASE` | サブプログラム | 引当基礎の作成 | コメント | `plsql/pkg_mrt_provision_base.sql:37` |
| `PKG_MRT_PROVISION_BASE.RUN` | サブプログラム | 入口 | コメント | `plsql/pkg_mrt_provision_base.sql:125` |
| `PKG_OBLIGOR_RATING` | パッケージ | 債務者区分判定 | コメント | `plsql/pkg_obligor_rating.sql:6` |
| `PKG_OBLIGOR_RATING.BUILD_RATING` | サブプログラム | 債務者区分の作成 | コメント | `plsql/pkg_obligor_rating.sql:43` |
| `PKG_OBLIGOR_RATING.RUN` | サブプログラム | 入口 | コメント | `plsql/pkg_obligor_rating.sql:144` |
| `PKG_PARTITION_UTIL` | パッケージ | パーティション操作共通 | コメント | `plsql/pkg_partition_util.sql:4` |
| `PKG_PARTITION_UTIL.DATE_LITERAL` | サブプログラム | 【不明】（役割: 日付を `DATE 'YYYY-MM-DD'` の文字列にする） | 【不明】 | `plsql/pkg_partition_util.sql:53` |
| `PKG_PARTITION_UTIL.EXEC_DDL` | サブプログラム | 【不明】（役割: 文を記録してから `EXECUTE IMMEDIATE`） | 【不明】 | `plsql/pkg_partition_util.sql:63` |
| `PKG_PARTITION_UTIL.ENSURE_PARTITION` | サブプログラム | パーティションの確保 | コメント | `plsql/pkg_partition_util.sql:74` |
| `PKG_PARTITION_UTIL.TRUNCATE_FOR` | サブプログラム | パーティションの切り捨て | コメント | `plsql/pkg_partition_util.sql:86` |
| `PKG_PARTITION_UTIL.EXCHANGE_FOR` | サブプログラム | パーティションの交換 | コメント | `plsql/pkg_partition_util.sql:102` |
| `PKG_PARTITION_UTIL.TRUNCATE_OLD` | サブプログラム | 保存期間切れパーティションの削除 | コメント | `plsql/pkg_partition_util.sql:121` |
| `PKG_RPT_RISK_LOAN` | パッケージ | リスク管理債権作成（当局向け） | コメント | `plsql/pkg_rpt_risk_loan.sql:4` |
| `PKG_RPT_RISK_LOAN.delete_month` | サブプログラム | 【不明】（役割: 対象月の行を消す） | 【不明】 | `plsql/pkg_rpt_risk_loan.sql:42` |
| `PKG_RPT_RISK_LOAN.check_rating` | サブプログラム | 【不明】（役割: 当月の債務者区分が無い顧客を数えて警告に残す） | 【不明】 | `plsql/pkg_rpt_risk_loan.sql:55` |
| `PKG_RPT_RISK_LOAN.insert_report` | サブプログラム | 【不明】（役割: リスク管理債権を作る（法人個人別＋合計行）） | 【不明】 | `plsql/pkg_rpt_risk_loan.sql:88` |
| `PKG_RPT_RISK_LOAN.RUN` | サブプログラム | 入口 | コメント | `plsql/pkg_rpt_risk_loan.sql:153` |
| `PRC_SET_PROC_DATE` | プロシージャ | 処理日付更新 | コメント | `plsql/prc_set_proc_date.sql:4` |
| `PRC_STG_SIN_RATING_LOAD` | プロシージャ | 自己査定結果取込 | コメント | `plsql/prc_stg_sin_rating_load.sql:4` |
| `PRC_DWH_CUSTOMER_CONTACT` | プロシージャ | 顧客連絡先統合 | コメント | `plsql/prc_dwh_customer_contact.sql:4` |
| `PRC_DWH_CREDIT_GROUP` | プロシージャ | 与信グループ統合 | コメント | `plsql/prc_dwh_credit_group.sql:4` |
| `PRC_DWH_LOAN_BALANCE` | プロシージャ | 貸出残高日次反映 | コメント | `plsql/prc_dwh_loan_balance.sql:4` |
| `PRC_DWH_REPAY_RESULT` | プロシージャ | 返済実績蓄積 | コメント | `plsql/prc_dwh_repay_result.sql:4` |
| `PRC_DWH_REPAY_SCHEDULE` | プロシージャ | 返済予定反映・未収額計算 | コメント | `plsql/prc_dwh_repay_schedule.sql:4` |
| `PRC_DWH_COLLATERAL` | プロシージャ | 担保統合 | コメント | `plsql/prc_dwh_collateral.sql:4` |
| `PRC_DWH_GUARANTEE` | プロシージャ | 保証統合 | コメント | `plsql/prc_dwh_guarantee.sql:4` |
| `PRC_DWH_DEPOSIT_BALANCE` | プロシージャ | 預金残高日次反映 | コメント | `plsql/prc_dwh_deposit_balance.sql:4` |
| `PRC_DWH_DEPOSIT_TXN` | プロシージャ | 入出金明細蓄積 | コメント | `plsql/prc_dwh_deposit_txn.sql:4` |
| `PRC_DELINQ_HISTORY` | プロシージャ | 延滞履歴更新 | コメント | `plsql/prc_delinq_history.sql:8` |
| `PRC_MRT_DELINQ_SUMMARY_D` | プロシージャ | 延滞集計（日次） | コメント | `plsql/prc_mrt_delinq_summary_d.sql:8` |
| `PRC_MRT_CUSTOMER_EXPOSURE` | プロシージャ | 顧客別与信残高集計 | コメント | `plsql/prc_mrt_customer_exposure.sql:8` |
| `PRC_MRT_COLLECTION_LIST` | プロシージャ | 督促対象抽出 | コメント | `plsql/prc_mrt_collection_list.sql:8` |
| `PRC_MRT_ANALYTICS_MASK` | プロシージャ | 分析用顧客の作成（マスク） | コメント | `plsql/prc_mrt_analytics_mask.sql:8` |
| `PRC_RPT_DELINQ_DAILY_LIST` | プロシージャ | 延滞先日報作成 | コメント | `plsql/prc_rpt_delinq_daily_list.sql:4` |
| `PRC_RPT_COLLECTION_NOTICE` | プロシージャ | 督促リスト作成 | コメント | `plsql/prc_rpt_collection_notice.sql:4` |
| `PRC_LOAN_MONTH_END` | プロシージャ | 貸出月末残高確定 | コメント | `plsql/prc_loan_month_end.sql:8` |
| `PRC_COLLATERAL_ALLOC` | プロシージャ | 保全配分 | コメント | `plsql/prc_collateral_alloc.sql:8` |
| `PRC_MRT_DELINQ_SUMMARY_M` | プロシージャ | 延滞集計（月次） | コメント | `plsql/prc_mrt_delinq_summary_m.sql:8` |
| `PRC_MRT_LOAN_PORTFOLIO_M` | プロシージャ | 貸出ポートフォリオ集計 | コメント | `plsql/prc_mrt_loan_portfolio_m.sql:8` |
| `PRC_MRT_INDUSTRY_EXPOSURE` | プロシージャ | 業種別与信集計 | コメント | `plsql/prc_mrt_industry_exposure.sql:8` |
| `PRC_MRT_LARGE_EXPOSURE` | プロシージャ | 大口与信集計 | コメント | `plsql/prc_mrt_large_exposure.sql:8` |
| `PRC_MRT_BRANCH_KPI` | プロシージャ | 店別KPI集計 | コメント | `plsql/prc_mrt_branch_kpi.sql:8` |
| `PRC_MRT_OBLIGOR_MIGRATION` | プロシージャ | 債務者区分遷移集計 | コメント | `plsql/prc_mrt_obligor_migration.sql:8` |
| `PRC_RPT_SELF_ASSESS` | プロシージャ | 自己査定集計作成（当局向け） | コメント | `plsql/prc_rpt_self_assess.sql:4` |
| `PRC_RPT_LARGE_EXPOSURE` | プロシージャ | 大口信用供与等作成（当局向け） | コメント | `plsql/prc_rpt_large_exposure.sql:4` |
| `PRC_RPT_INDUSTRY_LOAN` | プロシージャ | 業種別貸出金作成（当局向け） | コメント | `plsql/prc_rpt_industry_loan.sql:4` |
| `PRC_RPT_PROVISION` | プロシージャ | 引当金算定基礎作成 | コメント | `plsql/prc_rpt_provision.sql:4` |
| `PRC_RPT_MGMT_MONTHLY` | プロシージャ | 経営会議月報作成 | コメント | `plsql/prc_rpt_mgmt_monthly.sql:4` |
| `PRC_PURGE_HISTORY` | プロシージャ | 保存期間切れ削除 | コメント | `plsql/prc_purge_history.sql:4` |

テーブルとファイルの論理名（テーブルとビューは DDL の表のコメントの最初の文。ファイルは 7. の表の名前で、ソースに論理名が無いので【推測】）:

| 物理名 | 種類 | 論理名 | 出どころ（定義 / コメント / 【推測】 / 【不明】） | 根拠 |
|---|---|---|---|---|
| `MST_BRANCH` | テーブル | 店舗マスタ | 定義 | `ddl/01_mst.sql:19` |
| `MST_PRODUCT` | テーブル | 融資商品マスタ | 定義 | `ddl/01_mst.sql:41` |
| `MST_INDUSTRY` | テーブル | 業種コードマスタ | 定義 | `ddl/01_mst.sql:62` |
| `MST_DELINQ_CLASS` | テーブル | 延滞区分マスタ | 定義 | `ddl/01_mst.sql:80` |
| `MST_OBLIGOR_CLASS` | テーブル | 債務者区分マスタ | 定義 | `ddl/01_mst.sql:96` |
| `MST_PROVISION_RATE` | テーブル | 引当率マスタ | 定義 | `ddl/01_mst.sql:113` |
| `MST_CALENDAR` | テーブル | 営業日カレンダー | 定義 | `ddl/01_mst.sql:131` |
| `MST_CODE` | テーブル | 汎用コードマスタ | 定義 | `ddl/01_mst.sql:149` |
| `MST_REPORT_ITEM` | テーブル | 報告項目マスタ | 定義 | `ddl/01_mst.sql:167` |
| `MST_COLLATERAL_TYPE` | テーブル | 担保種類マスタ | 定義 | `ddl/01_mst.sql:184` |
| `CTL_PROC_DATE` | テーブル | 処理日付管理 | 定義 | `ddl/02_ctl.sql:18` |
| `CTL_JOB_RUN` | テーブル | 実行管理 | 定義 | `ddl/02_ctl.sql:41` |
| `CTL_FILE_RECV` | テーブル | 受信ファイル管理 | 定義 | `ddl/02_ctl.sql:64` |
| `CTL_FILE_SEND` | テーブル | 送信ファイル管理 | 定義 | `ddl/02_ctl.sql:85` |
| `CTL_ERROR_LOG` | テーブル | エラーログ | 定義 | `ddl/02_ctl.sql:109` |
| `CTL_PARAM` | テーブル | パラメータ | 定義 | `ddl/02_ctl.sql:127` |
| `STG_CIF_CUSTOMER` | テーブル | 顧客基本（受信） | 定義 | `ddl/03_stg.sql:26` |
| `STG_CIF_ADDRESS` | テーブル | 顧客住所・連絡先（受信） | 定義 | `ddl/03_stg.sql:58` |
| `STG_CIF_GROUP` | テーブル | 与信グループ（受信） | 定義 | `ddl/03_stg.sql:82` |
| `STG_LN_CONTRACT` | テーブル | 貸出契約（受信） | 定義 | `ddl/03_stg.sql:110` |
| `STG_LN_BALANCE` | テーブル | 貸出残高（受信） | 定義 | `ddl/03_stg.sql:138` |
| `STG_LN_REPAY_SCHED` | テーブル | 返済予定（受信） | 定義 | `ddl/03_stg.sql:158` |
| `STG_LN_REPAY_RESULT` | テーブル | 返済実績（受信） | 定義 | `ddl/03_stg.sql:180` |
| `STG_LN_COLLATERAL` | テーブル | 担保（受信） | 定義 | `ddl/03_stg.sql:205` |
| `STG_LN_GUARANTEE` | テーブル | 保証（受信） | 定義 | `ddl/03_stg.sql:231` |
| `STG_ACC_BALANCE` | テーブル | 預金残高（受信） | 定義 | `ddl/03_stg.sql:256` |
| `STG_ACC_TXN` | テーブル | 入出金明細（受信） | 定義 | `ddl/03_stg.sql:281` |
| `STG_SIN_RATING_EXT` | 外部表 | 自己査定結果（外部表） | コメント | `ddl/03_stg.sql:294` |
| `STG_SIN_RATING` | テーブル | 自己査定結果（取込） | 定義 | `ddl/03_stg.sql:341` |
| `DWH_CUSTOMER` | テーブル | 顧客（履歴） | 定義 | `ddl/04_dwh.sql:33` |
| `DWH_CUSTOMER_CONTACT` | テーブル | 顧客連絡先 | 定義 | `ddl/04_dwh.sql:72` |
| `DWH_CREDIT_GROUP` | テーブル | 与信グループ（履歴） | 定義 | `ddl/04_dwh.sql:102` |
| `DWH_LOAN_CONTRACT` | テーブル | 貸出契約 | 定義 | `ddl/04_dwh.sql:138` |
| `DWH_LOAN_BALANCE_DAILY` | テーブル（パーティション） | 貸出残高日次 | 定義 | `ddl/04_dwh.sql:172` |
| `DWH_LOAN_BALANCE_WK` | テーブル | 貸出残高（交換用作業表） | 定義 | `ddl/04_dwh.sql:197` |
| `DWH_REPAY_SCHEDULE` | テーブル | 返済予定 | 定義 | `ddl/04_dwh.sql:226` |
| `DWH_REPAY_RESULT` | テーブル（パーティション） | 返済実績 | 定義 | `ddl/04_dwh.sql:260` |
| `DWH_DELINQUENCY_DAILY` | テーブル（パーティション） | 延滞状況日次 | 定義 | `ddl/04_dwh.sql:298` |
| `DWH_DELINQ_HISTORY` | テーブル | 延滞履歴 | 定義 | `ddl/04_dwh.sql:329` |
| `DWH_COLLATERAL` | テーブル | 担保 | 定義 | `ddl/04_dwh.sql:359` |
| `DWH_GUARANTEE` | テーブル | 保証 | 定義 | `ddl/04_dwh.sql:391` |
| `DWH_DEPOSIT_BALANCE` | テーブル（パーティション） | 預金残高日次 | 定義 | `ddl/04_dwh.sql:423` |
| `DWH_DEPOSIT_TXN` | テーブル（パーティション） | 入出金明細 | 定義 | `ddl/04_dwh.sql:454` |
| `DWH_OBLIGOR_RATING` | テーブル（パーティション） | 債務者区分（月次） | 定義 | `ddl/04_dwh.sql:487` |
| `DWH_LOAN_MONTH_END` | テーブル（パーティション） | 貸出月末残高 | 定義 | `ddl/04_dwh.sql:525` |
| `DWH_COLLATERAL_ALLOC` | テーブル（パーティション） | 保全配分（月次） | 定義 | `ddl/04_dwh.sql:560` |
| `DWH_CUST_KEY_MAP` | テーブル | 顧客キー対応表 | 定義 | `ddl/04_dwh.sql:579` |
| `MRT_DELINQ_SUMMARY_D` | テーブル（パーティション） | 延滞集計日次 | 定義 | `ddl/05_mrt.sql:25` |
| `MRT_DELINQ_SUMMARY_M` | テーブル | 延滞集計月次 | 定義 | `ddl/05_mrt.sql:54` |
| `MRT_LOAN_PORTFOLIO_M` | テーブル | 貸出ポートフォリオ月次 | 定義 | `ddl/05_mrt.sql:83` |
| `MRT_PROVISION_BASE_M` | テーブル（パーティション） | 引当基礎集計 | 定義 | `ddl/05_mrt.sql:114` |
| `MRT_OBLIGOR_MIGRATION_M` | テーブル | 債務者区分遷移 | 定義 | `ddl/05_mrt.sql:140` |
| `MRT_INDUSTRY_EXPOSURE_M` | テーブル | 業種別与信月次 | 定義 | `ddl/05_mrt.sql:164` |
| `MRT_LARGE_EXPOSURE_M` | テーブル | 大口与信月次 | 定義 | `ddl/05_mrt.sql:190` |
| `MRT_BRANCH_KPI_M` | テーブル | 店別KPI月次 | 定義 | `ddl/05_mrt.sql:218` |
| `MRT_CUSTOMER_EXPOSURE` | テーブル | 顧客別与信残高 | 定義 | `ddl/05_mrt.sql:246` |
| `MRT_COLLECTION_LIST` | テーブル | 督促対象 | 定義 | `ddl/05_mrt.sql:276` |
| `MRT_CUSTOMER_MSK` | テーブル | 分析用顧客（マスク済み） | 定義 | `ddl/05_mrt.sql:309` |
| `RPT_DELINQ_DAILY_LIST` | テーブル | 延滞先日報 | 定義 | `ddl/06_rpt.sql:28` |
| `RPT_COLLECTION_NOTICE` | テーブル | 督促リスト | 定義 | `ddl/06_rpt.sql:67` |
| `RPT_RISK_LOAN_M` | テーブル | リスク管理債権（当局向け） | 定義 | `ddl/06_rpt.sql:101` |
| `RPT_SELF_ASSESS_M` | テーブル | 自己査定集計（当局向け） | 定義 | `ddl/06_rpt.sql:129` |
| `RPT_LARGE_EXPOSURE_M` | テーブル | 大口信用供与等（当局向け） | 定義 | `ddl/06_rpt.sql:156` |
| `RPT_PROVISION_M` | テーブル | 引当金算定基礎 | 定義 | `ddl/06_rpt.sql:182` |
| `RPT_INDUSTRY_LOAN_M` | テーブル | 業種別貸出金（当局向け） | 定義 | `ddl/06_rpt.sql:206` |
| `RPT_MGMT_MONTHLY` | テーブル | 経営会議月報 | 定義 | `ddl/06_rpt.sql:230` |
| `V_CUSTOMER_MASKED` | ビュー | 照会用顧客（氏名をマスク） | 定義 | `ddl/07_view.sql:26` |
| `V_LOAN_CURRENT` | ビュー | 実行中の貸出と当日残高 | 定義 | `ddl/07_view.sql:55` |
| `V_DELINQ_CURRENT` | ビュー | 当日の延滞状況 | 定義 | `ddl/07_view.sql:80` |
| `delinq_daily_list_<処理日>.csv` | ファイル（送信） | 延滞先日報ファイル | 【推測】（作る表 `RPT_DELINQ_DAILY_LIST` の論理名から） | `plsql/pkg_file_export.sql:318-320` |
| `延滞先一覧_<処理日>.csv` | ファイル（共有フォルダ） | 延滞先一覧 | 【推測】（ファイル名から） | `plsql/pkg_file_export.sql:323-324` |
| `collection_notice_<処理日>.csv` | ファイル（送信） | 督促リストファイル | 【推測】 | `plsql/pkg_file_export.sql:325-327` |
| `risk_loan_<対象月>.csv` | ファイル（送信） | リスク管理債権ファイル | 【推測】 | `plsql/pkg_file_export.sql:332-333` |
| `self_assess_<対象月>.csv` | ファイル（送信） | 自己査定集計ファイル | 【推測】 | `plsql/pkg_file_export.sql:336-337` |
| `large_exposure_<対象月>.csv` | ファイル（送信） | 大口信用供与等ファイル | 【推測】 | `plsql/pkg_file_export.sql:340-341` |
| `industry_loan_<対象月>.csv` | ファイル（送信） | 業種別貸出金ファイル | 【推測】 | `plsql/pkg_file_export.sql:344-345` |
| `provision_<対象月>.csv` | ファイル（送信） | 引当金算定基礎ファイル | 【推測】 | `plsql/pkg_file_export.sql:348-349` |
| `mgmt_monthly_<対象月>.csv` | ファイル（送信） | 経営会議月報ファイル | 【推測】 | `plsql/pkg_file_export.sql:354-355` |
| `cif_customer.dat` | ファイル（受信） | 顧客基本ファイル | 【推測】（取込先 `STG_CIF_CUSTOMER` の論理名「顧客基本（受信）」から。HULFT の `COMMENT=` は送り元と名前だけ） | `data/hulft/hulft_rcv.prm:18` |
| `cif_address.dat` | ファイル（受信） | 顧客住所・連絡先ファイル | 【推測】（取込先 `STG_CIF_ADDRESS` の論理名「顧客住所・連絡先（受信）」から。HULFT の `COMMENT=` は送り元と名前だけ） | `data/hulft/hulft_rcv.prm:34` |
| `cif_group.dat` | ファイル（受信） | 与信グループファイル | 【推測】（取込先 `STG_CIF_GROUP` の論理名「与信グループ（受信）」から。HULFT の `COMMENT=` は送り元と名前だけ） | `data/hulft/hulft_rcv.prm:50` |
| `ln_contract.dat` | ファイル（受信） | 貸出契約ファイル | 【推測】（取込先 `STG_LN_CONTRACT` の論理名「貸出契約（受信）」から。HULFT の `COMMENT=` は送り元と名前だけ） | `data/hulft/hulft_rcv.prm:66` |
| `ln_balance.dat` | ファイル（受信） | 貸出残高ファイル | 【推測】（取込先 `STG_LN_BALANCE` の論理名「貸出残高（受信）」から。HULFT の `COMMENT=` は送り元と名前だけ） | `data/hulft/hulft_rcv.prm:82` |
| `ln_repay_sched.dat` | ファイル（受信） | 返済予定ファイル | 【推測】（取込先 `STG_LN_REPAY_SCHED` の論理名「返済予定（受信）」から。HULFT の `COMMENT=` は送り元と名前だけ） | `data/hulft/hulft_rcv.prm:98` |
| `ln_repay_result.dat` | ファイル（受信） | 返済実績ファイル | 【推測】（取込先 `STG_LN_REPAY_RESULT` の論理名「返済実績（受信）」から。HULFT の `COMMENT=` は送り元と名前だけ） | `data/hulft/hulft_rcv.prm:114` |
| `ln_collateral.dat` | ファイル（受信） | 担保ファイル | 【推測】（取込先 `STG_LN_COLLATERAL` の論理名「担保（受信）」から。HULFT の `COMMENT=` は送り元と名前だけ） | `data/hulft/hulft_rcv.prm:130` |
| `ln_guarantee.dat` | ファイル（受信） | 保証ファイル | 【推測】（取込先 `STG_LN_GUARANTEE` の論理名「保証（受信）」から。HULFT の `COMMENT=` は送り元と名前だけ） | `data/hulft/hulft_rcv.prm:146` |
| `acc_balance.dat` | ファイル（受信） | 預金残高ファイル | 【推測】（取込先 `STG_ACC_BALANCE` の論理名「預金残高（受信）」から。HULFT の `COMMENT=` は送り元と名前だけ） | `data/hulft/hulft_rcv.prm:162` |
| `acc_txn.dat` | ファイル（受信） | 入出金明細ファイル | 【推測】（取込先 `STG_ACC_TXN` の論理名「入出金明細（受信）」から。HULFT の `COMMENT=` は送り元と名前だけ） | `data/hulft/hulft_rcv.prm:178` |
| `sin_rating.csv` | ファイル（受信） | 自己査定結果 | コメント（外部表のコメント） | `ddl/03_stg.sql:303` |

項目の論理名（テーブルの列は DDL の順に、1 つ残らず。ファイルの項目は並びの順に）。テーブルの列はすべて DDL の列のコメントから取った（出どころの「定義」は DDL のコメントのこと）。ファイルの項目は、見出し行の名前が同じ名前の表の列と一致するので、その列の論理名を当てた（【推測】）。受信ファイル 11 本は項目の位置が分からない（レイアウトも制御ファイルも渡されていない）ので載せない。外部表 `STG_SIN_RATING_EXT` の列は受信ファイル `sin_rating.csv` の並びと同じ（`ddl/03_stg.sql:303-327`）:

| テーブル / ファイル | 物理名（ファイルは位置） | 論理名 | 出どころ（定義 / コメント / 【推測】 / 【不明】） | 根拠 |
|---|---|---|---|---|
| `MST_BRANCH` | `BRANCH_CD` | 店番 | 定義 | `ddl/01_mst.sql:20` |
| `MST_BRANCH` | `BRANCH_NAME` | 店名 | 定義 | `ddl/01_mst.sql:21` |
| `MST_BRANCH` | `AREA_CD` | 地区コード | 定義 | `ddl/01_mst.sql:22` |
| `MST_BRANCH` | `BRANCH_TYPE` | 店舗種別（1:本店 2:支店 3:出張所） | 定義 | `ddl/01_mst.sql:23` |
| `MST_BRANCH` | `PARENT_BRANCH_CD` | 母店の店番（出張所のみ） | 定義 | `ddl/01_mst.sql:24` |
| `MST_BRANCH` | `OPEN_DATE` | 開設日 | 定義 | `ddl/01_mst.sql:25` |
| `MST_BRANCH` | `CLOSE_DATE` | 廃止日 | 定義 | `ddl/01_mst.sql:26` |
| `MST_BRANCH` | `UPD_TS` | 更新日時 | 定義 | `ddl/01_mst.sql:27` |
| `MST_PRODUCT` | `PRODUCT_CD` | 融資商品コード | 定義 | `ddl/01_mst.sql:42` |
| `MST_PRODUCT` | `PRODUCT_NAME` | 商品名 | 定義 | `ddl/01_mst.sql:43` |
| `MST_PRODUCT` | `LOAN_CATEGORY` | 貸出区分（01:証書貸付 02:手形貸付 03:当座貸越 04:住宅ローン 05:カードローン） | 定義 | `ddl/01_mst.sql:44` |
| `MST_PRODUCT` | `CORP_INDIV_KBN` | 法人個人区分（1:法人 2:個人） | 定義 | `ddl/01_mst.sql:45` |
| `MST_PRODUCT` | `REPAY_METHOD` | 返済方法（01:元金均等 02:元利均等 03:期日一括） | 定義 | `ddl/01_mst.sql:46` |
| `MST_PRODUCT` | `RATE_TYPE` | 金利種別（1:固定 2:変動） | 定義 | `ddl/01_mst.sql:47` |
| `MST_PRODUCT` | `VALID_FROM` | 適用開始日 | 定義 | `ddl/01_mst.sql:48` |
| `MST_PRODUCT` | `VALID_TO` | 適用終了日 | 定義 | `ddl/01_mst.sql:49` |
| `MST_PRODUCT` | `UPD_TS` | 更新日時 | 定義 | `ddl/01_mst.sql:50` |
| `MST_INDUSTRY` | `INDUSTRY_CD` | 業種コード | 定義 | `ddl/01_mst.sql:63` |
| `MST_INDUSTRY` | `INDUSTRY_NAME` | 業種名 | 定義 | `ddl/01_mst.sql:64` |
| `MST_INDUSTRY` | `MAJOR_CD` | 大分類コード | 定義 | `ddl/01_mst.sql:65` |
| `MST_INDUSTRY` | `MIDDLE_CD` | 中分類コード | 定義 | `ddl/01_mst.sql:66` |
| `MST_INDUSTRY` | `REPORT_INDUSTRY_CD` | 報告用業種区分 | 定義 | `ddl/01_mst.sql:67` |
| `MST_INDUSTRY` | `REPORT_INDUSTRY_NAME` | 報告用業種名 | 定義 | `ddl/01_mst.sql:68` |
| `MST_INDUSTRY` | `UPD_TS` | 更新日時 | 定義 | `ddl/01_mst.sql:69` |
| `MST_DELINQ_CLASS` | `DELINQ_CLASS` | 延滞区分（0:延滞なし 1:1か月未満 2:1か月以上3か月未満 3:3か月以上6か月未満 4:6か月以上） | 定義 | `ddl/01_mst.sql:81` |
| `MST_DELINQ_CLASS` | `CLASS_NAME` | 区分名 | 定義 | `ddl/01_mst.sql:82` |
| `MST_DELINQ_CLASS` | `FROM_MONTHS` | 延滞月数（以上） | 定義 | `ddl/01_mst.sql:83` |
| `MST_DELINQ_CLASS` | `TO_MONTHS` | 延滞月数（未満。NULL は上限なし） | 定義 | `ddl/01_mst.sql:84` |
| `MST_DELINQ_CLASS` | `SORT_NO` | 表示順 | 定義 | `ddl/01_mst.sql:85` |
| `MST_DELINQ_CLASS` | `UPD_TS` | 更新日時 | 定義 | `ddl/01_mst.sql:86` |
| `MST_OBLIGOR_CLASS` | `OBLIGOR_CLASS` | 債務者区分（10:正常先 20:その他要注意先 30:要管理先 40:破綻懸念先 50:実質破綻先 60:破綻先） | 定義 | `ddl/01_mst.sql:97` |
| `MST_OBLIGOR_CLASS` | `CLASS_NAME` | 区分名 | 定義 | `ddl/01_mst.sql:98` |
| `MST_OBLIGOR_CLASS` | `DISCLOSURE_CLASS` | 開示債権区分（1:破産更生等 2:危険 3:要管理 4:正常） | 定義 | `ddl/01_mst.sql:99` |
| `MST_OBLIGOR_CLASS` | `SORT_NO` | 表示順 | 定義 | `ddl/01_mst.sql:100` |
| `MST_OBLIGOR_CLASS` | `UPD_TS` | 更新日時 | 定義 | `ddl/01_mst.sql:101` |
| `MST_PROVISION_RATE` | `OBLIGOR_CLASS` | 債務者区分 | 定義 | `ddl/01_mst.sql:114` |
| `MST_PROVISION_RATE` | `APPLY_FROM` | 適用開始日 | 定義 | `ddl/01_mst.sql:115` |
| `MST_PROVISION_RATE` | `APPLY_TO` | 適用終了日 | 定義 | `ddl/01_mst.sql:116` |
| `MST_PROVISION_RATE` | `PROVISION_RATE` | 引当率（小数で保持。例: 0.85% は 0.0085） | 定義 | `ddl/01_mst.sql:117` |
| `MST_PROVISION_RATE` | `RATE_BASIS` | 算定基礎（1:未保全額 2:債権額） | 定義 | `ddl/01_mst.sql:118` |
| `MST_PROVISION_RATE` | `UPD_TS` | 更新日時 | 定義 | `ddl/01_mst.sql:119` |
| `MST_CALENDAR` | `CAL_DATE` | 暦日 | 定義 | `ddl/01_mst.sql:132` |
| `MST_CALENDAR` | `BIZ_DAY_FLG` | 営業日フラグ（1:営業日） | 定義 | `ddl/01_mst.sql:133` |
| `MST_CALENDAR` | `PREV_BIZ_DATE` | 前営業日 | 定義 | `ddl/01_mst.sql:134` |
| `MST_CALENDAR` | `NEXT_BIZ_DATE` | 翌営業日 | 定義 | `ddl/01_mst.sql:135` |
| `MST_CALENDAR` | `MONTH_END_BIZ_FLG` | 月末営業日フラグ（1:その月の最終営業日） | 定義 | `ddl/01_mst.sql:136` |
| `MST_CALENDAR` | `BIZ_DAY_SEQ_IN_MONTH` | 月内の営業日の通番（第n営業日） | 定義 | `ddl/01_mst.sql:137` |
| `MST_CALENDAR` | `HOLIDAY_NAME` | 休日名 | 定義 | `ddl/01_mst.sql:138` |
| `MST_CODE` | `CODE_TYPE` | コード種別 | 定義 | `ddl/01_mst.sql:150` |
| `MST_CODE` | `CODE_VALUE` | コード値 | 定義 | `ddl/01_mst.sql:151` |
| `MST_CODE` | `CODE_NAME` | 名称 | 定義 | `ddl/01_mst.sql:152` |
| `MST_CODE` | `SORT_NO` | 表示順 | 定義 | `ddl/01_mst.sql:153` |
| `MST_CODE` | `VALID_FLG` | 有効フラグ | 定義 | `ddl/01_mst.sql:154` |
| `MST_CODE` | `UPD_TS` | 更新日時 | 定義 | `ddl/01_mst.sql:155` |
| `MST_REPORT_ITEM` | `REPORT_ID` | 報告ID | 定義 | `ddl/01_mst.sql:168` |
| `MST_REPORT_ITEM` | `ITEM_NO` | 項目番号 | 定義 | `ddl/01_mst.sql:169` |
| `MST_REPORT_ITEM` | `ITEM_CD` | 項目コード | 定義 | `ddl/01_mst.sql:170` |
| `MST_REPORT_ITEM` | `ITEM_NAME` | 項目名 | 定義 | `ddl/01_mst.sql:171` |
| `MST_REPORT_ITEM` | `ITEM_FORMAT` | 出力書式 | 定義 | `ddl/01_mst.sql:172` |
| `MST_REPORT_ITEM` | `UNIT_KBN` | 単位区分（1:円 2:千円 3:百万円 4:件 5:%） | 定義 | `ddl/01_mst.sql:173` |
| `MST_REPORT_ITEM` | `UPD_TS` | 更新日時 | 定義 | `ddl/01_mst.sql:174` |
| `MST_COLLATERAL_TYPE` | `COLLATERAL_TYPE_CD` | 担保種類コード | 定義 | `ddl/01_mst.sql:185` |
| `MST_COLLATERAL_TYPE` | `TYPE_NAME` | 担保種類名 | 定義 | `ddl/01_mst.sql:186` |
| `MST_COLLATERAL_TYPE` | `HAIRCUT_RATE` | 掛目（評価額に乗じる率。例: 70% は 0.7000） | 定義 | `ddl/01_mst.sql:187` |
| `MST_COLLATERAL_TYPE` | `PRIORITY` | 保全充当順位 | 定義 | `ddl/01_mst.sql:188` |
| `MST_COLLATERAL_TYPE` | `UPD_TS` | 更新日時 | 定義 | `ddl/01_mst.sql:189` |
| `CTL_PROC_DATE` | `SYSTEM_ID` | システムID | 定義 | `ddl/02_ctl.sql:19` |
| `CTL_PROC_DATE` | `PROC_DATE` | 処理日 | 定義 | `ddl/02_ctl.sql:20` |
| `CTL_PROC_DATE` | `PREV_PROC_DATE` | 前回処理日 | 定義 | `ddl/02_ctl.sql:21` |
| `CTL_PROC_DATE` | `NEXT_PROC_DATE` | 次回処理日 | 定義 | `ddl/02_ctl.sql:22` |
| `CTL_PROC_DATE` | `MONTH_END_FLG` | 月末処理日フラグ（1:月末営業日） | 定義 | `ddl/02_ctl.sql:23` |
| `CTL_PROC_DATE` | `PROC_MONTH` | 月次処理の対象月（月初日） | 定義 | `ddl/02_ctl.sql:24` |
| `CTL_PROC_DATE` | `UPD_TS` | 更新日時 | 定義 | `ddl/02_ctl.sql:25` |
| `CTL_JOB_RUN` | `RUN_ID` | 実行ID | 定義 | `ddl/02_ctl.sql:42` |
| `CTL_JOB_RUN` | `PROGRAM_ID` | プログラムID | 定義 | `ddl/02_ctl.sql:43` |
| `CTL_JOB_RUN` | `JOB_ID` | ジョブID | 定義 | `ddl/02_ctl.sql:44` |
| `CTL_JOB_RUN` | `PROC_DATE` | 処理日 | 定義 | `ddl/02_ctl.sql:45` |
| `CTL_JOB_RUN` | `START_TS` | 開始日時 | 定義 | `ddl/02_ctl.sql:46` |
| `CTL_JOB_RUN` | `END_TS` | 終了日時 | 定義 | `ddl/02_ctl.sql:47` |
| `CTL_JOB_RUN` | `STATUS` | 状態（R:実行中 N:正常 E:異常） | 定義 | `ddl/02_ctl.sql:48` |
| `CTL_JOB_RUN` | `IN_CNT` | 入力件数 | 定義 | `ddl/02_ctl.sql:49` |
| `CTL_JOB_RUN` | `OUT_CNT` | 出力件数 | 定義 | `ddl/02_ctl.sql:50` |
| `CTL_JOB_RUN` | `MESSAGE` | メッセージ | 定義 | `ddl/02_ctl.sql:51` |
| `CTL_FILE_RECV` | `FILE_ID` | ファイルID | 定義 | `ddl/02_ctl.sql:65` |
| `CTL_FILE_RECV` | `PROC_DATE` | 処理日 | 定義 | `ddl/02_ctl.sql:66` |
| `CTL_FILE_RECV` | `FILE_NAME` | ファイル名 | 定義 | `ddl/02_ctl.sql:67` |
| `CTL_FILE_RECV` | `RECV_TS` | 受信日時 | 定義 | `ddl/02_ctl.sql:68` |
| `CTL_FILE_RECV` | `TRAILER_CNT` | トレーラ件数 | 定義 | `ddl/02_ctl.sql:69` |
| `CTL_FILE_RECV` | `LOADED_CNT` | 取込件数 | 定義 | `ddl/02_ctl.sql:70` |
| `CTL_FILE_RECV` | `CHECK_STATUS` | 照合結果（0:未照合 1:一致 9:不一致） | 定義 | `ddl/02_ctl.sql:71` |
| `CTL_FILE_RECV` | `UPD_TS` | 更新日時 | 定義 | `ddl/02_ctl.sql:72` |
| `CTL_FILE_SEND` | `FILE_ID` | ファイルID | 定義 | `ddl/02_ctl.sql:86` |
| `CTL_FILE_SEND` | `PROC_DATE` | 処理日 | 定義 | `ddl/02_ctl.sql:87` |
| `CTL_FILE_SEND` | `FILE_NAME` | ファイル名 | 定義 | `ddl/02_ctl.sql:88` |
| `CTL_FILE_SEND` | `CREATE_TS` | 作成日時 | 定義 | `ddl/02_ctl.sql:89` |
| `CTL_FILE_SEND` | `RECORD_CNT` | 出力件数 | 定義 | `ddl/02_ctl.sql:90` |
| `CTL_FILE_SEND` | `SEND_STATUS` | 送信状態（0:未送信 1:送信済 9:送信失敗） | 定義 | `ddl/02_ctl.sql:91` |
| `CTL_FILE_SEND` | `SEND_TS` | 送信日時 | 定義 | `ddl/02_ctl.sql:92` |
| `CTL_FILE_SEND` | `UPD_TS` | 更新日時 | 定義 | `ddl/02_ctl.sql:93` |
| `CTL_ERROR_LOG` | `LOG_ID` | ログID | 定義 | `ddl/02_ctl.sql:110` |
| `CTL_ERROR_LOG` | `RUN_ID` | 実行ID | 定義 | `ddl/02_ctl.sql:111` |
| `CTL_ERROR_LOG` | `PROGRAM_ID` | プログラムID | 定義 | `ddl/02_ctl.sql:112` |
| `CTL_ERROR_LOG` | `LOG_TS` | 記録日時 | 定義 | `ddl/02_ctl.sql:113` |
| `CTL_ERROR_LOG` | `SEVERITY` | 重要度（I:情報 W:警告 E:エラー） | 定義 | `ddl/02_ctl.sql:114` |
| `CTL_ERROR_LOG` | `ERR_CODE` | エラーコード | 定義 | `ddl/02_ctl.sql:115` |
| `CTL_ERROR_LOG` | `ERR_MSG` | エラーメッセージ | 定義 | `ddl/02_ctl.sql:116` |
| `CTL_ERROR_LOG` | `KEY_INFO` | 対象キー | 定義 | `ddl/02_ctl.sql:117` |
| `CTL_PARAM` | `PARAM_GROUP` | パラメータ群 | 定義 | `ddl/02_ctl.sql:128` |
| `CTL_PARAM` | `PARAM_KEY` | キー | 定義 | `ddl/02_ctl.sql:129` |
| `CTL_PARAM` | `PARAM_VALUE` | 値 | 定義 | `ddl/02_ctl.sql:130` |
| `CTL_PARAM` | `REMARKS` | 備考 | 定義 | `ddl/02_ctl.sql:131` |
| `CTL_PARAM` | `UPD_TS` | 更新日時 | 定義 | `ddl/02_ctl.sql:132` |
| `STG_CIF_CUSTOMER` | `PROC_DATE` | 処理日 | 定義 | `ddl/03_stg.sql:27` |
| `STG_CIF_CUSTOMER` | `LOAD_SEQ` | 取込レコード番号 | 定義 | `ddl/03_stg.sql:28` |
| `STG_CIF_CUSTOMER` | `CUST_NO` | 顧客番号（10桁、先頭ゼロあり） | 定義 | `ddl/03_stg.sql:29` |
| `STG_CIF_CUSTOMER` | `CUST_KBN` | 個人法人区分（1:法人 2:個人 3:個人事業主） | 定義 | `ddl/03_stg.sql:30` |
| `STG_CIF_CUSTOMER` | `CUST_NAME_KANJI` | 氏名・名称（漢字） | 定義 | `ddl/03_stg.sql:31` |
| `STG_CIF_CUSTOMER` | `CUST_NAME_KANA` | 氏名・名称（カナ） | 定義 | `ddl/03_stg.sql:32` |
| `STG_CIF_CUSTOMER` | `BIRTH_YMD` | 生年月日・設立日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:33` |
| `STG_CIF_CUSTOMER` | `GENDER_CD` | 性別コード | 定義 | `ddl/03_stg.sql:34` |
| `STG_CIF_CUSTOMER` | `INDUSTRY_CD` | 業種コード | 定義 | `ddl/03_stg.sql:35` |
| `STG_CIF_CUSTOMER` | `MAIN_BRANCH_CD` | 主管店番 | 定義 | `ddl/03_stg.sql:36` |
| `STG_CIF_CUSTOMER` | `CORP_NO` | 法人番号 | 定義 | `ddl/03_stg.sql:37` |
| `STG_CIF_CUSTOMER` | `EMPLOYEE_CNT` | 従業員数 | 定義 | `ddl/03_stg.sql:38` |
| `STG_CIF_CUSTOMER` | `ANNUAL_SALES` | 年商（円） | 定義 | `ddl/03_stg.sql:39` |
| `STG_CIF_CUSTOMER` | `OPEN_YMD` | 取引開始日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:40` |
| `STG_CIF_CUSTOMER` | `DECEASED_FLG` | 死亡・解散フラグ | 定義 | `ddl/03_stg.sql:41` |
| `STG_CIF_CUSTOMER` | `UPD_YMD` | 更新日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:42` |
| `STG_CIF_ADDRESS` | `PROC_DATE` | 処理日 | 定義 | `ddl/03_stg.sql:59` |
| `STG_CIF_ADDRESS` | `LOAD_SEQ` | 取込レコード番号 | 定義 | `ddl/03_stg.sql:60` |
| `STG_CIF_ADDRESS` | `CUST_NO` | 顧客番号 | 定義 | `ddl/03_stg.sql:61` |
| `STG_CIF_ADDRESS` | `ADDR_SEQ` | 住所連番（01:主たる住所） | 定義 | `ddl/03_stg.sql:62` |
| `STG_CIF_ADDRESS` | `ZIP_CD` | 郵便番号 | 定義 | `ddl/03_stg.sql:63` |
| `STG_CIF_ADDRESS` | `ADDRESS1` | 住所1（都道府県・市区町村） | 定義 | `ddl/03_stg.sql:64` |
| `STG_CIF_ADDRESS` | `ADDRESS2` | 住所2（番地・建物） | 定義 | `ddl/03_stg.sql:65` |
| `STG_CIF_ADDRESS` | `TEL_NO` | 電話番号 | 定義 | `ddl/03_stg.sql:66` |
| `STG_CIF_ADDRESS` | `MOBILE_NO` | 携帯電話番号 | 定義 | `ddl/03_stg.sql:67` |
| `STG_CIF_ADDRESS` | `EMAIL` | メールアドレス | 定義 | `ddl/03_stg.sql:68` |
| `STG_CIF_ADDRESS` | `WORKPLACE_NAME` | 勤務先名 | 定義 | `ddl/03_stg.sql:69` |
| `STG_CIF_ADDRESS` | `UPD_YMD` | 更新日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:70` |
| `STG_CIF_GROUP` | `PROC_DATE` | 処理日 | 定義 | `ddl/03_stg.sql:83` |
| `STG_CIF_GROUP` | `LOAD_SEQ` | 取込レコード番号 | 定義 | `ddl/03_stg.sql:84` |
| `STG_CIF_GROUP` | `GROUP_CD` | グループコード | 定義 | `ddl/03_stg.sql:85` |
| `STG_CIF_GROUP` | `GROUP_NAME` | グループ名 | 定義 | `ddl/03_stg.sql:86` |
| `STG_CIF_GROUP` | `CUST_NO` | 顧客番号 | 定義 | `ddl/03_stg.sql:87` |
| `STG_CIF_GROUP` | `ROLE_KBN` | 親子区分（1:親 2:子 3:実質同一） | 定義 | `ddl/03_stg.sql:88` |
| `STG_CIF_GROUP` | `EFF_FROM_YMD` | 有効開始日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:89` |
| `STG_CIF_GROUP` | `EFF_TO_YMD` | 有効終了日（YYYYMMDD、空欄は無期限） | 定義 | `ddl/03_stg.sql:90` |
| `STG_LN_CONTRACT` | `PROC_DATE` | 処理日 | 定義 | `ddl/03_stg.sql:111` |
| `STG_LN_CONTRACT` | `LOAD_SEQ` | 取込レコード番号 | 定義 | `ddl/03_stg.sql:112` |
| `STG_LN_CONTRACT` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/03_stg.sql:113` |
| `STG_LN_CONTRACT` | `CUST_NO` | 顧客番号 | 定義 | `ddl/03_stg.sql:114` |
| `STG_LN_CONTRACT` | `BRANCH_CD` | 取扱店番 | 定義 | `ddl/03_stg.sql:115` |
| `STG_LN_CONTRACT` | `PRODUCT_CD` | 融資商品コード | 定義 | `ddl/03_stg.sql:116` |
| `STG_LN_CONTRACT` | `CONTRACT_YMD` | 契約日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:117` |
| `STG_LN_CONTRACT` | `MATURITY_YMD` | 最終期日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:118` |
| `STG_LN_CONTRACT` | `CONTRACT_AMT` | 契約金額（円） | 定義 | `ddl/03_stg.sql:119` |
| `STG_LN_CONTRACT` | `RATE` | 適用金利（%、小数点以下5桁） | 定義 | `ddl/03_stg.sql:120` |
| `STG_LN_CONTRACT` | `REPAY_METHOD` | 返済方法 | 定義 | `ddl/03_stg.sql:121` |
| `STG_LN_CONTRACT` | `REPAY_DAY` | 約定返済日（31は月末） | 定義 | `ddl/03_stg.sql:122` |
| `STG_LN_CONTRACT` | `RESTRUCT_FLG` | 条件変更フラグ（1:貸出条件緩和あり） | 定義 | `ddl/03_stg.sql:123` |
| `STG_LN_CONTRACT` | `STATUS_CD` | 契約状態（10:実行中 90:完済 99:取消） | 定義 | `ddl/03_stg.sql:124` |
| `STG_LN_CONTRACT` | `CLOSE_YMD` | 完済日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:125` |
| `STG_LN_CONTRACT` | `UPD_YMD` | 更新日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:126` |
| `STG_LN_BALANCE` | `PROC_DATE` | 処理日 | 定義 | `ddl/03_stg.sql:139` |
| `STG_LN_BALANCE` | `LOAD_SEQ` | 取込レコード番号 | 定義 | `ddl/03_stg.sql:140` |
| `STG_LN_BALANCE` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/03_stg.sql:141` |
| `STG_LN_BALANCE` | `BASE_YMD` | 基準日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:142` |
| `STG_LN_BALANCE` | `PRINCIPAL_BAL` | 元金残高（円） | 定義 | `ddl/03_stg.sql:143` |
| `STG_LN_BALANCE` | `ACCRUED_INT` | 未収利息（円） | 定義 | `ddl/03_stg.sql:144` |
| `STG_LN_BALANCE` | `LAST_REPAY_YMD` | 最終入金日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:145` |
| `STG_LN_BALANCE` | `NEXT_DUE_YMD` | 次回約定日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:146` |
| `STG_LN_REPAY_SCHED` | `PROC_DATE` | 処理日 | 定義 | `ddl/03_stg.sql:159` |
| `STG_LN_REPAY_SCHED` | `LOAD_SEQ` | 取込レコード番号 | 定義 | `ddl/03_stg.sql:160` |
| `STG_LN_REPAY_SCHED` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/03_stg.sql:161` |
| `STG_LN_REPAY_SCHED` | `SCHED_NO` | 回次 | 定義 | `ddl/03_stg.sql:162` |
| `STG_LN_REPAY_SCHED` | `DUE_YMD` | 約定日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:163` |
| `STG_LN_REPAY_SCHED` | `SCHED_PRINCIPAL` | 約定元金（円） | 定義 | `ddl/03_stg.sql:164` |
| `STG_LN_REPAY_SCHED` | `SCHED_INTEREST` | 約定利息（円） | 定義 | `ddl/03_stg.sql:165` |
| `STG_LN_REPAY_SCHED` | `UPD_YMD` | 更新日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:166` |
| `STG_LN_REPAY_RESULT` | `PROC_DATE` | 処理日 | 定義 | `ddl/03_stg.sql:181` |
| `STG_LN_REPAY_RESULT` | `LOAD_SEQ` | 取込レコード番号 | 定義 | `ddl/03_stg.sql:182` |
| `STG_LN_REPAY_RESULT` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/03_stg.sql:183` |
| `STG_LN_REPAY_RESULT` | `SCHED_NO` | 回次 | 定義 | `ddl/03_stg.sql:184` |
| `STG_LN_REPAY_RESULT` | `PAY_YMD` | 入金日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:185` |
| `STG_LN_REPAY_RESULT` | `TXN_SEQ` | 取引通番 | 定義 | `ddl/03_stg.sql:186` |
| `STG_LN_REPAY_RESULT` | `PAY_PRINCIPAL` | 入金元金（円） | 定義 | `ddl/03_stg.sql:187` |
| `STG_LN_REPAY_RESULT` | `PAY_INTEREST` | 入金利息（円） | 定義 | `ddl/03_stg.sql:188` |
| `STG_LN_REPAY_RESULT` | `PAY_PENALTY` | 入金損害金（円） | 定義 | `ddl/03_stg.sql:189` |
| `STG_LN_REPAY_RESULT` | `PAY_ACC_NO` | 引落口座番号 | 定義 | `ddl/03_stg.sql:190` |
| `STG_LN_COLLATERAL` | `PROC_DATE` | 処理日 | 定義 | `ddl/03_stg.sql:206` |
| `STG_LN_COLLATERAL` | `LOAD_SEQ` | 取込レコード番号 | 定義 | `ddl/03_stg.sql:207` |
| `STG_LN_COLLATERAL` | `COLLATERAL_NO` | 担保番号 | 定義 | `ddl/03_stg.sql:208` |
| `STG_LN_COLLATERAL` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/03_stg.sql:209` |
| `STG_LN_COLLATERAL` | `CUST_NO` | 顧客番号 | 定義 | `ddl/03_stg.sql:210` |
| `STG_LN_COLLATERAL` | `COLLATERAL_TYPE_CD` | 担保種類コード | 定義 | `ddl/03_stg.sql:211` |
| `STG_LN_COLLATERAL` | `APPRAISAL_AMT` | 評価額（円） | 定義 | `ddl/03_stg.sql:212` |
| `STG_LN_COLLATERAL` | `APPRAISAL_YMD` | 評価日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:213` |
| `STG_LN_COLLATERAL` | `PRIORITY_RANK` | 順位 | 定義 | `ddl/03_stg.sql:214` |
| `STG_LN_COLLATERAL` | `SENIOR_CLAIM_AMT` | 先順位債権額（円） | 定義 | `ddl/03_stg.sql:215` |
| `STG_LN_COLLATERAL` | `LOCATION` | 物件所在地 | 定義 | `ddl/03_stg.sql:216` |
| `STG_LN_GUARANTEE` | `PROC_DATE` | 処理日 | 定義 | `ddl/03_stg.sql:232` |
| `STG_LN_GUARANTEE` | `LOAD_SEQ` | 取込レコード番号 | 定義 | `ddl/03_stg.sql:233` |
| `STG_LN_GUARANTEE` | `GUARANTEE_NO` | 保証番号 | 定義 | `ddl/03_stg.sql:234` |
| `STG_LN_GUARANTEE` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/03_stg.sql:235` |
| `STG_LN_GUARANTEE` | `GUARANTOR_KBN` | 保証人区分（1:保証会社 2:個人 3:法人） | 定義 | `ddl/03_stg.sql:236` |
| `STG_LN_GUARANTEE` | `GUARANTOR_CUST_NO` | 保証人顧客番号 | 定義 | `ddl/03_stg.sql:237` |
| `STG_LN_GUARANTEE` | `GUARANTOR_NAME` | 保証人氏名・名称 | 定義 | `ddl/03_stg.sql:238` |
| `STG_LN_GUARANTEE` | `GUARANTEE_AMT` | 保証金額（円） | 定義 | `ddl/03_stg.sql:239` |
| `STG_LN_GUARANTEE` | `GUARANTEE_CO_CD` | 保証会社コード | 定義 | `ddl/03_stg.sql:240` |
| `STG_LN_GUARANTEE` | `EFF_FROM_YMD` | 保証開始日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:241` |
| `STG_LN_GUARANTEE` | `EFF_TO_YMD` | 保証終了日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:242` |
| `STG_ACC_BALANCE` | `PROC_DATE` | 処理日 | 定義 | `ddl/03_stg.sql:257` |
| `STG_ACC_BALANCE` | `LOAD_SEQ` | 取込レコード番号 | 定義 | `ddl/03_stg.sql:258` |
| `STG_ACC_BALANCE` | `ACC_NO` | 口座番号（店番＋科目＋口座） | 定義 | `ddl/03_stg.sql:259` |
| `STG_ACC_BALANCE` | `BRANCH_CD` | 店番 | 定義 | `ddl/03_stg.sql:260` |
| `STG_ACC_BALANCE` | `SUBJECT_CD` | 科目コード（01:普通 02:当座 03:定期 04:貯蓄） | 定義 | `ddl/03_stg.sql:261` |
| `STG_ACC_BALANCE` | `CUST_NO` | 顧客番号 | 定義 | `ddl/03_stg.sql:262` |
| `STG_ACC_BALANCE` | `BALANCE` | 残高（円） | 定義 | `ddl/03_stg.sql:263` |
| `STG_ACC_BALANCE` | `OPEN_YMD` | 開設日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:264` |
| `STG_ACC_BALANCE` | `CLOSE_YMD` | 解約日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:265` |
| `STG_ACC_BALANCE` | `DORMANT_FLG` | 睡眠フラグ | 定義 | `ddl/03_stg.sql:266` |
| `STG_ACC_TXN` | `PROC_DATE` | 処理日 | 定義 | `ddl/03_stg.sql:282` |
| `STG_ACC_TXN` | `LOAD_SEQ` | 取込レコード番号 | 定義 | `ddl/03_stg.sql:283` |
| `STG_ACC_TXN` | `ACC_NO` | 口座番号 | 定義 | `ddl/03_stg.sql:284` |
| `STG_ACC_TXN` | `TXN_YMD` | 取引日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:285` |
| `STG_ACC_TXN` | `TXN_SEQ` | 取引通番 | 定義 | `ddl/03_stg.sql:286` |
| `STG_ACC_TXN` | `DR_CR_KBN` | 入出金区分（1:入金 2:出金） | 定義 | `ddl/03_stg.sql:287` |
| `STG_ACC_TXN` | `TXN_AMT` | 取引金額（円） | 定義 | `ddl/03_stg.sql:288` |
| `STG_ACC_TXN` | `BALANCE_AFTER` | 取引後残高（円） | 定義 | `ddl/03_stg.sql:289` |
| `STG_ACC_TXN` | `TXN_CD` | 取引コード | 定義 | `ddl/03_stg.sql:290` |
| `STG_ACC_TXN` | `COUNTERPARTY_NAME` | 相手先名 | 定義 | `ddl/03_stg.sql:291` |
| `STG_ACC_TXN` | `MEMO` | 摘要 | 定義 | `ddl/03_stg.sql:292` |
| `STG_SIN_RATING_EXT` | `CUST_NO` | 顧客番号 | コメント | `ddl/03_stg.sql:295` |
| `STG_SIN_RATING_EXT` | `BASE_YM` | 基準年月（YYYYMM） | コメント | `ddl/03_stg.sql:296` |
| `STG_SIN_RATING_EXT` | `OBLIGOR_CLASS` | 債務者区分 | コメント | `ddl/03_stg.sql:297` |
| `STG_SIN_RATING_EXT` | `PREV_OBLIGOR_CLASS` | 前回債務者区分 | コメント | `ddl/03_stg.sql:298` |
| `STG_SIN_RATING_EXT` | `ASSESS_YMD` | 査定日（YYYYMMDD） | コメント | `ddl/03_stg.sql:299` |
| `STG_SIN_RATING_EXT` | `ASSESSOR_ID` | 査定者ID | コメント | `ddl/03_stg.sql:300` |
| `STG_SIN_RATING_EXT` | `RESTRUCT_KBN` | 条件緩和区分 | コメント | `ddl/03_stg.sql:301` |
| `STG_SIN_RATING_EXT` | `REMARKS` | 備考 | コメント | `ddl/03_stg.sql:302` |
| `STG_SIN_RATING` | `PROC_DATE` | 処理日 | 定義 | `ddl/03_stg.sql:342` |
| `STG_SIN_RATING` | `LOAD_SEQ` | 取込レコード番号 | 定義 | `ddl/03_stg.sql:343` |
| `STG_SIN_RATING` | `CUST_NO` | 顧客番号 | 定義 | `ddl/03_stg.sql:344` |
| `STG_SIN_RATING` | `BASE_YM` | 基準年月（YYYYMM） | 定義 | `ddl/03_stg.sql:345` |
| `STG_SIN_RATING` | `OBLIGOR_CLASS` | 債務者区分 | 定義 | `ddl/03_stg.sql:346` |
| `STG_SIN_RATING` | `PREV_OBLIGOR_CLASS` | 前回債務者区分 | 定義 | `ddl/03_stg.sql:347` |
| `STG_SIN_RATING` | `ASSESS_YMD` | 査定日（YYYYMMDD） | 定義 | `ddl/03_stg.sql:348` |
| `STG_SIN_RATING` | `ASSESSOR_ID` | 査定者ID | 定義 | `ddl/03_stg.sql:349` |
| `STG_SIN_RATING` | `RESTRUCT_KBN` | 条件緩和区分 | 定義 | `ddl/03_stg.sql:350` |
| `STG_SIN_RATING` | `REMARKS` | 備考 | 定義 | `ddl/03_stg.sql:351` |
| `DWH_CUSTOMER` | `CUST_NO` | 顧客番号 | 定義 | `ddl/04_dwh.sql:34` |
| `DWH_CUSTOMER` | `EFF_FROM` | 有効開始日 | 定義 | `ddl/04_dwh.sql:35` |
| `DWH_CUSTOMER` | `EFF_TO` | 有効終了日（現在の行は 9999-12-31） | 定義 | `ddl/04_dwh.sql:36` |
| `DWH_CUSTOMER` | `CURRENT_FLG` | 現在フラグ（1:現在） | 定義 | `ddl/04_dwh.sql:37` |
| `DWH_CUSTOMER` | `CUST_KBN` | 個人法人区分 | 定義 | `ddl/04_dwh.sql:38` |
| `DWH_CUSTOMER` | `CUST_NAME_KANJI` | 氏名・名称（漢字） | 定義 | `ddl/04_dwh.sql:39` |
| `DWH_CUSTOMER` | `CUST_NAME_KANA` | 氏名・名称（カナ） | 定義 | `ddl/04_dwh.sql:40` |
| `DWH_CUSTOMER` | `BIRTH_DATE` | 生年月日・設立日 | 定義 | `ddl/04_dwh.sql:41` |
| `DWH_CUSTOMER` | `GENDER_CD` | 性別コード | 定義 | `ddl/04_dwh.sql:42` |
| `DWH_CUSTOMER` | `INDUSTRY_CD` | 業種コード | 定義 | `ddl/04_dwh.sql:43` |
| `DWH_CUSTOMER` | `MAIN_BRANCH_CD` | 主管店番 | 定義 | `ddl/04_dwh.sql:44` |
| `DWH_CUSTOMER` | `CORP_NO` | 法人番号 | 定義 | `ddl/04_dwh.sql:45` |
| `DWH_CUSTOMER` | `EMPLOYEE_CNT` | 従業員数 | 定義 | `ddl/04_dwh.sql:46` |
| `DWH_CUSTOMER` | `ANNUAL_SALES` | 年商（円） | 定義 | `ddl/04_dwh.sql:47` |
| `DWH_CUSTOMER` | `OPEN_DATE` | 取引開始日 | 定義 | `ddl/04_dwh.sql:48` |
| `DWH_CUSTOMER` | `DECEASED_FLG` | 死亡・解散フラグ | 定義 | `ddl/04_dwh.sql:49` |
| `DWH_CUSTOMER` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:50` |
| `DWH_CUSTOMER` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:51` |
| `DWH_CUSTOMER` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:52` |
| `DWH_CUSTOMER` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:53` |
| `DWH_CUSTOMER_CONTACT` | `CUST_NO` | 顧客番号 | 定義 | `ddl/04_dwh.sql:73` |
| `DWH_CUSTOMER_CONTACT` | `ADDR_SEQ` | 住所連番（1:主たる住所） | 定義 | `ddl/04_dwh.sql:74` |
| `DWH_CUSTOMER_CONTACT` | `ZIP_CD` | 郵便番号 | 定義 | `ddl/04_dwh.sql:75` |
| `DWH_CUSTOMER_CONTACT` | `PREFECTURE_CD` | 都道府県コード | 定義 | `ddl/04_dwh.sql:76` |
| `DWH_CUSTOMER_CONTACT` | `ADDRESS1` | 住所1 | 定義 | `ddl/04_dwh.sql:77` |
| `DWH_CUSTOMER_CONTACT` | `ADDRESS2` | 住所2 | 定義 | `ddl/04_dwh.sql:78` |
| `DWH_CUSTOMER_CONTACT` | `TEL_NO` | 電話番号 | 定義 | `ddl/04_dwh.sql:79` |
| `DWH_CUSTOMER_CONTACT` | `MOBILE_NO` | 携帯電話番号 | 定義 | `ddl/04_dwh.sql:80` |
| `DWH_CUSTOMER_CONTACT` | `EMAIL` | メールアドレス | 定義 | `ddl/04_dwh.sql:81` |
| `DWH_CUSTOMER_CONTACT` | `WORKPLACE_NAME` | 勤務先名 | 定義 | `ddl/04_dwh.sql:82` |
| `DWH_CUSTOMER_CONTACT` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:83` |
| `DWH_CUSTOMER_CONTACT` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:84` |
| `DWH_CUSTOMER_CONTACT` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:85` |
| `DWH_CUSTOMER_CONTACT` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:86` |
| `DWH_CREDIT_GROUP` | `GROUP_CD` | グループコード | 定義 | `ddl/04_dwh.sql:103` |
| `DWH_CREDIT_GROUP` | `CUST_NO` | 顧客番号 | 定義 | `ddl/04_dwh.sql:104` |
| `DWH_CREDIT_GROUP` | `EFF_FROM` | 有効開始日 | 定義 | `ddl/04_dwh.sql:105` |
| `DWH_CREDIT_GROUP` | `EFF_TO` | 有効終了日（無期限は 9999-12-31） | 定義 | `ddl/04_dwh.sql:106` |
| `DWH_CREDIT_GROUP` | `GROUP_NAME` | グループ名 | 定義 | `ddl/04_dwh.sql:107` |
| `DWH_CREDIT_GROUP` | `ROLE_KBN` | 親子区分 | 定義 | `ddl/04_dwh.sql:108` |
| `DWH_CREDIT_GROUP` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:109` |
| `DWH_CREDIT_GROUP` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:110` |
| `DWH_CREDIT_GROUP` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:111` |
| `DWH_CREDIT_GROUP` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:112` |
| `DWH_LOAN_CONTRACT` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/04_dwh.sql:139` |
| `DWH_LOAN_CONTRACT` | `CUST_NO` | 顧客番号 | 定義 | `ddl/04_dwh.sql:140` |
| `DWH_LOAN_CONTRACT` | `BRANCH_CD` | 取扱店番 | 定義 | `ddl/04_dwh.sql:141` |
| `DWH_LOAN_CONTRACT` | `PRODUCT_CD` | 融資商品コード | 定義 | `ddl/04_dwh.sql:142` |
| `DWH_LOAN_CONTRACT` | `CONTRACT_DATE` | 契約日 | 定義 | `ddl/04_dwh.sql:143` |
| `DWH_LOAN_CONTRACT` | `MATURITY_DATE` | 最終期日 | 定義 | `ddl/04_dwh.sql:144` |
| `DWH_LOAN_CONTRACT` | `CONTRACT_AMT` | 契約金額（円） | 定義 | `ddl/04_dwh.sql:145` |
| `DWH_LOAN_CONTRACT` | `RATE` | 適用金利（%） | 定義 | `ddl/04_dwh.sql:146` |
| `DWH_LOAN_CONTRACT` | `REPAY_METHOD` | 返済方法 | 定義 | `ddl/04_dwh.sql:147` |
| `DWH_LOAN_CONTRACT` | `REPAY_DAY` | 約定返済日（31は月末） | 定義 | `ddl/04_dwh.sql:148` |
| `DWH_LOAN_CONTRACT` | `RESTRUCT_FLG` | 条件変更フラグ（1:貸出条件緩和あり） | 定義 | `ddl/04_dwh.sql:149` |
| `DWH_LOAN_CONTRACT` | `STATUS_CD` | 契約状態（10:実行中 90:完済 99:取消） | 定義 | `ddl/04_dwh.sql:150` |
| `DWH_LOAN_CONTRACT` | `CLOSE_DATE` | 完済日 | 定義 | `ddl/04_dwh.sql:151` |
| `DWH_LOAN_CONTRACT` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:152` |
| `DWH_LOAN_CONTRACT` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:153` |
| `DWH_LOAN_CONTRACT` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:154` |
| `DWH_LOAN_CONTRACT` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:155` |
| `DWH_LOAN_BALANCE_DAILY` | `BASE_DATE` | 基準日 | 定義 | `ddl/04_dwh.sql:173` |
| `DWH_LOAN_BALANCE_DAILY` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/04_dwh.sql:174` |
| `DWH_LOAN_BALANCE_DAILY` | `PRINCIPAL_BAL` | 元金残高（円） | 定義 | `ddl/04_dwh.sql:175` |
| `DWH_LOAN_BALANCE_DAILY` | `ACCRUED_INT` | 未収利息（円） | 定義 | `ddl/04_dwh.sql:176` |
| `DWH_LOAN_BALANCE_DAILY` | `LAST_REPAY_DATE` | 最終入金日 | 定義 | `ddl/04_dwh.sql:177` |
| `DWH_LOAN_BALANCE_DAILY` | `NEXT_DUE_DATE` | 次回約定日 | 定義 | `ddl/04_dwh.sql:178` |
| `DWH_LOAN_BALANCE_DAILY` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:179` |
| `DWH_LOAN_BALANCE_DAILY` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:180` |
| `DWH_LOAN_BALANCE_DAILY` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:181` |
| `DWH_LOAN_BALANCE_DAILY` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:182` |
| `DWH_LOAN_BALANCE_WK` | `BASE_DATE` | 基準日 | 定義 | `ddl/04_dwh.sql:198` |
| `DWH_LOAN_BALANCE_WK` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/04_dwh.sql:199` |
| `DWH_LOAN_BALANCE_WK` | `PRINCIPAL_BAL` | 元金残高（円） | 定義 | `ddl/04_dwh.sql:200` |
| `DWH_LOAN_BALANCE_WK` | `ACCRUED_INT` | 未収利息（円） | 定義 | `ddl/04_dwh.sql:201` |
| `DWH_LOAN_BALANCE_WK` | `LAST_REPAY_DATE` | 最終入金日 | 定義 | `ddl/04_dwh.sql:202` |
| `DWH_LOAN_BALANCE_WK` | `NEXT_DUE_DATE` | 次回約定日 | 定義 | `ddl/04_dwh.sql:203` |
| `DWH_LOAN_BALANCE_WK` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:204` |
| `DWH_LOAN_BALANCE_WK` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:205` |
| `DWH_LOAN_BALANCE_WK` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:206` |
| `DWH_LOAN_BALANCE_WK` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:207` |
| `DWH_REPAY_SCHEDULE` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/04_dwh.sql:227` |
| `DWH_REPAY_SCHEDULE` | `SCHED_NO` | 回次 | 定義 | `ddl/04_dwh.sql:228` |
| `DWH_REPAY_SCHEDULE` | `DUE_DATE` | 約定日 | 定義 | `ddl/04_dwh.sql:229` |
| `DWH_REPAY_SCHEDULE` | `SCHED_PRINCIPAL` | 約定元金（円） | 定義 | `ddl/04_dwh.sql:230` |
| `DWH_REPAY_SCHEDULE` | `SCHED_INTEREST` | 約定利息（円） | 定義 | `ddl/04_dwh.sql:231` |
| `DWH_REPAY_SCHEDULE` | `PAID_PRINCIPAL` | 入金済元金（円） | 定義 | `ddl/04_dwh.sql:232` |
| `DWH_REPAY_SCHEDULE` | `PAID_INTEREST` | 入金済利息（円） | 定義 | `ddl/04_dwh.sql:233` |
| `DWH_REPAY_SCHEDULE` | `UNPAID_AMT` | 未収額（円） | 定義 | `ddl/04_dwh.sql:234` |
| `DWH_REPAY_SCHEDULE` | `FULLY_PAID_FLG` | 完済フラグ（1:入金済） | 定義 | `ddl/04_dwh.sql:235` |
| `DWH_REPAY_SCHEDULE` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:236` |
| `DWH_REPAY_SCHEDULE` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:237` |
| `DWH_REPAY_SCHEDULE` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:238` |
| `DWH_REPAY_SCHEDULE` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:239` |
| `DWH_REPAY_RESULT` | `PAY_DATE` | 入金日 | 定義 | `ddl/04_dwh.sql:261` |
| `DWH_REPAY_RESULT` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/04_dwh.sql:262` |
| `DWH_REPAY_RESULT` | `SCHED_NO` | 回次 | 定義 | `ddl/04_dwh.sql:263` |
| `DWH_REPAY_RESULT` | `TXN_SEQ` | 取引通番 | 定義 | `ddl/04_dwh.sql:264` |
| `DWH_REPAY_RESULT` | `PAY_PRINCIPAL` | 入金元金（円） | 定義 | `ddl/04_dwh.sql:265` |
| `DWH_REPAY_RESULT` | `PAY_INTEREST` | 入金利息（円） | 定義 | `ddl/04_dwh.sql:266` |
| `DWH_REPAY_RESULT` | `PAY_PENALTY` | 入金損害金（円） | 定義 | `ddl/04_dwh.sql:267` |
| `DWH_REPAY_RESULT` | `PAY_ACC_NO` | 引落口座番号 | 定義 | `ddl/04_dwh.sql:268` |
| `DWH_REPAY_RESULT` | `PROC_DATE` | 処理日 | 定義 | `ddl/04_dwh.sql:269` |
| `DWH_REPAY_RESULT` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:270` |
| `DWH_REPAY_RESULT` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:271` |
| `DWH_REPAY_RESULT` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:272` |
| `DWH_REPAY_RESULT` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:273` |
| `DWH_DELINQUENCY_DAILY` | `BASE_DATE` | 基準日 | 定義 | `ddl/04_dwh.sql:299` |
| `DWH_DELINQUENCY_DAILY` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/04_dwh.sql:300` |
| `DWH_DELINQUENCY_DAILY` | `CUST_NO` | 顧客番号 | 定義 | `ddl/04_dwh.sql:301` |
| `DWH_DELINQUENCY_DAILY` | `BRANCH_CD` | 取扱店番 | 定義 | `ddl/04_dwh.sql:302` |
| `DWH_DELINQUENCY_DAILY` | `PRODUCT_CD` | 融資商品コード | 定義 | `ddl/04_dwh.sql:303` |
| `DWH_DELINQUENCY_DAILY` | `OLDEST_DUE_DATE` | 最も古い未収の約定日 | 定義 | `ddl/04_dwh.sql:304` |
| `DWH_DELINQUENCY_DAILY` | `DELINQ_DAYS` | 延滞日数 | 定義 | `ddl/04_dwh.sql:305` |
| `DWH_DELINQUENCY_DAILY` | `DELINQ_MONTHS` | 延滞月数 | 定義 | `ddl/04_dwh.sql:306` |
| `DWH_DELINQUENCY_DAILY` | `DELINQ_CLASS` | 延滞区分 | 定義 | `ddl/04_dwh.sql:307` |
| `DWH_DELINQUENCY_DAILY` | `UNPAID_PRINCIPAL` | 未収元金（円） | 定義 | `ddl/04_dwh.sql:308` |
| `DWH_DELINQUENCY_DAILY` | `UNPAID_INTEREST` | 未収利息（円） | 定義 | `ddl/04_dwh.sql:309` |
| `DWH_DELINQUENCY_DAILY` | `DELINQ_3M_FLG` | 三月以上延滞フラグ（1:該当） | 定義 | `ddl/04_dwh.sql:310` |
| `DWH_DELINQUENCY_DAILY` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:311` |
| `DWH_DELINQUENCY_DAILY` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:312` |
| `DWH_DELINQUENCY_DAILY` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:313` |
| `DWH_DELINQUENCY_DAILY` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:314` |
| `DWH_DELINQ_HISTORY` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/04_dwh.sql:330` |
| `DWH_DELINQ_HISTORY` | `DELINQ_START_DATE` | 延滞開始日 | 定義 | `ddl/04_dwh.sql:331` |
| `DWH_DELINQ_HISTORY` | `DELINQ_END_DATE` | 延滞解消日（継続中は NULL） | 定義 | `ddl/04_dwh.sql:332` |
| `DWH_DELINQ_HISTORY` | `MAX_DELINQ_DAYS` | 最大延滞日数 | 定義 | `ddl/04_dwh.sql:333` |
| `DWH_DELINQ_HISTORY` | `MAX_DELINQ_CLASS` | 最大延滞区分 | 定義 | `ddl/04_dwh.sql:334` |
| `DWH_DELINQ_HISTORY` | `CURE_KBN` | 解消区分（1:入金 2:条件変更 3:償却 4:完済） | 定義 | `ddl/04_dwh.sql:335` |
| `DWH_DELINQ_HISTORY` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:336` |
| `DWH_DELINQ_HISTORY` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:337` |
| `DWH_DELINQ_HISTORY` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:338` |
| `DWH_DELINQ_HISTORY` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:339` |
| `DWH_COLLATERAL` | `COLLATERAL_NO` | 担保番号 | 定義 | `ddl/04_dwh.sql:360` |
| `DWH_COLLATERAL` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/04_dwh.sql:361` |
| `DWH_COLLATERAL` | `CUST_NO` | 顧客番号 | 定義 | `ddl/04_dwh.sql:362` |
| `DWH_COLLATERAL` | `COLLATERAL_TYPE_CD` | 担保種類コード | 定義 | `ddl/04_dwh.sql:363` |
| `DWH_COLLATERAL` | `APPRAISAL_AMT` | 評価額（円） | 定義 | `ddl/04_dwh.sql:364` |
| `DWH_COLLATERAL` | `APPRAISAL_DATE` | 評価日 | 定義 | `ddl/04_dwh.sql:365` |
| `DWH_COLLATERAL` | `PRIORITY_RANK` | 順位 | 定義 | `ddl/04_dwh.sql:366` |
| `DWH_COLLATERAL` | `SENIOR_CLAIM_AMT` | 先順位債権額（円） | 定義 | `ddl/04_dwh.sql:367` |
| `DWH_COLLATERAL` | `LOCATION` | 物件所在地 | 定義 | `ddl/04_dwh.sql:368` |
| `DWH_COLLATERAL` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:369` |
| `DWH_COLLATERAL` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:370` |
| `DWH_COLLATERAL` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:371` |
| `DWH_COLLATERAL` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:372` |
| `DWH_GUARANTEE` | `GUARANTEE_NO` | 保証番号 | 定義 | `ddl/04_dwh.sql:392` |
| `DWH_GUARANTEE` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/04_dwh.sql:393` |
| `DWH_GUARANTEE` | `GUARANTOR_KBN` | 保証人区分（1:保証会社 2:個人 3:法人） | 定義 | `ddl/04_dwh.sql:394` |
| `DWH_GUARANTEE` | `GUARANTOR_CUST_NO` | 保証人顧客番号 | 定義 | `ddl/04_dwh.sql:395` |
| `DWH_GUARANTEE` | `GUARANTOR_NAME` | 保証人氏名・名称 | 定義 | `ddl/04_dwh.sql:396` |
| `DWH_GUARANTEE` | `GUARANTEE_AMT` | 保証金額（円） | 定義 | `ddl/04_dwh.sql:397` |
| `DWH_GUARANTEE` | `GUARANTEE_CO_CD` | 保証会社コード | 定義 | `ddl/04_dwh.sql:398` |
| `DWH_GUARANTEE` | `EFF_FROM` | 保証開始日 | 定義 | `ddl/04_dwh.sql:399` |
| `DWH_GUARANTEE` | `EFF_TO` | 保証終了日 | 定義 | `ddl/04_dwh.sql:400` |
| `DWH_GUARANTEE` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:401` |
| `DWH_GUARANTEE` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:402` |
| `DWH_GUARANTEE` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:403` |
| `DWH_GUARANTEE` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:404` |
| `DWH_DEPOSIT_BALANCE` | `BASE_DATE` | 基準日 | 定義 | `ddl/04_dwh.sql:424` |
| `DWH_DEPOSIT_BALANCE` | `ACC_NO` | 口座番号 | 定義 | `ddl/04_dwh.sql:425` |
| `DWH_DEPOSIT_BALANCE` | `BRANCH_CD` | 店番 | 定義 | `ddl/04_dwh.sql:426` |
| `DWH_DEPOSIT_BALANCE` | `SUBJECT_CD` | 科目コード | 定義 | `ddl/04_dwh.sql:427` |
| `DWH_DEPOSIT_BALANCE` | `CUST_NO` | 顧客番号 | 定義 | `ddl/04_dwh.sql:428` |
| `DWH_DEPOSIT_BALANCE` | `BALANCE` | 残高（円） | 定義 | `ddl/04_dwh.sql:429` |
| `DWH_DEPOSIT_BALANCE` | `DORMANT_FLG` | 睡眠フラグ | 定義 | `ddl/04_dwh.sql:430` |
| `DWH_DEPOSIT_BALANCE` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:431` |
| `DWH_DEPOSIT_BALANCE` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:432` |
| `DWH_DEPOSIT_BALANCE` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:433` |
| `DWH_DEPOSIT_BALANCE` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:434` |
| `DWH_DEPOSIT_TXN` | `TXN_DATE` | 取引日 | 定義 | `ddl/04_dwh.sql:455` |
| `DWH_DEPOSIT_TXN` | `ACC_NO` | 口座番号 | 定義 | `ddl/04_dwh.sql:456` |
| `DWH_DEPOSIT_TXN` | `TXN_SEQ` | 取引通番 | 定義 | `ddl/04_dwh.sql:457` |
| `DWH_DEPOSIT_TXN` | `DR_CR_KBN` | 入出金区分（1:入金 2:出金） | 定義 | `ddl/04_dwh.sql:458` |
| `DWH_DEPOSIT_TXN` | `TXN_AMT` | 取引金額（円） | 定義 | `ddl/04_dwh.sql:459` |
| `DWH_DEPOSIT_TXN` | `BALANCE_AFTER` | 取引後残高（円） | 定義 | `ddl/04_dwh.sql:460` |
| `DWH_DEPOSIT_TXN` | `TXN_CD` | 取引コード | 定義 | `ddl/04_dwh.sql:461` |
| `DWH_DEPOSIT_TXN` | `COUNTERPARTY_NAME` | 相手先名 | 定義 | `ddl/04_dwh.sql:462` |
| `DWH_DEPOSIT_TXN` | `MEMO` | 摘要 | 定義 | `ddl/04_dwh.sql:463` |
| `DWH_DEPOSIT_TXN` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:464` |
| `DWH_DEPOSIT_TXN` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:465` |
| `DWH_DEPOSIT_TXN` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:466` |
| `DWH_DEPOSIT_TXN` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:467` |
| `DWH_OBLIGOR_RATING` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/04_dwh.sql:488` |
| `DWH_OBLIGOR_RATING` | `CUST_NO` | 顧客番号 | 定義 | `ddl/04_dwh.sql:489` |
| `DWH_OBLIGOR_RATING` | `OBLIGOR_CLASS` | 債務者区分（補正後） | 定義 | `ddl/04_dwh.sql:490` |
| `DWH_OBLIGOR_RATING` | `SIN_OBLIGOR_CLASS` | 自己査定上の債務者区分 | 定義 | `ddl/04_dwh.sql:491` |
| `DWH_OBLIGOR_RATING` | `ADJUST_REASON` | 補正理由（01:三月以上延滞 02:条件緩和 03:査定なし） | 定義 | `ddl/04_dwh.sql:492` |
| `DWH_OBLIGOR_RATING` | `DELINQ_3M_FLG` | 三月以上延滞フラグ | 定義 | `ddl/04_dwh.sql:493` |
| `DWH_OBLIGOR_RATING` | `RESTRUCT_FLG` | 条件緩和フラグ | 定義 | `ddl/04_dwh.sql:494` |
| `DWH_OBLIGOR_RATING` | `ASSESS_DATE` | 査定日 | 定義 | `ddl/04_dwh.sql:495` |
| `DWH_OBLIGOR_RATING` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:496` |
| `DWH_OBLIGOR_RATING` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:497` |
| `DWH_OBLIGOR_RATING` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:498` |
| `DWH_OBLIGOR_RATING` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:499` |
| `DWH_LOAN_MONTH_END` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/04_dwh.sql:526` |
| `DWH_LOAN_MONTH_END` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/04_dwh.sql:527` |
| `DWH_LOAN_MONTH_END` | `CUST_NO` | 顧客番号 | 定義 | `ddl/04_dwh.sql:528` |
| `DWH_LOAN_MONTH_END` | `BRANCH_CD` | 取扱店番 | 定義 | `ddl/04_dwh.sql:529` |
| `DWH_LOAN_MONTH_END` | `PRODUCT_CD` | 融資商品コード | 定義 | `ddl/04_dwh.sql:530` |
| `DWH_LOAN_MONTH_END` | `CORP_INDIV_KBN` | 法人個人区分 | 定義 | `ddl/04_dwh.sql:531` |
| `DWH_LOAN_MONTH_END` | `INDUSTRY_CD` | 業種コード | 定義 | `ddl/04_dwh.sql:532` |
| `DWH_LOAN_MONTH_END` | `PRINCIPAL_BAL` | 元金残高（円） | 定義 | `ddl/04_dwh.sql:533` |
| `DWH_LOAN_MONTH_END` | `ACCRUED_INT` | 未収利息（円） | 定義 | `ddl/04_dwh.sql:534` |
| `DWH_LOAN_MONTH_END` | `RATE` | 適用金利（%） | 定義 | `ddl/04_dwh.sql:535` |
| `DWH_LOAN_MONTH_END` | `DELINQ_CLASS` | 延滞区分 | 定義 | `ddl/04_dwh.sql:536` |
| `DWH_LOAN_MONTH_END` | `DELINQ_3M_FLG` | 三月以上延滞フラグ | 定義 | `ddl/04_dwh.sql:537` |
| `DWH_LOAN_MONTH_END` | `RESTRUCT_FLG` | 条件変更フラグ | 定義 | `ddl/04_dwh.sql:538` |
| `DWH_LOAN_MONTH_END` | `NEW_LOAN_FLG` | 当月新規実行フラグ | 定義 | `ddl/04_dwh.sql:539` |
| `DWH_LOAN_MONTH_END` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:540` |
| `DWH_LOAN_MONTH_END` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:541` |
| `DWH_LOAN_MONTH_END` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:542` |
| `DWH_LOAN_MONTH_END` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:543` |
| `DWH_COLLATERAL_ALLOC` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/04_dwh.sql:561` |
| `DWH_COLLATERAL_ALLOC` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/04_dwh.sql:562` |
| `DWH_COLLATERAL_ALLOC` | `ALLOC_KBN` | 充当区分（1:担保 2:保証） | 定義 | `ddl/04_dwh.sql:563` |
| `DWH_COLLATERAL_ALLOC` | `SOURCE_NO` | 担保番号または保証番号 | 定義 | `ddl/04_dwh.sql:564` |
| `DWH_COLLATERAL_ALLOC` | `ALLOC_SEQ` | 充当順 | 定義 | `ddl/04_dwh.sql:565` |
| `DWH_COLLATERAL_ALLOC` | `ALLOC_AMT` | 充当額（円） | 定義 | `ddl/04_dwh.sql:566` |
| `DWH_COLLATERAL_ALLOC` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/04_dwh.sql:567` |
| `DWH_COLLATERAL_ALLOC` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/04_dwh.sql:568` |
| `DWH_COLLATERAL_ALLOC` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/04_dwh.sql:569` |
| `DWH_COLLATERAL_ALLOC` | `UPD_TS` | 更新日時 | 定義 | `ddl/04_dwh.sql:570` |
| `DWH_CUST_KEY_MAP` | `CUST_NO` | 顧客番号 | 定義 | `ddl/04_dwh.sql:580` |
| `DWH_CUST_KEY_MAP` | `CUST_KEY` | 顧客キー（仮名） | 定義 | `ddl/04_dwh.sql:581` |
| `DWH_CUST_KEY_MAP` | `ISSUE_DATE` | 払出日 | 定義 | `ddl/04_dwh.sql:582` |
| `MRT_DELINQ_SUMMARY_D` | `BASE_DATE` | 基準日 | 定義 | `ddl/05_mrt.sql:26` |
| `MRT_DELINQ_SUMMARY_D` | `BRANCH_CD` | 店番 | 定義 | `ddl/05_mrt.sql:27` |
| `MRT_DELINQ_SUMMARY_D` | `PRODUCT_CD` | 融資商品コード | 定義 | `ddl/05_mrt.sql:28` |
| `MRT_DELINQ_SUMMARY_D` | `DELINQ_CLASS` | 延滞区分 | 定義 | `ddl/05_mrt.sql:29` |
| `MRT_DELINQ_SUMMARY_D` | `LOAN_CNT` | 件数 | 定義 | `ddl/05_mrt.sql:30` |
| `MRT_DELINQ_SUMMARY_D` | `UNPAID_PRINCIPAL` | 未収元金（円） | 定義 | `ddl/05_mrt.sql:31` |
| `MRT_DELINQ_SUMMARY_D` | `UNPAID_INTEREST` | 未収利息（円） | 定義 | `ddl/05_mrt.sql:32` |
| `MRT_DELINQ_SUMMARY_D` | `PRINCIPAL_BAL` | 元金残高（円） | 定義 | `ddl/05_mrt.sql:33` |
| `MRT_DELINQ_SUMMARY_D` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/05_mrt.sql:34` |
| `MRT_DELINQ_SUMMARY_D` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/05_mrt.sql:35` |
| `MRT_DELINQ_SUMMARY_D` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/05_mrt.sql:36` |
| `MRT_DELINQ_SUMMARY_D` | `UPD_TS` | 更新日時 | 定義 | `ddl/05_mrt.sql:37` |
| `MRT_DELINQ_SUMMARY_M` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/05_mrt.sql:55` |
| `MRT_DELINQ_SUMMARY_M` | `BRANCH_CD` | 店番 | 定義 | `ddl/05_mrt.sql:56` |
| `MRT_DELINQ_SUMMARY_M` | `PRODUCT_CD` | 融資商品コード | 定義 | `ddl/05_mrt.sql:57` |
| `MRT_DELINQ_SUMMARY_M` | `DELINQ_CLASS` | 延滞区分 | 定義 | `ddl/05_mrt.sql:58` |
| `MRT_DELINQ_SUMMARY_M` | `LOAN_CNT` | 件数 | 定義 | `ddl/05_mrt.sql:59` |
| `MRT_DELINQ_SUMMARY_M` | `PRINCIPAL_BAL` | 元金残高（円） | 定義 | `ddl/05_mrt.sql:60` |
| `MRT_DELINQ_SUMMARY_M` | `NEW_DELINQ_CNT` | 当月新規延滞件数 | 定義 | `ddl/05_mrt.sql:61` |
| `MRT_DELINQ_SUMMARY_M` | `CURED_CNT` | 当月解消件数 | 定義 | `ddl/05_mrt.sql:62` |
| `MRT_DELINQ_SUMMARY_M` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/05_mrt.sql:63` |
| `MRT_DELINQ_SUMMARY_M` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/05_mrt.sql:64` |
| `MRT_DELINQ_SUMMARY_M` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/05_mrt.sql:65` |
| `MRT_DELINQ_SUMMARY_M` | `UPD_TS` | 更新日時 | 定義 | `ddl/05_mrt.sql:66` |
| `MRT_LOAN_PORTFOLIO_M` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/05_mrt.sql:84` |
| `MRT_LOAN_PORTFOLIO_M` | `BRANCH_CD` | 店番 | 定義 | `ddl/05_mrt.sql:85` |
| `MRT_LOAN_PORTFOLIO_M` | `PRODUCT_CD` | 融資商品コード | 定義 | `ddl/05_mrt.sql:86` |
| `MRT_LOAN_PORTFOLIO_M` | `CORP_INDIV_KBN` | 法人個人区分 | 定義 | `ddl/05_mrt.sql:87` |
| `MRT_LOAN_PORTFOLIO_M` | `LOAN_CNT` | 件数 | 定義 | `ddl/05_mrt.sql:88` |
| `MRT_LOAN_PORTFOLIO_M` | `PRINCIPAL_BAL` | 元金残高（円） | 定義 | `ddl/05_mrt.sql:89` |
| `MRT_LOAN_PORTFOLIO_M` | `AVG_RATE` | 残高加重平均金利（%） | 定義 | `ddl/05_mrt.sql:90` |
| `MRT_LOAN_PORTFOLIO_M` | `NEW_LOAN_AMT` | 当月新規実行額（円） | 定義 | `ddl/05_mrt.sql:91` |
| `MRT_LOAN_PORTFOLIO_M` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/05_mrt.sql:92` |
| `MRT_LOAN_PORTFOLIO_M` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/05_mrt.sql:93` |
| `MRT_LOAN_PORTFOLIO_M` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/05_mrt.sql:94` |
| `MRT_LOAN_PORTFOLIO_M` | `UPD_TS` | 更新日時 | 定義 | `ddl/05_mrt.sql:95` |
| `MRT_PROVISION_BASE_M` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/05_mrt.sql:115` |
| `MRT_PROVISION_BASE_M` | `CUST_NO` | 顧客番号 | 定義 | `ddl/05_mrt.sql:116` |
| `MRT_PROVISION_BASE_M` | `OBLIGOR_CLASS` | 債務者区分 | 定義 | `ddl/05_mrt.sql:117` |
| `MRT_PROVISION_BASE_M` | `LOAN_BAL` | 債権額（円） | 定義 | `ddl/05_mrt.sql:118` |
| `MRT_PROVISION_BASE_M` | `SECURED_AMT` | 保全額（円） | 定義 | `ddl/05_mrt.sql:119` |
| `MRT_PROVISION_BASE_M` | `UNSECURED_AMT` | 未保全額（円） | 定義 | `ddl/05_mrt.sql:120` |
| `MRT_PROVISION_BASE_M` | `PROVISION_RATE` | 適用引当率 | 定義 | `ddl/05_mrt.sql:121` |
| `MRT_PROVISION_BASE_M` | `PROVISION_AMT` | 引当額（円） | 定義 | `ddl/05_mrt.sql:122` |
| `MRT_PROVISION_BASE_M` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/05_mrt.sql:123` |
| `MRT_PROVISION_BASE_M` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/05_mrt.sql:124` |
| `MRT_PROVISION_BASE_M` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/05_mrt.sql:125` |
| `MRT_PROVISION_BASE_M` | `UPD_TS` | 更新日時 | 定義 | `ddl/05_mrt.sql:126` |
| `MRT_OBLIGOR_MIGRATION_M` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/05_mrt.sql:141` |
| `MRT_OBLIGOR_MIGRATION_M` | `FROM_CLASS` | 前月の債務者区分（新規は 00） | 定義 | `ddl/05_mrt.sql:142` |
| `MRT_OBLIGOR_MIGRATION_M` | `TO_CLASS` | 当月の債務者区分（解消は 99） | 定義 | `ddl/05_mrt.sql:143` |
| `MRT_OBLIGOR_MIGRATION_M` | `CUST_CNT` | 先数 | 定義 | `ddl/05_mrt.sql:144` |
| `MRT_OBLIGOR_MIGRATION_M` | `LOAN_BAL` | 当月債権額（円） | 定義 | `ddl/05_mrt.sql:145` |
| `MRT_OBLIGOR_MIGRATION_M` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/05_mrt.sql:146` |
| `MRT_OBLIGOR_MIGRATION_M` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/05_mrt.sql:147` |
| `MRT_OBLIGOR_MIGRATION_M` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/05_mrt.sql:148` |
| `MRT_OBLIGOR_MIGRATION_M` | `UPD_TS` | 更新日時 | 定義 | `ddl/05_mrt.sql:149` |
| `MRT_INDUSTRY_EXPOSURE_M` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/05_mrt.sql:165` |
| `MRT_INDUSTRY_EXPOSURE_M` | `REPORT_INDUSTRY_CD` | 報告用業種区分 | 定義 | `ddl/05_mrt.sql:166` |
| `MRT_INDUSTRY_EXPOSURE_M` | `CORP_INDIV_KBN` | 法人個人区分 | 定義 | `ddl/05_mrt.sql:167` |
| `MRT_INDUSTRY_EXPOSURE_M` | `CUST_CNT` | 先数 | 定義 | `ddl/05_mrt.sql:168` |
| `MRT_INDUSTRY_EXPOSURE_M` | `LOAN_CNT` | 件数 | 定義 | `ddl/05_mrt.sql:169` |
| `MRT_INDUSTRY_EXPOSURE_M` | `PRINCIPAL_BAL` | 元金残高（円） | 定義 | `ddl/05_mrt.sql:170` |
| `MRT_INDUSTRY_EXPOSURE_M` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/05_mrt.sql:171` |
| `MRT_INDUSTRY_EXPOSURE_M` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/05_mrt.sql:172` |
| `MRT_INDUSTRY_EXPOSURE_M` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/05_mrt.sql:173` |
| `MRT_INDUSTRY_EXPOSURE_M` | `UPD_TS` | 更新日時 | 定義 | `ddl/05_mrt.sql:174` |
| `MRT_LARGE_EXPOSURE_M` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/05_mrt.sql:191` |
| `MRT_LARGE_EXPOSURE_M` | `GROUP_CD` | グループコード | 定義 | `ddl/05_mrt.sql:192` |
| `MRT_LARGE_EXPOSURE_M` | `CUST_CNT` | 構成先数 | 定義 | `ddl/05_mrt.sql:193` |
| `MRT_LARGE_EXPOSURE_M` | `LOAN_BAL` | 貸出残高（円） | 定義 | `ddl/05_mrt.sql:194` |
| `MRT_LARGE_EXPOSURE_M` | `GUARANTEE_BAL` | 保証会社保証額（円） | 定義 | `ddl/05_mrt.sql:195` |
| `MRT_LARGE_EXPOSURE_M` | `EXPOSURE_AMT` | 与信額（円） | 定義 | `ddl/05_mrt.sql:196` |
| `MRT_LARGE_EXPOSURE_M` | `CAPITAL_RATIO` | 自己資本に対する比率（%） | 定義 | `ddl/05_mrt.sql:197` |
| `MRT_LARGE_EXPOSURE_M` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/05_mrt.sql:198` |
| `MRT_LARGE_EXPOSURE_M` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/05_mrt.sql:199` |
| `MRT_LARGE_EXPOSURE_M` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/05_mrt.sql:200` |
| `MRT_LARGE_EXPOSURE_M` | `UPD_TS` | 更新日時 | 定義 | `ddl/05_mrt.sql:201` |
| `MRT_BRANCH_KPI_M` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/05_mrt.sql:219` |
| `MRT_BRANCH_KPI_M` | `BRANCH_CD` | 店番 | 定義 | `ddl/05_mrt.sql:220` |
| `MRT_BRANCH_KPI_M` | `LOAN_CNT` | 貸出件数 | 定義 | `ddl/05_mrt.sql:221` |
| `MRT_BRANCH_KPI_M` | `LOAN_BAL` | 貸出残高（円） | 定義 | `ddl/05_mrt.sql:222` |
| `MRT_BRANCH_KPI_M` | `DELINQ_CNT` | 延滞件数 | 定義 | `ddl/05_mrt.sql:223` |
| `MRT_BRANCH_KPI_M` | `DELINQ_RATE` | 延滞率（%、件数ベース） | 定義 | `ddl/05_mrt.sql:224` |
| `MRT_BRANCH_KPI_M` | `NEW_LOAN_AMT` | 当月新規実行額（円） | 定義 | `ddl/05_mrt.sql:225` |
| `MRT_BRANCH_KPI_M` | `DEPOSIT_BAL` | 預金残高（円） | 定義 | `ddl/05_mrt.sql:226` |
| `MRT_BRANCH_KPI_M` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/05_mrt.sql:227` |
| `MRT_BRANCH_KPI_M` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/05_mrt.sql:228` |
| `MRT_BRANCH_KPI_M` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/05_mrt.sql:229` |
| `MRT_BRANCH_KPI_M` | `UPD_TS` | 更新日時 | 定義 | `ddl/05_mrt.sql:230` |
| `MRT_CUSTOMER_EXPOSURE` | `BASE_DATE` | 基準日 | 定義 | `ddl/05_mrt.sql:247` |
| `MRT_CUSTOMER_EXPOSURE` | `CUST_NO` | 顧客番号 | 定義 | `ddl/05_mrt.sql:248` |
| `MRT_CUSTOMER_EXPOSURE` | `LOAN_CNT` | 貸出件数 | 定義 | `ddl/05_mrt.sql:249` |
| `MRT_CUSTOMER_EXPOSURE` | `PRINCIPAL_BAL` | 貸出元金残高（円） | 定義 | `ddl/05_mrt.sql:250` |
| `MRT_CUSTOMER_EXPOSURE` | `DEPOSIT_BAL` | 預金残高（円） | 定義 | `ddl/05_mrt.sql:251` |
| `MRT_CUSTOMER_EXPOSURE` | `NET_EXPOSURE` | 預貸相殺後残高（円） | 定義 | `ddl/05_mrt.sql:252` |
| `MRT_CUSTOMER_EXPOSURE` | `MAX_DELINQ_DAYS` | 最大延滞日数 | 定義 | `ddl/05_mrt.sql:253` |
| `MRT_CUSTOMER_EXPOSURE` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/05_mrt.sql:254` |
| `MRT_CUSTOMER_EXPOSURE` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/05_mrt.sql:255` |
| `MRT_CUSTOMER_EXPOSURE` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/05_mrt.sql:256` |
| `MRT_CUSTOMER_EXPOSURE` | `UPD_TS` | 更新日時 | 定義 | `ddl/05_mrt.sql:257` |
| `MRT_COLLECTION_LIST` | `BASE_DATE` | 基準日 | 定義 | `ddl/05_mrt.sql:277` |
| `MRT_COLLECTION_LIST` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/05_mrt.sql:278` |
| `MRT_COLLECTION_LIST` | `CUST_NO` | 顧客番号 | 定義 | `ddl/05_mrt.sql:279` |
| `MRT_COLLECTION_LIST` | `BRANCH_CD` | 取扱店番 | 定義 | `ddl/05_mrt.sql:280` |
| `MRT_COLLECTION_LIST` | `OLDEST_DUE_DATE` | 最も古い未収の約定日 | 定義 | `ddl/05_mrt.sql:281` |
| `MRT_COLLECTION_LIST` | `DELINQ_DAYS` | 延滞日数 | 定義 | `ddl/05_mrt.sql:282` |
| `MRT_COLLECTION_LIST` | `UNPAID_AMT` | 未収額（円） | 定義 | `ddl/05_mrt.sql:283` |
| `MRT_COLLECTION_LIST` | `COLLECTION_STAGE` | 督促段階（1:電話 2:文書 3:訪問 4:本部移管） | 定義 | `ddl/05_mrt.sql:284` |
| `MRT_COLLECTION_LIST` | `PAY_ACC_NO` | 引落口座番号 | 定義 | `ddl/05_mrt.sql:285` |
| `MRT_COLLECTION_LIST` | `DEPOSIT_BAL` | 引落口座残高（円） | 定義 | `ddl/05_mrt.sql:286` |
| `MRT_COLLECTION_LIST` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/05_mrt.sql:287` |
| `MRT_COLLECTION_LIST` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/05_mrt.sql:288` |
| `MRT_COLLECTION_LIST` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/05_mrt.sql:289` |
| `MRT_COLLECTION_LIST` | `UPD_TS` | 更新日時 | 定義 | `ddl/05_mrt.sql:290` |
| `MRT_CUSTOMER_MSK` | `CUST_KEY` | 顧客キー（仮名） | 定義 | `ddl/05_mrt.sql:310` |
| `MRT_CUSTOMER_MSK` | `CUST_KBN` | 個人法人区分 | 定義 | `ddl/05_mrt.sql:311` |
| `MRT_CUSTOMER_MSK` | `AGE_BAND` | 年齢帯（10歳刻み） | 定義 | `ddl/05_mrt.sql:312` |
| `MRT_CUSTOMER_MSK` | `GENDER_CD` | 性別コード | 定義 | `ddl/05_mrt.sql:313` |
| `MRT_CUSTOMER_MSK` | `PREFECTURE_CD` | 都道府県コード | 定義 | `ddl/05_mrt.sql:314` |
| `MRT_CUSTOMER_MSK` | `INDUSTRY_CD` | 業種コード | 定義 | `ddl/05_mrt.sql:315` |
| `MRT_CUSTOMER_MSK` | `MAIN_BRANCH_CD` | 主管店番 | 定義 | `ddl/05_mrt.sql:316` |
| `MRT_CUSTOMER_MSK` | `LOAN_BAL` | 貸出残高（円） | 定義 | `ddl/05_mrt.sql:317` |
| `MRT_CUSTOMER_MSK` | `DEPOSIT_BAL` | 預金残高（円） | 定義 | `ddl/05_mrt.sql:318` |
| `MRT_CUSTOMER_MSK` | `OBLIGOR_CLASS` | 直近の債務者区分 | 定義 | `ddl/05_mrt.sql:319` |
| `MRT_CUSTOMER_MSK` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/05_mrt.sql:320` |
| `MRT_CUSTOMER_MSK` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/05_mrt.sql:321` |
| `MRT_CUSTOMER_MSK` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/05_mrt.sql:322` |
| `MRT_CUSTOMER_MSK` | `UPD_TS` | 更新日時 | 定義 | `ddl/05_mrt.sql:323` |
| `RPT_DELINQ_DAILY_LIST` | `BASE_DATE` | 基準日 | 定義 | `ddl/06_rpt.sql:29` |
| `RPT_DELINQ_DAILY_LIST` | `BRANCH_CD` | 取扱店番 | 定義 | `ddl/06_rpt.sql:30` |
| `RPT_DELINQ_DAILY_LIST` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/06_rpt.sql:31` |
| `RPT_DELINQ_DAILY_LIST` | `CUST_NO` | 顧客番号 | 定義 | `ddl/06_rpt.sql:32` |
| `RPT_DELINQ_DAILY_LIST` | `CUST_NAME_KANJI` | 氏名・名称 | 定義 | `ddl/06_rpt.sql:33` |
| `RPT_DELINQ_DAILY_LIST` | `TEL_NO` | 電話番号 | 定義 | `ddl/06_rpt.sql:34` |
| `RPT_DELINQ_DAILY_LIST` | `ADDRESS` | 住所 | 定義 | `ddl/06_rpt.sql:35` |
| `RPT_DELINQ_DAILY_LIST` | `PRODUCT_NAME` | 商品名 | 定義 | `ddl/06_rpt.sql:36` |
| `RPT_DELINQ_DAILY_LIST` | `DELINQ_DAYS` | 延滞日数 | 定義 | `ddl/06_rpt.sql:37` |
| `RPT_DELINQ_DAILY_LIST` | `DELINQ_CLASS` | 延滞区分 | 定義 | `ddl/06_rpt.sql:38` |
| `RPT_DELINQ_DAILY_LIST` | `UNPAID_PRINCIPAL` | 未収元金（円） | 定義 | `ddl/06_rpt.sql:39` |
| `RPT_DELINQ_DAILY_LIST` | `UNPAID_INTEREST` | 未収利息（円） | 定義 | `ddl/06_rpt.sql:40` |
| `RPT_DELINQ_DAILY_LIST` | `PRINCIPAL_BAL` | 元金残高（円） | 定義 | `ddl/06_rpt.sql:41` |
| `RPT_DELINQ_DAILY_LIST` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/06_rpt.sql:42` |
| `RPT_DELINQ_DAILY_LIST` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/06_rpt.sql:43` |
| `RPT_DELINQ_DAILY_LIST` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/06_rpt.sql:44` |
| `RPT_DELINQ_DAILY_LIST` | `UPD_TS` | 更新日時 | 定義 | `ddl/06_rpt.sql:45` |
| `RPT_COLLECTION_NOTICE` | `BASE_DATE` | 基準日 | 定義 | `ddl/06_rpt.sql:68` |
| `RPT_COLLECTION_NOTICE` | `BRANCH_CD` | 取扱店番 | 定義 | `ddl/06_rpt.sql:69` |
| `RPT_COLLECTION_NOTICE` | `LOAN_NO` | 貸出番号 | 定義 | `ddl/06_rpt.sql:70` |
| `RPT_COLLECTION_NOTICE` | `CUST_NAME_KANJI` | 氏名・名称（漢字） | 定義 | `ddl/06_rpt.sql:71` |
| `RPT_COLLECTION_NOTICE` | `CUST_NAME_KANA` | 氏名・名称（カナ） | 定義 | `ddl/06_rpt.sql:72` |
| `RPT_COLLECTION_NOTICE` | `TEL_NO` | 電話番号 | 定義 | `ddl/06_rpt.sql:73` |
| `RPT_COLLECTION_NOTICE` | `MOBILE_NO` | 携帯電話番号 | 定義 | `ddl/06_rpt.sql:74` |
| `RPT_COLLECTION_NOTICE` | `ADDRESS` | 住所 | 定義 | `ddl/06_rpt.sql:75` |
| `RPT_COLLECTION_NOTICE` | `OLDEST_DUE_DATE` | 最も古い未収の約定日 | 定義 | `ddl/06_rpt.sql:76` |
| `RPT_COLLECTION_NOTICE` | `UNPAID_AMT` | 未収額（円） | 定義 | `ddl/06_rpt.sql:77` |
| `RPT_COLLECTION_NOTICE` | `COLLECTION_STAGE` | 督促段階 | 定義 | `ddl/06_rpt.sql:78` |
| `RPT_COLLECTION_NOTICE` | `PAY_ACC_NO` | 引落口座番号 | 定義 | `ddl/06_rpt.sql:79` |
| `RPT_COLLECTION_NOTICE` | `DEPOSIT_BAL` | 引落口座残高（円） | 定義 | `ddl/06_rpt.sql:80` |
| `RPT_COLLECTION_NOTICE` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/06_rpt.sql:81` |
| `RPT_COLLECTION_NOTICE` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/06_rpt.sql:82` |
| `RPT_COLLECTION_NOTICE` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/06_rpt.sql:83` |
| `RPT_COLLECTION_NOTICE` | `UPD_TS` | 更新日時 | 定義 | `ddl/06_rpt.sql:84` |
| `RPT_RISK_LOAN_M` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/06_rpt.sql:102` |
| `RPT_RISK_LOAN_M` | `CORP_INDIV_KBN` | 法人個人区分（0:合計） | 定義 | `ddl/06_rpt.sql:103` |
| `RPT_RISK_LOAN_M` | `BANKRUPT_ETC_AMT` | 破産更生債権及びこれらに準ずる債権（円） | 定義 | `ddl/06_rpt.sql:104` |
| `RPT_RISK_LOAN_M` | `DOUBTFUL_AMT` | 危険債権（円） | 定義 | `ddl/06_rpt.sql:105` |
| `RPT_RISK_LOAN_M` | `DELINQ_3M_AMT` | 三月以上延滞債権（円） | 定義 | `ddl/06_rpt.sql:106` |
| `RPT_RISK_LOAN_M` | `RESTRUCT_AMT` | 貸出条件緩和債権（円） | 定義 | `ddl/06_rpt.sql:107` |
| `RPT_RISK_LOAN_M` | `NORMAL_AMT` | 正常債権（円） | 定義 | `ddl/06_rpt.sql:108` |
| `RPT_RISK_LOAN_M` | `TOTAL_AMT` | 合計（円） | 定義 | `ddl/06_rpt.sql:109` |
| `RPT_RISK_LOAN_M` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/06_rpt.sql:110` |
| `RPT_RISK_LOAN_M` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/06_rpt.sql:111` |
| `RPT_RISK_LOAN_M` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/06_rpt.sql:112` |
| `RPT_RISK_LOAN_M` | `UPD_TS` | 更新日時 | 定義 | `ddl/06_rpt.sql:113` |
| `RPT_SELF_ASSESS_M` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/06_rpt.sql:130` |
| `RPT_SELF_ASSESS_M` | `OBLIGOR_CLASS` | 債務者区分 | 定義 | `ddl/06_rpt.sql:131` |
| `RPT_SELF_ASSESS_M` | `CUST_CNT` | 先数 | 定義 | `ddl/06_rpt.sql:132` |
| `RPT_SELF_ASSESS_M` | `LOAN_BAL` | 債権額（円） | 定義 | `ddl/06_rpt.sql:133` |
| `RPT_SELF_ASSESS_M` | `SECURED_AMT` | 保全額（円） | 定義 | `ddl/06_rpt.sql:134` |
| `RPT_SELF_ASSESS_M` | `UNSECURED_AMT` | 未保全額（円） | 定義 | `ddl/06_rpt.sql:135` |
| `RPT_SELF_ASSESS_M` | `PROVISION_AMT` | 引当額（円） | 定義 | `ddl/06_rpt.sql:136` |
| `RPT_SELF_ASSESS_M` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/06_rpt.sql:137` |
| `RPT_SELF_ASSESS_M` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/06_rpt.sql:138` |
| `RPT_SELF_ASSESS_M` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/06_rpt.sql:139` |
| `RPT_SELF_ASSESS_M` | `UPD_TS` | 更新日時 | 定義 | `ddl/06_rpt.sql:140` |
| `RPT_LARGE_EXPOSURE_M` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/06_rpt.sql:157` |
| `RPT_LARGE_EXPOSURE_M` | `GROUP_CD` | グループコード | 定義 | `ddl/06_rpt.sql:158` |
| `RPT_LARGE_EXPOSURE_M` | `GROUP_NAME` | グループ名 | 定義 | `ddl/06_rpt.sql:159` |
| `RPT_LARGE_EXPOSURE_M` | `CUST_CNT` | 構成先数 | 定義 | `ddl/06_rpt.sql:160` |
| `RPT_LARGE_EXPOSURE_M` | `EXPOSURE_AMT` | 与信額（円） | 定義 | `ddl/06_rpt.sql:161` |
| `RPT_LARGE_EXPOSURE_M` | `CAPITAL_RATIO` | 自己資本に対する比率（%） | 定義 | `ddl/06_rpt.sql:162` |
| `RPT_LARGE_EXPOSURE_M` | `LIMIT_EXCEED_FLG` | 行内上限超過フラグ | 定義 | `ddl/06_rpt.sql:163` |
| `RPT_LARGE_EXPOSURE_M` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/06_rpt.sql:164` |
| `RPT_LARGE_EXPOSURE_M` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/06_rpt.sql:165` |
| `RPT_LARGE_EXPOSURE_M` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/06_rpt.sql:166` |
| `RPT_LARGE_EXPOSURE_M` | `UPD_TS` | 更新日時 | 定義 | `ddl/06_rpt.sql:167` |
| `RPT_PROVISION_M` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/06_rpt.sql:183` |
| `RPT_PROVISION_M` | `OBLIGOR_CLASS` | 債務者区分 | 定義 | `ddl/06_rpt.sql:184` |
| `RPT_PROVISION_M` | `LOAN_BAL` | 債権額（円） | 定義 | `ddl/06_rpt.sql:185` |
| `RPT_PROVISION_M` | `UNSECURED_AMT` | 未保全額（円） | 定義 | `ddl/06_rpt.sql:186` |
| `RPT_PROVISION_M` | `PROVISION_RATE` | 引当率 | 定義 | `ddl/06_rpt.sql:187` |
| `RPT_PROVISION_M` | `PROVISION_AMT` | 引当額（円） | 定義 | `ddl/06_rpt.sql:188` |
| `RPT_PROVISION_M` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/06_rpt.sql:189` |
| `RPT_PROVISION_M` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/06_rpt.sql:190` |
| `RPT_PROVISION_M` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/06_rpt.sql:191` |
| `RPT_PROVISION_M` | `UPD_TS` | 更新日時 | 定義 | `ddl/06_rpt.sql:192` |
| `RPT_INDUSTRY_LOAN_M` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/06_rpt.sql:207` |
| `RPT_INDUSTRY_LOAN_M` | `REPORT_INDUSTRY_CD` | 報告用業種区分 | 定義 | `ddl/06_rpt.sql:208` |
| `RPT_INDUSTRY_LOAN_M` | `INDUSTRY_NAME` | 報告用業種名 | 定義 | `ddl/06_rpt.sql:209` |
| `RPT_INDUSTRY_LOAN_M` | `CUST_CNT` | 先数 | 定義 | `ddl/06_rpt.sql:210` |
| `RPT_INDUSTRY_LOAN_M` | `LOAN_BAL` | 貸出金残高（百万円、切り捨て） | 定義 | `ddl/06_rpt.sql:211` |
| `RPT_INDUSTRY_LOAN_M` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/06_rpt.sql:212` |
| `RPT_INDUSTRY_LOAN_M` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/06_rpt.sql:213` |
| `RPT_INDUSTRY_LOAN_M` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/06_rpt.sql:214` |
| `RPT_INDUSTRY_LOAN_M` | `UPD_TS` | 更新日時 | 定義 | `ddl/06_rpt.sql:215` |
| `RPT_MGMT_MONTHLY` | `BASE_MONTH` | 基準月（月初日） | 定義 | `ddl/06_rpt.sql:231` |
| `RPT_MGMT_MONTHLY` | `ITEM_CD` | 項目コード | 定義 | `ddl/06_rpt.sql:232` |
| `RPT_MGMT_MONTHLY` | `ITEM_NAME` | 項目名 | 定義 | `ddl/06_rpt.sql:233` |
| `RPT_MGMT_MONTHLY` | `CURR_VALUE` | 当月値 | 定義 | `ddl/06_rpt.sql:234` |
| `RPT_MGMT_MONTHLY` | `PREV_VALUE` | 前月値 | 定義 | `ddl/06_rpt.sql:235` |
| `RPT_MGMT_MONTHLY` | `YOY_VALUE` | 前年同月値 | 定義 | `ddl/06_rpt.sql:236` |
| `RPT_MGMT_MONTHLY` | `INS_PROC_DATE` | 登録処理日 | 定義 | `ddl/06_rpt.sql:237` |
| `RPT_MGMT_MONTHLY` | `UPD_PROC_DATE` | 更新処理日 | 定義 | `ddl/06_rpt.sql:238` |
| `RPT_MGMT_MONTHLY` | `INS_RUN_ID` | 登録実行ID | 定義 | `ddl/06_rpt.sql:239` |
| `RPT_MGMT_MONTHLY` | `UPD_TS` | 更新日時 | 定義 | `ddl/06_rpt.sql:240` |
| `delinq_daily_list_<処理日>.csv`（`延滞先一覧_<処理日>.csv` も同じ） | 1（見出し `BASE_DATE`） | 基準日 | 【推測】（見出しの名前が `RPT_DELINQ_DAILY_LIST` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:121`、`ddl/06_rpt.sql:29` |
| `delinq_daily_list_<処理日>.csv`（`延滞先一覧_<処理日>.csv` も同じ） | 2（見出し `BRANCH_CD`） | 取扱店番 | 【推測】（見出しの名前が `RPT_DELINQ_DAILY_LIST` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:121`、`ddl/06_rpt.sql:30` |
| `delinq_daily_list_<処理日>.csv`（`延滞先一覧_<処理日>.csv` も同じ） | 3（見出し `LOAN_NO`） | 貸出番号 | 【推測】（見出しの名前が `RPT_DELINQ_DAILY_LIST` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:121`、`ddl/06_rpt.sql:31` |
| `delinq_daily_list_<処理日>.csv`（`延滞先一覧_<処理日>.csv` も同じ） | 4（見出し `CUST_NO`） | 顧客番号 | 【推測】（見出しの名前が `RPT_DELINQ_DAILY_LIST` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:121`、`ddl/06_rpt.sql:32` |
| `delinq_daily_list_<処理日>.csv`（`延滞先一覧_<処理日>.csv` も同じ） | 5（見出し `CUST_NAME_KANJI`） | 氏名・名称 | 【推測】（見出しの名前が `RPT_DELINQ_DAILY_LIST` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:121`、`ddl/06_rpt.sql:33` |
| `delinq_daily_list_<処理日>.csv`（`延滞先一覧_<処理日>.csv` も同じ） | 6（見出し `TEL_NO`） | 電話番号 | 【推測】（見出しの名前が `RPT_DELINQ_DAILY_LIST` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:121`、`ddl/06_rpt.sql:34` |
| `delinq_daily_list_<処理日>.csv`（`延滞先一覧_<処理日>.csv` も同じ） | 7（見出し `ADDRESS`） | 住所 | 【推測】（見出しの名前が `RPT_DELINQ_DAILY_LIST` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:121`、`ddl/06_rpt.sql:35` |
| `delinq_daily_list_<処理日>.csv`（`延滞先一覧_<処理日>.csv` も同じ） | 8（見出し `PRODUCT_NAME`） | 商品名 | 【推測】（見出しの名前が `RPT_DELINQ_DAILY_LIST` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:121`、`ddl/06_rpt.sql:36` |
| `delinq_daily_list_<処理日>.csv`（`延滞先一覧_<処理日>.csv` も同じ） | 9（見出し `DELINQ_DAYS`） | 延滞日数 | 【推測】（見出しの名前が `RPT_DELINQ_DAILY_LIST` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:121`、`ddl/06_rpt.sql:37` |
| `delinq_daily_list_<処理日>.csv`（`延滞先一覧_<処理日>.csv` も同じ） | 10（見出し `DELINQ_CLASS`） | 延滞区分 | 【推測】（見出しの名前が `RPT_DELINQ_DAILY_LIST` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:121`、`ddl/06_rpt.sql:38` |
| `delinq_daily_list_<処理日>.csv`（`延滞先一覧_<処理日>.csv` も同じ） | 11（見出し `UNPAID_PRINCIPAL`） | 未収元金（円） | 【推測】（見出しの名前が `RPT_DELINQ_DAILY_LIST` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:121`、`ddl/06_rpt.sql:39` |
| `delinq_daily_list_<処理日>.csv`（`延滞先一覧_<処理日>.csv` も同じ） | 12（見出し `UNPAID_INTEREST`） | 未収利息（円） | 【推測】（見出しの名前が `RPT_DELINQ_DAILY_LIST` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:121`、`ddl/06_rpt.sql:40` |
| `delinq_daily_list_<処理日>.csv`（`延滞先一覧_<処理日>.csv` も同じ） | 13（見出し `PRINCIPAL_BAL`） | 元金残高（円） | 【推測】（見出しの名前が `RPT_DELINQ_DAILY_LIST` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:121`、`ddl/06_rpt.sql:41` |
| `collection_notice_<処理日>.csv` | 1（見出し `BASE_DATE`） | 基準日 | 【推測】（見出しの名前が `RPT_COLLECTION_NOTICE` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:146`、`ddl/06_rpt.sql:68` |
| `collection_notice_<処理日>.csv` | 2（見出し `BRANCH_CD`） | 取扱店番 | 【推測】（見出しの名前が `RPT_COLLECTION_NOTICE` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:146`、`ddl/06_rpt.sql:69` |
| `collection_notice_<処理日>.csv` | 3（見出し `LOAN_NO`） | 貸出番号 | 【推測】（見出しの名前が `RPT_COLLECTION_NOTICE` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:146`、`ddl/06_rpt.sql:70` |
| `collection_notice_<処理日>.csv` | 4（見出し `CUST_NAME_KANJI`） | 氏名・名称（漢字） | 【推測】（見出しの名前が `RPT_COLLECTION_NOTICE` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:146`、`ddl/06_rpt.sql:71` |
| `collection_notice_<処理日>.csv` | 5（見出し `CUST_NAME_KANA`） | 氏名・名称（カナ） | 【推測】（見出しの名前が `RPT_COLLECTION_NOTICE` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:146`、`ddl/06_rpt.sql:72` |
| `collection_notice_<処理日>.csv` | 6（見出し `TEL_NO`） | 電話番号 | 【推測】（見出しの名前が `RPT_COLLECTION_NOTICE` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:146`、`ddl/06_rpt.sql:73` |
| `collection_notice_<処理日>.csv` | 7（見出し `MOBILE_NO`） | 携帯電話番号 | 【推測】（見出しの名前が `RPT_COLLECTION_NOTICE` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:146`、`ddl/06_rpt.sql:74` |
| `collection_notice_<処理日>.csv` | 8（見出し `ADDRESS`） | 住所 | 【推測】（見出しの名前が `RPT_COLLECTION_NOTICE` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:146`、`ddl/06_rpt.sql:75` |
| `collection_notice_<処理日>.csv` | 9（見出し `OLDEST_DUE_DATE`） | 最も古い未収の約定日 | 【推測】（見出しの名前が `RPT_COLLECTION_NOTICE` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:146`、`ddl/06_rpt.sql:76` |
| `collection_notice_<処理日>.csv` | 10（見出し `UNPAID_AMT`） | 未収額（円） | 【推測】（見出しの名前が `RPT_COLLECTION_NOTICE` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:146`、`ddl/06_rpt.sql:77` |
| `collection_notice_<処理日>.csv` | 11（見出し `COLLECTION_STAGE`） | 督促段階 | 【推測】（見出しの名前が `RPT_COLLECTION_NOTICE` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:146`、`ddl/06_rpt.sql:78` |
| `collection_notice_<処理日>.csv` | 12（見出し `PAY_ACC_NO`） | 引落口座番号 | 【推測】（見出しの名前が `RPT_COLLECTION_NOTICE` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:146`、`ddl/06_rpt.sql:79` |
| `collection_notice_<処理日>.csv` | 13（見出し `DEPOSIT_BAL`） | 引落口座残高（円） | 【推測】（見出しの名前が `RPT_COLLECTION_NOTICE` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:146`、`ddl/06_rpt.sql:80` |
| `risk_loan_<対象月>.csv` | 1（見出し `BASE_MONTH`） | 基準月（月初日） | 【推測】（見出しの名前が `RPT_RISK_LOAN_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:171`、`ddl/06_rpt.sql:102` |
| `risk_loan_<対象月>.csv` | 2（見出し `CORP_INDIV_KBN`） | 法人個人区分（0:合計） | 【推測】（見出しの名前が `RPT_RISK_LOAN_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:171`、`ddl/06_rpt.sql:103` |
| `risk_loan_<対象月>.csv` | 3（見出し `BANKRUPT_ETC_AMT`） | 破産更生債権及びこれらに準ずる債権（円） | 【推測】（見出しの名前が `RPT_RISK_LOAN_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:171`、`ddl/06_rpt.sql:104` |
| `risk_loan_<対象月>.csv` | 4（見出し `DOUBTFUL_AMT`） | 危険債権（円） | 【推測】（見出しの名前が `RPT_RISK_LOAN_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:171`、`ddl/06_rpt.sql:105` |
| `risk_loan_<対象月>.csv` | 5（見出し `DELINQ_3M_AMT`） | 三月以上延滞債権（円） | 【推測】（見出しの名前が `RPT_RISK_LOAN_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:171`、`ddl/06_rpt.sql:106` |
| `risk_loan_<対象月>.csv` | 6（見出し `RESTRUCT_AMT`） | 貸出条件緩和債権（円） | 【推測】（見出しの名前が `RPT_RISK_LOAN_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:171`、`ddl/06_rpt.sql:107` |
| `risk_loan_<対象月>.csv` | 7（見出し `NORMAL_AMT`） | 正常債権（円） | 【推測】（見出しの名前が `RPT_RISK_LOAN_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:171`、`ddl/06_rpt.sql:108` |
| `risk_loan_<対象月>.csv` | 8（見出し `TOTAL_AMT`） | 合計（円） | 【推測】（見出しの名前が `RPT_RISK_LOAN_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:171`、`ddl/06_rpt.sql:109` |
| `self_assess_<対象月>.csv` | 1（見出し `BASE_MONTH`） | 基準月（月初日） | 【推測】（見出しの名前が `RPT_SELF_ASSESS_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:193`、`ddl/06_rpt.sql:130` |
| `self_assess_<対象月>.csv` | 2（見出し `OBLIGOR_CLASS`） | 債務者区分 | 【推測】（見出しの名前が `RPT_SELF_ASSESS_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:193`、`ddl/06_rpt.sql:131` |
| `self_assess_<対象月>.csv` | 3（見出し `CUST_CNT`） | 先数 | 【推測】（見出しの名前が `RPT_SELF_ASSESS_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:193`、`ddl/06_rpt.sql:132` |
| `self_assess_<対象月>.csv` | 4（見出し `LOAN_BAL`） | 債権額（円） | 【推測】（見出しの名前が `RPT_SELF_ASSESS_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:193`、`ddl/06_rpt.sql:133` |
| `self_assess_<対象月>.csv` | 5（見出し `SECURED_AMT`） | 保全額（円） | 【推測】（見出しの名前が `RPT_SELF_ASSESS_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:193`、`ddl/06_rpt.sql:134` |
| `self_assess_<対象月>.csv` | 6（見出し `UNSECURED_AMT`） | 未保全額（円） | 【推測】（見出しの名前が `RPT_SELF_ASSESS_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:193`、`ddl/06_rpt.sql:135` |
| `self_assess_<対象月>.csv` | 7（見出し `PROVISION_AMT`） | 引当額（円） | 【推測】（見出しの名前が `RPT_SELF_ASSESS_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:193`、`ddl/06_rpt.sql:136` |
| `large_exposure_<対象月>.csv` | 1（見出し `BASE_MONTH`） | 基準月（月初日） | 【推測】（見出しの名前が `RPT_LARGE_EXPOSURE_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:215`、`ddl/06_rpt.sql:157` |
| `large_exposure_<対象月>.csv` | 2（見出し `GROUP_CD`） | グループコード | 【推測】（見出しの名前が `RPT_LARGE_EXPOSURE_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:215`、`ddl/06_rpt.sql:158` |
| `large_exposure_<対象月>.csv` | 3（見出し `GROUP_NAME`） | グループ名 | 【推測】（見出しの名前が `RPT_LARGE_EXPOSURE_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:215`、`ddl/06_rpt.sql:159` |
| `large_exposure_<対象月>.csv` | 4（見出し `CUST_CNT`） | 構成先数 | 【推測】（見出しの名前が `RPT_LARGE_EXPOSURE_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:215`、`ddl/06_rpt.sql:160` |
| `large_exposure_<対象月>.csv` | 5（見出し `EXPOSURE_AMT`） | 与信額（円） | 【推測】（見出しの名前が `RPT_LARGE_EXPOSURE_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:215`、`ddl/06_rpt.sql:161` |
| `large_exposure_<対象月>.csv` | 6（見出し `CAPITAL_RATIO`） | 自己資本に対する比率（%） | 【推測】（見出しの名前が `RPT_LARGE_EXPOSURE_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:215`、`ddl/06_rpt.sql:162` |
| `large_exposure_<対象月>.csv` | 7（見出し `LIMIT_EXCEED_FLG`） | 行内上限超過フラグ | 【推測】（見出しの名前が `RPT_LARGE_EXPOSURE_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:215`、`ddl/06_rpt.sql:163` |
| `industry_loan_<対象月>.csv` | 1（見出し `BASE_MONTH`） | 基準月（月初日） | 【推測】（見出しの名前が `RPT_INDUSTRY_LOAN_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:237`、`ddl/06_rpt.sql:207` |
| `industry_loan_<対象月>.csv` | 2（見出し `REPORT_INDUSTRY_CD`） | 報告用業種区分 | 【推測】（見出しの名前が `RPT_INDUSTRY_LOAN_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:237`、`ddl/06_rpt.sql:208` |
| `industry_loan_<対象月>.csv` | 3（見出し `INDUSTRY_NAME`） | 報告用業種名 | 【推測】（見出しの名前が `RPT_INDUSTRY_LOAN_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:237`、`ddl/06_rpt.sql:209` |
| `industry_loan_<対象月>.csv` | 4（見出し `CUST_CNT`） | 先数 | 【推測】（見出しの名前が `RPT_INDUSTRY_LOAN_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:237`、`ddl/06_rpt.sql:210` |
| `industry_loan_<対象月>.csv` | 5（見出し `LOAN_BAL`） | 貸出金残高（百万円、切り捨て） | 【推測】（見出しの名前が `RPT_INDUSTRY_LOAN_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:237`、`ddl/06_rpt.sql:211` |
| `provision_<対象月>.csv` | 1（見出し `BASE_MONTH`） | 基準月（月初日） | 【推測】（見出しの名前が `RPT_PROVISION_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:258`、`ddl/06_rpt.sql:183` |
| `provision_<対象月>.csv` | 2（見出し `OBLIGOR_CLASS`） | 債務者区分 | 【推測】（見出しの名前が `RPT_PROVISION_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:258`、`ddl/06_rpt.sql:184` |
| `provision_<対象月>.csv` | 3（見出し `LOAN_BAL`） | 債権額（円） | 【推測】（見出しの名前が `RPT_PROVISION_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:258`、`ddl/06_rpt.sql:185` |
| `provision_<対象月>.csv` | 4（見出し `UNSECURED_AMT`） | 未保全額（円） | 【推測】（見出しの名前が `RPT_PROVISION_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:258`、`ddl/06_rpt.sql:186` |
| `provision_<対象月>.csv` | 5（見出し `PROVISION_RATE`） | 引当率 | 【推測】（見出しの名前が `RPT_PROVISION_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:258`、`ddl/06_rpt.sql:187` |
| `provision_<対象月>.csv` | 6（見出し `PROVISION_AMT`） | 引当額（円） | 【推測】（見出しの名前が `RPT_PROVISION_M` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:258`、`ddl/06_rpt.sql:188` |
| `mgmt_monthly_<対象月>.csv` | 1（見出し `BASE_MONTH`） | 基準月（月初日） | 【推測】（見出しの名前が `RPT_MGMT_MONTHLY` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:280`、`ddl/06_rpt.sql:231` |
| `mgmt_monthly_<対象月>.csv` | 2（見出し `ITEM_CD`） | 項目コード | 【推測】（見出しの名前が `RPT_MGMT_MONTHLY` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:280`、`ddl/06_rpt.sql:232` |
| `mgmt_monthly_<対象月>.csv` | 3（見出し `ITEM_NAME`） | 項目名 | 【推測】（見出しの名前が `RPT_MGMT_MONTHLY` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:280`、`ddl/06_rpt.sql:233` |
| `mgmt_monthly_<対象月>.csv` | 4（見出し `CURR_VALUE`） | 当月値 | 【推測】（見出しの名前が `RPT_MGMT_MONTHLY` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:280`、`ddl/06_rpt.sql:234` |
| `mgmt_monthly_<対象月>.csv` | 5（見出し `PREV_VALUE`） | 前月値 | 【推測】（見出しの名前が `RPT_MGMT_MONTHLY` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:280`、`ddl/06_rpt.sql:235` |
| `mgmt_monthly_<対象月>.csv` | 6（見出し `YOY_VALUE`） | 前年同月値 | 【推測】（見出しの名前が `RPT_MGMT_MONTHLY` の列と同じなので、その列のコメント） | `plsql/pkg_file_export.sql:280`、`ddl/06_rpt.sql:236` |

### サンプルデータ

テーブルのデータと入出力ファイルの実物は無し。`data/` にあるのは HULFT の管理情報のパラメーターファイルだけで、テーブルのデータではない。

| ファイル | 何のデータか（テーブル / 入出力ファイル） | 件数（見出しを除く） | 抜き出した条件 | 見出しの列と DDL の列の一致 | 個人情報らしい列 |
|---|---|---:|---|---|---|
| `data/hulft/hulft_rcv.prm` | HULFT の集信管理情報（受信ファイル 12 本の定義）。テーブルでも入出力ファイルでもない | 12（ファイル ID の数） | 【不明】（抜き出しではなく定義そのもの） | 該当なし | 無し（ホスト名・パス・ファイル ID。暗号キーは差し込み用の文字） |
| `data/hulft/hulft_snd.prm` | HULFT の配信管理情報（送信ファイル 8 本の定義） | 8 | 同上 | 該当なし | 無し |
| `data/hulft/hulft_job.prm` | HULFT のジョブ情報（集信後に受信完了フラグを `touch` する 12 本） | 12 | 同上 | 該当なし | 無し |
| `data/hulft/hulft_host.prm` | HULFT の詳細ホスト情報 | 9（`HOSTNAME=` の数） | 同上 | 該当なし | 無し |

検算に使える組: 無し（入力のデータも出力のデータも無い）。

## 8. 外部依存

| 名前 | 種類 | 名前が出てくる場所 | 使われ方 |
|---|---|---|---|
| SQL*Loader の制御ファイル 11 本（`/cdwh/ctl/cif_customer.ctl` ほか） | 制御ファイル | `shell/load_cif.sh:11`、`shell/load_loan.sh:11`、`shell/load_acc.sh:11` | 受信ファイルを STG_ の 11 表に入れる |
| `sqlldr` | Oracle のコマンド | `shell/load_cif.sh:63` ほか | 上の制御ファイルで取り込む |
| `sqlplus` | Oracle のコマンド | `shell/run_plsql.sh:63`、`shell/batch.env:82` | PL/SQL と SQL を流す |
| ウォレットの接続の別名 `CDWH_CONN`・`CDWH_CONN_OWN` | DB 接続（ウォレット） | `shell/batch.env:26-31` | `run_sql` と `sqlldr`・`gather_stats.sh` の接続。`run_plsql.sh` は使っていない |
| `utlsend` | HULFT の配信コマンド | `shell/send_file.sh:77` | 送信ファイル 8 本を配信する（ファイル ID `CDWHS01`〜`08`。相手は `data/hulft/hulft_snd.prm`） |
| HULFT の集信と集信後ジョブ | HULFT | `data/hulft/hulft_rcv.prm`、`data/hulft/hulft_job.prm` | 受信ファイル 12 本を置き、`*.end` を `touch` する |
| `ajsentry` | JP1/AJS3 のコマンド | `shell/month_check.sh:31` | `CDWH_MONTH_END` を実行登録する |
| ジョブグループ `/CDWH` のカレンダー | JP1 の定義（渡されていない） | `jobnet/*.txt` の `sh=`・`sd=*3`・`*5` | 運用日・休業日の決まり |
| `opsmsg` | 運用監視の通知コマンド（渡されていない） | `shell/notify.sh:43`、`shell/batch.env:58`（`/opt/opsmsg/bin/opsmsg`） | 異常の通知。失敗したら `logger`（syslog） |
| 共有フォルダ `/mnt/share/eigyo/cdwh` | ファイルサーバーのマウント（と考えられる【推測】） | `ddl/00_directory.sql:14` | `延滞先一覧_<処理日>.csv` の置き場所 |
| `UTL_FILE`、`DBMS_OUTPUT`、`DBMS_STATS` | Oracle の組み込みパッケージ | `plsql/pkg_ctl_common.sql:241`、`plsql/pkg_file_export.sql:81`、`shell/gather_stats.sh:24` | ファイル書き出し、ログ、統計情報 |
| 送り元のシステム（顧客管理、融資システム、勘定系、審査システム）と送り先（営業店システム、当局報告システム、リスク管理システム、経営管理システム） | 他システム | `data/hulft/hulft_rcv.prm`、`data/hulft/hulft_snd.prm` のコメント | 入口と最終的な出力の相手 |

参照する共通の設計書: 無し（名指しされていない）。

## 9. たどり着かなかった資産

| 資産 | 判断（保留 / 使われていない候補） | 理由 | 確かめる先 |
|---|---|---|---|
| `plsql/00_param.sql` | 保留 | ジョブからは呼ばれない。`CTL_PARAM`・`CTL_PROC_DATE`・MST_ 6 表の初期値を `MERGE` する導入用の SQL（見出し `plsql/00_param.sql:3-7`） | 運用担当（本番の `CTL_PARAM` の値が初期値と同じか） |
| `ddl/install.sql` | 保留 | ジョブからは呼ばれない。DDL を順に流す導入用の SQL（`00_directory.sql` と `08_grant.sql` は基盤管理者が別に流すとある。`ddl/install.sql:1`） | DBA |
| `plsql/99_grant_exec.sql` | 保留 | ジョブからは呼ばれない。プログラムへの実行権限を付ける導入用の SQL | DBA |
| ビュー `V_CUSTOMER_MASKED`、`V_LOAN_CURRENT`、`V_DELINQ_CURRENT` | 保留 | バッチからは読まれない。照会ロールに付与されている（`ddl/08_grant.sql:7-9`）ので、画面か利用部門の照会で読まれていると考えられる【推測】 | 照会の利用部門 |
| `MST_BRANCH` | 保留 | バッチの PL/SQL からは読まれず、ビュー 2 本だけが読む | 同上 |
| `send_verify.sh` の `MONTHLY_MGMT` の分岐 | 使われていない候補 | どのジョブも `MONTHLY_MGMT` で呼ばない（3. の注） | JP1 の運用担当（経営月報の件数確認を外したのが意図どおりか） |
| `PRC_SET_PROC_DATE` の `p_mode='SET'` | 保留 | ジョブは `NEXT` だけで呼ぶ。見出しは障害時の手修正用としている（`plsql/prc_set_proc_date.sql:7`） | 運用担当（手で流す手順） |
| `/cdwh/send/done` に移した送信ファイル | 保留 | 移した後に消す処理が入力に無い | 運用担当 |

## 10. 個別の設計書を作る対象

モードがマルチなので、パッケージ 10 本と単独プロシージャ 32 本（5,372 行）を、業務のまとまりで 15 に分ける。パッケージは 1 本ずつどれかのまとまりの中心に置き、単独プロシージャは同じジョブネットで同じ表を扱うものをまとめた【推測】。行数はファイルの行数の和。

| パッケージ（またはまとまり） | 行数 | 対象にする理由 / 外す理由 |
|---|---:|---|
| 1. 実行管理共通: `PKG_CTL_COMMON`（258） | 258 | 対象。42 本すべてが呼び、自律トランザクションと例外の握りつぶしがある |
| 2. パーティション操作と保存期間切れ削除: `PKG_PARTITION_UTIL`（189）、`PRC_PURGE_HISTORY`（85） | 274 | 対象。動的 DDL。削除する表が `CTL_PARAM` の値で決まる |
| 3. 処理日と受信の照合・自己査定の取込: `PRC_SET_PROC_DATE`（105）、`PKG_FILE_RECV_CHECK`（166）、`PRC_STG_SIN_RATING_LOAD`（98） | 369 | 対象。`JN_D01_START`、`JN_D02`〜`D04` の照合、`JN_M02_RATING` の取込（シェルの `day_start.sh`・`load_*.sh`・`recv_wait.sh` もここで書く） |
| 4. 顧客の統合: `PKG_DWH_CUSTOMER`（171）、`PRC_DWH_CUSTOMER_CONTACT`（107）、`PRC_DWH_CREDIT_GROUP`（70） | 348 | 対象。`JN_D05_DWH_CUST` |
| 5. 貸出の統合: `PKG_DWH_LOAN_CONTRACT`（121）、`PRC_DWH_LOAN_BALANCE`（81）、`PRC_DWH_REPAY_RESULT`（64）、`PRC_DWH_REPAY_SCHEDULE`（106）、`PRC_DWH_COLLATERAL`（98）、`PRC_DWH_GUARANTEE`（99） | 569 | 対象。`JN_D06_DWH_LOAN` |
| 6. 預金の統合: `PRC_DWH_DEPOSIT_BALANCE`（68）、`PRC_DWH_DEPOSIT_TXN`（121） | 189 | 対象。`JN_D07_DWH_ACC` |
| 7. 延滞の計算と履歴: `PKG_DELINQ_CALC`（157）、`PRC_DELINQ_HISTORY`（122） | 279 | 対象。`JN_D08_DELINQ` |
| 8. 日次の集計（MRT）: `PRC_MRT_DELINQ_SUMMARY_D`（90）、`PRC_MRT_CUSTOMER_EXPOSURE`（105）、`PRC_MRT_COLLECTION_LIST`（128）、`PRC_MRT_ANALYTICS_MASK`（134） | 457 | 対象。`JN_D09_MRT_DAILY` |
| 9. 日次の帳票: `PRC_RPT_DELINQ_DAILY_LIST`（103）、`PRC_RPT_COLLECTION_NOTICE`（101） | 204 | 対象。`JN_D10_RPT_DAILY` の前半 |
| 10. ファイル書き出し: `PKG_FILE_EXPORT`（373） | 373 | 対象。最終的な出力 9 本をすべて作る（シェルの `send_verify.sh`・`send_file.sh` もここで書く） |
| 11. 月末の確定: `PRC_LOAN_MONTH_END`（128）、`PRC_COLLATERAL_ALLOC`（173） | 301 | 対象。`JN_M01_MONTH_START`（シェルの `month_check.sh` もここで書く） |
| 12. 債務者区分と引当: `PKG_OBLIGOR_RATING`（179）、`PKG_MRT_PROVISION_BASE`（174）、`PRC_MRT_OBLIGOR_MIGRATION`（112） | 465 | 対象。`JN_M02_RATING` |
| 13. 月次の集計（MRT）: `PRC_MRT_DELINQ_SUMMARY_M`（121）、`PRC_MRT_LOAN_PORTFOLIO_M`（92）、`PRC_MRT_INDUSTRY_EXPOSURE`（85）、`PRC_MRT_LARGE_EXPOSURE`（110）、`PRC_MRT_BRANCH_KPI`（133） | 541 | 対象。`JN_M03_MRT_MONTHLY` |
| 14. 当局向け報告: `PKG_RPT_RISK_LOAN`（193）、`PRC_RPT_SELF_ASSESS`（86）、`PRC_RPT_LARGE_EXPOSURE`（115）、`PRC_RPT_INDUSTRY_LOAN`（94）、`PRC_RPT_PROVISION`（107） | 595 | 対象。`JN_M04_RPT_REG` |
| 15. 経営会議月報: `PRC_RPT_MGMT_MONTHLY`（150） | 150 | 対象。`JN_M05_RPT_MGMT`。1 本だけだが、自分の前月・前年同月を読む作りで、ほかと入力が違う |
| `00_param.sql`（155）、`99_grant_exec.sql`（82） | 237 | 外す。導入用の SQL でジョブからは流れない（9.）。初期値は 1.・2. の設計書で参照する |

（1〜15 の計 5,372 行。ジョブネット名とプログラムの対応は 2.2 と 3. の表）

## 11. 気づいた点

後のステップで確かめるべき点:

- **個人情報の書き出し**: `PKG_FILE_EXPORT.RUN` が、延滞先日報と同じ内容（氏名・電話番号・住所を含む）を共有フォルダ `/mnt/share/eigyo/cdwh` に `延滞先一覧_<処理日>.csv` として書く。送信ファイル管理に登録されず、件数確認も送信もされない（`plsql/pkg_file_export.sql:323-324`、`plsql/pkg_file_export.sql:122-123`）。消す処理も入力に無い。
- **認証情報**: `run_plsql.sh` が平文の接続文字列 `CONNECT_STR` で接続し、ウォレットを使っていない（`shell/run_plsql.sh:24,63`）。
- **権限**: `DWH_CUSTOMER_CONTACT` を `PUBLIC` に `SELECT` 付与（`ddl/08_grant.sql:16`）。`ROLE_CDWH_ANALYST` に `SELECT ANY TABLE`（`ddl/08_grant.sql:28`）。`V_CUSTOMER_MASKED` は氏名をマスクするが電話番号・携帯番号は出している（`ddl/07_view.sql:9-25`）。
- **HULFT の暗号化**: 配信管理情報 8 件のうち、督促リスト（`CDWHS02`、氏名・電話番号・住所を含む）だけ `PASSWORD=` の行が無い（`data/hulft/hulft_snd.prm:18-27`。ほかの 7 件にはある）。暗号化されずに送られる可能性がある【推測】。
- **例外の握りつぶし**: `PKG_DWH_LOAN_CONTRACT.RUN` は店ごとに `WHEN OTHERS THEN NULL` で次の店に進み、店ごとに確定する。失敗した店があってもジョブは正常で終わる（`plsql/pkg_dwh_loan_contract.sql:100-108`）。`PKG_CTL_COMMON` の `START_RUN`・`END_RUN`・`FAIL_RUN`・`LOG_ERROR` は `WHEN OTHERS` で `DBMS_OUTPUT` に出すだけで、`START_RUN` は NULL を返す（`plsql/pkg_ctl_common.sql:139,163,192,254`）。
- **ジョブの順序**: `JN_M02_RATING` と `JN_M04_RPT_REG` の間に矢印（`ar=`）が無い。`M04_050`（`PRC_RPT_PROVISION`）と `M04_020` が読む `MRT_PROVISION_BASE_M` は `M02_050` が作る（`jobnet/CDWH_MONTH_RPT.txt`）。開始時刻は `JN_M04_RPT_REG` が 21:00 で、それまでに `JN_M02_RATING` が終わる前提と考えられる【推測】。`CDWH_MONTH_END` も区分判定を待たない。
- **保存期間**: 初期値の `CTL_PARAM` の削除対象は 6 表で、月のパーティションの `DWH_LOAN_MONTH_END`、`DWH_OBLIGOR_RATING`、`DWH_COLLATERAL_ALLOC`、`MRT_PROVISION_BASE_M` は入っていない（`plsql/00_param.sql:27-32`）。本番の値は【不明】。
- **型の不一致**: `DWH_LOAN_CONTRACT.CUST_NO` だけ `NUMBER(10)` で、ほかの表の `CUST_NO` は `VARCHAR2`（`ddl/04_dwh.sql:116`）。結合で暗黙の型変換が起きる。`MST_PROVISION_RATE.PROVISION_RATE` は `NUMBER(5,2)` だがコメントの例は 0.0085、`MRT_PROVISION_BASE_M` 側は `NUMBER(7,5)`（`ddl/01_mst.sql:107`、`ddl/05_mrt.sql`）。
- **再実行**: `PRC_DWH_REPAY_RESULT` は消してから入れる処理が無く、同じ日に 2 回流すと重なる。受信ファイル `ln_repay_result` は HULFT で追記（`TRANSMODE=MOD`。`data/hulft/hulft_rcv.prm:106`）。`PRC_DWH_CREDIT_GROUP` は `MERGE` だけで消えたグループを消さない。`send_file.sh` は失敗したファイルを `'9'` にするので、再実行では送り直さない。
- **ファイルの置き場所**: `load_sin.sh` は `/cdwh/recv/sin/` のファイルを `/cdwh/recv/` に写し、外部表はそちらを読む。ディレクトリオブジェクトと同じフォルダなので合っている。
- **抜き出しの訂正**: パッケージを読んだサブエージェントは「`99_grant_exec.sql` は入力に無い」と報告したが、`plsql/99_grant_exec.sql` は 82 行あり、`PKG_PARTITION_UTIL` の実行権限を運用ロールにも付けている（`plsql/99_grant_exec.sql:65`）。この文書はファイルを確かめた結果で書いた。
- **判断を後のステップに回したもの**: `ty=rj` と、JP1 の参考資料に無いパラメーター（2.2 の注）。`sd=1,*3`・`*5` の読み方。STG_ 11 表の取り込み方（制御ファイルが無い）。

機械が作った一覧との照合（`scan/` は根拠にせず、突き合わせだけに使った）:

| 節 | 突き合わせた一覧 | 合った数 | 食い違い |
|---|---|---|---|
| 2.1・2.2 | `scan/jp1/units.csv`（101 ユニット: ジョブ 63、ジョブネット 21、`rj` 17） | 101 / 101 | 無し |
| 2.1 | `scan/jp1/order.csv`（73 行） | 73 / 73 | 無し |
| 2.3 | `scan/jp1/schedule.csv`（8 行） | 8 / 8 | 無し |
| 2.2 | `scan/jp1/judgement.csv`（80 行） | 80 / 80 | 無し |
| 2.2 | `scan/jp1/notes.csv`（63 行。`env=` を渡しているジョブ） | 63 / 63 | 無し |
| 3. | `scan/shell/files.csv`・`calls.csv`・終了コードの一覧 | すべて | 無し |
| 3. | `scan/shell/missing.csv`（定義が無い変数） | `AJSNETNAME`・`AJSPRE_ST` は JP1 が設定するもの（`shell/notify.sh:13-14`）。`send_verify.sh` の候補は `DAILY`・`MONTHLY_REG` の 2 つで、`MONTHLY_MGMT` の分岐が使われないことと合う | 無し |
| 3. | `scan/shell/findings.csv`（10 行） | 削除 2（`archive_recv.sh:59`、`purge_log.sh:25`）と、変数で決まる呼び出し 8 | 一覧は受信ファイルの `rm`（`shell/archive_recv.sh:40`）と `*.end` の削除（`shell/archive_recv.sh:50`、`shell/load_sin.sh:80`）を「削除処理」に挙げていない。読み落としではなく一覧の拾い方の違い |
| 4. | `scan/plsql/subprograms.csv`（75 行） | 75 / 75（パッケージのサブプログラム 43、単独プロシージャ 32） | 無し |
| 4. | `scan/plsql/objects.csv` | トリガー・シノニム無しは一致。`00_param.sql` はスクリプトとして載る | `99_grant_exec.sql` が一覧に無い（`plsql/99_grant_exec.sql:1-82` は GRANT だけのファイル） |
| 5. | `scan/plsql/calls.csv`（310 行: 入力の中 273、組み込み 37） | 入力の中の呼び出しは 5. の図と表とすべて合う。`write_delinq_daily` の 2 回（`plsql/pkg_file_export.sql:320,324`）も 1 行に 2 件で載る | 無し |
| 5. | `scan/plsql/findings.csv`（動的 SQL 8、自律トランザクション 4、`WHEN OTHERS THEN NULL` 1） | 自律トランザクション 4、`WHEN OTHERS THEN NULL`（`plsql/pkg_dwh_loan_contract.sql:106`）は一致 | 動的 SQL は一覧 8・この文書 11。一覧は `PKG_PARTITION_UTIL` の 3 本の文を実行する所（`EXEC_DDL` :69）で 1 つに数え、この文書は文の形ごとに分けた（`plsql/pkg_partition_util.sql:80,92,109,165`）。数え方の違い |
| 6. | `scan/plsql/table_access.csv`（217 行） | 定数で書いた表の読み書きは合う | (1) `INDEXES` を表として挙げている（`UPDATE INDEXES` の読み違い。`plsql/pkg_partition_util.sql:166,168`）。(2) `PKG_PARTITION_UTIL` に表名を渡すパーティションの切り捨て・交換（`DWH_DELINQUENCY_DAILY`、`DWH_DEPOSIT_BALANCE`、`MRT_DELINQ_SUMMARY_D` ほか 8 表。5. の「表名を渡す呼び出し」）が表の削除として載らない。(3) カーソルを宣言した場所の都合で、呼び出し元の名前が一部ずれる |

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 1 棚卸し。マルチモード） |
