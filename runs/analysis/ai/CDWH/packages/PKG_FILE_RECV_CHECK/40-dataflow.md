# PKG_FILE_RECV_CHECK データフロー

> 対象: まとまり 3「処理日と受信の照合・自己査定の取込」。`PRC_SET_PROC_DATE`、`PKG_FILE_RECV_CHECK`、`PRC_STG_SIN_RATING_LOAD`（`plsql/prc_set_proc_date.sql`、`plsql/pkg_file_recv_check.sql`、`plsql/prc_stg_sin_rating_load.sql`）と、起動シェル `day_start.sh`・`recv_wait.sh`・`load_cif.sh`・`load_loan.sh`・`load_acc.sh`・`load_sin.sh`。根拠は「ファイル名:行番号」。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> 関連: 手順は `30-detail-design.md`、サブシステム全体のつながりは `overall/30-dataflow.md`。
> 入口: このまとまりの入口は、ジョブから渡る値（`prm=` の群、環境変数 `JOB_ID`）、`CTL_PROC_DATE`（処理日付管理）と `MST_CALENDAR`（営業日カレンダー）の値、受信ファイルである。シェルも同じまとまりに入れたので、シェルが書く値もここに書く。

## 1. このパッケージのデータの流れ

```mermaid
flowchart LR
  CAL[(MST_CALENDAR<br/>営業日カレンダー)] --> SPD[PRC_SET_PROC_DATE<br/>処理日付更新]
  ARG1([NEXT<br/>day_start.sh]) --> SPD
  SPD --> PD[(CTL_PROC_DATE<br/>処理日付管理)]
  PD --> LD[load_cif / load_loan / load_acc<br/>取込]
  PD --> LS[load_sin.sh<br/>自己査定ファイル取込]
  PD --> FRC[PKG_FILE_RECV_CHECK.RUN<br/>受信ファイル件数照合]
  PD --> SIN[PRC_STG_SIN_RATING_LOAD<br/>自己査定結果取込]
  DAT[/受信ファイル 11 本 .dat/] --> LD
  LD -->|SQL*Loader| STG[(STG_ の 11 表)]
  LD -->|MERGE| FR[(CTL_FILE_RECV<br/>受信ファイル管理)]
  CSV[/sin_rating.csv<br/>自己査定結果/] --> LS
  LS -->|cp| EXT[(STG_SIN_RATING_EXT<br/>自己査定結果（外部表）)]
  LS -->|MERGE| FR
  EXT --> SIN
  OC[(MST_OBLIGOR_CLASS<br/>債務者区分マスタ)] --> SIN
  SIN --> SR[(STG_SIN_RATING<br/>自己査定結果（取込）)]
  STG --> FRC
  SR --> FRC
  ARG2([群 CIF/LOAN/ACC/SIN]) --> FRC
  FRC -->|UPDATE| FR
  SPD & FRC & SIN --> CC[PKG_CTL_COMMON<br/>実行管理共通]
```

### 1.1 受け取るもの

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / 定数 / システムの値） | 使うサブプログラム | 用意する側 |
|---|---|---|---|---|
| `p_job_id` | ジョブ ID【推測】 | 引数 | 3 本とも（`START_RUN` に渡すだけ） | JP1 の `env="JOB_ID=..."` → `run_plsql.sh`（`shell/run_plsql.sh:33,49`） |
| `p_mode` | 処理モード【推測】 | 引数 | `PRC_SET_PROC_DATE` | `day_start.sh` が定数 `NEXT`（`shell/day_start.sh:20`） |
| `p_date` | 処理日（YYYYMMDD）【推測】 | 引数 | `PRC_SET_PROC_DATE`（`SET` のときだけ） | ジョブからは渡らない（既定 NULL） |
| `p_arg` | 群【推測】 | 引数 | `PKG_FILE_RECV_CHECK.RUN` | JP1 の `prm=`（`CIF`/`LOAN`/`ACC`/`SIN`） |
| `MST_CALENDAR` | 営業日カレンダー | テーブル | `PRC_SET_PROC_DATE` | 入力の中で書く処理は無い（初期値は `00_param.sql`。棚卸し 6.） |
| `CTL_PROC_DATE` | 処理日付管理 | テーブル | 3 本とも（`GET_PROC_DATE`・`GET_PROC_MONTH`）、全シェル（`get_proc_date`・`get_proc_month`） | このまとまりの `PRC_SET_PROC_DATE` |
| `STG_CIF_CUSTOMER` ほか STG_ の 11 表 | 顧客基本（受信）ほか | テーブル | `COUNT_STG`（件数だけ） | このまとまりの `load_*.sh`（SQL*Loader） |
| `STG_SIN_RATING` | 自己査定結果（取込） | テーブル | `COUNT_STG`（件数だけ） | このまとまりの `PRC_STG_SIN_RATING_LOAD` |
| `CTL_FILE_RECV` | 受信ファイル管理 | テーブル | `RUN`（`TRAILER_CNT` を読み、照合する） | このまとまりの `load_*.sh` 4 本（`MERGE`） |
| `STG_SIN_RATING_EXT` | 自己査定結果（外部表） | テーブル（外部表。実体は `/cdwh/recv/sin_rating.csv`） | `PRC_STG_SIN_RATING_LOAD` | `load_sin.sh` が写したファイル |
| `MST_OBLIGOR_CLASS` | 債務者区分マスタ | テーブル | `PRC_STG_SIN_RATING_LOAD`（検査だけ） | 入力の中で書く処理は無い |
| `cif_customer.dat` ほか受信ファイル 11 本 | 顧客基本ファイルほか【推測】 | ファイル（`/cdwh/recv/{cif,loan,acc}/`） | `load_*.sh` 3 本 | HULFT の集信（顧客管理、融資システム、勘定系）（`data/hulft/hulft_rcv.prm`） |
| `sin_rating.csv` | 自己査定結果 | ファイル（`/cdwh/recv/sin/`。シフト JIS、見出しつき CSV） | `load_sin.sh` | HULFT の集信（審査システム。`data/hulft/hulft_rcv.prm:181-195`） |
| 受信完了フラグ `*.end` | 受信完了フラグ【推測】 | ファイル | `recv_wait.sh`（数を数える） | HULFT の集信後ジョブの `touch`（`data/hulft/hulft_job.prm`） |
| 制御ファイル `/cdwh/ctl/<名前>.ctl` | 【不明】 | ファイル | `load_*.sh` 3 本 | 渡されていない |
| `SYSTIMESTAMP`、ファイルの更新日時（`date -r`） | — | システムの値 | `RUN`、`PRC_SET_PROC_DATE`、`load_*.sh` | — |

