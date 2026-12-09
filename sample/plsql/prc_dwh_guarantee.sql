SET DEFINE OFF
-- ====================================================================
-- プログラムID : PRC_DWH_GUARANTEE
-- 名称         : 保証統合
-- 概要         : 保証（STG_LN_GUARANTEE、毎日全件）を DWH_GUARANTEE に
--                最新状態で反映する。全件ファイルなので、STG に無い保証は
--                削除する。
-- 入力         : STG_LN_GUARANTEE
-- 出力         : DWH_GUARANTEE
-- 呼び出し     : JN_D06_DWH_LOAN/D06_060
-- 備考         : 保証人区分 1:保証会社 2:個人 3:法人。保全配分で使うのは
--                保証会社の保証だけ（PRC_COLLATERAL_ALLOC 側で絞る）。
-- 更新履歴
--   2021-04-01  初版
--   2022-12-05  当日分が 0 件のときに止めるよう修正
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_DWH_GUARANTEE (
  p_job_id IN VARCHAR2
)
IS
  c_program_id CONSTANT VARCHAR2(30) := 'PRC_DWH_GUARANTEE';
  v_run_id     NUMBER;
  v_proc_date  DATE;
  v_in_cnt     NUMBER := 0;
  v_merge_cnt  NUMBER := 0;
  v_del_cnt    NUMBER := 0;
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  --
  -- 当日の受信が無いまま全件削除しないよう、件数を確かめる
  --
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM STG_LN_GUARANTEE
   WHERE PROC_DATE = v_proc_date;
  IF v_in_cnt = 0 THEN
    RAISE_APPLICATION_ERROR(-20133, 'STG_LN_GUARANTEE に当日分がありません');
  END IF;
  --
  -- 1. 保証番号で反映する
  --
  MERGE INTO DWH_GUARANTEE t
  USING (
    SELECT g.GUARANTEE_NO,
           g.LOAN_NO,
           g.GUARANTOR_KBN,
           g.GUARANTOR_CUST_NO,
           g.GUARANTOR_NAME,
           TO_NUMBER(g.GUARANTEE_AMT)           AS GUARANTEE_AMT,
           g.GUARANTEE_CO_CD,
           TO_DATE(g.EFF_FROM_YMD, 'YYYYMMDD')  AS EFF_FROM,
           TO_DATE(g.EFF_TO_YMD, 'YYYYMMDD')    AS EFF_TO
      FROM STG_LN_GUARANTEE g
     WHERE g.PROC_DATE = v_proc_date
  ) s
  ON (t.GUARANTEE_NO = s.GUARANTEE_NO)
  WHEN MATCHED THEN UPDATE
     SET t.LOAN_NO           = s.LOAN_NO,
         t.GUARANTOR_KBN     = s.GUARANTOR_KBN,
         t.GUARANTOR_CUST_NO = s.GUARANTOR_CUST_NO,
         t.GUARANTOR_NAME    = s.GUARANTOR_NAME,
         t.GUARANTEE_AMT     = s.GUARANTEE_AMT,
         t.GUARANTEE_CO_CD   = s.GUARANTEE_CO_CD,
         t.EFF_FROM          = s.EFF_FROM,
         t.EFF_TO            = s.EFF_TO,
         t.UPD_PROC_DATE     = v_proc_date,
         t.UPD_TS            = SYSTIMESTAMP
  WHEN NOT MATCHED THEN INSERT (
         GUARANTEE_NO, LOAN_NO, GUARANTOR_KBN, GUARANTOR_CUST_NO, GUARANTOR_NAME,
         GUARANTEE_AMT, GUARANTEE_CO_CD, EFF_FROM, EFF_TO,
         INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS
       ) VALUES (
         s.GUARANTEE_NO, s.LOAN_NO, s.GUARANTOR_KBN, s.GUARANTOR_CUST_NO, s.GUARANTOR_NAME,
         s.GUARANTEE_AMT, s.GUARANTEE_CO_CD, s.EFF_FROM, s.EFF_TO,
         v_proc_date, v_proc_date, v_run_id, SYSTIMESTAMP
       );
  v_merge_cnt := SQL%ROWCOUNT;
  --
  -- 2. STG に無くなった保証を削除する
  --
  DELETE FROM DWH_GUARANTEE t
   WHERE NOT EXISTS (SELECT 1
                       FROM STG_LN_GUARANTEE g
                      WHERE g.PROC_DATE    = v_proc_date
                        AND g.GUARANTEE_NO = t.GUARANTEE_NO);
  v_del_cnt := SQL%ROWCOUNT;
  COMMIT;
  PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'I', 'GUA001',
    '保証を反映しました（反映 ' || v_merge_cnt || ' 件、削除 ' || v_del_cnt || ' 件）', NULL);
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_merge_cnt + v_del_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_DWH_GUARANTEE;
/
SHOW ERRORS
