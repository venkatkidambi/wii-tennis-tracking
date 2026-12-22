"""Offline held-out evaluation. Reuse M7.2's exact scoring and episode definitions."""
from common import *
import sys,collections,math
from statistics import mean,median
sys.path.insert(0,str(ROOT/'milestone7.2'))
from score import metrics,gaps,latency,suffix

def review():
    code={'V':'visible','P':'partial','O':'obscured','U':'unclear','X':'unverified'}
    samples=read(OUT/'review.csv')
    tags={}
    for row in read(HERE/'visibility.csv'):
        key=row['point']
        for s,ch in zip([a for a in samples if a['point']==key],row['codes'],strict=True):
            tags[key,s['index']]=code[ch]
    assert len(tags)==len(samples)
    return tags

def summarize(group,events):
    resets=[g for g in group if g['source']=='reinit' and g['phase']=='target']
    D=[g['delay'] for g in events if g['correct']==1]
    R=[g['reset_delay'] for g in resets if g['verdict']=='pass']
    return dict(**metrics(group),episodes=len(events),resolved=len(D),
        mean_delay=round(mean(D),4) if D else '',median_delay=median(D) if D else '',
        resets=len(resets),correct_resets=len(R),unscored_resets=sum(g['source']=='reinit' and g['phase']!='target' for g in group),
        mean_reset_delay=round(mean(R),4) if R else '',
        median_reset_delay=median(R) if R else '')

def main():
    plans={p['boot']:p for p in read(HERE/'plans.csv')}
    tags=review()
    points=[];all_rows=[];resources=[];events=[];timings=[];resets=[]
    for b,p in plans.items():
        path=OUT/b
        verify(path,path/'tracks.sha256')
        labels=read(path/'labels.csv')
        stats=read(path/'resources.csv')
        resources.extend(stats)
        by_point=collections.defaultdict(list)
        for r,g in zip(read(path/'tracks.csv'),labels,strict=True):
            key=(r['point'],r['index'])
            assert key==(g['point'],g['index'])
            phase=g['phase']
            error=''; result=phase
            if phase=='target':
                result='abstain'
                if r['u']:
                    error=math.hypot(float(r['u'])-float(g['ref_u']),float(r['v'])-float(g['ref_v']))
                    result='pass' if error<=3 else 'wrong'
            r.update(**g,visibility=tags.get(key,'unreviewed'),team=p['team'],guest=p['guest'],
                     error_px=error,verdict=result,method='combined',reset_delay='')
            all_rows.append(r)
            if phase!='seed': by_point[key[0]].append(r)
        for cond,res in zip(read(path/'conditions.csv'),stats,strict=True):
            key=cond['point']; group=by_point[key]
            assert not int(cond['duplicate']) and key==res['point']
            ep=list(gaps('combined',key,group))
            last=-1
            for i,r in enumerate(group):
                if r['source']=='reinit':
                    start=next((k for k in range(last+1,i+1) if group[k]['phase']=='target'),None)
                    if r['phase']=='target': r['reset_delay']=i-start
                    next_fit=next((v for v in group[i+1:] if v['source'] in ('measured','reinit')),None)
                    resumed=next_fit and next_fit['source']=='measured'
                    resets.append(dict(point=key,frame_id=r['frame_id'],action=r['action'],verdict=r['verdict'],
                        delay=r['reset_delay'],error_px=r['error_px'],gap=i-last,
                        next_dic=next_fit['frame_id'] if resumed else '',
                        dic_verdict=next_fit['verdict'] if resumed else ''))
                if r['source'] in ('measured','reinit','continued'):last=i
            events.extend(ep)
            tail=suffix(group,lambda r:r['source'] not in ('measured','reinit','continued'))
            failed=suffix([r for r in group if r['phase']=='target'],lambda r:r['verdict']!='pass')
            timing=list(latency('combined',group,[res]))
            timings.extend(dict(point=key,**v) for v in timing)
            pre=metrics([r for r in group if r['stage']!='result'])
            points.append(dict(**cond,team=p['team'],guest=p['guest'],**summarize(group,ep),
                     terminal=int(tail>=8),terminal_error=int(failed>=8),uncommitted_tail=tail,
                     failed_tail=failed,pre_result_targets=pre['targets'],pre_result_correct=pre['correct'],
                     mean_us=timing[0]['mean_us'],p95_us=timing[0]['p95_us'],peak_mib=timing[0]['process_peak_mib']))
    save(OUT/'frames.csv',all_rows)
    data=[r for r in all_rows if r['phase']!='seed']
    save(OUT/'points.csv',points)
    save(OUT/'episodes.csv',events)
    save(OUT/'resets.csv',resets)
    save(OUT/'point-timing.csv',timings)
    save(OUT/'timing.csv',list(latency('combined',data,resources)))
    save(OUT/'resources.csv',resources)
    save(OUT/'summary.csv',[dict(boots=len(plans),points=len(points),images=len(all_rows),**summarize(data,events),
        terminal=sum(r['terminal'] for r in points),terminal_error=sum(r['terminal_error'] for r in points))])
    subsets=[]
    for field in ('team','side','stage','extended','visibility','window','boot'):
        for label in sorted({r[field] for r in data}):
            window=[r for r in data if r[field]==label]
            if any(r['phase']=='target' and r['u'] for r in window):
                subsets.append(dict(group=field,subset=label,**metrics(window)))
            else:
                vals=metrics(data)
                vals.update({k:'' for k in vals})
                n=sum(r['phase']=='target' for r in window)
                vals.update(targets=n,correct=0,accepted=0,abstained=n,wrong=0,coverage_pct=0 if n else '',success_pct=0 if n else '')
                subsets.append(dict(group=field,subset=label,**vals))
    for name,v in [('pre_result',[r for r in data if r['stage']!='result']),
                   ('single_view',[r for r in data if r['team']!='opposing']),
                   ('exact_cameras_only',[r for r in data if r['point'] not in {p['point'] for p in points if int(p['unverified'])}])]:
        subsets.append(dict(group="sensitivity",subset=name,**metrics(v)))
    save(OUT/'subsets.csv',subsets)
    save(OUT/'sources.csv',[dict(source=s,correct=sum(r['source']==s and r['verdict']=='pass' for r in data),
        wrong=sum(r['source']==s and r['verdict']=='wrong' for r in data),
        abstained=sum(r['source']==s and r['verdict']=='abstain' for r in data)) for s in sorted({r['source'] for r in data})])
    wrong=[r for r in data if r['verdict']=='wrong']
    with (OUT/'wrong.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,data[0],lineterminator='\n')
        w.writeheader();w.writerows(wrong)
    print((OUT/'summary.csv').read_text())
if __name__=='__main__':main()
