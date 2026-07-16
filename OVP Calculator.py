import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
import requests
from datetime import datetime, timedelta
from tkcalendar import Calendar
import uuid


APPS_SCRIPT_URL = "https://script.google.com/macros/s/AKfycbwUxZFYJqvbEnZzy-K4C7Uo6plUShdtffQVca3THcDLBCVyMvF3lmg-PavIIDkmmkzN/exec"




# This will print the URL to your PyCharm console so we can verify it
#print(f"DEBUG: Connecting to {APPS_SCRIPT_URL}")




# Append ?sheet=NAME to fetch a specific sheet
def sheet_url(name):
  return APPS_SCRIPT_URL + f"?sheet={name}"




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
# COLUMN MAP
# ─────────────────────────────────────────────
def find_col(keys, target):
  """Strict matcher: Ignores cases and spaces, but forbids dangerous substrings."""
  if not keys or not target: return None
  t = str(target).lower().replace(" ", "").strip()
  for k in keys:
      if str(k).lower().replace(" ", "").strip() == t:
          return k
  return None


def get_dict_val(d, target_key, default=""):
  """Safe case/space-insensitive dict fetcher."""
  if not d or not target_key: return default
  t = str(target_key).lower().replace(" ", "").strip()
  for k, v in d.items():
      if str(k).lower().replace(" ", "").strip() == t: return v
  return default




class ColumnMap:
   all_keys = []
   month_var = "Jun'26"


   category = "Service category"
   service = "Service"
   svc_concat = "Service Concat w Tenure"
   svc_combo_concat = "Service + Tenure for combo Deals"
   tenure = "Tenure"
   tenure_days = "Tenure(Days)"
   compare_type = "Higher or Lower"
   myr_applicable = "MYR Applicable?"
   myr_discount = "MYR Discount"  # <--- NEW
   cat_dist = "Category/District"
   package = "Package"
   remarks1 = "Remarks-1"
   remarks2 = "Remarks-2"
   remarks3 = "Remarks-3"
   offer_20 = "20% Offer?"
   offer_33 = "33% Offer?"
   discounts = []


   # Store base names to preserve exact resolved column names
   base_price = "Price"
   base_renewal_pct = "Renewal (from last deal)"
   base_renewal_special = "Renewal Special Price"
   base_renewal_path = "Renewal Path"
   base_discount_on_map = "Discount on MAP"
   base_discount = "Full Payment Disc"
   base_part_discount = "Part Payment Disc"


   # Dynamic properties mapped to currently active month
   price = "Price"
   renewal_pct = "Renewal (from last deal)"
   renewal_special = "Renewal Special Price"
   renewal_path = "Renewal Path"
   discount_on_map = "Discount on MAP"
   discount = "Full Payment Disc"
   part_discount = "Part Payment Disc"


   @classmethod
   def resolve(cls, row):
       cls.all_keys = list(row.keys())
       cls.category = find_col(cls.all_keys, "Service category") or "Service category"
       cls.service = find_col(cls.all_keys, "Service") or "Service"
       cls.svc_concat = find_col(cls.all_keys, "Service Concat w Tenure") or "Service Concat w Tenure"
       cls.svc_combo_concat = find_col(cls.all_keys, "Service + Tenure for combo Deals") or cls.svc_concat
       cls.tenure = find_col(cls.all_keys, "Tenure") or "Tenure"
       cls.tenure_days = find_col(cls.all_keys, "Tenure(Days)") or "Tenure(Days)"
       cls.compare_type = find_col(cls.all_keys, "Higher or Lower") or "Higher or Lower"
       cls.myr_applicable = find_col(cls.all_keys, "MYR Applicable?") or "MYR Applicable?"
       cls.cat_dist = find_col(cls.all_keys, "Category/District") or find_col(cls.all_keys,
                                                                              "Cat/Dist") or "Category/District"
       cls.package = find_col(cls.all_keys, "Package") or "Package"
       cls.remarks1 = find_col(cls.all_keys, "Remarks-1") or "Remarks-1"
       cls.remarks2 = find_col(cls.all_keys, "Remarks-2") or "Remarks-2"
       cls.remarks3 = find_col(cls.all_keys, "Remarks-3") or "Remarks-3"
       cls.offer_20 = find_col(cls.all_keys, "20% Offer?") or "20% Offer?"
       cls.offer_33 = find_col(cls.all_keys, "33% Offer?") or "33% Offer?"


       # Resolve the BASE keys accurately first (Handles whitespace/alt names)
       cls.base_price = find_col(cls.all_keys, "Price") or "Price"
       cls.base_renewal_pct = find_col(cls.all_keys, "Renewal (from last deal)") or "Renewal (from last deal)"
       cls.base_renewal_special = find_col(cls.all_keys, "Renewal Special Price") or "Renewal Special Price"
       cls.base_renewal_path = find_col(cls.all_keys, "Renewal Path") or "Renewal Path"
       cls.base_discount_on_map = find_col(cls.all_keys, "Discount on MAP") or "Discount on MAP"
       cls.base_discount = find_col(cls.all_keys, "Full Payment Disc") or find_col(cls.all_keys,
                                                                                   "Full Pay Disc") or "Full Payment Disc"
       cls.base_part_discount = find_col(cls.all_keys, "Part Payment Disc") or find_col(cls.all_keys,
                                                                                        "Part Pay Disc") or "Part Payment Disc"


       cls.discounts = []
       for i in range(1, 11):
           col_name = f"Discount {i}"
           resolved_key = find_col(cls.all_keys, col_name) or col_name
           cls.discounts.append(resolved_key)


       cls.update_dynamic_keys("Jun'26")  # Establish baseline


   @classmethod
   def update_dynamic_keys(cls, selected_month):
       """Time Machine: Chronological fallback for missing future months."""
       cls.month_var = selected_month
       try:
           target_dt = datetime.strptime(selected_month, "%b'%y")
       except Exception:
           target_dt = datetime.today()


       def get_best_key(base_val):
           # 1. Exact match check
           exact = find_col(cls.all_keys, f"{base_val} - {selected_month}")
           if exact: return exact


           # 2. Look backwards in time
           best_col = base_val
           best_dt = None
           prefix = f"{base_val} -"


           for k in cls.all_keys:
               if str(k).lower().strip().startswith(prefix.lower()):
                   m_str = str(k)[len(prefix):].strip()
                   try:
                       col_dt = datetime.strptime(m_str, "%b'%y")
                       if col_dt <= target_dt:
                           if not best_dt or col_dt > best_dt:
                               best_dt = col_dt
                               best_col = k
                   except Exception:
                       pass
           return best_col


       cls.price = get_best_key(cls.base_price)
       cls.renewal_pct = get_best_key(cls.base_renewal_pct)
       cls.renewal_special = get_best_key(cls.base_renewal_special)
       cls.renewal_path = get_best_key(cls.base_renewal_path)
       cls.discount_on_map = get_best_key(cls.base_discount_on_map)
       cls.discount = get_best_key(cls.base_discount)
       cls.part_discount = get_best_key(cls.base_part_discount)


       # --- NEW: Dynamic MYR Applicable Date Matcher ---
       # --- NEW: Dynamic MYR Applicable & Discount Matcher ---
       found_myr = "MYR_NOT_FOUND"
       found_myr_disc = "MYR_DISC_NOT_FOUND"
       for k in cls.all_keys:
           k_str = str(k).lower()
           if "myr applicable" in k_str and selected_month.lower() in k_str:
               found_myr = k
           if "myr discount" in k_str and selected_month.lower() in k_str:
               found_myr_disc = k


       cls.myr_applicable = found_myr
       cls.myr_discount = found_myr_disc


class CategoryDumpMap:
  """Column names for the Category Dump sheet."""
  cat_name  = "Category Name"
  cat_value = "Category Value"
  pkg       = "Package"




  @classmethod
  def resolve(cls, row):
      keys = list(row.keys())
      cls.cat_name  = find_col(keys, "Category Name")  or "Category Name"
      cls.cat_value = find_col(keys, "Category Value") or "Category Value"
      cls.pkg       = find_col(keys, "Package") or "Package"


class ComboMap:
  """Column names for the Combos sheet."""
  svc_1 = "Service 1"
  svc_2 = "Service 2"
  discount = "Discount"
  month = "Month"


  @classmethod
  def resolve(cls, row):
      keys = list(row.keys())
      cls.svc_1 = find_col(keys, "Service Concat w Tenure 1") or find_col(keys, "Service 1") or "Service 1"
      cls.svc_2 = find_col(keys, "Service Concat w Tenure 2") or find_col(keys, "Service 2") or "Service 2"
      cls.discount = find_col(keys, "Discount") or "Discount"
      cls.month = find_col(keys, "Month") or "Month"


class ValidTillMap:
  """Column names for the Valid Till Date sheet."""
  type_col = "Type"
  valid_till = "Valid-Till"


  @classmethod
  def resolve(cls, row):
      keys = list(row.keys())
      cls.type_col = find_col(keys, "Type") or "Type"
      cls.valid_till = find_col(keys, "Valid-Till") or find_col(keys, "Valid Till") or "Valid-Till"


class MatrixMap:
  """Column names for the Migration Matrix."""
  cur_svc = "Current Service"
  new_svc = "New Service"
  path = "Path"
  special_price = "Special Price"
  discount = "Discount%"
  req_ldp = "Required LDP"
  req_days = "Tenure(Days)"
  month = "Month"


  @classmethod
  def resolve(cls, row):
      keys = list(row.keys())
      cls.cur_svc = find_col(keys, "Current Service") or "Current Service"
      cls.new_svc = find_col(keys, "New Service") or "New Service"
      cls.path = find_col(keys, "Path") or "Path"
      cls.special_price = find_col(keys, "Special Price") or "Special Price"
      cls.discount = find_col(keys, "Discount%") or "Discount%"
      cls.req_ldp = find_col(keys, "Required LDP") or find_col(keys, "Minimum Required LDP") or "Required LDP"
      cls.req_days = find_col(keys, "Tenure(Days)") or "Tenure(Days)"


