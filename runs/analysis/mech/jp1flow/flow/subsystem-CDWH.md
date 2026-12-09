# サブシステム CDWH の実行順

> 定義の文面だけから作った。カレンダー（休業日）、実行登録の状態、実際の起動時刻は見ていない。ジョブの開始予定時刻は、ジョブネットの開始時刻（ジョブは先行が終わった後に動く）。

- ジョブネット（ルートのユニット）: 4 個、ユニット: 101 個（うち、ほかのサブシステムのユニット: 0 個。順序でつながるものだけを灰色で描いた）

- 図の見方: 枠がジョブネット（見出しは 開始予定時刻 ｜ ジョブグループID ｜ ジョブネットID ｜ 処理名）。箱の中は上から ジョブID、処理名、実行プログラムID、パラメータ（長いものは 40 文字で切った。全文は一覧）。実線は実行順序、点線は条件つき（異常終了のとき、など）。

## 図

```mermaid
flowchart TD
  subgraph u1["18:00 ｜ CDWH_MONTH_RPT ｜ 月次 当局向け報告・経営月報"]
    direction TB
    subgraph u2["JN_M02_RATING 債務者区分・引当基礎"]
      direction TB
      u3["M02_010<br>受信待ち<br>recv_wait<br>SIN"]
      u4["M02_020<br>自己査定取込<br>load_sin"]
      u5["M02_030<br>件数照合<br>run_plsql<br>PKG_FILE_RECV_CHECK SIN"]
      u6["M02_040<br>債務者区分<br>run_plsql<br>PKG_OBLIGOR_RATING"]
      u7["M02_050<br>引当基礎<br>run_plsql<br>PKG_MRT_PROVISION_BASE"]
      u8["M02_060<br>区分遷移<br>run_plsql<br>PRC_MRT_OBLIGOR_MIGRATION"]
      u3 --> u4
      u4 --> u5
      u5 --> u6
      u6 --> u7
      u6 --> u8
    end
    subgraph u9["JN_M04_RPT_REG 当局向け報告作成・送信"]
      direction TB
      u10["M04_010<br>リスク管理債権<br>run_plsql<br>PKG_RPT_RISK_LOAN"]
      u11["M04_020<br>自己査定集計<br>run_plsql<br>PRC_RPT_SELF_ASSESS"]
      u12["M04_030<br>大口信用供与等<br>run_plsql<br>PRC_RPT_LARGE_EXPOSURE"]
      u13["M04_040<br>業種別貸出金<br>run_plsql<br>PRC_RPT_INDUSTRY_LOAN"]
      u14["M04_050<br>引当金算定基礎<br>run_plsql<br>PRC_RPT_PROVISION"]
      u15["M04_060<br>書き出し<br>run_plsql<br>PKG_FILE_EXPORT MONTHLY_REG"]
      u16["M04_070<br>件数確認<br>send_verify<br>MONTHLY_REG"]
      u17["M04_080<br>送信<br>send_file<br>MONTHLY_REG"]
      u10 --> u15
      u11 --> u15
      u12 --> u15
      u13 --> u15
      u14 --> u15
      u15 --> u16
      u16 --> u17
    end
    subgraph u18["JN_M05_RPT_MGMT 経営月報作成・送信"]
      direction TB
      u19["M05_010<br>経営会議月報<br>run_plsql<br>PRC_RPT_MGMT_MONTHLY"]
      u20["M05_020<br>書き出し<br>run_plsql<br>PKG_FILE_EXPORT MONTHLY_MGMT"]
      u21["M05_030<br>送信<br>send_file<br>MONTHLY_MGMT"]
      u19 --> u20
      u20 --> u21
    end
    u22["R_JN_M02_RATING<br>異常通知<br>notify<br>JN_M02_RATING"]
    u23["R_JN_M04_RPT_REG<br>異常通知<br>notify<br>JN_M04_RPT_REG"]
    u24["R_JN_M05_RPT_MGMT<br>異常通知<br>notify<br>JN_M05_RPT_MGMT"]
    u9 --> u18
    u2 -. "異常終了のとき" .-> u22
    u9 -. "異常終了のとき" .-> u23
    u18 -. "異常終了のとき" .-> u24
  end
  subgraph u25["19:30 ｜ CDWH_DAILY ｜ 日次バッチ 融資・延滞管理"]
    direction TB
    subgraph u26["JN_D01_START 日次開始"]
      direction TB
      u27["D01_010<br>処理日更新<br>day_start"]
    end
    subgraph u28["JN_D02_RECV_CIF 顧客ファイル受信・取込"]
      direction TB
      u29["D02_010<br>受信待ち<br>recv_wait<br>CIF"]
      u30["D02_020<br>取込<br>load_cif"]
      u31["D02_030<br>件数照合<br>run_plsql<br>PKG_FILE_RECV_CHECK CIF"]
      u29 --> u30
      u30 --> u31
    end
    subgraph u32["JN_D03_RECV_LOAN 融資ファイル受信・取込"]
      direction TB
      u33["D03_010<br>受信待ち<br>recv_wait<br>LOAN"]
      u34["D03_020<br>取込<br>load_loan"]
      u35["D03_030<br>件数照合<br>run_plsql<br>PKG_FILE_RECV_CHECK LOAN"]
      u33 --> u34
      u34 --> u35
    end
    subgraph u36["JN_D04_RECV_ACC 勘定系ファイル受信・取込"]
      direction TB
      u37["D04_010<br>受信待ち<br>recv_wait<br>ACC"]
      u38["D04_020<br>取込<br>load_acc"]
      u39["D04_030<br>件数照合<br>run_plsql<br>PKG_FILE_RECV_CHECK ACC"]
      u37 --> u38
      u38 --> u39
    end
    subgraph u40["JN_D05_DWH_CUST 顧客統合"]
      direction TB
      u41["D05_010<br>顧客履歴<br>run_plsql<br>PKG_DWH_CUSTOMER"]
      u42["D05_020<br>顧客連絡先<br>run_plsql<br>PRC_DWH_CUSTOMER_CONTACT"]
      u43["D05_030<br>与信グループ<br>run_plsql<br>PRC_DWH_CREDIT_GROUP"]
      u41 --> u42
      u41 --> u43
    end
    subgraph u44["JN_D06_DWH_LOAN 融資統合"]
      direction TB
      u45["D06_010<br>貸出契約<br>run_plsql<br>PKG_DWH_LOAN_CONTRACT"]
      u46["D06_020<br>貸出残高<br>run_plsql<br>PRC_DWH_LOAN_BALANCE"]
      u47["D06_030<br>返済実績<br>run_plsql<br>PRC_DWH_REPAY_RESULT"]
      u48["D06_040<br>返済予定・未収<br>run_plsql<br>PRC_DWH_REPAY_SCHEDULE"]
      u49["D06_050<br>担保<br>run_plsql<br>PRC_DWH_COLLATERAL"]
      u50["D06_060<br>保証<br>run_plsql<br>PRC_DWH_GUARANTEE"]
      u45 --> u46
      u45 --> u47
      u47 --> u48
      u45 --> u49
      u45 --> u50
    end
    subgraph u51["JN_D07_DWH_ACC 預金統合"]
      direction TB
      u52["D07_010<br>預金残高<br>run_plsql<br>PRC_DWH_DEPOSIT_BALANCE"]
      u53["D07_020<br>入出金明細<br>run_plsql<br>PRC_DWH_DEPOSIT_TXN"]
      u52 ~~~ u53
    end
    subgraph u54["JN_D08_DELINQ 延滞計算"]
      direction TB
      u55["D08_010<br>延滞日数・区分<br>run_plsql<br>PKG_DELINQ_CALC"]
      u56["D08_020<br>延滞履歴<br>run_plsql<br>PRC_DELINQ_HISTORY"]
      u55 --> u56
    end
    subgraph u57["JN_D09_MRT_DAILY 日次集計"]
      direction TB
      u58["D09_010<br>延滞集計<br>run_plsql<br>PRC_MRT_DELINQ_SUMMARY_D"]
      u59["D09_020<br>顧客別与信<br>run_plsql<br>PRC_MRT_CUSTOMER_EXPOSURE"]
      u60["D09_030<br>督促対象<br>run_plsql<br>PRC_MRT_COLLECTION_LIST"]
      u61["D09_040<br>分析用顧客<br>run_plsql<br>PRC_MRT_ANALYTICS_MASK"]
      u59 --> u61
      u58 ~~~ u60
    end
    subgraph u62["JN_D10_RPT_DAILY 日次帳票・送信"]
      direction TB
      u63["D10_010<br>延滞先日報<br>run_plsql<br>PRC_RPT_DELINQ_DAILY_LIST"]
      u64["D10_020<br>督促リスト<br>run_plsql<br>PRC_RPT_COLLECTION_NOTICE"]
      u65["D10_030<br>書き出し<br>run_plsql<br>PKG_FILE_EXPORT DAILY"]
      u66["D10_040<br>件数確認<br>send_verify<br>DAILY"]
      u67["D10_050<br>送信<br>send_file<br>DAILY"]
      u63 --> u65
      u64 --> u65
      u65 --> u66
      u66 --> u67
    end
    subgraph u68["JN_D11_END 日次終了"]
      direction TB
      u69["D11_010<br>月末判定<br>month_check"]
      u70["D11_020<br>統計情報<br>gather_stats"]
      u71["D11_030<br>受信ファイル退避<br>archive_recv"]
      u72["D11_040<br>ログ削除<br>purge_log"]
      u73["D11_050<br>日次終了確認<br>day_end"]
      u69 --> u70
      u69 --> u71
      u69 --> u72
      u70 --> u73
      u71 --> u73
      u72 --> u73
    end
    u74["R_JN_D01_START<br>異常通知<br>notify<br>JN_D01_START"]
    u75["R_JN_D02_RECV_CIF<br>異常通知<br>notify<br>JN_D02_RECV_CIF"]
    u76["R_JN_D03_RECV_LOAN<br>異常通知<br>notify<br>JN_D03_RECV_LOAN"]
    u77["R_JN_D04_RECV_ACC<br>異常通知<br>notify<br>JN_D04_RECV_ACC"]
    u78["R_JN_D05_DWH_CUST<br>異常通知<br>notify<br>JN_D05_DWH_CUST"]
    u79["R_JN_D06_DWH_LOAN<br>異常通知<br>notify<br>JN_D06_DWH_LOAN"]
    u80["R_JN_D07_DWH_ACC<br>異常通知<br>notify<br>JN_D07_DWH_ACC"]
    u81["R_JN_D08_DELINQ<br>異常通知<br>notify<br>JN_D08_DELINQ"]
    u82["R_JN_D09_MRT_DAILY<br>異常通知<br>notify<br>JN_D09_MRT_DAILY"]
    u83["R_JN_D10_RPT_DAILY<br>異常通知<br>notify<br>JN_D10_RPT_DAILY"]
    u84["R_JN_D11_END<br>異常通知<br>notify<br>JN_D11_END"]
    u26 --> u28
    u26 --> u32
    u26 --> u36
    u28 --> u40
    u32 --> u44
    u40 --> u44
    u36 --> u51
    u40 --> u51
    u44 --> u54
    u51 --> u54
    u54 --> u57
    u57 --> u62
    u62 --> u68
    u26 -. "異常終了のとき" .-> u74
    u28 -. "異常終了のとき" .-> u75
    u32 -. "異常終了のとき" .-> u76
    u36 -. "異常終了のとき" .-> u77
    u40 -. "異常終了のとき" .-> u78
    u44 -. "異常終了のとき" .-> u79
    u51 -. "異常終了のとき" .-> u80
    u54 -. "異常終了のとき" .-> u81
    u57 -. "異常終了のとき" .-> u82
    u62 -. "異常終了のとき" .-> u83
    u68 -. "異常終了のとき" .-> u84
  end
  u1 ~~~ u25
  subgraph u85["22:00 ｜ CDWH_MONTH_PURGE ｜ 月次 保存期間切れ削除"]
    direction TB
    subgraph u86["JN_M06_PURGE 保存期間切れ削除"]
      direction TB
      u87["M06_010<br>パーティション削除<br>run_plsql<br>PRC_PURGE_HISTORY"]
      u88["M06_020<br>統計情報<br>gather_stats"]
      u87 --> u88
    end
    u89["R_JN_M06_PURGE<br>異常通知<br>notify<br>JN_M06_PURGE"]
    u86 -. "異常終了のとき" .-> u89
  end
  u25 ~~~ u85
  subgraph u90["（スケジュールなし） ｜ CDWH_MONTH_END ｜ 月次 月末処理（月末判定から起動）"]
    direction TB
    subgraph u91["JN_M01_MONTH_START 月次開始（月末残高・保全）"]
      direction TB
      u92["M01_010<br>貸出月末残高<br>run_plsql<br>PRC_LOAN_MONTH_END"]
      u93["M01_020<br>保全配分<br>run_plsql<br>PRC_COLLATERAL_ALLOC"]
      u92 --> u93
    end
    subgraph u94["JN_M03_MRT_MONTHLY 月次集計"]
      direction TB
      u95["M03_010<br>延滞集計<br>run_plsql<br>PRC_MRT_DELINQ_SUMMARY_M"]
      u96["M03_020<br>ポートフォリオ<br>run_plsql<br>PRC_MRT_LOAN_PORTFOLIO_M"]
      u97["M03_030<br>業種別与信<br>run_plsql<br>PRC_MRT_INDUSTRY_EXPOSURE"]
      u98["M03_040<br>大口与信<br>run_plsql<br>PRC_MRT_LARGE_EXPOSURE"]
      u99["M03_050<br>店別KPI<br>run_plsql<br>PRC_MRT_BRANCH_KPI"]
      u95 ~~~ u96
      u96 ~~~ u97
      u97 ~~~ u98
      u98 ~~~ u99
    end
    u100["R_JN_M01_MONTH_START<br>異常通知<br>notify<br>JN_M01_MONTH_START"]
    u101["R_JN_M03_MRT_MONTHLY<br>異常通知<br>notify<br>JN_M03_MRT_MONTHLY"]
    u91 --> u94
    u91 -. "異常終了のとき" .-> u100
    u94 -. "異常終了のとき" .-> u101
  end
  u85 ~~~ u90
```

