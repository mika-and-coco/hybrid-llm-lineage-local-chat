SET DEFINE OFF
-- ====================================================================
-- プログラムID : PRC_DWH_CREDIT_GROUP
-- 名称         : 与信グループ統合
-- 概要         : 与信グループ（STG_CIF_GROUP、毎日全件）を有効期間つきで
--                DWH_CREDIT_GROUP に反映する。
-- 入力         : STG_CIF_GROUP
-- 出力         : DWH_CREDIT_GROUP
-- 呼び出し     : JN_D05_DWH_CUST/D05_030
-- 備考         : 同じ顧客が時期をずらして別グループに属することがある
--                （グループ替え）。その場合は顧客 1 人に履歴が複数行になる。
--                有効終了日が空欄の行は無期限（9999-12-31）とする。
-- 更新履歴
--   2021-04-01  初版
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_DWH_CREDIT_GROUP (
  p_job_id IN VARCHAR2
)
IS
  c_program_id CONSTANT VARCHAR2(30) := 'PRC_DWH_CREDIT_GROUP';
  v_run_id     NUMBER;
  v_proc_date  DATE;
  v_in_cnt     NUMBER := 0;
  v_out_cnt    NUMBER := 0;
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM STG_CIF_GROUP
   WHERE PROC_DATE = v_proc_date;
  --
  -- グループ・顧客・有効開始日の単位で反映する
  --
  MERGE INTO DWH_CREDIT_GROUP t
  USING (
    SELECT g.GROUP_CD,
           g.CUST_NO,
           TO_DATE(g.EFF_FROM_YMD, 'YYYYMMDD')                            AS EFF_FROM,
           NVL(TO_DATE(g.EFF_TO_YMD, 'YYYYMMDD'), DATE '9999-12-31')      AS EFF_TO,
           g.GROUP_NAME,
           g.ROLE_KBN
      FROM STG_CIF_GROUP g
     WHERE g.PROC_DATE = v_proc_date
  ) s
  ON (t.GROUP_CD = s.GROUP_CD AND t.CUST_NO = s.CUST_NO AND t.EFF_FROM = s.EFF_FROM)
  WHEN MATCHED THEN UPDATE
     SET t.EFF_TO        = s.EFF_TO,
         t.GROUP_NAME    = s.GROUP_NAME,
         t.ROLE_KBN      = s.ROLE_KBN,
         t.UPD_PROC_DATE = v_proc_date,
         t.UPD_TS        = SYSTIMESTAMP
  WHEN NOT MATCHED THEN INSERT (
         GROUP_CD, CUST_NO, EFF_FROM, EFF_TO, GROUP_NAME, ROLE_KBN,
         INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS
       ) VALUES (
         s.GROUP_CD, s.CUST_NO, s.EFF_FROM, s.EFF_TO, s.GROUP_NAME, s.ROLE_KBN,
         v_proc_date, v_proc_date, v_run_id, SYSTIMESTAMP
       );
  v_out_cnt := SQL%ROWCOUNT;
  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_DWH_CREDIT_GROUP;
/
SHOW ERRORS
