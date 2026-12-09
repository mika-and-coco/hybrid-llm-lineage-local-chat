# PKG_DWH_CUSTOMER 概要

> 対象: まとまり 4「顧客の統合」。`PKG_DWH_CUSTOMER`（顧客統合（履歴））、`PRC_DWH_CUSTOMER_CONTACT`（顧客連絡先統合）、`PRC_DWH_CREDIT_GROUP`（与信グループ統合）。
> もとにした文書: `20-basic-design.md`、`30-detail-design.md`、`40-dataflow.md`。

## 1. このパッケージは何をするか

顧客管理から毎日全件で届く 3 つのファイル（顧客基本、住所・連絡先、与信グループ）を取り込んだ表を受け取り、DWH の顧客の表に反映する。顧客基本は、属性が変わった顧客だけ今の版を前日で閉じて新しい版を作る、有効期間つきの履歴にする。住所・連絡先は、受信と同じ最新の状態に入れ替え（受信に無いものは消す）、住所から都道府県コードを付ける。与信グループは、グループ・顧客・有効開始日の単位で登録・更新する（消さない）。できた 3 つの表は、融資・延滞の帳票、分析用の表、大口与信の集計、照会画面が読む。

## 2. 全体の中での位置

```mermaid
flowchart LR
  J[JP1 JN_D05_DWH_CUST<br/>顧客統合<br/>D05_010→D05_020・D05_030]
  SH[run_plsql.sh]
  L[load_cif.sh<br/>顧客ファイル取込]
  STG[(STG_CIF_CUSTOMER・<br/>STG_CIF_ADDRESS・STG_CIF_GROUP)]
  MC[(MST_CODE<br/>汎用コードマスタ)]
  P[PKG_DWH_CUSTOMER.RUN<br/>PRC_DWH_CUSTOMER_CONTACT<br/>PRC_DWH_CREDIT_GROUP]
  CTL[PKG_CTL_COMMON<br/>実行管理共通]
  DC[(DWH_CUSTOMER<br/>顧客（履歴）)]
  DCC[(DWH_CUSTOMER_CONTACT<br/>顧客連絡先)]
  DCG[(DWH_CREDIT_GROUP<br/>与信グループ（履歴）)]
  RPT[帳票・MRT・月末確定<br/>照会用ビュー]
  LX[大口与信の集計・報告]
  J --> SH --> P
  L --> STG --> P
  MC --> P
  P --> CTL
  P --> DC & DCC & DCG
  DC & DCC --> RPT
  DCG --> LX
```

- いつ動くか: 日次（`CDWH_DAILY`（日次バッチ 融資・延滞管理）の中。ルートは 19:30 開始、休業日は動かない）。顧客ファイルの受信・取込（`JN_D02_RECV_CIF`）が終わった後。
- 前に動くもの: `JN_D02_RECV_CIF`（顧客ファイル受信・取込）の受信待ち・取込・件数照合。
- 後に動くもの: `JN_D06_DWH_LOAN`（融資統合）、`JN_D07_DWH_ACC`（預金統合）がこのジョブネットの終了を待つ。表を読むのは、延滞先日報・督促リスト・分析用顧客（日次）、貸出月末残高確定・大口与信集計・大口信用供与等の報告（月次）、照会用顧客ビュー（`20-basic-design.md` の 3.）。

## 3. 構成

| 部品 | 数 | 中身 |
|---|---:|---|
| 公開サブプログラム | 1 | `PKG_DWH_CUSTOMER.RUN`（入口）。ほかに単独のプロシージャ 2 本（`PRC_DWH_CUSTOMER_CONTACT`、`PRC_DWH_CREDIT_GROUP`）を同じ組に入れた |
| 非公開サブプログラム | 0 | — |
| パッケージ変数・定数 | 2 | 定数 `c_program_id`、`c_max_date`（9999-12-31）。変数は無い |
| 読むテーブル・ファイル | 6 | `STG_CIF_CUSTOMER`、`STG_CIF_ADDRESS`、`STG_CIF_GROUP`、`MST_CODE`、`DWH_CUSTOMER`（今の版）、`CTL_PROC_DATE`（`PKG_CTL_COMMON` 経由） |
| 書くテーブル・ファイル | 3 | `DWH_CUSTOMER`、`DWH_CUSTOMER_CONTACT`、`DWH_CREDIT_GROUP`（ほかに、実行管理とログを `PKG_CTL_COMMON` 経由で書く） |
| 呼び出す外の部品 | 1 | `PKG_CTL_COMMON`（`START_RUN`、`GET_PROC_DATE`、`LOG_ERROR`、`END_RUN`、`FAIL_RUN` の 5 本） |

