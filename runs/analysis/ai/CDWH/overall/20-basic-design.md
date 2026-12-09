# CDWH 基本設計書

> もとにした文書: `01-inventory.md`、`packages/` の 15 のまとまりの設計書（`20-basic-design.md` を中心に、人の判断が要る所の番号は `overall/99-open-issues.md` の番号（B・U・D））、`overall/30-dataflow.md`。詳しい根拠は各文書にある。機能の中身（手順、業務の規則、項目）は個別の基本設計書の 3.x を指し、ここでは写さない。この文書が中心に書くのは、ジョブの順序、機能をまたぐデータの受け渡し、同じテーブルを触る機能どうしの関係、同時に動く可能性のあるジョブが同じテーブルを触る所である。
> 表記: 【事実】/【推測】/【不明】。【事実】の根拠は、個別の設計書が付けたソースの行か、この文書で直接確かめたソースの行（`ファイル名:行番号`）。製品の標準の動きは `product-behavior.md`・`jp1-unit-definition.md` の節を添える。

## 1. 機能の一覧

機能は、ジョブ 1 つ（同じシェル・同じ入口を引数だけ変えて呼ぶジョブは 1 つにまとめた）を 1 機能とし、ジョブの流れの順（`CDWH_DAILY` → `CDWH_MONTH_END` → `CDWH_MONTH_RPT` → `CDWH_MONTH_PURGE`）に通しの ID を付けた。どのジョブからも呼ばれない公開サブプログラムと入口は、最後に F51〜F62 として載せた（`stage-overall.md` の最後の段落）。個別の設計書を作らなかったシェルだけのジョブ（統計情報、受信ファイル退避、ログ削除、日次終了確認、異常通知）は、棚卸しの 3. を指す。

個別の設計書の欄の `3.x（Fn）` は、そのまとまりの `20-basic-design.md` の節と、そこでの機能 ID である。

| 機能 ID | 機能の名前 | 何をするか（1〜2 文） | ジョブ | 入口のサブプログラム | 個別の設計書（`packages/<まとまり>/`） |
|---|---|---|---|---|---|
| F01 | 処理日付更新 | 営業日カレンダーで処理日を翌営業日に進め、月末営業日には対象月を切り替える。シェルが作業フォルダを作る | `D01_010`（処理日更新） | `day_start.sh`（日次開始）→ `run_plsql.sh` → `PRC_SET_PROC_DATE`（処理日付更新）`NEXT` | `PKG_FILE_RECV_CHECK/` 3.1（F1） |
| F02 | 受信待ち | 群のフォルダの受信完了フラグ `*.end` が決まった数そろうまで、最大 180 分待つ（シェルだけ） | `D02_010`・`D03_010`・`D04_010`・`M02_010`（受信待ち） | `recv_wait.sh`（受信待ち） | `PKG_FILE_RECV_CHECK/` 3.4（F4） |
| F03 | 受信ファイル取込 | 顧客管理・融資システム・勘定系の受信ファイル 11 本を SQL*Loader で STG_ の 11 表に入れ、トレーラ件数を受信ファイル管理に記録する（シェルだけ） | `D02_020`・`D03_020`・`D04_020`（取込） | `load_cif.sh`（顧客ファイル取込）・`load_loan.sh`（融資ファイル取込）・`load_acc.sh`（勘定系ファイル取込） | `PKG_FILE_RECV_CHECK/` 3.5（F5） |
| F04 | 受信ファイル件数照合 | 群の受信ファイルごとにトレーラ件数と STG 表の取込件数を照合して結果を残し、1 件でも合わなければ異常で終わる | `D02_030`・`D03_030`・`D04_030`・`M02_030`（件数照合） | `PKG_FILE_RECV_CHECK.RUN`（入口） | `PKG_FILE_RECV_CHECK/` 3.2（F2） |
| F05 | 顧客履歴の反映 | 顧客基本（受信）と顧客（履歴）の今の版を比べ、属性が変わった顧客の版を閉じて新しい版を作る | `D05_010`（顧客履歴） | `PKG_DWH_CUSTOMER.RUN`（入口） | `PKG_DWH_CUSTOMER/` 3.1（F1） |
| F06 | 顧客連絡先の反映 | 顧客住所・連絡先（受信）で顧客連絡先を登録・更新し、受信に無い連絡先を消す | `D05_020`（顧客連絡先） | `PRC_DWH_CUSTOMER_CONTACT`（顧客連絡先統合） | `PKG_DWH_CUSTOMER/` 3.2（F2） |
| F07 | 与信グループの反映 | 与信グループ（受信）を与信グループ（履歴）に登録・更新する | `D05_030`（与信グループ） | `PRC_DWH_CREDIT_GROUP`（与信グループ統合） | `PKG_DWH_CUSTOMER/` 3.3（F3） |
| F08 | 貸出契約統合 | 当日の貸出契約（全件）を取扱店ごとに貸出契約へ反映し、店ごとに確定する | `D06_010`（貸出契約） | `PKG_DWH_LOAN_CONTRACT.RUN`（入口） | `PKG_DWH_LOAN_CONTRACT/` 3.1（F1） |
| F09 | 貸出残高日次反映 | 当日の貸出残高を作業表に作り、貸出残高日次の当日パーティションと入れ替える | `D06_020`（貸出残高） | `PRC_DWH_LOAN_BALANCE`（貸出残高日次反映） | `PKG_DWH_LOAN_CONTRACT/` 3.2（F2） |
| F10 | 返済実績蓄積 | 当日の返済実績を返済実績に追加する | `D06_030`（返済実績） | `PRC_DWH_REPAY_RESULT`（返済実績蓄積） | `PKG_DWH_LOAN_CONTRACT/` 3.3（F3） |
| F11 | 返済予定反映・未収額計算 | 当日の返済予定を反映し、返済実績の合計から回次ごとの入金済額・未収額・完済フラグを入れ直す | `D06_040`（返済予定・未収） | `PRC_DWH_REPAY_SCHEDULE`（返済予定反映・未収額計算） | `PKG_DWH_LOAN_CONTRACT/` 3.4（F4） |
| F12 | 担保統合 | 当日の担保（全件）を担保へ反映し、当日分に無い担保を消す | `D06_050`（担保） | `PRC_DWH_COLLATERAL`（担保統合） | `PKG_DWH_LOAN_CONTRACT/` 3.5（F5） |
| F13 | 保証統合 | 当日の保証（全件）を保証へ反映し、当日分に無い保証を消す | `D06_060`（保証） | `PRC_DWH_GUARANTEE`（保証統合） | `PKG_DWH_LOAN_CONTRACT/` 3.6（F6） |
| F14 | 預金残高日次反映 | 解約日の無い口座の預金残高を、預金残高日次の当日分として入れ直す | `D07_010`（預金残高） | `PRC_DWH_DEPOSIT_BALANCE`（預金残高日次反映） | `DWH_DEPOSIT/` 3.1（F1） |
| F15 | 入出金明細蓄積 | 当日分の入出金明細を蓄積する（同じキーは消してから入れる）。取引金額が数値でない明細はエラーログに記録する | `D07_020`（入出金明細） | `PRC_DWH_DEPOSIT_TXN`（入出金明細蓄積） | `DWH_DEPOSIT/` 3.2（F2） |
| F16 | 延滞状況日次の作成 | 処理日に延滞している実行中の貸出ごとに延滞日数・区分などを求め、延滞状況日次の当日分を作り直す | `D08_010`（延滞日数・区分） | `PKG_DELINQ_CALC.RUN`（入口） | `PKG_DELINQ_CALC/` 3.1（F1） |
| F17 | 延滞履歴の更新 | 延滞状況日次をもとに、延滞の発生の登録、継続の更新、解消の閉じを行う | `D08_020`（延滞履歴） | `PRC_DELINQ_HISTORY`（延滞履歴更新） | `PKG_DELINQ_CALC/` 3.2（F2） |
| F18 | 延滞集計（日次） | 当日の延滞状況を店・融資商品・延滞区分ごとに集計し、当日パーティションを作り直す | `D09_010`（延滞集計） | `PRC_MRT_DELINQ_SUMMARY_D`（延滞集計（日次）） | `MRT_DAILY/` 3.1（F1） |
| F19 | 顧客別与信残高集計 | 貸出のある顧客ごとに貸出・預金・相殺後残高・最大延滞日数を求め、表を作り直す | `D09_020`（顧客別与信） | `PRC_MRT_CUSTOMER_EXPOSURE`（顧客別与信残高集計） | `MRT_DAILY/` 3.2（F2） |
| F20 | 督促対象抽出 | 当日の延滞状況の全件に督促段階・引落口座・口座残高を付け、表を作り直す | `D09_030`（督促対象） | `PRC_MRT_COLLECTION_LIST`（督促対象抽出） | `MRT_DAILY/` 3.3（F3） |
| F21 | 分析用顧客の作成（マスク） | 新しい顧客に仮名キーを払い出し、仮名キーと年齢帯にした分析用顧客を作り直す | `D09_040`（分析用顧客） | `PRC_MRT_ANALYTICS_MASK`（分析用顧客の作成（マスク）） | `MRT_DAILY/` 3.4（F4） |
| F22 | 延滞先日報作成 | 処理日に延滞している貸出ごとに氏名・連絡先・商品名・残高を付け、延滞先日報の当日分を作り直す | `D10_010`（延滞先日報） | `PRC_RPT_DELINQ_DAILY_LIST`（延滞先日報作成） | `RPT_DAILY/` 3.1（F1） |
| F23 | 督促リスト作成 | 督促対象に氏名・連絡先を付け、死亡・解散の顧客を除いて督促リストの当日分を作り直す | `D10_020`（督促リスト） | `PRC_RPT_COLLECTION_NOTICE`（督促リスト作成） | `RPT_DAILY/` 3.2（F2） |
| F24 | ファイル書き出し | 種類（`DAILY`・`MONTHLY_REG`・`MONTHLY_MGMT`）に応じて `RPT_` の表を CSV に書き、送るファイルを送信ファイル管理に未送信で登録する。日次では延滞先一覧を共有フォルダにも書く | `D10_030`・`M04_060`・`M05_020`（書き出し） | `PKG_FILE_EXPORT.RUN`（入口） | `PKG_FILE_EXPORT/` 3.1（F1） |
| F25 | 送信ファイル確認 | 書いたファイルの行数（見出しを除く）と送信ファイル管理の件数を照合する（シェルだけ） | `D10_040`・`M04_070`（件数確認） | `send_verify.sh`（送信ファイル確認） | `PKG_FILE_EXPORT/` 3.2（S1） |
| F26 | ファイル送信 | 未送信のファイルを HULFT（ファイル転送の製品）で送り、送信結果を記録する（シェルだけ） | `D10_050`・`M04_080`・`M05_030`（送信） | `send_file.sh`（ファイル送信） | `PKG_FILE_EXPORT/` 3.3（S2） |
| F27 | 月末判定 | 月末処理日フラグが `'1'` なら `CDWH_MONTH_END` を JP1/AJS3 に実行登録する（シェルだけ） | `D11_010`（月末判定） | `month_check.sh`（月末判定） | `LOAN_MONTH_END/` 3.0（F0） |
| F28 | 統計情報取得 | スキーマ `CDWH` の古くなった統計情報を取り直す（シェルだけ） | `D11_020`・`M06_020`（統計情報） | `gather_stats.sh`（統計情報取得） | 無し（棚卸しの 3.） |
| F29 | 受信ファイル退避 | cif・loan・acc の受信ファイルを圧縮して退避フォルダに移し、元と受信完了フラグを消す。古い退避フォルダを消す（シェルだけ） | `D11_030`（受信ファイル退避） | `archive_recv.sh`（受信ファイル退避） | 無し（棚卸しの 3.） |
| F30 | ログ削除 | `/cdwh/log` の 90 日を超えたファイルを消す（シェルだけ） | `D11_040`（ログ削除） | `purge_log.sh`（ログ削除） | 無し（棚卸しの 3.） |
| F31 | 日次終了確認 | 処理日の実行管理に正常（`N`）でない行があれば通知して異常で終わる（シェルだけ） | `D11_050`（日次終了確認） | `day_end.sh`（日次終了） | 無し（棚卸しの 3.） |
| F32 | 異常通知 | ネストジョブネットの異常を運用監視に通知する（シェルだけ） | `R_` の 17 ユニット（`ty=rj`、異常通知） | `notify.sh`（異常通知） | 無し（棚卸しの 3.） |
| F33 | 貸出月末残高確定 | 月末営業日の貸出残高に属性を付け、貸出月末残高の対象月に入れ直す | `M01_010`（貸出月末残高） | `PRC_LOAN_MONTH_END`（貸出月末残高確定） | `LOAN_MONTH_END/` 3.1（F1） |
| F34 | 保全配分 | 対象月の債権額に担保の処分可能見込額、残りに保証会社の保証を充て、保全配分（月次）の対象月に入れ直す | `M01_020`（保全配分） | `PRC_COLLATERAL_ALLOC`（保全配分） | `LOAN_MONTH_END/` 3.2（F2） |
| F35 | 延滞集計（月次） | 月末の延滞と当月の延滞の発生・解消を、店・商品・延滞区分ごとに数える | `M03_010`（延滞集計） | `PRC_MRT_DELINQ_SUMMARY_M`（延滞集計（月次）） | `MRT_MONTHLY/` 3.1（F1） |
| F36 | 貸出ポートフォリオ集計 | 月末残高を店・商品・法人個人別に集計し、加重平均金利と当月新規実行額を求める | `M03_020`（ポートフォリオ） | `PRC_MRT_LOAN_PORTFOLIO_M`（貸出ポートフォリオ集計） | `MRT_MONTHLY/` 3.2（F2） |
| F37 | 業種別与信集計 | 月末残高を報告用業種区分・法人個人別に集計する | `M03_030`（業種別与信） | `PRC_MRT_INDUSTRY_EXPOSURE`（業種別与信集計） | `MRT_MONTHLY/` 3.3（F3） |
| F38 | 大口与信集計 | 与信グループごとに与信額と自己資本に対する比率を求める | `M03_040`（大口与信） | `PRC_MRT_LARGE_EXPOSURE`（大口与信集計） | `MRT_MONTHLY/` 3.4（F4） |
| F39 | 店別KPI集計 | 店ごとの貸出・延滞・新規実行・預金の指標を集計する | `M03_050`（店別KPI） | `PRC_MRT_BRANCH_KPI`（店別KPI集計） | `MRT_MONTHLY/` 3.5（F5） |
| F40 | 自己査定結果取込 | 自己査定結果（CSV）の行数を記録し、外部表から対象月の正しい行だけを入れ替えで取り込む | `M02_020`（自己査定取込） | `load_sin.sh`（自己査定ファイル取込）→ `run_plsql.sh` → `PRC_STG_SIN_RATING_LOAD`（自己査定結果取込） | `PKG_FILE_RECV_CHECK/` 3.3（F3） |
| F41 | 債務者区分判定 | 月末残高にいる顧客ごとに、自己査定 → 前月 → 正常先の順で区分を決めて補正し、債務者区分（月次）を作る | `M02_040`（債務者区分） | `PKG_OBLIGOR_RATING.RUN`（入口） | `PKG_OBLIGOR_RATING/` 3.1（F1） |
| F42 | 引当基礎集計 | 債務者ごとに債権額・保全額・未保全額を集め、引当額を求める | `M02_050`（引当基礎） | `PKG_MRT_PROVISION_BASE.RUN`（入口） | `PKG_OBLIGOR_RATING/` 3.2（F2） |
| F43 | 債務者区分遷移集計 | 前月と当月の区分の組み合わせごとに先数と債権額を数える | `M02_060`（区分遷移） | `PRC_MRT_OBLIGOR_MIGRATION`（債務者区分遷移集計） | `PKG_OBLIGOR_RATING/` 3.3（F3） |
| F44 | リスク管理債権作成（当局向け） | 対象月の貸出を 5 つの債権に分け、法人個人別と合計の金額を作る | `M04_010`（リスク管理債権） | `PKG_RPT_RISK_LOAN.RUN`（入口） | `PKG_RPT_RISK_LOAN/` 3.1（F1） |
| F45 | 自己査定集計作成（当局向け） | 引当基礎集計を債務者区分ごとにまとめる | `M04_020`（自己査定集計） | `PRC_RPT_SELF_ASSESS`（自己査定集計作成（当局向け）） | `PKG_RPT_RISK_LOAN/` 3.2（F2） |
| F46 | 大口信用供与等作成（当局向け） | 大口与信月次から報告基準以上のグループを抜き出す | `M04_030`（大口信用供与等） | `PRC_RPT_LARGE_EXPOSURE`（大口信用供与等作成（当局向け）） | `PKG_RPT_RISK_LOAN/` 3.3（F3） |
| F47 | 業種別貸出金作成（当局向け） | 業種別与信月次を報告用業種区分ごとにまとめ、百万円単位にする | `M04_040`（業種別貸出金） | `PRC_RPT_INDUSTRY_LOAN`（業種別貸出金作成（当局向け）） | `PKG_RPT_RISK_LOAN/` 3.4（F4） |
| F48 | 引当金算定基礎作成 | 引当基礎集計を債務者区分ごとにまとめ、月末日に有効な引当率を付ける | `M04_050`（引当金算定基礎） | `PRC_RPT_PROVISION`（引当金算定基礎作成） | `PKG_RPT_RISK_LOAN/` 3.5（F5） |
| F49 | 経営会議月報作成 | 主要指標の当月値を月次の集計表から求め、前月・前年同月の値と並べて作り直す | `M05_010`（経営会議月報） | `PRC_RPT_MGMT_MONTHLY`（経営会議月報作成） | `RPT_MGMT_MONTHLY/` 3.1（F1） |
| F50 | 保存期間切れ削除（月次） | `CTL_PARAM` の群 `PURGE` に登録された表ごとに、保存期間切れのパーティションを消す | `M06_010`（パーティション削除） | `PRC_PURGE_HISTORY`（保存期間切れ削除） | `PKG_PARTITION_UTIL/` 3.5（F5） |
| F51 | 処理日の取得 | `CTL_PROC_DATE` の処理日を返す | （どのジョブからも呼ばれない）。プログラム 40 ファイルの部品 | `PKG_CTL_COMMON.GET_PROC_DATE`（処理日） | `PKG_CTL_COMMON/` 3.1（F1） |
| F52 | 月次の対象月の取得 | `CTL_PROC_DATE` の対象月を返す | （どのジョブからも呼ばれない）。18 ファイルの部品 | `PKG_CTL_COMMON.GET_PROC_MONTH`（月次の対象月） | `PKG_CTL_COMMON/` 3.2（F2） |
| F53 | パラメータの取得 | `CTL_PARAM` から群とキーで値を返す | （どのジョブからも呼ばれない）。F20・F38・F46 の部品 | `PKG_CTL_COMMON.GET_PARAM`（パラメータ） | `PKG_CTL_COMMON/` 3.3（F3） |
| F54 | 実行開始の記録 | `CTL_JOB_RUN` に状態 `R` の行を足し、実行 ID を返す（自律トランザクション。失敗しても NULL を返して止めない） | （どのジョブからも呼ばれない）。プログラム 40 ファイルの部品 | `PKG_CTL_COMMON.START_RUN`（実行開始） | `PKG_CTL_COMMON/` 3.4（F4） |
| F55 | 正常終了の記録 | 実行の行を状態 `N` にし、件数を入れる | （どのジョブからも呼ばれない）。同上 | `PKG_CTL_COMMON.END_RUN`（正常終了） | `PKG_CTL_COMMON/` 3.5（F5） |
| F56 | 異常終了の記録 | 実行の行を状態 `E` にし、F57 でエラーログにも残す | （どのジョブからも呼ばれない）。各プログラムの例外部 | `PKG_CTL_COMMON.FAIL_RUN`（異常終了（エラーログにも残す）） | `PKG_CTL_COMMON/` 3.6（F6） |
| F57 | エラーログの記録 | `CTL_ERROR_LOG` とログファイル `cdwh_<処理日>.log` に 1 行ずつ書く | （どのジョブからも呼ばれない）。F56 と 20 ファイルの部品 | `PKG_CTL_COMMON.LOG_ERROR`（エラーログ（表とログファイルの両方に書く）） | `PKG_CTL_COMMON/` 3.7（F7） |
| F58 | パーティションの確保 | 表・日付のパーティションを `LOCK TABLE ... PARTITION FOR` で作らせる【推測】 | （どのジョブからも呼ばれない）。8 本の部品。運用ロールが手で呼べる | `PKG_PARTITION_UTIL.ENSURE_PARTITION`（パーティションの確保） | `PKG_PARTITION_UTIL/` 3.1（F1） |
| F59 | パーティションの切り捨て | 表・日付のパーティションの行を全部消す | （どのジョブからも呼ばれない）。7 本の部品。運用ロールが手で呼べる | `PKG_PARTITION_UTIL.TRUNCATE_FOR`（パーティションの切り捨て） | `PKG_PARTITION_UTIL/` 3.2（F2） |
| F60 | パーティションの交換 | 表・日付のパーティションと作業表の中身を入れ替える | （どのジョブからも呼ばれない）。F09 の部品。運用ロールが手で呼べる | `PKG_PARTITION_UTIL.EXCHANGE_FOR`（パーティションの交換） | `PKG_PARTITION_UTIL/` 3.3（F3） |
| F61 | 保存期間切れパーティションの削除 | 1 つの表の、下限日より前のパーティションを切り捨ててから削除する | （どのジョブからも呼ばれない）。F50 の部品。運用ロールが手で呼べる | `PKG_PARTITION_UTIL.TRUNCATE_OLD`（保存期間切れパーティションの削除） | `PKG_PARTITION_UTIL/` 3.4（F4） |
| F62 | 処理日付の手修正 | 引数の日を処理日にする（見出しは「障害時の手修正用」） | （どのジョブからも呼ばれない） | `PRC_SET_PROC_DATE`（処理日付更新）の `p_mode='SET'` | `PKG_FILE_RECV_CHECK/` 3.1（F1） |

