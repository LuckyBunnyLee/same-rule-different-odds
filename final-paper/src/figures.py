import importlib
def main():
    for name in ['figure_01','figure_framework','figure_02','figure_03','figure_04','figure_05','figure_times','figure_06']:importlib.import_module(name).main()
    print('Eight retained paper figures regenerated; two review figures run after the review analyses.',flush=True)
if __name__=='__main__':main()
