# PKG_FILE_EXPORT 詳細設計書

> 対象: `PKG_FILE_EXPORT`（ファイル書き出し）。`plsql/pkg_file_export.sql`（373 行。仕様部 `:25-32`、本体 `:34-372`）。同じまとまりで書くシェル `shell/send_verify.sh`（送信ファイル確認、68 行）、`shell/send_file.sh`（ファイル送信、101 行）。根拠は「ファイル名:行番号」。`pkg_file_export.sql` の行は `:行番号` とだけ書くことがある。
> 表記: 【事実】/【推測】/【不明】/【データ】。
> 関連: 概要は `10-overview.md`、機能の単位の説明は `20-basic-design.md`、項目の移送と編集は `40-dataflow.md`。

## 1. サブプログラムの一覧

| 名前 | 公開 / 非公開 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `RUN`（入口） | 公開 | `PROCEDURE` | 種類（`DAILY` / `MONTHLY_REG` / `MONTHLY_MGMT`）に応じて帳票・報告の表を CSV に書き出し、送信ファイル管理に登録する（3.1） | `run_plsql.sh` 経由のジョブ `D10_030`・`M04_060`・`M05_020` | `:297-371` |
| `q` | 非公開 | `FUNCTION` | 論理名【不明】（役割: 文字列を二重引用符で囲む）（3.2） | `write_*` の 8 本 | `:47-51` |
| `n` | 非公開 | `FUNCTION` | 論理名【不明】（役割: 数値を文字にする）（3.3） | `write_*` の 8 本 | `:54-61` |
| `d` | 非公開 | `FUNCTION` | 論理名【不明】（役割: 日付を `YYYY-MM-DD` にする）（3.4） | `write_delinq_daily`、`write_collection` | `:64-68` |
| `open_csv` | 非公開 | `FUNCTION` | 論理名【不明】（役割: ファイルを `'w'` で開き見出し行を書く）（3.5） | `write_*` の 8 本 | `:73-84` |
| `register_file` | 非公開 | `PROCEDURE` | 論理名【不明】（役割: `CTL_FILE_SEND` に `MERGE`）（3.6） | `RUN` | `:89-111` |
| `write_delinq_daily` | 非公開 | `PROCEDURE` | 論理名【不明】（役割: 延滞先日報の CSV）（3.7。型 A） | `RUN`（2 回） | `:116-136` |
| `write_collection` | 非公開 | `PROCEDURE` | 論理名【不明】（役割: 督促リストの CSV）（3.8） | `RUN` | `:141-161` |
| `write_risk_loan` | 非公開 | `PROCEDURE` | 論理名【不明】（役割: リスク管理債権の CSV）（3.9） | `RUN` | `:166-183` |
| `write_self_assess` | 非公開 | `PROCEDURE` | 論理名【不明】（役割: 自己査定集計の CSV）（3.10） | `RUN` | `:188-205` |
| `write_large_exposure` | 非公開 | `PROCEDURE` | 論理名【不明】（役割: 大口信用供与等の CSV）（3.11） | `RUN` | `:210-227` |
| `write_industry_loan` | 非公開 | `PROCEDURE` | 論理名【不明】（役割: 業種別貸出金の CSV）（3.12） | `RUN` | `:232-248` |
| `write_provision` | 非公開 | `PROCEDURE` | 論理名【不明】（役割: 引当金算定基礎の CSV）（3.13） | `RUN` | `:253-270` |
| `write_mgmt_monthly` | 非公開 | `PROCEDURE` | 論理名【不明】（役割: 経営会議月報の CSV）（3.14） | `RUN` | `:275-292` |
| `send_verify.sh`（送信ファイル確認） | 単独（シェル） | シェル | 書き出したファイルの行数（見出しを除く）を、送信ファイル管理の件数と照合する（3.15） | ジョブ `D10_040`・`M04_070` | `shell/send_verify.sh:1-68` |
| `send_file.sh`（ファイル送信） | 単独（シェル） | シェル | 未送信のファイルを HULFT で配信し、送信結果を送信ファイル管理に記録する（3.16） | ジョブ `D10_050`・`M04_080`・`M05_030` | `shell/send_file.sh:1-101` |

本数: パッケージのサブプログラムは 公開 1、非公開 13、計 14。ほかに、棚卸しの「10. 個別の設計書を作る対象」でこのまとまりに入れたシェル 2 本（`send_verify.sh`、`send_file.sh`）。シェルの中の関数 `file_id_of` は 3.16 に書く。

## 2. パッケージの状態

| 変数・定数 | 型と初期値 | 意味 | 設定する所 | 読む所 |
|---|---|---|---|---|
| `c_program_id` | `CONSTANT VARCHAR2(30) := 'PKG_FILE_EXPORT'` | 実行管理に記録するプログラム ID | `:36` | `RUN`（`START_RUN` の引数。`:310`） |
| `c_dir_send` | `CONSTANT VARCHAR2(30) := 'DIR_CDWH_SEND'` | 送信ファイルのディレクトリオブジェクト。定義は `/cdwh/send`（`ddl/00_directory.sql:10`） | `:37` | `RUN`（`:320,327`）、月次の `write_*` 6 本（`:171,193,215,237,258,280`） |
| `c_dir_share` | `CONSTANT VARCHAR2(30) := 'DIR_CDWH_SHARE'` | 営業推進部との共有フォルダのディレクトリオブジェクト。定義は `/mnt/share/eigyo/cdwh`（`ddl/00_directory.sql:14`） | `:38` | `RUN`（`:324`） |
| `c_max_line` | `CONSTANT BINARY_INTEGER := 32767` | `UTL_FILE.FOPEN` に渡す 1 行の最大の長さ | `:39` | `open_csv`（`:81`） |
| `g_proc_date` | `DATE`（初期値なし） | 処理日 | `RUN`（`:311`、`PKG_CTL_COMMON.GET_PROC_DATE`） | `register_file`（`:97`）、`write_delinq_daily`（`:125`）、`write_collection`（`:150`）、`RUN`（`:313`） |
| `g_month` | `DATE`（初期値なし） | 月次の対象月（月初日） | `RUN`（`:312`、`PKG_CTL_COMMON.GET_PROC_MONTH`） | 月次の `write_*` 6 本（`:174,196,218,240,261,283`）、`RUN`（`:314`） |
| `g_run_id` | `NUMBER`（初期値なし） | 実行 ID | `RUN`（`:310`、`PKG_CTL_COMMON.START_RUN` の戻り値） | `register_file`（`:109`）、`RUN`（`:364,369`） |

- 型の宣言: 無し。名前を付けたカーソルの宣言: 無し（どの `write_*` も、`FOR ... IN (SELECT ...)` の暗黙のカーソルを使う）。初期化部: 無し（`:34-372` に `BEGIN` で始まる初期化部が無い）。
- パッケージ変数 3 つは、`RUN` の最初（`:310-312`）で毎回入れ直す。`RUN` 以外の入口は無い（仕様部は `RUN` だけ。`:28-31`）ので、入れ直す前に読まれる経路は無い【事実】。
- `AUTHID` の指定は無い（`:25,34`）。定義者権限で動く。`plsql/99_grant_exec.sql:8` にも「プログラムはすべて定義者権限（AUTHID の指定なし）」とある。

## 3. サブプログラムの詳細

### 3.1 RUN（公開）

- **目的**: 種類ごとに、帳票・報告の表（`RPT_` の 8 表）の当日分または対象月分を CSV ファイルに書き出し、送るファイルを `CTL_FILE_SEND`（送信ファイル管理）に登録する。後ろのジョブの `send_verify.sh`・`send_file.sh` は、この登録を見て件数確認と送信を行う。
- **呼び出し元**: 3 つのジョブから `run_plsql.sh`（ジョブから PL/SQL のプログラムを呼ぶ共通のシェル）経由で呼ばれる。シェルは 1 番目の実引数に環境変数 `JOB_ID` の値、2 番目に `prm=` の 2 語目を、位置で渡す（`shell/run_plsql.sh:46-57`）。

  | ジョブネット / ジョブ | `prm=` | 呼ぶ文 | 根拠 |
  |---|---|---|---|
  | `JN_D10_RPT_DAILY`（日次帳票・送信） / `D10_030`（書き出し） | `PKG_FILE_EXPORT DAILY` | `PKG_FILE_EXPORT.RUN('D10_030', 'DAILY')` | `jobnet/CDWH_DAILY.txt:548-559` |
  | `JN_M04_RPT_REG`（当局向け報告作成・送信） / `M04_060`（書き出し） | `PKG_FILE_EXPORT MONTHLY_REG` | `PKG_FILE_EXPORT.RUN('M04_060', 'MONTHLY_REG')` | `jobnet/CDWH_MONTH_RPT.txt:202-213` |
  | `JN_M05_RPT_MGMT`（経営月報作成・送信） / `M05_020`（書き出し） | `PKG_FILE_EXPORT MONTHLY_MGMT` | `PKG_FILE_EXPORT.RUN('M05_020', 'MONTHLY_MGMT')` | `jobnet/CDWH_MONTH_RPT.txt:264-275` |

- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id` | `VARCHAR2` | IN | ジョブ ID | 検査しない。`START_RUN` にそのまま渡す（`:310`）。`START_RUN` は 30 文字で切って記録する（`plsql/pkg_ctl_common.sql:130`） |
  | `p_arg` | `VARCHAR2` | IN | 種類（`DAILY` / `MONTHLY_REG` / `MONTHLY_MGMT`） | 3 つのどれとも等しくなければ（大文字と小文字の違い、NULL を含む）、`ELSE` で `RAISE_APPLICATION_ERROR(-20401, '種類の指定が正しくありません: ' \|\| p_arg)`（`:358-359`）。実行の開始（`:310`）の後なので、実行管理には異常で残る（エラーのときの動き） |

  戻り値: 無し（`PROCEDURE`）。

- **処理の流れ**:
  1. 実行の開始を記録し、実行 ID を `g_run_id` に入れる。`PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id)`（`:310`）。
  2. 処理日を `g_proc_date` に入れる。`PKG_CTL_COMMON.GET_PROC_DATE`（`CTL_PROC_DATE.PROC_DATE`。`:311`、`plsql/pkg_ctl_common.sql:66-78`）。
  3. 月次の対象月を `g_month` に入れる。`PKG_CTL_COMMON.GET_PROC_MONTH`（`CTL_PROC_DATE.PROC_MONTH`。`:312`、`plsql/pkg_ctl_common.sql:82-94`）。種類にかかわらず両方を取る。
  4. ファイル名に使う文字を作る。`v_ymd := TO_CHAR(g_proc_date, 'YYYYMMDD')`、`v_ym := TO_CHAR(g_month, 'YYYYMM')`（`:313-314`）。
  5. `p_arg` で分ける（`:317,330,352,358`）。分けた先では、ファイルごとに下の型 B を行う。

     | `p_arg` | 書くファイル（この順） | 根拠 |
     |---|---|---|
     | `'DAILY'` | 延滞先日報 → 共有フォルダの延滞先一覧 → 督促リスト | `:317-329` |
     | `'MONTHLY_REG'` | リスク管理債権 → 自己査定集計 → 大口信用供与等 → 業種別貸出金 → 引当金算定基礎 | `:330-351` |
     | `'MONTHLY_MGMT'` | 経営会議月報 | `:352-357` |
     | 上のどれでもない | 書かずに `-20401` を上げる | `:358-359` |

     **型 B（ファイル 1 つ分）**。最初のかたまり（`:319-322`）から書く。
     1. ファイル名を作り `v_file` に入れる。`<接頭辞> || <日付の文字> || '.csv'`（`:319`）。
     2. 書き出しのサブプログラムを呼び、書いた明細の行数を `v_cnt` に受ける（`:320`）。
     3. `register_file(<送信ファイル ID>, v_file, v_cnt)` で送信ファイル管理に登録する（`:321`）。
     4. `v_total := v_total + v_cnt`（`:322`）。

     かたまりごとに変わる所: 接頭辞、日付の文字（`v_ymd` か `v_ym`）、書き出しのサブプログラムとその置き場の引数、送信ファイル ID。

     かたまりの一覧（型 B）:

     | # | 項目 | 行の範囲 | かたまりごとに変わる所の値 | 型との違い |
     |---:|---|---|---|---|
     | 1 | 延滞先日報 | `:318-322` | 接頭辞 `delinq_daily_list_`、`v_ymd`、`write_delinq_daily(c_dir_send, …)`、ID `'DELINQ_DAILY_LIST'` | 無し（型を書いたかたまり） |
     | 2 | 延滞先一覧（共有フォルダ） | `:323-324` | 接頭辞 `延滞先一覧_`、`v_ymd`、`write_delinq_daily(c_dir_share, …)` | 有り。(a) ファイル名を `v_file` に入れず、引数の中で組み立てる（`:324`）。(b) 行数を `v_cnt` でなく `v_tmp_cnt` に受ける（`:324`）。(c) 手順 3（登録）が無い。(d) 手順 4（合計）が無い。理由はコメントにある: 「営業推進部（Excel で参照）向けに共有フォルダにも同じ内容を出力」（`:323`）、更新履歴「2022-08-29 営業推進部の依頼により、延滞先一覧を共有フォルダにも出力」（`:23`）。`v_tmp_cnt` は宣言（`:306`）とここで値を受けるだけで、ほかで読まない |
     | 3 | 督促リスト | `:325-329` | 接頭辞 `collection_notice_`、`v_ymd`、`write_collection(c_dir_send, …)`、ID `'COLLECTION_NOTICE'` | 無し |
     | 4 | リスク管理債権 | `:331-335` | 接頭辞 `risk_loan_`、`v_ym`、`write_risk_loan(…)`（置き場の引数なし。中で `c_dir_send`）、ID `'RISK_LOAN'` | 無し |
     | 5 | 自己査定集計 | `:336-339` | 接頭辞 `self_assess_`、`v_ym`、`write_self_assess(…)`、ID `'SELF_ASSESS'` | 無し |
     | 6 | 大口信用供与等 | `:340-343` | 接頭辞 `large_exposure_`、`v_ym`、`write_large_exposure(…)`、ID `'LARGE_EXPOSURE'` | 無し |
     | 7 | 業種別貸出金 | `:344-347` | 接頭辞 `industry_loan_`、`v_ym`、`write_industry_loan(…)`、ID `'INDUSTRY_LOAN'` | 無し |
     | 8 | 引当金算定基礎 | `:348-351` | 接頭辞 `provision_`、`v_ym`、`write_provision(…)`、ID `'PROVISION'` | 無し |
     | 9 | 経営会議月報 | `:353-357` | 接頭辞 `mgmt_monthly_`、`v_ym`、`write_mgmt_monthly(…)`、ID `'MGMT_MONTHLY'` | 無し |

  6. 確定する（`COMMIT`。`:363`）。
  7. 実行の正常終了を記録する。`PKG_CTL_COMMON.END_RUN(g_run_id, v_total, v_total)`（`:364`）。入力件数と出力件数に同じ `v_total` を渡す。コメントは「入力件数＝出力件数＝送信ファイルに書いた行数」（`:362`）。

- **業務の規則**:
  - ファイル名の日付: 日次の 2 本（と共有フォルダの 1 本）は処理日の `YYYYMMDD`、月次の 6 本は対象月の `YYYYMM`（`:313-314,319,324,326,332,336,340,344,348,354`）。
  - 送信ファイル管理に登録するのは 8 本。共有フォルダの延滞先一覧は登録しない（型 B の #2）。
  - 実行管理に記録する件数 `v_total` は、登録した 8 本のうち、その回に書いた分の明細の行数の和。見出し行と、共有フォルダの延滞先一覧の行数は入らない（`:322,329,335,339,343,347,351,357`）。
  - 種類の値と書くファイルの対応は、手順 5 の表のとおり。種類の値は大文字と小文字を区別して比べる（`=` の比較。`:317,330,352`）。
- **トランザクション**: `RUN` の中の確定は `:363` の 1 か所。`register_file` の `MERGE` は、その回の全部のファイルを書き終えてから一度に確定する。実行管理とエラーログの記録（`START_RUN`・`LOG_ERROR`・`END_RUN`・`FAIL_RUN`）は `PKG_CTL_COMMON` の中で自律型トランザクション（呼び出し側の確定・取り消しと別に確定する仕組み）で確定する（`plsql/pkg_ctl_common.sql:120,151,173,205`）。ファイルの書き出しは確定・取り消しの対象ではない。途中で止まったとき: 送信ファイル管理の登録は 1 件も確定しない（`:368` で取り消す）。それまでに閉じたファイルは中身が書かれたまま置き場に残り、書いている途中のファイルは `UTL_FILE.FCLOSE_ALL`（`:367`）で閉じられ、途中までの中身で残る【推測】（書いた行がファイルに出ていることは、製品の標準の動きとしてそう考えられる）。`register_file` の中の「ファイルを書き出しました」の情報ログ（`:109-110`）は自律型トランザクションで確定済みなので、取り消された登録の分も残る。
- **エラーのときの動き**: ブロックは `RUN` の 1 段だけ。中で呼ぶ非公開のサブプログラムには例外部が無い（`:47-292`）ので、どこで起きたエラーも `RUN` の例外部に来る。

  | 段 | 受けるエラー | 受けた後 | 呼び出し元に伝わるか |
  |---|---|---|---|
  | `RUN` の本体（`:308-364`） | すべて（`WHEN OTHERS`。`:366`）。起こりうるもの: `UTL_FILE` のエラー（ディレクトリ・権限・容量など）、`GET_PROC_DATE`・`GET_PROC_MONTH` の `-20001`（`CTL_PROC_DATE` に行が無い）、`MERGE` のエラー、種類の誤りの `-20401` | `UTL_FILE.FCLOSE_ALL`（`:367`）→ `ROLLBACK`（`:368`）→ `PKG_CTL_COMMON.FAIL_RUN(g_run_id, SQLERRM)`（`:369`。実行管理を `'E'` にし、エラーログに残す。中のエラーは外に出さない。`plsql/pkg_ctl_common.sql:168-193`）→ `RAISE`（`:370`） | 伝わる。`run_plsql.sh` の `WHENEVER SQLERROR EXIT 8 ROLLBACK`（`shell/run_plsql.sh:65`）で `sqlplus` が 8 で終わり、シェルも 8 を返す（`shell/run_plsql.sh:89-91`）。JP1 の判定（`wth=0; tho=4;`）で異常（`jp1-unit-definition.md` の「終了コードの判定」） |
  | `RUN` の例外部の中（`:367-369`） | 例外部の中で起きたエラー（`FCLOSE_ALL` の失敗など）は、同じ例外部では受けず外へ出ると考えられる【推測】（`product-behavior.md` の「確かめられていないこと」）。そのときは `FAIL_RUN` が呼ばれず、実行管理は `'R'` のまま残る【推測】 | — | `sqlplus` のエラーとして 8 で終わると考えられる【推測】 |

  - `START_RUN` が失敗したときは、エラーを外に出さず NULL を返す（`plsql/pkg_ctl_common.sql:136-140`）。そのとき `g_run_id` は NULL のまま処理が進み、`END_RUN`・`FAIL_RUN` は 0 行の更新になる（`plsql/pkg_ctl_common.sql:153-158,176-180`）。`END_RUN` が失敗しても外に出さないので、ジョブは正常で終わり、実行管理は `'R'` のまま残る（`plsql/pkg_ctl_common.sql:160-163`）。
- **再実行**: 同じ処理日でもう一度流すと、同じ名前のファイルを `'w'` で開き直して書き直し（3.5）、送信ファイル管理は `MERGE` で同じキー（`FILE_ID`、`PROC_DATE`）の行を上書きする。上書きでは `SEND_STATUS` を `'0'`、`SEND_TS` を NULL に戻す（`:99-105`）。すでに送った（`'1'`）ファイルも未送信に戻るので、後ろの `send_file.sh` を流すと同じファイルをもう一度送る。送信済みのファイルは `/cdwh/send/done` に移されている（3.16）が、書き直したファイルは置き場（`/cdwh/send`）に新しく作られる。ヘッダーのコメントにも「同名のファイルを上書きし、送信ファイル管理も MERGE で上書きする」とある（`:18`）。処理日が変わってから流すと、日次は別の名前のファイルと別の行になる。月次はファイル名が対象月で決まるので同じ名前のファイルを書き直すが、`PROC_DATE` が違うので送信ファイル管理には別の行ができ、前の処理日の行はそのまま残る（`:97-98`）。

### 3.2 q（非公開）

- **目的**: CSV の文字列の項目を二重引用符で囲む。コメントは「文字列を二重引用符で囲む（中の二重引用符は 2 つにする）」（`:45`）。
- **呼び出し元**: `write_*` の 8 本（項目は `40-dataflow.md` の 2 節）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_txt` | `VARCHAR2` | IN | 囲む文字列 | NULL なら `REPLACE` が NULL を返し、連結で `'""'`（空の引用符 2 つ）を返す【事実】（`:50`） |
  | 戻り値 | `VARCHAR2` | — | `'"' \|\| REPLACE(p_txt, '"', '""') \|\| '"'` | — |

