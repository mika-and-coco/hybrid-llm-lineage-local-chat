SET DEFINE OFF
CREATE OR REPLACE PROCEDURE PRC_MRT_BRANCH_KPI (
  p_job_id IN VARCHAR2
)
IS
  -- ==================================================================
  -- プログラムID : PRC_MRT_BRANCH_KPI
  -- 名称         : 店別KPI集計
  -- 周期         : 月次（JN_M03_MRT_MONTHLY/M03_050）
  -- 概要         : 店ごとの貸出件数・貸出残高・延滞件数・延滞率・
  --                当月新規実行額・月末預金残高を集計する。
  -- 入力         : DWH_LOAN_MONTH_END、DWH_DEPOSIT_BALANCE、DWH_LOAN_CONTRACT
  -- 出力         : MRT_BRANCH_KPI_M
  -- 更新履歴     :
  --   2021-06-01  新規作成
  --   2023-10-02  預金残高を月末営業日の残高に統一
  -- ==================================================================
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_MRT_BRANCH_KPI';

  v_run_id      NUMBER;
  v_proc_date   DATE;
  v_base_month  DATE;
  v_next_month  DATE;
  v_dep_date    DATE;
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
  DELETE FROM MRT_BRANCH_KPI_M k
   WHERE k.BASE_MONTH = v_base_month;

  -- 月末営業日（対象月の預金残高の最終基準日）
  SELECT MAX(db.BASE_DATE)
    INTO v_dep_date
    FROM DWH_DEPOSIT_BALANCE db
   WHERE db.BASE_DATE >= v_base_month
     AND db.BASE_DATE <  v_next_month;

  -- 入力件数（対象月の月末残高）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM DWH_LOAN_MONTH_END me
   WHERE me.BASE_MONTH = v_base_month;

  -- ----------------------------------------------------------------
  -- 2. 貸出・新規実行・預金を店番で突き合わせて入れる
  -- ----------------------------------------------------------------
  INSERT INTO MRT_BRANCH_KPI_M (
         BASE_MONTH
       , BRANCH_CD
       , LOAN_CNT
       , LOAN_BAL
       , DELINQ_CNT
       , DELINQ_RATE
       , NEW_LOAN_AMT
       , DEPOSIT_BAL
       , INS_PROC_DATE
       , UPD_PROC_DATE
       , INS_RUN_ID
       , UPD_TS
  )
  WITH loan AS (
    -- 月末の貸出件数・残高・延滞件数
    SELECT me.BRANCH_CD                                          AS branch_cd
         , COUNT(*)                                              AS loan_cnt
         , SUM(me.PRINCIPAL_BAL)                                 AS loan_bal
         , SUM(CASE WHEN me.DELINQ_CLASS <> '0' THEN 1 ELSE 0 END) AS delinq_cnt
      FROM DWH_LOAN_MONTH_END me
     WHERE me.BASE_MONTH = v_base_month
     GROUP BY me.BRANCH_CD
  ),
  new_loan AS (
    -- 当月に契約した貸出の契約金額
    SELECT lc.BRANCH_CD                AS branch_cd
         , SUM(lc.CONTRACT_AMT)        AS new_loan_amt
      FROM DWH_LOAN_CONTRACT lc
     WHERE lc.CONTRACT_DATE >= v_base_month
       AND lc.CONTRACT_DATE <  v_next_month
     GROUP BY lc.BRANCH_CD
  ),
  deposit AS (
    -- 月末営業日の預金残高
    SELECT db.BRANCH_CD                AS branch_cd
         , SUM(db.BALANCE)             AS deposit_bal
      FROM DWH_DEPOSIT_BALANCE db
     WHERE db.BASE_DATE = v_dep_date
     GROUP BY db.BRANCH_CD
  ),
  merged AS (
    SELECT COALESCE(l.branch_cd, n.branch_cd, d.branch_cd)  AS branch_cd
         , NVL(l.loan_cnt, 0)                               AS loan_cnt
         , NVL(l.loan_bal, 0)                               AS loan_bal
         , NVL(l.delinq_cnt, 0)                             AS delinq_cnt
         , NVL(n.new_loan_amt, 0)                           AS new_loan_amt
         , NVL(d.deposit_bal, 0)                            AS deposit_bal
      FROM loan l
      FULL OUTER JOIN new_loan n
        ON n.branch_cd = l.branch_cd
      FULL OUTER JOIN deposit d
        ON d.branch_cd = COALESCE(l.branch_cd, n.branch_cd)
  )
  SELECT v_base_month
       , mg.branch_cd
       , mg.loan_cnt
       , mg.loan_bal
       , mg.delinq_cnt
       , NVL(ROUND(mg.delinq_cnt / NULLIF(mg.loan_cnt, 0) * 100, 4), 0)
       , mg.new_loan_amt
       , mg.deposit_bal
       , v_proc_date
       , v_proc_date
       , v_run_id
       , SYSTIMESTAMP
    FROM merged mg;

  v_out_cnt := SQL%ROWCOUNT;

  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_MRT_BRANCH_KPI;
/
