#!/bin/bash
# 等 P 臂的 python 退出，立刻反序跑出厂对照臂（同窗、同靶、不重叠）
while powershell -NoProfile -Command "@(Get-CimInstance Win32_Process -Filter \"name='python.exe'\").CommandLine" 2>/dev/null | grep -q ab_run2; do sleep 20; done
sleep 15
cd /c/Users/AQ28n/Desktop/_1208 && python -u ab_run2.py X "C:\Users\AQ28n\Desktop\_1208\ab\targets.json" 8 165 > ab/armX2.out 2>&1
echo "对照臂结束" >> ab/armX2.out
