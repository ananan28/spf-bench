Get-CimInstance Win32_Process -Filter "Name='python.exe'" | ForEach-Object {
  if ($_.CommandLine -match 'ab_run2|ab_core') { "PID $($_.ProcessId)  $($_.CreationDate)  $($_.CommandLine.Substring(0,[Math]::Min(90,$_.CommandLine.Length)))" }
}
