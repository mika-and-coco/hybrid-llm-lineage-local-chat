# PKG_FILE_EXPORT データフロー

> 対象: `plsql/pkg_file_export.sql`（本体 `:34-372`）、同じまとまりのシェル `shell/send_verify.sh`、`shell/send_file.sh`。根拠は「ファイル名:行番号」。`pkg_file_export.sql` の行は `:行番号` とだけ書くことがある。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> 関連: 手順は `30-detail-design.md`、サブシステム全体のつながりは `overall/30-dataflow.md`。

## 1. このパッケージのデータの流れ

```mermaid
flowchart LR
  ARG(["RUN の引数<br/>p_job_id・p_arg"])
  PD[("CTL_PROC_DATE<br/>処理日付管理")]
  RD[("RPT_DELINQ_DAILY_LIST<br/>延滞先日報")]
  RC[("RPT_COLLECTION_NOTICE<br/>督促リスト")]
  RM[("RPT_ 月次 6 表<br/>リスク管理債権ほか")]
  RUN["PKG_FILE_EXPORT.RUN<br/>ファイル書き出し"]
  FD[/"delinq_daily_list_処理日.csv<br/>collection_notice_処理日.csv"/]
  FS[/"延滞先一覧_処理日.csv<br/>共有フォルダ"/]
  FM[/"risk_loan ほか月次 6 本<br/>_対象月.csv"/]
  FSND[("CTL_FILE_SEND<br/>送信ファイル管理")]
  CC["PKG_CTL_COMMON<br/>実行管理共通"]
  SV["send_verify.sh<br/>送信ファイル確認"]
  SF["send_file.sh<br/>ファイル送信"]
  HU[/"HULFT utlsend<br/>CDWHS01〜08"/]
  DN[/"/cdwh/send/done<br/>送信済み"/]
  ARG --> RUN
  PD --> CC --> RUN
  RD --> RUN
  RC --> RUN
  RM --> RUN
  RUN --> FD
  RUN --> FS
  RUN --> FM
  RUN --> FSND
  RUN --> CC
  FSND --> SV
  FD --> SV
  FM --> SV
  FSND --> SF
  FD --> SF
  FM --> SF
  SF --> HU
  SF --> DN
  SF --> FSND
```

### 1.1 受け取るもの

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / 定数 / システムの値） | 使うサブプログラム | 用意する側 |
|---|---|---|---|---|
| `p_job_id` | ジョブ ID（引数） | 引数 | `RUN` | `run_plsql.sh` が環境変数 `JOB_ID`（ジョブの `env=`）から渡す（`shell/run_plsql.sh:33,49`） |
| `p_arg` | 種類（引数） | 引数 | `RUN` | `run_plsql.sh` がジョブの `prm=` の 2 語目から渡す（`shell/run_plsql.sh:50-52`） |
| `CTL_PROC_DATE.PROC_DATE` | 処理日 | テーブル（`PKG_CTL_COMMON.GET_PROC_DATE` 経由。シェルは `get_proc_date`） | `RUN`、`send_verify.sh`、`send_file.sh` | `PRC_SET_PROC_DATE`（`D01_010`。棚卸しの 3.） |
| `CTL_PROC_DATE.PROC_MONTH` | 月次処理の対象月（月初日） | テーブル（`PKG_CTL_COMMON.GET_PROC_MONTH` 経由） | `RUN` | 同上 |
| `RPT_DELINQ_DAILY_LIST` | 延滞先日報 | テーブル | `write_delinq_daily` | `PRC_RPT_DELINQ_DAILY_LIST`（`D10_010`） |
| `RPT_COLLECTION_NOTICE` | 督促リスト | テーブル | `write_collection` | `PRC_RPT_COLLECTION_NOTICE`（`D10_020`） |
| `RPT_RISK_LOAN_M` | リスク管理債権（当局向け） | テーブル | `write_risk_loan` | `PKG_RPT_RISK_LOAN`（`M04_010`） |
| `RPT_SELF_ASSESS_M` | 自己査定集計（当局向け） | テーブル | `write_self_assess` | `PRC_RPT_SELF_ASSESS`（`M04_020`） |
| `RPT_LARGE_EXPOSURE_M` | 大口信用供与等（当局向け） | テーブル | `write_large_exposure` | `PRC_RPT_LARGE_EXPOSURE`（`M04_030`） |
| `RPT_INDUSTRY_LOAN_M` | 業種別貸出金（当局向け） | テーブル | `write_industry_loan` | `PRC_RPT_INDUSTRY_LOAN`（`M04_040`） |
| `RPT_PROVISION_M` | 引当金算定基礎 | テーブル | `write_provision` | `PRC_RPT_PROVISION`（`M04_050`） |
| `RPT_MGMT_MONTHLY` | 経営会議月報 | テーブル | `write_mgmt_monthly` | `PRC_RPT_MGMT_MONTHLY`（`M05_010`） |
| `c_program_id`・`c_dir_send`・`c_dir_share`・`c_max_line` | プログラム ID・送信の置き場・共有フォルダの置き場・1 行の最大 | 定数 | `RUN`、`open_csv`、`write_*` | このパッケージ（`:36-39`） |
| 送信ファイル ID・ファイル名の接頭辞・見出し行 | — | 定数 | `RUN`、`write_*` | このパッケージ（`:121-123,319-356` ほか） |
| `SYSTIMESTAMP` | — | システムの値 | `register_file`、`send_file.sh` | DB |
| `PKG_CTL_COMMON.START_RUN` の戻り値 | 実行 ID | 戻り値 | `RUN` | `PKG_CTL_COMMON`（実行管理共通） |
| `CTL_FILE_SEND`（`PROC_DATE`・`SEND_STATUS`・`FILE_NAME`・`RECORD_CNT`・`FILE_ID`） | 送信ファイル管理 | テーブル | `send_verify.sh`、`send_file.sh` | このパッケージの `register_file`（2.10） |
| `/cdwh/send/<ファイル名>` | 送信ファイル | ファイル | `send_verify.sh`（行を数える）、`send_file.sh`（送る・移す） | このパッケージの `write_*`（2.1、2.3〜2.9） |
| `$1`（`KIND`） | 種類（シェルの引数） | 引数 | `send_verify.sh`、`send_file.sh` | ジョブの `prm=` |
| `CDWH_SEND`・`UTLSEND_CMD`・`UTLSEND_WAIT_SEC` | 送信のフォルダ【推測】・HULFT8 の配信要求コマンド utlsend・HULFT の同期転送で待つ上限（秒） | 定数（共通の環境の変数） | `send_verify.sh`、`send_file.sh` | `batch.env`（`shell/batch.env:39,55-57,59-60`） |

### 1.2 書き出すもの

