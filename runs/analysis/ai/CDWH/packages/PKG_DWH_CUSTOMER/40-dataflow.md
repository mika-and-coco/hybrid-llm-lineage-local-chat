# PKG_DWH_CUSTOMER データフロー

> 対象: まとまり 4「顧客の統合」。`PKG_DWH_CUSTOMER`（`plsql/pkg_dwh_customer.sql`）、`PRC_DWH_CUSTOMER_CONTACT`（`plsql/prc_dwh_customer_contact.sql`）、`PRC_DWH_CREDIT_GROUP`（`plsql/prc_dwh_credit_group.sql`）。根拠は「ファイル名:行番号」。
> 表記: 【事実】/【推測】/【不明】/【データ】。区分は 移送 / 編集 / 固定値 / システム値 / 既定値 / 変更なし / 値なし。
> 関連: 手順は `30-detail-design.md`、サブシステム全体のつながりは `overall/30-dataflow.md`。

## 1. このパッケージのデータの流れ

```mermaid
flowchart LR
  JOB([p_job_id<br/>ジョブID])
  PD[(CTL_PROC_DATE<br/>処理日付管理)]
  SC[(STG_CIF_CUSTOMER<br/>顧客基本（受信）)]
  SA[(STG_CIF_ADDRESS<br/>顧客住所・連絡先（受信）)]
  SG[(STG_CIF_GROUP<br/>与信グループ（受信）)]
  MC[(MST_CODE<br/>汎用コードマスタ)]
  RUN[PKG_DWH_CUSTOMER.RUN<br/>入口]
  CON[PRC_DWH_CUSTOMER_CONTACT<br/>顧客連絡先統合]
  CGR[PRC_DWH_CREDIT_GROUP<br/>与信グループ統合]
  CTL[PKG_CTL_COMMON<br/>実行管理共通]
  DC[(DWH_CUSTOMER<br/>顧客（履歴）)]
  DCC[(DWH_CUSTOMER_CONTACT<br/>顧客連絡先)]
  DCG[(DWH_CREDIT_GROUP<br/>与信グループ（履歴）)]
  JR[(CTL_JOB_RUN<br/>実行管理)]
  EL[(CTL_ERROR_LOG<br/>エラーログ)]
  LF[/cdwh_処理日.log/]
  JOB --> RUN & CON & CGR
  PD --> CTL
  SC --> RUN
  DC -->|今の版| RUN
  SA --> CON
  MC --> CON
  SG --> CGR
  RUN --> DC
  CON --> DCC
  CGR --> DCG
  RUN & CON & CGR -->|開始・終了・ログ| CTL
  CTL --> JR & EL & LF
```

### 1.1 受け取るもの

| 名前 | 論理名 | 種類（テーブル / ファイル / 引数 / 定数 / システムの値） | 使うサブプログラム | 用意する側 |
|---|---|---|---|---|
| `p_job_id` | ジョブID【推測】 | 引数 | 3 本とも | JP1 の `env="JOB_ID=D05_0x0"` → `run_plsql.sh`（`jobnet/CDWH_DAILY.txt:252,265,278`、`shell/run_plsql.sh:33,49`） |
| `CTL_PROC_DATE.PROC_DATE` | 処理日付管理.処理日 | テーブル（`PKG_CTL_COMMON.GET_PROC_DATE` の戻り値として） | 3 本とも | `PRC_SET_PROC_DATE`（処理日付更新。ジョブ `D01_010`） |
| `START_RUN` の戻り値 | 実行ID【推測】 | システムの値（`SEQ_CTL_RUN_ID` の値。`plsql/pkg_ctl_common.sql:125,135`） | 3 本とも | `PKG_CTL_COMMON.START_RUN`（実行開始） |
| `STG_CIF_CUSTOMER` | 顧客基本（受信） | テーブル | `RUN` | `load_cif.sh`（顧客ファイル取込。ジョブ `D02_020`）が SQL*Loader で取り込む（制御ファイルは渡されていない） |
| `DWH_CUSTOMER` | 顧客（履歴） | テーブル（今の版を読む。自分が書く表） | `RUN` | `RUN` 自身（前の処理日まで） |
| `STG_CIF_ADDRESS` | 顧客住所・連絡先（受信） | テーブル | `PRC_DWH_CUSTOMER_CONTACT` | `load_cif.sh` |
| `MST_CODE` | 汎用コードマスタ | テーブル（`CODE_TYPE='PREF'`） | `PRC_DWH_CUSTOMER_CONTACT` | 主管部署が画面で保守（引き継ぎ資料による。`docs/README.md:35`）。入力の中に書く処理は無い |
| `STG_CIF_GROUP` | 与信グループ（受信） | テーブル | `PRC_DWH_CREDIT_GROUP` | `load_cif.sh` |
| `c_max_date` | 無期限の日【推測】 | 定数（`DATE '9999-12-31'`。`plsql/pkg_dwh_customer.sql:29`） | `RUN` | — |
| `c_program_id` | プログラムID【推測】 | 定数（3 本それぞれ。`plsql/pkg_dwh_customer.sql:28`、`plsql/prc_dwh_customer_contact.sql:22`、`plsql/prc_dwh_credit_group.sql:20`） | 3 本とも | — |
| `SYSTIMESTAMP` | — | システムの値 | 3 本とも | — |

