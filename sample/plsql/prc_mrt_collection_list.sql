SET DEFINE OFF
CREATE OR REPLACE PROCEDURE PRC_MRT_COLLECTION_LIST (
  p_job_id IN VARCHAR2
)
IS
  -- ==================================================================
  -- プログラムID : PRC_MRT_COLLECTION_LIST
  -- 名称         : 督促対象抽出
  -- 周期         : 日次（JN_D09_MRT_DAILY/D09_030）
  -- 概要         : 当日の延滞状況から督促対象を抽出し、督促段階と
  --                引落口座・引落口座の当日残高を付ける（当日分だけ持つ）。
  -- 入力         : DWH_DELINQUENCY_DAILY、DWH_REPAY_RESULT、DWH_DEPOSIT_BALANCE
  -- 出力         : MRT_COLLECTION_LIST
  -- パラメータ   : CTL_PARAM COLLECTION / STAGE2_DAYS・STAGE3_DAYS・STAGE4_DAYS
  -- 更新履歴     :
  --   2021-04-01  新規作成
  --   2022-06-01  督促段階の境界日数をパラメータ化
  --   2024-02-01  引落口座の検索を直近 13 か月の返済実績に限定
  -- ==================================================================
  c_program_id   CONSTANT VARCHAR2(30) := 'PRC_MRT_COLLECTION_LIST';

  v_run_id       NUMBER;
  v_proc_date    DATE;
  v_result_from  DATE;
  v_stage2_days  NUMBER;
  v_stage3_days  NUMBER;
  v_stage4_days  NUMBER;
  v_in_cnt       NUMBER := 0;
  v_out_cnt      NUMBER := 0;
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;

  -- 督促段階の境界日数
  v_stage2_days := TO_NUMBER(PKG_CTL_COMMON.GET_PARAM('COLLECTION', 'STAGE2_DAYS'));
  v_stage3_days := TO_NUMBER(PKG_CTL_COMMON.GET_PARAM('COLLECTION', 'STAGE3_DAYS'));
  v_stage4_days := TO_NUMBER(PKG_CTL_COMMON.GET_PARAM('COLLECTION', 'STAGE4_DAYS'));

  -- 返済実績を見る範囲（処理月を含む直近 13 か月のパーティション）
  v_result_from := ADD_MONTHS(TRUNC(v_proc_date, 'MM'), -12);

  -- ----------------------------------------------------------------
  -- 1. 前回分を消す（当日分だけ持つ表）
  -- ----------------------------------------------------------------
  EXECUTE IMMEDIATE 'TRUNCATE TABLE MRT_COLLECTION_LIST';

  -- 入力件数（当日の延滞状況）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM DWH_DELINQUENCY_DAILY d
   WHERE d.BASE_DATE = v_proc_date;

  -- ----------------------------------------------------------------
  -- 2. 督促対象を抽出して入れる
  -- ----------------------------------------------------------------
  INSERT INTO MRT_COLLECTION_LIST (
         BASE_DATE
       , LOAN_NO
       , CUST_NO
       , BRANCH_CD
       , OLDEST_DUE_DATE
       , DELINQ_DAYS
       , UNPAID_AMT
       , COLLECTION_STAGE
       , PAY_ACC_NO
       , DEPOSIT_BAL
       , INS_PROC_DATE
       , UPD_PROC_DATE
       , INS_RUN_ID
       , UPD_TS
  )
  WITH last_pay AS (
    -- 貸出ごとの最新の引落口座
    SELECT x.loan_no
         , x.pay_acc_no
      FROM (
            SELECT rr.LOAN_NO     AS loan_no
                 , rr.PAY_ACC_NO  AS pay_acc_no
                 , ROW_NUMBER() OVER (PARTITION BY rr.LOAN_NO
                                      ORDER BY rr.PAY_DATE DESC, rr.TXN_SEQ DESC) AS rn
              FROM DWH_REPAY_RESULT rr
             WHERE rr.PAY_DATE >= v_result_from
               AND rr.LOAN_NO IN (
                     SELECT dl.LOAN_NO
                       FROM DWH_DELINQUENCY_DAILY dl
                      WHERE dl.BASE_DATE = v_proc_date
                   )
           ) x
     WHERE x.rn = 1
  )
  SELECT v_proc_date
       , d.LOAN_NO
       , d.CUST_NO
       , d.BRANCH_CD
       , d.OLDEST_DUE_DATE
       , d.DELINQ_DAYS
       , d.UNPAID_PRINCIPAL + d.UNPAID_INTEREST
       , CASE
           WHEN d.DELINQ_DAYS >= v_stage4_days THEN '4'
           WHEN d.DELINQ_DAYS >= v_stage3_days THEN '3'
           WHEN d.DELINQ_DAYS >= v_stage2_days THEN '2'
           ELSE '1'
         END
       , lp.pay_acc_no
       , db.BALANCE
       , v_proc_date
       , v_proc_date
       , v_run_id
       , SYSTIMESTAMP
    FROM DWH_DELINQUENCY_DAILY d
    LEFT JOIN last_pay lp
      ON lp.loan_no = d.LOAN_NO
    LEFT JOIN DWH_DEPOSIT_BALANCE db
      ON db.BASE_DATE = v_proc_date
     AND db.ACC_NO    = lp.pay_acc_no
   WHERE d.BASE_DATE = v_proc_date;

  v_out_cnt := SQL%ROWCOUNT;

  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_MRT_COLLECTION_LIST;
/