### 1.2 書き出すもの

| # | 名前 | 論理名 | 種類 | 操作（登録 / 更新 / 削除 / ファイル出力 / 戻り値） | サブプログラム | 項目数 | 受け取る側 |
|---:|---|---|---|---|---|---:|---|
| 1 | `CTL_PROC_DATE` | 処理日付管理 | テーブル | 更新 | `PRC_SET_PROC_DATE` | 7 | 全プログラム・全シェル（棚卸し 6.） |
| 2 | `CTL_FILE_RECV` | 受信ファイル管理 | テーブル | 登録・更新（シェルの `MERGE`）→ 更新（`RUN`） | `load_cif.sh`・`load_loan.sh`・`load_acc.sh`・`load_sin.sh`、`PKG_FILE_RECV_CHECK.RUN` | 8 | このまとまりの `RUN`（読む）。ほかに読む処理は棚卸しに無い |
| 3 | `STG_SIN_RATING` | 自己査定結果（取込） | テーブル | 削除（`TRUNCATE`）→ 登録 | `PRC_STG_SIN_RATING_LOAD` | 10 | `PKG_OBLIGOR_RATING`（棚卸し 6.）、このまとまりの `COUNT_STG` |
| 4 | `PKG_CTL_COMMON` の `START_RUN`・`END_RUN`・`FAIL_RUN` に渡す値（`CTL_JOB_RUN`（実行管理）に入る） | 実行の記録 | 呼び出しの引数 | 戻り値（共通部品へ渡す） | 3 本とも | 7 | `PKG_CTL_COMMON`（`CTL_JOB_RUN`）、`day_end.sh`（棚卸し 3.） |
| 5 | `PKG_CTL_COMMON.LOG_ERROR` に渡す値（`CTL_ERROR_LOG`（エラーログ）と `cdwh_<処理日>.log` に入る） | エラーログ | 呼び出しの引数 | 戻り値（共通部品へ渡す） | 3 本とも | 5 | `PKG_CTL_COMMON`（`CTL_ERROR_LOG`、`DIR_CDWH_LOG`） |
| 6 | STG_ の 11 表（`STG_CIF_CUSTOMER` ほか） | 顧客基本（受信）ほか | テーブル | 登録（SQL*Loader） | `load_cif.sh`・`load_loan.sh`・`load_acc.sh` | 【不明】（制御ファイルが渡されていない） | 4〜6 のまとまりの統合処理、`COUNT_STG` |
| 7 | シェルが書くファイル・フォルダ | — | ファイル | ファイル出力・削除 | `day_start.sh`、`load_*.sh` 4 本 | 7（ファイルの数。2.6 の表） | 外部表、`sqlldr`、運用担当 |

`recv_wait.sh` は数えるだけで、何も書き出さない（ログの行を除く）。

## 2. 書き出すものごとの移送と編集

### 2.1 CTL_PROC_DATE（更新、PRC_SET_PROC_DATE、`plsql/prc_set_proc_date.sql:79-89`）

