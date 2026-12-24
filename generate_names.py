import itertools, re, sqlite3, os, random, string, glob
from datetime import datetime
import pandas as pd

DB_FILE = "product_db.sqlite"
ADMIN_PHONE = "9591708018"
INPUT_FOLDER = "input"

def get_conn():
    conn = sqlite3.connect(DB_FILE, timeout=30, check_same_thread=False)
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=30000;")
    except: pass
    return conn

def clean_text(x):
    if x is None or str(x).strip().lower() in ["nan", "none", ""]:
        return ""
    return str(x).strip()

def format_price(val):
    val = clean_text(val)
    if val == "": return ""
    if "rs" in val.lower(): return val
    try:
        f = float(val)
        if f.is_integer(): val = str(int(f))
        return f"{val} Rs"
    except: return val

def split_values(cell):
    cell = clean_text(cell)
    if cell == "": return [""]
    return [clean_text(p) for p in cell.split(",") if clean_text(p) != ""] or [""]

def get_val(row, *names):
    for n in names:
        if n in row and clean_text(row.get(n, "")) != "":
            return clean_text(row.get(n, ""))
    for k in row.keys():
        if str(k).strip().lower().replace(" ", "") in [n.lower().replace(" ", "") for n in names]:
            if clean_text(row.get(k, "")) != "":
                return clean_text(row.get(k, ""))
    return ""
_get_val = get_val

def generate_next_id(prefix, table, id_col, conn=None, cur=None):
    close_after = False
    if conn is None:
        conn = get_conn(); cur = conn.cursor(); close_after = True
    try:
        prefix_len = len(prefix) + 1
        cur.execute(f"SELECT MAX(CAST(SUBSTR({id_col}, ?) AS INTEGER)) FROM {table}", (prefix_len,))
        row = cur.fetchone()
        max_num = row[0] if row and row[0] is not None else 0
        while True:
            max_num += 1
            new_id = f"{prefix}{max_num:03d}"
            cur.execute(f"SELECT 1 FROM {table} WHERE {id_col}=?", (new_id,))
            if not cur.fetchone():
                break
        return new_id
    finally:
        if close_after: conn.close()

def is_missing_image_value(img):
    if img is None: return True
    v = str(img).strip().lower()
    return v in ["", "no image", "no image found", "none", "nan", "null"]

def generate_products(df, chosen_columns):
    if not chosen_columns: chosen_columns = list(df.columns)
    cols = [c for c in chosen_columns if c in df.columns]
    col_options = []
    for col in cols:
        opts = []
        for val in df[col].tolist(): opts.extend(split_values(val))
        seen, uniq = set(), []
        for o in opts:
            if o not in seen: seen.add(o); uniq.append(o)
        if not uniq: uniq = [""]
        col_options.append(uniq)
    combos = list(itertools.product(*col_options))
    if len(combos) > 2000: combos = combos[:2000]
    rows = []
    for combo in combos:
        parts = []
        for col_name, val in zip(cols, combo):
            if "price" in col_name.lower() or "mrp" in col_name.lower(): val = format_price(val)
            parts.append(val)
        product_name = re.sub(r"\s+", " ", " ".join([p for p in parts if p != ""])).strip()
        if product_name:
            d = {"Product Name": product_name}
            for c, v in zip(cols, combo): d[c] = v
            rows.append(d)
    result = pd.DataFrame(rows)
    if "Product Name" in result.columns:
        result = result[["Product Name"] + [c for c in result.columns if c != "Product Name"]]
    return result

