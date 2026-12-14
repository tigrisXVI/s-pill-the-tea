#!/bin/bash
# uso: runsim2.sh tag da a extra-args...
tag=$1; a=$2; b=$3; shift 3
mkdir -p ../sim/$tag
seq $a $b | xargs -P 2 -I{} sh -c "[ -s ../sim/$tag/{}.json ] || timeout 1200 python3 sim_pillole_v21.py {} $* 2>/dev/null | tail -1 > ../sim/$tag/{}.json"
