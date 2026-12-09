Get-CimInstance Win32_Process -Filter "Name='python.exe'" | ForEach-Object {
  $cl = $_.CommandLine
  if ($null -eq $cl) { $cl = '(无命令行)' }
  Write-Output ("{0} :: {1}" -f $_.ProcessId, $cl)
}
Write-Output ("CHROME_TOTAL " + @(Get-CimInstance Win32_Process -Filter "Name='chrome.exe'").Count)
