import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from datetime import datetime, timedelta
import json, os, sys, socket, queue, threading, subprocess
from pathlib import Path
from uuid import uuid4

APP = 'ANT-PROCASTINADOR'
DAYS = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo']
HOME = Path(os.getenv('LOCALAPPDATA', Path.home())) / 'AntProcastinador'
FILE = HOME / 'data.json'
BG, PANEL, FG, ACCENT = '#09090b', '#18181b', '#f4f4f5', '#8b5cf6'

def load():
    if FILE.exists():
        return json.loads(FILE.read_text(encoding='utf-8'))
    return {'name':'', 'tasks':[], 'history':{}, 'interval':10, 'cutoff':'23:00', 'configured':False}

def save(data):
    HOME.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(FILE)

def startup_path():
    return Path(os.environ['APPDATA']) / 'Microsoft/Windows/Start Menu/Programs/Startup/ant-procastinador.vbs'

def startup(enable):
    if sys.platform != 'win32':
        raise OSError('Inicialização automática disponível apenas no Windows.')
    p = startup_path()
    if not enable:
        p.unlink(missing_ok=True); return
    exe = Path(sys.executable)
    if getattr(sys, 'frozen', False):
        args = [str(exe), '--startup']
    else:
        runner = exe.with_name('pythonw.exe')
        args = [str(runner if runner.exists() else exe), str(Path(__file__).resolve()), '--startup']
    cmd = subprocess.list2cmdline(args).replace('"', '""')
    p.write_text(f'Set sh = CreateObject("WScript.Shell")\nsh.Run "{cmd}", 0, False\n', encoding='utf-16')

def valid_time(s):
    try: return datetime.strptime(s, '%H:%M').strftime('%H:%M')
    except ValueError: raise ValueError('Use um horário HH:MM válido.')

