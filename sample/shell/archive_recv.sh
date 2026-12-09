#!/bin/bash
# ====================================================================
# 名前      : archive_recv.sh（SH_ARCHIVE_RECV）
# 概要      : 受信ファイル退避。取り込み済みの受信ファイル（HULFT の集信ファイル）を
#             gzip で圧縮して処理日の退避フォルダに移し、受信完了フラグ（*.end）を
#             消す。古い退避フォルダも消す。
#             自己査定（/cdwh/recv/sin）は月次なので対象にしない（取込が終わったら
#             load_sin.sh がフラグを消す）。
# 呼び出し  : JN_D11_END/D11_030
# 引数      : なし
# 終了コード: 0 正常 / 4 警告（退避・削除に失敗したものがある）
# 更新履歴  :
#   2018-10-01  新規作成
#   2023-04-10  退避を残す日数を batch.env に移した
#   2026-12-08  HULFT8 への移行に合わせ、日付なしの受信ファイルと受信完了フラグを扱うように変更
# ====================================================================
set -u

PROG_NAME=archive_recv.sh
. /cdwh/etc/batch.env || exit 4

RC=0

# --- 1. 処理日 ---------------------------------------------------------
PROC_DATE=$(get_proc_date | tr -d '[:space:]')
if ! [[ "${PROC_DATE}" =~ ^[0-9]{8}$ ]]; then
  log_msg W "処理日を取得できないため退避を行いません（${PROC_DATE}）"
  exit 4
fi
ARC_DIR="${CDWH_ARCHIVE}/${PROC_DATE}"
mkdir -p "${ARC_DIR}" || { log_msg W "退避フォルダを作れません: ${ARC_DIR}"; exit 4; }

# --- 2. 受信ファイルを圧縮して退避し、受信完了フラグを消す ----------------
#   日次の受信フォルダ（cif・loan・acc）の集信ファイル（名前に日付は付かない）。
#   退避先のフォルダ名が処理日になる。
CNT=0
for SUB in cif loan acc; do
  for F in "${CDWH_RECV}/${SUB}"/*.dat; do
    [ -f "${F}" ] || continue
    if gzip -c "${F}" > "${ARC_DIR}/$(basename "${F}").gz" && rm -f "${F}"; then
      CNT=$((CNT + 1))
    else
      log_msg W "退避に失敗しました: ${F}"
      RC=4
    fi
  done
  # 受信完了フラグ（HULFT の集信後ジョブが作る）を消し、翌日の受信待ちに備える
  for E in "${CDWH_RECV}/${SUB}"/*.end; do
    [ -f "${E}" ] || continue
    rm -f "${E}" || { log_msg W "受信完了フラグを消せません: ${E}"; RC=4; }
  done
done
log_msg I "受信ファイルを退避しました ${CNT} 件 → ${ARC_DIR}"

# --- 3. 古い退避フォルダを削除 ----------------------------------------
#   名前が YYYYMMDD のフォルダだけを対象にする
while read -r OLD; do
  [ -z "${OLD}" ] && continue
  if rm -rf "${OLD}"; then
    log_msg I "古い退避フォルダを削除しました: ${OLD}"
  else
    log_msg W "古い退避フォルダを削除できません: ${OLD}"
    RC=4
  fi
done < <(find "${CDWH_ARCHIVE}" -mindepth 1 -maxdepth 1 -type d \
           -regextype posix-extended -regex '.*/[0-9]{8}' -mtime +"${ARCHIVE_KEEP_DAYS}")

exit ${RC}