### 1.2 書き出すもの

| # | 名前 | 論理名 | 種類 | 操作（登録 / 更新 / 削除 / ファイル出力 / 戻り値） | サブプログラム | 項目数 | 受け取る側 |
|---:|---|---|---|---|---|---:|---|
| 1 | `DWH_CUSTOMER` | 顧客（履歴） | テーブル | 登録・更新・削除 | `RUN` | 20 | 貸出月末残高確定（`PRC_LOAN_MONTH_END`）、分析用顧客の作成（マスク）（`PRC_MRT_ANALYTICS_MASK`）、延滞先日報作成（`PRC_RPT_DELINQ_DAILY_LIST`）、督促リスト作成（`PRC_RPT_COLLECTION_NOTICE`）、照会用顧客（氏名をマスク）（`V_CUSTOMER_MASKED`）。次の日の `RUN` 自身（棚卸しの 6.） |
| 2 | `DWH_CUSTOMER_CONTACT` | 顧客連絡先 | テーブル | 登録・更新・削除 | `PRC_DWH_CUSTOMER_CONTACT` | 14 | `PRC_MRT_ANALYTICS_MASK`、`PRC_RPT_DELINQ_DAILY_LIST`、`PRC_RPT_COLLECTION_NOTICE`、`V_CUSTOMER_MASKED`、`PUBLIC`（`ddl/08_grant.sql:16`） |
| 3 | `DWH_CREDIT_GROUP` | 与信グループ（履歴） | テーブル | 登録・更新 | `PRC_DWH_CREDIT_GROUP` | 10 | 大口与信集計（`PRC_MRT_LARGE_EXPOSURE`）、大口信用供与等作成（当局向け）（`PRC_RPT_LARGE_EXPOSURE`） |
| 4 | `PKG_CTL_COMMON` の `START_RUN`・`END_RUN`・`FAIL_RUN`・`LOG_ERROR` に渡す値（その先は `CTL_JOB_RUN`（実行管理）、`CTL_ERROR_LOG`（エラーログ）、`/cdwh/log/cdwh_<処理日>.log`） | — | 引数（運用向けの出力） | 呼び出しの引数 | 3 本とも | 12（`START_RUN` 2、`END_RUN` 3、`FAIL_RUN` 2、`LOG_ERROR` 5） | `day_end.sh`（`CTL_JOB_RUN` を読む）、運用担当（`ROLE_CDWH_OPS`。`ddl/08_grant.sql:39-40`） |

OUT 引数・戻り値で外へ返す値は無い。`DBMS_OUTPUT` に出す行は、この 3 本には無い（`PKG_CTL_COMMON` が自分の失敗のときに出す）。

## 2. 書き出すものごとの移送と編集

### 2.1 DWH_CUSTOMER（登録・更新・削除、PKG_DWH_CUSTOMER.RUN、`plsql/pkg_dwh_customer.sql:52-156`）

