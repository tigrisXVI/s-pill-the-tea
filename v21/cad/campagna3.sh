#!/bin/bash
cd /home/claude/v21/cad
./runsim2.sh F_base 1 12 dosi=4
./runsim2.sh F_piccole 1 8 dosi=4 mix=minuscola+mini
./runsim2.sh F_tavolo3 1 8 dosi=4 tavolo=3 tavolo2=0
./runsim2.sh F_grandi 1 6 dosi=4 mix=augmentin+capsula
./runsim2.sh F_appiccicose 1 6 dosi=4 mu=0.75
./runsim2.sh F_varco22 1 6 dosi=4 exit=22
echo FINE > ../sim/FINE3
