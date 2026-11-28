from pathlib import Path
import os, json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ['REPRO_OUTPUT_DIR'])

def csv(name, **kw):
    return pd.read_csv(OUT / name, **kw)

def js(name):
    return json.loads((OUT / name).read_text(encoding='utf-8'))

def output_root():
    p = OUT / 'figures'
    p.mkdir(exist_ok=True)
    return p
import matplotlib.pyplot as plt
from matplotlib.text import Text
import json, re
INK = '#172B3A'
BLUE = '#0072B2'
ORANGE = '#D55E00'
TEAL = '#009E73'
PURPLE = '#8B6699'
GRAY = '#687783'
LIGHT = '#E8EDF0'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 8.2, 'axes.titlesize': 9.4, 'axes.titleweight': 'bold', 'axes.labelsize': 8.2, 'xtick.labelsize': 8.0, 'ytick.labelsize': 8.0, 'legend.fontsize': 8.0, 'text.color': INK, 'axes.labelcolor': INK, 'xtick.color': INK, 'ytick.color': INK, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.linewidth': 0.5, 'axes.edgecolor': '#B8C3CA', 'grid.color': LIGHT, 'grid.linewidth': 0.5, 'pdf.fonttype': 42, 'ps.fonttype': 42})

def label(c):
    return {'WCH2022': "Eugene '22", 'WCH2025': "Tokyo '25", 'WCH2013': "Moscow '13"}.get(c, ('Games' if c.startswith('OG') else 'Indoors' if c.startswith('WIC') else 'Worlds') + " '" + c[-2:])

def heading(fig, title, subtitle=None):
    fig.text(0.035, 0.987, title, va='top', fontsize=11.2, fontweight='bold')
    if subtitle:
        fig.text(0.035, 0.913, subtitle, va='top', fontsize=8, color=GRAY)

def panel(ax, letter, title, pad=7):
    ax.set_title(f'{letter}  {title}', loc='left', fontsize=9.4, pad=pad)

def clean(ax, axis='x'):
    ax.set_axisbelow(True)
    ax.grid(axis=axis)
    ax.tick_params(length=0, pad=2)

def save(fig, stem):
    assert abs(fig.get_size_inches()[0] - 6.5) < 1e-09
    fig.text(0.035, 0.012, 'Source: verified championship results and analyses.', fontsize=8, color=GRAY, va='bottom')
    fig.canvas.draw()
    from figure_compact import prepare,TARGETS,ORIGINAL_SCRIPTS
    fig,number=prepare(fig,stem)
    texts = [t for t in fig.findobj(Text) if t.get_visible() and t.get_text().strip()]
    assert min((t.get_fontsize() for t in texts)) >= 8
    panel_fonts = [ax._left_title.get_fontsize() for ax in fig.axes if ax.get_title(loc='left')]
    assert not panel_fonts or min(panel_fonts) >= 9
    dest = output_root()
    for ext in ['png', 'pdf', 'layout.json']:
        assert not (dest / (stem + '.' + ext)).exists()
    fig.savefig(dest / (stem + '.png'), dpi=300)
    fig.savefig(dest / (stem + '.pdf'), metadata={'Creator': 'SSAC compact print figures', 'Author': '', 'CreationDate': None, 'ModDate': None})
    with (dest / (stem + '.layout.json')).open('x', encoding='utf-8') as f:
        json.dump({'inches': fig.get_size_inches().tolist(), 'print_width_inches': 6.5, 'minimum_visible_text_pt': min((t.get_fontsize() for t in texts)), 'minimum_panel_title_pt': min(panel_fonts) if panel_fonts else 9.4, 'source_lines': 0, 'height_pt': TARGETS[number], 'original_script': ORIGINAL_SCRIPTS[number], 'texts': [t.get_text() for t in texts]}, f, indent=2)
    plt.close(fig)


def table(frame,name):
    frame.to_csv(output_root()/name,index=False,lineterminator="\n")
