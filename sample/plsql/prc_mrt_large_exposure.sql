SET DEFINE OFF
CREATE OR REPLACE PROCEDURE PRC_MRT_LARGE_EXPOSURE (
  p_job_id IN VARCHAR2
)
IS
  -- ==================================================================
  -- プログラムID : PRC_MRT_LARGE_EXPOSURE
  -- 名称         : 大口与信集計
  -- 周期         : 月次（JN_M03_MRT_MONTHLY/M03_040）
  -- 概要         : 与信グループごとに月末の貸出残高（元金残高＋未収利息）を
  --                合計し、保証会社保証の充当額を控除して与信額を求める。
  --                与信額の自己資本に対する比率（%）も求める。
  -- 入力         : DWH_LOAN_MONTH_END、DWH_CREDIT_GROUP、DWH_COLLATERAL_ALLOC
  -- 出力         : MRT_LARGE_EXPOSURE_M
  -- パラメータ   : CTL_PARAM REPORT / CAPITAL_AMT（自己資本額・円）
  -- 更新履歴     :
  --   2021-05-06  新規作成
  --   2022-12-01  保証会社保証の控除を保全配分の結果から取るよう変更
  -- ==================================================================
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_MRT_LARGE_EXPOSURE';

  v_run_id      NUMBER;
  v_proc_date   DATE;
  v_base_month  DATE;
  v_capital_amt NUMBER;
  v_in_cnt      NUMBER := 0;
  v_out_cnt     NUMBER := 0;
BEGIN
  v_run_id     := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date  := PKG_CTL_COMMON.GET_PROC_DATE;
  v_base_month := PKG_CTL_COMMON.GET_PROC_MONTH;

  -- 自己資本額
  v_capital_amt := TO_NUMBER(PKG_CTL_COMMON.GET_PARAM('REPORT', 'CAPITAL_AMT'));

  -- ----------------------------------------------------------------
  -- 1. 対象月の行を削除
  -- ----------------------------------------------------------------
  DELETE FROM MRT_LARGE_EXPOSURE_M le
   WHERE le.BASE_MONTH = v_base_month;

  -- 入力件数（対象月の月末残高）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM DWH_LOAN_MONTH_END me
   WHERE me.BASE_MONTH = v_base_month;

  -- ----------------------------------------------------------------
  -- 2. グループごとに貸出残高・保証額を合計し、与信額と比率を求める
  -- ----------------------------------------------------------------
  INSERT INTO MRT_LARGE_EXPOSURE_M (
         BASE_MONTH
       , GROUP_CD
       , CUST_CNT
       , LOAN_BAL
       , GUARANTEE_BAL
       , EXPOSURE_AMT
       , CAPITAL_RATIO
       , INS_PROC_DATE
       , UPD_PROC_DATE
       , INS_RUN_ID
       , UPD_TS
  )
  WITH grt AS (
    -- 貸出ごとの保証会社保証の充当額
    SELECT ca.LOAN_NO         AS loan_no
         , SUM(ca.ALLOC_AMT)  AS guarantee_amt
      FROM DWH_COLLATERAL_ALLOC ca
     WHERE ca.BASE_MONTH = v_base_month
       AND ca.ALLOC_KBN  = '2'
     GROUP BY ca.LOAN_NO
  ),
  grp AS (
    -- グループ構成先の貸出を集計
    SELECT g.GROUP_CD                                 AS group_cd
         , COUNT(DISTINCT m.CUST_NO)                  AS cust_cnt
         , SUM(m.PRINCIPAL_BAL + m.ACCRUED_INT)       AS loan_bal
         , SUM(NVL(gr.guarantee_amt, 0))              AS guarantee_bal
      FROM DWH_LOAN_MONTH_END m
      JOIN DWH_CREDIT_GROUP g
        ON g.CUST_NO = m.CUST_NO
      LEFT JOIN grt gr
        ON gr.loan_no = m.LOAN_NO
     WHERE m.BASE_MONTH = v_base_month
     GROUP BY g.GROUP_CD
  )
  SELECT v_base_month
       , gp.group_cd
       , gp.cust_cnt
       , gp.loan_bal
       , gp.guarantee_bal
       , gp.loan_bal - gp.guarantee_bal
       , ROUND((gp.loan_bal - gp.guarantee_bal) / v_capital_amt * 100, 4)
       , v_proc_date
       , v_proc_date
       , v_run_id
       , SYSTIMESTAMP
    FROM grp gp;

  v_out_cnt := SQL%ROWCOUNT;

  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_MRT_LARGE_EXPOSURE;
/
