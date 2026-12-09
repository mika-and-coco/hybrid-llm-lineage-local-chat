# RPT_DAILY データフロー

> 対象: `PRC_RPT_DELINQ_DAILY_LIST`（延滞先日報作成）、`PRC_RPT_COLLECTION_NOTICE`（督促リスト作成）。ソースは `plsql/prc_rpt_delinq_daily_list.sql`、`plsql/prc_rpt_collection_notice.sql`。根拠は「ファイル名:行番号」（`plsql/` は省いて書く）。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> 関連: 手順は `30-detail-design.md`、サブシステム全体のつながりは `overall/30-dataflow.md`。

## 1. このパッケージのデータの流れ

```mermaid
flowchart LR
  PJ([p_job_id<br/>ジョブID])
  PD([CTL_PROC_DATE.PROC_DATE<br/>処理日<br/>GET_PROC_DATE 経由])
  RID([実行ID<br/>START_RUN の戻り値])
  ST([SYSTIMESTAMP])
  DD[(DWH_DELINQUENCY_DAILY<br/>延滞状況日次)]
  CU[(DWH_CUSTOMER<br/>顧客（履歴）)]
  CT[(DWH_CUSTOMER_CONTACT<br/>顧客連絡先)]
  BL[(DWH_LOAN_BALANCE_DAILY<br/>貸出残高日次)]
  PR[(MST_PRODUCT<br/>融資商品マスタ)]
  ML[(MRT_COLLECTION_LIST<br/>督促対象)]
  P1[PRC_RPT_DELINQ_DAILY_LIST<br/>延滞先日報作成]
  P2[PRC_RPT_COLLECTION_NOTICE<br/>督促リスト作成]
  R1[(RPT_DELINQ_DAILY_LIST<br/>延滞先日報)]
  R2[(RPT_COLLECTION_NOTICE<br/>督促リスト)]
  CTL[PKG_CTL_COMMON<br/>実行管理共通]
  PJ --> P1
  PJ --> P2
  PD --> P1
  PD --> P2
  RID --> P1
  RID --> P2
  ST --> P1
  ST --> P2
  DD --> P1
  CU --> P1
  CT --> P1
  BL --> P1
  PR --> P1
  ML --> P2
  CU --> P2
  CT --> P2
  P1 -->|削除・登録| R1
  P2 -->|削除・登録| R2
  P1 -->|引数| CTL
  P2 -->|引数| CTL
```

### 1.1 受け取るもの

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / 定数 / システムの値） | 使うサブプログラム | 用意する側 |
|---|---|---|---|---|
| `p_job_id` | ジョブID | 引数 | 2 本とも | `run_plsql.sh` が環境変数 `JOB_ID`（`D10_010` / `D10_020`）を渡す（`shell/run_plsql.sh:33,49`、`jobnet/CDWH_DAILY.txt:528,541`） |
| `PKG_CTL_COMMON.GET_PROC_DATE` の戻り値（`CTL_PROC_DATE.PROC_DATE`） | 処理日 | テーブル（関数経由） | 2 本とも | `PRC_SET_PROC_DATE`（棚卸しの 6.） |
| `PKG_CTL_COMMON.START_RUN` の戻り値 | 実行開始（が返す実行ID） | 関数の戻り値 | 2 本とも | `PKG_CTL_COMMON`（シーケンス `SEQ_CTL_RUN_ID`。`pkg_ctl_common.sql:125`） |
| `SYSTIMESTAMP` | — | システムの値 | 2 本とも | Oracle |
| `DWH_DELINQUENCY_DAILY` | 延滞状況日次 | テーブル | `PRC_RPT_DELINQ_DAILY_LIST` | `PKG_DELINQ_CALC.CALC_DELINQUENCY`（`JN_D08_DELINQ`。棚卸しの 6.） |
| `DWH_CUSTOMER` | 顧客（履歴） | テーブル | 2 本とも | `PKG_DWH_CUSTOMER.RUN`（`JN_D05_DWH_CUST`） |
| `DWH_CUSTOMER_CONTACT` | 顧客連絡先 | テーブル | 2 本とも | `PRC_DWH_CUSTOMER_CONTACT`（`JN_D05_DWH_CUST`） |
| `DWH_LOAN_BALANCE_DAILY` | 貸出残高日次 | テーブル | `PRC_RPT_DELINQ_DAILY_LIST` | `PRC_DWH_LOAN_BALANCE`（`JN_D06_DWH_LOAN`） |
| `MST_PRODUCT` | 融資商品マスタ | テーブル | `PRC_RPT_DELINQ_DAILY_LIST` | ジョブからは作らない（初期値は `00_param.sql`。棚卸しの 6.・9.） |
| `MRT_COLLECTION_LIST` | 督促対象 | テーブル | `PRC_RPT_COLLECTION_NOTICE` | `PRC_MRT_COLLECTION_LIST`（`JN_D09_MRT_DAILY` の `D09_030`） |

