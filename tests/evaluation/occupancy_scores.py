"""Paired forecast scoring on common origins. Labels enter only at scoring."""
from collections import defaultdict
from statistics import mean

from .splits import write
from .uncertainty_scores import calibration


def score(frames,pairs,predictions):
    if not predictions or not pairs:
        raise ValueError('empty evaluation')
    for vector in predictions.values():
        if len(vector)!=len(frames) or any(v is not None and not 0<=v<=1 for v in vector):
            raise ValueError('invalid forecast vector')
    common = [(i,j) for i,j in pairs if all(v[i] is not None for v in predictions.values())]
    labels = [frames[j].label for _,j in common]
    methods = {}
    for name,vector in predictions.items():
        ps = [vector[i] for i,_ in common]
        if ps:
            metrics = calibration(ps,labels)
            metrics['predictive_variance'] = mean(p*(1-p) for p in ps)
        else:
            metrics = dict(brier=None,nll=None,ece=None,bins=[],predictive_variance=None)
        metrics['missing_rate'] = sum(vector[i] is None for i,_ in pairs)/len(pairs)
        methods[name] = metrics
    return dict(eligible=len(pairs),common=len(common),coverage=len(common)/len(pairs),
                positives=sum(labels),negatives=len(labels)-sum(labels),methods=methods)


def report(forecasts,output):
    scores = {}
    for key,(frames,pairs,pred) in forecasts.items():
        days = defaultdict(list)
        for i,j in pairs:
            days[str(frames[i].time.date())].append((i,j))
        scores[key] = dict(total=score(frames,pairs,pred),
                           days={d:score(frames,subset,pred) for d,subset in days.items()})
    write(output,'occupancy-scores.json',scores)
    reliability(scores,output)


def reliability(scores,output):
    from matplotlib.figure import Figure
    from matplotlib.ticker import PercentFormatter
    fig = Figure(figsize=(12,4.8),layout='constrained')
    axes = fig.subplots(1,3,sharey=True)
    styles = [('prevalence','Prevalence','#656a77','s'),
              ('logistic','Logistic','#00689d','o'),
              ('independent','Independent frame','#c45c08','^'),
              ('filtered','HMM filter','#087956','D')]
    for ax,h in zip(axes,(0,5,15)):
        total = scores[f'aligned/chronological/{h}/clean']['total']
        ax.plot([0,1],[0,1],ls='--',color='#979ca7',lw=1)
        for key,title,color,marker in styles:
            bins = [b for b in total['methods'][key]['bins'] if b['count']]
            x = [b['predicted'] for b in bins]
            y = [b['observed'] for b in bins]
            ax.plot(x,y,lw=1,color=color,alpha=.75)
            ax.scatter(x,y,s=[15+200*b['count']/total['common'] for b in bins],
                       label=title,marker=marker,c=color,edgecolor='white',linewidth=.6,zorder=3)
        ax.set(xlim=(-.04,1.04),ylim=(-.04,1.04),xlabel='Mean forecast',
               title=f'{h} min  ·  {total["common"]:,} origins',aspect='equal')
        ax.xaxis.set_major_formatter(PercentFormatter(1))
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.grid(alpha=.15)
        ax.spines[['right','top']].set_visible(False)
    axes[0].set_ylabel('Observed occupancy')
    fig.suptitle('Occupancy reliability  |  Aligned validation days, clean sensors',fontsize=15)
    fig.legend(*axes[0].get_legend_handles_labels(),loc='outside lower center',ncol=4,frameon=False)
    fig.savefig(output/'occupancy-reliability.png',dpi=160)
