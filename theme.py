# Copyright (C) 2026 DKSuspect. GNU GPL v3. See LICENSE.
"""Shared dark theme for the Test Lab windows."""

import tkinter as tk
from tkinter import ttk


BG, SURFACE, CARD, FG, MUTED, ACCENT = '#12151c', '#1d222d', '#232936', '#eff1f6', '#a8b1c2', '#8ee2bb'
BORDER, SELECTED = '#343d4d', '#2f4a41'


def apply(root):
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('.', background=BG, foreground=FG, fieldbackground=SURFACE,
                    font=('Segoe UI', 10), bordercolor=BORDER, lightcolor=SURFACE, darkcolor=SURFACE)
    style.configure('TButton', background=SURFACE, padding=(12, 8))
    style.map('TButton', background=[('active', '#313b4b')], foreground=[('disabled', MUTED)])
    style.configure('Small.TButton', background=SURFACE, padding=(8, 4), font=('Segoe UI', 9))
    style.map('Small.TButton', background=[('active', '#313b4b')], foreground=[('disabled', MUTED)])
    style.configure('Primary.TButton', background=ACCENT, foreground=BG, font=('Segoe UI Semibold', 10))
    style.map('Primary.TButton', background=[('disabled', SURFACE), ('active', '#aff1d2')],
              foreground=[('disabled', MUTED), ('active', BG)])
    style.configure('Treeview', background=SURFACE, fieldbackground=SURFACE, rowheight=27, borderwidth=0)
    style.map('Treeview', background=[('selected', '#344451')])
    style.configure('Treeview.Heading', background=BG, foreground=MUTED, relief='flat')
    style.configure('Vertical.TScrollbar', background=SURFACE, troughcolor=BG, arrowcolor=MUTED)
    style.map('Vertical.TScrollbar', background=[('active', '#313b4b')])
    style.configure('TCombobox', arrowcolor=MUTED)
    style.map('TCombobox', fieldbackground=[('readonly', SURFACE)], selectbackground=[('readonly', SURFACE)],
              selectforeground=[('readonly', FG)])
    style.configure('Horizontal.TProgressbar', background=ACCENT, troughcolor=SURFACE, borderwidth=0)
    style.configure('TNotebook', background=BG, borderwidth=0)
    style.configure('TNotebook.Tab', background=SURFACE, foreground=MUTED, padding=(16, 8))
    style.map('TNotebook.Tab', background=[('selected', CARD)], foreground=[('selected', FG)])
    style.configure('TCheckbutton', background=BG, foreground=FG)
    style.map('TCheckbutton', background=[('active', BG)], foreground=[('disabled', MUTED)])
    root.option_add('*TCombobox*Listbox.background', SURFACE)
    root.option_add('*TCombobox*Listbox.foreground', FG)
