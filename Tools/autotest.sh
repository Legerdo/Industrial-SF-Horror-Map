#!/bin/bash
# Runs the automation tests without a GPU. usage: Tools/autotest.sh [filter]
cd "$(dirname "$0")/.."; L=Game/Saved/Logs/automation.log
[ -n "$NB7_HELD" ] || exec python -c "import sys, os, subprocess; sys.path.insert(0, 'Tools'); import gate; h = gate.seat() or sys.exit('no seat'); sys.exit(subprocess.run([sys.argv[1], *sys.argv[2:]], env=dict(os.environ, NB7_HELD='1')).returncode)" "$(cygpath -w "$BASH")" "$(cygpath -m "$PWD/Tools/autotest.sh")" "$@"
E:/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe "$(cygpath -w "$PWD/Game/Brineworks.uproject")" /Game/Maps/L_NB7 -ExecCmds="Automation RunTests ${1:-Brineworks}; Quit" -unattended -nullrhi -nosplash -nosound -nopause -abslog="$(cygpath -w "$PWD/$L")" -ReportExportPath="$(cygpath -w "$PWD/Game/Saved/Automation")" >/dev/null 2>&1
grep -E "Test Completed|LogAutomationController: Error" $L | sed 's/^\[[^]]*\]\[[^]]*\]//' | cut -c1-260
P=$(grep -c "Result={Success}" $L); F=$(grep -c "Result={Fail}" $L); echo "passed $P failed $F"; [ "$F" = 0 ] && [ "$P" -ge 14 ]
