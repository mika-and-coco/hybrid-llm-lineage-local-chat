# -*- coding: utf-8 -*-
# ジョブネット・ファイル転送・問題・列リネージの定義

# ---------------------------------------------------------------- ジョブネット
# JP1/AJS3 のユニットとして書き出す。ジョブグループ /CDWH の下にルートジョブネット（ROOTS）を置き、
# 各ジョブネット（JN）はそのネストジョブネットにする。
# (id, 名前, 周期, 起動, 先行ジョブネット[], [(job, 名前, program_id, 引数, 先行job[])], ルートジョブネット,
#  cal_after=暦の上で先に終わっている前提のジョブネット[]（日付が違うため定義には書けない）)
# 先行ジョブネットが同じルートにあれば関連線（ar）、別のルートにあれば待ち合わせ条件（eun）で表す。
# 起動が時刻で、ルートの先頭でないジョブネットは、ネストジョブネットに自分のスケジュール（開始時刻）を持たせる。
JN = []


def jn(id_, name, cycle, start, after, jobs, root, cal_after=()):
    JN.append(dict(id=id_, name=name, cycle=cycle, start=start, after=after, jobs=jobs, root=root,
                   cal_after=list(cal_after)))


# ルートジョブネット（name, file, cm, sched=ルートのスケジュール, nested=ネストに時刻を持たせるときの日の決め方, rg=保存世代数）
ROOTS = [
    dict(name="CDWH_DAILY", file="01_cdwh_daily.ajs", cm="日次バッチ 融資・延滞管理",
         sched=[("sd", "1,en"), ("st", "1,19:30"), ("cy", "1,(1,d)"), ("sh", "1,ca")],
         nested=[("sd", "1,en"), ("cy", "1,(1,d)"), ("sh", "1,ca")], rg=10),
    dict(name="CDWH_MONTH_END", file="02_cdwh_month_end.ajs", cm="月次 月末処理（月末判定から起動）",
         sched=[("sd", "0,ud")], nested=None, rg=3),
    dict(name="CDWH_MONTH_RPT", file="03_cdwh_month_rpt.ajs", cm="月次 当局向け報告・経営月報",
         sched=[("sd", "1,*3"), ("st", "1,18:00"), ("cy", "1,(1,m)")],
         nested=[("sd", "1,*3"), ("cy", "1,(1,m)")], rg=3),
    dict(name="CDWH_MONTH_PURGE", file="04_cdwh_month_purge.ajs", cm="月次 保存期間切れ削除",
         sched=[("sd", "1,*5"), ("st", "1,22:00"), ("cy", "1,(1,m)")], nested=None, rg=3),
]


