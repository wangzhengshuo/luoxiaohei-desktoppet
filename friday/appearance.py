"""Live percentage sliders for the pet, with coalesced redraw and saved values."""
import tkinter as tk


class AppearancePanel:
    def __init__(self, app):
        self.app=app;self.pending=None;self.saving=None
        self.window=tk.Toplevel(app.root)
        self.window.title('小黑 · 大小与透明度')
        self.window.configure(bg='#edf3f6');self.window.resizable(False,False)
        self.window.attributes('-topmost',True)
        self.values={name:tk.IntVar(self.window,value=round(value*100))
                     for name,value in (('scale',app.pet.scale),('opacity',app.opacity))}
        self.controls={};self.labels={}
        frame=tk.Frame(self.window,bg='#edf3f6',padx=25,pady=20);frame.pack()
        tk.Label(frame,text='调成你喜欢的样子',font=('Microsoft YaHei UI',13,'bold'),
                 bg='#edf3f6',fg='#344554',anchor='w').pack(fill='x',pady=(0,14))
        for name,title,hint in (
                ('scale','大小','100% 为原来的正常大小'),
                ('opacity','透明度','1% 接近透明，100% 完全显示')):
            row=tk.Frame(frame,bg='#edf3f6');row.pack(fill='x',pady=(6,0))
            tk.Label(row,text=title,bg='#edf3f6',fg='#344554',font=('Microsoft YaHei UI',10)).pack(side='left')
            label=tk.StringVar(self.window,value=f'{self.values[name].get()}%');self.labels[name]=label
            tk.Label(row,textvariable=label,width=5,anchor='e',bg='#edf3f6',fg='#467d88',
                     font=('Microsoft YaHei UI',11,'bold')).pack(side='right')
            control=tk.Scale(frame,from_=1,to=100,resolution=1,orient='horizontal',
                variable=self.values[name],showvalue=False,length=330,sliderlength=22,
                bg='#edf3f6',fg='#344554',troughcolor='#d2e2e3',activebackground='#91bcb8',
                highlightthickness=0,bd=0,width=9,command=lambda value,n=name:self.changed(n,value))
            control.pack(fill='x',pady=(2,0));self.controls[name]=control
            control.bind('<ButtonRelease-1>',lambda _:self.flush())
            tk.Label(frame,text=hint,bg='#edf3f6',fg='#71818b',anchor='w',
                     font=('Microsoft YaHei UI',9)).pack(fill='x',pady=(0,9))
        tk.Label(frame,text='拖动实时预览，自动保存。也可从系统托盘打开这里。',
                 bg='#edf3f6',fg='#71818b',font=('Microsoft YaHei UI',9)).pack(pady=(7,16))
        buttons=tk.Frame(frame,bg='#edf3f6');buttons.pack(fill='x')
        tk.Button(buttons,text='恢复默认',command=self.reset,width=10).pack(side='left')
        tk.Button(buttons,text='完成',command=self.close,width=10).pack(side='right')
        self.window.protocol('WM_DELETE_WINDOW',self.close)
        self.window.bind('<Escape>',lambda _:self.close())
        self.window.update_idletasks()
        area=app.areas[0];width=self.window.winfo_width();height=self.window.winfo_height()
        self.window.geometry(f'+{round((area[0]+area[2]-width)/2)}+{round((area[1]+area[3]-height)/2)}')

    def changed(self,name,value):
        self.labels[name].set(f'{round(float(value))}%')
        if self.pending is None:self.pending=self.window.after(25,self.apply)
        if self.saving is not None:self.window.after_cancel(self.saving)
        self.saving=self.window.after(350,self.flush)

    def apply(self):
        self.pending=None
        self.app.set_scale(self.values['scale'].get()/100,save=False)
        self.app.set_opacity(self.values['opacity'].get()/100,save=False)

    def flush(self):
        if self.pending is not None:self.window.after_cancel(self.pending);self.pending=None
        if self.saving is not None:self.window.after_cancel(self.saving);self.saving=None
        self.apply();self.app._save()

    def reset(self):
        for name in self.values:
            self.values[name].set(100);self.labels[name].set('100%')
        self.flush()

    def close(self):
        self.flush();self.app.appearance_panel=None;self.window.destroy()
