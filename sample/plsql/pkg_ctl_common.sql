SET DEFINE OFF
-- ====================================================================
-- プログラムID : PKG_CTL_COMMON
-- 名称         : 実行管理共通
-- 概要         : 処理日の取得、パラメータの取得、実行の開始・終了・異常の
--                記録、エラーログの記録を行う。全プログラムから呼ばれる。
-- 入力         : CTL_PROC_DATE、CTL_PARAM
-- 出力         : CTL_JOB_RUN、CTL_ERROR_LOG、DIR_CDWH_LOG/cdwh_YYYYMMDD.log
-- 備考         : 実行管理・ログの書き込みは自律型トランザクションで行い、
--                呼び出し側のトランザクションに影響させない。
--                GET_PROC_DATE・GET_PROC_MONTH・GET_PARAM 以外は例外を外に
--                出さない（ログが書けないことで本処理を止めない）。
-- 更新履歴
--   2021-04-01  初版
--   2022-10-03  LOG_ERROR にログファイルへの追記を追加
--   2024-02-13  メッセージ・対象キーを列の長さで切り詰めるよう修正
-- ====================================================================
CREATE OR REPLACE PACKAGE PKG_CTL_COMMON
IS
  -- 処理日（CTL_PROC_DATE.PROC_DATE）
  FUNCTION GET_PROC_DATE RETURN DATE;
  -- 月次の対象月（CTL_PROC_DATE.PROC_MONTH、月初日）
  FUNCTION GET_PROC_MONTH RETURN DATE;
  -- パラメータの値。行が無ければ NO_DATA_FOUND をそのまま上げる
  FUNCTION GET_PARAM (
    p_group IN VARCHAR2,
    p_key   IN VARCHAR2
  ) RETURN VARCHAR2;
  -- 実行開始。実行IDを返す
  FUNCTION START_RUN (
    p_program_id IN VARCHAR2,
    p_job_id     IN VARCHAR2
  ) RETURN NUMBER;
  -- 正常終了
  PROCEDURE END_RUN (
    p_run_id  IN NUMBER,
    p_in_cnt  IN NUMBER,
    p_out_cnt IN NUMBER
  );
  -- 異常終了
  PROCEDURE FAIL_RUN (
    p_run_id  IN NUMBER,
    p_message IN VARCHAR2
  );
  -- エラーログ（重要度 I:情報 W:警告 E:エラー）
  PROCEDURE LOG_ERROR (
    p_run_id   IN NUMBER,
    p_severity IN VARCHAR2,
    p_err_code IN VARCHAR2,
    p_err_msg  IN VARCHAR2,
    p_key_info IN VARCHAR2
  );
