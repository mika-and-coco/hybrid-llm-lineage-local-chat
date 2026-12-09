SET DEFINE OFF
CREATE OR REPLACE PACKAGE PKG_DELINQ_CALC
IS
  -- ==================================================================
  -- プログラムID : PKG_DELINQ_CALC
  -- 名称         : 延滞日数・延滞区分計算
  -- 周期         : 日次（JN_D08_DELINQ/D08_010）
  -- 概要         : 返済予定の未収から、貸出ごとの延滞日数・延滞月数・
  --                延滞区分・三月以上延滞フラグを求め、
  --                DWH_DELINQUENCY_DAILY の当日パーティションに入れる。
  -- 入力         : DWH_REPAY_SCHEDULE、DWH_LOAN_CONTRACT、MST_DELINQ_CLASS
  -- 出力         : DWH_DELINQUENCY_DAILY
  -- 更新履歴     :
  --   2021-04-01  新規作成
  --   2022-10-17  延滞区分をマスタ（MST_DELINQ_CLASS）の範囲で決めるよう変更
  --   2024-06-03  当日パーティションの確保を共通部品に移行
  -- ==================================================================

  -- 入口
  PROCEDURE RUN(p_job_id IN VARCHAR2);

END PKG_DELINQ_CALC;
/

CREATE OR REPLACE PACKAGE BODY PKG_DELINQ_CALC
IS

  c_program_id  CONSTANT VARCHAR2(30) := 'PKG_DELINQ_CALC';
  c_table_name  CONSTANT VARCHAR2(30) := 'DWH_DELINQUENCY_DAILY';

  -- ------------------------------------------------------------------
  -- 当日パーティションの準備（確保して空にする）
  -- ------------------------------------------------------------------
  PROCEDURE PREPARE_PARTITION(p_proc_date IN DATE)
  IS
  BEGIN
    PKG_PARTITION_UTIL.ENSURE_PARTITION(c_table_name, p_proc_date);
    PKG_PARTITION_UTIL.TRUNCATE_FOR(c_table_name, p_proc_date);
  END PREPARE_PARTITION;

  -- ------------------------------------------------------------------
  -- 延滞状況の作成
  --   未収の回を貸出ごとにまとめ、契約・延滞区分マスタと結合して入れる
  -- ------------------------------------------------------------------
  PROCEDURE CALC_DELINQUENCY(
    p_proc_date IN  DATE,
    p_run_id    IN  NUMBER,
    p_out_cnt   OUT NUMBER
  )
  IS
  BEGIN
    INSERT INTO DWH_DELINQUENCY_DAILY (
           BASE_DATE
         , LOAN_NO
         , CUST_NO
         , BRANCH_CD
         , PRODUCT_CD
         , OLDEST_DUE_DATE
         , DELINQ_DAYS
         , DELINQ_MONTHS
         , DELINQ_CLASS
         , UNPAID_PRINCIPAL
         , UNPAID_INTEREST
         , DELINQ_3M_FLG
         , INS_PROC_DATE
         , UPD_PROC_DATE
         , INS_RUN_ID
         , UPD_TS
    )
    WITH unpaid AS (
      -- 約定日を過ぎて未収が残る回を貸出ごとにまとめる
      SELECT s.LOAN_NO                                          AS loan_no
           , MIN(s.DUE_DATE)                                    AS oldest_due
           , SUM(s.SCHED_PRINCIPAL - NVL(s.PAID_PRINCIPAL, 0))  AS unpaid_prin
           , SUM(s.SCHED_INTEREST  - NVL(s.PAID_INTEREST, 0))   AS unpaid_int
        FROM DWH_REPAY_SCHEDULE s
       WHERE s.DUE_DATE   < p_proc_date
         AND s.UNPAID_AMT > 0
       GROUP BY s.LOAN_NO
    ),
    calc AS (
      -- 実行中の契約に結び付け、延滞日数・月数を求める
      SELECT u.loan_no
           , lc.CUST_NO                                         AS cust_no_src
           , lc.BRANCH_CD                                       AS branch_cd_src
           , lc.PRODUCT_CD                                      AS product_cd_src
           , u.oldest_due
           , u.unpaid_prin
           , u.unpaid_int
           , p_proc_date - u.oldest_due                         AS delinq_days_calc
           , TRUNC((p_proc_date - u.oldest_due) / 30)           AS delinq_months_calc
        FROM unpaid u
        JOIN DWH_LOAN_CONTRACT lc
          ON lc.LOAN_NO   = u.loan_no
         AND lc.STATUS_CD = '10'
    )
    SELECT p_proc_date
         , c.loan_no
         , c.cust_no_src
         , c.branch_cd_src
         , c.product_cd_src
         , c.oldest_due
         , c.delinq_days_calc
         , c.delinq_months_calc
         , dc.DELINQ_CLASS
         , c.unpaid_prin
         , c.unpaid_int
         , CASE WHEN c.delinq_days_calc >= 90 THEN '1' ELSE '0' END
         , p_proc_date
         , p_proc_date
         , p_run_id
         , SYSTIMESTAMP
      FROM calc c
      JOIN MST_DELINQ_CLASS dc
        ON c.delinq_months_calc >= dc.FROM_MONTHS
       AND (dc.TO_MONTHS IS NULL OR c.delinq_months_calc < dc.TO_MONTHS);

    p_out_cnt := SQL%ROWCOUNT;
  END CALC_DELINQUENCY;

  -- ------------------------------------------------------------------
  -- 入口
  -- ------------------------------------------------------------------
  PROCEDURE RUN(p_job_id IN VARCHAR2)
  IS
    v_run_id     NUMBER;
    v_proc_date  DATE;
    v_in_cnt     NUMBER := 0;
    v_out_cnt    NUMBER := 0;
  BEGIN
    v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
    v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;

    -- 1. 当日パーティションを確保して空にする
    PREPARE_PARTITION(v_proc_date);

    -- 2. 入力件数（約定日を過ぎた未収の回の数）
    SELECT COUNT(*)
      INTO v_in_cnt
      FROM DWH_REPAY_SCHEDULE s
     WHERE s.DUE_DATE   < v_proc_date
       AND s.UNPAID_AMT > 0;

    -- 3. 延滞状況を作成
    CALC_DELINQUENCY(v_proc_date, v_run_id, v_out_cnt);

    COMMIT;
    PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
      RAISE;
  END RUN;

END PKG_DELINQ_CALC;
/
