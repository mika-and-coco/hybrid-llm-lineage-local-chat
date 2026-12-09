#!/bin/bash
# ====================================================================
# 名前      : recv_wait.sh（SH_RECV_WAIT）
# 概要      : 受信待ち。群のフォルダの受信完了フラグ（*.end）が
#             決まった数だけそろうまで待つ。
#             フラグは HULFT の集信後ジョブ（ジョブ起動情報 JCDWHRnn）が
#             集信の正常終了後に作る。前日分は受信ファイル退避
#             （archive_recv.sh）が、自己査定分は取込（load_sin.sh）が消す。
# 呼び出し  : JN_D02_RECV_CIF/D02_010（CIF）、JN_D03_RECV_LOAN/D03_010（LOAN）、
#             JN_D04_RECV_ACC/D04_010（ACC）、JN_M02_RATING/M02_010（SIN）
# 引数      : $1 群（CIF / LOAN / ACC / SIN）
# 終了コード: 0 そろった / 8 時間切れ・異常
#             （時間切れは運用担当が相手システムに確認する）
# 更新履歴  :
#   2018-10-01  新規作成
#   2019-03-18  自己査定結果（SIN、月次）を追加
#   2022-06-06  待つ上限を batch.env の RECV_TIMEOUT_MIN に移した
#   2026-12-08  HULFT8 への移行に合わせ、日付なしの受信完了フラグを数えるように変更
# ====================================================================
set -u

PROG_NAME=recv_wait.sh
. /cdwh/etc/batch.env || exit 8

GROUP="${1:-}"

# --- 1. 群ごとのフォルダと件数 -----------------------------------------
case "${GROUP}" in
  CIF)  RECV_DIR="${CDWH_RECV}/cif";  EXPECT=3 ;;
  LOAN) RECV_DIR="${CDWH_RECV}/loan"; EXPECT=6 ;;
  ACC)  RECV_DIR="${CDWH_RECV}/acc";  EXPECT=2 ;;
  SIN)  RECV_DIR="${CDWH_RECV}/sin";  EXPECT=1 ;;
  *)
    log_msg E "群の指定が正しくありません: '${GROUP}'（CIF / LOAN / ACC / SIN）"
    exit 8 ;;
esac
if [ ! -d "${RECV_DIR}" ]; then
  log_msg E "受信フォルダがありません: ${RECV_DIR}"
  exit 8
fi

# --- 2. 受信完了フラグがそろうまで待つ ---------------------------------
LIMIT_SEC=$(( RECV_TIMEOUT_MIN * 60 ))
log_msg I "受信待ち開始 群=${GROUP} 件数=${EXPECT} 上限=${RECV_TIMEOUT_MIN}分"
SECONDS=0
while :; do
  FOUND=$(find "${RECV_DIR}" -maxdepth 1 -type f -name '*.end' 2>/dev/null | wc -l)
  if [ "${FOUND}" -ge "${EXPECT}" ]; then
    log_msg I "受信完了 群=${GROUP} ${FOUND}/${EXPECT}（${SECONDS}秒）"
    exit 0
  fi
  if [ ${SECONDS} -ge ${LIMIT_SEC} ]; then
    log_msg E "受信待ちの時間切れ 群=${GROUP} ${FOUND}/${EXPECT}。相手システムに到着状況を確認してください"
    find "${RECV_DIR}" -maxdepth 1 -type f -name '*.end' -printf '  到着済み: %f\n' 2>/dev/null
    exit 8
  fi
  sleep "${RECV_POLL_SEC}"
done
