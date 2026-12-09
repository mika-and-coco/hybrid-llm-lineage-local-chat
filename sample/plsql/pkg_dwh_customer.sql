SET DEFINE OFF
-- ====================================================================
-- プログラムID : PKG_DWH_CUSTOMER
-- 名称         : 顧客統合（履歴）
-- 概要         : 顧客基本（STG_CIF_CUSTOMER、毎日全件）を有効期間つきの
--                履歴 DWH_CUSTOMER に反映する。属性が変わった顧客だけ
--                現在の行を閉じ、処理日から有効な新しい版を作る。
-- 入力         : STG_CIF_CUSTOMER、DWH_CUSTOMER
-- 出力         : DWH_CUSTOMER
-- 呼び出し     : JN_D05_DWH_CUST/D05_010
-- 備考         : 比較は列ごとの DECODE（NULL どうしは同じとみなす）。
--                STG に無くなった顧客は閉じない（顧客管理側で削除は起きない前提）。
-- 更新履歴
--   2021-04-01  初版
--   2022-08-22  再実行時に当日分を戻す処理を追加
-- ====================================================================
CREATE OR REPLACE PACKAGE PKG_DWH_CUSTOMER
IS
  -- 入口
  PROCEDURE RUN (
    p_job_id IN VARCHAR2
  );
