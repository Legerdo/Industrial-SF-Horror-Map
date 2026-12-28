# runs the hitch route once per variant; usage: bash Tests/hitch_ab.sh name "cvar=x,cvar=y" [name cvars ...]
cd "$(dirname "$0")/.."; R=""
while [ $# -gt 1 ]; do python Tools/play.py hitch --res 2560x1440 --out hit_$1 --show --quiet 90 -- "-dpcvars=$2" 2>&1 | grep -E "exit|GPU use|FAIL|Ensure cond" ; R="$R hit_$1"; shift 2; done
python Tests/stalls.py $R
