SET DEFINE OFF
-- ====================================================================
-- 名前      : 00_param.sql
-- 概要      : パラメータ・処理日付・マスタの初期値
--             CTL_PARAM、CTL_PROC_DATE と、MST_ の最小限の初期値
--             （延滞区分・債務者区分・引当率・担保種類・経営会議月報の項目）を入れる。
--             MERGE で入れるので、何度流してもよい（既存の値は上書きする）。
-- 実行ユーザー: CDWH
-- 更新履歴  :
--   2018-10-01  新規作成
--   2020-04-01  引当率に適用期間を追加
--   2020-12-14  大口信用供与等の基準をパラメータに追加
-- ====================================================================
WHENEVER SQLERROR EXIT SQL.SQLCODE ROLLBACK
--
-- --------------------------------------------------------------------
-- 1. パラメータ（CTL_PARAM）
-- --------------------------------------------------------------------
MERGE INTO CTL_PARAM t
USING (
  SELECT 'REPORT' AS grp, 'CAPITAL_AMT' AS pkey, '180000000000' AS pval, '自己資本額（円）。大口与信の比率の分母' AS rmk FROM DUAL UNION ALL
  SELECT 'REPORT', 'LARGE_EXP_REPORT_PCT', '10', '大口信用供与等の報告対象（自己資本比 %）' FROM DUAL UNION ALL
  SELECT 'REPORT', 'LARGE_EXP_LIMIT_PCT', '25', '行内上限（自己資本比 %）' FROM DUAL UNION ALL
  SELECT 'COLLECTION', 'STAGE2_DAYS', '15', '督促段階 2 の下限日数' FROM DUAL UNION ALL
  SELECT 'COLLECTION', 'STAGE3_DAYS', '45', '督促段階 3 の下限日数' FROM DUAL UNION ALL
  SELECT 'COLLECTION', 'STAGE4_DAYS', '90', '督促段階 4 の下限日数' FROM DUAL UNION ALL
  SELECT 'PURGE', 'DWH_LOAN_BALANCE_DAILY', '400D', '貸出残高日次の保存期間' FROM DUAL UNION ALL
  SELECT 'PURGE', 'DWH_DELINQUENCY_DAILY', '400D', '延滞状況日次の保存期間' FROM DUAL UNION ALL
  SELECT 'PURGE', 'DWH_DEPOSIT_BALANCE', '60D', '預金残高日次の保存期間' FROM DUAL UNION ALL
  SELECT 'PURGE', 'DWH_DEPOSIT_TXN', '13M', '入出金明細の保存期間' FROM DUAL UNION ALL
  SELECT 'PURGE', 'DWH_REPAY_RESULT', '120M', '返済実績の保存期間' FROM DUAL UNION ALL
  SELECT 'PURGE', 'MRT_DELINQ_SUMMARY_D', '400D', '延滞集計日次の保存期間' FROM DUAL
) s
ON (t.PARAM_GROUP = s.grp AND t.PARAM_KEY = s.pkey)
WHEN MATCHED THEN UPDATE SET
  t.PARAM_VALUE = s.pval, t.REMARKS = s.rmk, t.UPD_TS = SYSTIMESTAMP
WHEN NOT MATCHED THEN INSERT (PARAM_GROUP, PARAM_KEY, PARAM_VALUE, REMARKS, UPD_TS)
  VALUES (s.grp, s.pkey, s.pval, s.rmk, SYSTIMESTAMP);
--
-- --------------------------------------------------------------------
-- 2. 処理日付（CTL_PROC_DATE）
--    稼働開始時の値。以後は日次開始のジョブ（PRC_SET_PROC_DATE）が進める。
-- --------------------------------------------------------------------
MERGE INTO CTL_PROC_DATE t
USING (
  SELECT 'CDWH' AS sys_id,
         DATE '2026-12-07' AS pdt,
         DATE '2026-12-04' AS prev_dt,
         DATE '2026-12-08' AS next_dt,
         '0' AS me_flg,
         DATE '2026-11-01' AS pmonth
    FROM DUAL
) s
ON (t.SYSTEM_ID = s.sys_id)
WHEN MATCHED THEN UPDATE SET
  t.PROC_DATE = s.pdt, t.PREV_PROC_DATE = s.prev_dt, t.NEXT_PROC_DATE = s.next_dt,
  t.MONTH_END_FLG = s.me_flg, t.PROC_MONTH = s.pmonth, t.UPD_TS = SYSTIMESTAMP
