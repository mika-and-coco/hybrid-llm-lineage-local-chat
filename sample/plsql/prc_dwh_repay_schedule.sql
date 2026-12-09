SET DEFINE OFF
-- ====================================================================
-- プログラムID : PRC_DWH_REPAY_SCHEDULE
-- 名称         : 返済予定反映・未収額計算
-- 概要         : 返済予定（STG_LN_REPAY_SCHED、前後 3 か月分）を反映し、
--                返済実績の合計から回次ごとの入金済額・未収額・完済フラグを
--                求める。
-- 入力         : STG_LN_REPAY_SCHED、DWH_REPAY_RESULT
-- 出力         : DWH_REPAY_SCHEDULE
-- 呼び出し     : JN_D06_DWH_LOAN/D06_040
-- 備考         : 入金済額・未収額は約定日が処理日 + 31 日以内の回だけ計算し直す。
--                未収額は PKG_DELINQ_CALC が延滞の判定に使う。
-- 更新履歴
--   2021-04-01  初版
--   2022-09-12  入金済額の再計算を約定日が近い回に限定（処理時間短縮）
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_DWH_REPAY_SCHEDULE (
  p_job_id IN VARCHAR2
)
IS
  c_program_id CONSTANT VARCHAR2(30) := 'PRC_DWH_REPAY_SCHEDULE';
  v_run_id     NUMBER;
  v_proc_date  DATE;
  v_in_cnt     NUMBER := 0;
  v_sched_cnt  NUMBER := 0;
  v_paid_cnt   NUMBER := 0;
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM STG_LN_REPAY_SCHED
   WHERE PROC_DATE = v_proc_date;
  --
  -- 1. 返済予定（約定日・約定元金・約定利息）を反映する
  --
  MERGE INTO DWH_REPAY_SCHEDULE t
  USING (
    SELECT p.LOAN_NO,
           TO_NUMBER(p.SCHED_NO)                  AS SCHED_NO,
           TO_DATE(p.DUE_YMD, 'YYYYMMDD')         AS DUE_DATE,
           NVL(TO_NUMBER(p.SCHED_PRINCIPAL), 0)   AS SCHED_PRINCIPAL,
           NVL(TO_NUMBER(p.SCHED_INTEREST), 0)    AS SCHED_INTEREST
      FROM STG_LN_REPAY_SCHED p
     WHERE p.PROC_DATE = v_proc_date
  ) s
  ON (t.LOAN_NO = s.LOAN_NO AND t.SCHED_NO = s.SCHED_NO)
  WHEN MATCHED THEN UPDATE
     SET t.DUE_DATE        = s.DUE_DATE,
         t.SCHED_PRINCIPAL = s.SCHED_PRINCIPAL,
         t.SCHED_INTEREST  = s.SCHED_INTEREST,
         t.UPD_PROC_DATE   = v_proc_date,
         t.UPD_TS          = SYSTIMESTAMP
  WHEN NOT MATCHED THEN INSERT (
         LOAN_NO, SCHED_NO, DUE_DATE, SCHED_PRINCIPAL, SCHED_INTEREST,
         PAID_PRINCIPAL, PAID_INTEREST, UNPAID_AMT, FULLY_PAID_FLG,
         INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS
       ) VALUES (
         s.LOAN_NO, s.SCHED_NO, s.DUE_DATE, s.SCHED_PRINCIPAL, s.SCHED_INTEREST,
         NULL, NULL, NULL, NULL,
         v_proc_date, v_proc_date, v_run_id, SYSTIMESTAMP
       );
  v_sched_cnt := SQL%ROWCOUNT;
  --
  -- 2-3. 返済実績の合計から入金済額・未収額・完済フラグを求める
  --
  MERGE INTO DWH_REPAY_SCHEDULE s
  USING (
    SELECT sc.LOAN_NO,
           sc.SCHED_NO,
           r.PAID_P,
           r.PAID_I,
           (sc.SCHED_PRINCIPAL + sc.SCHED_INTEREST) - (r.PAID_P + r.PAID_I) AS UNPAID
      FROM DWH_REPAY_SCHEDULE sc
      LEFT JOIN (SELECT rr.LOAN_NO,
                        rr.SCHED_NO,
                        SUM(rr.PAY_PRINCIPAL) AS PAID_P,
                        SUM(rr.PAY_INTEREST)  AS PAID_I
                   FROM DWH_REPAY_RESULT rr
                  GROUP BY rr.LOAN_NO, rr.SCHED_NO) r
        ON r.LOAN_NO  = sc.LOAN_NO
       AND r.SCHED_NO = sc.SCHED_NO
     WHERE sc.DUE_DATE <= v_proc_date + 31
  ) x
  ON (s.LOAN_NO = x.LOAN_NO AND s.SCHED_NO = x.SCHED_NO)
  WHEN MATCHED THEN UPDATE
     SET s.PAID_PRINCIPAL = x.PAID_P,
         s.PAID_INTEREST  = x.PAID_I,
         s.UNPAID_AMT     = x.UNPAID,
         s.FULLY_PAID_FLG = CASE WHEN x.UNPAID <= 0 THEN '1' ELSE '0' END,
         s.UPD_PROC_DATE  = v_proc_date,
         s.UPD_TS         = SYSTIMESTAMP;
  v_paid_cnt := SQL%ROWCOUNT;
  COMMIT;
  PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'I', 'RPS001',
    '返済予定を反映しました（予定 ' || v_sched_cnt || ' 件、入金済額の再計算 ' || v_paid_cnt || ' 件）',
    NULL);
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_sched_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_DWH_REPAY_SCHEDULE;
/
SHOW ERRORS
