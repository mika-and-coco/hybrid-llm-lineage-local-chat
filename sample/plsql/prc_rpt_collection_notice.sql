SET DEFINE OFF
-- ====================================================================
-- 名前      : PRC_RPT_COLLECTION_NOTICE
-- 概要      : 督促リスト作成。
--             督促対象に氏名・連絡先・住所を付けて、営業店システムに送る
--             督促リスト（当日分）を作る。
--             死亡・解散の顧客は相続担当が別に扱うため、リストに載せない。
-- 呼び出し  : JN_D10_RPT_DAILY/D10_020（run_plsql.sh 経由）
-- 引数      : p_job_id  ジョブID
-- 入力      : MRT_COLLECTION_LIST、DWH_CUSTOMER、DWH_CUSTOMER_CONTACT
-- 出力      : RPT_COLLECTION_NOTICE
-- 再実行    : 当日分を削除してから作り直すので、何度流してもよい
-- 更新履歴  :
--   2018-11-05  新規作成
--   2019-09-30  携帯電話番号・カナ氏名を追加
--   2021-04-12  死亡・解散フラグの顧客を除くようにした（相続担当へ移管）
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_RPT_COLLECTION_NOTICE (
  p_job_id IN VARCHAR2
)
IS
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_RPT_COLLECTION_NOTICE';
  v_run_id      NUMBER;
  v_proc_date   DATE;
  v_in_cnt      NUMBER := 0;
  v_excl_cnt    NUMBER := 0;
  v_out_cnt     NUMBER := 0;
BEGIN
  -- ------------------------------------------------------------------
  -- 1. 実行開始・処理日の取得
  -- ------------------------------------------------------------------
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  --
  -- 入力件数（当日の督促対象）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM MRT_COLLECTION_LIST ml
   WHERE ml.BASE_DATE = v_proc_date;
  -- ------------------------------------------------------------------
  -- 2. 当日分を削除（再実行に備える）
  -- ------------------------------------------------------------------
  DELETE FROM RPT_COLLECTION_NOTICE
   WHERE BASE_DATE = v_proc_date;
  -- ------------------------------------------------------------------
  -- 3. 督促リストの作成
  --    督促対象（当日）に、顧客（現在の行）と主たる住所（住所連番 1）を
  --    顧客番号で外部結合する。死亡・解散フラグが '1' の顧客は除く。
  -- ------------------------------------------------------------------
  INSERT INTO RPT_COLLECTION_NOTICE (
         BASE_DATE, BRANCH_CD, LOAN_NO,
         CUST_NAME_KANJI, CUST_NAME_KANA, TEL_NO, MOBILE_NO, ADDRESS,
         OLDEST_DUE_DATE, UNPAID_AMT, COLLECTION_STAGE, PAY_ACC_NO, DEPOSIT_BAL,
         INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS)
  SELECT ml.BASE_DATE,
         ml.BRANCH_CD,
         ml.LOAN_NO,
         cu.CUST_NAME_KANJI,
         cu.CUST_NAME_KANA,
         ct.TEL_NO,
         ct.MOBILE_NO,
         ct.ADDRESS1 || ' ' || ct.ADDRESS2,
         ml.OLDEST_DUE_DATE,
         ml.UNPAID_AMT,
         ml.COLLECTION_STAGE,
         ml.PAY_ACC_NO,
         ml.DEPOSIT_BAL,
         v_proc_date,
         v_proc_date,
         v_run_id,
         SYSTIMESTAMP
    FROM MRT_COLLECTION_LIST ml
    LEFT OUTER JOIN DWH_CUSTOMER cu
      ON cu.CUST_NO     = ml.CUST_NO
     AND cu.CURRENT_FLG = '1'
    LEFT OUTER JOIN DWH_CUSTOMER_CONTACT ct
      ON ct.CUST_NO  = ml.CUST_NO
     AND ct.ADDR_SEQ = 1
   WHERE ml.BASE_DATE = v_proc_date
     AND NVL(cu.DECEASED_FLG, '0') <> '1';
  v_out_cnt  := SQL%ROWCOUNT;
  v_excl_cnt := v_in_cnt - v_out_cnt;
  -- ------------------------------------------------------------------
  -- 4. 除外件数の記録（件数だけを残す）
  -- ------------------------------------------------------------------
  IF v_excl_cnt > 0 THEN
    PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'I', NULL,
      '死亡・解散の顧客を督促リストから除外しました（' || v_excl_cnt || ' 件）', NULL);
  END IF;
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
END PRC_RPT_COLLECTION_NOTICE;
/
