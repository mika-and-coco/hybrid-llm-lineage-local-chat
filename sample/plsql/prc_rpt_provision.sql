SET DEFINE OFF
-- ====================================================================
-- 名前      : PRC_RPT_PROVISION
-- 概要      : 引当金算定基礎作成。
--             引当基礎集計（債務者ごと）を債務者区分ごとにまとめ、
--             対象月の末日に有効な引当率を付けて、リスク管理システムに送る
--             引当金算定基礎を作る。
-- 呼び出し  : JN_M04_RPT_REG/M04_050（run_plsql.sh 経由）
-- 引数      : p_job_id  ジョブID
-- 入力      : MRT_PROVISION_BASE_M、MST_PROVISION_RATE
-- 出力      : RPT_PROVISION_M
-- 再実行    : 対象月の行を削除してから作り直すので、何度流してもよい
-- 更新履歴  :
--   2019-03-18  新規作成
--   2020-04-06  引当率を適用期間つきのマスタから取るようにした
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_RPT_PROVISION (
  p_job_id IN VARCHAR2
)
IS
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_RPT_PROVISION';
  v_run_id      NUMBER;
  v_proc_date   DATE;
  v_month       DATE;
  v_month_end   DATE;
  v_in_cnt      NUMBER := 0;
  v_out_cnt     NUMBER := 0;
  v_norate_cnt  NUMBER := 0;
BEGIN
  -- ------------------------------------------------------------------
  -- 1. 実行開始・処理日と対象月の取得
  -- ------------------------------------------------------------------
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  v_month     := PKG_CTL_COMMON.GET_PROC_MONTH;
  v_month_end := LAST_DAY(v_month);
  --
  -- 入力件数（対象月の債務者数）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM MRT_PROVISION_BASE_M pb
   WHERE pb.BASE_MONTH = v_month;
  -- ------------------------------------------------------------------
  -- 2. 引当率の確認
  --    対象月に出てくる債務者区分に、月末日で有効な引当率が無ければ
  --    報告を作らずに止める（率の無い区分が黙って落ちるのを防ぐ）
  -- ------------------------------------------------------------------
  SELECT COUNT(*)
    INTO v_norate_cnt
    FROM (SELECT DISTINCT pb.OBLIGOR_CLASS AS cls_cd
            FROM MRT_PROVISION_BASE_M pb
           WHERE pb.BASE_MONTH = v_month) oc
   WHERE NOT EXISTS (
           SELECT 1
             FROM MST_PROVISION_RATE pr
            WHERE pr.OBLIGOR_CLASS = oc.cls_cd
              AND v_month_end BETWEEN pr.APPLY_FROM AND pr.APPLY_TO);
  IF v_norate_cnt > 0 THEN
    RAISE_APPLICATION_ERROR(-20501,
      '月末日（' || TO_CHAR(v_month_end, 'YYYY-MM-DD') || '）に有効な引当率が無い債務者区分があります（'
      || v_norate_cnt || ' 区分）');
  END IF;
  -- ------------------------------------------------------------------
  -- 3. 対象月の行を削除（再実行に備える）
  -- ------------------------------------------------------------------
  DELETE FROM RPT_PROVISION_M
   WHERE BASE_MONTH = v_month;
  -- ------------------------------------------------------------------
  -- 4. 債務者区分ごとに集計し、適用した引当率を付ける
  -- ------------------------------------------------------------------
  INSERT INTO RPT_PROVISION_M (
         BASE_MONTH, OBLIGOR_CLASS,
         LOAN_BAL, UNSECURED_AMT, PROVISION_RATE, PROVISION_AMT,
         INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS)
  SELECT v_month,
         sm.cls_cd,
         sm.loan_bal_sum,
         sm.unsecured_sum,
         pr.PROVISION_RATE,
         sm.provision_sum,
         v_proc_date,
         v_proc_date,
         v_run_id,
         SYSTIMESTAMP
    FROM (SELECT pb.OBLIGOR_CLASS     AS cls_cd,
                 SUM(pb.LOAN_BAL)      AS loan_bal_sum,
                 SUM(pb.UNSECURED_AMT) AS unsecured_sum,
                 SUM(pb.PROVISION_AMT) AS provision_sum
            FROM MRT_PROVISION_BASE_M pb
           WHERE pb.BASE_MONTH = v_month
           GROUP BY pb.OBLIGOR_CLASS) sm
    JOIN MST_PROVISION_RATE pr
      ON pr.OBLIGOR_CLASS = sm.cls_cd
     AND v_month_end BETWEEN pr.APPLY_FROM AND pr.APPLY_TO;
  v_out_cnt := SQL%ROWCOUNT;
  -- ------------------------------------------------------------------
  -- 5. 確定・実行終了
  -- ------------------------------------------------------------------
  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_RPT_PROVISION;
/
