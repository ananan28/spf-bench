Get-CimInstance Win32_Process -Filter "Name='bash.exe' or Name='python.exe'" |
  Where-Object { $_.CommandLine -match 'chain1208|ab_run2|sampler1208' } |
  ForEach-Object {
    $c = $_.CommandLine
    if ($c.Length -gt 90) { $c = $c.Substring(0, 90) }
    "{0}  ppid={1}  {2}" -f $_.ProcessId, $_.ParentProcessId, $c
  }
