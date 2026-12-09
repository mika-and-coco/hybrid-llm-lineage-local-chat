# 手元の Oracle Free に見本を入れ直して、エラーの数とできた物の数を出す。
#   -Plsql を付けると sample/plsql の *.sql も流し、コンパイルの結果を出す。
param([switch]$Plsql)
$ErrorActionPreference = 'Continue'
$p = Split-Path (Split-Path $PSScriptRoot)
$pw = (Get-Content "$HOME\.oracle-sim\cdwh.pwd" -Raw).Trim()
$env:NLS_LANG = 'AMERICAN_AMERICA.AL32UTF8'; $env:ORACLE_SID = 'FREE'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$sp = if ($env:SQLPLUS) { $env:SQLPLUS } else { 'sqlplus.exe' }  # sqlplus の場所（環境変数 SQLPLUS で指定できる）
$con = "CDWH/$pw@localhost:1521/FREEPDB1"
$log = "$p\runs\ddl"; New-Item -ItemType Directory -Force $log | Out-Null

function Invoke-Dba($dir, $file, $out) {
    Push-Location $dir
    "ALTER SESSION SET CONTAINER = FREEPDB1;`n@$file`nEXIT" | & $sp -s -L "/ as sysdba" 2>&1 | Out-File "$log\$out.log" -Encoding utf8
    Pop-Location
}
function Invoke-Cdwh($dir, $file, $out) {
    Push-Location $dir
    "EXIT" | & $sp -s -L $con "@$file" 2>&1 | Out-File "$log\$out.log" -Encoding utf8
    Pop-Location
}

Push-Location $PSScriptRoot
(& $sp -s -L "/ as sysdba" "@setup_cdwh.sql" $pw 2>&1) -replace [regex]::Escape($pw), '****' | Out-File "$log\setup.log" -Encoding utf8
Pop-Location
Invoke-Dba  "$p\sample\ddl" '00_directory.sql' '00_directory'
Invoke-Cdwh "$p\sample\ddl" 'install.sql' 'install'
Invoke-Dba  "$p\sample\ddl" '08_grant.sql' '08_grant'
$logs = 'setup', '00_directory', 'install', '08_grant'

if ($Plsql) {
    # 共通部品 → ほかのプログラム → 初期値 → 権限付与 の順（README の「DDL の流し方」と同じ）
    $first = 'pkg_ctl_common.sql', 'pkg_partition_util.sql'; $last = '00_param.sql', '99_grant_exec.sql'
    $mid = Get-ChildItem "$p\sample\plsql" -Filter *.sql | Where-Object { $_.Name -notin ($first + $last) } | Sort-Object Name | ForEach-Object Name
    foreach ($f in ($first + $mid + $last)) {
        $b = [IO.Path]::GetFileNameWithoutExtension($f)
        Invoke-Cdwh "$p\sample\plsql" $f "plsql_$b"
        $logs += "plsql_$b"
    }
}
foreach ($l in $logs) {
    $n = (Select-String -Path "$log\$l.log" -Pattern 'ORA-|SP2-|PLS-|compilation errors').Count
    if ($n -gt 0 -or $l -notlike 'plsql_*') { "$l : エラーの行 = $n" }
}
$q = @"
SET PAGESIZE 0 LINESIZE 200 FEEDBACK OFF
SELECT object_type||' = '||COUNT(*)||'（INVALID '||SUM(DECODE(status,'VALID',0,1))||'）' FROM user_objects GROUP BY object_type ORDER BY 1;
SELECT 'INVALID: '||object_type||' '||object_name FROM user_objects WHERE status <> 'VALID' ORDER BY 1;
SELECT 'ERR: '||name||' L'||line||' '||SUBSTR(text,1,150) FROM user_errors WHERE attribute = 'ERROR' ORDER BY name, sequence;
EXIT
"@
$q | & $sp -s -L $con 2>&1 | Where-Object { $_ -ne '' }
