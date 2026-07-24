import os
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
import requests
from datetime import datetime, timedelta
from tkcalendar import Calendar
import uuid

# ─────────────────────────────────────────────
# BACKEND ENGINE v2 — normal import, no importlib shim needed: this file lives
# in "v2\" as a sibling of the "ovp_engine\" package (a proper importable name,
# unlike "OVP Backend Engine.py"'s space-containing filename).
# ─────────────────────────────────────────────
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ovp_engine.core.parsing import parse_num
from ovp_engine.core.errors import DataLoadError, ValidationError
from ovp_engine.data.apps_script_source import AppsScriptDataSource
from ovp_engine.context import load_pricing_context
from ovp_engine.pricing.deal import DealInput, UpsellRunningService
from ovp_engine.pricing.map_calculator import (
    get_price as _engine_get_price,
    compute_map as _engine_compute_map,
    resolve_rate_card_entry as _engine_resolve_rate_card_entry,
)
from ovp_engine.pricing.base_cost import effective_base_cost as _engine_effective_base_cost
from ovp_engine.pricing.validation import validate_order as _engine_validate_order
from ovp_engine.pricing.order import price_order as _engine_price_order
from ovp_engine.order_logging.payload import new_instance_id as _engine_new_instance_id, build_log_payload as _engine_build_log_payload
from ovp_engine.order_logging.client import log_order as _engine_log_order
from ovp_engine.auth.service import verify_login as _engine_verify_login
from ovp_engine.core.months import MonthIndex
from ovp_engine.data import tables

# ── Data source ──────────────────────────────────────────────────────────
# v2 sheet is now live behind this Apps Script web-app deployment.
APPS_SCRIPT_URL = "https://script.google.com/a/macros/indiamart.com/s/AKfycbwSyqWl2VKB5c_fB4GQpO1X4jH8m0tpV1rCXZqMWbTY9nEURG9kA6NzkPxdrO9o5PVA/exec"
DATA_SOURCE = AppsScriptDataSource(APPS_SCRIPT_URL)

LOG_BASE_URL = APPS_SCRIPT_URL

_MONTH_ABBRS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _resolve_default_deal_month(month_index=None, month_ids=None) -> str:
    """Returns current month formatted as %b'%y (e.g. 'Jul'26') if present in month_index/month_ids,
    otherwise falls back to matching start_date, or first month in list, or current month string."""
    today = datetime.now()
    cur_abbr = _MONTH_ABBRS[today.month - 1]
    cur_yr = str(today.year)[-2:]
    cur_str = f"{cur_abbr}'{cur_yr}"

    if month_index is not None:
        all_months = month_index.all_months_sorted()
        for m in all_months:
            if m.start_date and m.start_date.year == today.year and m.start_date.month == today.month:
                return m.month_id
        for m in all_months:
            if m.month_id.strip().lower() == cur_str.lower():
                return m.month_id
        if all_months:
            return all_months[0].month_id

    if month_ids:
        for m_id in month_ids:
            if m_id.strip().lower() == cur_str.lower():
                return m_id
        return month_ids[0]

    return cur_str


def _lookup_credential_row_by_email(email):
    """Case-insensitive Credentials row lookup by email. Not part of ovp_engine's public auth
    API (get_user_by_email was confirmed dead in the old engine and isn't ported) -- kept as a
    tiny local helper since the (unreachable) ForgotPasswordWindow UI still references it."""
    target = (email or "").strip().lower()
    if not target:
        return None
    try:
        rows = DATA_SOURCE.get_rows(tables.CREDENTIALS)
    except DataLoadError:
        return None
    for row in rows:
        if str(row.get("email", "")).strip().lower() == target:
            return row
    return None


# ─────────────────────────────────────────────
# THEME
# ─────────────────────────────────────────────
ctk.set_appearance_mode("light")
ctk.set_default_color_theme("green")


TEAL        = "#007b6e"
TEAL_DARK   = "#005f55"
TEAL_HOV    = "#009688"
TEAL_LIGHT  = "#e8f5f3"
TEAL_MID    = "#4db6ac"
ORANGE      = "#e67e22"
ORANGE_HOV  = "#d35400"
ORANGE_LT   = "#fef6ed"
BLUE        = "#1a5fb4"
BLUE_HOV    = "#154a96"
RED         = "#e53935"
RED_HOV     = "#c62828"
GREEN_OK    = "#2e7d32"
WHITE       = "#ffffff"
BG_PAGE     = "#f4f6f8"
BG_CARD     = "#ffffff"
BORDER      = "#dde1e6"
BORDER_MED  = "#c8cfd6"
TEXT_PRI    = "#1c2b36"
TEXT_SEC    = "#546e7a"
TEXT_HINT   = "#90a4ae"
ROW_ALT     = "#f0faf9"
ROW_HDR_BG  = TEAL


FF = "Segoe UI"


# Consistent font sizes
FS_XS   = 10
FS_SM   = 11
FS_BASE = 12
FS_MED  = 13
FS_LG   = 14
FS_XL   = 16
FS_TTL  = 18


# ─────────────────────────────────────────────
# PILL TOGGLE  — teal when selected
# ─────────────────────────────────────────────
class PillToggle(ctk.CTkFrame):
  def __init__(self, master, text, variable, value,
               command=None, **kw):
      super().__init__(master, fg_color="transparent", **kw)
      self.variable = variable
      self.value    = value
      self._cmd     = command
      self._btn     = ctk.CTkButton(
          self,
          text=text,
          width=0, height=28,
          corner_radius=14,
          font=ctk.CTkFont(FF, FS_SM, "bold"),
          fg_color=BG_PAGE,
          hover_color=TEAL_LIGHT,
          text_color=TEXT_SEC,
          border_width=1,
          border_color=BORDER_MED,
          command=self._click,
      )
      self._btn.pack()
      self._refresh()
      variable.trace_add("write", lambda *_: self._refresh())






  def _refresh(self):
      if self.variable.get() == self.value:
          self._btn.configure(
              fg_color=TEAL, hover_color=TEAL_DARK,
              text_color=WHITE, border_color=TEAL)
      else:
          self._btn.configure(
              fg_color=BG_PAGE, hover_color=TEAL_LIGHT,
              text_color=TEXT_SEC, border_color=BORDER_MED)




  def _click(self):
      self.variable.set(self.value)
      if self._cmd:
          self._cmd()








# ─────────────────────────────────────────────
# PRODUCT CARD  — orange curved outline
# Layout: Deal N label row + Category pills row + Product/Tenure/LDP row
# ─────────────────────────────────────────────
# Categories-needing-catname is now a per-service flag (Services.requires_category_name),
# read via ctx.catalog.service_requires_category_name(...) — no hardcoded set needed.








