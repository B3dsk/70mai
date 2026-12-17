"""Session-only selections. All times are milliseconds from the start of the file."""
from dataclasses import dataclass, replace
import os
from pathlib import Path
import queue
import subprocess as sp
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import uuid

from day_delete import identity
from dayview import Day, DayCut, preview_frames
from drive import BASE, OPTS, probe


def clock(ms):
    minutes, rest = divmod(ms, 60000)
    return f'{minutes//60:02}:{minutes%60:02}:{rest//1000:02}.{rest%1000:03}'


@dataclass(frozen=True)
class Segment:
    root: Path
    day: str
    path: Path
    fingerprint: tuple
    start: int
    end: int

    def check(self):
        if not 0 <= self.start < self.end:
            raise ValueError('Neplatný rozsah.')
        if identity(self.path, self.root) != self.fingerprint:
            raise ValueError('Zdroj sa zmenil. Načítaj kartu znova.')

    def command(self, ms):
        self.check()
        return BASE + ['-loglevel','error','-ss',f'{ms/1000:.3f}',
                       '-protocol_whitelist','file','-i',str(self.path),'-map','0:v:0']

    def frame(self, ms):
        args = self.command(ms) + ['-frames:v','1','-vf',
            'scale=512:288:force_original_aspect_ratio=decrease,pad=512:288:(ow-iw)/2:(oh-ih)/2',
            '-c:v','png','-threads','1','-f','image2pipe','pipe:1']
        data = sp.run(args, **OPTS, capture_output=True, timeout=20, check=True).stdout
        if not data:
            raise ValueError('Snímka nie je dostupná.')
        return data

    def render(self, folder, cancel):
        args = self.command(self.start)
        target = folder / f'{self.path.stem}_{self.start}-{self.end}_{uuid.uuid4().hex[:8]}.mp4'
        args += ['-t',f'{(self.end-self.start)/1000:.3f}','-map','0:a:0?',
                 '-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p',
                 '-c:a','aac','-movflags','+faststart','-f','mp4','-n',str(target)]
        if target.exists():
            raise FileExistsError(target)
        try:
            with sp.Popen(args, **OPTS, stderr=sp.DEVNULL) as proc:
                while proc.poll() is None:
                    if cancel.wait(.15):
                        proc.kill()
                        raise InterruptedError('Spracovanie zrušené.')
                if proc.returncode:
                    raise ValueError('FFmpeg nedokázal vytvoriť výrez.')
            self.check()
            probe(target)
            return target
        except Exception:
            target.unlink(missing_ok=True)
            raise


