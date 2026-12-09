-- ====================================================================
-- 07_view.sql  照会用ビュー
-- 実行ユーザー: CDWH
-- ====================================================================
SET DEFINE OFF
ALTER SESSION SET NLS_LENGTH_SEMANTICS = CHAR;

-- 照会用の顧客ビュー（営業店・本部の照会画面から使う）
CREATE OR REPLACE VIEW V_CUSTOMER_MASKED AS
SELECT c.CUST_NO,
       c.CUST_KBN,
       SUBSTR(c.CUST_NAME_KANA, 1, 1) || '＊＊＊' AS CUST_NAME_MASKED,
       c.BIRTH_DATE,
       c.GENDER_CD,
       c.INDUSTRY_CD,
       c.MAIN_BRANCH_CD,
       ct.ZIP_CD,
       ct.PREFECTURE_CD,
       ct.TEL_NO,
       ct.MOBILE_NO
  FROM DWH_CUSTOMER c
  LEFT JOIN DWH_CUSTOMER_CONTACT ct
    ON ct.CUST_NO = c.CUST_NO
   AND ct.ADDR_SEQ = 1
 WHERE c.CURRENT_FLG = '1';
COMMENT ON TABLE V_CUSTOMER_MASKED IS '照会用顧客（氏名をマスク）';
--
-- 実行中の貸出と当日残高
CREATE OR REPLACE VIEW V_LOAN_CURRENT AS
SELECT l.LOAN_NO,
       l.CUST_NO,
       l.BRANCH_CD,
       br.BRANCH_NAME,
       l.PRODUCT_CD,
       pr.PRODUCT_NAME,
       l.CONTRACT_DATE,
       l.MATURITY_DATE,
       l.CONTRACT_AMT,
       l.RATE,
       b.BASE_DATE,
       b.PRINCIPAL_BAL,
       b.ACCRUED_INT,
       b.NEXT_DUE_DATE
  FROM DWH_LOAN_CONTRACT l
  JOIN MST_BRANCH br
    ON br.BRANCH_CD = l.BRANCH_CD
  JOIN MST_PRODUCT pr
    ON pr.PRODUCT_CD = l.PRODUCT_CD
  JOIN CTL_PROC_DATE d
    ON d.SYSTEM_ID = 'CDWH'
  LEFT JOIN DWH_LOAN_BALANCE_DAILY b
    ON b.LOAN_NO = l.LOAN_NO
   AND b.BASE_DATE = d.PROC_DATE
 WHERE l.STATUS_CD = '10';
COMMENT ON TABLE V_LOAN_CURRENT IS '実行中の貸出と当日残高';
--
-- 当日の延滞状況（区分名つき）
CREATE OR REPLACE VIEW V_DELINQ_CURRENT AS
SELECT dl.BASE_DATE,
       dl.LOAN_NO,
       dl.CUST_NO,
       dl.BRANCH_CD,
       br.BRANCH_NAME,
       dl.PRODUCT_CD,
       dl.OLDEST_DUE_DATE,
       dl.DELINQ_DAYS,
       dl.DELINQ_CLASS,
       dc.CLASS_NAME AS DELINQ_CLASS_NAME,
       dl.UNPAID_PRINCIPAL,
       dl.UNPAID_INTEREST,
       dl.DELINQ_3M_FLG
  FROM DWH_DELINQUENCY_DAILY dl
  JOIN CTL_PROC_DATE d
    ON d.SYSTEM_ID = 'CDWH'
   AND dl.BASE_DATE = d.PROC_DATE
  JOIN MST_DELINQ_CLASS dc
    ON dc.DELINQ_CLASS = dl.DELINQ_CLASS
  JOIN MST_BRANCH br
    ON br.BRANCH_CD = dl.BRANCH_CD;
COMMENT ON TABLE V_DELINQ_CURRENT IS '当日の延滞状況';
