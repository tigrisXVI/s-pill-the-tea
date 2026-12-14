#!/bin/bash
cd /home/claude/v21/cad
./runsim2.sh r10_tavolo5 1 6 dosi=4 riposo=10 tavolo=5 tavolo2=0
./runsim2.sh r10_piccole 1 6 dosi=4 riposo=10 mix=minuscola+mini
./runsim2.sh r10_base 1 8 dosi=4 riposo=10
./runsim2.sh r10_e22 1 6 dosi=4 riposo=10 exit=22
./runsim2.sh r10_appiccicose 1 6 dosi=4 riposo=10 mu=0.75
echo FINE > ../sim/FINE2
