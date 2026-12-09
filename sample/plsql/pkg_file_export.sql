SET DEFINE OFF
-- ====================================================================
-- 名前      : PKG_FILE_EXPORT
-- 概要      : ファイル書き出し。
--             帳票・報告の表を CSV に書き出し、送信ファイル管理に登録する。
--             送信は send_file.sh が HULFT で配信する。
-- 呼び出し  : JN_D10_RPT_DAILY/D10_030（引数 DAILY）
--             JN_M04_RPT_REG/M04_060（引数 MONTHLY_REG）
--             JN_M05_RPT_MGMT/M05_020（引数 MONTHLY_MGMT）
--             いずれも run_plsql.sh 経由で RUN を呼ぶ
-- 引数      : p_job_id  ジョブID
--             p_arg     種類（DAILY / MONTHLY_REG / MONTHLY_MGMT）
-- 入力      : RPT_DELINQ_DAILY_LIST、RPT_COLLECTION_NOTICE、RPT_RISK_LOAN_M、
--             RPT_SELF_ASSESS_M、RPT_LARGE_EXPOSURE_M、RPT_INDUSTRY_LOAN_M、
--             RPT_PROVISION_M、RPT_MGMT_MONTHLY
-- 出力      : CTL_FILE_SEND、CSV ファイル（DIR_CDWH_SEND ほか）
-- ファイル  : UTF-8、1 行目は見出し、カンマ区切り、文字列は二重引用符で囲む
-- 再実行    : 同名のファイルを上書きし、送信ファイル管理も MERGE で上書きする
-- 更新履歴  :
--   2018-11-05  新規作成（日次の 2 ファイル）
--   2019-03-18  当局向け報告（月次）の 5 ファイルを追加
--   2019-05-20  経営会議月報を追加
--   2022-08-29  営業推進部の依頼により、延滞先一覧を共有フォルダにも出力
-- ====================================================================
CREATE OR REPLACE PACKAGE PKG_FILE_EXPORT
IS
  -- 入口（ジョブから呼ぶ）
  PROCEDURE RUN (
    p_job_id IN VARCHAR2,
    p_arg    IN VARCHAR2
  );
