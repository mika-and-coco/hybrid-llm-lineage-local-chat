# -*- coding: utf-8 -*-
# 表の定義（DDL と tables.csv の元）

AUDIT = """
INS_PROC_DATE DATE NN 登録処理日
UPD_PROC_DATE DATE NN 更新処理日
INS_RUN_ID NUMBER(12) NN 登録実行ID
UPD_TS TIMESTAMP NN 更新日時
"""
STGCOL = """
PROC_DATE DATE NN 処理日
LOAD_SEQ NUMBER(10) NN 取込レコード番号
"""

T = []


def t(name, layer, jp, rows, pii, desc, cols, pk=None, part=None, idx=(), fk=(), audit=None, ext=None):
    T.append(dict(name=name, layer=layer, jp=jp, rows=rows, pii=pii, desc=desc, cols=cols,
                  pk=pk, part=part, idx=list(idx), fk=list(fk), audit=audit, ext=ext))


# ---------------- MST ----------------
t("MST_BRANCH", "MST", "店舗マスタ", "120", "なし", "店番・店名・地区。母店と出張所の関係を持つ。", """
BRANCH_CD VARCHAR2(4) NN 店番
BRANCH_NAME VARCHAR2(60) NN 店名
AREA_CD VARCHAR2(2) - 地区コード
BRANCH_TYPE VARCHAR2(1) NN 店舗種別（1:本店 2:支店 3:出張所）
PARENT_BRANCH_CD VARCHAR2(4) - 母店の店番（出張所のみ）
OPEN_DATE DATE - 開設日
CLOSE_DATE DATE - 廃止日
UPD_TS TIMESTAMP NN 更新日時
""", pk=["BRANCH_CD"])

t("MST_PRODUCT", "MST", "融資商品マスタ", "180", "なし", "融資商品コードと貸出区分・法人個人区分・返済方法。", """
PRODUCT_CD VARCHAR2(6) NN 融資商品コード
PRODUCT_NAME VARCHAR2(80) NN 商品名
LOAN_CATEGORY VARCHAR2(2) NN 貸出区分（01:証書貸付 02:手形貸付 03:当座貸越 04:住宅ローン 05:カードローン）
CORP_INDIV_KBN VARCHAR2(1) NN 法人個人区分（1:法人 2:個人）
REPAY_METHOD VARCHAR2(2) - 返済方法（01:元金均等 02:元利均等 03:期日一括）
RATE_TYPE VARCHAR2(1) - 金利種別（1:固定 2:変動）
VALID_FROM DATE NN 適用開始日
VALID_TO DATE NN 適用終了日
UPD_TS TIMESTAMP NN 更新日時
""", pk=["PRODUCT_CD"])

t("MST_INDUSTRY", "MST", "業種コードマスタ", "600", "なし", "行内業種コードと報告用業種区分の対応。", """
INDUSTRY_CD VARCHAR2(4) NN 業種コード
INDUSTRY_NAME VARCHAR2(100) NN 業種名
MAJOR_CD VARCHAR2(1) NN 大分類コード
MIDDLE_CD VARCHAR2(2) - 中分類コード
REPORT_INDUSTRY_CD VARCHAR2(3) NN 報告用業種区分
REPORT_INDUSTRY_NAME VARCHAR2(100) NN 報告用業種名
UPD_TS TIMESTAMP NN 更新日時
""", pk=["INDUSTRY_CD"])

t("MST_DELINQ_CLASS", "MST", "延滞区分マスタ", "5", "なし", "延滞月数の範囲ごとの延滞区分。", """
DELINQ_CLASS VARCHAR2(1) NN 延滞区分（0:延滞なし 1:1か月未満 2:1か月以上3か月未満 3:3か月以上6か月未満 4:6か月以上）
CLASS_NAME VARCHAR2(40) NN 区分名
FROM_MONTHS NUMBER(3) NN 延滞月数（以上）
TO_MONTHS NUMBER(3) - 延滞月数（未満。NULL は上限なし）
SORT_NO NUMBER(3) NN 表示順
UPD_TS TIMESTAMP NN 更新日時
""", pk=["DELINQ_CLASS"])

t("MST_OBLIGOR_CLASS", "MST", "債務者区分マスタ", "6", "なし", "自己査定の債務者区分と開示債権区分の対応。", """
OBLIGOR_CLASS VARCHAR2(2) NN 債務者区分（10:正常先 20:その他要注意先 30:要管理先 40:破綻懸念先 50:実質破綻先 60:破綻先）
CLASS_NAME VARCHAR2(40) NN 区分名
DISCLOSURE_CLASS VARCHAR2(1) NN 開示債権区分（1:破産更生等 2:危険 3:要管理 4:正常）
SORT_NO NUMBER(3) NN 表示順
UPD_TS TIMESTAMP NN 更新日時
""", pk=["OBLIGOR_CLASS"])

t("MST_PROVISION_RATE", "MST", "引当率マスタ", "40", "なし", "債務者区分ごとの引当率と適用期間。", """
OBLIGOR_CLASS VARCHAR2(2) NN 債務者区分
APPLY_FROM DATE NN 適用開始日
APPLY_TO DATE NN 適用終了日
PROVISION_RATE NUMBER(5,2) NN 引当率（小数で保持。例: 0.85% は 0.0085）
RATE_BASIS VARCHAR2(1) NN 算定基礎（1:未保全額 2:債権額）
UPD_TS TIMESTAMP NN 更新日時
""", pk=["OBLIGOR_CLASS", "APPLY_FROM"], fk=[("OBLIGOR_CLASS", "MST_OBLIGOR_CLASS", "OBLIGOR_CLASS")])

t("MST_CALENDAR", "MST", "営業日カレンダー", "3,660", "なし", "暦日ごとの営業日フラグと前後の営業日、月末営業日フラグ。", """
CAL_DATE DATE NN 暦日
BIZ_DAY_FLG CHAR(1) NN 営業日フラグ（1:営業日）
PREV_BIZ_DATE DATE NN 前営業日
NEXT_BIZ_DATE DATE NN 翌営業日
MONTH_END_BIZ_FLG CHAR(1) NN 月末営業日フラグ（1:その月の最終営業日）
BIZ_DAY_SEQ_IN_MONTH NUMBER(2) - 月内の営業日の通番（第n営業日）
HOLIDAY_NAME VARCHAR2(40) - 休日名
""", pk=["CAL_DATE"])

t("MST_CODE", "MST", "汎用コードマスタ", "3,000", "なし", "区分値の名称（コード種別とコード値）。", """
CODE_TYPE VARCHAR2(20) NN コード種別
CODE_VALUE VARCHAR2(20) NN コード値
CODE_NAME VARCHAR2(100) NN 名称
SORT_NO NUMBER(5) - 表示順
VALID_FLG CHAR(1) NN 有効フラグ
UPD_TS TIMESTAMP NN 更新日時
""", pk=["CODE_TYPE", "CODE_VALUE"])

