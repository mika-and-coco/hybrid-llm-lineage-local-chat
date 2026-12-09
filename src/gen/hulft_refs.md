# HULFT 管理情報の出典（sample/transfer/*.prm）

版は **HULFT8 for UNIX/Linux** に決めた（金融の現場で多い版。オンラインマニュアルで管理情報バッチ登録の形式・各項目・コマンドを確かめられた）。2026-12-08 に hulft.com の公式オンラインマニュアルを curl（`-A "Mozilla/5.0"`）で取得して確かめた。`check.py` の `HUL_OK` は、この表に載せた項目だけを許す。

## 確かめたページ

| 記号 | ページ | URL |
|---|---|---|
| H1 | オペレーション マニュアル 管理情報バッチ登録コマンド（utliupdt、パラメーターファイルの形式・記述例） | https://www.hulft.com/help/ja-jp/HULFT-V8/UX-OPE/Content/HULFT_OPE/HULFTOpeCmd/MngmntInfoBatchReg.htm |
| H2 | 集信管理情報 | https://www.hulft.com/help/ja-jp/HULFT-V8/UX-OPE/Content/HULFT_OPE_UNIX/HULFTSysMngmntInfo/RcvMngmntInfo.htm |
| H3 | 配信管理情報 | https://www.hulft.com/help/ja-jp/HULFT-V8/UX-OPE/Content/HULFT_OPE_UNIX/HULFTSysMngmntInfo/SndMngmntInfo.htm |
| H4 | ジョブ起動情報 | https://www.hulft.com/help/ja-jp/HULFT-V8/UX-OPE/Content/HULFT_OPE_UNIX/HULFTSysMngmntInfo/JobInfo.htm |
| H5 | 詳細ホスト情報 | https://www.hulft.com/help/ja-jp/HULFT-V8/UX-OPE/Content/HULFT_OPE_UNIX/HULFTSysMngmntInfo/HostInfo.htm |
| H6 | 転送グループ情報 | https://www.hulft.com/help/ja-jp/HULFT-V8/UX-OPE/Content/HULFT_OPE_UNIX/HULFTSysMngmntInfo/TrnsGrpInfo.htm |
| H7 | 配信要求コマンド（utlsend） | https://www.hulft.com/help/ja-jp/HULFT-V8/UX-OPE/Content/HULFT_OPE/HULFTOpeCmd/SndFCmd.htm |
| H8 | 送信要求コマンド（utlrecv） | https://www.hulft.com/help/ja-jp/HULFT-V8/UX-OPE/Content/HULFT_OPE/HULFTOpeCmd/SndReqCmd.htm |
| H9 | 再送要求コマンド（utlrecv -r） | https://www.hulft.com/help/ja-jp/HULFT-V8/UX-OPE/Content/HULFT_OPE/HULFTOpeCmd/ResndReqCmd.htm |
| H10 | アドミニストレーション マニュアル 動的指定（-file には動的パラメータ指定の有効化が要る。集信側の $SNDFILE） | https://www.hulft.com/help/ja-jp/HULFT-V8/UX-ADM/Content/HULFT_ADM/System/dynamic_specification.htm |
| H11 | アドミニストレーション マニュアル ジョブ実行（集信後ジョブ、ジョブに付く環境変数 $FILEID・$FILENM・$STATUS など） | https://www.hulft.com/help/ja-jp/HULFT-V8/UX-ADM/Content/HULFT_ADM/System/job_execution.htm |
| H12 | エラーコード・メッセージ コマンド異常終了時の終了ステータス（正常は 0、4 タイムアウト、11 ファイル ID なし、20・21 同期転送の異常 など） | https://www.hulft.com/help/ja-jp/HULFT-V8/UX-ERR/Content/HULFT_ERR_UNIX/TerminStatus/TS_UnsucTermCom.htm |
| H13 | 同期転送指定時の待ち時間（utlsend・utlrecv の -w、省略時はユーティリティ応答待ち時間） | https://www.hulft.com/help/ja-jp/HULFT-V8/UX-ADM/Content/HULFT_ADM/Caution/timeout_synchronous.htm |

## 使った項目と出典

