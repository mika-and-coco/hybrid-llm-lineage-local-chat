SET DEFINE OFF
-- ====================================================================
-- プログラムID : PRC_DWH_CUSTOMER_CONTACT
-- 名称         : 顧客連絡先統合
-- 概要         : 顧客住所・連絡先（STG_CIF_ADDRESS、毎日全件）を
--                DWH_CUSTOMER_CONTACT に最新状態で反映し、住所1 から
--                都道府県コードを付ける。全件ファイルなので、STG に無い
--                連絡先は削除する。
-- 入力         : STG_CIF_ADDRESS、MST_CODE
-- 出力         : DWH_CUSTOMER_CONTACT
-- 呼び出し     : JN_D05_DWH_CUST/D05_020
-- 備考         : 都道府県コードは MST_CODE（CODE_TYPE='PREF'）の名称で
--                住所1 が始まる行のコード値。当たらなければ NULL。
-- 更新履歴
--   2021-04-01  初版
--   2023-01-16  都道府県コードの付与を追加
-- ====================================================================
CREATE OR REPLACE PROCEDURE PRC_DWH_CUSTOMER_CONTACT (
  p_job_id IN VARCHAR2
)
IS
  c_program_id CONSTANT VARCHAR2(30) := 'PRC_DWH_CUSTOMER_CONTACT';
  v_run_id     NUMBER;
  v_proc_date  DATE;
  v_in_cnt     NUMBER := 0;
  v_merge_cnt  NUMBER := 0;
  v_del_cnt    NUMBER := 0;
BEGIN
  v_run_id    := PKG_CTL_COMMON.START_RUN(c_program_id, p_job_id);
  v_proc_date := PKG_CTL_COMMON.GET_PROC_DATE;
  --
  -- 当日の受信が無いまま全件削除しないよう、件数を確かめる
  --
  SELECT COUNT(*)
    INTO v_in_cnt
    FROM STG_CIF_ADDRESS
   WHERE PROC_DATE = v_proc_date;
  IF v_in_cnt = 0 THEN
    RAISE_APPLICATION_ERROR(-20131, 'STG_CIF_ADDRESS に当日分がありません');
  END IF;
  --
  -- 1-2. 連絡先を反映する（都道府県コードを付ける）
  --
  MERGE INTO DWH_CUSTOMER_CONTACT t
  USING (
    SELECT a.CUST_NO,
           TO_NUMBER(a.ADDR_SEQ) AS ADDR_SEQ,
           a.ZIP_CD,
           (SELECT MIN(m.CODE_VALUE)
              FROM MST_CODE m
             WHERE m.CODE_TYPE = 'PREF'
               AND m.VALID_FLG = '1'
               AND a.ADDRESS1 LIKE m.CODE_NAME || '%') AS PREFECTURE_CD,
           a.ADDRESS1,
           a.ADDRESS2,
           a.TEL_NO,
           a.MOBILE_NO,
           a.EMAIL,
           a.WORKPLACE_NAME
      FROM STG_CIF_ADDRESS a
     WHERE a.PROC_DATE = v_proc_date
  ) s
  ON (t.CUST_NO = s.CUST_NO AND t.ADDR_SEQ = s.ADDR_SEQ)
  WHEN MATCHED THEN UPDATE
     SET t.ZIP_CD         = s.ZIP_CD,
         t.PREFECTURE_CD  = s.PREFECTURE_CD,
         t.ADDRESS1       = s.ADDRESS1,
         t.ADDRESS2       = s.ADDRESS2,
         t.TEL_NO         = s.TEL_NO,
         t.MOBILE_NO      = s.MOBILE_NO,
         t.EMAIL          = s.EMAIL,
         t.WORKPLACE_NAME = s.WORKPLACE_NAME,
         t.UPD_PROC_DATE  = v_proc_date,
         t.UPD_TS         = SYSTIMESTAMP
  WHEN NOT MATCHED THEN INSERT (
         CUST_NO, ADDR_SEQ, ZIP_CD, PREFECTURE_CD, ADDRESS1, ADDRESS2,
         TEL_NO, MOBILE_NO, EMAIL, WORKPLACE_NAME,
         INS_PROC_DATE, UPD_PROC_DATE, INS_RUN_ID, UPD_TS
       ) VALUES (
         s.CUST_NO, s.ADDR_SEQ, s.ZIP_CD, s.PREFECTURE_CD, s.ADDRESS1, s.ADDRESS2,
         s.TEL_NO, s.MOBILE_NO, s.EMAIL, s.WORKPLACE_NAME,
         v_proc_date, v_proc_date, v_run_id, SYSTIMESTAMP
       );
  v_merge_cnt := SQL%ROWCOUNT;
  --
  -- 3. STG に無くなった連絡先を削除する
  --
  DELETE FROM DWH_CUSTOMER_CONTACT t
   WHERE NOT EXISTS (SELECT 1
                       FROM STG_CIF_ADDRESS a
                      WHERE a.PROC_DATE           = v_proc_date
                        AND a.CUST_NO             = t.CUST_NO
                        AND TO_NUMBER(a.ADDR_SEQ) = t.ADDR_SEQ);
  v_del_cnt := SQL%ROWCOUNT;
  COMMIT;
  PKG_CTL_COMMON.LOG_ERROR(v_run_id, 'I', 'CNT001',
    '顧客連絡先を反映しました（反映 ' || v_merge_cnt || ' 件、削除 ' || v_del_cnt || ' 件）',
    NULL);
  PKG_CTL_COMMON.END_RUN(v_run_id, v_in_cnt, v_merge_cnt + v_del_cnt);
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;
    PKG_CTL_COMMON.FAIL_RUN(v_run_id, SQLERRM);
    RAISE;
END PRC_DWH_CUSTOMER_CONTACT;
/
SHOW ERRORS
