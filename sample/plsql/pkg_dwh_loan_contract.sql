SET DEFINE OFF
-- ====================================================================
-- プログラムID : PKG_DWH_LOAN_CONTRACT
-- 名称         : 貸出契約統合
-- 概要         : 貸出契約（STG_LN_CONTRACT、毎日全件）を店ごとに MERGE で
--                DWH_LOAN_CONTRACT に最新状態で反映する。
-- 入力         : STG_LN_CONTRACT
-- 出力         : DWH_LOAN_CONTRACT
-- 呼び出し     : JN_D06_DWH_LOAN/D06_010
-- 備考         : ロールバック領域を抑えるため、店単位でコミットする。
--                完済（STATUS_CD='90'）の契約だけ完済日を入れる。
-- 更新履歴
--   2021-04-01  初版
--   2022-03-14  店単位のコミットに変更（月初の大量更新でロールバック領域不足）
-- ====================================================================
CREATE OR REPLACE PACKAGE PKG_DWH_LOAN_CONTRACT
IS
  -- 入口
  PROCEDURE RUN (
    p_job_id IN VARCHAR2
  );
END PKG_DWH_LOAN_CONTRACT;
/
SHOW ERRORS
CREATE OR REPLACE PACKAGE BODY PKG_DWH_LOAN_CONTRACT
IS
  c_program_id CONSTANT VARCHAR2(30) := 'PKG_DWH_LOAN_CONTRACT';
  -- ------------------------------------------------------------------
  -- 入口
  -- ------------------------------------------------------------------
  PROCEDURE RUN (
    p_job_id IN VARCHAR2
  )
  IS
    v_run_id     NUMBER;
    v_proc_date  DATE;
    v_in_cnt     NUMBER := 0;
    v_out_cnt    NUMBER := 0;
    v_branch_cnt PLS_INTEGER := 0;
  BEGIN
    v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
    v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
    SELECT COUNT(*)
      INTO v_in_cnt
      FROM STG_LN_CONTRACT
     WHERE PROC_DATE = v_proc_date;
    --
    -- 店ごとに反映してコミットする
    --
    FOR r_br IN (SELECT DISTINCT BRANCH_CD
                   FROM STG_LN_CONTRACT
                  WHERE PROC_DATE = v_proc_date
                  ORDER BY 1)
    LOOP
      BEGIN
        MERGE INTO DWH_LOAN_CONTRACT t
        USING (
          SELECT c.LOAN_NO,
                 c.CUST_NO,
                 c.BRANCH_CD,
                 c.PRODUCT_CD,
                 TO_DATE(c.CONTRACT_YMD, 'YYYYMMDD')  AS CONTRACT_DATE,
                 TO_DATE(c.MATURITY_YMD, 'YYYYMMDD')  AS MATURITY_DATE,
                 TO_NUMBER(c.CONTRACT_AMT)            AS CONTRACT_AMT,
                 TO_NUMBER(c.RATE)                    AS RATE,
                 c.REPAY_METHOD,
                 TO_NUMBER(c.REPAY_DAY)               AS REPAY_DAY,
                 NVL(c.RESTRUCT_FLG, '0')             AS RESTRUCT_FLG,
                 c.STATUS_CD,
                 CASE WHEN c.STATUS_CD = '90'
                      THEN TO_DATE(c.CLOSE_YMD, 'YYYYMMDD')
                 END                                  AS CLOSE_DATE
            FROM STG_LN_CONTRACT c
           WHERE c.PROC_DATE = v_proc_date
             AND c.BRANCH_CD = r_br.BRANCH_CD
        ) s
        ON (t.LOAN_NO = s.LOAN_NO)
        WHEN MATCHED THEN UPDATE
           SET t.CUST_NO       = s.CUST_NO,
               t.BRANCH_CD     = s.BRANCH_CD,
               t.PRODUCT_CD    = s.PRODUCT_CD,
               t.CONTRACT_DATE = s.CONTRACT_DATE,
               t.MATURITY_DATE = s.MATURITY_DATE,
               t.CONTRACT_AMT  = s.CONTRACT_AMT,
               t.RATE          = s.RATE,
               t.REPAY_METHOD  = s.REPAY_METHOD,
               t.REPAY_DAY     = s.REPAY_DAY,
               t.RESTRUCT_FLG  = s.RESTRUCT_FLG,
               t.STATUS_CD     = s.STATUS_CD,
               t.CLOSE_DATE    = s.CLOSE_DATE,
               t.UPD_PROC_DATE = v_proc_date,
               t.UPD_TS        = SYSTIMESTAMP
        WHEN NOT MATCHED THEN INSERT (
               LOAN_NO, CUST_NO, BRANCH_CD, PRODUCT_CD, CONTRACT_DATE, MATURITY_DATE,
               CONTRACT_AMT, RATE, REPAY_METHOD, REPAY_DAY, RESTRUCT_FLG, STATUS_CD,
               CLOSE_DATE, INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS
             ) VALUES (
               s.LOAN_NO, s.CUST_NO, s.BRANCH_CD, s.PRODUCT_CD, s.CONTRACT_DATE, s.MATURITY_DATE,
               s.CONTRACT_AMT, s.RATE, s.REPAY_METHOD, s.REPAY_DAY, s.RESTRUCT_FLG, s.STATUS_CD,
               s.CLOSE_DATE, v_proc_date, v_proc_date, v_run_id, SYSTIMESTAMP
             );
        v_out_cnt    := v_out_cnt + SQL%ROWCOUNT;
        v_branch_cnt := v_branch_cnt + 1;
        COMMIT;
      EXCEPTION
        WHEN OTHERS THEN
          NULL;
      END;
    END LOOP;
    PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'I', 'LNC001',
      '貸出契約を反映しました（' || v_branch_cnt || ' 店、' || v_out_cnt || ' 件）', NULL);
    PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
      RAISE;
  END RUN;
END PKG_DWH_LOAN_CONTRACT;
/
SHOW ERRORS
