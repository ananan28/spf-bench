$ErrorActionPreference='SilentlyContinue'
Get-CimInstance Win32_Process -Filter "Name='chrome.exe'" |
  Where-Object { $_.CommandLine -notmatch '--type=' } |
  ForEach-Object { $_.CommandLine }