- **対象の行**: `SYSTEM_ID = 'CDWH'` の 1 行（主キー。`ddl/02_ctl.sql:16`）。0 行なら -20105（:90-92）。
- **並び順**: 無し。
- **レイアウト**: 該当なし。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `SYSTEM_ID` | システムID | `VARCHAR2(10)` | — | 変更なし | `SET` に無い（`WHERE` の条件だけ） | — | :89 |
| 2 | `PROC_DATE` | 処理日 | `DATE` | `NEXT`: `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が今の `CTL_PROC_DATE.PROC_DATE` の行）／`SET`: 引数 `p_date` | 移送（`SET` で手で流したときは編集） | `NEXT`: 今の処理日の行の翌営業日をそのまま入れる。`SET`: `TO_DATE(p_date, 'YYYYMMDD')` で日付にする | ジョブは `NEXT` だけ（`shell/day_start.sh:20`） | :39-44,54,80 |
| 3 | `PREV_PROC_DATE` | 前回処理日 | `DATE` | `MST_CALENDAR.PREV_BIZ_DATE`（前営業日。`CAL_DATE` が新しい処理日の行） | 移送 | そのまま。更新前の処理日ではない | — | :61-65,81 |
| 4 | `NEXT_PROC_DATE` | 次回処理日 | `DATE` | `MST_CALENDAR.NEXT_BIZ_DATE`（翌営業日。`CAL_DATE` が新しい処理日の行） | 移送 | そのまま | — | :61-65,82 |
| 5 | `MONTH_END_FLG` | 月末処理日フラグ（1:月末営業日） | `CHAR(1)` | `MST_CALENDAR.MONTH_END_BIZ_FLG`（月末営業日フラグ（1:その月の最終営業日）。新しい処理日の行） | 移送 | そのまま | — | :61-65,83 |
| 6 | `PROC_MONTH` | 月次処理の対象月（月初日） | `DATE` | `MST_CALENDAR.MONTH_END_BIZ_FLG` と新しい処理日 | 編集／変更なし | 新しい処理日の月末営業日フラグが `'1'` なら、新しい処理日を `TRUNC(..., 'MM')` で月初日にして入れる。それ以外は今の値を入れ直す（`ELSE PROC_MONTH`） | フラグ `'1'` のときだけ変わる | :84-87 |
| 7 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 | — | — | :88 |

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| カレンダーを引く | 1 行に絞る（主キー） | `CAL_DATE = 今の処理日`、`CAL_DATE = 新しい処理日` | :41-44,61-65、`ddl/01_mst.sql:129` |
| 営業日の検査 | 営業日でなければ更新しない（-20104） | `BIZ_DAY_FLG <> '1'` | :71-74 |

### 2.2 CTL_FILE_RECV（登録・更新、`load_*.sh` 4 本の `MERGE` → 更新、`PKG_FILE_RECV_CHECK.RUN`）

- **対象の行**: 受信ファイル 1 本・処理日 1 つにつき 1 行（主キー `(FILE_ID, PROC_DATE)`。`ddl/02_ctl.sql:62`）。シェルが受信ファイルを取り込むたびに `MERGE` し（`shell/load_cif.sh:72-82`、`shell/load_sin.sh:55-65`）、その後 `RUN` が同じ行を照合して更新する（`plsql/pkg_file_recv_check.sql:122-128`）。`RUN` は行を足さない（行が無ければ `RCV002` を記録するだけ。:129-133）。
- **並び順**: 無し。
- **レイアウト**: 該当なし。
- 4 本のシェルの `MERGE` は同じ形である（`load_cif.sh`・`load_loan.sh`・`load_acc.sh` は `load_one` の中の同じ文。`load_sin.sh` だけ値の出どころが違う）。下の表の「移送元」は、違うものを「／」で分けて書く。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `FILE_ID` | ファイルID | `VARCHAR2(20)` | `load_cif/loan/acc`: シェルの `FILES` の `:` の後ろの定数（`CIF_CUSTOMER` など 11 個）／`load_sin`: 定数 `'SIN_RATING'` | 固定値 | 登録のときだけ入れる。照合では `WHERE` の条件だけ（変更なし） | — | `shell/load_cif.sh:25,74,79`、`shell/load_loan.sh:26-27`、`shell/load_acc.sh:27`、`shell/load_sin.sh:57,62` |
| 2 | `PROC_DATE` | 処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（`get_proc_date`） | 編集 | `TO_CHAR(PROC_DATE, 'YYYYMMDD')` で文字にし（`shell/batch.env:95`）、空白を除き、`TO_DATE('<YYYYMMDD>', 'YYYYMMDD')` で日付に戻す。時刻の部分は落ちる。照合では `WHERE` の条件だけ（変更なし） | — | `shell/load_cif.sh:29,74`、`shell/load_sin.sh:24,57`、`plsql/pkg_file_recv_check.sql:127` |
| 3 | `FILE_NAME` | ファイル名 | `VARCHAR2(200)` | `load_cif/loan/acc`: 受信ファイルのパス／`load_sin`: 定数 `'sin_rating.csv'` | 編集／固定値 | `load_cif/loan/acc`: `basename` でパスからファイル名だけを取る（`<名前>.dat`）。照合では変更なし | — | `shell/load_cif.sh:77,80`、`shell/load_sin.sh:60,63` |
| 4 | `RECV_TS` | 受信日時 | `TIMESTAMP` | 受信ファイルの更新日時（`date -r <ファイル> '+%Y%m%d%H%M%S'`） | システム値 → 編集 | 文字にした更新日時を `TO_TIMESTAMP(..., 'YYYYMMDDHH24MISS')` で戻す。`load_sin` は写す前の `/cdwh/recv/sin/sin_rating.csv` の更新日時（`cp -p` なので写しも同じ）。HULFT が集信した時刻かどうかは【不明】。照合では変更なし | — | `shell/load_cif.sh:71,77`、`shell/load_sin.sh:54,60` |
| 5 | `TRAILER_CNT` | トレーラ件数 | `NUMBER(12)` | `load_cif/loan/acc`: 受信ファイルの最後の行 `T,<件数>`／`load_sin`: `sin_rating.csv` の行数 | 編集 | `load_cif/loan/acc`: 最後の行の `\r` を除き、`T,` の後ろの数字を取り、`10#` で 10 進の数にする（先頭の 0 を落とす）。`load_sin`: `wc -l` の数から 1 を引き、負なら 0。照合では変更なし（`RETURNING` で読む） | 形が違えば記録せず 8 | `shell/load_cif.sh:51-57,78,81`、`shell/load_sin.sh:42-46,61,64`、`plsql/pkg_file_recv_check.sql:128` |
| 6 | `LOADED_CNT` | 取込件数 | `NUMBER(12)` | シェル: 定数 NULL ／ `RUN`: `STG_<表>` の行数 | 固定値（NULL）→ 編集（更新） | シェルは NULL を入れる。`RUN` は `COUNT_STG` で、ファイル ID に対応する STG 表の `PROC_DATE = 処理日` の行を `COUNT(*)` で数えて入れる（型のとおり。`30-detail-design.md` の 3.3） | `RUN` の更新は当日の行があるときだけ | `shell/load_cif.sh:78,81`、`plsql/pkg_file_recv_check.sql:119,123` |
| 7 | `CHECK_STATUS` | 照合結果（0:未照合 1:一致 9:不一致） | `VARCHAR2(1)` | シェル: 定数 `'0'` ／ `RUN`: `TRAILER_CNT` と取込件数 | 固定値（`'0'`）→ 編集（更新） | シェルは `'0'`。`RUN` は `TRAILER_CNT = 取込件数` なら `'1'`、それ以外（`TRAILER_CNT` が NULL を含む）は `'9'` | 同上 | `shell/load_cif.sh:78,81`、`plsql/pkg_file_recv_check.sql:124` |
| 8 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 → システム値（更新） | シェルの `MERGE` の時刻を、`RUN` の更新の時刻で上書きする | — | `shell/load_cif.sh:78,81`、`plsql/pkg_file_recv_check.sql:125` |

