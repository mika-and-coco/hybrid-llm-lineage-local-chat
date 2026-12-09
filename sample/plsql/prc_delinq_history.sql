SET DEFINE OFF
CREATE OR REPLACE PROCEDURE PRC_DELINQ_HISTORY (
  p_job_id IN VARCHAR2
)
IS
  -- ==================================================================
  -- プログラムID : PRC_DELINQ_HISTORY
  -- 名称         : 延滞履歴更新
  -- 周期         : 日次（JN_D08_DELINQ/D08_020）
  -- 概要         : 当日の延滞状況から、延滞の発生・継続・解消を
  --                DWH_DELINQ_HISTORY に反映する。
  --                発生・継続は MERGE、解消は継続中の履歴を UPDATE で閉じる。
  -- 入力         : DWH_DELINQUENCY_DAILY、DWH_LOAN_CONTRACT
  -- 出力         : DWH_DELINQ_HISTORY
  -- 更新履歴     :
  --   2021-04-01  新規作成
  --   2023-02-13  解消区分に完済（4）・条件変更（2）の判定を追加
  -- ==================================================================
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_DELINQ_HISTORY';

  v_run_id      NUMBER;
  v_proc_date   DATE;
  v_in_cnt      NUMBER := 0;
  v_merge_cnt   NUMBER := 0;
  v_cure_cnt    NUMBER := 0;
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;

  -- 入力件数（当日の延滞状況）
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM DWH_DELINQUENCY_DAILY d
   WHERE d.BASE_DATE = v_proc_date;

  -- ----------------------------------------------------------------
  -- 1. 発生・継続
  --    継続中の履歴があれば最大延滞日数・最大延滞区分を更新し、
  --    無ければ新しい延滞として登録する
  -- ----------------------------------------------------------------
  MERGE INTO DWH_DELINQ_HISTORY h
  USING (
    SELECT dd.LOAN_NO
         , dd.OLDEST_DUE_DATE
         , dd.DELINQ_DAYS
         , dd.DELINQ_CLASS
      FROM DWH_DELINQUENCY_DAILY dd
     WHERE dd.BASE_DATE = v_proc_date
  ) d
  ON (    h.LOAN_NO = d.LOAN_NO
      AND h.DELINQ_END_DATE IS NULL)
  WHEN MATCHED THEN
    UPDATE SET
           h.MAX_DELINQ_DAYS  = GREATEST(h.MAX_DELINQ_DAYS, d.DELINQ_DAYS)
         , h.MAX_DELINQ_CLASS = GREATEST(h.MAX_DELINQ_CLASS, d.DELINQ_CLASS)
         , h.UPD_PROC_DATE    = v_proc_date
         , h.UPD_TS           = SYSTIMESTAMP
  WHEN NOT MATCHED THEN
    INSERT (
           LOAN_NO
         , DELINQ_START_DATE
         , DELINQ_END_DATE
         , MAX_DELINQ_DAYS
         , MAX_DELINQ_CLASS
         , CURE_KBN
         , INS_PROC_DATE
         , UPD_PROC_DATE
         , INS_RUN_ID
         , UPD_TS
    )
    VALUES (
           d.LOAN_NO
         , d.OLDEST_DUE_DATE + 1
         , NULL
         , d.DELINQ_DAYS
         , d.DELINQ_CLASS
         , NULL
         , v_proc_date
         , v_proc_date
         , v_run_id
         , SYSTIMESTAMP
    );

  v_merge_cnt := SQL%ROWCOUNT;

  -- ----------------------------------------------------------------
  -- 2. 解消
  --    継続中の履歴のうち、当日の延滞状況に無い貸出を閉じる。
  --    解消区分は契約の状態で決める（完済 4、条件変更 2、それ以外は入金 1）
  -- ----------------------------------------------------------------
  UPDATE DWH_DELINQ_HISTORY h
     SET h.DELINQ_END_DATE = v_proc_date
       , h.CURE_KBN = (
           SELECT CASE
                    WHEN lc.STATUS_CD    = '90' THEN '4'
                    WHEN lc.RESTRUCT_FLG = '1'  THEN '2'
                    ELSE '1'
                  END
             FROM DWH_LOAN_CONTRACT lc
            WHERE lc.LOAN_NO = h.LOAN_NO
         )
       , h.UPD_PROC_DATE = v_proc_date
       , h.UPD_TS        = SYSTIMESTAMP
   WHERE h.DELINQ_END_DATE IS NULL
     AND NOT EXISTS (
           SELECT 1
             FROM DWH_DELINQUENCY_DAILY dd
            WHERE dd.BASE_DATE = v_proc_date
              AND dd.LOAN_NO   = h.LOAN_NO
         );

  v_cure_cnt := SQL%ROWCOUNT;

  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_merge_cnt + v_cure_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_DELINQ_HISTORY;
/
