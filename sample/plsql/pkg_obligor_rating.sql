SET DEFINE OFF
CREATE OR REPLACE PACKAGE PKG_OBLIGOR_RATING
IS
  -- ==================================================================
  -- プログラムID : PKG_OBLIGOR_RATING
  -- 名称         : 債務者区分判定
  -- 周期         : 月次（JN_M02_RATING/M02_040）
  -- 概要         : 自己査定結果に、三月以上延滞・貸出条件緩和の補正を
  --                かけて、月末基準の債務者区分を決める。
  --                自己査定の無い先は前月の区分を引き継ぐ。
  -- 入力         : STG_SIN_RATING、DWH_LOAN_MONTH_END、DWH_OBLIGOR_RATING
  -- 出力         : DWH_OBLIGOR_RATING
  -- 更新履歴     :
  --   2021-05-06  新規作成
  --   2022-04-04  査定なしの先の前月引き継ぎ（補正理由 03）を追加
  -- ==================================================================

  -- 入口
  PROCEDURE RUN(p_job_id IN VARCHAR2);

END PKG_OBLIGOR_RATING;
/

CREATE OR REPLACE PACKAGE BODY PKG_OBLIGOR_RATING
IS

  c_program_id     CONSTANT VARCHAR2(30) := 'PKG_OBLIGOR_RATING';
  c_table_name     CONSTANT VARCHAR2(30) := 'DWH_OBLIGOR_RATING';

  -- 債務者区分
  c_class_normal   CONSTANT VARCHAR2(2)  := '10';
  c_class_watch    CONSTANT VARCHAR2(2)  := '20';
  c_class_special  CONSTANT VARCHAR2(2)  := '30';

  -- 補正理由
  c_reason_3m      CONSTANT VARCHAR2(2)  := '01';
  c_reason_restr   CONSTANT VARCHAR2(2)  := '02';
  c_reason_noasmt  CONSTANT VARCHAR2(2)  := '03';

  -- ------------------------------------------------------------------
  -- 債務者区分の作成
  -- ------------------------------------------------------------------
  PROCEDURE BUILD_RATING(
    p_base_month IN  DATE,
    p_proc_date  IN  DATE,
    p_run_id     IN  NUMBER,
    p_out_cnt    OUT NUMBER
  )
  IS
  BEGIN
    INSERT INTO DWH_OBLIGOR_RATING (
           BASE_MONTH
         , CUST_NO
         , OBLIGOR_CLASS
         , SIN_OBLIGOR_CLASS
         , ADJUST_REASON
         , DELINQ_3M_FLG
         , RESTRUCT_FLG
         , ASSESS_DATE
         , INS_PROC_DATE
         , UPD_PROC_DATE
         , INS_RUN_ID
         , UPD_TS
    )
    WITH target AS (
      -- 対象先: 当月の月末残高にいる顧客
      SELECT me.CUST_NO              AS cust_no
           , MAX(me.DELINQ_3M_FLG)   AS flg_3m
           , MAX(me.RESTRUCT_FLG)    AS flg_restr
        FROM DWH_LOAN_MONTH_END me
       WHERE me.BASE_MONTH = p_base_month
       GROUP BY me.CUST_NO
    ),
    sin AS (
      -- 当月の自己査定結果（同じ先が複数あれば後から取り込んだ行）
      SELECT x.cust_no
           , x.sin_class
           , x.assess_ymd
        FROM (
              SELECT sr.CUST_NO        AS cust_no
                   , sr.OBLIGOR_CLASS  AS sin_class
                   , sr.ASSESS_YMD     AS assess_ymd
                   , ROW_NUMBER() OVER (PARTITION BY sr.CUST_NO
                                        ORDER BY sr.LOAD_SEQ DESC) AS rn
                FROM STG_SIN_RATING sr
               WHERE sr.BASE_YM = TO_CHAR(p_base_month, 'YYYYMM')
             ) x
       WHERE x.rn = 1
    ),
    prev AS (
      -- 前月の債務者区分
      SELECT pr.CUST_NO        AS cust_no
           , pr.OBLIGOR_CLASS  AS prev_class
        FROM DWH_OBLIGOR_RATING pr
       WHERE pr.BASE_MONTH = ADD_MONTHS(p_base_month, -1)
    ),
    base AS (
      -- 補正前の区分（査定 → 前月 → 正常先 の順）
      SELECT t.cust_no
           , t.flg_3m
           , t.flg_restr
           , s.sin_class
           , s.assess_ymd
           , COALESCE(s.sin_class, p.prev_class, c_class_normal) AS base_class
           , CASE WHEN s.sin_class IS NULL THEN c_reason_noasmt END AS base_reason
        FROM target t
        LEFT JOIN sin s
          ON s.cust_no = t.cust_no
        LEFT JOIN prev p
          ON p.cust_no = t.cust_no
    )
    SELECT p_base_month
         , b.cust_no
         -- 補正後の区分: 正常先・その他要注意先の延滞・条件緩和は要管理先へ
         , CASE
             WHEN b.base_class IN (c_class_normal, c_class_watch)
              AND (b.flg_3m = '1' OR b.flg_restr = '1')
               THEN c_class_special
             ELSE b.base_class
           END
         , b.sin_class
         , CASE
             WHEN b.base_class IN (c_class_normal, c_class_watch) AND b.flg_3m = '1'
               THEN c_reason_3m
             WHEN b.base_class IN (c_class_normal, c_class_watch) AND b.flg_restr = '1'
               THEN c_reason_restr
             ELSE b.base_reason
           END
         , b.flg_3m
         , b.flg_restr
         , TO_DATE(b.assess_ymd, 'YYYYMMDD')
         , p_proc_date
         , p_proc_date
         , p_run_id
         , SYSTIMESTAMP
      FROM base b;

    p_out_cnt := SQL%ROWCOUNT;
  END BUILD_RATING;

  -- ------------------------------------------------------------------
  -- 入口
  -- ------------------------------------------------------------------
  PROCEDURE RUN(p_job_id IN VARCHAR2)
  IS
    v_run_id      NUMBER;
    v_proc_date   DATE;
    v_base_month  DATE;
    v_in_cnt      NUMBER := 0;
    v_out_cnt     NUMBER := 0;
  BEGIN
    v_run_id     := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
    v_proc_date  := PKG_CTL_COMMON.GET_PROC_DATE;
    v_base_month := PKG_CTL_COMMON.GET_PROC_MONTH;

    -- 1. 対象月のパーティションを確保して空にする
    PKG_PARTITION_UTIL.ENSURE_PARTITION(c_table_name, v_base_month);
    PKG_PARTITION_UTIL.TRUNCATE_FOR(c_table_name, v_base_month);

    -- 2. 入力件数（当月の自己査定結果）
    SELECT COUNT(*)
      INTO v_in_cnt
      FROM STG_SIN_RATING sr
     WHERE sr.BASE_YM = TO_CHAR(v_base_month, 'YYYYMM');

    -- 3. 債務者区分を判定して入れる
    BUILD_RATING(v_base_month, v_proc_date, v_run_id, v_out_cnt);

    COMMIT;
    PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK;
      PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
      RAISE;
  END RUN;

END PKG_OBLIGOR_RATING;
/
