"""Offline evaluation only. The native tracker and replay do not import this file."""
import hashlib
import itertools
from math import hypot,sqrt
from statistics import mean,median
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from replay import read,save,METHODS,M7,ROOT
OUT=HERE/"results"


def verify(directory,manifest):
    for line in (directory/manifest).read_text().splitlines():
        digest,name=line.split()
        if hashlib.sha256((directory/name).read_bytes()).hexdigest()!=digest:
            raise ValueError(name+" has changed")


def p95(a):
    a=sorted(a)
    k=.95*(len(a)-1)
    j=int(k)
    return a[j]+(k-j)*(a[min(len(a)-1,j+1)]-a[j])


def metrics(rows):
    scored=[r for r in rows if r['phase']=='target']
    errors=[r['error_px'] for r in scored if r['error_px']!='']
    n=len(scored)
    correct=sum(r['verdict']=='pass' for r in scored)
    bad=[r for r in scored if r['verdict']=='wrong']
    return dict(targets=n,correct=correct,success_pct=round(100*correct/n,3),accepted=len(errors),
        coverage_pct=round(100*len(errors)/n,3),abstained=n-len(errors),wrong=len(bad),
        wrong_dic=sum(r['source']=='measured' for r in bad),
        wrong_pred=sum(r['source']=='verified' for r in bad),
        wrong_rgb=sum(r['source'] in ('reinit','continued') for r in bad),
        held_outputs=sum(r['phase']=='held' and bool(r['u']) for r in rows),
        mean_px=round(mean(errors),5),rms_px=round(sqrt(mean(e**2 for e in errors)),5),
        p95_px=round(p95(errors),5),max_px=round(max(errors),5))


def latency(method,rows,resources):
    info=[r for r in resources if r['method']==method]
    for label,key in [('all',None),('state','before'),('action','action')]:
        for k in sorted({r[key] if key else 'all' for r in rows}):
            part=[r for r in rows if not key or r[key]==k]
            times=[float(r['us']) for r in part]
            yield dict(method=method,group=label,name=k,updates=len(times),
                mean_us=round(mean(times),4),p95_us=round(p95(times),4),
                max_sampled_mib=round(max(int(r['resident_bytes']) for r in part)/2**20,4),
                process_peak_mib=round(max(int(r['rss_bytes']) for r in info)/2**20,4),
                rgb_bytes=info[0]['buffer_bytes'],work_bytes=info[0]['work_bytes'])


def suffix(rows,test):
    return sum(1 for x in itertools.takewhile(test,reversed(rows)))


def gaps(m,p,rows):
    # Include the reset frame as a DIC rejection. Continued RGB updates are
    # already linked to the preceding reset and do not start fresh episodes.
    start=None
    for i,r in enumerate(rows):
        src=r['source']
        if src=='continued':
            continue
        if start is None and src!='measured':
            start=i
        if start is None or (src not in ('measured','reinit') and i+1<len(rows)):
            continue
        end=i if src=='measured' else i+1
        first=next((j for j in range(start,end) if rows[j]['phase']=='target'),None)
        if end-start>=3 and first is not None:
            event=src if src in ('measured','reinit') else 'unresolved'
            back=next((j for j in range(i,len(rows)) if rows[j]['source'] in ('measured','reinit')
                       and (j>i or src=='measured')),None)
            resumed=back is not None and rows[back]['source']=='measured'
            yield dict(method=m,point=p,first_miss=rows[start]['frame_id'],first_target=rows[first]['frame_id'],
                       dic_misses=end-start,ending=event,action=r['action'],end_frame=r['frame_id'],
                       error_px=r['error_px'],correct=int(r['verdict']=='pass') if event!='unresolved' else '',
                       delay=i-first if event!='unresolved' else '',elapsed=i-start if event!='unresolved' else '',
                       next_dic=rows[back]['frame_id'] if resumed else '',
                       next_dic_correct=int(rows[back]['verdict']=='pass') if resumed else '',
                       dic_delay=back-first if resumed else '')
        start=None


