"""Readable sequence table with serial timing after the parity check."""
from common import *
timings=read(OUT/'serial-points.csv')
points=read(OUT/'points.csv')
with (OUT/'sequences.md').open("w") as f:
    print("# Held-out sequences\n",file=f)
    print("Each letter is a new boot. Times are mean / P95 microseconds for the verified serial replay. Success and acceptance use the same target count. Delay is the mean time in source frames to a correct DIC return or RGB reset after at least three rejected registrations. Resets include only scorable RGB confirmations. A dash means no applicable observation.\n",file=f)
    print("| Point | Side | Contacts | Correct / targets | Success % | Accept % | Wrong | Terminal | Returns / gaps | Delay | RGB correct / resets | Mean / RMS / P95 px | µs | RSS MiB |",file=f)
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",file=f)
    for p in points:
        t=next(r for r in timings if r['point']==p['point'] and r['group']=='all')
        p.update(mean_us=t['mean_us'],p95_us=t['p95_us'],peak_mib=t['process_peak_mib'])
        def fmt(s,n=2):
            return f"{float(s):.{n}f}" if s!='' else "–"
        def rate(a,b):
            return f"{p[a]} / {p[b]}" if int(p[b]) else '–'
        vals=[p['point'],p['side'],p['contacts'],rate('correct','targets'),fmt(p['success_pct']),
            fmt(p['coverage_pct']),p['wrong'],p['terminal'],rate('resolved','episodes'),fmt(p['mean_delay']),
            rate('correct_resets','resets'),' / '.join(fmt(p[k],3) for k in ('mean_px','rms_px','p95_px')),
            ' / '.join(fmt(t[k],1) for k in ('mean_us','p95_us')),fmt(t['process_peak_mib'])]
        print('| '+' | '.join(vals)+' |',file=f)
save(OUT/'sequences.csv',points)