t("MST_REPORT_ITEM", "MST", "報告項目マスタ", "250", "なし", "当局向け報告・経営月報の項目定義。", """
REPORT_ID VARCHAR2(10) NN 報告ID
ITEM_NO NUMBER(4) NN 項目番号
ITEM_CD VARCHAR2(20) NN 項目コード
ITEM_NAME VARCHAR2(200) NN 項目名
ITEM_FORMAT VARCHAR2(20) - 出力書式
UNIT_KBN VARCHAR2(1) - 単位区分（1:円 2:千円 3:百万円 4:件 5:%）
UPD_TS TIMESTAMP NN 更新日時
""", pk=["REPORT_ID", "ITEM_NO"])

t("MST_COLLATERAL_TYPE", "MST", "担保種類マスタ", "60", "なし", "担保種類ごとの掛目と保全充当順位。", """
COLLATERAL_TYPE_CD VARCHAR2(3) NN 担保種類コード
TYPE_NAME VARCHAR2(60) NN 担保種類名
HAIRCUT_RATE NUMBER(5,4) NN 掛目（評価額に乗じる率。例: 70% は 0.7000）
PRIORITY NUMBER(2) NN 保全充当順位
UPD_TS TIMESTAMP NN 更新日時
""", pk=["COLLATERAL_TYPE_CD"])

# ---------------- CTL ----------------
t("CTL_PROC_DATE", "CTL", "処理日付管理", "1", "なし", "当日の処理日・前後の処理日・月末フラグ・月次対象年月。", """
SYSTEM_ID VARCHAR2(10) NN システムID
PROC_DATE DATE NN 処理日
PREV_PROC_DATE DATE NN 前回処理日
NEXT_PROC_DATE DATE NN 次回処理日
MONTH_END_FLG CHAR(1) NN 月末処理日フラグ（1:月末営業日）
PROC_MONTH DATE NN 月次処理の対象月（月初日）
UPD_TS TIMESTAMP NN 更新日時
""", pk=["SYSTEM_ID"])

t("CTL_JOB_RUN", "CTL", "実行管理", "1,500,000", "なし", "プログラムの実行ごとに開始・終了・件数・状態を記録する。", """
RUN_ID NUMBER(12) NN 実行ID
PROGRAM_ID VARCHAR2(30) NN プログラムID
JOB_ID VARCHAR2(30) - ジョブID
PROC_DATE DATE NN 処理日
START_TS TIMESTAMP NN 開始日時
END_TS TIMESTAMP - 終了日時
STATUS VARCHAR2(1) NN 状態（R:実行中 N:正常 E:異常）
IN_CNT NUMBER(12) - 入力件数
OUT_CNT NUMBER(12) - 出力件数
MESSAGE VARCHAR2(1000) - メッセージ
""", pk=["RUN_ID"], idx=[["PROGRAM_ID", "PROC_DATE"]])

t("CTL_FILE_RECV", "CTL", "受信ファイル管理", "60,000", "なし", "受信ファイルごとのトレーラ件数と取込件数の照合結果。", """
FILE_ID VARCHAR2(20) NN ファイルID
PROC_DATE DATE NN 処理日
FILE_NAME VARCHAR2(200) NN ファイル名
RECV_TS TIMESTAMP - 受信日時
TRAILER_CNT NUMBER(12) - トレーラ件数
LOADED_CNT NUMBER(12) - 取込件数
CHECK_STATUS VARCHAR2(1) NN 照合結果（0:未照合 1:一致 9:不一致）
UPD_TS TIMESTAMP NN 更新日時
""", pk=["FILE_ID", "PROC_DATE"])

t("CTL_FILE_SEND", "CTL", "送信ファイル管理", "30,000", "なし", "書き出したファイルの件数と送信状態。", """
FILE_ID VARCHAR2(20) NN ファイルID
PROC_DATE DATE NN 処理日
FILE_NAME VARCHAR2(200) NN ファイル名
CREATE_TS TIMESTAMP - 作成日時
RECORD_CNT NUMBER(12) - 出力件数
SEND_STATUS VARCHAR2(1) NN 送信状態（0:未送信 1:送信済 9:送信失敗）
SEND_TS TIMESTAMP - 送信日時
UPD_TS TIMESTAMP NN 更新日時
""", pk=["FILE_ID", "PROC_DATE"])

t("CTL_ERROR_LOG", "CTL", "エラーログ", "200,000", "あり（対象キーに口座番号・氏名が入る）", "プログラムの警告・エラーと対象キー。", """
LOG_ID NUMBER(12) NN ログID
RUN_ID NUMBER(12) - 実行ID
PROGRAM_ID VARCHAR2(30) NN プログラムID
LOG_TS TIMESTAMP NN 記録日時
SEVERITY VARCHAR2(1) NN 重要度（I:情報 W:警告 E:エラー）
ERR_CODE VARCHAR2(10) - エラーコード
ERR_MSG VARCHAR2(4000) - エラーメッセージ
KEY_INFO VARCHAR2(400) - 対象キー
""", pk=["LOG_ID"], idx=[["RUN_ID"], ["PROGRAM_ID", "LOG_TS"]], fk=[("RUN_ID", "CTL_JOB_RUN", "RUN_ID")])

t("CTL_PARAM", "CTL", "パラメータ", "300", "なし", "業務パラメータ（保存期間・自己資本額・送信先など）。", """
PARAM_GROUP VARCHAR2(30) NN パラメータ群
PARAM_KEY VARCHAR2(60) NN キー
PARAM_VALUE VARCHAR2(400) - 値
REMARKS VARCHAR2(200) - 備考
UPD_TS TIMESTAMP NN 更新日時
""", pk=["PARAM_GROUP", "PARAM_KEY"])

# ---------------- STG ----------------
t("STG_CIF_CUSTOMER", "STG", "顧客基本（受信）", "1,200,000", "あり（氏名・生年月日）", "顧客管理から毎日全件で届く顧客基本ファイルの取込先。", STGCOL + """
CUST_NO VARCHAR2(10) NN 顧客番号（10桁、先頭ゼロあり）
CUST_KBN VARCHAR2(1) NN 個人法人区分（1:法人 2:個人 3:個人事業主）
CUST_NAME_KANJI VARCHAR2(120) - 氏名・名称（漢字）
CUST_NAME_KANA VARCHAR2(120) - 氏名・名称（カナ）
BIRTH_YMD VARCHAR2(8) - 生年月日・設立日（YYYYMMDD）
GENDER_CD VARCHAR2(1) - 性別コード
INDUSTRY_CD VARCHAR2(4) - 業種コード
MAIN_BRANCH_CD VARCHAR2(4) - 主管店番
CORP_NO VARCHAR2(13) - 法人番号
EMPLOYEE_CNT VARCHAR2(7) - 従業員数
ANNUAL_SALES VARCHAR2(15) - 年商（円）
OPEN_YMD VARCHAR2(8) - 取引開始日（YYYYMMDD）
DECEASED_FLG VARCHAR2(1) - 死亡・解散フラグ
UPD_YMD VARCHAR2(8) - 更新日（YYYYMMDD）
""")

