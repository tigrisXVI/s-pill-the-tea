#!/bin/bash
# uso: runsim.sh tag n_seeds extra-args...
tag=$1; n=$2; shift 2
mkdir -p ../sim/$tag
seq 1 $n | xargs -P 2 -I{} sh -c "timeout 1200 python3 sim_pillole_v21.py {} $* 2>/dev/null | tail -1 > ../sim/$tag/{}.json"
