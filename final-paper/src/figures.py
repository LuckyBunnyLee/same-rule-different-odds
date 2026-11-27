import importlib
def main():
    for name in ['figure_01','figure_framework','figure_02','figure_03','figure_04','figure_05','figure_times','figure_06','figure_07']:importlib.import_module(name).main()
    print('Nine paper figures regenerated.',flush=True)
if __name__=='__main__':main()
