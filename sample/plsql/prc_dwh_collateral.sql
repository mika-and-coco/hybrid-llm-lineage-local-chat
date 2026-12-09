SET DEFINE OFF
-- ====================================================================
-- プログラムID : PRC_DWH_COLLATERAL
-- 名称         : 担保統合
-- 概要         : 担保（STG_LN_COLLATERAL、毎日全件）を DWH_COLLATERAL に
--                最新状態で反映する。全件ファイルなので、STG に無い担保
--                （解除済み）は削除する。
-- 入力         : STG_LN_COLLATERAL
-- 出力         : DWH_COLLATERAL
-- 呼び出し     : JN_D06_DWH_LOAN/D06_050
-- 備考         : 評価額・先順位債権額は円、順位は数値に変換する。
-- 更新履歴
--   2021-04-01  初版
--   2022-12-05  当日分が 0 件のときに止めるよう修正
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_DWH_COLLATERAL (
  p_job_id IN VARCHAR2
)
IS
  c_program_id CONSTANT VARCHAR2(30) := 'PRC_DWH_COLLATERAL';
  v_run_id     NUMBER;
  v_proc_date  DATE;
  v_in_cnt     NUMBER := 0;
  v_merge_cnt  NUMBER := 0;
  v_del_cnt    NUMBER := 0;
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  --
  -- 当日の受信が無いまま全件削除しないよう、件数を確かめる
  --
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM STG_LN_COLLATERAL
   WHERE PROC_DATE = v_proc_date;
  IF v_in_cnt = 0 THEN
    RAISE_APPLICATION_ERROR(-20132, 'STG_LN_COLLATERAL に当日分がありません');
  END IF;
  --
  -- 1. 担保番号で反映する
  --
  MERGE INTO DWH_COLLATERAL t
  USING (
    SELECT c.COLLATERAL_NO,
           c.LOAN_NO,
           c.CUST_NO,
           c.COLLATERAL_TYPE_CD,
           TO_NUMBER(c.APPRAISAL_AMT)            AS APPRAISAL_AMT,
           TO_DATE(c.APPRAISAL_YMD, 'YYYYMMDD')  AS APPRAISAL_DATE,
           TO_NUMBER(c.PRIORITY_RANK)            AS PRIORITY_RANK,
           TO_NUMBER(c.SENIOR_CLAIM_AMT)         AS SENIOR_CLAIM_AMT,
           c.LOCATION
      FROM STG_LN_COLLATERAL c
     WHERE c.PROC_DATE = v_proc_date
  ) s
  ON (t.COLLATERAL_NO = s.COLLATERAL_NO)
  WHEN MATCHED THEN UPDATE
     SET t.LOAN_NO            = s.LOAN_NO,
         t.CUST_NO            = s.CUST_NO,
         t.COLLATERAL_TYPE_CD = s.COLLATERAL_TYPE_CD,
         t.APPRAISAL_AMT      = s.APPRAISAL_AMT,
         t.APPRAISAL_DATE     = s.APPRAISAL_DATE,
         t.PRIORITY_RANK      = s.PRIORITY_RANK,
         t.SENIOR_CLAIM_AMT   = s.SENIOR_CLAIM_AMT,
         t.LOCATION           = s.LOCATION,
         t.UPD_PROC_DATE      = v_proc_date,
         t.UPD_TS             = SYSTIMESTAMP
  WHEN NOT MATCHED THEN INSERT (
         COLLATERAL_NO, LOAN_NO, CUST_NO, COLLATERAL_TYPE_CD, APPRAISAL_AMT,
         APPRAISAL_DATE, PRIORITY_RANK, SENIOR_CLAIM_AMT, LOCATION,
         INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS
       ) VALUES (
         s.COLLATERAL_NO, s.LOAN_NO, s.CUST_NO, s.COLLATERAL_TYPE_CD, s.APPRAISAL_AMT,
         s.APPRAISAL_DATE, s.PRIORITY_RANK, s.SENIOR_CLAIM_AMT, s.LOCATION,
         v_proc_date, v_proc_date, v_run_id, SYSTIMESTAMP
       );
  v_merge_cnt := SQL%ROWCOUNT;
  --
  -- 2. STG に無くなった担保（解除済み）を削除する
  --
  DELETE FROM DWH_COLLATERAL t
   WHERE NOT EXISTS (SELECT 1
                       FROM STG_LN_COLLATERAL c
                      WHERE c.PROC_DATE     = v_proc_date
                        AND c.COLLATERAL_NO = t.COLLATERAL_NO);
  v_del_cnt := SQL%ROWCOUNT;
  COMMIT;
  PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'I', 'COL001',
    '担保を反映しました（反映 ' || v_merge_cnt || ' 件、削除 ' || v_del_cnt || ' 件）', NULL);
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_merge_cnt + v_del_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_DWH_COLLATERAL;
/
SHOW ERRORS
