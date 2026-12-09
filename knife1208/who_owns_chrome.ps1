$ErrorActionPreference = 'SilentlyContinue'
$all = Get-CimInstance Win32_Process
$ids = @{}
foreach ($p in $all) { $ids[[int]$p.ProcessId] = $p }
$mine = Get-Process -Id 60452
$chrome = $all | Where-Object { $_.Name -eq 'chrome.exe' }
function Root($proc, $depth) {
    $cur = $proc
    for ($i = 0; $i -lt $depth; $i++) {
        $par = $ids[[int]$cur.ParentProcessId]
        if ($null -eq $par) { return 'ORPHAN' }
        if ($par.Name -eq 'chrome.exe') { $cur = $par } else { return $par }
    }
    return $cur
}
$byRoot = @{}
foreach ($c in $chrome) {
    $r = Root $c 40
    if ($r -eq 'ORPHAN') { $key = '孤儿(chrome 但祖先链断了)' }
    elseif ($r.ProcessId -eq 60452) { $key = '我的跑批 (ab_run2 U2)' }
    elseif ($r.Name -eq 'explorer.exe') { $key = '他自己双击的 Chrome' }
    else { $key = '别的程序: ' + $r.Name }
    if (-not $byRoot.ContainsKey($key)) { $byRoot[$key] = @(0, 0) }
    $byRoot[$key][0] = $byRoot[$key][0] + 1
    $byRoot[$key][1] = $byRoot[$key][1] + [math]::Round($c.WorkingSetSize / 1MB, 0)
}
Write-Output ('chrome.exe 总数: ' + $chrome.Count)
foreach ($k in $byRoot.Keys) {
    Write-Output ('  ' + $k + '  进程 ' + $byRoot[$k][0] + ' 个  工作集 ' + $byRoot[$k][1] + ' MB')
}
$os = Get-CimInstance Win32_OperatingSystem
Write-Output ('可用物理内存 ' + [math]::Round($os.FreePhysicalMemory / 1MB, 2) + ' GB / 总 ' + [math]::Round($os.TotalVisibleMemorySize / 1MB, 2) + ' GB')
