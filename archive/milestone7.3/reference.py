"""Open the independent emulator reference only after checking prediction seals."""
import sys,zlib
from common import *
sys.path[:0]=[str(ROOT/"milestone7"),str(ROOT/"milestone3")]
from labels import describe
from project import project

def extract(clip,draws,samples,cameras,rows,split):
    points=[]
    for j,r in enumerate(rows):
        d=draws[int(r['ordinal'])]
        tick,src,rx,fid=map(int,(d['xfb_ticks'],d['source'],d['delivery'],d['frame_id']))
        assert (int(r['index']),rx,d['width'],d['height'],d['crc32'])==(
            j,1280*int(clip['window'])+int(clip['start'])+j,'640','456',r['crc32'])
        assert rx==src+1 and d['same_rgb']=='0'
        assert [k for k in range(rx-7,rx+1) if k in samples and 0<=int(samples[k]['cpu_ticks'])-tick<10000]==[src]
        q=samples[src-2]
        vi=int(q['vi'])
        assert int(samples[rx]['vi'])==vi+3 and int(samples[src]['vi'])==vi+2
        assert not j or (fid==points[-1]['frame_id']+1 and vi==points[-1]['xyz_vi']+1)
        c=cameras[vi]
        v=tuple(float(c[f'v{i}']) for i in range(12))
        p=tuple(float(c[f'p{i}']) for i in range(16))
        vp=tuple(float(c[k]) for k in 'left top width height near far'.split())
        if vp!=(0,0,320 if split else 640,456,0,1):
            raise ValueError((r['point'],fid,vp,c['same']))
        assert p[14:]==(-1,0) and not any(p[i] for i in (1,3,4,7,8,9,12,13))
        xyz=tuple(float(q[k]) for k in 'xyz')
        u,w,inside=project((v,p,vp),xyz)
        held=j and all(points[-1][k]==float(q[k]) for k in 'xyz')
        phase='seed' if not j else 'held' if held else 'unverified' if c['same']!='1' else 'target' if inside else 'outside'
        if phase!='target': u=w=''
        points.append(dict(point=r['point'],index=j,frame_id=fid,xfb_ticks=tick,xyz_vi=vi,
                           offset=rx-1280*int(clip['window']),x=xyz[0],y=xyz[1],z=xyz[2],
                           ref_u=u,ref_v=w,phase=phase,camera_match=c['same'],event='',window=''))
    assert 5<points[0]['y']<8 and points[0]['z']==123,(clip['point'],points[0])
    return points

def main(boots):
    verify(ROOT,HERE/'tracker.sha256')
    manifest=read(HERE/'manifest.csv')
    plans={p['boot']:p for p in read(HERE/'plans.csv')}
    seen={r['rgb_sha256'] for r in read(ROOT/'milestone7/results/resources.csv')}
    for boot in boots:
        path=OUT/boot
        verify(path,path/'tracks.sha256')
        assert read(path/'inputs.csv')==[r for r in manifest if r['point'][0]==boot]
    for boot in boots:
        path=OUT/boot
        items=read(path/'inputs.csv')
        run=WORK/items[0]['run']
        data=read(path/'tracks.csv')
        samples={int(r['offset']):r for r in read(run/'samples.csv')}
        cameras={int(r['vi']):r for r in read(run/'camera.csv')}
        draws=[r for r in read(run/'draws.csv') if r['png']]
        assert len(draws)==2005 and len({d['png'] for d in draws})==2005
        all_labels=[]; stats=[]
        for c,res in zip(items,read(path/'resources.csv'),strict=True):
            pred=[r for r in data if r['point']==c['point']]
            assert len(pred)==int(res['frames'])==int(c['stop'])-int(c['start'])+1
            labels=extract(c,draws,samples,cameras,pred,plans[boot]['team']=='opposing')
            info=describe(labels,c)
            info.update(boot=boot,duplicate=int(res['rgb_sha256'] in seen),
                        unverified=sum(r['phase']=='unverified' for r in labels))
            seen.add(res['rgb_sha256'])
            stats.append(info)
            all_labels.extend(labels)
        save(path/'labels.csv',all_labels)
        save(path/'conditions.csv',stats)
        print(boot,len(all_labels),'synchronized',flush=True)
if __name__=='__main__':
    main(sys.argv[1:] or sorted({r['point'][0] for r in read(HERE/'manifest.csv')}))
