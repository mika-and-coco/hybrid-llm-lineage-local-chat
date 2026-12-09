# CDWH 点検の記録（見たもの・見た数・問題なしと判断した理由）

対象: `03_PLSQL_anlz/input/CDWH/`（ddl 10 本、plsql 42 本、shell 16 本、jobnet 4 本、data/hulft 4 本、docs/README.md、scan/）と、`02_shell_anlz/input/cdwh/src/ctl/*.ctl` 11 本。既出の照合は `output/CDWH/overall/99-open-issues.md`（168 件）。
指摘は `findings.csv`（SEC 21 件、OPS 8 件）。以下は観点ごとの記録で、指摘にしたものは id を書く。

## 1. 情報セキュリティ

### 認証情報の扱い
- 見たもの: 全入力（shell・plsql・jobnet・ddl・data/hulft）を `passw|pwd|secret|<user>/<pw>@|IDENTIFIED` で検索（ヒット 21 行）。batch.env の接続の変数、shell 16 本の接続のしかた。
- 平文の認証情報は run_plsql.sh の 1 か所だけ（SEC-01、既出 D4）。他のシェル（load_*・send_*・day_*・month_check・gather_stats など 13 本）は `run_sql` 経由でウォレットの別名（`/@CDWHP`・`/@CDWHP_OWN`）を使い、パスワードを持たない。
- HULFT の暗号キーは 19 件とも `@KEY_<ファイルID>@` の差し込み用の印で、値は入力に無い。差し込んだ後の登録用ファイルを消すかは手順の外で、入力からは判断できない（指摘にはしない）。
- jobnet 4 本の `env=` は `JOB_ID` だけで、認証情報を渡していない。

### 権限（最小権限・広すぎる付与・ロールの分け方）
- 見たもの: `ddl/08_grant.sql` の付与 33 行と `plsql/99_grant_exec.sql` の付与 47 行を 1 行ずつ、`ddl/00_directory.sql` のディレクトリ付与 4 行。
- 指摘: SELECT ANY TABLE（SEC-02、既出 B28）、PUBLIC への個人情報の表（SEC-03、既出 B5）、運用ロールの処理日の更新（SEC-07）、マスタの更新の付与が無い（SEC-09）、持ち主の接続をバッチに置く（SEC-10）、照会ビューに行の絞り込みが無い（SEC-05）、運用ロールのパーティション操作（SEC-11、既出 B63）。
- 問題なし: CDWH_BATCH の表の付与 4 行（CTL_PROC_DATE・CTL_JOB_RUN・CTL_FILE_RECV・CTL_FILE_SEND）は、シェルが使う操作だけに絞られている（シェルの SQL と 1 つずつ照合: load_* の MERGE、send_file の UPDATE、day_end・month_check の SELECT）。EXECUTE の付与 42 本は jobnet が呼ぶプログラムと一致し、余分は無い。ディレクトリ 4 つは CDWH にだけ付与され、ロールや PUBLIC には付いていない。帳票ロールの RPT_ 8 表は帳票画面の用途どおり（残り方は SEC-14）。PUBLIC の残り 4 行（MST_BRANCH・MST_PRODUCT・MST_CODE・MST_CALENDAR）はコードとカレンダーで個人情報を持たない。

### 個人情報の置き場・出口・読める人
- 見たもの: DDL の個人情報の列（氏名・生年月日・住所・電話・携帯・メール・勤務先・法人番号・口座番号・相手先名・保証人名・物件所在地）を持つ STG・DWH・MRT・RPT の表を列ごと（grep で列名を拾い、表の定義で確かめた）、ビュー 3 本を列ごと。ファイルの出口: UTL_FILE（pkg_file_export・pkg_ctl_common）、SQL*Loader の log/bad、外部表の log/bad、HULFT 配信 8 件、共有フォルダ。
- 指摘: SEC-02〜06、SEC-12〜19、SEC-21。共有フォルダへの延滞先一覧は既出 B33・B34 のとおりで、足す中身が無いので行にしていない（Excel の式の件だけ SEC-21）。
- 問題なし: `notify.sh` は通知にジョブ名・終了コードだけを渡し、データを渡さない（:7-9,39）。`day_end.sh` はプログラム ID と状態だけをログに出す（:38-40）。`recv_wait.sh` はファイル名だけ。`FAIL_RUN` が残す `SQLERRM` は Oracle のエラー文で、列名と長さは出るが値は出ない。自己査定の取込は除外行を行番号だけで残す（prc_stg_sin_rating_load.sql:11,65-67）。月次の CSV 6 本は集計値で個人を含まない（大口信用供与等はグループ単位）。

