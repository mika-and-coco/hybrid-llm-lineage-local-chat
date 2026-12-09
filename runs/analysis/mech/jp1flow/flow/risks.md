# 危ない設定の一覧

> 定義の文面だけから作った。カレンダー（休業日）、実行登録の状態、実際の起動時刻は見ていない。ジョブの開始予定時刻は、ジョブネットの開始時刻（ジョブは先行が終わった後に動く）。「危ない」は、障害や見逃しにつながりやすい設定を、定義の文面から機械的に拾ったもの。意図してそうしている場合もあるので、1 件ずつ確かめる。ここに出ないことは、安全だという意味ではない。認証情報らしい値は、場所だけを出し、値は出さない。

- 見つかった数: 75 件（高 0、中 74、低 1）。当たったユニット: 64 個

## 集計（設定ごと）

| 重さ | 番号 | 設定 | 件数 | なぜ危ないか | 確かさ |
|---|---|---|---|---|---|
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | 63 | wth までの終了コードが正常終了、tho までが警告終了になる。失敗のつもりの値が入っていないかを確かめる | マニュアルで確かめた |
| 中 | R12 | 同じ起動ファイルを同じパラメータで起動するジョブが複数ある | 2 | 同じ処理が二重に動く可能性がある | 定義の文面から |
| 中 | R13 | ほかのユニットとの順序が定義されていない | 9 | 同時に動く可能性がある。順番を前提にした処理だと壊れる | マニュアルで確かめた |
| 低 | R16 | スケジュールを定義していない（sd=ud） | 1 | 自動では動かない。だれが、いつ動かすかを確かめる | マニュアルで確かめた |

## 図（赤: 高、橙: 中、黄: 低。【 】の中は番号。ジョブネットに付いた番号は枠の題に出る）

