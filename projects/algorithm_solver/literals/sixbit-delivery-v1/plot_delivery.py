"""Render the paper's two panels directly from the independent score receipt."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

here = Path(__file__).resolve().parent
args = argparse.ArgumentParser()
args.add_argument('output',type=Path)
out = args.parse_args().output
rows = [r for r in json.loads((here/'evidence/summary.json').read_text()) if r['source']=='unseen']
caps = [64,128,256]
plt.rcParams.update({'font.size':9,'font.family':'DejaVu Sans','pdf.fonttype':42})
fig, axes = plt.subplots(1,2,figsize=(7.1,3.15))
for ax, key, fit, title in zip(axes,['tokens','installed_bytes'],['ordinary_tokens','ordinary_bytes'],
                               ['Charged token units (thousands)','Installed archive (decimal kB)']):
    styles = [('frozen','bpe_exact','BPE table, exact parse','#455460','o','--'),
              ('frozen',fit,'Training menu','#973f26','s','-'),
              ('adapted',fit,'Menu fitted to each batch','#036b67','D','-')]
    if key=='installed_bytes': styles.append(('frozen','zstd_19','zstd level 19','#343434','',':'))
    for stage, method, label,color,m,ls in styles:
        values=[next(r for r in rows if r['stage']==stage and r['cap']==k)['sums'][method][key]/1000 for k in caps]
        ax.plot(range(3),values,label=label,color=color,marker=m,linestyle=ls,linewidth=1.8,markersize=5)
    ax.set_xticks(range(3),caps)
    ax.set_xlabel('Maximum dictionary entries (including ESC)')
    ax.set_title(title,fontsize=10.5,loc='left')
    ax.spines[['top','right']].set_visible(False)
    ax.grid(axis='y',alpha=.24)
handles, labels=axes[1].get_legend_handles_labels()
fig.legend(handles,labels,ncol=2,loc='lower center',frameon=False)
fig.subplots_adjust(left=.08,right=.98,top=.90,bottom=.36,wspace=.31)
fig.savefig(out,metadata={'CreationDate':None,'ModDate':None})
