from pathlib import Path
import subprocess,sys
if __name__=='__main__':subprocess.run([sys.executable,'-B','-X','utf8',str(Path(__file__).resolve().parents[1]/'checks/updated_analyses.py')],check=True)
