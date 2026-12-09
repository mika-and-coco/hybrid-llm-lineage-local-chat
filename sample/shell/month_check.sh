#!/bin/bash
# ====================================================================
# 名前      : month_check.sh（SH_MONTH_CHECK）
# 概要      : 月末判定。処理日が月末営業日（MONTH_END_FLG='1'）なら、
#             月末処理のルートジョブネット（/CDWH/CDWH_MONTH_END）を
#             JP1/AJS3 に即時実行登録する。
# 呼び出し  : JN_D11_END/D11_010
# 引数      : なし
# 終了コード: 0 正常 / 8 異常（月末フラグが読めない、即時実行登録できない）
# 更新履歴  :
#   2018-10-01  新規作成
#   2026-12-08  JP1/AJS3 への移行に合わせて ajsentry で登録するように変更
# ====================================================================
set -u

PROG_NAME=month_check.sh
. /cdwh/etc/batch.env || exit 8

MONTH_END_UNIT=/CDWH/CDWH_MONTH_END

# --- 1. 月末フラグを読む -----------------------------------------------
FLG=$(run_sql "SELECT MONTH_END_FLG FROM CTL_PROC_DATE WHERE SYSTEM_ID = 'CDWH';" | tr -d '[:space:]')
if ! [[ "${FLG}" =~ ^[01]$ ]]; then
  log_msg E "月末フラグを読めません（${FLG}）"
  exit 8
fi

# --- 2. 月末営業日なら月末処理を即時実行登録 ----------------------------
if [ "${FLG}" = "1" ]; then
  log_msg I "月末営業日のため月末処理を即時実行登録します（${MONTH_END_UNIT}）"
  "${AJSENTRY_CMD}" -n "${MONTH_END_UNIT}"
  RC=$?
  if [ ${RC} -ne 0 ]; then
    log_msg E "月末処理を即時実行登録できません（${MONTH_END_UNIT}、RC=${RC}）"
    exit 8
  fi
else
  log_msg I "月末営業日ではありません"
fi

exit 0
