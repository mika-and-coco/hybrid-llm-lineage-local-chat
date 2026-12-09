#!/bin/bash
# ====================================================================
# 名前      : load_sin.sh（SH_LOAD_SIN）
# 概要      : 自己査定ファイル取込。審査システムから届いた自己査定結果（CSV）を
#             外部表の場所に置き、行数を受信ファイル管理に記録してから
#             取込プロシージャ（PRC_STG_SIN_RATING_LOAD）を呼ぶ。
#             取り込めたら受信完了フラグ（sin_rating.end）を消し、翌月の受信待ちに備える。
# 呼び出し  : JN_M02_RATING/M02_020
# 引数      : なし
# 終了コード: 0 正常 / 8 異常
# 受信ファイル: /cdwh/recv/sin/sin_rating.csv（HULFT の集信ファイル。名前に日付は付かない）
# 備考      : ファイルはシフト JIS のまま受信する（外部表が JA16SJIS で読む）
# 更新履歴  :
#   2019-03-18  新規作成
#   2020-02-17  接続をウォレット（/@CDWHP）に変更
#   2026-12-08  HULFT8 への移行に合わせて受信ファイル名を日付なしに変更
# ====================================================================
set -u

PROG_NAME=load_sin.sh
. /cdwh/etc/batch.env || exit 8

# --- 1. 処理日・対象月 --------------------------------------------------
PROC_DATE=$(get_proc_date | tr -d '[:space:]')
PROC_MONTH=$(get_proc_month | tr -d '[:space:]')
if ! [[ "${PROC_DATE}" =~ ^[0-9]{8}$ && "${PROC_MONTH}" =~ ^[0-9]{6}$ ]]; then
  log_msg E "処理日・対象月を取得できません（${PROC_DATE} / ${PROC_MONTH}）"
  exit 8
fi

SRC_FILE="${CDWH_RECV}/sin/sin_rating.csv"
END_FLAG="${CDWH_RECV}/sin/sin_rating.end"
EXT_FILE="${CDWH_RECV}/sin_rating.csv"
log_msg I "自己査定ファイル取込 開始 対象月=${PROC_MONTH}"

if [ ! -s "${SRC_FILE}" ]; then
  log_msg E "受信ファイルがありません: ${SRC_FILE}"
  exit 8
fi

# --- 2. 行数（見出しを除く）を数え、外部表の場所に複写 -------------------
LINES=$(wc -l < "${SRC_FILE}")
CNT=$(( LINES - 1 ))
if [ ${CNT} -lt 0 ]; then
  CNT=0
fi
if ! cp -p "${SRC_FILE}" "${EXT_FILE}"; then
  log_msg E "外部表の場所に複写できません: ${EXT_FILE}"
  exit 8
fi
log_msg I "外部表の場所に配置しました 行数=${CNT}"

# --- 3. 受信ファイル管理にトレーラ件数として行数を記録 --------------------
RECV_TS=$(date -r "${SRC_FILE}" '+%Y%m%d%H%M%S')
run_sql "
MERGE INTO CTL_FILE_RECV r
USING (SELECT 'SIN_RATING' AS fid, TO_DATE('${PROC_DATE}', 'YYYYMMDD') AS pdt FROM DUAL) s
   ON (r.FILE_ID = s.fid AND r.PROC_DATE = s.pdt)
 WHEN MATCHED THEN UPDATE SET
      r.FILE_NAME = 'sin_rating.csv', r.RECV_TS = TO_TIMESTAMP('${RECV_TS}', 'YYYYMMDDHH24MISS'),
      r.TRAILER_CNT = ${CNT}, r.LOADED_CNT = NULL, r.CHECK_STATUS = '0', r.UPD_TS = SYSTIMESTAMP
 WHEN NOT MATCHED THEN INSERT (FILE_ID, PROC_DATE, FILE_NAME, RECV_TS, TRAILER_CNT, LOADED_CNT, CHECK_STATUS, UPD_TS)
      VALUES (s.fid, s.pdt, 'sin_rating.csv', TO_TIMESTAMP('${RECV_TS}', 'YYYYMMDDHH24MISS'),
              ${CNT}, NULL, '0', SYSTIMESTAMP);
COMMIT;" > /dev/null
if [ $? -ne 0 ]; then
  log_msg E "受信ファイル管理を更新できません: SIN_RATING"
  exit 8
fi

# --- 4. 取込プロシージャを呼ぶ -----------------------------------------
"${CDWH_BIN}/run_plsql.sh" PRC_STG_SIN_RATING_LOAD
RC=$?
if [ ${RC} -ne 0 ]; then
  log_msg E "自己査定結果の取込に失敗しました（RC=${RC}）"
  exit 8
fi

# --- 5. 受信完了フラグを消す（翌月は新しいフラグを待つ） -----------------
if ! rm -f "${END_FLAG}"; then
  log_msg W "受信完了フラグを消せません: ${END_FLAG}"
fi

log_msg I "自己査定ファイル取込 正常終了"
exit 0
