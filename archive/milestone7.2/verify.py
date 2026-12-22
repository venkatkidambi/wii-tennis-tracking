"""One-pass parity and adversarial RGB-only stream tests. No emulator labels."""
import csv
import subprocess as sp
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from replay import read

def predictions(path):
    for row in read(path/'tracks.csv'):
        del row['us'],row['resident_bytes']
        yield row


def image(*objects):
    raw=bytearray(bytes((60,133,60))*(640*456))
    for x,y,r in objects:
        for j in range(-r,r+1):
            for i in range(-r,r+1):
                if i*i+j*j>r*r:
                    continue
                at=((j+y)*640+i+x)*3
                raw[at:at+3]=bytes((197,85,40) if j<0 else (247,226,28))
    return bytes(raw)


def run(frames):
    result=sp.run(['sh',HERE/'run.sh','344','370'],input=b''.join(frames),capture_output=True,check=True)
    return list(csv.DictReader(result.stdout.decode().splitlines()))


if __name__=='__main__':
    reference=HERE/'results'
    for directory in sys.argv[1:]:
        n=0
        for a,b in zip(predictions(reference),predictions(Path(directory)),strict=True):
            assert a==b,(a,b)
            n+=1
        print(n,'identical non-timing rows in',directory)
    prefix=[image((344,370,7))]+[image()]*14
    for radius in (3,6,9):
        single=[image((80+4*i,95,radius)) for i in range(5)]
        pair=[image((80+4*i,95,radius),(480-3*i,150,radius)) for i in range(5)]
        a,b=run(prefix+single),run(prefix+pair)
        assert all(x['source']=='abstain' for x in a[1:-3]+b[1:])
        assert all(x['candidates']=='2' for x in b[-5:])
        assert a[-3]['action']=='global' and a[-3]['source']=='reinit'
        assert abs(float(a[-3]['u'])-88)<1 and abs(float(a[-3]['v'])-95)<1
        assert a[1]['after']=='uncertain' and a[3]['after']=='searching' and a[-3]['after']=='tracking'
        print('radius',radius,'global confirmation and ambiguous-pair abstention passed')
    stationary=run(prefix+[image((100,120,6))]*5)
    assert all(r['source']=='abstain' for r in stationary[1:])
    print('Stationary distractor rejected')
