-- ====================================================================
-- 名前      : ln_contract.ctl
-- 概要      : 貸出契約ファイル（RCV04、ln_contract_YYYYMMDD.dat）を STG_LN_CONTRACT に取り込む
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
INTO TABLE CDWH.STG_LN_CONTRACT
WHEN (1:1) = 'D'
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  REC_KBN       FILLER CHAR(1),
  LOAN_NO       CHAR(14),
  CUST_NO       CHAR(10),
  BRANCH_CD     CHAR(4),
  PRODUCT_CD    CHAR(6),
  CONTRACT_YMD  CHAR(8),
  MATURITY_YMD  CHAR(8),
  CONTRACT_AMT  CHAR(15),
  RATE          CHAR(9),
  REPAY_METHOD  CHAR(2),
  REPAY_DAY     CHAR(2),
  RESTRUCT_FLG  CHAR(1),
  STATUS_CD     CHAR(2),
  CLOSE_YMD     CHAR(8),
  UPD_YMD       CHAR(8),
  PROC_DATE     EXPRESSION "TO_DATE('__PROC_DATE__', 'YYYYMMDD')",
  LOAD_SEQ      SEQUENCE(COUNT)
)
