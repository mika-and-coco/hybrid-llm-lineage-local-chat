SET DEFINE OFF
-- ====================================================================
-- プログラムID : PRC_STG_SIN_RATING_LOAD
-- 名称         : 自己査定結果取込
-- 概要         : 審査システムから届いた自己査定結果（外部表）を検査し、
--                対象月の行を STG_SIN_RATING に取り込む。
-- 入力         : STG_SIN_RATING_EXT（MST_OBLIGOR_CLASS で区分を検査）
-- 出力         : STG_SIN_RATING
-- 呼び出し     : SH_LOAD_SIN から run_plsql.sh 経由
-- 備考         : 取込件数の照合（CTL_FILE_RECV）は PKG_FILE_RECV_CHECK が行う。
--                除外した行のログには外部表の行番号だけを出す。
-- 更新履歴
--   2022-11-07  初版
--   2023-05-15  顧客番号の桁数検査を追加
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_STG_SIN_RATING_LOAD (
  p_job_id IN VARCHAR2
)
IS
  c_program_id CONSTANT VARCHAR2(30) := 'PRC_STG_SIN_RATING_LOAD';
  v_run_id     NUMBER;
  v_proc_date  DATE;
  v_base_ym    VARCHAR2(6);
  v_in_cnt     NUMBER := 0;
  v_out_cnt    NUMBER := 0;
  v_reject_cnt NUMBER := 0;
  v_reject_key VARCHAR2(400);
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  v_base_ym   := TO_CHAR(PKG_CTL_COMMON.GET_PROC_MONTH, 'YYYYMM');
  --
  -- 取込先を空にする
  --
  EXECUTE IMMEDIATE 'TRUNCATE TABLE STG_SIN_RATING';
  --
  -- 対象月の行を取り込む（債務者区分がマスタにあり、顧客番号が 10 桁の数字の行）
  --
  INSERT INTO STG_SIN_RATING (
    PROC_DATE, LOAD_SEQ, CUST_NO, BASE_YM, OBLIGOR_CLASS, PREV_OBLIGOR_CLASS,
    ASSESS_YMD, ASSESSOR_ID, RESTRUCT_KBN, REMARKS
  )
  SELECT v_proc_date,
         ROWNUM,
         e.CUST_NO,
         e.BASE_YM,
         e.OBLIGOR_CLASS,
         e.PREV_OBLIGOR_CLASS,
         e.ASSESS_YMD,
         e.ASSESSOR_ID,
         e.RESTRUCT_KBN,
         e.REMARKS
    FROM STG_SIN_RATING_EXT e
   WHERE e.BASE_YM = v_base_ym
     AND REGEXP_LIKE(e.CUST_NO, '^[0-9]{10}$')
     AND EXISTS (SELECT 1
                   FROM MST_OBLIGOR_CLASS oc
                  WHERE oc.OBLIGOR_CLASS = e.OBLIGOR_CLASS);
  v_out_cnt := SQL%ROWCOUNT;
  --
  -- 除外した行の件数と外部表の行番号を求める
  --
  SELECT COUNT(*),
         SUM(CASE WHEN x.IS_VALID = 0 THEN 1 ELSE 0 END),
         SUBSTR(LISTAGG(CASE WHEN x.IS_VALID = 0 AND x.EXT_ROW_NO IS NOT NULL
                             THEN TO_CHAR(x.EXT_ROW_NO) END, ',' ON OVERFLOW TRUNCATE '...' WITHOUT COUNT)
                  WITHIN GROUP (ORDER BY x.EXT_ROW_NO), 1, 380)
    INTO v_in_cnt, v_reject_cnt, v_reject_key
    FROM (SELECT r.EXT_ROW_NO,
                 CASE WHEN REGEXP_LIKE(r.CUST_NO, '^[0-9]{10}$')
                       AND EXISTS (SELECT 1
                                     FROM MST_OBLIGOR_CLASS oc
                                    WHERE oc.OBLIGOR_CLASS = r.OBLIGOR_CLASS)
                      THEN 1 ELSE 0
                 END AS IS_VALID
            FROM (SELECT ROWNUM AS EXT_ROW_NO, e.CUST_NO, e.BASE_YM, e.OBLIGOR_CLASS
                    FROM STG_SIN_RATING_EXT e) r
           WHERE r.BASE_YM = v_base_ym) x;
  IF v_reject_cnt > 0 THEN
    PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'W', 'SIN001',
      '債務者区分または顧客番号が不正な行を取り込みませんでした（' || v_reject_cnt || ' 件）',
      'EXT_ROW=' || v_reject_key);
  END IF;
  IF v_out_cnt = 0 THEN
    PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'W', 'SIN002',
      '対象月の自己査定結果が 0 件です', 'BASE_YM=' || v_base_ym);
  END IF;
  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    -- 外部表の読み込みエラー（ORA-29913 / KUP-）もここで記録して上げる
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_STG_SIN_RATING_LOAD;
/
SHOW ERRORS