- **処理の流れ**: 1. `p_txt` の中の `"` を `""` に置き換え、前後に `"` を付けて返す（`:50`）。
- **業務の規則**: 改行（CR・LF）とカンマは置き換えない。カンマは引用符の中に入るので区切りにならない。改行が入っていれば、ファイルの 1 件が 2 行以上になる（5. の #6）。
- **トランザクション**: 無し。**エラーのときの動き**: 例外部は無い。**再実行**: 影響なし。

### 3.3 n（非公開）

- **目的**: CSV の数値の項目を文字にする。コメントは「数値を文字にする（NULL は空、末尾の小数点は付けない）」（`:53`）。
- **呼び出し元**: `write_*` の 8 本。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_num` | `NUMBER` | IN | 文字にする数値 | NULL なら NULL を返す（`:57-59`）。CSV では引用符の無い空の項目になる |
  | 戻り値 | `VARCHAR2` | — | 下の手順の結果 | — |

- **処理の流れ**:
  1. `p_num` が NULL なら NULL を返す（`:57-59`）。
  2. `TO_CHAR(p_num, 'FM999999999999990.99999')` で文字にする（`:60`）。整数部は 15 桁まで、小数部は 5 桁まで。
  3. 結果の右端の `.` を `RTRIM` で取り除いて返す（`:60`）。
- **業務の規則**:
  - 書式の `FM` は前後の空白を付けない。小数部の末尾の 0 を付けず、整数のときは `1.` のように小数点だけが残るので、手順 3 で取り除く、と考えられる【推測】（製品の標準の動きとして。コメントの「末尾の小数点は付けない」（`:53`）とも合う）。
  - 小数部が 6 桁以上ある値は 5 桁に丸められ、整数部が 16 桁以上の値は書式に入らない【推測】（製品の標準の動きとして）。出力する列の型は、整数部が最大 15 桁（`NUMBER(15)`）、`NUMBER(18,4)` で 14 桁、小数部は最大 5 桁（`NUMBER(7,5)`）で、どれも書式に収まる【事実】（`ddl/06_rpt.sql:19-21,57,60,89-94,118-122,146-148,172-175,198-199,221-223`）。
  - 負の値: 書式に符号の指定は無い。負の数には先頭に `-` が付くと考えられる【推測】（製品の標準の動きとして）。
  - 千の位の区切りは付けない（書式に `,` が無い）。小数点の文字は書式の `.` で、`NLS_NUMERIC_CHARACTERS` には左右されない【推測】（製品の標準の動きとして。書式に `D` ではなく `.` を書いているため）。
- **トランザクション**: 無し。**エラーのときの動き**: 例外部は無い。**再実行**: 影響なし。

### 3.4 d（非公開）

- **目的**: CSV の日付の項目を文字にする。コメントは「日付を文字にする」（`:63`）。
- **呼び出し元**: `write_delinq_daily`（`BASE_DATE`）、`write_collection`（`BASE_DATE`、`OLDEST_DUE_DATE`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_dt` | `DATE` | IN | 文字にする日付 | NULL なら `TO_CHAR` が NULL を返し、CSV では空の項目になる。使う 3 列はどれも `NOT NULL`（`ddl/06_rpt.sql:9,48,56`） |
  | 戻り値 | `VARCHAR2` | — | `TO_CHAR(p_dt, 'YYYY-MM-DD')` | — |

- **処理の流れ**: 1. `TO_CHAR(p_dt, 'YYYY-MM-DD')` を返す（`:67`）。書式を明示しているので `NLS_DATE_FORMAT` には左右されない。時刻は出さない。
- **業務の規則**: 結果を引用符で囲まない（呼ぶ側で `q` を通さない。`:128,153,155`）。月次の基準月は `d` を使わず、`q(TO_CHAR(<列>, 'YYYYMM'))` で引用符つきの `YYYYMM` にする（3.7 の型 A）。日次と月次で日付の項目の書き方が違う（5. の #4）。
- **トランザクション**: 無し。**エラーのときの動き**: 例外部は無い。**再実行**: 影響なし。

### 3.5 open_csv（非公開）

- **目的**: CSV ファイルを書き込み用に開き、1 行目に見出し行を書いて、ファイルの扱いを返す。コメントは「ファイルを開いて見出し行を書く」（`:71`）。
- **呼び出し元**: `write_*` の 8 本（型 A の手順 2）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_dir` | `VARCHAR2` | IN | ディレクトリオブジェクトの名前（`'DIR_CDWH_SEND'` か `'DIR_CDWH_SHARE'`） | 検査しない。存在しない名前や権限が無いときは `UTL_FILE.FOPEN` がエラーを上げ、`RUN` の例外部に行く |
  | `p_file` | `VARCHAR2` | IN | ファイル名 | 検査しない |
  | `p_header` | `VARCHAR2` | IN | 見出し行の文字列 | 検査しない |
  | 戻り値 | `UTL_FILE.FILE_TYPE` | — | 開いたファイルの扱い | — |

- **処理の流れ**:
  1. `UTL_FILE.FOPEN(p_dir, p_file, 'w', c_max_line)` で開く（`:81`）。開く向きは書き込み（`'w'`）、1 行の最大は 32767。
  2. `UTL_FILE.PUT_LINE` で見出し行を書く（`:82`）。
  3. ファイルの扱いを返す（`:83`）。
- **業務の規則**:
  - 同じ名前のファイルが既にあるときは、`'w'` で開くので中身を置き換えると考えられる【推測】（製品の標準の動きとして）。ヘッダーのコメントにも「同名のファイルを上書き」とある（`:18`）。
  - 置き場のサーバー上のフォルダは、`DIR_CDWH_SEND` が `/cdwh/send`、`DIR_CDWH_SHARE` が `/mnt/share/eigyo/cdwh`（`ddl/00_directory.sql:10,14`）。どちらも表の持ち主 `CDWH` に `READ, WRITE` が付いている（`ddl/00_directory.sql:16,18`）。パッケージは定義者権限なので、この権限で書く。
  - ファイルを作るのは DB のサーバーの上である【推測】（`UTL_FILE` はデータベースのサーバーのフォルダに書く、製品の標準の動きとして）。シェルが見る `/cdwh/send` はバッチサーバーの上で、同じかどうかは入力から決められない（5. の #5）。
  - 文字コードと改行: ヘッダーのコメントは「UTF-8」（`:17`）。DB の文字コードは AL32UTF8（`docs/README.md:9`、引き継ぎ資料による）。`UTL_FILE` が DB の文字コードのまま書き、行の終わりは LF になると考えられる【推測】（製品の標準の動きとして）。
- **トランザクション**: 無し。
- **エラーのときの動き**: 例外部は無い。`FOPEN` か `PUT_LINE` のエラーはそのまま呼び出し元へ伝わり、`RUN` の例外部に行く。`FOPEN` の後の `PUT_LINE` で失敗したときは、ファイルが開いたまま戻るが、`RUN` の `FCLOSE_ALL`（`:367`）で閉じられる。
- **再実行**: 同じファイルを置き換える（上の規則）。

### 3.6 register_file（非公開）

- **目的**: 書き出したファイルを `CTL_FILE_SEND`（送信ファイル管理）に「未送信」で登録する。コメントは「送信ファイル管理に登録する（再実行時は上書き）」（`:87`）。
- **呼び出し元**: `RUN`（型 B の手順 3。8 回の呼び出しが書かれている。`:321,328,334,338,342,346,350,356`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_file_id` | `VARCHAR2` | IN | 送信ファイル ID（`RUN` が定数で渡す） | 検査しない。`FILE_ID` は `NOT NULL`・`VARCHAR2(20)`（`ddl/02_ctl.sql:75`）。渡す値は最長 17 文字（`'DELINQ_DAILY_LIST'`） |
  | `p_file` | `VARCHAR2` | IN | ファイル名 | 検査しない。`FILE_NAME` は `NOT NULL`・`VARCHAR2(200)`（`ddl/02_ctl.sql:76`） |
  | `p_cnt` | `NUMBER` | IN | 書いた明細の行数 | 検査しない。`RECORD_CNT` は `NUMBER(12)`（`ddl/02_ctl.sql:79`） |

