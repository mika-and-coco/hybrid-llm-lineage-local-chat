SET DEFINE OFF
-- ====================================================================
-- 名前      : PKG_RPT_RISK_LOAN
-- 概要      : リスク管理債権作成（当局向け）。
--             月末の貸出を、債務者区分（開示債権区分）と三月以上延滞・
--             貸出条件緩和で開示債権区分に分け、法人個人別と合計を作る。
-- 呼び出し  : JN_M04_RPT_REG/M04_010（run_plsql.sh 経由で RUN を呼ぶ）
-- 引数      : p_job_id  ジョブID
-- 入力      : DWH_LOAN_MONTH_END、DWH_OBLIGOR_RATING、MST_OBLIGOR_CLASS
-- 出力      : RPT_RISK_LOAN_M
-- 区分の決め方:
--   開示債権区分 '1'           → 破産更生債権及びこれらに準ずる債権
--   開示債権区分 '2'           → 危険債権
--   開示債権区分 '3'・'4' の先 → 三月以上延滞フラグ '1' なら三月以上延滞債権、
--                                それ以外で条件緩和フラグ '1' なら貸出条件緩和債権、
--                                それ以外は正常債権
--   金額は 元金残高＋未収利息。
--   当月の債務者区分が無い顧客は前月の区分、前月も無ければ正常（'4'）とする。
-- 再実行    : 対象月の行を削除してから作り直すので、何度流してもよい
-- 更新履歴  :
--   2019-03-18  新規作成
--   2020-09-07  当月の債務者区分が無い先を前月の区分で補うようにした
--   2022-04-25  合計行を GROUP BY ROLLUP で作るように変更
-- ====================================================================
CREATE OR REPLACE PACKAGE PKG_RPT_RISK_LOAN
IS
  -- 入口（ジョブから呼ぶ）
  PROCEDURE RUN (
    p_job_id IN VARCHAR2
  );
