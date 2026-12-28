#!/bin/bash
# Builds the standalone game into Build/Windows (no editor needed to play it). usage: Tools/package.sh [Development|Shipping]
cd "$(dirname "$0")/.."; C=${1:-Development}; export VSLANG=1033; P=$(cygpath -w "$PWD/Game/Brineworks.uproject"); O=$(cygpath -w "$PWD/Build")
cmd //c "E:\\UE_5.9\\Engine\\Build\\BatchFiles\\RunUAT.bat BuildCookRun -project=$P -noP4 -platform=Win64 -clientconfig=$C -target=Brineworks -build -nocompileeditor -skipbuildeditor -cook -map=L_NB7 -stage -pak -iostore -compressed -package -archive -archivedirectory=$O -unattended -utf8output" > Game/Saved/package.log 2>&1; R=$?
grep -E "error|Error:|Success -|Failure -|BUILD (SUCCESSFUL|FAILED)|AutomationTool exiting" Game/Saved/package.log | sort -u | cut -c1-240 | head -30; du -sm Build/Windows 2>/dev/null; exit $R