END PKG_DWH_CUSTOMER;
/
SHOW ERRORS
CREATE OR REPLACE PACKAGE BODY PKG_DWH_CUSTOMER
IS
  c_program_id CONSTANT VARCHAR2(30) := 'PKG_DWH_CUSTOMER';
  c_max_date   CONSTANT DATE := DATE '9999-12-31';
  -- ------------------------------------------------------------------
  -- 入口
  -- ------------------------------------------------------------------
  PROCEDURE RUN (
    p_job_id IN VARCHAR2
  )
  IS
    v_run_id     NUMBER;
    v_proc_date  DATE;
    v_in_cnt     NUMBER := 0;
    v_close_cnt  NUMBER := 0;
    v_ins_cnt    NUMBER := 0;
  BEGIN
    v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
    v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
    SELECT COUNT(*)
      INTO v_in_cnt
      FROM STG_CIF_CUSTOMER
     WHERE PROC_DATE = v_proc_date;
    --
    -- 1. 再実行に備え、当日に作った版を消し、当日に閉じた版を開き直す
    --
    DELETE FROM DWH_CUSTOMER
     WHERE INS_PROC_DATE = v_proc_date;
    UPDATE DWH_CUSTOMER
       SET EFF_TO      = c_max_date,
           CURRENT_FLG = '1',
           UPD_TS      = SYSTIMESTAMP
     WHERE EFF_TO        = v_proc_date - 1
       AND UPD_PROC_DATE = v_proc_date;
    --
    -- 2-3. 属性が変わった顧客の現在の版を閉じる
    --
    MERGE INTO DWH_CUSTOMER d
    USING (
      WITH src AS (
        SELECT s.CUST_NO,
               s.CUST_NAME_KANJI,
               s.CUST_NAME_KANA,
               TO_DATE(s.BIRTH_YMD, 'YYYYMMDD') AS BIRTH_DATE,
               s.GENDER_CD,
               s.INDUSTRY_CD,
               s.MAIN_BRANCH_CD,
               s.CORP_NO,
               TO_NUMBER(s.EMPLOYEE_CNT)        AS EMPLOYEE_CNT,
               TO_NUMBER(s.ANNUAL_SALES)        AS ANNUAL_SALES,
               TO_DATE(s.OPEN_YMD, 'YYYYMMDD')  AS OPEN_DATE,
               s.DECEASED_FLG
          FROM STG_CIF_CUSTOMER s
         WHERE s.PROC_DATE = v_proc_date
      )
      SELECT c.CUST_NO,
             c.EFF_FROM
        FROM src
        JOIN DWH_CUSTOMER c
          ON c.CUST_NO     = src.CUST_NO
         AND c.CURRENT_FLG = '1'
       WHERE DECODE(src.CUST_NAME_KANJI, c.CUST_NAME_KANJI, 0, 1) = 1
          OR DECODE(src.CUST_NAME_KANA,  c.CUST_NAME_KANA,  0, 1) = 1
          OR DECODE(src.BIRTH_DATE,      c.BIRTH_DATE,      0, 1) = 1
          OR DECODE(src.GENDER_CD,       c.GENDER_CD,       0, 1) = 1
          OR DECODE(src.INDUSTRY_CD,     c.INDUSTRY_CD,     0, 1) = 1
          OR DECODE(src.MAIN_BRANCH_CD,  c.MAIN_BRANCH_CD,  0, 1) = 1
          OR DECODE(src.CORP_NO,         c.CORP_NO,         0, 1) = 1
          OR DECODE(src.EMPLOYEE_CNT,    c.EMPLOYEE_CNT,    0, 1) = 1
          OR DECODE(src.ANNUAL_SALES,    c.ANNUAL_SALES,    0, 1) = 1
          OR DECODE(src.OPEN_DATE,       c.OPEN_DATE,       0, 1) = 1
          OR DECODE(src.DECEASED_FLG,    c.DECEASED_FLG,    0, 1) = 1
    ) chg
    ON (d.CUST_NO = chg.CUST_NO AND d.EFF_FROM = chg.EFF_FROM)
    WHEN MATCHED THEN UPDATE
       SET d.EFF_TO        = v_proc_date - 1,
           d.CURRENT_FLG   = '0',
           d.UPD_PROC_DATE = v_proc_date,
           d.UPD_TS        = SYSTIMESTAMP;
    v_close_cnt := SQL%ROWCOUNT;
    --
    -- 4. 現在の版が無い顧客（新規・いま閉じた顧客）に新しい版を入れる
    --
    INSERT INTO DWH_CUSTOMER (
      CUST_NO, EFF_FROM, EFF_TO, CURRENT_FLG, CUST_KBN,
      CUST_NAME_KANJI, CUST_NAME_KANA, BIRTH_DATE, GENDER_CD, INDUSTRY_CD,
      MAIN_BRANCH_CD, CORP_NO, EMPLOYEE_CNT, ANNUAL_SALES, OPEN_DATE,
      DECEASED_FLG, INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS
    )
    WITH src AS (
      SELECT s.CUST_NO,
             s.CUST_KBN,
             s.CUST_NAME_KANJI,
             s.CUST_NAME_KANA,
             TO_DATE(s.BIRTH_YMD, 'YYYYMMDD') AS BIRTH_DATE,
             s.GENDER_CD,
             s.INDUSTRY_CD,
             s.MAIN_BRANCH_CD,
             s.CORP_NO,
             TO_NUMBER(s.EMPLOYEE_CNT)        AS EMPLOYEE_CNT,
             TO_NUMBER(s.ANNUAL_SALES)        AS ANNUAL_SALES,
             TO_DATE(s.OPEN_YMD, 'YYYYMMDD')  AS OPEN_DATE,
             s.DECEASED_FLG
        FROM STG_CIF_CUSTOMER s
       WHERE s.PROC_DATE = v_proc_date
    )
    SELECT src.CUST_NO,
           v_proc_date,
           c_max_date,
           '1',
           src.CUST_KBN,
           src.CUST_NAME_KANJI,
           src.CUST_NAME_KANA,
           src.BIRTH_DATE,
           src.GENDER_CD,
           src.INDUSTRY_CD,
           src.MAIN_BRANCH_CD,
           src.CORP_NO,
           src.EMPLOYEE_CNT,
           src.ANNUAL_SALES,
           src.OPEN_DATE,
           src.DECEASED_FLG,
           v_proc_date,
           v_proc_date,
           v_run_id,
           SYSTIMESTAMP
      FROM src
     WHERE NOT EXISTS (SELECT 1
                         FROM DWH_CUSTOMER c
                        WHERE c.CUST_NO     = src.CUST_NO
                          AND c.CURRENT_FLG = '1');
    v_ins_cnt := SQL%ROWCOUNT;
    COMMIT;
    PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'I', 'CUS001',
      '顧客履歴を反映しました（閉じた版 ' || v_close_cnt || ' 件、新しい版 ' || v_ins_cnt || ' 件）',
      NULL);
    PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_close_cnt + v_ins_cnt);
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
      RAISE;
  END RUN;
END PKG_DWH_CUSTOMER;
/
SHOW ERRORS