class ProductCard(ctk.CTkFrame):
  def __init__(self, parent, sheet_data, index,
               remove_cb, on_change_cb=None,
               category_dump=None, receipt_var=None, app_instance=None, **kw):
      super().__init__(
          parent,
          fg_color=BG_CARD,
          corner_radius=10,
          border_width=2,
          border_color=ORANGE,
          **kw,
      )
      self.app           = app_instance  # <--- NEW: Links to global dates
      self.sheet_data    = sheet_data
      self.index         = index
      self.remove_cb     = remove_cb
      self.on_change_cb  = on_change_cb
      self.category_dump = category_dump or []   # Category Dump rows
      self.receipt_var   = receipt_var            # shared receipt StringVar
      self.sel_cat       = tk.StringVar()
      self.sel_tenure    = tk.StringVar()
      self.svc_var       = tk.StringVar()
      self.ldp_var = tk.StringVar()
      self.receipt_type = tk.StringVar(value="")  # per-deal receipt
      self.last_deal_tenure_var = tk.StringVar(value="1 Year")  # For MYR conversions
      self.cat_name_var = tk.StringVar()  # selected category name
      self.cat_dist_var  = tk.StringVar()           # Cat/Dist dropdown
      self.package_var   = tk.StringVar()           # Package dropdown
      self._build()
      self.ldp_var.trace_add("write", lambda *_: self._notify())
      # Watch receipt type to show/hide LDP
      self.receipt_type.trace_add("write", lambda *_: self._on_receipt_change())




  def _build(self):
      # ────────────────────────────────────────
      # Deal header bar (orange tinted)
      # ────────────────────────────────────────
      deal_bar = ctk.CTkFrame(self, fg_color=ORANGE_LT,
                              corner_radius=0, height=30)
      deal_bar.pack(fill="x")
      deal_bar.pack_propagate(False)




      ctk.CTkLabel(deal_bar,
                   text=f"  Deal {self.index}   :  ",
                   font=ctk.CTkFont(FF, FS_MED, "bold"),
                   text_color=ORANGE,
                   ).pack(side="left", padx=(10, 0))




      # Service Category pills
      self.cat_frame = ctk.CTkFrame(deal_bar, fg_color="transparent")
      self.cat_frame.pack(side="left", fill="y", pady=2)




      categories = self.app.ctx.catalog.list_categories() if self.app else []
      if categories:
          for cat in categories:
              PillToggle(self.cat_frame, text=cat,
                         variable=self.sel_cat, value=cat,
                         command=self._on_cat,
                         ).pack(side="left", padx=3, pady=1)
      else:
          ctk.CTkLabel(self.cat_frame, text="No categories",
                       font=ctk.CTkFont(FF, FS_SM),
                       text_color=RED).pack(side="left", padx=6)




      if self.index > 1:
          ctk.CTkButton(deal_bar, text="🗑",
                        width=30, height=24,
                        fg_color=RED, hover_color=RED_HOV,
                        font=ctk.CTkFont(FF, FS_SM),
                        corner_radius=5,
                        command=lambda: self.remove_cb(self),
                        ).pack(side="right", padx=10, pady=3)




      # ────────────────────────────────────────
      # ROW A: Product | Cat/Dist | Package
      # ────────────────────────────────────────
      rowA = ctk.CTkFrame(self, fg_color="transparent")
      rowA.pack(fill="x", padx=12, pady=(6, 4))




      ctk.CTkLabel(rowA, text="Product :",
                   font=ctk.CTkFont(FF, FS_SM, "bold"),
                   text_color=TEXT_SEC,
                   ).pack(side="left", padx=(0, 4))




      # Product Autocomplete Entry (Replaced the massive dropdown!)
      self.svc_cb = ctk.CTkComboBox(
          rowA, variable=self.svc_var, values=[],
          width=200, height=30,
          font=ctk.CTkFont(FF, FS_SM),
          dropdown_font=ctk.CTkFont(FF, FS_SM),
          fg_color=WHITE, border_color=BORDER, border_width=1,
          button_color=TEAL, button_hover_color=TEAL_DARK,
          dropdown_fg_color=WHITE, dropdown_hover_color=TEAL_LIGHT,
          dropdown_text_color=TEXT_PRI, text_color=TEXT_PRI,
          state="disabled", command=self._on_svc,
      )
      self.svc_cb.set("— select —")
      self.svc_cb.pack(side="left", padx=(0, 10))




      # Cat/Dist label + dropdown
      ctk.CTkLabel(rowA, text="Cat/Dist :",
                   font=ctk.CTkFont(FF, FS_SM, "bold"),
                   text_color=TEXT_SEC,
                   ).pack(side="left", padx=(0, 4))




      self.cat_dist_cb = ctk.CTkComboBox(
          rowA, variable=self.cat_dist_var, values=[],
          width=140, height=30,
          font=ctk.CTkFont(FF, FS_SM),
          dropdown_font=ctk.CTkFont(FF, FS_SM),
          fg_color=WHITE, border_color=BORDER, border_width=1,
          button_color=TEAL, button_hover_color=TEAL_DARK,
          dropdown_fg_color=WHITE, dropdown_hover_color=TEAL_LIGHT,
          dropdown_text_color=TEXT_PRI, text_color=TEXT_PRI,
          state="disabled",
      )




      self.cat_dist_cb.set("—")
      self.cat_dist_cb.pack(side="left", padx=(0, 10))




      # --- SMART SEARCH BINDINGS ---
      # --- SMART SEARCH BINDINGS ---
      # --- SMART SEARCH BINDINGS ---
      # This allows you to type inside the dropdowns to instantly filter the long lists!
      self._full_svc_list = []
      self._full_cat_dist_list = []
      self._make_searchable(self.svc_cb, "_full_svc_list")
      self._make_searchable(self.cat_dist_cb, "_full_cat_dist_list")




      # ────────────────────────────────────────
      # ROW B: Tenure pills








      # ────────────────────────────────────────
      # ROW B: Tenure pills
      # ────────────────────────────────────────
      rowB = ctk.CTkFrame(self, fg_color="transparent")
      rowB.pack(fill="x", padx=12, pady=(2, 4))




      ctk.CTkLabel(rowB, text="Tenure :",
                   font=ctk.CTkFont(FF, FS_SM, "bold"),
                   text_color=TEXT_SEC,
                   ).pack(side="left", padx=(0, 6))




      self.tenure_frame = ctk.CTkFrame(rowB, fg_color="transparent")
      self.tenure_frame.pack(side="left")


      ctk.CTkLabel(self.tenure_frame, text="—",
                   font=ctk.CTkFont(FF, FS_SM),
                   text_color=TEXT_HINT).pack(side="left")


      # ---> NEW ARCHITECTURE: INVISIBLE WRAPPERS <---
      # ────────────────────────────────────────
      # ROW C: Category Name (conditional)
      # ────────────────────────────────────────
      self._catname_row = ctk.CTkFrame(self, fg_color="transparent")


      ctk.CTkLabel(
          self._catname_row, text="Category Name :",
          font=ctk.CTkFont(FF, FS_SM, "bold"),
          text_color=TEXT_SEC,
      ).pack(side="left", padx=(0, 6))




      self._ac_entry = tk.Entry(
          self._catname_row,
          width=46, font=(FF, FS_SM),
          fg=TEXT_PRI, bg=WHITE,
          insertbackground=TEAL,
          relief="solid", bd=1,
      )
      self._ac_entry.pack(side="left", ipady=4)




      # --- NEW MANUAL ENTRY BOX (Hidden by default) ---
      self._manual_cat_var = tk.StringVar()
      self._manual_cat_entry = ctk.CTkEntry(
          self._catname_row, textvariable=self._manual_cat_var, width=140, height=26,
          font=ctk.CTkFont(FF, FS_SM), fg_color=WHITE, border_color=BORDER, border_width=1,
          placeholder_text="Enter Name..."
      )




      self._ac_popup = None
      self._ac_names = []
      self._ac_entry.bind("<KeyRelease>",  self._ac_on_key)
      self._ac_entry.bind("<FocusOut>",    self._ac_hide)
      self._ac_entry.bind("<Escape>",      lambda e: self._ac_hide_now())
      self._ac_entry.bind("<Down>",        self._ac_focus_list)


      # ────────────────────────────────────────
      # ────────────────────────────────────────
      # ROW D: Receipt Type & Dynamic Fields
      # ────────────────────────────────────────
      self.rowD = ctk.CTkFrame(self, fg_color="transparent")
      self.rowD.pack(fill="x", padx=12, pady=(2, 4))


      ctk.CTkLabel(self.rowD, text="Receipt Type :", font=ctk.CTkFont(FF, FS_SM, "bold"), text_color=TEXT_SEC).pack(
          side="left", padx=(0, 6))


      # The 'value' must be "Extension" so the engine recognizes it, while the label remains "Extension w Upsell"
      for rval, rlbl in [("New Sale", "New Sale"), ("Renewal", "Renewal"), ("Upsell", "Upsell"),
                         ("Extension", "Extension w Upsell"), ("Non Pro to Pro", "Non Pro to Pro"), ("Convert to MYR", "Convert to MYR")]:
          PillToggle(self.rowD, text=rlbl, variable=self.receipt_type, value=rval).pack(side="left", padx=3)


      # Last Deal Label & Entry (Hidden by default)
      # NEW: Dedicated Last Deal Container (Pushed to next line to prevent cutoff)
      self.ldp_container = ctk.CTkFrame(self, fg_color="transparent")
      self.ldp_lbl = ctk.CTkLabel(self.ldp_container, text="Last Deal (Rs) :", font=ctk.CTkFont(FF, FS_SM, "bold"),
                                  text_color=TEXT_SEC)
      self.ldp_lbl.pack(side="left", padx=(12, 6))
      self.ldp_entry = ctk.CTkEntry(self.ldp_container, textvariable=self.ldp_var, width=100, height=28,
                                    font=ctk.CTkFont(FF, FS_SM), fg_color=WHITE, border_color=BORDER,
                                    border_width=1, text_color=TEXT_PRI, placeholder_text="0.00")
      self.ldp_entry.pack(side="left")


      # NEW: Last Deal Tenure Container for MYR Conversions (Hidden by default)
      self.myr_container = ctk.CTkFrame(self, fg_color="transparent")
      ctk.CTkLabel(self.myr_container, text="Last Deal Tenure :", font=ctk.CTkFont(FF, FS_SM, "bold"),
                   text_color=TEXT_SEC).pack(side="left", padx=(12, 6))
      for t_val in ["1 Year", "2 Year", "3 Year"]:
          PillToggle(self.myr_container, text=t_val, variable=self.last_deal_tenure_var, value=t_val,
                     command=self._notify).pack(side="left", padx=2)


      # ────────────────────────────────────────
      # ────────────────────────────────────────
      # ROW E: Dynamic Upsell Container (Hidden by default)
      # ────────────────────────────────────────


      self.upsell_container = ctk.CTkFrame(self, fg_color="transparent")


      # --- NEW EXTENSION UI CONTAINER ---
      self.ext_container = ctk.CTkFrame(self, fg_color="transparent")
      ext_row = ctk.CTkFrame(self.ext_container, fg_color="transparent")
      ext_row.pack(fill="x", padx=12, pady=(0, 8))
      self.ext_run_svc_var = tk.StringVar(value="")
      self.ext_ldp_var = tk.StringVar(value="")


      ctk.CTkLabel(ext_row, text="Current Service :", font=ctk.CTkFont(FF, FS_SM, "bold"), text_color=TEXT_SEC).pack(
          side="left", padx=(0, 6))


      # Swap CTkComboBox for the perfect tk.Entry from the Upsell flow!
      self.ext_svc_entry = tk.Entry(
          ext_row, textvariable=self.ext_run_svc_var, width=28, font=(FF, FS_SM),
          fg=TEXT_PRI, bg=WHITE, insertbackground=TEAL, relief="solid", bd=1
      )
      self.ext_svc_entry.pack(side="left", ipady=4, padx=(0, 10))
      self.ext_svc_entry._popup = None
      self.ext_svc_entry._sel_idx = 0


      def ext_close_popup(*_):
          if self.ext_svc_entry._popup:
              try:
                  self.ext_svc_entry._popup.destroy()
              except Exception:
                  pass
              self.ext_svc_entry._popup = None


      def ext_on_select(*_):
          if not self.ext_svc_entry._popup: return
          lb = self.ext_svc_entry._lb
          if lb.size() == 0: return
          idx = max(0, min(lb.size() - 1, self.ext_svc_entry._sel_idx))
          self.ext_run_svc_var.set(lb.get(idx))
          ext_close_popup()
          self.ext_svc_entry.focus_set()
          self.ext_svc_entry.icursor("end")


      def ext_on_key(event):
          ks = event.keysym
          if ks == "Escape": return ext_close_popup() or "break"
          if ks in ("Return", "KP_Enter", "Tab"):
              if self.ext_svc_entry._popup: return ext_on_select() or "break"
              return
          if ks in ("Up", "Down"):
              if self.ext_svc_entry._popup:
                  lb = self.ext_svc_entry._lb
                  self.ext_svc_entry._sel_idx = max(0, min(lb.size() - 1,
                                                           self.ext_svc_entry._sel_idx + (-1 if ks == "Up" else 1)))
                  lb.selection_clear(0, "end")
                  lb.selection_set(self.ext_svc_entry._sel_idx)
                  lb.see(self.ext_svc_entry._sel_idx)
              return "break"
          self.ext_svc_entry.after(5, ext_update_popup)


      def ext_update_popup():
          query = self.ext_run_svc_var.get().strip().lower()
          if not query or query.startswith("—"): return ext_close_popup()


          full_list = getattr(self, "_full_ext_svc_list", [])
          filtered = [s for s in full_list if query in s.lower()]
          if not filtered: return ext_close_popup()


          if not self.ext_svc_entry._popup:
              popup = tk.Toplevel(self.ext_svc_entry)
              popup.wm_overrideredirect(True)
              popup.attributes("-topmost", True)
              popup.configure(bg=BORDER)
              inner = tk.Frame(popup, bg=WHITE)
              inner.pack(fill="both", expand=True, padx=1, pady=1)
              sb = tk.Scrollbar(inner, orient="vertical")
              lb = tk.Listbox(inner, font=(FF, FS_SM), fg=TEXT_PRI, bg=WHITE, selectbackground=TEAL,
                              selectforeground=WHITE, activestyle="none", relief="flat", bd=0, highlightthickness=0,
                              yscrollcommand=sb.set, cursor="hand2", exportselection=False, takefocus=0)
              sb.config(command=lb.yview)
              sb.pack(side="right", fill="y")
              lb.pack(side="left", fill="both", expand=True)
              lb.bind("<Button-1>", lambda e: (setattr(self.ext_svc_entry, "_sel_idx", lb.nearest(e.y)),
                                               ext_on_select()) and "break")
              self.ext_svc_entry._popup = popup
              self.ext_svc_entry._lb = lb


          self.ext_svc_entry._lb.delete(0, "end")
          for item in filtered[:150]: self.ext_svc_entry._lb.insert("end", item)
          self.ext_svc_entry._sel_idx = 0
          self.ext_svc_entry._lb.selection_set(0)
          self.ext_svc_entry._lb.see(0)


          self.ext_svc_entry.update_idletasks()
          ex = self.ext_svc_entry.winfo_rootx()
          ey = self.ext_svc_entry.winfo_rooty() + self.ext_svc_entry.winfo_height() + 2
          ew = max(self.ext_svc_entry.winfo_width(), 340)
          eh = min(len(filtered), 10) * 22 + 6
          self.ext_svc_entry._popup.geometry(f"{ew}x{eh}+{ex}+{ey}")
          self.ext_svc_entry._popup.lift()


      self.ext_svc_entry.bind("<KeyRelease>", ext_on_key)
      self.ext_svc_entry.bind("<FocusOut>", lambda e: self.ext_svc_entry.after(250, ext_close_popup))


      def clear_ext_ph(*_):
          if self.ext_run_svc_var.get().startswith("—"): self.ext_run_svc_var.set("")


      self.ext_svc_entry.bind("<Button-1>", clear_ext_ph)
      self.ext_svc_entry.bind("<FocusIn>", clear_ext_ph)


      ctk.CTkLabel(ext_row, text="Last Deal (Rs) :", font=ctk.CTkFont(FF, FS_SM, "bold"), text_color=TEXT_SEC).pack(
          side="left", padx=(0, 6))
      ctk.CTkEntry(ext_row, textvariable=self.ext_ldp_var, width=90, height=28, font=ctk.CTkFont(FF, FS_SM),
                   fg_color=WHITE, border_color=BORDER, border_width=1).pack(side="left")


      self.calc_adj_frame = ctk.CTkFrame(self.upsell_container, fg_color="transparent")
      self.upsell_list_frame = ctk.CTkFrame(self.calc_adj_frame, fg_color="transparent")
      self.upsell_list_frame.pack(fill="x")


      btn_row = ctk.CTkFrame(self.calc_adj_frame, fg_color="transparent")
      btn_row.pack(fill="x", padx=12, pady=(0, 8))


      ctk.CTkButton(
          btn_row, text="+ Add Running Service", width=140, height=24, font=ctk.CTkFont(FF, FS_XS, "bold"),
          fg_color=TEAL, hover_color=TEAL_DARK, command=self._add_upsell_row
      ).pack(side="left")


      self.run_svc_data = []
      self.run_svc_frames = []
      self._add_upsell_row()


  def _pick_date(self, target_var):
      """Opens a modal calendar popup and sets the selected date into the target_var."""
      top = ctk.CTkToplevel(self)
      top.title("Select Date")
      top.geometry("280x280")
      top.attributes("-topmost", True)
      top.grab_set()




      # Check if tkcalendar is installed
      try:
          cal = Calendar(top, selectmode='day', date_pattern='dd/mm/yyyy',
                         background=TEAL, bordercolor=BORDER, headersbackground=TEAL_DARK,
                         normalbackground=WHITE, foreground=TEXT_PRI,
                         normalforeground=TEXT_PRI, headersforeground=WHITE)
          cal.pack(pady=10, padx=10, fill="both", expand=True)




          def set_date():
              target_var.set(cal.get_date())
              top.destroy()




          ctk.CTkButton(top, text="Select", fg_color=TEAL, hover_color=TEAL_DARK, command=set_date).pack(pady=(0, 10))
      except Exception as e:
          ctk.CTkLabel(top, text="Please install tkcalendar:\n'pip install tkcalendar'", text_color=RED).pack(pady=20)




      # ── Events ──────────────────────────────


  def _on_receipt_change(self):
      """Show/hide dynamic fields based on receipt type."""
      rt = self.receipt_type.get()
      # Always hide everything first to reset
      if hasattr(self, 'ldp_container'): self.ldp_container.pack_forget()
      self.upsell_container.pack_forget()
      if hasattr(self, 'myr_container'): self.myr_container.pack_forget()
      if hasattr(self, 'ext_container'): self.ext_container.pack_forget()


      if rt == "Renewal":
          self.ldp_container.pack(fill="x", pady=(0, 4), after=self.rowD)
      elif rt == "Convert to MYR":
          self.ldp_container.pack(fill="x", pady=(0, 0), after=self.rowD)
          self.myr_container.pack(fill="x", pady=(4, 4), after=self.ldp_container)
      elif rt in ["Extension", "Non Pro to Pro"]:
          all_svcs = []
          if rt == "Extension":
              # v2 has no baked "Service Concat w Tenure" column -- pick from real
              # "{service} — {tenure}" pairs, split back into two fields in to_deal_input().
              all_svcs = self.app.ctx.catalog.list_service_tenure_labels() if self.app else []
          elif rt == "Non Pro to Pro":
              # Non Pro to Pro Migration has no tenure column in v2 (same as the old NonProMap) --
              # plain service-name list.
              all_svcs = self.app.ctx.nonpro.list_current_service_names() if self.app else []


          self._full_ext_svc_list = all_svcs
          if not all_svcs:
              self.ext_run_svc_var.set("— Sheet Empty / Refresh Data —")
          else:
              self.ext_run_svc_var.set("— select —")


          self.ext_container.pack(fill="x", pady=(0, 8), after=self.rowD)


      elif rt == "Upsell":
          if self.app and getattr(self.app, "global_proforma_var", tk.StringVar(value="No")).get() == "Yes":
              self.upsell_container.pack_forget()
          else:
              self.upsell_container.pack(fill="x", padx=12, pady=(0, 8), after=self.rowD)
              self.calc_adj_frame.pack(fill="x", pady=(0, 8))




  def _add_upsell_row(self):
      row_frame = ctk.CTkFrame(self.upsell_list_frame, fg_color="transparent")
      row_frame.pack(fill="x", padx=12, pady=(2, 4))




      run_svc_var = tk.StringVar()
      r_ldp_var   = tk.StringVar()
      r_dt_var    = tk.StringVar()
      e_dt_var    = tk.StringVar()








      # 1. Svc (Smart Autocomplete Entry)
      # v2 has no baked "Service Concat w Tenure" column -- offer "{service} — {tenure}" pairs,
      # split back into two fields when this row's data is read (see to_deal_input()).
      all_svcs = self.app.ctx.catalog.list_service_tenure_labels() if self.app else []




      svc_entry = tk.Entry(
          row_frame, textvariable=run_svc_var, width=20, font=(FF, FS_SM),
          fg=TEXT_PRI, bg=WHITE, insertbackground=TEAL, relief="solid", bd=1
      )
      svc_entry.pack(side="left", ipady=4, padx=(0, 6))
      run_svc_var.set("— select svc —")




      svc_entry._popup = None
      svc_entry._sel_idx = 0




      def close_popup(*_):
          if svc_entry._popup:
              try:
                  svc_entry._popup.destroy()
              except Exception:
                  pass
              svc_entry._popup = None




      def clear_placeholder(*_):
          if run_svc_var.get().startswith("—"):
              run_svc_var.set("")




      def on_select(*_):
          if not svc_entry._popup: return
          lb = svc_entry._lb
          if lb.size() == 0: return
          idx = max(0, min(lb.size() - 1, svc_entry._sel_idx))
          run_svc_var.set(lb.get(idx))
          close_popup()
          svc_entry.focus_set()
          svc_entry.icursor("end")




      def mouse_select(event):
          idx = svc_entry._lb.nearest(event.y)
          if 0 <= idx < svc_entry._lb.size():
              svc_entry._sel_idx = idx
              on_select()
          return "break"  # <--- Prevents the listbox from stealing focus!




      def on_key(event):
          ks = event.keysym
          if ks == "Escape":
              close_popup()
              return "break"
          if ks in ("Return", "KP_Enter", "Tab"):
              if svc_entry._popup:
                  on_select()
                  return "break"
              return
          if ks in ("Up", "Down"):
              if svc_entry._popup:
                  lb = svc_entry._lb
                  delta = -1 if ks == "Up" else 1
                  svc_entry._sel_idx = max(0, min(lb.size() - 1, svc_entry._sel_idx + delta))
                  lb.selection_clear(0, "end")
                  lb.selection_set(svc_entry._sel_idx)
                  lb.see(svc_entry._sel_idx)
              return "break"




          svc_entry.after(5, update_popup)




      def update_popup():
          query = run_svc_var.get().strip().lower()
          if not query or query.startswith("—"):
              close_popup()
              return
          filtered = [s for s in all_svcs if query in s.lower()]
          if not filtered:
              close_popup()
              return




          if not svc_entry._popup:
              popup = tk.Toplevel(svc_entry)
              popup.wm_overrideredirect(True)
              popup.attributes("-topmost", True)
              popup.configure(bg=BORDER)




              inner = tk.Frame(popup, bg=WHITE)
              inner.pack(fill="both", expand=True, padx=1, pady=1)




              sb = tk.Scrollbar(inner, orient="vertical")
              lb = tk.Listbox(
                  inner, font=(FF, FS_SM), fg=TEXT_PRI, bg=WHITE,
                  selectbackground=TEAL, selectforeground=WHITE,
                  activestyle="none", relief="flat", bd=0, highlightthickness=0,
                  yscrollcommand=sb.set, cursor="hand2", exportselection=False, takefocus=0,
              )
              sb.config(command=lb.yview)
              sb.pack(side="right", fill="y")
              lb.pack(side="left", fill="both", expand=True)




              lb.bind("<Button-1>", mouse_select)  # <--- Changed to Button-1 (Instantly triggers on Mouse Down)
              svc_entry._popup = popup
              svc_entry._lb = lb




          svc_entry._lb.delete(0, "end")
          for item in filtered[:150]:
              svc_entry._lb.insert("end", item)




          svc_entry._sel_idx = 0
          svc_entry._lb.selection_set(0)
          svc_entry._lb.see(0)




          # Restrict height to 10 items so it never covers the screen
          svc_entry.update_idletasks()
          ex = svc_entry.winfo_rootx()
          ey = svc_entry.winfo_rooty() + svc_entry.winfo_height() + 2
          ew = max(svc_entry.winfo_width(), 340)  # Expand popup width for long names
          eh = min(len(filtered), 10) * 22 + 6
          svc_entry._popup.geometry(f"{ew}x{eh}+{ex}+{ey}")
          svc_entry._popup.lift()




      svc_entry.bind("<KeyRelease>", on_key)
      svc_entry.bind("<FocusOut>", lambda e: svc_entry.after(250, close_popup))  # <--- Increased delay to 250ms
      svc_entry.bind("<Button-1>", clear_placeholder)
      svc_entry.bind("<FocusIn>", clear_placeholder)




      # 2. LDP (With permanent Tag)




      # 2. LDP (With permanent Tag)
      ctk.CTkLabel(row_frame, text="LDP :", font=ctk.CTkFont(FF, FS_SM, "bold"), text_color=TEXT_SEC).pack(
          side="left", padx=(4, 2))
      ctk.CTkEntry(row_frame, textvariable=r_ldp_var, width=70, height=28, font=ctk.CTkFont(FF, FS_SM),
                   fg_color=WHITE, border_color=BORDER, border_width=1, placeholder_text="0.00").pack(side="left",
                                                                                                      padx=(0, 8))




      # 3. Rec Dt (With permanent Tag)
      # 3. Start Dt (With permanent Tag)
      ctk.CTkLabel(row_frame, text="Start Dt :", font=ctk.CTkFont(FF, FS_SM, "bold"), text_color=TEXT_SEC).pack(
          side="left", padx=(0, 2))
      ctk.CTkEntry(row_frame, textvariable=r_dt_var, width=80, height=28, font=ctk.CTkFont(FF, FS_SM),
                   fg_color=WHITE, border_color=BORDER, border_width=1, placeholder_text="DD/MM/YYYY").pack(
          side="left")
      ctk.CTkButton(row_frame, text="📅", width=28, height=28, fg_color=TEAL, hover_color=TEAL_DARK,
                    command=lambda v=r_dt_var: self._pick_date(v)).pack(side="left", padx=(2, 8))




      # 4. End Dt (With permanent Tag)
      # 4. End Dt (With permanent Tag)
      ctk.CTkLabel(row_frame, text="Upsell Dt :", font=ctk.CTkFont(FF, FS_SM, "bold"), text_color=TEXT_SEC).pack(
          side="left", padx=(0, 2))
      ctk.CTkEntry(row_frame, textvariable=e_dt_var, width=80, height=28, font=ctk.CTkFont(FF, FS_SM),
                   fg_color=WHITE, border_color=BORDER, border_width=1, placeholder_text="DD/MM/YYYY").pack(
          side="left")
      ctk.CTkButton(row_frame, text="📅", width=28, height=28, fg_color=TEAL, hover_color=TEAL_DARK,
                    command=lambda v=e_dt_var: self._pick_date(v)).pack(side="left", padx=(2, 4))




      # 5. Adjustment Type Dropdown
      adj_type_var = tk.StringVar(value="Amount Adj")
      ctk.CTkComboBox(row_frame, variable=adj_type_var, values=["Amount Adj", "Tenure Adj"],
                      width=130, height=28, font=ctk.CTkFont(FF, FS_SM),
                      fg_color=WHITE, border_color=BORDER, border_width=1, state="readonly"
                      ).pack(side="left", padx=(0, 8))




      data_tuple = (run_svc_var, r_ldp_var, r_dt_var, e_dt_var, adj_type_var)
      btn = ctk.CTkButton(row_frame, text="✖", width=28, height=28, fg_color=RED, hover_color=RED_HOV,
                          command=lambda f=row_frame, d=data_tuple: self._remove_upsell_row(f, d))
      btn.pack(side="left")




      self.run_svc_data.append(data_tuple)
      self.run_svc_frames.append(row_frame)


  def _remove_upsell_row(self, frame, data_tuple):
      if len(self.run_svc_frames) > 1:
          frame.destroy()
          self.run_svc_data.remove(data_tuple)
          self.run_svc_frames.remove(frame)
      else:
          # Safely clear all fields if they try to delete the last remaining row
          svc_var, ldp_var, r_dt_var, e_dt_var, adj_type_var = data_tuple
          svc_var.set("— select svc —")
          ldp_var.set("")
          r_dt_var.set("")
          e_dt_var.set("")
          adj_type_var.set("Amount Adj")




  def _make_searchable(self, combo_widget, full_list_attr):
      """Dynamically filters the CTkComboBox options as the user types."""




      def on_key(event):
          # Ignore standard navigation keys so we don't block them
          if event.keysym in ("Up", "Down", "Return", "Escape", "Tab", "Right", "Left"):
              return




          typed = combo_widget.get().strip().lower()
          full_list = getattr(self, full_list_attr, [])




          if not typed or typed.startswith("—"):
              combo_widget.configure(values=full_list)
          else:
              # Shrink the list to only items containing the typed text
              filtered = [item for item in full_list if typed in item.lower()]
              combo_widget.configure(values=filtered if filtered else ["— no matches —"])


          # Force the list to open as you type
          try:
              combo_widget._open_dropdown_menu()
          except Exception:
              pass




      def on_click(event):
          # Auto-clear the placeholder text so they can just start typing
          if combo_widget.get().startswith("—"):
              combo_widget.set("")
              combo_widget.configure(values=getattr(self, full_list_attr, []))




      # In CustomTkinter, we must bind the event to the hidden internal entry widget
      if hasattr(combo_widget, "_entry"):
          combo_widget._entry.bind("<KeyRelease>", on_key)
          combo_widget._entry.bind("<Button-1>", on_click)
          combo_widget._entry.bind("<FocusIn>", on_click)




  def _ac_popup_exists(self):
      try:
          return self._ac_popup is not None and self._ac_popup.winfo_exists()
      except Exception:
          return False




  def _ac_on_key(self, event=None):
      """Route every keystroke from the entry."""
      ks = event.keysym if event else ""




      if ks == "Escape":
          self._ac_hide_now()
          return "break"




      if ks in ("Return", "KP_Enter"):
          if self._ac_popup_exists():
              self._ac_commit_highlighted()
              return "break"
          return




      if ks == "Down":
          if self._ac_popup_exists():
              self._ac_move(1)
          return "break"




      if ks == "Up":
          if self._ac_popup_exists():
              self._ac_move(-1)
          return "break"




      if ks == "Tab":
          if self._ac_popup_exists():
              self._ac_commit_highlighted()
              return "break"
          return




      # Printable / backspace / delete → re-filter after tk processes the key
      self._ac_entry.after(5, self._ac_update)




  def _toggle_manual_cat(self):
      """Shows or hides the manual text box based on selection."""
      if self._ac_entry.get().strip() == "Other":
          self._manual_cat_entry.pack(side="left", padx=(8, 0))
      else:
          self._manual_cat_entry.pack_forget()




  def _ac_update(self):
      """Re-filter list based on current entry text. Does NOT touch selection."""
      query = self._ac_entry.get().strip().lower()
      self._toggle_manual_cat()  # Check if we need to hide the manual box while they type




      if not query:
          self._ac_hide_now()
          return




      filtered = [n for n in self._ac_names if query in n.lower()]




      # ALWAYS inject "Other" into the results so it acts as an escape hatch!
      if "Other" not in filtered:
          filtered.append("Other")




      self._ac_show(filtered, reset_selection=True)




  def _ac_show(self, items, reset_selection=False):
      """Create the popup (if needed) and populate / reposition it."""
      MAX_VIS = 10
      ROW_H   = 22




      if not self._ac_popup_exists():
          popup = tk.Toplevel(self._ac_entry)
          popup.wm_overrideredirect(True)
          popup.attributes("-topmost", True)
          popup.configure(bg=BORDER)




          inner = tk.Frame(popup, bg=WHITE)
          inner.pack(fill="both", expand=True, padx=1, pady=1)




          sb = tk.Scrollbar(inner, orient="vertical")
          lb = tk.Listbox(
              inner,
              font=(FF, FS_SM),
              fg=TEXT_PRI,
              bg=WHITE,
              selectbackground=TEAL,
              selectforeground=WHITE,
              activestyle="none",      # we draw selection ourselves
              relief="flat", bd=0,
              highlightthickness=0,
              yscrollcommand=sb.set,
              cursor="hand2",
              exportselection=False,
              takefocus=0,             # NEVER takes keyboard focus
          )
          sb.config(command=lb.yview)
          sb.pack(side="right", fill="y")
          lb.pack(side="left", fill="both", expand=True)




          # Mouse click commits immediately
          # Mouse click commits immediately
          lb.bind("<Button-1>", self._ac_mouse_select)  # <--- Changed to Button-1




          self._ac_popup = popup
          self._ac_lb = lb
          reset_selection = True   # always reset on fresh popup




      # Re-populate list
      self._ac_lb.delete(0, "end")
      for item in items[:300]:
          self._ac_lb.insert("end", item)




      if reset_selection:
          self._ac_sel_idx = 0
          self._ac_lb.selection_clear(0, "end")
          self._ac_lb.selection_set(0)
          self._ac_lb.see(0)




      # Position flush below the entry
      self._ac_entry.update_idletasks()
      ex = self._ac_entry.winfo_rootx()
      ey = self._ac_entry.winfo_rooty() + self._ac_entry.winfo_height() + 2
      ew = max(self._ac_entry.winfo_width(), 400)
      eh = min(len(items), MAX_VIS) * ROW_H + 6
      self._ac_popup.geometry(f"{ew}x{eh}+{ex}+{ey}")
      self._ac_popup.lift()




  def _ac_move(self, delta):
      """Move the highlighted row up or down. Entry keeps focus."""
      if not self._ac_popup_exists():
          return
      size = self._ac_lb.size()
      if size == 0:
          return
      # Use our own index tracker — don't rely on lb.curselection()
      # because the listbox never has keyboard focus
      cur = getattr(self, "_ac_sel_idx", 0)
      new_idx = max(0, min(size - 1, cur + delta))
      self._ac_sel_idx = new_idx
      self._ac_lb.selection_clear(0, "end")
      self._ac_lb.selection_set(new_idx)
      self._ac_lb.see(new_idx)
      # Keep entry focused
      self._ac_entry.focus_set()




  def _ac_commit_highlighted(self):
      """Write the currently selected item into the entry."""
      if not self._ac_popup_exists():
          return
      idx = getattr(self, "_ac_sel_idx", 0)
      if self._ac_lb.size() == 0:
          self._ac_hide_now()
          return
      idx = max(0, min(self._ac_lb.size() - 1, idx))
      value = self._ac_lb.get(idx)




      self._ac_entry.delete(0, "end")
      self._ac_entry.insert(0, value)
      self.cat_name_var.set(value)




      self._ac_hide_now()
      self._toggle_manual_cat()  # Trigger the UI pop-out!




      if value == "Other":
          self._manual_cat_entry.focus_set()  # Auto-move their cursor to the manual box
      else:
          self._ac_entry.focus_set()
          self._ac_entry.icursor("end")




  def _ac_mouse_select(self, event):
      """User clicked a row — find which item was clicked and commit."""
      if not self._ac_popup_exists():
          return "break"
      idx = self._ac_lb.nearest(event.y)
      if idx < 0 or idx >= self._ac_lb.size():
          return "break"
      self._ac_sel_idx = idx
      self._ac_lb.selection_clear(0, "end")
      self._ac_lb.selection_set(idx)
      self._ac_commit_highlighted()
      return "break"  # <--- Prevents focus stealing




  def _ac_hide(self, event=None):
      """Delayed hide — gives mouse click time to register."""
      self._ac_entry.after(250, self._ac_hide_now)  # <--- Increased to 250ms




  def _ac_hide_now(self):
      """Destroy the popup immediately."""
      if self._ac_popup_exists():
          try:
              self._ac_popup.destroy()
          except Exception:
              pass
      self._ac_popup = None




  def _ac_focus_list(self, event=None):
      """No-op — entry always keeps focus. Navigation via _ac_move."""
      pass




  def get_cat_value(self):
      """Category Value is confirmed dropped from the v2 schema entirely (the old value was
      always "" in practice too — Category Dump never had that column live). Kept as a method
      only because get_data() (dead code, unused elsewhere) still calls it."""
      return ""




  def get_package_from_dump(self):
      """Look up Package from Category Dump for the selected cat name (delegates to the engine)."""
      if not self.app:
          return ""
      pkg = self.app.ctx.catalog.get_package_for_category_name(self._ac_entry.get().strip())
      return pkg.package_label if pkg else ""




  def _notify(self):
      if self.on_change_cb:
          self.on_change_cb()




  def _on_cat(self):
      cat = self.sel_cat.get()




      # Products filtered by category
      svcs = self.app.ctx.catalog.list_services_for_category(cat) if self.app else []
      self.svc_var.set("")
      self.cat_dist_var.set("")
      self.sel_tenure.set("")
      self._clear_tenure()
      self.cat_dist_cb.configure(values=[], state="disabled")
      self.cat_dist_cb.set("—")




      if svcs:
          self._full_svc_list = svcs  # <--- Save the master list
          self.svc_cb.configure(values=svcs, state="normal")
          self.svc_cb.set("— select product —")
      else:
          self._full_svc_list = []  # <--- Clear the master list
          self.svc_cb.configure(values=[], state="disabled")
          self.svc_cb.set("— none —")
      # Category Name autocomplete — shown if ANY service in this category needs one.
      # v2 models this per-service (Services.requires_category_name), not as a hardcoded
      # category-level set, but the row still needs to appear before a specific service is
      # picked, so check across every service in the category.
      cat_needs_catname = self.app and any(
          self.app.ctx.catalog.service_requires_category_name(s)
          for s in self.app.ctx.catalog.list_services_for_category(cat)
      )
      if cat_needs_catname:
          self.cat_name_var.set("")
          self._ac_entry.delete(0, "end")
          self._ac_hide_now()
          self._ac_names = self.app.ctx.catalog.list_category_dump_names() if self.app else []
          # FIXED: Packs BEFORE the receipt row to permanently lock layout
          self._catname_row.pack(fill="x", padx=12, pady=(2, 0), before=self.rowD)
      else:
          self.cat_name_var.set("")
          self._ac_entry.delete(0, "end")
          self._ac_hide_now()
          self._catname_row.pack_forget()




      self._notify()




  def _on_svc(self, choice=None):
      self.sel_tenure.set("")
      self._refresh_tenure()
      self._populate_cat_dist_package()
      self._on_receipt_change()
      self._notify()




  def _populate_cat_dist_package(self):
      """Fill Cat/Dist dropdown based on selected product."""
      svc = self.svc_var.get()
      if not svc or svc.startswith("—"):
          self.cat_dist_cb.configure(values=[], state="disabled")
          self.cat_dist_cb.set("—")
          return




      # Filtered by Product + Deal Month: Cat/Dist is a Rate Card composite-key dimension now,
      # so options depend on what the sheet actually offers for this exact (service, month) pair.
      cat_dists = self.app.ctx.catalog.list_cat_dist_for_service_month(
          svc, self.app.ctx.deal_month
      ) if self.app else []




      if cat_dists:
          self._full_cat_dist_list = cat_dists  # <--- Save the master list
          self.cat_dist_cb.configure(values=cat_dists, state="normal")
          self.cat_dist_var.set(cat_dists[0])
      else:
          self._full_cat_dist_list = []  # <--- Clear the master list
          self.cat_dist_cb.configure(values=[], state="disabled")
          self.cat_dist_var.set("")
          self.cat_dist_cb.set("—")




  def _clear_tenure(self):
      for w in self.tenure_frame.winfo_children():
          w.destroy()
      ctk.CTkLabel(
          self.tenure_frame, text="—",
          font=ctk.CTkFont(FF, FS_SM),
          text_color=TEXT_HINT,
      ).pack(side="left")




  def _refresh_tenure(self):
      for w in self.tenure_frame.winfo_children():
          w.destroy()
      svc = self.svc_var.get()
      if not svc or svc.startswith("—"):
          self._clear_tenure()
          return
      tenures = self.app.ctx.catalog.list_tenures_for_service(svc) if self.app else []
      if tenures:
          for t in tenures:
              pt = PillToggle(
                  self.tenure_frame, text=t,
                  variable=self.sel_tenure, value=t,
                  command=self._notify,
              )
              pt.pack(side="left", padx=2)
      else:
          ctk.CTkLabel(
              self.tenure_frame, text="none",
              font=ctk.CTkFont(FF, FS_SM),
              text_color=TEXT_HINT,
          ).pack(side="left")


  def get_data(self):
      # Dynamically build the LDP text based on Receipt Type for the Finance Sheet
      rt = self.receipt_type.get()


      # Safely initialize variables
      adj_2 = ""
      adj_3 = ""


      if rt == "Upsell":
          if self.app and getattr(self.app, "global_proforma_var", tk.StringVar(value="No")).get() == "Yes":
              final_ldp_str = "Global Proforma Adj Applied"
          else:
              upsell_strings = []
              for svc_v, ldp_v, _, _, adj_v in getattr(self, "run_svc_data", []):
                  s_name = svc_v.get().strip()
                  s_ldp = ldp_v.get().strip()
                  s_adj = adj_v.get().strip()
                  if s_name and not s_name.startswith("—"):
                      upsell_strings.append(f"{s_name} (LDP: {s_ldp} [{s_adj}])")


                  # FIXED: This is the extraction logic you missed!
              final_ldp_str = upsell_strings[0] if len(upsell_strings) > 0 else ""
              adj_2 = upsell_strings[1] if len(upsell_strings) > 1 else ""
              adj_3 = upsell_strings[2] if len(upsell_strings) > 2 else ""


      elif rt in ["Extension", "Non Pro to Pro"]:
          svc_val = getattr(self, "ext_run_svc_var", tk.StringVar()).get().strip()
          ldp_val = getattr(self, "ext_ldp_var", tk.StringVar()).get().strip()
          if svc_val and not svc_val.startswith("—"):
              final_ldp_str = f"{svc_val} (LDP: {ldp_val}) [{rt}]"
          else:
              final_ldp_str = ""
      elif rt in ["Renewal", "Convert to MYR"]:
          final_ldp_str = self.ldp_var.get().strip()
      else:
          # Safely catches "New Sale" and instantly wipes out any invisible ghost data!
          final_ldp_str = ""


      ac_text = self._ac_entry.get().strip()


      final_cat_name = self._manual_cat_var.get().strip() if ac_text == "Other" else ac_text


      return {
          "category": self.sel_cat.get(),
          "service": self.svc_var.get(),
          "tenure": self.sel_tenure.get(),
          "ldp": final_ldp_str,  # <--- Service 1 goes here
          "adj_svc_2": adj_2,  # <--- Service 2 goes here
          "adj_svc_3": adj_3,  # <--- Service 3 goes here
          "receipt_type": self.receipt_type.get(),
          "cat_name": final_cat_name,
          "cat_value": self.get_cat_value(),
          "cat_dist": self.cat_dist_var.get().strip(),
          "package": self.get_package_from_dump(),
          "last_deal_tenure": self.last_deal_tenure_var.get() if rt == "Convert to MYR" else "",
          "proforma_adj": getattr(self.app, "global_proforma_var", tk.StringVar(value="No")).get() if (rt == "Upsell" and self.app) else ""
      }




  def _parse_num(self, val):
      """Parse a numeric value from sheet (handles %, commas, blanks)."""
      return parse_num(val)




  @staticmethod
  def _split_service_tenure(combined, sep=" — "):
      """Splits a "{service} — {tenure}" autocomplete pick back into two fields
      (v2 has no baked concat column, unlike the old wide sheet)."""
      s = (combined or "").strip()
      if not s or s.startswith("—") or sep not in s:
          return "", ""
      svc, _, ten = s.partition(sep)
      return svc.strip(), ten.strip()

  def to_deal_input(self):
      """Builds an ovp_engine DealInput snapshot of this card's current widget state."""
      rt = self.receipt_type.get()
      ac_text = self._ac_entry.get().strip()
      upsell_services = [
          UpsellRunningService(
              *self._split_service_tenure(svc_v.get()), ldp=ldp_v.get().strip(),
              start_date=r_dt_v.get().strip(), end_date=e_dt_v.get().strip(),
              adj_type=adj_v.get().strip(),
          )
          for svc_v, ldp_v, r_dt_v, e_dt_v, adj_v in getattr(self, "run_svc_data", [])
      ]
      ext_run_svc_text = getattr(self, "ext_run_svc_var", tk.StringVar()).get().strip()
      if rt == "Extension":
          # Extension's field holds a "{service} — {tenure}" pick (Migration Matrix needs both).
          ext_service_name, ext_tenure_label = self._split_service_tenure(ext_run_svc_text)
      else:
          # Non Pro to Pro's field holds a plain service name (its table has no tenure column).
          ext_service_name, ext_tenure_label = ext_run_svc_text, ""
      return DealInput(
          category=self.sel_cat.get(),
          service=self.svc_var.get(),
          tenure=self.sel_tenure.get(),
          receipt_type=rt,
          ldp=self.ldp_var.get().strip(),
          cat_name=ac_text,
          cat_name_other=self._manual_cat_var.get().strip(),
          cat_dist=self.cat_dist_var.get().strip(),
          last_deal_tenure=self.last_deal_tenure_var.get(),
          upsell_services=tuple(upsell_services),
          ext_run_service_name=ext_service_name,
          ext_run_tenure_label=ext_tenure_label,
          ext_ldp=getattr(self, "ext_ldp_var", tk.StringVar()).get().strip(),
      )




  def get_sheet_row(self):
      """Return the matching Rate Card entry for selected service+tenure (delegates to the engine)."""
      deal = self.to_deal_input()
      return _engine_resolve_rate_card_entry(self.app.ctx.catalog, deal, self.app.ctx.deal_month)




  def get_price(self):
      return _engine_get_price(self.app.ctx.catalog, self.to_deal_input(), self.app.ctx.deal_month)


  def get_effective_base_cost(self):
      global_proforma = getattr(self.app, "global_proforma_var", tk.StringVar(value="No")).get() if self.app else "No"
      deal = self.to_deal_input()
      ctx = self.app.ctx
      entry = self.get_sheet_row()
      renewal_elig = ctx.catalog.find_renewal_eligibility(entry) if entry else None
      return _engine_effective_base_cost(
          ctx.catalog, ctx.matrix, ctx.month_index, entry, renewal_elig,
          deal, deal.receipt_type, ctx.deal_month, global_proforma,
      )




  def get_remarks(self):
      """Return (remarks1, remarks2, remarks3) for the selected product+tenure row."""
      return self.app.ctx.catalog.get_remarks(self.get_sheet_row())




  def get_max_sheet_discount(self):
      """Returns the best applicable Promo Discount for the selected product+tenure row."""
      entry = self.get_sheet_row()
      return self.app.ctx.catalog.max_promo_discount(entry) if entry else 0.0


  def compute_map(self, receipt, promo_override=None, global_payment="Full", global_cb=0.0, apply_combo_math=False,
                  combo_discount=0.0):
      global_proforma = getattr(self.app, "global_proforma_var", tk.StringVar(value="No")).get() if self.app else "No"
      ctx = self.app.ctx
      result = _engine_compute_map(
          ctx.catalog, ctx.matrix, ctx.nonpro, ctx.month_index, self.to_deal_input(), receipt, ctx.deal_month,
          promo_override, global_payment, global_cb, apply_combo_math, combo_discount, global_proforma,
      )
      return result.mrp, result.payable_amount, result.note, result.excess_credit, result.pay_disc


