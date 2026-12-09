# 見本（sample/）の写しを、解析キットの素データの並びで、引数 -Raw のフォルダに置く。
# 正解（answer_key/）と生成の道具（src/gen/）は写さない。
param([Parameter(Mandatory)][string]$Raw)
$p = Split-Path (Split-Path $PSScriptRoot)
if (Test-Path $Raw) { Remove-Item $Raw -Recurse -Force }
$map = @{ 'jobs' = 'jp1'; 'shell' = 'shell'; 'plsql' = 'plsql\CDWH\plsql'; 'ddl' = 'plsql\CDWH\ddl'; 'transfer' = 'plsql\CDWH\data\hulft' }
foreach ($k in $map.Keys) {
    New-Item -ItemType Directory -Force "$Raw\$($map[$k])" | Out-Null
    Copy-Item "$p\sample\$k\*" "$Raw\$($map[$k])\" -Recurse -Force
}
New-Item -ItemType Directory -Force "$Raw\plsql\CDWH\docs" | Out-Null
Copy-Item "$p\sample\README.md" "$Raw\plsql\CDWH\docs\README.md"
# ルートジョブネットはファイルごとに分かれているので、割り当て表でサブシステム CDWH にまとめる
$rows = @('ユニット,サブシステム', '/CDWH,CDWH')
Get-ChildItem "$p\sample\jobs" -Filter *.ajs | ForEach-Object {
    $m = Select-String -Path $_.FullName -Pattern '^unit=([^,;]+)' -Encoding utf8 | Select-Object -First 1
    $n = $m.Matches[0].Groups[1].Value
    if ($n -ne 'CDWH') { $rows += "/$n,CDWH" }
}
[IO.File]::WriteAllLines("$Raw\subsystem_map.csv", $rows, [Text.UTF8Encoding]::new($false))
"写した数: " + (Get-ChildItem $Raw -Recurse -File).Count
Get-Content "$Raw\subsystem_map.csv" -Encoding utf8
