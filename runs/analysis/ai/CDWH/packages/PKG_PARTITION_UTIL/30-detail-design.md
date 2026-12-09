# PKG_PARTITION_UTIL 詳細設計書

> 対象: `PKG_PARTITION_UTIL`（パーティション操作共通）と `PRC_PURGE_HISTORY`（保存期間切れ削除）。棚卸しの「10. 個別の設計書を作る対象」のまとまり 2「パーティション操作と保存期間切れ削除」。ファイルは `plsql/pkg_partition_util.sql`（189 行。仕様部 `:18-42`、本体 `:45-187`）、`plsql/prc_purge_history.sql`（85 行）。根拠は「ファイル名:行番号」（パスは `input/CDWH/` からの相対）。
> 表記: 【事実】ソースに書いてあること /【推測】ソースから推した判断 /【不明】ソースから決められないこと /【データ】サンプルデータから分かったこと。
> 関連: 概要は `10-overview.md`、機能の単位の説明は `20-basic-design.md`、項目の移送と編集は `40-dataflow.md`。

## 1. サブプログラムの一覧

| 名前 | 公開 / 非公開 | 種別 | 役割（1 文） | 呼び出し元 | 行番号 |
|---|---|---|---|---|---|
| `DATE_LITERAL`（論理名【不明】） | 非公開 | `FUNCTION` | 日付を `DATE 'YYYY-MM-DD'` の文字列にする | `ENSURE_PARTITION`、`TRUNCATE_FOR`、`EXCHANGE_FOR` | `plsql/pkg_partition_util.sql:53-59` |
| `EXEC_DDL`（論理名【不明】） | 非公開 | `PROCEDURE` | 文をログに残してから `EXECUTE IMMEDIATE` で実行する | 公開の 4 本すべて | `plsql/pkg_partition_util.sql:63-70` |
| `ENSURE_PARTITION`（パーティションの確保） | 公開 | `PROCEDURE` | 指定日のパーティションを `LOCK TABLE ... PARTITION FOR` で作らせる | ほかのまとまりの 8 本（3.3） | `plsql/pkg_partition_util.sql:21-24`（仕様）、`:74-82`（本体） |
| `TRUNCATE_FOR`（パーティションの切り捨て） | 公開 | `PROCEDURE` | 指定日のパーティションを切り捨てる | ほかのまとまりの 7 本（3.4） | `plsql/pkg_partition_util.sql:26-29`、`:86-98` |
| `EXCHANGE_FOR`（パーティションの交換） | 公開 | `PROCEDURE` | 指定日のパーティションを作業表と交換する | `PRC_DWH_LOAN_BALANCE`（3.5） | `plsql/pkg_partition_util.sql:31-35`、`:102-117` |
| `TRUNCATE_OLD`（保存期間切れパーティションの削除） | 公開 | `PROCEDURE` | 保存期間を過ぎたインターバルのパーティションを切り捨ててから削除する | `PRC_PURGE_HISTORY` | `plsql/pkg_partition_util.sql:37-41`、`:121-186` |
| `PRC_PURGE_HISTORY`（保存期間切れ削除） | 単独 | `PROCEDURE` | `CTL_PARAM` の群 `PURGE` に登録された表ごとに `TRUNCATE_OLD` を呼ぶ | ジョブ `M06_010` → `run_plsql.sh` | `plsql/prc_purge_history.sql:20-84` |

本数: 公開 4、非公開 2、単独 1、計 7（パッケージの中は公開 4、非公開 2、計 6）。

- 論理名は棚卸しの「論理名の一覧」のとおり（`output/CDWH/01-inventory.md` の論理名の表）。`DATE_LITERAL`・`EXEC_DDL` は一覧で【不明】とされており、名前を作らない。

## 2. パッケージの状態

| 変数・定数 | 型と初期値 | 意味 | 設定する所 | 読む所 |
|---|---|---|---|---|
| `c_log_code` | `CONSTANT VARCHAR2(10) := 'PRT001'` | ログに書くエラーコード【推測】（`LOG_ERROR` の 3 番目の引数に渡す） | `plsql/pkg_partition_util.sql:47` | `:68,96,115,172,177` |
| `e_no_partition` | `EXCEPTION`、`PRAGMA EXCEPTION_INIT(e_no_partition, -2149)` | ORA-02149 に付けた名前。コメントは「存在しないパーティション（ORA-02149）は読み飛ばす」とする（`:16`） | `plsql/pkg_partition_util.sql:48-49` | `:95,114,171` |

- パッケージ変数（値が変わるもの）: 無し。セッションの中に状態を持たない【事実】（本体の宣言は `:47-49` だけ）。
- 型: パッケージ単位の型は無し。`TRUNCATE_OLD` の中に `t_name_list`（`TABLE OF VARCHAR2(128)`）と `t_high_list`（`TABLE OF VARCHAR2(32767)`）がある（`:127-128`。3.6 を参照）。
- カーソル: パッケージ単位のカーソルは無し。`TRUNCATE_OLD` の中にカーソル変数 `v_cur`（`SYS_REFCURSOR`。`:131`）がある。
- 初期化部: 無し（`:186` の `END TRUNCATE_OLD;` のすぐ後が `END PKG_PARTITION_UTIL;`（`:187`））。
- `AUTHID`: 書かれていない。権限の SQL のコメントは「プログラムはすべて定義者権限（AUTHID の指定なし）」とする（`plsql/99_grant_exec.sql:8`）。定義者権限では、組み立てた DDL は持ち主（`CDWH`）の権限で動く【推測】（製品の標準の動きとして。参考資料に無い）。
- `PRC_PURGE_HISTORY` の定数: `c_program_id CONSTANT VARCHAR2(30) := 'PRC_PURGE_HISTORY'`（`plsql/prc_purge_history.sql:24`）。

## 3. サブプログラムの詳細

### 3.1 DATE_LITERAL（非公開）