WHEN NOT MATCHED THEN INSERT (SYSTEM_ID, PROC_DATE, PREV_PROC_DATE, NEXT_PROC_DATE, MONTH_END_FLG, PROC_MONTH, UPD_TS)
  VALUES (s.sys_id, s.pdt, s.prev_dt, s.next_dt, s.me_flg, s.pmonth, SYSTIMESTAMP);
--
-- --------------------------------------------------------------------
-- 3. 延滞区分（MST_DELINQ_CLASS）
--    延滞月数が FROM_MONTHS 以上 TO_MONTHS 未満（NULL は上限なし）の区分。
--    区分 '0'（延滞なし）は延滞していない貸出に使う値で、範囲には当たらない。
-- --------------------------------------------------------------------
MERGE INTO MST_DELINQ_CLASS t
USING (
  SELECT '0' AS cls, '延滞なし' AS nm, 0 AS fm, 0 AS tm, 0 AS sno FROM DUAL UNION ALL
  SELECT '1', '1か月未満', 0, 1, 1 FROM DUAL UNION ALL
  SELECT '2', '1か月以上3か月未満', 1, 3, 2 FROM DUAL UNION ALL
  SELECT '3', '3か月以上6か月未満', 3, 6, 3 FROM DUAL UNION ALL
  SELECT '4', '6か月以上', 6, NULL, 4 FROM DUAL
) s
ON (t.DELINQ_CLASS = s.cls)
WHEN MATCHED THEN UPDATE SET
  t.CLASS_NAME = s.nm, t.FROM_MONTHS = s.fm, t.TO_MONTHS = s.tm, t.SORT_NO = s.sno, t.UPD_TS = SYSTIMESTAMP
WHEN NOT MATCHED THEN INSERT (DELINQ_CLASS, CLASS_NAME, FROM_MONTHS, TO_MONTHS, SORT_NO, UPD_TS)
  VALUES (s.cls, s.nm, s.fm, s.tm, s.sno, SYSTIMESTAMP);
--
-- --------------------------------------------------------------------
-- 4. 債務者区分（MST_OBLIGOR_CLASS）
--    開示債権区分 1:破産更生等 2:危険 3:要管理 4:正常
-- --------------------------------------------------------------------
MERGE INTO MST_OBLIGOR_CLASS t
USING (
  SELECT '10' AS cls, '正常先' AS nm, '4' AS disc, 10 AS sno FROM DUAL UNION ALL
  SELECT '20', 'その他要注意先', '4', 20 FROM DUAL UNION ALL
  SELECT '30', '要管理先', '3', 30 FROM DUAL UNION ALL
  SELECT '40', '破綻懸念先', '2', 40 FROM DUAL UNION ALL
  SELECT '50', '実質破綻先', '1', 50 FROM DUAL UNION ALL
  SELECT '60', '破綻先', '1', 60 FROM DUAL
) s
ON (t.OBLIGOR_CLASS = s.cls)
WHEN MATCHED THEN UPDATE SET
  t.CLASS_NAME = s.nm, t.DISCLOSURE_CLASS = s.disc, t.SORT_NO = s.sno, t.UPD_TS = SYSTIMESTAMP
WHEN NOT MATCHED THEN INSERT (OBLIGOR_CLASS, CLASS_NAME, DISCLOSURE_CLASS, SORT_NO, UPD_TS)
  VALUES (s.cls, s.nm, s.disc, s.sno, SYSTIMESTAMP);
--
-- --------------------------------------------------------------------
-- 5. 引当率（MST_PROVISION_RATE）
--    率は小数で持つ（0.85% は 0.0085）。算定基礎 1:未保全額 2:債権額
-- --------------------------------------------------------------------
MERGE INTO MST_PROVISION_RATE t
USING (
  SELECT '10' AS cls, DATE '2020-04-01' AS afrom, DATE '9999-12-31' AS ato, 0.0021 AS rate, '2' AS basis FROM DUAL UNION ALL
  SELECT '20', DATE '2020-04-01', DATE '9999-12-31', 0.0085, '2' FROM DUAL UNION ALL
  SELECT '30', DATE '2020-04-01', DATE '9999-12-31', 0.1250, '1' FROM DUAL UNION ALL
  SELECT '40', DATE '2020-04-01', DATE '9999-12-31', 0.6500, '1' FROM DUAL UNION ALL
  SELECT '50', DATE '2020-04-01', DATE '9999-12-31', 1.0000, '1' FROM DUAL UNION ALL
  SELECT '60', DATE '2020-04-01', DATE '9999-12-31', 1.0000, '1' FROM DUAL
) s
ON (t.OBLIGOR_CLASS = s.cls AND t.APPLY_FROM = s.afrom)
WHEN MATCHED THEN UPDATE SET
  t.APPLY_TO = s.ato, t.PROVISION_RATE = s.rate, t.RATE_BASIS = s.basis, t.UPD_TS = SYSTIMESTAMP
