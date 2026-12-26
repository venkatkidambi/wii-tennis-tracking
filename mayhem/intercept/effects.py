"""Matched differences for the development trials. No policy inputs."""
from itertools import product
from math import dist

from mayhem.intercept.experiment import RESULT, read, write, average
from mayhem.intercept.motion import DIRECTIONS


def contrast(name,pairs):
    contacts = [(a,b) for a,b in pairs if len(a["outgoing"])==len(b["outgoing"])==2]
    landed = [(a,b) for a,b in pairs if a["bounce"] and b["bounce"]]
    dx = [b["bounce"][0]-a["bounce"][0] for a,b in landed]
    dz = [b["bounce"][2]-a["bounce"][2] for a,b in landed]
    return dict(change=name,n=len(pairs),
                different_verdict=sum(a["result"]!=b["result"] for a,b in pairs),
                different_contact=sum(a["contact"]!=b["contact"] for a,b in pairs),
                both_contact=len(contacts),
                different_flight=sum(a["outgoing"]!=b["outgoing"] for a,b in contacts),
                mean_speed_delta=average([dist(*b["outgoing"])-dist(*a["outgoing"]) for a,b in contacts]),
                both_bounce=len(landed),mean_x_delta=average(dx),mean_z_delta=average(dz),
                mean_abs_x_delta=average(list(map(abs,dx))),mean_abs_z_delta=average(list(map(abs,dz))),
                positive_x=sum(x>0 for x in dx),negative_x=sum(x<0 for x in dx))


def main():
    grid = {(r["key"],r["arm"][0],r["arm"][2]):r for r in read([RESULT/"grid.jsonl.gz"])
            if r["arm"][1]=="alternate"}
    timing = {(r["key"],r["arm"][0],r["arm"][3]):r for r in read([RESULT/"timing.jsonl.gz"])}
    grid_keys = sorted({k for k,d,n in grid})
    all_keys = sorted({k for k,d,w in timing})
    table = []
    for n in (2,4,8,12):
        pairs = [(grid[k,d,6],grid[k,d,n]) for k,d in product(grid_keys,DIRECTIONS)]
        table.append(contrast(f"6 to {n} fields",pairs))
    for axis in (0,1):
        pairs = []
        for (k,d,w),a in timing.items():
            if d[axis]=="-":
                pairs.append((a,timing[k,d[:axis]+"+"+d[axis+1:],w]))
        table.append(contrast("XY"[axis]+" negative to positive",pairs))
    for w in (1,2):
        table.append(contrast(f"0 to {w} delay",[(timing[k,d,0],timing[k,d,w])
                                               for k,d in product(all_keys,DIRECTIONS)]))
    write(RESULT/"effects.csv",table)
    for k,d in product(grid_keys,DIRECTIONS):
        a,b = grid[k,d,6],timing[k,d,0]
        for field in ("first","starts","events","contact","vis","result","outgoing","bounce"):
            assert a[field]==b[field],(k,d,field)
    print(len(grid_keys)*4,"overlapping trials repeated exactly")


if __name__=="__main__":
    main()
