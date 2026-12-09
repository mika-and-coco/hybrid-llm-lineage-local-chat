#!/bin/bash
# ====================================================================
# 名前      : day_end.sh（SH_DAY_END）
# 概要      : 日次終了。当日の実行管理（CTL_JOB_RUN）がすべて正常か確かめ、
#             正常でないものがあれば運用監視に通知する。
# 呼び出し  : JN_D11_END/D11_050
# 引数      : なし
# 終了コード: 0 正常 / 8 異常あり
# 更新履歴  :
#   2018-10-01  新規作成
#   2022-02-14  正常でないプログラムの一覧をログに出すようにした
# ====================================================================
set -u

PROG_NAME=day_end.sh
. /cdwh/etc/batch.env || exit 8

# --- 1. 処理日 ---------------------------------------------------------
PROC_DATE=$(get_proc_date | tr -d '[:space:]')
if ! [[ "${PROC_DATE}" =~ ^[0-9]{8}$ ]]; then
  log_msg E "処理日を取得できません（${PROC_DATE}）"
  "${CDWH_BIN}/notify.sh" JN_D11_END D11_050 8
  exit 8
fi

# --- 2. 正常（N）でない実行を数える -------------------------------------
NG_CNT=$(run_sql "SELECT COUNT(*) FROM CTL_JOB_RUN
 WHERE PROC_DATE = TO_DATE('${PROC_DATE}', 'YYYYMMDD') AND STATUS <> 'N';" | tr -d '[:space:]')
if ! [[ "${NG_CNT}" =~ ^[0-9]+$ ]]; then
  log_msg E "実行管理を読めません（${NG_CNT}）"
  "${CDWH_BIN}/notify.sh" JN_D11_END D11_050 8
  exit 8
fi

# --- 3. 結果 -----------------------------------------------------------
if [ "${NG_CNT}" -ne 0 ]; then
  log_msg E "正常に終わっていない実行があります（${NG_CNT} 件）"
  # プログラムID と状態だけをログに出す
  run_sql "SELECT PROGRAM_ID || ' ' || STATUS || ' RUN_ID=' || RUN_ID FROM CTL_JOB_RUN
 WHERE PROC_DATE = TO_DATE('${PROC_DATE}', 'YYYYMMDD') AND STATUS <> 'N' ORDER BY RUN_ID;" |
    while read -r LINE; do
      [ -n "${LINE}" ] && log_msg E "  ${LINE}"
    done
  "${CDWH_BIN}/notify.sh" JN_D11_END D11_050 8
  exit 8
fi

log_msg I "日次終了 処理日=${PROC_DATE} すべて正常"
exit 0
