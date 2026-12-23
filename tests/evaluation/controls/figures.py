"""Static figures from saved tables. No solver or GUI is required."""
from collections import Counter
from statistics import mean

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from .analysis import write
from .cost import BASE, EXPANDED
from .report import load

LABEL = {BASE:'PLN default',EXPANDED:'PLN expanded','PLN':'PLN',
         'Jeffreys':'FG Jeffreys','Plugin':'FG Plugin','Roman':'PeTTaChainer'}
COLORS = {BASE:'#19518b',EXPANDED:'#6d56a3','PLN':'#19518b',
          'Jeffreys':'#008172','Plugin':'#ce6705','Roman':'#aa315d'}


def figures(root):
    dest = root/'followup/figures'
    a = root/'followup/analysis'
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                         'axes.titleweight':'bold','axes.titlelocation':'left','figure.dpi':140})
    def plot(name,title,xlabel,ylabel,rows,kind='line',limit=None):
        write(dest/(name+'.csv'),rows)
        fig,ax = plt.subplots(figsize=(7.4,4.3),layout='constrained')
        ax.set(title=title,xlabel=xlabel,ylabel=ylabel)
        ax.grid(axis='y',color='#dee5eb',linewidth=.7)
        ax.set_axisbelow(True)
        if kind=='bar':
            ax.bar([r['x'] for r in rows],[r['y'] for r in rows],
                   color=[COLORS.get(r.get('series'),'#19518b') for r in rows])
        else:
            bottom = [0]*5
            for i,s in enumerate(dict.fromkeys(r['series'] for r in rows)):
                data = [r for r in rows if r['series']==s]
                if isinstance(data[0]['x'],(int,float)):
                    data.sort(key=lambda r:r['x'])
                x,y = zip(*[(r['x'],r['y']) for r in data])
                args = dict(label=LABEL.get(s,s),color=COLORS.get(s,f'C{i}'))
                if kind=='stack':
                    ax.bar(x,y,bottom=bottom,**args)
                    bottom = [v+w for v,w in zip(bottom,y)]
                elif kind=='scatter':
                    ax.scatter(x,y,s=38,alpha=.85,**args)
                elif kind=='interval':
                    r = data[0]
                    ax.errorbar(x,y,yerr=[[y[0]-r['lo']],[r['hi']-y[0]]],fmt='o',capsize=6,**args)
                else:
                    ax.plot(x,y,marker=['o','s','^','D'][i%4],markersize=6-i*.6,
                            markerfacecolor='none',linestyle=['-','--',':','-.'][i%4],**args)
            if kind!='interval':
                ax.legend(loc='upper center',bbox_to_anchor=(.5,-.18),ncol=3,fontsize=8,frameon=False)
        ax.set_ylim(bottom=0,top=limit)
        if kind=='scatter':
            ax.set_xlim(left=0)
        if name=='cap':
            ax.set_xscale('log',base=2)
            ax.set_xticks(sorted(set(x)),sorted(set(x)))
        fig.savefig(dest/(name+'.png'))
        plt.close(fig)

    cells = load(root/'analysis/cells.csv')
    def point(s,x,y,**kwargs):
        return dict(series=s,x=x,y=y,**kwargs)
    def original(r):
        return r['rep']=='R1' and r['setting']=='S0' and r['policy']=='fixed'
    plot('cap','Retrieval capacity and positive acceptance','Maximum links','Accepted / 1,200',
         [point(r['arm'],8 if r['stage']=='prefix101295' else int(r['stage'][3:]),int(r['hit']))
          for r in cells if original(r) and (r['stage'].startswith('cap') or r['stage']=='prefix101295')],limit=1250)
    plot('queue','Task capacity with 100 belief slots','Task limit argument','Proofs / 1,200',
         [point(f"{s[1:]} steps, {o}",int(q[1:]),int(r['valid'])) for r in load(a/'search.csv')
          if r['mode']!=EXPANDED for q,s,o in [r['mode'].split('-')]],limit=1250)
    comparison = load(a/'comparison.csv')
    cloud = [point(r['mode'],float(r['median']),int(r['accepted'])) for r in comparison]
    cloud += [point('Native grid',float(r['median']),int(r['accepted']),config=r['mode'])
              for r in load(a/'timing.csv') if r['mode'] not in LABEL]
    plot('cost','Observed recovery and request cost','Median end-to-end time (ms)','Accepted / 1,200',
         cloud,'scatter',1250)
    plot('parts','Mean request time by component','', 'Milliseconds per request',
         [point(label,LABEL[r['mode']].replace(' ','\n'),float(r[k])) for k,label in
          [('lookup','Retrieval'),('adapt','Adaptation'),('compile_ms','Build'),('solve_ms','Solve'),
           ('extract_ms','Extraction'),('validation','Validation'),('transport_reset','Transport and reset')]
          for r in comparison],'stack')
    plot('strength','Uniform link strength at cutoff 0.50','Strength','Accepted / 1,200',
         [point(r['arm'],int(r['setting'][6:])/100,int(r['accepted'])) for r in load(a/'decisions.csv')
          if r['setting'].startswith('fixed-')],limit=1250)
    plot('confidence','Uniform link confidence at strength 1','Confidence','Accepted / 1,200',
         [point(r['arm'],float(r['c']),int(r['accepted']),lo=r['lo'],hi=r['hi'])
          for r in load(a/'confidence.csv')],limit=1250)
    curves = load(a/'curves.csv')
    for schedule in ('S0','S1','S2','S3'):
        data = [r for r in curves if r['policy']=='fixed' and r['setting'].startswith(schedule)]
        plot('threshold-'+schedule,schedule+' decisions on fixed retrieval','Decision cutoff',
             'Mean accepted / 1,200',[point(arm,float(t),mean(int(r['positive']) for r in data
             if r['arm']==arm and r['threshold']==t)) for arm in ('PLN','Jeffreys','Plugin','Roman')
             for t in sorted({r['threshold'] for r in data})],limit=1250)
    evidence = []
    for mode in (BASE,EXPANDED):
        rows = [r for r in load(a/'proofs.csv') if r['mode']==mode]
        for left,right in [(1,5),(6,10),(11,20),(21,40),(41,100)]:
            group = [r for r in rows if left<=int(r['k'])<=right]
            evidence.append(point(mode,f'{left}–{right}\n(n={len(group)})',
                                  mean(r['status']=='answer' for r in group),n=len(group)))
    plot('size','Native recovery by evidence size','Retrieved links','Fraction with valid proof',evidence,limit=1.05)
    transitions = Counter((r['before'],r['after']) for r in load(a/'filter.csv'))
    plot('filter','Filtering transitions on 1,200 targets','','Targets',
         [point('PLN',label,transitions[x,y]) for x,y,label in [('True','True','Retained'),
          ('False','True','Gained'),('True','False','Lost'),('False','False','Neither')]],'bar')
    plot('rank','Expected reciprocal rank across 12 source groups','','MRR and 95% bootstrap interval',
         [point(r['arm'],LABEL[r['arm']],float(r['delta']),lo=float(r['lo']),hi=float(r['hi']))
          for r in load(a/'rank.csv') if r['scope']=='complete'],'interval',1.02)
    limits = load(a/'limits.csv')
    plot('limits','Physical sweep limits by graph cycle rank','Independent cycles','Unconverged calls',
         [point(arm,k,sum(r['arm']==arm and int(r['cycles'])==k for r in limits))
          for arm in ('Jeffreys','Plugin') for k in (0,1,2)])