### 1.2 書き出すもの

| # | 名前 | 論理名 | 種類 | 操作（登録 / 更新 / 削除 / ファイル出力 / 戻り値） | サブプログラム | 項目数 | 受け取る側 |
|---:|---|---|---|---|---|---:|---|
| 1 | `RPT_DELINQ_DAILY_LIST` | 延滞先日報 | テーブル | 削除（当日分）・登録 | `PRC_RPT_DELINQ_DAILY_LIST` | 17 | `PKG_FILE_EXPORT.write_delinq_daily`（`D10_030`。`delinq_daily_list_<処理日>.csv` と `延滞先一覧_<処理日>.csv` を作る。`pkg_file_export.sql:124-126,319-324`）、帳票ロール（`ddl/08_grant.sql:30`） |
| 2 | `RPT_COLLECTION_NOTICE` | 督促リスト | テーブル | 削除（当日分）・登録 | `PRC_RPT_COLLECTION_NOTICE` | 17 | `PKG_FILE_EXPORT.write_collection`（`D10_030`。`collection_notice_<処理日>.csv` を作る。`pkg_file_export.sql:149-151,326-327`）、帳票ロール（`ddl/08_grant.sql:31`） |
| 3 | `PKG_CTL_COMMON` への引数（`START_RUN`・`LOG_ERROR`・`END_RUN`・`FAIL_RUN`） | 実行管理共通（への引数） | 引数 | 引数で渡す（`PKG_CTL_COMMON` が `CTL_JOB_RUN`（実行管理）、`CTL_ERROR_LOG`（エラーログ）、`/cdwh/log/cdwh_<処理日>.log` に書く） | `PRC_RPT_DELINQ_DAILY_LIST` | 12 | `PKG_CTL_COMMON`（書いた先を読むのは `day_end.sh`、運用ロール。棚卸しの 6.） |
| 4 | 同上 | 同上 | 引数 | 同上 | `PRC_RPT_COLLECTION_NOTICE` | 12 | 同上 |

- 2 本とも、ファイルを直接は書かず、`DBMS_OUTPUT` も呼ばない。戻り値・OUT 引数は無い。エラーは例外として呼び出し元へ上げ直す（`30-detail-design.md` の 3.1・3.2）。
- `CTL_JOB_RUN`・`CTL_ERROR_LOG`・ログファイルの項目の中身は `PKG_CTL_COMMON` が決める。ここでは、この 2 本が渡す値だけを 2.3・2.4 に書く。

## 2. 書き出すものごとの移送と編集

### 2.1 RPT_DELINQ_DAILY_LIST（削除・登録、PRC_RPT_DELINQ_DAILY_LIST、`prc_rpt_delinq_daily_list.sql:43-44,56-90`）