- **対象の行**: 1 顧客 1 版 1 行（主キー `CUST_NO, EFF_FROM`。`ddl/04_dwh.sql:29`）。1 回の実行で、行には次の順に手が入る。
  - 削除: `INS_PROC_DATE = 処理日` の行（この処理日に作った版。再実行のときだけ当たる）（`:52-53`）。
  - 更新（開き直す）: `EFF_TO = 処理日 − 1` かつ `UPD_PROC_DATE = 処理日` の行（この処理日に閉じた版。再実行のときだけ当たる）（`:54-59`）。
  - 更新（閉じる）: 受信の当日分と結合でき、11 列のどれかが違う顧客の今の版（`:63-104`）。
  - 登録: 受信の当日分 1 行につき 1 行。今の版（`CURRENT_FLG='1'`）が無い顧客だけ（`:109-156`）。
- **並び順**: 無し（`ORDER BY` は無い）。
- **レイアウト**: テーブルなので無し。

区分は、1 つの行が通る順（登録 → 後の処理日に閉じる → その処理日の再実行で開き直す）に書く。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `CUST_NO` | 顧客番号 | `VARCHAR2(10)` | `STG_CIF_CUSTOMER.CUST_NO`（顧客番号（10桁、先頭ゼロあり）） | 移送 → 変更なし（閉じる・開き直す） | そのまま入れる | 登録 | `:116,132` |
| 2 | `EFF_FROM` | 有効開始日 | `DATE` | `CTL_PROC_DATE.PROC_DATE`（処理日。`GET_PROC_DATE`） | 移送 → 変更なし | 処理日を入れる。取引開始日ではない | 登録 | `:44,133` |
| 3 | `EFF_TO` | 有効終了日（現在の行は 9999-12-31） | `DATE` | 定数 `c_max_date` → `CTL_PROC_DATE.PROC_DATE` → 定数 `c_max_date` | 固定値 → 編集（更新・閉じる） → 固定値（更新・開き直す） | 登録で 9999-12-31。閉じるときに処理日 − 1（暦の前日）。再実行の開き直しで 9999-12-31 に戻す | 閉じる: 11 列のどれかが違う。開き直す: `EFF_TO = 処理日 − 1` かつ `UPD_PROC_DATE = 処理日` | `:134`、`:101`、`:55,58-59` |
| 4 | `CURRENT_FLG` | 現在フラグ（1:現在） | `CHAR(1)` | 定数 | 固定値 → 固定値（更新・閉じる） → 固定値（更新・開き直す） | 登録で `'1'`。閉じるときに `'0'`。開き直しで `'1'` | 同上 | `:135`、`:102`、`:56` |
| 5 | `CUST_KBN` | 個人法人区分 | `VARCHAR2(1)` | `STG_CIF_CUSTOMER.CUST_KBN`（個人法人区分（1:法人 2:個人 3:個人事業主）） | 移送 → 変更なし | そのまま入れる。変化の判定に使われないので、区分だけが変わっても版は作られない（`30-detail-design.md` の 5 節の #1） | 登録 | `:117,136`、`:87-97` |
| 6 | `CUST_NAME_KANJI` | 氏名・名称（漢字） | `VARCHAR2(120)` | `STG_CIF_CUSTOMER.CUST_NAME_KANJI`（氏名・名称（漢字）） | 移送 → 変更なし | そのまま入れる | 登録 | `:118,137` |
| 7 | `CUST_NAME_KANA` | 氏名・名称（カナ） | `VARCHAR2(120)` | `STG_CIF_CUSTOMER.CUST_NAME_KANA`（氏名・名称（カナ）） | 移送 → 変更なし | そのまま入れる | 登録 | `:119,138` |
| 8 | `BIRTH_DATE` | 生年月日・設立日 | `DATE` | `STG_CIF_CUSTOMER.BIRTH_YMD`（生年月日・設立日（YYYYMMDD）） | 編集 → 変更なし | `TO_DATE(BIRTH_YMD, 'YYYYMMDD')` で日付にする。NULL は NULL。変換できない値はエラー | 登録 | `:120,139` |
| 9 | `GENDER_CD` | 性別コード | `VARCHAR2(1)` | `STG_CIF_CUSTOMER.GENDER_CD`（性別コード） | 移送 → 変更なし | そのまま入れる | 登録 | `:121,140` |
| 10 | `INDUSTRY_CD` | 業種コード | `VARCHAR2(4)` | `STG_CIF_CUSTOMER.INDUSTRY_CD`（業種コード） | 移送 → 変更なし | そのまま入れる | 登録 | `:122,141` |
| 11 | `MAIN_BRANCH_CD` | 主管店番 | `VARCHAR2(4)` | `STG_CIF_CUSTOMER.MAIN_BRANCH_CD`（主管店番） | 移送 → 変更なし | そのまま入れる | 登録 | `:123,142` |
| 12 | `CORP_NO` | 法人番号 | `VARCHAR2(13)` | `STG_CIF_CUSTOMER.CORP_NO`（法人番号） | 移送 → 変更なし | そのまま入れる | 登録 | `:124,143` |
| 13 | `EMPLOYEE_CNT` | 従業員数 | `NUMBER(7)` | `STG_CIF_CUSTOMER.EMPLOYEE_CNT`（従業員数） | 編集 → 変更なし | `TO_NUMBER(EMPLOYEE_CNT)`（書式なし）で数値にする。小数があれば列の定義で整数に丸まる【推測】 | 登録 | `:125,144`、`ddl/04_dwh.sql:21` |
| 14 | `ANNUAL_SALES` | 年商（円） | `NUMBER(15)` | `STG_CIF_CUSTOMER.ANNUAL_SALES`（年商（円）） | 編集 → 変更なし | `TO_NUMBER(ANNUAL_SALES)`（書式なし）で数値にする。小数があれば列の定義で整数に丸まる【推測】 | 登録 | `:126,145`、`ddl/04_dwh.sql:22` |
| 15 | `OPEN_DATE` | 取引開始日 | `DATE` | `STG_CIF_CUSTOMER.OPEN_YMD`（取引開始日（YYYYMMDD）） | 編集 → 変更なし | `TO_DATE(OPEN_YMD, 'YYYYMMDD')` | 登録 | `:127,146` |
| 16 | `DECEASED_FLG` | 死亡・解散フラグ | `VARCHAR2(1)` | `STG_CIF_CUSTOMER.DECEASED_FLG`（死亡・解散フラグ） | 移送 → 変更なし | そのまま入れる | 登録 | `:128,147` |
| 17 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE` | 移送 → 変更なし | 処理日を入れる。再実行のときの削除の目印になる | 登録 | `:148`、`:53` |
| 18 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE` | 移送 → 移送（更新・閉じる） → 変更なし（開き直す） | 登録で処理日。閉じるときにその日の処理日。開き直しでは戻さず、処理日のまま残る | 閉じる | `:149`、`:103`、`:54-57` |
| 19 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `START_RUN` の戻り値（`SEQ_CTL_RUN_ID`） | システム値 → 変更なし | 実行 ID を入れる。`START_RUN` が失敗すると NULL になり、`NOT NULL` のエラーになる | 登録 | `:43,150`、`ddl/04_dwh.sql:27` |
| 20 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値 → システム値（更新・閉じる） → システム値（更新・開き直す） | 文を実行した日時 | 登録・閉じる・開き直す | `:151`、`:104`、`:57` |

