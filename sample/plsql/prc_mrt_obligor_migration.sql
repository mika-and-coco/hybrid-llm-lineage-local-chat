SET DEFINE OFF
CREATE OR REPLACE PROCEDURE PRC_MRT_OBLIGOR_MIGRATION (
  p_job_id IN VARCHAR2
)
IS
  -- ==================================================================
  -- プログラムID : PRC_MRT_OBLIGOR_MIGRATION
  -- 名称         : 債務者区分遷移集計
  -- 周期         : 月次（JN_M02_RATING/M02_060）
  -- 概要         : 前月と当月の債務者区分の組み合わせごとに、
  --                先数と当月の債権額を数える。
  --                前月に無い先は遷移元 '00'、当月に無い先は遷移先 '99'。
  -- 入力         : DWH_OBLIGOR_RATING、DWH_LOAN_MONTH_END
  -- 出力         : MRT_OBLIGOR_MIGRATION_M
  -- 更新履歴     :
  --   2021-06-01  新規作成
  -- ==================================================================
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_MRT_OBLIGOR_MIGRATION';

  v_run_id      NUMBER;
  v_proc_date   DATE;
  v_base_month  DATE;
  v_prev_month  DATE;
  v_in_cnt      NUMBER := 0;
  v_out_cnt     NUMBER := 0;
BEGIN
  v_run_id     := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date  := PKG_CTL_COMMON.GET_PROC_DATE;
  v_base_month := PKG_CTL_COMMON.GET_PROC_MONTH;
  v_prev_month := ADD_MONTHS(v_base_month, -1);

  -- ----------------------------------------------------------------
  -- 1. 対象月の行を削除
  -- ----------------------------------------------------------------
  DELETE FROM MRT_OBLIGOR_MIGRATION_M mg
   WHERE mg.BASE_MONTH = v_base_month;

  -- 入力件数（前月・当月の債務者区分）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM DWH_OBLIGOR_RATING r
   WHERE r.BASE_MONTH IN (v_prev_month, v_base_month);

  -- ----------------------------------------------------------------
  -- 2. 前月と当月を突き合わせ、遷移ごとに先数・債権額を集計
  -- ----------------------------------------------------------------
  INSERT INTO MRT_OBLIGOR_MIGRATION_M (
         BASE_MONTH
       , FROM_CLASS
       , TO_CLASS
       , CUST_CNT
       , LOAN_BAL
       , INS_PROC_DATE
       , UPD_PROC_DATE
       , INS_RUN_ID
       , UPD_TS
  )
  WITH prev_r AS (
    SELECT r.CUST_NO        AS cust_no
         , r.OBLIGOR_CLASS  AS obligor_cls
      FROM DWH_OBLIGOR_RATING r
     WHERE r.BASE_MONTH = v_prev_month
  ),
  curr_r AS (
    SELECT r.CUST_NO        AS cust_no
         , r.OBLIGOR_CLASS  AS obligor_cls
      FROM DWH_OBLIGOR_RATING r
     WHERE r.BASE_MONTH = v_base_month
  ),
  cust_bal AS (
    -- 当月の債務者ごとの債権額（元金残高＋未収利息）
    SELECT me.CUST_NO                             AS cust_no
         , SUM(me.PRINCIPAL_BAL + me.ACCRUED_INT) AS claim_amt
      FROM DWH_LOAN_MONTH_END me
     WHERE me.BASE_MONTH = v_base_month
     GROUP BY me.CUST_NO
  ),
  pair AS (
    SELECT COALESCE(c.cust_no, p.cust_no)  AS cust_no
         , NVL(p.obligor_cls, '00')        AS from_cls
         , NVL(c.obligor_cls, '99')        AS to_cls
         , c.cust_no                       AS curr_cust_no
      FROM prev_r p
      FULL OUTER JOIN curr_r c
        ON c.cust_no = p.cust_no
  )
  SELECT v_base_month
       , pr.from_cls
       , pr.to_cls
       , COUNT(*)
       , NVL(SUM(lb.claim_amt), 0)
       , v_proc_date
       , v_proc_date
       , v_run_id
       , SYSTIMESTAMP
    FROM pair pr
    LEFT JOIN cust_bal lb
      ON lb.cust_no = pr.curr_cust_no
   GROUP BY pr.from_cls
          , pr.to_cls;

  v_out_cnt := SQL%ROWCOUNT;

  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_MRT_OBLIGOR_MIGRATION;
/
