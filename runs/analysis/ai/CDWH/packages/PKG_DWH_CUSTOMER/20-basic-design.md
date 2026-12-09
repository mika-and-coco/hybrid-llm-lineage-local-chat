# PKG_DWH_CUSTOMER 基本設計書

> 対象: まとまり 4「顧客の統合」。`PKG_DWH_CUSTOMER`（顧客統合（履歴））、`PRC_DWH_CUSTOMER_CONTACT`（顧客連絡先統合）、`PRC_DWH_CREDIT_GROUP`（与信グループ統合）。
> もとにした文書: `30-detail-design.md`、`40-dataflow.md`、`01-inventory.md`。詳しい根拠は各文書にある。
> 表記: 【事実】/【推測】/【不明】/【データ】。

## 1. 機能の一覧

単独のプロシージャ 2 本は、それぞれが 1 つの入口なので、パッケージの公開サブプログラムと同じく 1 つの機能として数え、パッケージの後に並べた。

| 機能 ID | 機能の名前 | 何をするか（1〜2 文） | 入口のサブプログラム | 呼ぶジョブ | 詳細設計書の節 |
|---|---|---|---|---|---|
| F1 | 顧客履歴の反映 | 顧客基本（受信）の当日分と、顧客（履歴）の今の版を比べ、属性が変わった顧客の版を閉じて新しい版を作る。新しい顧客には最初の版を作る | `PKG_DWH_CUSTOMER.RUN`（入口） | `D05_010`（顧客履歴） | 3.1 |
| F2 | 顧客連絡先の反映 | 顧客住所・連絡先（受信）の当日分で顧客連絡先を登録・更新し、受信に無い連絡先を消す。都道府県コードを付ける | `PRC_DWH_CUSTOMER_CONTACT`（顧客連絡先統合） | `D05_020`（顧客連絡先） | 3.2 |
| F3 | 与信グループの反映 | 与信グループ（受信）の当日分を、グループ・顧客・有効開始日の単位で与信グループ（履歴）に登録・更新する | `PRC_DWH_CREDIT_GROUP`（与信グループ統合） | `D05_030`（与信グループ） | 3.3 |

## 2. 起動のされ方

| 機能 | ジョブネット / ジョブ | いつ | 起動シェル | 渡る引数（JP1 → シェル → PL/SQL） | 先行ジョブ |
|---|---|---|---|---|---|
| F1 | `CDWH_DAILY`（日次バッチ 融資・延滞管理）/ `JN_D05_DWH_CUST`（顧客統合）/ `D05_010` | 日次。ルートは毎日 19:30 開始で、休業日は動かない（`sh=1,ca`）。`JN_D05_DWH_CUST` は自分の開始時刻を持たず、`JN_D02_RECV_CIF`（顧客ファイル受信・取込。20:30 開始）が終わってから動く。休業日の決まり（カレンダー）は渡されていない（棚卸しの 2.3） | `run_plsql.sh`（ジョブから PL/SQL のプログラムを呼ぶ共通のシェル） | `env="JOB_ID=D05_010"`、`prm="PKG_DWH_CUSTOMER"` → `PKG_DWH_CUSTOMER.RUN('D05_010')` | `JN_D02_RECV_CIF`（ジョブネットの関連線） |
| F2 | 同 / `D05_020` | F1 が正常に終わった後 | 同 | `env="JOB_ID=D05_020"`、`prm="PRC_DWH_CUSTOMER_CONTACT"` → `PRC_DWH_CUSTOMER_CONTACT('D05_020')` | `D05_010` |
| F3 | 同 / `D05_030` | F1 が正常に終わった後。F2 と同時に動く可能性がある | 同 | `env="JOB_ID=D05_030"`、`prm="PRC_DWH_CREDIT_GROUP"` → `PRC_DWH_CREDIT_GROUP('D05_030')` | `D05_010` |