`DWH_CUSTOMER` の列は 20（`ddl/04_dwh.sql:9-28`）で、上の 20 行と一致する。`INSERT` の列の並び（`:110-113`）と値の並び（`:132-151`）は 20 対すべてで同じ列どうしが対応している。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 戻し（削除） | 減る（この処理日に作った版が消える。初回の実行では当たらない） | `INS_PROC_DATE = 処理日` | `:52-53` |
| 戻し（開き直す） | 行の数は変わらない（この処理日に閉じた版が今の版に戻る） | `EFF_TO = 処理日 − 1`、`UPD_PROC_DATE = 処理日` | `:54-59` |
| 受信の当日分 | 減る | `STG_CIF_CUSTOMER.PROC_DATE = 処理日` | `:79,130` |
| 閉じる顧客を選ぶ | 減る（内部結合。今の版が無い顧客は落ちる。11 列が同じ顧客も落ちる） | `CUST_NO`、`CURRENT_FLG='1'`、11 列のどれかが違う | `:84-97` |
| 閉じる版の更新 | 1 選んだ行 1 版 | `CUST_NO, EFF_FROM` | `:99` |
| 新しい版の登録 | 減る（今の版がある顧客は落ちる） | `NOT EXISTS`（`CUST_NO`、`CURRENT_FLG='1'`） | `:153-156` |
| 受信に無い顧客 | 触らない | — | `:84-86`、見出し `:12` |

