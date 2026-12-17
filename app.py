import os
import tempfile
import uuid
from situations import detect,render_event
from day_delete import plan, remove, snapshot
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from datetime import datetime, timedelta
from drive import scan, export
from timeline import Timeline


class DayDrive(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('B3D DayDrive   •   70mai   /   0.4.1 DEV')
        self.geometry('960x660')
        self.minsize(890,610)
        self.configure(bg='#eef3f6')
        self.option_add('*Font', '{Segoe UI} 10')
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('Treeview', rowheight=36, background='white', foreground='#183249', borderwidth=0)
        style.configure('Treeview.Heading', background='#e1e9ee', padding=8)
        style.map('Treeview', background=[('selected','#106c70')])
        style.configure('TButton',padding=(12,9))
        style.configure('Go.TButton',background='#006c67',foreground='white')
        style.map('Go.TButton', background=[('disabled','#dae5e9'),('active','#075555')],
                  foreground=[('disabled','#405765')])
        style.configure('Timeline.TButton', font=('Segoe UI',13,'bold'), padding=(24,12),
                        background='#006c67', foreground='white', anchor='center')
        style.map('Timeline.TButton',
                  background=[('disabled','#d4e9ec'),('pressed','#044946'),('active','#075555')],
                  foreground=[('disabled','#163d50')],
                  bordercolor=[('disabled','#69949e')])
        self.jobs = queue.Queue()
        self.cancel = threading.Event()
        self.busy = False
        self.days = {}
        self.exported=set()
        self.previews=tempfile.TemporaryDirectory(prefix='DayDrive-',ignore_cleanup_errors=True)
        self.records={}
        self.output = None
        self.protocol('WM_DELETE_WINDOW',self.close)
        assets = Path(__file__).resolve().parent / 'assets'
        self.logo = tk.PhotoImage(file=str(assets / 'daydrive.png'))
        if self.tk.call('tk', 'windowingsystem') == 'win32':
            self.iconbitmap(default=str(assets / 'daydrive.ico'))
        else:
            self.iconphoto(True, self.logo)

        banner = tk.Frame(self,bg='#102b40',padx=24,pady=14)
        banner.pack(fill='x')
        tk.Label(banner, image=self.logo, bg='#102b40', bd=0, highlightthickness=0).pack(
            side='left', padx=(0, 12))
        tk.Label(banner,text='DayDrive',font=('Segoe UI',22,'bold'),bg='#102b40',fg='white').pack(side='left')
        tk.Label(banner,text='B3D    /    70mai     •     DEV  0.4.1',bg='#102b40',fg='#85e5d4').pack(side='right')
        def line():
            f = tk.Frame(self,bg='#eef3f6')
            f.pack(fill='x',padx=22,pady=9)
            return f
        top = line()
        self.browse = ttk.Button(top,text='Vybrať kartu alebo priečinok',command=self.choose)
        self.browse.pack(side='left')
        self.extra = tk.BooleanVar()
        self.check = tk.Checkbutton(top,text='Pri načítaní karty pridať Event a Parking',variable=self.extra,bg='#eef3f6')
        self.check.pack(side='left',padx=12)
        self.segments = []
        self.editor = ttk.Button(top, text='Časová os', style='Timeline.TButton', width=12,
                                 command=self.open_timeline, state='disabled')
        self.editor.pack(side='right')
        self.path = tk.StringVar(value='Pre časovú os načítaj kartu alebo priečinok a vyber jeden deň.')
        tk.Label(self,textvariable=self.path,bg='#eef3f6',fg='#355469',anchor='w').pack(fill='x',padx=24)
        area = line()
        area.pack_configure(expand=True,fill='both')
        self.table = ttk.Treeview(area,columns=('date','start','end','clips','duration'),show='headings',height=5)
        for key,title,width in zip(self.table['columns'],('Dátum','Od','Do','Úseky','Čas záznamu'),(150,120,120,90,150)):
            self.table.heading(key,text=title)
            self.table.column(key,width=width,anchor='center')
        scroll = ttk.Scrollbar(area,command=self.table.yview)
        scroll.pack(side='right',fill='y')
        self.table.configure(yscrollcommand=scroll.set)
        self.table.pack(fill='both',expand=True)
        tools=line()
        self.delete=ttk.Button(tools,text='Zmazať deň…',command=self.delete_day,state='disabled')
        self.delete.pack(side='right')
        self.find=ttk.Button(tools,text='Vyhľadať situácie',command=self.find_events,state='disabled')
        self.find.pack(side='right',padx=8)
        self.hide=ttk.Button(tools,text='Skryť deň',command=self.hide_day,state='disabled')
        self.hide.pack(side='right')
        self.note=tk.StringVar(value='Na náhľad vyber jeden deň.')
        tk.Label(tools,textvariable=self.note,bg='#eef3f6',fg='#355469').pack(side='left')
        actions = line()
        self.all = ttk.Button(actions,text='Všetky dni',command=lambda:self.table.selection_set(self.table.get_children()))
        self.all.pack(side='left')
        tk.Label(actions,text='Dĺžka na deň',bg='#eef3f6').pack(side='left',padx=12)
        self.length = ttk.Combobox(actions,values=['30 s','60 s','120 s','180 s','300 s','600 s'],state='readonly',width=7)
        self.length.current(5)
        self.length.pack(side='left')
        self.go = ttk.Button(actions,text='Vytvoriť časozber',style='Go.TButton',command=self.make,state='disabled')
        self.go.pack(side='right')
        self.preview=ttk.Button(actions,text='Náhľad dňa',command=self.preview_day,state='disabled')
        self.preview.pack(side='right',padx=6)
        self.table.bind('<<TreeviewSelect>>',self.controls)
        self.length.bind('<<ComboboxSelected>>',self.controls)
        self.play = ttk.Button(actions,text='Prehrať výsledok',command=self.open_result,state='disabled')
        self.play.pack(side='right',padx=8)
        footer = line()
        self.stop = ttk.Button(footer,text='Zrušiť',command=self.cancel.set,state='disabled')
        self.stop.pack(side='right')
        self.status = tk.StringVar(value='Full HD   •   30 snímok/s   •   bez zvuku   •   spracovanie v počítači')
        tk.Label(footer,textvariable=self.status,wraplength=620,justify='left',bg='#eef3f6',fg='#12394b').pack(side='left')
        self.progress = ttk.Progressbar(self,mode='indeterminate')
        self.progress.pack(fill='x',side='bottom')
        self.after(100,self.poll)

    def close(self):
        if self.busy:
            self.cancel.set()
            self.status.set('Ukončujem spracovanie…')
            self.after(300,self.close)
        else:
            self.destroy()

    def report(self,s):
        if self.cancel.is_set():
            raise InterruptedError()
        if s:
            self.jobs.put(('status',s))

    def enable(self,busy):
        self.busy=busy
        self.controls()
        for w in (self.browse,self.check,self.all):
            w.configure(state='disabled' if busy else 'normal')
        self.stop.configure(state='normal' if busy else 'disabled')
        self.go.configure(state='normal' if self.table.selection() and not busy else 'disabled')
        self.play.configure(state='normal' if self.output and not busy else 'disabled')
        self.length.configure(state='disabled' if busy else 'readonly')
        if busy:
            self.progress.start()
        else:
            self.progress.stop()

    def run(self,fn,kind):
        self.cancel.clear()
        self.enable(True)
        def work():
            try:
                self.jobs.put((kind,fn()))
            except InterruptedError:
                self.jobs.put(('error','Spracovanie zrušené.'))
            except Exception as e:
                self.jobs.put(('error',str(e)))
        threading.Thread(target=work,daemon=True).start()

    def choose(self):
        folder=filedialog.askdirectory(title='Vyber kartu alebo priečinok s videami')
        if not folder:
            return
        self.days={}
        self.output=None
        self.table.delete(*self.table.get_children())
        self.path.set(folder)
        events=self.extra.get()
        self.source=Path(folder).resolve()
        def load():
            days,errors=scan(self.source,self.report,events)
            return days,errors,snapshot(days,self.source)
        self.run(load,'scan')

    def controls(self,event=None):
        keys=self.table.selection()
        day=keys[0] if len(keys)==1 and keys[0] in self.days else None
        enabled=bool(day and not self.busy)
        self.go.configure(state='normal' if keys and not self.busy else 'disabled')
        self.editor.configure(state='normal' if enabled else 'disabled')
        self.preview.configure(state='normal' if enabled else 'disabled')
        self.find.configure(state='normal' if enabled else 'disabled')
        self.hide.configure(state='normal' if enabled else 'disabled')
        self.delete.configure(state='normal' if enabled and (self.source,day) not in self.exported else 'disabled')
        if day:
            seconds=sum(p[3] for p in self.days[day])
            duration=min(seconds,int(self.length.get().split()[0]),600)
            self.note.set(f'Náhľad   •   {round(duration)//60}:{round(duration)%60:02d}   •   {seconds/max(duration,0.001):.1f}×   •   640 × 360')
        else:
            self.note.set('Pre časovú os a náhľad vyber jeden deň.')

    def open_timeline(self):
        keys = self.table.selection()
        if not self.busy and len(keys) == 1 and keys[0] in self.days:
            return Timeline(self, keys[0])

    def preview_day(self):
        if self.busy or len(self.table.selection())!=1:
            return
        day=self.table.selection()[0]
        seconds=min(600,int(self.length.get().split()[0]))
        parts=self.days[day]
        target=Path(self.previews.name)/f'{day}-{uuid.uuid4().hex[:6]}.mp4'
        def render():
            export(parts,target,seconds,self.report,640,360)
            return target
        self.run(render,'preview')

    def hide_day(self):
        if not self.busy and len(self.table.selection())==1:
            day=self.table.selection()[0]
            self.table.delete(day)
            self.status.set('Deň je skrytý do ďalšieho načítania. Originály zostali zachované.')
            self.controls()

    def find_events(self):
        if self.busy or len(self.table.selection())!=1:
            return
        day=self.table.selection()[0]
        parts=self.days[day]
        self.run(lambda:(day,parts,detect(parts,self.report)),'events')

    def show_events(self,data):
        day,parts,hits=data
        if not hits:
            messagebox.showinfo('Kontrola obrazu','Bez nálezov. Analýza môže prehliadnuť aj skutočnú kolíziu.')
            return
        box=tk.Toplevel(self)
        box.title('Situácie na kontrolu  •  '+day)
        box.geometry('790x450')
        box.transient(self)
        box.grab_set()
        ttk.Label(box,text='Možné situácie   •   '+str(len(hits)),font=('Segoe UI',15,'bold')).pack(anchor='w',padx=15,pady=8)
        ttk.Label(box,text='Výtlk, tieň alebo strih môžu vyvolať falošný nález. Zoznam nepotvrdzuje nehody.').pack(anchor='w',padx=15)
        row=ttk.Frame(box)
        row.pack(padx=15,pady=10,fill='both',expand=True)
        choices=tk.Listbox(row,exportselection=False,font=('Segoe UI',10))
        bar=ttk.Scrollbar(row,command=choices.yview)
        bar.pack(side='right',fill='y')
        choices.configure(yscrollcommand=bar.set)
        choices.pack(side='left',fill='both',expand=True)
        for t,reason,path in hits:
            choices.insert('end',f'  {t:%H:%M:%S}    •    {reason}    •    {path.name}')
        choices.selection_set(0)
        ttk.Label(box,text='Do 10 s pred a po náleze, potom 0,5× s oranžovým pásikom. Výrez je bez zvuku.').pack(anchor='w',padx=15)
        def launch(save):
            if not choices.curselection():
                return
            hit=hits[choices.curselection()[0]]
            if save:
                dest=filedialog.askdirectory(parent=box,title='Uložiť výrez mimo zdrojového priečinka')
                if not dest:
                    return
                if Path(dest).resolve().is_relative_to(self.source):
                    messagebox.showwarning('Výstup','Vyber priečinok mimo zdroja.',parent=box)
                    return
            else:
                dest=self.previews.name
            target=Path(dest)/f'DayDrive_{hit[0]:%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:6]}.mp4'
            box.destroy()
            def job():
                render_event(parts,hit,target,self.report)
                return (target,data,save)
            self.run(job,'clip')
        buttons=ttk.Frame(box)
        buttons.pack(pady=10)
        ttk.Button(buttons,text='Prehrať výrez',command=lambda:launch(False)).pack(side='left',padx=5)
        ttk.Button(buttons,text='Uložiť MP4',command=lambda:launch(True)).pack(side='left',padx=5)
        ttk.Button(buttons,text='Zavrieť',command=box.destroy).pack(side='left',padx=5)

    def delete_day(self):
        if self.busy or len(self.table.selection())!=1:
            return
        day=self.table.selection()[0]
        if (self.source,day) in self.exported:
            return
        date=datetime.fromisoformat(day).strftime('%d.%m.%Y')
        files,held=plan(self.days,day,self.records)
        if not files:
            messagebox.showinfo('Ochrana záznamov','Žiadne samostatné súbory na zmazanie.')
            return
        size=sum(v[2] for v in files.values())/1048576
        if messagebox.askyesno('Trvalo zmazať originály?',
            f'{date}   •   {len(files)} súborov   •   {size:.1f} MB\n{self.source}\n'
            f'Chránené úseky: {len(held)}. Zmažú sa aj načítané udalosti a parkovanie, ak boli zahrnuté.\n'
            'Zmazanie zo zdroja je nevratné. Pokračovať?',icon='warning',default='no'):
            self.run(lambda:remove(files,self.source,self.report),'deleted')

    def make(self):
        selected=sorted(self.table.selection())
        if not selected:
            messagebox.showinfo('Výber','Označ aspoň jeden deň.')
            return
        dest=filedialog.askdirectory(title='Kam uložiť denné MP4? Vyber disk počítača.')
        if not dest:
            return
        if Path(dest).resolve().is_relative_to(Path(self.path.get()).resolve()):
            messagebox.showwarning('Výstup','Vyber priečinok mimo zdrojových záznamov.')
            return
        length=int(self.length.get().split()[0])
        def save():
            outputs=[]
            for day in selected:
                self.report('Pripravujem '+day)
                p=Path(dest)/f'DayDrive_{day}_{length}s.mp4'
                i=1
                while p.exists():
                    p=Path(dest)/f'DayDrive_{day}_{length}s_{i}.mp4'
                    i+=1
                export(self.days[day],p,length,self.report)
                self.jobs.put(('exported',(self.source,day)))
                outputs.append(p)
            return outputs
        self.output=None
        self.run(save,'done')

    def open_result(self):
        try:
            os.startfile(str(self.output))
        except OSError as e:
            messagebox.showerror('Otvorenie',str(e))

    def poll(self):
        while not self.jobs.empty():
            kind,data=self.jobs.get()
            if kind=='status':
                self.status.set(data)
                continue
            if kind=='events':
                self.status.set('Kontrola dokončená. Možné situácie: '+str(len(data[2])))
                self.show_events(data)
            elif kind=='clip':
                self.output,events,saved=data
                if saved:
                    self.exported.add((self.source,events[0]))
                self.play.configure(text='Prehrať výrez')
                self.status.set(str(self.output) if saved else 'Dočasný výrez pripravený.')
                self.show_events(events)
                self.open_result()
            elif kind=='scan':
                days,errors,self.records=data
                self.days={str(k):days[k] for k in sorted(days)}
                for key,parts in self.days.items():
                    end=max(a+timedelta(seconds=d) for a,_,_,d in parts)
                    dur=timedelta(seconds=round(sum(p[3] for p in parts)))
                    self.table.insert('',0,iid=key,values=(parts[0][0].strftime('%d.%m.%Y'),parts[0][0].strftime('%H:%M:%S'),
                        '24:00:00' if str(end.date())!=key else end.strftime('%H:%M:%S'),len(parts),str(dur)))
                self.table.selection_set(self.table.get_children())
                self.status.set(f'Počet dní: {len(days)}   •   Vynechané súbory: {len(errors)}   •   Vyber jeden alebo viac dní.')
                if errors:
                    messagebox.showwarning('Vynechané videá', '\n'.join(errors[:8]))
                elif not days:
                    self.status.set('Nenašiel som videá. Vyber priečinok Normal alebo Front.')
            elif kind=='exported':
                self.exported.add(data)
                continue
            elif kind=='deleted':
                removed,failed=data
                gone=set(removed)
                for key in list(self.table.get_children()):
                    parts=[p for p in self.days[key] if p[1] not in gone]
                    if not parts:
                        self.table.delete(key)
                        del self.days[key]
                    elif len(parts)!=len(self.days[key]):
                        self.days[key]=parts
                        end=max(a+timedelta(seconds=d) for a,_,_,d in parts)
                        self.table.item(key,values=(parts[0][0].strftime('%d.%m.%Y'),parts[0][0].strftime('%H:%M:%S'),
                            '24:00:00' if str(end.date())!=key else end.strftime('%H:%M:%S'),len(parts),
                            str(timedelta(seconds=round(sum(p[3] for p in parts))))))
                self.status.set(f'Zmazané súbory: {len(removed)}   •   Chyby: {len(failed)}')
                if failed:
                    messagebox.showwarning('Nezmazané súbory','\n'.join(failed[:6]))
            elif kind=='preview':
                self.output=data
                self.play.configure(text='Prehrať náhľad')
                self.status.set('Dočasný náhľad pripravený. Časozber uložíš cez Vytvoriť časozber.')
                self.open_result()
            elif kind=='done':
                self.output=data[0] if len(data)==1 else data[0].parent
                self.status.set(f'Hotovo   •   MP4 súbory: {len(data)}   •   {self.output}')
                self.play.configure(text='Prehrať výsledok' if len(data)==1 else 'Otvoriť priečinok')
            else:
                self.status.set(data)
            self.enable(False)
        self.after(100,self.poll)


if __name__=='__main__':
    DayDrive().mainloop()
