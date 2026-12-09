SET DEFINE OFF
CREATE OR REPLACE PROCEDURE PRC_MRT_DELINQ_SUMMARY_D (
  p_job_id IN VARCHAR2
)
IS
  -- ==================================================================
  -- プログラムID : PRC_MRT_DELINQ_SUMMARY_D
  -- 名称         : 延滞集計（日次）
  -- 周期         : 日次（JN_D09_MRT_DAILY/D09_010）
  -- 概要         : 当日の延滞状況を店・商品・延滞区分で集計し、
  --                件数・未収元金・未収利息・元金残高を求める。
  -- 入力         : DWH_DELINQUENCY_DAILY、DWH_LOAN_BALANCE_DAILY
  -- 出力         : MRT_DELINQ_SUMMARY_D
  -- 更新履歴     :
  --   2021-04-01  新規作成
  --   2024-06-03  当日パーティションの確保を共通部品に移行
  -- ==================================================================
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_MRT_DELINQ_SUMMARY_D';
  c_table_name  CONSTANT VARCHAR2(30) := 'MRT_DELINQ_SUMMARY_D';

  v_run_id      NUMBER;
  v_proc_date   DATE;
  v_in_cnt      NUMBER := 0;
  v_out_cnt     NUMBER := 0;
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;

  -- ----------------------------------------------------------------
  -- 1. 当日パーティションを確保して空にする
  -- ----------------------------------------------------------------
  PKG_PARTITION_UTIL.ENSURE_PARTITION(c_table_name, v_proc_date);
  PKG_PARTITION_UTIL.TRUNCATE_FOR(c_table_name, v_proc_date);

  -- 入力件数（当日の延滞状況）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM DWH_DELINQUENCY_DAILY d
   WHERE d.BASE_DATE = v_proc_date;

  -- ----------------------------------------------------------------
  -- 2. 店・商品・延滞区分で集計
  --    元金残高は当日の残高を外部結合（無ければ 0）
  -- ----------------------------------------------------------------
  INSERT INTO MRT_DELINQ_SUMMARY_D (
         BASE_DATE
       , BRANCH_CD
       , PRODUCT_CD
       , DELINQ_CLASS
       , LOAN_CNT
       , UNPAID_PRINCIPAL
       , UNPAID_INTEREST
       , PRINCIPAL_BAL
       , INS_PROC_DATE
       , UPD_PROC_DATE
       , INS_RUN_ID
       , UPD_TS
  )
  SELECT v_proc_date
       , d.BRANCH_CD
       , d.PRODUCT_CD
       , d.DELINQ_CLASS
       , COUNT(*)
       , SUM(d.UNPAID_PRINCIPAL)
       , SUM(d.UNPAID_INTEREST)
       , SUM(NVL(b.PRINCIPAL_BAL, 0))
       , v_proc_date
       , v_proc_date
       , v_run_id
       , SYSTIMESTAMP
    FROM DWH_DELINQUENCY_DAILY d
    LEFT JOIN DWH_LOAN_BALANCE_DAILY b
      ON b.BASE_DATE = v_proc_date
     AND b.LOAN_NO   = d.LOAN_NO
   WHERE d.BASE_DATE = v_proc_date
   GROUP BY d.BRANCH_CD
          , d.PRODUCT_CD
          , d.DELINQ_CLASS;

  v_out_cnt := SQL%ROWCOUNT;

  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_MRT_DELINQ_SUMMARY_D;
/