- **対象の行**: 削除は `BASE_DATE = 処理日` の行すべて（`:43-44`）。登録は、`DWH_DELINQUENCY_DAILY` の `BASE_DATE = 処理日` の行 1 件につき 1 行（`:78`、`:90`）。外部結合だけで、行を外す条件は無い。
- **並び順**: 指定なし。書き出す側が `BRANCH_CD, DELINQ_DAYS DESC, LOAN_NO` の順で読む（`pkg_file_export.sql:126`）。
- **レイアウト**: テーブルなので該当なし。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_DATE` | 基準日 | `DATE` NOT NULL | `DWH_DELINQUENCY_DAILY.BASE_DATE`（基準日） | 移送 | そのまま（抜き出す条件により処理日と同じ値） | — | `:61`、`ddl/06_rpt.sql:9` |
| 2 | `BRANCH_CD` | 取扱店番 | `VARCHAR2(4)` NOT NULL | `DWH_DELINQUENCY_DAILY.BRANCH_CD`（取扱店番） | 移送 | そのまま | — | `:62`、`ddl/06_rpt.sql:10` |
| 3 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` NOT NULL | `DWH_DELINQUENCY_DAILY.LOAN_NO`（貸出番号） | 移送 | そのまま | — | `:63`、`ddl/06_rpt.sql:11` |
| 4 | `CUST_NO` | 顧客番号 | `VARCHAR2(10)` NOT NULL | `DWH_DELINQUENCY_DAILY.CUST_NO`（顧客番号） | 移送 | そのまま | — | `:64`、`ddl/06_rpt.sql:12` |
| 5 | `CUST_NAME_KANJI` | 氏名・名称 | `VARCHAR2(120)` | `DWH_CUSTOMER.CUST_NAME_KANJI`（氏名・名称（漢字）） | 移送 | そのまま | 顧客番号が同じで現在フラグ `'1'` の行があるとき。無ければ NULL | `:65`、`:79-81`、`ddl/06_rpt.sql:13` |
| 6 | `TEL_NO` | 電話番号 | `VARCHAR2(15)` | `DWH_CUSTOMER_CONTACT.TEL_NO`（電話番号） | 移送 | そのまま | 顧客番号が同じで住所連番 1 の行があるとき。無ければ NULL | `:66`、`:82-84`、`ddl/06_rpt.sql:14` |
| 7 | `ADDRESS` | 住所 | `VARCHAR2(400)` | `DWH_CUSTOMER_CONTACT.ADDRESS1`（住所1）、`DWH_CUSTOMER_CONTACT.ADDRESS2`（住所2） | 編集 | 1. 住所1 の後ろに半角空白 1 つをつなぐ。2. その後ろに住所2 をつなぐ。NULL は空の文字として扱われるので、連絡先の行が無いときや両方 NULL のときは半角空白 1 つになる。最大 401 文字になり得る（入れ先は 400 文字。`30-detail-design.md` の 5. の #1・#3） | 住所連番 1 の行の有無で上のとおり | `:67`、`:82-84`、`ddl/04_dwh.sql:60-61`、`ddl/06_rpt.sql:15` |
| 8 | `PRODUCT_NAME` | 商品名 | `VARCHAR2(80)` | `MST_PRODUCT.PRODUCT_NAME`（商品名） | 移送 | そのまま（`DWH_DELINQUENCY_DAILY.PRODUCT_CD`（融資商品コード）で引く） | 商品コードの行があるとき。無ければ NULL | `:68`、`:88-89`、`ddl/01_mst.sql:31`、`ddl/06_rpt.sql:16` |
| 9 | `DELINQ_DAYS` | 延滞日数 | `NUMBER(5)` NOT NULL | `DWH_DELINQUENCY_DAILY.DELINQ_DAYS`（延滞日数） | 移送 | そのまま | — | `:69`、`ddl/06_rpt.sql:17` |
| 10 | `DELINQ_CLASS` | 延滞区分 | `VARCHAR2(1)` NOT NULL | `DWH_DELINQUENCY_DAILY.DELINQ_CLASS`（延滞区分） | 移送 | そのまま | — | `:70`、`ddl/06_rpt.sql:18` |
| 11 | `UNPAID_PRINCIPAL` | 未収元金（円） | `NUMBER(15)` NOT NULL | `DWH_DELINQUENCY_DAILY.UNPAID_PRINCIPAL`（未収元金（円）） | 移送 | そのまま | — | `:71`、`ddl/06_rpt.sql:19` |
| 12 | `UNPAID_INTEREST` | 未収利息（円） | `NUMBER(15)` NOT NULL | `DWH_DELINQUENCY_DAILY.UNPAID_INTEREST`（未収利息（円）） | 移送 | そのまま | — | `:72`、`ddl/06_rpt.sql:20` |
| 13 | `PRINCIPAL_BAL` | 元金残高（円） | `NUMBER(15)` NOT NULL | `DWH_LOAN_BALANCE_DAILY.PRINCIPAL_BAL`（元金残高（円））、固定値 `0` | 編集 | `NVL(元金残高, 0)`。貸出残高日次に処理日・同じ貸出番号の行が無ければ 0 を入れる（`30-detail-design.md` の 5. の #5） | 行がある: 元金残高。無い: 0 | `:73`、`:85-87`、`ddl/04_dwh.sql:160`、`ddl/06_rpt.sql:21` |
| 14 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | 処理日（`GET_PROC_DATE` の戻り値、`v_proc_date`） | 移送 | そのまま | — | `:33`、`:74`、`ddl/06_rpt.sql:22` |
| 15 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | 処理日（`v_proc_date`） | 移送 | そのまま。登録だけで更新は無いので、登録処理日と同じ値 | — | `:33`、`:75`、`ddl/06_rpt.sql:23` |
| 16 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `START_RUN` の戻り値（`v_run_id`） | 移送 | そのまま。`START_RUN` が失敗すると NULL で、`NOT NULL` の制約でエラーになる（`30-detail-design.md` の 5. の #2） | — | `:32`、`:76`、`ddl/06_rpt.sql:24` |
| 17 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | そのまま（`TIMESTAMP` の列に入れる） | — | `:77`、`ddl/06_rpt.sql:25` |

