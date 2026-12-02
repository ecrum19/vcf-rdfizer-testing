S=~/vrdev-test/rudof-spike
bash $S/groupE4.sh
bash $S/e2e4.sh 3000 12000 100000
bash $S/complete_sparql4.sh
echo CHAIN4-DONE > $S/out/chain4.done
