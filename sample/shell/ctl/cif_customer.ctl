-- ====================================================================
-- 名前      : cif_customer.ctl
-- 概要      : 顧客基本ファイル（RCV01、cif_customer_YYYYMMDD.dat）を STG_CIF_CUSTOMER に取り込む
-- 書式      : 各行の先頭 1 文字がレコード区分（H: 見出し、D: データ、T: トレーラ）、
--             カンマ区切り。データ行（D）だけを読む。受信時に UTF-8 へ変換済み。
-- 使い方    : 取込シェルが __PROC_DATE__ を処理日（YYYYMMDD）に置き換えた写しを使う
-- 更新履歴  :
--   2018-10-01  新規作成
-- ====================================================================
LOAD DATA
CHARACTERSET UTF8
LENGTH SEMANTICS CHAR
TRUNCATE
INTO TABLE CDWH.STG_CIF_CUSTOMER
WHEN (1:1) = 'D'
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  REC_KBN          FILLER CHAR(1),
  CUST_NO          CHAR(10),
  CUST_KBN         CHAR(1),
  CUST_NAME_KANJI  CHAR(120),
  CUST_NAME_KANA   CHAR(120),
  BIRTH_YMD        CHAR(8),
  GENDER_CD        CHAR(1),
  INDUSTRY_CD      CHAR(4),
  MAIN_BRANCH_CD   CHAR(4),
  CORP_NO          CHAR(13),
  EMPLOYEE_CNT     CHAR(7),
  ANNUAL_SALES     CHAR(15),
  OPEN_YMD         CHAR(8),
  DECEASED_FLG     CHAR(1),
  UPD_YMD          CHAR(8),
  PROC_DATE        EXPRESSION "TO_DATE('__PROC_DATE__', 'YYYYMMDD')",
  LOAD_SEQ         SEQUENCE(COUNT)
)
