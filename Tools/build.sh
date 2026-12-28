#!/bin/bash
# Compile the game module. usage: Tools/build.sh [BrineworksEditor|Brineworks] [Development]
cd "$(dirname "$0")/.."; exec python Tools/build.py "$@"
