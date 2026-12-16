"""Tkinter desktop UI. Network work stays off the UI thread."""
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from .core import diagnose, validate_target, advice, demo_report
from .storage import load_history, save_history, format_report

BG = '#edf2f7'
NAV = '#17263b'
INK = '#18283d'
MUTED = '#64748b'
BLUE = '#2563eb'


class NetCheck(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('NetCheck | Amir Dewan')
        self.geometry('1120x800')
        self.minsize(850, 740)
        self.configure(bg=BG)
        self.events = queue.Queue()
        self.busy = False
        self.current = None
        self.history_error = ''
        try:
            self.history = load_history()
        except (OSError, ValueError) as exc:
            self.history = []
            self.history_error = f'History could not be loaded: {exc}'
        self.host = tk.StringVar(value='example.com')
        self.port = tk.StringVar(value='443')
        self.protocol = tk.StringVar(value='https')
        self.status = tk.StringVar(value=self.history_error or 'Ready to run a diagnostic.')
        self.build()
        self.refresh_history()
        self.after(80, self.poll)

    def build(self):
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('Treeview', rowheight=32, background='white', fieldbackground='white', foreground=INK, font=('Segoe UI', 10), borderwidth=0)
        style.configure('Treeview.Heading', background='#e6edf6', foreground=INK, font=('Segoe UI', 10, 'bold'), padding=8)
        style.map('Treeview', background=[('selected', '#dbeafe')], foreground=[('selected', INK)])
        style.configure('TEntry', padding=8)
        style.configure('TCombobox', padding=8)
        style.configure('TButton', padding=(12, 9), font=('Segoe UI', 10))
        style.configure('Primary.TButton', background=BLUE, foreground='white')
        style.map('Primary.TButton', background=[('active', '#1d4ed8'), ('disabled', '#94a3b8')])

        nav = tk.Frame(self, bg=NAV, width=250)
        nav.pack(side='left', fill='y')
        nav.pack_propagate(False)
        tk.Label(nav, text='NETCHECK', bg=NAV, fg='white', font=('Segoe UI', 23, 'bold')).pack(anchor='w', padx=23, pady=(30, 0))
        tk.Label(nav, text='NETWORK DIAGNOSTICS  /  v1.0', bg=NAV, fg='#8da9c9', font=('Segoe UI', 9)).pack(anchor='w', padx=24, pady=(4, 34))
        tk.Label(nav, text='RECENT CHECKS', bg=NAV, fg='#a9bdd5', font=('Segoe UI', 10, 'bold')).pack(anchor='w', padx=24, pady=(0, 12))
        self.history_list = tk.Listbox(nav, bg='#223650', fg='#e2e8f0', selectbackground=BLUE, selectforeground='white', relief='flat', highlightthickness=0, font=('Segoe UI', 10), activestyle='none')
        self.history_list.pack(fill='both', expand=True, padx=18, pady=(0, 10))
        self.history_list.bind('<<ListboxSelect>>', self.select_history)
        ttk.Button(nav, text='Clear local history', command=self.clear_history).pack(fill='x', padx=18, pady=8)
        tk.Label(nav, text='Amir Dewan\nIT troubleshooting portfolio', bg=NAV, fg='#a9bdd5', justify='left', font=('Segoe UI', 10)).pack(anchor='w', padx=24, pady=23)

        main = tk.Frame(self, bg=BG)
        main.pack(side='left', fill='both', expand=True, padx=28, pady=18)
        tk.Label(main, text='Connection diagnostics', bg=BG, fg=INK, font=('Segoe UI', 25, 'bold')).pack(anchor='w')
        tk.Label(main, text='Check DNS, reachability, certificates and HTTP responses from one workspace.', bg=BG, fg=MUTED, font=('Segoe UI', 10)).pack(anchor='w', pady=(3, 18))

        form = tk.Frame(main, bg='white', padx=16, pady=14)
        form.pack(fill='x')
        for column, title in enumerate(('Hostname / IP', 'Port', 'Protocol')):
            tk.Label(form, text=title, bg='white', fg=MUTED, font=('Segoe UI', 10)).grid(row=0, column=column, sticky='w', padx=(0, 8))
        ttk.Entry(form, textvariable=self.host).grid(row=1, column=0, sticky='ew', padx=(0, 10), pady=(5, 0))
        ttk.Entry(form, textvariable=self.port, width=8).grid(row=1, column=1, sticky='ew', padx=(0, 10), pady=(5, 0))
        proto = ttk.Combobox(form, textvariable=self.protocol, values=('https', 'http', 'tcp'), state='readonly', width=9)
        proto.grid(row=1, column=2, sticky='ew', padx=(0, 10), pady=(5, 0))
        proto.bind('<<ComboboxSelected>>', lambda _: self.port.set('443' if self.protocol.get() == 'https' else '80'))
        self.run_button = ttk.Button(form, text='Run checks', style='Primary.TButton', command=self.run)
        self.run_button.grid(row=1, column=3, sticky='ew', pady=(5, 0))
        form.columnconfigure(0, weight=1)
        tk.Label(form, text='Use only systems you own or have permission to diagnose.', bg='white', fg=MUTED, font=('Segoe UI', 9)).grid(row=2, column=0, columnspan=4, sticky='w', pady=(9, 0))

        summary = tk.Frame(main, bg=BG)
        summary.pack(fill='x', pady=14)
        self.metric = {}
        for i, (key, label, color) in enumerate((('PASS', 'Passed', '#087b59'), ('WARN', 'Warnings', '#a66b05'), ('FAIL', 'Failed', '#bf3434'), ('SKIP', 'Skipped', MUTED))):
            card = tk.Frame(summary, bg='white', padx=14, pady=10)
            card.grid(row=0, column=i, sticky='ew', padx=(0, 9 if i < 3 else 0))
            summary.columnconfigure(i, weight=1, uniform='metric')
            tk.Label(card, text=label, bg='white', fg=MUTED, font=('Segoe UI', 10)).pack(anchor='w')
            val = tk.Label(card, text='—', bg='white', fg=color, font=('Segoe UI', 22, 'bold'))
            val.pack(anchor='w')
            self.metric[key] = val

        self.report_label = tk.Label(main, text='Diagnostic results', bg=BG, fg=INK, font=('Segoe UI', 13, 'bold'))
        self.report_label.pack(anchor='w', pady=(0, 7))
        self.table = ttk.Treeview(main, columns=('check', 'status', 'duration', 'detail'), show='headings', height=4)
        for key, label, width in [('check', 'Check', 66), ('status', 'Status', 75), ('duration', 'Time (ms)', 86), ('detail', 'Result', 410)]:
            self.table.heading(key, text=label)
            self.table.column(key, width=width, minwidth=55, stretch=key == 'detail')
        for tag, color in [('PASS', '#087b59'), ('WARN', '#a66b05'), ('FAIL', '#bf3434'), ('SKIP', MUTED)]:
            self.table.tag_configure(tag, foreground=color)
        self.table.pack(fill='both', expand=True)
        self.table.bind('<<TreeviewSelect>>', self.show_detail)
        self.note = tk.Text(main, height=3, wrap='word', bg='white', fg=INK, font=('Segoe UI', 10), relief='flat', padx=12, pady=10)
        self.note.pack(fill='x', pady=(12, 8))
        self.set_note('Run a check or load the demo to see a report and suggested next steps.')
        actions = tk.Frame(main, bg=BG)
        actions.pack(fill='x')
        self.demo_button = ttk.Button(actions, text='Load demo', command=self.load_demo)
        self.demo_button.pack(side='left')
        self.export_button = ttk.Button(actions, text='Export incident report', command=self.export, state='disabled')
        self.export_button.pack(side='right')
        tk.Label(main, textvariable=self.status, bg=BG, fg=MUTED, font=('Segoe UI', 9), anchor='w', wraplength=650, justify='left').pack(fill='x', pady=(8, 0))
        self.bind('<Return>', lambda _: self.run())

    def set_note(self, text):
        self.note.configure(state='normal')
        self.note.delete('1.0', 'end')
        self.note.insert('1.0', text)
        self.note.configure(state='disabled')

    def run(self):
        if self.busy:
            return
        try:
            target = validate_target(self.host.get(), self.port.get(), self.protocol.get())
        except ValueError as exc:
            messagebox.showwarning('Check input', str(exc), parent=self)
            return
        self.busy = True
        self.current = None
        self.run_button.configure(state='disabled')
        self.demo_button.configure(state='disabled')
        self.export_button.configure(state='disabled')
        self.history_list.configure(state='disabled')
        self.table.delete(*self.table.get_children())
        for label in self.metric.values():
            label.configure(text='—')
        self.report_label.configure(text=f'Checking {target.host}:{target.port}…')
        self.set_note('Running diagnostics. Results will appear as checks finish.')
        self.status.set('Working… DNS resolution may take longer than socket timeouts.')
        # The worker never touches Tk widgets; the main thread drains its queue.
        def worker():
            try:
                report = diagnose(target, on_result=lambda c: self.events.put(('check', c)))
                self.events.put(('done', report))
            except Exception as exc:
                self.events.put(('error', str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == 'check':
                    self.add_row(data.name, data.status, data.duration_ms, data.detail)
                elif kind == 'done':
                    self.finish(data)
                else:
                    self.reset_busy()
                    self.status.set(f'Check failed: {data}')
                    self.set_note(data)
        except queue.Empty:
            pass
        self.after(80, self.poll)

    def reset_busy(self):
        self.busy = False
        self.run_button.configure(state='normal')
        self.demo_button.configure(state='normal')
        self.history_list.configure(state='normal')

    def add_row(self, name, status, duration, detail):
        self.table.insert('', 'end', values=(name, status, f'{duration:.1f}', detail), tags=(status,))

    def finish(self, report):
        self.reset_busy()
        self.display(report)
        if not report['demo']:
            self.history.insert(0, report)
            self.history = self.history[:100]
            self.persist()
            self.refresh_history()

    def display(self, report):
        self.current = report
        self.table.delete(*self.table.get_children())
        for c in report['checks']:
            self.add_row(c['name'], c['status'], c['duration_ms'], c['detail'])
        for key, label in self.metric.items():
            label.configure(text=str(sum(c['status'] == key for c in report['checks'])))
        target = report['target']
        self.report_label.configure(text=f"{'Demo • ' if report['demo'] else ''}{target['host']}:{target['port']} | {target['protocol'].upper()}")
        self.set_note('Suggested next step:\n' + advice(report))
        self.export_button.configure(state='normal')
        self.status.set('Simulated results — no network requests made.' if report['demo'] else f"Completed at {report['timestamp'][:19].replace('T', ' ')} UTC.")

    def show_detail(self, _):
        selected = self.table.selection()
        if selected and self.current:
            values = self.table.item(selected[0], 'values')
            self.set_note(f'{values[0]}: {values[1]}\n{values[3]}\nNext step: {advice(self.current)}')

    def load_demo(self):
        if not self.busy:
            self.display(demo_report())

    def refresh_history(self):
        self.history_list.delete(0, 'end')
        for report in self.history:
            t = report['target']
            self.history_list.insert('end', f"{t['host']}:{t['port']}  ·  {report['timestamp'][5:16].replace('T', ' ')}")

    def select_history(self, _):
        selected = self.history_list.curselection()
        if not self.busy and selected:
            self.display(self.history[selected[0]])

    def persist(self):
        try:
            save_history(self.history)
        except OSError as exc:
            self.status.set(f'History not saved: {exc}')

    def clear_history(self):
        if not self.busy and messagebox.askyesno('Clear history', 'Delete all locally saved reports?', parent=self):
            self.history = []
            self.persist()
            self.refresh_history()

    def export(self):
        if not self.current:
            return
        destination = filedialog.asksaveasfilename(parent=self, defaultextension='.txt', initialfile='netcheck-report.txt', filetypes=[('Text report', '*.txt'), ('JSON', '*.json')])
        if destination:
            try:
                path = Path(destination)
                if path.suffix.lower() == '.json':
                    import json
                    content = json.dumps(self.current, indent=2)
                else:
                    content = format_report(self.current)
                path.write_text(content, encoding='utf-8')
                self.status.set(f'Exported {path.name}')
            except OSError as exc:
                messagebox.showerror('Export failed', str(exc), parent=self)


def launch():
    NetCheck().mainloop()
