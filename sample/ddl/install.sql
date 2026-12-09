-- CDWH で接続して流す（00_directory.sql と 08_grant.sql は基盤管理者が別に流す）
SET DEFINE OFF
SET ECHO ON
ALTER SESSION SET NLS_LENGTH_SEMANTICS = CHAR;
WHENEVER SQLERROR EXIT SQL.SQLCODE
@@01_mst.sql
@@02_ctl.sql
@@03_stg.sql
@@04_dwh.sql
@@05_mrt.sql
@@06_rpt.sql
@@07_view.sql