- **処理の流れ**:
  1. `CTL_FILE_SEND` に `MERGE` する（`:96-108`）。照合のキーは `FILE_ID = p_file_id` かつ `PROC_DATE = g_proc_date`（`:97-98`。主キーと同じ。`ddl/02_ctl.sql:83`）。
     - 行があれば、`FILE_NAME`・`CREATE_TS`・`RECORD_CNT`・`SEND_STATUS`・`SEND_TS`・`UPD_TS` を更新する（`:99-105`）。
     - 行が無ければ、8 列を登録する（`:106-108`）。
     - 項目は `40-dataflow.md` の 2.10。
  2. `PKG_CTL_COMMON.LOG_ERROR(g_run_id, 'I', NULL, 'ファイルを書き出しました（' || p_cnt || ' 件）', p_file)` で情報のログを残す（`:109-110`）。項目は `40-dataflow.md` の 2.12。
- **業務の規則**: 再実行で上書きするときも、送信状態を未送信（`'0'`）、送信日時を NULL に戻す（`:103-104`）。
- **トランザクション**: 自分では確定しない。`RUN` の `:363` で確定する。手順 2 のログは `LOG_ERROR` の中で自律型トランザクションで確定する（`plsql/pkg_ctl_common.sql:205,226`）。
- **エラーのときの動き**: 例外部は無い。`MERGE` のエラーは `RUN` の例外部に行く。`LOG_ERROR` はエラーを外に出さない（`plsql/pkg_ctl_common.sql:251-254`）。
- **再実行**: 同じ処理日の同じ ID の行を上書きする（手順 1）。

### 3.7 write_delinq_daily（非公開。型 A）

`write_*` の 8 本は、表の名前・見出し・項目・並び順を変えて、同じ並びの文を写して作られている（`rules-design.md` の「同じ形のかたまりが並ぶ処理」）。ここで最初の `write_delinq_daily`（`:116-136`）から型 A を書き、3.8〜3.14 では、かたまりごとに変わる所と型との違いだけを書く。