def init_db():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS users (user_id TEXT PRIMARY KEY, full_name TEXT, phone TEXT UNIQUE, email TEXT, shop_name TEXT, city TEXT, password TEXT, role TEXT, created_at TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS brands (brand_id TEXT PRIMARY KEY, brand_name TEXT UNIQUE)")
    cur.execute("CREATE TABLE IF NOT EXISTS item_types (item_id TEXT PRIMARY KEY, item_type TEXT UNIQUE, image_url TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS sizes (size_id TEXT PRIMARY KEY, size_name TEXT UNIQUE)")
    cur.execute("CREATE TABLE IF NOT EXISTS colours (colour_id TEXT PRIMARY KEY, colour_name TEXT UNIQUE)")
    cur.execute("CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY AUTOINCREMENT, product_name TEXT, brand_id TEXT, item_id TEXT, image_url TEXT, created_at TEXT, user_id TEXT)")
    try:
        cur.execute("PRAGMA table_info(history)")
        cols = [c[1] for c in cur.fetchall()]
        if "user_id" not in cols:
            cur.execute("ALTER TABLE history ADD COLUMN user_id TEXT")
    except: pass
    cur.execute("CREATE TABLE IF NOT EXISTS missing_images (id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT, item_type TEXT, product_name TEXT, created_at TEXT, status TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS product_images (id INTEGER PRIMARY KEY AUTOINCREMENT, brand_name TEXT, item_type TEXT, packing_type TEXT, colour_name TEXT DEFAULT '', image_url TEXT, UNIQUE(brand_name, item_type, packing_type, colour_name))")
    try:
        cur.execute("PRAGMA table_info(product_images)")
        cols = [c[1] for c in cur.fetchall()]
        if "colour_name" not in cols:
            cur.execute("ALTER TABLE product_images ADD COLUMN colour_name TEXT DEFAULT ''")
    except: pass
    conn.commit(); conn.close()

def get_brands():
    init_db(); conn = get_conn()
    df = pd.read_sql("SELECT brand_id, brand_name FROM brands ORDER BY brand_id", conn); conn.close(); return df

def get_item_types():
    init_db(); conn = get_conn()
    df = pd.read_sql("SELECT item_id, item_type, image_url FROM item_types ORDER BY item_id", conn); conn.close(); return df

def get_sizes():
    init_db(); conn = get_conn()
    df = pd.read_sql("SELECT size_id, size_name FROM sizes ORDER BY size_id", conn); conn.close(); return df

def get_colours():
    init_db(); conn = get_conn()
    df = pd.read_sql("SELECT colour_id, colour_name FROM colours ORDER BY colour_id", conn); conn.close(); return df

def get_product_images():
    init_db(); conn = get_conn()
    try: df = pd.read_sql("SELECT id, brand_name, item_type, packing_type, colour_name, image_url FROM product_images ORDER BY id", conn)
    except: df = pd.DataFrame(columns=["id","brand_name","item_type","packing_type","colour_name","image_url"])
    conn.close(); return df

def _fetch_image(cur, sql, params):
    cur.execute(sql, params)
    r = cur.fetchone()
    if r and not is_missing_image_value(r[0]):
        return clean_text(r[0])
    return ""

def get_image_url_by_brand_type_packing(brand, item_type, packing, colour=""):
    """STRICT Colour Rule: If colour given, NEVER return different colour. Return '' if no exact colour match."""
    brand = clean_text(brand); item_type = clean_text(item_type); packing = clean_text(packing); colour = clean_text(colour)
    if not item_type: return ""
    init_db(); conn = get_conn(); cur = conn.cursor()
    # --- COLOUR GIVEN : STRICT ---
    if colour != "":
        if brand and packing:
            img = _fetch_image(cur, "SELECT image_url FROM product_images WHERE LOWER(TRIM(brand_name))=LOWER(TRIM(?)) AND LOWER(TRIM(item_type))=LOWER(TRIM(?)) AND LOWER(TRIM(packing_type))=LOWER(TRIM(?)) AND LOWER(TRIM(colour_name))=LOWER(TRIM(?))", (brand, item_type, packing, colour))
            if img: conn.close(); return img
        if packing:
            img = _fetch_image(cur, "SELECT image_url FROM product_images WHERE (brand_name IS NULL OR TRIM(brand_name)='') AND LOWER(TRIM(item_type))=LOWER(TRIM(?)) AND LOWER(TRIM(packing_type))=LOWER(TRIM(?)) AND LOWER(TRIM(colour_name))=LOWER(TRIM(?))", (item_type, packing, colour))
            if img: conn.close(); return img
        if brand:
            img = _fetch_image(cur, "SELECT image_url FROM product_images WHERE LOWER(TRIM(brand_name))=LOWER(TRIM(?)) AND LOWER(TRIM(item_type))=LOWER(TRIM(?)) AND LOWER(TRIM(colour_name))=LOWER(TRIM(?))", (brand, item_type, colour))
            if img: conn.close(); return img
        img = _fetch_image(cur, "SELECT image_url FROM product_images WHERE (brand_name IS NULL OR TRIM(brand_name)='') AND LOWER(TRIM(item_type))=LOWER(TRIM(?)) AND LOWER(TRIM(colour_name))=LOWER(TRIM(?))", (item_type, colour))
        if img: conn.close(); return img
        conn.close(); return ""  # DO NOT show wrong colour
    # --- COLOUR BLANK : GENERIC FALLBACK ---
    if brand and packing:
        img = _fetch_image(cur, "SELECT image_url FROM product_images WHERE LOWER(TRIM(brand_name))=LOWER(TRIM(?)) AND LOWER(TRIM(item_type))=LOWER(TRIM(?)) AND LOWER(TRIM(packing_type))=LOWER(TRIM(?))", (brand, item_type, packing))
        if img: conn.close(); return img
    if brand and not packing:
        img = _fetch_image(cur, "SELECT image_url FROM product_images WHERE LOWER(TRIM(brand_name))=LOWER(TRIM(?)) AND LOWER(TRIM(item_type))=LOWER(TRIM(?)) AND (packing_type IS NULL OR TRIM(packing_type)='')", (brand, item_type))
        if img: conn.close(); return img
    if not brand and packing:
        img = _fetch_image(cur, "SELECT image_url FROM product_images WHERE (brand_name IS NULL OR TRIM(brand_name)='') AND LOWER(TRIM(item_type))=LOWER(TRIM(?)) AND LOWER(TRIM(packing_type))=LOWER(TRIM(?))", (item_type, packing))
        if img: conn.close(); return img
    if brand:
        img = _fetch_image(cur, "SELECT image_url FROM product_images WHERE LOWER(TRIM(brand_name))=LOWER(TRIM(?)) AND LOWER(TRIM(item_type))=LOWER(TRIM(?))", (brand, item_type))
        if img: conn.close(); return img
    img = _fetch_image(cur, "SELECT image_url FROM product_images WHERE (brand_name IS NULL OR TRIM(brand_name)='') AND LOWER(TRIM(item_type))=LOWER(TRIM(?)) AND (packing_type IS NULL OR TRIM(packing_type)='') AND (colour_name IS NULL OR TRIM(colour_name)='')", (item_type,))
    conn.close()
    if img: return img
    return get_image_url_by_item(item_type)

def get_image_url_by_item(item_type):
    df = get_item_types()
    for _, row in df.iterrows():
        if clean_text(row["item_type"]).lower() == clean_text(item_type).lower():
            u = clean_text(row["image_url"])
            if is_missing_image_value(u): return ""
            return u
    return ""

def save_product_image(brand, item_type, packing, image_url, colour=""):
    init_db(); conn = get_conn(); cur = conn.cursor()
    brand = clean_text(brand); item_type = clean_text(item_type); packing = clean_text(packing); image_url = clean_text(image_url); colour = clean_text(colour)
    cur.execute("SELECT id FROM product_images WHERE LOWER(TRIM(brand_name))=LOWER(TRIM(?)) AND LOWER(TRIM(item_type))=LOWER(TRIM(?)) AND LOWER(TRIM(packing_type))=LOWER(TRIM(?)) AND LOWER(TRIM(COALESCE(colour_name,'')))=LOWER(TRIM(?))", (brand, item_type, packing, colour))
    r = cur.fetchone()
    if r: cur.execute("UPDATE product_images SET image_url=? WHERE id=?", (image_url, r[0]))
    else: cur.execute("INSERT INTO product_images (brand_name, item_type, packing_type, colour_name, image_url) VALUES (?,?,?,?,?)", (brand, item_type, packing, colour, image_url))
    if not brand and not packing and not colour:
        cur.execute("UPDATE item_types SET image_url=? WHERE LOWER(TRIM(item_type))=LOWER(TRIM(?))", (image_url, item_type))
    conn.commit()
    try:
        cur.execute("SELECT brand_id FROM brands WHERE LOWER(TRIM(brand_name))=LOWER(TRIM(?))", (brand,))
        br = cur.fetchone(); bid = br[0] if br else ""
        cur.execute("SELECT item_id FROM item_types WHERE LOWER(TRIM(item_type))=LOWER(TRIM(?))", (item_type,))
        it = cur.fetchone(); iid = it[0] if it else ""
        if iid:
            cur.execute("SELECT id, product_name, brand_id FROM history WHERE item_id=? AND (image_url IS NULL OR TRIM(image_url)='' OR LOWER(TRIM(image_url)) IN ('no image','none','nan'))", (iid,))
            rows = cur.fetchall()
            fixed = 0
            for hid, pname, hbid in rows:
                if brand and hbid != bid: continue
                if packing and packing.lower() not in str(pname).lower(): continue
                if colour and colour.lower() not in str(pname).lower(): continue
                cur.execute("UPDATE history SET image_url=? WHERE id=?", (image_url, hid))
                fixed += 1
            if brand:
                cur.execute("UPDATE missing_images SET status='Fixed' WHERE LOWER(TRIM(item_type))=LOWER(TRIM(?))", (item_type,))
            conn.commit()
            print(f"[SAVE IMAGE] Fixed {fixed} History rows for {brand} | {item_type} | {packing} | {colour}")
    except Exception as e:
        print(f"[SAVE IMAGE] History update error: {e}")
    conn.close()

def get_missing_history():
    init_db(); conn = get_conn()
    hist = pd.read_sql("SELECT id, product_name, brand_id, item_id, image_url, created_at FROM history WHERE image_url IS NULL OR TRIM(image_url) = '' OR LOWER(TRIM(image_url)) IN ('no image','no image found','none','nan') ORDER BY id DESC", conn)
    brands = pd.read_sql("SELECT brand_id, brand_name FROM brands", conn)
    items = pd.read_sql("SELECT item_id, item_type FROM item_types", conn)
    conn.close()
    if hist.empty: return hist
    brand_map = dict(zip(brands["brand_id"], brands["brand_name"])) if not brands.empty else {}
    item_map = dict(zip(items["item_id"], items["item_type"])) if not items.empty else {}
    hist["Brand Name"] = hist["brand_id"].map(brand_map)
    hist["Item Type"] = hist["item_id"].map(item_map)
    return hist

def get_or_create_brand(brand_name, conn=None, cur=None):
    brand_name = clean_text(brand_name)
    if not brand_name: return None
    close_after = False
    if conn is None: conn = get_conn(); cur = conn.cursor(); close_after = True
    cur.execute("SELECT brand_id FROM brands WHERE LOWER(TRIM(brand_name))=LOWER(TRIM(?))", (brand_name,))
    r = cur.fetchone()
    if r:
        if close_after: conn.close()
        return r[0]
    nid = generate_next_id("BRD", "brands", "brand_id", conn, cur)
    cur.execute("INSERT OR IGNORE INTO brands (brand_id, brand_name) VALUES (?,?)", (nid, brand_name))
    if close_after: conn.commit(); conn.close()
    return nid

def get_or_create_item(item_type, image_url="", conn=None, cur=None):
    item_type = clean_text(item_type)
    if not item_type: return None
    close_after = False
    if conn is None: conn = get_conn(); cur = conn.cursor(); close_after = True
    cur.execute("SELECT item_id FROM item_types WHERE LOWER(TRIM(item_type))=LOWER(TRIM(?))", (item_type,))
    r = cur.fetchone()
    if r:
        if image_url and not is_missing_image_value(image_url): cur.execute("UPDATE item_types SET image_url=? WHERE item_id=?", (image_url, r[0]))
        if close_after: conn.commit(); conn.close()
        return r[0]
    nid = generate_next_id("ITM", "item_types", "item_id", conn, cur)
    img_to_save = "" if is_missing_image_value(image_url) else image_url
    cur.execute("INSERT OR IGNORE INTO item_types (item_id, item_type, image_url) VALUES (?,?,?)", (nid, item_type, img_to_save))
    if close_after: conn.commit(); conn.close()
    return nid

def get_or_create_size(size_name, conn=None, cur=None):
    size_name = clean_text(size_name)
    if not size_name: return None
    close_after = False
    if conn is None: conn = get_conn(); cur = conn.cursor(); close_after = True
    cur.execute("SELECT size_id FROM sizes WHERE LOWER(TRIM(size_name))=LOWER(TRIM(?))", (size_name,))
    r = cur.fetchone()
    if r:
        if close_after: conn.close()
        return r[0]
    nid = generate_next_id("SIZ", "sizes", "size_id", conn, cur)
    cur.execute("INSERT OR IGNORE INTO sizes (size_id, size_name) VALUES (?,?)", (nid, size_name))
    if close_after: conn.commit(); conn.close()
    return nid

def get_or_create_colour(colour_name, conn=None, cur=None):
    colour_name = clean_text(colour_name)
    if not colour_name: return None
    close_after = False
    if conn is None: conn = get_conn(); cur = conn.cursor(); close_after = True
    cur.execute("SELECT colour_id FROM colours WHERE LOWER(TRIM(colour_name))=LOWER(TRIM(?))", (colour_name,))
    r = cur.fetchone()
    if r:
        if close_after: conn.close()
        return r[0]
    nid = generate_next_id("CLR", "colours", "colour_id", conn, cur)
    cur.execute("INSERT OR IGNORE INTO colours (colour_id, colour_name) VALUES (?,?)", (nid, colour_name))
    if close_after: conn.commit(); conn.close()
    return nid

def save_history(result_df, user_id=""):
    init_db(); conn = get_conn(); cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        for _, row in result_df.iterrows():
            brand = get_val(row, "Brand Name", "Brand")
            item = get_val(row, "Item Type", "Item", "Product Type")
            packing = get_val(row, "Packing Type", "Packing", "PackingType")
            colour = get_val(row, "Colour", "Color")
            img_raw = clean_text(row.get("Image URL", "")) if "Image URL" in row else ""
            img = "" if is_missing_image_value(img_raw) else img_raw
            if not img and item: img = get_image_url_by_brand_type_packing(brand, item, packing, colour)
            bid = get_or_create_brand(brand, conn, cur) if brand else ""
            iid = get_or_create_item(item, "", conn, cur) if item else ""
            if "Size" in row and clean_text(row.get("Size","")):
                for s in split_values(row.get("Size","")): get_or_create_size(s, conn, cur)
            if "Colour" in row and clean_text(row.get("Colour","")):
                for c in split_values(row.get("Colour","")): get_or_create_colour(c, conn, cur)
            cur.execute("INSERT INTO history (product_name, brand_id, item_id, image_url, created_at, user_id) VALUES (?,?,?,?,?,?)", (row["Product Name"], bid, iid, img, now, str(user_id or "")))
            if item and is_missing_image_value(img):
                cur.execute("SELECT id FROM missing_images WHERE LOWER(TRIM(item_type))=LOWER(TRIM(?)) AND status='Pending'", (item,))
                if not cur.fetchone():
                    cur.execute("INSERT INTO missing_images (item_id, item_type, product_name, created_at, status) VALUES (?,?,?,?,?)", (iid, item, row["Product Name"], now, "Pending"))
        conn.commit()
    finally: conn.close()

def cleanup_duplicate_missing():
    init_db(); conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT LOWER(TRIM(item_type)), MIN(id) as keep_id, COUNT(*) as cnt FROM missing_images WHERE status='Pending' GROUP BY LOWER(TRIM(item_type)) HAVING COUNT(*) > 1")
    dup_groups = cur.fetchall(); deleted = 0
    for _, keep_id, cnt in dup_groups:
        cur.execute("SELECT item_type FROM missing_images WHERE id=?", (keep_id,))
        r = cur.fetchone()
        if not r: continue
        it = r[0]
        cur.execute("DELETE FROM missing_images WHERE LOWER(TRIM(item_type))=LOWER(TRIM(?)) AND id != ? AND status='Pending'", (it, keep_id))
        deleted += cur.rowcount
    conn.commit()
    cur.execute("SELECT COUNT(*) FROM missing_images WHERE status='Pending'")
    unique = cur.fetchone()[0]; conn.close(); return deleted, unique

def rescan_missing_images():
    init_db(); conn = get_conn(); cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute("DELETE FROM missing_images")
    cur.execute("SELECT item_id, item_type FROM item_types WHERE image_url IS NULL OR TRIM(image_url) = '' OR LOWER(TRIM(image_url)) IN ('no image','no image found','none','nan')")
    rows = cur.fetchall(); added = 0
    for item_id, item_type in rows:
        cur2 = conn.cursor(); cur2.execute("SELECT product_name FROM history WHERE item_id=? LIMIT 1", (item_id,)); pr = cur2.fetchone(); pname = pr[0] if pr else item_type
        cur.execute("INSERT INTO missing_images (item_id, item_type, product_name, created_at, status) VALUES (?,?,?,?,?)", (item_id, item_type, pname, now, "Pending")); added += 1
    conn.commit(); conn.close(); return added

def add_user(full_name, phone, email, shop_name, city, password):
    init_db(); conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT user_id FROM users WHERE phone=?", (clean_text(phone),))
    if cur.fetchone(): conn.close(); return False, "Phone already registered. Please Sign In."
    nid = generate_next_id("USR", "users", "user_id", conn, cur)
    role = "admin" if clean_text(phone) == ADMIN_PHONE else "user"
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute("INSERT OR IGNORE INTO users (user_id, full_name, phone, email, shop_name, city, password, role, created_at) VALUES (?,?,?,?,?,?,?,?,?)", (nid, clean_text(full_name), clean_text(phone), clean_text(email), clean_text(shop_name), clean_text(city), clean_text(password), role, now))
    conn.commit(); conn.close(); return True, f"Account created. User ID: {nid}. Role: {role}"

def check_login(phone, password):
    init_db(); conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT user_id, full_name, phone, email, shop_name, city, role FROM users WHERE phone=? AND password=?", (clean_text(phone), clean_text(password)))
    row = cur.fetchone(); conn.close(); return row

def get_user_by_id(uid):
    init_db(); conn = get_conn()
    df = pd.read_sql("SELECT user_id, full_name, phone, email, shop_name, city, role, created_at FROM users WHERE user_id=?", conn, params=(uid,)); conn.close(); return df

def get_all_users():
    init_db(); conn = get_conn()
    df = pd.read_sql("SELECT user_id, full_name, phone, email, shop_name, city, role, created_at FROM users ORDER BY user_id", conn); conn.close(); return df

def generate_otp(): return "".join(random.choices(string.digits, k=6))

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
def send_otp_email(to_email, otp, sender_email, sender_app_password):
    try:
        msg = MIMEMultipart(); msg["From"] = sender_email; msg["To"] = to_email; msg["Subject"] = "Your OTP - Product Name Generator"
        body = f"Hello,\n\nYour OTP for Product Name Generator Registration is: {otp}\n\nValid for 10 minutes. Do not share this OTP.\n\nThank you,\nProduct Name Generator Team"
        msg.attach(MIMEText(body, "plain"))
        server = smtplib.SMTP("smtp.gmail.com", 587); server.starttls(); server.login(sender_email, sender_app_password); server.send_message(msg); server.quit()
        return True, "OTP sent"
    except Exception as e: return False, f"Failed to send OTP: {str(e)}"

def find_input_file(patterns):
    if not os.path.exists(INPUT_FOLDER): return None
    files = glob.glob(os.path.join(INPUT_FOLDER, "*"))
    for f in files:
        low = os.path.basename(f).lower()
        for p in patterns:
            if p in low: return f
    return None

def read_excel_safe(path, logs):
    if not path or not os.path.exists(path):
        logs.append(f"NOT FOUND: {path} - File missing, skipping"); return None
    try:
        df = pd.read_excel(path, dtype=str).fillna("")
        df.columns = [c.strip() for c in df.columns]
        logs.append(f"FOUND: {os.path.basename(path)} - {len(df)} rows, Columns: {list(df.columns)}")
        return df
    except Exception as e:
        logs.append(f"ERROR reading {path}: {e}"); return None

def sync_from_excel():
    init_db(); logs = []
    logs.append(f"Checking folder: {os.path.abspath(INPUT_FOLDER)}")
    if not os.path.exists(INPUT_FOLDER):
        logs.append("ERROR: input folder does not exist. Create folder named 'input' in same folder as app.py"); return logs
    all_files = os.listdir(INPUT_FOLDER); logs.append(f"Files in input folder: {all_files}")
    path = find_input_file(["user"]); df = read_excel_safe(path, logs)
    if df is not None:
        conn = get_conn(); cur = conn.cursor(); count=0
        for _, r in df.iterrows():
            action = clean_text(r.get("Action", r.get("action", ""))).upper()
            uid = clean_text(r.get("User ID", r.get("User Id", r.get("user_id", ""))))
            phone = clean_text(r.get("Phone", r.get("phone", "")))
            if action == "ADD":
                if not phone: logs.append("User ADD skipped - Phone empty"); continue
                cur.execute("SELECT user_id FROM users WHERE phone=?", (phone,))
                if cur.fetchone(): logs.append(f"User ADD skipped - Phone {phone} already exists"); continue
                nid = generate_next_id("USR", "users", "user_id", conn, cur)
                role = clean_text(r.get("Role", r.get("role", "user"))) or "user"
                if phone == ADMIN_PHONE: role = "admin"
                cur.execute("INSERT OR IGNORE INTO users (user_id, full_name, phone, email, shop_name, city, password, role, created_at) VALUES (?,?,?,?,?,?,?,?,?)", (nid, clean_text(r.get("Full Name", r.get("full_name",""))), phone, clean_text(r.get("Email", r.get("email",""))), clean_text(r.get("Shop Name", r.get("shop_name",""))), clean_text(r.get("City", r.get("city",""))), clean_text(r.get("Password", r.get("password",""))), role, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
                logs.append(f"User ADD {phone} -> {nid}"); count+=1
            elif action == "MODIFY" and uid:
                cur.execute("UPDATE users SET full_name=?, phone=?, email=?, shop_name=?, city=?, password=?, role=? WHERE user_id=?", (clean_text(r.get("Full Name","")), clean_text(r.get("Phone","")), clean_text(r.get("Email","")), clean_text(r.get("Shop Name","")), clean_text(r.get("City","")), clean_text(r.get("Password","")), clean_text(r.get("Role","user")), uid))
                logs.append(f"User MODIFY {uid}"); count+=1
            elif action == "DELETE" and uid:
                cur.execute("DELETE FROM users WHERE user_id=?", (uid,)); logs.append(f"User DELETE {uid}"); count+=1
        conn.commit(); conn.close(); logs.append(f"Users Sync Done - {count} changes")
    path = find_input_file(["brand"]); df = read_excel_safe(path, logs)
    if df is not None:
        conn = get_conn(); cur = conn.cursor(); count=0
        for _, r in df.iterrows():
            action = clean_text(r.get("Action","")).upper(); bid = clean_text(r.get("Brand ID","")); bname = clean_text(r.get("Brand Name",""))
            if action == "ADD" and bname:
                cur.execute("SELECT brand_id FROM brands WHERE LOWER(TRIM(brand_name))=LOWER(TRIM(?))", (bname,))
                if cur.fetchone(): logs.append(f"Brand ADD skipped - {bname} exists"); continue
                nid = generate_next_id("BRD", "brands", "brand_id", conn, cur)
                cur.execute("INSERT OR IGNORE INTO brands (brand_id, brand_name) VALUES (?,?)", (nid, bname)); logs.append(f"Brand ADD {bname} -> {nid}"); count+=1
            elif action == "MODIFY" and bid and bname:
                cur.execute("UPDATE brands SET brand_name=? WHERE brand_id=?", (bname, bid)); logs.append(f"Brand MODIFY {bid} -> {bname}"); count+=1
            elif action == "DELETE" and bid:
                cur.execute("DELETE FROM brands WHERE brand_id=?", (bid,)); logs.append(f"Brand DELETE {bid}"); count+=1
        conn.commit(); conn.close(); logs.append(f"Brands Sync Done - {count} changes")
    path = find_input_file(["product", "03_"])
    if path and "05_" in os.path.basename(path): path = find_input_file(["03_"])
    df = read_excel_safe(path, logs)
    if df is not None:
        conn = get_conn(); cur = conn.cursor(); count=0
        for _, r in df.iterrows():
            action = clean_text(r.get("Action","")).upper(); iid = clean_text(r.get("Item ID","")); iname = clean_text(r.get("Item Type",""))
            if action == "ADD" and iname:
                cur.execute("SELECT item_id FROM item_types WHERE LOWER(TRIM(item_type))=LOWER(TRIM(?))", (iname,))
                if cur.fetchone(): logs.append(f"Item ADD skipped - {iname} exists"); continue
                nid = generate_next_id("ITM", "item_types", "item_id", conn, cur)
                cur.execute("INSERT OR IGNORE INTO item_types (item_id, item_type, image_url) VALUES (?,?,?)", (nid, iname, "")); logs.append(f"Item ADD {iname} -> {nid}"); count+=1
            elif action == "MODIFY" and iid and iname:
                cur.execute("UPDATE item_types SET item_type=? WHERE item_id=?", (iname, iid)); logs.append(f"Item MODIFY {iid} -> {iname}"); count+=1
            elif action == "DELETE" and iid:
                cur.execute("DELETE FROM item_types WHERE item_id=?", (iid,)); logs.append(f"Item DELETE {iid}"); count+=1
        conn.commit(); conn.close(); logs.append(f"Items Sync Done - {count} changes")
    path = find_input_file(["image"]); df = read_excel_safe(path, logs)
    if df is not None:
        conn = get_conn(); cur = conn.cursor(); count=0
        for _, r in df.iterrows():
            action = clean_text(r.get("Action","")).upper()
            iid = clean_text(r.get("Item ID","")); iname = clean_text(r.get("Item Type",""))
            file_name = clean_text(r.get("Image File Name", r.get("Image File","")))
            url = clean_text(r.get("Image URL", r.get("Image Url","")))
            bname = clean_text(r.get("Brand Name", r.get("Brand","")))
            packing = clean_text(r.get("Packing Type", r.get("Packing","")))
            colour = clean_text(r.get("Colour", r.get("Color","")))
            if not url:
                logs.append(f"Image skipped - No URL for {iname} {bname} {packing} {colour}"); continue
            if action in ("ADD","MODIFY"):
                if iname:
                    cur.execute("SELECT id FROM product_images WHERE LOWER(TRIM(brand_name))=LOWER(TRIM(?)) AND LOWER(TRIM(item_type))=LOWER(TRIM(?)) AND LOWER(TRIM(packing_type))=LOWER(TRIM(?)) AND LOWER(TRIM(COALESCE(colour_name,'')))=LOWER(TRIM(?))", (bname, iname, packing, colour))
                    ex = cur.fetchone()
                    if ex: cur.execute("UPDATE product_images SET image_url=? WHERE id=?", (url, ex[0]))
                    else: cur.execute("INSERT INTO product_images (brand_name, item_type, packing_type, colour_name, image_url) VALUES (?,?,?,?,?)", (bname, iname, packing, colour, url))
                    if not bname and not packing and not colour:
                        if iid: cur.execute("UPDATE item_types SET image_url=? WHERE item_id=?", (url, iid))
                        else: cur.execute("UPDATE item_types SET image_url=? WHERE LOWER(TRIM(item_type))=LOWER(TRIM(?))", (url, iname))
                    logs.append(f"Image {action} Brand:{bname or '(Any)'} | Type:{iname} | Packing:{packing or '(Any)'} | Colour:{colour or '(Any)'} | File:{file_name} -> {url}"); count+=1
                elif iid:
                    cur.execute("UPDATE item_types SET image_url=? WHERE item_id=?", (url, iid)); logs.append(f"Image {action} {iid} -> {url}"); count+=1
        conn.commit(); conn.close()
        if df is not None:
            for _, r in df.iterrows():
                iname2 = clean_text(r.get("Item Type","")); url2 = clean_text(r.get("Image URL","")); bname2 = clean_text(r.get("Brand Name","")); packing2 = clean_text(r.get("Packing Type","")); colour2 = clean_text(r.get("Colour", r.get("Color","")))
                if iname2 and url2: save_product_image(bname2, iname2, packing2, url2, colour2)
        logs.append(f"Images Sync Done - {count} changes")
    path = find_input_file(["size", "06_"]); df = read_excel_safe(path, logs)
    if df is not None:
        conn = get_conn(); cur = conn.cursor(); count=0
        for _, r in df.iterrows():
            action = clean_text(r.get("Action","")).upper(); sid = clean_text(r.get("Size ID","")); sname = clean_text(r.get("Size",""))
            if action == "ADD" and sname:
                cur.execute("SELECT size_id FROM sizes WHERE LOWER(TRIM(size_name))=LOWER(TRIM(?))", (sname,))
                if cur.fetchone(): logs.append(f"Size ADD skipped - {sname} exists"); continue
                nid = generate_next_id("SIZ", "sizes", "size_id", conn, cur)
                cur.execute("INSERT OR IGNORE INTO sizes (size_id, size_name) VALUES (?,?)", (nid, sname)); logs.append(f"Size ADD {sname} -> {nid}"); count+=1
            elif action == "MODIFY" and sid and sname:
                cur.execute("UPDATE sizes SET size_name=? WHERE size_id=?", (sname, sid)); logs.append(f"Size MODIFY {sid}"); count+=1
            elif action == "DELETE" and sid:
                cur.execute("DELETE FROM sizes WHERE size_id=?", (sid,)); logs.append(f"Size DELETE {sid}"); count+=1
        conn.commit(); conn.close(); logs.append(f"Sizes Sync Done - {count} changes")
    path = find_input_file(["colour", "color", "07_"]); df = read_excel_safe(path, logs)
    if df is not None:
        conn = get_conn(); cur = conn.cursor(); count=0
        for _, r in df.iterrows():
            action = clean_text(r.get("Action","")).upper(); cid = clean_text(r.get("Colour ID", r.get("Color ID",""))); cname = clean_text(r.get("Colour", r.get("Color","")))
            if action == "ADD" and cname:
                cur.execute("SELECT colour_id FROM colours WHERE LOWER(TRIM(colour_name))=LOWER(TRIM(?))", (cname,))
                if cur.fetchone(): logs.append(f"Colour ADD skipped - {cname} exists"); continue
                nid = generate_next_id("CLR", "colours", "colour_id", conn, cur)
                cur.execute("INSERT OR IGNORE INTO colours (colour_id, colour_name) VALUES (?,?)", (nid, cname)); logs.append(f"Colour ADD {cname} -> {nid}"); count+=1
            elif action == "MODIFY" and cid and cname:
                cur.execute("UPDATE colours SET colour_name=? WHERE colour_id=?", (cname, cid)); logs.append(f"Colour MODIFY {cid}"); count+=1
            elif action == "DELETE" and cid:
                cur.execute("DELETE FROM colours WHERE colour_id=?", (cid,)); logs.append(f"Colour DELETE {cid}"); count+=1
        conn.commit(); conn.close(); logs.append(f"Colours Sync Done - {count} changes")
    logs.append("SYNC COMPLETED"); return logs