- 機能の数は 62（ジョブから呼ばれるもの F01〜F50 の 50、どのジョブからも呼ばれないもの F51〜F62 の 12）。F51〜F61 は公開サブプログラム 11 本（`PKG_CTL_COMMON` 7、`PKG_PARTITION_UTIL` 4）、F62 は単独プロシージャの別の入口である。ジョブから呼ばれる公開サブプログラム（`RUN` 8 本）と単独プロシージャ 31 本は F01〜F50 に入っている。
- F51〜F61 はジョブからは直接呼ばれず、ほかの機能の中で部品として呼ばれる。運用ロール `ROLE_CDWH_OPS` に `PKG_PARTITION_UTIL` の実行権限があり（`plsql/99_grant_exec.sql:63-65`）、F58〜F61 は手作業で直接流せる。手作業のときにジョブとぶつかる所は 4.4 の (c) に書く。

## 2. ジョブの流れ

### 2.1 ジョブフロー図

ルートジョブネットごとに 1 枚。箱の中の `Fnn` は 1. の機能 ID。`R_` で始まるユニット（`ty=rj`、異常通知）は、先行のネストジョブネットが異常で終わったときだけ動くと考えられる【推測】（`ty=rj` は参考資料に無い。棚卸しの 2.）ので、点線でつなぐ。`ar=` で結ばれていないジョブは同時に動く可能性がある（`jp1-unit-definition.md` の「ジョブネットのパラメーター」）。

`CDWH_DAILY`（日次バッチ 融資・延滞管理。19:30 開始）:

```mermaid
flowchart LR
  subgraph D01["JN_D01_START<br/>日次開始"]
    J_D01_010["D01_010 処理日更新<br/>F01"]
  end
  subgraph D02["JN_D02_RECV_CIF<br/>顧客ファイル受信・取込（20:30）"]
    J_D02_010["D02_010 受信待ち<br/>F02"] --> J_D02_020["D02_020 取込<br/>F03"] --> J_D02_030["D02_030 件数照合<br/>F04"]
  end
  subgraph D03["JN_D03_RECV_LOAN<br/>融資ファイル受信・取込（21:00）"]
    J_D03_010["D03_010 受信待ち<br/>F02"] --> J_D03_020["D03_020 取込<br/>F03"] --> J_D03_030["D03_030 件数照合<br/>F04"]
  end
  subgraph D04["JN_D04_RECV_ACC<br/>勘定系ファイル受信・取込（21:30）"]
    J_D04_010["D04_010 受信待ち<br/>F02"] --> J_D04_020["D04_020 取込<br/>F03"] --> J_D04_030["D04_030 件数照合<br/>F04"]
  end
  subgraph D05["JN_D05_DWH_CUST<br/>顧客統合"]
    J_D05_010["D05_010 顧客履歴<br/>F05"] --> J_D05_020["D05_020 顧客連絡先<br/>F06"]
    J_D05_010 --> J_D05_030["D05_030 与信グループ<br/>F07"]
  end
  subgraph D06["JN_D06_DWH_LOAN<br/>融資統合"]
    J_D06_010["D06_010 貸出契約<br/>F08"] --> J_D06_020["D06_020 貸出残高<br/>F09"]
    J_D06_010 --> J_D06_030["D06_030 返済実績<br/>F10"] --> J_D06_040["D06_040 返済予定・未収<br/>F11"]
    J_D06_010 --> J_D06_050["D06_050 担保<br/>F12"]
    J_D06_010 --> J_D06_060["D06_060 保証<br/>F13"]
  end
  subgraph D07["JN_D07_DWH_ACC<br/>預金統合"]
    J_D07_010["D07_010 預金残高<br/>F14"]
    J_D07_020["D07_020 入出金明細<br/>F15"]
  end
  subgraph D08["JN_D08_DELINQ<br/>延滞計算"]
    J_D08_010["D08_010 延滞日数・区分<br/>F16"] --> J_D08_020["D08_020 延滞履歴<br/>F17"]
  end
  subgraph D09["JN_D09_MRT_DAILY<br/>日次集計"]
    J_D09_010["D09_010 延滞集計<br/>F18"]
    J_D09_020["D09_020 顧客別与信<br/>F19"] --> J_D09_040["D09_040 分析用顧客<br/>F21"]
    J_D09_030["D09_030 督促対象<br/>F20"]
  end
  subgraph D10["JN_D10_RPT_DAILY<br/>日次帳票・送信"]
    J_D10_010["D10_010 延滞先日報<br/>F22"] --> J_D10_030["D10_030 書き出し<br/>F24"]
    J_D10_020["D10_020 督促リスト<br/>F23"] --> J_D10_030
    J_D10_030 --> J_D10_040["D10_040 件数確認<br/>F25"] --> J_D10_050["D10_050 送信<br/>F26"]
  end
  subgraph D11["JN_D11_END<br/>日次終了"]
    J_D11_010["D11_010 月末判定<br/>F27"] --> J_D11_020["D11_020 統計情報<br/>F28"]
    J_D11_010 --> J_D11_030["D11_030 受信ファイル退避<br/>F29"]
    J_D11_010 --> J_D11_040["D11_040 ログ削除<br/>F30"]
    J_D11_020 --> J_D11_050["D11_050 日次終了確認<br/>F31"]
    J_D11_030 --> J_D11_050
    J_D11_040 --> J_D11_050
  end
  D01 --> D02
  D01 --> D03
  D01 --> D04
  D02 --> D05
  D03 --> D06
  D05 --> D06
  D04 --> D07
  D05 --> D07
  D06 --> D08
  D07 --> D08
  D08 --> D09
  D09 --> D10
  D10 --> D11
  J_D11_010 -.->|"月末フラグ '1' の日に ajsentry で登録"| ME["CDWH_MONTH_END<br/>（次の図）"]
  D01 -.-> R01["R_JN_D01_START<br/>異常通知 F32"]
  D02 -.-> R02["R_JN_D02_RECV_CIF<br/>異常通知 F32"]
  D03 -.-> R03["R_JN_D03_RECV_LOAN<br/>異常通知 F32"]
  D04 -.-> R04["R_JN_D04_RECV_ACC<br/>異常通知 F32"]
  D05 -.-> R05["R_JN_D05_DWH_CUST<br/>異常通知 F32"]
  D06 -.-> R06["R_JN_D06_DWH_LOAN<br/>異常通知 F32"]
  D07 -.-> R07["R_JN_D07_DWH_ACC<br/>異常通知 F32"]
  D08 -.-> R08["R_JN_D08_DELINQ<br/>異常通知 F32"]
  D09 -.-> R09["R_JN_D09_MRT_DAILY<br/>異常通知 F32"]
  D10 -.-> R10["R_JN_D10_RPT_DAILY<br/>異常通知 F32"]
  D11 -.-> R11["R_JN_D11_END<br/>異常通知 F32"]
```

- 同時に動く可能性があるもの（`ar=` で結ばれていない）: `JN_D02`〜`JN_D04`（開始時刻は別々）、`JN_D06_DWH_LOAN` と `JN_D07_DWH_ACC`、`D05_020` と `D05_030`、`D06_020`・`D06_030`・`D06_050`・`D06_060`（`D06_040` は `D06_030` の後）、`D07_010` と `D07_020`、`D09_010`・`D09_020`・`D09_030`、`D10_010` と `D10_020`、`D11_020`・`D11_030`・`D11_040`（棚卸しの 2.1）。同時に動くジョブどうしが更新するテーブルは重ならない（4.4 の (b)）。
- 矢印は、ルートの直下 24 本（ネストジョブネットの間 13、`R_` への 11）とネストジョブネットの中 25 本で、棚卸しの 49 本と合う。`D11_010` から `CDWH_MONTH_END` への点線は `ar=` ではなく、シェルの `ajsentry -n` による登録である（`shell/month_check.sh:29-31`）。

`CDWH_MONTH_END`（月次 月末処理（月末判定から起動）。スケジュールなし）:

```mermaid
flowchart LR
  TRG["D11_010 月末判定 F27<br/>（CDWH_DAILY）"] -.->|"ajsentry -n で登録"| M01
  subgraph M01["JN_M01_MONTH_START<br/>月次開始（月末残高・保全）<br/>eun=/CDWH/CDWH_DAILY/JN_D11_END（意味は【不明】）"]
    J_M01_010["M01_010 貸出月末残高<br/>F33"] --> J_M01_020["M01_020 保全配分<br/>F34"]
  end
  subgraph M03["JN_M03_MRT_MONTHLY<br/>月次集計"]
    J_M03_010["M03_010 延滞集計<br/>F35"]
    J_M03_020["M03_020 ポートフォリオ<br/>F36"]
    J_M03_030["M03_030 業種別与信<br/>F37"]
    J_M03_040["M03_040 大口与信<br/>F38"]
    J_M03_050["M03_050 店別KPI<br/>F39"]
  end
  M01 --> M03
  M01 -.-> RM01["R_JN_M01_MONTH_START<br/>異常通知 F32"]
  M03 -.-> RM03["R_JN_M03_MRT_MONTHLY<br/>異常通知 F32"]
```

- `JN_M03_MRT_MONTHLY` の 5 ジョブは `ar=` が無く、同時に動く可能性がある。書く表は 5 つとも別である（`MRT_MONTHLY/` の 2.）。
- 矢印は 4 本（ルート 3、`JN_M01_MONTH_START` の中 1）で、棚卸しと合う。`eun=` は参考資料に無いパラメーターで、`JN_D11_END` の終わりを待つのかどうかは【不明】（引き継ぎ資料は待つとする。`docs/README.md`。引き継ぎ資料による）。待たないなら、`M01_010` は `D11_020`〜`D11_050` と同時に動く可能性がある（4.4 の (c)）。

`CDWH_MONTH_RPT`（月次 当局向け報告・経営月報。`sd=1,*3`、18:00）:

```mermaid
flowchart LR
  subgraph M02["JN_M02_RATING<br/>債務者区分・引当基礎（ルートの 18:00）"]
    J_M02_010["M02_010 受信待ち<br/>F02"] --> J_M02_020["M02_020 自己査定取込<br/>F40"] --> J_M02_030["M02_030 件数照合<br/>F04"] --> J_M02_040["M02_040 債務者区分<br/>F41"]
    J_M02_040 --> J_M02_050["M02_050 引当基礎<br/>F42"]
    J_M02_040 --> J_M02_060["M02_060 区分遷移<br/>F43"]
  end
  subgraph M04["JN_M04_RPT_REG<br/>当局向け報告作成・送信（21:00）"]
    J_M04_010["M04_010 リスク管理債権<br/>F44"] --> J_M04_060["M04_060 書き出し<br/>F24"]
    J_M04_020["M04_020 自己査定集計<br/>F45"] --> J_M04_060
    J_M04_030["M04_030 大口信用供与等<br/>F46"] --> J_M04_060
    J_M04_040["M04_040 業種別貸出金<br/>F47"] --> J_M04_060
    J_M04_050["M04_050 引当金算定基礎<br/>F48"] --> J_M04_060
    J_M04_060 --> J_M04_070["M04_070 件数確認<br/>F25"] --> J_M04_080["M04_080 送信<br/>F26"]
  end
  subgraph M05["JN_M05_RPT_MGMT<br/>経営月報作成・送信"]
    J_M05_010["M05_010 経営会議月報<br/>F49"] --> J_M05_020["M05_020 書き出し<br/>F24"] --> J_M05_030["M05_030 送信<br/>F26"]
  end
  M04 --> M05
  J_M02_040 -.-|"ar= なし。表のデータだけを前提にしている"| J_M04_010
  J_M02_050 -.-|"ar= なし。表のデータだけを前提にしている"| J_M04_020
  M02 -.-> RM02["R_JN_M02_RATING<br/>異常通知 F32"]
  M04 -.-> RM04["R_JN_M04_RPT_REG<br/>異常通知 F32"]
  M05 -.-> RM05["R_JN_M05_RPT_MGMT<br/>異常通知 F32"]
```

- `JN_M02_RATING` と `JN_M04_RPT_REG` は `ar=` で結ばれていない（`jobnet/CDWH_MONTH_RPT.txt:16-19`）。図の矢印の無い点線（`-.-`）は実行順序ではなく、`M04_010` が `M02_040` の、`M04_020`・`M04_050` が `M02_050` の作る表を読むことを示す（4.4 の (a)）。`M04_050` への線は図では省いた。
- 同時に動く可能性があるもの: `JN_M02_RATING` と `JN_M04_RPT_REG`、`M02_050` と `M02_060`、`M04_010`〜`M04_050`。
- 矢印（`ar=`）は 18 本（ルート 4、`JN_M02_RATING` の中 5、`JN_M04_RPT_REG` の中 7、`JN_M05_RPT_MGMT` の中 2）で、棚卸しと合う。点線 2 本は `ar=` ではない。

`CDWH_MONTH_PURGE`（月次 保存期間切れ削除。`sd=1,*5`、22:00）:

```mermaid
flowchart LR
  subgraph M06["JN_M06_PURGE<br/>保存期間切れ削除"]
    J_M06_010["M06_010 パーティション削除<br/>F50"] --> J_M06_020["M06_020 統計情報<br/>F28"]
  end
  M06 -.-> RM06["R_JN_M06_PURGE<br/>異常通知 F32"]
```

- 矢印は 2 本で、棚卸しと合う。4 つのルートジョブネットの間には `ar=` が無い。ルートどうしが同時に動く可能性は 4.4 の (c) に書く。

### 2.2 ジョブの一覧

63 ジョブと `ty=rj` の 17 ユニット、計 80 行（棚卸しの 2.2 から。印は棚卸しのとおり）。

- 実行ユーザーは全ユニット `cdwhbat`。ホストはルートの `ex="cdwh-bat01"` で、配下のユニットがルートの値を継ぐかは参考資料に無いので【推測】（棚卸しの 2.）。表では「`cdwhbat` / `cdwh-bat01`【推測】」と書く。
- 63 ジョブの終了判定は `jd=cod; wth=0; tho=4;` で、0 が正常、1〜4 が警告、5 以上が異常【事実】（`jp1-unit-definition.md` の「終了コードの判定」）。警告で後続が動くことは【推測】（同「終わり方と、後続・リカバリー・リトライ」）。`abr=`・`ha=` はどのジョブにも無い（`abr=` の省略は `n`、`ha=` は指定なし）。`etm=`（受信待ちは 200、ほかは 120）は参考資料に無く、意味は【不明】。
- 63 ジョブはすべて `env="JOB_ID=<ジョブ名>"` を持ち、`run_plsql.sh` がこれを PL/SQL の 1 番目の引数にする（棚卸しの 3.）。`ty=rj` の 17 ユニットには `env=` が無い。
- 「機能」は 1. の機能 ID。