jn("JN_D01_START", "日次開始", "DAILY:BIZ", "19:30", [], [
    ("D01_010", "処理日更新", "SH_DAY_START", "", []),
], "CDWH_DAILY")
jn("JN_D02_RECV_CIF", "顧客ファイル受信・取込", "DAILY:BIZ", "20:30", ["JN_D01_START"], [
    ("D02_010", "受信待ち", "SH_RECV_WAIT", "CIF", []),
    ("D02_020", "取込", "SH_LOAD_CIF", "", ["D02_010"]),
    ("D02_030", "件数照合", "PKG_FILE_RECV_CHECK", "CIF", ["D02_020"]),
], "CDWH_DAILY")
jn("JN_D03_RECV_LOAN", "融資ファイル受信・取込", "DAILY:BIZ", "21:00", ["JN_D01_START"], [
    ("D03_010", "受信待ち", "SH_RECV_WAIT", "LOAN", []),
    ("D03_020", "取込", "SH_LOAD_LOAN", "", ["D03_010"]),
    ("D03_030", "件数照合", "PKG_FILE_RECV_CHECK", "LOAN", ["D03_020"]),
], "CDWH_DAILY")
jn("JN_D04_RECV_ACC", "勘定系ファイル受信・取込", "DAILY:BIZ", "21:30", ["JN_D01_START"], [
    ("D04_010", "受信待ち", "SH_RECV_WAIT", "ACC", []),
    ("D04_020", "取込", "SH_LOAD_ACC", "", ["D04_010"]),
    ("D04_030", "件数照合", "PKG_FILE_RECV_CHECK", "ACC", ["D04_020"]),
], "CDWH_DAILY")
jn("JN_D05_DWH_CUST", "顧客統合", "DAILY:BIZ", "-", ["JN_D02_RECV_CIF"], [
    ("D05_010", "顧客履歴", "PKG_DWH_CUSTOMER", "", []),
    ("D05_020", "顧客連絡先", "PRC_DWH_CUSTOMER_CONTACT", "", ["D05_010"]),
    ("D05_030", "与信グループ", "PRC_DWH_CREDIT_GROUP", "", ["D05_010"]),
], "CDWH_DAILY")
jn("JN_D06_DWH_LOAN", "融資統合", "DAILY:BIZ", "-", ["JN_D03_RECV_LOAN", "JN_D05_DWH_CUST"], [
    ("D06_010", "貸出契約", "PKG_DWH_LOAN_CONTRACT", "", []),
    ("D06_020", "貸出残高", "PRC_DWH_LOAN_BALANCE", "", ["D06_010"]),
    ("D06_030", "返済実績", "PRC_DWH_REPAY_RESULT", "", ["D06_010"]),
    ("D06_040", "返済予定・未収", "PRC_DWH_REPAY_SCHEDULE", "", ["D06_030"]),
    ("D06_050", "担保", "PRC_DWH_COLLATERAL", "", ["D06_010"]),
    ("D06_060", "保証", "PRC_DWH_GUARANTEE", "", ["D06_010"]),
], "CDWH_DAILY")
jn("JN_D07_DWH_ACC", "預金統合", "DAILY:BIZ", "-", ["JN_D04_RECV_ACC", "JN_D05_DWH_CUST"], [
    ("D07_010", "預金残高", "PRC_DWH_DEPOSIT_BALANCE", "", []),
    ("D07_020", "入出金明細", "PRC_DWH_DEPOSIT_TXN", "", []),
], "CDWH_DAILY")
jn("JN_D08_DELINQ", "延滞計算", "DAILY:BIZ", "-", ["JN_D06_DWH_LOAN", "JN_D07_DWH_ACC"], [
    ("D08_010", "延滞日数・区分", "PKG_DELINQ_CALC", "", []),
    ("D08_020", "延滞履歴", "PRC_DELINQ_HISTORY", "", ["D08_010"]),
], "CDWH_DAILY")
jn("JN_D09_MRT_DAILY", "日次集計", "DAILY:BIZ", "-", ["JN_D08_DELINQ"], [
    ("D09_010", "延滞集計", "PRC_MRT_DELINQ_SUMMARY_D", "", []),
    ("D09_020", "顧客別与信", "PRC_MRT_CUSTOMER_EXPOSURE", "", []),
    ("D09_030", "督促対象", "PRC_MRT_COLLECTION_LIST", "", []),
    ("D09_040", "分析用顧客", "PRC_MRT_ANALYTICS_MASK", "", ["D09_020"]),
], "CDWH_DAILY")
jn("JN_D10_RPT_DAILY", "日次帳票・送信", "DAILY:BIZ", "-", ["JN_D09_MRT_DAILY"], [
    ("D10_010", "延滞先日報", "PRC_RPT_DELINQ_DAILY_LIST", "", []),
    ("D10_020", "督促リスト", "PRC_RPT_COLLECTION_NOTICE", "", []),
    ("D10_030", "書き出し", "PKG_FILE_EXPORT", "DAILY", ["D10_010", "D10_020"]),
    ("D10_040", "件数確認", "SH_SEND_VERIFY", "DAILY", ["D10_030"]),
    ("D10_050", "送信", "SH_SEND_FILE", "DAILY", ["D10_040"]),
], "CDWH_DAILY")
jn("JN_D11_END", "日次終了", "DAILY:BIZ", "-", ["JN_D10_RPT_DAILY"], [
    ("D11_010", "月末判定", "SH_MONTH_CHECK", "", []),
    ("D11_020", "統計情報", "SH_GATHER_STATS", "", ["D11_010"]),
    ("D11_030", "受信ファイル退避", "SH_ARCHIVE_RECV", "", ["D11_010"]),
    ("D11_040", "ログ削除", "SH_PURGE_LOG", "", ["D11_010"]),
    ("D11_050", "日次終了確認", "SH_DAY_END", "", ["D11_020", "D11_030", "D11_040"]),
], "CDWH_DAILY")

jn("JN_M01_MONTH_START", "月次開始（月末残高・保全）", "MONTHLY:BY_COMMAND", "-", ["JN_D11_END"], [
    ("M01_010", "貸出月末残高", "PRC_LOAN_MONTH_END", "", []),
    ("M01_020", "保全配分", "PRC_COLLATERAL_ALLOC", "", ["M01_010"]),
], "CDWH_MONTH_END")
jn("JN_M02_RATING", "債務者区分・引当基礎", "MONTHLY:BIZ3", "18:00", [], [
    ("M02_010", "受信待ち", "SH_RECV_WAIT", "SIN", []),
    ("M02_020", "自己査定取込", "SH_LOAD_SIN", "", ["M02_010"]),
    ("M02_030", "件数照合", "PKG_FILE_RECV_CHECK", "SIN", ["M02_020"]),
    ("M02_040", "債務者区分", "PKG_OBLIGOR_RATING", "", ["M02_030"]),
    ("M02_050", "引当基礎", "PKG_MRT_PROVISION_BASE", "", ["M02_040"]),
    ("M02_060", "区分遷移", "PRC_MRT_OBLIGOR_MIGRATION", "", ["M02_040"]),
], "CDWH_MONTH_RPT", cal_after=["JN_M01_MONTH_START"])
jn("JN_M03_MRT_MONTHLY", "月次集計", "MONTHLY:AFTER", "-", ["JN_M01_MONTH_START"], [
    ("M03_010", "延滞集計", "PRC_MRT_DELINQ_SUMMARY_M", "", []),
    ("M03_020", "ポートフォリオ", "PRC_MRT_LOAN_PORTFOLIO_M", "", []),
    ("M03_030", "業種別与信", "PRC_MRT_INDUSTRY_EXPOSURE", "", []),
    ("M03_040", "大口与信", "PRC_MRT_LARGE_EXPOSURE", "", []),
    ("M03_050", "店別KPI", "PRC_MRT_BRANCH_KPI", "", []),
], "CDWH_MONTH_END")
jn("JN_M04_RPT_REG", "当局向け報告作成・送信", "MONTHLY:BIZ3", "21:00", [], [
    ("M04_010", "リスク管理債権", "PKG_RPT_RISK_LOAN", "", []),
    ("M04_020", "自己査定集計", "PRC_RPT_SELF_ASSESS", "", []),
    ("M04_030", "大口信用供与等", "PRC_RPT_LARGE_EXPOSURE", "", []),
    ("M04_040", "業種別貸出金", "PRC_RPT_INDUSTRY_LOAN", "", []),
    ("M04_050", "引当金算定基礎", "PRC_RPT_PROVISION", "", []),
    ("M04_060", "書き出し", "PKG_FILE_EXPORT", "MONTHLY_REG", ["M04_010", "M04_020", "M04_030", "M04_040", "M04_050"]),
    ("M04_070", "件数確認", "SH_SEND_VERIFY", "MONTHLY_REG", ["M04_060"]),
    ("M04_080", "送信", "SH_SEND_FILE", "MONTHLY_REG", ["M04_070"]),
], "CDWH_MONTH_RPT", cal_after=["JN_M03_MRT_MONTHLY"])
jn("JN_M05_RPT_MGMT", "経営月報作成・送信", "MONTHLY:AFTER", "-", ["JN_M04_RPT_REG"], [
    ("M05_010", "経営会議月報", "PRC_RPT_MGMT_MONTHLY", "", []),
    ("M05_020", "書き出し", "PKG_FILE_EXPORT", "MONTHLY_MGMT", ["M05_010"]),
    ("M05_030", "送信", "SH_SEND_FILE", "MONTHLY_MGMT", ["M05_020"]),
], "CDWH_MONTH_RPT")
jn("JN_M06_PURGE", "保存期間切れ削除", "MONTHLY:BIZ5", "22:00", [], [
    ("M06_010", "パーティション削除", "PRC_PURGE_HISTORY", "", []),
    ("M06_020", "統計情報", "SH_GATHER_STATS", "", ["M06_010"]),
], "CDWH_MONTH_PURGE", cal_after=["JN_M05_RPT_MGMT"])