DDL の 8 列（`ddl/02_ctl.sql:54-61`）と照らし、漏れは無い。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| シェルの `MERGE` | 受信ファイル 1 本につき 1 行を足す、またはある行を上書きする | `FILE_ID`・`PROC_DATE` | `shell/load_cif.sh:75` |
| `RUN` の更新 | 群に属するファイルの、処理日の行だけを更新する | `FILE_ID = <ファイル ID>`、`PROC_DATE = 処理日` | `plsql/pkg_file_recv_check.sql:126-127` |
| 取込件数の数え方 | STG 表の、処理日の行を数える（1 つにまとまる） | `PROC_DATE = 処理日` | :62-84 |

### 2.3 STG_SIN_RATING（削除 → 登録、PRC_STG_SIN_RATING_LOAD、`plsql/prc_stg_sin_rating_load.sql:35,39-58`）

- **対象の行**: 外部表 `STG_SIN_RATING_EXT`（自己査定結果（外部表））の 1 行を 1 行として、次の 3 つを満たす行だけ。`BASE_YM` が対象月（`TO_CHAR(GET_PROC_MONTH, 'YYYYMM')`）と等しい（:31,54）、`CUST_NO` が 10 桁の数字（:55）、`OBLIGOR_CLASS` が `MST_OBLIGOR_CLASS`（債務者区分マスタ）にある（:56-58）。先に `TRUNCATE` で全行を消す（:35）。
- **並び順**: 指定なし（`ORDER BY` が無い）。`LOAD_SEQ` の番号の振り方もこれに従う。
- **レイアウト**: 読む側の外部表は、カンマ区切り、`"` で囲めるもの、改行で 1 行、見出し 1 行を読み飛ばす、足りない項目は NULL、シフト JIS（`ddl/03_stg.sql:317-323`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `PROC_DATE` | 処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（`GET_PROC_DATE`） | 移送 | そのまま | — | :30,43 |
| 2 | `LOAD_SEQ` | 取込レコード番号 | `NUMBER(10)` | `ROWNUM` | システム値 | 条件に合った行に 1 から振る。外部表の行番号（ファイルの何行目か）とは別の番号で、除外した行があると番号がずれる。振る順は外部表を読んだ順と考えられる【推測】 | — | :44 |
| 3 | `CUST_NO` | 顧客番号 | `VARCHAR2(10)` | `STG_SIN_RATING_EXT.CUST_NO`（顧客番号） | 移送 | そのまま | 10 桁の数字の行だけ | :45,55 |
| 4 | `BASE_YM` | 基準年月（YYYYMM） | `VARCHAR2(6)` | `STG_SIN_RATING_EXT.BASE_YM`（基準年月（YYYYMM）） | 移送 | そのまま（条件により、どの行も対象月と同じ値） | 対象月の行だけ | :46,54 |
| 5 | `OBLIGOR_CLASS` | 債務者区分 | `VARCHAR2(2)` | `STG_SIN_RATING_EXT.OBLIGOR_CLASS`（債務者区分） | 移送 | そのまま | マスタにある値の行だけ | :47,56-58 |
| 6 | `PREV_OBLIGOR_CLASS` | 前回債務者区分 | `VARCHAR2(2)` | `STG_SIN_RATING_EXT.PREV_OBLIGOR_CLASS`（前回債務者区分） | 移送 | そのまま（検査しない） | — | :48 |
| 7 | `ASSESS_YMD` | 査定日（YYYYMMDD） | `VARCHAR2(8)` | `STG_SIN_RATING_EXT.ASSESS_YMD`（査定日（YYYYMMDD）） | 移送 | そのまま（検査しない） | — | :49 |
| 8 | `ASSESSOR_ID` | 査定者ID | `VARCHAR2(8)` | `STG_SIN_RATING_EXT.ASSESSOR_ID`（査定者ID） | 移送 | そのまま（検査しない） | — | :50 |
| 9 | `RESTRUCT_KBN` | 条件緩和区分 | `VARCHAR2(1)` | `STG_SIN_RATING_EXT.RESTRUCT_KBN`（条件緩和区分） | 移送 | そのまま（検査しない） | — | :51 |
| 10 | `REMARKS` | 備考 | `VARCHAR2(200)` | `STG_SIN_RATING_EXT.REMARKS`（備考） | 移送 | そのまま（検査しない） | — | :52 |