### 2.2 DWH_CUSTOMER_CONTACT（登録・更新・削除、PRC_DWH_CUSTOMER_CONTACT、`plsql/prc_dwh_customer_contact.sql:44-93`）

- **対象の行**: 受信の当日分 1 行につき 1 行（主キー `CUST_NO, ADDR_SEQ`。`ddl/04_dwh.sql:70`）。当たれば更新、無ければ登録（`:63-83`）。その後、受信の当日分に無い行を消す（`:88-93`）。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `CUST_NO` | 顧客番号 | `VARCHAR2(10)` | `STG_CIF_ADDRESS.CUST_NO`（顧客番号） | 移送（登録）／変更なし（更新。キー） | そのまま入れる | 登録 | `:46,80` |
| 2 | `ADDR_SEQ` | 住所連番（1:主たる住所） | `NUMBER(2)` | `STG_CIF_ADDRESS.ADDR_SEQ`（住所連番（01:主たる住所）） | 編集（登録）／変更なし（更新。キー） | `TO_NUMBER(ADDR_SEQ)` で数値にする（`'01'` は 1） | 登録 | `:47,80` |
| 3 | `ZIP_CD` | 郵便番号 | `VARCHAR2(7)` | `STG_CIF_ADDRESS.ZIP_CD`（郵便番号） | 移送／移送（更新） | そのまま入れる | 登録・更新 | `:48,65,80` |
| 4 | `PREFECTURE_CD` | 都道府県コード | `VARCHAR2(2)` | `MST_CODE.CODE_VALUE`（コード値）。探す鍵は `STG_CIF_ADDRESS.ADDRESS1`（住所1（都道府県・市区町村）） | 編集／編集（更新） | `MST_CODE` の `CODE_TYPE='PREF'` かつ `VALID_FLG='1'` で、`ADDRESS1 LIKE CODE_NAME || '%'` の行の `CODE_VALUE` の最小値。当たらなければ NULL。3 文字以上のコード値が当たるとエラー | 登録・更新 | `:49-53,66,80`、`ddl/01_mst.sql:142` |
| 5 | `ADDRESS1` | 住所1 | `VARCHAR2(200)` | `STG_CIF_ADDRESS.ADDRESS1` | 移送／移送（更新） | そのまま入れる | 登録・更新 | `:54,67,80` |
| 6 | `ADDRESS2` | 住所2 | `VARCHAR2(200)` | `STG_CIF_ADDRESS.ADDRESS2`（住所2（番地・建物）） | 移送／移送（更新） | そのまま入れる | 登録・更新 | `:55,68,80` |
| 7 | `TEL_NO` | 電話番号 | `VARCHAR2(15)` | `STG_CIF_ADDRESS.TEL_NO`（電話番号） | 移送／移送（更新） | そのまま入れる | 登録・更新 | `:56,69,81` |
| 8 | `MOBILE_NO` | 携帯電話番号 | `VARCHAR2(15)` | `STG_CIF_ADDRESS.MOBILE_NO`（携帯電話番号） | 移送／移送（更新） | そのまま入れる | 登録・更新 | `:57,70,81` |
| 9 | `EMAIL` | メールアドレス | `VARCHAR2(256)` | `STG_CIF_ADDRESS.EMAIL`（メールアドレス） | 移送／移送（更新） | そのまま入れる | 登録・更新 | `:58,71,81` |
| 10 | `WORKPLACE_NAME` | 勤務先名 | `VARCHAR2(120)` | `STG_CIF_ADDRESS.WORKPLACE_NAME`（勤務先名） | 移送／移送（更新） | そのまま入れる | 登録・更新 | `:59,72,81` |
| 11 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE` | 移送／変更なし（更新） | 処理日を入れる | 登録 | `:30,82` |
| 12 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE` | 移送／移送（更新） | 処理日を入れる。値が変わらなくても、当たった行はすべて毎日更新される | 登録・更新 | `:73,82` |
| 13 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `START_RUN` の戻り値 | システム値／変更なし（更新） | 実行 ID を入れる | 登録 | `:29,82` |
| 14 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値／システム値（更新） | 文を実行した日時 | 登録・更新 | `:74,82` |