END PKG_CTL_COMMON;
/
SHOW ERRORS
CREATE OR REPLACE PACKAGE BODY PKG_CTL_COMMON
IS
  c_system_id   CONSTANT VARCHAR2(10) := 'CDWH';
  c_log_dir     CONSTANT VARCHAR2(30) := 'DIR_CDWH_LOG';
  -- このセッションで最後に開始した実行（実行IDを持たない呼び出し元のログ用）
  g_run_id      NUMBER;
  g_program_id  VARCHAR2(30);
  -- ------------------------------------------------------------------
  -- 処理日
  -- ------------------------------------------------------------------
  FUNCTION GET_PROC_DATE RETURN DATE
  IS
    v_date DATE;
  BEGIN
    SELECT PROC_DATE
      INTO v_date
      FROM CTL_PROC_DATE
     WHERE SYSTEM_ID = c_system_id;
    RETURN v_date;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20001, 'CTL_PROC_DATE に SYSTEM_ID=' || c_system_id || ' の行がありません');
  END GET_PROC_DATE;
  -- ------------------------------------------------------------------
  -- 月次の対象月
  -- ------------------------------------------------------------------
  FUNCTION GET_PROC_MONTH RETURN DATE
  IS
    v_month DATE;
  BEGIN
    SELECT PROC_MONTH
      INTO v_month
      FROM CTL_PROC_DATE
     WHERE SYSTEM_ID = c_system_id;
    RETURN v_month;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20001, 'CTL_PROC_DATE に SYSTEM_ID=' || c_system_id || ' の行がありません');
  END GET_PROC_MONTH;
  -- ------------------------------------------------------------------
  -- パラメータ
  -- ------------------------------------------------------------------
  FUNCTION GET_PARAM (
    p_group IN VARCHAR2,
    p_key   IN VARCHAR2
  ) RETURN VARCHAR2
  IS
    v_value CTL_PARAM.PARAM_VALUE%TYPE;
  BEGIN
    SELECT PARAM_VALUE
      INTO v_value
      FROM CTL_PARAM
     WHERE PARAM_GROUP = p_group
       AND PARAM_KEY   = p_key;
    RETURN v_value;
  END GET_PARAM;
  -- ------------------------------------------------------------------
  -- 実行開始
  -- ------------------------------------------------------------------
  FUNCTION START_RUN (
    p_program_id IN VARCHAR2,
    p_job_id     IN VARCHAR2
  ) RETURN NUMBER
  IS
    PRAGMA AUTONOMOUS_TRANSACTION;
    v_run_id NUMBER;
  BEGIN
    g_program_id := SUBSTR(p_program_id, 1, 30);
    g_run_id     := NULL;
    v_run_id     := SEQ_CTL_RUN_ID.NEXTVAL;
    INSERT INTO CTL_JOB_RUN (
      RUN_ID, PROGRAM_ID, JOB_ID, PROC_DATE, START_TS, END_TS,
      STATUS, IN_CNT, OUT_CNT, MESSAGE
    ) VALUES (
      v_run_id, g_program_id, SUBSTR(p_job_id, 1, 30), GET_PROC_DATE, SYSTIMESTAMP, NULL,
      'R', NULL, NULL, NULL
    );
    COMMIT;
    g_run_id := v_run_id;
    RETURN v_run_id;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      DBMS_OUTPUT.PUT_LINE('START_RUN 失敗: ' || p_program_id || ' ' || SQLERRM);
      RETURN NULL;
  END START_RUN;
  -- ------------------------------------------------------------------
  -- 正常終了
  -- ------------------------------------------------------------------
  PROCEDURE END_RUN (
    p_run_id  IN NUMBER,
    p_in_cnt  IN NUMBER,
    p_out_cnt IN NUMBER
  )
  IS
    PRAGMA AUTONOMOUS_TRANSACTION;
  BEGIN
    UPDATE CTL_JOB_RUN
       SET STATUS  = 'N',
           END_TS  = SYSTIMESTAMP,
           IN_CNT  = p_in_cnt,
           OUT_CNT = p_out_cnt
     WHERE RUN_ID = p_run_id;
    COMMIT;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      DBMS_OUTPUT.PUT_LINE('END_RUN 失敗: RUN_ID=' || p_run_id || ' ' || SQLERRM);
  END END_RUN;
  -- ------------------------------------------------------------------
  -- 異常終了（エラーログにも残す）
  -- ------------------------------------------------------------------
  PROCEDURE FAIL_RUN (
    p_run_id  IN NUMBER,
    p_message IN VARCHAR2
  )
  IS
    PRAGMA AUTONOMOUS_TRANSACTION;
    v_err_code CTL_ERROR_LOG.ERR_CODE%TYPE;
  BEGIN
    UPDATE CTL_JOB_RUN
       SET STATUS  = 'E',
           END_TS  = SYSTIMESTAMP,
           MESSAGE = SUBSTR(p_message, 1, 1000)
     WHERE RUN_ID = p_run_id;
    COMMIT;
    -- エラーコードはメッセージ先頭の ORA-nnnnn を使う
    IF p_message LIKE 'ORA-%' THEN
      v_err_code := SUBSTR(p_message, 1, 9);
    ELSE
      v_err_code := 'FAIL';
    END IF;
    LOG_ERROR(p_run_id, 'E', v_err_code, p_message, NULL);
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      DBMS_OUTPUT.PUT_LINE('FAIL_RUN 失敗: RUN_ID=' || p_run_id || ' ' || SQLERRM);
  END FAIL_RUN;
  -- ------------------------------------------------------------------
  -- エラーログ（表とログファイルの両方に書く）
  -- ------------------------------------------------------------------
  PROCEDURE LOG_ERROR (
    p_run_id   IN NUMBER,
    p_severity IN VARCHAR2,
    p_err_code IN VARCHAR2,
    p_err_msg  IN VARCHAR2,
    p_key_info IN VARCHAR2
  )
  IS
    PRAGMA AUTONOMOUS_TRANSACTION;
    v_run_id      NUMBER;
    v_program_id  CTL_ERROR_LOG.PROGRAM_ID%TYPE;
    v_log_ts      TIMESTAMP := SYSTIMESTAMP;
    v_file        UTL_FILE.FILE_TYPE;
    v_file_name   VARCHAR2(40);
    v_line        VARCHAR2(32767);
  BEGIN
    -- 実行IDが渡されなければ、このセッションで実行中のものを使う
    v_run_id     := NVL(p_run_id, g_run_id);
    -- プログラムIDはこのセッションで開始したプログラム
    v_program_id := NVL(g_program_id, 'UNKNOWN');
    -- 表への記録
    BEGIN
      INSERT INTO CTL_ERROR_LOG (
        LOG_ID, RUN_ID, PROGRAM_ID, LOG_TS, SEVERITY, ERR_CODE, ERR_MSG, KEY_INFO
      ) VALUES (
        SEQ_CTL_LOG_ID.NEXTVAL, v_run_id, v_program_id, v_log_ts,
        SUBSTR(p_severity, 1, 1), SUBSTR(p_err_code, 1, 10),
        SUBSTR(p_err_msg, 1, 4000), SUBSTR(p_key_info, 1, 400)
      );
      COMMIT;
    EXCEPTION
      WHEN OTHERS THEN
        ROLLBACK;
        DBMS_OUTPUT.PUT_LINE('CTL_ERROR_LOG 記録失敗: ' || SQLERRM);
    END;
    -- ログファイルへの追記（日時 TAB プログラムID TAB 重要度 TAB コード TAB メッセージ TAB 対象キー）
    BEGIN
      v_file_name := 'cdwh_' || TO_CHAR(GET_PROC_DATE, 'YYYYMMDD') || '.log';
      v_line := TO_CHAR(v_log_ts, 'YYYY-MM-DD HH24:MI:SS.FF3')
             || CHR(9) || v_program_id
             || CHR(9) || p_severity
             || CHR(9) || p_err_code
             || CHR(9) || REPLACE(REPLACE(SUBSTR(p_err_msg, 1, 4000), CHR(13), ' '), CHR(10), ' ')
             || CHR(9) || SUBSTR(p_key_info, 1, 400);
      v_file := UTL_FILE.FOPEN(c_log_dir, v_file_name, 'a', 32767);
      UTL_FILE.PUT_LINE(v_file, v_line);
      UTL_FILE.FCLOSE(v_file);
    EXCEPTION
      WHEN OTHERS THEN
        IF UTL_FILE.IS_OPEN(v_file) THEN
          UTL_FILE.FCLOSE(v_file);
        END IF;
        DBMS_OUTPUT.PUT_LINE('ログファイル出力失敗: ' || SQLERRM);
    END;
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      DBMS_OUTPUT.PUT_LINE('LOG_ERROR 失敗: ' || SQLERRM);
  END LOG_ERROR;
END PKG_CTL_COMMON;
/
SHOW ERRORS