# ---------------------------------------------------------------- ファイル転送（HULFT8 for UNIX/Linux）
# 受信は相手が配信し、こちらの集信管理情報（RCVFILE）で受ける。送信はジョブ（send_file.sh）が utlsend で配信する。
# (id=ファイルID, 向き, 相手, 相手ホスト, 定義上のファイル名, 実際のファイル名, 入る表/出すプログラム, 個人情報,
#  暗号化, 登録モード（集信）, 転送グループID, 周期, 受信フォルダ)
XF = []


def xf(id_, dir_, peer, host, fname, actual, target, pii, enc, mode, grp, cycle, rdir):
    XF.append(dict(id=id_, dir=dir_, peer=peer, host=host, fname=fname, actual=actual, target=target,
                   pii=pii, enc=enc, mode=mode, grp=grp, cycle=cycle, rdir=rdir))


for i, (f, tbl, pii) in enumerate([
        ("cif_customer", "STG_CIF_CUSTOMER", "あり"),
        ("cif_address", "STG_CIF_ADDRESS", "あり"),
        ("cif_group", "STG_CIF_GROUP", "なし")], start=1):
    xf("CDWHR%02d" % i, "受信", "顧客管理", "cif-bat01", f + ".dat", f + ".dat", tbl, pii, "あり", "REP",
       "GCIFBAT01", "日次", "cif")
for i, (f, tbl, pii, md) in enumerate([
        ("ln_contract", "STG_LN_CONTRACT", "なし", "REP"),
        ("ln_balance", "STG_LN_BALANCE", "なし", "REP"),
        ("ln_repay_sched", "STG_LN_REPAY_SCHED", "なし", "REP"),
        ("ln_repay_result", "STG_LN_REPAY_RESULT", "あり", "MOD"),
        ("ln_collateral", "STG_LN_COLLATERAL", "あり", "REP"),
        ("ln_guarantee", "STG_LN_GUARANTEE", "あり", "REP")], start=4):
    xf("CDWHR%02d" % i, "受信", "融資システム", "loan-bat01", f + ".dat", f + ".dat", tbl, pii, "あり", md,
       "GLOANBAT01", "日次", "loan")
for i, (f, tbl) in enumerate([("acc_balance", "STG_ACC_BALANCE"), ("acc_txn", "STG_ACC_TXN")], start=10):
    xf("CDWHR%02d" % i, "受信", "勘定系", "core-gw01", f + ".dat", f + ".dat", tbl, "あり", "あり", "REP",
       "GCOREGW01", "日次", "acc")
xf("CDWHR12", "受信", "審査システム", "sin-app01", "sin_rating.csv", "sin_rating.csv", "STG_SIN_RATING_EXT", "なし", "あり",
   "REP", "GSINAPP01", "月次", "sin")
xf("CDWHS01", "送信", "営業店システム", "brn-app01", "delinq_daily_list.csv", "delinq_daily_list_YYYYMMDD.csv",
   "PKG_FILE_EXPORT", "あり", "あり", "", "GBRNAPP01", "日次", "")
xf("CDWHS02", "送信", "営業店システム", "brn-app02", "collection_notice.csv", "collection_notice_YYYYMMDD.csv",
   "PKG_FILE_EXPORT", "あり", "なし", "", "GBRNAPP02", "日次", "")
for i, f in enumerate(["risk_loan", "self_assess", "large_exposure", "industry_loan"], start=3):
    xf("CDWHS%02d" % i, "送信", "当局報告システム", "reg-app01", f + ".csv", f + "_YYYYMM.csv", "PKG_FILE_EXPORT",
       "なし", "あり", "", "GREGAPP01", "月次", "")