- 照合: `INSERT` の列の並び（`:57-60`）と値の並び（`:61-77`）を 1 つずつ対にして、17 組とも合っている。DDL の列（`ddl/06_rpt.sql:9-25`）も 17 で、漏れは無い。
- 処理日・実行ID は、このまとまりの入口（関数の戻り値）から数えて「移送」とした。全体では、処理日は `CTL_PROC_DATE` を、実行ID はシーケンスをさかのぼって区分を決める（`rules-design.md` の「移送と編集の書き方」）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1. 起点 | 減る: 延滞状況日次から処理日の行だけを取る | `d.BASE_DATE = v_proc_date` | `:90` |
| 2. 顧客（履歴）を外部結合 | 減らない。現在フラグ `'1'` の行が顧客に 2 行以上あれば増える（そのときは主キーの重複でエラー。`30-detail-design.md` の 5. の #7） | `cu.CUST_NO = d.CUST_NO AND cu.CURRENT_FLG = '1'` | `:79-81` |
| 3. 顧客連絡先を外部結合 | 減らない・増えない（主キーが顧客番号と住所連番。`ddl/04_dwh.sql:70`） | `ct.CUST_NO = d.CUST_NO AND ct.ADDR_SEQ = 1` | `:82-84` |
| 4. 貸出残高日次を外部結合 | 減らない・増えない（主キーが基準日と貸出番号。`ddl/04_dwh.sql:168`） | `bl.BASE_DATE = v_proc_date AND bl.LOAN_NO = d.LOAN_NO` | `:85-87` |
| 5. 融資商品マスタを外部結合 | 減らない・増えない（主キーが融資商品コード。`ddl/01_mst.sql:39`） | `pr.PRODUCT_CD = d.PRODUCT_CD` | `:88-89` |
| 6. 削除 | 当日分の既存行を全部消す（登録の前） | `BASE_DATE = v_proc_date` | `:43-44` |

### 2.2 RPT_COLLECTION_NOTICE（削除・登録、PRC_RPT_COLLECTION_NOTICE、`prc_rpt_collection_notice.sql:43-44,50-80`）