- **目的**: `RPT_DELINQ_DAILY_LIST`（延滞先日報）の処理日の分を CSV に書く。コメントは「延滞先日報（店番、延滞日数の降順）」（`:114`）。
- **呼び出し元**: `RUN` から 2 回。送信用（`write_delinq_daily(c_dir_send, 'delinq_daily_list_<処理日>.csv', v_cnt)`。`:320`）と共有フォルダ用（`write_delinq_daily(c_dir_share, '延滞先一覧_<処理日>.csv', v_tmp_cnt)`。`:324`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_dir` | `VARCHAR2` | IN | ディレクトリオブジェクトの名前 | 検査しない（3.5） |
  | `p_file` | `VARCHAR2` | IN | ファイル名 | 検査しない |
  | `p_cnt` | `NUMBER` | OUT | 書いた明細の行数（見出しを除く） | 最初に 0 を入れる（`:120`） |

- **処理の流れ（型 A）**:
  1. `p_cnt := 0`（`:120`）。
  2. `open_csv(<置き場>, p_file, <見出し>)` でファイルを開き、見出し行を書く（`:121-123`）。
  3. `SELECT * FROM <表> WHERE <基準の列> = <基準の値> ORDER BY <並び>` の行を 1 行ずつ読む（`:124-126`）。
  4. 1 行ごとに、項目を `','` でつないだ 1 行を `UTL_FILE.PUT_LINE` で書く（`:127-132`）。項目ごとに、日付は `d`、文字列は `q`、数値は `n` を通す。項目は `40-dataflow.md` の 2.1。
  5. `p_cnt := p_cnt + 1`（`:133`）。
  6. 読み終えたら `UTL_FILE.FCLOSE` で閉じる（`:135`）。

  かたまりごとに変わる所: 置き場（引数 `p_dir` か、定数 `c_dir_send`）、見出し、表、基準の列と基準の値、並び、項目の並びと、項目ごとに通す関数。

  `write_delinq_daily` での値: 置き場は引数 `p_dir`、表は `RPT_DELINQ_DAILY_LIST`、基準は `BASE_DATE = g_proc_date`、並びは `BRANCH_CD, DELINQ_DAYS DESC, LOAN_NO`、項目は 13（`:121-132`）。

  かたまりの一覧（型 A）:

  | # | 項目 | 行の範囲 | かたまりごとに変わる所の値 | 型との違い |
  |---:|---|---|---|---|
  | 1 | `write_delinq_daily`（延滞先日報） | `:116-136` | 置き場 `p_dir`（引数）、表 `RPT_DELINQ_DAILY_LIST`、基準 `BASE_DATE = g_proc_date`、並び `BRANCH_CD, DELINQ_DAYS DESC, LOAN_NO`、見出しと項目 13 | 無し（型を書いたかたまり）。見出しのコメント「店番、延滞日数の降順」（`:114`）と並びは合う（`LOAN_NO` はコメントに無い 3 つ目のキー） |
  | 2 | `write_collection`（督促リスト） | `:141-161` | 置き場 `p_dir`（引数）、表 `RPT_COLLECTION_NOTICE`、基準 `BASE_DATE = g_proc_date`、並び `BRANCH_CD, COLLECTION_STAGE DESC, LOAN_NO`、見出しと項目 13 | 無し。見出しのコメント「店番、督促段階の降順」（`:139`）と並びは合う |
  | 3 | `write_risk_loan`（リスク管理債権） | `:166-183` | 置き場 `c_dir_send`（定数。引数 `p_dir` は無い）、表 `RPT_RISK_LOAN_M`、基準 `BASE_MONTH = g_month`、並び `CORP_INDIV_KBN`、見出しと項目 8。基準月は `q(TO_CHAR(BASE_MONTH, 'YYYYMM'))` | 無し |
  | 4 | `write_self_assess`（自己査定集計） | `:188-205` | 置き場 `c_dir_send`、表 `RPT_SELF_ASSESS_M`、基準 `BASE_MONTH = g_month`、並び `OBLIGOR_CLASS`、見出しと項目 7 | 無し |
  | 5 | `write_large_exposure`（大口信用供与等） | `:210-227` | 置き場 `c_dir_send`、表 `RPT_LARGE_EXPOSURE_M`、基準 `BASE_MONTH = g_month`、並び `CAPITAL_RATIO DESC, GROUP_CD`、見出しと項目 7 | 無し |
  | 6 | `write_industry_loan`（業種別貸出金） | `:232-248` | 置き場 `c_dir_send`、表 `RPT_INDUSTRY_LOAN_M`、基準 `BASE_MONTH = g_month`、並び `REPORT_INDUSTRY_CD`、見出しと項目 5 | 無し |
  | 7 | `write_provision`（引当金算定基礎） | `:253-270` | 置き場 `c_dir_send`、表 `RPT_PROVISION_M`、基準 `BASE_MONTH = g_month`、並び `OBLIGOR_CLASS`、見出しと項目 6 | 無し |
  | 8 | `write_mgmt_monthly`（経営会議月報） | `:275-292` | 置き場 `c_dir_send`、表 `RPT_MGMT_MONTHLY`、基準 `BASE_MONTH = g_month`、並び `ITEM_CD`、見出しと項目 6 | 無し |

- **業務の規則**:
  - 書くのは基準の列が処理日（日次）または対象月（月次）に等しい行だけ。行の絞り込みのほかに、集計や結合は無い。
  - 明細が 0 件でも、ファイルは作られ、見出し行だけが書かれる（手順 2 が手順 3 より前）。行数 0 で登録される（3.6）。
  - 並び順は、出力のファイルの行の順になる。受け取る側がこの順に頼っているかは、入力から分からない（5. の #9）。
- **トランザクション**: 無し（読むだけ）。
- **エラーのときの動き**: 例外部は無い。ファイルを開いた後のエラーでは、開いたまま `RUN` の例外部に行き、`FCLOSE_ALL`（`:367`）で閉じられる。
- **再実行**: 同じファイルを置き換える（3.5）。共有フォルダ用は登録しないので、送信ファイル管理には何も残らない。

### 3.8 write_collection（非公開）

- **目的**: `RPT_COLLECTION_NOTICE`（督促リスト）の処理日の分を CSV に書く。コメントは「督促リスト（店番、督促段階の降順）」（`:139`）。
- **呼び出し元**: `RUN`（`:327`。置き場は `c_dir_send`）。
- **引数と戻り値**: `write_delinq_daily` と同じ（`p_dir` IN、`p_file` IN、`p_cnt` OUT。`:141`）。
- **処理の流れ**: 型 A のとおり（3.7）。行の範囲と変わる所の値は、3.7 のかたまりの一覧 #2。項目は `40-dataflow.md` の 2.3。
- **業務の規則**・**トランザクション**・**エラーのときの動き**・**再実行**: 3.7 と同じ。

### 3.9 write_risk_loan（非公開）

- **目的**: `RPT_RISK_LOAN_M`（リスク管理債権（当局向け））の対象月の分を CSV に書く。コメントは「リスク管理債権」（`:164`）。
- **呼び出し元**: `RUN`（`:333`）。
- **引数と戻り値**: `p_file`（`VARCHAR2`、IN、ファイル名）、`p_cnt`（`NUMBER`、OUT、書いた明細の行数。最初に 0）（`:166,170`）。置き場の引数は無く、定数 `c_dir_send` を使う（`:171`）。
- **処理の流れ**: 型 A のとおり（3.7）。行の範囲と変わる所の値は、3.7 のかたまりの一覧 #3。項目は `40-dataflow.md` の 2.4。
- **業務の規則**・**トランザクション**・**エラーのときの動き**・**再実行**: 3.7 と同じ。

### 3.10 write_self_assess（非公開）

- **目的**: `RPT_SELF_ASSESS_M`（自己査定集計（当局向け））の対象月の分を CSV に書く。コメントは「自己査定集計」（`:186`）。
- **呼び出し元**: `RUN`（`:337`）。
- **引数と戻り値**: 3.9 と同じ形（`:188`）。
- **処理の流れ**: 型 A のとおり（3.7）。3.7 のかたまりの一覧 #4。項目は `40-dataflow.md` の 2.5。
- **業務の規則**・**トランザクション**・**エラーのときの動き**・**再実行**: 3.7 と同じ。

### 3.11 write_large_exposure（非公開）

- **目的**: `RPT_LARGE_EXPOSURE_M`（大口信用供与等（当局向け））の対象月の分を CSV に書く。コメントは「大口信用供与等」（`:208`）。
- **呼び出し元**: `RUN`（`:341`）。
- **引数と戻り値**: 3.9 と同じ形（`:210`）。
- **処理の流れ**: 型 A のとおり（3.7）。3.7 のかたまりの一覧 #5。項目は `40-dataflow.md` の 2.6。
- **業務の規則**: 3.7 と同じ。並びは自己資本に対する比率の降順、同じ比率ならグループコードの順（`:219`）。
- **トランザクション**・**エラーのときの動き**・**再実行**: 3.7 と同じ。

### 3.12 write_industry_loan（非公開）

- **目的**: `RPT_INDUSTRY_LOAN_M`（業種別貸出金（当局向け））の対象月の分を CSV に書く。コメントは「業種別貸出金」（`:230`）。
- **呼び出し元**: `RUN`（`:345`）。
- **引数と戻り値**: 3.9 と同じ形（`:232`）。
- **処理の流れ**: 型 A のとおり（3.7）。3.7 のかたまりの一覧 #6。項目は `40-dataflow.md` の 2.7。
- **業務の規則**・**トランザクション**・**エラーのときの動き**・**再実行**: 3.7 と同じ。

### 3.13 write_provision（非公開）

- **目的**: `RPT_PROVISION_M`（引当金算定基礎）の対象月の分を CSV に書く。コメントは「引当金算定基礎」（`:251`）。
- **呼び出し元**: `RUN`（`:349`）。
- **引数と戻り値**: 3.9 と同じ形（`:253`）。
- **処理の流れ**: 型 A のとおり（3.7）。3.7 のかたまりの一覧 #7。項目は `40-dataflow.md` の 2.8。
- **業務の規則**・**トランザクション**・**エラーのときの動き**・**再実行**: 3.7 と同じ。

### 3.14 write_mgmt_monthly（非公開）

- **目的**: `RPT_MGMT_MONTHLY`（経営会議月報）の対象月の分を CSV に書く。コメントは「経営会議月報」（`:273`）。
- **呼び出し元**: `RUN`（`:355`）。
- **引数と戻り値**: 3.9 と同じ形（`:275`）。
- **処理の流れ**: 型 A のとおり（3.7）。3.7 のかたまりの一覧 #8。項目は `40-dataflow.md` の 2.9。
- **業務の規則**: 3.7 と同じ。値の列（`CURR_VALUE`・`PREV_VALUE`・`YOY_VALUE`）は NULL を許す（`ddl/06_rpt.sql:221-223`）ので、NULL の行は空の項目になる（3.3）。
- **トランザクション**・**エラーのときの動き**・**再実行**: 3.7 と同じ。

### 3.15 send_verify.sh（単独。シェル）

- **目的**: `RUN` が書き出したファイルの行数（見出しを除く）を、送信ファイル管理の件数（`RECORD_CNT`）と照合する（`shell/send_verify.sh:4-5`）。合わなければ、後ろの送信のジョブを止める。
- **呼び出し元**:

  | ジョブネット / ジョブ | `prm=` | 先行 | 根拠 |
  |---|---|---|---|
  | `JN_D10_RPT_DAILY` / `D10_040`（件数確認） | `DAILY` | `D10_030` | `jobnet/CDWH_DAILY.txt:520,561-572` |
  | `JN_M04_RPT_REG` / `M04_070`（件数確認） | `MONTHLY_REG` | `M04_060` | `jobnet/CDWH_MONTH_RPT.txt:135,215-226` |

  `MONTHLY_MGMT` も受け付ける（`shell/send_verify.sh:22`）が、`JN_M05_RPT_MGMT` に件数確認のジョブは無く、`M05_020` の後はすぐ `M05_030`（送信）になる（`jobnet/CDWH_MONTH_RPT.txt:249-250`）（5. の #3）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `$1`（`KIND`） | 文字列 | IN | 種類（`DAILY` / `MONTHLY_REG` / `MONTHLY_MGMT`） | 無い・ほかの値なら `E` のログを出して 8 で終わる（`shell/send_verify.sh:18-24`） |
  | 終了コード | 整数 | — | 0 一致 / 8 不一致・異常（`shell/send_verify.sh:8`） | — |

- **処理の流れ**:
  1. 共通の環境 `batch.env` を読む。読めなければ 8 で終わる（`shell/send_verify.sh:16`）。
  2. 種類からファイル名の形（正規表現）を決める（`shell/send_verify.sh:19-24`）。

     | 種類 | ファイル名の形 |
     |---|---|
     | `DAILY` | `^(delinq_daily_list\|collection_notice)_[0-9]{8}\.csv$` |
     | `MONTHLY_REG` | `^(risk_loan\|self_assess\|large_exposure\|industry_loan\|provision)_[0-9]{6}\.csv$` |
     | `MONTHLY_MGMT` | `^mgmt_monthly_[0-9]{6}\.csv$` |

  3. 処理日を `get_proc_date`（`CTL_PROC_DATE.PROC_DATE` を `YYYYMMDD` で読む。`shell/batch.env:94-96`）で取り、空白を除く。8 桁の数字でなければ 8 で終わる（`shell/send_verify.sh:27-31`）。
  4. `run_sql` で `CTL_FILE_SEND` から、処理日が等しく `SEND_STATUS = '0'` の行の `FILE_NAME || ' ' || NVL(RECORD_CNT, -1)` を `FILE_ID` の順に読む。`run_sql` が 0 以外なら 8 で終わる（`shell/send_verify.sh:32-37`）。
  5. 読んだ 1 行ずつ（`shell/send_verify.sh:42-59`）:
     1. 空の行は飛ばす（`:43`）。
     2. ファイル名が手順 2 の形に合わなければ、数えずに飛ばす（`:44`）。
     3. 照合した数 `CHECKED` に 1 を足す（`:45`）。
     4. `/cdwh/send/<ファイル名>`（`CDWH_SEND`。`shell/batch.env:39`）が無ければ、`E` のログを出し、不一致の数 `NG` に 1 を足して次へ（`:46-51`）。
     5. `wc -l` の行数から 1 を引いた数を、ファイルの件数とする（`:52`）。
     6. 件数が `RECORD_CNT` と等しければ `I` のログ、違えば `E` のログを出して `NG` に 1 を足す（`:53-58`）。
  6. `CHECKED` が 0 なら、`E` のログ「照合するファイルがありません」を出して 8 で終わる（`shell/send_verify.sh:62-65`）。
  7. 結果のログを出し、`NG` が 1 以上なら 8、0 なら 0 で終わる（`shell/send_verify.sh:66-68`）。
- **業務の規則**:
  - 照合するのは、その処理日の未送信の行のうち、種類のファイル名の形に合うものだけ。同じ処理日に別の種類の行（日次と月次）があっても、形が違うので混ざらない。
  - 件数は「改行の数 − 1」で数える。`RUN` は見出し 1 行と明細 1 件 1 行を書く（3.5、3.7）ので、明細の文字列に改行が入っていなければ `RECORD_CNT` と合う。改行が入っていると、ファイルの行数が増えて不一致になる（5. の #6）。
  - ファイルの中身（項目、文字コード）は確かめない。
- **トランザクション**: 読むだけ。
- **エラーのときの動き**: シェルに `set -e` は無く（`set -u` だけ。`shell/send_verify.sh:13`）、失敗は手順ごとに `exit 8` で返す。`run_sql` は `WHENEVER SQLERROR EXIT 8 ROLLBACK`（`shell/batch.env:84`）。
- **再実行**: 読むだけなので何度流しても同じ。ただし、送信（`send_file.sh`）の後に流すと、送った行は `'1'`、失敗した行は `'9'` で対象にならず、`CHECKED` が 0 になって 8 で終わる（手順 6）。

### 3.16 send_file.sh（単独。シェル）

- **目的**: 送信ファイル管理で未送信（`SEND_STATUS='0'`）のファイルを HULFT（ファイル転送の製品）で配信し、送信結果を記録する。送信できたファイルは `/cdwh/send/done` に移す（`shell/send_file.sh:4-6`）。
- **呼び出し元**:

  | ジョブネット / ジョブ | `prm=` | 先行 | 根拠 |
  |---|---|---|---|
  | `JN_D10_RPT_DAILY` / `D10_050`（送信） | `DAILY` | `D10_040` | `jobnet/CDWH_DAILY.txt:521,574-585` |
  | `JN_M04_RPT_REG` / `M04_080`（送信） | `MONTHLY_REG` | `M04_070` | `jobnet/CDWH_MONTH_RPT.txt:136,228-239` |
  | `JN_M05_RPT_MGMT` / `M05_030`（送信） | `MONTHLY_MGMT` | `M05_020`（書き出し。件数確認は無い） | `jobnet/CDWH_MONTH_RPT.txt:250,277-288` |

- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `$1`（`KIND`） | 文字列 | IN | 種類（`DAILY` / `MONTHLY_REG` / `MONTHLY_MGMT`） | 無い・ほかの値なら `E` のログを出して 8 で終わる（`shell/send_file.sh:26-30`） |
  | 終了コード | 整数 | — | 0 正常 / 8 送信失敗あり（`shell/send_file.sh:10`） | — |

- **シェルの中の関数 `file_id_of`**（論理名「ファイル名の頭から種類と HULFT のファイルID を決める」。見出しのコメント `shell/send_file.sh:34`）: 種類とファイル名の頭の組から、HULFT のファイル ID を標準出力に出す。組が無ければ空を出す（`shell/send_file.sh:36-48`）。

  | 種類 | ファイル名の頭 | HULFT のファイル ID |
  |---|---|---|
  | `DAILY` | `delinq_daily_list_` | `CDWHS01` |
  | `DAILY` | `collection_notice_` | `CDWHS02` |
  | `MONTHLY_REG` | `risk_loan_` | `CDWHS03` |
  | `MONTHLY_REG` | `self_assess_` | `CDWHS04` |
  | `MONTHLY_REG` | `large_exposure_` | `CDWHS05` |
  | `MONTHLY_REG` | `industry_loan_` | `CDWHS06` |
  | `MONTHLY_REG` | `provision_` | `CDWHS07` |
  | `MONTHLY_MGMT` | `mgmt_monthly_` | `CDWHS08` |
  | 上のどれでもない | — | 空 |

- **処理の流れ**:
  1. 共通の環境 `batch.env` を読む。読めなければ 8 で終わる（`shell/send_file.sh:24`）。
  2. 種類を確かめる（`shell/send_file.sh:26-30`）。
  3. 送信済みフォルダ `/cdwh/send/done` を `mkdir -p` で作る。作れなければ 8 で終わる（`shell/send_file.sh:31-32`）。
  4. 処理日を `get_proc_date` で取り、8 桁の数字でなければ 8 で終わる（`shell/send_file.sh:51-55`）。
  5. `run_sql` で `CTL_FILE_SEND` から、処理日が等しく `SEND_STATUS = '0'` の行の `FILE_NAME` を `FILE_ID` の順に読む。`run_sql` が 0 以外なら 8 で終わる（`shell/send_file.sh:56-61`）。
  6. 送った数 `SENT`、失敗の数 `FAILED` を 0 にし、開始のログを出す（`shell/send_file.sh:64-66`）。
  7. 読んだファイル名ごとに（空白で区切って 1 つずつ。`shell/send_file.sh:67-94`）:
     1. `file_id_of` で HULFT のファイル ID を決める。空なら（ほかの種類のファイル）、数えずに次へ（`:68-69`）。
     2. ファイル名が `^[a-z_]+_[0-9]{6,8}\.csv$` に合わなければ、`W` のログを出し、`FAILED` に 1 を足して次へ。送信結果も記録しない（`:71-75`）。
     3. `"${UTLSEND_CMD}" -f <ファイル ID> -file /cdwh/send/<ファイル名> -sync -w 1800` で配信を要求し、転送の終わりを待つ（`:77`。`UTLSEND_CMD` は既定で `utlsend`、待つ上限は `UTLSEND_WAIT_SEC=1800` 秒。`shell/batch.env:57,60`）。項目は `40-dataflow.md` の 2.13。
     4. 終了ステータスが 0 なら、状態を `1` とし、`SENT` に 1 を足し、`I` のログを出して、ファイルを `/cdwh/send/done/` に `mv -f` で移す。移せなければ `W` のログだけを出す（`:79-85`）。
     5. 0 以外なら、状態を `9` とし、`FAILED` に 1 を足し、`E` のログを出す（`:86-90`）。
     6. `run_sql` で `UPDATE CTL_FILE_SEND SET SEND_STATUS = '<状態>', SEND_TS = SYSTIMESTAMP, UPD_TS = SYSTIMESTAMP WHERE PROC_DATE = <処理日> AND FILE_NAME = '<ファイル名>'` と `COMMIT` を流す。失敗したら `E` のログを出し、`FAILED` に 1 を足す（`:91-93`）。項目は `40-dataflow.md` の 2.11。
  8. 終了のログを出し、`FAILED` が 1 以上なら 8、0 なら 0 で終わる（`shell/send_file.sh:97-101`）。送るものが 0 件でも 0 で終わる。
- **業務の規則**:
  - 送るのは、その処理日の未送信の行のうち、種類に合うファイルだけ。日次と月次が同じ処理日に登録されていても、`file_id_of` で分かれる。
  - ファイルは `FILE_ID` の順に 1 つずつ同期で送る（`-sync`）。1 つの失敗で止めず、残りも送る。
  - HULFT の配信の定義（配信管理情報）は `data/hulft/hulft_snd.prm` にある。ファイル名は日付なしで定義し、送るときに `-file` で日付つきの名前を渡す（`shell/send_file.sh:11-14`、`data/hulft/hulft_snd.prm:4-5`）。配信管理情報の 8 件は、同じ並びの定義を写したかたまりである。型は最初の `CDWHS01`（`data/hulft/hulft_snd.prm:7-16`）: `SNDFILE=`（ファイル ID）、`FILENAME=`（`/cdwh/send/<名前>.csv`）、`COMP=3`、`TRANSTYPE=TEXT`、`KJCHNGE=N`、`CLEAR=K`、`GRPID=`（転送グループ）、`PASSWORD=@KEY_<ファイル ID>@`（暗号キーを差し込む場所）、`COMMENT=`、`END`。`COMP`・`TRANSTYPE`・`CLEAR` の意味は参考資料に無く【不明】。`KJCHNGE=N` はコード変換なし（`docs/README.md:152`、引き継ぎ資料による）。

    | # | ファイル ID | 行の範囲 | 変わる所の値（`FILENAME` / `GRPID` / `COMMENT`） | 型との違い |
    |---:|---|---|---|---|
    | 1 | `CDWHS01` | `data/hulft/hulft_snd.prm:7-16` | `/cdwh/send/delinq_daily_list.csv` / `GBRNAPP01`（`brn-app01`） / 営業店システム delinq_daily_list（日次） | 無し（型を書いたかたまり） |
    | 2 | `CDWHS02` | `data/hulft/hulft_snd.prm:18-26` | `/cdwh/send/collection_notice.csv` / `GBRNAPP02`（`brn-app02`） / 営業店システム collection_notice（日次） | 有り。`PASSWORD=` の行が無い（ほかの 7 件は `:14,35,46,57,68,79,90` にある）（5. の #12） |
    | 3 | `CDWHS03` | `data/hulft/hulft_snd.prm:28-37` | `/cdwh/send/risk_loan.csv` / `GREGAPP01`（`reg-app01`） / 当局報告システム risk_loan（月次） | 無し |
    | 4 | `CDWHS04` | `data/hulft/hulft_snd.prm:39-48` | `/cdwh/send/self_assess.csv` / `GREGAPP01` / 当局報告システム self_assess（月次） | 無し |
    | 5 | `CDWHS05` | `data/hulft/hulft_snd.prm:50-59` | `/cdwh/send/large_exposure.csv` / `GREGAPP01` / 当局報告システム large_exposure（月次） | 無し |
    | 6 | `CDWHS06` | `data/hulft/hulft_snd.prm:61-70` | `/cdwh/send/industry_loan.csv` / `GREGAPP01` / 当局報告システム industry_loan（月次） | 無し |
    | 7 | `CDWHS07` | `data/hulft/hulft_snd.prm:72-81` | `/cdwh/send/provision.csv` / `GRISKAPP01`（`risk-app01`） / リスク管理システム provision（月次） | 無し |
    | 8 | `CDWHS08` | `data/hulft/hulft_snd.prm:83-92` | `/cdwh/send/mgmt_monthly.csv` / `GMGMTAPP01`（`mgmt-app01`） / 経営管理システム mgmt_monthly（月次） | 無し |

    転送グループと相手のホストの対応は `data/hulft/hulft_host.prm:125-158`。`file_id_of` のファイル ID と名前の対応は、上の 8 件の `COMMENT=` の名前とすべて合う【事実】。
  - 送信失敗（`'9'`）の行は、次に流しても未送信（`'0'`）ではないので読まれず、送り直されない（手順 5）。送り直すには、書き出し（`RUN`）を流し直して `'0'` に戻すか、行を直す必要がある【推測】（今の動きから。手順はソースに無い）（5. の #11）。
- **トランザクション**: ファイルごとに `UPDATE` と `COMMIT` を 1 回の `run_sql` で流す（`shell/send_file.sh:91-93`）。途中で止まったときは、記録まで済んだファイルの分だけ確定している。
- **エラーのときの動き**: `set -u` だけで `set -e` は無い（`shell/send_file.sh:21`）。ファイルごとの失敗は `FAILED` に数えて次のファイルへ進み、最後に 8 を返す。終了コードの JP1 の判定は 3.1 と同じ（0 正常、8 異常）。
- **再実行**: 同じ処理日でもう一度流すと、未送信の行だけを送る。前の回で送れた行（`'1'`）と失敗した行（`'9'`）は送らない。前の回で、送れたのに記録（手順 7.6）が失敗した行は `'0'` のままなので、もう一度送られる（5. の #10）。送れた行が無ければ 0 で終わる。

## 4. 確認した点

| 項目 | 結果 |
|---|---|
| トランザクション | 確定は `RUN` の `:363` の 1 か所。ループの中の確定は無い。取り消しは例外部の `:368`。`PRAGMA AUTONOMOUS_TRANSACTION` はこのパッケージには無い（呼ぶ `PKG_CTL_COMMON` の 4 本にある。`plsql/pkg_ctl_common.sql:120,151,173,205`）。`run_plsql.sh` の `EXIT 0` でも確定するが、`RUN` が先に確定している（`shell/run_plsql.sh:73`、`product-behavior.md` の「SQL*Plus」）。`send_file.sh` はファイルごとに `COMMIT`（`shell/send_file.sh:91-93`） |
| 例外 | `RUN` の `WHEN OTHERS` で `FCLOSE_ALL` → `ROLLBACK` → `FAIL_RUN` → `RAISE`（`:365-370`）。握りつぶす所は無い。`RAISE_APPLICATION_ERROR(-20401, '種類の指定が正しくありません: ' \|\| p_arg)`（`:359`）。例外部の無い `SELECT INTO` は、このパッケージには無い（`GET_PROC_DATE`・`GET_PROC_MONTH` の中の `SELECT INTO` は、行が無ければ `-20001` を上げる。`plsql/pkg_ctl_common.sql:75-77,91-93`）。入れ子のブロックは無い。明示カーソル（`OPEN`・`FETCH`・`CLOSE`）は無い。ファイルの扱いは、例外のときも `FCLOSE_ALL` で閉じる |
| 状態 | パッケージ変数 `g_proc_date`・`g_month`・`g_run_id` を `RUN` の最初で毎回入れ直す（`:310-312`）。初期化部は無い。2. を参照 |
| 再帰 | 無し（自分自身を直接・間接に呼ぶサブプログラムは無い） |
| 動的 SQL | 無し（`EXECUTE IMMEDIATE`・`DBMS_SQL`・`OPEN ... FOR` は無い）。シェルの `run_sql` は、処理日（8 桁の数字を確かめたもの）とファイル名（`^[a-z_]+_[0-9]{6,8}\.csv$` に合うもの）を SQL の文字に埋め込む（`shell/send_file.sh:56-57,71,91-92`、`shell/send_verify.sh:28,32-33`） |
| 暗黙の動作 | 日付は書式を明示して文字にする（`:67,177,199,221,243,264,286,313-314`）。`'ファイルを書き出しました（' \|\| p_cnt \|\| ' 件）'`（`:110`）で数値を文字に暗黙に変える。`p_cnt` は整数なので書式による違いは出ないと考えられる【推測】。NULL: `q` は `""`、`n`・`d` は空（3.2〜3.4）。`SYSDATE` は使わず、処理日は `CTL_PROC_DATE` から取る（`:311-312`）。シェルのログの日時とファイル名だけは `date` の値（`shell/batch.env:72,74`）。基準の列との比較は `=` で、`RPT_` の基準日・基準月に時刻が入っていないことが前提【推測】（入れる側のプログラムはこのまとまりの外） |
| 計算 | 丸めは無い（`n` の書式で 6 桁目以下の小数が丸められる可能性はあるが、出す列の小数は 5 桁まで。3.3）。数値を文字にする書式の桁（整数部 15 桁、小数部 5 桁）と、出す列の桁を比べた: 整数部の最大は `NUMBER(15)` の 15 桁、小数部の最大は `NUMBER(7,5)` の 5 桁で、収まる（3.3）。件数の加算は明細 1 行ごとに 1（`:133` ほか） |
| 問い合わせの書き方 | 8 本とも `SELECT *` で 1 表を読み、基準の列で絞って `ORDER BY` を付ける（3.7 のかたまりの一覧）。`CONNECT BY`・`WITH`・`UNION` は無い。通らない処理は無い（`ELSE` の `:358-359` は引数で決まるので通るものとして書いた）。同じ形のかたまり: 型 A（`write_*` 8 本）、型 B（`RUN` のファイルごとの手順 9 かたまり）、HULFT の配信管理情報（8 件）を、全部 1 つずつ照らした。照らし方: `write_*` は、見出しの名前の並びと、`PUT_LINE` の連結の中の列の名前の並びを、スクリプトで取り出して 1 つずつ対にした（8 本とも、見出しと値の数が同じで、順も同じ。`delinq_daily` 13/13、`collection` 13/13、`risk_loan` 8/8、`self_assess` 7/7、`large_exposure` 7/7、`industry_loan` 5/5、`provision` 6/6、`mgmt_monthly` 6/6）。項目ごとに通す関数（日付は `d`、月次の基準月は `q(TO_CHAR(...,'YYYYMM'))`、文字列の列は `q`、数値の列は `n`）が、DDL の列の型と合うことも確かめた。型 A・型 B の違いは型 B の #2 だけ（理由はコメントにある）。HULFT の 8 件の違いは `CDWHS02` の `PASSWORD=` の欠け 1 つ。棚卸しの「気づいた点」に挙がっていた候補（`CDWHS02` の暗号化、共有フォルダの延滞先一覧）は、どちらも違いとして確かめた。宣言した変数: `v_tmp_cnt` は値を受けるだけで読まない（`:306,324`）。`v_cnt` はかたまりごとに書き出しのサブプログラムが最初に 0 を入れ直す（`:120` ほか）ので、前のかたまりの値は残らない |
| 性能と排他 | `BULK COLLECT`・`FORALL` は無く、1 行ずつ `PUT_LINE` する。ループの中に SQL は無い。`FOR UPDATE`・`LOCK TABLE` は無い。同じ処理日に日次の `D10_030` と月次の `M04_060`・`M05_020` が同じ `CTL_FILE_SEND` に書くことがあるが、`FILE_ID` が違うので同じ行には当たらない |
| 権限と外とのやり取り | `AUTHID` の指定なし（定義者権限。`plsql/99_grant_exec.sql:8`）。実行権限は `CDWH_BATCH` に付与（`plsql/99_grant_exec.sql:59`）。シェルが `CTL_FILE_SEND` を読み書きする権限は `CDWH_BATCH` に `SELECT, UPDATE`（`plsql/99_grant_exec.sql:82`）。`UTL_FILE` で書く。ディレクトリオブジェクトは `DIR_CDWH_SEND` = `/cdwh/send`、`DIR_CDWH_SHARE` = `/mnt/share/eigyo/cdwh`（`ddl/00_directory.sql:10,14`）。開く向きは書き込み `'w'`（`:81`）。同じ名前のファイルは置き換えると考えられる【推測】（3.5）。DB リンク・`UTL_HTTP`・`DBMS_SCHEDULER`・メールは無い。トリガー・シノニム・ビュー・一時テーブルは、このパッケージが読み書きする表には無い（`ddl/02_ctl.sql`、`ddl/06_rpt.sql`、`ddl/07_view.sql` のビューは `RPT_`・`CTL_FILE_SEND` を使わない）。帳票ロール `ROLE_CDWH_REPORT` が `RPT_` の 8 表を、運用ロール `ROLE_CDWH_OPS` が `CTL_FILE_SEND` を読める（`ddl/08_grant.sql:30-37,42`）。レイアウトの資料は無い（ファイルの項目はソースの文だけから組んだ） |
| 起動シェル | `run_plsql.sh` が `sqlplus -s -L` に `WHENEVER OSERROR EXIT 8`・`WHENEVER SQLERROR EXIT 8 ROLLBACK`・`BEGIN PKG_FILE_EXPORT.RUN('<JOB_ID>', '<種類>'); END;`・`EXIT 0` を渡す（`shell/run_plsql.sh:63-74`）。接続は `run_plsql.sh` の中の平文の接続文字列 `CONNECT_STR`（`shell/run_plsql.sh:24`。値は写さない）。終了コードは 0 / 8 / 12（`shell/run_plsql.sh:78-91`）。`send_verify.sh`・`send_file.sh` は `batch.env` の `run_sql`（ウォレットの別名 `CDWH_CONN` で接続。`shell/batch.env:30,81-91`）を使う。処理日は 3 本とも `CTL_PROC_DATE` から取る（PL/SQL は `GET_PROC_DATE`、シェルは `get_proc_date`）。シェルが見るフォルダ `${CDWH_SEND}` = `/cdwh/send`（`shell/batch.env:39`）と、`UTL_FILE` のディレクトリオブジェクト `DIR_CDWH_SEND` = `/cdwh/send`（`ddl/00_directory.sql:10`）は同じパスである。ただし、`UTL_FILE` は DB のサーバーに書き、シェルはバッチサーバー `cdwh-bat01` で動く。バッチサーバーは Oracle のクライアントと TNS の別名で DB に接続しており（`shell/batch.env:17-18,29-30`）、DB が別のホストである可能性がある【推測】。同じホストか、フォルダを共有しているかは入力から決められない（5. の #5）。`DIR_CDWH_SHARE` のフォルダを扱うシェルは無い。入力が無いとき・0 件のとき: `RUN` は 0 件でも見出しだけのファイルを作って登録する（3.7）、`send_verify.sh` は照合の対象が 0 件なら 8（3.15）、`send_file.sh` は送るものが 0 件でも 0（3.16） |
| ジョブ（JP1） | 6 ジョブとも `jd=cod; wth=0; tho=4;`（`jobnet/CDWH_DAILY.txt:548-585`、`jobnet/CDWH_MONTH_RPT.txt:202-239,264-288`）。シェルが返す値は 0 と 8（`run_plsql.sh` は 12 も）で、0 は正常、8・12 は異常【事実】（`jp1-unit-definition.md` の「終了コードの判定」）。警告になる値は返さない。異常で終わると後続（件数確認、送信）は実行されない（`jp1-unit-definition.md` の「終わり方と、後続・リカバリー・リトライ」）。ジョブネットが異常で終わったときの `R_JN_D10_RPT_DAILY`・`R_JN_M04_RPT_REG`・`R_JN_M05_RPT_MGMT`（異常通知）は `ty=rj` で、参考資料に無く動きは【不明】（`jobnet/CDWH_DAILY.txt:55`、`jobnet/CDWH_MONTH_RPT.txt:18-19`。引き継ぎ資料は「リカバリージョブ」とする。`docs/README.md:109`）。自動リトライ（`abr=`）・保留（`ha=`）は指定なし。`etm=120` は参考資料に無く【不明】（引き継ぎ資料は「実行打ち切り時間」（分）。`docs/README.md:133`）（5. の #7）。実行ユーザーは `cdwhbat`。スケジュール: `CDWH_DAILY` は 19:30 開始、`JN_D10_RPT_DAILY` は `JN_D09_MRT_DAILY` の後（`jobnet/CDWH_DAILY.txt:28,44`）。`JN_M04_RPT_REG` は `sd=1,*3`（第 3 運用日と引き継ぎ資料にある）の 21:00、`JN_M05_RPT_MGMT` はその後（`jobnet/CDWH_MONTH_RPT.txt:16,125-126`）。月次の書き出しは日次と同じ夜に動く可能性があり、同じ処理日で `CTL_FILE_SEND` に登録するが、件数確認と送信は種類で分かれるので互いの行を扱わない（3.15、3.16）。再実行: 3.1、3.15、3.16 の「再実行」 |

## 5. 人の判断が要る所

| # | 種類 | 内容 | 根拠 | 確かめる相手・資料 |
|---:|---|---|---|---|
| 1 | 業務の意図 | 日次の書き出しで、延滞先日報と同じ内容（氏名・名称、電話番号、住所を含む 13 項目）を、営業推進部との共有フォルダ `DIR_CDWH_SHARE`（`/mnt/share/eigyo/cdwh`）に `延滞先一覧_<処理日>.csv` として毎日書く。送信ファイル管理に登録せず、件数確認・送信・移動・削除をする処理は入力に無い。ファイル名に日付が入るので、毎日 1 本ずつ増え続ける。引き継ぎ資料では、このフォルダは「行員の端末から開ける」とある。個人情報をこの置き場・この残し方で出すことが、今の取り決めどおりか | `:23,121-123,323-324`、`ddl/00_directory.sql:13-14`、`docs/README.md:86`（引き継ぎ資料による） | 営業推進部、情報セキュリティの担当 |
| 2 | 業務の意図 | 共有フォルダへの書き出し（`:324`）は、督促リストの書き出し（`:327`）と全体の確定（`:363`）より前にある。共有フォルダに書けない（マウントが外れている、容量が無い、など）と、`RUN` 全体が異常で終わり、送信用の延滞先日報・督促リストの登録も取り消され、営業店システムへの送信（`D10_040`・`D10_050`）も動かない。営業推進部向けの追加の出力の失敗で、営業店向けの送信まで止まることが、意図どおりか | `:324,327,363,366-370`、`jobnet/CDWH_DAILY.txt:520-521` | 営業推進部、営業店システムの担当、運用担当 |
| 3 | 業務の意図 | 経営会議月報（`MONTHLY_MGMT`）だけ件数確認のジョブが無く、書き出し（`M05_020`）の後すぐ送信（`M05_030`）する。`send_verify.sh` は `MONTHLY_MGMT` を受け付ける作りになっている。件数確認を外したのが意図どおりか | `jobnet/CDWH_MONTH_RPT.txt:249-250,264-288`、`shell/send_verify.sh:22` | JP1 の運用担当、経営管理システムの担当 |
| 4 | 業務の意図 | 日付の項目の書き方がファイルで違う。日次の 2 本は基準日・約定日を引用符なしの `YYYY-MM-DD` で書き（`d`）、月次の 6 本は基準月を引用符つきの `"YYYYMM"` で書く（`q(TO_CHAR(...,'YYYYMM'))`）。また、文字列の項目が NULL のときは `""`、数値の項目が NULL のときは空になる。ヘッダーのコメントは「文字列は二重引用符で囲む」とだけ書いている。受け取る側の取り込みの決まりに合っているか | `:17,50,57-59,67,128,153,155,177,199,221,243,264,286` | 受け取る側（営業店システム、当局報告システム、リスク管理システム、経営管理システム）の担当 |
| 5 | 不明 | `UTL_FILE` が書く `/cdwh/send` は DB のサーバーの上、`send_verify.sh`・`send_file.sh` が見る `/cdwh/send` はバッチサーバー `cdwh-bat01` の上である。パスは同じだが、DB が別のホストなら、定義のとおりでは別のフォルダを見ていることになる（ファイルが無いとして件数確認が 8 で終わる）。同じホストか、フォルダを共有しているか（NFS など）は入力から決められない。共有しているなら、`UTL_FILE` が作るファイルの持ち主と権限で、`cdwhbat` が `mv` で移せるかも分からない | `:81`、`ddl/00_directory.sql:10`、`shell/batch.env:17-18,29-30,39`、`shell/send_verify.sh:46-51`、`shell/send_file.sh:77,83`、`docs/README.md:10`（引き継ぎ資料による） | DBA、基盤の担当 |
| 6 | 不明 | 文字列の項目に改行（CR・LF）が入っているかどうか。`q` は改行を置き換えない。入っていれば、1 件がファイルの 2 行以上になり、`send_verify.sh` の件数（改行の数 − 1）が `RECORD_CNT` と合わず 8 で終わって、送信が止まる。日次のファイルの住所・氏名などの列（`ADDRESS` は 400 文字）に改行が入りうるかは、入れる側のデータによる | `:50`、`shell/send_verify.sh:52-57`、`ddl/06_rpt.sql:13-16,51-55` | 上流（顧客管理）の担当、このまとまりの前の `PRC_RPT_DELINQ_DAILY_LIST`・`PRC_RPT_COLLECTION_NOTICE` の設計書 |
| 7 | 不明 | 送信のジョブの打ち切り。`send_file.sh` はファイルごとに転送の終わりを最大 1800 秒（30 分）待ち、`MONTHLY_REG` は 5 本を順に送る（最大 150 分）。ジョブには `etm=120` があり、引き継ぎ資料は「実行打ち切り時間」（分）としている。そうであれば、転送が遅いときに途中で打ち切られ、送れたファイルの記録が済まない、または残りが送られないことがありうる【推測】。`etm=` の意味と打ち切られたときの終わり方は参考資料に無い | `shell/send_file.sh:77`、`shell/batch.env:60`、`jobnet/CDWH_MONTH_RPT.txt:228-239`、`docs/README.md:133`（引き継ぎ資料による） | JP1 の運用担当、HULFT の担当 |
| 8 | 不明 | ファイルの形のうち、ソースから決まらないもの。行の終わりの文字（LF と考えられる【推測】）、文字コード（コメントは UTF-8。DB の文字コードのまま書くと考えられる【推測】）、最後の行にも改行が付くか【推測】、共有フォルダのファイル名（日本語）が、ファイルサーバーの上でどう見えるか。HULFT の `TRANSTYPE=TEXT`・`COMP=3`・`CLEAR=K` が転送で中身をどう扱うか | `:17,81-82,324`、`data/hulft/hulft_snd.prm:9-12`、`docs/README.md:9,152`（引き継ぎ資料による） | DBA、HULFT の担当、受け取る側の担当、営業推進部 |
| 9 | 不明 | 出力の並び順（`ORDER BY`）に、受け取る側が頼っているか。並びは日次の 2 本が店番・延滞日数（督促段階）の降順・貸出番号、月次は区分やコードの順（大口信用供与等だけ比率の降順）である | `:126,151,175,197,219,241,262,284` | 受け取る側の担当 |
| 10 | 不明 | 止まったときの流し直しの手順。(a) 送信の後に書き出し（`RUN`）を流し直すと、送信状態が未送信に戻り、次の送信で同じファイルがもう一度送られる。(b) `send_file.sh` で送れたのに記録の `UPDATE` が失敗したファイルは未送信のまま残り、流し直すともう一度送られる。(c) 件数確認（`send_verify.sh`）を送信の後に流し直すと、対象が 0 件で 8 で終わる。どの順で何を流し直すかはソースから決められない | `:99-105`、`shell/send_file.sh:79-93`、`shell/send_verify.sh:32-33,62-65` | JP1 の運用担当（再実行の手順書） |
| 11 | 不具合の可能性 | 送信に失敗したファイルは `SEND_STATUS='9'` になり、`send_file.sh` は `'0'` の行だけを送るので、送信のジョブ（`D10_050`・`M04_080`・`M05_030`）だけを流し直しても何も送らず、0 で正常に終わる。引き継ぎ資料には「JP1/AJS3 から異常のジョブを再実行します。プログラムは同じ処理日で流し直してよい作りにしています」とあり、資料のとおりに送信のジョブを流し直すと、送れていないまま正常で終わることになる | `shell/send_file.sh:56-57,86-93,98-101`、`docs/README.md:161`（引き継ぎ資料による） | JP1 の運用担当、営業店システム・当局報告システムなどの受け取る側の担当 |
| 12 | 不具合の可能性 | HULFT の配信管理情報 8 件のうち、督促リスト（`CDWHS02`。氏名・名称（漢字・カナ）、電話番号、携帯電話番号、住所、引落口座番号を含む）だけ `PASSWORD=`（暗号キー）の行が無い。ほかの 7 件にはある。写したときの直し忘れに見える。引き継ぎ資料には「PASSWORD を設定した転送は HULFT がファイルを暗号化します」とあり、そのとおりなら督促リストは暗号化されずに送られる【推測】 | `data/hulft/hulft_snd.prm:18-26`（ほかは `:14,35,46,57,68,79,90`）、`docs/README.md:153`（引き継ぎ資料による）、`:147-148` | HULFT の担当、鍵管理の担当、営業店システムの担当 |

種類別の件数: 業務の意図 4、不明 6、不具合の可能性 2、計 12。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 10「ファイル書き出し」。シェル `send_verify.sh`・`send_file.sh` を含む） |
