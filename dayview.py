"""Chronological recording time, skipping gaps between source files."""
from dataclasses import dataclass, replace
from datetime import timedelta
from pathlib import Path
import subprocess as sp
import tempfile
import uuid

from drive import BASE, OPTS, probe


class Day:
    def __init__(self, parts, clips):
        self.items = []
        self.length = 0
        for part,clip in zip(parts,clips,strict=True):
            self.items.append((self.length,part[0],clip))
            self.length += clip.end-clip.start

    def locate(self,ms):
        ms = min(self.length-1,max(0,ms))
        for pos,at,clip in reversed(self.items):
            if ms>=pos:
                return clip,clip.start+ms-pos,at+timedelta(milliseconds=ms-pos)
        raise ValueError('Prázdny deň.')

    def cut(self,start,end):
        if not 0<=start<end<=self.length:
            raise ValueError('Neplatný rozsah.')
        pieces=[]
        for pos,_,clip in self.items:
            a=max(clip.start,clip.start+start-pos)
            b=min(clip.end,clip.start+end-pos)
            if a<b:
                pieces.append(replace(clip,start=a,end=b))
        return DayCut(start,end,tuple(pieces))


def run(args,cancel):
    with sp.Popen(args,**OPTS,stderr=sp.DEVNULL) as proc:
        while proc.poll() is None:
            if cancel.wait(.15):
                proc.kill()
                raise InterruptedError('Spracovanie zrušené.')
        if proc.returncode:
            raise ValueError('Chyba pri spájaní videí. Skontroluj kartu a voľné miesto.')


@dataclass(frozen=True)
class DayCut:
    start: int
    end: int
    pieces: tuple

    @property
    def root(self):
        return self.pieces[0].root

    @property
    def day(self):
        return self.pieces[0].day

    @property
    def title(self):
        return f'{self.day}   •   {len(self.pieces)} súb.'

    def check(self):
        for clip in self.pieces:
            clip.check()

    def render(self,folder,cancel):
        if len(self.pieces)==1:
            return self.pieces[0].render(folder,cancel)
        self.check()
        target=folder/f'DayDrive_{self.day}_{self.start}-{self.end}_{uuid.uuid4().hex[:8]}.mp4'
        # Normalize streams independently to avoid opening a whole SD card at once.
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            manifest=Path(temp)/'parts.txt'
            names=[]
            for i,clip in enumerate(self.pieces):
                if cancel.is_set():
                    raise InterruptedError('Spracovanie zrušené.')
                name=f'piece{i}.mp4'
                info=sp.run(BASE+['-protocol_whitelist','file','-i',str(clip.path)],
                            **OPTS,capture_output=True,timeout=30)
                args=clip.command(clip.start)[:-2]
                audio='0:a:0'
                if b'Audio:' not in info.stderr:
                    args+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
                    audio='1:a:0'
                args+=['-map','0:v:0','-map',audio,'-t',f'{(clip.end-clip.start)/1000:.3f}',
                       '-vf','fps=30,scale=1920:1080:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1',
                       '-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p',
                       '-af','apad','-ar','48000','-ac','2','-c:a','aac','-n',str(Path(temp)/name)]
                run(args,cancel)
                probe(Path(temp)/name)
                names.append('file '+name)
            manifest.write_text('\n'.join(names)+'\n',encoding='ascii')
            result=Path(temp)/'output.mp4'
            run(BASE+['-loglevel','error','-f','concat','-safe','1','-i',str(manifest),
                      '-c','copy','-movflags','+faststart','-n',str(result)],cancel)
            probe(result)
            self.check()
            if target.exists():
                raise FileExistsError(target)
            result.rename(target)
        return target


def preview_frames(selection,speed,stop):
    """Stream silent RGB frames at 10 fps, keeping only one frame in memory."""
    ms=selection.start
    for clip in selection.pieces:
        if stop.is_set():
            return
        length=clip.end-clip.start
        vf=(f'trim=duration={length/1000:.3f},setpts=PTS-STARTPTS,'
            f'fps={10/speed:.9f}:start_time=0:eof_action=pass,'
            'scale=512:288:force_original_aspect_ratio=decrease,pad=512:288:(ow-iw)/2:(oh-ih)/2')
        args=clip.command(clip.start)+['-an','-vf',vf,'-pix_fmt','rgb24','-f','rawvideo','pipe:1']
        with sp.Popen(args,stdout=sp.PIPE,stderr=sp.DEVNULL,**OPTS) as proc:
            try:
                frame=0
                while not stop.is_set():
                    data=proc.stdout.read(512*288*3)
                    if not data:
                        break
                    if len(data)!=512*288*3:
                        raise ValueError('Neúplná snímka.')
                    yield ms+min(length-1,round(frame*100*speed)),b'P6\n512 288\n255\n'+data
                    frame+=1
                if not stop.is_set() and proc.wait():
                    raise ValueError('Chyba čítania '+clip.path.name)
            finally:
                if proc.poll() is None:
                    proc.kill()
        ms+=length
