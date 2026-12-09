-- ====================================================================
-- 名前      : ln_repay_result.ctl
-- 概要      : 返済実績ファイル（RCV07、ln_repay_result_YYYYMMDD.dat）を STG_LN_REPAY_RESULT に取り込む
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
INTO TABLE CDWH.STG_LN_REPAY_RESULT
WHEN (1:1) = 'D'
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  REC_KBN        FILLER CHAR(1),
  LOAN_NO        CHAR(14),
  SCHED_NO       CHAR(4),
  PAY_YMD        CHAR(8),
  TXN_SEQ        CHAR(10),
  PAY_PRINCIPAL  CHAR(15),
  PAY_INTEREST   CHAR(15),
  PAY_PENALTY    CHAR(15),
  PAY_ACC_NO     CHAR(10),
  PROC_DATE      EXPRESSION "TO_DATE('__PROC_DATE__', 'YYYYMMDD')",
  LOAD_SEQ       SEQUENCE(COUNT)
)