### 呼び出し関係

```mermaid
flowchart LR
  SH[run_plsql.sh] --> RUN[PKG_DWH_CUSTOMER.RUN<br/>入口]
  SH --> CON[PRC_DWH_CUSTOMER_CONTACT<br/>顧客連絡先統合]
  SH --> CGR[PRC_DWH_CREDIT_GROUP<br/>与信グループ統合]
  RUN & CON & CGR --> C1[PKG_CTL_COMMON.START_RUN<br/>GET_PROC_DATE<br/>END_RUN・FAIL_RUN]
  RUN & CON --> C2[PKG_CTL_COMMON.LOG_ERROR]
```

## 4. 処理の流れ

`PKG_DWH_CUSTOMER.RUN`（ジョブ `D05_010`）:

1. 実行管理に開始を記録し、処理日を取る。
2. 再実行に備え、この処理日に作った版を消し、この処理日に閉じた版を今の版に戻す。
3. 当日の受信と今の版を 11 項目で比べ、変わった顧客の今の版を前日で閉じる。
4. 今の版が無い顧客に、処理日から有効な新しい版を作る。
5. 確定し、件数を記録する。

`PRC_DWH_CUSTOMER_CONTACT`（ジョブ `D05_020`）:

1. 当日の受信が 0 件ならエラーで止める。
2. 都道府県コードを付けて、登録・更新する。
3. 受信に無い連絡先を消す。
4. 確定し、件数を記録する。

`PRC_DWH_CREDIT_GROUP`（ジョブ `D05_030`）:

1. 有効終了日が空なら 9999-12-31 にして、グループ・顧客・有効開始日で登録・更新する。
2. 確定し、件数を記録する。

## 5. 知っておくべきこと

- 顧客の履歴は、個人法人区分の変化を見ていない。区分だけが変わっても新しい版は作られず、今の版に古い区分が残る（`30-detail-design.md` の 5 節の #1）。
- 与信グループは、受信に無くなった行を消さない。外れた顧客がグループに残り続け、大口与信の集計に入る可能性がある【推測】（同 #3）。
- 受信の表に一意の制約が無く、受信の中に同じキーが 2 行あるとジョブが止まる。文字の日付・数値を変換できない値が 1 行あっても止まる（同 #5、#6）。
- 都道府県コードは `MST_CODE` の `PREF` の行で決めるが、初期値に行が無い。行が無ければ、エラー無く全件 NULL になる（同 #7）。
- 3 本とも、確定は最後の 1 回だけで、止まれば全部取り消す。同じ処理日でそのまま流し直してよい作り（`20-basic-design.md` の 7.）。ただし実行管理の開始の記録が失敗しても処理は進む（同 #2）。
- 顧客連絡先の表は `PUBLIC` に参照の権限があり、電話番号やメールアドレスを DB のどの利用者でも読める（同 #9）。

## 6. 設計書の案内

| 知りたいこと | 読む文書 |
|---|---|
| 機能の一覧、起動のされ方、エラーと再実行 | `20-basic-design.md` |
| サブプログラムの中の手順、業務の規則、判断が要る所 | `30-detail-design.md` |
| 書き出す項目が、もとは何で、どう編集されたか | `40-dataflow.md` |
| サブシステム全体の中でのつながり | `overall/10-system-overview.md`、`overall/30-dataflow.md` |

## 改訂の記録

| 日付 | 内容 |
|---|---|
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 4「顧客の統合」） |
