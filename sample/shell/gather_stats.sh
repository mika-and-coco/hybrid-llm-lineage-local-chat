#!/bin/bash
# ====================================================================
# 名前      : gather_stats.sh（SH_GATHER_STATS）
# 概要      : 統計情報取得。CDWH スキーマの古くなった（STALE）統計情報を取り直す。
# 接続      : 表の持ち主（/@CDWHP_OWN）で流す
# 呼び出し  : JN_D11_END/D11_020、JN_M06_PURGE/M06_020
# 引数      : なし
# 終了コード: 0 正常 / 4 警告（取得に失敗。翌日の夜間に取り直す）
# 更新履歴  :
#   2018-10-01  新規作成
#   2021-05-24  並列度を 4 にした
#   2026-12-08  表の持ち主の接続で流すように変更
# ====================================================================
set -u

PROG_NAME=gather_stats.sh
. /cdwh/etc/batch.env || exit 4

log_msg I "統計情報の取得 開始"
SECONDS=0

# --- 1. 古くなった統計情報を取り直す ------------------------------------
OUT=$(SQL_CONN="${CDWH_CONN_OWN}" run_sql "BEGIN
  DBMS_STATS.GATHER_SCHEMA_STATS('CDWH', options => 'GATHER STALE', degree => 4);
END;
/" 2>&1)
RC=$?

# --- 2. 結果 -----------------------------------------------------------
if [ ${RC} -ne 0 ]; then
  log_msg W "統計情報の取得に失敗しました（RC=${RC}） $(echo "${OUT}" | grep -m1 -E 'ORA-[0-9]{5}')"
  exit 4
fi
log_msg I "統計情報の取得 終了（${SECONDS} 秒）"
exit 0
