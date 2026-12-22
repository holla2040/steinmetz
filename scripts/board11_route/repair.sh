#!/bin/bash
# usage: repair.sh <work> <run name> <net...>    re-solve only these nets of runs/<run name>.txt
here="$(cd "$(dirname "$0")" && pwd)"; cd "$1/route" || exit 8; run=$2; shift 2
g++ -std=c++20 -O3 -march=native -Wall -Wno-misleading-indentation -o /tmp/b11maze "$here/maze.cpp" || exit 9
/tmp/b11maze in.txt runs/repair.txt 1 1600 20 25 "runs/$run.txt" "$@"