class NonProMap:
  """Column names for the Non Pro to Pro Migration sheet."""
  cur_svc = "Current Service"
  eligible_svc = "Eligible Service"
  discount = "Discount on MAP"
  month = "Month"


  @classmethod
  def resolve(cls, row):
      keys = list(row.keys())
      cls.cur_svc = find_col(keys, "Current Service") or "Current Service"
      cls.eligible_svc = find_col(keys, "Eligible Service") or "Eligible Service"
      cls.discount = find_col(keys, "Discount on MAP") or "Discount on MAP"
      cls.month = find_col(keys, "Month") or "Month"








def load_nonpro_data():
  """Load the Non Pro to Pro Migration sheet."""
  try:
      r = requests.get(sheet_url("Non Pro to Pro Migration"), timeout=15)
      data = r.json()
      if isinstance(data, list) and data:
          NonProMap.resolve(data[0])
      return data if isinstance(data, list) else []
  except Exception:
      return []


class PriorityMap:
  """Column names for the Priority sheet."""
  service = "Service"
  rank = "Priority Rank"


  @classmethod
  def resolve(cls, row):
      keys = list(row.keys())
      cls.service = find_col(keys, "Service") or "Service"
      cls.rank = find_col(keys, "Priority Rank") or find_col(keys, "Priority") or "Priority Rank"


def load_priority_data():
  """Load the IM Star and Preferred Priority sheet."""
  try:
      r = requests.get(sheet_url("IM Star and Preferred Priority"), timeout=15)
      data = r.json()
      if isinstance(data, list) and data:
          PriorityMap.resolve(data[0])
      return data if isinstance(data, list) else []
  except Exception:
      return []


def load_matrix_data():
  """Load the Renewal/Upsell Service Migration Matrix."""
  try:
      r = requests.get(sheet_url("Renewal/Upsell Service Migration Matrix"), timeout=15)
      data = r.json()
      if isinstance(data, list) and data:
          MatrixMap.resolve(data[0])
      return data if isinstance(data, list) else []
  except Exception:
      return []




# ─────────────────────────────────────────────
# DATA LOADER
# ─────────────────────────────────────────────
def load_sheet_data():
  """Load the Deal Price sheet."""
  try:
      url = sheet_url("Deal Price")
      r = requests.get(url, timeout=15)




      # --- DIAGNOSTIC BLOCK ---
      try:
          data = r.json()
      except Exception as json_error:
          # If JSON fails, show exactly what HTML Google sent us
          snippet = r.text[:400]  # Grab the first 400 characters
          messagebox.showerror(
              "API HTML Error",
              f"Google did not return JSON. It returned this HTML:\n\n{snippet}"
          )
          return []
      # ------------------------




      if isinstance(data, list) and data:
          ColumnMap.resolve(data[0])
      return data




  except Exception as e:
      messagebox.showerror("Connection Error",
                           f"Could not load Deal Price sheet:\n{e}")
      return []








def load_category_dump():
  """Load the Category Dump sheet for category name/value lookup."""
  try:
      r = requests.get(sheet_url("Category Dump"), timeout=15)
      data = r.json()
      if isinstance(data, list) and data:
          CategoryDumpMap.resolve(data[0])
      return data if isinstance(data, list) else []
  except Exception:
      return []


def load_combo_data():
  """Load the Combos sheet for dynamic combo discount matching."""
  try:
      r = requests.get(sheet_url("Combos"), timeout=15)
      data = r.json()
      if isinstance(data, list) and data:
          ComboMap.resolve(data[0])
      return data if isinstance(data, list) else []
  except Exception:
      return []


def load_valid_till_data():
  """Load the Valid Till Date sheet."""
  try:
      r = requests.get(sheet_url("Valid Till Date"), timeout=15)
      data = r.json()
      if isinstance(data, list) and data:
          ValidTillMap.resolve(data[0])
      return data if isinstance(data, list) else []
  except Exception:
      return []


class MonthsMap:
  """Column names for the Months sheet."""
  month = "Month"


  @classmethod
  def resolve(cls, row):
      keys = list(row.keys())
      cls.month = find_col(keys, "Month") or "Month"


def load_months_data():
  """Load the Months sheet to populate the dropdown."""
  try:
      r = requests.get(sheet_url("Months"), timeout=15)
      data = r.json()
      if isinstance(data, list) and data:
          MonthsMap.resolve(data[0])
      return data if isinstance(data, list) else []
  except Exception:
      return []


def load_credentials():
  """
  Load Credentials sheet.
  Tries two URL patterns to handle different Apps Script deployments:
    1. ?action=data&sheet=Credentials  (new multi-sheet script)
    2. ?sheet=Credentials              (older single-action script)
  Returns list of row dicts with at minimum Email + Password keys.
  """
  urls_to_try = [
      APPS_SCRIPT_URL + "?action=data&sheet=Credentials",
      APPS_SCRIPT_URL + "?sheet=Credentials",
      APPS_SCRIPT_URL + "?action=credentials",
  ]




  last_err = ""
  for url in urls_to_try:
      try:
          r    = requests.get(url, timeout=15)
          data = r.json()




          # Got a list of rows — check if it looks like credentials
          if isinstance(data, list) and len(data) > 0:
              # Peek at keys — accept if any row has Email-like key
              sample_keys = [str(k).lower().strip()
                             for k in data[0].keys()]
              has_email = any("email" in k or "mail" in k
                              for k in sample_keys)
              has_pass  = any("pass" in k or "pwd" in k
                              for k in sample_keys)
              if has_email and has_pass:
                  return data
              # List loaded but wrong sheet — try next URL
              last_err = ("Sheet returned but missing Email/Password columns. "
                          f"Columns found: {list(data[0].keys())}")
              continue




          if isinstance(data, dict) and "error" in data:
              last_err = data["error"]
              continue




      except Exception as e:
          last_err = str(e)
          continue




  # All URLs failed
  messagebox.showerror(
      "Credentials Error",
      f"Could not load Credentials sheet.\n\n"
      f"Last error: {last_err}\n\n"
      f"Please:\n"
      f"1. Re-deploy your Apps Script (Manage Deployments → New Version)\n"
      f"2. Ensure 'Credentials' sheet exists in your Google Sheet\n"
      f"3. Check the Debug button in the Login screen for details")
  return []








def verify_login(credentials, username, password):
  """
  Check username (Email col) + password against credentials list.
  Returns (True, row) on success, (False, None) on failure.
  - Case-insensitive email match
  - Case-insensitive password match (handles accidental caps lock)
  - Auto-detects the actual column names for Email and Password
  """
  if not credentials:
      return False, None




  # Auto-detect column names from the first row
  sample_keys = list(credentials[0].keys())




  def find_key(keys, targets):
      for t in targets:
          for k in keys:
              if k.lower().strip() == t.lower():
                  return k
      # Partial match fallback
      for t in targets:
          for k in keys:
              if t.lower() in k.lower():
                  return k
      return None




  email_key = find_key(sample_keys,
                       ["Email", "email id", "emailid",
                        "e-mail", "mail", "username"])
  pass_key  = find_key(sample_keys,
                       ["Password", "pass", "pwd",
                        "passwd", "secret"])




  if not email_key or not pass_key:
      messagebox.showerror(
          "Column Error",
          f"Could not find Email/Password columns in Credentials sheet.\n"
          f"Columns found: {sample_keys}\n\n"
          f"Please ensure columns are named 'Email' and 'Password'.")
      return False, None




  entered_email = username.strip().lower()
  entered_pass  = password.strip()




  for row in credentials:
      sheet_email = str(row.get(email_key, "")).strip().lower()
      sheet_pass  = str(row.get(pass_key,  "")).strip()
      if sheet_email == entered_email and sheet_pass == entered_pass:
          return True, row




  return False, None








