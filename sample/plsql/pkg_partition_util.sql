SET DEFINE OFF
-- ====================================================================
-- プログラムID : PKG_PARTITION_UTIL
-- 名称         : パーティション操作共通
-- 概要         : インターバル・パーティション表について、パーティションの
--                確保・切り捨て・交換と、保存期間を過ぎたパーティションの
--                削除を行う。表名・日付は引数で受け取る。
-- 入力         : なし（USER_TAB_PARTITIONS を参照）
-- 出力         : なし（引数で指定された表のパーティション）
-- 備考         : 運用担当が手作業で切り捨てられるよう ROLE_CDWH_OPS にも
--                EXECUTE を付与する（99_grant_exec.sql）。
--                実行した文はすべて PKG_CTL_COMMON.LOG_ERROR（重要度 I）に残す。
-- 更新履歴
--   2021-04-01  初版
--   2022-06-20  TRUNCATE_OLD を追加（保存期間切れ削除の共通化）
--   2023-09-11  存在しないパーティション（ORA-02149）は読み飛ばすよう修正
-- ====================================================================
CREATE OR REPLACE PACKAGE PKG_PARTITION_UTIL
IS
  -- 指定日のパーティションを作らせる（インターバル）
  PROCEDURE ENSURE_PARTITION (
    p_table_name IN VARCHAR2,
    p_date       IN DATE
  );
  -- 指定日のパーティションを切り捨てる
  PROCEDURE TRUNCATE_FOR (
    p_table_name IN VARCHAR2,
    p_date       IN DATE
  );
  -- 指定日のパーティションを作業表と交換する
  PROCEDURE EXCHANGE_FOR (
    p_table_name IN VARCHAR2,
    p_date       IN DATE,
    p_work_table IN VARCHAR2
  );
  -- 保存期間を過ぎたパーティションを切り捨てて削除する（p_unit は 'D' または 'M'）
  PROCEDURE TRUNCATE_OLD (
    p_table_name IN VARCHAR2,
    p_keep       IN NUMBER,
    p_unit       IN VARCHAR2
  );