| # | 名前 | 論理名 | 種類 | 操作（登録 / 更新 / 削除 / ファイル出力 / 戻り値） | サブプログラム | 項目数 | 受け取る側 |
|---:|---|---|---|---|---|---:|---|
| 1 | `delinq_daily_list_<処理日>.csv` | 延滞先日報ファイル【推測】 | ファイル（`/cdwh/send`） | ファイル出力 | `write_delinq_daily` | 13 | `send_verify.sh`・`send_file.sh` → HULFT `CDWHS01` → 営業店システム（`brn-app01`） |
| 2 | `延滞先一覧_<処理日>.csv` | 延滞先一覧【推測】 | ファイル（`/mnt/share/eigyo/cdwh`） | ファイル出力 | `write_delinq_daily` | 13 | 営業推進部（コメント。`:323`）。扱うシェルは無い |
| 3 | `collection_notice_<処理日>.csv` | 督促リストファイル【推測】 | ファイル（`/cdwh/send`） | ファイル出力 | `write_collection` | 13 | 同上 → `CDWHS02` → 営業店システム（`brn-app02`） |
| 4 | `risk_loan_<対象月>.csv` | リスク管理債権ファイル【推測】 | ファイル（`/cdwh/send`） | ファイル出力 | `write_risk_loan` | 8 | → `CDWHS03` → 当局報告システム |
| 5 | `self_assess_<対象月>.csv` | 自己査定集計ファイル【推測】 | ファイル（`/cdwh/send`） | ファイル出力 | `write_self_assess` | 7 | → `CDWHS04` → 当局報告システム |
| 6 | `large_exposure_<対象月>.csv` | 大口信用供与等ファイル【推測】 | ファイル（`/cdwh/send`） | ファイル出力 | `write_large_exposure` | 7 | → `CDWHS05` → 当局報告システム |
| 7 | `industry_loan_<対象月>.csv` | 業種別貸出金ファイル【推測】 | ファイル（`/cdwh/send`） | ファイル出力 | `write_industry_loan` | 5 | → `CDWHS06` → 当局報告システム |
| 8 | `provision_<対象月>.csv` | 引当金算定基礎ファイル【推測】 | ファイル（`/cdwh/send`） | ファイル出力 | `write_provision` | 6 | → `CDWHS07` → リスク管理システム |
| 9 | `mgmt_monthly_<対象月>.csv` | 経営会議月報ファイル【推測】 | ファイル（`/cdwh/send`） | ファイル出力 | `write_mgmt_monthly` | 6 | `send_file.sh` → `CDWHS08` → 経営管理システム（件数確認は無い） |
| 10 | `CTL_FILE_SEND` | 送信ファイル管理 | テーブル | 登録・更新（`MERGE`） | `register_file` | 8 | `send_verify.sh`、`send_file.sh`、運用ロール |
| 11 | `CTL_FILE_SEND` | 送信ファイル管理 | テーブル | 更新 | `send_file.sh` | 8 | 次に流す `send_file.sh`・`send_verify.sh`、運用ロール |
| 12 | `PKG_CTL_COMMON` の 4 本への引数 | 実行開始・エラーログ・正常終了・異常終了 | 引数（`CTL_JOB_RUN`・`CTL_ERROR_LOG`・ログファイルに書かれる） | 戻り値（外へ渡す値） | `RUN`、`register_file` | 12 | `PKG_CTL_COMMON`（実行管理共通） |
| 13 | `utlsend` の引数 | HULFT8 の配信要求コマンド utlsend | コマンドの引数 | 戻り値（外へ渡す値） | `send_file.sh` | 4 | HULFT |
| 14 | `/cdwh/send/done/<ファイル名>` | 送信済みのファイル【推測】 | ファイル（移動） | ファイル出力（`mv`） | `send_file.sh` | — （#1・#3〜#9 のファイルをそのまま移す） | 無し（扱う処理は入力に無い） |
| 15 | シェルのログ行 | — | 標準出力（JP1 が受け取る）と `/cdwh/log/shell_<日付>.log` | ファイル出力 | `send_verify.sh`、`send_file.sh`（`log_msg`） | 4 | JP1、運用担当 |
| 16 | 終了コード | — | シェルの戻り値 | 戻り値 | `send_verify.sh`、`send_file.sh` | 1（シェルごと） | JP1（`D10_040`・`D10_050`・`M04_070`・`M04_080`・`M05_030`） |

このパッケージは `DBMS_OUTPUT.PUT_LINE` を使わない（`:34-372`）。

## 2. 書き出すものごとの移送と編集

ファイルの項目に共通の編集（`30-detail-design.md` の 3.2〜3.4）:

- `q`: 二重引用符で囲み、中の `"` を `""` にする。NULL は `""`（`:50`）。
- `n`: `TO_CHAR(<値>, 'FM999999999999990.99999')` の右端の `.` を除く。NULL は空（`:57-60`）。
- `d`: `TO_CHAR(<値>, 'YYYY-MM-DD')`。引用符で囲まない（`:67`）。
- 基準月: `q(TO_CHAR(BASE_MONTH, 'YYYYMM'))`（`:177,199,221,243,264,286`）。

ファイルに共通のレイアウト（2.1〜2.9）: 区切りは `,`、文字列の項目は `"` で囲む、数値と日付（日次）は囲まない。1 行目は見出し行（`open_csv`。`:82`）。トレーラーは無い。行は `UTL_FILE.PUT_LINE` で書く。文字コードはヘッダーのコメントで UTF-8（`:17`）。行の終わりの文字は LF と考えられる【推測】（製品の標準の動きとして）。ファイルは同じ名前があれば置き換える【推測】（`'w'`。`:81`。`30-detail-design.md` の 3.5）。

### 2.1 delinq_daily_list_<処理日>.csv（ファイル出力、write_delinq_daily、`:116-136,319-321`）

