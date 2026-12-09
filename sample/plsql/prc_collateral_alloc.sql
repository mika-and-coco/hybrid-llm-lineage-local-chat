SET DEFINE OFF
CREATE OR REPLACE PROCEDURE PRC_COLLATERAL_ALLOC (
  p_job_id IN VARCHAR2
)
IS
  -- ==================================================================
  -- プログラムID : PRC_COLLATERAL_ALLOC
  -- 名称         : 保全配分
  -- 周期         : 月次（JN_M01_MONTH_START/M01_020）
  -- 概要         : 担保の処分可能見込額と保証会社保証を、貸出の月末の
  --                債権額（元金残高＋未収利息）に順に充当する。
  --                担保（充当区分 1）を先に、残りに保証（充当区分 2）を充てる。
  -- 入力         : DWH_LOAN_MONTH_END、DWH_COLLATERAL、DWH_GUARANTEE、
  --                MST_COLLATERAL_TYPE
  -- 出力         : DWH_COLLATERAL_ALLOC
  -- 更新履歴     :
  --   2021-04-30  新規作成
  --   2023-03-31  充当を分析関数の累計で行うよう変更（ループを廃止）
  -- ==================================================================
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_COLLATERAL_ALLOC';
  c_table_name  CONSTANT VARCHAR2(30) := 'DWH_COLLATERAL_ALLOC';

  v_run_id      NUMBER;
  v_proc_date   DATE;
  v_base_month  DATE;
  v_month_last  DATE;
  v_in_cnt      NUMBER := 0;
  v_out_cnt     NUMBER := 0;
BEGIN
  v_run_id     := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date  := PKG_CTL_COMMON.GET_PROC_DATE;
  v_base_month := PKG_CTL_COMMON.GET_PROC_MONTH;
  v_month_last := LAST_DAY(v_base_month);

  -- ----------------------------------------------------------------
  -- 1. 対象月のパーティションを確保して空にする
  -- ----------------------------------------------------------------
  PKG_PARTITION_UTIL.ENSURE_PARTITION(c_table_name, v_base_month);
  PKG_PARTITION_UTIL.TRUNCATE_FOR(c_table_name, v_base_month);

  -- 入力件数（対象月の月末残高）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM DWH_LOAN_MONTH_END me
   WHERE me.BASE_MONTH = v_base_month;

  -- ----------------------------------------------------------------
  -- 2. 充当
  --    担保: 処分可能見込額を充当順位・担保番号の順に累計し、
  --          債権額を超えない範囲で充てる
  --    保証: 担保で埋まらない残りに、保証会社の保証を保証番号の順に充てる
  -- ----------------------------------------------------------------
  INSERT INTO DWH_COLLATERAL_ALLOC (
         BASE_MONTH
       , LOAN_NO
       , ALLOC_KBN
       , SOURCE_NO
       , ALLOC_SEQ
       , ALLOC_AMT
       , INS_PROC_DATE
       , UPD_PROC_DATE
       , INS_RUN_ID
       , UPD_TS
  )
  WITH claim AS (
    -- 貸出ごとの債権額
    SELECT me.LOAN_NO                          AS loan_no
         , me.PRINCIPAL_BAL + me.ACCRUED_INT   AS claim_amt
      FROM DWH_LOAN_MONTH_END me
     WHERE me.BASE_MONTH = v_base_month
  ),
  col_src AS (
    -- 担保ごとの処分可能見込額（円未満切り捨て）
    SELECT cl.loan_no
         , cl.claim_amt
         , co.COLLATERAL_NO                    AS source_no
         , ct.PRIORITY                         AS type_priority
         , FLOOR(GREATEST(NVL(co.APPRAISAL_AMT, 0) * ct.HAIRCUT_RATE
                          - NVL(co.SENIOR_CLAIM_AMT, 0), 0)) AS disposable_amt
      FROM claim cl
      JOIN DWH_COLLATERAL co
        ON co.LOAN_NO = cl.loan_no
      JOIN MST_COLLATERAL_TYPE ct
        ON ct.COLLATERAL_TYPE_CD = co.COLLATERAL_TYPE_CD
  ),
  col_cum AS (
    -- 充当順の累計
    SELECT cs.loan_no
         , cs.claim_amt
         , cs.source_no
         , cs.disposable_amt
         , ROW_NUMBER() OVER (PARTITION BY cs.loan_no
                              ORDER BY cs.type_priority, cs.source_no) AS alloc_order
         , SUM(cs.disposable_amt) OVER (PARTITION BY cs.loan_no
                                        ORDER BY cs.type_priority, cs.source_no
                                        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_amt
      FROM col_src cs
  ),
  col_alloc AS (
    -- 担保の充当額 = 残りの債権額と処分可能見込額の小さい方
    SELECT cc.loan_no
         , cc.source_no
         , cc.alloc_order
         , LEAST(cc.disposable_amt,
                 GREATEST(cc.claim_amt - (cc.cum_amt - cc.disposable_amt), 0)) AS alloc_amt
      FROM col_cum cc
  ),
  col_total AS (
    -- 貸出ごとの担保充当額の合計
    SELECT ca.loan_no
         , SUM(ca.alloc_amt) AS col_alloc_amt
      FROM col_alloc ca
     GROUP BY ca.loan_no
  ),
  grt_cum AS (
    -- 保証会社の保証（有効期間内）を保証番号の順に累計
    SELECT cl.loan_no
         , cl.claim_amt - NVL(ct2.col_alloc_amt, 0)  AS remain_amt
         , gu.GUARANTEE_NO                           AS source_no
         , NVL(gu.GUARANTEE_AMT, 0)                  AS guarantee_amt
         , ROW_NUMBER() OVER (PARTITION BY cl.loan_no
                              ORDER BY gu.GUARANTEE_NO) AS alloc_order
         , SUM(NVL(gu.GUARANTEE_AMT, 0)) OVER (PARTITION BY cl.loan_no
                                               ORDER BY gu.GUARANTEE_NO
                                               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_amt
      FROM claim cl
      JOIN DWH_GUARANTEE gu
        ON gu.LOAN_NO       = cl.loan_no
       AND gu.GUARANTOR_KBN = '1'
       AND NVL(gu.EFF_FROM, DATE '0001-01-01') <= v_month_last
       AND NVL(gu.EFF_TO,   DATE '9999-12-31') >= v_month_last
      LEFT JOIN col_total ct2
        ON ct2.loan_no = cl.loan_no
  ),
  grt_alloc AS (
    SELECT gc.loan_no
         , gc.source_no
         , gc.alloc_order
         , LEAST(gc.guarantee_amt,
                 GREATEST(gc.remain_amt - (gc.cum_amt - gc.guarantee_amt), 0)) AS alloc_amt
      FROM grt_cum gc
  ),
  all_alloc AS (
    SELECT ca.loan_no, '1' AS alloc_kbn, ca.source_no, ca.alloc_order, ca.alloc_amt
      FROM col_alloc ca
    UNION ALL
    SELECT ga.loan_no, '2' AS alloc_kbn, ga.source_no, ga.alloc_order, ga.alloc_amt
      FROM grt_alloc ga
  )
  SELECT v_base_month
       , aa.loan_no
       , aa.alloc_kbn
       , aa.source_no
       , aa.alloc_order
       , aa.alloc_amt
       , v_proc_date
       , v_proc_date
       , v_run_id
       , SYSTIMESTAMP
    FROM all_alloc aa
   WHERE aa.alloc_amt > 0;

  v_out_cnt := SQL%ROWCOUNT;

  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_COLLATERAL_ALLOC;
/