t("STG_CIF_ADDRESS", "STG", "顧客住所・連絡先（受信）", "1,250,000", "あり（住所・電話番号・メールアドレス）", "顧客管理から毎日全件で届く住所・連絡先ファイルの取込先。", STGCOL + """
CUST_NO VARCHAR2(10) NN 顧客番号
ADDR_SEQ VARCHAR2(2) NN 住所連番（01:主たる住所）
ZIP_CD VARCHAR2(7) - 郵便番号
ADDRESS1 VARCHAR2(200) - 住所1（都道府県・市区町村）
ADDRESS2 VARCHAR2(200) - 住所2（番地・建物）
TEL_NO VARCHAR2(15) - 電話番号
MOBILE_NO VARCHAR2(15) - 携帯電話番号
EMAIL VARCHAR2(256) - メールアドレス
WORKPLACE_NAME VARCHAR2(120) - 勤務先名
UPD_YMD VARCHAR2(8) - 更新日（YYYYMMDD）
""")

t("STG_CIF_GROUP", "STG", "与信グループ（受信）", "30,000", "なし", "顧客管理から毎日全件で届く与信グループ（親子会社・実質同一）ファイルの取込先。", STGCOL + """
GROUP_CD VARCHAR2(8) NN グループコード
GROUP_NAME VARCHAR2(120) - グループ名
CUST_NO VARCHAR2(10) NN 顧客番号
ROLE_KBN VARCHAR2(1) - 親子区分（1:親 2:子 3:実質同一）
EFF_FROM_YMD VARCHAR2(8) NN 有効開始日（YYYYMMDD）
EFF_TO_YMD VARCHAR2(8) - 有効終了日（YYYYMMDD、空欄は無期限）
""")

t("STG_LN_CONTRACT", "STG", "貸出契約（受信）", "150,000", "なし", "融資システムから毎日全件で届く貸出契約ファイルの取込先。", STGCOL + """
LOAN_NO VARCHAR2(14) NN 貸出番号
CUST_NO VARCHAR2(10) NN 顧客番号
BRANCH_CD VARCHAR2(4) NN 取扱店番
PRODUCT_CD VARCHAR2(6) NN 融資商品コード
CONTRACT_YMD VARCHAR2(8) - 契約日（YYYYMMDD）
MATURITY_YMD VARCHAR2(8) - 最終期日（YYYYMMDD）
CONTRACT_AMT VARCHAR2(15) - 契約金額（円）
RATE VARCHAR2(9) - 適用金利（%、小数点以下5桁）
REPAY_METHOD VARCHAR2(2) - 返済方法
REPAY_DAY VARCHAR2(2) - 約定返済日（31は月末）
RESTRUCT_FLG VARCHAR2(1) - 条件変更フラグ（1:貸出条件緩和あり）
STATUS_CD VARCHAR2(2) - 契約状態（10:実行中 90:完済 99:取消）
CLOSE_YMD VARCHAR2(8) - 完済日（YYYYMMDD）
UPD_YMD VARCHAR2(8) - 更新日（YYYYMMDD）
""")

t("STG_LN_BALANCE", "STG", "貸出残高（受信）", "150,000", "なし", "融資システムから毎日届く貸出残高ファイルの取込先。", STGCOL + """
LOAN_NO VARCHAR2(14) NN 貸出番号
BASE_YMD VARCHAR2(8) NN 基準日（YYYYMMDD）
PRINCIPAL_BAL VARCHAR2(15) - 元金残高（円）
ACCRUED_INT VARCHAR2(15) - 未収利息（円）
LAST_REPAY_YMD VARCHAR2(8) - 最終入金日（YYYYMMDD）
NEXT_DUE_YMD VARCHAR2(8) - 次回約定日（YYYYMMDD）
""")

t("STG_LN_REPAY_SCHED", "STG", "返済予定（受信）", "450,000", "なし", "融資システムから毎日届く返済予定ファイル（前後3か月分）の取込先。", STGCOL + """
LOAN_NO VARCHAR2(14) NN 貸出番号
SCHED_NO VARCHAR2(4) NN 回次
DUE_YMD VARCHAR2(8) NN 約定日（YYYYMMDD）
SCHED_PRINCIPAL VARCHAR2(15) - 約定元金（円）
SCHED_INTEREST VARCHAR2(15) - 約定利息（円）
UPD_YMD VARCHAR2(8) - 更新日（YYYYMMDD）
""")

t("STG_LN_REPAY_RESULT", "STG", "返済実績（受信）", "8,000", "あり（引落口座番号）", "融資システムから毎日届く当日分の返済実績ファイルの取込先。", STGCOL + """
LOAN_NO VARCHAR2(14) NN 貸出番号
SCHED_NO VARCHAR2(4) NN 回次
PAY_YMD VARCHAR2(8) NN 入金日（YYYYMMDD）
TXN_SEQ VARCHAR2(10) NN 取引通番
PAY_PRINCIPAL VARCHAR2(15) - 入金元金（円）
PAY_INTEREST VARCHAR2(15) - 入金利息（円）
PAY_PENALTY VARCHAR2(15) - 入金損害金（円）
PAY_ACC_NO VARCHAR2(10) - 引落口座番号
""")

t("STG_LN_COLLATERAL", "STG", "担保（受信）", "80,000", "あり（物件所在地）", "融資システムから毎日全件で届く担保ファイルの取込先。", STGCOL + """
COLLATERAL_NO VARCHAR2(12) NN 担保番号
LOAN_NO VARCHAR2(14) NN 貸出番号
CUST_NO VARCHAR2(10) NN 顧客番号
COLLATERAL_TYPE_CD VARCHAR2(3) NN 担保種類コード
APPRAISAL_AMT VARCHAR2(15) - 評価額（円）
APPRAISAL_YMD VARCHAR2(8) - 評価日（YYYYMMDD）
PRIORITY_RANK VARCHAR2(2) - 順位
SENIOR_CLAIM_AMT VARCHAR2(15) - 先順位債権額（円）
LOCATION VARCHAR2(200) - 物件所在地
""")

t("STG_LN_GUARANTEE", "STG", "保証（受信）", "60,000", "あり（保証人氏名）", "融資システムから毎日全件で届く保証ファイルの取込先。", STGCOL + """
GUARANTEE_NO VARCHAR2(12) NN 保証番号
LOAN_NO VARCHAR2(14) NN 貸出番号
GUARANTOR_KBN VARCHAR2(1) NN 保証人区分（1:保証会社 2:個人 3:法人）
GUARANTOR_CUST_NO VARCHAR2(10) - 保証人顧客番号
GUARANTOR_NAME VARCHAR2(120) - 保証人氏名・名称
GUARANTEE_AMT VARCHAR2(15) - 保証金額（円）
GUARANTEE_CO_CD VARCHAR2(4) - 保証会社コード
EFF_FROM_YMD VARCHAR2(8) - 保証開始日（YYYYMMDD）
EFF_TO_YMD VARCHAR2(8) - 保証終了日（YYYYMMDD）
""")

t("STG_ACC_BALANCE", "STG", "預金残高（受信）", "2,000,000", "あり（口座番号）", "勘定系から毎日全件で届く預金残高ファイルの取込先。", STGCOL + """
ACC_NO VARCHAR2(10) NN 口座番号（店番＋科目＋口座）
BRANCH_CD VARCHAR2(4) NN 店番
SUBJECT_CD VARCHAR2(2) NN 科目コード（01:普通 02:当座 03:定期 04:貯蓄）
CUST_NO VARCHAR2(10) NN 顧客番号
BALANCE VARCHAR2(15) - 残高（円）
OPEN_YMD VARCHAR2(8) - 開設日（YYYYMMDD）
CLOSE_YMD VARCHAR2(8) - 解約日（YYYYMMDD）
DORMANT_FLG VARCHAR2(1) - 睡眠フラグ
""")

