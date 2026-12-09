SET DEFINE OFF
CREATE OR REPLACE PROCEDURE PRC_MRT_DELINQ_SUMMARY_M (
  p_job_id IN VARCHAR2
)
IS
  -- ==================================================================
  -- プログラムID : PRC_MRT_DELINQ_SUMMARY_M
  -- 名称         : 延滞集計（月次）
  -- 周期         : 月次（JN_M03_MRT_MONTHLY/M03_010）
  -- 概要         : 月末の延滞状況（店・商品・延滞区分ごとの件数・元金残高）と、
  --                当月の延滞発生・解消件数を集計する。
  -- 入力         : DWH_LOAN_MONTH_END、DWH_DELINQ_HISTORY、DWH_LOAN_CONTRACT
  -- 出力         : MRT_DELINQ_SUMMARY_M
  -- 更新履歴     :
  --   2021-05-06  新規作成
  --   2022-07-01  当月の新規延滞・解消件数を追加
  -- ==================================================================
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_MRT_DELINQ_SUMMARY_M';

  v_run_id      NUMBER;
  v_proc_date   DATE;
  v_base_month  DATE;
  v_next_month  DATE;
  v_in_cnt      NUMBER := 0;
  v_out_cnt     NUMBER := 0;
BEGIN
  v_run_id     := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date  := PKG_CTL_COMMON.GET_PROC_DATE;
  v_base_month := PKG_CTL_COMMON.GET_PROC_MONTH;
  v_next_month := ADD_MONTHS(v_base_month, 1);

  -- ----------------------------------------------------------------
  -- 1. 対象月の行を削除
  -- ----------------------------------------------------------------
  DELETE FROM MRT_DELINQ_SUMMARY_M s
   WHERE s.BASE_MONTH = v_base_month;

  -- 入力件数（対象月の月末残高）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM DWH_LOAN_MONTH_END me
   WHERE me.BASE_MONTH = v_base_month;

  -- ----------------------------------------------------------------
  -- 2. 月末の延滞と当月の発生・解消を突き合わせて入れる
  -- ----------------------------------------------------------------
  INSERT INTO MRT_DELINQ_SUMMARY_M (
         BASE_MONTH
       , BRANCH_CD
       , PRODUCT_CD
       , DELINQ_CLASS
       , LOAN_CNT
       , PRINCIPAL_BAL
       , NEW_DELINQ_CNT
       , CURED_CNT
       , INS_PROC_DATE
       , UPD_PROC_DATE
       , INS_RUN_ID
       , UPD_TS
  )
  WITH month_end AS (
    -- 月末時点で延滞している貸出
    SELECT me.BRANCH_CD          AS branch_cd
         , me.PRODUCT_CD         AS product_cd
         , me.DELINQ_CLASS       AS delinq_class
         , COUNT(*)              AS loan_cnt
         , SUM(me.PRINCIPAL_BAL) AS principal_bal
      FROM DWH_LOAN_MONTH_END me
     WHERE me.BASE_MONTH   = v_base_month
       AND me.DELINQ_CLASS <> '0'
     GROUP BY me.BRANCH_CD
            , me.PRODUCT_CD
            , me.DELINQ_CLASS
  ),
  movement AS (
    -- 当月に始まった延滞・当月に解消した延滞（最大延滞区分の行に数える）
    SELECT lc.BRANCH_CD          AS branch_cd
         , lc.PRODUCT_CD         AS product_cd
         , h.MAX_DELINQ_CLASS    AS delinq_class
         , SUM(CASE WHEN h.DELINQ_START_DATE >= v_base_month
                     AND h.DELINQ_START_DATE <  v_next_month THEN 1 ELSE 0 END) AS new_cnt
         , SUM(CASE WHEN h.DELINQ_END_DATE   >= v_base_month
                     AND h.DELINQ_END_DATE   <  v_next_month THEN 1 ELSE 0 END) AS cured_cnt
      FROM DWH_DELINQ_HISTORY h
      JOIN DWH_LOAN_CONTRACT lc
        ON lc.LOAN_NO = h.LOAN_NO
     WHERE (h.DELINQ_START_DATE >= v_base_month AND h.DELINQ_START_DATE < v_next_month)
        OR (h.DELINQ_END_DATE   >= v_base_month AND h.DELINQ_END_DATE   < v_next_month)
     GROUP BY lc.BRANCH_CD
            , lc.PRODUCT_CD
            , h.MAX_DELINQ_CLASS
  )
  SELECT v_base_month
       , COALESCE(e.branch_cd, m.branch_cd)
       , COALESCE(e.product_cd, m.product_cd)
       , COALESCE(e.delinq_class, m.delinq_class)
       , NVL(e.loan_cnt, 0)
       , NVL(e.principal_bal, 0)
       , NVL(m.new_cnt, 0)
       , NVL(m.cured_cnt, 0)
       , v_proc_date
       , v_proc_date
       , v_run_id
       , SYSTIMESTAMP
    FROM month_end e
    FULL OUTER JOIN movement m
      ON m.branch_cd    = e.branch_cd
     AND m.product_cd   = e.product_cd
     AND m.delinq_class = e.delinq_class;

  v_out_cnt := SQL%ROWCOUNT;

  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_MRT_DELINQ_SUMMARY_M;
/