## 一覧（開始予定時刻の順、ジョブネットの中は実行順）

| 開始予定時刻 | ジョブグループID | ジョブネットID | ジョブID | 処理名 | 実行プログラムID | 起動ファイル | パラメータ | 種類 | 先行 | サブシステム | ユニット（完全名） | 定義ファイル | 行 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 18:00 |  | CDWH_MONTH_RPT | CDWH_MONTH_RPT | 月次 当局向け報告・経営月報 |  |  |  | n |  | CDWH | /CDWH_MONTH_RPT | 03_cdwh_month_rpt.ajs | 3 |
| 18:00 |  | CDWH_MONTH_RPT | JN_M02_RATING | 債務者区分・引当基礎 |  |  |  | n |  | CDWH | /CDWH_MONTH_RPT/JN_M02_RATING | 03_cdwh_month_rpt.ajs | 22 |
| 18:00 |  | CDWH_MONTH_RPT | M02_010 | 受信待ち | recv_wait | /cdwh/bin/recv_wait.sh | SIN | j |  | CDWH | /CDWH_MONTH_RPT/JN_M02_RATING/M02_010 | 03_cdwh_month_rpt.ajs | 37 |
| 18:00 |  | CDWH_MONTH_RPT | M02_020 | 自己査定取込 | load_sin | /cdwh/bin/load_sin.sh |  | j | M02_010 | CDWH | /CDWH_MONTH_RPT/JN_M02_RATING/M02_020 | 03_cdwh_month_rpt.ajs | 50 |
| 18:00 |  | CDWH_MONTH_RPT | M02_030 | 件数照合 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_FILE_RECV_CHECK SIN | j | M02_020 | CDWH | /CDWH_MONTH_RPT/JN_M02_RATING/M02_030 | 03_cdwh_month_rpt.ajs | 62 |
| 18:00 |  | CDWH_MONTH_RPT | M02_040 | 債務者区分 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_OBLIGOR_RATING | j | M02_030 | CDWH | /CDWH_MONTH_RPT/JN_M02_RATING/M02_040 | 03_cdwh_month_rpt.ajs | 75 |
| 18:00 |  | CDWH_MONTH_RPT | M02_050 | 引当基礎 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_MRT_PROVISION_BASE | j | M02_040 | CDWH | /CDWH_MONTH_RPT/JN_M02_RATING/M02_050 | 03_cdwh_month_rpt.ajs | 88 |
| 18:00 |  | CDWH_MONTH_RPT | M02_060 | 区分遷移 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_OBLIGOR_MIGRATION | j | M02_040 | CDWH | /CDWH_MONTH_RPT/JN_M02_RATING/M02_060 | 03_cdwh_month_rpt.ajs | 101 |
| 18:00 |  | CDWH_MONTH_RPT | JN_M04_RPT_REG | 当局向け報告作成・送信 |  |  |  | n |  | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG | 03_cdwh_month_rpt.ajs | 115 |
| 18:00 |  | CDWH_MONTH_RPT | M04_010 | リスク管理債権 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_RPT_RISK_LOAN | j |  | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_010 | 03_cdwh_month_rpt.ajs | 139 |
| 18:00 |  | CDWH_MONTH_RPT | M04_020 | 自己査定集計 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_RPT_SELF_ASSESS | j |  | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_020 | 03_cdwh_month_rpt.ajs | 152 |
| 18:00 |  | CDWH_MONTH_RPT | M04_030 | 大口信用供与等 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_RPT_LARGE_EXPOSURE | j |  | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_030 | 03_cdwh_month_rpt.ajs | 165 |
| 18:00 |  | CDWH_MONTH_RPT | M04_040 | 業種別貸出金 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_RPT_INDUSTRY_LOAN | j |  | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_040 | 03_cdwh_month_rpt.ajs | 178 |
| 18:00 |  | CDWH_MONTH_RPT | M04_050 | 引当金算定基礎 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_RPT_PROVISION | j |  | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_050 | 03_cdwh_month_rpt.ajs | 191 |
| 18:00 |  | CDWH_MONTH_RPT | M04_060 | 書き出し | run_plsql | /cdwh/bin/run_plsql.sh | PKG_FILE_EXPORT MONTHLY_REG | j | M04_010 M04_020 M04_030 M04_040 M04_050 | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_060 | 03_cdwh_month_rpt.ajs | 204 |
| 18:00 |  | CDWH_MONTH_RPT | M04_070 | 件数確認 | send_verify | /cdwh/bin/send_verify.sh | MONTHLY_REG | j | M04_060 | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_070 | 03_cdwh_month_rpt.ajs | 217 |
| 18:00 |  | CDWH_MONTH_RPT | M04_080 | 送信 | send_file | /cdwh/bin/send_file.sh | MONTHLY_REG | j | M04_070 | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_080 | 03_cdwh_month_rpt.ajs | 230 |
| 18:00 |  | CDWH_MONTH_RPT | JN_M05_RPT_MGMT | 経営月報作成・送信 |  |  |  | n | JN_M04_RPT_REG | CDWH | /CDWH_MONTH_RPT/JN_M05_RPT_MGMT | 03_cdwh_month_rpt.ajs | 244 |
| 18:00 |  | CDWH_MONTH_RPT | M05_010 | 経営会議月報 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_RPT_MGMT_MONTHLY | j |  | CDWH | /CDWH_MONTH_RPT/JN_M05_RPT_MGMT/M05_010 | 03_cdwh_month_rpt.ajs | 253 |
| 18:00 |  | CDWH_MONTH_RPT | M05_020 | 書き出し | run_plsql | /cdwh/bin/run_plsql.sh | PKG_FILE_EXPORT MONTHLY_MGMT | j | M05_010 | CDWH | /CDWH_MONTH_RPT/JN_M05_RPT_MGMT/M05_020 | 03_cdwh_month_rpt.ajs | 266 |
| 18:00 |  | CDWH_MONTH_RPT | M05_030 | 送信 | send_file | /cdwh/bin/send_file.sh | MONTHLY_MGMT | j | M05_020 | CDWH | /CDWH_MONTH_RPT/JN_M05_RPT_MGMT/M05_030 | 03_cdwh_month_rpt.ajs | 279 |
| 18:00 |  | CDWH_MONTH_RPT | R_JN_M02_RATING | 異常通知 | notify | /cdwh/bin/notify.sh | JN_M02_RATING | rj | JN_M02_RATING | CDWH | /CDWH_MONTH_RPT/R_JN_M02_RATING | 03_cdwh_month_rpt.ajs | 293 |
| 18:00 |  | CDWH_MONTH_RPT | R_JN_M04_RPT_REG | 異常通知 | notify | /cdwh/bin/notify.sh | JN_M04_RPT_REG | rj | JN_M04_RPT_REG | CDWH | /CDWH_MONTH_RPT/R_JN_M04_RPT_REG | 03_cdwh_month_rpt.ajs | 301 |
| 18:00 |  | CDWH_MONTH_RPT | R_JN_M05_RPT_MGMT | 異常通知 | notify | /cdwh/bin/notify.sh | JN_M05_RPT_MGMT | rj | JN_M05_RPT_MGMT | CDWH | /CDWH_MONTH_RPT/R_JN_M05_RPT_MGMT | 03_cdwh_month_rpt.ajs | 309 |
| 19:30 |  | CDWH_DAILY | CDWH_DAILY | 日次バッチ 融資・延滞管理 |  |  |  | n |  | CDWH | /CDWH_DAILY | 01_cdwh_daily.ajs | 3 |
| 19:30 |  | CDWH_DAILY | JN_D01_START | 日次開始 |  |  |  | n |  | CDWH | /CDWH_DAILY/JN_D01_START | 01_cdwh_daily.ajs | 59 |
| 19:30 |  | CDWH_DAILY | D01_010 | 処理日更新 | day_start | /cdwh/bin/day_start.sh |  | j |  | CDWH | /CDWH_DAILY/JN_D01_START/D01_010 | 01_cdwh_daily.ajs | 64 |
| 19:30 |  | CDWH_DAILY | JN_D02_RECV_CIF | 顧客ファイル受信・取込 |  |  |  | n | JN_D01_START | CDWH | /CDWH_DAILY/JN_D02_RECV_CIF | 01_cdwh_daily.ajs | 77 |
| 19:30 |  | CDWH_DAILY | D02_010 | 受信待ち | recv_wait | /cdwh/bin/recv_wait.sh | CIF | j |  | CDWH | /CDWH_DAILY/JN_D02_RECV_CIF/D02_010 | 01_cdwh_daily.ajs | 92 |
| 19:30 |  | CDWH_DAILY | D02_020 | 取込 | load_cif | /cdwh/bin/load_cif.sh |  | j | D02_010 | CDWH | /CDWH_DAILY/JN_D02_RECV_CIF/D02_020 | 01_cdwh_daily.ajs | 105 |
| 19:30 |  | CDWH_DAILY | D02_030 | 件数照合 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_FILE_RECV_CHECK CIF | j | D02_020 | CDWH | /CDWH_DAILY/JN_D02_RECV_CIF/D02_030 | 01_cdwh_daily.ajs | 117 |
| 19:30 |  | CDWH_DAILY | JN_D03_RECV_LOAN | 融資ファイル受信・取込 |  |  |  | n | JN_D01_START | CDWH | /CDWH_DAILY/JN_D03_RECV_LOAN | 01_cdwh_daily.ajs | 131 |
| 19:30 |  | CDWH_DAILY | D03_010 | 受信待ち | recv_wait | /cdwh/bin/recv_wait.sh | LOAN | j |  | CDWH | /CDWH_DAILY/JN_D03_RECV_LOAN/D03_010 | 01_cdwh_daily.ajs | 146 |
| 19:30 |  | CDWH_DAILY | D03_020 | 取込 | load_loan | /cdwh/bin/load_loan.sh |  | j | D03_010 | CDWH | /CDWH_DAILY/JN_D03_RECV_LOAN/D03_020 | 01_cdwh_daily.ajs | 159 |
| 19:30 |  | CDWH_DAILY | D03_030 | 件数照合 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_FILE_RECV_CHECK LOAN | j | D03_020 | CDWH | /CDWH_DAILY/JN_D03_RECV_LOAN/D03_030 | 01_cdwh_daily.ajs | 171 |
| 19:30 |  | CDWH_DAILY | JN_D04_RECV_ACC | 勘定系ファイル受信・取込 |  |  |  | n | JN_D01_START | CDWH | /CDWH_DAILY/JN_D04_RECV_ACC | 01_cdwh_daily.ajs | 185 |
| 19:30 |  | CDWH_DAILY | D04_010 | 受信待ち | recv_wait | /cdwh/bin/recv_wait.sh | ACC | j |  | CDWH | /CDWH_DAILY/JN_D04_RECV_ACC/D04_010 | 01_cdwh_daily.ajs | 200 |
| 19:30 |  | CDWH_DAILY | D04_020 | 取込 | load_acc | /cdwh/bin/load_acc.sh |  | j | D04_010 | CDWH | /CDWH_DAILY/JN_D04_RECV_ACC/D04_020 | 01_cdwh_daily.ajs | 213 |
| 19:30 |  | CDWH_DAILY | D04_030 | 件数照合 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_FILE_RECV_CHECK ACC | j | D04_020 | CDWH | /CDWH_DAILY/JN_D04_RECV_ACC/D04_030 | 01_cdwh_daily.ajs | 225 |
| 19:30 |  | CDWH_DAILY | JN_D05_DWH_CUST | 顧客統合 |  |  |  | n | JN_D02_RECV_CIF | CDWH | /CDWH_DAILY/JN_D05_DWH_CUST | 01_cdwh_daily.ajs | 239 |
| 19:30 |  | CDWH_DAILY | D05_010 | 顧客履歴 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_DWH_CUSTOMER | j |  | CDWH | /CDWH_DAILY/JN_D05_DWH_CUST/D05_010 | 01_cdwh_daily.ajs | 248 |
| 19:30 |  | CDWH_DAILY | D05_020 | 顧客連絡先 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_CUSTOMER_CONTACT | j | D05_010 | CDWH | /CDWH_DAILY/JN_D05_DWH_CUST/D05_020 | 01_cdwh_daily.ajs | 261 |
| 19:30 |  | CDWH_DAILY | D05_030 | 与信グループ | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_CREDIT_GROUP | j | D05_010 | CDWH | /CDWH_DAILY/JN_D05_DWH_CUST/D05_030 | 01_cdwh_daily.ajs | 274 |
| 19:30 |  | CDWH_DAILY | JN_D06_DWH_LOAN | 融資統合 |  |  |  | n | JN_D03_RECV_LOAN JN_D05_DWH_CUST | CDWH | /CDWH_DAILY/JN_D06_DWH_LOAN | 01_cdwh_daily.ajs | 288 |
| 19:30 |  | CDWH_DAILY | D06_010 | 貸出契約 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_DWH_LOAN_CONTRACT | j |  | CDWH | /CDWH_DAILY/JN_D06_DWH_LOAN/D06_010 | 01_cdwh_daily.ajs | 303 |
| 19:30 |  | CDWH_DAILY | D06_020 | 貸出残高 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_LOAN_BALANCE | j | D06_010 | CDWH | /CDWH_DAILY/JN_D06_DWH_LOAN/D06_020 | 01_cdwh_daily.ajs | 316 |
| 19:30 |  | CDWH_DAILY | D06_030 | 返済実績 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_REPAY_RESULT | j | D06_010 | CDWH | /CDWH_DAILY/JN_D06_DWH_LOAN/D06_030 | 01_cdwh_daily.ajs | 329 |
| 19:30 |  | CDWH_DAILY | D06_040 | 返済予定・未収 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_REPAY_SCHEDULE | j | D06_030 | CDWH | /CDWH_DAILY/JN_D06_DWH_LOAN/D06_040 | 01_cdwh_daily.ajs | 342 |
| 19:30 |  | CDWH_DAILY | D06_050 | 担保 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_COLLATERAL | j | D06_010 | CDWH | /CDWH_DAILY/JN_D06_DWH_LOAN/D06_050 | 01_cdwh_daily.ajs | 355 |
| 19:30 |  | CDWH_DAILY | D06_060 | 保証 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_GUARANTEE | j | D06_010 | CDWH | /CDWH_DAILY/JN_D06_DWH_LOAN/D06_060 | 01_cdwh_daily.ajs | 368 |
| 19:30 |  | CDWH_DAILY | JN_D07_DWH_ACC | 預金統合 |  |  |  | n | JN_D04_RECV_ACC JN_D05_DWH_CUST | CDWH | /CDWH_DAILY/JN_D07_DWH_ACC | 01_cdwh_daily.ajs | 382 |
| 19:30 |  | CDWH_DAILY | D07_010 | 預金残高 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_DEPOSIT_BALANCE | j |  | CDWH | /CDWH_DAILY/JN_D07_DWH_ACC/D07_010 | 01_cdwh_daily.ajs | 388 |
| 19:30 |  | CDWH_DAILY | D07_020 | 入出金明細 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_DEPOSIT_TXN | j |  | CDWH | /CDWH_DAILY/JN_D07_DWH_ACC/D07_020 | 01_cdwh_daily.ajs | 401 |
| 19:30 |  | CDWH_DAILY | JN_D08_DELINQ | 延滞計算 |  |  |  | n | JN_D06_DWH_LOAN JN_D07_DWH_ACC | CDWH | /CDWH_DAILY/JN_D08_DELINQ | 01_cdwh_daily.ajs | 415 |
| 19:30 |  | CDWH_DAILY | D08_010 | 延滞日数・区分 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_DELINQ_CALC | j |  | CDWH | /CDWH_DAILY/JN_D08_DELINQ/D08_010 | 01_cdwh_daily.ajs | 422 |
| 19:30 |  | CDWH_DAILY | D08_020 | 延滞履歴 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DELINQ_HISTORY | j | D08_010 | CDWH | /CDWH_DAILY/JN_D08_DELINQ/D08_020 | 01_cdwh_daily.ajs | 435 |
| 19:30 |  | CDWH_DAILY | JN_D09_MRT_DAILY | 日次集計 |  |  |  | n | JN_D08_DELINQ | CDWH | /CDWH_DAILY/JN_D09_MRT_DAILY | 01_cdwh_daily.ajs | 449 |
| 19:30 |  | CDWH_DAILY | D09_010 | 延滞集計 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_DELINQ_SUMMARY_D | j |  | CDWH | /CDWH_DAILY/JN_D09_MRT_DAILY/D09_010 | 01_cdwh_daily.ajs | 458 |
| 19:30 |  | CDWH_DAILY | D09_020 | 顧客別与信 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_CUSTOMER_EXPOSURE | j |  | CDWH | /CDWH_DAILY/JN_D09_MRT_DAILY/D09_020 | 01_cdwh_daily.ajs | 471 |
| 19:30 |  | CDWH_DAILY | D09_030 | 督促対象 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_COLLECTION_LIST | j |  | CDWH | /CDWH_DAILY/JN_D09_MRT_DAILY/D09_030 | 01_cdwh_daily.ajs | 484 |
| 19:30 |  | CDWH_DAILY | D09_040 | 分析用顧客 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_ANALYTICS_MASK | j | D09_020 | CDWH | /CDWH_DAILY/JN_D09_MRT_DAILY/D09_040 | 01_cdwh_daily.ajs | 497 |
| 19:30 |  | CDWH_DAILY | JN_D10_RPT_DAILY | 日次帳票・送信 |  |  |  | n | JN_D09_MRT_DAILY | CDWH | /CDWH_DAILY/JN_D10_RPT_DAILY | 01_cdwh_daily.ajs | 511 |
| 19:30 |  | CDWH_DAILY | D10_010 | 延滞先日報 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_RPT_DELINQ_DAILY_LIST | j |  | CDWH | /CDWH_DAILY/JN_D10_RPT_DAILY/D10_010 | 01_cdwh_daily.ajs | 524 |
| 19:30 |  | CDWH_DAILY | D10_020 | 督促リスト | run_plsql | /cdwh/bin/run_plsql.sh | PRC_RPT_COLLECTION_NOTICE | j |  | CDWH | /CDWH_DAILY/JN_D10_RPT_DAILY/D10_020 | 01_cdwh_daily.ajs | 537 |
| 19:30 |  | CDWH_DAILY | D10_030 | 書き出し | run_plsql | /cdwh/bin/run_plsql.sh | PKG_FILE_EXPORT DAILY | j | D10_010 D10_020 | CDWH | /CDWH_DAILY/JN_D10_RPT_DAILY/D10_030 | 01_cdwh_daily.ajs | 550 |
| 19:30 |  | CDWH_DAILY | D10_040 | 件数確認 | send_verify | /cdwh/bin/send_verify.sh | DAILY | j | D10_030 | CDWH | /CDWH_DAILY/JN_D10_RPT_DAILY/D10_040 | 01_cdwh_daily.ajs | 563 |
| 19:30 |  | CDWH_DAILY | D10_050 | 送信 | send_file | /cdwh/bin/send_file.sh | DAILY | j | D10_040 | CDWH | /CDWH_DAILY/JN_D10_RPT_DAILY/D10_050 | 01_cdwh_daily.ajs | 576 |
| 19:30 |  | CDWH_DAILY | JN_D11_END | 日次終了 |  |  |  | n | JN_D10_RPT_DAILY | CDWH | /CDWH_DAILY/JN_D11_END | 01_cdwh_daily.ajs | 590 |
| 19:30 |  | CDWH_DAILY | D11_010 | 月末判定 | month_check | /cdwh/bin/month_check.sh |  | j |  | CDWH | /CDWH_DAILY/JN_D11_END/D11_010 | 01_cdwh_daily.ajs | 605 |
| 19:30 |  | CDWH_DAILY | D11_020 | 統計情報 | gather_stats | /cdwh/bin/gather_stats.sh |  | j | D11_010 | CDWH | /CDWH_DAILY/JN_D11_END/D11_020 | 01_cdwh_daily.ajs | 617 |
| 19:30 |  | CDWH_DAILY | D11_030 | 受信ファイル退避 | archive_recv | /cdwh/bin/archive_recv.sh |  | j | D11_010 | CDWH | /CDWH_DAILY/JN_D11_END/D11_030 | 01_cdwh_daily.ajs | 629 |
| 19:30 |  | CDWH_DAILY | D11_040 | ログ削除 | purge_log | /cdwh/bin/purge_log.sh |  | j | D11_010 | CDWH | /CDWH_DAILY/JN_D11_END/D11_040 | 01_cdwh_daily.ajs | 641 |
| 19:30 |  | CDWH_DAILY | D11_050 | 日次終了確認 | day_end | /cdwh/bin/day_end.sh |  | j | D11_020 D11_030 D11_040 | CDWH | /CDWH_DAILY/JN_D11_END/D11_050 | 01_cdwh_daily.ajs | 653 |
| 19:30 |  | CDWH_DAILY | R_JN_D01_START | 異常通知 | notify | /cdwh/bin/notify.sh | JN_D01_START | rj | JN_D01_START | CDWH | /CDWH_DAILY/R_JN_D01_START | 01_cdwh_daily.ajs | 666 |
| 19:30 |  | CDWH_DAILY | R_JN_D02_RECV_CIF | 異常通知 | notify | /cdwh/bin/notify.sh | JN_D02_RECV_CIF | rj | JN_D02_RECV_CIF | CDWH | /CDWH_DAILY/R_JN_D02_RECV_CIF | 01_cdwh_daily.ajs | 674 |
| 19:30 |  | CDWH_DAILY | R_JN_D03_RECV_LOAN | 異常通知 | notify | /cdwh/bin/notify.sh | JN_D03_RECV_LOAN | rj | JN_D03_RECV_LOAN | CDWH | /CDWH_DAILY/R_JN_D03_RECV_LOAN | 01_cdwh_daily.ajs | 682 |
| 19:30 |  | CDWH_DAILY | R_JN_D04_RECV_ACC | 異常通知 | notify | /cdwh/bin/notify.sh | JN_D04_RECV_ACC | rj | JN_D04_RECV_ACC | CDWH | /CDWH_DAILY/R_JN_D04_RECV_ACC | 01_cdwh_daily.ajs | 690 |
| 19:30 |  | CDWH_DAILY | R_JN_D05_DWH_CUST | 異常通知 | notify | /cdwh/bin/notify.sh | JN_D05_DWH_CUST | rj | JN_D05_DWH_CUST | CDWH | /CDWH_DAILY/R_JN_D05_DWH_CUST | 01_cdwh_daily.ajs | 698 |
| 19:30 |  | CDWH_DAILY | R_JN_D06_DWH_LOAN | 異常通知 | notify | /cdwh/bin/notify.sh | JN_D06_DWH_LOAN | rj | JN_D06_DWH_LOAN | CDWH | /CDWH_DAILY/R_JN_D06_DWH_LOAN | 01_cdwh_daily.ajs | 706 |
| 19:30 |  | CDWH_DAILY | R_JN_D07_DWH_ACC | 異常通知 | notify | /cdwh/bin/notify.sh | JN_D07_DWH_ACC | rj | JN_D07_DWH_ACC | CDWH | /CDWH_DAILY/R_JN_D07_DWH_ACC | 01_cdwh_daily.ajs | 714 |
| 19:30 |  | CDWH_DAILY | R_JN_D08_DELINQ | 異常通知 | notify | /cdwh/bin/notify.sh | JN_D08_DELINQ | rj | JN_D08_DELINQ | CDWH | /CDWH_DAILY/R_JN_D08_DELINQ | 01_cdwh_daily.ajs | 722 |
| 19:30 |  | CDWH_DAILY | R_JN_D09_MRT_DAILY | 異常通知 | notify | /cdwh/bin/notify.sh | JN_D09_MRT_DAILY | rj | JN_D09_MRT_DAILY | CDWH | /CDWH_DAILY/R_JN_D09_MRT_DAILY | 01_cdwh_daily.ajs | 730 |
| 19:30 |  | CDWH_DAILY | R_JN_D10_RPT_DAILY | 異常通知 | notify | /cdwh/bin/notify.sh | JN_D10_RPT_DAILY | rj | JN_D10_RPT_DAILY | CDWH | /CDWH_DAILY/R_JN_D10_RPT_DAILY | 01_cdwh_daily.ajs | 738 |
| 19:30 |  | CDWH_DAILY | R_JN_D11_END | 異常通知 | notify | /cdwh/bin/notify.sh | JN_D11_END | rj | JN_D11_END | CDWH | /CDWH_DAILY/R_JN_D11_END | 01_cdwh_daily.ajs | 746 |
| 22:00 |  | CDWH_MONTH_PURGE | CDWH_MONTH_PURGE | 月次 保存期間切れ削除 |  |  |  | n |  | CDWH | /CDWH_MONTH_PURGE | 04_cdwh_month_purge.ajs | 3 |
| 22:00 |  | CDWH_MONTH_PURGE | JN_M06_PURGE | 保存期間切れ削除 |  |  |  | n |  | CDWH | /CDWH_MONTH_PURGE/JN_M06_PURGE | 04_cdwh_month_purge.ajs | 15 |
| 22:00 |  | CDWH_MONTH_PURGE | M06_010 | パーティション削除 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_PURGE_HISTORY | j |  | CDWH | /CDWH_MONTH_PURGE/JN_M06_PURGE/M06_010 | 04_cdwh_month_purge.ajs | 22 |
| 22:00 |  | CDWH_MONTH_PURGE | M06_020 | 統計情報 | gather_stats | /cdwh/bin/gather_stats.sh |  | j | M06_010 | CDWH | /CDWH_MONTH_PURGE/JN_M06_PURGE/M06_020 | 04_cdwh_month_purge.ajs | 35 |
| 22:00 |  | CDWH_MONTH_PURGE | R_JN_M06_PURGE | 異常通知 | notify | /cdwh/bin/notify.sh | JN_M06_PURGE | rj | JN_M06_PURGE | CDWH | /CDWH_MONTH_PURGE/R_JN_M06_PURGE | 04_cdwh_month_purge.ajs | 48 |
| （スケジュールなし） |  | CDWH_MONTH_END | CDWH_MONTH_END | 月次 月末処理（月末判定から起動） |  |  |  | n |  | CDWH | /CDWH_MONTH_END | 02_cdwh_month_end.ajs | 3 |
| （スケジュールなし） |  | CDWH_MONTH_END | JN_M01_MONTH_START | 月次開始（月末残高・保全） |  |  |  | n |  | CDWH | /CDWH_MONTH_END/JN_M01_MONTH_START | 02_cdwh_month_end.ajs | 17 |
| （スケジュールなし） |  | CDWH_MONTH_END | M01_010 | 貸出月末残高 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_LOAN_MONTH_END | j |  | CDWH | /CDWH_MONTH_END/JN_M01_MONTH_START/M01_010 | 02_cdwh_month_end.ajs | 25 |
| （スケジュールなし） |  | CDWH_MONTH_END | M01_020 | 保全配分 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_COLLATERAL_ALLOC | j | M01_010 | CDWH | /CDWH_MONTH_END/JN_M01_MONTH_START/M01_020 | 02_cdwh_month_end.ajs | 38 |
| （スケジュールなし） |  | CDWH_MONTH_END | JN_M03_MRT_MONTHLY | 月次集計 |  |  |  | n | JN_M01_MONTH_START | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY | 02_cdwh_month_end.ajs | 52 |
| （スケジュールなし） |  | CDWH_MONTH_END | M03_010 | 延滞集計 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_DELINQ_SUMMARY_M | j |  | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY/M03_010 | 02_cdwh_month_end.ajs | 61 |
| （スケジュールなし） |  | CDWH_MONTH_END | M03_020 | ポートフォリオ | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_LOAN_PORTFOLIO_M | j |  | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY/M03_020 | 02_cdwh_month_end.ajs | 74 |
| （スケジュールなし） |  | CDWH_MONTH_END | M03_030 | 業種別与信 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_INDUSTRY_EXPOSURE | j |  | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY/M03_030 | 02_cdwh_month_end.ajs | 87 |
| （スケジュールなし） |  | CDWH_MONTH_END | M03_040 | 大口与信 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_LARGE_EXPOSURE | j |  | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY/M03_040 | 02_cdwh_month_end.ajs | 100 |
| （スケジュールなし） |  | CDWH_MONTH_END | M03_050 | 店別KPI | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_BRANCH_KPI | j |  | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY/M03_050 | 02_cdwh_month_end.ajs | 113 |
| （スケジュールなし） |  | CDWH_MONTH_END | R_JN_M01_MONTH_START | 異常通知 | notify | /cdwh/bin/notify.sh | JN_M01_MONTH_START | rj | JN_M01_MONTH_START | CDWH | /CDWH_MONTH_END/R_JN_M01_MONTH_START | 02_cdwh_month_end.ajs | 127 |
| （スケジュールなし） |  | CDWH_MONTH_END | R_JN_M03_MRT_MONTHLY | 異常通知 | notify | /cdwh/bin/notify.sh | JN_M03_MRT_MONTHLY | rj | JN_M03_MRT_MONTHLY | CDWH | /CDWH_MONTH_END/R_JN_M03_MRT_MONTHLY | 02_cdwh_month_end.ajs | 135 |
