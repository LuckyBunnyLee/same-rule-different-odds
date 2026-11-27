from pathlib import Path
import os,sys,subprocess
ROOT=Path(__file__).resolve().parents[1]
if __name__=='__main__':
    subprocess.run([sys.executable,'-B','-X','utf8',str(ROOT/'checks/prospective.py')],check=True)
