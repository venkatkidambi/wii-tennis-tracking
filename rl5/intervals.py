"""Exact percentile bootstrap of whole source boots, with a paired draw for every method."""
from itertools import combinations, combinations_with_replacement
from collections import Counter
from math import factorial, prod
from statistics import median

METHODS = ("dqn","vision","fixed","random","oracle")


def draws(n):
    # Group equivalent orderings of successive draws, preserving multinomial weights.
    for indices in combinations_with_replacement(range(n),n):
        counts = tuple(indices.count(i) for i in range(n))
        weight = factorial(n)//prod(factorial(c) for c in counts)
        yield counts,weight


def limits(values):
    total = sum(values.values())
    def percentile(k):
        cum = 0
        for value,weight in sorted(values.items()):
            cum += weight
            if cum*40>=k*total:
                return round(value,3)
    return percentile(1),percentile(39)


def paired(shots):
    boots = sorted({s.boot for s in shots})
    assert len(boots)==8
    groups = [[s for s in shots if s.boot==b] for b in boots]
    # Four equally weighted trials on each case. Replicate each deterministic
    # result only for arithmetic with the four random draws.
    def outcomes(s,m):
        return s.wins[m]* (1 if m=="random" else 4)
    counts = [[sum(sum(outcomes(s,m)) for s in group) for m in METHODS]+[len(group)*4]
              for group in groups]
    endpoints = list(combinations(range(len(METHODS)),2))
    distributions = [Counter() for _ in range(2*len(METHODS)+len(endpoints))]
    for mult,weight in draws(len(boots)):
        scores = [sum(a*b for a,b in zip(col,mult)) for col in zip(*counts)]
        ceiling,n = scores[-2:]
        assert ceiling>0
        values = [100*v/d for v in scores[:-1] for d in (n,ceiling)]
        values.extend(100*(scores[i]-scores[j])/n for i,j in endpoints)
        for col,value in zip(distributions,values):
            col[value] += weight
    assert all(sum(col.values())==len(boots)**len(boots) for col in distributions)
    ci = iter(limits(c) for c in distributions)
    rates,comparisons = [],[]
    nr = sum(s.wins["oracle"][0] for s in shots)
    for m in METHODS:
        returns = sum(sum(s.wins[m]) for s in shots)
        factor = 4 if m=="random" else 1
        n = len(shots)*factor
        d = [d for s in shots for d in s.delays.get(m,())]
        swings = [t for t in d if t>=0]
        low,high = next(ci)
        cl,ch = next(ci)
        rates.append(dict(method=m,returns=returns,trials=n,overall=round(100*returns/n,3),
                       lo=low,hi=high,returnable_trials=nr*factor,
                       oracle_relative=round(100*returns/(nr*factor),3),conditional_lo=cl,conditional_hi=ch,
                       gap_pp=round(100*(nr*factor-returns)/n,3),
                       no_swing=len(d)-len(swings) if d else "",median_swing=median(swings) if swings else ""))
    for i,j in endpoints:
        a,b = METHODS[i],METHODS[j]
        denom = 1 if "random" in (a,b) else 4
        ct = Counter((x,y) for s in shots for x,y in zip(outcomes(s,a),outcomes(s,b)))
        both,left,right,neither = [ct[k]//denom for k in [(1,1),(1,0),(0,1),(0,0)]]
        lo,hi = next(ci)
        comparisons.append(dict(a=a,b=b,both=both,a_only=left,b_only=right,neither=neither,
                           difference_pp=round(100*(left-right)*denom/(len(shots)*4),3),lo=lo,hi=hi))
    return rates,comparisons
