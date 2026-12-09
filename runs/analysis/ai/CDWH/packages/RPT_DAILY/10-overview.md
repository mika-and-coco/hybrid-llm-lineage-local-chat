# RPT_DAILY 概要

> 対象: `PRC_RPT_DELINQ_DAILY_LIST`（延滞先日報作成）、`PRC_RPT_COLLECTION_NOTICE`（督促リスト作成）。
> もとにした文書: `20-basic-design.md`、`30-detail-design.md`、`40-dataflow.md`。

## 1. このパッケージは何をするか

日次の帳票の表を作る 2 本の単独のプロシージャのまとまりである（パッケージではない）。延滞先日報作成は、処理日に延滞している貸出を受け取り、顧客の氏名・電話番号・住所と商品名・元金残高を付けて、営業店向けの延滞先日報の当日分を作り直す。督促リスト作成は、処理日の督促対象を受け取り、氏名（漢字・カナ）・電話番号・携帯電話番号・住所を付け、死亡・解散の顧客を除いて、督促リストの当日分を作り直す。どちらも当日分を消してから入れ直し、ファイルは作らない。作った表は、次のジョブがファイルに書き出して営業店システムへ送る。

## 2. 全体の中での位置

```mermaid
flowchart LR
  J1([D10_010 延滞先日報<br/>run_plsql.sh])
  J2([D10_020 督促リスト<br/>run_plsql.sh])
  DD[(DWH_DELINQUENCY_DAILY<br/>延滞状況日次<br/>JN_D08_DELINQ が作る)]
  ML[(MRT_COLLECTION_LIST<br/>督促対象<br/>JN_D09 が作る)]
  CU[(DWH_CUSTOMER・DWH_CUSTOMER_CONTACT<br/>顧客（履歴）・顧客連絡先<br/>JN_D05 が作る)]
  BP[(DWH_LOAN_BALANCE_DAILY・MST_PRODUCT<br/>貸出残高日次・融資商品マスタ)]
  P1[PRC_RPT_DELINQ_DAILY_LIST<br/>延滞先日報作成]
  P2[PRC_RPT_COLLECTION_NOTICE<br/>督促リスト作成]
  R1[(RPT_DELINQ_DAILY_LIST<br/>延滞先日報)]
  R2[(RPT_COLLECTION_NOTICE<br/>督促リスト)]
  EX[D10_030 書き出し<br/>PKG_FILE_EXPORT]
  CTL[PKG_CTL_COMMON<br/>実行管理共通]
  J1 --> P1
  J2 --> P2
  DD --> P1
  BP --> P1
  CU --> P1
  CU --> P2
  ML --> P2
  P1 --> R1
  P2 --> R2
  R1 --> EX
  R2 --> EX
  P1 -.-> CTL
  P2 -.-> CTL
```

- いつ動くか: 日次。`CDWH_DAILY`（日次バッチ 融資・延滞管理、19:30 開始）の `JN_D10_RPT_DAILY`（日次帳票・送信）の先頭で、2 本が同時に動く。実際の運用日はカレンダーが渡されておらず【不明】。
- 前に動くもの: `JN_D09_MRT_DAILY`（日次集計。督促対象を作る `D09_030` を含む）。その前に、顧客の統合（`JN_D05_DWH_CUST`）、貸出の統合（`JN_D06_DWH_LOAN`）、延滞の計算（`JN_D08_DELINQ`）。
- 後に動くもの: `D10_030`（書き出し）→ `D10_040`（件数確認）→ `D10_050`（送信）。2 本の両方が正常に終わったときだけ `D10_030` が動く。

## 3. 構成

