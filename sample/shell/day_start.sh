#!/bin/bash
# ====================================================================
# 名前      : day_start.sh（SH_DAY_START）
# 概要      : 日次開始。処理日を翌営業日に進め、当日の作業フォルダを作る。
# 呼び出し  : JN_D01_START/D01_010
# 引数      : なし
# 終了コード: 0 正常 / 8 異常
# 更新履歴  :
#   2018-10-01  新規作成
#   2020-02-17  処理日の取得をウォレットによる接続に変更
# ====================================================================
set -u

PROG_NAME=day_start.sh
. /cdwh/etc/batch.env || exit 8

log_msg I "日次開始"

# --- 1. 処理日を進める（営業日カレンダーの翌営業日） -------------------
"${CDWH_BIN}/run_plsql.sh" PRC_SET_PROC_DATE NEXT
RC=$?
if [ ${RC} -ne 0 ]; then
  log_msg E "処理日の更新に失敗しました（RC=${RC}）"
  exit 8
fi

# --- 2. 新しい処理日を取得 ---------------------------------------------
PROC_DATE=$(get_proc_date | tr -d '[:space:]')
if ! [[ "${PROC_DATE}" =~ ^[0-9]{8}$ ]]; then
  log_msg E "処理日を取得できません（${PROC_DATE}）"
  exit 8
fi
log_msg I "処理日 ${PROC_DATE}"

# --- 3. 当日の作業フォルダを作る ---------------------------------------
WORK_DIR="${CDWH_WORK}/${PROC_DATE}"
if ! mkdir -p "${WORK_DIR}"; then
  log_msg E "作業フォルダを作れません: ${WORK_DIR}"
  exit 8
fi
log_msg I "作業フォルダ ${WORK_DIR}"

log_msg I "日次開始 正常終了"
exit 0
