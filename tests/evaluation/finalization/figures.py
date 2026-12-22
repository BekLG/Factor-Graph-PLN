"""Compact plots drawn from the same CSV outputs as the numerical comparisons."""
from collections import defaultdict
from statistics import mean

from ..controls.analysis import write
from ..controls.report import load
from .paired import ALL


def figures(root):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    d = root/'finalization'
    a = d/'analysis'
    f = root/'followup/analysis'
    palette = ['#19518b','#6d56a3','#008172','#ce6705','#aa315d']
    names = ['PLN default','PLN expanded','FG Jeffreys','FG Plugin','PeTTaChainer']
    curves = defaultdict(list)
    for r in load(f/'confidence.csv'):
        curves['Confidence',r['arm'],float(r['c'])].append(int(r['accepted']))
    for r in load(root/'analysis/cells.csv'):
        if r['stage']=='cap128' and r['setting'].startswith('fixed-') and r['rep']=='R1':
            curves['Strength',r['arm'],int(r['setting'][6:])/100].append(int(r['hit']))
    for r in load(a/'native.csv'):
        if r['policy']=='focus':
            kind,v = r['setting'].split('-')
            axis,x = ('Strength',int(v)/100) if kind=='fixed' else ('Confidence',float(v))
            curves[axis,'expanded',x].append(int(r['accepted']))
    for r in load(f/'curves.csv')+load(a/'thresholds.csv'):
        if (r['policy']=='fixed' and r['setting'].startswith('S3') and
                r.get('stage','cap128')=='cap128' and r.get('rep','R1')=='R1'):
            curves['Threshold (S3)',r.get('arm','expanded'),
                   float(r.get('threshold',r.get('cut')))].append(int(r.get('positive',r.get('accepted'))))
    write(a/'curves.csv',[dict(axis=k[0],arm=k[1],x=k[2],accepted=mean(v),seeds=len(v))
                          for k,v in sorted(curves.items())])
    fig,axes = plt.subplots(1,3,figsize=(10,3.4),sharey=True)
    for ax,label in zip(axes,['Strength','Confidence','Threshold (S3)']):
        for i,arm in enumerate(ALL):
            points = sorted((x,mean(v)) for (axis,a1,x),v in curves.items() if (axis,a1)==(label,arm))
            ax.plot(*zip(*points),label=names[i],color=palette[i],marker='os^x+'[i],
                    ms=8-i,mfc='none',lw=1.6,ls=['-',':','--','-.',':'][i])
        ax.set(xlabel=label,ylim=(-45,1245),yticks=[0,300,600,900,1200])
        ax.grid(alpha=.2)
    axes[0].set_ylabel('Accepted / 1,200')
    fig.legend(*axes[0].get_legend_handles_labels(),loc='upper center',ncol=5,frameon=False)
    fig.tight_layout(rect=(0,0,1,.88))
    fig.savefig(d/'figures/sensitivity.png',dpi=155)
    plt.close(fig)
    fig,axes = plt.subplots(1,3,figsize=(10,3.45))
    rows = load(a/'population_solvers.csv')
    for ax,mode in zip(axes,['synchronous','residual']):
        ax.plot([0,1],[0,1],lw=.8,color='black')
        for arm,c in zip(ALL[2:4],palette[2:4]):
            g = [r for r in rows if r['decision_valid']=='True' and r['schedule']==mode and r['arm']==arm]
            ax.scatter([float(r['exact_probability']) for r in g],[float(r['updated_score']) for r in g],
                       s=12,c=c,alpha=.65,label=f'{arm} ({len(g)})')
        ax.axvline(.5,ls=':',color='gray')
        ax.axhline(.5,ls=':',color='gray')
        ax.set(xlim=(-.02,1.02),ylim=(-.02,1.02),xlabel='Exact probability',title=mode.title())
        ax.legend(loc='upper left',fontsize=8,frameon=False)
    axes[0].set_ylabel('Converged BP estimate')
    ax = axes[2]
    for i,arm in enumerate(('default','expanded')):
        s = [r for r in load(a/'transitions.csv') if r['setting']=='S0' and r['measure']=='proof']
        ax.bar([j+.36*i for j in range(3)],[int(r[arm+'_delta']) for r in s[:3]],.36,
               color=palette[i],label=names[i])
    ax.set(xticks=[.18,1.18,2.18],xticklabels=['All','Class','Retained'],title='Filtering effect (S0)',
           ylabel='Change in proofs',ylim=(-22,22))
    ax.axhline(0,color='black',lw=.8)
    ax.legend(loc='lower right',frameon=False,fontsize=8)
    fig.tight_layout()
    fig.savefig(d/'figures/reliability.png',dpi=155)
    plt.close(fig)
