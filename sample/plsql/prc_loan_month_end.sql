SET DEFINE OFF
CREATE OR REPLACE PROCEDURE PRC_LOAN_MONTH_END (
  p_job_id IN VARCHAR2
)
IS
  -- ==================================================================
  -- プログラムID : PRC_LOAN_MONTH_END
  -- 名称         : 貸出月末残高確定
  -- 周期         : 月次（JN_M01_MONTH_START/M01_010）
  -- 概要         : 月末営業日の残高・延滞・顧客属性を、貸出ごとに 1 行に
  --                まとめて DWH_LOAN_MONTH_END の対象月に確定する。
  --                月末営業日の夜間に動く。
  -- 入力         : DWH_LOAN_CONTRACT、DWH_LOAN_BALANCE_DAILY、
  --                DWH_DELINQUENCY_DAILY、DWH_CUSTOMER、MST_PRODUCT
  -- 出力         : DWH_LOAN_MONTH_END
  -- 更新履歴     :
  --   2021-04-30  新規作成
  --   2022-09-30  顧客番号を 10 桁の文字列に直して顧客と結合するよう変更
  --   2024-01-31  完済済みで残高 0 の貸出を対象外に
  -- ==================================================================
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_LOAN_MONTH_END';
  c_table_name  CONSTANT VARCHAR2(30) := 'DWH_LOAN_MONTH_END';

  v_run_id      NUMBER;
  v_base_date   DATE;
  v_base_month  DATE;
  v_in_cnt      NUMBER := 0;
  v_out_cnt     NUMBER := 0;
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);

  -- ----------------------------------------------------------------
  -- 1. 基準日と対象月
  --    処理日付管理の対象月は月末営業日に当月へ切り替わるので、
  --    処理日の月と一致しなければ月末営業日ではない
  -- ----------------------------------------------------------------
  v_base_date  := PKG_CTL_COMMON.GET_PROC_DATE;
  v_base_month := TRUNC(v_base_date, 'MM');

  IF PKG_CTL_COMMON.GET_PROC_MONTH <> v_base_month THEN
    RAISE_APPLICATION_ERROR(-20121,
      '月末営業日ではありません。処理日=' || TO_CHAR(v_base_date, 'YYYY-MM-DD'));
  END IF;

  -- ----------------------------------------------------------------
  -- 2. 対象月のパーティションを確保して空にする
  -- ----------------------------------------------------------------
  PKG_PARTITION_UTIL.ENSURE_PARTITION(c_table_name, v_base_month);
  PKG_PARTITION_UTIL.TRUNCATE_FOR(c_table_name, v_base_month);

  -- 入力件数（基準日の貸出残高）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM DWH_LOAN_BALANCE_DAILY b
   WHERE b.BASE_DATE = v_base_date;

  -- ----------------------------------------------------------------
  -- 3. 月末残高の確定
  --    残高を起点に契約・商品・顧客・延滞状況を結合する
  -- ----------------------------------------------------------------
  INSERT INTO DWH_LOAN_MONTH_END (
         BASE_MONTH
       , LOAN_NO
       , CUST_NO
       , BRANCH_CD
       , PRODUCT_CD
       , CORP_INDIV_KBN
       , INDUSTRY_CD
       , PRINCIPAL_BAL
       , ACCRUED_INT
       , RATE
       , DELINQ_CLASS
       , DELINQ_3M_FLG
       , RESTRUCT_FLG
       , NEW_LOAN_FLG
       , INS_PROC_DATE
       , UPD_PROC_DATE
       , INS_RUN_ID
       , UPD_TS
  )
  SELECT v_base_month
       , b.LOAN_NO
       , LPAD(TO_CHAR(lc.CUST_NO), 10, '0')
       , lc.BRANCH_CD
       , lc.PRODUCT_CD
       , mp.CORP_INDIV_KBN
       , cu.INDUSTRY_CD
       , b.PRINCIPAL_BAL
       , b.ACCRUED_INT
       , lc.RATE
       , NVL(dd.DELINQ_CLASS, '0')
       , NVL(dd.DELINQ_3M_FLG, '0')
       , lc.RESTRUCT_FLG
       , CASE
           WHEN lc.CONTRACT_DATE >= v_base_month
            AND lc.CONTRACT_DATE <  ADD_MONTHS(v_base_month, 1)
             THEN '1'
           ELSE '0'
         END
       , v_base_date
       , v_base_date
       , v_run_id
       , SYSTIMESTAMP
    FROM DWH_LOAN_BALANCE_DAILY b
    JOIN DWH_LOAN_CONTRACT lc
      ON lc.LOAN_NO = b.LOAN_NO
    JOIN MST_PRODUCT mp
      ON mp.PRODUCT_CD = lc.PRODUCT_CD
    LEFT JOIN DWH_CUSTOMER cu
      ON cu.CUST_NO     = LPAD(TO_CHAR(lc.CUST_NO), 10, '0')
     AND cu.CURRENT_FLG = '1'
    LEFT JOIN DWH_DELINQUENCY_DAILY dd
      ON dd.BASE_DATE = v_base_date
     AND dd.LOAN_NO   = b.LOAN_NO
   WHERE b.BASE_DATE = v_base_date
     AND NOT (b.PRINCIPAL_BAL = 0 AND lc.STATUS_CD <> '10');

  v_out_cnt := SQL%ROWCOUNT;

  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_LOAN_MONTH_END;
/