# ─────────────────────────────────────────────
# TOOLTIP HELPER  — shows on hover, hides on leave
# ─────────────────────────────────────────────
def _attach_tooltip(widget, text, bg="#fffbe6"):
  """
  Tooltip that appears ABOVE the widget.
  If there is not enough space above, it appears below.
  """
  tip_win = [None]




  def show(_=None):
      if tip_win[0]:
          return
      # Build the tooltip window first (off-screen) to measure its size
      win = tk.Toplevel(widget)
      win.wm_overrideredirect(True)
      win.configure(bg="#333333")
      win.withdraw()          # hide while measuring




      outer = tk.Frame(win, bg="#333333", padx=1, pady=1)
      outer.pack()
      inner = tk.Frame(outer, bg=bg, padx=8, pady=4)
      inner.pack()
      tk.Label(inner, text=text,
               bg=bg, fg="#1c2b36",
               font=("Segoe UI", 9),
               justify="left",
               wraplength=300).pack()




      win.update_idletasks()
      tip_h = win.winfo_reqheight()
      tip_w = win.winfo_reqwidth()




      wx = widget.winfo_rootx()
      wy = widget.winfo_rooty()
      wh = widget.winfo_height()
      sw = widget.winfo_screenwidth()




      # Prefer above; fall back to below if too close to top
      y = wy - tip_h - 4
      if y < 0:
          y = wy + wh + 4   # below




      # Keep within screen width
      x = wx
      if x + tip_w > sw:
          x = sw - tip_w - 8




      win.wm_geometry(f"+{x}+{y}")
      win.deiconify()
      tip_win[0] = win




  def hide(_=None):
      if tip_win[0]:
          try:
              tip_win[0].destroy()
          except Exception:
              pass
          tip_win[0] = None




  widget.bind("<Enter>", show)
  widget.bind("<Leave>", hide)








