SET DEFINE OFF
-- ====================================================================
-- プログラムID : PRC_DWH_REPAY_RESULT
-- 名称         : 返済実績蓄積
-- 概要         : 当日分の返済実績（STG_LN_REPAY_RESULT）を型変換して
--                DWH_REPAY_RESULT に蓄積する。
-- 入力         : STG_LN_REPAY_RESULT
-- 出力         : DWH_REPAY_RESULT
-- 呼び出し     : JN_D06_DWH_LOAN/D06_030
-- 備考         : 入金額が空欄の項目は 0 円とする。
--                後続の PRC_DWH_REPAY_SCHEDULE が回次ごとの入金済額を集計する。
-- 更新履歴
--   2021-04-01  初版
--   2023-07-03  入金損害金を追加
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_DWH_REPAY_RESULT (
  p_job_id IN VARCHAR2
)
IS
  c_program_id CONSTANT VARCHAR2(30) := 'PRC_DWH_REPAY_RESULT';
  v_run_id     NUMBER;
  v_proc_date  DATE;
  v_in_cnt     NUMBER := 0;
  v_out_cnt    NUMBER := 0;
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM STG_LN_REPAY_RESULT
   WHERE PROC_DATE = v_proc_date;
  --
  -- 当日分の返済実績を蓄積する
  --
  INSERT INTO DWH_REPAY_RESULT (
    PAY_DATE, LOAN_NO, SCHED_NO, TXN_SEQ, PAY_PRINCIPAL, PAY_INTEREST, PAY_PENALTY,
    PAY_ACC_NO, PROC_DATE, INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS
  )
  SELECT TO_DATE(r.PAY_YMD, 'YYYYMMDD'),
         r.LOAN_NO,
         TO_NUMBER(r.SCHED_NO),
         r.TXN_SEQ,
         NVL(TO_NUMBER(r.PAY_PRINCIPAL), 0),
         NVL(TO_NUMBER(r.PAY_INTEREST), 0),
         NVL(TO_NUMBER(r.PAY_PENALTY), 0),
         r.PAY_ACC_NO,
         v_proc_date,
         v_proc_date,
         v_proc_date,
         v_run_id,
         SYSTIMESTAMP
    FROM STG_LN_REPAY_RESULT r
   WHERE r.PROC_DATE = v_proc_date;
  v_out_cnt := SQL%ROWCOUNT;
  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_DWH_REPAY_RESULT;
/
SHOW ERRORS
