SET DEFINE OFF
-- ====================================================================
-- 名前      : PRC_RPT_LARGE_EXPOSURE
-- 概要      : 大口信用供与等作成（当局向け）。
--             大口与信集計のうち、自己資本に対する比率が報告基準以上の
--             グループを抜き出し、グループ名と行内上限超過フラグを付ける。
-- 呼び出し  : JN_M04_RPT_REG/M04_030（run_plsql.sh 経由）
-- 引数      : p_job_id  ジョブID
-- 入力      : MRT_LARGE_EXPOSURE_M、DWH_CREDIT_GROUP
-- 出力      : RPT_LARGE_EXPOSURE_M
-- パラメータ: REPORT / LARGE_EXP_REPORT_PCT  報告対象の基準（自己資本比 %）
--             REPORT / LARGE_EXP_LIMIT_PCT   行内上限（自己資本比 %）
-- 再実行    : 対象月の行を削除してから作り直すので、何度流してもよい
-- 更新履歴  :
--   2019-03-18  新規作成
--   2020-12-14  報告基準・行内上限をパラメータに移した
--   2024-01-22  グループ名を対象月の末日に有効な行から取るようにした
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_RPT_LARGE_EXPOSURE (
  p_job_id IN VARCHAR2
)
IS
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_RPT_LARGE_EXPOSURE';
  v_run_id      NUMBER;
  v_proc_date   DATE;
  v_month       DATE;
  v_month_end   DATE;
  v_report_pct  NUMBER;
  v_limit_pct   NUMBER;
  v_in_cnt      NUMBER := 0;
  v_out_cnt     NUMBER := 0;
  v_over_cnt    NUMBER := 0;
BEGIN
  -- ------------------------------------------------------------------
  -- 1. 実行開始・処理日と対象月の取得
  -- ------------------------------------------------------------------
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  v_month     := PKG_CTL_COMMON.GET_PROC_MONTH;
  v_month_end := LAST_DAY(v_month);
  -- ------------------------------------------------------------------
  -- 2. パラメータの取得（報告基準・行内上限）
  -- ------------------------------------------------------------------
  v_report_pct := TO_NUMBER(PKG_CTL_COMMON.GET_PARAM('REPORT', 'LARGE_EXP_REPORT_PCT'));
  v_limit_pct  := TO_NUMBER(PKG_CTL_COMMON.GET_PARAM('REPORT', 'LARGE_EXP_LIMIT_PCT'));
  --
  -- 入力件数（対象月のグループ数）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM MRT_LARGE_EXPOSURE_M le
   WHERE le.BASE_MONTH = v_month;
  -- ------------------------------------------------------------------
  -- 3. 対象月の行を削除（再実行に備える）
  -- ------------------------------------------------------------------
  DELETE FROM RPT_LARGE_EXPOSURE_M
   WHERE BASE_MONTH = v_month;
  -- ------------------------------------------------------------------
  -- 4. 報告対象のグループを抜き出す
  --    グループ名は、対象月の末日に有効な与信グループの行から取る
  --    （同じグループに複数行あれば MAX）
  -- ------------------------------------------------------------------
  INSERT INTO RPT_LARGE_EXPOSURE_M (
         BASE_MONTH, GROUP_CD, GROUP_NAME,
         CUST_CNT, EXPOSURE_AMT, CAPITAL_RATIO, LIMIT_EXCEED_FLG,
         INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS)
  SELECT le.BASE_MONTH,
         le.GROUP_CD,
         gn.grp_name,
         le.CUST_CNT,
         le.EXPOSURE_AMT,
         le.CAPITAL_RATIO,
         CASE WHEN le.CAPITAL_RATIO >= v_limit_pct THEN '1' ELSE '0' END,
         v_proc_date,
         v_proc_date,
         v_run_id,
         SYSTIMESTAMP
    FROM MRT_LARGE_EXPOSURE_M le
    LEFT OUTER JOIN (
           SELECT cg.GROUP_CD        AS grp_cd,
                  MAX(cg.GROUP_NAME) AS grp_name
             FROM DWH_CREDIT_GROUP cg
            WHERE v_month_end BETWEEN cg.EFF_FROM AND cg.EFF_TO
            GROUP BY cg.GROUP_CD
         ) gn
      ON gn.grp_cd = le.GROUP_CD
   WHERE le.BASE_MONTH    = v_month
     AND le.CAPITAL_RATIO >= v_report_pct;
  v_out_cnt := SQL%ROWCOUNT;
  -- ------------------------------------------------------------------
  -- 5. 行内上限を超えたグループがあれば件数を残す（担当部署への連絡用）
  -- ------------------------------------------------------------------
  SELECT COUNT(*)
    INTO v_over_cnt
    FROM MRT_LARGE_EXPOSURE_M le
   WHERE le.BASE_MONTH    = v_month
     AND le.CAPITAL_RATIO >= v_report_pct
     AND le.CAPITAL_RATIO >= v_limit_pct;
  IF v_over_cnt > 0 THEN
    PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'W', 'RPT0301',
      '行内上限（自己資本比 ' || v_limit_pct || '%）を超えるグループがあります（'
      || v_over_cnt || ' グループ）',
      'BASE_MONTH=' || TO_CHAR(v_month, 'YYYYMM'));
  END IF;
  -- ------------------------------------------------------------------
  -- 6. 確定・実行終了
  -- ------------------------------------------------------------------
  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_RPT_LARGE_EXPOSURE;
/
