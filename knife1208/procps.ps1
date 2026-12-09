Get-CimInstance Win32_Process -Filter "Name='python.exe'" | ForEach-Object {
  if ($_.CommandLine -match 'ab_core') { "PID $($_.ProcessId) since $($_.CreationDate)" }
}
"chrome count: " + (Get-Process chrome -ErrorAction SilentlyContinue).Count
$os = Get-CimInstance Win32_OperatingSystem
"free GB: " + [math]::Round($os.FreePhysicalMemory/1MB,1)