| 部品 | 数 | 中身 |
|---|---:|---|
| 公開サブプログラム | 0 | パッケージではない。単独のプロシージャが 2 本（`PRC_RPT_DELINQ_DAILY_LIST`、`PRC_RPT_COLLECTION_NOTICE`） |
| 非公開サブプログラム | 0 | — |
| パッケージ変数・定数 | 0 | パッケージ変数は無い。各プロシージャにローカルの定数 1・変数 5 |
| 読むテーブル・ファイル | 7 | `DWH_DELINQUENCY_DAILY`、`DWH_CUSTOMER`、`DWH_CUSTOMER_CONTACT`、`DWH_LOAN_BALANCE_DAILY`、`MST_PRODUCT`、`MRT_COLLECTION_LIST`、`CTL_PROC_DATE`（`GET_PROC_DATE` を通して） |
| 書くテーブル・ファイル | 2 | `RPT_DELINQ_DAILY_LIST`、`RPT_COLLECTION_NOTICE`（どちらも当日分の削除と登録）。ほかに `PKG_CTL_COMMON` を通して実行管理・エラーログ・ログファイル |
| 呼び出す外の部品 | 1 | `PKG_CTL_COMMON`（`START_RUN`、`GET_PROC_DATE`、`LOG_ERROR`、`END_RUN`、`FAIL_RUN`） |

### 呼び出し関係

```mermaid
flowchart LR
  SH[run_plsql.sh]
  P1[PRC_RPT_DELINQ_DAILY_LIST<br/>延滞先日報作成]
  P2[PRC_RPT_COLLECTION_NOTICE<br/>督促リスト作成]
  CTL[PKG_CTL_COMMON<br/>START_RUN・GET_PROC_DATE・LOG_ERROR・END_RUN・FAIL_RUN]
  SH -->|D10_010| P1
  SH -->|D10_020| P2
  P1 --> CTL
  P2 --> CTL
```

## 4. 処理の流れ

`PRC_RPT_DELINQ_DAILY_LIST`（延滞先日報作成）:

1. 実行の開始を記録し、処理日を取る。
2. 延滞先日報の処理日の行を消す（消した行があれば件数をログに残す）。
3. 処理日の延滞状況 1 件ごとに、顧客・連絡先・残高・商品を外部結合して 1 行ずつ登録する。
4. 確定し、件数を記録する。

`PRC_RPT_COLLECTION_NOTICE`（督促リスト作成）:

1. 実行の開始を記録し、処理日を取る。
2. 督促リストの処理日の行を消す。
3. 処理日の督促対象 1 件ごとに、顧客・連絡先を外部結合し、死亡・解散の顧客を除いて 1 行ずつ登録する。
4. 除いた件数をログに残し、確定し、件数を記録する。

詳しくは `30-detail-design.md` の 3.1・3.2。

## 5. 知っておくべきこと

- 住所は「住所1 + 半角空白 1 つ + 住所2」で作り、最大 401 文字になり得るが、入れ先は 400 文字である。長い住所の顧客が 1 人でもいると、その日の帳票は 1 行も作られず、書き出し・送信も止まる（`30-detail-design.md` の 5. の #1）。
- 連絡先が無い顧客の住所は、空ではなく半角空白 1 つになる（同 #3）。
- 顧客や連絡先が見つからない貸出も、氏名・電話番号が空のまま載る。延滞先日報の元金残高は、残高の行が無いと 0 になる（同 #4・#5）。
- 死亡・解散の顧客を外すのは督促リストだけで、延滞先日報には載る（同 #6）。
- 顧客（履歴）の現在の行が 1 人に 2 行あると、主キーの重複でその日の帳票が作られない。現在の行が 1 行であることは、顧客を作る側で決まる（同 #7）。
- 実行管理の記録を始める部品（`START_RUN`）の失敗は伝わらない。入力が 0 件の日は、記録が無いまま正常で終わることがある（同 #2）。
- 当日分を消して作り直すので、同じ処理日なら何度流しても同じ結果になる。ただし作り直した内容をファイルにするには `D10_030` も流す必要があり、督促リストの入力は当日分だけを持つ表である（`20-basic-design.md` の 7.）。
- 2 表とも過去の日の行を消す処理が入力に無く、氏名・電話番号・住所を含む行が積み上がる（`30-detail-design.md` の 5. の #9）。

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
| 2026-12-08 | 初版（ステップ 2 個別の設計書） |