class App:
    def __init__(self, root):
        self.root = root; self.data = load(); self.alerts = {}; self.next_alert = {}; self.seen = set(); self.day = ''; self.tray = None; self.commands = queue.Queue()
        root.title(APP); root.geometry('950x760'); root.minsize(760,650); root.configure(bg=BG)
        style = ttk.Style(root); style.theme_use('clam')
        style.configure('.', background=BG, foreground=FG, font=('Segoe UI',10))
        style.configure('TButton', background=PANEL, foreground=FG, padding=8); style.map('TButton',background=[('active','#4c1d95')])
        style.configure('Treeview', background=PANEL, fieldbackground=PANEL, foreground=FG,rowheight=32); style.map('Treeview',background=[('selected','#5b21b6')])
        style.configure('Treeview.Heading',background='#27272a',foreground=FG)
        style.configure('TEntry',fieldbackground=PANEL,foreground=FG,insertcolor=FG)
        style.configure('TCheckbutton',background=BG,foreground=FG)
        style.configure('TNotebook',background=BG); style.configure('TNotebook.Tab',background=PANEL,foreground=FG,padding=10); style.map('TNotebook.Tab',background=[('selected','#5b21b6')])
        head=ttk.Frame(root,padding=20); head.pack(fill='x')
        ttk.Label(head,text=APP,font=('Segoe UI',24,'bold'),foreground=ACCENT).pack(anchor='w')
        self.greet=ttk.Label(head); self.greet.pack(anchor='w')
        self.tabs=ttk.Notebook(root); self.tabs.pack(fill='both',expand=True,padx=20,pady=(0,15))
        self.today=ttk.Frame(self.tabs,padding=12); self.routine=ttk.Frame(self.tabs,padding=12); self.journal=ttk.Frame(self.tabs,padding=12); self.settings=ttk.Frame(self.tabs,padding=12)
        for frame,title in [(self.today,'Hoje'),(self.routine,'Rotina semanal'),(self.journal,'Aprendizado'),(self.settings,'Configurações')]: self.tabs.add(frame,text=title)
        self.stats=ttk.Label(self.today,font=('Segoe UI',15,'bold')); self.stats.pack(anchor='w')
        self.heat=tk.Canvas(self.today,height=120,bg=BG,highlightthickness=0); self.heat.pack(fill='x',pady=8)
        self.daily=self.tree(self.today,('Horário','Atividade','Status'))
        ttk.Button(self.today,text='Concluir atividade',command=self.complete_selected).pack(anchor='w',pady=8)
        self.week=self.tree(self.routine,('Horário','Atividade','Dias','Tipo'))
        bar=ttk.Frame(self.routine); bar.pack(fill='x',pady=8)
        for label,fn in [('Adicionar',lambda:self.edit()),('Editar',self.edit_selected),('Remover',self.remove)]: ttk.Button(bar,text=label,command=fn).pack(side='left',padx=3)
        self.notes=tk.Text(self.journal,bg=PANEL,fg=FG,wrap='word',relief='flat'); self.notes.pack(fill='both',expand=True); self.notes.config(state='disabled')
        self.name=tk.StringVar(value=self.data['name']); self.interval=tk.StringVar(value=str(self.data['interval'])); self.cutoff=tk.StringVar(value=self.data['cutoff']); self.boot=tk.BooleanVar(value=sys.platform=='win32' and startup_path().exists())
        for label,var in [('Seu nome',self.name),('Repetir lembretes prioritários (minutos)',self.interval),('Limite de horário para repetição',self.cutoff)]:
            ttk.Label(self.settings,text=label).pack(anchor='w',pady=(12,3)); ttk.Entry(self.settings,textvariable=var).pack(anchor='w')
        ttk.Checkbutton(self.settings,text='Iniciar automaticamente com o Windows',variable=self.boot).pack(anchor='w',pady=12)
        ttk.Button(self.settings,text='Salvar configurações',command=self.save_settings).pack(anchor='w')
        ttk.Button(self.settings,text='Encerrar aplicativo',command=self.quit).pack(anchor='w',pady=20)
        ttk.Label(root,text='Fechar a janela mantém os lembretes ativos. Para sair, use Configurações.',foreground='#a1a1aa').pack(pady=(0,12))
        root.protocol('WM_DELETE_WINDOW',self.hide); self.refresh(); self.start_tray(); root.after(300,self.poll)
        if not self.data['configured']: root.after(100,self.setup)
        elif '--startup' in sys.argv: self.hide()
        root.after(1000,self.tick)
    def tree(self,parent,cols):
        t=ttk.Treeview(parent,columns=cols,show='headings',selectmode='browse')
        for c in cols: t.heading(c,text=c); t.column(c,width=110 if c=='Horário' else 200,stretch=True)
        t.pack(fill='both',expand=True); return t
    def setup(self):
        messagebox.showinfo(APP,'Bem-vindo! Defina seu nome, confirme a inicialização automática e cadastre sua rotina semanal. O aplicativo continuará ativo quando fechar a janela.')
        self.boot.set(sys.platform=='win32'); self.tabs.select(self.settings)
    def save_settings(self):
        try:
            name=self.name.get().strip(); interval=int(self.interval.get()); cutoff=valid_time(self.cutoff.get())
            if not name or not 1<=interval<=180: raise ValueError('Informe um nome e intervalo entre 1 e 180 minutos.')
            if sys.platform=='win32': startup(self.boot.get())
            elif self.boot.get(): raise ValueError('Inicialização automática disponível apenas no Windows.')
            first=not self.data['configured']; self.data.update(name=name,interval=interval,cutoff=cutoff,configured=True); save(self.data); self.refresh()
            if first: self.tabs.select(self.routine); self.edit()
        except (ValueError,OSError) as e: messagebox.showerror(APP,str(e))
    def tasks_today(self): return sorted([t for t in self.data['tasks'] if datetime.now().weekday() in t['days']],key=lambda t:t['time'])
    def records(self): return self.data['history'].get(datetime.now().date().isoformat(),{})
    def refresh(self):
        self.greet.config(text=f"Olá, {self.data['name'] or 'visitante'}  •  {datetime.now():%d/%m/%Y}")
        for tree in (self.daily,self.week): tree.delete(*tree.get_children())
        for t in self.tasks_today(): self.daily.insert('', 'end',iid=t['id'],values=(t['time'],t['title'],'Concluída' if t['id'] in self.records() else 'Pendente'))
        for t in sorted(self.data['tasks'],key=lambda t:t['time']): self.week.insert('','end',iid=t['id'],values=(t['time'],t['title'],', '.join(DAYS[d][:3] for d in t['days']),'Estudo' if t['study'] else 'Geral'))
        dates={d for d,r in self.data['history'].items() if r}; today=datetime.now().date(); d=today if today.isoformat() in dates else today-timedelta(days=1); streak=0
        while d.isoformat() in dates: streak+=1; d-=timedelta(days=1)
        self.stats.config(text=f'{len(self.records())} concluídas hoje  •  {streak} dias de consistência')
        self.heat.delete('all'); start=today-timedelta(days=today.weekday()+77)
        for w in range(12):
            for j in range(7):
                d=start+timedelta(days=w*7+j)
                if d<=today: self.heat.create_rectangle(w*17+3,j*17+2,w*17+16,j*17+15,fill=ACCENT if d.isoformat() in dates else '#27272a',outline='')
        self.heat.create_text(225,12,anchor='nw',fill=FG,text='Consistência • últimas 12 semanas')
        self.notes.config(state='normal'); self.notes.delete('1.0','end')
        for d,records in sorted(self.data['history'].items(),reverse=True):
            for r in records.values():
                if r.get('note'): self.notes.insert('end',f"{d} — {r['title']}\n{r['note']}\n\n")
        self.notes.config(state='disabled')
    def find(self,id): return next((t for t in self.data['tasks'] if t['id']==id),None)
    def edit_selected(self):
        if self.week.selection(): self.edit(self.find(self.week.selection()[0]))
    def edit(self,t=None):
        t=t or {'id':uuid4().hex,'title':'','time':'15:00','days':list(range(5)),'study':False,'priority':True,'message':''}
        win=tk.Toplevel(self.root); win.title('Personalizar atividade'); win.configure(bg=BG); win.transient(self.root); win.grab_set(); f=ttk.Frame(win,padding=20); f.pack(fill='both',expand=True)
        fields={}
        for key,label in [('title','Atividade'),('time','Horário HH:MM'),('message','Orientação / objetivo')]:
            ttk.Label(f,text=label).pack(anchor='w'); v=tk.StringVar(value=t[key]); fields[key]=v; ttk.Entry(f,textvariable=v,width=48).pack(fill='x',pady=(0,8))
        days=[tk.BooleanVar(value=i in t['days']) for i in range(7)]
        for i,v in enumerate(days): ttk.Checkbutton(f,text=DAYS[i],variable=v).pack(anchor='w')
        study=tk.BooleanVar(value=t['study']); priority=tk.BooleanVar(value=t['priority'])
        ttk.Checkbutton(f,text='Estudo: pedir resumo do aprendizado',variable=study).pack(anchor='w'); ttk.Checkbutton(f,text='Prioritária: repetir lembretes',variable=priority).pack(anchor='w')
        def commit():
            try:
                title=fields['title'].get().strip(); time=valid_time(fields['time'].get()); selected=[i for i,v in enumerate(days) if v.get()]
                if not title or not selected: raise ValueError('Informe atividade e pelo menos um dia.')
                item=dict(id=t['id'],title=title,time=time,days=selected,study=study.get(),priority=priority.get(),message=fields['message'].get())
                self.data['tasks']=[x for x in self.data['tasks'] if x['id']!=t['id']]+[item]; save(self.data); self.close_alert(t['id']); self.seen.discard(t['id']); self.next_alert.pop(t['id'],None); self.refresh(); win.destroy()
            except (ValueError,OSError) as e: messagebox.showerror(APP,str(e),parent=win)
        ttk.Button(f,text='Salvar atividade',command=commit).pack(pady=12)
    def remove(self):
        if self.week.selection() and messagebox.askyesno(APP,'Remover esta atividade da rotina?'):
            id=self.week.selection()[0]; self.data['tasks']=[t for t in self.data['tasks'] if t['id']!=id]; save(self.data); self.close_alert(id); self.refresh()
    def complete_selected(self):
        if self.daily.selection(): self.complete(self.find(self.daily.selection()[0]))
    def complete(self,t):
        if not t or t['id'] in self.records(): return
        note=''
        if t['study']:
            note=simpledialog.askstring('Diário de aprendizado','O que você aprendeu? Quais dificuldades encontrou?',parent=self.alerts.get(t['id'],self.root))
            if note is None: return
            if not note.strip(): messagebox.showinfo(APP,'Escreva ao menos uma breve reflexão.'); return
        self.data['history'].setdefault(datetime.now().date().isoformat(),{})[t['id']]={'title':t['title'],'note':note,'completed_at':datetime.now().isoformat()}; save(self.data); self.close_alert(t['id']); self.refresh()
    def close_alert(self,id):
        win=self.alerts.pop(id,None)
        if win: win.destroy()
    def alert(self,t):
        id=t['id']; win=tk.Toplevel(self.root); self.alerts[id]=win; win.title(APP); win.configure(bg=BG); win.attributes('-topmost',True); f=ttk.Frame(win,padding=20); f.pack()
        ttk.Label(f,text=f"{t['time']} — {t['title']}",font=('Segoe UI',16,'bold')).pack(anchor='w'); ttk.Label(f,text=t['message'] or 'Hora de cumprir sua atividade.',wraplength=420).pack(anchor='w',pady=12)
        def postpone(minutes): self.next_alert[id]=datetime.now()+timedelta(minutes=minutes); self.close_alert(id)
        ttk.Button(f,text='Concluir',command=lambda:self.complete(t)).pack(fill='x'); ttk.Button(f,text='Adiar 15 minutos',command=lambda:postpone(15)).pack(fill='x',pady=5); win.protocol('WM_DELETE_WINDOW',lambda:postpone(self.data['interval']) if t['priority'] else self.close_alert(id)); win.bell()
    def tick(self):
        now=datetime.now(); day=now.date().isoformat()
        if day!=self.day:
            for id in list(self.alerts): self.close_alert(id)
            self.day=day; self.seen.clear(); self.next_alert.clear(); self.refresh()
        if self.data['configured']:
            for t in self.tasks_today():
                id=t['id']
                if id in self.records() or id in self.alerts or t['time']>now.strftime('%H:%M'): continue
                if id not in self.seen or (id in self.next_alert and now>=self.next_alert[id] and (not t['priority'] or now.strftime('%H:%M')<=self.data['cutoff'])):
                    self.seen.add(id); self.next_alert.pop(id,None); self.alert(t)
        self.root.after(1000,self.tick)
    def start_tray(self):
        try:
            import pystray
            from PIL import Image,ImageDraw
            img=Image.new('RGBA',(64,64),BG); d=ImageDraw.Draw(img); d.ellipse((5,5,59,59),fill=ACCENT); d.line([(18,32),(28,43),(47,20)],fill=FG,width=6)
            self.tray=pystray.Icon('ant-procastinador',img,APP,pystray.Menu(pystray.MenuItem('Abrir',lambda *_:self.commands.put('open'),default=True)))
            threading.Thread(target=self.tray.run,daemon=True).start()
        except Exception: self.tray=None
    def poll(self):
        while not self.commands.empty(): self.commands.get(); self.root.deiconify(); self.root.lift()
        self.root.after(300,self.poll)
    def hide(self):
        if self.tray and sys.platform=='win32' and self.tray.visible: self.root.withdraw()
        else: self.root.iconify()
    def quit(self):
        if messagebox.askyesno(APP,'Encerrar? Os lembretes param até a próxima execução.'):
            if self.tray: self.tray.stop()
            self.root.destroy()

def main():
    lock=socket.socket();
    try: lock.bind(('127.0.0.1',48653))
    except OSError: return
    root=tk.Tk()
    try: App(root); root.mainloop()
    except (OSError,ValueError) as e: messagebox.showerror(APP,f'Não foi possível carregar os dados: {e}'); root.destroy()
    finally: lock.close()

if __name__=='__main__': main()
