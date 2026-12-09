SET DEFINE OFF
-- ====================================================================
-- プログラムID : PRC_SET_PROC_DATE
-- 名称         : 処理日付更新
-- 概要         : 営業日カレンダーから次の処理日を求め、処理日付管理を進める。
--                p_mode = 'NEXT' : 現在の処理日の翌営業日に進める（通常運用）
--                p_mode = 'SET'  : p_date（YYYYMMDD）の日に設定する（障害時の手修正用）
-- 入力         : MST_CALENDAR
-- 出力         : CTL_PROC_DATE
-- 呼び出し     : SH_DAY_START から run_plsql.sh 経由（引数 NEXT）
-- 備考         : 月次の対象月（PROC_MONTH）は月末営業日に当月の月初日へ進め、
--                それ以外の日は変えない（翌月第5営業日まで前月を対象月とする）。
-- 更新履歴
--   2021-04-01  初版
--   2023-03-06  SET モードを追加
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_SET_PROC_DATE (
  p_job_id IN VARCHAR2,
  p_mode   IN VARCHAR2 DEFAULT 'NEXT',
  p_date   IN VARCHAR2 DEFAULT NULL
)
IS
  c_program_id    CONSTANT VARCHAR2(30) := 'PRC_SET_PROC_DATE';
  v_run_id        NUMBER;
  v_mode          VARCHAR2(10);
  v_cur_date      DATE;
  v_new_date      DATE;
  v_prev_date     DATE;
  v_next_date     DATE;
  v_month_end_flg CHAR(1);
  v_biz_day_flg   CHAR(1);
BEGIN
  v_run_id := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_mode   := UPPER(TRIM(NVL(p_mode, 'NEXT')));
  --
  -- 新しい処理日を決める
  --
  IF v_mode = 'NEXT' THEN
    v_cur_date := PKG_CTL_COMMON.GET_PROC_DATE;
    BEGIN
      SELECT NEXT_BIZ_DATE
        INTO v_new_date
        FROM MST_CALENDAR
       WHERE CAL_DATE = v_cur_date;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        RAISE_APPLICATION_ERROR(-20102,
          '営業日カレンダーに行がありません: ' || TO_CHAR(v_cur_date, 'YYYY-MM-DD'));
    END;
  ELSIF v_mode = 'SET' THEN
    IF p_date IS NULL THEN
      RAISE_APPLICATION_ERROR(-20103, 'SET モードでは処理日（YYYYMMDD）を指定してください');
    END IF;
    v_new_date := TO_DATE(p_date, 'YYYYMMDD');
  ELSE
    RAISE_APPLICATION_ERROR(-20103, '処理モードが不正です: ' || p_mode);
  END IF;
  --
  -- 新しい処理日の前後の処理日・月末フラグをカレンダーから取る
  --
  BEGIN
    SELECT BIZ_DAY_FLG, PREV_BIZ_DATE, NEXT_BIZ_DATE, MONTH_END_BIZ_FLG
      INTO v_biz_day_flg, v_prev_date, v_next_date, v_month_end_flg
      FROM MST_CALENDAR
     WHERE CAL_DATE = v_new_date;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20102,
        '営業日カレンダーに行がありません: ' || TO_CHAR(v_new_date, 'YYYY-MM-DD'));
  END;
  IF v_biz_day_flg <> '1' THEN
    RAISE_APPLICATION_ERROR(-20104,
      '営業日ではありません: ' || TO_CHAR(v_new_date, 'YYYY-MM-DD'));
  END IF;
  --
  -- 処理日付管理を 1 回の UPDATE で更新する
  --   月末営業日だけ対象月を当月に進める
  --
  UPDATE CTL_PROC_DATE
     SET PROC_DATE      = v_new_date,
         PREV_PROC_DATE = v_prev_date,
         NEXT_PROC_DATE = v_next_date,
         MONTH_END_FLG  = v_month_end_flg,
         PROC_MONTH     = CASE WHEN v_month_end_flg = '1'
                               THEN TRUNC(v_new_date, 'MM')
                               ELSE PROC_MONTH
                          END,
         UPD_TS         = SYSTIMESTAMP
   WHERE SYSTEM_ID = 'CDWH';
  IF SQL%ROWCOUNT = 0 THEN
    RAISE_APPLICATION_ERROR(-20105, 'CTL_PROC_DATE に SYSTEM_ID=CDWH の行がありません');
  END IF;
  COMMIT;
  PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'I', 'DAT001',
    '処理日を更新しました: ' || TO_CHAR(v_new_date, 'YYYY-MM-DD')
    || ' 月末=' || v_month_end_flg, v_mode);
  PKG_CTL_COMMON.END_RUN(v_run_id, 1, 1);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_SET_PROC_DATE;
/
SHOW ERRORS