根拠: `jobnet/CDWH_DAILY.txt:27-36,237-285`、`shell/run_plsql.sh:31-57`。F2・F3 は F1 の結果（`DWH_CUSTOMER`）を読まないが、ジョブの順で F1 の後に置かれている【事実】。

## 3. 機能ごとの設計

### 3.1 F1 顧客履歴の反映

- **目的**: 顧客の属性を、有効期間つきの履歴として残す（`30-detail-design.md` の 3.1）。
- **入力**: `STG_CIF_CUSTOMER`（顧客基本（受信））の当日分（新しい属性）。`DWH_CUSTOMER`（顧客（履歴））の今の版（比べる相手）。`CTL_PROC_DATE`（処理日付管理）の処理日（有効期間の切れ目）。引数のジョブ ID（実行管理への記録）。
- **処理の概要**:
  1. 実行管理に開始を記録し、処理日を取る。
  2. 同じ処理日の再実行に備え、この処理日に作った版を消し、この処理日に閉じた版を今の版に戻す。
  3. 当日の受信と今の版を顧客番号で突き合わせ、氏名・名称、生年月日、性別、業種、主管店、法人番号、従業員数、年商、取引開始日、死亡・解散フラグの 11 項目のどれかが違う顧客の今の版を、処理日の前日で閉じる。
  4. 今の版が無い顧客（いま閉じた顧客と、初めて届いた顧客）に、処理日から有効な新しい版を作る。
  5. 確定し、件数をログと実行管理に記録する。
- **出力**: `DWH_CUSTOMER`。1 顧客 1 版 1 行。項目は `40-dataflow.md` の 2.1。実行管理とログに渡す値は 2.4。
- **主な業務の規則**: 個人法人区分は比べる項目に入っていない（区分だけが変わっても版は作られない。`30-detail-design.md` の 5 節の #1）。NULL どうしは同じとみなす。受信に無くなった顧客は閉じない。新しい顧客の版は処理日から始まる（取引開始日ではない）。詳しくは `30-detail-design.md` の 3.1 の「業務の規則」。
- **前提と後続**: 前提は `JN_D02_RECV_CIF` の取込（`load_cif.sh`（顧客ファイル取込））と件数照合（`PKG_FILE_RECV_CHECK`（受信ファイル件数照合））。後続は、`DWH_CUSTOMER` を読む貸出月末残高確定（`PRC_LOAN_MONTH_END`）、分析用顧客の作成（マスク）（`PRC_MRT_ANALYTICS_MASK`）、延滞先日報作成（`PRC_RPT_DELINQ_DAILY_LIST`）、督促リスト作成（`PRC_RPT_COLLECTION_NOTICE`）と、照会用顧客（氏名をマスク）（`V_CUSTOMER_MASKED`）（棚卸しの 6.）。

### 3.2 F2 顧客連絡先の反映

- **目的**: 顧客の住所・連絡先を、受信と同じ最新の状態にそろえる（`30-detail-design.md` の 3.2）。
- **入力**: `STG_CIF_ADDRESS`（顧客住所・連絡先（受信））の当日分。`MST_CODE`（汎用コードマスタ）の都道府県（`CODE_TYPE='PREF'`）の行。処理日、ジョブ ID。
- **処理の概要**:
  1. 実行管理に開始を記録し、処理日を取る。
  2. 当日の受信が 0 件なら、全件を消さないようにエラーで止める。
  3. 受信の 1 行ごとに、住所1 の頭が都道府県の名称と合う行から都道府県コードを決め、顧客番号と住所連番で、あれば更新、無ければ登録する。
  4. 受信に無い連絡先を消す。
  5. 確定し、件数をログと実行管理に記録する。