- **対象の行**: `RPT_DELINQ_DAILY_LIST` の `BASE_DATE = g_proc_date`（処理日）の行。1 行を 1 行に書く（`:124-125`）。
- **並び順**: `BRANCH_CD, DELINQ_DAYS DESC, LOAN_NO`（取扱店番、延滞日数の降順、貸出番号。`:126`）。受け取る側が頼っているかは【不明】。
- **レイアウト**: 上の共通のとおり。置き場は `DIR_CDWH_SEND`（`/cdwh/send`）。ファイル名は `'delinq_daily_list_' || TO_CHAR(処理日, 'YYYYMMDD') || '.csv'`（`:313,319`）。見出し行は `BASE_DATE,BRANCH_CD,LOAN_NO,CUST_NO,CUST_NAME_KANJI,TEL_NO,ADDRESS,PRODUCT_NAME,DELINQ_DAYS,DELINQ_CLASS,UNPAID_PRINCIPAL,UNPAID_INTEREST,PRINCIPAL_BAL`（`:122-123`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1（見出し `BASE_DATE`） | 基準日【推測】 | 文字 10（`YYYY-MM-DD`）。元は `DATE` | `RPT_DELINQ_DAILY_LIST.BASE_DATE`（基準日） | 編集 | `d`（型のとおり。`30-detail-design.md` の 3.7） | — | `:128` |
| 2 | 2（`BRANCH_CD`） | 取扱店番【推測】 | 引用符つき文字。元は `VARCHAR2(4)` | `RPT_DELINQ_DAILY_LIST.BRANCH_CD`（取扱店番） | 編集 | `q`（型のとおり） | — | `:128` |
| 3 | 3（`LOAN_NO`） | 貸出番号【推測】 | 引用符つき文字。元は `VARCHAR2(14)` | `RPT_DELINQ_DAILY_LIST.LOAN_NO`（貸出番号） | 編集 | `q`（型のとおり） | — | `:128` |
| 4 | 4（`CUST_NO`） | 顧客番号【推測】 | 引用符つき文字。元は `VARCHAR2(10)` | `RPT_DELINQ_DAILY_LIST.CUST_NO`（顧客番号） | 編集 | `q`（型のとおり） | — | `:129` |
| 5 | 5（`CUST_NAME_KANJI`） | 氏名・名称【推測】 | 引用符つき文字。元は `VARCHAR2(120)` | `RPT_DELINQ_DAILY_LIST.CUST_NAME_KANJI`（氏名・名称） | 編集 | `q`（型のとおり） | — | `:129` |
| 6 | 6（`TEL_NO`） | 電話番号【推測】 | 引用符つき文字。元は `VARCHAR2(15)` | `RPT_DELINQ_DAILY_LIST.TEL_NO`（電話番号） | 編集 | `q`（型のとおり） | — | `:129` |
| 7 | 7（`ADDRESS`） | 住所【推測】 | 引用符つき文字。元は `VARCHAR2(400)` | `RPT_DELINQ_DAILY_LIST.ADDRESS`（住所） | 編集 | `q`（型のとおり） | — | `:130` |
| 8 | 8（`PRODUCT_NAME`） | 商品名【推測】 | 引用符つき文字。元は `VARCHAR2(80)` | `RPT_DELINQ_DAILY_LIST.PRODUCT_NAME`（商品名） | 編集 | `q`（型のとおり） | — | `:130` |
| 9 | 9（`DELINQ_DAYS`） | 延滞日数【推測】 | 数字。元は `NUMBER(5)` | `RPT_DELINQ_DAILY_LIST.DELINQ_DAYS`（延滞日数） | 編集 | `n`（型のとおり） | — | `:130` |
| 10 | 10（`DELINQ_CLASS`） | 延滞区分【推測】 | 引用符つき文字。元は `VARCHAR2(1)` | `RPT_DELINQ_DAILY_LIST.DELINQ_CLASS`（延滞区分） | 編集 | `q`（型のとおり） | — | `:131` |
| 11 | 11（`UNPAID_PRINCIPAL`） | 未収元金（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_DELINQ_DAILY_LIST.UNPAID_PRINCIPAL`（未収元金（円）） | 編集 | `n`（型のとおり） | — | `:131` |
| 12 | 12（`UNPAID_INTEREST`） | 未収利息（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_DELINQ_DAILY_LIST.UNPAID_INTEREST`（未収利息（円）） | 編集 | `n`（型のとおり） | — | `:132` |
| 13 | 13（`PRINCIPAL_BAL`） | 元金残高（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_DELINQ_DAILY_LIST.PRINCIPAL_BAL`（元金残高（円）） | 編集 | `n`（型のとおり） | — | `:132` |

見出しの 13 個と、`PUT_LINE` の連結の 13 個は、同じ順で 1 つずつ対になる（`:122-123,128-132`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 読む | 行が減る（処理日の行だけ） | `BASE_DATE = g_proc_date` | `:125` |

### 2.2 延滞先一覧_<処理日>.csv（ファイル出力、write_delinq_daily、`:116-136,323-324`）

- **対象の行**・**並び順**: 2.1 と同じ（同じサブプログラムを、置き場とファイル名だけ変えて呼ぶ。`:324`）。
- **レイアウト**: 2.1 と同じ（見出し行も同じ）。置き場は `DIR_CDWH_SHARE`（`/mnt/share/eigyo/cdwh`。`ddl/00_directory.sql:14`）。ファイル名は `'延滞先一覧_' || TO_CHAR(処理日, 'YYYYMMDD') || '.csv'`（`:313,324`）。送信ファイル管理には登録しない。書いた行数は `v_tmp_cnt` に入るが、どこにも使わない（`:306,324`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1（`BASE_DATE`） | 基準日【推測】 | 2.1 の #1 と同じ | `RPT_DELINQ_DAILY_LIST.BASE_DATE`（基準日） | 編集 | `d`（型のとおり。`30-detail-design.md` の 3.7） | — | `:128` |
| 2 | 2（`BRANCH_CD`） | 取扱店番【推測】 | 2.1 の #2 と同じ | `RPT_DELINQ_DAILY_LIST.BRANCH_CD`（取扱店番） | 編集 | `q`（型のとおり） | — | `:128` |
| 3 | 3（`LOAN_NO`） | 貸出番号【推測】 | 2.1 の #3 と同じ | `RPT_DELINQ_DAILY_LIST.LOAN_NO`（貸出番号） | 編集 | `q`（型のとおり） | — | `:128` |
| 4 | 4（`CUST_NO`） | 顧客番号【推測】 | 2.1 の #4 と同じ | `RPT_DELINQ_DAILY_LIST.CUST_NO`（顧客番号） | 編集 | `q`（型のとおり） | — | `:129` |
| 5 | 5（`CUST_NAME_KANJI`） | 氏名・名称【推測】 | 2.1 の #5 と同じ | `RPT_DELINQ_DAILY_LIST.CUST_NAME_KANJI`（氏名・名称） | 編集 | `q`（型のとおり） | — | `:129` |
| 6 | 6（`TEL_NO`） | 電話番号【推測】 | 2.1 の #6 と同じ | `RPT_DELINQ_DAILY_LIST.TEL_NO`（電話番号） | 編集 | `q`（型のとおり） | — | `:129` |
| 7 | 7（`ADDRESS`） | 住所【推測】 | 2.1 の #7 と同じ | `RPT_DELINQ_DAILY_LIST.ADDRESS`（住所） | 編集 | `q`（型のとおり） | — | `:130` |
| 8 | 8（`PRODUCT_NAME`） | 商品名【推測】 | 2.1 の #8 と同じ | `RPT_DELINQ_DAILY_LIST.PRODUCT_NAME`（商品名） | 編集 | `q`（型のとおり） | — | `:130` |
| 9 | 9（`DELINQ_DAYS`） | 延滞日数【推測】 | 2.1 の #9 と同じ | `RPT_DELINQ_DAILY_LIST.DELINQ_DAYS`（延滞日数） | 編集 | `n`（型のとおり） | — | `:130` |
| 10 | 10（`DELINQ_CLASS`） | 延滞区分【推測】 | 2.1 の #10 と同じ | `RPT_DELINQ_DAILY_LIST.DELINQ_CLASS`（延滞区分） | 編集 | `q`（型のとおり） | — | `:131` |
| 11 | 11（`UNPAID_PRINCIPAL`） | 未収元金（円）【推測】 | 2.1 の #11 と同じ | `RPT_DELINQ_DAILY_LIST.UNPAID_PRINCIPAL`（未収元金（円）） | 編集 | `n`（型のとおり） | — | `:131` |
| 12 | 12（`UNPAID_INTEREST`） | 未収利息（円）【推測】 | 2.1 の #12 と同じ | `RPT_DELINQ_DAILY_LIST.UNPAID_INTEREST`（未収利息（円）） | 編集 | `n`（型のとおり） | — | `:132` |
| 13 | 13（`PRINCIPAL_BAL`） | 元金残高（円）【推測】 | 2.1 の #13 と同じ | `RPT_DELINQ_DAILY_LIST.PRINCIPAL_BAL`（元金残高（円）） | 編集 | `n`（型のとおり） | — | `:132` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 読む | 行が減る（処理日の行だけ） | `BASE_DATE = g_proc_date` | `:125` |

### 2.3 collection_notice_<処理日>.csv（ファイル出力、write_collection、`:141-161,326-328`）

- **対象の行**: `RPT_COLLECTION_NOTICE` の `BASE_DATE = g_proc_date` の行。1 行を 1 行に書く（`:149-150`）。
- **並び順**: `BRANCH_CD, COLLECTION_STAGE DESC, LOAN_NO`（取扱店番、督促段階の降順、貸出番号。`:151`）。受け取る側が頼っているかは【不明】。
- **レイアウト**: 共通のとおり。置き場は `DIR_CDWH_SEND`。ファイル名は `'collection_notice_' || TO_CHAR(処理日, 'YYYYMMDD') || '.csv'`（`:326`）。見出し行は `BASE_DATE,BRANCH_CD,LOAN_NO,CUST_NAME_KANJI,CUST_NAME_KANA,TEL_NO,MOBILE_NO,ADDRESS,OLDEST_DUE_DATE,UNPAID_AMT,COLLECTION_STAGE,PAY_ACC_NO,DEPOSIT_BAL`（`:147-148`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1（`BASE_DATE`） | 基準日【推測】 | 文字 10（`YYYY-MM-DD`）。元は `DATE` | `RPT_COLLECTION_NOTICE.BASE_DATE`（基準日） | 編集 | `d`（型のとおり。`30-detail-design.md` の 3.7） | — | `:153` |
| 2 | 2（`BRANCH_CD`） | 取扱店番【推測】 | 引用符つき文字。元は `VARCHAR2(4)` | `RPT_COLLECTION_NOTICE.BRANCH_CD`（取扱店番） | 編集 | `q`（型のとおり） | — | `:153` |
| 3 | 3（`LOAN_NO`） | 貸出番号【推測】 | 引用符つき文字。元は `VARCHAR2(14)` | `RPT_COLLECTION_NOTICE.LOAN_NO`（貸出番号） | 編集 | `q`（型のとおり） | — | `:153` |
| 4 | 4（`CUST_NAME_KANJI`） | 氏名・名称（漢字）【推測】 | 引用符つき文字。元は `VARCHAR2(120)` | `RPT_COLLECTION_NOTICE.CUST_NAME_KANJI`（氏名・名称（漢字）） | 編集 | `q`（型のとおり） | — | `:154` |
| 5 | 5（`CUST_NAME_KANA`） | 氏名・名称（カナ）【推測】 | 引用符つき文字。元は `VARCHAR2(120)` | `RPT_COLLECTION_NOTICE.CUST_NAME_KANA`（氏名・名称（カナ）） | 編集 | `q`（型のとおり） | — | `:154` |
| 6 | 6（`TEL_NO`） | 電話番号【推測】 | 引用符つき文字。元は `VARCHAR2(15)` | `RPT_COLLECTION_NOTICE.TEL_NO`（電話番号） | 編集 | `q`（型のとおり） | — | `:154` |
| 7 | 7（`MOBILE_NO`） | 携帯電話番号【推測】 | 引用符つき文字。元は `VARCHAR2(15)` | `RPT_COLLECTION_NOTICE.MOBILE_NO`（携帯電話番号） | 編集 | `q`（型のとおり） | — | `:155` |
| 8 | 8（`ADDRESS`） | 住所【推測】 | 引用符つき文字。元は `VARCHAR2(400)` | `RPT_COLLECTION_NOTICE.ADDRESS`（住所） | 編集 | `q`（型のとおり） | — | `:155` |
| 9 | 9（`OLDEST_DUE_DATE`） | 最も古い未収の約定日【推測】 | 文字 10（`YYYY-MM-DD`）。元は `DATE` | `RPT_COLLECTION_NOTICE.OLDEST_DUE_DATE`（最も古い未収の約定日） | 編集 | `d`（型のとおり） | — | `:155` |
| 10 | 10（`UNPAID_AMT`） | 未収額（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_COLLECTION_NOTICE.UNPAID_AMT`（未収額（円）） | 編集 | `n`（型のとおり） | — | `:156` |
| 11 | 11（`COLLECTION_STAGE`） | 督促段階【推測】 | 引用符つき文字。元は `VARCHAR2(1)` | `RPT_COLLECTION_NOTICE.COLLECTION_STAGE`（督促段階） | 編集 | `q`（型のとおり） | — | `:156` |
| 12 | 12（`PAY_ACC_NO`） | 引落口座番号【推測】 | 引用符つき文字。元は `VARCHAR2(10)` | `RPT_COLLECTION_NOTICE.PAY_ACC_NO`（引落口座番号） | 編集 | `q`（型のとおり） | — | `:156` |
| 13 | 13（`DEPOSIT_BAL`） | 引落口座残高（円）【推測】 | 数字。元は `NUMBER(15)`（NULL を許す） | `RPT_COLLECTION_NOTICE.DEPOSIT_BAL`（引落口座残高（円）） | 編集 | `n`（型のとおり）。NULL なら空 | — | `:157`、`ddl/06_rpt.sql:60` |