def get_user_by_email(credentials, email):
  """Return credential row for given email (for Forgot Password)."""
  for row in credentials:
      if str(row.get("Email", "")).strip().lower() == email.strip().lower():
          return row
  return None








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
# Categories that require a Category Name selection
CATS_NEEDING_CATNAME = {"STAR", "LEADER","IM AD PRO"}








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




      categories = sorted(set(
          str(r.get(ColumnMap.category, "")).strip()
          for r in self.sheet_data
          if str(r.get(ColumnMap.category, "")).strip()
      ))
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
              all_svcs = sorted(set(str(r.get(ColumnMap.svc_concat, "")).strip() for r in self.sheet_data if
                                    str(r.get(ColumnMap.svc_concat, "")).strip()))
          elif rt == "Non Pro to Pro":
              if self.app and getattr(self.app, 'nonpro_data', []):
                  all_svcs = sorted(set(str(r.get(NonProMap.cur_svc, "")).strip() for r in self.app.nonpro_data if
                                        str(r.get(NonProMap.cur_svc, "")).strip()))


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
      all_svcs = sorted(set(str(r.get(ColumnMap.svc_concat, "")).strip() for r in self.sheet_data if
                            str(r.get(ColumnMap.svc_concat, "")).strip()))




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
      """Look up Category Value from Category Dump for selected cat name."""
      selected_name = self._ac_entry.get().strip()
      if selected_name == "Other":
          return "Standard"  # Force "Standard" value if they used the escape hatch




      if not selected_name or selected_name.startswith("—"):
          return ""
      for r in self.category_dump:
          name = str(r.get(CategoryDumpMap.cat_name, "")).strip()
          if name == selected_name:
              val = str(r.get(CategoryDumpMap.cat_value, "")).strip()
              return "" if val.lower() in ("none", "nan", "-", "") else val
      return ""




  def get_package_from_dump(self):
      """Look up Package from Category Dump for selected cat name."""
      selected_name = self._ac_entry.get().strip()
      if selected_name == "Other":
          return ""  # No package logic for custom names




      if not selected_name or selected_name.startswith("—"):
          return ""
      for r in self.category_dump:
          name = str(r.get(CategoryDumpMap.cat_name, "")).strip()
          if name == selected_name:
              val = str(r.get(CategoryDumpMap.pkg, "")).strip()
              return "" if val.lower() in ("none", "nan", "-", "") else val
      return ""




  def _notify(self):
      if self.on_change_cb:
          self.on_change_cb()




  def _on_cat(self):
      cat = self.sel_cat.get()




      # Products filtered by category
      svcs = sorted(set(
          str(r.get(ColumnMap.service, "")).strip()
          for r in self.sheet_data
          if str(r.get(ColumnMap.category, "")).strip() == cat
          and str(r.get(ColumnMap.service, "")).strip()
      ))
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
      # Category Name autocomplete — shown only for STAR/LEADER/VE/IM AD PRO
      # Category Name autocomplete — shown only for STAR/LEADER/VE/IM AD PRO
      if cat in CATS_NEEDING_CATNAME:
          self.cat_name_var.set("")
          self._ac_entry.delete(0, "end")
          self._ac_hide_now()
          self._ac_names = sorted(set(
              str(r.get(CategoryDumpMap.cat_name, "")).strip()
              for r in self.category_dump
              if str(r.get(CategoryDumpMap.cat_name, "")).strip()
          ))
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




      def clean(v):
          s = str(v).strip()
          return "" if s.lower() in ("none", "nan", "-", "") else s




      # Gather unique non-blank Cat/Dist values for this product
      cat_dists = sorted(set(
          clean(r.get(ColumnMap.cat_dist, ""))
          for r in self.sheet_data
          if str(r.get(ColumnMap.service, "")).strip() == svc
          and clean(r.get(ColumnMap.cat_dist, ""))
      ))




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
      tenures = sorted(set(
          str(r.get(ColumnMap.tenure, "")).strip()
          for r in self.sheet_data
          if str(r.get(ColumnMap.service, "")).strip() == svc
          and str(r.get(ColumnMap.tenure, "")).strip()
      ))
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
      if val is None:
          return None
      s = str(val).strip().replace(",", "").replace("Rs", "").replace("INR", "")
      if s == "" or s == "-":
          return None
      # Handle percentage strings like "5%" or "0.05"
      if s.endswith("%"):
          try:
              return float(s[:-1]) / 100.0
          except Exception:
              return None
      try:
          return float(s)
      except Exception:
          return None




  def get_sheet_row(self):
      """Return the matching sheet row dict for selected service+tenure.
      Falls back to ignoring package if an exact package match isn't found."""
      svc = self.svc_var.get()
      tenure = self.sel_tenure.get()
      cat = self.sel_cat.get()
      pkg = self.get_package_from_dump()




      exact_match = None
      fallback_match = None




      for r in self.sheet_data:
          match_svc = (str(r.get(ColumnMap.service, "")).strip() == svc)
          match_ten = (str(r.get(ColumnMap.tenure, "")).strip() == tenure)




          # If we found the right product and tenure...
          if match_svc and match_ten:
              sheet_pkg = str(r.get(ColumnMap.package, "")).strip()




              # Save the first matching service+tenure as our fallback
              if not fallback_match:
                  fallback_match = r




              # Try to find a perfect package match if this category requires it
              if cat in CATS_NEEDING_CATNAME and pkg and pkg != "—":
                  if sheet_pkg == pkg:
                      exact_match = r
                      break  # Found exact match, stop looking!
              else:
                  # If this category doesn't use packages, this is our exact match
                  exact_match = r
                  break




      # Return exact match if we found it. Otherwise, return the fallback.
      return exact_match if exact_match else (fallback_match or {})




  def get_price(self):
      row = self.get_sheet_row()
      if not row:
          return 0.0
      return self._parse_num(row.get(ColumnMap.price, 0)) or 0.0


  def _get_matrix_rule(self, current_svc, new_svc, receipt, u_ldp, s_dt_str, e_dt_str):
      if not self.app or not getattr(self.app, 'matrix_data', None): return None
      if not current_svc or not new_svc: return None


      def clean(s):
          return str(s).strip().replace(" ", "").replace("-", "").lower()


      c_clean = clean(current_svc)
      n_clean = clean(new_svc)


      for r in self.app.matrix_data:
          if clean(r.get(MatrixMap.cur_svc, "")) == c_clean and clean(r.get(MatrixMap.new_svc, "")) == n_clean:
              # Pass the row to the Gatekeeper immediately. Only return it if it survives!
              if self._validate_matrix_rule(r, receipt, u_ldp, s_dt_str, e_dt_str, current_svc):
                  return r
      return None


  def _validate_matrix_rule(self, rule, receipt, u_ldp, s_dt_str, e_dt_str, run_svc):
      """Gatekeeper: Checks Matrix rules against LDP, Expiry Window, and Deal Month."""
      if not rule: return False


      req_ldp_str = str(get_dict_val(rule, MatrixMap.req_ldp, "")).strip()
      req_days = self._parse_num(get_dict_val(rule, MatrixMap.req_days, ""))
      rule_months = str(get_dict_val(rule, MatrixMap.month, "")).strip().lower()


      # Gatekeeper 1: Smart LDP Condition Check
      if req_ldp_str and req_ldp_str.lower() not in ("none", "nan", "-"):
          op = ">="  # Default to 'Minimum Required' if no sign is typed
          val_str = req_ldp_str


          # Extract the mathematical operator
          if req_ldp_str.startswith("<="):
              op, val_str = "<=", req_ldp_str[2:]
          elif req_ldp_str.startswith(">="):
              op, val_str = ">=", req_ldp_str[2:]
          elif req_ldp_str.startswith("=="):
              op, val_str = "==", req_ldp_str[2:]
          elif req_ldp_str.startswith("<"):
              op, val_str = "<", req_ldp_str[1:]
          elif req_ldp_str.startswith(">"):
              op, val_str = ">", req_ldp_str[1:]


          req_val = self._parse_num(val_str)
          if req_val is not None:
              if op == "<=" and not (u_ldp <= req_val): return False
              if op == ">=" and not (u_ldp >= req_val): return False
              if op == "<" and not (u_ldp < req_val): return False
              if op == ">" and not (u_ldp > req_val): return False
              if op == "==" and not (u_ldp == req_val): return False


      # Gatekeeper 2: Expiry Window Check
      # Gatekeeper 2: Active Window Check (from the beginning)
      if req_days is not None and receipt == "Upsell" and s_dt_str and e_dt_str:
          try:
              s_dt = datetime.strptime(s_dt_str, "%d/%m/%Y")
              e_dt = datetime.strptime(e_dt_str, "%d/%m/%Y")


              # Calculate how many days have passed since the start date
              days_consumed = (e_dt - s_dt).days


              # Check if Upsell falls within the required window (e.g. first 120 days)
              if not (0 <= days_consumed <= req_days):
                  return False
          except Exception:
              return False  # Fail safely if dates are missing/broken


      # Gatekeeper 3: Global Deal Month Active Window Check
      if rule_months and rule_months not in ("none", "nan", "-"):
          current_active_month = ColumnMap.month_var.strip().lower()
          if current_active_month not in rule_months:
              return False  # Blocks the flash rule if it doesn't belong to this deal period


      return True


  def get_effective_base_cost(self):
      receipt = self.receipt_type.get()
      row = self.get_sheet_row()
      if not row: return 0.0


      mrp = self._parse_num(row.get(ColumnMap.price, 0)) or 0.0
      svc = self.svc_var.get().strip().lower()
      ten_lower = self.sel_tenure.get().lower().strip()
      ldp_raw = self.ldp_var.get().strip()
      ldp = self._parse_num(ldp_raw) if ldp_raw else 0.0


      if receipt == "New Sale":
          return mrp


      # --- 1. MATRIX CHECK FIRST (For Upsell, Extension, AND Renewal) ---
      if receipt in ["Upsell", "Extension", "Renewal"]:
          if receipt == "Upsell" and self.app and getattr(self.app, "global_proforma_var",
                                                          tk.StringVar(value="No")).get() == "Yes":
              return mrp


          run_svc = ""
          u_ldp = 0.0
          s_dt_str = ""
          e_dt_str = ""


          if receipt == "Renewal":
              run_svc = str(row.get(ColumnMap.svc_concat, "")).strip()  # Old service = New Service
              u_ldp = ldp
          elif receipt == "Extension":
              run_svc = getattr(self, "ext_run_svc_var", tk.StringVar()).get().strip()
              u_ldp = self._parse_num(getattr(self, "ext_ldp_var", tk.StringVar()).get()) or 0.0
          elif getattr(self, "run_svc_data", []):
              run_svc = self.run_svc_data[0][0].get().strip()
              u_ldp = self._parse_num(self.run_svc_data[0][1].get()) or 0.0
              s_dt_str = self.run_svc_data[0][2].get().strip()
              e_dt_str = self.run_svc_data[0][3].get().strip()


          new_svc_concat = str(row.get(ColumnMap.svc_concat, "")).strip()
          # The function now automatically finds the valid row for us
          matrix_rule = self._get_matrix_rule(run_svc, new_svc_concat, receipt, u_ldp, s_dt_str, e_dt_str)


          if matrix_rule:
              path = str(get_dict_val(matrix_rule, MatrixMap.path, "")).strip().lower()


              if "special" in path:
                  sp = self._parse_num(get_dict_val(matrix_rule, MatrixMap.special_price, 0))
                  return sp if sp else mrp
              elif "discount on base" in path:
                  dp = self._parse_num(get_dict_val(matrix_rule, MatrixMap.discount, 0))
                  return mrp * (1.0 - dp) if dp else mrp
          if receipt in ["Upsell", "Extension"]:
              return mrp  # If matrix fails for these, return MRP


      # --- 2. STANDARD RENEWAL SHOWDOWN (If Matrix didn't trigger) ---
      if receipt == "Renewal":
          renewal_pct_raw = self._parse_num(row.get(ColumnMap.renewal_pct, ""))
          ren_special_raw = self._parse_num(row.get(ColumnMap.renewal_special, ""))
          compare_val_str = str(row.get(ColumnMap.compare_type, "")).strip().lower()
          take_higher = ("higher" in compare_val_str) or (">" in compare_val_str)


          ren_path = str(get_dict_val(row, ColumnMap.renewal_path, "")).strip().lower()


          allow_hike = True
          if ren_path == "" or "map" in ren_path or "discount" in ren_path or "base" in ren_path:
              allow_hike = False


          allow_discount = True
          if "hike" in ren_path or "ldp" in ren_path:
              allow_discount = False


          # Calculate Discounted MAP
          map_disc_val = self._parse_num(row.get(ColumnMap.discount_on_map, 0)) or 0.0
          total_sheet_disc = min(1.0, map_disc_val + self.get_max_sheet_discount())
          discounted_mrp = mrp * (1.0 - total_sheet_disc)


          valid_prices = []
          if allow_discount: valid_prices.append(discounted_mrp)
          if ren_special_raw is not None: valid_prices.append(ren_special_raw)
          if allow_hike and ldp > 0 and renewal_pct_raw is not None:
              valid_prices.append(ldp * (1 + renewal_pct_raw))


          if not valid_prices: valid_prices = [mrp]
          return max(valid_prices) if take_higher else min(valid_prices)


      elif receipt == "Convert to MYR":
          ren_special_raw = self._parse_num(row.get(ColumnMap.renewal_special, ""))
          renewal_pct_raw = self._parse_num(row.get(ColumnMap.renewal_pct, ""))
          take_higher = ("higher" in str(row.get(ColumnMap.compare_type, "")).lower())


          valid_prices = [mrp]
          if ren_special_raw is not None: valid_prices.append(ren_special_raw)
          if ldp > 0 and renewal_pct_raw is not None: valid_prices.append(ldp * (1 + renewal_pct_raw))


          base_ren_cost = max(valid_prices) if take_higher else min(valid_prices)
          try:
              old_years = max(1, int(self.last_deal_tenure_var.get().split()[0]))
          except Exception:
              old_years = 1
          try:
              new_years = max(1, int(self.sel_tenure.get().split()[0])) if self.sel_tenure.get() else 1
          except Exception:
              new_years = 1


          return (base_ren_cost / old_years) * new_years


      return mrp




  def get_remarks(self):
      """Return (remarks1, remarks2, remarks3) for the selected product+tenure row."""
      row = self.get_sheet_row()
      if not row:
          return "", "", ""
      def clean(val):
          s = str(val).strip()
          return "" if s.lower() in ("none", "nan", "-", "") else s
      r1 = clean(row.get(ColumnMap.remarks1, ""))
      r2 = clean(row.get(ColumnMap.remarks2, ""))
      r3 = clean(row.get(ColumnMap.remarks3, ""))  # <--- NEW
      return r1, r2, r3




  def get_max_sheet_discount(self):
      """Scans Discount 1-10 and returns the highest percentage found."""
      row = self.get_sheet_row()
      if not row:
          return 0.0




      found_discounts = []
      for col_key in ColumnMap.discounts:
          val = self._parse_num(row.get(col_key, ""))
          if val is not None and val > 0:
              # If sheet has '10', convert to 0.10. If it has '0.10', keep it.
              if val > 1:
                  val = val / 100.0
              found_discounts.append(val)




      return max(found_discounts) if found_discounts else 0.0


  def compute_map(self, receipt, promo_override=None, global_payment="Full", global_cb=0.0, apply_combo_math=False,
                  combo_discount=0.0):
      row = self.get_sheet_row()
      if not row:
          # FIXED: Must return 5 items to prevent the silent unpack crash!
          return 0.0, 0.0, "", 0.0, 0.0


      mrp = self._parse_num(row.get(ColumnMap.price, 0)) or 0.0
      svc = self.svc_var.get().strip()


      # --- CRITICAL BUG FIX: Define lowercase variables for the Upsell logic below ---
      svc_lower = svc.lower()
      ten_lower = self.sel_tenure.get().strip().lower()


      ldp_raw = self.ldp_var.get().strip()
      ldp = self._parse_num(ldp_raw) if ldp_raw else 0.0
      note = ""
      upsell_notes = []
      upsell_services = []
      matrix_flat_tradein = False


      # --- STEP 0: PRE-PROCESS UPSELL DATA ---
      if receipt == "Upsell" and self.app and getattr(self.app, "global_proforma_var",
                                                      tk.StringVar(value="No")).get() == "No":
          for svc_v, ldp_v, r_dt_v, e_dt_v, adj_v in getattr(self, "run_svc_data", []):
              upsell_services.append({
                  "svc": svc_v.get().strip(), "ldp_raw": ldp_v.get().strip(),
                  "r_date": r_dt_v.get().strip(), "e_date": e_dt_v.get().strip(), "adj_type": adj_v.get().strip()
              })




      # --- STEP 1: BASE COST & PROMO DISCOUNT ---
      # --- STEP 1: BASE COST & PROMO DISCOUNT ---
      is_platinum = (self.get_package_from_dump().strip().lower() == "platinum") or (
              self.get_cat_value().strip().lower() == "platinum")
      is_ad_pro = ("im ad pro" in svc.lower()) or ("im ad pro" in self.sel_cat.get().strip().lower())


      # Calculate active discount (Promo Override vs Sheet Discount vs New Discount on MAP)
      map_disc_val = self._parse_num(row.get(ColumnMap.discount_on_map, 0)) or 0.0
      sheet_max_disc = min(1.0, map_disc_val + self.get_max_sheet_discount())


      if is_ad_pro:
          max_promo_disc = 0.0
          apply_combo_math = False
      elif promo_override is not None:
          max_promo_disc = promo_override
      else:
          max_promo_disc = sheet_max_disc


      allow_promo = False if is_ad_pro else True


      if apply_combo_math and combo_discount > 0:
          base_cost = mrp
          note_prefix = f"Combo Base {base_cost:,.0f}"
          allow_promo = False
      elif receipt == "New Sale":
          base_cost = mrp
          note_prefix = f"Base {base_cost:,.0f}"
      elif receipt == "Convert to MYR":
          ren_special_raw = self._parse_num(row.get(ColumnMap.renewal_special, ""))
          renewal_pct_raw = self._parse_num(row.get(ColumnMap.renewal_pct, ""))
          take_higher = ("higher" in str(row.get(ColumnMap.compare_type, "")).lower())


          valid_prices = [mrp]
          if ren_special_raw is not None: valid_prices.append(ren_special_raw)
          if ldp > 0 and renewal_pct_raw is not None: valid_prices.append(ldp * (1 + renewal_pct_raw))


          base_ren_cost = max(valid_prices) if take_higher else min(valid_prices)
          allow_promo = False


          old_y_str = self.last_deal_tenure_var.get().split()[0]
          new_y_str = self.sel_tenure.get().split()[0] if self.sel_tenure.get() else old_y_str
          try:
              old_yrs = max(1, int(old_y_str))
          except:
              old_yrs = 1
          try:
              new_yrs = max(1, int(new_y_str))
          except:
              new_yrs = 1


          base_cost = (base_ren_cost / old_yrs) * new_yrs
          note_prefix = f"[MYR Conversion: {old_yrs}Yr to {new_yrs}Yr] Base {base_ren_cost:,.0f} / {old_yrs} x {new_yrs} = {base_cost:,.0f}"


          # --- NEW: Apply MYR Specific Promo (Exception to Strict Base Rule) ---
          myr_disc_val = 0.0
          for k, v in row.items():
              if "myr discount" in str(k).lower() and ColumnMap.month_var.strip().lower() in str(k).lower():
                  myr_disc_val = self._parse_num(v) or 0.0
                  break


          if myr_disc_val > 0:
              base_cost = base_cost * (1.0 - myr_disc_val)
              note_prefix += f" - MYR Promo {myr_disc_val * 100:.0f}%"


      else:
          # --- UNIFIED MATRIX CHECK (Upsell, Extension, Renewal) ---
          matrix_triggered = False
          if receipt in ["Upsell", "Extension", "Renewal"]:
              run_svc = ""
              u_ldp = 0.0
              s_dt_str = ""
              e_dt_str = ""


              if receipt == "Renewal":
                  run_svc = str(row.get(ColumnMap.svc_concat, "")).strip()
                  u_ldp = ldp
              elif receipt == "Extension":
                  run_svc = getattr(self, "ext_run_svc_var", tk.StringVar()).get().strip()
                  u_ldp = self._parse_num(getattr(self, "ext_ldp_var", tk.StringVar()).get()) or 0.0
              elif receipt == "Upsell" and self.app and getattr(self.app, "global_proforma_var", tk.StringVar(
                  value="No")).get() == "No" and upsell_services:
                  run_svc = upsell_services[0]["svc"]
                  u_ldp = self._parse_num(upsell_services[0]["ldp_raw"]) or 0.0
                  s_dt_str = upsell_services[0]["r_date"]
                  e_dt_str = upsell_services[0]["e_date"]


              new_svc_concat = str(get_dict_val(row, ColumnMap.svc_concat, "")).strip()
              # The function now automatically finds the valid row for us
              matrix_rule = self._get_matrix_rule(run_svc, new_svc_concat, receipt, u_ldp, s_dt_str, e_dt_str)


              if matrix_rule:
                  path = str(get_dict_val(matrix_rule, MatrixMap.path, "")).strip().lower()
                  matrix_triggered = True


                  if "special" in path:
                      sp = self._parse_num(get_dict_val(matrix_rule, MatrixMap.special_price, 0))
                      if sp:
                          base_cost = sp
                          allow_promo = False
                          note_prefix = f"Matrix Flat Rate Base {base_cost:,.0f}"
                          matrix_flat_tradein = True if receipt != "Renewal" else False
                      else:
                          base_cost = mrp
                          note_prefix = f"New Svc Base {base_cost:,.0f}"
                  elif "discount on base" in path:
                      dp = self._parse_num(get_dict_val(matrix_rule, MatrixMap.discount, 0))
                      if dp:
                          base_cost = mrp * (1.0 - dp)
                          allow_promo = False
                          note_prefix = f"Matrix Base {base_cost:,.0f} (-{dp * 100:.0f}%)"
                      else:
                          base_cost = mrp
                          note_prefix = f"New Svc Base {base_cost:,.0f}"
                  else:
                      base_cost = mrp
                      note_prefix = f"New Svc Base {base_cost:,.0f}"


          # --- RENEWAL SHOWDOWN (If Matrix was bypassed) ---
          if not matrix_triggered:
              if receipt == "Renewal":
                  ren_special_raw = self._parse_num(row.get(ColumnMap.renewal_special, ""))
                  renewal_pct_raw = self._parse_num(row.get(ColumnMap.renewal_pct, ""))
                  compare_val_str = str(row.get(ColumnMap.compare_type, "")).strip().lower()
                  take_higher = ("higher" in compare_val_str) or (">" in compare_val_str)
                  ren_path = str(get_dict_val(row, ColumnMap.renewal_path, "")).strip().lower()


                  allow_hike = True
                  if ren_path == "" or "map" in ren_path or "discount" in ren_path or "base" in ren_path:
                      allow_hike = False


                  allow_discount = True
                  if "hike" in ren_path or "ldp" in ren_path:
                      allow_discount = False


                  discounted_mrp = mrp * (1.0 - max_promo_disc)


                  valid_prices = []
                  if allow_discount: valid_prices.append(discounted_mrp)
                  if ren_special_raw is not None: valid_prices.append(ren_special_raw)
                  if allow_hike and ldp > 0 and renewal_pct_raw is not None:
                      valid_prices.append(ldp * (1 + renewal_pct_raw))


                  if not valid_prices: valid_prices = [mrp]
                  winner = max(valid_prices) if take_higher else min(valid_prices)
                  comp_text = "Highest" if take_higher else "Lowest"


                  if abs(winner - discounted_mrp) < 0.01 and allow_discount:
                      base_cost = mrp
                      allow_promo = True
                      if max_promo_disc > 0:
                          note_prefix = f"MRP Base {base_cost:,.0f} ({comp_text} path won: Disc. MRP)"
                      else:
                          note_prefix = f"MRP Base {base_cost:,.0f} ({comp_text} path won)"
                  elif ren_special_raw is not None and abs(winner - ren_special_raw) < 0.01:
                      base_cost = winner
                      allow_promo = False
                      note_prefix = f"Special Price Base {base_cost:,.0f} ({comp_text} path won)"
                  else:
                      base_cost = winner
                      allow_promo = False
                      note_prefix = f"Hiked LDP Base {base_cost:,.0f} ({comp_text} path won)"
              else:
                  base_cost = mrp
                  if receipt == "Extension":
                      note_prefix = f"New Svc Base {base_cost:,.0f} [Extension]"
                  elif receipt == "Non Pro to Pro":
                      note_prefix = f"New Svc Base {base_cost:,.0f} [Non Pro to Pro]"
                  else:
                      note_prefix = f"New Svc Base {base_cost:,.0f}"
      # Apply Promo Block
      # --- STRICT BASE PRICE ENFORCEMENT (Sep'26 Onwards) ---
      is_strict_base = False
      try:
          if datetime.strptime(ColumnMap.month_var.strip(), "%b'%y") >= datetime.strptime("Sep'26", "%b'%y"):
              is_strict_base = True
      except Exception:
          pass


      if is_strict_base:
          if receipt != "Convert to MYR":
              base_cost = mrp
              note_prefix = f"Base MRP {mrp:,.0f}"
          apply_combo_math = False
          allow_promo = False
          promo_override = None


      # Apply Promo Block
      if apply_combo_math and combo_discount > 0:
          promo_price = base_cost * (1.0 - combo_discount)
          note += f"{note_prefix} - Combo Discount {combo_discount * 100:.0f}%"
      else:
          if not allow_promo:
              max_promo_disc = 0.0


          np2p_note = ""
          if receipt == "Non Pro to Pro":
              run_svc = getattr(self, "ext_run_svc_var", tk.StringVar()).get().strip().lower()
              n_base = self.svc_var.get().strip().lower()
              np2p_disc = 0.0


              if self.app and getattr(self.app, 'nonpro_data', []) and not is_strict_base:
                  current_active_month = ColumnMap.month_var.strip().lower()
                  for r in self.app.nonpro_data:
                      rule_months = str(get_dict_val(r, NonProMap.month, "")).strip().lower()


                      # Gatekeeper: Does this rule belong to the active Deal Month?
                      if rule_months and rule_months not in ("none", "nan", "-"):
                          if current_active_month not in rule_months:
                              continue  # Skip this rule, it has expired!


                      if str(get_dict_val(r, NonProMap.cur_svc, "")).strip().lower() == run_svc and \
                              str(get_dict_val(r, NonProMap.eligible_svc, "")).strip().lower() == n_base:
                          np2p_disc = self._parse_num(get_dict_val(r, NonProMap.discount, 0)) or 0.0
                          np2p_note = " [Remaining Days Retained 1:1]"
                          break


              # SHOWDOWN: If Non Pro to Pro discount beats the standard promo, it takes over!
              if np2p_disc > max_promo_disc:
                  max_promo_disc = np2p_disc
                  promo_override = np2p_disc
                  note_prefix = f"NP2P Base {base_cost:,.0f}"


          # Calculate base promo
          promo_price = base_cost * (1 - max_promo_disc)


          # Apply standard promo note
          if max_promo_disc > 0:
              if promo_override is not None:
                  note += f"{note_prefix} - Promo {max_promo_disc * 100:.0f}%"
              else:
                  note += f"{note_prefix} - Promo {max_promo_disc * 100:.1f}%"
          else:
              if not allow_promo:
                  note += f"{note_prefix} [No Promos Allowed]"
              elif promo_override == 0.0:
                  note += f"{note_prefix} - Preferred (0% Disc)"
              else:
                  note += f"{note_prefix}"


          # --- NEW: Independent Platinum Stacking ---
          if is_platinum and not is_strict_base:
              # Additive stacking: takes another flat 10% of the Base Cost off the total
              promo_price = max(0.0, promo_price - (base_cost * 0.10))
              note += " - Platinum Flat 10%"


          note += np2p_note


      # --- STEP 2: PRO-RATA CREDIT (Trade-in) ---
      credit_amount = 0.0
      if receipt == "Upsell":
          if self.app and getattr(self.app, "global_proforma_var",
                                  tk.StringVar(value="No")).get() == "Yes":
              note += " [Global Proforma Adj Applied]"
          else:


              upsell_notes = []
              for u in upsell_services:
                  run_svc = u["svc"]
                  u_ldp = self._parse_num(u["ldp_raw"]) or 0.0
                  run_tenure_days = 365
                  for r in self.sheet_data:
                      if str(r.get(ColumnMap.svc_concat, "")).strip() == run_svc:
                          td = self._parse_num(r.get(ColumnMap.tenure_days, 0))
                          if td and td > 0: run_tenure_days = td
                          break
                  run_tenure_days = max(1, run_tenure_days)
                  effective_days_used = run_tenure_days
                  days_consumed = 0
                  try:
                      start_date = datetime.strptime(u["r_date"], "%d/%m/%Y")
                      end_date = datetime.strptime(u["e_date"], "%d/%m/%Y")
                      days_consumed = max(0, (end_date - start_date).days - 8)
                      effective_days_used = days_consumed
                  except Exception as e:
                      pass


                  star_leader_svcs = ["im star", "im leader", "preferred star", "preferred leader"]
                  is_new_sl_3yr = any(s in svc_lower for s in star_leader_svcs) and ("3" in ten_lower)
                  is_old_sl_1yr = any(s in run_svc.lower() for s in star_leader_svcs) and (run_tenure_days <= 366)


                  # --- NEW DYNAMIC NON-PRO TO PRO MATCHER (Base Service Only) ---
                  new_svc_full = str(row.get(ColumnMap.svc_concat, "")).strip().lower()


                  # Isolate the base service names (e.g., "Maxi-1-1 Year-" becomes "maxi")
                  old_base = run_svc.lower().split("-")[0].strip()
                  new_base = new_svc_full.split("-")[0].strip()


                  # Remove "pro" from the new base to see if it perfectly matches the old base
                  new_base_no_pro = new_base.replace("pro", "").strip()


                  is_same_svc_pro_upgrade = ("pro" not in old_base) and ("pro" in new_base) and (
                          new_base_no_pro == old_base)


                  if matrix_flat_tradein:
                      upsell_notes.append(f"[{run_svc.split('-')[0].upper()} -> Flat Matrix Swap Applied]")
                  elif is_same_svc_pro_upgrade:
                      # Overrides dropdown choice, gives 0 financial credit, and retains days 1:1
                      remaining_days = max(0, run_tenure_days - days_consumed)
                      upsell_notes.append(f"[{old_base.upper()} -> Pro: +{remaining_days} Days Retained 1:1]")
                  elif is_new_sl_3yr and is_old_sl_1yr and effective_days_used <= 120 and u_ldp > 0:
                      credit_amount += u_ldp
                      upsell_notes.append(f"[{run_svc} 100% Cr: {u_ldp:,.0f}]")
                  elif u_ldp > 0 and days_consumed >= 0:
                      old_daily_rate = u_ldp / run_tenure_days
                      amount_consumed = days_consumed * old_daily_rate
                      c_amt = max(0.0, u_ldp - amount_consumed)
                      if u["adj_type"] == "Tenure Adj":
                          new_td = self._parse_num(row.get(ColumnMap.tenure_days, 0))
                          new_td = new_td if (new_td and new_td > 0) else 365.0
                          new_daily_rate = base_cost / new_td if new_td > 0 else 1.0
                          extra_days = int(c_amt / new_daily_rate)
                          upsell_notes.append(f"[{run_svc} -> +{extra_days} Days Added]")
                      else:
                          credit_amount += c_amt
                          upsell_notes.append(f"[{run_svc} ProRata: {c_amt:,.0f}]")
              if credit_amount > 0:
                  note += f" - Total Credit {credit_amount:,.0f}"
              if upsell_notes:
                  note += " " + " + ".join(upsell_notes)


      excess_credit = 0.0
      if credit_amount > promo_price:
          excess_credit = credit_amount - promo_price
          payable_amount = 0.0
      else:
          payable_amount = promo_price - credit_amount


      # Get Payment Discount percentage to pass to the main loop!
      raw_pay_disc = 0.0


      if global_payment == "Full":
          raw_pay_disc = self._parse_num(row.get(ColumnMap.discount, "")) or 0.0
      elif global_payment == "Part":
          raw_pay_disc = self._parse_num(row.get(ColumnMap.part_discount, "")) or 0.0


      # Convert raw number to a proper decimal percentage (e.g., 0.10)
      base_pay_disc = min(1.0, (raw_pay_disc / 100.0 if raw_pay_disc > 1 else raw_pay_disc))


      # Apply Cashback rule: Force to 2% ONLY IF the item is normally eligible for a payment discount
      if global_cb > 0:
          pay_disc = 0.02 if base_pay_disc > 0 else 0.0
      else:
          pay_disc = base_pay_disc


      # Return pre-payment-discount amount and the discount % to the main loop
      return mrp, payable_amount, note, excess_credit, pay_disc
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
       self.sheet_data    = []
       self.category_dump = []
       self.product_cards = []
       self.combo_data = []
       self.valid_till_data = [] # <--- NEW
       self.months_data = []
       self.matrix_data = []
       self.nonpro_data = []
       self.mdc_valid_till = None
       self.combo_valid_till = None
       self.ts_pro_mdc_valid_till = None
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
      self.deal_month_var = tk.StringVar(value="Jun'26")


      def on_month_shift(choice):
          ColumnMap.update_dynamic_keys(choice)


      self.deal_month_cb = ctk.CTkComboBox(
          top_inner, variable=self.deal_month_var,
          values=["Jun'26", "Jul'26", "Aug'26", "Sep'26", "Oct'26", "Nov'26", "Dec'26"],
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
      canvas.bind_all("<Button-4>", _mw_lin, add="+")
      canvas.bind_all("<Button-5>", _mw_lin, add="+")


      # FIXED: Binds horizontal swipe gestures/Shift+Scroll directly to the horizontal canvas layout tracker
      canvas.bind_all("<Shift-MouseWheel>", _mw_horiz, add="+")
      canvas.bind_all("<Button-6>", _mw_lin_horiz, add="+")
      canvas.bind_all("<Button-7>", _mw_lin_horiz, add="+")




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
   def _parse_global_dates(self):
       """Parses the Valid Till Date sheet and caches the expiry dates globally."""
       self.offer_20_valid_till = None
       self.offer_33_valid_till = None


       for r in self.valid_till_data:
           t = str(r.get(ValidTillMap.type_col, "")).strip().upper()
           date_str = str(r.get(ValidTillMap.valid_till, "")).strip()
           if not date_str or date_str.lower() in ["none", "nan", "-", ""]: continue
           try:
               if "T" in date_str:
                   parsed_date = datetime.fromisoformat(date_str.split(".")[0].replace("Z", ""))
               else:
                   try:
                       parsed_date = datetime.strptime(date_str, "%d-%b-%Y")
                   except ValueError:
                       parsed_date = datetime.strptime(date_str, "%d/%m/%Y")


               parsed_date = parsed_date.replace(hour=23, minute=59, second=59)


               # Assign to global variables based on the Type name
               if t == "MDC 1 YEAR RENEWAL" or t == "MDC RENEWAL 28K":
                   self.mdc_valid_till = parsed_date
               elif t == "COMBOS":
                   self.combo_valid_till = parsed_date
               elif t == "20% OFFER?":
                   self.offer_20_valid_till = parsed_date
               elif t == "33% OFFER?":
                   self.offer_33_valid_till = parsed_date
           except Exception:
               pass


   def _load_data(self):
       self.update()  # Paint the main blank UI first
       self.show_loading("Connecting to Google Sheets...\nPlease Wait.")


       try:
           self.sheet_data = load_sheet_data()
           self.category_dump = load_category_dump()
           self.combo_data = load_combo_data()
           self.valid_till_data = load_valid_till_data()
           self.months_data = load_months_data()
           self.matrix_data = load_matrix_data()
           self.nonpro_data = load_nonpro_data()
           self.priority_data = load_priority_data()  # <--- NEW
           self._parse_global_dates()


           # Set the initial dynamic keys based on the hardcoded default
           ColumnMap.update_dynamic_keys(self.deal_month_var.get())


           # --- CRITICAL FIX: Add the first deal card to the screen ---
           self._refresh_form()


       except Exception as e:
           messagebox.showerror("Error", "Could not connect to Google Sheets. Please restart.")
       finally:
           self.hide_loading()  # Remove the popup when done




   def _reload_sheet_data(self):
      """Fetches fresh data from Google Sheets without restarting the app."""
      self.status_var.set("⏳  Fetching latest data...")
      self.status_lbl.configure(text_color="#b2dfdb")
      self.update_idletasks()  # Force UI to show the loading message


      # Download fresh data
      self.sheet_data = load_sheet_data()
      self.category_dump = load_category_dump()
      self.combo_data = load_combo_data()
      self.valid_till_data = load_valid_till_data()
      self.matrix_data = load_matrix_data()
      self.nonpro_data = load_nonpro_data()
      self.priority_data = load_priority_data()  # <--- NEW
      self._parse_global_dates()


      # Ensures the columns map correctly when you hit the Refresh button
      ColumnMap.update_dynamic_keys(self.deal_month_var.get())


      if self.sheet_data:
          self.status_var.set(f"✓  {len(self.sheet_data)} records (Refreshed)")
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
       if not self.sheet_data:
           messagebox.showwarning(
               "No Data", "Sheet data not loaded yet.")  # <--- The missing ')' was right here!
           return


       self.card_counter += 1
       card = ProductCard(
           self.cards_container, self.sheet_data,
           self.card_counter, self._remove_card,
           on_change_cb=None,
           category_dump=self.category_dump,
           app_instance=self,  # <--- NEW
       )
       card.pack(fill="x", pady=5)
       self.product_cards.append(card)




   def _remove_card(self, card):
      self.product_cards.remove(card)
      card.destroy()




   def _show_debug(self):
      win = ctk.CTkToplevel(self)
      win.title("Debug — Column Mapping")
      win.geometry("520x400")
      win.configure(fg_color=WHITE)
      ctk.CTkFrame(win, fg_color=TEAL,
                   height=3, corner_radius=0).pack(fill="x")
      ctk.CTkLabel(win, text="  Sheet Column Mapping",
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
      if not self.sheet_data:
          txt.insert("end", "No data loaded yet.")
      else:
          keys = list(self.sheet_data[0].keys())
          txt.insert("end",
                      f"Rows loaded  :  {len(self.sheet_data)}\n"
                      f"Columns      :  {len(keys)}\n\n"
                      "All columns:\n")
          for i, k in enumerate(keys, 1):
              txt.insert("end", f"  {i:2}.  {k!r}\n")
          txt.insert("end",
                      f"\nMapped to:\n"
                      f"  Category        →  {ColumnMap.category!r}\n"
                      f"  Service         →  {ColumnMap.service!r}\n"
                      f"  Tenure          →  {ColumnMap.tenure!r}\n"
                      f"  Price           →  {ColumnMap.price!r}\n"
                      f"  Renewal %       →  {ColumnMap.renewal_pct!r}\n"
                      f"  Full Pay Disc   →  {ColumnMap.discount!r}\n"
                      f"  Part Pay Disc   →  {ColumnMap.part_discount!r}\n"
                      f"  Remarks-1       →  {ColumnMap.remarks1!r}\n"
                      f"  Remarks-2       →  {ColumnMap.remarks2!r}\n")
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


          # RULE 3: Pre-process Cascading Deals
      try:
          # Converts dropdown "Jun'26" into a real datetime object for comparison
          active_month_date = datetime.strptime(self.deal_month_var.get(), "%b'%y")
      except Exception:
          active_month_date = datetime.today()


      is_20_active = True
      if getattr(self, "offer_20_valid_till", None): is_20_active = active_month_date <= self.offer_20_valid_till


      is_33_active = True
      if getattr(self, "offer_33_valid_till", None): is_33_active = active_month_date <= self.offer_33_valid_till


      target_cards = []
      for card in self.product_cards:
          row = card.get_sheet_row()
          if not row:
              continue


          offer_20_flag = str(row.get(ColumnMap.offer_20, "")).strip().upper()
          offer_33_flag = str(row.get(ColumnMap.offer_33, "")).strip().upper()


          # STRICT OPT-IN: Must have "Y" AND the active month must be within the Valid-Till date
          is_20_eligible = ("Y" in offer_20_flag) and is_20_active
          is_33_eligible = ("Y" in offer_33_flag) and is_33_active


          if is_20_eligible or is_33_eligible:
              target_cards.append(card)
      preferred_overrides = {}
      if target_cards:
          # 1. Parse UI Background Counters ("1+" mathematically triggers the top thresholds)
          sl_val = getattr(self, "active_sl_var", tk.StringVar(value="0")).get()
          base_star_count = 2 if sl_val == "1+" else int(sl_val)


          pref_val = getattr(self, "active_pref_var", tk.StringVar(value="0")).get()
          base_pref_count = 2 if pref_val == "1+" else int(pref_val)


          # Every active Preferred is implicitly an active IM Star+
          base_star_count += base_pref_count


          # 2. Add ALL Target Cards to the Waterfall (Including Renewals)
          eligibles = list(target_cards)


          # 3. Sort by Service Priority, then by Price Ascending (Tie-Breaker)
          def get_priority(c):
              svc = c.svc_var.get().strip().lower()
              for r in getattr(self, "priority_data", []):
                  if str(r.get(PriorityMap.service, "")).strip().lower() == svc:
                      p = c._parse_num(r.get(PriorityMap.rank, ""))
                      return p if p is not None else 9999
              return 9999  # Missing items default to lowest priority (get evaluated last)


          # Logic: Rank 1 goes first (burns slot). Rank 9999 goes last (steals discount).
          # Tie-Breaker: Cheapest goes first (burns slot). Expensive goes last (steals discount).
          eligibles.sort(key=lambda c: (get_priority(c), c.get_effective_base_cost()))


          # 4. Apply the Dynamic Waterfall logic matching your exact spreadsheet rules
          for c in eligibles:
              row = c.get_sheet_row()
              offer_20_flag = str(row.get(ColumnMap.offer_20, "")).strip().upper()
              offer_33_flag = str(row.get(ColumnMap.offer_33, "")).strip().upper()


              # Apply the Date flags to the final calculation variables
              is_20_eligible = ("Y" in offer_20_flag) and is_20_active
              is_33_eligible = ("Y" in offer_33_flag) and is_33_active


              # Stepping Stone Rule: Advance the background slot trackers based on individual item flags
              if is_20_eligible:
                  base_pref_count += 1
                  base_star_count += 1
              else:
                  base_star_count += 1


              # Evaluate position discount levels
              if base_star_count >= 3:
                  if is_33_eligible:
                      preferred_overrides[c] = 0.33
                  elif is_20_eligible:
                      preferred_overrides[c] = 0.20  # ANSWER TO Q1: Stagnate at 20% if slot >= 3 but 33% is banned
                  else:
                      preferred_overrides[c] = 0.0
              elif base_pref_count == 2:
                  if is_20_eligible:
                      preferred_overrides[c] = 0.20
                  else:
                      preferred_overrides[c] = 0.0  # ANSWER TO Q2: Land on Slot #2 with 0% discount if 20% is banned


      # =========================================================
      # PHASE 0.5: VALIDATE ALL CARDS FIRST
      # =========================================================
      for i, card in enumerate(self.product_cards):
          d = card.get_data()
          receipt = d.get("receipt_type", "")
          card_errors = []
          if not d["category"]: card_errors.append(f"Deal {i + 1}: select a Category")
          if not d["service"] or d["service"].startswith("—"): card_errors.append(
              f"Deal {i + 1}: select a Product")
          if not d["tenure"]: card_errors.append(f"Deal {i + 1}: select a Tenure")
          if not receipt: card_errors.append(f"Deal {i + 1}: select a Receipt Type")
          if d["category"] in CATS_NEEDING_CATNAME and not d.get("cat_name", "").strip():
              card_errors.append(f"Deal {i + 1}: select a Category Name")


          if receipt in ["Renewal", "Convert to MYR"]:
              ldp_val = str(d.get("ldp", "")).strip()
              if not ldp_val or card._parse_num(ldp_val) is None:
                  card_errors.append(f"Deal {i + 1}: enter a valid Last Deal (Rs) amount")


          if receipt == "Convert to MYR":
              card_row = card.get_sheet_row()
              if card_row:
                  myr_flag = str(card_row.get(ColumnMap.myr_applicable, "")).strip().upper()
                  if "Y" not in myr_flag:
                      card_errors.append(
                          f"Deal {i + 1}: '{d['service']}' is not authorized for MYR Conversion in {ColumnMap.month_var}")


          if receipt == "Upsell":
              is_global_proforma = getattr(self, "global_proforma_var", tk.StringVar(value="No")).get() == "Yes"
              if not is_global_proforma:
                  # Standard Upsell (Proforma = No) - Validate the running service array instead
                  if not getattr(card, "run_svc_data", []):
                      card_errors.append(f"Deal {i + 1}: add at least one running service")
                  for idx, (svc_v, ldp_v, r_dt_v, e_dt_v, adj_v) in enumerate(card.run_svc_data):
                      s_val, l_val, rd_val, ed_val = svc_v.get().strip(), ldp_v.get().strip(), r_dt_v.get().strip(), e_dt_v.get().strip()
                      if not s_val or s_val.startswith("—"): card_errors.append(
                          f"Deal {i + 1} (Svc {idx + 1}): select Svc")
                      if not l_val: card_errors.append(f"Deal {i + 1} (Svc {idx + 1}): enter LDP")
                      if not rd_val:
                          card_errors.append(f"Deal {i + 1} (Svc {idx + 1}): enter Start Date")
                      else:
                          try:
                              datetime.strptime(rd_val, "%d/%m/%Y")
                          except ValueError:
                              card_errors.append(f"Deal {i + 1} (Svc {idx + 1}): Start Date must be DD/MM/YYYY")
                      if rd_val and ed_val and "DD/MM" not in rd_val and "DD/MM" not in ed_val:
                          try:
                              if datetime.strptime(ed_val, "%d/%m/%Y") < datetime.strptime(rd_val, "%d/%m/%Y"):
                                  card_errors.append(
                                      f"Deal {i + 1} (Svc {idx + 1}): End Date cannot be before Start Date!")
                          except:
                              pass


          if card_errors:
              errors.extend(card_errors)


      if errors:
          messagebox.showerror("Required Fields Missing", "\n".join(f"  •  {e}" for e in errors))
          return


      # --- NEW: COMBO DETECTION (Multi-Track Mutually Exclusive Simulator) ---
      cart_svcs = set()
      for card in self.product_cards:
          row = card.get_sheet_row()
          if row:
              svc = str(row.get(ColumnMap.svc_combo_concat, "")).strip()
              if svc:
                  cart_svcs.add(svc)


      possible_pairs = []
      # Check combo validity using the Time Machine (Deal Month) Gatekeeper
      if global_cb <= 0:
          current_active_month = ColumnMap.month_var.strip().lower()


          for r in self.combo_data:
              # Gatekeeper: Does this combo belong to the active Deal Month?
              combo_months = str(get_dict_val(r, ComboMap.month, "")).strip().lower()
              if combo_months and combo_months not in ("none", "nan", "-"):
                  if current_active_month not in combo_months:
                      continue  # Skip this combo, it is not valid for the selected month!


              c1 = str(get_dict_val(r, ComboMap.svc_1, "")).strip()
              c2 = str(get_dict_val(r, ComboMap.svc_2, "")).strip()


              # Find all valid pairs available in the current cart
              if c1 and c2 and c1 in cart_svcs and c2 in cart_svcs and c1 != c2:
                  raw_disc = str(get_dict_val(r, ComboMap.discount, "")).strip().replace("%", "")
                  try:
                      disc_val = float(raw_disc) / 100.0 if float(raw_disc) > 1 else float(raw_disc)
                  except ValueError:
                      disc_val = 0.05
                  possible_pairs.append((set([c1, c2]), disc_val))


      # Recursive Generator: Find all valid permutations of mutually exclusive combos
      all_matchings = []


      def get_matchings(pairs, current_matching, used_svcs):
          all_matchings.append(current_matching)
          for j, (pair_set, disc) in enumerate(pairs):
              if not pair_set.intersection(used_svcs):
                  get_matchings(pairs[j + 1:], current_matching + [(pair_set, disc)], used_svcs.union(pair_set))


      get_matchings(possible_pairs, [], set())


      track_dicts = []
      for matching in all_matchings:
          d_combo = {}
          for pair_set, disc in matching:
              for s in pair_set:
                  d_combo[s] = max(d_combo.get(s, 0.0), disc)
          track_dicts.append(d_combo)


      # --- PHASE 1 & 1.5: MULTI-TRACK CART SIMULATION ---
      def generate_track_items(combo_dict):
          items = []
          for idx_card, card in enumerate(self.product_cards):
              d = card.get_data()
              receipt = d.get("receipt_type", "")
              promo_override = preferred_overrides.get(card, None)


              item_svc = ""
              card_row = card.get_sheet_row()
              if card_row:
                  item_svc = str(card_row.get(ColumnMap.svc_combo_concat, "")).strip()


              is_eligible = item_svc in combo_dict
              item_disc = combo_dict.get(item_svc, 0.0)


              mrp, pre_pay_amt, note, excess_credit, pay_disc = card.compute_map(
                  receipt, promo_override, global_payment, global_cb,
                  apply_combo_math=is_eligible, combo_discount=item_disc
              )
              items.append({
                  "index": idx_card, "card": card, "d": d, "mrp": mrp, "subtotal": pre_pay_amt,
                  "note": note, "excess_credit": excess_credit, "pay_disc": pay_disc
              })


          # Phase 1.5: Spillover inside the specific track
          tot_excess = sum(x["excess_credit"] for x in items)


          # Inject the Global Proforma Amount into the total pre-tax pool!
          if getattr(self, "global_proforma_var", tk.StringVar(value="No")).get() == "Yes":
              tot_excess += global_adj_amt


          if tot_excess > 0:
              items.sort(key=lambda x: x["subtotal"], reverse=True)
              for x in items:
                  if tot_excess <= 0: break
                  if x["subtotal"] > 0:
                      deduct = min(x["subtotal"], tot_excess)
                      x["subtotal"] -= deduct
                      tot_excess -= deduct
                      if deduct > 0:
                          x["note"] += f"  [Spillover Credit: -{deduct:,.0f}]"


          items.sort(key=lambda x: x["index"])
          cart_total = sum(x["subtotal"] for x in items)
          total_remaining_excess = sum(x["excess_credit"] for x in items)


          # Tie-breaker tuple
          effective_cart_cost = (cart_total, -total_remaining_excess)
          return items, effective_cart_cost


      # Simulate EVERY track permutation and crown the absolute cheapest winner
      best_items = None
      best_cost = (float('inf'), float('inf'))


      for combo_dict in track_dicts:
          track_items, track_cost = generate_track_items(combo_dict)
          if track_cost < best_cost:
              best_cost = track_cost
              best_items = track_items


      deal_items = best_items


      # --- PHASE 2: PAYMENT DISCOUNT ---
      for item in deal_items:
          pd_val = item["pay_disc"]
          if pd_val > 0:
              item["subtotal"] = item["subtotal"] * (1 - pd_val)
              item["note"] += f" - PayDisc {pd_val * 100:.1f}%"


      deal_items.sort(key=lambda x: x["index"])


      # --- PHASE 3: TAX CALCULATION ---
      for item in deal_items:
          subtotal = item["subtotal"]
          gst_amount = subtotal * 0.18
          tds_amount = (subtotal * 0.02) if global_tds == "Yes" else 0.0
          item["final_map"] = subtotal + gst_amount - tds_amount


          item["note"] += " + 18% GST"
          if global_tds == "Yes": item["note"] += " - 2% TDS"


      # --- PHASE 4: POST-TAX CASHBACK SPILLOVER ---
      total_post_tax = sum(item["final_map"] for item in deal_items)
      cb_remaining = global_cb
      cashback_warning = False


      if global_cb > total_post_tax and total_post_tax > 0:
          cashback_warning = True


      deal_items.sort(key=lambda x: x["final_map"], reverse=True)
      for item in deal_items:
          if cb_remaining <= 0: break
          if item["final_map"] > 0:
              deduct = min(item["final_map"], cb_remaining)
              item["final_map"] -= deduct
              cb_remaining -= deduct
              if deduct > 0: item["note"] += f"  [Post-Tax CB: -{deduct:,.0f}]"


      deal_items.sort(key=lambda x: x["index"])


      # --- PHASE 5: FINAL ASSEMBLY ---
      rows = []
      for item in deal_items:
          d = item["d"]
          r1, r2, r3 = item["card"].get_remarks()


          d["payment_type"] = global_payment
          d["tds"] = global_tds
          d["cashback"] = cb_str if item["index"] == 0 else ""


          if cashback_warning and item["index"] == 0:
              warn_msg = f"[WARNING: Cashback (Rs {global_cb:,.0f}) exceeded total Post-Tax MAP (Rs {total_post_tax:,.0f}).]"
              r1 = f"{warn_msg} {r1}".strip()
              item["note"] += " [Capped at 0]"


          rows.append({
              **d, "price": item["mrp"], "map": item["final_map"], "note": item["note"],
              "remarks1": r1, "remarks2": r2, "remarks3": r3
          })


      total_mrp = sum(r["price"] for r in rows)
      if total_mrp >= 100000.0 and rows:
          existing_remark = rows[0].get("remarks1", "").strip()
          msg = "[OVERALL ORDER]: Eligible for 10% Cashback."
          rows[0]["remarks1"] = f"{msg} {existing_remark}" if existing_remark else msg


      # --- SMART DATE FETCHER ---
      # Find the exact date picked in the first Upsell row
      actual_receipt_date = "N/A"
      for card in self.product_cards:
          if card.receipt_type.get() == "Upsell" and getattr(card, "run_svc_data", []):
              # Index [2] is r_dt_var (Start Date). Index [3] is e_dt_var (End Date).
              rd = card.run_svc_data[0][3].get().strip()
              if rd:
                  actual_receipt_date = rd
                  break


      # 1. Quietly log the data to Google Sheets
      self._log_order_to_sheet(glid, actual_receipt_date, rows)


      # 2. Render the visual summary for the user
      self._render_summary(glid, rows)


   def _log_order_to_sheet(self, glid, receipt_date, rows):
      """Sends the verified order data to Google Sheets."""
      self.status_var.set("⏳  Logging data to sheet...")
      self.update_idletasks()  # Force UI update


      # Format the data cleanly for the JSON payload
      # Format the data cleanly for the JSON payload
      deals_payload = []
      for i, r in enumerate(rows):
          deals_payload.append({
              "deal_num": i + 1,
              "receipt_type": r.get("receipt_type", ""),
              "category": r.get("category", ""),
              "service": r.get("service", ""),
              "tenure": r.get("tenure", ""),
              "payment_type": r.get("payment_type", ""),
              "tds": r.get("tds", "No"),
              "ldp": r.get("ldp", ""),  # Contains Upsell running services/amounts as a smart string
              "mrp": r["price"],
              "map": r["map"],
              "cashback": r.get("cashback", ""),
              "note": r.get("note", ""),


              # Secondary UI inputs
              "cat_name": r.get("cat_name", ""),
              "cat_value": r.get("cat_value", ""),
              "cat_dist": r.get("cat_dist", ""),
              "package": r.get("package", ""),
              "last_deal_tenure": r.get("last_deal_tenure", ""),
              "proforma_adj": r.get("proforma_adj", ""),
              "adj_svc_2": r.get("adj_svc_2", ""),   # <--- NEW
              "adj_svc_3": r.get("adj_svc_3", ""),


              # Engine Outputs
              "remarks1": r.get("remarks1", ""),
              "remarks2": r.get("remarks2", ""),
              "remarks3": r.get("remarks3", "")
          })


      payload = {
          "action": "log_order",
          "user": self.user_name,
          "instance_id": self.instance_id,
          "glid": glid,
          "receipt_date": receipt_date,


          # --- NEW: Explicitly attaching Global Setting inputs ---
          "active_sl": self.active_sl_var.get(),
          "active_pref": self.active_pref_var.get(),


          "deals": deals_payload
      }


      # --- STEP 4: LOADING SCREEN ADDED HERE ---
      self.show_loading("Saving logs to Google Sheets...\nPlease Wait")
      try:
          # Send the POST request to the Apps Script URL
          response = requests.post(APPS_SCRIPT_URL, json=payload, timeout=15)
          result = response.json()


          self.hide_loading()  # <--- Removes popup when done downloading


          if result.get("status") == "success":
              # Silently update the status bar in the top right
              self.status_var.set(f"✓  GLID {glid} Logged Successfully")
          else:
              err_msg = result.get("message", "Unknown error")
              messagebox.showerror("Logging Failed",
                                   f"Logs couldn't be printed in Google Sheet. Please re-calculate.\nError: {err_msg}")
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
      email = self.email_var.get().strip()
      if not email:
          self.result_var.set("⚠  Please enter your email address.")
          self.result_lbl.configure(text_color=ORANGE)
          return
      row = get_user_by_email(self.credentials, email)
      if row:
          pwd = str(row.get("Password", "")).strip()
          self.result_var.set(f"✓  Your password is:   {pwd}")
          self.result_lbl.configure(text_color=GREEN_OK)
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
      self.credentials = load_credentials()
      if self.credentials:
          self.status_var.set(
              f"✓  Connected  —  {len(self.credentials)} users loaded")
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




      ok, matched_row = verify_login(self.credentials, username, password)
      if ok:
          self.err_var.set("")
          # Determine display name: prefer Name col, fallback to email prefix
          display_name = ""
          if matched_row:
              display_name = (
                  str(matched_row.get("Name", "")).strip()
                  or str(matched_row.get("Username", "")).strip()
                  or str(matched_row.get("User Name", "")).strip()
                  or username.split("@")[0].replace(".", " ").title()
              )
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
          txt.insert("end", "Testing URLs...\n\n")




          urls = [
              ("?action=data&sheet=Credentials",
               APPS_SCRIPT_URL + "?action=data&sheet=Credentials"),
              ("?sheet=Credentials",
               APPS_SCRIPT_URL + "?sheet=Credentials"),
          ]
          for label, url in urls:
              txt.insert("end", f"URL: {label}\n")
              try:
                  r    = requests.get(url, timeout=10)
                  data = r.json()
                  if isinstance(data, list):
                      txt.insert("end",
                                  f"  ✓  Got {len(data)} rows\n")
                      if data:
                          keys = list(data[0].keys())
                          txt.insert("end",
                                      f"  Columns: {keys}\n")
                          txt.insert("end",
                                      f"  Row 1 sample: {dict(data[0])}\n")
                  elif isinstance(data, dict):
                      txt.insert("end",
                                  f"  ✗  Got dict: {data}\n")
                  else:
                      txt.insert("end",
                                  f"  ✗  Unexpected: {type(data)}\n")
              except Exception as e:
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