| ジョブネット | ジョブ（機能） | 起動シェル | 実行ユーザー / ホスト | 先行ジョブ | 終了判定としきい値 |
|---|---|---|---|---|---|
| `JN_D01_START`（日次開始） | `D01_010`（処理日更新）F01 | `/cdwh/bin/day_start.sh` | `cdwhbat` / `cdwh-bat01`【推測】 | なし（`CDWH_DAILY` の最初） | jd=cod、wth=0、tho=4 |
| `JN_D02_RECV_CIF`（顧客ファイル受信・取込） | `D02_010`（受信待ち）F02 | `/cdwh/bin/recv_wait.sh` `CIF` | 同上 | なし（ジョブネットの先行は `JN_D01_START`） | jd=cod、wth=0、tho=4 |
| 同上 | `D02_020`（取込）F03 | `/cdwh/bin/load_cif.sh` | 同上 | `D02_010` | jd=cod、wth=0、tho=4 |
| 同上 | `D02_030`（件数照合）F04 | `/cdwh/bin/run_plsql.sh` `PKG_FILE_RECV_CHECK CIF` | 同上 | `D02_020` | jd=cod、wth=0、tho=4 |
| `JN_D03_RECV_LOAN`（融資ファイル受信・取込） | `D03_010`（受信待ち）F02 | `/cdwh/bin/recv_wait.sh` `LOAN` | 同上 | なし（ジョブネットの先行は `JN_D01_START`） | jd=cod、wth=0、tho=4 |
| 同上 | `D03_020`（取込）F03 | `/cdwh/bin/load_loan.sh` | 同上 | `D03_010` | jd=cod、wth=0、tho=4 |
| 同上 | `D03_030`（件数照合）F04 | `/cdwh/bin/run_plsql.sh` `PKG_FILE_RECV_CHECK LOAN` | 同上 | `D03_020` | jd=cod、wth=0、tho=4 |
| `JN_D04_RECV_ACC`（勘定系ファイル受信・取込） | `D04_010`（受信待ち）F02 | `/cdwh/bin/recv_wait.sh` `ACC` | 同上 | なし（ジョブネットの先行は `JN_D01_START`） | jd=cod、wth=0、tho=4 |
| 同上 | `D04_020`（取込）F03 | `/cdwh/bin/load_acc.sh` | 同上 | `D04_010` | jd=cod、wth=0、tho=4 |
| 同上 | `D04_030`（件数照合）F04 | `/cdwh/bin/run_plsql.sh` `PKG_FILE_RECV_CHECK ACC` | 同上 | `D04_020` | jd=cod、wth=0、tho=4 |
| `JN_D05_DWH_CUST`（顧客統合） | `D05_010`（顧客履歴）F05 | `/cdwh/bin/run_plsql.sh` `PKG_DWH_CUSTOMER` | 同上 | なし（ジョブネットの先行は `JN_D02_RECV_CIF`） | jd=cod、wth=0、tho=4 |
| 同上 | `D05_020`（顧客連絡先）F06 | `/cdwh/bin/run_plsql.sh` `PRC_DWH_CUSTOMER_CONTACT` | 同上 | `D05_010` | jd=cod、wth=0、tho=4 |
| 同上 | `D05_030`（与信グループ）F07 | `/cdwh/bin/run_plsql.sh` `PRC_DWH_CREDIT_GROUP` | 同上 | `D05_010` | jd=cod、wth=0、tho=4 |
| `JN_D06_DWH_LOAN`（融資統合） | `D06_010`（貸出契約）F08 | `/cdwh/bin/run_plsql.sh` `PKG_DWH_LOAN_CONTRACT` | 同上 | なし（ジョブネットの先行は `JN_D03_RECV_LOAN`・`JN_D05_DWH_CUST`） | jd=cod、wth=0、tho=4 |
| 同上 | `D06_020`（貸出残高）F09 | `/cdwh/bin/run_plsql.sh` `PRC_DWH_LOAN_BALANCE` | 同上 | `D06_010` | jd=cod、wth=0、tho=4 |
| 同上 | `D06_030`（返済実績）F10 | `/cdwh/bin/run_plsql.sh` `PRC_DWH_REPAY_RESULT` | 同上 | `D06_010` | jd=cod、wth=0、tho=4 |
| 同上 | `D06_040`（返済予定・未収）F11 | `/cdwh/bin/run_plsql.sh` `PRC_DWH_REPAY_SCHEDULE` | 同上 | `D06_030` | jd=cod、wth=0、tho=4 |
| 同上 | `D06_050`（担保）F12 | `/cdwh/bin/run_plsql.sh` `PRC_DWH_COLLATERAL` | 同上 | `D06_010` | jd=cod、wth=0、tho=4 |
| 同上 | `D06_060`（保証）F13 | `/cdwh/bin/run_plsql.sh` `PRC_DWH_GUARANTEE` | 同上 | `D06_010` | jd=cod、wth=0、tho=4 |
| `JN_D07_DWH_ACC`（預金統合） | `D07_010`（預金残高）F14 | `/cdwh/bin/run_plsql.sh` `PRC_DWH_DEPOSIT_BALANCE` | 同上 | なし（ジョブネットの先行は `JN_D04_RECV_ACC`・`JN_D05_DWH_CUST`） | jd=cod、wth=0、tho=4 |
| 同上 | `D07_020`（入出金明細）F15 | `/cdwh/bin/run_plsql.sh` `PRC_DWH_DEPOSIT_TXN` | 同上 | なし（同上） | jd=cod、wth=0、tho=4 |
| `JN_D08_DELINQ`（延滞計算） | `D08_010`（延滞日数・区分）F16 | `/cdwh/bin/run_plsql.sh` `PKG_DELINQ_CALC` | 同上 | なし（ジョブネットの先行は `JN_D06_DWH_LOAN`・`JN_D07_DWH_ACC`） | jd=cod、wth=0、tho=4 |
| 同上 | `D08_020`（延滞履歴）F17 | `/cdwh/bin/run_plsql.sh` `PRC_DELINQ_HISTORY` | 同上 | `D08_010` | jd=cod、wth=0、tho=4 |
| `JN_D09_MRT_DAILY`（日次集計） | `D09_010`（延滞集計）F18 | `/cdwh/bin/run_plsql.sh` `PRC_MRT_DELINQ_SUMMARY_D` | 同上 | なし（ジョブネットの先行は `JN_D08_DELINQ`） | jd=cod、wth=0、tho=4 |
| 同上 | `D09_020`（顧客別与信）F19 | `/cdwh/bin/run_plsql.sh` `PRC_MRT_CUSTOMER_EXPOSURE` | 同上 | なし（同上） | jd=cod、wth=0、tho=4 |
| 同上 | `D09_030`（督促対象）F20 | `/cdwh/bin/run_plsql.sh` `PRC_MRT_COLLECTION_LIST` | 同上 | なし（同上） | jd=cod、wth=0、tho=4 |
| 同上 | `D09_040`（分析用顧客）F21 | `/cdwh/bin/run_plsql.sh` `PRC_MRT_ANALYTICS_MASK` | 同上 | `D09_020` | jd=cod、wth=0、tho=4 |
| `JN_D10_RPT_DAILY`（日次帳票・送信） | `D10_010`（延滞先日報）F22 | `/cdwh/bin/run_plsql.sh` `PRC_RPT_DELINQ_DAILY_LIST` | 同上 | なし（ジョブネットの先行は `JN_D09_MRT_DAILY`） | jd=cod、wth=0、tho=4 |
| 同上 | `D10_020`（督促リスト）F23 | `/cdwh/bin/run_plsql.sh` `PRC_RPT_COLLECTION_NOTICE` | 同上 | なし（同上） | jd=cod、wth=0、tho=4 |
| 同上 | `D10_030`（書き出し）F24 | `/cdwh/bin/run_plsql.sh` `PKG_FILE_EXPORT DAILY` | 同上 | `D10_010`、`D10_020` | jd=cod、wth=0、tho=4 |
| 同上 | `D10_040`（件数確認）F25 | `/cdwh/bin/send_verify.sh` `DAILY` | 同上 | `D10_030` | jd=cod、wth=0、tho=4 |
| 同上 | `D10_050`（送信）F26 | `/cdwh/bin/send_file.sh` `DAILY` | 同上 | `D10_040` | jd=cod、wth=0、tho=4 |
| `JN_D11_END`（日次終了） | `D11_010`（月末判定）F27 | `/cdwh/bin/month_check.sh` | 同上 | なし（ジョブネットの先行は `JN_D10_RPT_DAILY`） | jd=cod、wth=0、tho=4 |
| 同上 | `D11_020`（統計情報）F28 | `/cdwh/bin/gather_stats.sh` | 同上 | `D11_010` | jd=cod、wth=0、tho=4 |
| 同上 | `D11_030`（受信ファイル退避）F29 | `/cdwh/bin/archive_recv.sh` | 同上 | `D11_010` | jd=cod、wth=0、tho=4 |
| 同上 | `D11_040`（ログ削除）F30 | `/cdwh/bin/purge_log.sh` | 同上 | `D11_010` | jd=cod、wth=0、tho=4 |
| 同上 | `D11_050`（日次終了確認）F31 | `/cdwh/bin/day_end.sh` | 同上 | `D11_020`、`D11_030`、`D11_040` | jd=cod、wth=0、tho=4 |
| `CDWH_DAILY` | `R_JN_D01_START`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_D01_START` | 同上 | `JN_D01_START` | 指定なし（`ty=rj` は参考資料に無く【不明】） |
| `CDWH_DAILY` | `R_JN_D02_RECV_CIF`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_D02_RECV_CIF` | 同上 | `JN_D02_RECV_CIF` | 同上 |
| `CDWH_DAILY` | `R_JN_D03_RECV_LOAN`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_D03_RECV_LOAN` | 同上 | `JN_D03_RECV_LOAN` | 同上 |
| `CDWH_DAILY` | `R_JN_D04_RECV_ACC`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_D04_RECV_ACC` | 同上 | `JN_D04_RECV_ACC` | 同上 |
| `CDWH_DAILY` | `R_JN_D05_DWH_CUST`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_D05_DWH_CUST` | 同上 | `JN_D05_DWH_CUST` | 同上 |
| `CDWH_DAILY` | `R_JN_D06_DWH_LOAN`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_D06_DWH_LOAN` | 同上 | `JN_D06_DWH_LOAN` | 同上 |
| `CDWH_DAILY` | `R_JN_D07_DWH_ACC`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_D07_DWH_ACC` | 同上 | `JN_D07_DWH_ACC` | 同上 |
| `CDWH_DAILY` | `R_JN_D08_DELINQ`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_D08_DELINQ` | 同上 | `JN_D08_DELINQ` | 同上 |
| `CDWH_DAILY` | `R_JN_D09_MRT_DAILY`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_D09_MRT_DAILY` | 同上 | `JN_D09_MRT_DAILY` | 同上 |
| `CDWH_DAILY` | `R_JN_D10_RPT_DAILY`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_D10_RPT_DAILY` | 同上 | `JN_D10_RPT_DAILY` | 同上 |
| `CDWH_DAILY` | `R_JN_D11_END`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_D11_END` | 同上 | `JN_D11_END` | 同上 |
| `JN_M01_MONTH_START`（月次開始（月末残高・保全）） | `M01_010`（貸出月末残高）F33 | `/cdwh/bin/run_plsql.sh` `PRC_LOAN_MONTH_END` | 同上 | なし（`CDWH_MONTH_END` の最初） | jd=cod、wth=0、tho=4 |
| 同上 | `M01_020`（保全配分）F34 | `/cdwh/bin/run_plsql.sh` `PRC_COLLATERAL_ALLOC` | 同上 | `M01_010` | jd=cod、wth=0、tho=4 |
| `JN_M03_MRT_MONTHLY`（月次集計） | `M03_010`（延滞集計）F35 | `/cdwh/bin/run_plsql.sh` `PRC_MRT_DELINQ_SUMMARY_M` | 同上 | なし（ジョブネットの先行は `JN_M01_MONTH_START`） | jd=cod、wth=0、tho=4 |
| 同上 | `M03_020`（ポートフォリオ）F36 | `/cdwh/bin/run_plsql.sh` `PRC_MRT_LOAN_PORTFOLIO_M` | 同上 | なし（同上） | jd=cod、wth=0、tho=4 |
| 同上 | `M03_030`（業種別与信）F37 | `/cdwh/bin/run_plsql.sh` `PRC_MRT_INDUSTRY_EXPOSURE` | 同上 | なし（同上） | jd=cod、wth=0、tho=4 |
| 同上 | `M03_040`（大口与信）F38 | `/cdwh/bin/run_plsql.sh` `PRC_MRT_LARGE_EXPOSURE` | 同上 | なし（同上） | jd=cod、wth=0、tho=4 |
| 同上 | `M03_050`（店別KPI）F39 | `/cdwh/bin/run_plsql.sh` `PRC_MRT_BRANCH_KPI` | 同上 | なし（同上） | jd=cod、wth=0、tho=4 |
| `CDWH_MONTH_END` | `R_JN_M01_MONTH_START`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_M01_MONTH_START` | 同上 | `JN_M01_MONTH_START` | 指定なし（`ty=rj` は参考資料に無く【不明】） |
| `CDWH_MONTH_END` | `R_JN_M03_MRT_MONTHLY`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_M03_MRT_MONTHLY` | 同上 | `JN_M03_MRT_MONTHLY` | 同上 |
| `JN_M02_RATING`（債務者区分・引当基礎） | `M02_010`（受信待ち）F02 | `/cdwh/bin/recv_wait.sh` `SIN` | 同上 | なし（ジョブネットにも先行が無い） | jd=cod、wth=0、tho=4 |
| 同上 | `M02_020`（自己査定取込）F40 | `/cdwh/bin/load_sin.sh` | 同上 | `M02_010` | jd=cod、wth=0、tho=4 |
| 同上 | `M02_030`（件数照合）F04 | `/cdwh/bin/run_plsql.sh` `PKG_FILE_RECV_CHECK SIN` | 同上 | `M02_020` | jd=cod、wth=0、tho=4 |
| 同上 | `M02_040`（債務者区分）F41 | `/cdwh/bin/run_plsql.sh` `PKG_OBLIGOR_RATING` | 同上 | `M02_030` | jd=cod、wth=0、tho=4 |
| 同上 | `M02_050`（引当基礎）F42 | `/cdwh/bin/run_plsql.sh` `PKG_MRT_PROVISION_BASE` | 同上 | `M02_040` | jd=cod、wth=0、tho=4 |
| 同上 | `M02_060`（区分遷移）F43 | `/cdwh/bin/run_plsql.sh` `PRC_MRT_OBLIGOR_MIGRATION` | 同上 | `M02_040` | jd=cod、wth=0、tho=4 |
| `JN_M04_RPT_REG`（当局向け報告作成・送信） | `M04_010`（リスク管理債権）F44 | `/cdwh/bin/run_plsql.sh` `PKG_RPT_RISK_LOAN` | 同上 | なし（ジョブネットにも先行が無い） | jd=cod、wth=0、tho=4 |
| 同上 | `M04_020`（自己査定集計）F45 | `/cdwh/bin/run_plsql.sh` `PRC_RPT_SELF_ASSESS` | 同上 | なし（同上） | jd=cod、wth=0、tho=4 |
| 同上 | `M04_030`（大口信用供与等）F46 | `/cdwh/bin/run_plsql.sh` `PRC_RPT_LARGE_EXPOSURE` | 同上 | なし（同上） | jd=cod、wth=0、tho=4 |
| 同上 | `M04_040`（業種別貸出金）F47 | `/cdwh/bin/run_plsql.sh` `PRC_RPT_INDUSTRY_LOAN` | 同上 | なし（同上） | jd=cod、wth=0、tho=4 |
| 同上 | `M04_050`（引当金算定基礎）F48 | `/cdwh/bin/run_plsql.sh` `PRC_RPT_PROVISION` | 同上 | なし（同上） | jd=cod、wth=0、tho=4 |
| 同上 | `M04_060`（書き出し）F24 | `/cdwh/bin/run_plsql.sh` `PKG_FILE_EXPORT MONTHLY_REG` | 同上 | `M04_010`、`M04_020`、`M04_030`、`M04_040`、`M04_050` | jd=cod、wth=0、tho=4 |
| 同上 | `M04_070`（件数確認）F25 | `/cdwh/bin/send_verify.sh` `MONTHLY_REG` | 同上 | `M04_060` | jd=cod、wth=0、tho=4 |
| 同上 | `M04_080`（送信）F26 | `/cdwh/bin/send_file.sh` `MONTHLY_REG` | 同上 | `M04_070` | jd=cod、wth=0、tho=4 |
| `JN_M05_RPT_MGMT`（経営月報作成・送信） | `M05_010`（経営会議月報）F49 | `/cdwh/bin/run_plsql.sh` `PRC_RPT_MGMT_MONTHLY` | 同上 | なし（ジョブネットの先行は `JN_M04_RPT_REG`） | jd=cod、wth=0、tho=4 |
| 同上 | `M05_020`（書き出し）F24 | `/cdwh/bin/run_plsql.sh` `PKG_FILE_EXPORT MONTHLY_MGMT` | 同上 | `M05_010` | jd=cod、wth=0、tho=4 |
| 同上 | `M05_030`（送信）F26 | `/cdwh/bin/send_file.sh` `MONTHLY_MGMT` | 同上 | `M05_020`（件数確認のジョブは無い） | jd=cod、wth=0、tho=4 |
| `CDWH_MONTH_RPT` | `R_JN_M02_RATING`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_M02_RATING` | 同上 | `JN_M02_RATING` | 指定なし（`ty=rj` は参考資料に無く【不明】） |
| `CDWH_MONTH_RPT` | `R_JN_M04_RPT_REG`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_M04_RPT_REG` | 同上 | `JN_M04_RPT_REG` | 同上 |
| `CDWH_MONTH_RPT` | `R_JN_M05_RPT_MGMT`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_M05_RPT_MGMT` | 同上 | `JN_M05_RPT_MGMT` | 同上 |
| `JN_M06_PURGE`（保存期間切れ削除） | `M06_010`（パーティション削除）F50 | `/cdwh/bin/run_plsql.sh` `PRC_PURGE_HISTORY` | 同上 | なし（`CDWH_MONTH_PURGE` の最初） | jd=cod、wth=0、tho=4 |
| 同上 | `M06_020`（統計情報）F28 | `/cdwh/bin/gather_stats.sh` | 同上 | `M06_010` | jd=cod、wth=0、tho=4 |
| `CDWH_MONTH_PURGE` | `R_JN_M06_PURGE`（異常通知）F32 | `/cdwh/bin/notify.sh` `JN_M06_PURGE` | 同上 | `JN_M06_PURGE` | 指定なし（`ty=rj` は参考資料に無く【不明】） |

（行の内訳: `CDWH_DAILY` 37 ジョブ＋`R_` 11、`CDWH_MONTH_END` 7＋2、`CDWH_MONTH_RPT` 17＋3、`CDWH_MONTH_PURGE` 2＋1。ジョブ 63、`ty=rj` 17、計 80。根拠の行は棚卸しの 2.2 の表）

### 2.3 スケジュール

