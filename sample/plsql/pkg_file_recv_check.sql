SET DEFINE OFF
-- ====================================================================
-- プログラムID : PKG_FILE_RECV_CHECK
-- 名称         : 受信ファイル件数照合
-- 概要         : 取込シェルが CTL_FILE_RECV に記録したトレーラ件数と、
--                STG 表の取込件数を照合する。不一致が 1 件でもあれば
--                ジョブを異常終了させる。
-- 入力         : STG_CIF_CUSTOMER、STG_CIF_ADDRESS、STG_CIF_GROUP、
--                STG_LN_CONTRACT、STG_LN_BALANCE、STG_LN_REPAY_SCHED、
--                STG_LN_REPAY_RESULT、STG_LN_COLLATERAL、STG_LN_GUARANTEE、
--                STG_ACC_BALANCE、STG_ACC_TXN、STG_SIN_RATING、CTL_FILE_RECV
-- 出力         : CTL_FILE_RECV
-- 呼び出し     : run_plsql.sh PKG_FILE_RECV_CHECK <群>（CIF / LOAN / ACC / SIN）
-- 備考         : 群ごとのファイルと STG 表の対応は CASE で固定に持つ。
-- 更新履歴
--   2021-04-01  初版
--   2022-11-07  自己査定結果（SIN）を追加
-- ====================================================================
CREATE OR REPLACE PACKAGE PKG_FILE_RECV_CHECK
IS
  -- 入口（p_arg に群を渡す）
  PROCEDURE RUN (
    p_job_id IN VARCHAR2,
    p_arg    IN VARCHAR2
  );
