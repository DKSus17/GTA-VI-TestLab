# Copyright (C) 2026 DKSuspect. GNU GPL v3. See LICENSE.
"""Garage Studio: vehicle management and pending changes for GTA VI Test Lab."""

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import lab
import garagecore as gc
import theme


BG, SURFACE, CARD, FG, MUTED, ACCENT = theme.BG, theme.SURFACE, theme.CARD, theme.FG, theme.MUTED, theme.ACCENT
BORDER, SELECTED = theme.BORDER, theme.SELECTED


class Scroll:
    """A vertical scrolling frame."""

    def __init__(self, parent):
        self.canvas = tk.Canvas(parent, bg=BG, highlightthickness=0)
        self.frame = tk.Frame(self.canvas, bg=BG)
        self.window = self.canvas.create_window((0, 0), window=self.frame, anchor='nw')
        bar = ttk.Scrollbar(parent, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        self.canvas.grid(row=0, column=0, sticky='nsew')
        bar.grid(row=0, column=1, sticky='ns')
        self.frame.bind('<Configure>', lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>', lambda e: self.canvas.itemconfigure(self.window, width=e.width))
        self.canvas.bind('<Enter>', lambda _e: self.canvas.bind_all('<MouseWheel>', self._wheel))
        self.canvas.bind('<Leave>', lambda _e: self.canvas.unbind_all('<MouseWheel>'))

    def _wheel(self, event):
        self.canvas.yview_scroll(-1 if event.delta > 0 else 1, 'units')

    def clear(self):
        for child in self.frame.winfo_children():
            child.destroy()
        self.canvas.yview_moveto(0)


class GarageWindow:
    def __init__(self, parent, on_send=None, initial=None):
        self.top = tk.Toplevel(parent, background=BG)
        self.top.title('GTA VI Test Lab · Garage Studio')
        self.top.geometry('1320x880')
        self.top.minsize(1120, 720)
        self.top.configure(background=BG)
        self.on_send = on_send
        self.session = self.plan = None
        self.selected_vehicles, self.selected_variants = set(), set()
        self.focus_variant = self.focus_spot = None
        self.exported = None
        theme.apply(self.top)
        self._build()
        if initial:
            self.open(initial)

    # ------------------------------------------------------------------ layout
    def _build(self):
        page = ttk.Frame(self.top, padding=18)
        page.pack(fill='both', expand=True)
        page.columnconfigure(0, weight=1)
        page.rowconfigure(2, weight=1)

        head = ttk.Frame(page)
        head.grid(row=0, column=0, sticky='ew')
        head.columnconfigure(1, weight=1)
        ttk.Label(head, text='Garage Studio', font=('Segoe UI Semibold', 22)).grid(row=0, column=0, sticky='w')
        self.file_label = ttk.Label(head, text='Open a decrypted save to begin.', foreground=MUTED)
        self.file_label.grid(row=1, column=0, columnspan=2, sticky='w', pady=(2, 0))
        ttk.Button(head, text='Open Save…', command=self.browse).grid(row=0, column=2, padx=(8, 0))
        ttk.Button(head, text='Refresh', command=self.reload).grid(row=0, column=3, padx=(8, 0))
        ttk.Button(head, text='Close', command=self.top.destroy).grid(row=0, column=4, padx=(8, 0))

        self.tabs = ttk.Notebook(page)
        self.tabs.grid(row=2, column=0, sticky='nsew', pady=(14, 8))
        self.my_tab = ttk.Frame(self.tabs, padding=10)
        self.stand_tab = ttk.Frame(self.tabs, padding=10)
        self.pending_tab = ttk.Frame(self.tabs, padding=10)
        self.tabs.add(self.my_tab, text='My Garage')
        self.tabs.add(self.stand_tab, text='Vehicle Catalog')
        standouts = ttk.Frame(self.tabs, padding=18)
        self.tabs.add(standouts, text='Standout Collection')
        ttk.Label(standouts, text='This build includes no Standout presets.').pack(anchor='w')
        self.tabs.add(self.pending_tab, text='Pending Changes')
        self.tabs.bind('<<NotebookTabChanged>>', lambda _e: self.refresh())
        self._build_my()
        self._build_stand()
        self._build_pending()

        self.status = ttk.Label(page, text='Ready', foreground=MUTED)
        self.status.grid(row=3, column=0, sticky='w')

    def _build_my(self):
        bar = ttk.Frame(self.my_tab)
        bar.pack(fill='x')
        bar.columnconfigure(0, weight=1)
        self.my_summary = ttk.Label(bar, text='No save open.', foreground=MUTED)
        self.my_summary.grid(row=0, column=0, sticky='w')
        ttk.Button(bar, text='Select all', command=self.select_all_vehicles, style='Small.TButton').grid(row=0, column=1, padx=4)
        ttk.Button(bar, text='Clear selection', command=self.clear_vehicle_selection, style='Small.TButton').grid(row=0, column=2, padx=4)
        ttk.Button(bar, text='Remove selected', command=self.remove_selected, style='Small.TButton').grid(row=0, column=3, padx=4)
        ttk.Button(bar, text='Empty garages…', command=self.empty_garages, style='Small.TButton').grid(row=0, column=4, padx=4)
        self.my_select_label = ttk.Label(self.my_tab, text='', foreground=ACCENT)
        self.my_select_label.pack(anchor='w', pady=(4, 6))
        body = ttk.Frame(self.my_tab)
        body.pack(fill='both', expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        self.my_scroll = Scroll(body)

    def _build_stand(self):
        top = ttk.Frame(self.stand_tab)
        top.pack(fill='x')
        top.columnconfigure(1, weight=1)
        self.search = tk.StringVar()
        self.search.trace_add('write', lambda *_: self.fill_stand())
        entry = ttk.Entry(top, textvariable=self.search)
        entry.grid(row=0, column=0, columnspan=2, sticky='ew', padx=(0, 10))
        self.stand_count = ttk.Label(top, text='', foreground=MUTED)
        self.stand_count.grid(row=0, column=2, sticky='e')
        ttk.Label(self.stand_tab, text='Search by vehicle name. Select cards to add several at once.',
                  foreground=MUTED).pack(anchor='w', pady=(4, 6))
        body = ttk.Frame(self.stand_tab)
        body.pack(fill='both', expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        self.stand_scroll = Scroll(body)
        side = tk.Frame(body, bg=BG, width=600)
        side.grid(row=0, column=1, sticky='ns', padx=(12, 0))
        side.grid_propagate(False)
        self.detail_name = ttk.Label(side, text='Select a vehicle', font=('Segoe UI Semibold', 17), wraplength=560)
        self.detail_name.pack(anchor='w')
        self.detail_sub = ttk.Label(side, text='', foreground=MUTED, wraplength=560)
        self.detail_sub.pack(anchor='w', pady=(2, 8))
        picker = ttk.Frame(side)
        picker.pack(fill='x')
        ttk.Label(picker, text='Garage').grid(row=0, column=0, sticky='w')
        self.garage_box = ttk.Combobox(picker, state='readonly', width=34)
        self.garage_box.grid(row=0, column=1, sticky='ew', padx=(8, 0))
        self.garage_box.bind('<<ComboboxSelected>>', lambda _e: self.fill_spots())
        ttk.Label(picker, text='Spot').grid(row=1, column=0, sticky='w', pady=(6, 0))
        self.spot_box = ttk.Combobox(picker, state='readonly', width=34)
        self.spot_box.grid(row=1, column=1, sticky='ew', padx=(8, 0), pady=(6, 0))
        picker.columnconfigure(1, weight=1)
        self.add_button = ttk.Button(side, text='Add to the chosen spot', command=self.add_focused,
                                     style='Primary.TButton')
        self.add_button.pack(fill='x', pady=(12, 4))
        self.add_many_button = ttk.Button(side, text='Add selected to free spots', command=self.add_selected)
        self.add_many_button.pack(fill='x', pady=4)
        self.replace_button = ttk.Button(side, text='Replace selected car', command=self.replace_selected)
        self.replace_button.pack(fill='x', pady=4)
        self.stand_hint = ttk.Label(side, text='', foreground=MUTED, wraplength=620)
        self.stand_hint.pack(anchor='w', pady=(8, 0))

    def _build_pending(self):
        top = ttk.Frame(self.pending_tab)
        top.pack(fill='x')
        top.columnconfigure(0, weight=1)
        self.pending_summary = ttk.Label(top, text='No pending changes.', foreground=MUTED)
        self.pending_summary.grid(row=0, column=0, sticky='w')
        ttk.Button(top, text='Undo last', command=self.undo, style='Small.TButton').grid(row=0, column=1, padx=4)
        ttk.Button(top, text='Clear all', command=self.clear_pending, style='Small.TButton').grid(row=0, column=2, padx=4)
        tree_frame = ttk.Frame(self.pending_tab)
        tree_frame.pack(fill='both', expand=True, pady=(8, 8))
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)
        self.pending_tree = ttk.Treeview(tree_frame, show='headings', columns=('n', 'change', 'detail'), height=6)
        for key, text, width in [('n', '#', 40), ('change', 'Change', 110), ('detail', 'Detail', 700)]:
            self.pending_tree.heading(key, text=text, anchor='w')
            self.pending_tree.column(key, width=width, anchor='w')
        self.pending_tree.grid(row=0, column=0, sticky='nsew')
        bar = ttk.Scrollbar(tree_frame, orient='vertical', command=self.pending_tree.yview)
        self.pending_tree.configure(yscrollcommand=bar.set)
        bar.grid(row=0, column=1, sticky='ns')
        actions = ttk.Frame(self.pending_tab)
        actions.pack(fill='x')
        ttk.Button(actions, text='Preview changes', command=self.preview).grid(row=0, column=0)
        ttk.Button(actions, text='Apply && Export', command=self.apply_export).grid(row=0, column=1, padx=8)
        self.send_button = ttk.Button(actions, text='Send to PS5…', command=self.send, style='Primary.TButton')
        self.send_button.grid(row=0, column=2)
        self.export_label = ttk.Label(self.pending_tab, text='', foreground=ACCENT)
        self.export_label.pack(anchor='w', pady=(6, 0))
        self.log = tk.Text(self.pending_tab, height=9, bg=SURFACE, fg=FG, relief='flat', padx=9, pady=6,
                           wrap='word', font=('Consolas', 9), state='disabled')
        self.log.pack(fill='both', expand=True, pady=(6, 0))

    # ------------------------------------------------------------------ data
    def browse(self):
        selected = filedialog.askopenfilename(parent=self.top, initialdir=Path.home(),
                                               title='Open a decrypted GTA VI save',
                                               filetypes=[('GTA VI saves', 'memory.dat SARC????'), ('All files', '*')])
        if selected:
            self.open(Path(selected))

    def open(self, path):
        if self.plan and self.plan.ops and not messagebox.askyesno(
                'Discard pending changes?', 'Opening another save discards the pending changes.', parent=self.top):
            return
        self.top.configure(cursor='watch')
        self.top.update_idletasks()
        try:
            self.session = gc.load(Path(path))
        except (OSError, ValueError, lab.sg.Fail, lab.LabError, gc.GarageError) as exc:
            self.top.configure(cursor='')
            messagebox.showerror('Could not open the save', lab.sg.scrub(exc), parent=self.top)
            return
        self.plan = gc.Plan(self.session)
        self.selected_vehicles.clear()
        self.selected_variants.clear()
        self.focus_variant = self.focus_spot = None
        self.exported = None
        self.top.configure(cursor='')
        self.file_label.configure(text='%s · %d vehicles · %d free standard spots · %s' % (
            self.session.path.name, len(self.session.vehicles), len(gc.free_spots(self.session)),
            self.session.digest[:12]))
        self.render_my()
        self.render_stand()
        self.refresh()

    def reload(self):
        if self.session:
            if self.plan and self.plan.ops and not messagebox.askyesno(
                    'Reload the save?', 'Reloading discards the pending changes.', parent=self.top):
                return
            self.open(self.session.path)

    def refresh(self):
        if not self.session:
            return
        self.my_summary.configure(text='%d vehicles in the save · %d free standard garage spots' % (
            len(self.session.vehicles), len(gc.free_spots(self.session))))
        self.my_select_label.configure(text='%d selected' % len(self.selected_vehicles) if self.selected_vehicles else '')
        if self.tabs.index('current') == 1:
            self.refresh_stand()
        self.render_pending()

    # ------------------------------------------------------------------ My Garage
    def render_my(self):
        self.my_scroll.clear()
        if not self.session:
            return
        parent = self.my_scroll.frame
        parent.columnconfigure(0, weight=1)
        garages = [(pid, spots) for pid, spots in gc.spots_by_garage(self.session).items()
                   if (self.session.properties.get(pid) or {}).get('owned')
                   and self.session.properties[pid]['kind'] == 'garage']
        grid = tk.Frame(parent, bg=BG)
        grid.grid(row=0, column=0, sticky='w')
        for i, (pid, spots) in enumerate(garages):
            panel = self.garage_panel(grid, self.session.properties[pid], spots)
            panel.grid(row=i // 3, column=i % 3, padx=6, pady=6, sticky='nw')
        shown = {v['guid'] for v in self.session.vehicles
                 if v.get('spotId') and v.get('property') in {pid for pid, _ in garages}}
        loose = [v for v in self.session.vehicles if v['guid'] not in shown]
        if loose:
            head = tk.Frame(parent, bg=BG)
            head.grid(row=1, column=0, sticky='ew', pady=(18, 4))
            tk.Label(head, text='Phone, impound and edition cars', bg=BG, fg=FG,
                     font=('Segoe UI Semibold', 12)).pack(anchor='w')
            grid = tk.Frame(parent, bg=BG)
            grid.grid(row=2, column=0, sticky='w')
            for i, car in enumerate(loose):
                card = self.vehicle_card(grid, car, None)
                card.grid(row=i // 4, column=i % 4, padx=5, pady=5, sticky='nw')

    def garage_panel(self, parent, prop, spots):
        free = sum(1 for spot in spots if spot['free'])
        panel = tk.Frame(parent, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1,
                         width=404, height=272)
        panel.pack_propagate(False)
        head = tk.Frame(panel, bg=SURFACE)
        head.pack(fill='x', padx=8, pady=(7, 4))
        tk.Label(head, text=prop['label'], bg=SURFACE, fg=FG, font=('Segoe UI Semibold', 11),
                 wraplength=280, justify='left').pack(side='left')
        tk.Label(head, text='%d free of %d' % (free, len(spots)), bg=SURFACE,
                 fg=ACCENT if free else MUTED, font=('Segoe UI', 9)).pack(side='right')
        body = tk.Frame(panel, bg=SURFACE)
        body.pack(anchor='w', padx=6)
        for i, spot in enumerate(spots):
            car = self.session.occupied.get(spot['id'])
            card = self.vehicle_card(body, car, spot, small=True) if car else self.free_card(body, spot, small=True)
            card.grid(row=i // 2, column=i % 2, padx=4, pady=4, sticky='nw')
        return panel

    def vehicle_card(self, parent, vehicle, spot, small=False):
        selected = gc.vehicle_key(vehicle) in self.selected_vehicles
        width, height = (186, 108) if small else (216, 112)
        card = tk.Frame(parent, bg=CARD, highlightbackground=ACCENT if selected else BORDER,
                        highlightthickness=2 if selected else 1, width=width, height=height)
        card.pack_propagate(False)
        tk.Label(card, text=vehicle['label'], bg=CARD, fg=FG, font=('Segoe UI Semibold', 10),
                 wraplength=width - 12, justify='left').pack(anchor='w', padx=6, pady=(8, 2))
        where = self.session.garage_name(vehicle) + (' · ' + self.session.spot_name(vehicle)
                                                     if vehicle['where'] == 'garage' else '')
        tk.Label(card, text=where, bg=CARD, fg=MUTED, font=('Segoe UI', 8), wraplength=width - 12,
                 justify='left').pack(anchor='w', padx=6)
        plate = vehicle.get('plate') or ''
        tk.Label(card, text=('Plate ' + plate) if plate else ('Record ' + (vehicle.get('key') or '—')),
                 bg=CARD, fg=MUTED, font=('Consolas', 8)).pack(anchor='w', padx=6)
        ttk.Button(card, text='Remove', style='Small.TButton',
                   command=lambda v=vehicle: self.remove_one(v)).pack(anchor='w', padx=6, pady=4)
        self.bind_click(card, lambda v=vehicle: self.toggle_vehicle(v))
        return card

    def free_card(self, parent, spot, small=False):
        width, height = (186, 108) if small else (216, 112)
        card = tk.Frame(parent, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1,
                        width=width, height=height)
        card.pack_propagate(False)
        tk.Label(card, text='Free spot', bg=SURFACE, fg=MUTED,
                 font=('Segoe UI Semibold', 11)).pack(pady=(5, 2))
        tk.Label(card, text='Spot %d' % (spot['index'] + 1), bg=SURFACE, fg=MUTED).pack()
        ttk.Button(card, text='Add a vehicle here', style='Small.TButton',
                   command=lambda s=spot: self.jump_to_spot(s)).pack(pady=(4, 0))
        return card

    def bind_click(self, widget, action):
        widget.bind('<Button-1>', lambda _e: action())
        for child in widget.winfo_children():
            if not isinstance(child, ttk.Button):
                self.bind_click(child, action)

    def toggle_vehicle(self, vehicle):
        key = gc.vehicle_key(vehicle)
        if key in self.selected_vehicles:
            self.selected_vehicles.discard(key)
        else:
            self.selected_vehicles.add(key)
        self.render_my()
        self.refresh_stand()
        self.refresh()

    def select_all_vehicles(self):
        self.selected_vehicles = {gc.vehicle_key(v) for v in self.session.vehicles} if self.session else set()
        self.render_my()
        self.refresh_stand()

    def clear_vehicle_selection(self):
        self.selected_vehicles.clear()
        self.render_my()
        self.refresh_stand()

    def remove_one(self, vehicle):
        self.plan.remove(vehicle)
        self.selected_vehicles.discard(gc.vehicle_key(vehicle))
        self.render_my()
        self.refresh()

    def remove_selected(self):
        chosen = [v for v in self.session.vehicles if gc.vehicle_key(v) in self.selected_vehicles]
        if not chosen:
            return
        if not messagebox.askyesno('Remove these vehicles?',
                                   'Add %d vehicle(s) to the pending changes?' % len(chosen), parent=self.top):
            return
        for vehicle in chosen:
            self.plan.remove(vehicle)
        self.selected_vehicles.clear()
        self.render_my()
        self.refresh()

    def empty_garages(self):
        chosen = [v for v in self.session.vehicles if v['where'] == 'garage']
        if not chosen:
            messagebox.showinfo('Nothing to empty', 'No vehicle is parked in a garage spot.', parent=self.top)
            return
        if not messagebox.askyesno('Empty the garages?',
                                   'Add all %d vehicles parked in garage spots to the pending changes?\n\n'
                                   'Phone, impound and edition cars stay. Nothing is written until you export.'
                                   % len(chosen), parent=self.top):
            return
        for vehicle in chosen:
            self.plan.remove(vehicle)
        self.selected_vehicles.clear()
        self.render_my()
        self.refresh()

    # ------------------------------------------------------------------ Standout
    def render_stand(self):
        self.garages = {}
        if not self.session:
            return
        used = {op['spot'] for op in self.plan.ops if op.get('spot')}
        for spot in gc.free_spots(self.session):
            if spot['id'] not in used:
                self.garages.setdefault(spot['property'], []).append(spot)
        values = ['%s (%d free)' % (self.session.properties[p]['label'], len(self.garages[p]))
                  for p in self.garages]
        self.garage_box.configure(values=values)
        if values:
            self.garage_box.current(0)
            self.fill_spots()
        else:
            self.garage_box.set('')
            self.spot_box.configure(values=[])
            self.spot_box.set('')
        self.fill_stand()

    def garage_property(self):
        index = self.garage_box.current()
        return list(self.garages)[index] if index >= 0 else None

    def fill_spots(self):
        pid = self.garage_property()
        spots = self.garages.get(pid, [])
        self.spot_box.configure(values=['Spot %d' % (s['index'] + 1) for s in spots])
        if spots:
            chosen = next((i for i, s in enumerate(spots) if s['id'] == self.focus_spot), 0)
            self.spot_box.current(chosen)
        else:
            self.spot_box.set('')

    def chosen_spot(self):
        pid = self.garage_property()
        if pid is None:
            return None
        spots = self.garages.get(pid, [])
        index = self.spot_box.current()
        return spots[index]['id'] if 0 <= index < len(spots) else None

    def fill_stand(self):
        self.stand_scroll.clear()
        if not self.session:
            return
        words = [w for w in self.search.get().lower().split() if w]
        catalog = gc.variants(self.session)
        variants = [v for v in catalog if all(w in v['label'].casefold() for w in words)]
        self.stand_count.configure(text='%d of %d vehicles' % (len(variants), len(catalog)))
        grid = self.stand_scroll.frame
        for i, variant in enumerate(variants):
            card = self.variant_card(grid, variant)
            card.grid(row=i // 2, column=i % 2, padx=5, pady=5, sticky='nw')
        self.refresh_detail()
        self.refresh_stand()

    def variant_card(self, parent, variant):
        key = variant['model']
        selected = key in self.selected_variants
        focused = self.focus_variant == key
        card = tk.Frame(parent, bg=CARD, highlightbackground=ACCENT if selected else BORDER,
                        highlightthickness=2 if selected else 1, width=218, height=54)
        card.pack_propagate(False)
        tk.Label(card, text=variant['label'], bg=CARD, fg=FG, font=('Segoe UI Semibold', 10),
                 wraplength=210, justify='left').pack(anchor='w', padx=8, pady=8)
        card.bind('<Button-1>', lambda _e, v=variant: self.focus(v))
        for child in card.winfo_children():
            child.bind('<Button-1>', lambda _e, v=variant: self.focus(v))
        if focused:
            card.configure(highlightbackground=ACCENT)
        return card

    def focus(self, variant):
        key = variant['model']
        if key in self.selected_variants:
            self.selected_variants.discard(key)
        else:
            self.selected_variants.add(key)
        self.focus_variant = key
        self.fill_stand()

    def current_variant(self):
        if not self.focus_variant:
            return None
        return next((v for v in gc.variants(self.session)
                     if v['model'] == self.focus_variant), None)

    def refresh_detail(self):
        variant = self.current_variant()
        self.detail_name.configure(text=variant['label'] if variant else 'Select a vehicle')
        self.detail_sub.configure(text='Select a vehicle to add it or replace a parked car.' if variant is None else '')
        target = self.one_selected_vehicle()
        if target is not None:
            self.replace_button.configure(text='Replace %s' % target['label'])
        else:
            self.replace_button.configure(text='Replace selected car')

    def one_selected_vehicle(self):
        if len(self.selected_vehicles) != 1:
            return None
        return next((v for v in self.session.vehicles if gc.vehicle_key(v) in self.selected_vehicles), None)

    def refresh_stand(self):
        if not self.session:
            return
        pending = sum(1 for op in self.plan.ops if op['kind'] == 'add')
        room = len(gc.free_spots(self.session)) - pending
        self.add_button.configure(state='normal' if self.focus_variant and room > 0 else 'disabled')
        self.add_many_button.configure(
            state='normal' if self.selected_variants
            and room >= len(self.selected_variants) else 'disabled')
        target = self.one_selected_vehicle()
        self.replace_button.configure(
            state='normal' if self.focus_variant and target is not None else 'disabled')
        self.stand_hint.configure(text=(
            '%d free standard spots, %d pending additions.' % (room, pending)))

    def jump_to_spot(self, spot):
        self.focus_spot = spot['id']
        self.tabs.select(self.stand_tab)
        self.render_stand()
        pid = spot['property']
        for index, prop in enumerate(self.garages):
            if prop == pid:
                self.garage_box.current(index)
                self.fill_spots()
                break

    def add_focused(self):
        variant, spot = self.current_variant(), self.chosen_spot()
        if variant is None or spot is None:
            return
        try:
            self.plan.add(variant, spot)
        except gc.GarageError as exc:
            messagebox.showerror('Could not add the vehicle', str(exc), parent=self.top)
            return
        self.after_change()

    def add_selected(self):
        chosen = [v for v in gc.variants(self.session)
                  if v['model'] in self.selected_variants]
        if not chosen:
            return
        pending = sum(1 for op in self.plan.ops if op['kind'] == 'add')
        room = len(gc.free_spots(self.session)) - pending
        if len(chosen) > room:
            messagebox.showerror('Not enough free spots',
                                 'There are %d free standard spots and %d selected variants.' % (room, len(chosen)),
                                 parent=self.top)
            return
        try:
            for variant in chosen:
                self.plan.add(variant)
        except gc.GarageError as exc:
            messagebox.showerror('Could not add every vehicle', str(exc), parent=self.top)
        self.selected_variants.clear()
        self.after_change()

    def replace_selected(self):
        variant, target = self.current_variant(), self.one_selected_vehicle()
        if variant is None or target is None:
            return
        try:
            self.plan.replace(target, variant)
        except gc.GarageError as exc:
            messagebox.showerror('Could not replace the vehicle', str(exc), parent=self.top)
            return
        self.after_change()

    def after_change(self):
        self.render_my()
        self.render_stand()
        self.refresh()

    # ------------------------------------------------------------------ Pending
    def render_pending(self):
        for item in self.pending_tree.get_children():
            self.pending_tree.delete(item)
        if not self.plan:
            return
        for i, op in enumerate(self.plan.ops, 1):
            detail = op.get('label', '')
            if op['kind'] == 'add':
                detail += ' · %s' % op['spot']
            self.pending_tree.insert('', 'end', values=(i, op['kind'].capitalize(), detail))
        summary = self.plan.summary()
        counts = summary['counts']
        self.pending_summary.configure(text=(
            '%d addition(s), %d replacement(s), %d removal(s) · %d free standard spot(s) · %d still free after this'
            % (counts['add'], counts['replace'], counts['remove'], summary['free'], summary['left'])))
        self.send_button.configure(state='normal' if self.plan.ops or self.exported else 'disabled')

    def undo(self):
        if self.plan:
            self.plan.undo()
            self.after_change()

    def clear_pending(self):
        if self.plan and self.plan.ops and messagebox.askyesno(
                'Clear the pending changes?', 'All pending changes are discarded.', parent=self.top):
            self.plan.clear()
            self.after_change()

    def show(self, lines):
        self.log.configure(state='normal')
        self.log.delete('1.0', 'end')
        self.log.insert('end', '\n'.join(lines))
        self.log.configure(state='disabled')

    def preview(self):
        if not self.plan or not self.plan.ops:
            self.show(['No pending changes.'])
            return None
        self.top.configure(cursor='watch')
        self.top.update_idletasks()
        try:
            _payload, log = self.plan.preview()
        except gc.GarageError as exc:
            self.top.configure(cursor='')
            self.show(['Preview failed: ' + str(exc)])
            messagebox.showerror('Preview failed', str(exc), parent=self.top)
            return None
        self.top.configure(cursor='')
        self.show([entry.get('label') or entry.get('what', '') for entry in log] or
                  ['The engine reports no further changes.'])
        self.status.configure(text='Preview ready: the edited save passes validation.')
        return _payload

    def apply_export(self, confirm=True):
        if not self.plan or not self.plan.ops:
            self.show(['No pending changes.'])
            return None
        if confirm and not messagebox.askyesno(
                'Export the edited save?',
                'The selected save stays untouched. Test Lab writes a new copy, keeps a backup of the '
                'original under %LOCALAPPDATA%\\SaveGarageTestLab\\garage\\backups and records the SHA-256.',
                parent=self.top):
            return None
        try:
            payload, _log = self.plan.preview()
        except gc.GarageError as exc:
            messagebox.showerror('Could not apply the changes', str(exc), parent=self.top)
            return None
        self.top.configure(cursor='watch')
        self.top.update_idletasks()
        try:
            result = gc.export(self.plan, payload)
        except OSError as exc:
            self.top.configure(cursor='')
            messagebox.showerror('Could not write the export', lab.sg.scrub(exc), parent=self.top)
            return None
        self.top.configure(cursor='')
        self.exported = result
        self.export_label.configure(text='Exported: %s · %s…' % (result['path'], result['sha256'][:12]))
        self.show(['Backup of the original: %s' % result['backup'],
                   'Edited copy: %s' % result['path'],
                   'SHA-256: %s' % result['sha256'],
                   'Validation report: %s' % (result['dir'] / 'validation.json')])
        self.status.configure(text='Exported and verified.')
        return result

    def send(self):
        if not self.plan or not self.plan.ops:
            if self.exported is None:
                messagebox.showinfo('Nothing to send', 'Apply the pending changes first.', parent=self.top)
                return
            if not messagebox.askyesno('Send the exported save to the PS5?',
                                       'This starts the existing Save Garage transfer with:\n%s' % self.exported['path'],
                                       parent=self.top):
                return
            if self.on_send:
                self.on_send(self.exported['path'])
                self.top.destroy()
            return
        if not messagebox.askyesno('Apply and send?',
                                   'Test Lab exports and validates the edited save, then starts the existing '
                                   'Save Garage transfer. It never writes to the selected save.', parent=self.top):
            return
        result = self.apply_export(confirm=False)
        if result is None:
            return
        if messagebox.askyesno('Send the exported save to the PS5?',
                               'This starts the existing Save Garage transfer with:\n%s' % result['path'],
                               parent=self.top):
            if self.on_send:
                self.on_send(result['path'])
                self.top.destroy()
