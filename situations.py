"""Offline visual screening. A flag is not an accident classification."""
from datetime import timedelta
import subprocess as sp
import uuid
import numpy as np
from drive import BASE, OPTS

W,H,RATE=192,108,6
WINDOW=np.outer(np.hanning(64),np.hanning(64)).astype('float32')


def features(a):
    patches=np.stack([a[24:88,x:x+64] for x in (24,96)])
    return np.fft.rfft2((patches-patches.mean(axis=(1,2),keepdims=True))*WINDOW)


def motion(prev,cur):
    cross=cur*prev.conj()
    corr=np.fft.irfft2(cross/(np.abs(cross)+1e-6),s=(64,64),axes=(-2,-1))
    peak=corr.reshape(2,-1).argmax(axis=1)
    y,x=(peak//64+32)%64-32,(peak%64+32)%64-32
    return x,y,float(corr.max(axis=(1,2)).min())


def detect(parts,report):
    flags=[]
    for i,(start,path,offset,duration) in enumerate(parts,1):
        report(f'Kontrola situácií   •   {i} / {len(parts)}   •   {path.name}')
        if path.name.upper().startswith('EV') or 'event' in [x.lower() for x in path.parts]:
            flags.append((start+timedelta(seconds=duration/2),'Event • stred klipu kamery',path))
        cmd=BASE+['-v','error','-protocol_whitelist','file','-ss',str(offset),'-i',str(path),
                  '-t',str(duration),'-an','-vf',f'fps={RATE},scale={W}:{H},format=gray',
                  '-f','rawvideo','pipe:1']
        proc=sp.Popen(cmd,stdout=sp.PIPE,stderr=sp.DEVNULL,**OPTS)
        prev=None
        n=0
        recent=[]
        last=-100
        expansion=0
        try:
            while True:
                buf=proc.stdout.read(W*H)
                if not buf:
                    break
                report(None)
                a=np.frombuffer(buf,np.uint8).reshape(H,W).astype('float32')
                cur=features(a)
                if prev is not None:
                    x,y,quality=motion(prev,cur)
                    reason=None
                    diff=np.abs(a[27:86,45:147]-before[27:86,45:147])
                    change=float(diff.mean())
                    expansion=expansion+1 if quality>.12 and x[0]<=-3 and x[1]>=3 else 0
                    if quality>.12 and abs(y.mean())>=5 and abs(y[0]-y[1])<=3:
                        reason='Prudký zvislý otras'
                    elif expansion>=2:
                        reason='Rýchle približovanie v obraze'
                    elif len(recent)>=6 and change>max(34,3*np.median(recent)) and diff.std()>18:
                        reason='Náhla zmena v strede obrazu'
                    recent=(recent+[change])[-12:]
                    if reason and n-last>=RATE*8:
                        flags.append((start+timedelta(seconds=n/RATE),reason,path))
                        last=n
                prev,before=cur,a
                n+=1
            if proc.wait() or (duration>0.5 and n==0):
                raise ValueError(f'Chyba pri kontrole {path.name}')
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            proc.stdout.close()
    return sorted(flags)


def window(parts,hit):
    instant,_,source=hit
    lo,hi=instant-timedelta(seconds=10),instant+timedelta(seconds=10)
    pivot=next(p for p in parts if p[1]==source)
    # Prefer the flagged camera clip. Use neighbours only for continuous footage.
    group=[pivot]
    for part in reversed(parts[:parts.index(pivot)]):
        gap=(group[0][0]-part[0]).total_seconds()-part[3]
        if gap>0.25:
            break
        if gap>=-0.25 and part[0]+timedelta(seconds=part[3])>lo:
            group.insert(0,part)
    for part in parts[parts.index(pivot)+1:]:
        gap=(part[0]-group[-1][0]).total_seconds()-group[-1][3]
        if gap>0.25 or part[0]>=hi:
            break
        if gap>=-0.25:
            group.append(part)
    clips=[]
    for start,path,offset,duration in group:
        left=max(start,lo)
        right=min(start+timedelta(seconds=duration),hi)
        if right>left:
            clips.append((path,offset+(left-start).total_seconds(),(right-left).total_seconds(),left))
    return clips


def render_event(parts,hit,target,report):
    clips=window(parts,hit)
    at=(hit[0]-clips[0][3]).total_seconds()
    cmd=BASE+['-v','error']
    filters=[]
    for i,(path,offset,length,_) in enumerate(clips):
        cmd+=['-protocol_whitelist','file','-ss',str(offset),'-t',str(length),'-i',str(path)]
        filters.append(f'[{i}:v:0]setpts=PTS-STARTPTS,fps=30,scale=1920:1080:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p[v{i}]')
    refs=''.join(f'[v{i}]' for i in range(len(clips)))
    filters+=[refs+f'concat=n={len(clips)}:v=1:a=0,split=2[base][copy]',
              f'[copy]trim=start={max(0,at-3)}:end={at+3},setpts=2*(PTS-STARTPTS),fps=30,drawbox=x=0:y=0:w=iw:h=8:color=orange:t=fill[slow]',
              '[base][slow]concat=n=2:v=1:a=0[out]']
    temp=target.with_name(uuid.uuid4().hex+'.mp4')
    cmd+=['-filter_complex',';'.join(filters),'-map','[out]','-an','-c:v','libx264','-preset','veryfast','-crf','17','-movflags','+faststart',str(temp)]
    report('Pripravujem bežnú rýchlosť a spomalené opakovanie…')
    proc=sp.Popen(cmd,stdout=sp.DEVNULL,stderr=sp.DEVNULL,**OPTS)
    try:
        while proc.poll() is None:
            report(None)
            try:
                proc.wait(timeout=.25)
            except sp.TimeoutExpired:
                pass
        if proc.returncode or not temp.stat().st_size:
            raise ValueError('Nepodarilo sa vytvoriť výrez.')
        if target.exists():
            raise FileExistsError(target)
        temp.rename(target)
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        temp.unlink(missing_ok=True)