t("STG_ACC_TXN", "STG", "入出金明細（受信）", "600,000", "あり（口座番号・相手先名）", "勘定系から毎日届く当日分の入出金明細ファイルの取込先。", STGCOL + """
ACC_NO VARCHAR2(10) NN 口座番号
TXN_YMD VARCHAR2(8) NN 取引日（YYYYMMDD）
TXN_SEQ VARCHAR2(10) NN 取引通番
DR_CR_KBN VARCHAR2(1) NN 入出金区分（1:入金 2:出金）
TXN_AMT VARCHAR2(15) - 取引金額（円）
BALANCE_AFTER VARCHAR2(15) - 取引後残高（円）
TXN_CD VARCHAR2(3) - 取引コード
COUNTERPARTY_NAME VARCHAR2(120) - 相手先名
MEMO VARCHAR2(60) - 摘要
""")

t("STG_SIN_RATING_EXT", "STG", "自己査定結果（外部表）", "40,000", "なし", "審査システムから月次で届く自己査定結果ファイル（CSV）を参照する外部表。", """
CUST_NO VARCHAR2(10) - 顧客番号
BASE_YM VARCHAR2(6) - 基準年月（YYYYMM）
OBLIGOR_CLASS VARCHAR2(2) - 債務者区分
PREV_OBLIGOR_CLASS VARCHAR2(2) - 前回債務者区分
ASSESS_YMD VARCHAR2(8) - 査定日（YYYYMMDD）
ASSESSOR_ID VARCHAR2(8) - 査定者ID
RESTRUCT_KBN VARCHAR2(1) - 条件緩和区分
REMARKS VARCHAR2(200) - 備考
""", ext=dict(directory="DIR_CDWH_RECV", location="sin_rating.csv"))

t("STG_SIN_RATING", "STG", "自己査定結果（取込）", "40,000", "なし", "外部表から取り込んだ自己査定結果。", STGCOL + """
CUST_NO VARCHAR2(10) NN 顧客番号
BASE_YM VARCHAR2(6) NN 基準年月（YYYYMM）
OBLIGOR_CLASS VARCHAR2(2) NN 債務者区分
PREV_OBLIGOR_CLASS VARCHAR2(2) - 前回債務者区分
ASSESS_YMD VARCHAR2(8) - 査定日（YYYYMMDD）
ASSESSOR_ID VARCHAR2(8) - 査定者ID
RESTRUCT_KBN VARCHAR2(1) - 条件緩和区分
REMARKS VARCHAR2(200) - 備考
""")

# ---------------- DWH ----------------
t("DWH_CUSTOMER", "DWH", "顧客（履歴）", "1,500,000", "あり（氏名・生年月日）", "顧客基本を有効期間つきの履歴で持つ。現在の行は CURRENT_FLG = '1'。", """
CUST_NO VARCHAR2(10) NN 顧客番号
EFF_FROM DATE NN 有効開始日
EFF_TO DATE NN 有効終了日（現在の行は 9999-12-31）
CURRENT_FLG CHAR(1) NN 現在フラグ（1:現在）
CUST_KBN VARCHAR2(1) NN 個人法人区分
CUST_NAME_KANJI VARCHAR2(120) - 氏名・名称（漢字）
CUST_NAME_KANA VARCHAR2(120) - 氏名・名称（カナ）
BIRTH_DATE DATE - 生年月日・設立日
GENDER_CD VARCHAR2(1) - 性別コード
INDUSTRY_CD VARCHAR2(4) - 業種コード
MAIN_BRANCH_CD VARCHAR2(4) - 主管店番
CORP_NO VARCHAR2(13) - 法人番号
EMPLOYEE_CNT NUMBER(7) - 従業員数
ANNUAL_SALES NUMBER(15) - 年商（円）
OPEN_DATE DATE - 取引開始日
DECEASED_FLG VARCHAR2(1) - 死亡・解散フラグ
""", pk=["CUST_NO", "EFF_FROM"], idx=[["CUST_NO", "CURRENT_FLG"], ["MAIN_BRANCH_CD"]], audit=True)

t("DWH_CUSTOMER_CONTACT", "DWH", "顧客連絡先", "1,250,000", "あり（住所・電話番号・メールアドレス）", "顧客の住所・連絡先の最新状態。", """
CUST_NO VARCHAR2(10) NN 顧客番号
ADDR_SEQ NUMBER(2) NN 住所連番（1:主たる住所）
ZIP_CD VARCHAR2(7) - 郵便番号
PREFECTURE_CD VARCHAR2(2) - 都道府県コード
ADDRESS1 VARCHAR2(200) - 住所1
ADDRESS2 VARCHAR2(200) - 住所2
TEL_NO VARCHAR2(15) - 電話番号
MOBILE_NO VARCHAR2(15) - 携帯電話番号
EMAIL VARCHAR2(256) - メールアドレス
WORKPLACE_NAME VARCHAR2(120) - 勤務先名
""", pk=["CUST_NO", "ADDR_SEQ"], audit=True)

t("DWH_CREDIT_GROUP", "DWH", "与信グループ（履歴）", "45,000", "なし", "与信グループの構成を有効期間つきの履歴で持つ。", """
GROUP_CD VARCHAR2(8) NN グループコード
CUST_NO VARCHAR2(10) NN 顧客番号
EFF_FROM DATE NN 有効開始日
EFF_TO DATE NN 有効終了日（無期限は 9999-12-31）
GROUP_NAME VARCHAR2(120) - グループ名
ROLE_KBN VARCHAR2(1) - 親子区分
""", pk=["GROUP_CD", "CUST_NO", "EFF_FROM"], idx=[["CUST_NO"]], audit=True)

t("DWH_LOAN_CONTRACT", "DWH", "貸出契約", "160,000", "なし", "貸出契約の最新状態（完済・取消を含む）。", """
LOAN_NO VARCHAR2(14) NN 貸出番号
CUST_NO NUMBER(10) NN 顧客番号
BRANCH_CD VARCHAR2(4) NN 取扱店番
PRODUCT_CD VARCHAR2(6) NN 融資商品コード
CONTRACT_DATE DATE - 契約日
MATURITY_DATE DATE - 最終期日
CONTRACT_AMT NUMBER(15) - 契約金額（円）
RATE NUMBER(7,5) - 適用金利（%）
REPAY_METHOD VARCHAR2(2) - 返済方法
REPAY_DAY NUMBER(2) - 約定返済日（31は月末）
RESTRUCT_FLG CHAR(1) NN 条件変更フラグ（1:貸出条件緩和あり）
STATUS_CD VARCHAR2(2) NN 契約状態（10:実行中 90:完済 99:取消）
CLOSE_DATE DATE - 完済日
""", pk=["LOAN_NO"], idx=[["CUST_NO"], ["BRANCH_CD", "PRODUCT_CD"]],
  fk=[("BRANCH_CD", "MST_BRANCH", "BRANCH_CD"), ("PRODUCT_CD", "MST_PRODUCT", "PRODUCT_CD")], audit=True)

