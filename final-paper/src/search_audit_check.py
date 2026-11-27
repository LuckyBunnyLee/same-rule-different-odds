from pathlib import Path
import subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
if __name__=='__main__':subprocess.run([sys.executable,'-B','-X','utf8',str(ROOT/'checks/search_audit.py')],check=True)
