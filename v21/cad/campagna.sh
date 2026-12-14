#!/bin/bash
cd /home/claude/v21/cad
./runsim2.sh base 1 32 dosi=4
./runsim2.sh grandi 1 8 dosi=4 mix=augmentin+capsula
./runsim2.sh piccole 1 8 dosi=4 mix=minuscola+mini
./runsim2.sh senza_sblocco 1 8 dosi=4 sblocca=0 mix=augmentin+capsula
./runsim2.sh appiccicose 1 8 dosi=4 mu=0.75
./runsim2.sh varco20 1 8 dosi=4 exit=20
./runsim2.sh varco30 1 8 dosi=4 exit=30
./runsim2.sh veloce 1 8 dosi=4 vel=2
./runsim2.sh tavolo5 1 8 dosi=4 tavolo=5 tavolo2=0
./runsim2.sh riposo3 1 8 dosi=4 riposo=3
echo FINE > ../sim/FINE