`MERGE` の 1 つの文の中で、行ごとに登録か更新のどちらか一方を通るので、区分は「登録／更新」の形で並べた。`DWH_CUSTOMER_CONTACT` の列は 14（`ddl/04_dwh.sql:56-69`）で、上の 14 行と一致する。`INSERT` の列の並び（`:76-78`）と値の並び（`:80-82`）は 14 対すべて対応している。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 受信の当日分 | 減る。0 件ならエラーで止める | `PROC_DATE = 処理日`、`v_in_cnt = 0` | `:34-40,61` |
| 都道府県コード | まとまる（当たる `MST_CODE` の行が複数でも `MIN` で 1 つ） | `CODE_TYPE='PREF'`、`VALID_FLG='1'`、`LIKE` | `:49-53` |
| 登録・更新 | 1 受信行 1 行 | `CUST_NO, ADDR_SEQ` | `:63` |
| 削除 | 減る（受信の当日分に無い行が消える） | `NOT EXISTS`（`PROC_DATE`、`CUST_NO`、`TO_NUMBER(ADDR_SEQ)`） | `:88-93` |

### 2.3 DWH_CREDIT_GROUP（登録・更新、PRC_DWH_CREDIT_GROUP、`plsql/prc_dwh_credit_group.sql:35-59`）

