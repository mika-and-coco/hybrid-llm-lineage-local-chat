#!/bin/bash
# ====================================================================
# 名前      : send_verify.sh（SH_SEND_VERIFY）
# 概要      : 送信ファイル確認。書き出したファイルの行数（見出しを除く）を、
#             送信ファイル管理の件数（RECORD_CNT）と照合する。
# 呼び出し  : JN_D10_RPT_DAILY/D10_040（DAILY）、JN_M04_RPT_REG/M04_070（MONTHLY_REG）
# 引数      : $1 種類（DAILY / MONTHLY_REG / MONTHLY_MGMT）
# 終了コード: 0 一致 / 8 不一致・異常
# 更新履歴  :
#   2018-11-05  新規作成
#   2019-03-18  月次の当局向け報告を追加
# ====================================================================
set -u

PROG_NAME=send_verify.sh
. /cdwh/etc/batch.env || exit 8

KIND="${1:-}"
case "${KIND}" in
  DAILY)        PREFIX_RE='^(delinq_daily_list|collection_notice)_[0-9]{8}\.csv$' ;;
  MONTHLY_REG)  PREFIX_RE='^(risk_loan|self_assess|large_exposure|industry_loan|provision)_[0-9]{6}\.csv$' ;;
  MONTHLY_MGMT) PREFIX_RE='^mgmt_monthly_[0-9]{6}\.csv$' ;;
  *) log_msg E "種類の指定が正しくありません: '${KIND}'"; exit 8 ;;
esac

# --- 1. 処理日の未送信ファイルと件数を読む -------------------------------
PROC_DATE=$(get_proc_date | tr -d '[:space:]')
if ! [[ "${PROC_DATE}" =~ ^[0-9]{8}$ ]]; then
  log_msg E "処理日を取得できません（${PROC_DATE}）"
  exit 8
fi
ROWS=$(run_sql "SELECT FILE_NAME || ' ' || NVL(RECORD_CNT, -1) FROM CTL_FILE_SEND
 WHERE PROC_DATE = TO_DATE('${PROC_DATE}', 'YYYYMMDD') AND SEND_STATUS = '0' ORDER BY FILE_ID;")
if [ $? -ne 0 ]; then
  log_msg E "送信ファイル管理を読めません"
  exit 8
fi

# --- 2. ファイルの行数と照合 -------------------------------------------
CHECKED=0
NG=0
while read -r FNAME REC_CNT; do
  [ -z "${FNAME:-}" ] && continue
  [[ "${FNAME}" =~ ${PREFIX_RE} ]] || continue
  CHECKED=$((CHECKED + 1))
  FPATH="${CDWH_SEND}/${FNAME}"
  if [ ! -f "${FPATH}" ]; then
    log_msg E "ファイルがありません: ${FNAME}"
    NG=$((NG + 1))
    continue
  fi
  FILE_CNT=$(( $(wc -l < "${FPATH}") - 1 ))
  if [ "${FILE_CNT}" -eq "${REC_CNT}" ]; then
    log_msg I "一致 ${FNAME} 件数=${FILE_CNT}"
  else
    log_msg E "不一致 ${FNAME} ファイル=${FILE_CNT} 管理=${REC_CNT}"
    NG=$((NG + 1))
  fi
done <<< "${ROWS}"

# --- 3. 結果 -----------------------------------------------------------
if [ ${CHECKED} -eq 0 ]; then
  log_msg E "照合するファイルがありません（種類=${KIND}）。書き出しの結果を確認してください"
  exit 8
fi
log_msg I "送信ファイル確認 終了 照合=${CHECKED} 不一致=${NG}"
[ ${NG} -gt 0 ] && exit 8
exit 0
