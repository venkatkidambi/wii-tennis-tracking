"""Percentile bootstrap of complete boots. No frame or point is resampled alone."""
from common import *
from random import Random
from statistics import mean,median
from math import sqrt
from itertools import chain

def quant(v,p):
    t=p*(len(v)-1)
    j=int(t)
    return v[j]+(v[min(j+1,len(v)-1)]-v[j])*(t-j)

frames=read(OUT/'frames.csv')
points=read(OUT/'points.csv')
episodes=read(OUT/'episodes.csv')
boots=sorted({r['boot'] for r in frames})
groups=[]
for b in boots:
    f=[r for r in frames if r['boot']==b and r['phase']=='target']
    e=sorted(float(r['error_px']) for r in f if r['error_px'])
    p=[r for r in points if r['boot']==b]
    gaps=[r for r in episodes if r['point'][0]==b]
    resets=[int(r['reset_delay']) for r in f if r['source']=='reinit' and r['verdict']=='pass']
    times=[int(r['delay']) for r in gaps if r['correct']=='1']
    groups.append((len(f),sum(r['verdict']=='pass' for r in f),e,sum(e),sum(x*x for x in e),
                   len(p),sum(int(r['terminal']) for r in p),len(gaps),times,
                   sum(r['source']=='reinit' for r in f),resets,sum(int(r['unscored_resets']) for r in p),
                   sum(int(r['wrong_dic']) for r in p),sum(int(r['pre_result_targets']) for r in p),
                   sum(int(r['pre_result_correct']) for r in p)))
def estimates(draw):
    a=list(zip(*draw))
    n,c=sum(a[0]),sum(a[1])
    e=sorted(chain.from_iterable(a[2]))
    k=len(e)
    delays=list(chain.from_iterable(a[8]))
    resets=list(chain.from_iterable(a[10]))
    return dict(success_pct=100*c/n,acceptance_pct=100*k/n,wrong_outputs=k-c,
        wrong_dic=sum(a[12]),wrong_given_accepted_pct=100*(k-c)/k,
        terminal_pct=100*sum(a[6])/sum(a[5]),terminal_count=sum(a[6]),
        error_mean=sum(a[3])/k,error_rms=sqrt(sum(a[4])/k),error_p95=quant(e,.95),
        return_pct=100*len(delays)/sum(a[7]),mean_return_delay=mean(delays),
        median_return_delay=median(delays),correct_reset_pct=100*len(resets)/sum(a[9]),
        mean_reset_delay=mean(resets),median_reset_delay=median(resets),
        pre_result_success_pct=100*sum(a[14])/sum(a[13]))

rng=Random(7301)
actual=estimates(groups)
draws=[rng.choices(range(len(groups)),k=len(groups)) for _ in range(5000)]
samples=[estimates([groups[i] for i in draw]) for draw in draws]
out=[]
for k,value in actual.items():
    v=sorted(s[k] for s in samples)
    out.append(dict(metric=k,estimate=round(value,6),low95=round(quant(v,.025),6),high95=round(quant(v,.975),6)))
save(OUT/'intervals.csv',out)
print((OUT/'intervals.csv').read_text())

updates=read(OUT/'serial-updates.csv')
perf=[]
for state in ('tracking','uncertain','searching','all'):
    blocks=[sorted(float(r['us']) for r in updates if r['boot']==b and
                  (state=='all' or r['before']==state)) for b in boots]
    def timing(draw):
        times=sorted(chain.from_iterable(blocks[i] for i in draw))
        return sum(times)/len(times),quant(times,.95)
    reference=timing(range(len(blocks)))
    vals=list(zip(*(timing(d) for d in draws)))
    for i,name in enumerate(('mean_us','p95_us')):
        ordered=sorted(vals[i])
        perf.append(dict(state=state,metric=name,estimate=round(reference[i],4),
                  low95=round(quant(ordered,.025),4),high95=round(quant(ordered,.975),4)))
save(OUT/'latency-intervals.csv',perf)