- **目的**: 日付を、動的 SQL に埋め込める日付リテラルの文字列にする。
- **呼び出し元**: `ENSURE_PARTITION`（`plsql/pkg_partition_util.sql:81`）、`TRUNCATE_FOR`（`:93`）、`EXCHANGE_FOR`（`:110`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_date` | `DATE` | IN | パーティションを決める日付 | NULL なら `TO_CHAR` が NULL を返し、戻り値は `DATE ''` になる【事実】（`:58`）。呼ぶ側の DDL は文法の誤りでエラーになると考えられる【推測】（その DDL の実行結果は製品が決める） |
  | （戻り値） | `VARCHAR2` | — | `DATE 'YYYY-MM-DD'` の文字列 | — |

- **処理の流れ**:
  1. `'DATE ''' || TO_CHAR(p_date, 'YYYY-MM-DD') || ''''` を返す（`:58`）。書式を明示しているので `NLS_DATE_FORMAT` には頼らない【事実】。時刻は落ちる【事実】（書式に時刻が無い）。
- **業務の規則**: 無し（書式の変換だけ）。
- **トランザクション**: 無し。
- **エラーのときの動き**: 例外部は無し。
- **再実行**: 状態を持たない。

### 3.2 EXEC_DDL（非公開）

- **目的**: 組み立てた文をログに残し、実行する。
- **呼び出し元**: `ENSURE_PARTITION`（`plsql/pkg_partition_util.sql:80`）、`TRUNCATE_FOR`（`:92`）、`EXCHANGE_FOR`（`:109`）、`TRUNCATE_OLD`（`:165,167`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_sql` | `VARCHAR2` | IN | 実行する文 | 中身は検査しない【事実】（`:67-69`）。文の誤りは `EXECUTE IMMEDIATE` のエラーとして呼び出し元へ伝わる |

- **処理の流れ**:
  1. `PKG_CTL_COMMON.LOG_ERROR(NULL, 'I', c_log_code, p_sql, NULL)` で、重要度 `I`（情報）、コード `PRT001` として、文そのものを記録する（`:68`）。引数の中身は `40-dataflow.md` の 2.5（A）。
  2. `EXECUTE IMMEDIATE p_sql` で実行する（`:69`）。
  - 記録は実行の前に行うので、実行に失敗した文や、後で読み飛ばした文も「実行した文」として記録に残る【事実】（`:68-69` の順）。
- **業務の規則**: 無し。
- **トランザクション**: このサブプログラムは確定も取り消しも書かない。`LOG_ERROR` は自律トランザクションで、呼び出し側のトランザクションに影響しない【事実】（`plsql/pkg_ctl_common.sql:205`）。流す文が DDL（`ALTER TABLE`）なら、実行の前に暗黙に確定する（`product-behavior.md` の「Oracle の SQL と PL/SQL」）。`LOCK TABLE` は DDL ではないので確定しない【推測】（参考資料の DDL の例に `LOCK TABLE` が無いため）。
- **エラーのときの動き**: 例外部は無し。`EXECUTE IMMEDIATE` のエラーはそのまま呼び出し元へ出る【事実】（`:63-70` に `EXCEPTION` が無い）。`LOG_ERROR` は中で `WHEN OTHERS` を受けて外に出さない（`plsql/pkg_ctl_common.sql:251-254`）ので、記録に失敗しても実行に進む【事実】。
- **再実行**: 状態を持たない。

### 3.3 ENSURE_PARTITION（公開）

- **目的**: 指定日を含むパーティションを、インターバル・パーティション表に作らせる（コメント「指定日のパーティションを作らせる（インターバル）」`plsql/pkg_partition_util.sql:20`）。
- **呼び出し元**（どれもほかのまとまりのプログラム。表名は定数、日付は処理日か対象月。`output/CDWH/01-inventory.md` の 5. の「表名を定数で渡す呼び出し」）:

  | 呼ぶ側 | 表名 | 日付 | 根拠 |
  |---|---|---|---|
  | `PKG_DELINQ_CALC.PREPARE_PARTITION`（当日パーティションの準備） | `DWH_DELINQUENCY_DAILY`（延滞状況日次） | 処理日 | `plsql/pkg_delinq_calc.sql:29,37` |
  | `PKG_OBLIGOR_RATING.RUN`（入口） | `DWH_OBLIGOR_RATING`（債務者区分（月次）） | 対象月 | `plsql/pkg_obligor_rating.sql:28,157` |
  | `PKG_MRT_PROVISION_BASE.RUN`（入口） | `MRT_PROVISION_BASE_M`（引当基礎集計） | 対象月 | `plsql/pkg_mrt_provision_base.sql:30,139` |
  | `PRC_COLLATERAL_ALLOC`（保全配分） | `DWH_COLLATERAL_ALLOC`（保全配分（月次）） | 対象月 | `plsql/prc_collateral_alloc.sql:21,38` |
  | `PRC_DWH_DEPOSIT_BALANCE`（預金残高日次反映） | `DWH_DEPOSIT_BALANCE`（預金残高日次） | 処理日 | `plsql/prc_dwh_deposit_balance.sql:20,35` |
  | `PRC_LOAN_MONTH_END`（貸出月末残高確定） | `DWH_LOAN_MONTH_END`（貸出月末残高） | 対象月 | `plsql/prc_loan_month_end.sql:22,48` |
  | `PRC_MRT_DELINQ_SUMMARY_D`（延滞集計（日次）） | `MRT_DELINQ_SUMMARY_D`（延滞集計日次） | 処理日 | `plsql/prc_mrt_delinq_summary_d.sql:19,32` |
  | `PRC_DWH_LOAN_BALANCE`（貸出残高日次反映） | `DWH_LOAN_BALANCE_DAILY`（貸出残高日次） | 処理日 | `plsql/prc_dwh_loan_balance.sql:21,71` |

- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_table_name` | `VARCHAR2` | IN | 表名 | 検査しない。文字列のまま文に連結する【事実】（`:80`）。存在しない表、パーティション表でない表なら、文のエラーで呼び出し元へ出る【推測】（エラーの番号は製品が決める） |
  | `p_date` | `DATE` | IN | パーティションを決める日付 | NULL なら 3.1 のとおり `DATE ''` になる |

- **処理の流れ**:
  1. `LOCK TABLE <p_table_name> PARTITION FOR (DATE '<p_date の YYYY-MM-DD>') IN SHARE MODE` を組み立て、`EXEC_DDL` で記録して実行する（`:80-81`）。
  - インターバルの表で、まだ無いパーティションを `PARTITION FOR` で指してロックすると、そのパーティションが作られる【推測】（コメント `:20` と、名前「確保」から。参考資料に無い。5. の #9）。
- **業務の規則**: 無し（指定日のパーティションを用意するだけ）。
- **トランザクション**: 確定も取り消しも書かない。共有モードのロックは、呼び出し側のトランザクションが終わるまで続く【推測】（製品の標準の動きとして）。呼ぶ側は、この後に `TRUNCATE_FOR` か `EXCHANGE_FOR`（どちらも DDL）を呼ぶので、その DDL の前の暗黙の確定でロックが外れる【推測】。
- **エラーのときの動き**: 例外部は無し。エラーはそのまま呼び出し元へ出る。ほかのセッションが同じパーティションに相いれないロックを持っていると、`NOWAIT` が無いので待ち続けると考えられる【推測】（製品の標準の動きとして）。
- **再実行**: パーティションが既にあれば、ロックを取るだけで何も変わらない【推測】。

### 3.4 TRUNCATE_FOR（公開）

- **目的**: 指定日を含むパーティションの行を全部消す（当日分・当月分を作り直す前の準備）。
- **呼び出し元**: 3.3 の表のうち `PRC_DWH_LOAN_BALANCE` を除く 7 本。どれも同じ表名・同じ日付で、`ENSURE_PARTITION` のすぐ後に呼ぶ（`plsql/pkg_delinq_calc.sql:38`、`plsql/pkg_obligor_rating.sql:158`、`plsql/pkg_mrt_provision_base.sql:140`、`plsql/prc_collateral_alloc.sql:39`、`plsql/prc_dwh_deposit_balance.sql:36`、`plsql/prc_loan_month_end.sql:49`、`plsql/prc_mrt_delinq_summary_d.sql:33`）。
- **引数と戻り値**: `p_table_name`（`VARCHAR2`、IN、表名）、`p_date`（`DATE`、IN、日付）。想定外の値のときの動きは 3.3 と同じ。
- **処理の流れ**:
  1. `ALTER TABLE <p_table_name> TRUNCATE PARTITION FOR (DATE '<YYYY-MM-DD>') UPDATE INDEXES` を組み立て、`EXEC_DDL` で記録して実行する（`plsql/pkg_partition_util.sql:92-93`）。
  2. ORA-02149（`e_no_partition`）が起きたら、`PKG_CTL_COMMON.LOG_ERROR(NULL, 'I', 'PRT001', 'パーティションなし（切り捨て省略）', '<表名> <YYYY-MM-DD>')` を書いて、正常に戻る（`:94-97`。引数は `40-dataflow.md` の 2.5（B））。
- **業務の規則**:

  | 結果 | 動き | 根拠 |
  |---|---|---|
  | 切り捨てられた | 正常に戻る | `:92-93` |
  | ORA-02149 | 情報（`I`）として記録し、正常に戻る（エラーにしない） | `:94-97` |
  | ほかのエラー | 呼び出し元へ出る | `:94-97` に `WHEN OTHERS` が無い |

  - 存在しないパーティションを `PARTITION FOR` で指したときに ORA-02149 が起きることは、コメント（`:16`）に書かれているが、参考資料に無いので【推測】である。
  - `UPDATE INDEXES` は索引をあわせて保守する指定。この表たちの主キー・索引はローカルと DDL と引き継ぎ資料にある（例 `ddl/04_dwh.sql:292,297`、`docs/README.md:40`。引き継ぎ資料による）。
- **トランザクション**: DDL なので、実行の前と、エラー無く終わった後に暗黙に確定する（`product-behavior.md` の「Oracle の SQL と PL/SQL」）。呼ぶ側の、この前までの登録・更新はここで確定し、呼ぶ側の `ROLLBACK` では戻らない。
- **エラーのときの動き**: 上の表のとおり。ORA-02149 のときも、`EXEC_DDL` が先に文を記録している（3.2）ので、記録には文と「切り捨て省略」の 2 行が残る【事実】（`:68,96`）。
- **再実行**: 同じ引数で何度流しても、そのパーティションが空になるだけである。

### 3.5 EXCHANGE_FOR（公開）

- **目的**: 指定日のパーティションと作業表の中身を入れ替える（作業表に作った当日分を、表の当日パーティションにする）。
- **呼び出し元**: `PRC_DWH_LOAN_BALANCE` だけ。`EXCHANGE_FOR('DWH_LOAN_BALANCE_DAILY', <処理日>, 'DWH_LOAN_BALANCE_WK')`（`plsql/prc_dwh_loan_balance.sql:21-22,72`）。すぐ前に同じ表・日付で `ENSURE_PARTITION` を呼ぶ（`:71`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_table_name` | `VARCHAR2` | IN | パーティション表の名前 | 検査しない（`:109`） |
  | `p_date` | `DATE` | IN | パーティションを決める日付 | 3.1 のとおり |
  | `p_work_table` | `VARCHAR2` | IN | 交換の相手の作業表の名前 | 検査しない（`:111`） |

- **処理の流れ**:
  1. `ALTER TABLE <p_table_name> EXCHANGE PARTITION FOR (DATE '<YYYY-MM-DD>') WITH TABLE <p_work_table> INCLUDING INDEXES WITHOUT VALIDATION` を組み立て、`EXEC_DDL` で記録して実行する（`plsql/pkg_partition_util.sql:109-112`）。
  2. ORA-02149 が起きたら、`LOG_ERROR(NULL, 'I', 'PRT001', 'パーティションなし（交換省略）', '<表名> <YYYY-MM-DD>')` を書いて、正常に戻る（`:113-116`。2.5（C））。
- **業務の規則**:
  - `WITHOUT VALIDATION` なので、作業表の行がそのパーティションの範囲に入っているかを確かめずに入れ替える【推測】（製品の標準の動きとして。参考資料に無い）。呼ぶ側の `PRC_DWH_LOAN_BALANCE` は、交換の前に、基準日が処理日と違う行があれば -20111 で止める（`plsql/prc_dwh_loan_balance.sql:38-46`）。
  - 交換の後、作業表には、交換前のパーティションの行が入る【推測】（交換という操作の意味から）。
  - ORA-02149 のときの動きは 3.4 と同じく、エラーにしない。交換しないまま正常に戻るので、呼ぶ側も正常に終わり、作業表に作った当日分は表に入らない【事実】（`:113-116`、`plsql/prc_dwh_loan_balance.sql:72-73`）。5. の #2。
- **トランザクション**: DDL なので 3.4 と同じく暗黙に確定する。
- **エラーのときの動き**: ORA-02149 は記録して正常に戻る。ほかのエラーは呼び出し元へ出る（`:113-116` に `WHEN OTHERS` が無い）。
- **再実行**: 同じ引数で 2 回流すと、2 回目は 1 回目で入れ替えた中身をもう一度入れ替える（元に戻る）と考えられる【推測】（交換の意味から）。呼ぶ側は毎回作業表を空にして作り直してから呼ぶ（`plsql/prc_dwh_loan_balance.sql:34,50-67`）。

### 3.6 TRUNCATE_OLD（公開）

- **目的**: 保存期間を過ぎたパーティションを、切り捨ててから削除する（コメント `plsql/pkg_partition_util.sql:36`。更新履歴「保存期間切れ削除の共通化」`:15`）。
- **呼び出し元**: `PRC_PURGE_HISTORY` が、`CTL_PARAM`（パラメータ）の群 `PURGE` の行ごとに `TRUNCATE_OLD(<PARAM_KEY>, <数値部分>, <単位>)` で呼ぶ（`plsql/prc_purge_history.sql:64`）。運用ロール `ROLE_CDWH_OPS` にも実行権限があり、人が手で呼べる（`plsql/99_grant_exec.sql:63-65`、コメント `plsql/pkg_partition_util.sql:10-11`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_table_name` | `VARCHAR2` | IN | 表名 | 辞書を引く条件では `UPPER` を通し（`:149`）、DDL ではそのまま連結する（`:165,167`）。存在しない表、インターバルのパーティションが無い表なら、一覧が 0 件になり、何も消さずに正常に戻る【事実】（`:147-161,177-179`）。前後に空白があると `UPPER` だけでは一致せず、同じく 0 件になる【事実】（`TRIM` が無い） |
  | `p_keep` | `NUMBER` | IN | 保存期間の数 | NULL なら下限日が NULL になり、どのパーティションも消さずに正常に戻る【事実】（`:140,142,163`。NULL との比較は真にならない） |
  | `p_unit` | `VARCHAR2` | IN | 単位（`'D'` 日 / `'M'` 月） | `'D'`・`'M'` 以外（NULL を含む）は -20141 で止める（`:139-145`） |

- **処理の流れ**:
  1. 下限日 `v_cutoff` を決める（`:139-145`）。
     - `p_unit = 'D'`: `PKG_CTL_COMMON.GET_PROC_DATE - p_keep`（処理日から `p_keep` 日前。`:140`）。
     - `p_unit = 'M'`: `ADD_MONTHS(PKG_CTL_COMMON.GET_PROC_DATE, -p_keep)`（処理日から `p_keep` か月前。`:142`）。
     - ほか: `RAISE_APPLICATION_ERROR(-20141, '保存期間の単位が不正です: ' || p_unit)`（`:144`）。
  2. 動的 SQL でパーティションの一覧を開く（`:147-150`）: `SELECT PARTITION_NAME, HIGH_VALUE FROM USER_TAB_PARTITIONS WHERE TABLE_NAME = '<UPPER(p_table_name)>' AND INTERVAL = 'YES' ORDER BY PARTITION_POSITION`。
     - 表名は値を結ばず（`USING` を使わず）、引用符で囲んで文字列に埋め込む【事実】（`:149`）。
     - `INTERVAL = 'YES'` で、インターバルで自動で作られたパーティションだけに絞る【推測】（列の意味は参考資料に無い。コメント `:146` の「インターバルで作られたパーティションの一覧」から）。DDL で書いた最初のパーティション `P_INIT`（例 `ddl/04_dwh.sql:171`）は対象にならない【推測】（同じ理由）。
     - 定義者権限なので、`USER_TAB_PARTITIONS` は持ち主 `CDWH` の表を見ると考えられる【推測】（製品の標準の動きとして。2. を参照）。
  3. 一覧を最後まで読み、名前を `v_names`、上限値の文字列を `v_highs` に順に入れてから、カーソルを閉じる（`:151-159`）。コメントは「先に読み切ってから削除する」とする（`:146`）。
  4. 一覧の 1 件ずつ（`FOR i IN 1 .. v_names.COUNT`。`:161`）:
     1. 上限値の文字列を `EXECUTE IMMEDIATE 'SELECT ' || v_highs(i) || ' FROM DUAL' INTO v_high_date` で日付にする（`:162`）。上限値の文字列が日付の式であること（`TO_DATE(...)` の形）は【推測】（製品の標準の動きとして）。6 表とも分け方の列は `DATE`（`ddl/04_dwh.sql:158,170,242,256,276,295,407,420,437,452`、`ddl/05_mrt.sql:9,23`）。
     2. `v_high_date <= v_cutoff` のときだけ（`:163`）:
        1. `ALTER TABLE <p_table_name> TRUNCATE PARTITION <名前> UPDATE INDEXES` を `EXEC_DDL` で記録して実行（`:165-166`）。
        2. `ALTER TABLE <p_table_name> DROP PARTITION <名前> UPDATE INDEXES` を `EXEC_DDL` で記録して実行（`:167-168`）。
        3. 削除した数 `v_drop_cnt` に 1 を足す（`:169`）。
        4. 1〜3 の間に ORA-02149 が起きたら、`LOG_ERROR(NULL, 'I', 'PRT001', 'パーティションなし（削除省略）', '<表名> <パーティション名>')` を書いて次の 1 件へ進む（`:170-173`。2.5（D））。数は足さない。
  5. `LOG_ERROR(NULL, 'I', 'PRT001', '保存期間切れ削除 <v_drop_cnt> パーティション（下限日 <YYYY-MM-DD>）', <表名>)` を書く（`:177-179`。2.5（E））。
- **業務の規則**:

  削除するかの判定（`:139-145,163`）:

  | 単位 | 下限日 | 削除するパーティション | 残るパーティション |
  |---|---|---|---|
  | `D` | 処理日 − `p_keep` 日 | 上限値（そのパーティションに入る値の上限。その日は含まない）が下限日以前のもの | 上限値が下限日より後のもの |
  | `M` | `ADD_MONTHS(処理日, −p_keep)` | 同上 | 同上 |
  | ほか | — | -20141 で止める | — |

  - 上限値は「その値より小さい行が入る」境目なので、`上限値 <= 下限日` のパーティションには、下限日より前の行だけが入っている【推測】（範囲パーティションの `VALUES LESS THAN` の意味から）。言い換えると、下限日以後の行を持つパーティションは残る。
  - 日単位の表（1 日 1 パーティション。`NUMTODSINTERVAL(1, 'DAY')`、例 `ddl/04_dwh.sql:170`）に `400D` なら、基準日が「処理日 − 400 日」から処理日までの 401 日分が残り、それより前の日のパーティションが消える【推測】（上の読み方を当てはめた。各パーティションの上限値が翌日 0 時であることは製品の標準の動きで、参考資料に無い）。日数は暦日で、営業日ではない【事実】（`:140` は日付から数を引くだけ）。
  - 月単位の表（`NUMTOYMINTERVAL(1, 'MONTH')`、例 `ddl/04_dwh.sql:452`）に `13M` なら、下限日を含む月のパーティション（上限値が翌月 1 日で下限日より後）は残る【推測】。
  - 削除の前に切り捨てる理由はソースに書かれていない【不明】。
  - パーティションの並び（`ORDER BY PARTITION_POSITION`）は処理の順を決めるだけで、結果は並びに頼らない【推測】（1 件ずつ独立に判定するため）。
- **トランザクション**: `TRUNCATE`・`DROP` は DDL なので、1 文ごとに前後で暗黙に確定する（`product-behavior.md` の「Oracle の SQL と PL/SQL」）。途中で止まったとき、それまでに切り捨て・削除したパーティションは戻らない。切り捨てた後、削除の前に止まると、空のパーティションが残る【事実】（`:165-168` の順）。
- **エラーのときの動き**:

  | 段 | 受けるエラー | 受けた後 | 根拠 |
  |---|---|---|---|
  | 内側のブロック（1 件ごとの切り捨て・削除。`:164-174`） | ORA-02149（`e_no_partition`） | 記録して次の 1 件へ | `:170-173` |
  | 内側のブロック | ほかのエラー | 受けずに外側へ出る | `:170-174` に `WHEN OTHERS` が無い |
  | 外側のブロック（`:137-185`） | どのエラーも（`WHEN OTHERS`） | カーソルが開いていれば閉じて、同じエラーを上げ直す（`RAISE`） | `:180-185` |

  - 上限値を日付にする所（`:162`）は内側のブロックの外にあるので、そこでのエラー（日付の式でない、など）は外側の `WHEN OTHERS` で上げ直され、残りのパーティションは処理しない【事実】。
  - 単位の誤り（-20141）は、カーソルを開く前に起きる（`:144`）。外側の `WHEN OTHERS` では `v_cur%ISOPEN` が偽になり、閉じずに上げ直す【推測】（開いていないカーソル変数の `%ISOPEN` の値は参考資料に無い）。
  - `GET_PROC_DATE` は行が無ければ -20001 を上げる（`plsql/pkg_ctl_common.sql:75-77`）。そのまま外へ出る。
  - 呼び出し元に伝わる。止まったときの最後の記録（5. の件数の行）は書かれない【事実】（`:177-179` は正常の道だけ）。
- **再実行**: 削除したパーティションは一覧に出なくなるので、同じ引数で流し直すと、残っているものだけが対象になる【事実】（`:147-150`。`PRC_PURGE_HISTORY` のコメントも「何度流してもよい」とする `plsql/prc_purge_history.sql:14`）。切り捨てた後に止まって残った空のパーティションは、次の実行でもう一度切り捨ててから削除される【推測】。処理日が進めば下限日も進む（`:140,142`）。

### 3.7 PRC_PURGE_HISTORY（単独）

- **目的**: パラメータに登録された表ごとに、保存期間を過ぎたパーティションを消す（見出し `plsql/prc_purge_history.sql:4-6`）。
- **呼び出し元**: ジョブネット `CDWH_MONTH_PURGE`（月次 保存期間切れ削除）→ `JN_M06_PURGE`（保存期間切れ削除）→ ジョブ `M06_010`（パーティション削除）→ `/cdwh/bin/run_plsql.sh`（ジョブから PL/SQL のプログラムを呼ぶ共通のシェル）`PRC_PURGE_HISTORY`、環境変数 `JOB_ID=M06_010`（`jobnet/CDWH_MONTH_PURGE.txt:1-32`）。シェルは `PRC_PURGE_HISTORY('M06_010')` を組み立てて `sqlplus` で流す（`shell/run_plsql.sh:31-33,49,55-56,63-73`）。
- **引数と戻り値**:

  | 名前 | 型 | IN / OUT | 意味 | NULL や想定外の値のときの動き |
  |---|---|---|---|---|
  | `p_job_id` | `VARCHAR2` | IN | ジョブID（見出し `:8`） | `START_RUN` にそのまま渡すだけ（`:35`）。ジョブからは `M06_010`、`JOB_ID` が無ければシェルが `MANUAL` にする（`shell/run_plsql.sh:33`） |

- **処理の流れ**:
  1. `PKG_CTL_COMMON.START_RUN('PRC_PURGE_HISTORY', p_job_id)` で実行の記録を始め、実行ID を `v_run_id` に受ける（`:35`。2.7）。
  2. `CTL_PARAM` から `PARAM_GROUP = 'PURGE'` の行を `PARAM_KEY` の順に読み、1 行ずつ次を行う（`:40-66`）。
     1. 入力件数 `v_in_cnt` に 1 を足す（`:44`）。
     2. `v_value := UPPER(TRIM(PARAM_VALUE))`（`:47`）、`v_unit := SUBSTR(v_value, -1)`（最後の 1 文字。`:48`）。
     3. 単位が `D`・`M` でないか、最後の 1 文字を除いた部分が数字 1〜4 桁（`'^[0-9]{1,4}$'`）でなければ、-20601「保存期間の指定が正しくありません: <キー>=<値>」で止める（`:49-53`）。
     4. `v_keep := TO_NUMBER(最後の 1 文字を除いた部分)`（`:54`）。
     5. `v_keep <= 0` なら -20602「保存期間に 0 は指定できません: <キー>=<値>」で止める（`:55-58`）。
     6. `LOG_ERROR(v_run_id, 'I', NULL, '保存期間切れのパーティションを切り捨てます（保存期間 <v_keep><v_unit>）', <PARAM_KEY>)` を書く（`:61-63`。2.6（F））。
     7. `PKG_PARTITION_UTIL.TRUNCATE_OLD(PARAM_KEY, v_keep, v_unit)` を呼ぶ（`:64`。3.6）。
     8. 出力件数 `v_out_cnt` に 1 を足す（`:65`）。
  3. 1 行も無かったとき（`v_in_cnt = 0`）は、`LOG_ERROR(v_run_id, 'W', 'PRG0101', '保存期間の登録（CTL_PARAM の群 PURGE）がありません', NULL)` を書く（`:70-73`。2.6（G））。止めずに次へ進む。
  4. `COMMIT`（`:77`）。
  5. `PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt)`（`:78`。2.8）。
- **業務の規則**:

  保存期間の値（`PARAM_VALUE`）の判定（`:47-58`）:

  | 値の例 | `v_unit` | 数値部分 | 結果 | 根拠 |
  |---|---|---|---|---|
  | `400D`、`13m`、` 60D `（前後の空白・小文字は `UPPER(TRIM())` で吸収） | `D` / `M` | 1〜4 桁の数字、1 以上 | `TRUNCATE_OLD` を呼ぶ | `:47-64` |
  | `0D`、`0000M` | `D` / `M` | 0 | -20602 で止める | `:55-58` |
  | `400X`、`4OOD`、`12345D`、`400 D` | — | — | -20601 で止める | `:49-53` |
  | `D`、`M`（1 文字だけ） | `D` / `M` | 空（`SUBSTR(v_value, 1, 0)` は NULL） | 検査をすり抜け、`v_keep` は NULL のまま `TRUNCATE_OLD` を呼ぶ。下限日が NULL になり、何も消さずに正常に進む【推測】（下の注） | `:49-50,54-55`、`plsql/pkg_partition_util.sql:140,142,163` |
  | NULL、空白だけ | NULL | NULL | 検査をすり抜け、`TRUNCATE_OLD(キー, NULL, NULL)` を呼び、-20141 で止まる【推測】（下の注） | `:47-55`、`plsql/pkg_partition_util.sql:143-144` |

  - 注: `REGEXP_LIKE` に NULL を渡すと結果は NULL（真でも偽でもない）になり、`NOT` を付けても NULL のままで、`IF` の条件が真にならない、と読んだ。参考資料で確かめていないので【推測】とする。`CTL_PARAM.PARAM_VALUE` は NULL を許す（`ddl/02_ctl.sql:122`）。5. の #1。
  - 数値部分の上限は 9999（4 桁）【事実】（`:50`）。
  - 入力件数は群 `PURGE` の行の数、出力件数は `TRUNCATE_OLD` が正常に戻った回数で、消したパーティションの数ではない【事実】（`:44,65`）。正常に終わるときは、エラーなら途中で止まるので、2 つの数は同じになる【事実】。消したパーティションの数は、`TRUNCATE_OLD` の記録（3.6 の 5）にだけ出る。
  - `ORDER BY PARAM_KEY` は表を処理する順を決める。途中で止まると、それより後の表は処理されない（下の「エラーのときの動き」）。初期値の 6 表なら、`DWH_DELINQUENCY_DAILY`、`DWH_DEPOSIT_BALANCE`、`DWH_DEPOSIT_TXN`、`DWH_LOAN_BALANCE_DAILY`、`DWH_REPAY_RESULT`、`MRT_DELINQ_SUMMARY_D` の順になると考えられる【推測】（文字の並べ方 `NLS_SORT` は入力に無い。`plsql/00_param.sql:27-32`）。
- **トランザクション**: `TRUNCATE_OLD` の DDL が 1 文ごとに確定する（3.6）。`START_RUN`・`LOG_ERROR`・`END_RUN`・`FAIL_RUN` は自律トランザクション（`plsql/pkg_ctl_common.sql:120,151,173,205`）。このプロシージャ自身が登録・更新する表は無いので、`COMMIT`（`:77`）と `ROLLBACK`（`:81`）で確定・取り消しされる変更は無い【事実】（`:31-84` に `INSERT`・`UPDATE`・`DELETE` が無い）。途中で止まったときは、それまでに削除したパーティションは戻らない。
- **エラーのときの動き**:
  - `WHEN OTHERS` で `ROLLBACK` → `PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM)` → `RAISE`（`:79-83`）。呼び出し元（`sqlplus`）にエラーが伝わり、`WHENEVER SQLERROR EXIT 8 ROLLBACK` で 8 で終わる（`shell/run_plsql.sh:65`、`product-behavior.md` の「SQL*Plus」）。シェルは 8 を返す（接続のエラーなら 12。`shell/run_plsql.sh:78-91`）。
  - 1 つの表の値の誤り（-20601・-20602）や、1 つの表の削除の失敗で、後ろの表は処理されない。前の表で消したパーティションは戻らない【事実】（`:40-66,79-83`）。5. の #5。
  - `START_RUN` が失敗すると NULL を返し（`plsql/pkg_ctl_common.sql:136-140`）、`v_run_id` は NULL のまま進む。`END_RUN`・`FAIL_RUN` は 0 行の更新になり、実行の記録は残らない【事実】（`plsql/pkg_ctl_common.sql:153-158,176-180`）。ジョブの終わり方は変わらない。
- **再実行**: 3.6 の再実行のとおり。消し終わった表は対象のパーティションが無くなっているので、流し直すと止まった表から後ろが処理される【推測】。`CTL_JOB_RUN` には実行ごとに新しい行ができる（`plsql/pkg_ctl_common.sql:125-132`）。

## 4. 確認した点

| 項目 | 結果 |
|---|---|
| トランザクション | 明示の確定は `PRC_PURGE_HISTORY` の `COMMIT`（`plsql/prc_purge_history.sql:77`）と `ROLLBACK`（`:81`）だけで、どちらも確定・取り消しする変更が無い。実際の確定は DDL の暗黙の確定（`plsql/pkg_partition_util.sql:69` で流す `ALTER TABLE`）。`PRAGMA AUTONOMOUS_TRANSACTION` はこのまとまりには無し（呼ぶ先の `PKG_CTL_COMMON` の 4 本にある `plsql/pkg_ctl_common.sql:120,151,173,205`）。ループの中の確定: `TRUNCATE_OLD` は 1 パーティションごと、`PRC_PURGE_HISTORY` は表ごとに確定が進む（3.6、3.7） |
| 例外 | `e_no_partition`（ORA-02149）を `TRUNCATE_FOR`・`EXCHANGE_FOR`・`TRUNCATE_OLD` の内側で受け、記録して続ける（`:94-97,113-116,170-173`）。`WHEN OTHERS` は `TRUNCATE_OLD`（カーソルを閉じて `RAISE`。`:180-185`）と `PRC_PURGE_HISTORY`（`ROLLBACK`・`FAIL_RUN`・`RAISE`。`plsql/prc_purge_history.sql:79-83`）で、どちらも上げ直す。握りつぶす `WHEN OTHERS` は無し。`RAISE_APPLICATION_ERROR`: -20141（`:144`）、-20601（`plsql/prc_purge_history.sql:51-52`）、-20602（`:56-57`）。例外部の無い `SELECT INTO`: `EXECUTE IMMEDIATE ... INTO v_high_date`（`:162`。`DUAL` なので 1 行）。明示カーソル: `v_cur`（`:147-159`）は例外の道でも `:182-184` で閉じる。入れ子のブロックは 3.6 の表 |
| 状態 | パッケージ変数は無し、初期化部は無し（2.） |
| 再帰 | 無し（どのサブプログラムも自分自身を呼ばない。`TRUNCATE_OLD` → `EXEC_DDL` → `PKG_CTL_COMMON.LOG_ERROR` の一方向） |
| 同じ形のかたまり | 3 回以上続く同じ形の文は無し。2 つの対を見比べた: `TRUNCATE_FOR` と `EXCHANGE_FOR` の例外部（`:94-97` と `:113-116`）は、メッセージの「切り捨て省略」「交換省略」だけが違う。`TRUNCATE_OLD` の 2 つの DDL（`:165-166` と `:167-168`）は `TRUNCATE` と `DROP` だけが違う。違いはどちらも文の目的どおり |
| 動的 SQL | 6 か所。`LOCK TABLE ... PARTITION FOR`（`:80-81`）、`ALTER TABLE ... TRUNCATE PARTITION FOR`（`:92-93`）、`ALTER TABLE ... EXCHANGE PARTITION FOR ... WITH TABLE`（`:109-112`）、`OPEN v_cur FOR 'SELECT ... FROM USER_TAB_PARTITIONS ...'`（`:147-150`）、`SELECT <上限値> FROM DUAL`（`:162`）、`ALTER TABLE ... TRUNCATE PARTITION <名前>` と `DROP PARTITION <名前>`（`:165-168`）。どれも値を結ばず文字列を連結する。表名は引数（`PRC_PURGE_HISTORY` からは `CTL_PARAM.PARAM_KEY`）、パーティション名・上限値は辞書の値。名前の検査（`DBMS_ASSERT` など）は無し。棚卸しの動的 SQL の表 #6〜#11 と合う |
| 暗黙の動作 | 日付の文字列化は書式を明示（`:58,97,116,178`）。数を文字にする暗黙の変換は `v_drop_cnt`（`:178`）、`v_keep`（`plsql/prc_purge_history.sql:62`）で、どちらも整数なので書式に左右されないと考えられる【推測】。NULL の扱い: 3.6 の引数の表、3.7 の判定の表。処理日は `GET_PROC_DATE`（`CTL_PROC_DATE.PROC_DATE`）を使い `SYSDATE` は使わない（`:140,142`）。処理日に時刻が入るかは入力から決まらない【不明】（入るなら境目が時刻の分ずれる） |
| 計算 | 下限日の計算だけ（`:140,142`）。丸めは無し。`ADD_MONTHS` に負の数を渡す |
| 問い合わせの書き方 | `ORDER BY PARTITION_POSITION`（`:150`）、`ORDER BY PARAM_KEY`（`plsql/prc_purge_history.sql:43`）。並びの意味は 3.6・3.7。`CONNECT BY`・`WITH`・`UNION`: 無し。動かない処理: 無し（`TRUNCATE_OLD` の -20141 は `PRC_PURGE_HISTORY` からは単位を検査した後なので、値が NULL のときにだけ通る。3.7 の表） |
| 性能と排他 | `BULK COLLECT`・`FORALL` は無し。一覧は 1 行ずつ `FETCH` してコレクションに入れる（`:151-158`）。`LOCK TABLE ... IN SHARE MODE`（`:80-81`）に `NOWAIT` が無い。`TRUNCATE`・`DROP`・`EXCHANGE` は同じ表を使う処理と排他になると考えられる【推測】。月次の削除は日次バッチと同じ夜に動きうる（5. の #8） |
| 権限と外とのやり取り | `AUTHID` 無し＝定義者権限（`plsql/99_grant_exec.sql:8`）。実行権限は `CDWH_BATCH`（夜間バッチの利用者）と `ROLE_CDWH_OPS`（運用ロール）（`plsql/99_grant_exec.sql:20,60,65`）。`CTL_PARAM` は運用ロールが登録・更新できる（`ddl/08_grant.sql:44`）。DB リンク、`UTL_FILE`、`UTL_HTTP`、`DBMS_SCHEDULER`・`DBMS_JOB`、`DBMS_LOCK`、`DBMS_PIPE`・`DBMS_ALERT`、メール: このまとまりには無し（ログファイルは呼ぶ先の `LOG_ERROR` が `DIR_CDWH_LOG` に追記する。`plsql/pkg_ctl_common.sql:234-243`）。トリガー: 入力の DDL に無し。シノニム・ビュー: 触らない。一時テーブル: 無し |
| 起動シェル | `run_plsql.sh`: `batch.env` を読み（`shell/run_plsql.sh:21`）、プログラムID とジョブID の形を確かめ（`:36-43`）、`PRC_PURGE_HISTORY('<JOB_ID>')` を組み立てて `sqlplus -s -L` で流す（`:49-73`）。`ALTER SESSION SET CURRENT_SCHEMA = CDWH`（`:68`）。0 以外は 8、接続のエラーの文字があれば 12（`:78-91`）。接続の文字列は平文でシェルに書かれている（`shell/run_plsql.sh:24` の変数 `CONNECT_STR`。値は写さない）。`batch.env` はウォレットを使うとしている（`shell/batch.env:5-6`） |
| ジョブ（JP1） | `M06_010`: `jd=cod`、`wth=0`、`tho=4`（`jobnet/CDWH_MONTH_PURGE.txt:29-31`）。0 が正常、1〜4 が警告、5 以上が異常（`jp1-unit-definition.md` の「終了コードの判定」）。シェルが返す 0・8・12 のうち 8・12 は異常で、後続 `M06_020`（統計情報）は動かない（同「終わり方と、後続・リカバリー・リトライ」）。`R_JN_M06_PURGE`（異常通知、`ty=rj`）は種類が参考資料に無く【不明】（棚卸しの 2.）。`etm=120`（`:27`）は参考資料に無く【不明】（引き継ぎ資料は「実行打ち切り時間」とする。`docs/README.md:133`。引き継ぎ資料による）。ルートは `sd=1,*5`、`st=1,22:00`、`cy=1,(1,m)`（`:7-9`。`*5` の読み方は棚卸しで【不明】） |

## 5. 人の判断が要る所

| # | 種類 | 内容 | 根拠 | 確かめる相手・資料 |
|---:|---|---|---|---|
| 1 | 不具合の可能性 | `CTL_PARAM` の群 `PURGE` の値が `D` か `M` の 1 文字だけだと、数値部分が NULL になり、-20601・-20602 の検査をすり抜ける。`TRUNCATE_OLD` は下限日が NULL になって何も消さず、記録は「保存期間切れ削除 0 パーティション（下限日 ）」、ジョブは正常（0）で終わる。その表の削除が止まったことに気づく手段は記録の文面だけになる。`REGEXP_LIKE` に NULL を渡したときの値は【推測】（3.7 の注） | `plsql/prc_purge_history.sql:48-55,64`、`plsql/pkg_partition_util.sql:140,142,163,177-179`、`ddl/02_ctl.sql:122` | 開発・保守の担当 |
| 2 | 不具合の可能性 | `EXCHANGE_FOR` は ORA-02149 のとき、交換をせずに情報（`I`）の記録だけで正常に戻る。呼ぶ `PRC_DWH_LOAN_BALANCE` も正常に終わり、作業表に作った当日の貸出残高は `DWH_LOAN_BALANCE_DAILY` に入らない。すぐ前に `ENSURE_PARTITION` を呼ぶので、ふだんは起きないと考えられる【推測】 | `plsql/pkg_partition_util.sql:113-116`、`plsql/prc_dwh_loan_balance.sql:71-73` | 開発・保守の担当 |
| 3 | 不具合の可能性 | 資料とソースの食い違い。`PRC_PURGE_HISTORY` の見出しと引き継ぎ資料は「切り捨てる」と書くが、ソースは切り捨てた後にパーティションを削除（`DROP`）する。資料のとおりなら、パーティション自体は残ることになる | `plsql/prc_purge_history.sql:6,60`、`docs/README.md:159`（引き継ぎ資料による）、`plsql/pkg_partition_util.sql:165-168` | 運用担当（どちらを前提に運用しているか） |
| 4 | 業務の意図 | 保存期間の数え方。`D` は暦日で、処理日 − N 日の日から処理日までの N+1 日分が残る【推測】（3.6 の業務の規則）。削除は月 1 回なので、実行の直前には N+1 日より古いパーティションが最大で約 1 か月分残る。DDL のコメント「400日保存」「60日保存」「13か月保存」「10年保存」と、この数え方が合っているか | `plsql/pkg_partition_util.sql:140,142,163`、`ddl/04_dwh.sql:172,260,298,423,454`、`jobnet/CDWH_MONTH_PURGE.txt:7-9` | 業務の担当、運用担当 |
| 5 | 業務の意図 | 1 つの表の値の誤り（-20601・-20602）や削除の失敗で、`PARAM_KEY` の順で後ろの表は処理されずにジョブが異常で終わる。前の表で消したパーティションは DDL で確定済みで戻らない。表ごとに続けるのでなく全体を止める作りでよいか | `plsql/prc_purge_history.sql:40-66,79-83`、`plsql/pkg_partition_util.sql:165-168,180-185` | 運用担当 |
| 6 | 業務の意図 | 削除が止まったことを知らせる作りが弱い。群 `PURGE` の行が無いときは警告（`W`、`PRG0101`）を記録するだけでジョブは正常（0）で終わる。キーの表名の綴りの誤り・前後の空白・インターバルでない表は、一覧が 0 件になり、何も消さずに正常で終わる | `plsql/prc_purge_history.sql:70-73,77-78`、`plsql/pkg_partition_util.sql:147-150,177-179` | 運用担当（警告の記録を誰が見るか） |
| 7 | 業務の意図 | 運用ロール `ROLE_CDWH_OPS` は、公開の 4 本を任意の表名・作業表名で呼べる。名前は検査されずに DDL に連結され、定義者権限（`CDWH`）で動く【推測】。削除する表を決める `CTL_PARAM` も運用ロールが登録・更新できる。手作業の切り捨てのためと書かれているが（`plsql/99_grant_exec.sql:63`）、交換と保存期間切れ削除まで任意の表に使える範囲が意図どおりか | `plsql/99_grant_exec.sql:8,65`、`ddl/08_grant.sql:44`、`plsql/pkg_partition_util.sql:80,92,109-111,149,165,167` | セキュリティの担当、DBA |
| 8 | 不明 | 本番の `CTL_PARAM` の群 `PURGE` の行。入力にあるのは初期値の SQL の 6 表だけで、月のパーティションを持つ `DWH_LOAN_MONTH_END`（コメントは「10年保存」）、`DWH_OBLIGOR_RATING`、`DWH_COLLATERAL_ALLOC`、`MRT_PROVISION_BASE_M` は入っていない | `plsql/00_param.sql:27-32`、`ddl/04_dwh.sql:487,525,560`、`ddl/05_mrt.sql:114` | 運用担当 |
| 9 | 不明 | 月次の削除（第 5 運用日 22:00）と日次バッチ（毎日 19:30 から）が同じ夜に並んで動きうる。ルートジョブネットの間に順序の定義は無い。(1) `GET_PROC_DATE` が日次の処理日更新の前後どちらの値を返すかで下限日が 1 日ずれる。(2) 日次が同じ表を使っている間に `TRUNCATE`・`DROP` がロックで待つか失敗するか | `jobnet/CDWH_MONTH_PURGE.txt:7-9`、`jobnet/CDWH_DAILY.txt:27-29`、`plsql/pkg_partition_util.sql:140,142` | JP1 の運用担当、DBA |
| 10 | 不明 | 参考資料に無い製品の動きに頼っている所。(1) `LOCK TABLE ... PARTITION FOR` でインターバルのパーティションが作られること、(2) 無いパーティションを指したときの番号が ORA-02149 であること、(3) 定義者権限の中の `USER_TAB_PARTITIONS` が持ち主 `CDWH` の表を見ること、(4) `HIGH_VALUE` の文字列を `SELECT ... FROM DUAL` で日付にできること、(5) `INTERVAL = 'YES'` がインターバルで作られたパーティションだけを指すこと | `plsql/pkg_partition_util.sql:16,20,49,80-81,147-150,162` | DBA、Oracle の説明書 |

種類別の件数: 不具合の可能性 3、業務の意図 4、不明 3、計 10。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 2） |