見出しの 13 個と、連結の 13 個は、同じ順で対になる（`:147-148,153-157`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 読む | 行が減る（処理日の行だけ） | `BASE_DATE = g_proc_date` | `:150` |

### 2.4 risk_loan_<対象月>.csv（ファイル出力、write_risk_loan、`:166-183,332-334`）

- **対象の行**: `RPT_RISK_LOAN_M` の `BASE_MONTH = g_month`（対象月）の行。1 行を 1 行に書く（`:173-174`）。
- **並び順**: `CORP_INDIV_KBN`（法人個人区分（0:合計）。`:175`）。
- **レイアウト**: 共通のとおり。置き場は `DIR_CDWH_SEND`（`c_dir_send`。`:171`）。ファイル名は `'risk_loan_' || TO_CHAR(対象月, 'YYYYMM') || '.csv'`（`:314,332`）。見出し行は `BASE_MONTH,CORP_INDIV_KBN,BANKRUPT_ETC_AMT,DOUBTFUL_AMT,DELINQ_3M_AMT,RESTRUCT_AMT,NORMAL_AMT,TOTAL_AMT`（`:172`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1（`BASE_MONTH`） | 基準月（月初日）【推測】 | 引用符つき文字 6（`YYYYMM`）。元は `DATE` | `RPT_RISK_LOAN_M.BASE_MONTH`（基準月（月初日）） | 編集 | `TO_CHAR(…, 'YYYYMM')` → `q`（型のとおり。`30-detail-design.md` の 3.7） | — | `:177` |
| 2 | 2（`CORP_INDIV_KBN`） | 法人個人区分（0:合計）【推測】 | 引用符つき文字。元は `VARCHAR2(1)` | `RPT_RISK_LOAN_M.CORP_INDIV_KBN`（法人個人区分（0:合計）） | 編集 | `q`（型のとおり） | — | `:177` |
| 3 | 3（`BANKRUPT_ETC_AMT`） | 破産更生債権及びこれらに準ずる債権（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_RISK_LOAN_M.BANKRUPT_ETC_AMT`（破産更生債権及びこれらに準ずる債権（円）） | 編集 | `n`（型のとおり） | — | `:178` |
| 4 | 4（`DOUBTFUL_AMT`） | 危険債権（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_RISK_LOAN_M.DOUBTFUL_AMT`（危険債権（円）） | 編集 | `n`（型のとおり） | — | `:178` |
| 5 | 5（`DELINQ_3M_AMT`） | 三月以上延滞債権（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_RISK_LOAN_M.DELINQ_3M_AMT`（三月以上延滞債権（円）） | 編集 | `n`（型のとおり） | — | `:178` |
| 6 | 6（`RESTRUCT_AMT`） | 貸出条件緩和債権（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_RISK_LOAN_M.RESTRUCT_AMT`（貸出条件緩和債権（円）） | 編集 | `n`（型のとおり） | — | `:179` |
| 7 | 7（`NORMAL_AMT`） | 正常債権（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_RISK_LOAN_M.NORMAL_AMT`（正常債権（円）） | 編集 | `n`（型のとおり） | — | `:179` |
| 8 | 8（`TOTAL_AMT`） | 合計（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_RISK_LOAN_M.TOTAL_AMT`（合計（円）） | 編集 | `n`（型のとおり） | — | `:179` |

見出しの 8 個と、連結の 8 個は、同じ順で対になる（`:172,177-179`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 読む | 行が減る（対象月の行だけ） | `BASE_MONTH = g_month` | `:174` |

### 2.5 self_assess_<対象月>.csv（ファイル出力、write_self_assess、`:188-205,336-338`）