def main():
    verify(ROOT,'milestone7.2/frozen.sha256')
    verify(OUT,'tracks.sha256')
    verify(M7/'results','tracks.sha256')
    resources=read(OUT/'resources.csv')
    rgb={r['point']:r['rgb_sha256'] for r in read(M7/'results/resources.csv')}
    assert len(resources)==64 and all(r['rgb_sha256']==rgb[r['point']] for r in resources)
    # The only join to emulator-derived data occurs here, after predictions exist.
    labels={(r['point'],r['index']):r for r in read(M7/'results/labels.csv')}
    rows=read(OUT/'tracks.csv')
    groups={}
    for r in rows:
        p,m=r['point'],r['method']
        g=labels[p,r['index']]
        assert (g['png'],g['frame_id'])==(r['png'],r['frame_id'])
        assert bool(r['u'])==bool(r['v'])==(r['source']!='abstain')
        phase=g['phase']
        target=phase=='target'
        err=''
        verdict=phase
        if target:
            verdict='abstain'
            if r['u']:
                err=hypot(float(g['ref_u'])-float(r['u']),float(g['ref_v'])-float(r['v']))
                verdict='pass' if err<=3 else 'wrong'
        r.update(phase=phase,ref_u=g['ref_u'] if target else '',ref_v=g['ref_v'] if target else '',
                 event=g['event'],error_px=err,verdict=verdict)
        if phase!='seed':
            groups.setdefault((m,p),[]).append(r)
    assert len(rows)==4*len(labels) and len(groups)==64
    save(OUT/'frames.csv',rows)
    save(OUT/'wrong.csv',[r for r in rows if r['verdict']=='wrong'])
    summary,points,events,common,timing,sources,recovery=[],[],[],[],[],[],[]
    for m in METHODS:
        data=[r for r in rows if r['method']==m and r['phase']!='seed']
        assert len(data)==3676
        timing.extend(latency(m,data,resources))
        for s in ('measured','verified','reinit','continued','abstain'):
            v=[r for r in data if r['source']==s and r['phase']=='target']
            sources.append(dict(method=m,source=s,n=len(v),correct=sum(r['verdict']=='pass' for r in v),
                                wrong=sum(r['verdict']=='wrong' for r in v)))
        for p in sorted(rgb):
            clip=groups[m,p]
            tail=suffix(clip,lambda r:r['source'] not in ('measured','reinit','continued'))
            failed=suffix([r for r in clip if r['phase']=='target'],lambda r:r['verdict']!='pass')
            points.append(dict(method=m,point=p,**metrics(clip),uncommitted_tail=tail,failed_tail=failed,
                               terminal=int(tail>=8),terminal_error=int(failed>=8)))
            events.extend(gaps(m,p,clip))
        for e in read(ROOT/'milestone7.1/episodes.csv'):
            p=e['point']
            clip=groups[m,p]
            first=next(i for i,r in enumerate(clip) if r['frame_id']==e['first_target_in_gap'])
            j=next((i for i in range(first,len(clip)) if clip[i]['verdict']=='pass'),None)
            common.append(dict(method=m,point=p,first_target=e['first_target_in_gap'],
                               first_correct=clip[j]['frame_id'] if j is not None else '',
                               source=clip[j]['source'] if j is not None else '',
                               delay=j-first if j is not None else '',
                               later_correct=sum(r['verdict']=='pass' for r in clip[first:]),
                               later_targets=sum(r['phase']=='target' for r in clip[first:])))
        a=[r for r in points if r['method']==m]
        g=[r for r in events if r['method']==m]
        resets=[r for r in g if r['ending']=='reinit']
        assert len(resets)==sum(r['source']=='reinit' for r in data)
        for name,part in [('all',g),('resets',resets)]:
            delay=[r['delay'] for r in part if r['correct']==1]
            dic=[r['dic_delay'] for r in part if r['next_dic_correct']==1]
            recovery.append(dict(method=m,subset=name,n=len(part),resolved=len(delay),
                mean_frames=round(mean(delay),4) if delay else '',median_frames=median(delay) if delay else '',
                max_frames=max(delay,default=''),correct_dic_resume=len(dic),
                mean_dic_frames=round(mean(dic),4) if dic else '',median_dic_frames=median(dic) if dic else ''))
        summary.append(dict(method=m,**metrics(data),terminal=sum(r['terminal'] for r in a),
            terminal_error=sum(r['terminal_error'] for r in a),episodes=len(g),
            resumed=sum(r['correct']==1 for r in g),resets=len(resets),
            correct_resets=sum(r['correct']==1 for r in resets),
            vetoes=sum(r['check'] not in ('pass','off') for r in data)))
    for name,table in [('summary',summary),('points',points),('episodes',events),('five',common),
                       ('timing',timing),('sources',sources),('recovery',recovery)]:
        save(OUT/(name+'.csv'),table)
    print((OUT/'summary.csv').read_text())


if __name__=='__main__':
    main()
