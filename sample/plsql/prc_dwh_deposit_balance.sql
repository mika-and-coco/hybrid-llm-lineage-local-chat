SET DEFINE OFF
-- ====================================================================
-- プログラムID : PRC_DWH_DEPOSIT_BALANCE
-- 名称         : 預金残高日次反映
-- 概要         : 当日分の預金残高（STG_ACC_BALANCE、毎日全件）を
--                預金残高日次 DWH_DEPOSIT_BALANCE の当日パーティションに入れる。
-- 入力         : STG_ACC_BALANCE
-- 出力         : DWH_DEPOSIT_BALANCE
-- 呼び出し     : JN_D07_DWH_ACC/D07_010
-- 備考         : 解約済み（解約日あり）の口座は入れない。
--                当日パーティションを切り捨ててから入れるので再実行できる。
-- 更新履歴
--   2021-04-01  初版
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_DWH_DEPOSIT_BALANCE (
  p_job_id IN VARCHAR2
)
IS
  c_program_id CONSTANT VARCHAR2(30) := 'PRC_DWH_DEPOSIT_BALANCE';
  c_table_name CONSTANT VARCHAR2(30) := 'DWH_DEPOSIT_BALANCE';
  v_run_id     NUMBER;
  v_proc_date  DATE;
  v_in_cnt     NUMBER := 0;
  v_out_cnt    NUMBER := 0;
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM STG_ACC_BALANCE
   WHERE PROC_DATE = v_proc_date;
  --
  -- 1. 当日パーティションを確保して切り捨てる
  --
  PKG_PARTITION_UTIL.ENSURE_PARTITION(c_table_name, v_proc_date);
  PKG_PARTITION_UTIL.TRUNCATE_FOR(c_table_name, v_proc_date);
  --
  -- 2. 当日分の残高を入れる（解約済みの口座を除く）
  --
  INSERT /*+ APPEND */ INTO DWH_DEPOSIT_BALANCE (
    BASE_DATE, ACC_NO, BRANCH_CD, SUBJECT_CD, CUST_NO, BALANCE, DORMANT_FLG,
    INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS
  )
  SELECT v_proc_date,
         b.ACC_NO,
         b.BRANCH_CD,
         b.SUBJECT_CD,
         b.CUST_NO,
         NVL(TO_NUMBER(b.BALANCE), 0),
         b.DORMANT_FLG,
         v_proc_date,
         v_proc_date,
         v_run_id,
         SYSTIMESTAMP
    FROM STG_ACC_BALANCE b
   WHERE b.PROC_DATE = v_proc_date
     AND b.CLOSE_YMD IS NULL;
  v_out_cnt := SQL%ROWCOUNT;
  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_DWH_DEPOSIT_BALANCE;
/
SHOW ERRORS