| ジョブネット | 実行日 | 開始時刻 | 周期 | 処理日付の決まり方 |
|---|---|---|---|---|
| `CDWH_DAILY`（日次バッチ 融資・延滞管理） | `sd=1,en`（実行登録した日を実行日にする）。`sh=1,ca` の意味は参考資料に無く【不明】（休業日の扱いと考えられる） | 19:30 | 1 日ごと | 最初の `D01_010`（F01）が `CTL_PROC_DATE` の処理日を `MST_CALENDAR` の翌営業日に進める。月末営業日なら対象月 `PROC_MONTH` を当月の月初日にし、月末処理日フラグを `'1'` にする。以後のジョブはすべて `CTL_PROC_DATE` の値を使う（OS の日付は作業フォルダ以外に使わない【事実】。棚卸しの 2.3） |
| `JN_D02_RECV_CIF`（顧客ファイル受信・取込） | `sd=1,en`。`ln=1,1`・`de=n` は【不明】 | 20:30 | 1 日ごと | 同上（`CTL_PROC_DATE`） |
| `JN_D03_RECV_LOAN`（融資ファイル受信・取込） | 同上 | 21:00 | 1 日ごと | 同上 |
| `JN_D04_RECV_ACC`（勘定系ファイル受信・取込） | 同上 | 21:30 | 1 日ごと | 同上 |
| `CDWH_MONTH_END`（月次 月末処理（月末判定から起動）） | `sd=0,ud`（スケジュールを定義しない）。月末処理日フラグが `'1'` の日に `D11_010`（F27）が `ajsentry -n` で登録する（`shell/month_check.sh:19,29-31`） | 登録されたとき（`eun=` の意味は【不明】） | なし | 月末営業日の処理日のまま動く。対象月は F01 がその日の朝に切り替えた当月。F33 は処理日の月と対象月が違えば止まる（`LOAN_MONTH_END/` の 3.1） |
| `CDWH_MONTH_RPT`（月次 当局向け報告・経営月報） | `sd=1,*3`。`*3` の読み方は参考資料に無く【不明】（引き継ぎ資料は「第 3 運用日」） | 18:00 | 1 か月ごと | 対象月は `CTL_PROC_DATE.PROC_MONTH`（前の月末営業日に切り替わった月）。「第 3 運用日」と読むと前月が対象月になる【推測】（`PKG_OBLIGOR_RATING/` の 2.）。処理日は、同じ日の `CDWH_DAILY` の `D01_010`（19:30 以後）より前か後かで変わる（4.4 の (c)） |
| `JN_M04_RPT_REG`（当局向け報告作成・送信） | `sd=1,*3`。`ln=1,1`・`de=n` は【不明】 | 21:00 | 1 か月ごと | 同上 |
| `CDWH_MONTH_PURGE`（月次 保存期間切れ削除） | `sd=1,*5`（【不明】。引き継ぎ資料は「第 5 運用日」） | 22:00 | 1 か月ごと | F50 が処理日から保存期間を引いて下限日を決める。同じ日の `D01_010` が先に動いていれば、進めた後の処理日になる【推測】（U46） |

- ルール 8 つ（棚卸しの 2.3 と同じ）。カレンダー（ジョブグループ `/CDWH` の定義）は渡されていないので、実際の実行日は【不明】。
- 日次は 19:30 開始で、受信待ちの上限は 180 分（`shell/batch.env:46`）なので、日付をまたいで流れる可能性がある。処理の中の日付は `CTL_PROC_DATE` から取るので、日付をまたいでも処理日は変わらない（`PKG_CTL_COMMON/` の 3.1）。
- `CDWH_MONTH_RPT`（18:00）、`JN_M04_RPT_REG`（21:00）、`CDWH_MONTH_PURGE`（22:00）は、`CDWH_DAILY`（19:30）と同じ日に動く日があれば、時刻が重なる。どのルートジョブネットの間にも `ar=` は無い（4.4 の (c)）。


## 3. 機能ごとの説明

目的・処理の概要・主な業務の規則は、個別の基本設計書の節に書いてあるので写さない。ここでは、その機能を全体の流れに置いたときの起動・入力・出力と、ほかの機能との前後関係（前提と後続）だけを書く。入力・出力は物理名（論理名）。

### 3.1 F01 処理日付更新

- 目的・処理の概要・主な業務の規則: `packages/PKG_FILE_RECV_CHECK/20-basic-design.md` 3.1（F1）
- 起動: `D01_010`（`CDWH_DAILY` 19:30 の最初のジョブ）
- 入力: `CTL_PROC_DATE`（処理日付管理）、`MST_CALENDAR`（営業日カレンダー）
- 出力: `CTL_PROC_DATE`（処理日付管理）の処理日・対象月・月末処理日フラグ、作業フォルダ `/cdwh/work/<処理日>`
- 前提と後続: これ以降のすべての機能が、ここで進めた処理日・対象月を読む。月末処理日フラグは F27 が読む。同じ日に動いている `CDWH_MONTH_RPT`・`CDWH_MONTH_PURGE` にも、このときから新しい処理日が見える（4.4 の (c)）。確定の後にシェルで止まると処理日が進んだまま残るD1

### 3.2 F02 受信待ち

- 目的・処理の概要・主な業務の規則: `packages/PKG_FILE_RECV_CHECK/20-basic-design.md` 3.4（F4）
- 起動: `D02_010`（`CIF`、20:30）、`D03_010`（`LOAN`、21:00）、`D04_010`（`ACC`、21:30）、`M02_010`（`SIN`、`CDWH_MONTH_RPT` 18:00）
- 入力: 受信完了フラグ `*.end`（`/cdwh/recv/<群>/`）
- 出力: 無し（終了コードだけ）
- 前提と後続: 後続の F03・F40 はフラグがそろった後に動く。フラグは日付の付かない名前で、前の日のフラグが残っていると待たずに進むD3。フラグを消すのは F29（cif・loan・acc）と F40（sin）

### 3.3 F03 受信ファイル取込

- 目的・処理の概要・主な業務の規則: `packages/PKG_FILE_RECV_CHECK/20-basic-design.md` 3.5（F5）
- 起動: `D02_020`・`D03_020`・`D04_020`
- 入力: 受信ファイル 11 本（`/cdwh/recv/{cif,loan,acc}/*.dat`）、制御ファイル（渡されていない）、`CTL_PROC_DATE`（処理日付管理）
- 出力: `STG_CIF_*`・`STG_LN_*`・`STG_ACC_*`（受信の 11 表）、`CTL_FILE_RECV`（受信ファイル管理）
- 前提と後続: F02 の後。F04 がこの記録と STG 表の件数を照合する。STG 表を F05〜F15 が読む

### 3.4 F04 受信ファイル件数照合

- 目的・処理の概要・主な業務の規則: `packages/PKG_FILE_RECV_CHECK/20-basic-design.md` 3.2（F2）
- 起動: `D02_030`（`CIF`）、`D03_030`（`LOAN`）、`D04_030`（`ACC`）、`M02_030`（`SIN`）
- 入力: `CTL_FILE_RECV`（受信ファイル管理）、STG の 12 表（当日分の件数）、`CTL_PROC_DATE`（処理日付管理）
- 出力: `CTL_FILE_RECV`（受信ファイル管理）の照合結果
- 前提と後続: F03・F40 の後。正常で終われば、そのジョブネットを先行に持つ統合のジョブネット（`JN_D05`〜`JN_D07`）または `M02_040`（F41）が動く。`M02_030` は、F40 のシェルが記録した処理日とこの時点の処理日が同じであることを前提にしている（4.4 の (c) の 2）

### 3.5 F05 顧客履歴の反映

- 目的・処理の概要・主な業務の規則: `packages/PKG_DWH_CUSTOMER/20-basic-design.md` 3.1（F1）
- 起動: `D05_010`
- 入力: `STG_CIF_CUSTOMER`（顧客基本（受信））、`DWH_CUSTOMER`（顧客（履歴））
- 出力: `DWH_CUSTOMER`（顧客（履歴））
- 前提と後続: `JN_D02_RECV_CIF` の後。F06・F07 が後に動く。`DWH_CUSTOMER` は F21・F22・F23・F33 とビュー `V_CUSTOMER_MASKED` が読む

### 3.6 F06 顧客連絡先の反映

- 目的・処理の概要・主な業務の規則: `packages/PKG_DWH_CUSTOMER/20-basic-design.md` 3.2（F2）
- 起動: `D05_020`
- 入力: `STG_CIF_ADDRESS`（顧客住所・連絡先（受信））、`MST_CODE`（汎用コードマスタ）
- 出力: `DWH_CUSTOMER_CONTACT`（顧客連絡先）
- 前提と後続: F05 の後（F07 と同時に動く可能性がある）。`DWH_CUSTOMER_CONTACT` は F21・F22・F23 が読む。`PUBLIC` に `SELECT` が付与されているB5

### 3.7 F07 与信グループの反映

- 目的・処理の概要・主な業務の規則: `packages/PKG_DWH_CUSTOMER/20-basic-design.md` 3.3（F3）
- 起動: `D05_030`
- 入力: `STG_CIF_GROUP`（与信グループ（受信））
- 出力: `DWH_CREDIT_GROUP`（与信グループ（履歴））
- 前提と後続: F05 の後。`DWH_CREDIT_GROUP` は月次の F38・F46 が読む

### 3.8 F08 貸出契約統合

- 目的・処理の概要・主な業務の規則: `packages/PKG_DWH_LOAN_CONTRACT/20-basic-design.md` 3.1（F1）
- 起動: `D06_010`
- 入力: `STG_LN_CONTRACT`（貸出契約（受信））
- 出力: `DWH_LOAN_CONTRACT`（貸出契約）
- 前提と後続: `JN_D03_RECV_LOAN`・`JN_D05_DWH_CUST` の後。F09〜F13 が後に動く。`DWH_LOAN_CONTRACT` は F16・F17・F19・F33・F35・F36・F39 とビュー `V_LOAN_CURRENT` が読む。店ごとのエラーを捨てて正常で終わることがあり、後続はそれに気づかずに動くD6

### 3.9 F09 貸出残高日次反映

- 目的・処理の概要・主な業務の規則: `packages/PKG_DWH_LOAN_CONTRACT/20-basic-design.md` 3.2（F2）
- 起動: `D06_020`
- 入力: `STG_LN_BALANCE`（貸出残高（受信））
- 出力: `DWH_LOAN_BALANCE_WK`（貸出残高（交換用作業表））、`DWH_LOAN_BALANCE_DAILY`（貸出残高日次）の当日パーティション（F58・F60 を使う）
- 前提と後続: F08 の後。`DWH_LOAN_BALANCE_DAILY` は F18・F19・F22・F33 が読む

### 3.10 F10 返済実績蓄積

- 目的・処理の概要・主な業務の規則: `packages/PKG_DWH_LOAN_CONTRACT/20-basic-design.md` 3.3（F3）
- 起動: `D06_030`
- 入力: `STG_LN_REPAY_RESULT`（返済実績（受信））
- 出力: `DWH_REPAY_RESULT`（返済実績）
- 前提と後続: F08 の後、F11 の前。`DWH_REPAY_RESULT` は F11（入金済額の合計）と F20（引落口座）が読むので、流し直しで 2 重になると両方に効く（4.4 の (e)）D8

### 3.11 F11 返済予定反映・未収額計算

- 目的・処理の概要・主な業務の規則: `packages/PKG_DWH_LOAN_CONTRACT/20-basic-design.md` 3.4（F4）
- 起動: `D06_040`
- 入力: `STG_LN_REPAY_SCHED`（返済予定（受信））、`DWH_REPAY_RESULT`（返済実績）、`DWH_REPAY_SCHEDULE`（返済予定）
- 出力: `DWH_REPAY_SCHEDULE`（返済予定）
- 前提と後続: F10 の後。未収額を F16 が読み、延滞の判定に使う

### 3.12 F12 担保統合

- 目的・処理の概要・主な業務の規則: `packages/PKG_DWH_LOAN_CONTRACT/20-basic-design.md` 3.5（F5）
- 起動: `D06_050`
- 入力: `STG_LN_COLLATERAL`（担保（受信））
- 出力: `DWH_COLLATERAL`（担保）
- 前提と後続: F08 の後。`DWH_COLLATERAL` は月末の F34 が読む

### 3.13 F13 保証統合

- 目的・処理の概要・主な業務の規則: `packages/PKG_DWH_LOAN_CONTRACT/20-basic-design.md` 3.6（F6）
- 起動: `D06_060`
- 入力: `STG_LN_GUARANTEE`（保証（受信））
- 出力: `DWH_GUARANTEE`（保証）
- 前提と後続: F08 の後。`DWH_GUARANTEE` は月末の F34 が読む

### 3.14 F14 預金残高日次反映

- 目的・処理の概要・主な業務の規則: `packages/DWH_DEPOSIT/20-basic-design.md` 3.1（F1）
- 起動: `D07_010`
- 入力: `STG_ACC_BALANCE`（預金残高（受信））
- 出力: `DWH_DEPOSIT_BALANCE`（預金残高日次）の当日パーティション
- 前提と後続: `JN_D04_RECV_ACC`・`JN_D05_DWH_CUST` の後。`DWH_DEPOSIT_BALANCE` は F19・F20・F39 が読む

### 3.15 F15 入出金明細蓄積

- 目的・処理の概要・主な業務の規則: `packages/DWH_DEPOSIT/20-basic-design.md` 3.2（F2）
- 起動: `D07_020`
- 入力: `STG_ACC_TXN`（入出金明細（受信））
- 出力: `DWH_DEPOSIT_TXN`（入出金明細）、`CTL_ERROR_LOG`（エラーログ。F57 を通さず直接書く）、ログファイル
- 前提と後続: F14 と同時に動く可能性がある。`DWH_DEPOSIT_TXN` を読む機能はサブシステムの中に無い（棚卸しの 7. で【不明】）

### 3.16 F16 延滞状況日次の作成

- 目的・処理の概要・主な業務の規則: `packages/PKG_DELINQ_CALC/20-basic-design.md` 3.1（F1）
- 起動: `D08_010`
- 入力: `DWH_REPAY_SCHEDULE`（返済予定）、`DWH_LOAN_CONTRACT`（貸出契約）、`MST_DELINQ_CLASS`（延滞区分マスタ）
- 出力: `DWH_DELINQUENCY_DAILY`（延滞状況日次）の当日パーティション（F58・F59 を使う）
- 前提と後続: `JN_D06_DWH_LOAN`・`JN_D07_DWH_ACC` の後。`DWH_DELINQUENCY_DAILY` は F17・F18・F19・F20・F22・F33 とビュー `V_DELINQ_CURRENT` が読む

### 3.17 F17 延滞履歴の更新

- 目的・処理の概要・主な業務の規則: `packages/PKG_DELINQ_CALC/20-basic-design.md` 3.2（F2）
- 起動: `D08_020`
- 入力: `DWH_DELINQUENCY_DAILY`（延滞状況日次）、`DWH_LOAN_CONTRACT`（貸出契約）、`DWH_DELINQ_HISTORY`（延滞履歴）
- 出力: `DWH_DELINQ_HISTORY`（延滞履歴）
- 前提と後続: F16 の後。`DWH_DELINQ_HISTORY` は月末の F35 が読む

### 3.18 F18 延滞集計（日次）

- 目的・処理の概要・主な業務の規則: `packages/MRT_DAILY/20-basic-design.md` 3.1（F1）
- 起動: `D09_010`
- 入力: `DWH_DELINQUENCY_DAILY`（延滞状況日次）、`DWH_LOAN_BALANCE_DAILY`（貸出残高日次）
- 出力: `MRT_DELINQ_SUMMARY_D`（延滞集計日次）の当日パーティション
- 前提と後続: `JN_D08_DELINQ` の後。出力を読む機能はサブシステムの中に無い（分析ロールに付与。棚卸しの 7.）

### 3.19 F19 顧客別与信残高集計

- 目的・処理の概要・主な業務の規則: `packages/MRT_DAILY/20-basic-design.md` 3.2（F2）
- 起動: `D09_020`
- 入力: `DWH_LOAN_CONTRACT`（貸出契約）、`DWH_LOAN_BALANCE_DAILY`（貸出残高日次）、`DWH_DEPOSIT_BALANCE`（預金残高日次）、`DWH_DELINQUENCY_DAILY`（延滞状況日次）
- 出力: `MRT_CUSTOMER_EXPOSURE`（顧客別与信残高）
- 前提と後続: `JN_D08_DELINQ` の後、F21 の前

### 3.20 F20 督促対象抽出

- 目的・処理の概要・主な業務の規則: `packages/MRT_DAILY/20-basic-design.md` 3.3（F3）
- 起動: `D09_030`
- 入力: `DWH_DELINQUENCY_DAILY`（延滞状況日次）、`DWH_REPAY_RESULT`（返済実績）、`DWH_DEPOSIT_BALANCE`（預金残高日次）、`CTL_PARAM`（パラメータ。F53）
- 出力: `MRT_COLLECTION_LIST`（督促対象）
- 前提と後続: `JN_D08_DELINQ` の後。F23 が読む

### 3.21 F21 分析用顧客の作成（マスク）

- 目的・処理の概要・主な業務の規則: `packages/MRT_DAILY/20-basic-design.md` 3.4（F4）
- 起動: `D09_040`
- 入力: `DWH_CUSTOMER`（顧客（履歴））、`DWH_CUSTOMER_CONTACT`（顧客連絡先）、`MRT_CUSTOMER_EXPOSURE`（顧客別与信残高）、`DWH_OBLIGOR_RATING`（債務者区分（月次））の最新月、`DWH_CUST_KEY_MAP`（顧客キー対応表）
- 出力: `DWH_CUST_KEY_MAP`（顧客キー対応表）、`MRT_CUSTOMER_MSK`（分析用顧客（マスク済み））
- 前提と後続: F19 の後。`DWH_OBLIGOR_RATING` は月次の F41 が書く表で、ジョブネットの前後関係は無い（4.4 の (c) の 3）U22

### 3.22 F22 延滞先日報作成

- 目的・処理の概要・主な業務の規則: `packages/RPT_DAILY/20-basic-design.md` 3.1（F1）
- 起動: `D10_010`
- 入力: `DWH_DELINQUENCY_DAILY`（延滞状況日次）、`DWH_CUSTOMER`（顧客（履歴））、`DWH_CUSTOMER_CONTACT`（顧客連絡先）、`MST_PRODUCT`（融資商品マスタ）、`DWH_LOAN_BALANCE_DAILY`（貸出残高日次）
- 出力: `RPT_DELINQ_DAILY_LIST`（延滞先日報）
- 前提と後続: `JN_D09_MRT_DAILY` の後。F24（`DAILY`）が読む

### 3.23 F23 督促リスト作成

- 目的・処理の概要・主な業務の規則: `packages/RPT_DAILY/20-basic-design.md` 3.2（F2）
- 起動: `D10_020`
- 入力: `MRT_COLLECTION_LIST`（督促対象）、`DWH_CUSTOMER`（顧客（履歴））、`DWH_CUSTOMER_CONTACT`（顧客連絡先）
- 出力: `RPT_COLLECTION_NOTICE`（督促リスト）
- 前提と後続: `JN_D09_MRT_DAILY`（F20）の後。F24（`DAILY`）が読む

### 3.24 F24 ファイル書き出し

