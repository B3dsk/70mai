import os
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from datetime import datetime, timedelta
from drive import scan, export


class DayDrive(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('B3D DayDrive   •   70mai   /   0.1 DEV')
        self.geometry('860x590')
        self.minsize(760,520)
        self.configure(bg='#eef3f6')
        self.option_add('*Font', '{Segoe UI} 10')
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('Treeview', rowheight=36, background='white', foreground='#183249', borderwidth=0)
        style.configure('Treeview.Heading', background='#e1e9ee', padding=8)
        style.map('Treeview', background=[('selected','#106c70')])
        style.configure('TButton',padding=(12,9))
        style.configure('Go.TButton',background='#006c67',foreground='white')
        style.map('Go.TButton',background=[('disabled','#80969b'),('active','#075555')])
        self.jobs = queue.Queue()
        self.cancel = threading.Event()
        self.busy = False
        self.days = {}
        self.output = None
        self.protocol('WM_DELETE_WINDOW',self.close)
        banner = tk.Frame(self,bg='#102b40',padx=24,pady=14)
        banner.pack(fill='x')
        tk.Label(banner,text='DayDrive',font=('Segoe UI',22,'bold'),bg='#102b40',fg='white').pack(side='left')
        tk.Label(banner,text='B3D    /    70mai     •     DEV  0.1',bg='#102b40',fg='#85e5d4').pack(side='right')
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
        self.path = tk.StringVar(value='Vyber kartu, Normal alebo Front. Každý deň sa uloží do vlastného MP4.')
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
        actions = line()
        self.all = ttk.Button(actions,text='Všetky dni',command=lambda:self.table.selection_set(self.table.get_children()))
        self.all.pack(side='left')
        tk.Label(actions,text='Dĺžka na deň',bg='#eef3f6').pack(side='left',padx=12)
        self.length = ttk.Combobox(actions,values=['30 s','60 s','120 s','180 s','300 s','600 s'],state='readonly',width=7)
        self.length.current(2)
        self.length.pack(side='left')
        self.go = ttk.Button(actions,text='Vytvoriť časozber',style='Go.TButton',command=self.make,state='disabled')
        self.go.pack(side='right')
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
        for w in (self.browse,self.check,self.all):
            w.configure(state='disabled' if busy else 'normal')
        self.stop.configure(state='normal' if busy else 'disabled')
        self.go.configure(state='normal' if self.days and not busy else 'disabled')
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
        self.run(lambda:scan(Path(folder),self.report,events),'scan')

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
            if kind=='scan':
                days,errors=data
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
