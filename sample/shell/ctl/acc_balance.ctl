-- ====================================================================
-- 名前      : acc_balance.ctl
-- 概要      : 預金残高ファイル（RCV10、acc_balance_YYYYMMDD.dat）を STG_ACC_BALANCE に取り込む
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
INTO TABLE CDWH.STG_ACC_BALANCE
WHEN (1:1) = 'D'
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  REC_KBN      FILLER CHAR(1),
  ACC_NO       CHAR(10),
  BRANCH_CD    CHAR(4),
  SUBJECT_CD   CHAR(2),
  CUST_NO      CHAR(10),
  BALANCE      CHAR(15),
  OPEN_YMD     CHAR(8),
  CLOSE_YMD    CHAR(8),
  DORMANT_FLG  CHAR(1),
  PROC_DATE    EXPRESSION "TO_DATE('__PROC_DATE__', 'YYYYMMDD')",
  LOAD_SEQ     SEQUENCE(COUNT)
)