### マスク・仮名化
- 見たもの: V_CUSTOMER_MASKED の列 11、MRT_CUSTOMER_MSK の列 14 と作り方（prc_mrt_analytics_mask.sql 全行）、DWH_CUST_KEY_MAP。
- 指摘: SEC-04（ビューは電話・生年月日を出す）、SEC-06（円単位の残高と固定キー）、SEC-02（権限で対応表が読める、既出 B28）。
- 問題なし: MRT_CUSTOMER_MSK は顧客番号・氏名・住所・電話を持たず、年齢は 10 歳刻み、仮名キーは `SYS_GUID` の乱数で顧客番号から計算で戻せない（:55-57）。年齢帯の法人判定のずれは既出 U23。

### 転送と保存の暗号化
- 見たもの: HULFT の集信 12 件・配信 8 件を全項目、詳細ホスト 9 件。DDL の暗号化の指定。
- 指摘: SEC-13（CDWHS02 だけ暗号キーなし、既出 D20）、SEC-20（保存の暗号化が見えない）。
- 問題なし: 集信 12 件はすべて PASSWORD あり。ホスト 9 件の CONNECTTYPE・ポートはそろっている。

### 外から来た値を SQL・コマンドに組み込む所
- 見たもの: shell 16 本で SQL 文やコマンドに変数を入れる所すべて（run_plsql の呼び出し文、load_* の MERGE、send_file の UPDATE と utlsend、send_verify・day_end・month_check の SELECT、recv_wait の群）、plsql の `EXECUTE IMMEDIATE`・動的カーソル 9 か所、`UTL_FILE.FOPEN` 2 か所。
- 指摘: SEC-11（TRUNCATE_OLD の動的カーソルと HIGH_VALUE の評価、既出 B63）、SEC-21（CSV の式）。
- 問題なし: run_plsql.sh はプログラム ID・ジョブ ID を正規表現で絞り、引数の単一引用符を重ねる（:36-51）。処理日は 8 桁の数字か確かめてから SQL に入れる（load_*・send_*・day_end ほか全シェル）。トレーラ件数は数字だけの正規表現で取る。send_file.sh はファイル名を決まった形に絞ってから SQL と utlsend に渡す（:71）。notify.sh は引数をすべて形で検査する（:33-37）。TRUNCATE を `EXECUTE IMMEDIATE` で流す 5 か所は表名が固定の文字列。PKG_FILE_RECV_CHECK の群は CASE で固定の一覧に当てる。

### ログと監査
- 見たもの: CTL_JOB_RUN・CTL_ERROR_LOG の作り、LOG_ERROR の呼び出し 29 か所、DDL 全体の AUDIT・トリガーの有無、手で更新できる表の列。
- 指摘: SEC-08（手の更新に記録が無い）、SEC-12（既出 B10）、SEC-17・18。
- 問題なし: パーティション操作は実行した DDL を全部 LOG_ERROR に残す（pkg_partition_util.sql:68）。

### ファイル・フォルダの権限と残り方
- 見たもの: batch.env の umask、HULFT の OWNER/GROUP/PERM（12 件そろって cdwhbat:cdwh 640）、archive_recv・purge_log・send_file・load_sin の移動と削除、/cdwh 配下の 8 フォルダ（recv・send・send/done・log・work・archive・ctl・共有）。
- 指摘: SEC-14〜17、SEC-19。
- 問題なし: 受信の退避は 31 日、ログは 90 日で消す。退避は日付の名前のフォルダだけを対象にする正規表現で、他を消さない（archive_recv.sh:65-66）。

## 2. 運用の定義

