SET DEFINE OFF
CREATE OR REPLACE PROCEDURE PRC_MRT_LOAN_PORTFOLIO_M (
  p_job_id IN VARCHAR2
)
IS
  -- ==================================================================
  -- プログラムID : PRC_MRT_LOAN_PORTFOLIO_M
  -- 名称         : 貸出ポートフォリオ集計
  -- 周期         : 月次（JN_M03_MRT_MONTHLY/M03_020）
  -- 概要         : 月末残高を店・商品・法人個人別に集計し、
  --                残高加重平均金利と当月の新規実行額を求める。
  -- 入力         : DWH_LOAN_MONTH_END、DWH_LOAN_CONTRACT
  -- 出力         : MRT_LOAN_PORTFOLIO_M
  -- 更新履歴     :
  --   2021-05-06  新規作成
  --   2023-08-01  平均金利を残高加重に変更
  -- ==================================================================
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_MRT_LOAN_PORTFOLIO_M';

  v_run_id      NUMBER;
  v_proc_date   DATE;
  v_base_month  DATE;
  v_in_cnt      NUMBER := 0;
  v_out_cnt     NUMBER := 0;
BEGIN
  v_run_id     := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date  := PKG_CTL_COMMON.GET_PROC_DATE;
  v_base_month := PKG_CTL_COMMON.GET_PROC_MONTH;

  -- ----------------------------------------------------------------
  -- 1. 対象月の行を削除
  -- ----------------------------------------------------------------
  DELETE FROM MRT_LOAN_PORTFOLIO_M p
   WHERE p.BASE_MONTH = v_base_month;

  -- 入力件数（対象月の月末残高）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM DWH_LOAN_MONTH_END me
   WHERE me.BASE_MONTH = v_base_month;

  -- ----------------------------------------------------------------
  -- 2. 店・商品・法人個人別に集計
  --    平均金利 = 残高加重（小数点以下 5 桁で四捨五入）
  --    新規実行額 = 当月新規の貸出の契約金額の合計
  -- ----------------------------------------------------------------
  INSERT INTO MRT_LOAN_PORTFOLIO_M (
         BASE_MONTH
       , BRANCH_CD
       , PRODUCT_CD
       , CORP_INDIV_KBN
       , LOAN_CNT
       , PRINCIPAL_BAL
       , AVG_RATE
       , NEW_LOAN_AMT
       , INS_PROC_DATE
       , UPD_PROC_DATE
       , INS_RUN_ID
       , UPD_TS
  )
  SELECT v_base_month
       , me.BRANCH_CD
       , me.PRODUCT_CD
       , me.CORP_INDIV_KBN
       , COUNT(*)
       , SUM(me.PRINCIPAL_BAL)
       , ROUND(SUM(me.PRINCIPAL_BAL * me.RATE)
               / NULLIF(SUM(me.PRINCIPAL_BAL), 0), 5)
       , NVL(SUM(CASE WHEN me.NEW_LOAN_FLG = '1' THEN lc.CONTRACT_AMT END), 0)
       , v_proc_date
       , v_proc_date
       , v_run_id
       , SYSTIMESTAMP
    FROM DWH_LOAN_MONTH_END me
    LEFT JOIN DWH_LOAN_CONTRACT lc
      ON lc.LOAN_NO = me.LOAN_NO
   WHERE me.BASE_MONTH = v_base_month
   GROUP BY me.BRANCH_CD
          , me.PRODUCT_CD
          , me.CORP_INDIV_KBN;

  v_out_cnt := SQL%ROWCOUNT;

  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_MRT_LOAN_PORTFOLIO_M;
/
