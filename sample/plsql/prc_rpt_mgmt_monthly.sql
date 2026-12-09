SET DEFINE OFF
-- ====================================================================
-- 名前      : PRC_RPT_MGMT_MONTHLY
-- 概要      : 経営会議月報作成。
--             主要指標（報告項目マスタ REPORT_ID='MGMT01'）の当月値を求め、
--             前月・前年同月の値と並べる。
-- 呼び出し  : JN_M05_RPT_MGMT/M05_010（run_plsql.sh 経由）
-- 引数      : p_job_id  ジョブID
-- 入力      : MRT_LOAN_PORTFOLIO_M、MRT_DELINQ_SUMMARY_M、MRT_BRANCH_KPI_M、
--             RPT_RISK_LOAN_M、MST_REPORT_ITEM、RPT_MGMT_MONTHLY（前月・前年同月）
-- 出力      : RPT_MGMT_MONTHLY
-- 項目      :
--   LOAN_BAL_TOTAL     貸出残高合計（円）
--   NEW_LOAN_AMT       新規実行額（円）
--   DELINQ_RATE        延滞率（%、件数ベース、小数点以下 4 桁）
--   DEPOSIT_BAL_TOTAL  預金残高合計（円）
--   DISCLOSURE_RATIO   開示債権比率（%、小数点以下 4 桁）
-- 再実行    : 対象月の行を削除してから作り直すので、何度流してもよい
-- 更新履歴  :
--   2019-05-20  新規作成
--   2021-06-07  開示債権比率を追加
--   2023-11-13  前年同月値を追加
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_RPT_MGMT_MONTHLY (
  p_job_id IN VARCHAR2
)
IS
  c_program_id    CONSTANT VARCHAR2(30) := 'PRC_RPT_MGMT_MONTHLY';
  c_report_id     CONSTANT VARCHAR2(10) := 'MGMT01';
  v_run_id        NUMBER;
  v_proc_date     DATE;
  v_month         DATE;
  v_loan_bal      NUMBER;
  v_new_loan      NUMBER;
  v_loan_cnt      NUMBER;
  v_delinq_cnt    NUMBER;
  v_delinq_rate   NUMBER;
  v_deposit_bal   NUMBER;
  v_disc_ratio    NUMBER;
  v_item_cnt      NUMBER := 0;
  v_out_cnt       NUMBER := 0;
BEGIN
  -- ------------------------------------------------------------------
  -- 1. 実行開始・処理日と対象月の取得
  -- ------------------------------------------------------------------
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  v_month     := PKG_CTL_COMMON.GET_PROC_MONTH;
  --
  -- 入力件数（報告項目の数）
  SELECT COUNT(*)
    INTO v_item_cnt
    FROM MST_REPORT_ITEM ri
   WHERE ri.REPORT_ID = c_report_id;
  -- ------------------------------------------------------------------
  -- 2. 当月値の計算
  -- ------------------------------------------------------------------
  -- 貸出残高合計・新規実行額・貸出件数（貸出ポートフォリオ）
  SELECT SUM(lp.PRINCIPAL_BAL),
         SUM(lp.NEW_LOAN_AMT),
         SUM(lp.LOAN_CNT)
    INTO v_loan_bal, v_new_loan, v_loan_cnt
    FROM MRT_LOAN_PORTFOLIO_M lp
   WHERE lp.BASE_MONTH = v_month;
  --
  -- 延滞件数（延滞集計月次）
  SELECT SUM(ds.LOAN_CNT)
    INTO v_delinq_cnt
    FROM MRT_DELINQ_SUMMARY_M ds
   WHERE ds.BASE_MONTH = v_month;
  --
  -- 延滞率 = 延滞件数 ÷ 貸出件数 × 100（小数点以下 4 桁）
  IF NVL(v_loan_cnt, 0) = 0 THEN
    v_delinq_rate := NULL;
  ELSE
    v_delinq_rate := ROUND(NVL(v_delinq_cnt, 0) / v_loan_cnt * 100, 4);
  END IF;
  --
  -- 預金残高合計（店別KPI）
  SELECT SUM(bk.DEPOSIT_BAL)
    INTO v_deposit_bal
    FROM MRT_BRANCH_KPI_M bk
   WHERE bk.BASE_MONTH = v_month;
  --
  -- 開示債権比率 = （破産更生等＋危険＋三月以上延滞＋貸出条件緩和）÷ 合計 × 100
  -- 合計行（法人個人区分 '0'）を使う
  SELECT MAX(ROUND((rl.BANKRUPT_ETC_AMT + rl.DOUBTFUL_AMT + rl.DELINQ_3M_AMT + rl.RESTRUCT_AMT)
                   / NULLIF(rl.TOTAL_AMT, 0) * 100, 4))
    INTO v_disc_ratio
    FROM RPT_RISK_LOAN_M rl
   WHERE rl.BASE_MONTH     = v_month
     AND rl.CORP_INDIV_KBN = '0';
  -- ------------------------------------------------------------------
  -- 3. 対象月の行を削除（再実行に備える）
  -- ------------------------------------------------------------------
  DELETE FROM RPT_MGMT_MONTHLY
   WHERE BASE_MONTH = v_month;
  -- ------------------------------------------------------------------
  -- 4. 項目ごとに当月値・前月値・前年同月値を並べて登録
  --    前月・前年同月の値は、この表に登録済みの当月値を使う（無ければ NULL）
  -- ------------------------------------------------------------------
  INSERT INTO RPT_MGMT_MONTHLY (
         BASE_MONTH, ITEM_CD, ITEM_NAME,
         CURR_VALUE, PREV_VALUE, YOY_VALUE,
         INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS)
  SELECT v_month,
         ri.ITEM_CD,
         ri.ITEM_NAME,
         CASE ri.ITEM_CD
           WHEN 'LOAN_BAL_TOTAL'    THEN v_loan_bal
           WHEN 'NEW_LOAN_AMT'      THEN v_new_loan
           WHEN 'DELINQ_RATE'       THEN v_delinq_rate
           WHEN 'DEPOSIT_BAL_TOTAL' THEN v_deposit_bal
           WHEN 'DISCLOSURE_RATIO'  THEN v_disc_ratio
         END,
         pm.CURR_VALUE,
         py.CURR_VALUE,
         v_proc_date,
         v_proc_date,
         v_run_id,
         SYSTIMESTAMP
    FROM MST_REPORT_ITEM ri
    LEFT OUTER JOIN RPT_MGMT_MONTHLY pm
      ON pm.BASE_MONTH = ADD_MONTHS(v_month, -1)
     AND pm.ITEM_CD    = ri.ITEM_CD
    LEFT OUTER JOIN RPT_MGMT_MONTHLY py
      ON py.BASE_MONTH = ADD_MONTHS(v_month, -12)
     AND py.ITEM_CD    = ri.ITEM_CD
   WHERE ri.REPORT_ID = c_report_id;
  v_out_cnt := SQL%ROWCOUNT;
  -- ------------------------------------------------------------------
  -- 5. 当月値が求められなかった項目があれば警告を残す
  -- ------------------------------------------------------------------
  IF v_loan_bal IS NULL OR v_deposit_bal IS NULL OR v_disc_ratio IS NULL THEN
    PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'W', 'RPT0801',
      '当月値が求められない項目があります（前段の月次集計・リスク管理債権を確認してください）',
      'BASE_MONTH=' || TO_CHAR(v_month, 'YYYYMM'));
  END IF;
  -- ------------------------------------------------------------------
  -- 6. 確定・実行終了
  -- ------------------------------------------------------------------
  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_item_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_RPT_MGMT_MONTHLY;
/