t("DWH_LOAN_BALANCE_DAILY", "DWH", "貸出残高日次", "60,000,000", "なし", "貸出番号ごとの日次残高。日単位のパーティションで400日保存。", """
BASE_DATE DATE NN 基準日
LOAN_NO VARCHAR2(14) NN 貸出番号
PRINCIPAL_BAL NUMBER(15) NN 元金残高（円）
ACCRUED_INT NUMBER(15) NN 未収利息（円）
LAST_REPAY_DATE DATE - 最終入金日
NEXT_DUE_DATE DATE - 次回約定日
""", pk=["BASE_DATE", "LOAN_NO"], part=("D", "BASE_DATE"), audit=True)

t("DWH_LOAN_BALANCE_WK", "DWH", "貸出残高（交換用作業表）", "150,000", "なし", "貸出残高日次のパーティション交換に使う作業表。", """
BASE_DATE DATE NN 基準日
LOAN_NO VARCHAR2(14) NN 貸出番号
PRINCIPAL_BAL NUMBER(15) NN 元金残高（円）
ACCRUED_INT NUMBER(15) NN 未収利息（円）
LAST_REPAY_DATE DATE - 最終入金日
NEXT_DUE_DATE DATE - 次回約定日
""", pk=["BASE_DATE", "LOAN_NO"], audit=True)

t("DWH_REPAY_SCHEDULE", "DWH", "返済予定", "3,000,000", "なし", "回次ごとの約定額と入金済額・未収額。", """
LOAN_NO VARCHAR2(14) NN 貸出番号
SCHED_NO NUMBER(4) NN 回次
DUE_DATE DATE NN 約定日
SCHED_PRINCIPAL NUMBER(15) NN 約定元金（円）
SCHED_INTEREST NUMBER(15) NN 約定利息（円）
PAID_PRINCIPAL NUMBER(15) - 入金済元金（円）
PAID_INTEREST NUMBER(15) - 入金済利息（円）
UNPAID_AMT NUMBER(15) - 未収額（円）
FULLY_PAID_FLG CHAR(1) - 完済フラグ（1:入金済）
""", pk=["LOAN_NO", "SCHED_NO"], idx=[["DUE_DATE"]], audit=True)

t("DWH_REPAY_RESULT", "DWH", "返済実績", "24,000,000", "あり（引落口座番号）", "入金ごとの返済実績。月単位のパーティションで10年保存。", """
PAY_DATE DATE NN 入金日
LOAN_NO VARCHAR2(14) NN 貸出番号
SCHED_NO NUMBER(4) NN 回次
TXN_SEQ VARCHAR2(10) NN 取引通番
PAY_PRINCIPAL NUMBER(15) NN 入金元金（円）
PAY_INTEREST NUMBER(15) NN 入金利息（円）
PAY_PENALTY NUMBER(15) NN 入金損害金（円）
PAY_ACC_NO VARCHAR2(10) - 引落口座番号
PROC_DATE DATE NN 処理日
""", part=("M", "PAY_DATE"), idx=[["LOAN_NO", "SCHED_NO"], ["PROC_DATE"]], audit=True)

t("DWH_DELINQUENCY_DAILY", "DWH", "延滞状況日次", "2,400,000", "なし", "基準日時点で延滞している貸出の延滞日数・延滞区分。日単位のパーティションで400日保存。", """
BASE_DATE DATE NN 基準日
LOAN_NO VARCHAR2(14) NN 貸出番号
CUST_NO VARCHAR2(10) NN 顧客番号
BRANCH_CD VARCHAR2(4) NN 取扱店番
PRODUCT_CD VARCHAR2(6) NN 融資商品コード
OLDEST_DUE_DATE DATE NN 最も古い未収の約定日
DELINQ_DAYS NUMBER(5) NN 延滞日数
DELINQ_MONTHS NUMBER(3) NN 延滞月数
DELINQ_CLASS VARCHAR2(1) NN 延滞区分
UNPAID_PRINCIPAL NUMBER(15) NN 未収元金（円）
UNPAID_INTEREST NUMBER(15) NN 未収利息（円）
DELINQ_3M_FLG CHAR(1) NN 三月以上延滞フラグ（1:該当）
""", pk=["BASE_DATE", "LOAN_NO"], part=("D", "BASE_DATE"), idx=[["CUST_NO"]],
  fk=[("DELINQ_CLASS", "MST_DELINQ_CLASS", "DELINQ_CLASS")], audit=True)

t("DWH_DELINQ_HISTORY", "DWH", "延滞履歴", "120,000", "なし", "延滞の発生から解消までを1行で持つ。", """
LOAN_NO VARCHAR2(14) NN 貸出番号
DELINQ_START_DATE DATE NN 延滞開始日
DELINQ_END_DATE DATE - 延滞解消日（継続中は NULL）
MAX_DELINQ_DAYS NUMBER(5) NN 最大延滞日数
MAX_DELINQ_CLASS VARCHAR2(1) NN 最大延滞区分
CURE_KBN VARCHAR2(1) - 解消区分（1:入金 2:条件変更 3:償却 4:完済）
""", pk=["LOAN_NO", "DELINQ_START_DATE"], audit=True)

t("DWH_COLLATERAL", "DWH", "担保", "85,000", "あり（物件所在地）", "担保の最新状態。", """
COLLATERAL_NO VARCHAR2(12) NN 担保番号
LOAN_NO VARCHAR2(14) NN 貸出番号
CUST_NO VARCHAR2(10) NN 顧客番号
COLLATERAL_TYPE_CD VARCHAR2(3) NN 担保種類コード
APPRAISAL_AMT NUMBER(15) - 評価額（円）
APPRAISAL_DATE DATE - 評価日
PRIORITY_RANK NUMBER(2) - 順位
SENIOR_CLAIM_AMT NUMBER(15) - 先順位債権額（円）
LOCATION VARCHAR2(200) - 物件所在地
""", pk=["COLLATERAL_NO"], idx=[["LOAN_NO"]],
  fk=[("COLLATERAL_TYPE_CD", "MST_COLLATERAL_TYPE", "COLLATERAL_TYPE_CD")], audit=True)

t("DWH_GUARANTEE", "DWH", "保証", "65,000", "あり（保証人氏名）", "保証の最新状態。", """
GUARANTEE_NO VARCHAR2(12) NN 保証番号
LOAN_NO VARCHAR2(14) NN 貸出番号
GUARANTOR_KBN VARCHAR2(1) NN 保証人区分（1:保証会社 2:個人 3:法人）
GUARANTOR_CUST_NO VARCHAR2(10) - 保証人顧客番号
GUARANTOR_NAME VARCHAR2(120) - 保証人氏名・名称
GUARANTEE_AMT NUMBER(15) - 保証金額（円）
GUARANTEE_CO_CD VARCHAR2(4) - 保証会社コード
EFF_FROM DATE - 保証開始日
EFF_TO DATE - 保証終了日
""", pk=["GUARANTEE_NO"], idx=[["LOAN_NO"]], audit=True)