| 項目 | 使った場所 | 出典 |
|---|---|---|
| パラメーターファイルの決まり（`#` で注釈、`END` で 1 件の終わり、`項目=設定値`〔= の前後に空白を置かない〕、1 行 1 項目。{} の設定値はフルスペルか下線の文字だけ〔例 RCVTYPE=S、JOBWAIT=T〕） | 全ファイル | H1 |
| `utliupdt -f ファイル名 -r` | 各ファイルの見出しの注釈、README | H1 |
| `RCVFILE` `FILENAME` `OWNER` `GROUP` `PERM` `TRANSMODE={NEW|REP|MOD}` `ABNORMAL={DELETE|KEEP|RESTORE}` `RCVTYPE=S` `GENCTL=NO` `JOBID` `GRPID` `PASSWORD` `JOBWAIT=T` `COMMENT` | hulft_rcv.prm | H1、H2 |
| 登録モード M（追加）は「既存ファイルの最後に受信データを追加」、R（置き換え）は「既存のファイル内容を受信データに置き換え」 | B09（CDWHR07 の MOD） | H2 |
| 集信の暗号キーは配信側と同じキーを設定。配信側に暗号キーが無ければ集信側の設定は無視 | hulft_rcv.prm | H2 |
| `SNDFILE` `FILENAME` `COMP=3` `TRANSTYPE=TEXT` `KJCHNGE=N` `CLEAR=K` `GRPID` `PASSWORD` `COMMENT` | hulft_snd.prm | H1、H3 |
| 配信の暗号キーは「省略すると、ファイルは暗号化されません」 | S06（CDWHS02 に PASSWORD が無い） | H3 |
| `JOB` `COMMENT` `JOB DEF` 〜 `DEFEND`（ジョブ名は絶対パス、パラメーターは空白区切り、最大 13） | hulft_job.prm | H1、H4 |
| `HOST` `HOSTTYPE=UNIX` `KCODETYPE={SHIFT-JIS|UTF-8}` `JISYEAR=83` `CONNECTTYPE=LAN` `RCVPORT=30000` `REQPORT=31000` `COMMENT` | hulft_host.prm | H1、H5 |
| `GRP` `COMMENT` `SERVER DEF` 〜 `DEFEND` | hulft_host.prm | H1、H6 |
| ファイル ID・ジョブ ID・転送グループ ID は 50 バイト以内（V8 のファイル ID は大文字英数字）、COMMENT は 60 バイト以内、ホスト名は英数字と「-」「.」 | 全ファイル（check.py で確かめる） | H2〜H6 |
| COMMENT に日本語を入れるときは utliupdt で登録する | 全ファイル | 管理情報の設定 https://www.hulft.com/help/ja-jp/HULFT-V8/UX-OPE/Content/HULFT_OPE/HULFTSysMngmntInfo/SysMngmntInfoSet.htm |

## シェルの直しに使うコマンド（仕様の文言と、シェル側の直しの一覧に使った）

- 配信要求: `utlsend -f fileID [-p priority] [-file filename] [-t tgrp|-h hostname] [-msg0 message]… [-sync [-w time]]`（H7）。
  - `-file` は配信管理情報のファイル名を一時的に置き換える。システム動作環境設定の動的パラメータ指定（dynparam）を「動的変更可能」にする必要がある（H7、H10。設定しないと終了ステータス 25）。
  - `-sync` で同期転送（転送の終わりを待つ）。`-w` は 10〜259200 秒。時間切れのときは転送中でも戻り、転送結果はコマンドに戻らない（H7、H13）。
  - 終了ステータスは正常 0、異常は 0 以外（H12）。同期転送の異常は 20（一部）・21（すべて）、タイムアウトは 4、ファイル ID なしは 11。
- 送信要求（集信側から相手に配信を依頼）: `utlrecv -f fileID [-h hostname] [-sync [-w time]]`（H8）。今の業務は上流が配信する形なので使わない。
- 再送要求: `utlrecv -r [-h hostname] [-f fileID] [-np]`（H9）。運用手順の参考。
- 集信後ジョブ（集信管理情報の JOBID → ジョブ起動情報）は集信が正常終了したときに起動し、`$FILEID`・`$FILENM`・`$COUNT`・`$STATUS` などの環境変数が付く（H11）。このシステムでは `/bin/touch` で受信完了フラグを作るだけにしている。

## 確かめられなかった・使わなかったもの

- 旧定義の `retry = 3,300`（転送の再試行）・送信側の `on_exist`（相手側の既存ファイルの扱い）・`after_send = move:…`（送信後の移動）は、こちらの管理情報の項目に当たるものが無い（再試行はシステム動作環境設定、相手側の既存ファイルは相手の集信管理情報の登録モード）ため書いていない。送信後の移動は send_file.sh の仕事にした。
- 集信側のファイル名に日付を入れる方法（`$SNDFILE`）は、`$SNDPATH$SNDFILE` か `$SNDFILE` 単独でしか使えない（H10）ため使わず、集信ファイルは日付なしの決まった名前にした。
- 上流の配信管理情報（コード変換 R・N、暗号キー）は相手側の定義なので、このリポジトリには置かず README に書いた。
- 通信経路そのものの暗号化（システム動作環境設定）は確かめていないので触れていない。