- **対象の行**: 削除は `BASE_DATE = 処理日` の行すべて（`:43-44`）。登録は、`MRT_COLLECTION_LIST` の `BASE_DATE = 処理日` の行のうち、顧客の現在の行の死亡・解散フラグが `'1'` でないもの 1 件につき 1 行（`:72`、`:79-80`）。
- **並び順**: 指定なし。書き出す側が `BRANCH_CD, COLLECTION_STAGE DESC, LOAN_NO` の順で読む（`pkg_file_export.sql:151`）。
- **レイアウト**: テーブルなので該当なし。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `BASE_DATE` | 基準日 | `DATE` NOT NULL | `MRT_COLLECTION_LIST.BASE_DATE`（基準日） | 移送 | そのまま（抜き出す条件により処理日と同じ値） | — | `:55`、`ddl/06_rpt.sql:48` |
| 2 | `BRANCH_CD` | 取扱店番 | `VARCHAR2(4)` NOT NULL | `MRT_COLLECTION_LIST.BRANCH_CD`（取扱店番） | 移送 | そのまま | — | `:56`、`ddl/06_rpt.sql:49` |
| 3 | `LOAN_NO` | 貸出番号 | `VARCHAR2(14)` NOT NULL | `MRT_COLLECTION_LIST.LOAN_NO`（貸出番号） | 移送 | そのまま | — | `:57`、`ddl/06_rpt.sql:50` |
| 4 | `CUST_NAME_KANJI` | 氏名・名称（漢字） | `VARCHAR2(120)` | `DWH_CUSTOMER.CUST_NAME_KANJI`（氏名・名称（漢字）） | 移送 | そのまま | 顧客番号が同じで現在フラグ `'1'` の行があるとき。無ければ NULL | `:58`、`:73-75`、`ddl/06_rpt.sql:51` |
| 5 | `CUST_NAME_KANA` | 氏名・名称（カナ） | `VARCHAR2(120)` | `DWH_CUSTOMER.CUST_NAME_KANA`（氏名・名称（カナ）） | 移送 | そのまま | 同上 | `:59`、`:73-75`、`ddl/06_rpt.sql:52` |
| 6 | `TEL_NO` | 電話番号 | `VARCHAR2(15)` | `DWH_CUSTOMER_CONTACT.TEL_NO`（電話番号） | 移送 | そのまま | 顧客番号が同じで住所連番 1 の行があるとき。無ければ NULL | `:60`、`:76-78`、`ddl/06_rpt.sql:53` |
| 7 | `MOBILE_NO` | 携帯電話番号 | `VARCHAR2(15)` | `DWH_CUSTOMER_CONTACT.MOBILE_NO`（携帯電話番号） | 移送 | そのまま | 同上 | `:61`、`:76-78`、`ddl/06_rpt.sql:54` |
| 8 | `ADDRESS` | 住所 | `VARCHAR2(400)` | `DWH_CUSTOMER_CONTACT.ADDRESS1`（住所1）、`DWH_CUSTOMER_CONTACT.ADDRESS2`（住所2） | 編集 | 2.1 の #7 と同じ式（住所1、半角空白 1 つ、住所2 の順につなぐ）。行が無いときや両方 NULL のときは半角空白 1 つ。最大 401 文字になり得る | 住所連番 1 の行の有無 | `:62`、`:76-78`、`ddl/04_dwh.sql:60-61`、`ddl/06_rpt.sql:55` |
| 9 | `OLDEST_DUE_DATE` | 最も古い未収の約定日 | `DATE` NOT NULL | `MRT_COLLECTION_LIST.OLDEST_DUE_DATE`（最も古い未収の約定日） | 移送 | そのまま | — | `:63`、`ddl/06_rpt.sql:56` |
| 10 | `UNPAID_AMT` | 未収額（円） | `NUMBER(15)` NOT NULL | `MRT_COLLECTION_LIST.UNPAID_AMT`（未収額（円）） | 移送 | そのまま | — | `:64`、`ddl/06_rpt.sql:57` |
| 11 | `COLLECTION_STAGE` | 督促段階 | `VARCHAR2(1)` NOT NULL | `MRT_COLLECTION_LIST.COLLECTION_STAGE`（督促段階（1:電話 2:文書 3:訪問 4:本部移管）） | 移送 | そのまま | — | `:65`、`ddl/06_rpt.sql:58` |
| 12 | `PAY_ACC_NO` | 引落口座番号 | `VARCHAR2(10)` | `MRT_COLLECTION_LIST.PAY_ACC_NO`（引落口座番号） | 移送 | そのまま（NULL ならそのまま NULL） | — | `:66`、`ddl/06_rpt.sql:59` |
| 13 | `DEPOSIT_BAL` | 引落口座残高（円） | `NUMBER(15)` | `MRT_COLLECTION_LIST.DEPOSIT_BAL`（引落口座残高（円）） | 移送 | そのまま（NULL ならそのまま NULL。`NVL` は無い） | — | `:67`、`ddl/06_rpt.sql:60` |
| 14 | `INS_PROC_DATE` | 登録処理日 | `DATE` NOT NULL | 処理日（`v_proc_date`） | 移送 | そのまま | — | `:33`、`:68`、`ddl/06_rpt.sql:61` |
| 15 | `UPD_PROC_DATE` | 更新処理日 | `DATE` NOT NULL | 処理日（`v_proc_date`） | 移送 | そのまま。登録処理日と同じ値 | — | `:33`、`:69`、`ddl/06_rpt.sql:62` |
| 16 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` NOT NULL | `START_RUN` の戻り値（`v_run_id`） | 移送 | そのまま。NULL ならエラー（2.1 の #16 と同じ） | — | `:32`、`:70`、`ddl/06_rpt.sql:63` |
| 17 | `UPD_TS` | 更新日時 | `TIMESTAMP` NOT NULL | `SYSTIMESTAMP` | システム値 | そのまま | — | `:71`、`ddl/06_rpt.sql:64` |

- 照合: `INSERT` の列の並び（`:51-54`）と値の並び（`:55-71`）を 1 つずつ対にして、17 組とも合っている。DDL の列（`ddl/06_rpt.sql:48-64`）も 17 で、漏れは無い。
- `MRT_COLLECTION_LIST.CUST_NO`（顧客番号）は結合にだけ使い、書き出さない（表に顧客番号の列が無い）。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 1. 起点 | 減る: 督促対象から処理日の行だけを取る | `ml.BASE_DATE = v_proc_date` | `:79` |
| 2. 顧客（履歴）を外部結合 | 減らない。現在フラグ `'1'` の行が顧客に 2 行以上あれば増える（主キーの重複でエラー） | `cu.CUST_NO = ml.CUST_NO AND cu.CURRENT_FLG = '1'` | `:73-75` |
| 3. 顧客連絡先を外部結合 | 減らない・増えない | `ct.CUST_NO = ml.CUST_NO AND ct.ADDR_SEQ = 1` | `:76-78` |
| 4. 死亡・解散を外す | 減る: 現在の行の死亡・解散フラグが `'1'` の行を外す。現在の行が無い、フラグが NULL の行は残る | `NVL(cu.DECEASED_FLG, '0') <> '1'` | `:80` |
| 5. 削除 | 当日分の既存行を全部消す（登録の前） | `BASE_DATE = v_proc_date` | `:43-44` |

### 2.3 PKG_CTL_COMMON への引数（引数で渡す、PRC_RPT_DELINQ_DAILY_LIST、`prc_rpt_delinq_daily_list.sql:32,46-49,96,100`）

- **対象の行**: `START_RUN` は流すたびに 1 回。`LOG_ERROR` は当日分の既存行を 1 件以上消したときだけ 1 回。`END_RUN` は正常のとき 1 回。`FAIL_RUN` は例外のとき 1 回。
- **並び順**: 呼ぶ順は `START_RUN` →（`LOG_ERROR`）→ `END_RUN`、または `START_RUN` →（`LOG_ERROR`）→ `FAIL_RUN`。
- **レイアウト**: 引数なので該当なし。入る先（`CTL_JOB_RUN`、`CTL_ERROR_LOG`、`/cdwh/log/cdwh_<処理日>.log` への追記）の形は `PKG_CTL_COMMON` が決める（`pkg_ctl_common.sql:126-132,153-158,176-188,219-243`）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `START_RUN.p_program_id` | プログラムID【推測】 | `VARCHAR2` | 定数 `c_program_id`（`'PRC_RPT_DELINQ_DAILY_LIST'`） | 固定値 | そのまま | 毎回 | `:22`、`:32` |
| 2 | `START_RUN.p_job_id` | ジョブID | `VARCHAR2` | 引数 `p_job_id` | 移送 | そのまま | 毎回 | `:19`、`:32` |
| 3 | `LOG_ERROR.p_run_id` | 実行ID【推測】 | `NUMBER` | `START_RUN` の戻り値（`v_run_id`） | 移送 | そのまま | 削除件数が 1 以上 | `:32`、`:47` |
| 4 | `LOG_ERROR.p_severity` | 重要度【推測】 | `VARCHAR2` | `'I'` | 固定値 | そのまま | 同上 | `:47` |
| 5 | `LOG_ERROR.p_err_code` | エラーコード【推測】 | `VARCHAR2` | `NULL` | 固定値 | NULL を渡す | 同上 | `:47` |
| 6 | `LOG_ERROR.p_err_msg` | エラーメッセージ【推測】 | `VARCHAR2` | 固定の文と削除件数（`v_del_cnt`、`DELETE` の `SQL%ROWCOUNT`） | 編集 | 1. `'当日分の既存行を削除して作り直します（'` に、2. 削除件数を文字にしてつなぎ（暗黙の変換）、3. `' 件）'` をつなぐ | 同上 | `:45`、`:48` |
| 7 | `LOG_ERROR.p_key_info` | 対象キー【推測】 | `VARCHAR2` | `NULL` | 固定値 | NULL を渡す | 同上 | `:48` |
| 8 | `END_RUN.p_run_id` | 実行ID【推測】 | `NUMBER` | `START_RUN` の戻り値（`v_run_id`） | 移送 | そのまま | 正常のとき | `:96` |
| 9 | `END_RUN.p_in_cnt` | 入力件数 | `NUMBER` | `DWH_DELINQUENCY_DAILY` の処理日の行の数（`v_in_cnt`） | 編集 | `COUNT(*)` で数える | 正常のとき | `:36-39`、`:96` |
| 10 | `END_RUN.p_out_cnt` | 出力件数【推測】 | `NUMBER` | 登録した行の数（`v_out_cnt`、`INSERT` の `SQL%ROWCOUNT`） | 編集 | 登録した行を数える | 正常のとき | `:91`、`:96` |
| 11 | `FAIL_RUN.p_run_id` | 実行ID【推測】 | `NUMBER` | `START_RUN` の戻り値（`v_run_id`） | 移送 | そのまま（`START_RUN` 自体は例外を出さないので、いつも `START_RUN` の後の値。`START_RUN` が失敗していれば NULL） | 例外のとき | `:100` |
| 12 | `FAIL_RUN.p_message` | メッセージ【推測】 | `VARCHAR2` | `SQLERRM` | システム値 | そのまま（起きたエラーの番号と文） | 例外のとき | `:100` |

- 入力件数は延滞状況日次の処理日の行の数、出力件数は登録した行の数で、行を外す条件が無いので、正常に終わったときは等しい【事実】（`:36-39`、`:78-90`）。
- 引数の論理名は、`PKG_CTL_COMMON` の引数の名前と、ログファイルの行の並びのコメント（「日時 TAB プログラムID TAB 重要度 TAB コード TAB メッセージ TAB 対象キー」。`pkg_ctl_common.sql:232`）から付けた【推測】。

### 2.4 PKG_CTL_COMMON への引数（引数で渡す、PRC_RPT_COLLECTION_NOTICE、`prc_rpt_collection_notice.sql:32,86-89,94,98`）

- **対象の行**: `START_RUN` は流すたびに 1 回。`LOG_ERROR` は除外件数が 1 以上のときだけ 1 回。`END_RUN` は正常のとき 1 回。`FAIL_RUN` は例外のとき 1 回。
- **並び順**: `START_RUN` →（`LOG_ERROR`）→ `END_RUN`、または `START_RUN` →（`LOG_ERROR`）→ `FAIL_RUN`。
- **レイアウト**: 2.3 と同じ。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `START_RUN.p_program_id` | プログラムID【推測】 | `VARCHAR2` | 定数 `c_program_id`（`'PRC_RPT_COLLECTION_NOTICE'`） | 固定値 | そのまま | 毎回 | `:22`、`:32` |
| 2 | `START_RUN.p_job_id` | ジョブID | `VARCHAR2` | 引数 `p_job_id` | 移送 | そのまま | 毎回 | `:19`、`:32` |
| 3 | `LOG_ERROR.p_run_id` | 実行ID【推測】 | `NUMBER` | `START_RUN` の戻り値（`v_run_id`） | 移送 | そのまま | 除外件数が 1 以上 | `:32`、`:87` |
| 4 | `LOG_ERROR.p_severity` | 重要度【推測】 | `VARCHAR2` | `'I'` | 固定値 | そのまま | 同上 | `:87` |
| 5 | `LOG_ERROR.p_err_code` | エラーコード【推測】 | `VARCHAR2` | `NULL` | 固定値 | NULL を渡す | 同上 | `:87` |
| 6 | `LOG_ERROR.p_err_msg` | エラーメッセージ【推測】 | `VARCHAR2` | 固定の文と除外件数（`v_excl_cnt`） | 編集 | 1. 除外件数 = 入力件数（`MRT_COLLECTION_LIST` の処理日の行の数）− 出力件数（登録した行の数）。2. `'死亡・解散の顧客を督促リストから除外しました（'` に、除外件数を文字にしてつなぎ（暗黙の変換）、3. `' 件）'` をつなぐ | 同上 | `:82`、`:88` |
| 7 | `LOG_ERROR.p_key_info` | 対象キー【推測】 | `VARCHAR2` | `NULL` | 固定値 | NULL を渡す（外した貸出の番号は渡さない） | 同上 | `:88` |
| 8 | `END_RUN.p_run_id` | 実行ID【推測】 | `NUMBER` | `START_RUN` の戻り値（`v_run_id`） | 移送 | そのまま | 正常のとき | `:94` |
| 9 | `END_RUN.p_in_cnt` | 入力件数 | `NUMBER` | `MRT_COLLECTION_LIST` の処理日の行の数（`v_in_cnt`） | 編集 | `COUNT(*)` で数える | 正常のとき | `:36-39`、`:94` |
| 10 | `END_RUN.p_out_cnt` | 出力件数【推測】 | `NUMBER` | 登録した行の数（`v_out_cnt`、`INSERT` の `SQL%ROWCOUNT`） | 編集 | 登録した行を数える | 正常のとき | `:81`、`:94` |
| 11 | `FAIL_RUN.p_run_id` | 実行ID【推測】 | `NUMBER` | `START_RUN` の戻り値（`v_run_id`） | 移送 | そのまま | 例外のとき | `:98` |
| 12 | `FAIL_RUN.p_message` | メッセージ【推測】 | `VARCHAR2` | `SQLERRM` | システム値 | そのまま | 例外のとき | `:98` |

## 3. 書き出しに使われない入力

| 入力 | 項目 | 使われ方 |
|---|---|---|
| `DWH_DELINQUENCY_DAILY` | `BASE_DATE`（基準日） | 抜き出す条件（`prc_rpt_delinq_daily_list.sql:39,90`）。値は 2.1 の #1 に移送する |
| 同 | `PRODUCT_CD`（融資商品コード） | 融資商品マスタとの結合にだけ使う（`:89`） |
| 同 | `CUST_NO`（顧客番号） | 2.1 の #4 に移送し、顧客（履歴）・顧客連絡先との結合にも使う（`:80`、`:83`） |
| 同 | ほかの列（`OLDEST_DUE_DATE`、`DELINQ_MONTHS`、`DELINQ_3M_FLG`、監査列） | 使わない |
| `DWH_CUSTOMER` | `CUST_NO`（顧客番号）、`CURRENT_FLG`（現在フラグ（1:現在）） | 結合の条件にだけ使う（日報 `:80-81`、督促 `:74-75`） |
| 同 | `DECEASED_FLG`（死亡・解散フラグ） | 督促リストの行を外す条件にだけ使う（督促 `:80`）。延滞先日報では使わない |
| `DWH_CUSTOMER_CONTACT` | `CUST_NO`（顧客番号）、`ADDR_SEQ`（住所連番（1:主たる住所）） | 結合の条件にだけ使う（日報 `:83-84`、督促 `:77-78`） |
| 同 | `MOBILE_NO`（携帯電話番号） | 督促リストにだけ移送する。延滞先日報では使わない |
| `DWH_LOAN_BALANCE_DAILY` | `BASE_DATE`（基準日）、`LOAN_NO`（貸出番号） | 結合の条件にだけ使う（`prc_rpt_delinq_daily_list.sql:86-87`） |
| `MST_PRODUCT` | `PRODUCT_CD`（融資商品コード） | 結合の条件にだけ使う（`:89`） |
| `MRT_COLLECTION_LIST` | `BASE_DATE`（基準日） | 抜き出す条件（`prc_rpt_collection_notice.sql:39,79`）。値は 2.2 の #1 に移送する |
| 同 | `CUST_NO`（顧客番号） | 結合の条件にだけ使う（`:74`、`:77`） |
| 同 | `DELINQ_DAYS`（延滞日数） | 使わない |

## 4. サンプルデータで確かめたこと

無し（テーブルのデータも入出力ファイルの実物も渡されていない。棚卸しの「サンプルデータ」）。

### 4.1 検算

無し。

### 4.2 データで分かったこと

無し。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書） |
