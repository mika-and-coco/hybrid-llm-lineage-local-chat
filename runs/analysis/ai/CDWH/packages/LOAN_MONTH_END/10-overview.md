# LOAN_MONTH_END 概要

> 対象: まとまり 11「月末の確定」。`PRC_LOAN_MONTH_END`（貸出月末残高確定）、`PRC_COLLATERAL_ALLOC`（保全配分）、シェル `month_check.sh`（月末判定）。
> もとにした文書: `20-basic-design.md`、`30-detail-design.md`、`40-dataflow.md`。

## 1. このパッケージは何をするか

日次バッチの最後に、処理日が月末営業日かを月末処理日フラグで確かめ、月末営業日なら月末処理のジョブネットを JP1/AJS3 に登録します。月末処理では、まず月末営業日の貸出残高に契約・商品・顧客・延滞の属性を付けて、貸出ごとに 1 行の「貸出月末残高」を対象月に確定します。続いて、その月末の債権額（元金残高＋未収利息）に、担保の処分可能見込額を先に、残りに保証会社の保証を充て、担保・保証ごとの「保全配分」を確定します。どちらも対象月のパーティションを空にしてから入れ直す作りで、月次の集計・債務者区分・引当・当局向け報告が、この 2 つの表を読みます。

## 2. 全体の中での位置

```mermaid
flowchart LR
  D11[JN_D11_END / D11_010<br/>月末判定<br/>month_check.sh]
  PD[(CTL_PROC_DATE<br/>処理日付管理)]
  DAILY[(日次の DWH_<br/>貸出残高日次・貸出契約・<br/>顧客（履歴）・延滞状況日次)]
  CG[(DWH_COLLATERAL 担保<br/>DWH_GUARANTEE 保証<br/>MST_COLLATERAL_TYPE)]
  LME[M01_010<br/>PRC_LOAN_MONTH_END<br/>貸出月末残高確定]
  CAL[M01_020<br/>PRC_COLLATERAL_ALLOC<br/>保全配分]
  ME[(DWH_LOAN_MONTH_END<br/>貸出月末残高)]
  CA[(DWH_COLLATERAL_ALLOC<br/>保全配分（月次）)]
  M03[JN_M03_MRT_MONTHLY<br/>月次集計]
  RPT[CDWH_MONTH_RPT<br/>債務者区分・引当・報告]
  PD --> D11
  D11 -->|ajsentry -n で登録| LME
  DAILY --> LME --> ME --> CAL
  CG --> CAL --> CA
  ME --> M03
  ME --> RPT
  CA --> M03
  CA --> RPT
```

- いつ動くか: 月末判定は毎日の日次の最後（`JN_D11_END` の最初のジョブ）。貸出月末残高確定と保全配分は、月末判定が月末営業日に登録したときだけ、その夜に動く（`CDWH_MONTH_END` はスケジュールなし）。
- 前に動くもの: 同じ処理日の日次（顧客統合、貸出契約・貸出残高・担保・保証の統合、延滞計算）と、処理日を進める `D01_010`（処理日更新）。
- 後に動くもの: `JN_M03_MRT_MONTHLY`（月次集計）。第 3 運用日の `CDWH_MONTH_RPT` の債務者区分・引当基礎・当局向け報告（JP1 の定義では月末処理の終わりを待たない）。

## 3. 構成

| 部品 | 数 | 中身 |
|---|---:|---|
| 公開サブプログラム | 0 | パッケージではない。単独プロシージャ 2（`PRC_LOAN_MONTH_END`、`PRC_COLLATERAL_ALLOC`） |
| 非公開サブプログラム | 0 | — |
| パッケージ変数・定数 | 0 | ローカルの定数 4（各プロシージャに `c_program_id`・`c_table_name`）と変数 11（`30-detail-design.md` の 2.） |
| 読むテーブル・ファイル | 10 | `CTL_PROC_DATE`、`DWH_LOAN_BALANCE_DAILY`、`DWH_LOAN_CONTRACT`、`MST_PRODUCT`、`DWH_CUSTOMER`、`DWH_DELINQUENCY_DAILY`、`DWH_LOAN_MONTH_END`、`DWH_COLLATERAL`、`MST_COLLATERAL_TYPE`、`DWH_GUARANTEE` |
| 書くテーブル・ファイル | 3 | `DWH_LOAN_MONTH_END`、`DWH_COLLATERAL_ALLOC`、シェルのログ `/cdwh/log/shell_YYYYMMDD.log`（ほかに `PKG_CTL_COMMON` 経由で `CTL_JOB_RUN`） |
| 呼び出す外の部品 | 3 | `PKG_CTL_COMMON`（実行管理共通）、`PKG_PARTITION_UTIL`（パーティション操作共通）、JP1/AJS3 の `ajsentry` |

