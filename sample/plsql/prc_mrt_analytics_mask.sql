SET DEFINE OFF
CREATE OR REPLACE PROCEDURE PRC_MRT_ANALYTICS_MASK (
  p_job_id IN VARCHAR2
)
IS
  -- ==================================================================
  -- プログラムID : PRC_MRT_ANALYTICS_MASK
  -- 名称         : 分析用顧客の作成（マスク）
  -- 周期         : 日次（JN_D09_MRT_DAILY/D09_040）
  -- 概要         : 分析担当向けに、顧客番号を仮名キーに置き換え、
  --                属性を丸めた顧客表 MRT_CUSTOMER_MSK を作り直す。
  --                氏名・住所・電話番号・顧客番号は持たない。
  --                仮名キーは DWH_CUST_KEY_MAP で払い出し、一度払い出した
  --                キーは変えない。
  -- 入力         : DWH_CUSTOMER、DWH_CUSTOMER_CONTACT、MRT_CUSTOMER_EXPOSURE、
  --                DWH_OBLIGOR_RATING、DWH_CUST_KEY_MAP
  -- 出力         : DWH_CUST_KEY_MAP、MRT_CUSTOMER_MSK
  -- 更新履歴     :
  --   2022-01-11  新規作成
  --   2023-07-03  年齢を 10 歳刻みの年齢帯に丸めるよう変更
  -- ==================================================================
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_MRT_ANALYTICS_MASK';
  c_kbn_corp    CONSTANT VARCHAR2(1)  := '1';

  v_run_id      NUMBER;
  v_proc_date   DATE;
  v_rate_month  DATE;
  v_in_cnt      NUMBER := 0;
  v_key_cnt     NUMBER := 0;
  v_out_cnt     NUMBER := 0;
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;

  -- ----------------------------------------------------------------
  -- 1. 分析用顧客表を空にする
  --    TRUNCATE は暗黙のコミットを伴うため、更新の前に行う
  -- ----------------------------------------------------------------
  EXECUTE IMMEDIATE 'TRUNCATE TABLE MRT_CUSTOMER_MSK';

  -- 入力件数（現在の顧客）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM DWH_CUSTOMER c
   WHERE c.CURRENT_FLG = '1';

  -- ----------------------------------------------------------------
  -- 2. 仮名キーの払い出し（対応表に無い顧客だけ）
  -- ----------------------------------------------------------------
  INSERT INTO DWH_CUST_KEY_MAP (
         CUST_NO
       , CUST_KEY
       , ISSUE_DATE
  )
  SELECT c.CUST_NO
       , RAWTOHEX(SYS_GUID())
       , v_proc_date
    FROM DWH_CUSTOMER c
   WHERE c.CURRENT_FLG = '1'
     AND NOT EXISTS (
           SELECT 1
             FROM DWH_CUST_KEY_MAP km
            WHERE km.CUST_NO = c.CUST_NO
         );

  v_key_cnt := SQL%ROWCOUNT;

  -- 債務者区分の最新月
  SELECT MAX(r.BASE_MONTH)
    INTO v_rate_month
    FROM DWH_OBLIGOR_RATING r;

  -- ----------------------------------------------------------------
  -- 3. 分析用顧客表の作成
  --    年齢帯は個人だけ（法人は NULL）、都道府県は主たる住所から取る
  -- ----------------------------------------------------------------
  INSERT INTO MRT_CUSTOMER_MSK (
         CUST_KEY
       , CUST_KBN
       , AGE_BAND
       , GENDER_CD
       , PREFECTURE_CD
       , INDUSTRY_CD
       , MAIN_BRANCH_CD
       , LOAN_BAL
       , DEPOSIT_BAL
       , OBLIGOR_CLASS
       , INS_PROC_DATE
       , UPD_PROC_DATE
       , INS_RUN_ID
       , UPD_TS
  )
  SELECT km.CUST_KEY
       , c.CUST_KBN
       , CASE
           WHEN c.CUST_KBN <> c_kbn_corp AND c.BIRTH_DATE IS NOT NULL
             THEN TO_CHAR(TRUNC(MONTHS_BETWEEN(v_proc_date, c.BIRTH_DATE) / 120) * 10)
         END
       , c.GENDER_CD
       , ct.PREFECTURE_CD
       , c.INDUSTRY_CD
       , c.MAIN_BRANCH_CD
       , NVL(ce.PRINCIPAL_BAL, 0)
       , NVL(ce.DEPOSIT_BAL, 0)
       , r.OBLIGOR_CLASS
       , v_proc_date
       , v_proc_date
       , v_run_id
       , SYSTIMESTAMP
    FROM DWH_CUSTOMER c
    JOIN DWH_CUST_KEY_MAP km
      ON km.CUST_NO = c.CUST_NO
    LEFT JOIN DWH_CUSTOMER_CONTACT ct
      ON ct.CUST_NO  = c.CUST_NO
     AND ct.ADDR_SEQ = 1
    LEFT JOIN MRT_CUSTOMER_EXPOSURE ce
      ON ce.BASE_DATE = v_proc_date
     AND ce.CUST_NO   = c.CUST_NO
    LEFT JOIN DWH_OBLIGOR_RATING r
      ON r.BASE_MONTH = v_rate_month
     AND r.CUST_NO    = c.CUST_NO
   WHERE c.CURRENT_FLG = '1';

  v_out_cnt := SQL%ROWCOUNT;

  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_key_cnt + v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_MRT_ANALYTICS_MASK;
/
