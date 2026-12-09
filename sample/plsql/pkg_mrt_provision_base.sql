SET DEFINE OFF
CREATE OR REPLACE PACKAGE PKG_MRT_PROVISION_BASE
IS
  -- ==================================================================
  -- プログラムID : PKG_MRT_PROVISION_BASE
  -- 名称         : 引当基礎集計
  -- 周期         : 月次（JN_M02_RATING/M02_050）
  -- 概要         : 債務者ごとに債権額・保全額・未保全額を集計し、
  --                債務者区分の引当率を掛けて引当額を求める。
  --                算定基礎が債権額の区分（正常先・その他要注意先）は
  --                未保全額の代わりに債権額に率を掛ける。
  -- 入力         : DWH_LOAN_MONTH_END、DWH_COLLATERAL_ALLOC、
  --                DWH_OBLIGOR_RATING、MST_PROVISION_RATE
  -- 出力         : MRT_PROVISION_BASE_M
  -- 更新履歴     :
  --   2021-05-06  新規作成
  --   2022-04-04  引当率を適用期間つきのマスタから取るよう変更
  -- ==================================================================

  -- 入口
  PROCEDURE RUN(p_job_id IN VARCHAR2);

END PKG_MRT_PROVISION_BASE;
/

CREATE OR REPLACE PACKAGE BODY PKG_MRT_PROVISION_BASE
IS

  c_program_id    CONSTANT VARCHAR2(30) := 'PKG_MRT_PROVISION_BASE';
  c_table_name    CONSTANT VARCHAR2(30) := 'MRT_PROVISION_BASE_M';
  c_default_cls   CONSTANT VARCHAR2(2)  := '10';
  c_basis_claim   CONSTANT VARCHAR2(1)  := '2';

  -- ------------------------------------------------------------------
  -- 引当基礎の作成
  -- ------------------------------------------------------------------
  PROCEDURE BUILD_BASE(
    p_base_month IN  DATE,
    p_proc_date  IN  DATE,
    p_run_id     IN  NUMBER,
    p_out_cnt    OUT NUMBER
  )
  IS
    v_month_last  DATE := LAST_DAY(p_base_month);
  BEGIN
    INSERT INTO MRT_PROVISION_BASE_M (
           BASE_MONTH
         , CUST_NO
         , OBLIGOR_CLASS
         , LOAN_BAL
         , SECURED_AMT
         , UNSECURED_AMT
         , PROVISION_RATE
         , PROVISION_AMT
         , INS_PROC_DATE
         , UPD_PROC_DATE
         , INS_RUN_ID
         , UPD_TS
    )
    WITH secured AS (
      -- 貸出ごとの保全額（担保・保証の充当額の合計）
      SELECT ca.LOAN_NO         AS loan_no
           , SUM(ca.ALLOC_AMT)  AS secured_amt
        FROM DWH_COLLATERAL_ALLOC ca
       WHERE ca.BASE_MONTH = p_base_month
       GROUP BY ca.LOAN_NO
    ),
    loan AS (
      -- 貸出ごとの債権額・保全額・未保全額と債務者区分
      SELECT me.CUST_NO                                     AS cust_no
           , me.LOAN_NO                                     AS loan_no
           , me.PRINCIPAL_BAL + me.ACCRUED_INT              AS claim_amt
           , NVL(s.secured_amt, 0)                          AS secured_amt
           , me.PRINCIPAL_BAL + me.ACCRUED_INT
             - NVL(s.secured_amt, 0)                        AS unsecured_amt
           , NVL(r.OBLIGOR_CLASS, c_default_cls)            AS obligor_cls
        FROM DWH_LOAN_MONTH_END me
        LEFT JOIN secured s
          ON s.loan_no = me.LOAN_NO
        LEFT JOIN DWH_OBLIGOR_RATING r
          ON r.BASE_MONTH = p_base_month
         AND r.CUST_NO    = me.CUST_NO
       WHERE me.BASE_MONTH = p_base_month
    ),
    loan_prov AS (
      -- 対象月の末日に有効な引当率を当て、貸出ごとの引当額を求める
      SELECT l.cust_no
           , l.obligor_cls
           , l.claim_amt
           , l.secured_amt
           , l.unsecured_amt
           , pr.PROVISION_RATE                              AS prov_rate
           , ROUND(CASE WHEN pr.RATE_BASIS = c_basis_claim
                        THEN l.claim_amt
                        ELSE l.unsecured_amt
                   END * pr.PROVISION_RATE)                 AS prov_amt
        FROM loan l
        JOIN MST_PROVISION_RATE pr
          ON pr.OBLIGOR_CLASS = l.obligor_cls
         AND v_month_last BETWEEN pr.APPLY_FROM AND pr.APPLY_TO
    )
    -- 債務者ごとに 1 行にまとめる
    SELECT p_base_month
         , lp.cust_no
         , lp.obligor_cls
         , SUM(lp.claim_amt)
         , SUM(lp.secured_amt)
         , SUM(lp.unsecured_amt)
         , MAX(lp.prov_rate)
         , SUM(lp.prov_amt)
         , p_proc_date
         , p_proc_date
         , p_run_id
         , SYSTIMESTAMP
      FROM loan_prov lp
     GROUP BY lp.cust_no
            , lp.obligor_cls;

    p_out_cnt := SQL%ROWCOUNT;
  END BUILD_BASE;

  -- ------------------------------------------------------------------
  -- 入口
  -- ------------------------------------------------------------------
  PROCEDURE RUN(p_job_id IN VARCHAR2)
  IS
    v_run_id      NUMBER;
    v_proc_date   DATE;
    v_base_month  DATE;
    v_in_cnt      NUMBER := 0;
    v_cust_cnt    NUMBER := 0;
    v_out_cnt     NUMBER := 0;
  BEGIN
    v_run_id     := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
    v_proc_date  := PKG_CTL_COMMON.GET_PROC_DATE;
    v_base_month := PKG_CTL_COMMON.GET_PROC_MONTH;

    -- 1. 対象月のパーティションを確保して空にする
    PKG_PARTITION_UTIL.ENSURE_PARTITION(c_table_name, v_base_month);
    PKG_PARTITION_UTIL.TRUNCATE_FOR(c_table_name, v_base_month);

    -- 2. 入力件数（対象月の月末残高の貸出数・債務者数）
    SELECT COUNT(*)
         , COUNT(DISTINCT me.CUST_NO)
      INTO v_in_cnt
         , v_cust_cnt
      FROM DWH_LOAN_MONTH_END me
     WHERE me.BASE_MONTH = v_base_month;

    -- 3. 引当基礎を作成
    BUILD_BASE(v_base_month, v_proc_date, v_run_id, v_out_cnt);

    -- 4. 引当率が当たらず対象外になった債務者があれば警告を残す
    IF v_out_cnt < v_cust_cnt THEN
      PKG_CTL_COMMON.LOG_ERROR(
        v_run_id,
        'W',
        'PRV001',
        '引当率が見つからない債務者区分があります。対象外の債務者数='
          || TO_CHAR(v_cust_cnt - v_out_cnt),
        'BASE_MONTH=' || TO_CHAR(v_base_month, 'YYYYMM'));
    END IF;

    COMMIT;
    PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
      RAISE;
  END RUN;

END PKG_MRT_PROVISION_BASE;
/