`INSERT` の列の並び（:40-41）と値の並び（:43-52）を 1 つずつ対にして照らし、10 組とも順が合っている。DDL の 10 列（`ddl/03_stg.sql:330-339`）とも照らし、漏れは無い。外部表と取込先の列の型・桁は同じ（`ddl/03_stg.sql:304-311`）なので、移す所で桁があふれることは無い。`STG_SIN_RATING` の `NOT NULL` の列のうち `CUST_NO` と `OBLIGOR_CLASS` は条件で NULL の行が外れる（`REGEXP_LIKE` も `EXISTS` の比較も NULL では真にならない）。`BASE_YM` も条件で外れる。ファイルの文字はシフト JIS からデータベースの文字コードに変わる【推測】（外部表の `CHARACTERSET` の働きとして）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 外部表の読み込み | 見出しの 1 行を読み飛ばす。読めない行が 1 行でもあると、文全体がエラーになると考えられる【推測】 | `SKIP 1`、`REJECT LIMIT 0` | `ddl/03_stg.sql:321,327` |
| 対象月 | 対象月以外の行が減る（ログにも件数にも出ない） | `BASE_YM = v_base_ym` | :54 |
| 顧客番号の検査 | 10 桁の数字でない行が減る（`W` `SIN001` に件数と行番号） | `REGEXP_LIKE(CUST_NO, '^[0-9]{10}$')` | :55,79-83 |
| 債務者区分の検査 | マスタに無い区分の行が減る（同上） | `EXISTS MST_OBLIGOR_CLASS` | :56-58 |

### 2.4 PKG_CTL_COMMON の START_RUN・END_RUN・FAIL_RUN に渡す値（戻り値、3 本）

