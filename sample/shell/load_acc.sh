#!/bin/bash
# ====================================================================
# 名前      : load_acc.sh（SH_LOAD_ACC）
# 概要      : 勘定系ファイル取込。勘定系から届いた 2 ファイルを SQL*Loader で
#             STG に取り込み、トレーラ件数を受信ファイル管理に記録する。
#             件数の照合は次のジョブ（PKG_FILE_RECV_CHECK）が行う。
# 呼び出し  : JN_D04_RECV_ACC/D04_020
# 引数      : なし
# 終了コード: 0 正常 / 8 異常
# 受信ファイル: /cdwh/recv/acc/<ファイル>.dat（HULFT の集信ファイル。名前に日付は付かない）
# 制御ファイル: /cdwh/ctl/<ファイル>.ctl（__PROC_DATE__ を処理日に置き換えて使う）
# 接続      : SQL*Loader は表の持ち主（/@CDWHP_OWN）、受信ファイル管理の更新は /@CDWHP
# 更新履歴  :
#   2018-10-01  新規作成
#   2020-02-17  接続をウォレット（/@CDWHP）に変更
#   2021-11-22  預金残高をダイレクト・パスで取り込むようにした
#   2026-12-08  HULFT8 への移行に合わせて受信ファイル名を日付なしに変更、
#               SQL*Loader を表の持ち主の接続で流すように変更
# ====================================================================
set -u

PROG_NAME=load_acc.sh
. /cdwh/etc/batch.env || exit 8

# 取り込むファイル（ファイル名の頭:ファイルID）
# acc_balance は約 200 万行あるのでダイレクト・パスで取り込む
FILES="acc_balance:ACC_BALANCE acc_txn:ACC_TXN"
RECV_DIR="${CDWH_RECV}/acc"

# --- 処理日・作業フォルダ ---------------------------------------------
PROC_DATE=$(get_proc_date | tr -d '[:space:]')
if ! [[ "${PROC_DATE}" =~ ^[0-9]{8}$ ]]; then
  log_msg E "処理日を取得できません（${PROC_DATE}）"
  exit 8
fi
WORK_DIR="${CDWH_WORK}/${PROC_DATE}"
mkdir -p "${WORK_DIR}" || exit 8

# --- 1 ファイルの取込 -------------------------------------------------
#   load_one <ファイル名の頭> <ファイルID> [sqlldr の追加オプション]
load_one() {
  local base="$1" file_id="$2" extra="${3:-}"
  local data="${RECV_DIR}/${base}.dat"
  local ctl="${WORK_DIR}/${base}.ctl"
  local trailer cnt recv_ts rc

  if [ ! -s "${data}" ]; then
    log_msg E "受信ファイルがありません: ${data}"
    return 8
  fi

  # 1. トレーラ行（T,件数）から件数を取る
  trailer=$(tail -1 "${data}" | tr -d '\r')
  if ! [[ "${trailer}" =~ ^T,([0-9]+)$ ]]; then
    log_msg E "トレーラ行が正しくありません: ${base}（${trailer:0:20}）"
    return 8
  fi
  cnt="${BASH_REMATCH[1]}"
  cnt=$((10#${cnt}))

  # 2. SQL*Loader で取り込む（制御ファイルの処理日を置き換える）
  sed "s/__PROC_DATE__/${PROC_DATE}/g" "${CDWH_CTL}/${base}.ctl" > "${ctl}" || return 8
  sqlldr userid="${CDWH_CONN_OWN}" control="${ctl}" data="${data}" \
         log="${CDWH_LOG}/${base}_${PROC_DATE}.log" bad="${CDWH_LOG}/${base}_${PROC_DATE}.bad" \
         errors=0 silent=header,feedback ${extra}
  rc=$?
  if [ ${rc} -ne 0 ]; then
    log_msg E "SQL*Loader が異常終了しました: ${base}（RC=${rc}、ログ ${CDWH_LOG}/${base}_${PROC_DATE}.log）"
    return 8
  fi

  # 3. 受信ファイル管理にトレーラ件数を記録（照合は未実施 '0'）
  recv_ts=$(date -r "${data}" '+%Y%m%d%H%M%S')
  run_sql "
MERGE INTO CTL_FILE_RECV r
USING (SELECT '${file_id}' AS fid, TO_DATE('${PROC_DATE}', 'YYYYMMDD') AS pdt FROM DUAL) s
   ON (r.FILE_ID = s.fid AND r.PROC_DATE = s.pdt)
 WHEN MATCHED THEN UPDATE SET
      r.FILE_NAME = '$(basename "${data}")', r.RECV_TS = TO_TIMESTAMP('${recv_ts}', 'YYYYMMDDHH24MISS'),
      r.TRAILER_CNT = ${cnt}, r.LOADED_CNT = NULL, r.CHECK_STATUS = '0', r.UPD_TS = SYSTIMESTAMP
 WHEN NOT MATCHED THEN INSERT (FILE_ID, PROC_DATE, FILE_NAME, RECV_TS, TRAILER_CNT, LOADED_CNT, CHECK_STATUS, UPD_TS)
      VALUES (s.fid, s.pdt, '$(basename "${data}")', TO_TIMESTAMP('${recv_ts}', 'YYYYMMDDHH24MISS'),
              ${cnt}, NULL, '0', SYSTIMESTAMP);
COMMIT;" > /dev/null || { log_msg E "受信ファイル管理を更新できません: ${file_id}"; return 8; }

  log_msg I "取込完了 ${base} トレーラ件数=${cnt}"
  return 0
}

# --- 本体 -------------------------------------------------------------
log_msg I "勘定系ファイル取込 開始 処理日=${PROC_DATE}"
for ENTRY in ${FILES}; do
  if [ "${ENTRY%%:*}" = "acc_balance" ]; then
    load_one "${ENTRY%%:*}" "${ENTRY##*:}" "direct=true" || exit 8
  else
    load_one "${ENTRY%%:*}" "${ENTRY##*:}" || exit 8
  fi
done
log_msg I "勘定系ファイル取込 正常終了"
exit 0
