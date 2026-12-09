SET DEFINE OFF
-- ====================================================================
-- 名前      : PRC_RPT_DELINQ_DAILY_LIST
-- 概要      : 延滞先日報作成。
--             当日の延滞状況に顧客名・連絡先・商品名・元金残高を付けて、
--             営業店向けの延滞先日報（当日分）を作る。
-- 呼び出し  : JN_D10_RPT_DAILY/D10_010（run_plsql.sh 経由）
-- 引数      : p_job_id  ジョブID
-- 入力      : DWH_DELINQUENCY_DAILY、DWH_CUSTOMER、DWH_CUSTOMER_CONTACT、
--             DWH_LOAN_BALANCE_DAILY、MST_PRODUCT
-- 出力      : RPT_DELINQ_DAILY_LIST
-- 再実行    : 当日分を削除してから作り直すので、何度流してもよい
-- 更新履歴  :
--   2018-11-05  新規作成
--   2020-06-22  商品名を融資商品マスタから付けるようにした
--   2023-02-13  住所を住所1・住所2の連結に変更
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_RPT_DELINQ_DAILY_LIST (
  p_job_id IN VARCHAR2
)
IS
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_RPT_DELINQ_DAILY_LIST';
  v_run_id      NUMBER;
  v_proc_date   DATE;
  v_in_cnt      NUMBER := 0;
  v_del_cnt     NUMBER := 0;
  v_out_cnt     NUMBER := 0;
BEGIN
  -- ------------------------------------------------------------------
  -- 1. 実行開始・処理日の取得
  -- ------------------------------------------------------------------
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  --
  -- 入力件数（当日の延滞状況）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM DWH_DELINQUENCY_DAILY d
   WHERE d.BASE_DATE = v_proc_date;
  -- ------------------------------------------------------------------
  -- 2. 当日分を削除（再実行に備える）
  -- ------------------------------------------------------------------
  DELETE FROM RPT_DELINQ_DAILY_LIST
   WHERE BASE_DATE = v_proc_date;
  v_del_cnt := SQL%ROWCOUNT;
  IF v_del_cnt > 0 THEN
    PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'I', NULL,
      '当日分の既存行を削除して作り直します（' || v_del_cnt || ' 件）', NULL);
  END IF;
  -- ------------------------------------------------------------------
  -- 3. 延滞先日報の作成
  --    延滞状況（当日）を起点に、顧客（現在の行）・主たる住所（住所連番 1）・
  --    当日の残高・融資商品を外部結合する。
  --    並び（店番、延滞日数の降順）は書き出し時に付ける。
  -- ------------------------------------------------------------------
  INSERT INTO RPT_DELINQ_DAILY_LIST (
         BASE_DATE, BRANCH_CD, LOAN_NO, CUST_NO,
         CUST_NAME_KANJI, TEL_NO, ADDRESS, PRODUCT_NAME,
         DELINQ_DAYS, DELINQ_CLASS, UNPAID_PRINCIPAL, UNPAID_INTEREST, PRINCIPAL_BAL,
         INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS)
  SELECT d.BASE_DATE,
         d.BRANCH_CD,
         d.LOAN_NO,
         d.CUST_NO,
         cu.CUST_NAME_KANJI,
         ct.TEL_NO,
         ct.ADDRESS1 || ' ' || ct.ADDRESS2,
         pr.PRODUCT_NAME,
         d.DELINQ_DAYS,
         d.DELINQ_CLASS,
         d.UNPAID_PRINCIPAL,
         d.UNPAID_INTEREST,
         NVL(bl.PRINCIPAL_BAL, 0),
         v_proc_date,
         v_proc_date,
         v_run_id,
         SYSTIMESTAMP
    FROM DWH_DELINQUENCY_DAILY d
    LEFT OUTER JOIN DWH_CUSTOMER cu
      ON cu.CUST_NO     = d.CUST_NO
     AND cu.CURRENT_FLG = '1'
    LEFT OUTER JOIN DWH_CUSTOMER_CONTACT ct
      ON ct.CUST_NO  = d.CUST_NO
     AND ct.ADDR_SEQ = 1
    LEFT OUTER JOIN DWH_LOAN_BALANCE_DAILY bl
      ON bl.BASE_DATE = v_proc_date
     AND bl.LOAN_NO   = d.LOAN_NO
    LEFT OUTER JOIN MST_PRODUCT pr
      ON pr.PRODUCT_CD = d.PRODUCT_CD
   WHERE d.BASE_DATE = v_proc_date;
  v_out_cnt := SQL%ROWCOUNT;
  -- ------------------------------------------------------------------
  -- 4. 確定・実行終了
  -- ------------------------------------------------------------------
  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_RPT_DELINQ_DAILY_LIST;
/
