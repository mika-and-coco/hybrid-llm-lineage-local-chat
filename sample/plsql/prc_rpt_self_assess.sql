SET DEFINE OFF
-- ====================================================================
-- 名前      : PRC_RPT_SELF_ASSESS
-- 概要      : 自己査定集計作成（当局向け）。
--             引当基礎集計（債務者ごと）を債務者区分ごとにまとめ、
--             先数・債権額・保全額・未保全額・引当額を出す。
-- 呼び出し  : JN_M04_RPT_REG/M04_020（run_plsql.sh 経由）
-- 引数      : p_job_id  ジョブID
-- 入力      : MRT_PROVISION_BASE_M
-- 出力      : RPT_SELF_ASSESS_M
-- 再実行    : 対象月の行を削除してから作り直すので、何度流してもよい
-- 更新履歴  :
--   2019-03-18  新規作成
--   2021-10-04  未保全額の列を追加
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_RPT_SELF_ASSESS (
  p_job_id IN VARCHAR2
)
IS
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_RPT_SELF_ASSESS';
  v_run_id      NUMBER;
  v_proc_date   DATE;
  v_month       DATE;
  v_in_cnt      NUMBER := 0;
  v_out_cnt     NUMBER := 0;
BEGIN
  -- ------------------------------------------------------------------
  -- 1. 実行開始・処理日と対象月の取得
  -- ------------------------------------------------------------------
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  v_month     := PKG_CTL_COMMON.GET_PROC_MONTH;
  --
  -- 入力件数（対象月の債務者数）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM MRT_PROVISION_BASE_M pb
   WHERE pb.BASE_MONTH = v_month;
  --
  -- 引当基礎が 1 件も無いときは、前段（引当基礎集計）が終わっていない
  -- 可能性があるので警告を残す（空の集計のまま処理は続ける）
  IF v_in_cnt = 0 THEN
    PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'W', 'RPT0201',
      '対象月の引当基礎集計がありません',
      'BASE_MONTH=' || TO_CHAR(v_month, 'YYYYMM'));
  END IF;
  -- ------------------------------------------------------------------
  -- 2. 対象月の行を削除（再実行に備える）
  -- ------------------------------------------------------------------
  DELETE FROM RPT_SELF_ASSESS_M
   WHERE BASE_MONTH = v_month;
  -- ------------------------------------------------------------------
  -- 3. 債務者区分ごとに集計
  --    引当基礎集計は債務者ごとに 1 行なので、行数がそのまま先数になる
  -- ------------------------------------------------------------------
  INSERT INTO RPT_SELF_ASSESS_M (
         BASE_MONTH, OBLIGOR_CLASS,
         CUST_CNT, LOAN_BAL, SECURED_AMT, UNSECURED_AMT, PROVISION_AMT,
         INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS)
  SELECT v_month,
         pb.OBLIGOR_CLASS,
         COUNT(*),
         SUM(pb.LOAN_BAL),
         SUM(pb.SECURED_AMT),
         SUM(pb.UNSECURED_AMT),
         SUM(pb.PROVISION_AMT),
         v_proc_date,
         v_proc_date,
         v_run_id,
         SYSTIMESTAMP
    FROM MRT_PROVISION_BASE_M pb
   WHERE pb.BASE_MONTH = v_month
   GROUP BY pb.OBLIGOR_CLASS;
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
END PRC_RPT_SELF_ASSESS;
/