xf("CDWHS07", "送信", "リスク管理システム", "risk-app01", "provision.csv", "provision_YYYYMM.csv", "PKG_FILE_EXPORT",
   "なし", "あり", "", "GRISKAPP01", "月次", "")
xf("CDWHS08", "送信", "経営管理システム", "mgmt-app01", "mgmt_monthly.csv", "mgmt_monthly_YYYYMM.csv", "PKG_FILE_EXPORT",
   "なし", "あり", "", "GMGMTAPP01", "月次", "")

# ---------------------------------------------------------------- 問題（正解）
# (id, 種類, 重さ, ファイル, 場所, 何が起きるか, 正しくは)
DEF = [
    ("B01", "不具合: 結合条件の漏れ（件数の増加）", "高", "sample/plsql/prc_mrt_large_exposure.sql",
     "DWH_LOAN_MONTH_END と DWH_CREDIT_GROUP の結合（ON g.CUST_NO = m.CUST_NO だけ）",
     "与信グループの履歴の全行と結合するため、グループ替えをした顧客の貸出が旧グループにも新グループにも、また履歴の行数だけ重ねて計上される。与信額・自己資本比が過大になり、当局向けの大口信用供与等報告（RPT_LARGE_EXPOSURE_M）に載る先が増える",
     "結合条件に有効期間（LAST_DAY(m.BASE_MONTH) BETWEEN g.EFF_FROM AND g.EFF_TO）を加え、基準月時点の所属だけに結合する"),
    ("B02", "不具合: 再実行で二重計上", "高", "sample/plsql/prc_dwh_repay_result.sql",
     "INSERT … SELECT の前（当日分の削除が無い）。DDL の DWH_REPAY_RESULT に主キー・一意索引が無いことも重なる",
     "ジョブを再実行すると同じ入金が二重に入る。PRC_DWH_REPAY_SCHEDULE が入金済額を二重に数え、未収額が過小になって延滞が見えなくなる（督促漏れ・三月以上延滞の過少計上）",
     "INSERT の前に PROC_DATE = 処理日の行を削除する（または取引通番で MERGE する）。DWH_REPAY_RESULT に (LOAN_NO, TXN_SEQ, PAY_DATE) の一意制約を付け、重複を DB で止める"),
    ("B03", "不具合: 月末・うるう年の境界（日数で月数を近似）", "高", "sample/plsql/pkg_delinq_calc.sql",
     "DELINQ_MONTHS = TRUNC(DELINQ_DAYS / 30)、DELINQ_3M_FLG = DELINQ_DAYS >= 90",
     "月の日数の違い・月末・うるう年で延滞区分と三月以上延滞の判定が 1〜3 日ずれる（例: 約定日 2027-11-30 は 2028-02-28 に誤って三月以上延滞になる。約定日 2026-07-31 は 10-29 に早く該当する）。リスク管理債権の三月以上延滞債権・債務者区分の補正がずれる",
     "行内の決まりどおり応当日で数える。DELINQ_MONTHS = FLOOR(MONTHS_BETWEEN(処理日, OLDEST_DUE_DATE))、DELINQ_3M_FLG は DELINQ_MONTHS >= 3（ADD_MONTHS(OLDEST_DUE_DATE,3) <= 処理日 と同じ）"),
    ("B04", "不具合: NULL の扱い", "高", "sample/plsql/prc_dwh_repay_schedule.sql",
     "UNPAID_AMT = (SCHED_PRINCIPAL + SCHED_INTEREST) − (PAID_PRINCIPAL + PAID_INTEREST) の計算（返済実績を外部結合した結果が NULL）",
     "1 円も入金の無い回は入金済額が NULL のため未収額も NULL になり、PKG_DELINQ_CALC の UNPAID_AMT > 0 から外れる。まったく払っていない貸出ほど延滞として出てこない",
     "PAID_PRINCIPAL・PAID_INTEREST を NVL(…,0) で 0 にしてから引く（列にも 0 を入れる）"),
    ("B05", "不具合: 列の精度不足（端数の切り捨て）", "高", "sample/ddl/01_mst.sql",
     "MST_PROVISION_RATE.PROVISION_RATE NUMBER(5,2)",
     "引当率を小数で持つ決まり（0.85% は 0.0085）なのに小数点以下 2 桁しか持てないため、0.0085 は 0.01 に、0.0021 は 0.00 に丸められて入る。正常先・要注意先の引当額が大きく狂い、引当金算定基礎・自己査定集計の引当額が誤る",
     "NUMBER(7,5) など小数点以下 4 桁以上を持てる精度にする（MRT_PROVISION_BASE_M・RPT_PROVISION_M の PROVISION_RATE と同じ NUMBER(7,5)）"),
    ("B06", "不具合: 端数処理の順序と方法", "低", "sample/plsql/pkg_mrt_provision_base.sql",
     "引当額の計算（貸出ごとに ROUND してから債務者ごとに合計）",
     "行内の決まり（債務者ごとに合計してから円未満切り上げ）と違うため、1 先あたり数円ずれ、合計で数万円の差になる",
     "債務者ごとに未保全額（または債権額）を合計してから引当率を掛け、CEIL で円未満を切り上げる"),
    ("B07", "不具合: WHEN OTHERS で例外を握りつぶす", "中", "sample/plsql/pkg_dwh_loan_contract.sql",
     "店ごとの MERGE を囲む内側のブロックの EXCEPTION WHEN OTHERS THEN NULL",
     "ある店で 1 行でも変換エラーなどが出ると、その店の契約がまるごと反映されないまま正常終了する。ログにも実行管理にも残らず、延滞・残高・当局報告に気づかれないまま欠けが出る",
     "例外は PKG_CTL_COMMON.FAIL_RUN で記録して上げる（ジョブを異常終了させる）。行単位で除外するなら DML エラーログ（LOG ERRORS）で除外行を残し、件数を照合する"),
    ("B08", "不具合: 暗黙の型変換（列の型の不一致）", "中", "sample/ddl/04_dwh.sql",
     "DWH_LOAN_CONTRACT.CUST_NO NUMBER(10)（ほかの表の顧客番号はすべて VARCHAR2(10)）",
     "取込時に VARCHAR2 → NUMBER の暗黙変換で先頭ゼロが落ち、数字以外を含む番号は ORA-01722 になる。PKG_DELINQ_CALC が文字列に戻すと '123456' のように桁が欠け、延滞先日報・督促リストで DWH_CUSTOMER と結合できず氏名・連絡先が空になる。顧客番号での結合は索引が使われない",
     "DWH_LOAN_CONTRACT.CUST_NO を VARCHAR2(10) にそろえる"),
    ("B09", "不具合: 再送時の追記で重複", "中", "sample/transfer/hulft_rcv.prm",
     "集信管理情報 RCVFILE=CDWHR07（ln_repay_result.dat）の TRANSMODE=MOD（登録モード: 追加）",
     "融資システムが同じ日のファイルを再配信すると、HULFT が既存の集信ファイルの最後に受信データを追加し、同じ入金が 2 回入ったファイルになる。取込はデータ行（区分 D）だけを読むので途中のトレーラ行は読み飛ばされ、末尾のトレーラ件数と取込件数が合わずに夜間バッチが止まる。照合を外して流し直すと返済実績が二重に入る",
     "ほかの集信と同じく TRANSMODE=REP（置き換え）にする（または NEW〔新規作成。同名のファイルがあればエラー〕にして人が判断する）"),
    ("B10", "不具合: ジョブの先行関係の漏れ", "高", "sample/jobs/03_cdwh_month_rpt.ajs",
     "ルートジョブネット /CDWH/CDWH_MONTH_RPT の関連線（ar）。ネストジョブネット JN_M04_RPT_REG に先行の関連線が無く、自分のスケジュール（st=1,21:00）だけで起動する（ar=(f=JN_M02_RATING,t=JN_M04_RPT_REG) が無い）",
     "自己査定ファイルの到着が遅れて JN_M02_RATING が 21:00 までに終わらないと、当月の債務者区分・引当基礎ができる前に当局向け報告が作られる。リスク管理債権は前月の区分で、自己査定集計・引当金算定基礎は前月以前の値や空で送信される",
     "CDWH_MONTH_RPT に ar=(f=JN_M02_RATING,t=JN_M04_RPT_REG); を加え、JN_M02_RATING の終了を待ってから JN_M04_RPT_REG を始める（21:00 の開始時刻と両方を待つ）"),
    ("S01", "情報セキュリティ: シェルにパスワードを直書き", "高", "sample/shell/run_plsql.sh",
     "接続文字列 CONNECT_STR=\"CDWH_BATCH/…@CDWHP\" と sqlplus への引数渡し",
     "バッチ利用者のパスワードがシェルを読める全員に知られ、ps の表示やシェルの履歴からも見える。全ジョブがこのシェルを通るので、漏れると CDWH の全表に書き込める",
     "ほかのシェルと同じく外部パスワードストア（ウォレット）を使い sqlplus -s /@CDWHP で接続する。パスワードは変更する"),
    ("S02", "情報セキュリティ: 個人情報をマスクせず共有フォルダへ書き出し", "高", "sample/plsql/pkg_file_export.sql",
     "DAILY の書き出しで DIR_CDWH_SHARE（営業推進部と共有のファイルサーバー）へ延滞先一覧を書く処理",
     "延滞先の氏名・電話番号・住所・延滞額が、行員の端末から誰でも開けるフォルダに平文で毎日たまる。持ち出し・誤送信の経路になる",
     "共有フォルダには書かない。営業店へは暗号キーを付けた HULFT の配信（CDWHS01）だけにし、必要なら権限を絞った帳票画面で見せる。どうしても置くなら氏名・連絡先をマスクし、フォルダの権限を担当者に限る"),
    ("S03", "情報セキュリティ: 文字列の連結で作る動的 SQL", "高", "sample/plsql/pkg_partition_util.sql",
     "TRUNCATE_FOR・TRUNCATE_OLD・EXCHANGE_FOR の EXECUTE IMMEDIATE（表名を検査せずに連結）",
     "表名は CTL_PARAM（ROLE_CDWH_OPS が更新できる）から渡り、パッケージは定義者権限で ROLE_CDWH_OPS にも EXECUTE を付与しているため、運用担当がパラメータに細工した文字列を入れると CDWH の権限で任意の DDL が実行できる（SQL インジェクション）",
     "表名は DBMS_ASSERT.SQL_OBJECT_NAME（または許可した表名の一覧との照合）で検査し、日付はバインド変数や TO_DATE で扱う。CTL_PARAM の PURGE 群の更新権限と、パッケージの運用ロールへの付与を見直す"),
    ("S04", "情報セキュリティ: PUBLIC への権限付与", "高", "sample/ddl/08_grant.sql",
     "GRANT SELECT ON CDWH.DWH_CUSTOMER_CONTACT TO PUBLIC",
     "データベースに接続できる全利用者が、全顧客の住所・電話番号・メールアドレス・勤務先を読める（マスク済みビューを用意した意味がなくなる）",
     "PUBLIC への付与をやめ、業務上必要なロールにだけマスク済みビュー経由で付与する（REVOKE SELECT ON CDWH.DWH_CUSTOMER_CONTACT FROM PUBLIC）"),
    ("S05", "情報セキュリティ: ログに口座番号を出す", "中", "sample/plsql/prc_dwh_deposit_txn.sql",
     "除外行の記録（CTL_ERROR_LOG.KEY_INFO とログファイルへの出力）",
     "口座番号の全桁と相手先名・金額が、運用委託先も見る CTL_ERROR_LOG と、運用監視サーバーに集められるログファイルに平文で残る。ログの保存期間（90 日）・参照者の範囲が業務データより広い",
     "対象キーは取込レコード番号（LOAD_SEQ）など個人を特定しない値にする。口座番号が必要なら下 4 桁以外を伏せる"),
    ("S06", "情報セキュリティ: 暗号化なしの転送", "高", "sample/transfer/hulft_snd.prm",
     "配信管理情報 SNDFILE=CDWHS02（collection_notice.csv、営業店システム brn-app02 あて）に PASSWORD（暗号キー）が無い",
     "HULFT は配信管理情報の暗号キーを省略するとファイルを暗号化しないため、督促リスト（氏名・電話番号・住所・引落口座番号・残高）が平文のまま行内ネットワークを流れる。盗聴で個人情報が漏れる",
     "ほかの配信と同じく PASSWORD（暗号キー）を設定し、営業店システム側（brn-app02）の集信管理情報にも同じ暗号キーを設定する"),
    ("S07", "情報セキュリティ: 強すぎる権限", "高", "sample/ddl/08_grant.sql",
     "GRANT SELECT ANY TABLE TO ROLE_CDWH_ANALYST",
     "分析ロールが CDWH の全表（顧客の氏名・住所、入出金明細）に加え、ほかのスキーマの表まで読める。マスク済みの MRT_CUSTOMER_MSK を用意した意味がなくなる",
     "システム権限をやめ、分析に必要な MRT_ の表（マスク済み）にだけ SELECT を付与する"),
    ("S08", "情報セキュリティ: マスクが不十分なビュー", "中", "sample/ddl/07_view.sql",
     "V_CUSTOMER_MASKED（氏名だけ伏せ、生年月日・郵便番号・電話番号・携帯電話番号をそのまま出す）",
     "照会ロール（営業店・本部の多数の行員）が、生年月日と電話番号から個人を特定できる。マスク済みという名前で安全だと誤解される",
     "生年月日は年齢帯に、郵便番号は上 3 桁に、電話番号は下 4 桁以外を伏せるか出さない。氏名のカナ 1 文字も出さない"),
]

