-- ====================================================================
-- 名前      : ln_guarantee.ctl
-- 概要      : 保証ファイル（RCV09、ln_guarantee_YYYYMMDD.dat）を STG_LN_GUARANTEE に取り込む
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
INTO TABLE CDWH.STG_LN_GUARANTEE
WHEN (1:1) = 'D'
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  REC_KBN            FILLER CHAR(1),
  GUARANTEE_NO       CHAR(12),
  LOAN_NO            CHAR(14),
  GUARANTOR_KBN      CHAR(1),
  GUARANTOR_CUST_NO  CHAR(10),
  GUARANTOR_NAME     CHAR(120),
  GUARANTEE_AMT      CHAR(15),
  GUARANTEE_CO_CD    CHAR(4),
  EFF_FROM_YMD       CHAR(8),
  EFF_TO_YMD         CHAR(8),
  PROC_DATE          EXPRESSION "TO_DATE('__PROC_DATE__', 'YYYYMMDD')",
  LOAD_SEQ           SEQUENCE(COUNT)
)