t("DWH_DEPOSIT_BALANCE", "DWH", "預金残高日次", "120,000,000", "あり（口座番号）", "口座ごとの日次残高。日単位のパーティションで60日保存。", """
BASE_DATE DATE NN 基準日
ACC_NO VARCHAR2(10) NN 口座番号
BRANCH_CD VARCHAR2(4) NN 店番
SUBJECT_CD VARCHAR2(2) NN 科目コード
CUST_NO VARCHAR2(10) NN 顧客番号
BALANCE NUMBER(15) NN 残高（円）
DORMANT_FLG CHAR(1) - 睡眠フラグ
""", pk=["BASE_DATE", "ACC_NO"], part=("D", "BASE_DATE"), idx=[["CUST_NO"]], audit=True)

t("DWH_DEPOSIT_TXN", "DWH", "入出金明細", "230,000,000", "あり（口座番号・相手先名）", "入出金の明細。月単位のパーティションで13か月保存。", """
TXN_DATE DATE NN 取引日
ACC_NO VARCHAR2(10) NN 口座番号
TXN_SEQ VARCHAR2(10) NN 取引通番
DR_CR_KBN VARCHAR2(1) NN 入出金区分（1:入金 2:出金）
TXN_AMT NUMBER(15) NN 取引金額（円）
BALANCE_AFTER NUMBER(15) - 取引後残高（円）
TXN_CD VARCHAR2(3) - 取引コード
COUNTERPARTY_NAME VARCHAR2(120) - 相手先名
MEMO VARCHAR2(60) - 摘要
""", pk=["TXN_DATE", "ACC_NO", "TXN_SEQ"], part=("M", "TXN_DATE"), audit=True)

t("DWH_OBLIGOR_RATING", "DWH", "債務者区分（月次）", "4,800,000", "なし", "月末基準の債務者区分。自己査定結果に延滞・条件変更の補正をかけたもの。月単位のパーティション。", """
BASE_MONTH DATE NN 基準月（月初日）
CUST_NO VARCHAR2(10) NN 顧客番号
OBLIGOR_CLASS VARCHAR2(2) NN 債務者区分（補正後）
SIN_OBLIGOR_CLASS VARCHAR2(2) - 自己査定上の債務者区分
ADJUST_REASON VARCHAR2(2) - 補正理由（01:三月以上延滞 02:条件緩和 03:査定なし）
DELINQ_3M_FLG CHAR(1) NN 三月以上延滞フラグ
RESTRUCT_FLG CHAR(1) NN 条件緩和フラグ
ASSESS_DATE DATE - 査定日
""", pk=["BASE_MONTH", "CUST_NO"], part=("M", "BASE_MONTH"),
  fk=[("OBLIGOR_CLASS", "MST_OBLIGOR_CLASS", "OBLIGOR_CLASS")], audit=True)

t("DWH_LOAN_MONTH_END", "DWH", "貸出月末残高", "18,000,000", "なし", "月末営業日時点の貸出残高と属性。月単位のパーティションで10年保存。", """
BASE_MONTH DATE NN 基準月（月初日）
LOAN_NO VARCHAR2(14) NN 貸出番号
CUST_NO VARCHAR2(10) NN 顧客番号
BRANCH_CD VARCHAR2(4) NN 取扱店番
PRODUCT_CD VARCHAR2(6) NN 融資商品コード
CORP_INDIV_KBN VARCHAR2(1) NN 法人個人区分
INDUSTRY_CD VARCHAR2(4) - 業種コード
PRINCIPAL_BAL NUMBER(15) NN 元金残高（円）
ACCRUED_INT NUMBER(15) NN 未収利息（円）
RATE NUMBER(7,5) - 適用金利（%）
DELINQ_CLASS VARCHAR2(1) NN 延滞区分
DELINQ_3M_FLG CHAR(1) NN 三月以上延滞フラグ
RESTRUCT_FLG CHAR(1) NN 条件変更フラグ
NEW_LOAN_FLG CHAR(1) NN 当月新規実行フラグ
""", pk=["BASE_MONTH", "LOAN_NO"], part=("M", "BASE_MONTH"), idx=[["CUST_NO"]], audit=True)

t("DWH_COLLATERAL_ALLOC", "DWH", "保全配分（月次）", "2,400,000", "なし", "月末基準で担保・保証を貸出に充当した結果。", """
BASE_MONTH DATE NN 基準月（月初日）
LOAN_NO VARCHAR2(14) NN 貸出番号
ALLOC_KBN VARCHAR2(1) NN 充当区分（1:担保 2:保証）
SOURCE_NO VARCHAR2(12) NN 担保番号または保証番号
ALLOC_SEQ NUMBER(3) NN 充当順
ALLOC_AMT NUMBER(15) NN 充当額（円）
""", pk=["BASE_MONTH", "LOAN_NO", "ALLOC_KBN", "SOURCE_NO"], part=("M", "BASE_MONTH"), audit=True)

t("DWH_CUST_KEY_MAP", "DWH", "顧客キー対応表", "1,500,000", "なし（顧客番号と仮名キーの対応。参照は CDWH だけ）", "顧客番号と分析用の仮名キーの対応。キーは初回に乱数で払い出し、以後変えない。", """
CUST_NO VARCHAR2(10) NN 顧客番号
CUST_KEY VARCHAR2(32) NN 顧客キー（仮名）
ISSUE_DATE DATE NN 払出日
""", pk=["CUST_NO"], idx=[["CUST_KEY"]])

# ---------------- MRT ----------------
t("MRT_DELINQ_SUMMARY_D", "MRT", "延滞集計日次", "400,000", "なし", "店・商品・延滞区分ごとの延滞件数と金額（日次）。", """
BASE_DATE DATE NN 基準日
BRANCH_CD VARCHAR2(4) NN 店番
PRODUCT_CD VARCHAR2(6) NN 融資商品コード
DELINQ_CLASS VARCHAR2(1) NN 延滞区分
LOAN_CNT NUMBER(9) NN 件数
UNPAID_PRINCIPAL NUMBER(15) NN 未収元金（円）
UNPAID_INTEREST NUMBER(15) NN 未収利息（円）
PRINCIPAL_BAL NUMBER(15) NN 元金残高（円）
""", pk=["BASE_DATE", "BRANCH_CD", "PRODUCT_CD", "DELINQ_CLASS"], part=("D", "BASE_DATE"), audit=True)

t("MRT_DELINQ_SUMMARY_M", "MRT", "延滞集計月次", "120,000", "なし", "店・商品・延滞区分ごとの月末延滞と当月の発生・解消件数。", """
BASE_MONTH DATE NN 基準月（月初日）
BRANCH_CD VARCHAR2(4) NN 店番
PRODUCT_CD VARCHAR2(6) NN 融資商品コード
DELINQ_CLASS VARCHAR2(1) NN 延滞区分
LOAN_CNT NUMBER(9) NN 件数
PRINCIPAL_BAL NUMBER(15) NN 元金残高（円）
NEW_DELINQ_CNT NUMBER(9) NN 当月新規延滞件数
CURED_CNT NUMBER(9) NN 当月解消件数
""", pk=["BASE_MONTH", "BRANCH_CD", "PRODUCT_CD", "DELINQ_CLASS"], audit=True)

