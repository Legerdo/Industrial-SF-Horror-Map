#!/bin/bash
# One round of the Z-fighting check: read placements from the level, find overlaps. usage: Tests/zf/round.sh [lines]
cd "$(dirname "$0")/../.."; python Tools/ue.py placements.py | tail -n 1; python Tests/zf/check.py > Game/Saved/zf/check.txt 2>&1; R=$?; cut -c1-215 Game/Saved/zf/check.txt | head -n ${1:-20}; exit $R
