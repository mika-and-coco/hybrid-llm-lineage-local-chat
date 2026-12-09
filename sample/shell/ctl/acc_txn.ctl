-- ====================================================================
-- 名前      : acc_txn.ctl
-- 概要      : 入出金明細ファイル（RCV11、acc_txn_YYYYMMDD.dat）を STG_ACC_TXN に取り込む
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
INTO TABLE CDWH.STG_ACC_TXN
WHEN (1:1) = 'D'
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  REC_KBN            FILLER CHAR(1),
  ACC_NO             CHAR(10),
  TXN_YMD            CHAR(8),
  TXN_SEQ            CHAR(10),
  DR_CR_KBN          CHAR(1),
  TXN_AMT            CHAR(15),
  BALANCE_AFTER      CHAR(15),
  TXN_CD             CHAR(3),
  COUNTERPARTY_NAME  CHAR(120),
  MEMO               CHAR(60),
  PROC_DATE          EXPRESSION "TO_DATE('__PROC_DATE__', 'YYYYMMDD')",
  LOAD_SEQ           SEQUENCE(COUNT)
)