END PKG_FILE_EXPORT;
/
CREATE OR REPLACE PACKAGE BODY PKG_FILE_EXPORT
IS
  c_program_id  CONSTANT VARCHAR2(30) := 'PKG_FILE_EXPORT';
  c_dir_send    CONSTANT VARCHAR2(30) := 'DIR_CDWH_SEND';
  c_dir_share   CONSTANT VARCHAR2(30) := 'DIR_CDWH_SHARE';
  c_max_line    CONSTANT BINARY_INTEGER := 32767;
  g_proc_date   DATE;
  g_month       DATE;
  g_run_id      NUMBER;
  --
  -- ------------------------------------------------------------------
  -- 文字列を二重引用符で囲む（中の二重引用符は 2 つにする）
  -- ------------------------------------------------------------------
  FUNCTION q (p_txt IN VARCHAR2) RETURN VARCHAR2
  IS
  BEGIN
    RETURN '"' || REPLACE(p_txt, '"', '""') || '"';
  END q;
  --
  -- 数値を文字にする（NULL は空、末尾の小数点は付けない）
  FUNCTION n (p_num IN NUMBER) RETURN VARCHAR2
  IS
  BEGIN
    IF p_num IS NULL THEN
      RETURN NULL;
    END IF;
    RETURN RTRIM(TO_CHAR(p_num, 'FM999999999999990.99999'), '.');
  END n;
  --
  -- 日付を文字にする
  FUNCTION d (p_dt IN DATE) RETURN VARCHAR2
  IS
  BEGIN
    RETURN TO_CHAR(p_dt, 'YYYY-MM-DD');
  END d;
  --
  -- ------------------------------------------------------------------
  -- ファイルを開いて見出し行を書く
  -- ------------------------------------------------------------------
  FUNCTION open_csv (
    p_dir    IN VARCHAR2,
    p_file   IN VARCHAR2,
    p_header IN VARCHAR2
  ) RETURN UTL_FILE.FILE_TYPE
  IS
    v_fh UTL_FILE.FILE_TYPE;
  BEGIN
    v_fh := UTL_FILE.FOPEN(p_dir, p_file, 'w', c_max_line);
    UTL_FILE.PUT_LINE(v_fh, p_header);
    RETURN v_fh;
  END open_csv;
  --
  -- ------------------------------------------------------------------
  -- 送信ファイル管理に登録する（再実行時は上書き）
  -- ------------------------------------------------------------------
  PROCEDURE register_file (
    p_file_id IN VARCHAR2,
    p_file    IN VARCHAR2,
    p_cnt     IN NUMBER
  )
  IS
  BEGIN
    MERGE INTO CTL_FILE_SEND fs
    USING (SELECT p_file_id AS fid, g_proc_date AS pdt FROM DUAL) src
       ON (fs.FILE_ID = src.fid AND fs.PROC_DATE = src.pdt)
     WHEN MATCHED THEN UPDATE SET
          fs.FILE_NAME   = p_file,
          fs.CREATE_TS   = SYSTIMESTAMP,
          fs.RECORD_CNT  = p_cnt,
          fs.SEND_STATUS = '0',
          fs.SEND_TS     = NULL,
          fs.UPD_TS      = SYSTIMESTAMP
     WHEN NOT MATCHED THEN INSERT (
          FILE_ID, PROC_DATE, FILE_NAME, CREATE_TS, RECORD_CNT, SEND_STATUS, SEND_TS, UPD_TS)
          VALUES (src.fid, src.pdt, p_file, SYSTIMESTAMP, p_cnt, '0', NULL, SYSTIMESTAMP);
    PKG_CTL_COMMON.LOG_ERROR(g_run_id, 'I', NULL,
      'ファイルを書き出しました（' || p_cnt || ' 件）', p_file);
  END register_file;
  --
  -- ------------------------------------------------------------------
  -- 延滞先日報（店番、延滞日数の降順）
  -- ------------------------------------------------------------------
  PROCEDURE write_delinq_daily (p_dir IN VARCHAR2, p_file IN VARCHAR2, p_cnt OUT NUMBER)
  IS
    v_fh UTL_FILE.FILE_TYPE;
  BEGIN
    p_cnt := 0;
    v_fh := open_csv(p_dir, p_file,
      'BASE_DATE,BRANCH_CD,LOAN_NO,CUST_NO,CUST_NAME_KANJI,TEL_NO,ADDRESS,PRODUCT_NAME,'
      || 'DELINQ_DAYS,DELINQ_CLASS,UNPAID_PRINCIPAL,UNPAID_INTEREST,PRINCIPAL_BAL');
    FOR r_dl IN (SELECT * FROM RPT_DELINQ_DAILY_LIST
                  WHERE BASE_DATE = g_proc_date
                  ORDER BY BRANCH_CD, DELINQ_DAYS DESC, LOAN_NO) LOOP
      UTL_FILE.PUT_LINE(v_fh,
        d(r_dl.BASE_DATE) || ',' || q(r_dl.BRANCH_CD) || ',' || q(r_dl.LOAN_NO) || ','
        || q(r_dl.CUST_NO) || ',' || q(r_dl.CUST_NAME_KANJI) || ',' || q(r_dl.TEL_NO) || ','
        || q(r_dl.ADDRESS) || ',' || q(r_dl.PRODUCT_NAME) || ',' || n(r_dl.DELINQ_DAYS) || ','
        || q(r_dl.DELINQ_CLASS) || ',' || n(r_dl.UNPAID_PRINCIPAL) || ','
        || n(r_dl.UNPAID_INTEREST) || ',' || n(r_dl.PRINCIPAL_BAL));
      p_cnt := p_cnt + 1;
    END LOOP;
    UTL_FILE.FCLOSE(v_fh);
  END write_delinq_daily;
  --
  -- ------------------------------------------------------------------
  -- 督促リスト（店番、督促段階の降順）
  -- ------------------------------------------------------------------
  PROCEDURE write_collection (p_dir IN VARCHAR2, p_file IN VARCHAR2, p_cnt OUT NUMBER)
  IS
    v_fh UTL_FILE.FILE_TYPE;
  BEGIN
    p_cnt := 0;
    v_fh := open_csv(p_dir, p_file,
      'BASE_DATE,BRANCH_CD,LOAN_NO,CUST_NAME_KANJI,CUST_NAME_KANA,TEL_NO,MOBILE_NO,ADDRESS,'
      || 'OLDEST_DUE_DATE,UNPAID_AMT,COLLECTION_STAGE,PAY_ACC_NO,DEPOSIT_BAL');
    FOR r_cn IN (SELECT * FROM RPT_COLLECTION_NOTICE
                  WHERE BASE_DATE = g_proc_date
                  ORDER BY BRANCH_CD, COLLECTION_STAGE DESC, LOAN_NO) LOOP
      UTL_FILE.PUT_LINE(v_fh,
        d(r_cn.BASE_DATE) || ',' || q(r_cn.BRANCH_CD) || ',' || q(r_cn.LOAN_NO) || ','
        || q(r_cn.CUST_NAME_KANJI) || ',' || q(r_cn.CUST_NAME_KANA) || ',' || q(r_cn.TEL_NO) || ','
        || q(r_cn.MOBILE_NO) || ',' || q(r_cn.ADDRESS) || ',' || d(r_cn.OLDEST_DUE_DATE) || ','
        || n(r_cn.UNPAID_AMT) || ',' || q(r_cn.COLLECTION_STAGE) || ',' || q(r_cn.PAY_ACC_NO) || ','
        || n(r_cn.DEPOSIT_BAL));
      p_cnt := p_cnt + 1;
    END LOOP;
    UTL_FILE.FCLOSE(v_fh);
  END write_collection;
  --
  -- ------------------------------------------------------------------
  -- リスク管理債権
  -- ------------------------------------------------------------------
  PROCEDURE write_risk_loan (p_file IN VARCHAR2, p_cnt OUT NUMBER)
  IS
    v_fh UTL_FILE.FILE_TYPE;
  BEGIN
    p_cnt := 0;
    v_fh := open_csv(c_dir_send, p_file,
      'BASE_MONTH,CORP_INDIV_KBN,BANKRUPT_ETC_AMT,DOUBTFUL_AMT,DELINQ_3M_AMT,RESTRUCT_AMT,NORMAL_AMT,TOTAL_AMT');
    FOR r_rl IN (SELECT * FROM RPT_RISK_LOAN_M
                  WHERE BASE_MONTH = g_month
                  ORDER BY CORP_INDIV_KBN) LOOP
      UTL_FILE.PUT_LINE(v_fh,
        q(TO_CHAR(r_rl.BASE_MONTH, 'YYYYMM')) || ',' || q(r_rl.CORP_INDIV_KBN) || ','
        || n(r_rl.BANKRUPT_ETC_AMT) || ',' || n(r_rl.DOUBTFUL_AMT) || ',' || n(r_rl.DELINQ_3M_AMT) || ','
        || n(r_rl.RESTRUCT_AMT) || ',' || n(r_rl.NORMAL_AMT) || ',' || n(r_rl.TOTAL_AMT));
      p_cnt := p_cnt + 1;
    END LOOP;
    UTL_FILE.FCLOSE(v_fh);
  END write_risk_loan;
  --
  -- ------------------------------------------------------------------
  -- 自己査定集計
  -- ------------------------------------------------------------------
  PROCEDURE write_self_assess (p_file IN VARCHAR2, p_cnt OUT NUMBER)
  IS
    v_fh UTL_FILE.FILE_TYPE;
  BEGIN
    p_cnt := 0;
    v_fh := open_csv(c_dir_send, p_file,
      'BASE_MONTH,OBLIGOR_CLASS,CUST_CNT,LOAN_BAL,SECURED_AMT,UNSECURED_AMT,PROVISION_AMT');
    FOR r_sa IN (SELECT * FROM RPT_SELF_ASSESS_M
                  WHERE BASE_MONTH = g_month
                  ORDER BY OBLIGOR_CLASS) LOOP
      UTL_FILE.PUT_LINE(v_fh,
        q(TO_CHAR(r_sa.BASE_MONTH, 'YYYYMM')) || ',' || q(r_sa.OBLIGOR_CLASS) || ','
        || n(r_sa.CUST_CNT) || ',' || n(r_sa.LOAN_BAL) || ',' || n(r_sa.SECURED_AMT) || ','
        || n(r_sa.UNSECURED_AMT) || ',' || n(r_sa.PROVISION_AMT));
      p_cnt := p_cnt + 1;
    END LOOP;
    UTL_FILE.FCLOSE(v_fh);
  END write_self_assess;
  --
  -- ------------------------------------------------------------------
  -- 大口信用供与等
  -- ------------------------------------------------------------------
  PROCEDURE write_large_exposure (p_file IN VARCHAR2, p_cnt OUT NUMBER)
  IS
    v_fh UTL_FILE.FILE_TYPE;
  BEGIN
    p_cnt := 0;
    v_fh := open_csv(c_dir_send, p_file,
      'BASE_MONTH,GROUP_CD,GROUP_NAME,CUST_CNT,EXPOSURE_AMT,CAPITAL_RATIO,LIMIT_EXCEED_FLG');
    FOR r_le IN (SELECT * FROM RPT_LARGE_EXPOSURE_M
                  WHERE BASE_MONTH = g_month
                  ORDER BY CAPITAL_RATIO DESC, GROUP_CD) LOOP
      UTL_FILE.PUT_LINE(v_fh,
        q(TO_CHAR(r_le.BASE_MONTH, 'YYYYMM')) || ',' || q(r_le.GROUP_CD) || ','
        || q(r_le.GROUP_NAME) || ',' || n(r_le.CUST_CNT) || ',' || n(r_le.EXPOSURE_AMT) || ','
        || n(r_le.CAPITAL_RATIO) || ',' || q(r_le.LIMIT_EXCEED_FLG));
      p_cnt := p_cnt + 1;
    END LOOP;
    UTL_FILE.FCLOSE(v_fh);
  END write_large_exposure;
  --
  -- ------------------------------------------------------------------
  -- 業種別貸出金
  -- ------------------------------------------------------------------
  PROCEDURE write_industry_loan (p_file IN VARCHAR2, p_cnt OUT NUMBER)
  IS
    v_fh UTL_FILE.FILE_TYPE;
  BEGIN
    p_cnt := 0;
    v_fh := open_csv(c_dir_send, p_file,
      'BASE_MONTH,REPORT_INDUSTRY_CD,INDUSTRY_NAME,CUST_CNT,LOAN_BAL');
    FOR r_il IN (SELECT * FROM RPT_INDUSTRY_LOAN_M
                  WHERE BASE_MONTH = g_month
                  ORDER BY REPORT_INDUSTRY_CD) LOOP
      UTL_FILE.PUT_LINE(v_fh,
        q(TO_CHAR(r_il.BASE_MONTH, 'YYYYMM')) || ',' || q(r_il.REPORT_INDUSTRY_CD) || ','
        || q(r_il.INDUSTRY_NAME) || ',' || n(r_il.CUST_CNT) || ',' || n(r_il.LOAN_BAL));
      p_cnt := p_cnt + 1;
    END LOOP;
    UTL_FILE.FCLOSE(v_fh);
  END write_industry_loan;
  --
  -- ------------------------------------------------------------------
  -- 引当金算定基礎
  -- ------------------------------------------------------------------
  PROCEDURE write_provision (p_file IN VARCHAR2, p_cnt OUT NUMBER)
  IS
    v_fh UTL_FILE.FILE_TYPE;
  BEGIN
    p_cnt := 0;
    v_fh := open_csv(c_dir_send, p_file,
      'BASE_MONTH,OBLIGOR_CLASS,LOAN_BAL,UNSECURED_AMT,PROVISION_RATE,PROVISION_AMT');
    FOR r_pv IN (SELECT * FROM RPT_PROVISION_M
                  WHERE BASE_MONTH = g_month
                  ORDER BY OBLIGOR_CLASS) LOOP
      UTL_FILE.PUT_LINE(v_fh,
        q(TO_CHAR(r_pv.BASE_MONTH, 'YYYYMM')) || ',' || q(r_pv.OBLIGOR_CLASS) || ','
        || n(r_pv.LOAN_BAL) || ',' || n(r_pv.UNSECURED_AMT) || ','
        || n(r_pv.PROVISION_RATE) || ',' || n(r_pv.PROVISION_AMT));
      p_cnt := p_cnt + 1;
    END LOOP;
    UTL_FILE.FCLOSE(v_fh);
  END write_provision;
  --
  -- ------------------------------------------------------------------
  -- 経営会議月報
  -- ------------------------------------------------------------------
  PROCEDURE write_mgmt_monthly (p_file IN VARCHAR2, p_cnt OUT NUMBER)
  IS
    v_fh UTL_FILE.FILE_TYPE;
  BEGIN
    p_cnt := 0;
    v_fh := open_csv(c_dir_send, p_file,
      'BASE_MONTH,ITEM_CD,ITEM_NAME,CURR_VALUE,PREV_VALUE,YOY_VALUE');
    FOR r_mm IN (SELECT * FROM RPT_MGMT_MONTHLY
                  WHERE BASE_MONTH = g_month
                  ORDER BY ITEM_CD) LOOP
      UTL_FILE.PUT_LINE(v_fh,
        q(TO_CHAR(r_mm.BASE_MONTH, 'YYYYMM')) || ',' || q(r_mm.ITEM_CD) || ','
        || q(r_mm.ITEM_NAME) || ',' || n(r_mm.CURR_VALUE) || ','
        || n(r_mm.PREV_VALUE) || ',' || n(r_mm.YOY_VALUE));
      p_cnt := p_cnt + 1;
    END LOOP;
    UTL_FILE.FCLOSE(v_fh);
  END write_mgmt_monthly;
  --
  -- ------------------------------------------------------------------
  -- 入口
  -- ------------------------------------------------------------------
  PROCEDURE RUN (
    p_job_id IN VARCHAR2,
    p_arg    IN VARCHAR2
  )
  IS
    v_ymd     VARCHAR2(8);
    v_ym      VARCHAR2(6);
    v_file    VARCHAR2(200);
    v_cnt     NUMBER := 0;
    v_tmp_cnt NUMBER := 0;
    v_total   NUMBER := 0;
  BEGIN
    -- 1. 実行開始・処理日と対象月の取得
    g_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
    g_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
    g_month     := PKG_CTL_COMMON.GET_PROC_MONTH;
    v_ymd       := TO_CHAR(g_proc_date, 'YYYYMMDD');
    v_ym        := TO_CHAR(g_month, 'YYYYMM');
    --
    -- 2. 種類ごとに書き出しと登録
    IF p_arg = 'DAILY' THEN
      -- 延滞先日報（営業店システム向け）
      v_file := 'delinq_daily_list_' || v_ymd || '.csv';
      write_delinq_daily(c_dir_send, v_file, v_cnt);
      register_file('DELINQ_DAILY_LIST', v_file, v_cnt);
      v_total := v_total + v_cnt;
      -- 営業推進部（Excel で参照）向けに共有フォルダにも同じ内容を出力
      write_delinq_daily(c_dir_share, '延滞先一覧_' || v_ymd || '.csv', v_tmp_cnt);
      -- 督促リスト（営業店システム向け）
      v_file := 'collection_notice_' || v_ymd || '.csv';
      write_collection(c_dir_send, v_file, v_cnt);
      register_file('COLLECTION_NOTICE', v_file, v_cnt);
      v_total := v_total + v_cnt;
    ELSIF p_arg = 'MONTHLY_REG' THEN
      -- 当局向け報告・引当金算定基礎
      v_file := 'risk_loan_' || v_ym || '.csv';
      write_risk_loan(v_file, v_cnt);
      register_file('RISK_LOAN', v_file, v_cnt);
      v_total := v_total + v_cnt;
      v_file := 'self_assess_' || v_ym || '.csv';
      write_self_assess(v_file, v_cnt);
      register_file('SELF_ASSESS', v_file, v_cnt);
      v_total := v_total + v_cnt;
      v_file := 'large_exposure_' || v_ym || '.csv';
      write_large_exposure(v_file, v_cnt);
      register_file('LARGE_EXPOSURE', v_file, v_cnt);
      v_total := v_total + v_cnt;
      v_file := 'industry_loan_' || v_ym || '.csv';
      write_industry_loan(v_file, v_cnt);
      register_file('INDUSTRY_LOAN', v_file, v_cnt);
      v_total := v_total + v_cnt;
      v_file := 'provision_' || v_ym || '.csv';
      write_provision(v_file, v_cnt);
      register_file('PROVISION', v_file, v_cnt);
      v_total := v_total + v_cnt;
    ELSIF p_arg = 'MONTHLY_MGMT' THEN
      -- 経営会議月報
      v_file := 'mgmt_monthly_' || v_ym || '.csv';
      write_mgmt_monthly(v_file, v_cnt);
      register_file('MGMT_MONTHLY', v_file, v_cnt);
      v_total := v_total + v_cnt;
    ELSE
      RAISE_APPLICATION_ERROR(-20401, '種類の指定が正しくありません: ' || p_arg);
    END IF;
    --
    -- 3. 確定・実行終了（入力件数＝出力件数＝送信ファイルに書いた行数）
    COMMIT;
    PKG_CTL_COMMON.END_RUN(g_run_id, v_total, v_total);
  EXCEPTION
    WHEN OTHERS THEN
      UTL_FILE.FCLOSE_ALL;
      ROLLBACK;
      PKG_CTL_COMMON.FAIL_RUN(g_run_id, SQLERRM);
      RAISE;
  END RUN;
END PKG_FILE_EXPORT;
/