```mermaid
flowchart TD
  subgraph u1["18:00 ｜ CDWH_MONTH_RPT ｜ 月次 当局向け報告・経営月報"]
    direction TB
    subgraph u2["JN_M02_RATING 債務者区分・引当基礎"]
      direction TB
      u3["M02_010<br>受信待ち<br>recv_wait<br>SIN<br>【R09】"]
      u4["M02_020<br>自己査定取込<br>load_sin<br>【R09】"]
      u5["M02_030<br>件数照合<br>run_plsql<br>PKG_FILE_RECV_CHECK SIN<br>【R09】"]
      u6["M02_040<br>債務者区分<br>run_plsql<br>PKG_OBLIGOR_RATING<br>【R09】"]
      u7["M02_050<br>引当基礎<br>run_plsql<br>PKG_MRT_PROVISION_BASE<br>【R09】"]
      u8["M02_060<br>区分遷移<br>run_plsql<br>PRC_MRT_OBLIGOR_MIGRATION<br>【R09】"]
      u3 --> u4
      u4 --> u5
      u5 --> u6
      u6 --> u7
      u6 --> u8
    end
    subgraph u9["JN_M04_RPT_REG 当局向け報告作成・送信"]
      direction TB
      u10["M04_010<br>リスク管理債権<br>run_plsql<br>PKG_RPT_RISK_LOAN<br>【R09】"]
      u11["M04_020<br>自己査定集計<br>run_plsql<br>PRC_RPT_SELF_ASSESS<br>【R09】"]
      u12["M04_030<br>大口信用供与等<br>run_plsql<br>PRC_RPT_LARGE_EXPOSURE<br>【R09】"]
      u13["M04_040<br>業種別貸出金<br>run_plsql<br>PRC_RPT_INDUSTRY_LOAN<br>【R09】"]
      u14["M04_050<br>引当金算定基礎<br>run_plsql<br>PRC_RPT_PROVISION<br>【R09】"]
      u15["M04_060<br>書き出し<br>run_plsql<br>PKG_FILE_EXPORT MONTHLY_REG<br>【R09】"]
      u16["M04_070<br>件数確認<br>send_verify<br>MONTHLY_REG<br>【R09】"]
      u17["M04_080<br>送信<br>send_file<br>MONTHLY_REG<br>【R09】"]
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
      u19["M05_010<br>経営会議月報<br>run_plsql<br>PRC_RPT_MGMT_MONTHLY<br>【R09】"]
      u20["M05_020<br>書き出し<br>run_plsql<br>PKG_FILE_EXPORT MONTHLY_MGMT<br>【R09】"]
      u21["M05_030<br>送信<br>send_file<br>MONTHLY_MGMT<br>【R09】"]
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
      u27["D01_010<br>処理日更新<br>day_start<br>【R09】"]
    end
    subgraph u28["JN_D02_RECV_CIF 顧客ファイル受信・取込"]
      direction TB
      u29["D02_010<br>受信待ち<br>recv_wait<br>CIF<br>【R09】"]
      u30["D02_020<br>取込<br>load_cif<br>【R09】"]
      u31["D02_030<br>件数照合<br>run_plsql<br>PKG_FILE_RECV_CHECK CIF<br>【R09】"]
      u29 --> u30
      u30 --> u31
    end
    subgraph u32["JN_D03_RECV_LOAN 融資ファイル受信・取込"]
      direction TB
      u33["D03_010<br>受信待ち<br>recv_wait<br>LOAN<br>【R09】"]
      u34["D03_020<br>取込<br>load_loan<br>【R09】"]
      u35["D03_030<br>件数照合<br>run_plsql<br>PKG_FILE_RECV_CHECK LOAN<br>【R09】"]
      u33 --> u34
      u34 --> u35
    end
    subgraph u36["JN_D04_RECV_ACC 勘定系ファイル受信・取込"]
      direction TB
      u37["D04_010<br>受信待ち<br>recv_wait<br>ACC<br>【R09】"]
      u38["D04_020<br>取込<br>load_acc<br>【R09】"]
      u39["D04_030<br>件数照合<br>run_plsql<br>PKG_FILE_RECV_CHECK ACC<br>【R09】"]
      u37 --> u38
      u38 --> u39
    end
    subgraph u40["JN_D05_DWH_CUST 顧客統合"]
      direction TB
      u41["D05_010<br>顧客履歴<br>run_plsql<br>PKG_DWH_CUSTOMER<br>【R09】"]
      u42["D05_020<br>顧客連絡先<br>run_plsql<br>PRC_DWH_CUSTOMER_CONTACT<br>【R09】"]
      u43["D05_030<br>与信グループ<br>run_plsql<br>PRC_DWH_CREDIT_GROUP<br>【R09】"]
      u41 --> u42
      u41 --> u43
    end
    subgraph u44["JN_D06_DWH_LOAN 融資統合"]
      direction TB
      u45["D06_010<br>貸出契約<br>run_plsql<br>PKG_DWH_LOAN_CONTRACT<br>【R09】"]
      u46["D06_020<br>貸出残高<br>run_plsql<br>PRC_DWH_LOAN_BALANCE<br>【R09】"]
      u47["D06_030<br>返済実績<br>run_plsql<br>PRC_DWH_REPAY_RESULT<br>【R09】"]
      u48["D06_040<br>返済予定・未収<br>run_plsql<br>PRC_DWH_REPAY_SCHEDULE<br>【R09】"]
      u49["D06_050<br>担保<br>run_plsql<br>PRC_DWH_COLLATERAL<br>【R09】"]
      u50["D06_060<br>保証<br>run_plsql<br>PRC_DWH_GUARANTEE<br>【R09】"]
      u45 --> u46
      u45 --> u47
      u47 --> u48
      u45 --> u49
      u45 --> u50
    end
    subgraph u51["JN_D07_DWH_ACC 預金統合"]
      direction TB
      u52["D07_010<br>預金残高<br>run_plsql<br>PRC_DWH_DEPOSIT_BALANCE<br>【R09 R13】"]
      u53["D07_020<br>入出金明細<br>run_plsql<br>PRC_DWH_DEPOSIT_TXN<br>【R09 R13】"]
      u52 ~~~ u53
    end
    subgraph u54["JN_D08_DELINQ 延滞計算"]
      direction TB
      u55["D08_010<br>延滞日数・区分<br>run_plsql<br>PKG_DELINQ_CALC<br>【R09】"]
      u56["D08_020<br>延滞履歴<br>run_plsql<br>PRC_DELINQ_HISTORY<br>【R09】"]
      u55 --> u56
    end
    subgraph u57["JN_D09_MRT_DAILY 日次集計"]
      direction TB
      u58["D09_010<br>延滞集計<br>run_plsql<br>PRC_MRT_DELINQ_SUMMARY_D<br>【R09 R13】"]
      u59["D09_020<br>顧客別与信<br>run_plsql<br>PRC_MRT_CUSTOMER_EXPOSURE<br>【R09】"]
      u60["D09_030<br>督促対象<br>run_plsql<br>PRC_MRT_COLLECTION_LIST<br>【R09 R13】"]
      u61["D09_040<br>分析用顧客<br>run_plsql<br>PRC_MRT_ANALYTICS_MASK<br>【R09】"]
      u59 --> u61
      u58 ~~~ u60
    end
    subgraph u62["JN_D10_RPT_DAILY 日次帳票・送信"]
      direction TB
      u63["D10_010<br>延滞先日報<br>run_plsql<br>PRC_RPT_DELINQ_DAILY_LIST<br>【R09】"]
      u64["D10_020<br>督促リスト<br>run_plsql<br>PRC_RPT_COLLECTION_NOTICE<br>【R09】"]
      u65["D10_030<br>書き出し<br>run_plsql<br>PKG_FILE_EXPORT DAILY<br>【R09】"]
      u66["D10_040<br>件数確認<br>send_verify<br>DAILY<br>【R09】"]
      u67["D10_050<br>送信<br>send_file<br>DAILY<br>【R09】"]
      u63 --> u65
      u64 --> u65
      u65 --> u66
      u66 --> u67
    end
    subgraph u68["JN_D11_END 日次終了"]
      direction TB
      u69["D11_010<br>月末判定<br>month_check<br>【R09】"]
      u70["D11_020<br>統計情報<br>gather_stats<br>【R09 R12】"]
      u71["D11_030<br>受信ファイル退避<br>archive_recv<br>【R09】"]
      u72["D11_040<br>ログ削除<br>purge_log<br>【R09】"]
      u73["D11_050<br>日次終了確認<br>day_end<br>【R09】"]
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
      u87["M06_010<br>パーティション削除<br>run_plsql<br>PRC_PURGE_HISTORY<br>【R09】"]
      u88["M06_020<br>統計情報<br>gather_stats<br>【R09 R12】"]
      u87 --> u88
    end
    u89["R_JN_M06_PURGE<br>異常通知<br>notify<br>JN_M06_PURGE"]
    u86 -. "異常終了のとき" .-> u89
  end
  u25 ~~~ u85
  subgraph u90["（スケジュールなし） ｜ CDWH_MONTH_END ｜ 月次 月末処理（月末判定から起動） 【R16】"]
    direction TB
    subgraph u91["JN_M01_MONTH_START 月次開始（月末残高・保全）"]
      direction TB
      u92["M01_010<br>貸出月末残高<br>run_plsql<br>PRC_LOAN_MONTH_END<br>【R09】"]
      u93["M01_020<br>保全配分<br>run_plsql<br>PRC_COLLATERAL_ALLOC<br>【R09】"]
      u92 --> u93
    end
    subgraph u94["JN_M03_MRT_MONTHLY 月次集計"]
      direction TB
      u95["M03_010<br>延滞集計<br>run_plsql<br>PRC_MRT_DELINQ_SUMMARY_M<br>【R09 R13】"]
      u96["M03_020<br>ポートフォリオ<br>run_plsql<br>PRC_MRT_LOAN_PORTFOLIO_M<br>【R09 R13】"]
      u97["M03_030<br>業種別与信<br>run_plsql<br>PRC_MRT_INDUSTRY_EXPOSURE<br>【R09 R13】"]
      u98["M03_040<br>大口与信<br>run_plsql<br>PRC_MRT_LARGE_EXPOSURE<br>【R09 R13】"]
      u99["M03_050<br>店別KPI<br>run_plsql<br>PRC_MRT_BRANCH_KPI<br>【R09 R13】"]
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
  classDef mid fill:#fde3a7,stroke:#b9770e
  class u3,u4,u5,u6,u7,u8,u10,u11,u12,u13,u14,u15,u16,u17,u19,u20,u21,u27,u29,u30,u31,u33,u34,u35,u37,u38,u39,u41,u42,u43,u45,u46,u47,u48,u49,u50,u52,u53,u55,u56,u58,u59,u60,u61,u63,u64,u65,u66,u67,u69,u70,u71,u72,u73,u87,u88,u92,u93,u95,u96,u97,u98,u99 mid
```