- **対象の行**: プログラムの 1 回の実行につき、`START_RUN` で `CTL_JOB_RUN`（実行管理）に 1 行を足し、`END_RUN` か `FAIL_RUN` でその行を更新する（`plsql/pkg_ctl_common.sql:126-132,153-158,176-180`）。共通部品が入れる値（状態、日時、実行 ID）はまとまり 1 の設計書による。ここには、このまとまりが渡す値だけを書く。
- **並び順**: 無し。
- **レイアウト**: 該当なし。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `START_RUN` の `p_program_id`（→ `CTL_JOB_RUN.PROGRAM_ID`） | プログラムID | `VARCHAR2` | 定数 `c_program_id` | 固定値 | `'PRC_SET_PROC_DATE'`、`'PKG_FILE_RECV_CHECK'`、`'PRC_STG_SIN_RATING_LOAD'` | 毎回 | `plsql/prc_set_proc_date.sql:23,33`、`plsql/pkg_file_recv_check.sql:31,108`、`plsql/prc_stg_sin_rating_load.sql:20,29` |
| 2 | `START_RUN` の `p_job_id`（→ `CTL_JOB_RUN.JOB_ID`） | ジョブID | `VARCHAR2` | 引数 `p_job_id` | 移送 | そのまま（共通部品が 30 文字で切る。`plsql/pkg_ctl_common.sql:130`） | 毎回 | 同上 |
| 3 | `END_RUN` の `p_run_id` | 実行ID | `NUMBER` | `START_RUN` の戻り値 | 移送 | そのまま（`START_RUN` が失敗すると NULL で、更新は 0 行） | 正常に終わるとき | `plsql/prc_set_proc_date.sql:97`、`plsql/pkg_file_recv_check.sql:153`、`plsql/prc_stg_sin_rating_load.sql:89` |
| 4 | `END_RUN` の `p_in_cnt`（→ `CTL_JOB_RUN.IN_CNT`） | 入力件数 | `NUMBER` | `PRC_SET_PROC_DATE`: 定数 1 ／ `RUN`: `CTL_FILE_RECV.TRAILER_CNT` ／ `PRC_STG_SIN_RATING_LOAD`: `STG_SIN_RATING_EXT` の行数 | 固定値／編集／編集 | `RUN`: 群のファイルの `NVL(TRAILER_CNT, 0)` を足す（:140）。`PRC_STG_SIN_RATING_LOAD`: 外部表の対象月の行を `COUNT(*)`（:63,78） | 正常に終わるとき | 同上、`plsql/pkg_file_recv_check.sql:140`、`plsql/prc_stg_sin_rating_load.sql:63-68` |
| 5 | `END_RUN` の `p_out_cnt`（→ `CTL_JOB_RUN.OUT_CNT`） | 出力件数 | `NUMBER` | `PRC_SET_PROC_DATE`: 定数 1 ／ `RUN`: 取込件数 ／ `PRC_STG_SIN_RATING_LOAD`: 登録した行数 | 固定値／編集／編集 | `RUN`: 群のファイルの `COUNT_STG` の値を足す（:141）。`PRC_STG_SIN_RATING_LOAD`: `SQL%ROWCOUNT`（:59） | 同上 | 同上 |
| 6 | `FAIL_RUN` の `p_run_id` | 実行ID | `NUMBER` | `START_RUN` の戻り値 | 移送 | そのまま | 異常のとき | `plsql/prc_set_proc_date.sql:101`、`plsql/pkg_file_recv_check.sql:150,161`、`plsql/prc_stg_sin_rating_load.sql:94` |
| 7 | `FAIL_RUN` の `p_message`（→ `CTL_JOB_RUN.MESSAGE`） | メッセージ | `VARCHAR2` | `SQLERRM` ／ `RUN` の不一致のときは `v_message` | システム値／編集 | `SQLERRM` はそのまま。`v_message` は `'受信ファイルの件数照合で不一致があります（群 ' ‖ 群 ‖ '、' ‖ 不一致の数 ‖ ' ファイル）'`（:148-149） | 異常のとき | 同上 |

`END_RUN` と `FAIL_RUN` のどちらか一方だけが呼ばれる（`RUN` の -20101 では `FAIL_RUN` は 1 回だけ。:150,157-159）。

### 2.5 PKG_CTL_COMMON.LOG_ERROR に渡す値（戻り値、3 本）

- **対象の行**: 呼ぶたびに `CTL_ERROR_LOG`（エラーログ）に 1 行、`DIR_CDWH_LOG`（`/cdwh/log`）の `cdwh_<処理日>.log` に 1 行を追記する（`plsql/pkg_ctl_common.sql:219-225,234-243`）。ファイル名の処理日は、`LOG_ERROR` を呼んだ時の `CTL_PROC_DATE.PROC_DATE` である（:234）。`PRC_SET_PROC_DATE` の `DAT001` は処理日を進めて確定した後に呼ぶので、新しい処理日のファイルに入る（`plsql/prc_set_proc_date.sql:93-96`）。
- **並び順**: 呼んだ順。
- **レイアウト**: 共通部品が決める（日時・プログラム ID・重要度・コード・メッセージ・対象キーのタブ区切り。`plsql/pkg_ctl_common.sql:232-240`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `p_run_id`（→ `CTL_ERROR_LOG.RUN_ID`） | 実行ID | `NUMBER` | `START_RUN` の戻り値 | 移送 | そのまま | — | 下の表の行 |
| 2 | `p_severity`（→ `SEVERITY`） | 重要度（I:情報 W:警告 E:エラー） | `VARCHAR2` | 定数 | 固定値 | 下の表 | — | 同上 |
| 3 | `p_err_code`（→ `ERR_CODE`） | エラーコード | `VARCHAR2` | 定数 | 固定値 | 下の表 | — | 同上 |
| 4 | `p_err_msg`（→ `ERR_MSG`） | エラーメッセージ | `VARCHAR2` | 定数と変数の連結 | 編集 | 下の表 | — | 同上 |
| 5 | `p_key_info`（→ `KEY_INFO`） | 対象キー | `VARCHAR2` | 定数と変数の連結 | 編集 | 下の表（共通部品が 400 文字で切る。`plsql/pkg_ctl_common.sql:224`） | — | 同上 |

