-- ====================================================================
-- 00_directory.sql  ディレクトリ・オブジェクト
-- 実行ユーザー: 基盤管理者
-- ====================================================================
SET DEFINE OFF

-- 受信ファイル（外部表の参照先を含む）
CREATE OR REPLACE DIRECTORY DIR_CDWH_RECV AS '/cdwh/recv';
-- 送信ファイル（ファイル転送で送る前の置き場）
CREATE OR REPLACE DIRECTORY DIR_CDWH_SEND AS '/cdwh/send';
-- ログ
CREATE OR REPLACE DIRECTORY DIR_CDWH_LOG AS '/cdwh/log';
-- 営業推進部との共有フォルダ（ファイルサーバーをマウント）
CREATE OR REPLACE DIRECTORY DIR_CDWH_SHARE AS '/mnt/share/eigyo/cdwh';
GRANT READ ON DIRECTORY DIR_CDWH_RECV TO CDWH;
GRANT READ, WRITE ON DIRECTORY DIR_CDWH_SEND TO CDWH;
GRANT READ, WRITE ON DIRECTORY DIR_CDWH_LOG TO CDWH;
GRANT READ, WRITE ON DIRECTORY DIR_CDWH_SHARE TO CDWH;