- **対象の行**: `RPT_SELF_ASSESS_M` の `BASE_MONTH = g_month` の行（`:195-196`）。
- **並び順**: `OBLIGOR_CLASS`（債務者区分。`:197`）。
- **レイアウト**: 共通のとおり。置き場は `DIR_CDWH_SEND`（`:193`）。ファイル名は `'self_assess_' || TO_CHAR(対象月, 'YYYYMM') || '.csv'`（`:336`）。見出し行は `BASE_MONTH,OBLIGOR_CLASS,CUST_CNT,LOAN_BAL,SECURED_AMT,UNSECURED_AMT,PROVISION_AMT`（`:194`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1（`BASE_MONTH`） | 基準月（月初日）【推測】 | 引用符つき文字 6（`YYYYMM`）。元は `DATE` | `RPT_SELF_ASSESS_M.BASE_MONTH`（基準月（月初日）） | 編集 | `TO_CHAR(…, 'YYYYMM')` → `q`（型のとおり。`30-detail-design.md` の 3.7） | — | `:199` |
| 2 | 2（`OBLIGOR_CLASS`） | 債務者区分【推測】 | 引用符つき文字。元は `VARCHAR2(2)` | `RPT_SELF_ASSESS_M.OBLIGOR_CLASS`（債務者区分） | 編集 | `q`（型のとおり） | — | `:199` |
| 3 | 3（`CUST_CNT`） | 先数【推測】 | 数字。元は `NUMBER(9)` | `RPT_SELF_ASSESS_M.CUST_CNT`（先数） | 編集 | `n`（型のとおり） | — | `:200` |
| 4 | 4（`LOAN_BAL`） | 債権額（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_SELF_ASSESS_M.LOAN_BAL`（債権額（円）） | 編集 | `n`（型のとおり） | — | `:200` |
| 5 | 5（`SECURED_AMT`） | 保全額（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_SELF_ASSESS_M.SECURED_AMT`（保全額（円）） | 編集 | `n`（型のとおり） | — | `:200` |
| 6 | 6（`UNSECURED_AMT`） | 未保全額（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_SELF_ASSESS_M.UNSECURED_AMT`（未保全額（円）） | 編集 | `n`（型のとおり） | — | `:201` |
| 7 | 7（`PROVISION_AMT`） | 引当額（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_SELF_ASSESS_M.PROVISION_AMT`（引当額（円）） | 編集 | `n`（型のとおり） | — | `:201` |

見出しの 7 個と、連結の 7 個は、同じ順で対になる（`:194,199-201`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 読む | 行が減る（対象月の行だけ） | `BASE_MONTH = g_month` | `:196` |

### 2.6 large_exposure_<対象月>.csv（ファイル出力、write_large_exposure、`:210-227,340-342`）

