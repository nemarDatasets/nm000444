#!/usr/bin/env bash
# S5-G1 nm000444: fetch sub-UMHS0023 ses-0005 day08 .eeg (65 GB, read-only nemar get into the pod's emptyDir) and the
# sleep-score / MinutesFromStart .mat files; measure signal state over time.
set -uo pipefail
R=/voyager/ceph/groups/sdp190/bpinto/ieeg-nemar-20261005; H=$R/harness; G=$R/work/jfb1030/S5/work/G1/nm000444
source $H/laneM_env.sh >/dev/null 2>&1; laneM_setup_home >/dev/null 2>&1
export PATH="/home/bpinto/bin:/home/bpinto/bin/bun/bin:$PATH"
C=/work/c; rm -rf $C; git clone -q https://github.com/nemarDatasets/nm000444.git $C || { echo CLONE_FAIL; exit 2; }
cd $C; git log --oneline -1
$R/env/bin/python $G/mats444.py $C > $G/mats444.txt 2>&1; echo "mats rc=$?"
F=sub-UMHS0023/ses-0005/ieeg/sub-UMHS0023_ses-0005_task-ltm_acq-day08_ieeg.eeg
date -u; timeout 5000 $NEMAR dataset get -j 8 $F > $G/get.log 2>&1; echo "get rc=$?"; date -u; tail -3 $G/get.log; ls -laL $F
$R/env/bin/python $G/day08.py $C > $G/day08.json 2> $G/day08.err; echo "py rc=$?"
