from pathlib import Path
import runpy,sys
p=Path(__file__).resolve().parent/'dependence'/'finish_alarm_dep-b.py'
sys.argv=[str(p)]
runpy.run_path(str(p),run_name='__main__')
