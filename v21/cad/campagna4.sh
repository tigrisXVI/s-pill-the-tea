#!/bin/bash
cd /home/claude/v21/cad
./runsim2.sh G_base 1 12 dosi=4
./runsim2.sh G_piccole 1 8 dosi=4 mix=minuscola+mini
./runsim2.sh G_tavolo3 1 8 dosi=4 tavolo=3 tavolo2=0
./runsim2.sh G_grandi 1 6 dosi=4 mix=augmentin+capsula
./runsim2.sh G_appiccicose 1 6 dosi=4 mu=0.75
./runsim2.sh G_varco22 1 6 dosi=4 exit=22
echo FINE > ../sim/FINE4