END PKG_PARTITION_UTIL;
/
SHOW ERRORS
CREATE OR REPLACE PACKAGE BODY PKG_PARTITION_UTIL
IS
  c_log_code   CONSTANT VARCHAR2(10) := 'PRT001';
  e_no_partition EXCEPTION;
  PRAGMA EXCEPTION_INIT(e_no_partition, -2149);
  -- ------------------------------------------------------------------
  -- 日付を DATE リテラルの文字列にする
  -- ------------------------------------------------------------------
  FUNCTION DATE_LITERAL (
    p_date IN DATE
  ) RETURN VARCHAR2
  IS
  BEGIN
    RETURN 'DATE ''' || TO_CHAR(p_date, 'YYYY-MM-DD') || '''';
  END DATE_LITERAL;
  -- ------------------------------------------------------------------
  -- 文を実行し、実行した文をログに残す
  -- ------------------------------------------------------------------
  PROCEDURE EXEC_DDL (
    p_sql IN VARCHAR2
  )
  IS
  BEGIN
    PKG_CTL_COMMON.LOG_ERROR(NULL, 'I', c_log_code, p_sql, NULL);
    EXECUTE IMMEDIATE p_sql;
  END EXEC_DDL;
  -- ------------------------------------------------------------------
  -- パーティションの確保
  -- ------------------------------------------------------------------
  PROCEDURE ENSURE_PARTITION (
    p_table_name IN VARCHAR2,
    p_date       IN DATE
  )
  IS
  BEGIN
    EXEC_DDL('LOCK TABLE ' || p_table_name
          || ' PARTITION FOR (' || DATE_LITERAL(p_date) || ') IN SHARE MODE');
  END ENSURE_PARTITION;
  -- ------------------------------------------------------------------
  -- パーティションの切り捨て
  -- ------------------------------------------------------------------
  PROCEDURE TRUNCATE_FOR (
    p_table_name IN VARCHAR2,
    p_date       IN DATE
  )
  IS
  BEGIN
    EXEC_DDL('ALTER TABLE ' || p_table_name
          || ' TRUNCATE PARTITION FOR (' || DATE_LITERAL(p_date) || ') UPDATE INDEXES');
  EXCEPTION
    WHEN e_no_partition THEN
      PKG_CTL_COMMON.LOG_ERROR(NULL, 'I', c_log_code,
        'パーティションなし（切り捨て省略）', p_table_name || ' ' || TO_CHAR(p_date, 'YYYY-MM-DD'));
  END TRUNCATE_FOR;
  -- ------------------------------------------------------------------
  -- パーティションの交換
  -- ------------------------------------------------------------------
  PROCEDURE EXCHANGE_FOR (
    p_table_name IN VARCHAR2,
    p_date       IN DATE,
    p_work_table IN VARCHAR2
  )
  IS
  BEGIN
    EXEC_DDL('ALTER TABLE ' || p_table_name
          || ' EXCHANGE PARTITION FOR (' || DATE_LITERAL(p_date) || ')'
          || ' WITH TABLE ' || p_work_table
          || ' INCLUDING INDEXES WITHOUT VALIDATION');
  EXCEPTION
    WHEN e_no_partition THEN
      PKG_CTL_COMMON.LOG_ERROR(NULL, 'I', c_log_code,
        'パーティションなし（交換省略）', p_table_name || ' ' || TO_CHAR(p_date, 'YYYY-MM-DD'));
  END EXCHANGE_FOR;
  -- ------------------------------------------------------------------
  -- 保存期間切れパーティションの削除
  -- ------------------------------------------------------------------
  PROCEDURE TRUNCATE_OLD (
    p_table_name IN VARCHAR2,
    p_keep       IN NUMBER,
    p_unit       IN VARCHAR2
  )
  IS
    TYPE t_name_list IS TABLE OF VARCHAR2(128);
    TYPE t_high_list IS TABLE OF VARCHAR2(32767);
    v_names      t_name_list := t_name_list();
    v_highs      t_high_list := t_high_list();
    v_cur        SYS_REFCURSOR;
    v_part_name  VARCHAR2(128);
    v_high_value VARCHAR2(32767);
    v_high_date  DATE;
    v_cutoff     DATE;
    v_drop_cnt   PLS_INTEGER := 0;
  BEGIN
    -- 保存期間の下限日（処理日 − 保存期間）
    IF p_unit = 'D' THEN
      v_cutoff := PKG_CTL_COMMON.GET_PROC_DATE - p_keep;
    ELSIF p_unit = 'M' THEN
      v_cutoff := ADD_MONTHS(PKG_CTL_COMMON.GET_PROC_DATE, -p_keep);
    ELSE
      RAISE_APPLICATION_ERROR(-20141, '保存期間の単位が不正です: ' || p_unit);
    END IF;
    -- インターバルで作られたパーティションの一覧（先に読み切ってから削除する）
    OPEN v_cur FOR
      'SELECT PARTITION_NAME, HIGH_VALUE FROM USER_TAB_PARTITIONS'
      || ' WHERE TABLE_NAME = ''' || UPPER(p_table_name) || ''''
      || ' AND INTERVAL = ''YES'' ORDER BY PARTITION_POSITION';
    LOOP
      FETCH v_cur INTO v_part_name, v_high_value;
      EXIT WHEN v_cur%NOTFOUND;
      v_names.EXTEND;
      v_highs.EXTEND;
      v_names(v_names.COUNT) := v_part_name;
      v_highs(v_highs.COUNT) := v_high_value;
    END LOOP;
    CLOSE v_cur;
    -- 上限値が下限日以前のパーティションを切り捨てて削除する
    FOR i IN 1 .. v_names.COUNT LOOP
      EXECUTE IMMEDIATE 'SELECT ' || v_highs(i) || ' FROM DUAL' INTO v_high_date;
      IF v_high_date <= v_cutoff THEN
        BEGIN
          EXEC_DDL('ALTER TABLE ' || p_table_name
                || ' TRUNCATE PARTITION ' || v_names(i) || ' UPDATE INDEXES');
          EXEC_DDL('ALTER TABLE ' || p_table_name
                || ' DROP PARTITION ' || v_names(i) || ' UPDATE INDEXES');
          v_drop_cnt := v_drop_cnt + 1;
        EXCEPTION
          WHEN e_no_partition THEN
            PKG_CTL_COMMON.LOG_ERROR(NULL, 'I', c_log_code,
              'パーティションなし（削除省略）', p_table_name || ' ' || v_names(i));
        END;
      END IF;
    END LOOP;
    PKG_CTL_COMMON.LOG_ERROR(NULL, 'I', c_log_code,
      '保存期間切れ削除 ' || v_drop_cnt || ' パーティション（下限日 ' || TO_CHAR(v_cutoff, 'YYYY-MM-DD') || '）',
      p_table_name);
  EXCEPTION
    WHEN OTHERS THEN
      IF v_cur%ISOPEN THEN
        CLOSE v_cur;
      END IF;
      RAISE;
  END TRUNCATE_OLD;
END PKG_PARTITION_UTIL;
/
SHOW ERRORS
