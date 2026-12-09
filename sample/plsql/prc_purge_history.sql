SET DEFINE OFF
-- ====================================================================
-- 名前      : PRC_PURGE_HISTORY
-- 概要      : 保存期間切れ削除。
--             パラメータ（CTL_PARAM の群 PURGE）に登録された表について、
--             保存期間を過ぎたパーティションを切り捨てる。
-- 呼び出し  : JN_M06_PURGE/M06_010（run_plsql.sh 経由）
-- 引数      : p_job_id  ジョブID
-- 入力      : CTL_PARAM
-- 出力      : DWH_LOAN_BALANCE_DAILY、DWH_DELINQUENCY_DAILY、DWH_DEPOSIT_BALANCE、
--             DWH_DEPOSIT_TXN、DWH_REPAY_RESULT、MRT_DELINQ_SUMMARY_D
--             （パラメータに登録された表。切り捨ては PKG_PARTITION_UTIL が行う）
-- パラメータ: PURGE / <表名> = <数値><単位>（単位 D:日 M:月。例 400D、13M）
-- 再実行    : 切り捨て済みのパーティションは対象にならないので、何度流してもよい
-- 更新履歴  :
--   2019-02-04  新規作成
--   2021-01-18  保存期間を表ごとにパラメータで持つように変更
--   2024-05-13  月単位の保存期間（M）に対応
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_PURGE_HISTORY (
  p_job_id IN VARCHAR2
)
IS
  c_program_id  CONSTANT VARCHAR2(30) := 'PRC_PURGE_HISTORY';
  v_run_id      NUMBER;
  v_value       VARCHAR2(400);
  v_keep        NUMBER;
  v_unit        VARCHAR2(1);
  v_in_cnt      NUMBER := 0;
  v_out_cnt     NUMBER := 0;
BEGIN
  -- ------------------------------------------------------------------
  -- 1. 実行開始
  -- ------------------------------------------------------------------
  v_run_id := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  -- ------------------------------------------------------------------
  -- 2. 保存期間の登録を表ごとに処理する
  --    （表の数だけのループ。データの行は回さない）
  -- ------------------------------------------------------------------
  FOR r_prg IN (SELECT PARAM_KEY, PARAM_VALUE
                  FROM CTL_PARAM
                 WHERE PARAM_GROUP = 'PURGE'
                 ORDER BY PARAM_KEY) LOOP
    v_in_cnt := v_in_cnt + 1;
    --
    -- 保存期間を数値部分と単位に分ける（例 400D → 400 と D）
    v_value := UPPER(TRIM(r_prg.PARAM_VALUE));
    v_unit  := SUBSTR(v_value, -1);
    IF v_unit NOT IN ('D', 'M')
       OR NOT REGEXP_LIKE(SUBSTR(v_value, 1, LENGTH(v_value) - 1), '^[0-9]{1,4}$') THEN
      RAISE_APPLICATION_ERROR(-20601,
        '保存期間の指定が正しくありません: ' || r_prg.PARAM_KEY || '=' || r_prg.PARAM_VALUE);
    END IF;
    v_keep := TO_NUMBER(SUBSTR(v_value, 1, LENGTH(v_value) - 1));
    IF v_keep <= 0 THEN
      RAISE_APPLICATION_ERROR(-20602,
        '保存期間に 0 は指定できません: ' || r_prg.PARAM_KEY || '=' || r_prg.PARAM_VALUE);
    END IF;
    --
    -- 保存期間より古いパーティションを切り捨てる
    PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'I', NULL,
      '保存期間切れのパーティションを切り捨てます（保存期間 ' || v_keep || v_unit || '）',
      r_prg.PARAM_KEY);
    PKG_PARTITION_UTIL.TRUNCATE_OLD(r_prg.PARAM_KEY, v_keep, v_unit);
    v_out_cnt := v_out_cnt + 1;
  END LOOP;
  -- ------------------------------------------------------------------
  -- 3. 登録が無いときは警告（削除が止まったままになるのを防ぐ）
  -- ------------------------------------------------------------------
  IF v_in_cnt = 0 THEN
    PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'W', 'PRG0101',
      '保存期間の登録（CTL_PARAM の群 PURGE）がありません', NULL);
  END IF;
  -- ------------------------------------------------------------------
  -- 4. 実行終了
  -- ------------------------------------------------------------------
  COMMIT;
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_out_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_PURGE_HISTORY;
/