- 目的・処理の概要・主な業務の規則: `packages/PKG_FILE_EXPORT/20-basic-design.md` 3.1（F1）
- 起動: `D10_030`（`DAILY`）、`M04_060`（`MONTHLY_REG`）、`M05_020`（`MONTHLY_MGMT`）
- 入力: `DAILY` は `RPT_DELINQ_DAILY_LIST`（延滞先日報）・`RPT_COLLECTION_NOTICE`（督促リスト）。`MONTHLY_REG` は `RPT_RISK_LOAN_M`（リスク管理債権（当局向け））・`RPT_SELF_ASSESS_M`（自己査定集計（当局向け））・`RPT_LARGE_EXPOSURE_M`（大口信用供与等（当局向け））・`RPT_INDUSTRY_LOAN_M`（業種別貸出金（当局向け））・`RPT_PROVISION_M`（引当金算定基礎）。`MONTHLY_MGMT` は `RPT_MGMT_MONTHLY`（経営会議月報）
- 出力: CSV 9 本（`/cdwh/send` に 8 本、共有フォルダに `延滞先一覧_<処理日>.csv`）、`CTL_FILE_SEND`（送信ファイル管理）
- 前提と後続: 日次は F22・F23 の後、月次は F44〜F48 の後と F49 の後。F25・F26 が `CTL_FILE_SEND` を読む。日次と月次が同じ `CTL_FILE_SEND` に書く（4.4 の (c) の 5、(d)）

### 3.25 F25 送信ファイル確認

- 目的・処理の概要・主な業務の規則: `packages/PKG_FILE_EXPORT/20-basic-design.md` 3.2（S1）
- 起動: `D10_040`（`DAILY`）、`M04_070`（`MONTHLY_REG`）。`MONTHLY_MGMT` で呼ぶジョブは無い
- 入力: `CTL_FILE_SEND`（送信ファイル管理）、`/cdwh/send` の CSV
- 出力: 無し（終了コードだけ）
- 前提と後続: F24 の後、F26 の前

### 3.26 F26 ファイル送信

- 目的・処理の概要・主な業務の規則: `packages/PKG_FILE_EXPORT/20-basic-design.md` 3.3（S2）
- 起動: `D10_050`（`DAILY`）、`M04_080`（`MONTHLY_REG`）、`M05_030`（`MONTHLY_MGMT`）
- 入力: `CTL_FILE_SEND`（送信ファイル管理）、`/cdwh/send` の CSV
- 出力: `CTL_FILE_SEND`（送信ファイル管理）の送信状態、HULFT（ファイル転送の製品）での送信、`/cdwh/send/done` への移動
- 前提と後続: F25 の後（`M05_030` は F24 の直後）。送信先は 5. のとおり

### 3.27 F27 月末判定

- 目的・処理の概要・主な業務の規則: `packages/LOAN_MONTH_END/20-basic-design.md` 3.0（F0）
- 起動: `D11_010`
- 入力: `CTL_PROC_DATE`（処理日付管理）の月末処理日フラグ
- 出力: `CDWH_MONTH_END` の実行登録（JP1/AJS3 の `ajsentry -n`）
- 前提と後続: `JN_D10_RPT_DAILY` の後。F01 が立てたフラグを読む。登録した `CDWH_MONTH_END`（F33〜F39）の終わりを `CDWH_DAILY` は待たない。`JN_M01_MONTH_START` が `JN_D11_END` の終わりを待つかは `eun=` の意味しだいで【不明】U33

### 3.28 F28 統計情報取得

- 目的・処理の概要・主な業務の規則: 個別の設計書は無い（棚卸しの 3.、`shell/gather_stats.sh`）
- 起動: `D11_020`、`M06_020`
- 入力・出力: スキーマ `CDWH` の統計情報（辞書）
- 前提と後続: `D11_020` は F27 の後で、`eun=` の意味しだいでは、登録された `CDWH_MONTH_END` と同時に動く【推測】。失敗しても 4（警告）で返す

### 3.29 F29 受信ファイル退避

- 目的・処理の概要・主な業務の規則: 個別の設計書は無い（棚卸しの 3.、`shell/archive_recv.sh`）
- 起動: `D11_030`
- 入力: 受信ファイル 11 本、受信完了フラグ（cif・loan・acc の 11 本）
- 出力: `/cdwh/archive/<処理日>/*.dat.gz`。元のファイルとフラグを消す
- 前提と後続: F27 の後。ここでフラグを消すので、翌日の F02 は新しいフラグを待つ。消せないと、翌日の F02 が前の日のフラグで進むことがあるD3

### 3.30 F30 ログ削除

- 目的・処理の概要・主な業務の規則: 個別の設計書は無い（棚卸しの 3.、`shell/purge_log.sh`）
- 起動: `D11_040`
- 入力・出力: `/cdwh/log` の 90 日を超えたファイル
- 前提と後続: F27 の後。常に 0 で返す

### 3.31 F31 日次終了確認

- 目的・処理の概要・主な業務の規則: 個別の設計書は無い（棚卸しの 3.、`shell/day_end.sh`）
- 起動: `D11_050`
- 入力: `CTL_PROC_DATE`（処理日付管理）、`CTL_JOB_RUN`（実行管理）の処理日の行（プログラムやジョブネットで絞らない。`shell/day_end.sh:27-28`）
- 出力: 通知（`notify.sh`）、終了コード
- 前提と後続: F28〜F30 の後。同じ処理日に動いた月次のジョブの行も数える（4.4 の (c) の 1）U57

### 3.32 F32 異常通知

- 目的・処理の概要・主な業務の規則: 個別の設計書は無い（棚卸しの 3.、`shell/notify.sh`）
- 起動: `R_` の 17 ユニット（`ty=rj`）。動く条件は【推測】（先行のネストジョブネットの異常）
- 入力: 引数のジョブネット名
- 出力: 運用監視への通知（`opsmsg`）・syslog（`logger`）。どちらも渡されていない
- 前提と後続: 常に 0 で返す

### 3.33 F33 貸出月末残高確定

- 目的・処理の概要・主な業務の規則: `packages/LOAN_MONTH_END/20-basic-design.md` 3.1（F1）
- 起動: `M01_010`（`CDWH_MONTH_END` の最初）
- 入力: `DWH_LOAN_BALANCE_DAILY`（貸出残高日次）、`DWH_LOAN_CONTRACT`（貸出契約）、`DWH_CUSTOMER`（顧客（履歴））、`DWH_DELINQUENCY_DAILY`（延滞状況日次）、`MST_PRODUCT`（融資商品マスタ）、`CTL_PROC_DATE`（処理日付管理）
- 出力: `DWH_LOAN_MONTH_END`（貸出月末残高）の対象月
- 前提と後続: 月末営業日の `CDWH_DAILY`（`JN_D06`・`JN_D08`）の後。`DWH_LOAN_MONTH_END` は F34〜F39・F41〜F44 が読む。`CDWH_MONTH_RPT`（F41〜F44）との前後は `ar=` で結ばれていない（4.4 の (a)）

### 3.34 F34 保全配分

- 目的・処理の概要・主な業務の規則: `packages/LOAN_MONTH_END/20-basic-design.md` 3.2（F2）
- 起動: `M01_020`
- 入力: `DWH_LOAN_MONTH_END`（貸出月末残高）、`DWH_COLLATERAL`（担保）、`DWH_GUARANTEE`（保証）、`MST_COLLATERAL_TYPE`（担保種類マスタ）
- 出力: `DWH_COLLATERAL_ALLOC`（保全配分（月次））の対象月
- 前提と後続: F33 の後。F38・F42 が読む

### 3.35〜3.39 F35〜F39 月次集計（5 本）

| 節 | 機能 | 起動 | 入力（`DWH_LOAN_MONTH_END`（貸出月末残高）のほか） | 出力 | 個別の設計書 |
|---|---|---|---|---|---|
| 3.35 | F35 延滞集計（月次） | `M03_010` | `DWH_LOAN_CONTRACT`（貸出契約）、`DWH_DELINQ_HISTORY`（延滞履歴） | `MRT_DELINQ_SUMMARY_M`（延滞集計月次） | `MRT_MONTHLY/` 3.1（F1） |
| 3.36 | F36 貸出ポートフォリオ集計 | `M03_020` | `DWH_LOAN_CONTRACT`（貸出契約） | `MRT_LOAN_PORTFOLIO_M`（貸出ポートフォリオ月次） | `MRT_MONTHLY/` 3.2（F2） |
| 3.37 | F37 業種別与信集計 | `M03_030` | `MST_INDUSTRY`（業種コードマスタ） | `MRT_INDUSTRY_EXPOSURE_M`（業種別与信月次） | `MRT_MONTHLY/` 3.3（F3） |
| 3.38 | F38 大口与信集計 | `M03_040` | `DWH_CREDIT_GROUP`（与信グループ（履歴））、`DWH_COLLATERAL_ALLOC`（保全配分（月次））、`CTL_PARAM`（パラメータ。F53） | `MRT_LARGE_EXPOSURE_M`（大口与信月次） | `MRT_MONTHLY/` 3.4（F4） |
| 3.39 | F39 店別KPI集計 | `M03_050` | `DWH_LOAN_CONTRACT`（貸出契約）、`DWH_DEPOSIT_BALANCE`（預金残高日次） | `MRT_BRANCH_KPI_M`（店別KPI月次） | `MRT_MONTHLY/` 3.5（F5） |

- 前提と後続: 5 本とも `JN_M01_MONTH_START`（F33・F34）の後で、互いに同時に動くU49。出力は `CDWH_MONTH_RPT` の F46（F38 の出力）・F47（F37 の出力）・F49（F35・F36・F39 の出力）が読むが、ルートジョブネットが別で `ar=` は無い（4.4 の (a)）U1

### 3.40 F40 自己査定結果取込

- 目的・処理の概要・主な業務の規則: `packages/PKG_FILE_RECV_CHECK/20-basic-design.md` 3.3（F3）
- 起動: `M02_020`
- 入力: `sin_rating.csv`（`/cdwh/recv/sin/` から `/cdwh/recv/` に写す）、外部表 `STG_SIN_RATING_EXT`（自己査定結果（外部表））、`MST_OBLIGOR_CLASS`（債務者区分マスタ）、`CTL_PROC_DATE`（処理日付管理）
- 出力: `CTL_FILE_RECV`（受信ファイル管理。キーはシェルが取った処理日。`shell/load_sin.sh:24,56-58`）、`STG_SIN_RATING`（自己査定結果（取込））。受信完了フラグを消す
- 前提と後続: F02（`M02_010`）の後、F04（`M02_030`）の前。シェルとプロシージャがそれぞれ処理日を取る（`shell/load_sin.sh:24`、`plsql/prc_stg_sin_rating_load.sql:30`）

### 3.41 F41 債務者区分判定

- 目的・処理の概要・主な業務の規則: `packages/PKG_OBLIGOR_RATING/20-basic-design.md` 3.1（F1）
- 起動: `M02_040`
- 入力: `STG_SIN_RATING`（自己査定結果（取込））、`DWH_LOAN_MONTH_END`（貸出月末残高）、`DWH_OBLIGOR_RATING`（債務者区分（月次））の前月分
- 出力: `DWH_OBLIGOR_RATING`（債務者区分（月次））の対象月
- 前提と後続: F04（`M02_030`）の後、F42・F43 の前。`DWH_LOAN_MONTH_END`（F33）の後であることは JP1 の定義では保証されないU37。出力は F44（`JN_M04_RPT_REG`）と F21（日次）も読む（4.4 の (a)・(c)）

### 3.42 F42 引当基礎集計

- 目的・処理の概要・主な業務の規則: `packages/PKG_OBLIGOR_RATING/20-basic-design.md` 3.2（F2）
- 起動: `M02_050`
- 入力: `DWH_OBLIGOR_RATING`（債務者区分（月次））、`DWH_LOAN_MONTH_END`（貸出月末残高）、`DWH_COLLATERAL_ALLOC`（保全配分（月次））、`MST_PROVISION_RATE`（引当率マスタ）
- 出力: `MRT_PROVISION_BASE_M`（引当基礎集計）の対象月
- 前提と後続: F41 の後。F45・F48 が読むが、`JN_M04_RPT_REG` との間に `ar=` は無いU38

### 3.43 F43 債務者区分遷移集計

- 目的・処理の概要・主な業務の規則: `packages/PKG_OBLIGOR_RATING/20-basic-design.md` 3.3（F3）
- 起動: `M02_060`
- 入力: `DWH_OBLIGOR_RATING`（債務者区分（月次））の当月・前月、`DWH_LOAN_MONTH_END`（貸出月末残高）
- 出力: `MRT_OBLIGOR_MIGRATION_M`（債務者区分遷移）
- 前提と後続: F41 の後（F42 と同時に動く可能性がある）。出力を読む機能はサブシステムの中に無い

### 3.44〜3.48 F44〜F48 当局向け報告（5 本）

| 節 | 機能 | 起動 | 入力 | 出力 | 個別の設計書 |
|---|---|---|---|---|---|
| 3.44 | F44 リスク管理債権作成（当局向け） | `M04_010` | `DWH_LOAN_MONTH_END`（貸出月末残高）、`DWH_OBLIGOR_RATING`（債務者区分（月次））、`MST_OBLIGOR_CLASS`（債務者区分マスタ） | `RPT_RISK_LOAN_M`（リスク管理債権（当局向け）） | `PKG_RPT_RISK_LOAN/` 3.1（F1） |
| 3.45 | F45 自己査定集計作成（当局向け） | `M04_020` | `MRT_PROVISION_BASE_M`（引当基礎集計） | `RPT_SELF_ASSESS_M`（自己査定集計（当局向け）） | `PKG_RPT_RISK_LOAN/` 3.2（F2） |
| 3.46 | F46 大口信用供与等作成（当局向け） | `M04_030` | `MRT_LARGE_EXPOSURE_M`（大口与信月次）、`DWH_CREDIT_GROUP`（与信グループ（履歴））、`CTL_PARAM`（パラメータ。F53） | `RPT_LARGE_EXPOSURE_M`（大口信用供与等（当局向け）） | `PKG_RPT_RISK_LOAN/` 3.3（F3） |
| 3.47 | F47 業種別貸出金作成（当局向け） | `M04_040` | `MRT_INDUSTRY_EXPOSURE_M`（業種別与信月次）、`MST_INDUSTRY`（業種コードマスタ） | `RPT_INDUSTRY_LOAN_M`（業種別貸出金（当局向け）） | `PKG_RPT_RISK_LOAN/` 3.4（F4） |
| 3.48 | F48 引当金算定基礎作成 | `M04_050` | `MRT_PROVISION_BASE_M`（引当基礎集計）、`MST_PROVISION_RATE`（引当率マスタ） | `RPT_PROVISION_M`（引当金算定基礎） | `PKG_RPT_RISK_LOAN/` 3.5（F5） |

- 前提と後続: 5 本とも `JN_M04_RPT_REG`（21:00）の最初で、互いに同時に動く。F24（`M04_060`）が 5 本の後に書き出す。入力を作る F41・F42（`JN_M02_RATING`）、F33・F37・F38（`CDWH_MONTH_END`）とは `ar=` で結ばれていない（4.4 の (a)）U38

### 3.49 F49 経営会議月報作成

- 目的・処理の概要・主な業務の規則: `packages/RPT_MGMT_MONTHLY/20-basic-design.md` 3.1（F1）
- 起動: `M05_010`
- 入力: `MRT_DELINQ_SUMMARY_M`（延滞集計月次）、`MRT_LOAN_PORTFOLIO_M`（貸出ポートフォリオ月次）、`MRT_BRANCH_KPI_M`（店別KPI月次）、`RPT_RISK_LOAN_M`（リスク管理債権（当局向け））、`RPT_MGMT_MONTHLY`（経営会議月報）の前月・前年同月、`MST_REPORT_ITEM`（報告項目マスタ）
- 出力: `RPT_MGMT_MONTHLY`（経営会議月報）の対象月
- 前提と後続: `JN_M04_RPT_REG`（F44 を含む）の後。F35・F36・F39（`CDWH_MONTH_END`）との前後は保証されないU1。F24（`M05_020`）が読む

### 3.50 F50 保存期間切れ削除（月次）

- 目的・処理の概要・主な業務の規則: `packages/PKG_PARTITION_UTIL/20-basic-design.md` 3.5（F5）
- 起動: `M06_010`（`CDWH_MONTH_PURGE` 22:00）
- 入力: `CTL_PARAM`（パラメータ）の群 `PURGE`、`CTL_PROC_DATE`（処理日付管理）、データ辞書のパーティション
- 出力: 初期値の `CTL_PARAM` では 6 表（`DWH_LOAN_BALANCE_DAILY`、`DWH_DELINQUENCY_DAILY`、`DWH_DEPOSIT_BALANCE`、`MRT_DELINQ_SUMMARY_D`、`DWH_DEPOSIT_TXN`、`DWH_REPAY_RESULT`）の古いパーティションを切り捨てて削除する（F61 を使う）。本番の行は【不明】U45
- 前提と後続: どのジョブネットとも `ar=` が無い。同じ夜の `CDWH_DAILY` が同じ表を触る（4.4 の (c) の 4）U46

### 3.51〜3.62 どのジョブからも呼ばれない機能（F51〜F62）

| 節 | 機能 | 呼ぶ側（ジョブから見た位置） | 書く表 | 個別の設計書 |
|---|---|---|---|---|
| 3.51 | F51 処理日の取得 | プログラム 40 ファイル | 無し（`CTL_PROC_DATE` を読む） | `PKG_CTL_COMMON/` 3.1（F1） |
| 3.52 | F52 月次の対象月の取得 | 18 ファイル | 無し（同上） | `PKG_CTL_COMMON/` 3.2（F2） |
| 3.53 | F53 パラメータの取得 | F20・F38・F46 | 無し（`CTL_PARAM` を読む） | `PKG_CTL_COMMON/` 3.3（F3） |
| 3.54 | F54 実行開始の記録 | プログラム 40 ファイル | `CTL_JOB_RUN`（自律トランザクション） | `PKG_CTL_COMMON/` 3.4（F4） |
| 3.55 | F55 正常終了の記録 | 同上 | `CTL_JOB_RUN` | `PKG_CTL_COMMON/` 3.5（F5） |
| 3.56 | F56 異常終了の記録 | 同上の例外部 | `CTL_JOB_RUN`、F57 経由で `CTL_ERROR_LOG` | `PKG_CTL_COMMON/` 3.6（F6） |
| 3.57 | F57 エラーログの記録 | F56 と 20 ファイル | `CTL_ERROR_LOG`、ログファイル `cdwh_<処理日>.log` | `PKG_CTL_COMMON/` 3.7（F7） |
| 3.58 | F58 パーティションの確保 | 8 本（F09 ほか） | 対象表（パーティションが作られる【推測】） | `PKG_PARTITION_UTIL/` 3.1（F1） |
| 3.59 | F59 パーティションの切り捨て | 7 本（F16 ほか） | 対象表のパーティション（DDL。暗黙に確定） | `PKG_PARTITION_UTIL/` 3.2（F2） |
| 3.60 | F60 パーティションの交換 | F09 | `DWH_LOAN_BALANCE_DAILY` と `DWH_LOAN_BALANCE_WK` | `PKG_PARTITION_UTIL/` 3.3（F3） |
| 3.61 | F61 保存期間切れパーティションの削除 | F50 | 対象表のパーティション（切り捨て・削除） | `PKG_PARTITION_UTIL/` 3.4（F4） |
| 3.62 | F62 処理日付の手修正 | 呼ぶジョブは無い（運用担当が手で流すと考えられる【推測】） | `CTL_PROC_DATE` | `PKG_FILE_RECV_CHECK/` 3.1（F1） |