### 呼び出し関係

```mermaid
flowchart LR
  MC[month_check.sh<br/>月末判定] -->|ajsentry -n| JP1[CDWH_MONTH_END]
  JP1 --> RP[run_plsql.sh]
  RP --> LME[PRC_LOAN_MONTH_END<br/>貸出月末残高確定]
  RP --> CAL[PRC_COLLATERAL_ALLOC<br/>保全配分]
  LME --> CTL[PKG_CTL_COMMON<br/>START_RUN / GET_PROC_DATE /<br/>GET_PROC_MONTH / END_RUN / FAIL_RUN]
  CAL --> CTL
  LME --> PU[PKG_PARTITION_UTIL<br/>ENSURE_PARTITION / TRUNCATE_FOR]
  CAL --> PU
```

## 4. 処理の流れ

`month_check.sh`（月末判定）:

1. 処理日付管理から月末処理日フラグを読む。
2. `1` なら `CDWH_MONTH_END` を登録し、`0` なら何もしない。それ以外か、登録できなければ異常で終わる。

`PRC_LOAN_MONTH_END`（貸出月末残高確定）:

1. 処理日を基準日、その月初日を対象月とし、処理日付管理の対象月と違えば止まる。
2. 対象月のパーティションを空にする（ここで確定する）。
3. 基準日の貸出残高に契約・商品・顧客・延滞を結合し、元金残高 0 で実行中でない貸出を外して登録する。
4. 確定し、件数を実行管理に記録する。

`PRC_COLLATERAL_ALLOC`（保全配分）:

1. 処理日付管理の対象月を使う（月末営業日かは確かめない）。対象月のパーティションを空にする。
2. 貸出ごとの債権額に、担保の処分可能見込額を保全充当順位・担保番号の順に充てる。
3. 残りに、暦の末日に有効な保証会社の保証を保証番号の順に充てる。
4. 充当額が 0 より大きいものを登録し、確定して件数を記録する。

## 5. 知っておくべきこと

- 2 本とも、対象月を空にしてから入れ直す。空にする所で確定するので、登録の途中で失敗すると対象月は空のまま残る。第 3 運用日の報告は月末処理の終わりを待たない（`30-detail-design.md` の 5. の #1）。
- 実行開始の記録（`START_RUN`）が失敗すると、実行 ID が空のまま登録しようとして止まる。記録の失敗で本処理を止めない、という共通部品の見出しの方針と合わない（同 #2）。
- 貸出月末残高確定は、処理日が進むと「月末営業日ではない」で止まり、流し直せない。保全配分は対象月が同じあいだ流せるが、担保・保証は流した時点の内容を読む（同 #8）。
- 月末営業日の判定が、月末判定はフラグ、貸出月末残高確定は対象月、と別の列で行われる（同 #12）。
- 保証の有効判定は、月末営業日ではなく対象月の暦の末日で行う（同 #3）。
- 対象外の条件は「元金残高 0 で実行中以外」で、完済だけでなく取消なども外し、未収利息は見ない（同 #4）。
- 充当順（`ALLOC_SEQ`）は、充当額 0 の担保・保証も数えて振るので、番号が飛ぶことがある（同 #6）。
- 月末判定の `ajsentry` はパスを付けずに呼び、`batch.env` が `PATH` を置き換える。`JN_M01_MONTH_START` の `eun=` の意味も参考資料に無い（同 #10、#11）。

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
| 2026-12-08 | 初版（ステップ 2 個別の設計書。まとまり 11「月末の確定」） |