t("MRT_LOAN_PORTFOLIO_M", "MRT", "貸出ポートフォリオ月次", "150,000", "なし", "店・商品・法人個人別の月末残高・平均金利・新規実行額。", """
BASE_MONTH DATE NN 基準月（月初日）
BRANCH_CD VARCHAR2(4) NN 店番
PRODUCT_CD VARCHAR2(6) NN 融資商品コード
CORP_INDIV_KBN VARCHAR2(1) NN 法人個人区分
LOAN_CNT NUMBER(9) NN 件数
PRINCIPAL_BAL NUMBER(15) NN 元金残高（円）
AVG_RATE NUMBER(7,5) - 残高加重平均金利（%）
NEW_LOAN_AMT NUMBER(15) NN 当月新規実行額（円）
""", pk=["BASE_MONTH", "BRANCH_CD", "PRODUCT_CD", "CORP_INDIV_KBN"], audit=True)

t("MRT_PROVISION_BASE_M", "MRT", "引当基礎集計", "4,800,000", "なし（顧客番号のみ）", "債務者ごとの債権額・保全額・未保全額・引当額（月次）。", """
BASE_MONTH DATE NN 基準月（月初日）
CUST_NO VARCHAR2(10) NN 顧客番号
OBLIGOR_CLASS VARCHAR2(2) NN 債務者区分
LOAN_BAL NUMBER(15) NN 債権額（円）
SECURED_AMT NUMBER(15) NN 保全額（円）
UNSECURED_AMT NUMBER(15) NN 未保全額（円）
PROVISION_RATE NUMBER(7,5) NN 適用引当率
PROVISION_AMT NUMBER(15) NN 引当額（円）
""", pk=["BASE_MONTH", "CUST_NO"], part=("M", "BASE_MONTH"), audit=True)

t("MRT_OBLIGOR_MIGRATION_M", "MRT", "債務者区分遷移", "4,000", "なし", "前月と当月の債務者区分の組み合わせごとの先数と残高。", """
BASE_MONTH DATE NN 基準月（月初日）
FROM_CLASS VARCHAR2(2) NN 前月の債務者区分（新規は 00）
TO_CLASS VARCHAR2(2) NN 当月の債務者区分（解消は 99）
CUST_CNT NUMBER(9) NN 先数
LOAN_BAL NUMBER(15) NN 当月債権額（円）
""", pk=["BASE_MONTH", "FROM_CLASS", "TO_CLASS"], audit=True)

t("MRT_INDUSTRY_EXPOSURE_M", "MRT", "業種別与信月次", "12,000", "なし", "報告用業種区分・法人個人別の先数と残高。", """
BASE_MONTH DATE NN 基準月（月初日）
REPORT_INDUSTRY_CD VARCHAR2(3) NN 報告用業種区分
CORP_INDIV_KBN VARCHAR2(1) NN 法人個人区分
CUST_CNT NUMBER(9) NN 先数
LOAN_CNT NUMBER(9) NN 件数
PRINCIPAL_BAL NUMBER(15) NN 元金残高（円）
""", pk=["BASE_MONTH", "REPORT_INDUSTRY_CD", "CORP_INDIV_KBN"], audit=True)

t("MRT_LARGE_EXPOSURE_M", "MRT", "大口与信月次", "60,000", "なし", "与信グループごとの与信額と自己資本に対する比率。", """
BASE_MONTH DATE NN 基準月（月初日）
GROUP_CD VARCHAR2(8) NN グループコード
CUST_CNT NUMBER(5) NN 構成先数
LOAN_BAL NUMBER(15) NN 貸出残高（円）
GUARANTEE_BAL NUMBER(15) NN 保証会社保証額（円）
EXPOSURE_AMT NUMBER(15) NN 与信額（円）
CAPITAL_RATIO NUMBER(7,4) NN 自己資本に対する比率（%）
""", pk=["BASE_MONTH", "GROUP_CD"], audit=True)

t("MRT_BRANCH_KPI_M", "MRT", "店別KPI月次", "15,000", "なし", "店ごとの貸出残高・延滞率・新規実行額・預金残高。", """
BASE_MONTH DATE NN 基準月（月初日）
BRANCH_CD VARCHAR2(4) NN 店番
LOAN_CNT NUMBER(9) NN 貸出件数
LOAN_BAL NUMBER(15) NN 貸出残高（円）
DELINQ_CNT NUMBER(9) NN 延滞件数
DELINQ_RATE NUMBER(7,4) NN 延滞率（%、件数ベース）
NEW_LOAN_AMT NUMBER(15) NN 当月新規実行額（円）
DEPOSIT_BAL NUMBER(15) NN 預金残高（円）
""", pk=["BASE_MONTH", "BRANCH_CD"], audit=True)

t("MRT_CUSTOMER_EXPOSURE", "MRT", "顧客別与信残高", "140,000", "なし（顧客番号のみ）", "当日の顧客ごとの貸出残高・預金残高・最大延滞日数（当日分だけ保持）。", """
BASE_DATE DATE NN 基準日
CUST_NO VARCHAR2(10) NN 顧客番号
LOAN_CNT NUMBER(5) NN 貸出件数
PRINCIPAL_BAL NUMBER(15) NN 貸出元金残高（円）
DEPOSIT_BAL NUMBER(15) NN 預金残高（円）
NET_EXPOSURE NUMBER(15) NN 預貸相殺後残高（円）
MAX_DELINQ_DAYS NUMBER(5) NN 最大延滞日数
""", pk=["BASE_DATE", "CUST_NO"], audit=True)

t("MRT_COLLECTION_LIST", "MRT", "督促対象", "6,000", "なし（顧客番号のみ）", "当日の督促対象の貸出と督促段階（当日分だけ保持）。", """
BASE_DATE DATE NN 基準日
LOAN_NO VARCHAR2(14) NN 貸出番号
CUST_NO VARCHAR2(10) NN 顧客番号
BRANCH_CD VARCHAR2(4) NN 取扱店番
OLDEST_DUE_DATE DATE NN 最も古い未収の約定日
DELINQ_DAYS NUMBER(5) NN 延滞日数
UNPAID_AMT NUMBER(15) NN 未収額（円）
COLLECTION_STAGE VARCHAR2(1) NN 督促段階（1:電話 2:文書 3:訪問 4:本部移管）
PAY_ACC_NO VARCHAR2(10) - 引落口座番号
DEPOSIT_BAL NUMBER(15) - 引落口座残高（円）
""", pk=["BASE_DATE", "LOAN_NO"], audit=True)

t("MRT_CUSTOMER_MSK", "MRT", "分析用顧客（マスク済み）", "1,200,000", "なし（仮名化済み）", "分析担当向けに顧客番号を仮名キーに置き換え、属性を丸めた顧客表。", """
CUST_KEY VARCHAR2(32) NN 顧客キー（仮名）
CUST_KBN VARCHAR2(1) NN 個人法人区分
AGE_BAND VARCHAR2(3) - 年齢帯（10歳刻み）
GENDER_CD VARCHAR2(1) - 性別コード
PREFECTURE_CD VARCHAR2(2) - 都道府県コード
INDUSTRY_CD VARCHAR2(4) - 業種コード
MAIN_BRANCH_CD VARCHAR2(4) - 主管店番
LOAN_BAL NUMBER(15) NN 貸出残高（円）
DEPOSIT_BAL NUMBER(15) NN 預金残高（円）
OBLIGOR_CLASS VARCHAR2(2) - 直近の債務者区分
""", pk=["CUST_KEY"], audit=True)

