SET DEFINE OFF
-- ====================================================================
-- プログラムID : PRC_DWH_LOAN_BALANCE
-- 名称         : 貸出残高日次反映
-- 概要         : 貸出残高（STG_LN_BALANCE）から作業表に当日分の残高を作り、
--                貸出残高日次の当日パーティションと交換する。
-- 入力         : STG_LN_BALANCE
-- 出力         : DWH_LOAN_BALANCE_WK、DWH_LOAN_BALANCE_DAILY
-- 呼び出し     : JN_D06_DWH_LOAN/D06_020
-- 備考         : パーティション交換なので、再実行しても当日分が入れ替わる
--                だけで二重にはならない。交換の DDL で暗黙にコミットされる。
-- 更新履歴
--   2021-04-01  初版
--   2022-05-09  INSERT … SELECT からパーティション交換方式に変更
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_DWH_LOAN_BALANCE (
  p_job_id IN VARCHAR2
)
IS
  c_program_id CONSTANT VARCHAR2(30) := 'PRC_DWH_LOAN_BALANCE';
  c_daily_tab  CONSTANT VARCHAR2(30) := 'DWH_LOAN_BALANCE_DAILY';
  c_work_tab   CONSTANT VARCHAR2(30) := 'DWH_LOAN_BALANCE_WK';
  v_run_id     NUMBER;
  v_proc_date  DATE;
  v_in_cnt     NUMBER := 0;
  v_out_cnt    NUMBER := 0;
  v_diff_cnt   NUMBER := 0;
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  --
  -- 1. 作業表を空にする
  --
  EXECUTE IMMEDIATE 'TRUNCATE TABLE DWH_LOAN_BALANCE_WK';
  --
  -- 基準日が処理日と違う行があれば止める（前日のファイルの取り違えなど）
  --
  SELECT COUNT(*),
         SUM(CASE WHEN BASE_YMD = TO_CHAR(v_proc_date, 'YYYYMMDD') THEN 0 ELSE 1 END)
    INTO v_in_cnt, v_diff_cnt
    FROM STG_LN_BALANCE
   WHERE PROC_DATE = v_proc_date;
  IF v_diff_cnt > 0 THEN
    RAISE_APPLICATION_ERROR(-20111,
      '貸出残高の基準日が処理日と一致しません（' || v_diff_cnt || ' 件）');
  END IF;
  --
  -- 2. 作業表に当日分の残高を作る
  --
  INSERT /*+ APPEND */ INTO DWH_LOAN_BALANCE_WK (
    BASE_DATE, LOAN_NO, PRINCIPAL_BAL, ACCRUED_INT, LAST_REPAY_DATE, NEXT_DUE_DATE,
    INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS
  )
  SELECT TO_DATE(b.BASE_YMD, 'YYYYMMDD'),
         b.LOAN_NO,
         NVL(TO_NUMBER(b.PRINCIPAL_BAL), 0),
         NVL(TO_NUMBER(b.ACCRUED_INT), 0),
         TO_DATE(b.LAST_REPAY_YMD, 'YYYYMMDD'),
         TO_DATE(b.NEXT_DUE_YMD, 'YYYYMMDD'),
         v_proc_date,
         v_proc_date,
         v_run_id,
         SYSTIMESTAMP
    FROM STG_LN_BALANCE b
   WHERE b.PROC_DATE = v_proc_date;
  v_out_cnt := SQL%ROWCOUNT;
  COMMIT;
  --
  -- 3. 当日パーティションを確保して作業表と交換する
  --
  PKG_PARTITION_UTIL.ENSURE_PARTITION(c_daily_tab, v_proc_date);
  PKG_PARTITION_UTIL.EXCHANGE_FOR(c_daily_tab, v_proc_date, c_work_tab);
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_DWH_LOAN_BALANCE;
/
SHOW ERRORS
