SET DEFINE OFF
-- ====================================================================
-- プログラムID : PRC_DWH_DEPOSIT_TXN
-- 名称         : 入出金明細蓄積
-- 概要         : 当日分の入出金明細（STG_ACC_TXN）を DWH_DEPOSIT_TXN に
--                蓄積する。取引金額が数値にならない行は入れずに、
--                エラーログ（重要度 W、コード TXN001）に記録する。
-- 入力         : STG_ACC_TXN
-- 出力         : DWH_DEPOSIT_TXN、CTL_ERROR_LOG
-- 呼び出し     : JN_D07_DWH_ACC/D07_020
-- 備考         : 再実行に備え、STG にあるキー（取引日・口座番号・取引通番）の
--                行を先に削除してから入れる。
--                除外した行は先頭 100 件をログファイルにも出す（翌朝の確認用）。
-- 更新履歴
--   2021-04-01  初版
--   2023-10-02  金額の検査を VALIDATE_CONVERSION に変更し、除外行の記録を追加
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_DWH_DEPOSIT_TXN (
  p_job_id IN VARCHAR2
)
IS
  c_program_id CONSTANT VARCHAR2(30) := 'PRC_DWH_DEPOSIT_TXN';
  c_err_code   CONSTANT VARCHAR2(10) := 'TXN001';
  c_err_msg    CONSTANT VARCHAR2(100) := '取引金額が数値でないため取り込みませんでした';
  c_log_max    CONSTANT PLS_INTEGER := 100;
  v_run_id     NUMBER;
  v_proc_date  DATE;
  v_in_cnt     NUMBER := 0;
  v_del_cnt    NUMBER := 0;
  v_out_cnt    NUMBER := 0;
  v_reject_cnt NUMBER := 0;
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM STG_ACC_TXN
   WHERE PROC_DATE = v_proc_date;
  --
  -- 1. 再実行に備え、STG にあるキーと同じ行を削除する
  --
  DELETE FROM DWH_DEPOSIT_TXN d
   WHERE (d.TXN_DATE, d.ACC_NO, d.TXN_SEQ) IN
         (SELECT TO_DATE(x.TXN_YMD, 'YYYYMMDD'), x.ACC_NO, x.TXN_SEQ
            FROM STG_ACC_TXN x
           WHERE x.PROC_DATE = v_proc_date);
  v_del_cnt := SQL%ROWCOUNT;
  --
  -- 2. 取引金額が数値として正しい行を入れる
  --
  INSERT INTO DWH_DEPOSIT_TXN (
    TXN_DATE, ACC_NO, TXN_SEQ, DR_CR_KBN, TXN_AMT, BALANCE_AFTER, TXN_CD,
    COUNTERPARTY_NAME, MEMO, INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS
  )
  SELECT TO_DATE(x.TXN_YMD, 'YYYYMMDD'),
         x.ACC_NO,
         x.TXN_SEQ,
         x.DR_CR_KBN,
         TO_NUMBER(x.TXN_AMT),
         TO_NUMBER(x.BALANCE_AFTER),
         x.TXN_CD,
         x.COUNTERPARTY_NAME,
         x.MEMO,
         v_proc_date,
         v_proc_date,
         v_run_id,
         SYSTIMESTAMP
    FROM STG_ACC_TXN x
   WHERE x.PROC_DATE = v_proc_date
     AND x.TXN_AMT IS NOT NULL
     AND VALIDATE_CONVERSION(x.TXN_AMT AS NUMBER) = 1;
  v_out_cnt := SQL%ROWCOUNT;
  --
  -- 3. 取引金額が正しくない行をエラーログに記録する
  --
  INSERT INTO CTL_ERROR_LOG (
    LOG_ID, RUN_ID, PROGRAM_ID, LOG_TS, SEVERITY, ERR_CODE, ERR_MSG, KEY_INFO
  )
  SELECT SEQ_CTL_LOG_ID.NEXTVAL,
         v_run_id,
         c_program_id,
         SYSTIMESTAMP,
         'W',
         c_err_code,
         c_err_msg,
         SUBSTR('ACC_NO=' || x.ACC_NO || ' NAME=' || x.COUNTERPARTY_NAME
                || ' AMT=' || x.TXN_AMT, 1, 400)
    FROM STG_ACC_TXN x
   WHERE x.PROC_DATE = v_proc_date
     AND (x.TXN_AMT IS NULL
          OR VALIDATE_CONVERSION(x.TXN_AMT AS NUMBER) = 0);
  v_reject_cnt := SQL%ROWCOUNT;
  COMMIT;
  --
  -- 4. 除外があれば、先頭 100 件をログファイルにも出す
  --
  IF v_reject_cnt > 0 THEN
    FOR r_rej IN (SELECT x.ACC_NO, x.COUNTERPARTY_NAME, x.TXN_AMT
                    FROM STG_ACC_TXN x
                   WHERE x.PROC_DATE = v_proc_date
                     AND (x.TXN_AMT IS NULL
                          OR VALIDATE_CONVERSION(x.TXN_AMT AS NUMBER) = 0)
                   ORDER BY x.LOAD_SEQ
                   FETCH FIRST c_log_max ROWS ONLY)
    LOOP
      PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'W', c_err_code, c_err_msg,
        'ACC_NO=' || r_rej.ACC_NO || ' NAME=' || r_rej.COUNTERPARTY_NAME
        || ' AMT=' || r_rej.TXN_AMT);
    END LOOP;
    PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'W', c_err_code,
      '取引金額が数値でない行を ' || v_reject_cnt || ' 件除外しました', NULL);
  END IF;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_DWH_DEPOSIT_TXN;
/
SHOW ERRORS