# ---------------------------------------------------------------- 列リネージ
# (target_table, target_column, プログラムの順, 元の表.列, 計算の要約)
CL = [
    ("RPT_RISK_LOAN_M", "BANKRUPT_ETC_AMT",
     "SH_LOAD_LOAN>PRC_DWH_LOAN_BALANCE>PRC_LOAN_MONTH_END>SH_LOAD_SIN>PRC_STG_SIN_RATING_LOAD>PKG_OBLIGOR_RATING>PKG_RPT_RISK_LOAN",
     "STG_LN_BALANCE.PRINCIPAL_BAL;STG_LN_BALANCE.ACCRUED_INT;STG_SIN_RATING_EXT.OBLIGOR_CLASS;MST_OBLIGOR_CLASS.DISCLOSURE_CLASS",
     "開示債権区分 1（実質破綻先・破綻先）の先の貸出の 元金残高＋未収利息 の合計"),
    ("RPT_RISK_LOAN_M", "DOUBTFUL_AMT",
     "SH_LOAD_LOAN>PRC_DWH_LOAN_BALANCE>PRC_LOAN_MONTH_END>SH_LOAD_SIN>PRC_STG_SIN_RATING_LOAD>PKG_OBLIGOR_RATING>PKG_RPT_RISK_LOAN",
     "STG_LN_BALANCE.PRINCIPAL_BAL;STG_LN_BALANCE.ACCRUED_INT;STG_SIN_RATING_EXT.OBLIGOR_CLASS;MST_OBLIGOR_CLASS.DISCLOSURE_CLASS",
     "開示債権区分 2（破綻懸念先）の先の貸出の 元金残高＋未収利息 の合計"),
    ("RPT_RISK_LOAN_M", "DELINQ_3M_AMT",
     "SH_LOAD_LOAN>PRC_DWH_REPAY_RESULT>PRC_DWH_REPAY_SCHEDULE>PKG_DELINQ_CALC>PRC_LOAN_MONTH_END>PKG_OBLIGOR_RATING>PKG_RPT_RISK_LOAN",
     "STG_LN_REPAY_SCHED.DUE_YMD;STG_LN_REPAY_SCHED.SCHED_PRINCIPAL;STG_LN_REPAY_SCHED.SCHED_INTEREST;STG_LN_REPAY_RESULT.PAY_PRINCIPAL;STG_LN_REPAY_RESULT.PAY_INTEREST;STG_LN_BALANCE.PRINCIPAL_BAL;STG_LN_BALANCE.ACCRUED_INT",
     "開示債権区分 3・4 の先のうち三月以上延滞フラグ（最古の未収約定日から 3 か月以上）の貸出の 元金残高＋未収利息 の合計"),
    ("RPT_RISK_LOAN_M", "RESTRUCT_AMT",
     "SH_LOAD_LOAN>PKG_DWH_LOAN_CONTRACT>PRC_LOAN_MONTH_END>PKG_OBLIGOR_RATING>PKG_RPT_RISK_LOAN",
     "STG_LN_CONTRACT.RESTRUCT_FLG;STG_LN_BALANCE.PRINCIPAL_BAL;STG_LN_BALANCE.ACCRUED_INT",
     "開示債権区分 3・4 の先のうち三月以上延滞でなく条件変更フラグ 1 の貸出の 元金残高＋未収利息 の合計"),
    ("RPT_RISK_LOAN_M", "TOTAL_AMT",
     "SH_LOAD_LOAN>PRC_DWH_LOAN_BALANCE>PRC_LOAN_MONTH_END>PKG_RPT_RISK_LOAN",
     "STG_LN_BALANCE.PRINCIPAL_BAL;STG_LN_BALANCE.ACCRUED_INT",
     "月末の全貸出の 元金残高＋未収利息 の合計（5 区分の和）"),
    ("RPT_SELF_ASSESS_M", "SECURED_AMT",
     "SH_LOAD_LOAN>PRC_DWH_COLLATERAL>PRC_DWH_GUARANTEE>PRC_COLLATERAL_ALLOC>PKG_MRT_PROVISION_BASE>PRC_RPT_SELF_ASSESS",
     "STG_LN_COLLATERAL.APPRAISAL_AMT;STG_LN_COLLATERAL.SENIOR_CLAIM_AMT;MST_COLLATERAL_TYPE.HAIRCUT_RATE;STG_LN_GUARANTEE.GUARANTEE_AMT",
     "担保の 評価額×掛目−先順位債権額 と保証会社保証を債権額まで充当した額を、債務者区分ごとに合計"),
    ("RPT_SELF_ASSESS_M", "UNSECURED_AMT",
     "PRC_LOAN_MONTH_END>PRC_COLLATERAL_ALLOC>PKG_MRT_PROVISION_BASE>PRC_RPT_SELF_ASSESS",
     "STG_LN_BALANCE.PRINCIPAL_BAL;STG_LN_BALANCE.ACCRUED_INT;STG_LN_COLLATERAL.APPRAISAL_AMT;STG_LN_GUARANTEE.GUARANTEE_AMT",
     "債権額−保全額 を債務者区分ごとに合計"),
    ("RPT_SELF_ASSESS_M", "PROVISION_AMT",
     "PKG_OBLIGOR_RATING>PKG_MRT_PROVISION_BASE>PRC_RPT_SELF_ASSESS",
     "MST_PROVISION_RATE.PROVISION_RATE;STG_SIN_RATING_EXT.OBLIGOR_CLASS;STG_LN_BALANCE.PRINCIPAL_BAL;STG_LN_COLLATERAL.APPRAISAL_AMT",
     "債務者ごとの 未保全額（区分により債権額）×引当率（円未満切り上げ）を債務者区分ごとに合計"),
    ("RPT_PROVISION_M", "PROVISION_RATE",
     "PRC_RPT_PROVISION", "MST_PROVISION_RATE.PROVISION_RATE",
     "対象月の末日に有効な引当率をそのまま出す"),
    ("RPT_PROVISION_M", "PROVISION_AMT",
     "PRC_LOAN_MONTH_END>PRC_COLLATERAL_ALLOC>PKG_OBLIGOR_RATING>PKG_MRT_PROVISION_BASE>PRC_RPT_PROVISION",
     "MST_PROVISION_RATE.PROVISION_RATE;STG_SIN_RATING_EXT.OBLIGOR_CLASS;STG_LN_BALANCE.PRINCIPAL_BAL;STG_LN_BALANCE.ACCRUED_INT;STG_LN_COLLATERAL.APPRAISAL_AMT",
     "MRT_PROVISION_BASE_M.PROVISION_AMT を債務者区分ごとに合計"),
    ("RPT_LARGE_EXPOSURE_M", "EXPOSURE_AMT",
     "PRC_LOAN_MONTH_END>PRC_DWH_CREDIT_GROUP>PRC_COLLATERAL_ALLOC>PRC_MRT_LARGE_EXPOSURE>PRC_RPT_LARGE_EXPOSURE",
     "STG_LN_BALANCE.PRINCIPAL_BAL;STG_LN_BALANCE.ACCRUED_INT;STG_CIF_GROUP.GROUP_CD;STG_CIF_GROUP.CUST_NO;STG_LN_GUARANTEE.GUARANTEE_AMT",
     "グループ構成先の貸出の 元金残高＋未収利息 の合計 − 保証会社保証の充当額"),
    ("RPT_LARGE_EXPOSURE_M", "CAPITAL_RATIO",
     "PRC_MRT_LARGE_EXPOSURE>PRC_RPT_LARGE_EXPOSURE",
     "CTL_PARAM.PARAM_VALUE;STG_LN_BALANCE.PRINCIPAL_BAL;STG_LN_GUARANTEE.GUARANTEE_AMT",
     "与信額 ÷ 自己資本額（CTL_PARAM REPORT/CAPITAL_AMT）× 100、小数点以下 4 桁"),
    ("RPT_LARGE_EXPOSURE_M", "GROUP_NAME",
     "SH_LOAD_CIF>PRC_DWH_CREDIT_GROUP>PRC_RPT_LARGE_EXPOSURE",
     "STG_CIF_GROUP.GROUP_NAME", "対象月の末日に有効なグループ名の MAX"),
    ("RPT_INDUSTRY_LOAN_M", "LOAN_BAL",
     "PRC_LOAN_MONTH_END>PRC_MRT_INDUSTRY_EXPOSURE>PRC_RPT_INDUSTRY_LOAN",
     "STG_LN_BALANCE.PRINCIPAL_BAL;STG_CIF_CUSTOMER.INDUSTRY_CD;MST_INDUSTRY.REPORT_INDUSTRY_CD",
     "報告用業種区分ごとの元金残高の合計を百万円未満切り捨て"),
    ("RPT_INDUSTRY_LOAN_M", "INDUSTRY_NAME",
     "PRC_RPT_INDUSTRY_LOAN", "MST_INDUSTRY.REPORT_INDUSTRY_NAME",
     "報告用業種名（999 は固定文字列）"),
    ("RPT_DELINQ_DAILY_LIST", "DELINQ_DAYS",
     "SH_LOAD_LOAN>PRC_DWH_REPAY_RESULT>PRC_DWH_REPAY_SCHEDULE>PKG_DELINQ_CALC>PRC_RPT_DELINQ_DAILY_LIST",
     "STG_LN_REPAY_SCHED.DUE_YMD;STG_LN_REPAY_SCHED.SCHED_PRINCIPAL;STG_LN_REPAY_RESULT.PAY_PRINCIPAL;CTL_PROC_DATE.PROC_DATE",
     "処理日 − 未収の回のうち最も古い約定日"),
    ("RPT_DELINQ_DAILY_LIST", "UNPAID_PRINCIPAL",
     "SH_LOAD_LOAN>PRC_DWH_REPAY_RESULT>PRC_DWH_REPAY_SCHEDULE>PKG_DELINQ_CALC>PRC_RPT_DELINQ_DAILY_LIST",
     "STG_LN_REPAY_SCHED.SCHED_PRINCIPAL;STG_LN_REPAY_RESULT.PAY_PRINCIPAL",
     "約定日が処理日より前で未収の回の（約定元金 − 入金済元金）の合計"),
    ("RPT_DELINQ_DAILY_LIST", "CUST_NAME_KANJI",
     "SH_LOAD_CIF>PKG_DWH_CUSTOMER>PRC_RPT_DELINQ_DAILY_LIST",
     "STG_CIF_CUSTOMER.CUST_NAME_KANJI", "現在の顧客履歴の氏名（延滞状況の顧客番号で結合）"),
    ("RPT_DELINQ_DAILY_LIST", "TEL_NO",
     "SH_LOAD_CIF>PRC_DWH_CUSTOMER_CONTACT>PRC_RPT_DELINQ_DAILY_LIST",
     "STG_CIF_ADDRESS.TEL_NO", "主たる住所（住所連番 1）の電話番号"),
    ("RPT_COLLECTION_NOTICE", "PAY_ACC_NO",
     "SH_LOAD_LOAN>PRC_DWH_REPAY_RESULT>PRC_MRT_COLLECTION_LIST>PRC_RPT_COLLECTION_NOTICE",
     "STG_LN_REPAY_RESULT.PAY_ACC_NO", "その貸出の最新の返済実績の引落口座番号"),
    ("RPT_COLLECTION_NOTICE", "DEPOSIT_BAL",
     "SH_LOAD_ACC>PRC_DWH_DEPOSIT_BALANCE>PRC_MRT_COLLECTION_LIST>PRC_RPT_COLLECTION_NOTICE",
     "STG_ACC_BALANCE.BALANCE;STG_LN_REPAY_RESULT.PAY_ACC_NO", "引落口座の当日残高"),
    ("RPT_COLLECTION_NOTICE", "COLLECTION_STAGE",
     "PKG_DELINQ_CALC>PRC_MRT_COLLECTION_LIST>PRC_RPT_COLLECTION_NOTICE",
     "STG_LN_REPAY_SCHED.DUE_YMD;CTL_PARAM.PARAM_VALUE", "延滞日数を CTL_PARAM の境界値で 4 段階に分ける"),
    ("RPT_MGMT_MONTHLY", "CURR_VALUE",
     "PRC_LOAN_MONTH_END>PRC_MRT_LOAN_PORTFOLIO_M>PRC_MRT_DELINQ_SUMMARY_M>PRC_MRT_BRANCH_KPI>PKG_RPT_RISK_LOAN>PRC_RPT_MGMT_MONTHLY",
     "STG_LN_BALANCE.PRINCIPAL_BAL;STG_LN_CONTRACT.CONTRACT_AMT;STG_ACC_BALANCE.BALANCE;MST_REPORT_ITEM.ITEM_CD",
     "項目ごと（貸出残高合計・新規実行額・延滞率・預金残高合計・開示債権比率）の当月値"),
]