- **対象の行**: 受信の当日分 1 行につき 1 行（主キー `GROUP_CD, CUST_NO, EFF_FROM`。`ddl/04_dwh.sql:99`）。当たれば更新、無ければ登録。受信に無い行には触らない。
- **並び順**: 無し。
- **レイアウト**: テーブルなので無し。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `GROUP_CD` | グループコード | `VARCHAR2(8)` | `STG_CIF_GROUP.GROUP_CD`（グループコード） | 移送／変更なし（更新。キー） | そのまま入れる | 登録 | `:37,57` |
| 2 | `CUST_NO` | 顧客番号 | `VARCHAR2(10)` | `STG_CIF_GROUP.CUST_NO`（顧客番号） | 移送／変更なし（更新。キー） | そのまま入れる | 登録 | `:38,57` |
| 3 | `EFF_FROM` | 有効開始日 | `DATE` | `STG_CIF_GROUP.EFF_FROM_YMD`（有効開始日（YYYYMMDD）） | 編集／変更なし（更新。キー） | `TO_DATE(EFF_FROM_YMD, 'YYYYMMDD')` | 登録 | `:39,57` |
| 4 | `EFF_TO` | 有効終了日（無期限は 9999-12-31） | `DATE` | `STG_CIF_GROUP.EFF_TO_YMD`（有効終了日（YYYYMMDD、空欄は無期限）） | 編集／編集（更新） | `TO_DATE(EFF_TO_YMD, 'YYYYMMDD')`、NULL なら `NVL` で 9999-12-31 | 登録・更新 | `:40,48,57` |
| 5 | `GROUP_NAME` | グループ名 | `VARCHAR2(120)` | `STG_CIF_GROUP.GROUP_NAME`（グループ名） | 移送／移送（更新） | そのまま入れる | 登録・更新 | `:41,49,57` |
| 6 | `ROLE_KBN` | 親子区分 | `VARCHAR2(1)` | `STG_CIF_GROUP.ROLE_KBN`（親子区分（1:親 2:子 3:実質同一）） | 移送／移送（更新） | そのまま入れる | 登録・更新 | `:42,50,57` |
| 7 | `INS_PROC_DATE` | 登録処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE` | 移送／変更なし（更新） | 処理日を入れる | 登録 | `:27,58` |
| 8 | `UPD_PROC_DATE` | 更新処理日 | `DATE` | `CTL_PROC_DATE.PROC_DATE` | 移送／移送（更新） | 処理日を入れる。当たった行はすべて毎日更新される | 登録・更新 | `:51,58` |
| 9 | `INS_RUN_ID` | 登録実行ID | `NUMBER(12)` | `START_RUN` の戻り値 | システム値／変更なし（更新） | 実行 ID を入れる | 登録 | `:26,58` |
| 10 | `UPD_TS` | 更新日時 | `TIMESTAMP` | `SYSTIMESTAMP` | システム値／システム値（更新） | 文を実行した日時 | 登録・更新 | `:52,58` |

`DWH_CREDIT_GROUP` の列は 10（`ddl/04_dwh.sql:89-98`）で、上の 10 行と一致する。`INSERT` の列の並び（`:54-55`）と値の並び（`:57-58`）は 10 対すべて対応している。

#### 行の絞り込みと単位の変わり目

| 段 | 何が起きるか（行が減る / まとまる / 増える） | 条件・キー | 根拠 |
|---|---|---|---|
| 受信の当日分 | 減る（0 件でも止めない） | `PROC_DATE = 処理日` | `:44` |
| 登録・更新 | 1 受信行 1 行 | `GROUP_CD, CUST_NO, EFF_FROM` | `:46` |
| 受信に無い行 | 触らない（残る） | — | `:35-59` |

### 2.4 実行管理とログに渡す値（呼び出しの引数、3 本、`PKG_CTL_COMMON` の 4 本）

- **対象の行**: 1 回の実行につき、`START_RUN` 1 回、正常なら `LOG_ERROR`（`PRC_DWH_CREDIT_GROUP` は無し）と `END_RUN` を 1 回ずつ、異常なら `FAIL_RUN` 1 回。渡した値を `CTL_JOB_RUN`・`CTL_ERROR_LOG`・`/cdwh/log/cdwh_<処理日>.log`（追記 `'a'`）にどう書くかは `PKG_CTL_COMMON` が決める（`plsql/pkg_ctl_common.sql:126-132,153-158,176-188,219-243`）。ここでは、このまとまりが渡す値だけを書く。
- **並び順**: 無し。
- **レイアウト**: 無し（引数）。

| # | 出力の項目 | 論理名 | 型・桁 | 移送元 | 区分 | 編集の内容（行われる順） | 条件 | 根拠 |
|---:|---|---|---|---|---|---|---|---|
| 1 | `START_RUN.p_program_id` | プログラムID【推測】 | `VARCHAR2` | 定数 `c_program_id` | 固定値 | `'PKG_DWH_CUSTOMER'` / `'PRC_DWH_CUSTOMER_CONTACT'` / `'PRC_DWH_CREDIT_GROUP'` | 開始 | `plsql/pkg_dwh_customer.sql:28,43`、`plsql/prc_dwh_customer_contact.sql:22,29`、`plsql/prc_dwh_credit_group.sql:20,26` |
| 2 | `START_RUN.p_job_id` | ジョブID【推測】 | `VARCHAR2` | 引数 `p_job_id` | 移送 | そのまま渡す | 開始 | 同上 |
| 3 | `END_RUN.p_run_id` | 実行ID【推測】 | `NUMBER` | `START_RUN` の戻り値 | システム値 | そのまま渡す | 正常 | `plsql/pkg_dwh_customer.sql:162`、`plsql/prc_dwh_customer_contact.sql:99`、`plsql/prc_dwh_credit_group.sql:62` |
| 4 | `END_RUN.p_in_cnt` | 入力件数【推測】 | `NUMBER` | `STG_CIF_CUSTOMER` / `STG_CIF_ADDRESS` / `STG_CIF_GROUP` の当日分 | 編集 | `COUNT(*)` で数える | 正常 | `plsql/pkg_dwh_customer.sql:45-48`、`plsql/prc_dwh_customer_contact.sql:34-37`、`plsql/prc_dwh_credit_group.sql:28-31` |
| 5 | `END_RUN.p_out_cnt` | 出力件数【推測】 | `NUMBER` | `SQL%ROWCOUNT` | システム値 → 編集 | `RUN`: 閉じた版の数 ＋ 登録した版の数。`PRC_DWH_CUSTOMER_CONTACT`: `MERGE` の行数（登録＋更新）＋ 削除の行数。`PRC_DWH_CREDIT_GROUP`: `MERGE` の行数。手順 4・5 の戻し（削除・開き直し）の行数は入らない | 正常 | `plsql/pkg_dwh_customer.sql:105,157,162`、`plsql/prc_dwh_customer_contact.sql:84,94,99`、`plsql/prc_dwh_credit_group.sql:60,62` |
| 6 | `FAIL_RUN.p_run_id` | 実行ID【推測】 | `NUMBER` | `START_RUN` の戻り値 | システム値 | そのまま渡す | 異常 | `plsql/pkg_dwh_customer.sql:166`、`plsql/prc_dwh_customer_contact.sql:103`、`plsql/prc_dwh_credit_group.sql:66` |
| 7 | `FAIL_RUN.p_message` | メッセージ【推測】 | `VARCHAR2` | `SQLERRM` | システム値 | そのまま渡す | 異常 | 同上 |
| 8 | `LOG_ERROR.p_run_id` | 実行ID【推測】 | `NUMBER` | `START_RUN` の戻り値 | システム値 | そのまま渡す | 正常（`RUN`、`PRC_DWH_CUSTOMER_CONTACT`） | `plsql/pkg_dwh_customer.sql:159`、`plsql/prc_dwh_customer_contact.sql:96` |
| 9 | `LOG_ERROR.p_severity` | 重要度【推測】 | `VARCHAR2` | 定数 | 固定値 | `'I'` | 同上 | 同上 |
| 10 | `LOG_ERROR.p_err_code` | エラーコード【推測】 | `VARCHAR2` | 定数 | 固定値 | `'CUS001'` / `'CNT001'` | 同上 | `plsql/pkg_dwh_customer.sql:159`、`plsql/prc_dwh_customer_contact.sql:96` |
| 11 | `LOG_ERROR.p_err_msg` | エラーメッセージ【推測】 | `VARCHAR2` | 定数と `SQL%ROWCOUNT` | 編集 | `RUN`: `'顧客履歴を反映しました（閉じた版 ' || v_close_cnt || ' 件、新しい版 ' || v_ins_cnt || ' 件）'`。`PRC_DWH_CUSTOMER_CONTACT`: `'顧客連絡先を反映しました（反映 ' || v_merge_cnt || ' 件、削除 ' || v_del_cnt || ' 件）'`。数値は書式なしで文字につなぐ（暗黙の変換） | 同上 | `plsql/pkg_dwh_customer.sql:160`、`plsql/prc_dwh_customer_contact.sql:97` |
| 12 | `LOG_ERROR.p_key_info` | 対象キー【推測】 | `VARCHAR2` | — | 値なし | `NULL` を渡す | 同上 | `plsql/pkg_dwh_customer.sql:161`、`plsql/prc_dwh_customer_contact.sql:98` |

論理名は、渡した先の列の論理名（`CTL_JOB_RUN`・`CTL_ERROR_LOG` の列。棚卸しの「論理名の一覧」）から取ったので【推測】を付けた。

#### 行の絞り込みと単位の変わり目

無し（1 回の実行につき決まった回数を呼ぶ）。

## 3. 書き出しに使われない入力

- `STG_CIF_CUSTOMER.PROC_DATE`、`STG_CIF_ADDRESS.PROC_DATE`、`STG_CIF_GROUP.PROC_DATE`: 当日分を選ぶ条件にだけ使う。
- `STG_CIF_CUSTOMER.LOAD_SEQ`（取込レコード番号）、`UPD_YMD`（更新日（YYYYMMDD））: 使わない。`STG_CIF_ADDRESS.LOAD_SEQ`、`UPD_YMD`: 使わない。`STG_CIF_GROUP.LOAD_SEQ`: 使わない。
- `DWH_CUSTOMER`（読む側）: `CUST_NO`、`CURRENT_FLG` は結合と `NOT EXISTS` の条件、11 の属性の列は変化の判定、`EFF_FROM` は閉じる行を決めるキーにだけ使う（`plsql/pkg_dwh_customer.sql:81-99,153-156`）。
- `MST_CODE.CODE_TYPE`、`VALID_FLG`、`CODE_NAME`: 都道府県コードを探す条件にだけ使う。`SORT_NO`（表示順）、`UPD_TS`: 使わない。

## 4. サンプルデータで確かめたこと

無し（テーブルのデータが渡されていない。`data/hulft/` は HULFT の管理情報で、このまとまりの表のデータではない）。

### 4.1 検算

無し。

### 4.2 データで分かったこと

無し。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 4「顧客の統合」） |