- 全体から見た注意: F54 が書く `CTL_JOB_RUN` の行を F31 が処理日だけで数える（4.4 の (c) の 1）。F57 のログファイルは同じ処理日の全ジョブが同じファイルに追記するU51。F62 を誰がどう流すかは【不明】U7

## 4. データ

### 4.1 テーブル

66 表（`MST_` 10、`CTL_` 6、`STG_` 13（外部表 1 を含む）、`DWH_` 18、`MRT_` 11、`RPT_` 8）、ビュー 3、シーケンス 2 の計 71 行。区分は棚卸しの 7. のとおり（入口 / 中間 / 最終的な出力 / 【不明】 / 運用の記録）。最終的な出力は 9 本のファイルで、テーブルに「最終的な出力」は無い。主キーは DDL の `PRIMARY KEY` で確かめた。「なし」は DDL に主キーも一意の制約も無いもの。

| テーブル（物理名（論理名）） | 役割 | 区分 | 種類と実体 | 主キー・一意制約 | DDL |
|---|---|---|---|---|---|
| `MST_BRANCH`（店舗マスタ） | 店の名前など。バッチからは読まれずビュー 2 本だけが読む | 入口（保留。棚卸しの 9.） | 表 | `BRANCH_CD` | `ddl/01_mst.sql:8-17` |
| `MST_PRODUCT`（融資商品マスタ） | 商品名など（F22・F33） | 入口 | 表 | `PRODUCT_CD` | `ddl/01_mst.sql:29-39` |
| `MST_INDUSTRY`（業種コードマスタ） | 報告用業種区分（F37・F47） | 入口 | 表 | `INDUSTRY_CD` | `ddl/01_mst.sql:52-60` |
| `MST_DELINQ_CLASS`（延滞区分マスタ） | 延滞日数の範囲と区分（F16） | 入口 | 表 | `DELINQ_CLASS` | `ddl/01_mst.sql:71-78` |
| `MST_OBLIGOR_CLASS`（債務者区分マスタ） | 区分の検査と対応（F40・F44） | 入口 | 表 | `OBLIGOR_CLASS` | `ddl/01_mst.sql:88-94` |
| `MST_PROVISION_RATE`（引当率マスタ） | 区分ごと・適用開始日ごとの引当率（F42・F48） | 入口 | 表 | `OBLIGOR_CLASS`、`APPLY_FROM` | `ddl/01_mst.sql:103-110` |
| `MST_CALENDAR`（営業日カレンダー） | 翌営業日・月末営業日（F01・F62） | 入口 | 表 | `CAL_DATE` | `ddl/01_mst.sql:121-129` |
| `MST_CODE`（汎用コードマスタ） | 都道府県コードなど（F06） | 入口 | 表 | `CODE_TYPE`、`CODE_VALUE` | `ddl/01_mst.sql:140-147` |
| `MST_REPORT_ITEM`（報告項目マスタ） | 月報の項目（F49） | 入口 | 表 | `REPORT_ID`、`ITEM_NO` | `ddl/01_mst.sql:157-165` |
| `MST_COLLATERAL_TYPE`（担保種類マスタ） | 掛目など（F34） | 入口 | 表 | `COLLATERAL_TYPE_CD` | `ddl/01_mst.sql:176-182` |
| `CTL_PROC_DATE`（処理日付管理） | 処理日・対象月・月末処理日フラグ。全機能が読む | 中間（処理の制御に使う値） | 表 | `SYSTEM_ID` | `ddl/02_ctl.sql:8-16` |
| `CTL_JOB_RUN`（実行管理） | プログラムの実行の記録。F31 が状態を数える | 運用の記録 | 表 | `RUN_ID` | `ddl/02_ctl.sql:27-38` |
| `CTL_FILE_RECV`（受信ファイル管理） | トレーラ件数と照合結果 | 運用の記録（照合にも使う） | 表 | `FILE_ID`、`PROC_DATE` | `ddl/02_ctl.sql:53-62` |
| `CTL_FILE_SEND`（送信ファイル管理） | 書いたファイルの件数と送信状態 | 運用の記録（送信の対象を決めるのにも使う） | 表 | `FILE_ID`、`PROC_DATE` | `ddl/02_ctl.sql:74-83` |
| `CTL_ERROR_LOG`（エラーログ） | エラー・警告・情報の記録 | 運用の記録 | 表（`RUN_ID` の外部キーあり） | `LOG_ID` | `ddl/02_ctl.sql:95-104` |
| `CTL_PARAM`（パラメータ） | 督促段階、自己資本額、保存期間など | 入口 | 表 | `PARAM_GROUP`、`PARAM_KEY` | `ddl/02_ctl.sql:119-125` |
| `STG_CIF_CUSTOMER`（顧客基本（受信）） | 受信の写し | 中間 | 表 | なし | `ddl/03_stg.sql:8-42` |
| `STG_CIF_ADDRESS`（顧客住所・連絡先（受信）） | 同上 | 中間 | 表 | なし | `ddl/03_stg.sql:44-70` |
| `STG_CIF_GROUP`（与信グループ（受信）） | 同上 | 中間 | 表 | なし | `ddl/03_stg.sql:72-90` |
| `STG_LN_CONTRACT`（貸出契約（受信）） | 同上 | 中間 | 表 | なし | `ddl/03_stg.sql:92-126` |
| `STG_LN_BALANCE`（貸出残高（受信）） | 同上 | 中間 | 表 | なし | `ddl/03_stg.sql:128-146` |
| `STG_LN_REPAY_SCHED`（返済予定（受信）） | 同上 | 中間 | 表 | なし | `ddl/03_stg.sql:148-166` |
| `STG_LN_REPAY_RESULT`（返済実績（受信）） | 同上 | 中間 | 表 | なし | `ddl/03_stg.sql:168-190` |
| `STG_LN_COLLATERAL`（担保（受信）） | 同上 | 中間 | 表 | なし | `ddl/03_stg.sql:192-216` |
| `STG_LN_GUARANTEE`（保証（受信）） | 同上 | 中間 | 表 | なし | `ddl/03_stg.sql:218-242` |
| `STG_ACC_BALANCE`（預金残高（受信）） | 同上 | 中間 | 表 | なし | `ddl/03_stg.sql:244-266` |
| `STG_ACC_TXN`（入出金明細（受信）） | 同上 | 中間 | 表 | なし | `ddl/03_stg.sql:268-292` |
| `STG_SIN_RATING_EXT`（自己査定結果（外部表）） | `sin_rating.csv` を読む口 | 入口 | 外部表（`DIR_CDWH_RECV`、`REJECT LIMIT 0`） | なし | `ddl/03_stg.sql:303-327` |
| `STG_SIN_RATING`（自己査定結果（取込）） | 対象月の自己査定結果 | 中間 | 表 | なし | `ddl/03_stg.sql:329-340` |
| `DWH_CUSTOMER`（顧客（履歴）） | 顧客の版の履歴 | 【不明】（照会用ビュー） | 表 | `CUST_NO`、`EFF_FROM` | `ddl/04_dwh.sql:8-53` |
| `DWH_CUSTOMER_CONTACT`（顧客連絡先） | 住所・電話・メール | 【不明】（`PUBLIC` に付与） | 表 | `CUST_NO`、`ADDR_SEQ` | `ddl/04_dwh.sql:55-86` |
| `DWH_CREDIT_GROUP`（与信グループ（履歴）） | 与信グループの所属 | 中間 | 表 | `GROUP_CD`、`CUST_NO`、`EFF_FROM` | `ddl/04_dwh.sql:88-112` |
| `DWH_LOAN_CONTRACT`（貸出契約） | 契約の最新状態 | 【不明】（照会用ビュー） | 表 | `LOAN_NO` | `ddl/04_dwh.sql:114-155` |
| `DWH_LOAN_BALANCE_DAILY`（貸出残高日次） | 日ごとの残高 | 【不明】（照会用ビュー） | 表（`BASE_DATE` の日のインターバル・パーティション） | `BASE_DATE`、`LOAN_NO`（ローカル索引） | `ddl/04_dwh.sql:157-182` |
| `DWH_LOAN_BALANCE_WK`（貸出残高（交換用作業表）） | 交換の相手 | 中間 | 表 | `BASE_DATE`、`LOAN_NO` | `ddl/04_dwh.sql:184-207` |
| `DWH_REPAY_SCHEDULE`（返済予定） | 回次ごとの約定・入金済・未収 | 中間 | 表 | `LOAN_NO`、`SCHED_NO` | `ddl/04_dwh.sql:209-239` |
| `DWH_REPAY_RESULT`（返済実績） | 入金の蓄積 | 中間 | 表（`PAY_DATE` の月のインターバル・パーティション） | なし | `ddl/04_dwh.sql:241-273` |
| `DWH_DELINQUENCY_DAILY`（延滞状況日次） | 日ごとの延滞 | 【不明】（照会用ビュー） | 表（日のパーティション） | `BASE_DATE`、`LOAN_NO` | `ddl/04_dwh.sql:275-314` |
| `DWH_DELINQ_HISTORY`（延滞履歴） | 延滞の発生・解消 | 中間 | 表 | `LOAN_NO`、`DELINQ_START_DATE` | `ddl/04_dwh.sql:316-339` |
| `DWH_COLLATERAL`（担保） | 担保の最新状態 | 中間 | 表 | `COLLATERAL_NO` | `ddl/04_dwh.sql:341-372` |
| `DWH_GUARANTEE`（保証） | 保証の最新状態 | 中間 | 表 | `GUARANTEE_NO` | `ddl/04_dwh.sql:374-404` |
| `DWH_DEPOSIT_BALANCE`（預金残高日次） | 日ごとの口座残高 | 中間 | 表（日のパーティション） | `BASE_DATE`、`ACC_NO` | `ddl/04_dwh.sql:406-434` |
| `DWH_DEPOSIT_TXN`（入出金明細） | 明細の蓄積 | 【不明】（書くだけ） | 表（月のパーティション） | `TXN_DATE`、`ACC_NO`、`TXN_SEQ` | `ddl/04_dwh.sql:436-467` |
| `DWH_OBLIGOR_RATING`（債務者区分（月次）） | 月ごとの債務者区分 | 中間 | 表（月のパーティション） | `BASE_MONTH`、`CUST_NO` | `ddl/04_dwh.sql:469-499` |
| `DWH_LOAN_MONTH_END`（貸出月末残高） | 月末の貸出 | 中間 | 表（月のパーティション） | `BASE_MONTH`、`LOAN_NO` | `ddl/04_dwh.sql:501-543` |
| `DWH_COLLATERAL_ALLOC`（保全配分（月次）） | 貸出ごとの担保・保証の充当 | 中間 | 表（月のパーティション） | `BASE_MONTH`、`LOAN_NO`、`ALLOC_KBN`、`SOURCE_NO` | `ddl/04_dwh.sql:545-570` |
| `DWH_CUST_KEY_MAP`（顧客キー対応表） | 顧客番号と仮名キー | 中間 | 表 | `CUST_NO` | `ddl/04_dwh.sql:572-578` |
| `MRT_DELINQ_SUMMARY_D`（延滞集計日次） | 日ごとの延滞の集計 | 【不明】（分析ロール） | 表（日のパーティション） | `BASE_DATE`、`BRANCH_CD`、`PRODUCT_CD`、`DELINQ_CLASS` | `ddl/05_mrt.sql:8-37` |
| `MRT_DELINQ_SUMMARY_M`（延滞集計月次） | 月ごとの延滞の集計 | 【不明】（分析ロール） | 表 | `BASE_MONTH`、`BRANCH_CD`、`PRODUCT_CD`、`DELINQ_CLASS` | `ddl/05_mrt.sql:39-66` |
| `MRT_LOAN_PORTFOLIO_M`（貸出ポートフォリオ月次） | 店・商品・法人個人別の残高 | 【不明】（分析ロール） | 表 | `BASE_MONTH`、`BRANCH_CD`、`PRODUCT_CD`、`CORP_INDIV_KBN` | `ddl/05_mrt.sql:68-95` |
| `MRT_PROVISION_BASE_M`（引当基礎集計） | 債務者ごとの保全・引当 | 中間 | 表（月のパーティション） | `BASE_MONTH`、`CUST_NO` | `ddl/05_mrt.sql:97-126` |
| `MRT_OBLIGOR_MIGRATION_M`（債務者区分遷移） | 前月→当月の区分の組み合わせ | 【不明】（分析ロール） | 表 | `BASE_MONTH`、`FROM_CLASS`、`TO_CLASS` | `ddl/05_mrt.sql:128-149` |
| `MRT_INDUSTRY_EXPOSURE_M`（業種別与信月次） | 業種別の残高 | 【不明】（分析ロール） | 表 | `BASE_MONTH`、`REPORT_INDUSTRY_CD`、`CORP_INDIV_KBN` | `ddl/05_mrt.sql:151-174` |
| `MRT_LARGE_EXPOSURE_M`（大口与信月次） | グループ別の与信額と比率 | 【不明】（分析ロール） | 表 | `BASE_MONTH`、`GROUP_CD` | `ddl/05_mrt.sql:176-201` |
| `MRT_BRANCH_KPI_M`（店別KPI月次） | 店ごとの指標 | 【不明】（分析ロール） | 表 | `BASE_MONTH`、`BRANCH_CD` | `ddl/05_mrt.sql:203-230` |
| `MRT_CUSTOMER_EXPOSURE`（顧客別与信残高） | 当日の顧客ごとの残高 | 中間 | 表 | `BASE_DATE`、`CUST_NO` | `ddl/05_mrt.sql:232-257` |
| `MRT_COLLECTION_LIST`（督促対象） | 当日の督促対象 | 中間 | 表 | `BASE_DATE`、`LOAN_NO` | `ddl/05_mrt.sql:259-290` |
| `MRT_CUSTOMER_MSK`（分析用顧客（マスク済み）） | 仮名キーの顧客 | 【不明】（分析ロール） | 表 | `CUST_KEY` | `ddl/05_mrt.sql:292-308` |
| `RPT_DELINQ_DAILY_LIST`（延滞先日報） | 日次の帳票のもと | 【不明】（帳票ロール） | 表 | `BASE_DATE`、`LOAN_NO` | `ddl/06_rpt.sql:8-45` |
| `RPT_COLLECTION_NOTICE`（督促リスト） | 同上 | 【不明】（帳票ロール） | 表 | `BASE_DATE`、`LOAN_NO` | `ddl/06_rpt.sql:47-84` |
| `RPT_RISK_LOAN_M`（リスク管理債権（当局向け）） | 当局向け報告のもと | 【不明】（帳票ロール） | 表 | `BASE_MONTH`、`CORP_INDIV_KBN` | `ddl/06_rpt.sql:86-113` |
| `RPT_SELF_ASSESS_M`（自己査定集計（当局向け）） | 同上 | 【不明】（帳票ロール） | 表 | `BASE_MONTH`、`OBLIGOR_CLASS` | `ddl/06_rpt.sql:115-140` |
| `RPT_LARGE_EXPOSURE_M`（大口信用供与等（当局向け）） | 同上 | 【不明】（帳票ロール） | 表 | `BASE_MONTH`、`GROUP_CD` | `ddl/06_rpt.sql:142-167` |
| `RPT_PROVISION_M`（引当金算定基礎） | リスク管理システム向け | 【不明】（帳票ロール） | 表 | `BASE_MONTH`、`OBLIGOR_CLASS` | `ddl/06_rpt.sql:169-192` |
| `RPT_INDUSTRY_LOAN_M`（業種別貸出金（当局向け）） | 当局向け報告のもと | 【不明】（帳票ロール） | 表 | `BASE_MONTH`、`REPORT_INDUSTRY_CD` | `ddl/06_rpt.sql:194-215` |
| `RPT_MGMT_MONTHLY`（経営会議月報） | 経営管理システム向け | 【不明】（帳票ロール） | 表 | `BASE_MONTH`、`ITEM_CD` | `ddl/06_rpt.sql:217-240` |
| `V_CUSTOMER_MASKED`（照会用顧客（氏名をマスク）） | 照会用 | 保留（バッチは読まない） | ビュー（`DWH_CUSTOMER`・`DWH_CUSTOMER_CONTACT`） | — | `ddl/07_view.sql:9-25` |
| `V_LOAN_CURRENT`（実行中の貸出と当日残高） | 照会用 | 保留 | ビュー（`DWH_LOAN_CONTRACT`・`DWH_LOAN_BALANCE_DAILY`・`MST_PRODUCT`・`MST_BRANCH`・`CTL_PROC_DATE`） | — | `ddl/07_view.sql:29-54` |
| `V_DELINQ_CURRENT`（当日の延滞状況） | 照会用 | 保留 | ビュー（`DWH_DELINQUENCY_DAILY`・`MST_DELINQ_CLASS`・`MST_BRANCH`・`CTL_PROC_DATE`） | — | `ddl/07_view.sql:58-79` |
| `SEQ_CTL_RUN_ID`（論理名なし） | 実行 ID の採番（F54） | 運用の記録 | シーケンス | — | `ddl/02_ctl.sql:134` |
| `SEQ_CTL_LOG_ID`（論理名なし） | ログ ID の採番（F57、F15） | 運用の記録 | シーケンス | — | `ddl/02_ctl.sql:135` |

（表 66＋ビュー 3＋シーケンス 2＝71 行。表の区分の内訳: 中間 28（`STG_` 12、`DWH_` 12、`MRT_` 3、`CTL_PROC_DATE`）、【不明】22、入口 12（`MST_` 10、`CTL_PARAM`、外部表）、運用の記録 4（`CTL_` の 4 表）で 66。中間と【不明】は棚卸しの 7. と同じ数。ビューの列の参照先は `ddl/07_view.sql` の該当行による）

### 4.2 ファイル