呼ぶ所ごとの値:

| 呼ぶ所 | 重要度 | コード | メッセージ | 対象キー | 条件 | 根拠 |
|---|---|---|---|---|---|---|
| `PRC_SET_PROC_DATE` | `I` | `DAT001` | `'処理日を更新しました: ' ‖ TO_CHAR(新しい処理日, 'YYYY-MM-DD') ‖ ' 月末=' ‖ 月末営業日フラグ` | `v_mode`（`NEXT` / `SET`） | 確定の後、毎回 | `plsql/prc_set_proc_date.sql:94-96` |
| `PKG_FILE_RECV_CHECK.RUN` | `E` | `RCV002` | `'受信ファイル管理に当日の記録がありません'` | `'FILE_ID=' ‖ ファイル ID` | `CTL_FILE_RECV` に当日の行が無い | `plsql/pkg_file_recv_check.sql:132-133` |
| `PKG_FILE_RECV_CHECK.RUN` | `E` | `RCV001` | `'トレーラ件数と取込件数が一致しません（トレーラ ' ‖ TRAILER_CNT ‖ ' 件、取込 ' ‖ 取込件数 ‖ ' 件）'` | `'FILE_ID=' ‖ ファイル ID` | 照合結果が `'9'` | :136-138 |
| `PRC_STG_SIN_RATING_LOAD` | `W` | `SIN001` | `'債務者区分または顧客番号が不正な行を取り込みませんでした（' ‖ 除外件数 ‖ ' 件）'` | `'EXT_ROW=' ‖ 外部表の行番号を ',' でつないだもの`（`LISTAGG`、行番号の順、あふれたら `...` で切る。さらに 380 文字で切る） | 除外件数が 1 以上 | `plsql/prc_stg_sin_rating_load.sql:65-67,79-82` |
| `PRC_STG_SIN_RATING_LOAD` | `W` | `SIN002` | `'対象月の自己査定結果が 0 件です'` | `'BASE_YM=' ‖ 基準年月` | 登録した行が 0 | :84-87 |

数値を文字に連結する所（`TRAILER_CNT`、取込件数、除外件数）は書式を指定しない暗黙の変換で、整数なので桁区切りなどは入らないと考えられる【推測】。`FAIL_RUN` も中で `LOG_ERROR` を呼ぶ（重要度 `E`、コードは `SQLERRM` の先頭 9 文字か `'FAIL'`。`plsql/pkg_ctl_common.sql:183-188`）。

### 2.6 シェルが書くファイル・フォルダ（ファイル出力・削除、`day_start.sh`・`load_*.sh`）

