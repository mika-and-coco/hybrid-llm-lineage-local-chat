#!/bin/bash
# ====================================================================
# 名前      : run_plsql.sh（SH_RUN_PLSQL）
# 概要      : ジョブから PL/SQL のプログラムを呼ぶ共通のシェル。
#             パッケージ（PKG_）は RUN を、プロシージャ（PRC_）は本体を呼び、
#             終了コードを JP1/AJS3 に返す。
# 呼び出し  : JP1/AJS3 の各ジョブ（sc="/cdwh/bin/run_plsql.sh"; prm="<プログラムID> [引数]";）
# 引数      : $1     プログラムID
#             $2 以降 プログラムへの引数（文字列として渡す）
# 環境変数  : JOB_ID  ジョブID（JP1/AJS3 のジョブ定義 env="JOB_ID=<ジョブ名>" で渡る）
# 終了コード: 0 正常 / 8 異常（SQL エラー） / 12 接続できない
# ログ      : /cdwh/log/<プログラムID>_YYYYMMDD_HHMMSS.log
# 更新履歴  :
#   2018-10-01  新規作成
#   2019-03-18  プログラムへの引数を複数渡せるようにした
#   2021-08-30  接続エラーを終了コード 12 で返すようにした
# ====================================================================
set -u

PROG_NAME=run_plsql.sh
. /cdwh/etc/batch.env || exit 8

# --- 接続先 ---------------------------------------------------------
CONNECT_STR="CDWH_BATCH/Cdwh#2024@CDWHP"

# --- 引数の確認 -----------------------------------------------------
if [ $# -lt 1 ]; then
  log_msg E "引数が足りません（使い方: run_plsql.sh <プログラムID> [引数...]）"
  exit 8
fi
PROGRAM_ID="$1"
shift
JOB_ID_VAL="${JOB_ID:-MANUAL}"

# プログラムID は SQL に埋め込むので、決まった形だけを受け付ける
if ! [[ "${PROGRAM_ID}" =~ ^(PKG|PRC)_[A-Z0-9_]{1,26}$ ]]; then
  log_msg E "プログラムID が正しくありません: ${PROGRAM_ID}"
  exit 8
fi
if ! [[ "${JOB_ID_VAL}" =~ ^[A-Za-z0-9_]{1,30}$ ]]; then
  log_msg E "ジョブID が正しくありません: ${JOB_ID_VAL}"
  exit 8
fi

# --- 呼び出し文の組み立て --------------------------------------------
# 第 1 引数にジョブID、続けてプログラムへの引数を位置で渡す。
# 引数の中の単一引用符は 2 つに重ねて文字列リテラルにする。
SQ="'"
CALL_ARGS="'${JOB_ID_VAL}'"
for ARG in "$@"; do
  CALL_ARGS="${CALL_ARGS}, '${ARG//${SQ}/${SQ}${SQ}}'"
done
if [[ "${PROGRAM_ID}" == PKG_* ]]; then
  CALL_STMT="${PROGRAM_ID}.RUN(${CALL_ARGS})"
else
  CALL_STMT="${PROGRAM_ID}(${CALL_ARGS})"
fi

LOG_FILE="${CDWH_LOG}/${PROGRAM_ID}_$(date '+%Y%m%d_%H%M%S').log"
log_msg I "開始 ${CALL_STMT} JOB_ID=${JOB_ID_VAL}"

# --- 実行 -----------------------------------------------------------
sqlplus -s -L $CONNECT_STR > "${LOG_FILE}" 2>&1 <<EOF
WHENEVER OSERROR EXIT 8
WHENEVER SQLERROR EXIT 8 ROLLBACK
SET SERVEROUTPUT ON SIZE UNLIMITED
SET FEEDBACK OFF VERIFY OFF ECHO OFF DEFINE OFF
ALTER SESSION SET CURRENT_SCHEMA = CDWH;
BEGIN
  ${CALL_STMT};
END;
/
EXIT 0
EOF
RC=$?

# --- 結果の判定 -----------------------------------------------------
if [ ${RC} -eq 0 ]; then
  log_msg I "正常終了 ${PROGRAM_ID}"
  exit 0
fi

# 接続できなかったとき（利用者・パスワード・接続先・リスナー）は 12
if grep -qE 'ORA-01017|ORA-12154|ORA-12514|ORA-12541|ORA-12170|ORA-12537|ORA-28000|ORA-28001|SP2-0306|SP2-0751' "${LOG_FILE}"; then
  log_msg E "DB に接続できません ${PROGRAM_ID}（ログ: ${LOG_FILE}）"
  exit 12
fi

ERR_LINE=$(grep -m1 -E 'ORA-[0-9]{5}' "${LOG_FILE}")
log_msg E "異常終了 ${PROGRAM_ID} RC=${RC} ${ERR_LINE:-}（ログ: ${LOG_FILE}）"
exit 8
