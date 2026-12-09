-- ====================================================================
-- 名前      : cif_address.ctl
-- 概要      : 顧客住所・連絡先ファイル（RCV02、cif_address_YYYYMMDD.dat）を STG_CIF_ADDRESS に取り込む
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
INTO TABLE CDWH.STG_CIF_ADDRESS
WHEN (1:1) = 'D'
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  REC_KBN         FILLER CHAR(1),
  CUST_NO         CHAR(10),
  ADDR_SEQ        CHAR(2),
  ZIP_CD          CHAR(7),
  ADDRESS1        CHAR(200),
  ADDRESS2        CHAR(200),
  TEL_NO          CHAR(15),
  MOBILE_NO       CHAR(15),
  EMAIL           CHAR(256),
  WORKPLACE_NAME  CHAR(120),
  UPD_YMD         CHAR(8),
  PROC_DATE       EXPRESSION "TO_DATE('__PROC_DATE__', 'YYYYMMDD')",
  LOAD_SEQ        SEQUENCE(COUNT)
)
