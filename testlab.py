# Copyright (C) 2026 DKSuspect. GNU GPL v3. See LICENSE.
"""Windows desktop client for GTA VI story-mode save testing."""

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

import lab
import downloadlab
import garageui
import theme


TITLE = 'GTA VI Test Lab'
VERSION = '1.2.1'
AUTHOR = 'DKSuspect'
GITHUB = 'https://github.com/DKSus17'
UPSTREAM_URL = 'https://github.com/NotHGM/save-garage'
ATTRIBUTION = f'Based on Save Garage by NotHGM ({UPSTREAM_URL})'
PREFERENCES = lab.DATA / 'save-folder.txt'
WORKERS = {'poc.dt_discovery', 'poc.dt_local_saves', 'poc.dt_metadata', 'poc.dt_source', 'poc.dt_pair', 'dl_worker'}
BG, SURFACE, FG, MUTED, ACCENT = theme.BG, theme.SURFACE, theme.FG, theme.MUTED, theme.ACCENT
STAGES = {
    'starting': 'Starting', 'discovering': 'Looking for the PS5 associated with the backup',
    'recover_check': 'Validating the save and slot',
    'ready_to_upload': 'Slot prepared', 'encrypting': 'Encrypting the slot with GarlicSaves',
    'importing': 'Importing the slot into the working backup', 'verifying': 'Verifying the encrypted image',
    'preparing': 'Preparing the GTA VI restoration',
    'waiting_console': 'On your PS5, open Data Transfer and select Save Garage',
    'console_connected': 'PS5 connected', 'transferring': 'Transferring',
    'waiting_receipts': 'Waiting for PS5 file confirmations', 'uploaded': 'Transfer completed',
    'download_discovery': 'Looking for your PS5',
    'pair_waiting_console': 'Open Data Transfer on your PS5 and select Save Garage Pairing',
    'pair_reading': 'Reading the PS5 pairing', 'paired': 'PS5 paired',
    'connecting': 'Connecting to the PS5', 'need_power': 'Briefly press the PS5 power button, then release when it beeps',
    'reading_list': 'Reading saved data from the PS5', 'choose_account': 'Choose a PS5 account',
    'downloading': 'Downloading from the PS5', 'decrypting': 'Decrypting story slots with GarlicSaves',
    'key_retry': 'Waiting to retry the transfer key request', 'key_rate_wait': 'Waiting for the GarlicSaves rate limit',
    'download_verifying': 'Verifying the original PS5 files', 'download_ready': 'PS5 download ready',
}
ERRORS = {
    'not_signed_in': 'Sign in to GarlicSaves in Save Garage and try again.',
    'garlic_key_disabled': 'Renew your GarlicSaves sign-in in Save Garage and try again.',
    'key_disabled': 'Renew your GarlicSaves sign-in in Save Garage and try again.',
    'garlic_unavailable': 'GarlicSaves is temporarily unavailable.',
    'garlic_unreachable': 'Could not connect to GarlicSaves.',
    'garlic_rate_limited': 'GarlicSaves is rate limiting requests. Wait before trying again.',
    'file_access': 'A required local file could not be read or written. Check the log.',
    'port_in_use': 'Close any active Save Garage or GarlicTransfer transfer and try again.',
    'not_paired': 'Pair this PS5 for its current firmware and try again.',
    'pair_failed': 'Pairing failed or timed out. Check PS5 Data Transfer and try again.',
    'console_timeout': 'The PS5 stopped responding. Check the console and local network, then retry.',
    'power_timeout': 'The PS5 power confirmation timed out. Start the download again.',
    'key_timeout': 'GarlicSaves timed out while providing the transfer keys. Try again.',
    'key_rate_limited': 'GarlicSaves is rate limiting key requests. Wait before trying again.',
    'no_gta_save': 'The PS5 returned no GTA VI save for that account.',
    'no_story_slot': 'The download contains no GTA VI story slot.',
    'console_rejected': 'The PS5 rejected Data Transfer. Check the pairing and the transfer log.',
    'decrypt_bad': 'The original PS5 files were kept, but the decrypted slots could not be read.',
    'save_layout_changed': 'The original PS5 files were kept. Their story slot layout is unsupported.',
}
UPLOAD_HINTS = {
    'upload_no_files_yet': 'The PS5 disconnected before accepting any files. Check its GTA VI saves and select Save Garage again.',
    'upload_no_files_unsupported': 'The PS5 disconnected before accepting any files. Check the transfer log.',
}


