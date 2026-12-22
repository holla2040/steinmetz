#!/bin/bash
# usage: run.sh <work> <seconds> <via cost> <bend> <seed...>    needs g++ (Ubuntu WSL)
# Order, from the repo root: export the unrouted board to <work>/route-start.brd, then
# baseline.py <work>, prep.py <work>, run.sh <work> 60 900 6 1 2 3 4, post.py <work> <work>/route/runs/*.txt,
# draw.py <work> all, verify.py <work>. Only baseline, draw, verify and rip talk to Fusion.
here="$(cd "$(dirname "$0")" && pwd)"; cd "$1/route" || exit 8; shift
g++ -std=c++20 -O3 -march=native -Wall -Wno-misleading-indentation -o /tmp/b11maze "$here/maze.cpp" || exit 9
rm -rf /tmp/b11; mkdir -p /tmp/b11; t=$1; v=$2; b=$3; shift 3
for s in "$@"; do ( /tmp/b11maze in.txt /tmp/b11/s${s}.txt $s $v $b $t > /tmp/b11/s${s}.log 2>&1; echo "seed $s exit $?: $(tail -2 /tmp/b11/s${s}.log | tr '\n' '|')" ) & done; wait
mkdir -p runs; cp /tmp/b11/* runs/