WHEN NOT MATCHED THEN INSERT (OBLIGOR_CLASS, APPLY_FROM, APPLY_TO, PROVISION_RATE, RATE_BASIS, UPD_TS)
  VALUES (s.cls, s.afrom, s.ato, s.rate, s.basis, SYSTIMESTAMP);
--
-- --------------------------------------------------------------------
-- 6. 担保種類（MST_COLLATERAL_TYPE）
--    掛目は評価額に乗じる率、保全充当順位は小さいほど先に充当する
-- --------------------------------------------------------------------
MERGE INTO MST_COLLATERAL_TYPE t
USING (
  SELECT '101' AS cd, '自行預金' AS nm, 1.0000 AS hc, 1 AS pri FROM DUAL UNION ALL
  SELECT '201', '国債・地方債', 0.9500, 2 FROM DUAL UNION ALL
  SELECT '202', '上場株式', 0.7000, 3 FROM DUAL UNION ALL
  SELECT '301', '不動産（土地）', 0.7000, 4 FROM DUAL UNION ALL
  SELECT '302', '不動産（建物）', 0.6000, 5 FROM DUAL UNION ALL
  SELECT '901', 'その他', 0.5000, 9 FROM DUAL
) s
ON (t.COLLATERAL_TYPE_CD = s.cd)
WHEN MATCHED THEN UPDATE SET
  t.TYPE_NAME = s.nm, t.HAIRCUT_RATE = s.hc, t.PRIORITY = s.pri, t.UPD_TS = SYSTIMESTAMP
WHEN NOT MATCHED THEN INSERT (COLLATERAL_TYPE_CD, TYPE_NAME, HAIRCUT_RATE, PRIORITY, UPD_TS)
  VALUES (s.cd, s.nm, s.hc, s.pri, SYSTIMESTAMP);
--
-- --------------------------------------------------------------------
-- 7. 経営会議月報の項目（MST_REPORT_ITEM、REPORT_ID='MGMT01'）
--    単位区分 1:円 2:千円 3:百万円 4:件 5:%
-- --------------------------------------------------------------------
MERGE INTO MST_REPORT_ITEM t
USING (
  SELECT 'MGMT01' AS rid, 1 AS ino, 'LOAN_BAL_TOTAL' AS icd, '貸出残高合計' AS inm, '9,999,999,999,999' AS fmt, '1' AS unit FROM DUAL UNION ALL
  SELECT 'MGMT01', 2, 'NEW_LOAN_AMT', '新規実行額', '9,999,999,999,999', '1' FROM DUAL UNION ALL
  SELECT 'MGMT01', 3, 'DELINQ_RATE', '延滞率（件数）', '990.9999', '5' FROM DUAL UNION ALL
  SELECT 'MGMT01', 4, 'DEPOSIT_BAL_TOTAL', '預金残高合計', '9,999,999,999,999', '1' FROM DUAL UNION ALL
  SELECT 'MGMT01', 5, 'DISCLOSURE_RATIO', '開示債権比率', '990.9999', '5' FROM DUAL
) s
ON (t.REPORT_ID = s.rid AND t.ITEM_NO = s.ino)
WHEN MATCHED THEN UPDATE SET
  t.ITEM_CD = s.icd, t.ITEM_NAME = s.inm, t.ITEM_FORMAT = s.fmt, t.UNIT_KBN = s.unit, t.UPD_TS = SYSTIMESTAMP
WHEN NOT MATCHED THEN INSERT (REPORT_ID, ITEM_NO, ITEM_CD, ITEM_NAME, ITEM_FORMAT, UNIT_KBN, UPD_TS)
  VALUES (s.rid, s.ino, s.icd, s.inm, s.fmt, s.unit, SYSTIMESTAMP);
--
COMMIT;