| ファイル | 向き | 置き場所 | 作る機能 / 読む機能 | 相手 | 根拠 |
|---|---|---|---|---|---|
| `cif_customer.dat`・`cif_address.dat`・`cif_group.dat`（顧客基本ファイルほか【推測】） | 受信 | `/cdwh/recv/cif/` | 読む: F03（`load_cif.sh`）。退避: F29 | 顧客管理（HULFT `CDWHR01`〜`03`） | 棚卸しの 7. |
| `ln_*.dat` 6 本（貸出契約ファイルほか【推測】） | 受信 | `/cdwh/recv/loan/` | 読む: F03（`load_loan.sh`）。退避: F29 | 融資システム（`CDWHR04`〜`09`。`ln_repay_result` だけ追加で集信） | 同上 |
| `acc_balance.dat`・`acc_txn.dat`（預金残高ファイルほか【推測】） | 受信 | `/cdwh/recv/acc/` | 読む: F03（`load_acc.sh`）。退避: F29 | 勘定系（`CDWHR10`・`11`） | 同上 |
| `sin_rating.csv`（自己査定結果） | 受信 | `/cdwh/recv/sin/` → `/cdwh/recv/`（写し） | 読む: F40（外部表） | 審査システム（`CDWHR12`） | 同上 |
| 受信完了フラグ `*.end` 12 本 | 受信 | `/cdwh/recv/<群>/` | 読む: F02。消す: F29（11 本）、F40（1 本） | HULFT の集信後ジョブ | 同上 |
| `delinq_daily_list_<処理日>.csv`（延滞先日報ファイル【推測】） | 送信 | `/cdwh/send` → `/cdwh/send/done` | 作る: F24（`DAILY`）。確認: F25。送る: F26 | 営業店システム（`CDWHS01`） | 同上 |
| `延滞先一覧_<処理日>.csv`（延滞先一覧【推測】） | 共有 | `/mnt/share/eigyo/cdwh` | 作る: F24（`DAILY`）。消す処理は無い | 営業推進部（コメント） | 同上 |
| `collection_notice_<処理日>.csv`（督促リストファイル【推測】） | 送信 | `/cdwh/send` → `/cdwh/send/done` | F24（`DAILY`）・F25・F26 | 営業店システム（`CDWHS02`） | 同上 |
| `risk_loan_`・`self_assess_`・`large_exposure_`・`industry_loan_<対象月>.csv`（4 本【推測】） | 送信 | 同上 | F24（`MONTHLY_REG`）・F25・F26 | 当局報告システム（`CDWHS03`〜`06`） | 同上 |
| `provision_<対象月>.csv`（引当金算定基礎ファイル【推測】） | 送信 | 同上 | F24（`MONTHLY_REG`）・F25・F26 | リスク管理システム（`CDWHS07`） | 同上 |
| `mgmt_monthly_<対象月>.csv`（経営会議月報ファイル【推測】） | 送信 | 同上 | F24（`MONTHLY_MGMT`）・F26（F25 は通らない） | 経営管理システム（`CDWHS08`） | 同上 |
| `cdwh_<処理日>.log` | 運用 | `/cdwh/log` | 書く: F57、F15。消す: F30 | — | 同上 |
| `shell_<日付>.log`、`<プログラムID>_<日時>.log`、SQL*Loader・外部表のログと不良 | 運用 | `/cdwh/log` | 書く: 全シェル、`run_plsql.sh`、F03、F40。消す: F30 | — | 同上 |
| `/cdwh/work/<処理日>/*.ctl`（制御ファイルの写し） | 中間 | `/cdwh/work/<処理日>` | フォルダを作る: F01。写す: F03 | — | 同上 |
| `/cdwh/archive/<処理日>/*.dat.gz` | 退避 | `/cdwh/archive` | 作る: F29。古いフォルダも F29 が消す | — | 同上 |

### 4.3 CRUD

形: 行をテーブル、列を C（登録）・R（参照）・U（更新）・D（削除）にし、セルに機能 ID を並べた（63 ジョブ×71 オブジェクトの行列は大きすぎるため、`stage-overall.md` の 4.3 の形の代わりにこの形にした）。パーティションの切り捨て・`TRUNCATE`・パーティションの削除は D に入れた。`MERGE` は C と U の両方に入れた。部品の F51〜F61 を通す操作は、呼ぶ側の機能 ID で書き、括弧に部品を添えた。根拠は棚卸しの 6. の表の行。

| テーブル | C | R | U | D |
|---|---|---|---|---|
| `MST_BRANCH`（店舗マスタ） | — | （ビュー 2 本だけ） | — | — |
| `MST_PRODUCT`（融資商品マスタ） | — | F22、F33 | — | — |
| `MST_INDUSTRY`（業種コードマスタ） | — | F37、F47 | — | — |
| `MST_DELINQ_CLASS`（延滞区分マスタ） | — | F16 | — | — |
| `MST_OBLIGOR_CLASS`（債務者区分マスタ） | — | F40、F44 | — | — |
| `MST_PROVISION_RATE`（引当率マスタ） | — | F42、F48 | — | — |
| `MST_CALENDAR`（営業日カレンダー） | — | F01、F62 | — | — |
| `MST_CODE`（汎用コードマスタ） | — | F06 | — | — |
| `MST_REPORT_ITEM`（報告項目マスタ） | — | F49 | — | — |
| `MST_COLLATERAL_TYPE`（担保種類マスタ） | — | F34 | — | — |
| `CTL_PROC_DATE`（処理日付管理） | — | 全機能（F51・F52、シェルの `get_proc_date`）、F27、F31 | F01、F62 | — |
| `CTL_JOB_RUN`（実行管理） | F54（PL/SQL を呼ぶ全機能） | F31 | F55、F56 | — |
| `CTL_FILE_RECV`（受信ファイル管理） | F03、F40 | F04 | F03、F40、F04 | — |
| `CTL_FILE_SEND`（送信ファイル管理） | F24 | F25、F26 | F24、F26 | — |
| `CTL_ERROR_LOG`（エラーログ） | F57（F56 と各機能）、F15（直接） | — | — | — |
| `CTL_PARAM`（パラメータ） | —（導入の SQL だけ） | F53（F20・F38・F46）、F50 | — | — |
| `STG_CIF_CUSTOMER`（顧客基本（受信）） | F03 | F05、F04 | — | 【不明】（制御ファイル次第） |
| `STG_CIF_ADDRESS`（顧客住所・連絡先（受信）） | F03 | F06、F04 | — | 【不明】 |
| `STG_CIF_GROUP`（与信グループ（受信）） | F03 | F07、F04 | — | 【不明】 |
| `STG_LN_CONTRACT`（貸出契約（受信）） | F03 | F08、F04 | — | 【不明】 |
| `STG_LN_BALANCE`（貸出残高（受信）） | F03 | F09、F04 | — | 【不明】 |
| `STG_LN_REPAY_SCHED`（返済予定（受信）） | F03 | F11、F04 | — | 【不明】 |
| `STG_LN_REPAY_RESULT`（返済実績（受信）） | F03 | F10、F04 | — | 【不明】 |
| `STG_LN_COLLATERAL`（担保（受信）） | F03 | F12、F04 | — | 【不明】 |
| `STG_LN_GUARANTEE`（保証（受信）） | F03 | F13、F04 | — | 【不明】 |
| `STG_ACC_BALANCE`（預金残高（受信）） | F03 | F14、F04 | — | 【不明】 |
| `STG_ACC_TXN`（入出金明細（受信）） | F03 | F15、F04 | — | 【不明】 |
| `STG_SIN_RATING_EXT`（自己査定結果（外部表）） | —（ファイルを F40 のシェルが置く） | F40 | — | — |
| `STG_SIN_RATING`（自己査定結果（取込）） | F40 | F41、F04 | — | F40（`TRUNCATE`） |
| `DWH_CUSTOMER`（顧客（履歴）） | F05 | F05、F21、F22、F23、F33 | F05 | F05（当日登録分） |
| `DWH_CUSTOMER_CONTACT`（顧客連絡先） | F06 | F21、F22、F23 | F06 | F06 |
| `DWH_CREDIT_GROUP`（与信グループ（履歴）） | F07 | F38、F46 | F07 | — |
| `DWH_LOAN_CONTRACT`（貸出契約） | F08 | F16、F17、F19、F33、F35、F36、F39 | F08 | — |
| `DWH_LOAN_BALANCE_DAILY`（貸出残高日次） | F09（F58・F60 の交換） | F18、F19、F22、F33 | — | F50（F61） |
| `DWH_LOAN_BALANCE_WK`（貸出残高（交換用作業表）） | F09 | （F60 の交換の相手） | — | F09（`TRUNCATE`） |
| `DWH_REPAY_SCHEDULE`（返済予定） | F11 | F11、F16 | F11 | — |
| `DWH_REPAY_RESULT`（返済実績） | F10 | F11、F20 | — | F50（F61） |
| `DWH_DELINQUENCY_DAILY`（延滞状況日次） | F16 | F17、F18、F19、F20、F22、F33 | — | F16（F59）、F50（F61） |
| `DWH_DELINQ_HISTORY`（延滞履歴） | F17 | F17、F35 | F17 | — |
| `DWH_COLLATERAL`（担保） | F12 | F34 | F12 | F12 |
| `DWH_GUARANTEE`（保証） | F13 | F34 | F13 | F13 |
| `DWH_DEPOSIT_BALANCE`（預金残高日次） | F14 | F19、F20、F39 | — | F14（当日パーティション）、F50（F61） |
| `DWH_DEPOSIT_TXN`（入出金明細） | F15 | — | — | F15（同じキーの行）、F50（F61） |
| `DWH_OBLIGOR_RATING`（債務者区分（月次）） | F41 | F41（前月分）、F42、F43、F44、F21 | — | F41（当月パーティション） |
| `DWH_LOAN_MONTH_END`（貸出月末残高） | F33 | F34、F35、F36、F37、F38、F39、F41、F42、F43、F44 | — | F33（当月パーティション） |
| `DWH_COLLATERAL_ALLOC`（保全配分（月次）） | F34 | F38、F42 | — | F34（当月パーティション） |
| `DWH_CUST_KEY_MAP`（顧客キー対応表） | F21 | F21 | — | — |
| `MRT_DELINQ_SUMMARY_D`（延滞集計日次） | F18 | — | — | F18（当日パーティション）、F50（F61） |
| `MRT_DELINQ_SUMMARY_M`（延滞集計月次） | F35 | F49 | — | F35（対象月） |
| `MRT_LOAN_PORTFOLIO_M`（貸出ポートフォリオ月次） | F36 | F49 | — | F36（対象月） |
| `MRT_PROVISION_BASE_M`（引当基礎集計） | F42 | F45、F48 | — | F42（当月パーティション） |
| `MRT_OBLIGOR_MIGRATION_M`（債務者区分遷移） | F43 | — | — | F43（対象月） |
| `MRT_INDUSTRY_EXPOSURE_M`（業種別与信月次） | F37 | F47 | — | F37（対象月） |
| `MRT_LARGE_EXPOSURE_M`（大口与信月次） | F38 | F46 | — | F38（対象月） |
| `MRT_BRANCH_KPI_M`（店別KPI月次） | F39 | F49 | — | F39（対象月） |
| `MRT_CUSTOMER_EXPOSURE`（顧客別与信残高） | F19 | F21 | — | F19（`TRUNCATE`） |
| `MRT_COLLECTION_LIST`（督促対象） | F20 | F23 | — | F20（`TRUNCATE`） |
| `MRT_CUSTOMER_MSK`（分析用顧客（マスク済み）） | F21 | — | — | F21（`TRUNCATE`） |
| `RPT_DELINQ_DAILY_LIST`（延滞先日報） | F22 | F24 | — | F22（当日） |
| `RPT_COLLECTION_NOTICE`（督促リスト） | F23 | F24 | — | F23（当日） |
| `RPT_RISK_LOAN_M`（リスク管理債権（当局向け）） | F44 | F24、F49 | — | F44（対象月） |
| `RPT_SELF_ASSESS_M`（自己査定集計（当局向け）） | F45 | F24 | — | F45（対象月） |
| `RPT_LARGE_EXPOSURE_M`（大口信用供与等（当局向け）） | F46 | F24 | — | F46（対象月） |
| `RPT_PROVISION_M`（引当金算定基礎） | F48 | F24 | — | F48（対象月） |
| `RPT_INDUSTRY_LOAN_M`（業種別貸出金（当局向け）） | F47 | F24 | — | F47（対象月） |
| `RPT_MGMT_MONTHLY`（経営会議月報） | F49 | F49（前月・前年同月）、F24 | — | F49（対象月） |

（66 表。ビュー 3 本は 4.1 のとおりバッチからは読まれない。シーケンスは F54・F57・F15 が採番する）

2 つ以上の機能が書く（C・U・D）表は 11: 運用の 5 表（`CTL_PROC_DATE`: F01・F62、`CTL_JOB_RUN`: F54〜F56、`CTL_FILE_RECV`: F03・F40・F04、`CTL_FILE_SEND`: F24・F26、`CTL_ERROR_LOG`: F57・F15）と、日次の機能と F50 が書く 6 表（`DWH_LOAN_BALANCE_DAILY`、`DWH_REPAY_RESULT`、`DWH_DELINQUENCY_DAILY`、`DWH_DEPOSIT_BALANCE`、`DWH_DEPOSIT_TXN`、`MRT_DELINQ_SUMMARY_D`）。業務の表を 2 つ以上の業務の機能が書く所は、F50 を除いて無い。

### 4.4 機能のあいだの受け渡し

(a) 機能の出力をほかの機能が読むもの（ジョブネットをまたぐものだけ。同じネストジョブネットの中は 2.1 の矢印のとおり）:

| 渡す機能（ジョブ） | 受け渡すデータ | 受け取る機能（ジョブ） | 実行順序の保証 | 人の判断 |
|---|---|---|---|---|
| F01（`D01_010`） | `CTL_PROC_DATE`（処理日付管理） | 全機能 | `CDWH_DAILY` の中は `ar=` で保証。月次の 3 つのルートとの前後は保証されない | U57U1U46 |
| F03（`D02`〜`D04_020`） | STG の 11 表 | F05〜F15 | `ar=`（`JN_D02`〜`D04` → `JN_D05`〜`D07`） | — |
| F05〜F07（`JN_D05`） | `DWH_CUSTOMER`・`DWH_CUSTOMER_CONTACT`・`DWH_CREDIT_GROUP` | F21〜F23、F33、F38、F46 | 日次は `ar=`。月次（F33・F38・F46）は、それまでの夜の `CDWH_DAILY` の結果を読む | — |
| F08〜F13（`JN_D06`） | `DWH_LOAN_CONTRACT`・`DWH_LOAN_BALANCE_DAILY`・`DWH_REPAY_SCHEDULE`・`DWH_REPAY_RESULT`・`DWH_COLLATERAL`・`DWH_GUARANTEE` | F16〜F22、F33〜F36、F39 | 日次は `ar=`。月末の F33 は `D11_010` の登録で、その夜の `JN_D06` の後に動く | — |
| F14（`D07_010`） | `DWH_DEPOSIT_BALANCE` | F19・F20、F39 | 日次は `ar=`。F39 を 60 日を過ぎて流し直すと預金残高が 0 になる【推測】 | U31 |
| F16・F17（`JN_D08`） | `DWH_DELINQUENCY_DAILY`・`DWH_DELINQ_HISTORY` | F18〜F20、F22、F33、F35 | 日次は `ar=` | — |
| F33・F34（`JN_M01`） | `DWH_LOAN_MONTH_END`・`DWH_COLLATERAL_ALLOC` | F35〜F39（`JN_M03`） | `ar=`（`JN_M01` → `JN_M03`） | — |
| F33・F34（`CDWH_MONTH_END`） | 同上 | F41・F42・F43（`JN_M02`）、F44（`JN_M04`） | 保証されない（ルートが別で `ar=` が無い）。`CDWH_MONTH_RPT` は、前の月末営業日に `CDWH_MONTH_END` が終わっていることを前提にしていると考えられる【推測】 | U37 |
| F35〜F39（`CDWH_MONTH_END`） | `MRT_DELINQ_SUMMARY_M`・`MRT_LOAN_PORTFOLIO_M`・`MRT_INDUSTRY_EXPOSURE_M`・`MRT_LARGE_EXPOSURE_M`・`MRT_BRANCH_KPI_M` | F46・F47（`JN_M04`）、F49（`JN_M05`） | 保証されない（同上） | U1 |
| F41（`M02_040`） | `DWH_OBLIGOR_RATING` | F44（`M04_010`）、F21（`D09_040`） | 保証されない（`JN_M02` と `JN_M04` に `ar=` が無い。`CDWH_DAILY` とはルートが別） | U38U22 |
| F42（`M02_050`） | `MRT_PROVISION_BASE_M` | F45（`M04_020`）、F48（`M04_050`） | 保証されない（同上） | U38 |
| F44（`M04_010`） | `RPT_RISK_LOAN_M` | F49（`M05_010`） | `ar=`（`JN_M04` → `JN_M05`） | — |
| F41・F49 自身 | 前月分・前年同月分の自分の出力 | 翌月以降の F41・F43・F49 | 月をまたぐ。前の月を流し直しても、作り済みの後の月は変わらない | U39B58 |
| F54〜F56（全機能） | `CTL_JOB_RUN` | F31（`D11_050`） | `CDWH_DAILY` の中は保証。月次のジョブの行は保証されない | U57 |

(b) 同じネストジョブネットの中で同時に動く可能性があるジョブ（2.1）が、同じ業務の表に書く所: 無い【事実】。`D05_020`/`D05_030`、`D06_020`/`030`/`050`/`060`、`D07_010`/`020`、`D09_010`/`020`/`030`、`D10_010`/`020`、`M02_050`/`060`、`M03_010`〜`050`、`M04_010`〜`050`、`D11_020`/`030`/`040` は、書く表がそれぞれ別（4.3）。共通して書くのは `CTL_JOB_RUN`・`CTL_ERROR_LOG`（F54〜F57。行ごとに別の ID で、自律トランザクション）とログファイル `cdwh_<処理日>.log`（同時の追記の扱いは【不明】U51）だけである。

(c) ルートジョブネットをまたいで同時に動く可能性があるジョブが、同じテーブルを触る所（4 つのルートの間に `ar=` は無い。カレンダーが無いので、同じ日に重なるかは【推測】）:

1. `D11_050`（F31）と月次のジョブの `CTL_JOB_RUN`: `day_end.sh` は、処理日が同じで状態が `'N'` 以外の行を、プログラムで絞らずに数え、1 件でもあれば通知して 8 で終わる（`shell/day_end.sh:19,27-28`）。月末営業日に `D11_010` が登録した `CDWH_MONTH_END` のジョブ（`M01_010` など）が、`D11_050` の時点で実行中（`'R'`）なら、その行も数える。`JN_M01_MONTH_START` が `JN_D11_END` の終わりを待つなら起きず、待たないなら起きうる（`eun=` の意味は【不明】）【推測】。同じように、`CDWH_MONTH_RPT` の `JN_M04_RPT_REG`（21:00）・`JN_M05_RPT_MGMT` が `D01_010`（19:30）の後に動くと新しい処理日の行になり、`D11_050` の時点で実行中や異常の行があれば `D11_050` が異常で終わる【推測】。前の回の異常の行が残ることはB64のとおり。U57
2. `JN_M02_RATING`（18:00 から最大 180 分の受信待ち）と `D01_010`（19:30）の `CTL_PROC_DATE`・`CTL_FILE_RECV`: `load_sin.sh` は自分で処理日を取って `CTL_FILE_RECV` を `('SIN', その日)` で書き（`shell/load_sin.sh:24,56-58`）、`M02_030` の `PKG_FILE_RECV_CHECK.RUN` は、その時点の処理日で `STG_SIN_RATING`・`CTL_FILE_RECV` を引く（`plsql/pkg_file_recv_check.sql:84,109,127`）。`M02_020` と `M02_030` の間に `D01_010` が処理日を進めると、照合の行が見つからず異常で終わると考えられる【推測】。`PRC_STG_SIN_RATING_LOAD` が取る処理日（`plsql/prc_stg_sin_rating_load.sql:30`）も、シェルの処理日と違うことがある。U1
3. `M02_040`（F41）と `D09_040`（F21）の `DWH_OBLIGOR_RATING`: F41 は対象月のパーティションを切り捨ててから登録し、F21 は表全体の `BASE_MONTH` の最大の月を読む（`plsql/prc_mrt_analytics_mask.sql:69-71,119-120`）。F41 の切り捨てから確定までの間に F21 が読むと、最新の月が空で、全員の債務者区分が NULL になると考えられる【推測】。最新月の決め方そのものはU22、時間の重なりはU22
4. `M06_010`（F50、22:00）と `CDWH_DAILY` の 6 表: F50（F61）は `DWH_LOAN_BALANCE_DAILY`・`DWH_DELINQUENCY_DAILY`・`DWH_DEPOSIT_BALANCE`・`MRT_DELINQ_SUMMARY_D`・`DWH_DEPOSIT_TXN`・`DWH_REPAY_RESULT` の古いパーティションを切り捨て・削除する（DDL。`plsql/pkg_partition_util.sql:166,168`）。同じ表に、F09（交換）・F16（切り捨て）・F14・F18・F15・F10 が書き、F18〜F22・F33 が読む。同じ夜に重なると、DDL の待ちやエラーになりうる【推測】。F50 が使う処理日も、`D01_010` の前か後かで変わる。U46
5. 日次の F24 と月次の F24 の `CTL_FILE_SEND`: キーは `(FILE_ID, PROC_DATE)` で、日次と月次はファイル ID が別なので、行は重ならない【事実】（`ddl/02_ctl.sql:74-83`）。`send_file.sh` は種類で絞って未送信の行を送る（`PKG_FILE_EXPORT/` の 3.3）。

(d) 同じテーブルを、別の時刻に動く別の機能が書く所: `CTL_FILE_RECV`（F03・F40 のシェルが登録し、F04 が照合結果で更新する）、`CTL_FILE_SEND`（F24 が未送信で登録・上書きし、F26 が送信状態に更新する。F24 を送信の後に流し直すと未送信に戻り、もう一度送られるU29）、`CTL_ERROR_LOG`（F57 と F15 が同じシーケンス `SEQ_CTL_LOG_ID` で採番して書く）、`CTL_PROC_DATE`（F01 と、手で流す F62）。

(e) 前の日・前の月のデータに頼る所: F11 は `DWH_REPAY_RESULT` の合計で入金済額を出すので、F10 を同じ処理日で流し直して 2 重になると F11 の入金済額も 2 倍になり、未収額を読む F16 の延滞の判定と、返済実績を読む F20 の引落口座にも効くD8。F17 は前の日までの履歴に頼り、F16 を作り直した後に流すと主キーの重複で止まることがあるD15。F41 は前月の自分の出力、F43 は前月の F41 の出力、F49 は前月・前年同月の自分の出力を読む。F21 は払い出し済みの仮名キーを変えない。

## 5. 外とのつながり

| 相手 | 向き | 何を | 手段 | 機能 |
|---|---|---|---|---|
| 顧客管理（`cif-bat01`） | 受け取る | 顧客ファイル 3 本 | HULFT（ファイル転送の製品）`CDWHR01`〜`03` | F02・F03 |
| 融資システム（`loan-bat01`） | 受け取る | 融資ファイル 6 本 | HULFT `CDWHR04`〜`09` | F02・F03 |
| 勘定系（`core-gw01`） | 受け取る | 勘定系ファイル 2 本 | HULFT `CDWHR10`・`11` | F02・F03 |
| 審査システム（`sin-app01`） | 受け取る | 自己査定結果 1 本 | HULFT `CDWHR12` | F02・F40 |
| 営業店システム（`brn-app01`・`brn-app02`） | 送る | 延滞先日報・督促リスト | HULFT `CDWHS01`・`CDWHS02` | F24〜F26 |
| 当局報告システム | 送る | 当局向け報告 4 本 | HULFT `CDWHS03`〜`06` | F24〜F26 |
| リスク管理システム | 送る | 引当金算定基礎 | HULFT `CDWHS07` | F24〜F26 |
| 経営管理システム | 送る | 経営会議月報 | HULFT `CDWHS08` | F24・F26 |
| 営業推進部（共有フォルダ） | 置く | 延滞先一覧（氏名・連絡先を含む） | `UTL_FILE`（`DIR_CDWH_SHARE`） | F24 |
| 照会・分析・帳票の利用者 | 読まれる | ビュー 3 本、`MRT_`・`RPT_` の表、`DWH_CUSTOMER_CONTACT`（`PUBLIC`） | ロールへの `SELECT` の付与（`ddl/08_grant.sql`） | — |
| JP1/AJS3 | 登録する | `CDWH_MONTH_END` の実行登録 | `ajsentry -n` | F27 |
| 運用監視 | 知らせる | ジョブネットの異常、日次終了の異常 | `opsmsg`・`logger`（渡されていない） | F31・F32 |

### 5.1 ほかのサブシステムから使われる入口

無し（棚卸しの 8.。ほかのサブシステムから呼ばれるプログラムは見つからなかった）。

## 6. エラーと終了コード

### 6.1 終了コード

| ジョブ | PL/SQL の例外 | `sqlplus` の戻り値 | シェルの戻り値 | JP1 の判定（`jd=cod`、`wth=0`、`tho=4`） | 途切れたときの残り方 |
|---|---|---|---|---|---|
| `run_plsql.sh` を直接呼ぶ 43 ジョブのうち、下の 2 行を除く 41 | `WHEN OTHERS` で `ROLLBACK` → F56 → `RAISE`（各個別の設計書の 6.1） | 例外なら `WHENEVER SQLERROR EXIT 8 ROLLBACK` で 8、正常なら `EXIT 0` | 0・8・12（ログに接続エラーの文字があれば 12。`shell/run_plsql.sh:80-91`） | 0 は正常、8・12 は異常 | 7. のとおり（確定の単位による）。実行管理には `'R'` → `'E'` の行が残る |
| `D06_010`（F08） | 店ごとのエラーは `WHEN OTHERS THEN NULL` で捨て、次の店へ進む | 店のエラーだけなら 0 | 0 | 正常（店の失敗は JP1 に出ない）D6 | 成功した店の分は確定 |
| `D07_020`（F15） | 取引金額が数値でない行は除外して記録し、例外にしない | 0 | 0 | 正常B11 | 7. のとおり |
| `D01_010`（F01） | `PRC_SET_PROC_DATE` の例外 | `day_start.sh` の中の `run_plsql.sh` が受ける | `day_start.sh` が 0 か 8 | 8 は異常 | 確定の後にシェルで止まると処理日は進んだままD1 |
| `M02_020`（F40） | `PRC_STG_SIN_RATING_LOAD` の例外 | `load_sin.sh` の中の `run_plsql.sh` が受ける | `load_sin.sh` が 0 か 8 | 8 は異常 | `CTL_FILE_RECV` は確定済み。`TRUNCATE` の後なら `STG_SIN_RATING` は空 |
| `D02_010`・`D03_010`・`D04_010`・`M02_010`（F02） | — | — | 0（そろった）、8（180 分で時間切れ・引数の誤り） | 8 は異常 | 何も書かない |
| `D02_020`・`D03_020`・`D04_020`（F03） | — | — | 0、8（`sqlldr` が 0 以外、記録の失敗など） | 8 は異常。SQL*Loader の読み飛ばしだけでも 8 になるU2 | ファイルごとに確定 |
| `D10_040`・`M04_070`（F25） | — | — | 0、8（件数の不一致、照合する行が無い） | 8 は異常 | 何も書かない |
| `D10_050`・`M04_080`・`M05_030`（F26） | — | — | 0（送るものが 0 件でも 0）、8（送信の失敗など） | 8 は異常。送信失敗の行は次の回に送られないD19 | ファイルごとに確定 |
| `D11_010`（F27） | — | — | 0、8（フラグが取れない、登録の失敗） | 8 は異常 | JP1 の側に登録が残るかどうか |
| `D11_020`・`M06_020`（F28） | — | — | 0、4（統計情報の失敗） | 4 は警告。後続は動くと考えられる【推測】 | 辞書だけ |
| `D11_030`（F29） | — | — | 0、4（退避・削除の失敗） | 4 は警告。後続は動くと考えられる【推測】 | ファイルごと |
| `D11_040`（F30） | — | — | 常に 0 | 正常 | ファイルごと |
| `D11_050`（F31） | — | — | 0、8（`'N'` 以外の行がある、処理日が取れない） | 8 は異常 | 何も書かない（通知だけ） |
| `R_` の 17 ユニット（F32） | — | — | 常に 0 | `ty=rj` の判定は【不明】 | 通知だけ |

- 行の数の確かめ: `run_plsql.sh` を直接呼ぶジョブは 43（棚卸しの 2.2。`CDWH_DAILY` 23、`CDWH_MONTH_END` 7、`CDWH_MONTH_RPT` 12、`CDWH_MONTH_PURGE` 1）。1 行目の 41 と `D06_010`・`D07_020` で 43。`D01_010`・`M02_020` はシェルの中から `run_plsql.sh` を入れ子で呼ぶので、43 には入らない。表の 15 行で 63 ジョブと 17 ユニットをすべて覆う。
- 警告の扱い: `M02_050`（`PRV001`）、`M04_010`〜`M04_030`（`RPT0101`・`RPT0201`・`RPT0301`）、`M05_010`（`RPT0801`）は、警告を記録して 0 で終わる（終了コードの 1〜4 は使わない）。これらは 1 行目に含む。
- `ty=rj` の 17 ユニットが異常のときに通知すると考えるのは【推測】。`PKG_RPT_RISK_LOAN/` の 6.1 だけが `R_JN_M04_RPT_REG` の通知を印なしで書いている（「報告」の 2.）。

### 6.2 メッセージ

メッセージの一覧は各個別の基本設計書の 6.2 にある。全体で見たときの決まりだけを書く。

- PL/SQL のエラー・警告・情報は、F57 で `CTL_ERROR_LOG` とログファイル `cdwh_<処理日>.log` の両方に、F56 で実行管理にも残る（`PKG_CTL_COMMON/` の 6.2）。F15 だけは `CTL_ERROR_LOG` に直接書き、ログファイルにも自分で書く。
- シェルのメッセージは `batch.env` の `log_msg` で `shell_<日付>.log` と標準出力に出る。運用監視に知らせるのは F31・F32 だけ。
- コードは、まとまりごとに頭の文字が違う（例: 受信の照合 `RCV`、削除 `PRG`、当局向け報告・月報 `RPT`、引当 `PRV`）。まとまりをまたいでコードや `RAISE_APPLICATION_ERROR` の番号が重なっていないかは、この文書では確かめていない【不明】。

## 7. 止まったときと再実行

再実行の正しい手順はソースから決められないので書かない（各個別の設計書の 7.、B64）。ここでは、ジョブごとに、止まったときに確定している範囲、そのまま流し直したときに起きること、後続への影響を書く。PL/SQL を呼ぶジョブはどれも、流し直すと `CTL_JOB_RUN` に新しい行が足され、前の `'E'`・`'R'` の行は残る（F31 が数える）。

| ジョブ | 途中で止まったときに確定している範囲 | そのまま流し直したときに起きること | 後続への影響 |
|---|---|---|---|
| `D01_010`（F01） | 処理日の更新の確定の前なら戻る。後なら進んだまま | 確定の後に止まった回は、もう 1 営業日進むD1 | 以後すべてのジョブが違う処理日で動く |
| `D02_010`・`D03_010`・`D04_010`・`M02_010`（F02） | 何も書かない | フラグがそろっていればすぐ終わる | — |
| `D02_020`・`D03_020`・`D04_020`（F03） | ファイルごとに確定 | STG 表が 2 重になるかは制御ファイル次第で【不明】 | F04 の照合と F05〜F15 の入力 |
| `D02_030`・`D03_030`・`D04_030`・`M02_030`（F04） | 全部の照合の後に確定。不一致は記録してから止まる | 取込が同じなら同じ結果 | 不一致を直すには取込から |
| `D05_010`〜`D05_030`（F05〜F07） | 何も確定しない | 重ならない【事実】 | — |
| `D06_010`（F08） | 成功した店の分 | 当日分を全部もう一度反映する。重ならない | — |
| `D06_020`（F09） | 交換までは日次の表は変わらない | 当日パーティションが入れ替わる。重ならない【推測】 | — |
| `D06_030`（F10） | 全部か何も無いか | 当日分が 2 重になるD8 | F11 の入金済額が 2 倍になり、F16・F20 にも効く（4.4 の (e)） |
| `D06_040`〜`D06_060`（F11〜F13） | 全部か何も無いか | 値は変わらない（F11 は F10 が 2 重なら 2 倍で計算） | — |
| `D07_010`（F14） | 当日パーティションの切り捨ての後は空のまま確定 | 重ならない | — |
| `D07_020`（F15） | 確定の前なら何も残らない | 明細は重ならない。除外の記録は回数分増えるB18 | — |
| `D08_010`（F16） | パーティションの準備の後は当日分が空のまま確定 | 作り直す。前回の行は残らない | 後で F17 を流すと主キーの重複で止まることがあるD15 |
| `D08_020`（F17） | 何も確定しない | 延滞状況が同じなら変わらない | — |
| `D09_010`〜`D09_040`（F18〜F21） | 切り捨て・`TRUNCATE` の後は空のまま確定 | 作り直す。重ならない | F21 は、F19 が空のままだと残高が 0 になる |
| `D10_010`・`D10_020`（F22・F23） | 何も確定しない | 作り直す | `D10_030` を流すまでファイルは作り直されない |
| `D10_030`・`M04_060`・`M05_020`（F24） | 送信ファイル管理は確定しない。書いたファイルは残る | 送信の後に流すと未送信に戻り、もう一度送られるU29。月次を処理日が変わってから流すと別の処理日の行ができる | F25・F26 |
| `D10_040`・`M04_070`（F25） | 何も書かない | F26 の後に流すと 8 で終わる | — |
| `D10_050`・`M04_080`・`M05_030`（F26） | ファイルごとに送信結果まで確定 | 未送信だけ送る。送信失敗（`9`）の行は送らないD19 | 相手のシステム |
| `D11_010`（F27） | 確定は無い。登録できたかは JP1 の側 | 前の登録が済んでいれば月末処理が 2 回動く【推測】U33 | `CDWH_MONTH_END` の全ジョブ |
| `D11_020`・`D11_030`・`D11_040`・`M06_020`（F28〜F30） | 辞書・ファイルごと | 残りが処理される | F29 が消せないと翌日の受信待ちが前のフラグで進むことがあるD3 |
| `D11_050`（F31） | 何も書かない | 前の `'E'`・`'R'` の行が残る限り、また 8 で終わる【推測】 | `CDWH_DAILY` の終わり |
| `M01_010`（F33） | 切り捨ての後は対象月が空のまま確定D17 | 同じ処理日なら重ならない。処理日が進んだ後は止まる【推測】 | `JN_M03` と、`CDWH_MONTH_RPT` の F41〜F44 |
| `M01_020`（F34） | 切り捨ての後は対象月が空のまま確定 | 重ならない。対象月が同じ間は流せる【推測】 | F38・F42 |
| `M03_010`〜`M03_050`（F35〜F39） | 何も確定しない | 同じ日なら同じ内容。別の日なら最新状態の表をその日の内容で読むU31 | F46・F47・F49（自動では流し直されない） |
| `M02_020`（F40） | `CTL_FILE_RECV` は確定。`TRUNCATE` の後なら `STG_SIN_RATING` は空 | 重ならない。`M02_030` で止まって `M02_010` から流すと、フラグが無いので 180 分で時間切れになるU6 | — |
| `M02_040`（F41） | 対象月が空のまま確定 | 作り直す | F42・F43・`JN_M04`・翌月の F41・F21 は自動では流し直されないU39 |
| `M02_050`・`M02_060`（F42・F43） | F42 は対象月が空のまま確定、F43 は何も確定しない | 作り直す | F45・F48 |
| `M04_010`〜`M04_050`（F44〜F48） | 何も確定しない（警告と実行管理の行は残る） | 重ならない | `M04_060` 以降を流さないとファイルは変わらない |
| `M05_010`（F49） | 何も確定しない | 重ならない。作り済みの後の月の前月値・前年同月値は変わらないB58 | `M05_020` 以降 |
| `M06_010`（F50） | 消し終わったパーティション（DDL）。切り捨て後・削除前の 1 つは空のまま | 残ったものだけ消す【推測】 | — |
| `R_` の 17 ユニット（F32） | 通知だけ | もう一度通知する【推測】 | — |

（行の数え方: 同じ機能で確定の範囲と流し直した結果が同じジョブは 1 行にまとめ、違うもの（`D06_010`〜`D06_030`、`D08_010` と `D08_020`、`M01_010` と `M01_020`、`M02_040` と `M02_050`・`M02_060` など）は分けた。63 ジョブと 17 ユニットは、どれか 1 つの行に入っている）

## 8. 使われていない候補と保留

棚卸しの 9. と同じ（全体で見て新しく見つけたものは無い）。

| 資産 | 判断 | 理由 | 確かめる先 |
|---|---|---|---|
| `plsql/00_param.sql` | 保留 | ジョブからは呼ばれない導入用の SQL。`CTL_PARAM` の本番の値が初期値と同じかは【不明】U45 | 運用担当 |
| `ddl/install.sql` | 保留 | ジョブからは呼ばれない導入用の SQL | DBA |
| `plsql/99_grant_exec.sql` | 保留 | ジョブからは呼ばれない導入用の SQL | DBA |
| ビュー `V_CUSTOMER_MASKED`、`V_LOAN_CURRENT`、`V_DELINQ_CURRENT` | 保留 | バッチからは読まれない。照会ロールに付与 | 照会の利用部門 |
| `MST_BRANCH`（店舗マスタ） | 保留 | ビュー 2 本だけが読む | 同上 |
| `send_verify.sh` の `MONTHLY_MGMT` の分岐（F25） | 使われていない候補 | どのジョブも `MONTHLY_MGMT` で呼ばないB35 | JP1 の運用担当 |
| `PRC_SET_PROC_DATE` の `SET`（F62） | 保留 | ジョブは `NEXT` だけで呼ぶU7 | 運用担当 |
| `/cdwh/send/done` の送信ファイル | 保留 | 移した後に消す処理が無い | 運用担当 |

- どのジョブからも呼ばれない公開サブプログラム（F51〜F61）は、ほかの機能の部品として使われているので、使われていない候補には入れない。

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 3 全体の設計書） |
