SET DEFINE OFF
CREATE OR REPLACE PROCEDURE PRC_MRT_INDUSTRY_EXPOSURE (
  p_job_id IN VARCHAR2
)
IS
  -- ==================================================================
  -- プログラムID : PRC_MRT_INDUSTRY_EXPOSURE
  -- 名称         : 業種別与信集計
  -- 周期         : 月次（JN_M03_MRT_MONTHLY/M03_030）
  -- 概要         : 月末残高を報告用業種区分・法人個人別に集計する。
  --                業種が無い・マスタに当たらない貸出は '999'（その他）に寄せる。
  -- 入力         : DWH_LOAN_MONTH_END、MST_INDUSTRY
  -- 出力         : MRT_INDUSTRY_EXPOSURE_M
  -- 更新履歴     :
  --   2021-05-06  新規作成
  --   2023-04-03  業種の当たらない貸出を 999 に集計するよう変更
  -- ==================================================================
  c_program_id    CONSTANT VARCHAR2(30) := 'PRC_MRT_INDUSTRY_EXPOSURE';
  c_other_ind_cd  CONSTANT VARCHAR2(3)  := '999';

  v_run_id        NUMBER;
  v_proc_date     DATE;
  v_base_month    DATE;
  v_in_cnt        NUMBER := 0;
  v_out_cnt       NUMBER := 0;
BEGIN
  v_run_id     := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date  := PKG_CTL_COMMON.GET_PROC_DATE;
  v_base_month := PKG_CTL_COMMON.GET_PROC_MONTH;

  -- ----------------------------------------------------------------
  -- 1. 対象月の行を削除
  -- ----------------------------------------------------------------
  DELETE FROM MRT_INDUSTRY_EXPOSURE_M ie
   WHERE ie.BASE_MONTH = v_base_month;

  -- 入力件数（対象月の月末残高）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM DWH_LOAN_MONTH_END me
   WHERE me.BASE_MONTH = v_base_month;

  -- ----------------------------------------------------------------
  -- 2. 報告用業種区分・法人個人別に集計
  -- ----------------------------------------------------------------
  INSERT INTO MRT_INDUSTRY_EXPOSURE_M (
         BASE_MONTH
       , REPORT_INDUSTRY_CD
       , CORP_INDIV_KBN
       , CUST_CNT
       , LOAN_CNT
       , PRINCIPAL_BAL
       , INS_PROC_DATE
       , UPD_PROC_DATE
       , INS_RUN_ID
       , UPD_TS
  )
  SELECT v_base_month
       , NVL(mi.REPORT_INDUSTRY_CD, c_other_ind_cd)
       , me.CORP_INDIV_KBN
       , COUNT(DISTINCT me.CUST_NO)
       , COUNT(*)
       , SUM(me.PRINCIPAL_BAL)
       , v_proc_date
       , v_proc_date
       , v_run_id
       , SYSTIMESTAMP
    FROM DWH_LOAN_MONTH_END me
    LEFT JOIN MST_INDUSTRY mi
      ON mi.INDUSTRY_CD = me.INDUSTRY_CD
   WHERE me.BASE_MONTH = v_base_month
   GROUP BY NVL(mi.REPORT_INDUSTRY_CD, c_other_ind_cd)
          , me.CORP_INDIV_KBN;

  v_out_cnt := SQL%ROWCOUNT;

  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_MRT_INDUSTRY_EXPOSURE;
/