### 順序と待ち合わせ
- 見たもの: jobnet 4 本の関連線 73 本（ルートジョブネットの直下 32〔リカバリージョブへの線 17 を含む〕、ネストの中 41。scan/jp1/order.csv と原本を照合）、`eun=` 1 つ、開始時刻 8 つ。ジョブ 63 本のうち PL/SQL を呼ぶものが読み書きする表（scan/plsql/table_access.csv）を、同じジョブネットの中で突き合わせた。
- 指摘: OPS-06（日次終了の中の余分な待ち合わせ）。
- 問題なし: 読む表を作るジョブが同じネストの中で先行に結ばれていないものは無い（D06_040←D06_030、D09_040←D09_020、D10_030←D10_010・D10_020、M01_020←M01_010、M02_040 以降←M02_030）。並列のジョブ（D05_020/030、D06_020/050/060、D07、D09_010/030、M03 の 5 本、M04_010〜050）は互いの出力を読まない。ルートの間の順序の穴（月次と日次、M02 と M04 の間）は既出 U1・U33・U37・U38・U46 のとおり。D07→D08 は延滞計算が預金を読まないので必要以上の待ちだが、害は無いので指摘にしない。

### 同じ種類の中で 1 つだけ違うもの
- 見たもの: UNIX ジョブ 63 本の sc/prm/env/etm/un/jd/wth/tho、リカバリージョブ 17 本、ネストジョブネットのスケジュール 5 つ、HULFT 集信 12・配信 8・ジョブ起動 12・ホスト 9・転送グループ 9 を全項目、制御ファイル 11 本を全行。
- 指摘: OPS-03（CDWHR07 の ABNORMAL）、OPS-04（CDWHS02 の転送グループ）、SEC-13（CDWHS02 の暗号キー）、SEC-12（除外行の記録の作り）。
- 問題なし: etm は受信待ち 4 本が 200、ほかは 120 で、受信待ちの上限 180 分に合わせた違いと読める。jd=cod・wth=0・tho=4・un=cdwhbat・env の JOB_ID はジョブ名と全部一致。リカバリージョブはネストジョブネット 17 個すべてにあり、prm がそれぞれのネスト名と一致。開始時刻を持つネストのうち D02〜D04 だけ `sh=1,ca` があるのは日ごとの周期のためで、M04 は第 3 運用日（`*3`）なので要らない。HULFT ジョブ起動 12 件の touch 先は集信のファイル名と 1 対 1。制御ファイル 11 本は CHARACTERSET・TRUNCATE・WHEN・区切り・PROC_DATE・LOAD_SEQ の書き方が同じで、列は STG 表の列と順番・名前・桁まで一致する（`03_stg.sql` と 1 列ずつ照合）。recv_wait の件数（3・6・2・1）は集信の数と一致。send_file のファイル ID 8 件と send_verify の名前の形は配信定義と一致。

### 流し直したときの重なり・欠け
- 見たもの: 制御ファイルの TRUNCATE、load_* の MERGE（処理日とファイル ID で上書き）、HULFT の TRANSMODE、send_file の状態の扱い。
- 指摘: OPS-01（後半: STG は重ならない）、OPS-02（MOD の 2 回分）。DWH 側の重なり・欠けは既出 D1・D8・D19・U29 のとおりで、足す中身は無い。
- 問題なし: 取込を流し直しても、制御ファイルが TRUNCATE、CTL_FILE_RECV が MERGE なので、STG と記録は重ならない。

### 定義どうしの食い違い（定義とシェル、定義と表）
- 見たもの: HULFT のファイル名・フォルダとシェルの変数、制御ファイルとシェル（`__PROC_DATE__` の置き換え、data= の名前）、制御ファイルと STG 表、外部表と HULFT のファイル、配信定義と send_file。
- 指摘: OPS-01、OPS-05、OPS-07、OPS-08。
- 問題なし: 集信のファイル名 12 件はシェルの `RECV_DIR` と `FILES` の組と一致。制御ファイルの `__PROC_DATE__` はシェルの sed の置き換えと一致し、PKG_FILE_RECV_CHECK が数える PROC_DATE と同じ値になる。

## 確かめきれなかった点
- SQL*Loader が読み飛ばしだけで終了コード 2 を返すこと（OPS-01）、HULFT の追加集信の異常時に DELETE がファイル全体を消すこと（OPS-03）、sqlplus のコマンド行のパスワードがプロセス一覧で見えること（SEC-01）は、製品の動きで、参考資料に無いので【推測】とした。
- DB とバッチサーバーが同じホストか、DB の監査・暗号化を DB 全体で設定しているか、照会画面が店で絞っているかは入力に無い。