class Timeline(tk.Toplevel):
    def __init__(self, app, day):
        super().__init__(app)
        self.app, self.day = app, day
        self.title('DayDrive   •   Časová os   /   '+day)
        self.transient(app)
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.parts = app.days[day]
        self.sources = [Segment(app.source,day,p,app.records.get(p),round(offset*1000),
                                round((offset+length)*1000)) for _,p,offset,length in self.parts]
        self.whole = Day(self.parts,self.sources)
        self.stream = None
        self.range_playing = False
        self.resume_range = None
        self.results = queue.Queue()
        self.pending = None
        self.loading = self.busy = False
        self.cancel = threading.Event()
        self.generation = 0
        self.drag = None
        self.clips = app.segments
        left = ttk.Frame(self, padding=12)
        left.pack(side='left',fill='both',expand=True)
        right = ttk.Frame(self, padding=12)
        right.pack(side='right',fill='both',expand=True)
        self.files = ttk.Combobox(left, state='readonly', width=52, values=[
            f'Celý deň   •   {len(self.parts)} videí   •   {clock(self.whole.length)}']+[
            f'{at:%H:%M:%S}   •   {p.name}' for at,p,_,_ in self.parts])
        self.files.pack(fill='x',pady=(0,8))
        self.files.bind('<<ComboboxSelected>>', self.select)
        self.screen = tk.Canvas(left,width=512,height=288,bg='#102b40',highlightthickness=0)
        self.screen.pack()
        self.track = tk.Canvas(left,width=512,height=48,bg='#102b40',highlightthickness=0)
        self.track.pack()
        self.track.bind('<Button-1>', self.press)
        self.track.bind('<B1-Motion>', self.move)
        self.track.bind('<ButtonRelease-1>', self.release)
        controls = ttk.Frame(left)
        controls.pack(fill='x',pady=4)
        self.play = ttk.Button(controls,text='Náhľad dňa',command=self.toggle)
        self.play.pack(side='left')
        self.speed = ttk.Combobox(controls,state='readonly',width=7,values=['Auto','1×','2×','4×','10×','20×'])
        self.speed.current(0)
        self.speed.pack(side='left',padx=6)
        self.speed.bind('<<ComboboxSelected>>',lambda e:self.pause())
        self.position = ttk.Label(controls)
        self.position.pack(side='right')
        self.source_label = ttk.Label(left)
        self.source_label.pack(anchor='w')
        fields = ttk.Frame(left)
        fields.pack(fill='x',pady=8)
        self.entries = []
        for i, label in enumerate(('Od','Do')):
            ttk.Label(fields,text=label).pack(side='left',padx=6)
            entry = ttk.Entry(fields,width=15)
            entry.pack(side='left')
            entry.bind('<KeyPress>',self.clear_saved_selection)
            entry.bind('<Return>',lambda e,n=i:self.apply(n))
            self.entries.append(entry)
        self.duration = ttk.Label(fields)
        self.duration.pack(side='right')
        ttk.Label(left,text='Kliknutím prechádzaš video. Žlté značky určujú úsek. Auto ≈ 10 min bez zvuku.').pack()
        ttk.Button(left,text='+ Pridať úsek',style='Go.TButton',command=self.add).pack(fill='x',pady=8)
        ttk.Label(right,text='Moje úseky',font=('Segoe UI',14,'bold')).pack(anchor='w')
        ttk.Label(right,text='Zoznam platí do ukončenia DayDrive.').pack(anchor='w',pady=5)
        self.listing = tk.Listbox(right,width=38,height=11,exportselection=False,
                                  selectbackground='#006c67',activestyle='none')
        self.listing.pack(fill='both',expand=True)
        self.listing.bind('<<ListboxSelect>>',self.details)
        self.listing.bind('<Double-Button-1>',lambda e:self.output(False))
        self.info = ttk.Label(right,wraplength=310)
        self.info.pack(anchor='w',pady=6)
        row = ttk.Frame(right)
        row.pack(fill='x')
        self.range_button=ttk.Button(row,text='Prehrať',command=self.play_range,style='Go.TButton')
        self.range_button.pack(side='left',expand=True)
        for label, fn in [('Export MP4',lambda:self.output(True)),
                          ('Odobrať',self.remove)]:
            ttk.Button(row,text=label,command=fn).pack(side='left',expand=True)
        self.status = ttk.Label(right,wraplength=310,text='Prehrať spustí úsek medzi žltými značkami.')
        self.status.pack(anchor='w',pady=6)
        self.exit = ttk.Button(right,text='Zavrieť',command=self.close)
        self.exit.pack(fill='x')
        for clip in self.clips:
            self.insert(clip)
        self.files.current(0)
        self.select()
        self.grab_set()
        self.timer = self.after(40,self.poll)

    def select(self,event=None):
        self.pause()
        i=self.files.current()
        self.daily=i==0
        self.play.configure(text='Náhľad dňa' if self.daily else 'Prehrať video')
        self.lo,self.hi=(0,self.whole.length) if self.daily else (self.sources[i-1].start,self.sources[i-1].end)
        self.times = [self.lo,self.hi]
        self.screen.delete('all')
        self.draw(0)

    def segment(self):
        if self.daily:
            return self.whole.cut(*self.times)
        path = self.parts[self.files.current()-1][1]
        return Segment(self.app.source,self.day,path,self.app.records.get(path),*self.times)

    def locate(self,ms):
        if self.daily:
            return self.whole.locate(ms)
        i=self.files.current()-1
        return self.sources[i],ms,self.whole.locate(self.whole.items[i][0]+ms-self.lo)[2]

    def cursor(self,ms):
        self.ms=ms
        clip,local,at=self.locate(ms)
        self.position.configure(text=f'{clock(ms)}   •   {at:%H:%M:%S}')
        self.source_label.configure(text=clip.path.name+'   •   '+clock(local))
        x=16+480*(ms-self.lo)/max(1,self.hi-self.lo)
        self.track.delete('cursor')
        self.track.create_line(x,2,x,46,fill='white',width=2,tags='cursor')
        self.track.create_polygon(x-6,1,x+6,1,x,9,fill='white',tags='cursor')
        return clip,local

    def seek(self,ms):
        self.pause()
        self.resume_range=None
        self.generation+=1
        clip,local=self.cursor(min(self.hi-1,max(self.lo,ms)))
        self.pending=(self.generation,clip,local)

    def pause(self):
        if self.stream is not None:
            self.stream.set()
            self.stream=None
            if self.range_playing:
                self.resume_range=(self.segment(),self.ms)
            self.range_playing=False
            self.range_button.configure(text='Prehrať')
            self.play.configure(text='Náhľad dňa' if self.daily else 'Prehrať video')

    def toggle(self):
        if self.stream is not None:
            self.pause()
            return
        self.resume_range=None
        if self.hi-self.ms<100:
            self.ms=self.lo
        if self.daily:
            selection=self.whole.cut(self.ms,self.hi)
        else:
            clip,_,_=self.locate(self.ms)
            selection=DayCut(self.ms,self.hi,(replace(clip,start=self.ms),))
        speed=max(1,(self.hi-self.lo)/600000) if self.speed.get()=='Auto' else int(self.speed.get()[:-1])
        self.start_stream(selection,speed,False)

    def play_range(self):
        if self.busy:
            return
        if self.range_playing:
            self.pause()
            self.status.configure(text='Pozastavené. Prehrať pokračuje v úseku.')
            return
        self.pause()
        sel=self.listing.curselection()
        if sel:
            saved=self.clips[sel[0]]
            if saved.day!=self.day or saved.root!=self.app.source:
                self.output(False)
                return
            if isinstance(saved,DayCut):
                index=0
                if saved.end>self.whole.length or self.whole.cut(saved.start,saved.end)!=saved:
                    self.output(False)
                    return
            else:
                index=next((i for i,c in enumerate(self.sources,1)
                            if c.path==saved.path and c.fingerprint==saved.fingerprint),None)
                if index is None:
                    self.output(False)
                    return
            if self.files.current()!=index or self.times!=[saved.start,saved.end]:
                self.files.current(index)
                self.select()
                self.times=[saved.start,saved.end]
                self.draw(0)
                self.listing.selection_set(sel[0])
                self.details()
        elif any(field.get()!=clock(ms) for field,ms in zip(self.entries,self.times)):
            if not self.apply():
                return
        clip=self.segment()
        start=clip.start
        if self.resume_range and self.resume_range[0]==clip:
            pos=self.resume_range[1]
            if start<=pos<clip.end-100:
                start=pos
        self.resume_range=None
        selection=(self.whole.cut(start,clip.end) if self.daily else
                   DayCut(start,clip.end,(replace(clip,start=start),)))
        speed=1 if self.speed.get()=='Auto' else int(self.speed.get()[:-1])
        self.cursor(start)
        self.start_stream(selection,speed,True)

    def start_stream(self,selection,speed,is_range):
        self.range_playing=is_range
        if is_range:
            self.range_button.configure(text='Pauza')
        self.generation+=1
        self.pending=None
        self.stream=threading.Event()
        self.play.configure(text='Pozastaviť')
        self.status.configure(text=f'Náhľad bez zvuku   •   {speed:.1f}×')
        threading.Thread(target=self.stream_video,args=(selection,speed,self.stream),daemon=True).start()

    def stream_video(self,selection,speed,stop):
        import time
        frames=preview_frames(selection,speed,stop)
        deadline=time.monotonic()
        try:
            for ms,data in frames:
                if stop.wait(max(0,deadline-time.monotonic())):
                    return
                ack=threading.Event()
                self.results.put(('video',stop,(ms,data,ack)))
                while not ack.wait(.05):
                    if stop.is_set():
                        return
                deadline=max(deadline+.1,time.monotonic())
            self.results.put(('ended',stop,'Náhľad skončil.'))
        except Exception as err:
            self.results.put(('ended',stop,str(err)))
        finally:
            frames.close()

    def clear_saved_selection(self,event=None):
        self.listing.selection_clear(0,'end')
        self.info.configure(text='')
        self.resume_range=None

    def draw(self,index):
        self.clear_saved_selection()
        for entry,ms in zip(self.entries,self.times):
            entry.delete(0,'end')
            entry.insert(0,clock(ms))
        self.duration.configure(text=clock(self.times[1]-self.times[0]))
        self.x = [16+480*(t-self.lo)/max(1,self.hi-self.lo) for t in self.times]
        a,b = self.x
        c = self.track
        c.delete('all')
        c.create_line(16,24,496,24,width=6,fill='#456275')
        c.create_line(a,24,b,24,width=6,fill='#14e1cf')
        for x,d in [(a,-1),(b,1)]:
            c.create_rectangle(x,8,x+13*d,40,fill='#ffbf26',outline='')
            c.create_line(x+6*d,16,x+6*d,32,fill='#102b40',width=2)
        ms = self.times[0] if not index else max(self.times[0],self.times[1]-50)
        self.seek(ms)

    def press(self,e):
        if min(abs(e.x-x) for x in self.x)>14:
            self.drag='cursor'
            self.move(e)
            return
        self.drag = int(e.x > sum(self.x)/2)
        self.delta = e.x-self.x[self.drag] if abs(e.x-self.x[self.drag])<=14 else 0
        self.move(e)

    def move(self,e):
        if self.drag is None:
            return
        if self.drag=='cursor':
            self.seek(self.lo+round((e.x-16)*(self.hi-self.lo)/480))
            return
        ms = self.lo+round((e.x-self.delta-16)*(self.hi-self.lo)/480)
        if self.drag:
            self.times[1]=min(self.hi,max(self.times[0]+1,ms))
        else:
            self.times[0]=max(self.lo,min(self.times[1]-1,ms))
        self.draw(self.drag)

    def release(self,e):
        self.move(e)
        self.drag = None

    def apply(self,index=0):
        try:
            values=[]
            for field in self.entries:
                h,m,s=field.get().strip().replace(',','.').split(':')
                if not (0<=int(m)<60 and 0<=float(s)<60):
                    raise ValueError()
                values.append(int(h)*3600000+int(m)*60000+round(float(s)*1000))
            if not self.lo<=values[0]<values[1]<=self.hi:
                raise ValueError()
        except (ValueError,OverflowError):
            self.status.configure(text=f'Vyber čas od {clock(self.lo)} do {clock(self.hi)}.')
            return False
        self.times=values
        self.draw(index)
        return True

    def insert(self,clip):
        name=clip.title if isinstance(clip,DayCut) else clip.path.name
        self.listing.insert('end',f'{clock(clip.start)} – {clock(clip.end)}   {name}')
        self.listing.selection_clear(0,'end')
        self.listing.selection_set('end')
        self.listing.see('end')
        self.details()

    def details(self,event=None):
        if event is not None:
            self.pause()
            self.resume_range=None
        sel=self.listing.curselection()
        clip=self.clips[sel[0]] if sel else None
        if isinstance(clip,DayCut):
            self.info.configure(text=clip.title+' • '+clip.pieces[0].path.name+' → '+clip.pieces[-1].path.name)
        else:
            self.info.configure(text=str(clip.path) if clip else '')

    def add(self):
        if not self.apply():
            return
        clip=self.segment()
        try:
            clip.check()
        except (OSError,ValueError) as err:
            self.status.configure(text=str(err))
            return
        self.clips.append(clip)
        self.insert(clip)
        self.status.configure(text='Úsek pridaný. Dvojklikom ho prehráš.')

    def remove(self):
        sel=self.listing.curselection()
        if sel and not self.busy:
            self.clips.pop(sel[0])
            self.listing.delete(sel[0])
            self.details()

    def output(self,save):
        if self.busy:
            return
        sel=self.listing.curselection()
        if not sel:
            self.status.configure(text='Najprv pridaj alebo vyber úsek.')
            return
        clip=self.clips[sel[0]]
        folder=Path(self.app.previews.name)
        if save:
            dest=filedialog.askdirectory(parent=self,title='Uložiť MP4 mimo zdrojového priečinka')
            if not dest:
                return
            folder=Path(dest).resolve()
            if folder.is_relative_to(clip.root):
                self.status.configure(text='Vyber priečinok mimo zdrojovej karty.')
                return
        self.pause()
        self.busy=True
        self.cancel.clear()
        self.exit.configure(text='Zrušiť spracovanie')
        self.status.configure(text='Pripravujem výrez…')
        def work():
            try:
                result=clip.render(folder,self.cancel)
            except Exception as err:
                result=err
            self.results.put(('output',(save,clip),result))
        threading.Thread(target=work,daemon=True).start()

    def load(self,gen,clip,ms):
        try:
            result=clip.frame(ms)
        except Exception as err:
            result=err
        self.results.put(('frame',gen,result))

    def poll(self):
        while not self.results.empty():
            kind,key,result=self.results.get()
            if kind=='video':
                ms,data,ack=result
                if key is self.stream:
                    self.cursor(ms)
                    self.photo=tk.PhotoImage(data=data,format='PPM')
                    self.screen.delete('all')
                    self.screen.create_image(0,0,anchor='nw',image=self.photo)
                ack.set()
            elif kind=='ended':
                if key is self.stream:
                    was_range=self.range_playing
                    self.pause()
                    self.resume_range=None
                    self.status.configure(text=result)
                    if not was_range:
                        self.seek(self.lo)
            elif kind=='frame':
                self.loading=False
                if key!=self.generation:
                    continue
                self.screen.delete('all')
                if isinstance(result,Exception):
                    self.screen.create_text(256,144,text='Náhľad nedostupný',fill='white')
                else:
                    self.photo=tk.PhotoImage(data=result,format='png')
                    self.screen.create_image(0,0,anchor='nw',image=self.photo)
            else:
                self.busy=False
                self.exit.configure(text='Zavrieť')
                save,clip=key
                if isinstance(result,Exception):
                    self.status.configure(text=str(result))
                elif save:
                    self.app.exported.add((clip.root,clip.day))
                    self.app.controls()
                    self.status.configure(text='Uložené: '+str(result))
                else:
                    self.status.configure(text='Dočasný výrez pripravený.')
                    try:
                        os.startfile(str(result))
                    except OSError as err:
                        messagebox.showerror('Prehrávanie',str(err),parent=self)
        if self.pending and not self.loading:
            self.loading=True
            threading.Thread(target=self.load,args=self.pending,daemon=True).start()
            self.pending=None
        self.timer=self.after(40,self.poll)

    def close(self):
        if self.busy:
            self.cancel.set()
            return
        self.pause()
        self.after_cancel(self.timer)
        self.destroy()