| # | ファイル・フォルダ | 論理名 | 書く処理と操作 | 中身 | 区分 | 根拠 |
|---:|---|---|---|---|---|---|
| 1 | `/cdwh/work/<処理日>/` | 作業フォルダ【推測】 | `day_start.sh`（`mkdir -p`）。`load_*.sh` 3 本も `mkdir -p` | 空のフォルダ。名前の処理日は `CTL_PROC_DATE.PROC_DATE` の `YYYYMMDD` | 編集 | `shell/day_start.sh:36-37`、`shell/load_cif.sh:34-35` |
| 2 | `/cdwh/work/<処理日>/<名前>.ctl` | 制御ファイルの写し【推測】 | `load_cif.sh`・`load_loan.sh`・`load_acc.sh`（上書き） | `/cdwh/ctl/<名前>.ctl` の `__PROC_DATE__` を処理日（`YYYYMMDD`）に置き換えたもの | 編集 | `shell/load_cif.sh:60` |
| 3 | `/cdwh/log/<名前>_<処理日>.log`・`.bad` | SQL*Loader のログ・不良ファイル【推測】 | `sqlldr`（`load_*.sh` 3 本） | SQL*Loader が決める | システム値 | `shell/load_cif.sh:62` |
| 4 | `/cdwh/recv/sin_rating.csv` | 自己査定結果（外部表が読む写し）【推測】 | `load_sin.sh`（`cp -p`。上書き） | `/cdwh/recv/sin/sin_rating.csv` をそのまま写す（更新日時も写す） | 移送 | `shell/load_sin.sh:33,47` |
| 5 | `/cdwh/log/sin_rating.bad`・`sin_rating.log` | 外部表の不良ファイル・ログ【推測】 | 外部表を読む時に Oracle が書く（`PRC_STG_SIN_RATING_LOAD` の 2 回の読み込み） | 外部表の機能が決める。上書きか追記かは【不明】 | システム値 | `ddl/03_stg.sql:319-320` |
| 6 | `/cdwh/recv/sin/sin_rating.end` | 受信完了フラグ【推測】 | `load_sin.sh`（`rm -f`。削除） | — | — | `shell/load_sin.sh:32,80` |
| 7 | `/cdwh/log/shell_<日付>.log`、`/cdwh/log/<プログラムID>_<日時>.log` | シェルのログ・`run_plsql.sh` のログ【推測】 | `log_msg`（追記。日付は `date` の当日）、`run_plsql.sh`（`sqlplus` の出力を上書き） | 時刻・重要度・シェル名・メッセージ。`run_plsql.sh` のログには `SET SERVEROUTPUT ON` で `DBMS_OUTPUT` の行も入る（このまとまりの 3 本は `DBMS_OUTPUT` を直接は使わない。共通部品が失敗したときの行だけ） | システム値 → 編集 | `shell/batch.env:68-75`、`shell/run_plsql.sh:59,63,66` |

### 2.7 STG_ の 11 表（登録、SQL*Loader、`load_cif.sh`・`load_loan.sh`・`load_acc.sh`）

- **対象の行・項目**: 制御ファイル（`/cdwh/ctl/<名前>.ctl`）が渡されていないので、項目の移送と編集、取り込み方、行の絞り込みは【不明】（棚卸し 1.）。DDL の列はそれぞれの表にある（`ddl/03_stg.sql:8-281`）。11 表とも `PROC_DATE`（処理日）と `LOAD_SEQ`（取込レコード番号）を持ち、`PROC_DATE` はシェルが制御ファイルに埋めた処理日が入ると考えられる【推測】（`shell/load_cif.sh:60`）。
- 受信ファイルと表の対応: `cif_customer`→`STG_CIF_CUSTOMER`、`cif_address`→`STG_CIF_ADDRESS`、`cif_group`→`STG_CIF_GROUP`、`ln_contract`→`STG_LN_CONTRACT`、`ln_balance`→`STG_LN_BALANCE`、`ln_repay_sched`→`STG_LN_REPAY_SCHED`、`ln_repay_result`→`STG_LN_REPAY_RESULT`、`ln_collateral`→`STG_LN_COLLATERAL`、`ln_guarantee`→`STG_LN_GUARANTEE`、`acc_balance`→`STG_ACC_BALANCE`（ダイレクト・パス）、`acc_txn`→`STG_ACC_TXN`。シェルの対応はファイル名の頭とファイル ID だけで（`shell/load_cif.sh:25` ほか）、表との対応は `COUNT_STG` のファイル ID と表の対応（`plsql/pkg_file_recv_check.sql:61-82`）と表のコメント（`ddl/03_stg.sql:26` ほか）から考えた【推測】。

## 3. 書き出しに使われない入力

- `MST_CALENDAR.BIZ_DAY_FLG`（営業日フラグ）: 検査にだけ使う（`plsql/prc_set_proc_date.sql:71`）。`BIZ_DAY_SEQ_IN_MONTH`・`HOLIDAY_NAME` は読まない。
- `MST_OBLIGOR_CLASS.OBLIGOR_CLASS`: 存在の検査にだけ使う（`plsql/prc_stg_sin_rating_load.sql:56-58,71-73`）。ほかの列は読まない。
- `STG_SIN_RATING_EXT.BASE_YM`: 条件にも使う（:54,78）。除外の数え方では `CUST_NO`・`OBLIGOR_CLASS`・`BASE_YM` だけを読む（:76）。
- STG_ の 12 表: 件数を数えるだけで、列の値はどれも使わない（`plsql/pkg_file_recv_check.sql:62-84`）。
- `CTL_FILE_RECV.TRAILER_CNT`: 照合の条件とログ、入力件数に使う（:124,128,137,140）。`FILE_NAME`・`RECV_TS` は `RUN` では読まない。
- 受信完了フラグ: `recv_wait.sh` が数を数えるだけ（`shell/recv_wait.sh:47`）。
- `load_sin.sh` の対象月 `PROC_MONTH`: ログに出すだけ（`shell/load_sin.sh:25,34`）。

## 4. サンプルデータで確かめたこと

無し（テーブルのデータと入出力ファイルの実物は渡されていない。`data/hulft/` は HULFT の管理情報で、テーブルのデータではない）。

### 4.1 検算

無し。

### 4.2 データで分かったこと

無し。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 3） |
