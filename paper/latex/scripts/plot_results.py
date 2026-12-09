"""Render vector publication figures from the manuscript's evidence snapshots."""
import os
import hashlib
import json
import matplotlib
os.environ.setdefault('MPLBACKEND', 'Agg')
from pathlib import Path
import matplotlib.pyplot as plt
from manuscript_evidence import rows, synthesis, PROJECT


def main():
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
                         'axes.spines.right':False,'pdf.fonttype':42,'savefig.bbox':'tight'})
    target=PROJECT/'figures'
    data={(r['dataset'],r['mode']):r for r in rows('software_accuracy.csv') if r['family']=='independent' and r['partition']=='test'}
    fig,axes=plt.subplots(1,2,figsize=(5.6,3.0),sharey=False,layout='constrained')
    for ax,dataset,title,patch,classes in zip(axes,['har','speech'],['(a) Human activity','(b) Speech commands'],[36,80],[6,35]):
        for mode,label,n,depth,color,marker in [('quality','Quality',32,4,'#284b63','o'),('balanced','Balanced',26,4,'#99552b','s'),('energy_saver','Energy-Saver',20,2,'#2d6a4f','^')]:
            mac=32*131072+2*32*32*128+(depth-1)*(n*131072+2*n*n*128)+(4096 if n<32 else 0)+32*patch*128+128*classes
            row=data[(dataset,mode)]
            ax.errorbar(mac/1e6,float(row['accuracy_percent']),yerr=float(row['accuracy_sd_points']),capsize=3,marker=marker,color=color,label=label,linestyle='none',markersize=6)
        ax.set_title(title);ax.set_xlabel('Tensor MAC products (millions)');ax.set_ylabel('Test accuracy (%)');ax.grid(axis='y',alpha=.25)
        ax.set_xlim(5.8,19.5)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='outside lower center', ncol=3, fontsize=9, frameon=False)
    fig.savefig(target/'accuracy_macs.pdf',metadata={'CreationDate':None,'ModDate':None});plt.close(fig)
    records=synthesis();fig,axes=plt.subplots(1,2,figsize=(5.6,2.6),layout='constrained')
    labels=[r['revision'] for r in records]
    axes[0].bar(labels,[r['resources']['lut']['percent'] for r in records],color=['#9d4444','#59798e','#2d6a4f'],width=.6)
    axes[0].axhline(100,color='black',linestyle='--',linewidth=1)
    axes[0].set_ylabel('Total LUT capacity used (%)');axes[0].set_title('(a) Synthesis resources');axes[0].tick_params(axis='x',labelsize=8)
    axes[0].set_ylim(0,125)
    axes[1].bar(labels,[r['wns'] for r in records],color=['#9d4444','#59798e','#2d6a4f'],width=.6)
    axes[1].axhline(0,color='black',linewidth=1);axes[1].set_ylabel('Worst setup slack (ns)');axes[1].set_title('(b) Requested 5 ns clock');axes[1].tick_params(axis='x',labelsize=8)
    axes[1].set_ylim(min(r['wns'] for r in records)-.6,.5)
    for ax in axes:ax.set_xlabel('RTL revision');ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
    fig.savefig(target/'synthesis_progress.pdf',metadata={'CreationDate':None,'ModDate':None});plt.close(fig)
    inputs=['data/software_accuracy.csv']+[f'data/synthesis/{e}/{n}' for e in ['A','B','C'] for n in ['wrapper_device_utilization.rpt','wrapper_synthesized_timing.rpt']]
    outputs=['figures/accuracy_macs.pdf','figures/synthesis_progress.pdf']
    digest=lambda p:hashlib.sha256((PROJECT/p).read_bytes()).hexdigest()
    (PROJECT/'data/figure_provenance.json').write_text(json.dumps({
        'generator':'scripts/plot_results.py','generator_sha256':digest('scripts/plot_results.py'),
        'matplotlib':matplotlib.__version__,'inputs':{p:digest(p) for p in inputs},
        'outputs':{p:digest(p) for p in outputs}},indent=2)+'\n')
    print('Rendered two vector figures from hashed snapshots')


if __name__=='__main__':main()
