#!/bin/bash
# ====================================================================
# 名前      : purge_log.sh（SH_PURGE_LOG）
# 概要      : ログ削除。/cdwh/log の保存期間（90 日）を過ぎたファイルを消す。
# 呼び出し  : JN_D11_END/D11_040
# 引数      : なし
# 終了コード: 0 正常
# 更新履歴  :
#   2018-10-01  新規作成
#   2023-04-10  保存日数を batch.env に移した
# ====================================================================
set -u

PROG_NAME=purge_log.sh
. /cdwh/etc/batch.env || exit 0

# --- 1. 対象の確認 -----------------------------------------------------
if [ ! -d "${CDWH_LOG}" ]; then
  log_msg W "ログフォルダがありません: ${CDWH_LOG}"
  exit 0
fi
CNT=$(find "${CDWH_LOG}" -type f -mtime +"${LOG_KEEP_DAYS}" | wc -l)

# --- 2. 削除 -----------------------------------------------------------
find "${CDWH_LOG}" -type f -mtime +"${LOG_KEEP_DAYS}" -delete
log_msg I "保存期間（${LOG_KEEP_DAYS} 日）を過ぎたログを削除しました ${CNT} 件"

exit 0