END PKG_FILE_RECV_CHECK;
/
SHOW ERRORS
CREATE OR REPLACE PACKAGE BODY PKG_FILE_RECV_CHECK
IS
  c_program_id CONSTANT VARCHAR2(30) := 'PKG_FILE_RECV_CHECK';
  TYPE t_file_list IS TABLE OF VARCHAR2(20);
  -- ------------------------------------------------------------------
  -- 群に属するファイルID
  -- ------------------------------------------------------------------
  FUNCTION FILE_LIST (
    p_group IN VARCHAR2
  ) RETURN t_file_list
  IS
  BEGIN
    RETURN CASE p_group
             WHEN 'CIF'  THEN t_file_list('CIF_CUSTOMER', 'CIF_ADDRESS', 'CIF_GROUP')
             WHEN 'LOAN' THEN t_file_list('LN_CONTRACT', 'LN_BALANCE', 'LN_REPAY_SCHED',
                                          'LN_REPAY_RESULT', 'LN_COLLATERAL', 'LN_GUARANTEE')
             WHEN 'ACC'  THEN t_file_list('ACC_BALANCE', 'ACC_TXN')
             WHEN 'SIN'  THEN t_file_list('SIN_RATING')
             ELSE t_file_list()
           END;
  END FILE_LIST;
  -- ------------------------------------------------------------------
  -- ファイルIDに対応する STG 表の当日件数
  -- ------------------------------------------------------------------
  FUNCTION COUNT_STG (
    p_file_id   IN VARCHAR2,
    p_proc_date IN DATE
  ) RETURN NUMBER
  IS
    v_cnt NUMBER;
  BEGIN
    CASE p_file_id
      WHEN 'CIF_CUSTOMER' THEN
        SELECT COUNT(*) INTO v_cnt FROM STG_CIF_CUSTOMER WHERE PROC_DATE = p_proc_date;
      WHEN 'CIF_ADDRESS' THEN
        SELECT COUNT(*) INTO v_cnt FROM STG_CIF_ADDRESS WHERE PROC_DATE = p_proc_date;
      WHEN 'CIF_GROUP' THEN
        SELECT COUNT(*) INTO v_cnt FROM STG_CIF_GROUP WHERE PROC_DATE = p_proc_date;
      WHEN 'LN_CONTRACT' THEN
        SELECT COUNT(*) INTO v_cnt FROM STG_LN_CONTRACT WHERE PROC_DATE = p_proc_date;
      WHEN 'LN_BALANCE' THEN
        SELECT COUNT(*) INTO v_cnt FROM STG_LN_BALANCE WHERE PROC_DATE = p_proc_date;
      WHEN 'LN_REPAY_SCHED' THEN
        SELECT COUNT(*) INTO v_cnt FROM STG_LN_REPAY_SCHED WHERE PROC_DATE = p_proc_date;
      WHEN 'LN_REPAY_RESULT' THEN
        SELECT COUNT(*) INTO v_cnt FROM STG_LN_REPAY_RESULT WHERE PROC_DATE = p_proc_date;
      WHEN 'LN_COLLATERAL' THEN
        SELECT COUNT(*) INTO v_cnt FROM STG_LN_COLLATERAL WHERE PROC_DATE = p_proc_date;
      WHEN 'LN_GUARANTEE' THEN
        SELECT COUNT(*) INTO v_cnt FROM STG_LN_GUARANTEE WHERE PROC_DATE = p_proc_date;
      WHEN 'ACC_BALANCE' THEN
        SELECT COUNT(*) INTO v_cnt FROM STG_ACC_BALANCE WHERE PROC_DATE = p_proc_date;
      WHEN 'ACC_TXN' THEN
        SELECT COUNT(*) INTO v_cnt FROM STG_ACC_TXN WHERE PROC_DATE = p_proc_date;
      WHEN 'SIN_RATING' THEN
        SELECT COUNT(*) INTO v_cnt FROM STG_SIN_RATING WHERE PROC_DATE = p_proc_date;
    END CASE;
    RETURN v_cnt;
  END COUNT_STG;
  -- ------------------------------------------------------------------
  -- 入口
  -- ------------------------------------------------------------------
  PROCEDURE RUN (
    p_job_id IN VARCHAR2,
    p_arg    IN VARCHAR2
  )
  IS
    v_run_id      NUMBER;
    v_proc_date   DATE;
    v_group       VARCHAR2(10);
    v_files       t_file_list;
    v_loaded_cnt  NUMBER;
    v_trailer_cnt NUMBER;
    v_status      VARCHAR2(1);
    v_ng_cnt      PLS_INTEGER := 0;
    v_in_cnt      NUMBER := 0;
    v_out_cnt     NUMBER := 0;
    v_message     VARCHAR2(400);
  BEGIN
    v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
    v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
    v_group     := UPPER(TRIM(p_arg));
    v_files     := FILE_LIST(v_group);
    IF v_files.COUNT = 0 THEN
      RAISE_APPLICATION_ERROR(-20100, '照合する群の指定が不正です: ' || p_arg);
    END IF;
    --
    -- ファイルごとに取込件数を記録し、トレーラ件数と照合する
    --
    FOR i IN 1 .. v_files.COUNT LOOP
      v_loaded_cnt  := COUNT_STG(v_files(i), v_proc_date);
      v_trailer_cnt := NULL;
      v_status      := NULL;
      UPDATE CTL_FILE_RECV
         SET LOADED_CNT   = v_loaded_cnt,
             CHECK_STATUS = CASE WHEN TRAILER_CNT = v_loaded_cnt THEN '1' ELSE '9' END,
             UPD_TS       = SYSTIMESTAMP
       WHERE FILE_ID   = v_files(i)
         AND PROC_DATE = v_proc_date
      RETURNING TRAILER_CNT, CHECK_STATUS INTO v_trailer_cnt, v_status;
      IF SQL%ROWCOUNT = 0 THEN
        -- 取込シェルの記録が無い（受信・取込が終わっていない）
        v_ng_cnt := v_ng_cnt + 1;
        PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'E', 'RCV002',
          '受信ファイル管理に当日の記録がありません', 'FILE_ID=' || v_files(i));
      ELSIF v_status = '9' THEN
        v_ng_cnt := v_ng_cnt + 1;
        PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'E', 'RCV001',
          'トレーラ件数と取込件数が一致しません（トレーラ ' || v_trailer_cnt
          || ' 件、取込 ' || v_loaded_cnt || ' 件）', 'FILE_ID=' || v_files(i));
      END IF;
      v_in_cnt  := v_in_cnt + NVL(v_trailer_cnt, 0);
      v_out_cnt := v_out_cnt + v_loaded_cnt;
    END LOOP;
    --
    -- 照合結果は不一致でも残す
    --
    COMMIT;
    IF v_ng_cnt > 0 THEN
      v_message := '受信ファイルの件数照合で不一致があります（群 ' || v_group
                || '、' || v_ng_cnt || ' ファイル）';
      PKG_CTL_COMMON.FAIL_RUN(v_run_id, v_message);
      RAISE_APPLICATION_ERROR(-20101, v_message);
    END IF;
    PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
  EXCEPTION
    WHEN OTHERS THEN
      -- 不一致（-20101）は記録済みなので、そのまま上げる
      IF SQLCODE = -20101 THEN
        RAISE;
      END IF;
      ROLLBACK;
      PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
      RAISE;
  END RUN;
END PKG_FILE_RECV_CHECK;
/
SHOW ERRORS
