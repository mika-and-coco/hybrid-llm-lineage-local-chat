#!/bin/bash
# ====================================================================
# 名前      : notify.sh（SH_NOTIFY）
# 概要      : 異常通知。ジョブの異常を運用監視に通知する。
#             各ネストジョブネットのリカバリージョブ（R_<ジョブネットID>）として
#             JP1/AJS3 から呼ばれるほか、日次終了の確認（day_end.sh）からも呼ばれる。
#             通知にはジョブネット・ジョブ・終了コード（リカバリージョブからは
#             ルートジョブネット名と先行の終了状態）だけを渡し、データの中身は渡さない。
#             どのジョブが異常かは運用担当が JP1/AJS3 の画面で確かめる。
# 呼び出し  : リカバリージョブ（sc="/cdwh/bin/notify.sh"; prm="<ジョブネットID>";）
#             day_end.sh（notify.sh <ジョブネットID> <ジョブID> <終了コード>）
# 引数      : $1 ジョブネットID  $2 ジョブID（省略可）  $3 終了コード（省略可）
# 環境変数  : AJSPRE_ST   先行ユニットの終了状態（JP1/AJS3 が設定する。n/w/a）
#             AJSNETNAME  ルートジョブネット名（JP1/AJS3 が設定する）
# 終了コード: 0（通知の失敗でジョブネットの状態を変えない）
# 更新履歴  :
#   2018-10-01  新規作成
#   2021-09-13  通知できないときに syslog へ残すようにした
#   2026-12-08  JP1/AJS3 への移行に合わせ、リカバリージョブから呼ばれる形に変更
# ====================================================================
set -u

PROG_NAME=notify.sh
. /cdwh/etc/batch.env || exit 0

JOBNET="${1:-UNKNOWN}"
JOB="${2:--}"
JOB_RC="${3:--}"
ROOT_NET="${AJSNETNAME:--}"
PRE_ST="${AJSPRE_ST:--}"

# --- 1. 値の形を確かめる（決まった形以外は置き換える） -------------------
[[ "${JOBNET}" =~ ^[A-Za-z0-9_]{1,40}$ ]] || JOBNET=INVALID
[[ "${JOB}" =~ ^([A-Za-z0-9_]{1,40}|-)$ ]] || JOB=INVALID
[[ "${JOB_RC}" =~ ^([0-9]{1,5}|-)$ ]] || JOB_RC=INVALID
[[ "${ROOT_NET}" =~ ^([A-Za-z0-9_/]{1,200}|-)$ ]] || ROOT_NET=INVALID
[[ "${PRE_ST}" =~ ^([nwa]|-)$ ]] || PRE_ST=INVALID

MSG="CDWH ジョブ異常 ROOT=${ROOT_NET} JOBNET=${JOBNET} JOB=${JOB} RC=${JOB_RC} PRE_ST=${PRE_ST} HOST=$(hostname -s)"
log_msg E "${MSG}"

# --- 2. 運用監視へ通知 -------------------------------------------------
if ! "${OPSMSG_CMD}" send -s CDWH -l ERROR -m "${MSG}"; then
  # 通知できないときは syslog に残す（運用監視が別経路で拾う）
  logger -t cdwh-notify -p user.err "${MSG}（運用監視への通知に失敗）"
  log_msg W "運用監視への通知に失敗しました"
fi

exit 0