## 一覧（重さ、番号、開始予定時刻の順）

| 重さ | 番号 | 設定 | 内容 | 開始予定時刻 | ジョブグループID | ジョブネットID | ジョブID | 処理名 | 実行プログラムID | 起動ファイル | パラメータ | 種類 | 先行 | サブシステム | ユニット（完全名） | 定義ファイル | 行 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M02_010 | 受信待ち | recv_wait | /cdwh/bin/recv_wait.sh | SIN | j |  | CDWH | /CDWH_MONTH_RPT/JN_M02_RATING/M02_010 | 03_cdwh_month_rpt.ajs | 37 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M02_020 | 自己査定取込 | load_sin | /cdwh/bin/load_sin.sh |  | j | M02_010 | CDWH | /CDWH_MONTH_RPT/JN_M02_RATING/M02_020 | 03_cdwh_month_rpt.ajs | 50 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M02_030 | 件数照合 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_FILE_RECV_CHECK SIN | j | M02_020 | CDWH | /CDWH_MONTH_RPT/JN_M02_RATING/M02_030 | 03_cdwh_month_rpt.ajs | 62 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M02_040 | 債務者区分 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_OBLIGOR_RATING | j | M02_030 | CDWH | /CDWH_MONTH_RPT/JN_M02_RATING/M02_040 | 03_cdwh_month_rpt.ajs | 75 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M02_050 | 引当基礎 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_MRT_PROVISION_BASE | j | M02_040 | CDWH | /CDWH_MONTH_RPT/JN_M02_RATING/M02_050 | 03_cdwh_month_rpt.ajs | 88 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M02_060 | 区分遷移 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_OBLIGOR_MIGRATION | j | M02_040 | CDWH | /CDWH_MONTH_RPT/JN_M02_RATING/M02_060 | 03_cdwh_month_rpt.ajs | 101 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M04_010 | リスク管理債権 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_RPT_RISK_LOAN | j |  | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_010 | 03_cdwh_month_rpt.ajs | 139 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M04_020 | 自己査定集計 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_RPT_SELF_ASSESS | j |  | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_020 | 03_cdwh_month_rpt.ajs | 152 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M04_030 | 大口信用供与等 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_RPT_LARGE_EXPOSURE | j |  | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_030 | 03_cdwh_month_rpt.ajs | 165 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M04_040 | 業種別貸出金 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_RPT_INDUSTRY_LOAN | j |  | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_040 | 03_cdwh_month_rpt.ajs | 178 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M04_050 | 引当金算定基礎 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_RPT_PROVISION | j |  | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_050 | 03_cdwh_month_rpt.ajs | 191 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M04_060 | 書き出し | run_plsql | /cdwh/bin/run_plsql.sh | PKG_FILE_EXPORT MONTHLY_REG | j | M04_010 M04_020 M04_030 M04_040 M04_050 | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_060 | 03_cdwh_month_rpt.ajs | 204 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M04_070 | 件数確認 | send_verify | /cdwh/bin/send_verify.sh | MONTHLY_REG | j | M04_060 | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_070 | 03_cdwh_month_rpt.ajs | 217 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M04_080 | 送信 | send_file | /cdwh/bin/send_file.sh | MONTHLY_REG | j | M04_070 | CDWH | /CDWH_MONTH_RPT/JN_M04_RPT_REG/M04_080 | 03_cdwh_month_rpt.ajs | 230 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M05_010 | 経営会議月報 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_RPT_MGMT_MONTHLY | j |  | CDWH | /CDWH_MONTH_RPT/JN_M05_RPT_MGMT/M05_010 | 03_cdwh_month_rpt.ajs | 253 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M05_020 | 書き出し | run_plsql | /cdwh/bin/run_plsql.sh | PKG_FILE_EXPORT MONTHLY_MGMT | j | M05_010 | CDWH | /CDWH_MONTH_RPT/JN_M05_RPT_MGMT/M05_020 | 03_cdwh_month_rpt.ajs | 266 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 18:00 |  | CDWH_MONTH_RPT | M05_030 | 送信 | send_file | /cdwh/bin/send_file.sh | MONTHLY_MGMT | j | M05_020 | CDWH | /CDWH_MONTH_RPT/JN_M05_RPT_MGMT/M05_030 | 03_cdwh_month_rpt.ajs | 279 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D01_010 | 処理日更新 | day_start | /cdwh/bin/day_start.sh |  | j |  | CDWH | /CDWH_DAILY/JN_D01_START/D01_010 | 01_cdwh_daily.ajs | 64 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D02_010 | 受信待ち | recv_wait | /cdwh/bin/recv_wait.sh | CIF | j |  | CDWH | /CDWH_DAILY/JN_D02_RECV_CIF/D02_010 | 01_cdwh_daily.ajs | 92 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D02_020 | 取込 | load_cif | /cdwh/bin/load_cif.sh |  | j | D02_010 | CDWH | /CDWH_DAILY/JN_D02_RECV_CIF/D02_020 | 01_cdwh_daily.ajs | 105 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D02_030 | 件数照合 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_FILE_RECV_CHECK CIF | j | D02_020 | CDWH | /CDWH_DAILY/JN_D02_RECV_CIF/D02_030 | 01_cdwh_daily.ajs | 117 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D03_010 | 受信待ち | recv_wait | /cdwh/bin/recv_wait.sh | LOAN | j |  | CDWH | /CDWH_DAILY/JN_D03_RECV_LOAN/D03_010 | 01_cdwh_daily.ajs | 146 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D03_020 | 取込 | load_loan | /cdwh/bin/load_loan.sh |  | j | D03_010 | CDWH | /CDWH_DAILY/JN_D03_RECV_LOAN/D03_020 | 01_cdwh_daily.ajs | 159 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D03_030 | 件数照合 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_FILE_RECV_CHECK LOAN | j | D03_020 | CDWH | /CDWH_DAILY/JN_D03_RECV_LOAN/D03_030 | 01_cdwh_daily.ajs | 171 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D04_010 | 受信待ち | recv_wait | /cdwh/bin/recv_wait.sh | ACC | j |  | CDWH | /CDWH_DAILY/JN_D04_RECV_ACC/D04_010 | 01_cdwh_daily.ajs | 200 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D04_020 | 取込 | load_acc | /cdwh/bin/load_acc.sh |  | j | D04_010 | CDWH | /CDWH_DAILY/JN_D04_RECV_ACC/D04_020 | 01_cdwh_daily.ajs | 213 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D04_030 | 件数照合 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_FILE_RECV_CHECK ACC | j | D04_020 | CDWH | /CDWH_DAILY/JN_D04_RECV_ACC/D04_030 | 01_cdwh_daily.ajs | 225 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D05_010 | 顧客履歴 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_DWH_CUSTOMER | j |  | CDWH | /CDWH_DAILY/JN_D05_DWH_CUST/D05_010 | 01_cdwh_daily.ajs | 248 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D05_020 | 顧客連絡先 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_CUSTOMER_CONTACT | j | D05_010 | CDWH | /CDWH_DAILY/JN_D05_DWH_CUST/D05_020 | 01_cdwh_daily.ajs | 261 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D05_030 | 与信グループ | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_CREDIT_GROUP | j | D05_010 | CDWH | /CDWH_DAILY/JN_D05_DWH_CUST/D05_030 | 01_cdwh_daily.ajs | 274 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D06_010 | 貸出契約 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_DWH_LOAN_CONTRACT | j |  | CDWH | /CDWH_DAILY/JN_D06_DWH_LOAN/D06_010 | 01_cdwh_daily.ajs | 303 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D06_020 | 貸出残高 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_LOAN_BALANCE | j | D06_010 | CDWH | /CDWH_DAILY/JN_D06_DWH_LOAN/D06_020 | 01_cdwh_daily.ajs | 316 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D06_030 | 返済実績 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_REPAY_RESULT | j | D06_010 | CDWH | /CDWH_DAILY/JN_D06_DWH_LOAN/D06_030 | 01_cdwh_daily.ajs | 329 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D06_040 | 返済予定・未収 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_REPAY_SCHEDULE | j | D06_030 | CDWH | /CDWH_DAILY/JN_D06_DWH_LOAN/D06_040 | 01_cdwh_daily.ajs | 342 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D06_050 | 担保 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_COLLATERAL | j | D06_010 | CDWH | /CDWH_DAILY/JN_D06_DWH_LOAN/D06_050 | 01_cdwh_daily.ajs | 355 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D06_060 | 保証 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_GUARANTEE | j | D06_010 | CDWH | /CDWH_DAILY/JN_D06_DWH_LOAN/D06_060 | 01_cdwh_daily.ajs | 368 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D07_010 | 預金残高 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_DEPOSIT_BALANCE | j |  | CDWH | /CDWH_DAILY/JN_D07_DWH_ACC/D07_010 | 01_cdwh_daily.ajs | 388 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D07_020 | 入出金明細 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_DEPOSIT_TXN | j |  | CDWH | /CDWH_DAILY/JN_D07_DWH_ACC/D07_020 | 01_cdwh_daily.ajs | 401 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D08_010 | 延滞日数・区分 | run_plsql | /cdwh/bin/run_plsql.sh | PKG_DELINQ_CALC | j |  | CDWH | /CDWH_DAILY/JN_D08_DELINQ/D08_010 | 01_cdwh_daily.ajs | 422 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D08_020 | 延滞履歴 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DELINQ_HISTORY | j | D08_010 | CDWH | /CDWH_DAILY/JN_D08_DELINQ/D08_020 | 01_cdwh_daily.ajs | 435 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D09_010 | 延滞集計 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_DELINQ_SUMMARY_D | j |  | CDWH | /CDWH_DAILY/JN_D09_MRT_DAILY/D09_010 | 01_cdwh_daily.ajs | 458 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D09_020 | 顧客別与信 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_CUSTOMER_EXPOSURE | j |  | CDWH | /CDWH_DAILY/JN_D09_MRT_DAILY/D09_020 | 01_cdwh_daily.ajs | 471 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D09_030 | 督促対象 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_COLLECTION_LIST | j |  | CDWH | /CDWH_DAILY/JN_D09_MRT_DAILY/D09_030 | 01_cdwh_daily.ajs | 484 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D09_040 | 分析用顧客 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_ANALYTICS_MASK | j | D09_020 | CDWH | /CDWH_DAILY/JN_D09_MRT_DAILY/D09_040 | 01_cdwh_daily.ajs | 497 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D10_010 | 延滞先日報 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_RPT_DELINQ_DAILY_LIST | j |  | CDWH | /CDWH_DAILY/JN_D10_RPT_DAILY/D10_010 | 01_cdwh_daily.ajs | 524 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D10_020 | 督促リスト | run_plsql | /cdwh/bin/run_plsql.sh | PRC_RPT_COLLECTION_NOTICE | j |  | CDWH | /CDWH_DAILY/JN_D10_RPT_DAILY/D10_020 | 01_cdwh_daily.ajs | 537 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D10_030 | 書き出し | run_plsql | /cdwh/bin/run_plsql.sh | PKG_FILE_EXPORT DAILY | j | D10_010 D10_020 | CDWH | /CDWH_DAILY/JN_D10_RPT_DAILY/D10_030 | 01_cdwh_daily.ajs | 550 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D10_040 | 件数確認 | send_verify | /cdwh/bin/send_verify.sh | DAILY | j | D10_030 | CDWH | /CDWH_DAILY/JN_D10_RPT_DAILY/D10_040 | 01_cdwh_daily.ajs | 563 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D10_050 | 送信 | send_file | /cdwh/bin/send_file.sh | DAILY | j | D10_040 | CDWH | /CDWH_DAILY/JN_D10_RPT_DAILY/D10_050 | 01_cdwh_daily.ajs | 576 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D11_010 | 月末判定 | month_check | /cdwh/bin/month_check.sh |  | j |  | CDWH | /CDWH_DAILY/JN_D11_END/D11_010 | 01_cdwh_daily.ajs | 605 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D11_020 | 統計情報 | gather_stats | /cdwh/bin/gather_stats.sh |  | j | D11_010 | CDWH | /CDWH_DAILY/JN_D11_END/D11_020 | 01_cdwh_daily.ajs | 617 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D11_030 | 受信ファイル退避 | archive_recv | /cdwh/bin/archive_recv.sh |  | j | D11_010 | CDWH | /CDWH_DAILY/JN_D11_END/D11_030 | 01_cdwh_daily.ajs | 629 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D11_040 | ログ削除 | purge_log | /cdwh/bin/purge_log.sh |  | j | D11_010 | CDWH | /CDWH_DAILY/JN_D11_END/D11_040 | 01_cdwh_daily.ajs | 641 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 19:30 |  | CDWH_DAILY | D11_050 | 日次終了確認 | day_end | /cdwh/bin/day_end.sh |  | j | D11_020 D11_030 D11_040 | CDWH | /CDWH_DAILY/JN_D11_END/D11_050 | 01_cdwh_daily.ajs | 653 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 22:00 |  | CDWH_MONTH_PURGE | M06_010 | パーティション削除 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_PURGE_HISTORY | j |  | CDWH | /CDWH_MONTH_PURGE/JN_M06_PURGE/M06_010 | 04_cdwh_month_purge.ajs | 22 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | 22:00 |  | CDWH_MONTH_PURGE | M06_020 | 統計情報 | gather_stats | /cdwh/bin/gather_stats.sh |  | j | M06_010 | CDWH | /CDWH_MONTH_PURGE/JN_M06_PURGE/M06_020 | 04_cdwh_month_purge.ajs | 35 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | （スケジュールなし） |  | CDWH_MONTH_END | M01_010 | 貸出月末残高 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_LOAN_MONTH_END | j |  | CDWH | /CDWH_MONTH_END/JN_M01_MONTH_START/M01_010 | 02_cdwh_month_end.ajs | 25 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | （スケジュールなし） |  | CDWH_MONTH_END | M01_020 | 保全配分 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_COLLATERAL_ALLOC | j | M01_010 | CDWH | /CDWH_MONTH_END/JN_M01_MONTH_START/M01_020 | 02_cdwh_month_end.ajs | 38 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | （スケジュールなし） |  | CDWH_MONTH_END | M03_010 | 延滞集計 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_DELINQ_SUMMARY_M | j |  | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY/M03_010 | 02_cdwh_month_end.ajs | 61 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | （スケジュールなし） |  | CDWH_MONTH_END | M03_020 | ポートフォリオ | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_LOAN_PORTFOLIO_M | j |  | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY/M03_020 | 02_cdwh_month_end.ajs | 74 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | （スケジュールなし） |  | CDWH_MONTH_END | M03_030 | 業種別与信 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_INDUSTRY_EXPOSURE | j |  | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY/M03_030 | 02_cdwh_month_end.ajs | 87 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | （スケジュールなし） |  | CDWH_MONTH_END | M03_040 | 大口与信 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_LARGE_EXPOSURE | j |  | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY/M03_040 | 02_cdwh_month_end.ajs | 100 |
| 中 | R09 | 警告のしきい値がある（wth= と tho=） | wth=0、tho=4（0〜0 が正常、4 までが警告、それより大きいと異常） | （スケジュールなし） |  | CDWH_MONTH_END | M03_050 | 店別KPI | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_BRANCH_KPI | j |  | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY/M03_050 | 02_cdwh_month_end.ajs | 113 |
| 中 | R12 | 同じ起動ファイルを同じパラメータで起動するジョブが複数ある | ほかに: /CDWH_MONTH_PURGE/JN_M06_PURGE/M06_020 | 19:30 |  | CDWH_DAILY | D11_020 | 統計情報 | gather_stats | /cdwh/bin/gather_stats.sh |  | j | D11_010 | CDWH | /CDWH_DAILY/JN_D11_END/D11_020 | 01_cdwh_daily.ajs | 617 |
| 中 | R12 | 同じ起動ファイルを同じパラメータで起動するジョブが複数ある | ほかに: /CDWH_DAILY/JN_D11_END/D11_020 | 22:00 |  | CDWH_MONTH_PURGE | M06_020 | 統計情報 | gather_stats | /cdwh/bin/gather_stats.sh |  | j | M06_010 | CDWH | /CDWH_MONTH_PURGE/JN_M06_PURGE/M06_020 | 04_cdwh_month_purge.ajs | 35 |
| 中 | R13 | ほかのユニットとの順序が定義されていない | JN_D07_DWH_ACC の中で、先行も後続も無い | 19:30 |  | CDWH_DAILY | D07_010 | 預金残高 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_DEPOSIT_BALANCE | j |  | CDWH | /CDWH_DAILY/JN_D07_DWH_ACC/D07_010 | 01_cdwh_daily.ajs | 388 |
| 中 | R13 | ほかのユニットとの順序が定義されていない | JN_D07_DWH_ACC の中で、先行も後続も無い | 19:30 |  | CDWH_DAILY | D07_020 | 入出金明細 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_DWH_DEPOSIT_TXN | j |  | CDWH | /CDWH_DAILY/JN_D07_DWH_ACC/D07_020 | 01_cdwh_daily.ajs | 401 |
| 中 | R13 | ほかのユニットとの順序が定義されていない | JN_D09_MRT_DAILY の中で、先行も後続も無い | 19:30 |  | CDWH_DAILY | D09_010 | 延滞集計 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_DELINQ_SUMMARY_D | j |  | CDWH | /CDWH_DAILY/JN_D09_MRT_DAILY/D09_010 | 01_cdwh_daily.ajs | 458 |
| 中 | R13 | ほかのユニットとの順序が定義されていない | JN_D09_MRT_DAILY の中で、先行も後続も無い | 19:30 |  | CDWH_DAILY | D09_030 | 督促対象 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_COLLECTION_LIST | j |  | CDWH | /CDWH_DAILY/JN_D09_MRT_DAILY/D09_030 | 01_cdwh_daily.ajs | 484 |
| 中 | R13 | ほかのユニットとの順序が定義されていない | JN_M03_MRT_MONTHLY の中で、先行も後続も無い | （スケジュールなし） |  | CDWH_MONTH_END | M03_010 | 延滞集計 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_DELINQ_SUMMARY_M | j |  | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY/M03_010 | 02_cdwh_month_end.ajs | 61 |
| 中 | R13 | ほかのユニットとの順序が定義されていない | JN_M03_MRT_MONTHLY の中で、先行も後続も無い | （スケジュールなし） |  | CDWH_MONTH_END | M03_020 | ポートフォリオ | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_LOAN_PORTFOLIO_M | j |  | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY/M03_020 | 02_cdwh_month_end.ajs | 74 |
| 中 | R13 | ほかのユニットとの順序が定義されていない | JN_M03_MRT_MONTHLY の中で、先行も後続も無い | （スケジュールなし） |  | CDWH_MONTH_END | M03_030 | 業種別与信 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_INDUSTRY_EXPOSURE | j |  | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY/M03_030 | 02_cdwh_month_end.ajs | 87 |
| 中 | R13 | ほかのユニットとの順序が定義されていない | JN_M03_MRT_MONTHLY の中で、先行も後続も無い | （スケジュールなし） |  | CDWH_MONTH_END | M03_040 | 大口与信 | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_LARGE_EXPOSURE | j |  | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY/M03_040 | 02_cdwh_month_end.ajs | 100 |
| 中 | R13 | ほかのユニットとの順序が定義されていない | JN_M03_MRT_MONTHLY の中で、先行も後続も無い | （スケジュールなし） |  | CDWH_MONTH_END | M03_050 | 店別KPI | run_plsql | /cdwh/bin/run_plsql.sh | PRC_MRT_BRANCH_KPI | j |  | CDWH | /CDWH_MONTH_END/JN_M03_MRT_MONTHLY/M03_050 | 02_cdwh_month_end.ajs | 113 |
| 低 | R16 | スケジュールを定義していない（sd=ud） | ルール 0 | （スケジュールなし） |  | CDWH_MONTH_END | CDWH_MONTH_END | 月次 月末処理（月末判定から起動） |  |  |  | n |  | CDWH | /CDWH_MONTH_END | 02_cdwh_month_end.ajs | 3 |