- **出力**: `DWH_CUSTOMER_CONTACT`（顧客連絡先）。1 顧客・1 住所連番 1 行。項目は `40-dataflow.md` の 2.2。
- **主な業務の規則**: 全件の入れ替え（0 件のときだけ止める）。都道府県コードは当たる名称が無ければ NULL、複数あれば小さいコード値。詳しくは `30-detail-design.md` の 3.2。
- **前提と後続**: 前提は F1 と同じ取込と件数照合（ジョブの順では F1 の後）。後続は `PRC_MRT_ANALYTICS_MASK`、`PRC_RPT_DELINQ_DAILY_LIST`、`PRC_RPT_COLLECTION_NOTICE`、`V_CUSTOMER_MASKED`。`PUBLIC` にも参照の権限がある（`ddl/08_grant.sql:16`）。

### 3.3 F3 与信グループの反映

- **目的**: 与信グループ（親子会社・実質同一）の構成を、有効期間つきの履歴として持つ（`30-detail-design.md` の 3.3）。
- **入力**: `STG_CIF_GROUP`（与信グループ（受信））の当日分。処理日、ジョブ ID。
- **処理の概要**:
  1. 実行管理に開始を記録し、処理日を取る。
  2. 受信の 1 行ごとに、有効開始日を日付にし、有効終了日が空なら 9999-12-31 にする。
  3. グループコード・顧客番号・有効開始日で、あれば有効終了日・グループ名・親子区分を更新し、無ければ登録する。
  4. 確定し、件数を実行管理に記録する（情報のログは書かない）。
- **出力**: `DWH_CREDIT_GROUP`（与信グループ（履歴））。1 グループ・1 顧客・1 有効開始日 1 行。項目は `40-dataflow.md` の 2.3。
- **主な業務の規則**: 受信に無くなった行は消さず、閉じもしない（`30-detail-design.md` の 5 節の #3）。有効開始日はキーなので、直されると別の行になる（同 #4）。
- **前提と後続**: 前提は F1 と同じ取込と件数照合（ジョブの順では F1 の後）。後続は月次の大口与信集計（`PRC_MRT_LARGE_EXPOSURE`）と大口信用供与等作成（当局向け）（`PRC_RPT_LARGE_EXPOSURE`）。

## 4. データ

### 4.1 機能とデータの対応

| 機能 | `STG_CIF_CUSTOMER` | `STG_CIF_ADDRESS` | `STG_CIF_GROUP` | `MST_CODE` | `CTL_PROC_DATE` | `DWH_CUSTOMER` | `DWH_CUSTOMER_CONTACT` | `DWH_CREDIT_GROUP` | `CTL_JOB_RUN`・`CTL_ERROR_LOG`（`PKG_CTL_COMMON` 経由） |
|---|---|---|---|---|---|---|---|---|---|
| F1 | R | | | | R | CRUD | | | C・U（ログ C） |
| F2 | | R | | R | R | | CRUD | | C・U（ログ C） |
| F3 | | | R | | R | | | CRU | C・U（異常のときだけログ C） |

`CTL_PROC_DATE`・`CTL_JOB_RUN`・`CTL_ERROR_LOG` は、`PKG_CTL_COMMON`（実行管理共通）が読み書きする（`plsql/pkg_ctl_common.sql:70-73,126-132,153-158,176-180,219-225`）。

### 4.2 使うテーブルとファイル

