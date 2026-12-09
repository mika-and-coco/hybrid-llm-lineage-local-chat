SET DEFINE OFF
CREATE OR REPLACE PROCEDURE PRC_MRT_CUSTOMER_EXPOSURE (
  p_job_id IN VARCHAR2
)
IS
  -- ==================================================================
  -- プログラムID : PRC_MRT_CUSTOMER_EXPOSURE
  -- 名称         : 顧客別与信残高集計
  -- 周期         : 日次（JN_D09_MRT_DAILY/D09_020）
  -- 概要         : 当日の顧客ごとの貸出件数・元金残高・預金残高・
  --                預貸相殺後残高・最大延滞日数を作る（当日分だけ持つ）。
  -- 入力         : DWH_LOAN_CONTRACT、DWH_LOAN_BALANCE_DAILY、
  --                DWH_DEPOSIT_BALANCE、DWH_DELINQUENCY_DAILY
  -- 出力         : MRT_CUSTOMER_EXPOSURE
  -- 更新履歴     :
  --   2021-04-01  新規作成
  --   2022-09-30  顧客番号を 10 桁の文字列に直して集計するよう変更
  -- ==================================================================
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_MRT_CUSTOMER_EXPOSURE';

  v_run_id      NUMBER;
  v_proc_date   DATE;
  v_in_cnt      NUMBER := 0;
  v_out_cnt     NUMBER := 0;
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;

  -- ----------------------------------------------------------------
  -- 1. 前回分を消す（当日分だけ持つ表）
  -- ----------------------------------------------------------------
  EXECUTE IMMEDIATE 'TRUNCATE TABLE MRT_CUSTOMER_EXPOSURE';

  -- 入力件数（当日の貸出残高）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM DWH_LOAN_BALANCE_DAILY b
   WHERE b.BASE_DATE = v_proc_date;

  -- ----------------------------------------------------------------
  -- 2. 顧客ごとの貸出・預金を集計して入れる
  --    貸出のある顧客だけを対象にする
  -- ----------------------------------------------------------------
  INSERT INTO MRT_CUSTOMER_EXPOSURE (
         BASE_DATE
       , CUST_NO
       , LOAN_CNT
       , PRINCIPAL_BAL
       , DEPOSIT_BAL
       , NET_EXPOSURE
       , MAX_DELINQ_DAYS
       , INS_PROC_DATE
       , UPD_PROC_DATE
       , INS_RUN_ID
       , UPD_TS
  )
  WITH loan AS (
    -- 貸出: 顧客番号を 10 桁の文字列に直して集計
    SELECT LPAD(TO_CHAR(lc.CUST_NO), 10, '0')  AS cust_no
         , COUNT(*)                            AS loan_cnt
         , SUM(b.PRINCIPAL_BAL)                AS principal_bal
         , MAX(NVL(dd.DELINQ_DAYS, 0))         AS max_delinq_days
      FROM DWH_LOAN_BALANCE_DAILY b
      JOIN DWH_LOAN_CONTRACT lc
        ON lc.LOAN_NO = b.LOAN_NO
      LEFT JOIN DWH_DELINQUENCY_DAILY dd
        ON dd.BASE_DATE = v_proc_date
       AND dd.LOAN_NO   = b.LOAN_NO
     WHERE b.BASE_DATE = v_proc_date
     GROUP BY LPAD(TO_CHAR(lc.CUST_NO), 10, '0')
  ),
  deposit AS (
    -- 預金: 当日の残高を顧客ごとに合計
    SELECT db.CUST_NO       AS cust_no
         , SUM(db.BALANCE)  AS deposit_bal
      FROM DWH_DEPOSIT_BALANCE db
     WHERE db.BASE_DATE = v_proc_date
     GROUP BY db.CUST_NO
  )
  SELECT v_proc_date
       , l.cust_no
       , l.loan_cnt
       , l.principal_bal
       , NVL(d.deposit_bal, 0)
       , GREATEST(l.principal_bal - NVL(d.deposit_bal, 0), 0)
       , l.max_delinq_days
       , v_proc_date
       , v_proc_date
       , v_run_id
       , SYSTIMESTAMP
    FROM loan l
    LEFT JOIN deposit d
      ON d.cust_no = l.cust_no;

  v_out_cnt := SQL%ROWCOUNT;

  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_MRT_CUSTOMER_EXPOSURE;
/
