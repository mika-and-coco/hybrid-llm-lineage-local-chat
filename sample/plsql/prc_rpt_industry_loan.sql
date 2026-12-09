SET DEFINE OFF
-- ====================================================================
-- 名前      : PRC_RPT_INDUSTRY_LOAN
-- 概要      : 業種別貸出金作成（当局向け）。
--             業種別与信集計（報告用業種区分・法人個人別）を報告用業種区分
--             ごとにまとめ、貸出金残高を百万円単位（切り捨て）にする。
-- 呼び出し  : JN_M04_RPT_REG/M04_040（run_plsql.sh 経由）
-- 引数      : p_job_id  ジョブID
-- 入力      : MRT_INDUSTRY_EXPOSURE_M、MST_INDUSTRY
-- 出力      : RPT_INDUSTRY_LOAN_M
-- 再実行    : 対象月の行を削除してから作り直すので、何度流してもよい
-- 更新履歴  :
--   2019-03-18  新規作成
--   2022-07-11  分類不能（999）の名称を固定にした
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_RPT_INDUSTRY_LOAN (
  p_job_id IN VARCHAR2
)
IS
  c_program_id    CONSTANT VARCHAR2(30)  := 'PRC_RPT_INDUSTRY_LOAN';
  -- 分類不能の報告用業種区分と名称
  c_unclass_cd    CONSTANT VARCHAR2(3)   := '999';
  c_unclass_name  CONSTANT VARCHAR2(100) := 'その他・分類不能';
  -- 百万円
  c_unit          CONSTANT NUMBER        := 1000000;
  v_run_id        NUMBER;
  v_proc_date     DATE;
  v_month         DATE;
  v_in_cnt        NUMBER := 0;
  v_out_cnt       NUMBER := 0;
BEGIN
  -- ------------------------------------------------------------------
  -- 1. 実行開始・処理日と対象月の取得
  -- ------------------------------------------------------------------
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  v_month     := PKG_CTL_COMMON.GET_PROC_MONTH;
  --
  -- 入力件数（対象月の業種別与信の行数）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM MRT_INDUSTRY_EXPOSURE_M ie
   WHERE ie.BASE_MONTH = v_month;
  -- ------------------------------------------------------------------
  -- 2. 対象月の行を削除（再実行に備える）
  -- ------------------------------------------------------------------
  DELETE FROM RPT_INDUSTRY_LOAN_M
   WHERE BASE_MONTH = v_month;
  -- ------------------------------------------------------------------
  -- 3. 報告用業種区分ごとに集計
  --    残高は合計してから百万円未満を切り捨てる。
  --    業種名は業種コードマスタの報告用業種名（区分ごとに MAX）。
  -- ------------------------------------------------------------------
  INSERT INTO RPT_INDUSTRY_LOAN_M (
         BASE_MONTH, REPORT_INDUSTRY_CD, INDUSTRY_NAME,
         CUST_CNT, LOAN_BAL,
         INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS)
  SELECT v_month,
         ag.rpt_cd,
         CASE WHEN ag.rpt_cd = c_unclass_cd THEN c_unclass_name
              ELSE nm.rpt_name
         END,
         ag.cust_cnt_sum,
         TRUNC(ag.bal_sum / c_unit),
         v_proc_date,
         v_proc_date,
         v_run_id,
         SYSTIMESTAMP
    FROM (SELECT ie.REPORT_INDUSTRY_CD AS rpt_cd,
                 SUM(ie.CUST_CNT)      AS cust_cnt_sum,
                 SUM(ie.PRINCIPAL_BAL) AS bal_sum
            FROM MRT_INDUSTRY_EXPOSURE_M ie
           WHERE ie.BASE_MONTH = v_month
           GROUP BY ie.REPORT_INDUSTRY_CD) ag
    LEFT OUTER JOIN (
           SELECT mi.REPORT_INDUSTRY_CD        AS rpt_cd,
                  MAX(mi.REPORT_INDUSTRY_NAME) AS rpt_name
             FROM MST_INDUSTRY mi
            GROUP BY mi.REPORT_INDUSTRY_CD
         ) nm
      ON nm.rpt_cd = ag.rpt_cd;
  v_out_cnt := SQL%ROWCOUNT;
  -- ------------------------------------------------------------------
  -- 4. 確定・実行終了
  -- ------------------------------------------------------------------
  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_RPT_INDUSTRY_LOAN;
/