# ─────────────────────────────────────────────
# MAIN APP
# ─────────────────────────────────────────────
class App(ctk.CTk):
   def __init__(self, user_name=""):
       super().__init__()
       self.user_name = user_name          # name shown in header
       self.instance_id = str(uuid.uuid4())[:8].upper()  # Unique session ID
       self.title("Order Verification Tool")
       self.configure(fg_color=BG_PAGE)
       self.geometry("1400x900")
       self.withdraw()
       self.after(50, self._go_fullscreen)
       self.ctx = None            # ovp_engine.context.PricingContext, set by _load_data
       self.data_loaded = False
       self.product_cards = []
       self.card_counter = 0
       self._build_header()
       self._build_tab_bar()
       self._build_split_body()
       self._build_footer()
       self.after(300, self._load_data)


       # ── Universal Loading Screen ────────────────────────────
   def show_loading(self, message="Loading... Please wait"):
       """Pops up a small loading window and blocks the main app."""
       self.loading_window = ctk.CTkToplevel(self)
       self.loading_window.title("Please Wait")
       self.loading_window.geometry("350x120")
       self.loading_window.transient(self)  # Keeps it on top of main app
       self.loading_window.grab_set()  # Blocks clicks to the main app
       self.loading_window.resizable(False, False)


       # Center the pop-up on the screen
       self.update_idletasks()
       x = self.winfo_x() + (self.winfo_width() // 2) - 175
       y = self.winfo_y() + (self.winfo_height() // 2) - 60
       self.loading_window.geometry(f"+{x}+{y}")


       # Add the message
       lbl = ctk.CTkLabel(self.loading_window, text=message, font=("Arial", 16, "bold"))
       lbl.pack(expand=True, pady=20)
       self.update()  # Force it to paint immediately


   def hide_loading(self):
       """Closes the loading window."""
       if hasattr(self, 'loading_window') and self.loading_window:
           self.loading_window.destroy()
           self.loading_window = None




   # ── Fullscreen lock ─────────────────────
   def _go_fullscreen(self):
      """
      Maximise on Windows using the 'zoomed' state.
      Fallback: manually set to screen dimensions.
      Lock resize after maximising.
      """
      try:
          self.state("zoomed")          # Works on Windows
      except Exception:
          # Fallback for other platforms
          w = self.winfo_screenwidth()
          h = self.winfo_screenheight()
          self.geometry(f"{w}x{h}+0+0")




      self.resizable(False, False)      # Lock — no resize handles
      self.deiconify()                  # Show the window now




  # ── Header ──────────────────────────────
   def _build_header(self):
      hdr = ctk.CTkFrame(self, fg_color=TEAL,
                         corner_radius=0, height=54)
      hdr.pack(fill="x")
      hdr.pack_propagate(False)




      # Logo
      logo_bg = ctk.CTkFrame(hdr, fg_color=WHITE,
                             corner_radius=5,
                             width=84, height=36)
      logo_bg.pack(side="left", padx=(16, 0), pady=9)
      logo_bg.pack_propagate(False)
      li = ctk.CTkFrame(logo_bg, fg_color="transparent")
      li.place(relx=0.5, rely=0.5, anchor="center")
      ctk.CTkLabel(li, text="IM",
                   font=ctk.CTkFont(FF, 15, "bold"),
                   text_color=TEAL).pack(side="left")
      ctk.CTkLabel(li, text="art",
                   font=ctk.CTkFont(FF, 15),
                   text_color=TEXT_PRI).pack(side="left")




      # Title
      tb = ctk.CTkFrame(hdr, fg_color="transparent")
      tb.pack(side="left", padx=12)
      ctk.CTkLabel(tb, text="Order Verification Tool",
                   font=ctk.CTkFont(FF, FS_XL, "bold"),
                   text_color=WHITE).pack(anchor="w")
      ctk.CTkLabel(tb,
                   text="Deal Calculator  ·  Powered by Google Sheets",
                   font=ctk.CTkFont(FF, FS_XS),
                   text_color="#b2dfdb").pack(anchor="w")




      # Right
      right = ctk.CTkFrame(hdr, fg_color="transparent")
      right.pack(side="right", padx=14, pady=9)




      self.status_var = tk.StringVar(value="Connecting...")
      self.status_lbl = ctk.CTkLabel(
          right, textvariable=self.status_var,
          font=ctk.CTkFont(FF, FS_XS),
          text_color="#b2dfdb")
      self.status_lbl.pack(side="right", padx=(12, 0))




      ctk.CTkButton(
          right, text="Debug",
          width=72, height=30,
          fg_color=TEAL_DARK, hover_color="#004d43",
          font=ctk.CTkFont(FF, FS_XS),
          corner_radius=5,
          command=self._show_debug,
      ).pack(side="right", padx=3)




      ctk.CTkButton(
          right, text="🔄  New Order",
          width=120, height=30,
          fg_color=ORANGE, hover_color=ORANGE_HOV,
          font=ctk.CTkFont(FF, FS_SM, "bold"),
          corner_radius=5,
          command=self._refresh_form,
      ).pack(side="right", padx=3)




      ctk.CTkButton(
          right, text="⟳ Refresh Data",
          width=120, height=30,
          fg_color=BLUE, hover_color=BLUE_HOV,
          font=ctk.CTkFont(FF, FS_SM, "bold"),
          corner_radius=5,
          command=self._reload_sheet_data,
      ).pack(side="right", padx=3)




      # ── Logged-in user chip ──────────────
      if self.user_name:
          # Separator
          ctk.CTkFrame(right, fg_color="#005f55",
                       width=1, height=30
                       ).pack(side="right", padx=10)




          user_chip = ctk.CTkFrame(right,
                                    fg_color=TEAL_DARK,
                                    corner_radius=16)
          user_chip.pack(side="right", padx=(0, 2))




          # Avatar circle with initials
          initials = "".join(
              p[0].upper()
              for p in self.user_name.split()[:2]
          ) or "?"
          avatar = ctk.CTkFrame(user_chip,
                                 fg_color=WHITE,
                                 corner_radius=12,
                                 width=26, height=26)
          avatar.pack(side="left", padx=(6, 4), pady=4)
          avatar.pack_propagate(False)
          ctk.CTkLabel(avatar, text=initials,
                        font=ctk.CTkFont(FF, 9, "bold"),
                        text_color=TEAL,
                        ).place(relx=0.5, rely=0.5,
                                anchor="center")




          ctk.CTkLabel(user_chip,
                        text=self.user_name,
                        font=ctk.CTkFont(FF, FS_SM, "bold"),
                        text_color=WHITE,
                        ).pack(side="left", padx=(0, 10), pady=4)




  # ── Tab bar ─────────────────────────────
   def _build_tab_bar(self):
      bar = ctk.CTkFrame(self, fg_color=WHITE,
                         corner_radius=0, height=36)
      bar.pack(fill="x")
      bar.pack_propagate(False)




      inner = ctk.CTkFrame(bar, fg_color="transparent")
      inner.pack(side="left", padx=14, fill="y")




      active = ctk.CTkFrame(inner, fg_color="transparent")
      active.pack(side="left", fill="y")
      ctk.CTkLabel(active, text="  Deal Calculator  ",
                   font=ctk.CTkFont(FF, FS_MED, "bold"),
                   text_color=TEAL
                   ).pack(side="top", pady=(4, 0))
      ctk.CTkFrame(active, fg_color=TEAL,
                   height=3, corner_radius=0
                   ).pack(side="bottom", fill="x")




      for t in ["Summary", "History", "Reports"]:
          ctk.CTkLabel(inner, text=f"  {t}  ",
                       font=ctk.CTkFont(FF, FS_MED),
                       text_color=TEXT_HINT,
                       cursor="hand2"
                       ).pack(side="left", pady=(4, 0))




      ctk.CTkFrame(self, fg_color=TEAL,
                   height=2, corner_radius=0).pack(fill="x")




  # ── Split body ───────────────────────────
  # ── Split body ───────────────────────────
   def _build_split_body(self):
      """
      Shifted to a 60/40 split to give the Left Pane more breathing room!
      """
      self._split = tk.Frame(self, bg=BG_PAGE)
      self._split.pack(fill="both", expand=True)


      # Left pane — 60%
      self._left_outer = ctk.CTkFrame(
          self._split, fg_color=BG_PAGE, corner_radius=0)
      self._left_outer.place(relx=0.0, rely=0.0,
                             relwidth=0.60, relheight=1.0)


      # Vertical divider at 60%
      tk.Frame(self._split, bg=BORDER, width=1
               ).place(relx=0.60, rely=0.0,
                       relwidth=0.001, relheight=1.0)


      # Right pane — 40%
      self._right_outer = ctk.CTkFrame(
          self._split, fg_color=BG_PAGE, corner_radius=0)
      self._right_outer.place(relx=0.601, rely=0.0,
                              relwidth=0.399, relheight=1.0)


      self._build_left_pane(self._left_outer)
      self._build_right_pane(self._right_outer)


  # ════════════════════════════════════════
  # LEFT PANE
  # ════════════════════════════════════════
   def _build_left_pane(self, parent):
      parent.columnconfigure(0, weight=1)
      parent.rowconfigure(1, weight=1)




      # ── Top: GLID + Receipt (fixed) ──────
      top = ctk.CTkFrame(parent, fg_color=BG_CARD,
                          corner_radius=8,
                          border_width=1,
                          border_color=BORDER)
      top.grid(row=0, column=0, sticky="ew",
               padx=0, pady=(0, 8))




      top_inner = ctk.CTkFrame(top,
                                fg_color="transparent")
      top_inner.pack(fill="x", padx=16, pady=12)




      # GLID
      # GLID
      ctk.CTkLabel(top_inner, text="GLID *",
                   font=ctk.CTkFont(FF, FS_BASE, "bold"),
                   text_color=TEAL_DARK
                   ).pack(side="left", padx=(0, 6))
      self.glid_var = tk.StringVar()
      ctk.CTkEntry(
          top_inner, textvariable=self.glid_var, width=120, height=34,
          font=ctk.CTkFont(FF, FS_BASE), fg_color=WHITE, border_color=BORDER,
          border_width=1, text_color=TEXT_PRI, placeholder_text="GLID...",
      ).pack(side="left", padx=(0, 14))




      # 1. Active Star/Leader/AdPro Counter
      ctk.CTkLabel(top_inner, text="Act. IM Star+(Excl. Pref):",
                   font=ctk.CTkFont(FF, FS_SM, "bold"), text_color=TEXT_SEC
                   ).pack(side="left", padx=(0, 4))
      self.active_sl_var = tk.StringVar(value="0")
      ctk.CTkComboBox(
          top_inner, variable=self.active_sl_var, values=["0", "1", "1+"],
          width=60, height=34, font=ctk.CTkFont(FF, FS_BASE),
          fg_color=WHITE, border_color=BORDER, border_width=1, state="readonly"
      ).pack(side="left")




      # 2. Active Preferred Counter
      ctk.CTkLabel(top_inner, text="Act. Pref:",
                   font=ctk.CTkFont(FF, FS_SM, "bold"), text_color=TEXT_SEC
                   ).pack(side="left", padx=(10, 4))
      self.active_pref_var = tk.StringVar(value="0")
      ctk.CTkComboBox(
          top_inner, variable=self.active_pref_var, values=["0", "1", "1+"],
          width=60, height=34, font=ctk.CTkFont(FF, FS_BASE),
          fg_color=WHITE, border_color=BORDER, border_width=1, state="readonly"
      ).pack(side="left")


      # --- NEW: TIME MACHINE GLOBAL DEAL MONTH SELECTOR ---
      # --- NEW: TIME MACHINE GLOBAL DEAL MONTH SELECTOR ---
      ctk.CTkLabel(top_inner, text="Deal Month:",
                   font=ctk.CTkFont(FF, FS_SM, "bold"), text_color=TEXT_SEC
                   ).pack(side="left", padx=(14, 4))
      # v2 fix (SHEET_SCHEMA_V2.md calls this out explicitly): the Deal Month dropdown is
      # data-driven from the Months tab at runtime, not a hardcoded Jun'26..Dec'26 list that
      # silently drifts out of sync with what's actually in the sheet. A month-change no longer
      # needs to re-resolve any dynamic column keys (that whole subsystem doesn't exist in v2) —
      # it just rebuilds ctx for the newly selected month, same as the Refresh Data button.
      try:
          month_index = MonthIndex.from_rows(DATA_SOURCE.get_rows(tables.MONTHS))
          month_ids = [m.month_id for m in month_index.all_months_sorted()]
          default_month = _resolve_default_deal_month(month_index=month_index)
      except DataLoadError:
          month_ids = []
          default_month = _resolve_default_deal_month()
      self.deal_month_var = tk.StringVar(value=default_month)


      def on_month_shift(choice):
          self._reload_sheet_data()


      self.deal_month_cb = ctk.CTkComboBox(
          top_inner, variable=self.deal_month_var,
          values=month_ids,
          width=90, height=34, font=ctk.CTkFont(FF, FS_BASE),
          fg_color=WHITE, border_color=BORDER, border_width=1, state="readonly",
          command=on_month_shift
      )
      self.deal_month_cb.pack(side="left", padx=(0, 4))


      # Row 2: Global Financial Settings
      top_inner2 = ctk.CTkFrame(top, fg_color="transparent")
      top_inner2.pack(fill="x", padx=16, pady=(0, 12))


      ctk.CTkLabel(top_inner2, text="Payment :", font=ctk.CTkFont(FF, FS_SM, "bold"), text_color=TEXT_SEC).pack(
          side="left", padx=(0, 6))
      self.payment_var = tk.StringVar(value="Full")
      for pval, plbl in [("Full", "Full"), ("Part", "Part Pay")]:
          PillToggle(top_inner2, text=plbl, variable=self.payment_var, value=pval).pack(side="left", padx=3)


      ctk.CTkLabel(top_inner2, text="   TDS (2%) :", font=ctk.CTkFont(FF, FS_SM, "bold"), text_color=TEXT_SEC).pack(
          side="left", padx=(8, 6))
      self.tds_var = tk.StringVar(value="No")
      for tval, tlbl in [("Yes", "Yes"), ("No", "No")]:
          PillToggle(top_inner2, text=tlbl, variable=self.tds_var, value=tval).pack(side="left", padx=3)


      ctk.CTkLabel(top_inner2, text="   Cashback (Rs) :", font=ctk.CTkFont(FF, FS_SM, "bold"),
                   text_color=TEXT_SEC).pack(side="left", padx=(8, 6))
      self.cashback_var = tk.StringVar(value="")
      ctk.CTkEntry(top_inner2, textvariable=self.cashback_var, width=80, height=28,
                   font=ctk.CTkFont(FF, FS_SM), fg_color=WHITE, border_color=BORDER,
                   border_width=1, text_color=TEXT_PRI, placeholder_text="0.00").pack(side="left")


      # --- NEW ROW 3: GLOBAL PROFORMA ---
      top_inner3 = ctk.CTkFrame(top, fg_color="transparent")
      top_inner3.pack(fill="x", padx=16, pady=(0, 12))


      ctk.CTkLabel(top_inner3, text="Global Proforma Adj? :", font=ctk.CTkFont(FF, FS_SM, "bold"),
                   text_color=TEXT_SEC).pack(side="left", padx=(0, 6))
      self.global_proforma_var = tk.StringVar(value="No")


      def on_global_proforma(*_):
          if self.global_proforma_var.get() == "Yes":
              self.global_adj_lbl.pack(side="left", padx=(8, 6))
              self.global_adj_entry.pack(side="left")
          else:
              self.global_adj_lbl.pack_forget()
              self.global_adj_entry.pack_forget()
              self.global_adj_var.set("")
          # Notify all active cards to hide/show their Upsell fields!
          for c in self.product_cards:
              c._on_receipt_change()


      for pval in ["No", "Yes"]:
          PillToggle(top_inner3, text=pval, variable=self.global_proforma_var, value=pval,
                     command=on_global_proforma).pack(side="left", padx=3)


      self.global_adj_lbl = ctk.CTkLabel(top_inner3, text="   Total Adj Amount (Rs) :",
                                         font=ctk.CTkFont(FF, FS_SM, "bold"), text_color=TEXT_SEC)
      self.global_adj_var = tk.StringVar(value="")
      self.global_adj_entry = ctk.CTkEntry(top_inner3, textvariable=self.global_adj_var, width=100, height=28,
                                           font=ctk.CTkFont(FF, FS_SM), fg_color=WHITE, border_color=BORDER,
                                           border_width=1, text_color=TEXT_PRI, placeholder_text="0.00")




      # ── Middle: scrollable cards ──────────
      cards_area = ctk.CTkScrollableFrame(
          parent,
          fg_color=BG_PAGE,
          corner_radius=0,
          scrollbar_button_color=TEAL_MID,
          scrollbar_button_hover_color=TEAL,
      )
      cards_area.grid(row=1, column=0, sticky="nsew",
                      padx=0, pady=0)
      self.cards_scroll = cards_area




      # Section header row inside scroll
      sec_row = ctk.CTkFrame(cards_area,
                              fg_color="transparent")
      sec_row.pack(fill="x", pady=(6, 6))




      ctk.CTkFrame(sec_row, fg_color=TEAL,
                   width=4, height=18,
                   corner_radius=2
                   ).pack(side="left", padx=(0, 8))
      ctk.CTkLabel(sec_row, text="Products",
                   font=ctk.CTkFont(FF, FS_LG, "bold"),
                   text_color=TEXT_PRI
                   ).pack(side="left")


      # Container for product cards
      self.cards_container = ctk.CTkFrame(
          cards_area, fg_color="transparent")
      self.cards_container.pack(fill="x", pady=2)


      # Dynamic Footer Button (Always pushed to the bottom of the cards)
      # Dynamic Footer Button (Always pushed to the bottom of the cards)
      footer_btn_frame = ctk.CTkFrame(cards_area, fg_color="transparent")
      # Changed top padding to 0 so it hugs the bottom card
      footer_btn_frame.pack(fill="x", pady=(0, 20))


      ctk.CTkButton(
          footer_btn_frame, text="  +  Add Another Deal  ",
          width=160, height=34,
          fg_color=BLUE, hover_color=BLUE_HOV,
          font=ctk.CTkFont(FF, FS_SM, "bold"),
          corner_radius=6,
          command=self._add_card,
      ).pack(side="left", padx=2)  # <--- side="left" snaps it to the extreme left!




      # ── Bottom: Verify button ─────────────
      btn_row = ctk.CTkFrame(parent,
                              fg_color="transparent")
      btn_row.grid(row=2, column=0, sticky="ew",
                   pady=(8, 0))
      ctk.CTkButton(
          btn_row,
          text="  Verify  &  Calculate  Order  ",
          height=42,
          fg_color=TEAL, hover_color=TEAL_DARK,
          font=ctk.CTkFont(FF, FS_LG, "bold"),
          corner_radius=8,
          command=self._calculate,
      ).pack(fill="x")




  # ════════════════════════════════════════
  # RIGHT PANE  — live Order Summary
  # Both vertical AND horizontal scroll.
  # ════════════════════════════════════════
   def _build_right_pane(self, parent):
      parent.columnconfigure(0, weight=1)
      parent.rowconfigure(0, weight=1)




      # Outer card frame
      outer = ctk.CTkFrame(parent, fg_color=BG_CARD,
                            corner_radius=8,
                            border_width=1,
                            border_color=BORDER)
      outer.grid(row=0, column=0, sticky="nsew")
      outer.columnconfigure(0, weight=1)
      outer.rowconfigure(2, weight=1)   # row 2 = canvas, expands




      # ── Row 0: Section title ──────────────
      title_row = ctk.CTkFrame(outer, fg_color="transparent")
      title_row.grid(row=0, column=0, columnspan=2,
                     sticky="ew", padx=14, pady=(12, 0))
      ctk.CTkFrame(title_row, fg_color=TEAL,
                   width=4, height=20, corner_radius=2
                   ).pack(side="left", padx=(0, 10))
      ctk.CTkLabel(title_row, text="Order Summary",
                   font=ctk.CTkFont(FF, FS_LG, "bold"),
                   text_color=TEXT_PRI
                   ).pack(side="left")




      # ── Row 1: Divider ────────────────────
      ctk.CTkFrame(outer, fg_color=BORDER, height=1, corner_radius=0
                   ).grid(row=1, column=0, columnspan=2,
                          sticky="ew", pady=(8, 0))




      # ── Row 2: Canvas (expands) ───────────
      canvas = tk.Canvas(outer, bg=BG_CARD,
                         highlightthickness=0, borderwidth=0)
      canvas.grid(row=2, column=0, sticky="nsew")


      # ── Row 3: Horizontal scrollbar ──
      h_sb = tk.Scrollbar(outer, orient="horizontal", command=canvas.xview)
      h_sb.grid(row=3, column=0, sticky="ew")


      # ── Column 1: Vertical scrollbar ─
      v_sb = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
      v_sb.grid(row=2, column=1, sticky="ns")




      canvas.configure(yscrollcommand=lambda f, l: self._sb_set(v_sb, f, l),
                       xscrollcommand=lambda f, l: self._sb_set(h_sb, f, l))




      # Inner frame — all summary widgets go here
      # Inner frame — all summary widgets go here
      self.summary_inner = tk.Frame(canvas, bg=BG_CARD)
      self._summary_win = canvas.create_window((0, 0), window=self.summary_inner,
                                               anchor="nw")


      self._table_min_width = 800  # Default safe minimum


      # FIXED: The resize events now check the shield to prevent background squashing!
      def _on_inner_resize(e):
          rw = max(self.summary_inner.winfo_reqwidth(), self._table_min_width)
          rh = self.summary_inner.winfo_reqheight()
          cw = canvas.winfo_width()
          canvas.configure(scrollregion=(0, 0, max(cw, rw), rh + 50))


      def _on_canvas_resize(e):
          cw = e.width
          rw = max(self.summary_inner.winfo_reqwidth(), self._table_min_width)
          rh = self.summary_inner.winfo_reqheight()
          canvas.itemconfig(self._summary_win, width=max(cw, rw))
          canvas.configure(scrollregion=(0, 0, max(cw, rw), rh + 50))


      self.summary_inner.bind("<Configure>", _on_inner_resize)
      canvas.bind("<Configure>", _on_canvas_resize)




      # Mouse-wheel vertical scroll
      # Mouse-wheel vertical scroll (Hover Logic)
      def _mw(e):
          # Only scroll if mouse is over the right pane ('outer')
          widget = canvas.winfo_containing(e.x_root, e.y_root)
          if widget and str(widget).startswith(str(outer)):
              canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")


      def _mw_lin(e):
          widget = canvas.winfo_containing(e.x_root, e.y_root)
          if widget and str(widget).startswith(str(outer)):
              canvas.yview_scroll(-1 if e.num == 4 else 1, "units")


          # Dynamic horizontal trackpad wrappers that intercept horizontal axis swipes


      def _mw_horiz(e):
          widget = canvas.winfo_containing(e.x_root, e.y_root)
          if widget and str(widget).startswith(str(outer)):
              canvas.xview_scroll(int(-1 * (e.delta / 120)), "units")


      def _mw_lin_horiz(e):
          widget = canvas.winfo_containing(e.x_root, e.y_root)
          if widget and str(widget).startswith(str(outer)):
              canvas.xview_scroll(-1 if e.num == 6 else 1, "units")


          # add="+" ensures we don't break the left pane's scroll!


      canvas.bind_all("<MouseWheel>", _mw, add="+")

      # Button-4/5/6/7 are X11/Linux mousewheel emulation; some Tk builds on
      # Windows reject them as invalid button numbers at bind time, so guard
      # each one individually rather than letting it crash app startup.
      for _seq, _handler in (("<Button-4>", _mw_lin), ("<Button-5>", _mw_lin)):
          try:
              canvas.bind_all(_seq, _handler, add="+")
          except tk.TclError:
              pass


      # FIXED: Binds horizontal swipe gestures/Shift+Scroll directly to the horizontal canvas layout tracker
      canvas.bind_all("<Shift-MouseWheel>", _mw_horiz, add="+")
      for _seq, _handler in (("<Button-6>", _mw_lin_horiz), ("<Button-7>", _mw_lin_horiz)):
          try:
              canvas.bind_all(_seq, _handler, add="+")
          except tk.TclError:
              pass




      self._summary_canvas = canvas
      self._summary_h_sb   = h_sb
      self._summary_v_sb   = v_sb
      self._summary_placeholder()


   def _sb_set(self, sb, first, last):
       """Permanently show scrollbars to prevent Canvas geometry clipping loops."""
       sb.grid()
       sb.set(first, last)




      # ── Summary placeholder ──────────────────
   def _summary_placeholder(self):
      for w in self.summary_inner.winfo_children():
          w.destroy()
      hint = ctk.CTkFrame(self.summary_inner,
                           fg_color=TEAL_LIGHT,
                           corner_radius=6)
      hint.pack(fill="x", padx=10, pady=12)
      ctk.CTkLabel(
          hint,
          text="ℹ   Select products on the left and click\n"
               "    'Verify & Calculate Order'",
          font=ctk.CTkFont(FF, FS_BASE),
          text_color=TEAL_DARK,
          justify="left",
      ).pack(pady=14, padx=16, anchor="w")




   # ── Footer ──────────────────────────────
   def _build_footer(self):
      ctk.CTkFrame(self, fg_color=BORDER,
                   height=1, corner_radius=0).pack(fill="x")
      ftr = ctk.CTkFrame(self, fg_color=WHITE,
                         corner_radius=0, height=28)
      ftr.pack(fill="x", side="bottom")
      ftr.pack_propagate(False)
      ctk.CTkLabel(
          ftr,
          text="Order Verification Tool   |   "
               "Internal Use Only   |   "
               "Powered by Google Sheets",
          font=ctk.CTkFont(FF, FS_XS),
          text_color=TEXT_HINT,
      ).pack(pady=6)




   # ── Data ────────────────────────────────
      # ── Data ────────────────────────────────
   def _sync_deal_month_values(self):
      """Refreshes the Deal Month dropdown's option list from ctx.month_index.
      The initial fetch in _build_split_body runs before any data has loaded and
      can come back empty if the Apps Script backend is slow/cold at startup --
      CTkComboBox._clicked no-ops whenever its values list is empty, which would
      otherwise leave the dropdown permanently unopenable even after a later
      successful load."""
      month_ids = [m.month_id for m in self.ctx.month_index.all_months_sorted()]
      if month_ids:
          self.deal_month_cb.configure(values=month_ids)
          if self.deal_month_var.get() not in month_ids:
              best_default = _resolve_default_deal_month(month_index=self.ctx.month_index)
              self.deal_month_var.set(best_default)

   def _load_data(self):
       self.update()  # Paint the main blank UI first
       self.show_loading("Connecting to data source...\nPlease Wait.")


       try:
           # One call builds a fresh, request-scoped PricingContext for this deal month --
           # no global mutable column-map state, no dynamic-key resolution (v2's Rate Card
           # already has one row per month).
           self.ctx = load_pricing_context(self.deal_month_var.get(), DATA_SOURCE)
           self._sync_deal_month_values()
           self.data_loaded = bool(self.ctx.catalog.list_categories())


           # --- CRITICAL FIX: Add the first deal card to the screen ---
           self._refresh_form()


       except (DataLoadError, ValidationError):
           messagebox.showerror("Error", "Could not connect to the data source. Please restart.")
       finally:
           self.hide_loading()  # Remove the popup when done




   def _reload_sheet_data(self):
      """Fetches fresh data from the data source without restarting the app."""
      self.status_var.set("⏳  Fetching latest data...")
      self.status_lbl.configure(text_color="#b2dfdb")
      self.update_idletasks()  # Force UI to show the loading message


      # Download fresh data
      try:
          self.ctx = load_pricing_context(self.deal_month_var.get(), DATA_SOURCE)
          self._sync_deal_month_values()
      except (DataLoadError, ValidationError):
          self.status_var.set("✗  Refresh failed")
          self.status_lbl.configure(text_color="#ffaaaa")
          return
      self.data_loaded = bool(self.ctx.catalog.list_categories())


      if self.data_loaded:
          self.status_var.set(f"✓  Loaded  ({self.ctx.deal_month})")
          self.status_lbl.configure(text_color="#a5f3ee")
          self._refresh_form()  # Reset the form to apply the new dropdown data
      else:
          self.status_var.set("✗  Refresh failed")
          self.status_lbl.configure(text_color="#ffaaaa")




   def _refresh_form(self):
      self.glid_var.set("")
      for c in self.product_cards:
          c.destroy()
      self.product_cards.clear()
      self.card_counter = 0
      self._summary_placeholder()
      self._add_card()




   def _on_receipt(self):
      """No-op — receipt type is now per-deal inside each ProductCard."""
      pass


   def _add_card(self):
       if not self.data_loaded:
           messagebox.showwarning(
               "No Data", "Sheet data not loaded yet.")  # <--- The missing ')' was right here!
           return


       self.card_counter += 1
       card = ProductCard(
           self.cards_container, [],
           self.card_counter, self._remove_card,
           on_change_cb=None,
           category_dump=[],  # ProductCard now reads catalog data via self.app.ctx.catalog directly
           app_instance=self,  # <--- NEW
       )
       card.pack(fill="x", pady=5)
       self.product_cards.append(card)




   def _remove_card(self, card):
      self.product_cards.remove(card)
      card.destroy()




   def _show_debug(self):
      win = ctk.CTkToplevel(self)
      win.title("Debug — v2 Data Source")
      win.geometry("520x400")
      win.configure(fg_color=WHITE)
      ctk.CTkFrame(win, fg_color=TEAL,
                   height=3, corner_radius=0).pack(fill="x")
      ctk.CTkLabel(win, text="  v2 Data Source Debug",
                   font=ctk.CTkFont(FF, FS_LG, "bold"),
                   text_color=TEXT_PRI
                   ).pack(pady=(12, 4), padx=16, anchor="w")
      ctk.CTkFrame(win, fg_color=BORDER, height=1
                   ).pack(fill="x", padx=16)
      txt = ctk.CTkTextbox(
          win, font=ctk.CTkFont("Consolas", 12),
          fg_color=BG_PAGE, text_color=TEXT_PRI,
          corner_radius=6)
      txt.pack(fill="both", expand=True,
               padx=16, pady=(8, 16))
      if not self.data_loaded or self.ctx is None:
          txt.insert("end", "No data loaded yet.")
      else:
          cat = self.ctx.catalog
          categories = cat.list_categories()
          txt.insert("end",
                      f"Data source  :  {type(DATA_SOURCE).__name__}\n"
                      f"Deal Month   :  {self.ctx.deal_month}\n\n"
                      f"Categories        :  {len(categories)}\n"
                      f"  {', '.join(categories)}\n\n")
          for c in categories:
              svcs = cat.list_services_for_category(c)
              txt.insert("end", f"  {c}: {len(svcs)} service(s)\n")
          txt.insert("end",
                      f"\nCategory Dump entries :  {len(cat.list_category_dump_names())}\n"
                      f"Service+Tenure pairs   :  {len(cat.list_service_tenure_labels())}\n"
                      "\nv2 has no per-column resolution to show (fixed schema headers,\n"
                      "no month-suffixed columns) -- unlike the old wide-sheet ColumnMap debug.")
      txt.configure(state="disabled")




   # ── Calculate ───────────────────────────
   # ── Calculate ───────────────────────────
   def _calculate(self):
      glid = self.glid_var.get().strip()
      errors = []
      self.instance_id = str(uuid.uuid4())[:8].upper()


      if not glid:
          errors.append("GLID is required")
      elif not glid.isdigit() or int(glid) <= 0:
          errors.append("GLID must be a valid whole number (no decimals or letters)")


      if not self.product_cards:
          errors.append("Add at least one deal")


      # Fetch Global Financial Settings
      global_payment = getattr(self, "payment_var", tk.StringVar(value="Full")).get()
      global_tds = getattr(self, "tds_var", tk.StringVar(value="No")).get()
      cb_str = getattr(self, "cashback_var", tk.StringVar(value="")).get().strip()


      global_cb = 0.0
      if cb_str:
          try:
              global_cb = float(cb_str.replace(",", ""))
              if global_cb < 0: errors.append("Cashback cannot be negative.")
          except ValueError:
              errors.append("Cashback must be a valid number.")


      # NEW: Fetch Global Proforma Adj
      global_proforma = getattr(self, "global_proforma_var", tk.StringVar(value="No")).get()
      global_adj_amt = 0.0
      if global_proforma == "Yes":
          adj_str = getattr(self, "global_adj_var", tk.StringVar(value="")).get().strip()
          if not adj_str:
              errors.append("Global Proforma Adj Amount is required.")
          else:
              try:
                  global_adj_amt = float(adj_str.replace(",", ""))
                  if global_adj_amt < 0: errors.append("Proforma Adj Amount cannot be negative.")
              except ValueError:
                  errors.append("Proforma Adj Amount must be a valid number.")


      # Per-card field validation (category/product/tenure/receipt-type/cat-name/
      # LDP/MYR-flag/upsell-fields) now lives in the engine's validate_order,
      # so it stays in lockstep with price_order's own pricing rules.
      deal_inputs = [c.to_deal_input() for c in self.product_cards]
      errors.extend(_engine_validate_order(self.ctx.catalog, deal_inputs, self.ctx.deal_month, global_proforma))


      if errors:
          messagebox.showerror("Required Fields Missing", "\n".join(f"  •  {e}" for e in errors))
          return


      # Combo selection, IM Star/Preferred waterfall, and payment/tax/cashback math
      # all live in ovp_engine.pricing.order.price_order (a faithful extraction of this
      # method's old body, now against the v2 normalized schema).
      try:
          order = _engine_price_order(
              self.ctx, glid, deal_inputs,
              payment_type=global_payment, tds=(global_tds == "Yes"), cashback=global_cb,
              global_proforma=global_proforma, global_proforma_adj=global_adj_amt,
              active_star_count=getattr(self, "active_sl_var", tk.StringVar(value="0")).get(),
              active_pref_count=getattr(self, "active_pref_var", tk.StringVar(value="0")).get(),
          )
      except ValueError as e:  # ValidationError subclasses ValueError
          messagebox.showerror("Required Fields Missing", "\n".join(f"  •  {er}" for er in str(e).split("\n")))
          return


      # 1. Quietly log the data (no-op today -- see _log_order_to_sheet)
      self._log_order_to_sheet(order["glid"], order["receipt_date"], order["rows"])


      # 2. Render the visual summary for the user
      self._render_summary(order["glid"], order["rows"])


   def _log_order_to_sheet(self, glid, receipt_date, rows):
      """Sends the verified order data to the audit log. v2 hasn't been published as a live
      Google Sheet yet (LOG_BASE_URL is None), so this is a deliberate no-op with a clear status
      message until a real Apps Script deployment URL is set at the top of this file."""
      if LOG_BASE_URL is None:
          self.status_var.set(f"ℹ  GLID {glid} priced (v2 audit logging not connected yet)")
          return

      self.status_var.set("⏳  Logging data to sheet...")
      self.update_idletasks()  # Force UI update


      payload = _engine_build_log_payload(
          self.user_name, self.instance_id, glid, receipt_date, rows,
          self.active_sl_var.get(), self.active_pref_var.get(),
      )


      # --- STEP 4: LOADING SCREEN ADDED HERE ---
      self.show_loading("Saving logs...\nPlease Wait")
      try:
          _engine_log_order(LOG_BASE_URL, payload)
          self.hide_loading()  # <--- Removes popup when done downloading
          # Silently update the status bar in the top right
          self.status_var.set(f"✓  GLID {glid} Logged Successfully")


      except RuntimeError as e:
          self.hide_loading()  # <--- Removes popup when done downloading
          messagebox.showerror("Logging Failed",
                               f"Logs couldn't be printed in Google Sheet. Please re-calculate.\nError: {e}")
          self.status_var.set("✗  Logging failed")


      except Exception as e:
          self.hide_loading()  # <--- Removes popup if internet crashes
          messagebox.showerror("Connection Error",
                               "Logs couldn't be printed in Google Sheet. Please re-calculate.")
          self.status_var.set("✗  Connection failed")




   # ── Render Summary (right pane) ──────────
   def _render_summary(self, glid, rows):
      for w in self.summary_inner.winfo_children():
          w.destroy()




      total_mrp = sum(r["price"] for r in rows)
      total_map = sum(r["map"]   for r in rows)




      # ── Info strip ───────────────────────────────
      info = ctk.CTkFrame(self.summary_inner,
                           fg_color=TEAL_LIGHT,
                           corner_radius=6)
      info.pack(fill="x", padx=8, pady=(8, 6), expand=False)
      info_row = ctk.CTkFrame(info, fg_color="transparent")
      info_row.pack(fill="x", padx=14, pady=8)




      def chip(lbl, val, vc=TEXT_PRI):
          ctk.CTkLabel(info_row, text=f"{lbl} ",
                       font=ctk.CTkFont(FF, FS_SM),
                       text_color=TEXT_SEC).pack(side="left")
          ctk.CTkLabel(info_row, text=val,
                       font=ctk.CTkFont(FF, FS_MED, "bold"),
                       text_color=vc).pack(side="left")
          ctk.CTkLabel(info_row, text="   |   ",
                       font=ctk.CTkFont(FF, FS_SM),
                       text_color=TEAL_MID).pack(side="left")




      chip("GLID:", glid, TEAL_DARK)
      # Receipt type is per-deal; shown in the table




      # ── Column pixel widths ──────────────────────────────────────────
      COL_NUM     = 28
      COL_RECEIPT = 76
      COL_TENURE  = 62
      COL_PAYMENT = 64
      COL_LDP     = 88    # only for Renewal
      COL_CATVAL  = 80    # Category Value (STAR/LEADER/VE only)
      COL_CATDIST = 80    # Cat/Dist
      COL_PKG     = 80    # Package
      COL_PRICE   = 84
      COL_MAP     = 84
      COL_INFO    = 26
      COL_ACCENT  = 3




      # Conditional columns
      show_ldp    = any(r.get("receipt_type","") == "Renewal" for r in rows)
      show_catval = any(r.get("cat_value","")    for r in rows)
      show_catdist= any(r.get("cat_dist","")     for r in rows)
      show_pkg    = any(r.get("package","")      for r in rows)




      # ── Build table frame ────────────────────────────────────────────
      tbl_outer = ctk.CTkFrame(self.summary_inner,
                                fg_color=BORDER,
                                corner_radius=6)
      tbl_outer.pack(anchor="w", padx=8, pady=(0, 8))
      tbl = ctk.CTkFrame(tbl_outer, fg_color=BG_CARD,
                          corner_radius=5)
      tbl.pack(padx=1, pady=1)




      # ── Column widths ────────────────────────────────────────────────
      # Fixed px per column — same for header AND every data row.
      # Product col wraps to 2 lines; all other cols are single-line.
      COL_PRODUCT = 170    # wraps long names to max 2 lines




      def build_col_widths():
          cw = [COL_ACCENT, COL_NUM, COL_PRODUCT,
                COL_RECEIPT, COL_TENURE, COL_PAYMENT]
          if show_ldp:    cw.append(COL_LDP)
          if show_catval: cw.append(COL_CATVAL)
          if show_catdist:cw.append(COL_CATDIST)
          if show_pkg:    cw.append(COL_PKG)
          cw += [COL_PRICE, COL_MAP, COL_INFO]
          return cw




      col_widths  = build_col_widths()
      HDR_FONT    = (FF, FS_SM, "bold")
      DATA_FONT   = (FF, FS_SM)




      # ── Shared row builder — grid-based, auto-height ─────────────────
      def make_row_grid(parent, bg, cells, is_header=False):
          """
          Build one table row using grid() columns.
          Each cell is (text, col_w, anchor, fg, font, wrap, note).
          wrap=True enables wraplength on the label (for product col).
          note = tooltip string (or "" for none).
          Row height is automatic — driven by tallest cell content.
          """
          outer = tk.Frame(parent, bg=bg)
          outer.pack(anchor="w")




          # Left accent stripe (always col 0)
          stripe_color = TEAL_DARK if is_header else TEAL
          tk.Frame(outer, bg=stripe_color, width=COL_ACCENT
                   ).grid(row=0, column=0, sticky="ns",
                          rowspan=1)




          for ci, (text, col_w, anc, fg, fnt, wrap, note) in enumerate(cells, start=1):
              pad_x = (4, 4)
              kw = dict(
                  text=text, fg=fg, bg=bg, font=fnt,
                  anchor=anc, justify="left" if anc == "w" else "right",
                  padx=4, pady=5,
              )
              if wrap:
                  kw["wraplength"] = col_w - 8




              lbl = tk.Label(outer, **kw)
              lbl.grid(row=0, column=ci, sticky="nsew",
                       ipadx=0, ipady=1)
              outer.columnconfigure(ci, minsize=col_w, weight=0)




              if note:
                  _attach_tooltip(lbl, note, bg="#fffbe6")




          return outer




      # ── HEADER ROW ───────────────────────────────────────────────────
      h_cells = [
          ("#",                COL_NUM,     "center", WHITE, HDR_FONT, False, ""),
          ("Product / Service",COL_PRODUCT, "w",      WHITE, HDR_FONT, False, ""),
          ("Receipt",          COL_RECEIPT, "center", WHITE, HDR_FONT, False, ""),
          ("Tenure",           COL_TENURE,  "center", WHITE, HDR_FONT, False, ""),
          ("Payment",          COL_PAYMENT, "center", WHITE, HDR_FONT, False, ""),
      ]
      if show_ldp:     h_cells.append(("Last Deal (Rs)", COL_LDP,     "e",      WHITE, HDR_FONT, False, ""))
      if show_catval:  h_cells.append(("Cat Value",      COL_CATVAL,  "center", WHITE, HDR_FONT, False, ""))
      if show_catdist: h_cells.append(("Cat/Dist",       COL_CATDIST, "center", WHITE, HDR_FONT, False, ""))
      if show_pkg:     h_cells.append(("Package",        COL_PKG,     "center", WHITE, HDR_FONT, False, ""))
      h_cells.append(("Price (Rs)", COL_PRICE, "e", WHITE, HDR_FONT, False, ""))
      h_cells.append(("MAP (Rs)",   COL_MAP,   "e", WHITE, HDR_FONT, False, ""))
      h_cells.append(("ⓘ",          COL_INFO,  "center", WHITE, HDR_FONT, False, ""))




      hdr_row = make_row_grid(tbl, TEAL, h_cells, is_header=True)




      # ── DATA ROWS ────────────────────────────────────────────────────
      for i, r in enumerate(rows):
          bg    = BG_CARD if i % 2 == 0 else ROW_ALT
          mrp   = r["price"]
          map_v = r["map"]
          ptype = r.get("payment_type", "") or "—"
          ldp_s = r["ldp"] if r["ldp"] else "—"
          note  = r.get("note", "")




          if map_v < mrp - 0.01:
              map_clr = GREEN_OK
          elif map_v > mrp + 0.01:
              map_clr = RED
          else:
              map_clr = BLUE




          MAP_FONT = (FF, FS_SM, "bold")


          receipt_s = r.get("receipt_type", "") or "—"
          cat_val_s = r.get("cat_value", "") or "—"
          cat_dist_s = r.get("cat_dist", "") or "—"
          pkg_s = r.get("package", "") or "—"


          # --- PREVENT LDP COLUMN SPILLAGE ---
          ldp_display = ldp_s
          ldp_tip = ""
          if receipt_s == "Upsell" and ldp_s != "—":
              ldp_display = "Data ⓘ"
              ldp_tip = ldp_s


          d_cells = [
              (str(i + 1), COL_NUM, "center", TEAL_DARK, DATA_FONT, False, ""),
              (r["service"], COL_PRODUCT, "w", TEXT_PRI, DATA_FONT, True, ""),
              (receipt_s, COL_RECEIPT, "center", TEAL_DARK, DATA_FONT, False, ""),
              (r["tenure"], COL_TENURE, "center", TEXT_SEC, DATA_FONT, False, ""),
              (ptype, COL_PAYMENT, "center", TEAL_DARK, DATA_FONT, False, ""),
          ]
          if show_ldp:     d_cells.append(
              (ldp_display, COL_LDP, "center" if ldp_tip else "e", TEXT_SEC, DATA_FONT, False, ldp_tip))
          if show_catval:  d_cells.append((cat_val_s, COL_CATVAL,  "center", BLUE,     DATA_FONT, False, ""))
          if show_catdist: d_cells.append((cat_dist_s,COL_CATDIST, "center", TEXT_SEC, DATA_FONT, False, ""))
          if show_pkg:     d_cells.append((pkg_s,     COL_PKG,     "center", TEXT_SEC, DATA_FONT, False, ""))
          d_cells.append((f"{mrp:,.0f}",   COL_PRICE, "e", BLUE,    DATA_FONT, False, ""))
          d_cells.append((f"{map_v:,.0f}", COL_MAP,   "e", map_clr, MAP_FONT,  False, ""))
          info_text = "ⓘ" if note else ""
          info_fg   = TEAL if note else bg
          d_cells.append((info_text, COL_INFO, "center", info_fg, (FF, FS_SM, "bold"), False, note))




          make_row_grid(tbl, bg, d_cells)




          # Alternating row separator
          tk.Frame(tbl, bg=BORDER, height=1).pack(anchor="w", fill="x")




      # ── Separator before total ────────────────────────────────────────
      tk.Frame(tbl, bg=BORDER, height=1).pack(anchor="w", fill="x")




      # ── Total row ────────────────────────────────────────────────────
      # Built manually using the SAME col_widths list as every other row.
      # Each cell placed at exact pixel x = cumulative sum of preceding
      # column widths — guaranteed to align with header + data rows.
      TOT_H = 36   # row height px




      total_row_w = sum(col_widths)
      tot_frame = tk.Frame(tbl, bg=ORANGE_LT,
                           width=total_row_w, height=TOT_H)
      tot_frame.pack(anchor="w")
      tot_frame.pack_propagate(False)




      # col_widths = [COL_ACCENT, COL_NUM, COL_PRODUCT, COL_RECEIPT,
      #               COL_TENURE, COL_PAYMENT, (optional)...,
      #               COL_PRICE, COL_MAP, COL_INFO]
      # We want:
      #   x=0           → orange accent stripe (COL_ACCENT wide)
      #   x after accent → blank cells for all cols up to (not including) COL_PRICE
      #   "TOTAL PRICE (MRP)" label right-aligned across those blank cells
      #   COL_PRICE col → orange badge
      #   COL_MAP   col → teal badge
      #   COL_INFO  col → blank




      # Compute pixel positions for every column
      x = 0
      col_x = []   # x start of each col_widths entry
      for w in col_widths:
          col_x.append(x)
          x += w
      # Left accent stripe
      tk.Frame(tot_frame, bg=TEAL, width=COL_ACCENT
               ).place(x=col_x[0], y=0,
                       width=COL_ACCENT, relheight=1.0)




      # "TOTAL PRICE (MRP)" label — spans from after accent to before Price
      # col_widths: [accent, num, product, receipt, tenure, payment,
      #              (ldp?), (catval?), (catdist?), (pkg?), price, map, info]
      # Price is at index -3, MAP at -2, INFO at -1
      price_col_idx = len(col_widths) - 3
      label_x_start = col_x[1]                    # after accent
      label_x_end   = col_x[price_col_idx]         # up to Price col
      label_w       = label_x_end - label_x_start




      tk.Label(tot_frame,
               text="TOTAL PRICE (MRP)",
               font=(FF, FS_SM, "bold"),
               fg=TEXT_SEC, bg=ORANGE_LT,
               anchor="e"
               ).place(x=label_x_start, y=0,
                       width=label_w, relheight=1.0)




      # Price badge (ORANGE) — under COL_PRICE column
      px = col_x[price_col_idx]
      pw = col_widths[price_col_idx]
      tk.Label(tot_frame,
               text=f"{total_mrp:,.0f}",
               font=(FF, FS_SM, "bold"),
               fg=WHITE, bg=ORANGE,
               anchor="e", padx=6
               ).place(x=px, y=2,
                       width=pw, height=TOT_H - 4)




      # MAP badge (TEAL) — under COL_MAP column
      map_col_idx = len(col_widths) - 2
      mx = col_x[map_col_idx]
      mw = col_widths[map_col_idx]
      tk.Label(tot_frame,
               text=f"{total_map:,.0f}",
               font=(FF, FS_SM, "bold"),
               fg=WHITE, bg=TEAL,
               anchor="e", padx=6
               ).place(x=mx, y=2,
                       width=mw, height=TOT_H - 4)


      # Blank info cell
      info_col_idx = len(col_widths) - 1
      tk.Frame(tot_frame, bg=ORANGE_LT
               ).place(x=col_x[info_col_idx], y=0,
                       width=col_widths[info_col_idx], relheight=1.0)


      # ── Engine Calculation Notes Section ─────────────────────────────
      notes_hdr = ctk.CTkFrame(self.summary_inner, fg_color="transparent")
      notes_hdr.pack(fill="x", padx=8, pady=(12, 4))


      ctk.CTkFrame(notes_hdr, fg_color=BLUE, width=4, height=18, corner_radius=2).pack(side="left", padx=(0, 8))
      ctk.CTkLabel(notes_hdr, text="Engine Calculation Notes", font=ctk.CTkFont(FF, FS_MED, "bold"),
                   text_color=BLUE).pack(side="left")


      # Clipboard Action logic handling the updated 4-part hyphen array structure
      def copy_all_notes():
          note_items = []
          for r in rows:
              cd_val = r.get("cat_dist", "").strip() or "—"
              item_text = f"{r['service']}  -  {cd_val}  -  {r['tenure']}  -  {r['note']}  -  Rs {r['map']:,.0f}"
              note_items.append(item_text)


          # Join items with a double newline spacing
          notes_text = "\n\n".join(note_items)


          # Append TOTAL ORDER MAP exactly once at the absolute bottom
          notes_text += f"\n\nTOTAL ORDER MAP  -  Rs {total_map:,.0f}"


          self.clipboard_clear()
          self.clipboard_append(notes_text.strip())
          messagebox.showinfo("Copied", "All calculation notes copied to clipboard!")


      ctk.CTkButton(
          notes_hdr, text="📋 Copy All Notes",
          width=110, height=22,
          font=ctk.CTkFont(FF, FS_XS, "bold"),
          fg_color=BLUE, hover_color=BLUE_HOV,
          corner_radius=4,
          command=copy_all_notes
      ).pack(side="left", padx=2)


      # Card container rendering the multi-variable line display
      notes_card = ctk.CTkFrame(self.summary_inner, fg_color="#f8f9fa", border_width=1, border_color=BORDER,
                                corner_radius=8)
      notes_card.pack(fill="x", padx=8, pady=(0, 10))


      for idx, r in enumerate(rows):
          row_item = ctk.CTkFrame(notes_card, fg_color="transparent")
          row_item.pack(fill="x", padx=12, pady=6)


          # Extracts Cat/Dist value safely, falling back to a clean dash if empty
          cd_val = r.get("cat_dist", "").strip() or "—"
          full_note_str = f"{r['service']}  -  {cd_val}  -  {r['tenure']}  -  {r['note']}  -  Rs {r['map']:,.0f}"
          lbl_calc = tk.Label(row_item, text=full_note_str, font=(FF, FS_SM), fg=TEAL_DARK, bg="#f8f9fa", anchor="w",
                              justify="left", wraplength=680)
          lbl_calc.pack(side="left", fill="x", expand=True)


          if idx < len(rows) - 1:
              tk.Frame(notes_card, bg=BORDER, height=1).pack(fill="x", padx=10)
      # Adds a solid separator line and a distinct Total MAP row ONCE at the absolute bottom of the container
      tk.Frame(notes_card, bg=BORDER, height=2).pack(fill="x")
      total_item = ctk.CTkFrame(notes_card, fg_color=ORANGE_LT, corner_radius=0)
      total_item.pack(fill="x")


      tk.Label(
          total_item,
          text=f"TOTAL ORDER MAP  -  Rs {total_map:,.0f}",
          font=(FF, FS_SM, "bold"),
          fg=ORANGE_HOV, bg=ORANGE_LT,
          anchor="w", justify="left"
      ).pack(side="left", padx=12, pady=6)


      # ── Remarks section — green curved cards ─────────────────────────




      # ── Remarks section — green curved cards ─────────────────────────
      # Collect all non-empty remarks across all rows, deduplicated,
      # labelled with Deal number and product name.
      GREEN_BORDER  = "#27ae60"
      GREEN_BG      = "#eafaf1"
      GREEN_TITLE   = "#1e8449"
      GREEN_TEXT    = "#1c2b36"




      # Build list of (deal_num, service, r1, r2) with any remark present
      # Build list of (deal_num, service, r1, r2, r3) with any remark present
      remark_items = []
      for i, r in enumerate(rows):
          r1 = r.get("remarks1", "").strip()
          r2 = r.get("remarks2", "").strip()
          r3 = r.get("remarks3", "").strip()
          if r1 or r2 or r3:
              remark_items.append((i + 1, r["service"], r1, r2, r3))




      if remark_items:
          # Section header
          rem_hdr = ctk.CTkFrame(self.summary_inner,
                                 fg_color="transparent")
          rem_hdr.pack(fill="x", padx=8, pady=(8, 4))
          ctk.CTkFrame(rem_hdr, fg_color=GREEN_BORDER,
                       width=4, height=18,
                       corner_radius=2
                       ).pack(side="left", padx=(0, 8))
          ctk.CTkLabel(rem_hdr,
                       text="Product Remarks",
                       font=ctk.CTkFont(FF, FS_MED, "bold"),
                       text_color=GREEN_TITLE
                       ).pack(side="left")




          for deal_num, svc_name, r1, r2, r3 in remark_items:  # <--- NEW unpack
              # Outer green border card
              card_outer = ctk.CTkFrame(
                  self.summary_inner,
                  fg_color=GREEN_BORDER,
                  corner_radius=8,
              )
              card_outer.pack(fill="x", padx=8, pady=(0, 6))




              # Inner white-ish background
              card_inner = ctk.CTkFrame(
                  card_outer,
                  fg_color=GREEN_BG,
                  corner_radius=7,
              )
              card_inner.pack(fill="x", padx=2, pady=2)




              # Deal + product label (title row)
              title_row = ctk.CTkFrame(card_inner,
                                       fg_color="transparent")
              title_row.pack(fill="x", padx=12, pady=(8, 2))




              ctk.CTkLabel(
                  title_row,
                  text=f"Deal {deal_num}",
                  font=ctk.CTkFont(FF, FS_SM, "bold"),
                  fg_color=GREEN_BORDER,
                  text_color=WHITE,
                  corner_radius=4,
                  width=48, height=20,
              ).pack(side="left", padx=(0, 8))




              ctk.CTkLabel(
                  title_row,
                  text=svc_name,
                  font=ctk.CTkFont(FF, FS_SM, "bold"),
                  text_color=GREEN_TITLE,
              ).pack(side="left")




              # Remarks text
              body = ctk.CTkFrame(card_inner,
                                  fg_color="transparent")
              body.pack(fill="x", padx=12, pady=(2, 8))




              if r1:
                  row_r1 = ctk.CTkFrame(body,
                                        fg_color="transparent")
                  row_r1.pack(fill="x", pady=1)
                  ctk.CTkLabel(row_r1,
                               text="●",
                               font=ctk.CTkFont(FF, FS_XS),
                               text_color=GREEN_BORDER,
                               width=14
                               ).pack(side="left", padx=(0, 6))
                  ctk.CTkLabel(row_r1,
                               text=r1,
                               font=ctk.CTkFont(FF, FS_SM),
                               text_color=GREEN_TEXT,
                               wraplength=340,
                               anchor="w",
                               justify="left",
                               ).pack(side="left", fill="x",
                                      expand=True)




              if r2:
                  row_r2 = ctk.CTkFrame(body,
                                        fg_color="transparent")
                  row_r2.pack(fill="x", pady=1)
                  ctk.CTkLabel(row_r2,
                               text="●",
                               font=ctk.CTkFont(FF, FS_XS),
                               text_color=GREEN_BORDER,
                               width=14
                               ).pack(side="left", padx=(0, 6))
                  ctk.CTkLabel(row_r2,
                               text=r2,
                               font=ctk.CTkFont(FF, FS_SM),
                               text_color=GREEN_TEXT,
                               wraplength=340,
                               anchor="w",
                               justify="left",
                               ).pack(side="left", fill="x",
                                      expand=True)




              if r3:  # <--- NEW UI BLOCK FOR REMARKS 3
                  row_r3 = ctk.CTkFrame(body,
                                        fg_color="transparent")
                  row_r3.pack(fill="x", pady=1)
                  ctk.CTkLabel(row_r3,
                               text="●",
                               font=ctk.CTkFont(FF, FS_XS),
                               text_color=GREEN_BORDER,
                               width=14
                               ).pack(side="left", padx=(0, 6))
                  ctk.CTkLabel(row_r3,
                               text=r3,
                               font=ctk.CTkFont(FF, FS_SM),
                               text_color=GREEN_TEXT,
                               wraplength=340,
                               anchor="w",
                               justify="left",
                               ).pack(side="left", fill="x",
                                      expand=True)




      # ── FORCE CANVAS LAYOUT REFRESH ──
      # 1. Calculate the true mathematical minimum width of the table
      self._table_min_width = sum(col_widths) + 50


      # Force Tkinter to draw the table in memory first
      self.summary_inner.update_idletasks()


      # 2. Measure the requested size
      cw = self._summary_canvas.winfo_width()
      rw = max(self.summary_inner.winfo_reqwidth(), self._table_min_width)
      rh = self.summary_inner.winfo_reqheight()


      # 3. Force the canvas window to stretch to that full width
      if hasattr(self, "_summary_win"):
          self._summary_canvas.itemconfig(self._summary_win, width=max(cw, rw))


      # === THE MISSING MAGIC LINE ===
      # Force Tkinter to actually perform the stretch we just commanded before moving on!
      self._summary_canvas.update_idletasks()


      # 4. Lock the scrollbar to the newly stretched dimensions
      self._summary_canvas.configure(scrollregion=(0, 0, max(cw, rw), rh + 50))








# ─────────────────────────────────────────────
# FORGOT PASSWORD WINDOW
# ─────────────────────────────────────────────
class ForgotPasswordWindow(ctk.CTkToplevel):
  def __init__(self, master, credentials):
      super().__init__(master)
      self.credentials = credentials
      self.title("Forgot Password")
      self.geometry("420x280")
      self.configure(fg_color=WHITE)
      self.resizable(False, False)
      self.grab_set()           # modal
      self.lift()
      self._build()




  def _build(self):
      # Header
      ctk.CTkFrame(self, fg_color=TEAL,
                   height=4, corner_radius=0).pack(fill="x")
      ctk.CTkLabel(self,
                   text="Forgot Password",
                   font=ctk.CTkFont(FF, 16, "bold"),
                   text_color=TEAL_DARK
                   ).pack(pady=(20, 4))
      ctk.CTkLabel(self,
                   text="Enter your registered Email ID to see your password",
                   font=ctk.CTkFont(FF, 11),
                   text_color=TEXT_SEC
                   ).pack(pady=(0, 16))




      # Email entry
      form = ctk.CTkFrame(self, fg_color="transparent")
      form.pack(padx=36, fill="x")




      ctk.CTkLabel(form, text="Email ID",
                   font=ctk.CTkFont(FF, 11, "bold"),
                   text_color=TEAL_DARK, anchor="w"
                   ).pack(anchor="w", pady=(0, 4))




      self.email_var = tk.StringVar()
      ctk.CTkEntry(form,
                   textvariable=self.email_var,
                   width=340, height=36,
                   font=ctk.CTkFont(FF, 12),
                   placeholder_text="Enter your email address...",
                   fg_color=WHITE, border_color=BORDER,
                   border_width=1, text_color=TEXT_PRI
                   ).pack(fill="x", pady=(0, 6))




      # Result label (shown after lookup)
      self.result_var = tk.StringVar(value="")
      self.result_lbl = ctk.CTkLabel(form,
                                      textvariable=self.result_var,
                                      font=ctk.CTkFont(FF, 11),
                                      text_color=GREEN_OK,
                                      wraplength=340,
                                      justify="left")
      self.result_lbl.pack(anchor="w", pady=(0, 8))




      # Buttons
      btn_row = ctk.CTkFrame(self, fg_color="transparent")
      btn_row.pack(pady=(4, 0))




      ctk.CTkButton(btn_row, text="Find my Password",
                    width=160, height=36,
                    fg_color=TEAL, hover_color=TEAL_DARK,
                    font=ctk.CTkFont(FF, 12, "bold"),
                    corner_radius=6,
                    command=self._lookup
                    ).pack(side="left", padx=6)




      ctk.CTkButton(btn_row, text="Close",
                    width=90, height=36,
                    fg_color=BORDER, hover_color=BORDER_MED,
                    text_color=TEXT_PRI,
                    font=ctk.CTkFont(FF, 11),
                    corner_radius=6,
                    command=self.destroy
                    ).pack(side="left", padx=6)




  def _lookup(self):
      # Note: unreachable from any live UI path today (no button binds to
      # LoginWindow._forgot_password) -- same as in the v1 GUI this was copied from.
      email = self.email_var.get().strip()
      if not email:
          self.result_var.set("⚠  Please enter your email address.")
          self.result_lbl.configure(text_color=ORANGE)
          return
      row = _lookup_credential_row_by_email(email)
      if row:
          # v2 stores password_hash (bcrypt, one-way) -- unlike v1's recoverable plaintext
          # Password column, there is nothing to display here by design.
          self.result_var.set("ℹ  Passwords are hashed in v2 and can't be recovered here. "
                               "Ask an admin to reset your credentials.")
          self.result_lbl.configure(text_color=TEAL_DARK)
      else:
          self.result_var.set("✗  Email not found. Please check and try again.")
          self.result_lbl.configure(text_color=RED)








# ─────────────────────────────────────────────
# LOGIN WINDOW
# ─────────────────────────────────────────────
class LoginWindow(ctk.CTk):
  """
  Standalone login window shown before the main app.
  On successful login, destroys itself and launches App().
  """
  def __init__(self):
      super().__init__()
      self.title("Order Verification Tool — Login")
      self.geometry("500x560")
      self.configure(fg_color=BG_PAGE)
      self.resizable(False, False)




      # Centre the login window on screen
      self.after(10, self._centre)




      self.credentials = []
      self._build()
      self.after(200, self._load_credentials)




  def _centre(self):
      self.update_idletasks()
      sw = self.winfo_screenwidth()
      sh = self.winfo_screenheight()
      x  = (sw - 500) // 2
      y  = (sh - 560) // 2
      self.geometry(f"500x560+{x}+{y}")




  def _build(self):
      # ── Top teal accent bar ──────────────
      ctk.CTkFrame(self, fg_color=TEAL,
                   height=5, corner_radius=0).pack(fill="x")




      # ── Logo / branding block ─────────────
      brand = ctk.CTkFrame(self, fg_color=TEAL,
                            corner_radius=0, height=100)
      brand.pack(fill="x")
      brand.pack_propagate(False)




      logo_bg = ctk.CTkFrame(brand, fg_color=WHITE,
                             corner_radius=6,
                             width=90, height=40)
      logo_bg.pack(pady=(22, 4))
      logo_bg.pack_propagate(False)
      li = ctk.CTkFrame(logo_bg, fg_color="transparent")
      li.place(relx=0.5, rely=0.5, anchor="center")
      ctk.CTkLabel(li, text="IM",
                   font=ctk.CTkFont(FF, 16, "bold"),
                   text_color=TEAL).pack(side="left")
      ctk.CTkLabel(li, text="art",
                   font=ctk.CTkFont(FF, 16),
                   text_color=TEXT_PRI).pack(side="left")




      # ── Card ─────────────────────────────
      card_outer = ctk.CTkFrame(self, fg_color=BORDER,
                                 corner_radius=12)
      card_outer.pack(fill="x", padx=40, pady=(0, 0))
      card = ctk.CTkFrame(card_outer, fg_color=WHITE,
                           corner_radius=11)
      card.pack(fill="x", padx=1, pady=1)




      ctk.CTkLabel(card, text="Sign In",
                   font=ctk.CTkFont(FF, 20, "bold"),
                   text_color=TEAL_DARK
                   ).pack(pady=(24, 2))
      ctk.CTkLabel(card,
                   text="Order Verification Tool",
                   font=ctk.CTkFont(FF, 11),
                   text_color=TEXT_SEC
                   ).pack(pady=(0, 20))




      form = ctk.CTkFrame(card, fg_color="transparent")
      form.pack(padx=32, fill="x")




      # Email
      ctk.CTkLabel(form, text="Email ID",
                   font=ctk.CTkFont(FF, 12, "bold"),
                   text_color=TEAL_DARK, anchor="w"
                   ).pack(anchor="w", pady=(0, 4))
      self.user_var = tk.StringVar()
      self.user_entry = ctk.CTkEntry(
          form,
          textvariable=self.user_var,
          width=400, height=40,
          font=ctk.CTkFont(FF, 13),
          placeholder_text="Enter your email address...",
          fg_color=WHITE, border_color=BORDER,
          border_width=1, text_color=TEXT_PRI)
      self.user_entry.pack(fill="x", pady=(0, 14))




      # Password
      ctk.CTkLabel(form, text="Password",
                   font=ctk.CTkFont(FF, 12, "bold"),
                   text_color=TEAL_DARK, anchor="w"
                   ).pack(anchor="w", pady=(0, 4))
      self.pass_var = tk.StringVar()
      self.pass_entry = ctk.CTkEntry(
          form,
          textvariable=self.pass_var,
          width=400, height=40,
          font=ctk.CTkFont(FF, 13),
          placeholder_text="Enter your password...",
          fg_color=WHITE, border_color=BORDER,
          border_width=1, text_color=TEXT_PRI,
          show="●")
      self.pass_entry.pack(fill="x", pady=(0, 6))




      # Show / Hide password toggle
      self.show_pwd = tk.BooleanVar(value=False)
      ctk.CTkCheckBox(form,
                      text="Show password",
                      variable=self.show_pwd,
                      font=ctk.CTkFont(FF, 11),
                      text_color=TEXT_SEC,
                      fg_color=TEAL,
                      hover_color=TEAL_DARK,
                      command=self._toggle_pwd
                      ).pack(anchor="w", pady=(0, 4))




      # Error message label
      self.err_var = tk.StringVar(value="")
      ctk.CTkLabel(form,
                   textvariable=self.err_var,
                   font=ctk.CTkFont(FF, 11),
                   text_color=RED,
                   wraplength=400,
                   justify="left"
                   ).pack(anchor="w", pady=(0, 10))




      # Login button
      self.login_btn = ctk.CTkButton(
          form,
          text="Sign In",
          height=42,
          fg_color=TEAL, hover_color=TEAL_DARK,
          font=ctk.CTkFont(FF, 14, "bold"),
          corner_radius=8,
          command=self._attempt_login)
      self.login_btn.pack(fill="x", pady=(0, 12))




      # Status indicator
      self.status_var = tk.StringVar(value="⏳  Loading credentials...")
      ctk.CTkLabel(self,
                   textvariable=self.status_var,
                   font=ctk.CTkFont(FF, 10),
                   text_color=TEXT_HINT
                   ).pack(pady=(10, 0))




      # Debug credentials button (small, discreet)
      dbg = ctk.CTkLabel(self,
                          text="🔎 Diagnose connection",
                          font=ctk.CTkFont(FF, 10),
                          text_color=TEAL_MID,
                          cursor="hand2")
      dbg.pack(pady=(2, 0))
      dbg.bind("<Button-1>", lambda _: self._diagnose())




      # Footer
      ctk.CTkLabel(self,
                   text="Internal Use Only  |  Order Verification Tool",
                   font=ctk.CTkFont(FF, 9),
                   text_color=TEXT_HINT
                   ).pack(side="bottom", pady=10)




      # Bind Enter key to login
      self.bind("<Return>", lambda _: self._attempt_login())
      self.user_entry.focus()




  def _toggle_pwd(self):
      self.pass_entry.configure(
          show="" if self.show_pwd.get() else "●")




  def _load_credentials(self):
      try:
          self.credentials = DATA_SOURCE.get_rows(tables.CREDENTIALS)
      except DataLoadError:
          self.credentials = []
      # v2's Credentials tab is currently an empty placeholder (no real bcrypt-hashed rows
      # migrated yet) -- so a nonzero row count here does NOT mean login will succeed, just
      # that the tab loaded. Login always fails today until real credentials are populated.
      if self.credentials:
          self.status_var.set(
              f"✓  Connected  —  {len(self.credentials)} row(s) in v2 Credentials")
      else:
          self.status_var.set(
              "⚠  Could not load credentials — check connection")




  def _attempt_login(self):
      username = self.user_var.get().strip()
      password = self.pass_var.get().strip()




      if not username:
          self.err_var.set("⚠  Please enter your Email ID.")
          self.user_entry.focus()
          return
      if not password:
          self.err_var.set("⚠  Please enter your Password.")
          self.pass_entry.focus()
          return
      if not self.credentials:
          self.err_var.set(
              "⚠  Credentials not loaded. Check your internet connection.")
          return




      matched_row = _engine_verify_login(DATA_SOURCE, username, password)
      if matched_row is not None:
          self.err_var.set("")
          # v2's Credentials schema is just (email, password_hash) -- no display-name column --
          # so the email-prefix fallback the old code only used as a last resort is now the
          # only source.
          display_name = username.split("@")[0].replace(".", " ").title()
          self.destroy()                      # close login window
          app = App(user_name=display_name)   # launch main app with name
          app.mainloop()
      else:
          self.err_var.set(
              "✗  Invalid Email or Password. Please try again.")
          self.pass_var.set("")
          self.pass_entry.focus()




  def _diagnose(self):
      """Show raw data fetched from the Credentials sheet for debugging."""
      win = ctk.CTkToplevel(self)
      win.title("Connection Diagnostics")
      win.geometry("560x440")
      win.configure(fg_color=WHITE)
      win.grab_set()
      ctk.CTkFrame(win, fg_color=TEAL,
                   height=4, corner_radius=0).pack(fill="x")
      ctk.CTkLabel(win, text="  Credentials Sheet Diagnostics",
                   font=ctk.CTkFont(FF, 13, "bold"),
                   text_color=TEAL_DARK
                   ).pack(pady=(12, 4), anchor="w", padx=16)
      ctk.CTkFrame(win, fg_color=BORDER,
                   height=1).pack(fill="x", padx=16)
      txt = ctk.CTkTextbox(win,
                            font=ctk.CTkFont("Consolas", 11),
                            fg_color=BG_PAGE,
                            text_color=TEXT_PRI,
                            corner_radius=6)
      txt.pack(fill="both", expand=True, padx=16, pady=(8, 16))




      def run_diag():
          txt.configure(state="normal")
          txt.delete("0.0", "end")
          txt.insert("end", f"Testing data source: {type(DATA_SOURCE).__name__}\n\n")


          try:
              data = DATA_SOURCE.get_rows(tables.CREDENTIALS)
              txt.insert("end", f"  ✓  Got {len(data)} row(s)\n")
              if data:
                  keys = list(data[0].keys())
                  txt.insert("end", f"  Columns: {keys}\n")
                  txt.insert("end", f"  Row 1 sample: {dict(data[0])}\n")
          except DataLoadError as e:
              txt.insert("end", f"  ✗  Error: {e}\n")
          txt.insert("end", "\n")




          if self.credentials:
              txt.insert("end",
                          f"Currently loaded: {len(self.credentials)} rows\n")
              txt.insert("end",
                          f"Columns: {list(self.credentials[0].keys())}\n")
          else:
              txt.insert("end",
                          "Currently loaded: 0 rows (credentials empty)\n")
          txt.configure(state="disabled")




      ctk.CTkButton(win, text="Run Diagnostics",
                    fg_color=TEAL, hover_color=TEAL_DARK,
                    font=ctk.CTkFont(FF, 12, "bold"),
                    corner_radius=6,
                    command=run_diag
                    ).pack(pady=(0, 4))
      run_diag()




  def _forgot_password(self):
      if not self.credentials:
          messagebox.showwarning(
              "Not Connected",
              "Credentials not loaded yet.\nPlease wait or check your connection.")
          return
      ForgotPasswordWindow(self, self.credentials)




# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────
if __name__ == "__main__":
   # Launch login window
   login = LoginWindow()
   login.mainloop()

