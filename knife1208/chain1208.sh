#!/bin/bash
# 串行四臂配对跑：同一批 16 条地址，顺序 N→K→Z→ZK→N（头尾各一次出厂对照，用来抵消时段漂移）。
# 每臂挂一个独立体检进程记 Chrome 副数/内存。绝不并行，绝不碰内存刀和磁盘刀。
cd /c/Users/AQ28n/Desktop/_1208 || exit 1
TGT=ab/targets16.json
LANES=8
ST=ab/chain1208.status
: > "$ST"
for ARM in N K Z ZK N; do
  TS=$(date +%H%M%S)
  echo "ARM $ARM START $TS" >> "$ST"
  python -X utf8 sampler1208.py "ab/samp_${ARM}_${TS}.jsonl" 2 5400 > "ab/samp_${ARM}_${TS}.samp.out" 2>&1 &
  SPID=$!
  case "$ARM" in
    K)  ENVV="KNIFE=K SETTLE_S=120 SETTLE_PER_ADDR=2" ;;
    Z)  ENVV="KNIFE=Z" ;;
    ZK) ENVV="KNIFE=ZK SETTLE_S=120 SETTLE_PER_ADDR=2" ;;
    *)  ENVV="KNIFE=N" ;;
  esac
  # shellcheck disable=SC2086
  env $ENVV python -u ab_run2.py P "$TGT" $LANES 165 > "ab/armP_${ARM}_${TS}.out" 2>&1
  kill $SPID 2>/dev/null
  wait $SPID 2>/dev/null
  echo "ARM $ARM END $(date +%H%M%S)" >> "$ST"
  sleep 45
done
echo "ALLDONE $(date +%H%M%S)" >> "$ST"