- **対象の行**: `RPT_LARGE_EXPOSURE_M` の `BASE_MONTH = g_month` の行（`:217-218`）。
- **並び順**: `CAPITAL_RATIO DESC, GROUP_CD`（自己資本に対する比率の降順、グループコード。`:219`）。
- **レイアウト**: 共通のとおり。置き場は `DIR_CDWH_SEND`（`:215`）。ファイル名は `'large_exposure_' || TO_CHAR(対象月, 'YYYYMM') || '.csv'`（`:340`）。見出し行は `BASE_MONTH,GROUP_CD,GROUP_NAME,CUST_CNT,EXPOSURE_AMT,CAPITAL_RATIO,LIMIT_EXCEED_FLG`（`:216`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1（`BASE_MONTH`） | 基準月（月初日）【推測】 | 引用符つき文字 6（`YYYYMM`）。元は `DATE` | `RPT_LARGE_EXPOSURE_M.BASE_MONTH`（基準月（月初日）） | 編集 | `TO_CHAR(…, 'YYYYMM')` → `q`（型のとおり。`30-detail-design.md` の 3.7） | — | `:221` |
| 2 | 2（`GROUP_CD`） | グループコード【推測】 | 引用符つき文字。元は `VARCHAR2(8)` | `RPT_LARGE_EXPOSURE_M.GROUP_CD`（グループコード） | 編集 | `q`（型のとおり） | — | `:221` |
| 3 | 3（`GROUP_NAME`） | グループ名【推測】 | 引用符つき文字。元は `VARCHAR2(120)`（NULL を許す） | `RPT_LARGE_EXPOSURE_M.GROUP_NAME`（グループ名） | 編集 | `q`（型のとおり）。NULL なら `""` | — | `:222`、`ddl/06_rpt.sql:145` |
| 4 | 4（`CUST_CNT`） | 構成先数【推測】 | 数字。元は `NUMBER(5)` | `RPT_LARGE_EXPOSURE_M.CUST_CNT`（構成先数） | 編集 | `n`（型のとおり） | — | `:222` |
| 5 | 5（`EXPOSURE_AMT`） | 与信額（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_LARGE_EXPOSURE_M.EXPOSURE_AMT`（与信額（円）） | 編集 | `n`（型のとおり） | — | `:222` |
| 6 | 6（`CAPITAL_RATIO`） | 自己資本に対する比率（%）【推測】 | 数字（小数 4 桁まで）。元は `NUMBER(7,4)` | `RPT_LARGE_EXPOSURE_M.CAPITAL_RATIO`（自己資本に対する比率（%）） | 編集 | `n`（型のとおり）。小数部の末尾の 0 は付かないと考えられる【推測】（`30-detail-design.md` の 3.3） | — | `:223` |
| 7 | 7（`LIMIT_EXCEED_FLG`） | 行内上限超過フラグ【推測】 | 引用符つき文字。元は `CHAR(1)` | `RPT_LARGE_EXPOSURE_M.LIMIT_EXCEED_FLG`（行内上限超過フラグ） | 編集 | `q`（型のとおり） | — | `:223` |

見出しの 7 個と、連結の 7 個は、同じ順で対になる（`:216,221-223`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 読む | 行が減る（対象月の行だけ） | `BASE_MONTH = g_month` | `:218` |

### 2.7 industry_loan_<対象月>.csv（ファイル出力、write_industry_loan、`:232-248,344-346`）

- **対象の行**: `RPT_INDUSTRY_LOAN_M` の `BASE_MONTH = g_month` の行（`:239-240`）。
- **並び順**: `REPORT_INDUSTRY_CD`（報告用業種区分。`:241`）。
- **レイアウト**: 共通のとおり。置き場は `DIR_CDWH_SEND`（`:237`）。ファイル名は `'industry_loan_' || TO_CHAR(対象月, 'YYYYMM') || '.csv'`（`:344`）。見出し行は `BASE_MONTH,REPORT_INDUSTRY_CD,INDUSTRY_NAME,CUST_CNT,LOAN_BAL`（`:238`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1（`BASE_MONTH`） | 基準月（月初日）【推測】 | 引用符つき文字 6（`YYYYMM`）。元は `DATE` | `RPT_INDUSTRY_LOAN_M.BASE_MONTH`（基準月（月初日）） | 編集 | `TO_CHAR(…, 'YYYYMM')` → `q`（型のとおり。`30-detail-design.md` の 3.7） | — | `:243` |
| 2 | 2（`REPORT_INDUSTRY_CD`） | 報告用業種区分【推測】 | 引用符つき文字。元は `VARCHAR2(3)` | `RPT_INDUSTRY_LOAN_M.REPORT_INDUSTRY_CD`（報告用業種区分） | 編集 | `q`（型のとおり） | — | `:243` |
| 3 | 3（`INDUSTRY_NAME`） | 報告用業種名【推測】 | 引用符つき文字。元は `VARCHAR2(100)` | `RPT_INDUSTRY_LOAN_M.INDUSTRY_NAME`（報告用業種名） | 編集 | `q`（型のとおり） | — | `:244` |
| 4 | 4（`CUST_CNT`） | 先数【推測】 | 数字。元は `NUMBER(9)` | `RPT_INDUSTRY_LOAN_M.CUST_CNT`（先数） | 編集 | `n`（型のとおり） | — | `:244` |
| 5 | 5（`LOAN_BAL`） | 貸出金残高（百万円、切り捨て）【推測】 | 数字。元は `NUMBER(15)` | `RPT_INDUSTRY_LOAN_M.LOAN_BAL`（貸出金残高（百万円、切り捨て）） | 編集 | `n`（型のとおり）。百万円への換算はこのパッケージではしない（表の値のまま） | — | `:244` |

見出しの 5 個と、連結の 5 個は、同じ順で対になる（`:238,243-244`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 読む | 行が減る（対象月の行だけ） | `BASE_MONTH = g_month` | `:240` |

### 2.8 provision_<対象月>.csv（ファイル出力、write_provision、`:253-270,348-350`）

- **対象の行**: `RPT_PROVISION_M` の `BASE_MONTH = g_month` の行（`:260-261`）。
- **並び順**: `OBLIGOR_CLASS`（債務者区分。`:262`）。
- **レイアウト**: 共通のとおり。置き場は `DIR_CDWH_SEND`（`:258`）。ファイル名は `'provision_' || TO_CHAR(対象月, 'YYYYMM') || '.csv'`（`:348`）。見出し行は `BASE_MONTH,OBLIGOR_CLASS,LOAN_BAL,UNSECURED_AMT,PROVISION_RATE,PROVISION_AMT`（`:259`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1（`BASE_MONTH`） | 基準月（月初日）【推測】 | 引用符つき文字 6（`YYYYMM`）。元は `DATE` | `RPT_PROVISION_M.BASE_MONTH`（基準月（月初日）） | 編集 | `TO_CHAR(…, 'YYYYMM')` → `q`（型のとおり。`30-detail-design.md` の 3.7） | — | `:264` |
| 2 | 2（`OBLIGOR_CLASS`） | 債務者区分【推測】 | 引用符つき文字。元は `VARCHAR2(2)` | `RPT_PROVISION_M.OBLIGOR_CLASS`（債務者区分） | 編集 | `q`（型のとおり） | — | `:264` |
| 3 | 3（`LOAN_BAL`） | 債権額（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_PROVISION_M.LOAN_BAL`（債権額（円）） | 編集 | `n`（型のとおり） | — | `:265` |
| 4 | 4（`UNSECURED_AMT`） | 未保全額（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_PROVISION_M.UNSECURED_AMT`（未保全額（円）） | 編集 | `n`（型のとおり） | — | `:265` |
| 5 | 5（`PROVISION_RATE`） | 引当率【推測】 | 数字（小数 5 桁まで）。元は `NUMBER(7,5)` | `RPT_PROVISION_M.PROVISION_RATE`（引当率） | 編集 | `n`（型のとおり）。整数部が 0 なら `0.` で始まる（書式の `0`。`:60`）。小数部の末尾の 0 は付かないと考えられる【推測】 | — | `:266` |
| 6 | 6（`PROVISION_AMT`） | 引当額（円）【推測】 | 数字。元は `NUMBER(15)` | `RPT_PROVISION_M.PROVISION_AMT`（引当額（円）） | 編集 | `n`（型のとおり） | — | `:266` |

見出しの 6 個と、連結の 6 個は、同じ順で対になる（`:259,264-266`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 読む | 行が減る（対象月の行だけ） | `BASE_MONTH = g_month` | `:261` |

### 2.9 mgmt_monthly_<対象月>.csv（ファイル出力、write_mgmt_monthly、`:275-292,354-356`）

- **対象の行**: `RPT_MGMT_MONTHLY` の `BASE_MONTH = g_month` の行（`:282-283`）。
- **並び順**: `ITEM_CD`（項目コード。`:284`）。
- **レイアウト**: 共通のとおり。置き場は `DIR_CDWH_SEND`（`:280`）。ファイル名は `'mgmt_monthly_' || TO_CHAR(対象月, 'YYYYMM') || '.csv'`（`:354`）。見出し行は `BASE_MONTH,ITEM_CD,ITEM_NAME,CURR_VALUE,PREV_VALUE,YOY_VALUE`（`:281`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 1（`BASE_MONTH`） | 基準月（月初日）【推測】 | 引用符つき文字 6（`YYYYMM`）。元は `DATE` | `RPT_MGMT_MONTHLY.BASE_MONTH`（基準月（月初日）） | 編集 | `TO_CHAR(…, 'YYYYMM')` → `q`（型のとおり。`30-detail-design.md` の 3.7） | — | `:286` |
| 2 | 2（`ITEM_CD`） | 項目コード【推測】 | 引用符つき文字。元は `VARCHAR2(20)` | `RPT_MGMT_MONTHLY.ITEM_CD`（項目コード） | 編集 | `q`（型のとおり） | — | `:286` |
| 3 | 3（`ITEM_NAME`） | 項目名【推測】 | 引用符つき文字。元は `VARCHAR2(200)` | `RPT_MGMT_MONTHLY.ITEM_NAME`（項目名） | 編集 | `q`（型のとおり） | — | `:287` |
| 4 | 4（`CURR_VALUE`） | 当月値【推測】 | 数字（小数 4 桁まで）。元は `NUMBER(18,4)`（NULL を許す） | `RPT_MGMT_MONTHLY.CURR_VALUE`（当月値） | 編集 | `n`（型のとおり）。NULL なら空 | — | `:287`、`ddl/06_rpt.sql:221` |
| 5 | 5（`PREV_VALUE`） | 前月値【推測】 | 同上 | `RPT_MGMT_MONTHLY.PREV_VALUE`（前月値） | 編集 | `n`（型のとおり）。NULL なら空 | — | `:288`、`ddl/06_rpt.sql:222` |
| 6 | 6（`YOY_VALUE`） | 前年同月値【推測】 | 同上 | `RPT_MGMT_MONTHLY.YOY_VALUE`（前年同月値） | 編集 | `n`（型のとおり）。NULL なら空 | — | `:288`、`ddl/06_rpt.sql:223` |

見出しの 6 個と、連結の 6 個は、同じ順で対になる（`:281,286-288`）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 読む | 行が減る（対象月の行だけ） | `BASE_MONTH = g_month` | `:283` |

### 2.10 CTL_FILE_SEND（登録・更新（MERGE）、register_file、`:96-108`）

- **対象の行**: `RUN` が登録する 8 本のファイルのうち、その回の種類の分（`DAILY` は 2 行、`MONTHLY_REG` は 5 行、`MONTHLY_MGMT` は 1 行）。キーは `FILE_ID`・`PROC_DATE`（主キー。`ddl/02_ctl.sql:83`）。同じキーの行があれば更新、無ければ登録（`:97-98`）。
- **並び順**: 無し。
- **レイアウト**: テーブル（`ddl/02_ctl.sql:74-84`）。8 列すべてを下に載せる。

区分は、このまとまりの中で通った順に書く（登録または更新の後、`send_file.sh` が 2.11 で更新する）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `FILE_ID` | ファイルID | `VARCHAR2(20)` NOT NULL | `RUN` が `register_file` に渡す定数（`'DELINQ_DAILY_LIST'`・`'COLLECTION_NOTICE'`・`'RISK_LOAN'`・`'SELF_ASSESS'`・`'LARGE_EXPOSURE'`・`'INDUSTRY_LOAN'`・`'PROVISION'`・`'MGMT_MONTHLY'`） | 固定値（登録のとき）／変更なし（更新のとき。照合のキー） | ファイルごとの定数（`30-detail-design.md` の 3.1 の型 B） | 種類ごとに 1.2 の #1・#3〜#9 のどれか | `:107-108`、`:321,328,334,338,342,346,350,356` |
| 2 | `PROC_DATE` | 処理日 | `DATE` NOT NULL | `g_proc_date` ← `PKG_CTL_COMMON.GET_PROC_DATE` ← `CTL_PROC_DATE.PROC_DATE`（処理日） | 移送（登録のとき）／変更なし（更新のとき。照合のキー） | 変えない。月次でも処理日を入れる（対象月ではない） | — | `:97,108`、`:311` |
| 3 | `FILE_NAME` | ファイル名 | `VARCHAR2(200)` NOT NULL | 定数の接頭辞と `CTL_PROC_DATE.PROC_DATE`（日次）または `CTL_PROC_DATE.PROC_MONTH`（月次） | 編集 | 1. 処理日を `TO_CHAR(…, 'YYYYMMDD')`、対象月を `TO_CHAR(…, 'YYYYMM')` にする（`:313-314`）。2. `<接頭辞> || <1 の文字> || '.csv'` をつなぐ（`:319` ほか）。登録・更新とも同じ値 | — | `:100,108` |
| 4 | `CREATE_TS` | 作成日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | — | 登録・更新とも | `:101,108` |
| 5 | `RECORD_CNT` | 出力件数 | `NUMBER(12)` | `write_*` が書いた明細の行数（`p_cnt`） | 編集 | 1. 0 を入れる（`:120` ほか）。2. 明細を 1 行書くごとに 1 を足す（`:133` ほか）。見出し行は数えない | — | `:102,108` |
| 6 | `SEND_STATUS` | 送信状態（0:未送信 1:送信済 9:送信失敗） | `VARCHAR2(1)` NOT NULL | 定数 `'0'` | 固定値 → 固定値（更新。`send_file.sh` が `'1'` か `'9'`。2.11 の #6） | 登録・更新とも `'0'` にする | — | `:103,108` |
| 7 | `SEND_TS` | 送信日時 | `TIMESTAMP` | 定数 `NULL` | 固定値 → システム値（更新。`send_file.sh`。2.11 の #7） | 登録・更新とも NULL にする | — | `:104,108` |
| 8 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 → システム値（更新。`send_file.sh`。2.11 の #8） | — | — | `:105,108` |

DDL の 8 列（`ddl/02_ctl.sql:75-82`）と、`INSERT` の列（`:107`）・`UPDATE` の `SET`（`:100-105`）を照らした。`INSERT` は 8 列すべてを指定し、`UPDATE` は `FILE_ID`・`PROC_DATE` 以外の 6 列を指定する。漏れは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 登録 | 1 ファイル 1 行 | `FILE_ID`・`PROC_DATE` | `:96-98` |

### 2.11 CTL_FILE_SEND（更新、send_file.sh、`shell/send_file.sh:91-93`）

- **対象の行**: `PROC_DATE` が処理日（`get_proc_date`）で、`FILE_NAME` がそのとき送ったファイル名の行（`shell/send_file.sh:92`）。送るのは、その処理日の `SEND_STATUS = '0'` の行のうち、種類に合うもの（`shell/send_file.sh:56-57,68-69`）。ファイル名の形が合わないもの（`:71-75`）は更新しない。
- **並び順**: 無し（送る順は `FILE_ID` の順。`shell/send_file.sh:57`）。
- **レイアウト**: テーブル。8 列すべてを下に載せる。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `FILE_ID` | ファイルID | `VARCHAR2(20)` | — | 変更なし | — | — | `shell/send_file.sh:91` |
| 2 | `PROC_DATE` | 処理日 | `DATE` | — | 変更なし（条件にだけ使う） | — | — | `shell/send_file.sh:92` |
| 3 | `FILE_NAME` | ファイル名 | `VARCHAR2(200)` | — | 変更なし（条件にだけ使う） | — | — | `shell/send_file.sh:92` |
| 4 | `CREATE_TS` | 作成日時 | `TIMESTAMP` | — | 変更なし | — | — | `shell/send_file.sh:91` |
| 5 | `RECORD_CNT` | 出力件数 | `NUMBER(12)` | — | 変更なし | — | — | `shell/send_file.sh:91` |
| 6 | `SEND_STATUS` | 送信状態（0:未送信 1:送信済 9:送信失敗） | `VARCHAR2(1)` | 定数 `1` / `9`（シェルの変数 `STATUS`） | 固定値 | `utlsend` の終了ステータスが 0 なら `'1'`、0 以外なら `'9'`（`shell/send_file.sh:79-80,86-87`） | 終了ステータスで切り替え | `shell/send_file.sh:91` |
| 7 | `SEND_TS` | 送信日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | 送れなかったとき（`'9'`）も入れる | — | `shell/send_file.sh:91` |
| 8 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | — | — | `shell/send_file.sh:91` |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 読む | 行が減る（処理日の未送信だけ） | `PROC_DATE = 処理日 AND SEND_STATUS = '0'` | `shell/send_file.sh:56-57` |
| 選ぶ | 行が減る（種類に合うファイルだけ） | `file_id_of` が空でない | `shell/send_file.sh:68-69` |
| 選ぶ | 行が減る（ファイル名の形が合うものだけ。合わないものは失敗に数える） | `^[a-z_]+_[0-9]{6,8}\.csv$` | `shell/send_file.sh:71-75` |

### 2.12 PKG_CTL_COMMON の 4 本への引数（戻り値（外へ渡す値）、RUN・register_file）

- **対象の行**: `START_RUN` は 1 回の実行で 1 回、`LOG_ERROR` は登録したファイルごとに 1 回、`END_RUN` は正常のとき 1 回、`FAIL_RUN` はエラーのとき 1 回。受け取った `PKG_CTL_COMMON` が `CTL_JOB_RUN`（実行管理）・`CTL_ERROR_LOG`（エラーログ）・`/cdwh/log/cdwh_<処理日>.log` に書く（`plsql/pkg_ctl_common.sql:126-132,153-158,176-188,219-243`）。そこから先は `PKG_CTL_COMMON` の設計書の範囲である。
- **並び順**: 無し。
- **レイアウト**: 引数の並び（位置で渡す）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `START_RUN` の `p_program_id` | プログラム ID | `VARCHAR2` | 定数 `c_program_id` = `'PKG_FILE_EXPORT'` | 固定値 | — | — | `:36,310` |
| 2 | `START_RUN` の `p_job_id` | ジョブ ID | `VARCHAR2` | 引数 `p_job_id` | 移送 | — | — | `:310` |
| 3 | `LOG_ERROR` の `p_run_id` | 実行 ID | `NUMBER` | `g_run_id` ← `START_RUN` の戻り値 | 移送 | — | — | `:109,310` |
| 4 | `LOG_ERROR` の `p_severity` | 重要度（I:情報 W:警告 E:エラー） | `VARCHAR2` | 定数 `'I'` | 固定値 | — | — | `:109` |
| 5 | `LOG_ERROR` の `p_err_code` | エラーコード | `VARCHAR2` | 定数 `NULL` | 固定値 | — | — | `:109` |
| 6 | `LOG_ERROR` の `p_err_msg` | エラーメッセージ | `VARCHAR2` | `write_*` が書いた明細の行数（`p_cnt`） | 編集 | `'ファイルを書き出しました（' || p_cnt || ' 件）'`。数値は暗黙に文字になる（整数なので書式による違いは出ないと考えられる【推測】） | — | `:110` |
| 7 | `LOG_ERROR` の `p_key_info` | 対象キー | `VARCHAR2` | ファイル名（2.10 の #3 と同じ値） | 移送 | — | — | `:110` |
| 8 | `END_RUN` の `p_run_id` | 実行 ID | `NUMBER` | `g_run_id` | 移送 | — | 正常のとき | `:364` |
| 9 | `END_RUN` の `p_in_cnt` | 入力件数 | `NUMBER` | `v_total` | 編集 | 1. 0 を入れる（`:307`）。2. 登録したファイルごとに、書いた明細の行数を足す（`:322,329,335,339,343,347,351,357`）。共有フォルダの延滞先一覧の行数は足さない | 正常のとき | `:364` |
| 10 | `END_RUN` の `p_out_cnt` | 出力件数 | `NUMBER` | `v_total` | 編集 | #9 と同じ値 | 正常のとき | `:364` |
| 11 | `FAIL_RUN` の `p_run_id` | 実行 ID | `NUMBER` | `g_run_id` | 移送 | `START_RUN` が失敗していれば NULL | エラーのとき | `:369` |
| 12 | `FAIL_RUN` の `p_message` | メッセージ | `VARCHAR2` | `SQLERRM` | システム値 | — | エラーのとき | `:369` |

### 2.13 utlsend の引数（戻り値（外へ渡す値）、send_file.sh、`shell/send_file.sh:77`）

- **対象の行**: 送るファイルごとに 1 回（2.11 の絞り込みを通ったもの）。
- **並び順**: `CTL_FILE_SEND.FILE_ID` の順（`shell/send_file.sh:57`）。
- **レイアウト**: コマンドの引数。コマンドは `UTLSEND_CMD`（既定で `utlsend`。`shell/batch.env:57`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `-f` | HULFT のファイル ID | 文字 7 | `CTL_FILE_SEND.FILE_NAME`（ファイル名）の頭と、引数 `$1`（種類） | 編集 | `file_id_of` で、種類とファイル名の頭の組から `CDWHS01`〜`CDWHS08` に切り替える（`30-detail-design.md` の 3.16 の表） | 組が無ければ送らない | `shell/send_file.sh:36-48,68` |
| 2 | `-file` | 送るファイル | 文字 | `CDWH_SEND`（`/cdwh/send`）と `CTL_FILE_SEND.FILE_NAME`（ファイル名） | 編集 | `${CDWH_SEND}/${FNAME}` をつなぐ | — | `shell/send_file.sh:77`、`shell/batch.env:39` |
| 3 | `-sync` | 同期転送 | — | 定数 | 固定値 | — | — | `shell/send_file.sh:77` |
| 4 | `-w` | HULFT の同期転送で待つ上限（秒） | 数字 | `UTLSEND_WAIT_SEC` = `1800` | 固定値 | — | — | `shell/send_file.sh:77`、`shell/batch.env:60` |

HULFT が送り先と転送の扱いを決める配信管理情報は `data/hulft/hulft_snd.prm`（`30-detail-design.md` の 3.16）。

### 2.14 /cdwh/send/done/<ファイル名>（ファイル出力（移動）、send_file.sh、`shell/send_file.sh:83`）

- **対象の行**: `utlsend` の終了ステータスが 0 だったファイル（`shell/send_file.sh:79-85`）。
- **並び順**: 無し。
- **レイアウト**: `mv -f` でファイルをそのまま移すので、中身と名前は 2.1・2.3〜2.9 のまま。同じ名前があれば置き換える（`-f`）。移せなければ `W` のログだけを出して、送信状態は `'1'` にする（`shell/send_file.sh:83-85,91`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | ファイル全体 | 送信済みのファイル【推測】 | — | `/cdwh/send/<ファイル名>` | 移送 | 中身を変えない | 送れたとき | `shell/send_file.sh:83` |

### 2.15 シェルのログ行（ファイル出力、send_verify.sh・send_file.sh、`shell/batch.env:68-75`）

- **対象の行**: `log_msg` を呼ぶごとに 1 行。標準出力（JP1 が受け取る）と、`/cdwh/log/shell_<日付>.log` への追記の両方に書く（`shell/batch.env:67,73-74`）。日付は `date` の値で、処理日ではない。
- **並び順**: 書いた順。
- **レイアウト**: `<日時> [<重要度>] <プログラム名> <メッセージ>` を空白でつなぐ（`shell/batch.env:72`）。メッセージの一覧は `20-basic-design.md` の 6.2。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | 日時 | — | 文字（`YYYY-MM-DD HH:MM:SS`） | `date` | システム値 → 編集 | `date '+%Y-%m-%d %H:%M:%S'` | — | `shell/batch.env:72` |
| 2 | 重要度 | — | `[I]` / `[W]` / `[E]` | `log_msg` の 1 番目の引数（呼ぶ所の定数） | 固定値 → 編集 | `[` と `]` で囲む | — | `shell/batch.env:72` |
| 3 | プログラム名 | — | 文字 | `PROG_NAME`（`send_verify.sh` / `send_file.sh`） | 固定値 | — | — | `shell/send_verify.sh:15`、`shell/send_file.sh:23`、`shell/batch.env:72` |
| 4 | メッセージ | — | 文字 | 呼ぶ所の定数と変数（ファイル名、件数、種類、処理日、`utlsend` の終了ステータス） | 編集 | 定数と変数をつなぐ | — | `shell/send_verify.sh:23,29,35,48,54,56,63,66`、`shell/send_file.sh:29,32,53,59,66,72,82,84,89,93,97` |

### 2.16 終了コード（戻り値、send_verify.sh・send_file.sh）

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `send_verify.sh` の終了コード | — | 整数 | 照合の結果 | 固定値（`exit 0` / `exit 8`） | 照合した数が 0、または不一致が 1 以上なら 8。種類の誤り・処理日が取れない・送信ファイル管理が読めないときも 8。それ以外は 0 | — | `shell/send_verify.sh:16,23,30,36,62-68` |
| 2 | `send_file.sh` の終了コード | — | 整数 | 送信の結果 | 固定値（`exit 0` / `exit 8`） | 失敗の数（形の誤り、`utlsend` の 0 以外、記録の失敗）が 1 以上なら 8。種類の誤り・送信済みフォルダが作れない・処理日が取れない・送信ファイル管理が読めないときも 8。それ以外は 0 | — | `shell/send_file.sh:24,29,32,54,60,98-101` |

## 3. 書き出しに使われない入力

- `RPT_` の 8 表の監査列 `INS_PROC_DATE`（登録処理日）・`UPD_PROC_DATE`（更新処理日）・`INS_RUN_ID`（登録実行ID）・`UPD_TS`（更新日時）: `SELECT *` で読むが、どのファイルにも書かない（`ddl/06_rpt.sql:22-25,61-64,95-98,123-126,150-153,176-179,200-203,224-227`）。業務の列は、8 表ともすべてファイルに書く。
- `RPT_DELINQ_DAILY_LIST.BASE_DATE`・`RPT_COLLECTION_NOTICE.BASE_DATE`・月次 6 表の `BASE_MONTH`: 条件にも使い、ファイルにも書く。
- `CTL_PROC_DATE.PROC_MONTH`（`g_month`）: `DAILY` のときは読むが使わない（`:312,314`）。`CTL_PROC_DATE.PROC_DATE`（`g_proc_date`）: 月次のときは `CTL_FILE_SEND.PROC_DATE` にだけ使う。
- `v_tmp_cnt`（共有フォルダの延滞先一覧の行数）: 受けるだけで、どこにも使わない（`:306,324`）。
- `CTL_FILE_SEND.RECORD_CNT`: `send_verify.sh` が照合にだけ使う（`shell/send_verify.sh:32,53`）。`CTL_FILE_SEND.FILE_ID`: シェルでは並び順にだけ使う（`shell/send_verify.sh:33`、`shell/send_file.sh:57`）。

## 4. サンプルデータで確かめたこと

無し。テーブルのデータと入出力ファイルの実物は渡されていない（棚卸しの「サンプルデータ」）。`data/hulft/` は HULFT の管理情報のパラメーターファイルで、送信の定義の確かめ（`30-detail-design.md` の 3.16）にだけ使った。

### 4.1 検算

無し（入力のデータも出力のデータも無い）。

### 4.2 データで分かったこと

無し。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 10「ファイル書き出し」） |