END PKG_RPT_RISK_LOAN;
/
CREATE OR REPLACE PACKAGE BODY PKG_RPT_RISK_LOAN
IS
  c_program_id  CONSTANT VARCHAR2(30) := 'PKG_RPT_RISK_LOAN';
  -- 区分が決められない先に使う開示債権区分（正常）
  c_default_disc CONSTANT VARCHAR2(1) := '4';
  --
  -- ------------------------------------------------------------------
  -- 対象月の既存行を削除する
  -- ------------------------------------------------------------------
  PROCEDURE delete_month (
    p_month IN DATE
  )
  IS
  BEGIN
    DELETE FROM RPT_RISK_LOAN_M
     WHERE BASE_MONTH = p_month;
  END delete_month;
  --
  -- ------------------------------------------------------------------
  -- 当月の債務者区分が無い顧客を数えて警告に残す
  --   件数だけを出す（顧客番号は出さない）
  -- ------------------------------------------------------------------
  PROCEDURE check_rating (
    p_run_id IN NUMBER,
    p_month  IN DATE
  )
  IS
    v_prev_cnt    NUMBER := 0;
    v_default_cnt NUMBER := 0;
  BEGIN
    SELECT NVL(SUM(CASE WHEN rp.CUST_NO IS NOT NULL THEN 1 ELSE 0 END), 0),
           NVL(SUM(CASE WHEN rp.CUST_NO IS NULL     THEN 1 ELSE 0 END), 0)
      INTO v_prev_cnt, v_default_cnt
      FROM (SELECT DISTINCT me.CUST_NO AS cust_key
              FROM DWH_LOAN_MONTH_END me
             WHERE me.BASE_MONTH = p_month) tg
      LEFT OUTER JOIN DWH_OBLIGOR_RATING rc
        ON rc.BASE_MONTH = p_month
       AND rc.CUST_NO    = tg.cust_key
      LEFT OUTER JOIN DWH_OBLIGOR_RATING rp
        ON rp.BASE_MONTH = ADD_MONTHS(p_month, -1)
       AND rp.CUST_NO    = tg.cust_key
     WHERE rc.CUST_NO IS NULL;
    --
    IF v_prev_cnt + v_default_cnt > 0 THEN
      PKG_CTL_COMMON.LOG_ERROR(p_run_id, 'W', 'RPT0101',
        '当月の債務者区分が無い先があります（前月の区分を使用 ' || v_prev_cnt
        || ' 先、正常として扱った先 ' || v_default_cnt || ' 先）',
        'BASE_MONTH=' || TO_CHAR(p_month, 'YYYYMM'));
    END IF;
  END check_rating;
  --
  -- ------------------------------------------------------------------
  -- リスク管理債権を作る（法人個人別＋合計行）
  -- ------------------------------------------------------------------
  PROCEDURE insert_report (
    p_run_id    IN  NUMBER,
    p_month     IN  DATE,
    p_proc_date IN  DATE,
    p_out_cnt   OUT NUMBER
  )
  IS
  BEGIN
    INSERT INTO RPT_RISK_LOAN_M (
           BASE_MONTH, CORP_INDIV_KBN,
           BANKRUPT_ETC_AMT, DOUBTFUL_AMT, DELINQ_3M_AMT, RESTRUCT_AMT, NORMAL_AMT, TOTAL_AMT,
           INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS)
    WITH loan_disc AS (
      -- 貸出ごとに開示債権区分と債権額を決める
      SELECT me.LOAN_NO                        AS loan_key,
             me.CORP_INDIV_KBN                 AS corp_kbn,
             me.PRINCIPAL_BAL + me.ACCRUED_INT AS claim_amt,
             me.DELINQ_3M_FLG                  AS dlq3m_flg,
             me.RESTRUCT_FLG                   AS rst_flg,
             CASE
               WHEN rc.CUST_NO IS NOT NULL THEN oc.DISCLOSURE_CLASS
               WHEN rp.CUST_NO IS NOT NULL THEN op.DISCLOSURE_CLASS
               ELSE c_default_disc
             END                               AS disc_cls
        FROM DWH_LOAN_MONTH_END me
        LEFT OUTER JOIN DWH_OBLIGOR_RATING rc
          ON rc.BASE_MONTH = p_month
         AND rc.CUST_NO    = me.CUST_NO
        LEFT OUTER JOIN MST_OBLIGOR_CLASS oc
          ON oc.OBLIGOR_CLASS = rc.OBLIGOR_CLASS
        LEFT OUTER JOIN DWH_OBLIGOR_RATING rp
          ON rp.BASE_MONTH = ADD_MONTHS(p_month, -1)
         AND rp.CUST_NO    = me.CUST_NO
        LEFT OUTER JOIN MST_OBLIGOR_CLASS op
          ON op.OBLIGOR_CLASS = rp.OBLIGOR_CLASS
       WHERE me.BASE_MONTH = p_month
    )
    SELECT p_month,
           CASE WHEN GROUPING(ld.corp_kbn) = 1 THEN '0' ELSE ld.corp_kbn END,
           SUM(CASE WHEN ld.disc_cls = '1' THEN ld.claim_amt ELSE 0 END),
           SUM(CASE WHEN ld.disc_cls = '2' THEN ld.claim_amt ELSE 0 END),
           SUM(CASE WHEN ld.disc_cls IN ('3', '4')
                     AND ld.dlq3m_flg = '1'
                    THEN ld.claim_amt ELSE 0 END),
           SUM(CASE WHEN ld.disc_cls IN ('3', '4')
                     AND ld.dlq3m_flg <> '1'
                     AND ld.rst_flg = '1'
                    THEN ld.claim_amt ELSE 0 END),
           SUM(CASE WHEN ld.disc_cls IN ('3', '4')
                     AND ld.dlq3m_flg <> '1'
                     AND ld.rst_flg <> '1'
                    THEN ld.claim_amt ELSE 0 END),
           SUM(ld.claim_amt),
           p_proc_date,
           p_proc_date,
           p_run_id,
           SYSTIMESTAMP
      FROM loan_disc ld
     GROUP BY ROLLUP (ld.corp_kbn);
    p_out_cnt := SQL%ROWCOUNT;
  END insert_report;
  --
  -- ------------------------------------------------------------------
  -- 入口
  -- ------------------------------------------------------------------
  PROCEDURE RUN (
    p_job_id IN VARCHAR2
  )
  IS
    v_run_id    NUMBER;
    v_proc_date DATE;
    v_month     DATE;
    v_in_cnt    NUMBER := 0;
    v_out_cnt   NUMBER := 0;
  BEGIN
    -- 1. 実行開始・処理日と対象月の取得
    v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
    v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
    v_month     := PKG_CTL_COMMON.GET_PROC_MONTH;
    --
    -- 入力件数（対象月の月末貸出）
    SELECT COUNT(*)
      INTO v_in_cnt
      FROM DWH_LOAN_MONTH_END me
     WHERE me.BASE_MONTH = v_month;
    --
    -- 2. 対象月の行を削除
    delete_month(v_month);
    --
    -- 3. 債務者区分の欠けを確認（警告のみ。処理は続ける）
    check_rating(v_run_id, v_month);
    --
    -- 4. リスク管理債権の作成
    insert_report(v_run_id, v_month, v_proc_date, v_out_cnt);
    --
    -- 5. 確定・実行終了
    COMMIT;
    PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
      RAISE;
  END RUN;
END PKG_RPT_RISK_LOAN;
/