| 名前 | 論理名 | 役割 | 主キー・一意制約 | DDL・レイアウト |
|---|---|---|---|---|
| `STG_CIF_CUSTOMER` | 顧客基本（受信） | F1 の入力 | 無し | `ddl/03_stg.sql:8-42` |
| `STG_CIF_ADDRESS` | 顧客住所・連絡先（受信） | F2 の入力 | 無し | `ddl/03_stg.sql:44-70` |
| `STG_CIF_GROUP` | 与信グループ（受信） | F3 の入力 | 無し | `ddl/03_stg.sql:72-90` |
| `MST_CODE` | 汎用コードマスタ | F2 の都道府県コード | `PK_MST_CODE (CODE_TYPE, CODE_VALUE)` | `ddl/01_mst.sql:140-155` |
| `CTL_PROC_DATE` | 処理日付管理 | 処理日（`PKG_CTL_COMMON` 経由） | 棚卸しの 6. を参照 | `ddl/02_ctl.sql` |
| `DWH_CUSTOMER` | 顧客（履歴） | F1 の出力（今の版は F1 の入力） | `PK_DWH_CUSTOMER (CUST_NO, EFF_FROM)`。索引 `IX_DWH_CUSTOMER_01 (CUST_NO, CURRENT_FLG)`、`IX_DWH_CUSTOMER_02 (MAIN_BRANCH_CD)` | `ddl/04_dwh.sql:8-53` |
| `DWH_CUSTOMER_CONTACT` | 顧客連絡先 | F2 の出力 | `PK_DWH_CUSTOMER_CONTACT (CUST_NO, ADDR_SEQ)` | `ddl/04_dwh.sql:55-86` |
| `DWH_CREDIT_GROUP` | 与信グループ（履歴） | F3 の出力 | `PK_DWH_CREDIT_GROUP (GROUP_CD, CUST_NO, EFF_FROM)`。索引 `IX_DWH_CREDIT_GROUP_01 (CUST_NO)` | `ddl/04_dwh.sql:88-112` |
| `CTL_JOB_RUN` | 実行管理 | 実行の記録（`PKG_CTL_COMMON` 経由） | 棚卸しの 6. を参照 | `ddl/02_ctl.sql` |
| `CTL_ERROR_LOG` | エラーログ | 情報・エラーのログ（`PKG_CTL_COMMON` 経由） | 同上 | `ddl/02_ctl.sql` |
| `/cdwh/log/cdwh_<処理日>.log` | — | 同じログのファイル（`LOG_ERROR` が追記） | — | `plsql/pkg_ctl_common.sql:234-243` |

## 5. 外とのつながり

| 相手 | 向き（呼ぶ / 受け取る / 渡す） | 何を | 根拠 |
|---|---|---|---|
| `PKG_CTL_COMMON`（実行管理共通）の `START_RUN`（実行開始）、`GET_PROC_DATE`（処理日）、`LOG_ERROR`（エラーログ（表とログファイルの両方に書く））、`END_RUN`（正常終了）、`FAIL_RUN`（異常終了（エラーログにも残す）） | 呼ぶ | 実行の開始・終了・ログの記録、処理日 | `plsql/pkg_dwh_customer.sql:43-44,159-162,166`、`plsql/prc_dwh_customer_contact.sql:29-30,96-99,103`、`plsql/prc_dwh_credit_group.sql:26-27,62,66` |
| `load_cif.sh`（顧客ファイル取込）と SQL*Loader の制御ファイル | 受け取る | STG_ の 3 表の当日分。制御ファイル（取り込み方、空欄の扱い）は渡されていない | `shell/load_cif.sh:25,59-63` |
| 顧客管理（送り元のシステム） | 受け取る（`load_cif.sh` 経由） | 顧客基本・住所連絡先・与信グループのファイル（毎日全件） | 見出し（`plsql/pkg_dwh_customer.sql:5`、`plsql/prc_dwh_customer_contact.sql:5`、`plsql/prc_dwh_credit_group.sql:5`） |
| DWH・MRT・RPT の後続のプログラムと照会用ビュー | 渡す | `DWH_CUSTOMER`、`DWH_CUSTOMER_CONTACT`、`DWH_CREDIT_GROUP` | 棚卸しの 6.、`ddl/07_view.sql:9-25` |
| DB リンク、ディレクトリオブジェクト、ファイルの書き出し | — | 無し（ログのファイルは `PKG_CTL_COMMON` が書く） | — |

## 6. エラーの扱い

### 6.1 終了コードの伝わり方

