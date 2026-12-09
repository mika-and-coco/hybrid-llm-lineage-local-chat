#!/bin/bash
# ====================================================================
# 名前      : send_file.sh（SH_SEND_FILE）
# 概要      : ファイル送信。送信ファイル管理で未送信（SEND_STATUS='0'）の
#             ファイルを HULFT で配信し、送信結果を記録する。
#             送信できたファイルは /cdwh/send/done に移す。
# 呼び出し  : JN_D10_RPT_DAILY/D10_050（DAILY）、JN_M04_RPT_REG/M04_080（MONTHLY_REG）、
#             JN_M05_RPT_MGMT/M05_030（MONTHLY_MGMT）
# 引数      : $1 種類（DAILY / MONTHLY_REG / MONTHLY_MGMT）
# 終了コード: 0 正常 / 8 送信失敗あり
# 配信      : utlsend -f <ファイルID> -file <ファイル> -sync -w <秒>（同期転送）
#             ファイルID はファイル名の頭で決める（配信管理情報 hulft_snd.prm と同じ）。
#             配信管理情報のファイル名は日付なしなので、-file で当日のファイル名を渡す
#             （システム動作環境設定の動的パラメータ指定が有効であること）。
# 更新履歴  :
#   2018-11-05  新規作成
#   2019-03-18  月次の当局向け報告を追加
#   2019-05-20  経営会議月報を追加
#   2026-12-08  HULFT8 への移行に合わせて utlsend で配信するように変更
# ====================================================================
set -u

PROG_NAME=send_file.sh
. /cdwh/etc/batch.env || exit 8

KIND="${1:-}"
case "${KIND}" in
  DAILY|MONTHLY_REG|MONTHLY_MGMT) ;;
  *) log_msg E "種類の指定が正しくありません: '${KIND}'"; exit 8 ;;
esac
DONE_DIR="${CDWH_SEND}/done"
mkdir -p "${DONE_DIR}" || { log_msg E "送信済みフォルダを作れません: ${DONE_DIR}"; exit 8; }

# --- ファイル名の頭から種類と HULFT のファイルID を決める ----------------
#   file_id_of <ファイル名>  → 標準出力にファイルID（種類が違えば空）
file_id_of() {
  case "${KIND}:$1" in
    DAILY:delinq_daily_list_*)      echo CDWHS01 ;;
    DAILY:collection_notice_*)      echo CDWHS02 ;;
    MONTHLY_REG:risk_loan_*)        echo CDWHS03 ;;
    MONTHLY_REG:self_assess_*)      echo CDWHS04 ;;
    MONTHLY_REG:large_exposure_*)   echo CDWHS05 ;;
    MONTHLY_REG:industry_loan_*)    echo CDWHS06 ;;
    MONTHLY_REG:provision_*)        echo CDWHS07 ;;
    MONTHLY_MGMT:mgmt_monthly_*)    echo CDWHS08 ;;
    *)                              echo "" ;;
  esac
}

# --- 1. 処理日の未送信ファイルを読む -----------------------------------
PROC_DATE=$(get_proc_date | tr -d '[:space:]')
if ! [[ "${PROC_DATE}" =~ ^[0-9]{8}$ ]]; then
  log_msg E "処理日を取得できません（${PROC_DATE}）"
  exit 8
fi
FILE_LIST=$(run_sql "SELECT FILE_NAME FROM CTL_FILE_SEND
 WHERE PROC_DATE = TO_DATE('${PROC_DATE}', 'YYYYMMDD') AND SEND_STATUS = '0' ORDER BY FILE_ID;")
if [ $? -ne 0 ]; then
  log_msg E "送信ファイル管理を読めません"
  exit 8
fi

# --- 2. 1 ファイルずつ配信し、結果を記録 -------------------------------
SENT=0
FAILED=0
log_msg I "ファイル送信 開始 種類=${KIND} 処理日=${PROC_DATE}"
for FNAME in ${FILE_LIST}; do
  FILE_ID=$(file_id_of "${FNAME}")
  [ -z "${FILE_ID}" ] && continue
  # ファイル名は SQL とコマンドに渡すので、決まった形だけを扱う
  if ! [[ "${FNAME}" =~ ^[a-z_]+_[0-9]{6,8}\.csv$ ]]; then
    log_msg W "ファイル名の形が正しくないので送りません: ${FNAME}"
    FAILED=$((FAILED + 1))
    continue
  fi
  # 同期転送で配信する（終了ステータス 0 が正常、0 以外は異常）
  "${UTLSEND_CMD}" -f "${FILE_ID}" -file "${CDWH_SEND}/${FNAME}" -sync -w "${UTLSEND_WAIT_SEC}"
  XRC=$?
  if [ ${XRC} -eq 0 ]; then
    STATUS=1
    SENT=$((SENT + 1))
    log_msg I "送信完了 ${FILE_ID} ${FNAME}"
    if ! mv -f "${CDWH_SEND}/${FNAME}" "${DONE_DIR}/"; then
      log_msg W "送信済みフォルダに移せません: ${FNAME}"
    fi
  else
    STATUS=9
    FAILED=$((FAILED + 1))
    log_msg E "送信失敗 ${FILE_ID} ${FNAME}（utlsend 終了ステータス=${XRC}）"
  fi
  run_sql "UPDATE CTL_FILE_SEND SET SEND_STATUS = '${STATUS}', SEND_TS = SYSTIMESTAMP, UPD_TS = SYSTIMESTAMP
 WHERE PROC_DATE = TO_DATE('${PROC_DATE}', 'YYYYMMDD') AND FILE_NAME = '${FNAME}';
COMMIT;" > /dev/null || { log_msg E "送信結果を記録できません: ${FNAME}"; FAILED=$((FAILED + 1)); }
done

# --- 3. 結果 -----------------------------------------------------------
log_msg I "ファイル送信 終了 送信=${SENT} 失敗=${FAILED}"
if [ ${FAILED} -gt 0 ]; then
  exit 8
fi
exit 0