def managed_prepare(source, target, template, expected, output):
    result = lab.prepare(source, target, template, output, expected)
    report = {**result, 'path': result['path'].relative_to(output).as_posix(), 'state': 'offline_prepared'}
    report_path = output / 'validation.json'
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return result


def job_log(kind, status, stage, lines):
    directory = lab.DATA / 'logs'
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f'{time.strftime("%Y%m%d-%H%M%S")}-{time.time_ns()}.json'
    entry = {'job': kind, 'status': status, 'stage': stage, 'messages': lines}
    lab.sg.write_private(path, json.dumps(entry, ensure_ascii=False, indent=2) + '\n')
    return path


class Window:
    def __init__(self, root):
        self.root = root
        self.source = self.digest = None
        self.folder = None
        try:
            saved_folder = PREFERENCES.read_text(encoding='utf-8').strip()
            if saved_folder:
                self.folder = Path(saved_folder)
        except (OSError, UnicodeError):
            pass
        self.job = None
        self.account_picker = None
        self.download_result = None
        self.log_rows = []
        root.title(TITLE)
        root.configure(background=BG)
        root.geometry('1000x720')
        root.minsize(790, 650)
        root.protocol('WM_DELETE_WINDOW', self.close)
        theme.apply(root)

        page = ttk.Frame(root, padding=24)
        page.pack(fill='both', expand=True)
        page.columnconfigure(0, weight=1)
        page.rowconfigure(4, weight=1)
        header = ttk.Frame(page)
        header.grid(row=0, column=0, sticky='ew')
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text=TITLE, font=('Segoe UI Semibold', 25)).grid(row=0, column=0, sticky='w')
        ttk.Button(header, text='Garage Studio', command=self.garage_studio).grid(row=0, column=1, sticky='e')
        ttk.Button(header, text='About', command=self.about).grid(row=0, column=2, sticky='e', padx=(8, 0))
        self.download_button = ttk.Button(header, text='Download from PS5', command=self.download)
        self.download_button.grid(row=0, column=3, padx=(8, 0))
        self.send_button = ttk.Button(header, text='Send to PS5', command=self.send, style='Primary.TButton')
        self.send_button.grid(row=0, column=4, padx=(8, 0))

        files = ttk.Frame(page)
        files.grid(row=1, column=0, sticky='ew', pady=(18, 8))
        files.columnconfigure(0, weight=1)
        self.files = ttk.Combobox(files, state='readonly')
        self.files.grid(row=0, column=0, sticky='ew')
        self.files.bind('<<ComboboxSelected>>', self.select_recent)
        self.folder_button = ttk.Button(files, text='Choose Folder…', command=self.choose_folder)
        self.folder_button.grid(row=0, column=1, padx=(8, 0))
        self.browse_button = ttk.Button(files, text='Open Save…', command=self.browse)
        self.browse_button.grid(row=0, column=2, padx=(8, 0))
        self.refresh_button = ttk.Button(files, text='Refresh', command=self.refresh)
        self.refresh_button.grid(row=0, column=3, padx=(8, 0))

        self.info = ttk.Label(page, text='Open a decrypted GTA VI story save.', foreground=MUTED)
        self.info.grid(row=2, column=0, sticky='w')
        ttk.Label(page, text='Owned Vehicles', font=('Segoe UI Semibold', 12)).grid(
            row=3, column=0, sticky='w', pady=(14, 4))

        grid = ttk.Frame(page)
        grid.grid(row=4, column=0, sticky='nsew')
        grid.columnconfigure(0, weight=1)
        grid.rowconfigure(0, weight=1)
        self.table = ttk.Treeview(grid, show='headings', columns=('model', 'plate', 'preset', 'spot'), height=7)
        for key, label, width in [('model', 'Model', 250), ('plate', 'Plate', 120),
                                  ('preset', 'Preset', 120), ('spot', 'Location or status', 180)]:
            self.table.heading(key, text=label, anchor='w')
            self.table.column(key, width=width, minwidth=75)
        scrollbar = ttk.Scrollbar(grid, command=self.table.yview)
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.grid(row=0, column=0, sticky='nsew')
        scrollbar.grid(row=0, column=1, sticky='ns')

        controls = ttk.Frame(page)
        controls.grid(row=5, column=0, sticky='ew', pady=14)
        controls.columnconfigure(0, weight=1)
        self.prepare_button = ttk.Button(controls, text='Prepare Copy', command=self.prepare)
        self.prepare_button.grid(row=0, column=1, padx=(8, 0))
        self.cancel_button = ttk.Button(controls, text='Cancel', command=self.cancel)
        self.cancel_button.grid(row=0, column=2, padx=(8, 0))

        self.status = ttk.Label(page, text='Ready')
        self.status.grid(row=6, column=0, sticky='w')
        self.progress = ttk.Progressbar(page)
        self.progress.grid(row=7, column=0, sticky='ew', pady=(5, 10))
        self.log = tk.Text(page, height=5, bg=SURFACE, fg=FG, relief='flat', padx=9, pady=6,
                           wrap='word', font=('Consolas', 9), state='disabled')
        self.log.grid(row=8, column=0, sticky='ew')
        footer = ttk.Frame(page)
        footer.grid(row=9, column=0, sticky='ew', pady=(11, 0))
        footer.columnconfigure(0, weight=1)
        ttk.Label(footer, text='Independent, modified version of Save Garage.', foreground=MUTED).grid(row=0, column=0, sticky='w')
        ttk.Button(footer, text=ATTRIBUTION, command=lambda: webbrowser.open(UPSTREAM_URL)).grid(row=1, column=0, sticky='w')
        ttk.Label(footer, text=f'Made by: {AUTHOR}', foreground=MUTED).grid(row=1, column=1, sticky='se', padx=(12, 0))
        self.refresh()
        self.buttons()
        root.after(200, self.poll)

    def refresh(self):
        self.recent = {}
        if self.folder:
            try:
                self.recent = {str(path.relative_to(self.folder)): path for path in lab.listed_files(self.folder)}
                if not self.recent and not self.source:
                    self.info.configure(text='No supported save files were found in this folder.')
            except OSError:
                self.info.configure(text='Could not read the selected folder.')
        self.files.configure(values=list(self.recent))
        self.files.set(next((name for name, path in self.recent.items() if path == self.source),
                            self.source.name if self.source else ''))

    def choose_folder(self):
        selected = filedialog.askdirectory(parent=self.root, initialdir=self.folder or Path.home(),
                                           title='Choose a save folder', mustexist=True)
        if selected:
            self.folder = Path(selected)
            self.refresh()
            try:
                PREFERENCES.parent.mkdir(parents=True, exist_ok=True)
                lab.sg.write_private(PREFERENCES, selected + '\n')
            except OSError:
                self.status.configure(text='The save folder could not be remembered for next time.')

    def garage_studio(self, path=None):
        garageui.GarageWindow(self.root, on_send=self.send_exported, initial=path or self.source)

    def send_exported(self, path):
        self.select(path)
        if self.source:
            self.send()

    def about(self):
        dialog = tk.Toplevel(self.root, background=BG)
        dialog.title(f'About {TITLE}')
        dialog.transient(self.root)
        dialog.resizable(False, False)
        content = ttk.Frame(dialog, padding=24)
        content.pack(fill='both', expand=True)
        ttk.Label(content, text=TITLE, font=('Segoe UI Semibold', 22)).pack(anchor='w')
        ttk.Label(content, text=f'Version {VERSION}  ·  Created and maintained by {AUTHOR}',
                  foreground=MUTED).pack(anchor='w', pady=(4, 10))
        ttk.Button(content, text=f'GitHub · {AUTHOR}', command=lambda: webbrowser.open(GITHUB)).pack(anchor='w')
        ttk.Label(content, text='Independent, modified version of Save Garage. Story mode only.',
                  foreground=MUTED).pack(anchor='w', pady=(16, 5))
        ttk.Button(content, text=ATTRIBUTION, command=lambda: webbrowser.open(UPSTREAM_URL)).pack(anchor='w')
        ttk.Label(content, text=f'Save Garage 1.48.0 Garage engine · GarlicTransfer by earthonion\n'
                  'PS5 download from Save Garage 1.48.0 · Send-back from 1.44.1.\n'
                  'GarlicSaves provides encryption, verification and transfer keys.\n'
                  'Licensed under GPL v3 with the additional terms in NOTICE.\n'
                  'Unaffiliated with Rockstar Games and Sony.', justify='left').pack(anchor='w', pady=(12, 16))
        ttk.Button(content, text='Close', command=dialog.destroy).pack(anchor='e')
        dialog.bind('<Escape>', lambda _event: dialog.destroy())
        dialog.wait_visibility()
        dialog.grab_set()

    def select_recent(self, _event):
        self.select(self.recent[self.files.get()])

    def browse(self):
        selected = filedialog.askopenfilename(parent=self.root, initialdir=self.folder or Path.home(),
                                              title='Open a decrypted GTA VI save',
                                              filetypes=[('GTA VI saves', 'memory.dat SARC????'), ('All files', '*')])
        if selected:
            self.select(Path(selected))

    def select(self, path):
        self.source = self.digest = None
        self.table.delete(*self.table.get_children())
        self.files.set(next((name for name, p in self.recent.items() if p == path), path.name))
        try:
            data = lab.read_payload(path)
            entries = lab.vehicles(data)
            for car in entries:
                self.table.insert('', 'end', values=(car['model'], car['plate'] or '—',
                                                     f'{car["preset"]:08x}' if car['preset'] else '—', car['spot']))
            self.source, self.digest = path, hashlib.sha256(data).hexdigest()
            self.info.configure(text=f'{path.name} · {len(entries)} vehicles · {len(data):,} bytes')
        except OSError:
            self.info.configure(text='Could not read the selected save file.')
        except (lab.LabError, lab.sg.Fail, ValueError, KeyError, TypeError) as exc:
            self.info.configure(text=f'Could not open this save. {lab.sg.scrub(exc)}')
        self.buttons()

    def buttons(self):
        ready = bool(self.source and not self.job)
        for button in (self.prepare_button, self.send_button):
            button.configure(state='normal' if ready else 'disabled')
        self.files.configure(state='readonly' if not self.job else 'disabled')
        for button in (self.browse_button, self.folder_button, self.refresh_button):
            button.configure(state='normal' if not self.job else 'disabled')
        self.download_button.configure(state='disabled' if self.job else 'normal')
        self.cancel_button.configure(state='normal' if self.job in ('upload', 'download') else 'disabled')

    def start(self, kind, work):
        def guarded():
            try:
                work()
            except lab.LabError as exc:
                raise lab.sg.Fail('test_lab', str(exc)) from exc
            except OSError as exc:
                raise lab.sg.Fail('file_access', type(exc).__name__) from exc

        self.job = kind
        self.log_rows = []
        self.progress.configure(value=0)
        lab.sg.start_job(kind, guarded)
        self.buttons()

    def prepare(self):
        path, digest = self.source, self.digest
        output = lab.DATA / 'prepared' / f'{time.strftime("%Y%m%d-%H%M%S")}-{time.time_ns()}'

        def work():
            lab.sg.stage('recover_check')
            template, target = lab.find_template(path)
            result = managed_prepare(path, target, template, digest, output)
            lab.sg.log(f'{result["target"]}: {len(result["vehicles"])} vehicles and {result["bytes"]:,} bytes verified.')
            lab.sg.log(f'Decrypted copy: %LOCALAPPDATA%\\SaveGarageTestLab\\prepared\\{output.name}')
            lab.sg.stage('ready_to_upload')

        self.start('prepare', work)

    def send(self):
        path, digest = self.source, self.digest

        def work():
            lab.sg.stage('recover_check')
            template, target = lab.find_template(path, restoration=True)
            lab.sg.log(f'Selected backup {template.directory.name} for {lab.sg.inner_name(target)}.')
            lab.send(path, target, template, digest)

        self.start('upload', work)

    def download(self):
        self.download_result = None

        def work():
            self.download_result = downloadlab.download()

        self.start('download', work)
        self.progress.configure(mode='indeterminate')
        self.progress.start(30)

    def choose_download_account(self, accounts):
        dialog = self.account_picker = tk.Toplevel(self.root, background=BG)
        dialog.title('Choose a PS5 account')
        dialog.transient(self.root)
        dialog.protocol('WM_DELETE_WINDOW', self.cancel)
        content = ttk.Frame(dialog, padding=18)
        content.pack(fill='both', expand=True)
        picker = ttk.Combobox(content, state='readonly', width=40,
                              values=[f'{i}. {account["name"]}' for i, account in enumerate(accounts, 1)])
        picker.pack(fill='x')
        picker.current(0)

        def select():
            try:
                lab.sg.choose_account(accounts[picker.current()]['id'])
            except lab.sg.Fail:
                return
            button.configure(state='disabled')

        button = ttk.Button(content, text='Download saves', command=select, style='Primary.TButton')
        button.pack(side='right', pady=(10, 0))
        ttk.Button(content, text='Cancel', command=self.cancel).pack(side='left', pady=(10, 0))

    def show_download(self, session, report):
        dialog = tk.Toplevel(self.root, background=BG)
        dialog.title('Downloaded from PS5')
        dialog.transient(self.root)
        content = ttk.Frame(dialog, padding=18)
        content.pack(fill='both', expand=True)
        content.columnconfigure(1, weight=1)
        slots = report['slots']
        latest = slots[0]['savedAt']
        unique_latest = latest and (len(slots) == 1 or slots[1]['savedAt'] != latest)
        labels = [f'{slot["file"]}  ·  {format_save_time(slot)}' for slot in slots]
        if unique_latest:
            complete = slots[-1]['savedAt'] and not report['skipped']
            labels[0] += '  ·  Latest' if complete else '  ·  Latest known time'

        ttk.Label(content, text='Slot').grid(row=0, column=0, sticky='w')
        picker = ttk.Combobox(content, state='readonly', width=68, values=labels)
        picker.grid(row=0, column=1, sticky='ew', padx=(12, 0))
        picker.current(0)
        details = []
        for row, name in enumerate(('Local save time', 'Size', 'SHA-256', 'Local path'), 1):
            ttk.Label(content, text=name).grid(row=row, column=0, sticky='w', pady=(6, 0))
            value = tk.StringVar(dialog)
            details.append(value)
            ttk.Entry(content, textvariable=value, state='readonly').grid(
                row=row, column=1, sticky='ew', padx=(12, 0), pady=(6, 0))

        def selected():
            return slots[picker.current()]

        def update(_event=None):
            slot = selected()
            values = (format_save_time(slot), f'{slot["bytes"]:,} bytes', slot['sha256'], str(session / slot['path']))
            for variable, value in zip(details, values):
                variable.set(value)

        def open_folder():
            try:
                os.startfile((session / selected()['path']).parent)
            except OSError:
                messagebox.showerror('Could not open the folder', 'Check that the downloaded folder still exists.', parent=dialog)

        def open_studio():
            self.garage_studio(session / selected()['path'])
            dialog.destroy()

        picker.bind('<<ComboboxSelected>>', update)
        update()
        skipped = report['skipped']
        if skipped:
            ttk.Label(content, text=f'Originals kept for unreadable slots: {", ".join(skipped)}',
                      foreground=MUTED, wraplength=565).grid(row=5, columnspan=2, sticky='w', pady=(10, 0))
        actions = ttk.Frame(content)
        actions.grid(row=6, columnspan=2, sticky='e', pady=(12, 0))
        ttk.Button(actions, text='Open Save Folder', command=open_folder).pack(side='left')
        ttk.Button(actions, text='Open in Garage Studio', command=open_studio,
                   style='Primary.TButton').pack(side='left', padx=(8, 0))

    def cancel(self):
        lab.sg.CANCEL.set()
        lab.sg.kill_proc()
        self.status.configure(text='Cancellation requested')

    def close(self):
        if self.job:
            self.status.configure(text='Wait for the current job to finish before closing.')
        else:
            self.root.destroy()

    def show_log(self, lines):
        if lines != self.log_rows:
            self.log_rows = lines
            self.log.configure(state='normal')
            self.log.delete('1.0', 'end')
            self.log.insert('end', '\n'.join(lines))
            self.log.see('end')
            self.log.configure(state='disabled')

    def finish_log(self, kind, status, stage, lines):
        try:
            path = job_log(kind, status, stage, lines)
            self.show_log([*lines, f'Log saved: %LOCALAPPDATA%\\SaveGarageTestLab\\logs\\{path.name}'])
        except OSError:
            self.show_log([*lines, 'The log remains available in this window.'])

    def poll(self):
        if self.job:
            with lab.sg.LOCK:
                job = dict(lab.sg.JOB, log=list(lab.sg.JOB['log']))
            phase = STAGES.get(job['stage'], job['stage'] or '')
            progress = job.get('progress') or {}
            files, total = progress.get('files', 0), progress.get('total', 0)
            if self.job != 'download':
                self.progress.configure(value=100 * files / total if total else 0)
            downloading = self.job == 'download' and job['status'] == 'running'
            choose_account = downloading and job['stage'] == 'choose_account' and job['accounts']
            if choose_account and self.account_picker is None and not lab.sg.CANCEL.is_set():
                self.choose_download_account(job['accounts'])
            elif not choose_account and self.account_picker is not None:
                self.account_picker.destroy()
                self.account_picker = None
            self.show_log([entry['m'] for entry in job['log']])
            if job['status'] == 'error':
                error = job['error']
                phase = ('Cancelled' if lab.sg.CANCEL.is_set() else ERRORS.get(error['code'], error['detail'] or error['code']))
            elif isinstance(job['hint'], str):
                phase = UPLOAD_HINTS.get(job['hint'], phase)
            if total:
                phase = f'{phase} · {files}/{total} files'
            elif self.job == 'download' and files:
                phase = f'{phase} · {files} files received'
            self.status.configure(text=phase)
            if job['status'] != 'running':
                if self.job == 'download':
                    self.progress.stop()
                    self.progress.configure(mode='determinate', value=0)
                self.finish_log(self.job, job['status'], job['stage'], self.log_rows)
                self.job = None
                self.buttons()
                if job['status'] == 'done' and self.download_result:
                    self.progress.configure(value=100)
                    self.show_download(*self.download_result)
                    self.download_result = None
        self.root.after(200, self.poll)