| 機能 | PL/SQL の例外 | sqlplus の終了コード | シェルの戻り値 | JP1 の判定 | 途切れている所 |
|---|---|---|---|---|---|
| F1・F2・F3 | `WHEN OTHERS` で `ROLLBACK` → `FAIL_RUN` → `RAISE`（上げ直す） | `WHENEVER SQLERROR EXIT 8 ROLLBACK` で 8。正常なら `EXIT 0` で 0（`product-behavior.md` の「SQL*Plus」） | 0 → 0。0 以外でログに接続エラーの文字があれば 12、ほかは 8（`shell/run_plsql.sh:78-91`） | `jd=cod; wth=0; tho=4;` で 0 は正常、8・12 は異常（`jp1-unit-definition.md`）。異常なら `JN_D05_DWH_CUST` の後続（F1 の異常なら F2・F3、ジョブネットの異常なら `JN_D06_DWH_LOAN`（融資統合）・`JN_D07_DWH_ACC`（預金統合））は動かない | 例外の伝わり方そのものに途切れは無い。ただし `START_RUN` が失敗しても処理は進み、登録が無ければ正常に終わって実行管理に記録が残らない（`30-detail-design.md` の 5 節の #2）。`FAIL_RUN`・`LOG_ERROR`・`END_RUN` の中の失敗は伝わらない |

### 6.2 エラーメッセージとログ

| 出す所 | 番号・メッセージ | どんなとき | 出力先 |
|---|---|---|---|
| F1（`plsql/pkg_dwh_customer.sql:159-161`） | `CUS001`（重要度 `I`）「顧客履歴を反映しました（閉じた版 N 件、新しい版 N 件）」 | 正常に確定した後 | `CTL_ERROR_LOG`、`/cdwh/log/cdwh_<処理日>.log`（`LOG_ERROR` 経由） |
| F2（`plsql/prc_dwh_customer_contact.sql:96-98`） | `CNT001`（重要度 `I`）「顧客連絡先を反映しました（反映 N 件、削除 N 件）」 | 正常に確定した後 | 同上 |
| F2（`plsql/prc_dwh_customer_contact.sql:38-40`） | -20131「STG_CIF_ADDRESS に当日分がありません」 | 当日の受信が 0 件 | 例外として上がり、`FAIL_RUN` が `CTL_JOB_RUN.MESSAGE` とエラーログ（コード `ORA-20131`）に残す。シェルのログ `/cdwh/log/PRC_DWH_CUSTOMER_CONTACT_<日時>.log` にも出る（`shell/run_plsql.sh:59,63`） |
| F1・F2・F3 の例外部 | `SQLERRM`（重要度 `E`。コードは `ORA-` で始まれば先頭 9 文字、ほかは `FAIL`） | すべてのエラー | `CTL_JOB_RUN`（状態 `E`）、`CTL_ERROR_LOG`、`cdwh_<処理日>.log`（`plsql/pkg_ctl_common.sql:176-188`） |
| F3 | 情報のログは無い | — | 実行管理の件数だけ |

## 7. 止まったときと再実行

| 機能 | 途中で止まったときに確定している範囲 | そのまま流し直したときに起きること |
|---|---|---|
| F1 | 無し（確定は最後の 1 回だけ。止まると全部取り消す）。実行管理の開始の記録とエラーのログだけは自律トランザクションで残る | この処理日に作った版を消し、閉じた版を開き直してからやり直すので、同じ受信なら同じ版の並びになる。開き直して閉じ直さなかった版の更新処理日は処理日のまま残る（`30-detail-design.md` の 3.1 の「再実行」） |
| F2 | 無し（同上） | 同じ受信で登録・更新・削除をやり直し、同じ行の並びになる。更新処理日・更新日時は全行が新しくなる |
| F3 | 無し（同上） | 同じ受信で登録・更新をやり直し、同じ行の並びになる。受信に無い行は残ったまま |

引き継ぎ資料は「プログラムは同じ処理日で流し直してよい作り」とする（引き継ぎ資料による。`docs/README.md:161`）。ソースで読める範囲では、3 本とも同じ処理日での流し直しで行が重ならない【事実】。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 4「顧客の統合」） |
