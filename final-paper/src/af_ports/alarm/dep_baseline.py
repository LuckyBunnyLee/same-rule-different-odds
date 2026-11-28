from pathlib import Path
import runpy,sys
p=Path(__file__).resolve().parent/'dependence'/'run_alarm_dep-c.py'
sys.argv=[str(p),'baseline']
runpy.run_path(str(p),run_name='__main__')