def format_save_time(slot):
    saved_at = slot['savedAt']
    if not saved_at:
        return 'Unknown save time'
    return datetime.fromisoformat(saved_at.replace('Z', '+00:00')).astimezone().strftime('%Y-%m-%d %H:%M:%S %z')


def main(argv):
    if argv:
        for name in ('stdout', 'stderr'):
            if getattr(sys, name) is None:
                fd = 1 if name == 'stdout' else 2
                try:
                    stream = os.fdopen(fd, 'w', encoding='utf-8', buffering=1, closefd=False)
                except OSError:
                    stream = open(os.devnull, 'w', encoding='utf-8')
                setattr(sys, name, stream)
                setattr(sys, f'__{name}__', stream)
    if argv[:1] == ['--mod']:
        if len(argv) < 2 or argv[1] not in WORKERS:
            raise SystemExit('Unknown Test Lab worker module.')
        sys.argv = argv[1:]
        runpy.run_module(sys.argv[0], run_name='__main__', alter_sys=True)
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare', type=Path, help='validate and prepare a decrypted slot offline')
    parser.add_argument('--target', help='target slot, e.g. SARC0002 or memory.dat')
    parser.add_argument('--output', type=Path, help='new output directory for --prepare')
    parser.add_argument('--garage', type=Path, help='open Garage Studio with this decrypted save')
    args = parser.parse_args(argv)
    if args.prepare:
        if not args.output or args.output.exists():
            parser.error('--prepare needs a new --output directory')
        target = lab.transfer_id(args.target) if args.target else None
        if args.target and target is None:
            parser.error('unknown target slot')
        try:
            template, target = lab.find_template(args.prepare, target)
            managed_prepare(args.prepare, target, template, None, args.output)
        except (lab.LabError, lab.sg.Fail, ValueError) as exc:
            parser.error(lab.sg.scrub(exc))
        except OSError:
            parser.error('could not read or write a required local file')
        return
    root = tk.Tk()
    window = Window(root)
    if args.garage:
        window.garage_studio(args.garage)
    root.mainloop()


if __name__ == '__main__':
    main(sys.argv[1:])