# ---------------- RPT ----------------
t("RPT_DELINQ_DAILY_LIST", "RPT", "延滞先日報", "6,000", "あり（氏名・電話番号・住所）", "営業店向けの延滞先一覧（当日分）。", """
BASE_DATE DATE NN 基準日
BRANCH_CD VARCHAR2(4) NN 取扱店番
LOAN_NO VARCHAR2(14) NN 貸出番号
CUST_NO VARCHAR2(10) NN 顧客番号
CUST_NAME_KANJI VARCHAR2(120) - 氏名・名称
TEL_NO VARCHAR2(15) - 電話番号
ADDRESS VARCHAR2(400) - 住所
PRODUCT_NAME VARCHAR2(80) - 商品名
DELINQ_DAYS NUMBER(5) NN 延滞日数
DELINQ_CLASS VARCHAR2(1) NN 延滞区分
UNPAID_PRINCIPAL NUMBER(15) NN 未収元金（円）
UNPAID_INTEREST NUMBER(15) NN 未収利息（円）
PRINCIPAL_BAL NUMBER(15) NN 元金残高（円）
""", pk=["BASE_DATE", "LOAN_NO"], audit=True)

t("RPT_COLLECTION_NOTICE", "RPT", "督促リスト", "6,000", "あり（氏名・電話番号・住所・口座番号）", "営業店システムに送る督促リスト（当日分）。", """
BASE_DATE DATE NN 基準日
BRANCH_CD VARCHAR2(4) NN 取扱店番
LOAN_NO VARCHAR2(14) NN 貸出番号
CUST_NAME_KANJI VARCHAR2(120) - 氏名・名称（漢字）
CUST_NAME_KANA VARCHAR2(120) - 氏名・名称（カナ）
TEL_NO VARCHAR2(15) - 電話番号
MOBILE_NO VARCHAR2(15) - 携帯電話番号
ADDRESS VARCHAR2(400) - 住所
OLDEST_DUE_DATE DATE NN 最も古い未収の約定日
UNPAID_AMT NUMBER(15) NN 未収額（円）
COLLECTION_STAGE VARCHAR2(1) NN 督促段階
PAY_ACC_NO VARCHAR2(10) - 引落口座番号
DEPOSIT_BAL NUMBER(15) - 引落口座残高（円）
""", pk=["BASE_DATE", "LOAN_NO"], audit=True)

t("RPT_RISK_LOAN_M", "RPT", "リスク管理債権（当局向け）", "240", "なし", "開示債権区分ごとの債権額（法人個人別、月次）。", """
BASE_MONTH DATE NN 基準月（月初日）
CORP_INDIV_KBN VARCHAR2(1) NN 法人個人区分（0:合計）
BANKRUPT_ETC_AMT NUMBER(15) NN 破産更生債権及びこれらに準ずる債権（円）
DOUBTFUL_AMT NUMBER(15) NN 危険債権（円）
DELINQ_3M_AMT NUMBER(15) NN 三月以上延滞債権（円）
RESTRUCT_AMT NUMBER(15) NN 貸出条件緩和債権（円）
NORMAL_AMT NUMBER(15) NN 正常債権（円）
TOTAL_AMT NUMBER(15) NN 合計（円）
""", pk=["BASE_MONTH", "CORP_INDIV_KBN"], audit=True)

t("RPT_SELF_ASSESS_M", "RPT", "自己査定集計（当局向け）", "480", "なし", "債務者区分ごとの先数・債権額・保全額・引当額（月次）。", """
BASE_MONTH DATE NN 基準月（月初日）
OBLIGOR_CLASS VARCHAR2(2) NN 債務者区分
CUST_CNT NUMBER(9) NN 先数
LOAN_BAL NUMBER(15) NN 債権額（円）
SECURED_AMT NUMBER(15) NN 保全額（円）
UNSECURED_AMT NUMBER(15) NN 未保全額（円）
PROVISION_AMT NUMBER(15) NN 引当額（円）
""", pk=["BASE_MONTH", "OBLIGOR_CLASS"], audit=True)

t("RPT_LARGE_EXPOSURE_M", "RPT", "大口信用供与等（当局向け）", "6,000", "なし", "与信額が基準を超えるグループの一覧（月次）。", """
BASE_MONTH DATE NN 基準月（月初日）
GROUP_CD VARCHAR2(8) NN グループコード
GROUP_NAME VARCHAR2(120) - グループ名
CUST_CNT NUMBER(5) NN 構成先数
EXPOSURE_AMT NUMBER(15) NN 与信額（円）
CAPITAL_RATIO NUMBER(7,4) NN 自己資本に対する比率（%）
LIMIT_EXCEED_FLG CHAR(1) NN 行内上限超過フラグ
""", pk=["BASE_MONTH", "GROUP_CD"], audit=True)

t("RPT_PROVISION_M", "RPT", "引当金算定基礎", "480", "なし", "リスク管理システムに送る債務者区分ごとの引当金算定基礎（月次）。", """
BASE_MONTH DATE NN 基準月（月初日）
OBLIGOR_CLASS VARCHAR2(2) NN 債務者区分
LOAN_BAL NUMBER(15) NN 債権額（円）
UNSECURED_AMT NUMBER(15) NN 未保全額（円）
PROVISION_RATE NUMBER(7,5) NN 引当率
PROVISION_AMT NUMBER(15) NN 引当額（円）
""", pk=["BASE_MONTH", "OBLIGOR_CLASS"], audit=True)

t("RPT_INDUSTRY_LOAN_M", "RPT", "業種別貸出金（当局向け）", "4,000", "なし", "報告用業種区分ごとの貸出金残高と先数（月次）。", """
BASE_MONTH DATE NN 基準月（月初日）
REPORT_INDUSTRY_CD VARCHAR2(3) NN 報告用業種区分
INDUSTRY_NAME VARCHAR2(100) NN 報告用業種名
CUST_CNT NUMBER(9) NN 先数
LOAN_BAL NUMBER(15) NN 貸出金残高（百万円、切り捨て）
""", pk=["BASE_MONTH", "REPORT_INDUSTRY_CD"], audit=True)

t("RPT_MGMT_MONTHLY", "RPT", "経営会議月報", "6,000", "なし", "経営会議向けの主要指標（当月・前月・前年同月）。", """
BASE_MONTH DATE NN 基準月（月初日）
ITEM_CD VARCHAR2(20) NN 項目コード
ITEM_NAME VARCHAR2(200) NN 項目名
CURR_VALUE NUMBER(18,4) - 当月値
PREV_VALUE NUMBER(18,4) - 前月値
YOY_VALUE NUMBER(18,4) - 前年同月値
""", pk=["BASE_MONTH", "ITEM_CD"], audit=True)
