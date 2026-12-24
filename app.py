import streamlit as st
import pandas as pd
import io, sqlite3, os, time
from datetime import datetime
from generate_names import *
from streamlit_cookies_controller import CookieController

init_db()
st.set_page_config(page_title="Just Work Foundation - Product Name Generator", layout="wide", page_icon="JW")
st.markdown("""
<style>
.main {background-color:#F6F8FA;}
h1,h2,h3 {color:#0F2A44; font-family:'Segoe UI',sans-serif;}
.stButton>button {background-color:#0F2A44; color:white; border-radius:6px; padding:8px 18px; font-weight:600; border:none;}
.stButton>button:hover {background-color:#0E7C7B; color:white;}
.stDownloadButton>button {background-color:#0E7C7B; color:white; border-radius:6px; font-weight:600;}
[data-testid="stSidebar"] {background-color:#0F2A44;}
[data-testid="stSidebar"] * {color:white !important;}
div[data-testid="stMetric"] {background:white; padding:12px; border-radius:8px; box-shadow:0 1px 3px rgba(0,0,0,0.1);}
a {color:#0E7C7B; font-weight:600;}
.jw-header {background: linear-gradient(90deg, #0F2A44 0%, #143A5A 60%, #0E7C7B 100%); padding:16px 20px; border-radius:10px; color:white; margin-bottom:16px;}
.jw-top {display:flex; align-items:center; gap:14px; flex-wrap:wrap;}
.jw-logo {width:56px; height:56px; min-width:56px; min-height:56px; border-radius:50%; background:white; color:#0F2A44; display:flex; align-items:center; justify-content:center; font-size:22px; font-weight:800; letter-spacing:1px; box-shadow:0 2px 8px rgba(0,0,0,0.25);}
.jw-foundation {font-size:12px; letter-spacing:3px; color:#7ED3CF; font-weight:700; text-transform:uppercase; margin:0;}
.jw-title {font-size:26px; font-weight:800; margin:2px 0 0 0; line-height:1.1; color:white;}
.jw-subtitle {font-size:14px; color:#B0C4D8; margin:2px 0 0 0;}
.jw-welcome {margin-top:12px; padding-top:12px; border-top:1px solid rgba(255,255,255,0.25); display:flex; flex-wrap:wrap; gap:8px 18px; font-size:13px; color:#EAF2F8;}
.jw-welcome b {color:white;}
.jw-footer {margin-top:30px; padding:14px 18px; background:#0F2A44; border-radius:8px; color:#B0C4D8; text-align:center; font-size:13px;}
.jw-footer b {color:white;}
.jw-footer a {color:#7ED3CF; text-decoration:none;}
</style>
""", unsafe_allow_html=True)

cookies = CookieController()
if "user" not in st.session_state: st.session_state.user = None
if "otp" not in st.session_state: st.session_state.otp = None
if "num_rows" not in st.session_state: st.session_state.num_rows = 3
if "auto_login_tried" not in st.session_state: st.session_state.auto_login_tried = False

def _get_val(row, *names):
    for n in names:
        if n in row and clean_text(row.get(n, "")) != "":
            return clean_text(row.get(n, ""))
    for k in row.keys():
        if str(k).strip().lower().replace(" ", "") in [n.lower().replace(" ", "") for n in names]:
            if clean_text(row.get(k, "")) != "":
                return clean_text(row.get(k, ""))
    return ""

def is_valid_image_url(url):
    if not url: return False
    u = str(url).strip()
    if u == "" or u.lower() in ["no image", "no image found", "none", "nan", "null"]: return False
    if not u.startswith("http://") and not u.startswith("https://"): return False
    if "login" in u.lower() or "signin" in u.lower(): return False
    return True

def clean_image_for_display(url):
    return str(url).strip() if is_valid_image_url(url) else "No Image"

def render_header(user=None):
    if user is None:
        welcome_html = """<div class="jw-welcome"><span>Secure Login | Product Master Management System</span><span>Write to us: <a href="mailto:hvudumala.88@gmail.com" style="color:#7ED3CF;">hvudumala.88@gmail.com</a></span></div>"""
    else:
        welcome_html = f"""<div class="jw-welcome"><span>Welcome, <b>{user['full_name']}</b></span><span>Shop: <b>{user['shop_name']}</b></span><span>Role: <b>{user['role'].upper()}</b></span><span>User ID: <b>{user['user_id']}</b></span><span>Write to us: <a href="mailto:hvudumala.88@gmail.com" style="color:#7ED3CF;">hvudumala.88@gmail.com</a></span></div>"""
    st.markdown(f"""<div class="jw-header"><div class="jw-top"><div class="jw-logo">JW</div><div><p class="jw-foundation">Just Work Foundation</p><p class="jw-title">Product Name Generator</p><p class="jw-subtitle">Product Master Management System</p></div></div>{welcome_html}</div>""", unsafe_allow_html=True)

def render_footer():
    st.markdown("""<div class="jw-footer"><b>Just Work Foundation</b> &nbsp;|&nbsp; Product Name Generator &nbsp;|&nbsp; Version 1.0 &nbsp;|&nbsp; Write to us: <a href="mailto:hvudumala.88@gmail.com">hvudumala.88@gmail.com</a><br><span style="font-size:12px; color:#8AA0B5;">Empowering Small Businesses With Simple, Affordable Technology</span></div>""", unsafe_allow_html=True)

def try_auto_login():
    if st.session_state.get("user") is not None: return True
    if st.session_state.get("auto_login_tried"): return False
    for attempt in range(5):
        try:
            all_cookies = None
            try: all_cookies = cookies.getAll()
            except: all_cookies = None
            saved_phone = None; saved_pwd = None
            if all_cookies:
                saved_phone = all_cookies.get("png_phone"); saved_pwd = all_cookies.get("png_pwd")
            if not saved_phone:
                try: saved_phone = cookies.get("png_phone"); saved_pwd = cookies.get("png_pwd")
                except: pass
            if saved_phone and saved_pwd:
                u = check_login(saved_phone, saved_pwd)
                if u:
                    st.session_state.user = {"user_id": u[0], "full_name": u[1], "phone": u[2], "email": u[3], "shop_name": u[4], "city": u[5], "role": u[6]}
                    return True
                else:
                    try: cookies.remove("png_user_id"); cookies.remove("png_phone"); cookies.remove("png_pwd")
                    except: pass
                    st.session_state.auto_login_tried = True; return False
            time.sleep(0.5)
        except: time.sleep(0.5); continue
    st.session_state.auto_login_tried = True; return False

if st.session_state.get("user") is None:
    with st.spinner("Restoring your session..."):
        _ok = try_auto_login()
    if _ok: st.rerun()

if st.session_state.user is None:
    render_header(None)
    st.markdown("<h2 style='text-align:center;'>Secure Login</h2>", unsafe_allow_html=True)
    tab_login, tab_reg = st.tabs(["Sign In", "Create New Account"])
    with tab_login:
        st.subheader("Sign In")
        phone = st.text_input("Phone Number", placeholder="Enter registered phone number")
        pwd = st.text_input("Password", type="password", placeholder="Enter password")
        if st.button("Sign In", use_container_width=True):
            u = check_login(phone, pwd)
            if u:
                st.session_state.user = {"user_id": u[0], "full_name": u[1], "phone": u[2], "email": u[3], "shop_name": u[4], "city": u[5], "role": u[6]}
                try: cookies.set("png_user_id", u[0], max_age=30*24*60*60, path="/"); cookies.set("png_phone", u[2], max_age=30*24*60*60, path="/"); cookies.set("png_pwd", pwd, max_age=30*24*60*60, path="/"); st.session_state.auto_login_tried = False
                except: pass
                st.success(f"Welcome, {u[1]}"); st.rerun()
            else: st.error("Invalid Phone Number or Password.")
    with tab_reg:
        st.subheader("Create New Account")
        n_name = st.text_input("Full Name", key="r_name"); n_phone = st.text_input("Phone Number", key="r_phone"); n_email = st.text_input("Email Address", key="r_email"); n_shop = st.text_input("Shop Name", key="r_shop"); n_city = st.text_input("City", key="r_city"); n_pwd = st.text_input("Create Password", type="password", key="r_pwd")
        if st.button("Send OTP to Email"):
            if not n_phone or not n_email or not n_pwd or not n_name: st.warning("Full Name, Phone, Email and Password are required.")
            else:
                conn = get_conn(); cur = conn.cursor(); cur.execute("SELECT user_id FROM users WHERE phone=?", (clean_text(n_phone),)); exists = cur.fetchone(); conn.close()
                if exists: st.error("Phone number already registered. Please Sign In.")
                else:
                    otp = generate_otp(); st.session_state.otp = otp; st.session_state.reg_data = (n_name, n_phone, n_email, n_shop, n_city, n_pwd); st.session_state.otp_time = datetime.now()
                    try:
                        sender_email = st.secrets["email"]["sender_email"]; sender_pass = st.secrets["email"]["sender_app_password"]
                        with st.spinner("Sending OTP..."): ok, msg = send_otp_email(n_email, otp, sender_email, sender_pass)
                        if ok: st.success(f"OTP sent to {n_email}.")
                        else: st.error(msg)
                    except: st.info(f"Demo OTP: {otp} | Sent to {n_email}")
        otp_in = st.text_input("Enter OTP", key="otp_in", placeholder="Enter 6-digit OTP")
        if st.button("Verify OTP and Create Account"):
            if not st.session_state.get("otp"): st.error("Please click Send OTP first.")
            elif otp_in != st.session_state.otp: st.error("Invalid OTP.")
            else:
                elapsed = (datetime.now() - st.session_state.get("otp_time", datetime.now())).total_seconds() / 60
                if elapsed > 10: st.error("OTP expired.")
                else:
                    ok, msg = add_user(*st.session_state.reg_data)
                    if ok: st.success(msg + " Please Sign In."); st.session_state.otp = None
                    else: st.error(msg)
    render_footer(); st.stop()

user = st.session_state.user; is_admin = (user["role"] == "admin"); render_header(user)
with st.sidebar:
    st.markdown("### Navigation")
    menu_options = ["Dashboard", "Bulk Upload", "Manual Data Entry", "User Management", "About & How To Use"]
    if is_admin:
        menu_options.insert(3, "Master Data Management")
        menu_options.append("Missing Images - Admin Only")
    menu = st.radio("Go to", menu_options, label_visibility="collapsed")
    st.divider(); st.write(f"User ID: {user['user_id']}"); st.write(f"Phone: {user['phone']}"); st.write("Write to us: hvudumala.88@gmail.com")
    if st.button("Sign Out"):
        st.session_state.user = None; st.session_state.auto_login_tried = True
        try: cookies.remove("png_user_id"); cookies.remove("png_phone"); cookies.remove("png_pwd")
        except: pass
        st.rerun()

def show_result_with_links(result):
    result = result.copy()
    if "Image URL" in result.columns: result["Image URL"] = result["Image URL"].apply(clean_image_for_display)
    st.subheader("Generated Products"); st.dataframe(result, use_container_width=True)
    st.subheader("Open Images - Click Any Link")
    has_valid = False
    for idx, row in result.iterrows():
        pname = row.get("Product Name", ""); img = str(row.get("Image URL", "")).strip()
        if is_valid_image_url(img): st.markdown(f"- **{pname}** → [Click to Open Image]({img})"); has_valid = True
        else: st.write(f"- **{pname}** → No Image")
    is_admin_user = False
    try:
        if st.session_state.get("user") and st.session_state.user.get("role") == "admin":
            is_admin_user = True
    except: pass
    if not has_valid:
        if is_admin_user:
            st.info("No images found. Add in Master Data > Product Images (Brand+Type+Packing) or Missing Images.")
        else:
            st.info("No image found for this product. Please contact admin for image mapping support.")

def download_section(result):
    st.write("**Select Download Format**")
    dl = result.copy()
    if "Image URL" in dl.columns: dl["Image URL"] = dl["Image URL"].apply(clean_image_for_display)
    fmt = st.radio("Download Format", ["Excel (.xlsx)", "CSV (.csv)"], horizontal=True, key=f"fmt_{len(result)}_{result.shape[1]}_{datetime.now().strftime('%H%M%S')}")
    if fmt == "Excel (.xlsx)":
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as w: dl.to_excel(w, index=False)
        st.download_button("Download File", buf.getvalue(), file_name="output_products.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    else: st.download_button("Download File", dl.to_csv(index=False).encode("utf-8"), file_name="output_products.csv", mime="text/csv")

if menu == "Dashboard":
    st.subheader("Dashboard")
    st.markdown("### Overall Platform Metrics")
    bdf = get_brands(); idf = get_item_types(); sdf = get_sizes(); cdf = get_colours(); pim = get_product_images()
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Total Brands", len(bdf)); c2.metric("Total Product Types", len(idf)); c3.metric("Total Sizes", len(sdf)); c4.metric("Total Colours", len(cdf)); c5.metric("Product Images (Brand+Type+Packing)", len(pim))
    conn = get_conn()
    try: hist = pd.read_sql("SELECT COUNT(*) as c FROM history", conn).iloc[0]["c"]
    except: hist = 0
    conn.close(); c6.metric("Total Products Generated", int(hist))
    st.info("Image Matching: Brand + Product Type + Packing (Strict) → If Brand blank → Type + Packing → If both blank → Type Only")
    st.divider()
    st.markdown(f"### My Metrics — {user['full_name']} ({user['user_id']})")
    st.caption("Same columns as above, but only for products YOU generated.")
    conn2 = get_conn()
    try:
        my_hist = pd.read_sql("SELECT product_name, brand_id, item_id, image_url FROM history WHERE user_id=?", conn2, params=(user["user_id"],))
    except: my_hist = pd.DataFrame(columns=["product_name","brand_id","item_id","image_url"])
    conn2.close()
    if my_hist.empty:
        m1, m2, m3, m4, m5, m6 = st.columns(6)
        m1.metric("My Brands Used", 0); m2.metric("My Product Types Used", 0); m3.metric("My Sizes Used", 0); m4.metric("My Colours Used", 0); m5.metric("My Products With Image", 0); m6.metric("My Products Generated", 0)
        st.info("You have not generated any products yet. Go to Bulk Upload or Manual Data Entry to generate.")
    else:
        my_brands = my_hist["brand_id"].nunique() if "brand_id" in my_hist else 0
        my_types = my_hist["item_id"].nunique() if "item_id" in my_hist else 0
        my_product_names = " | ".join(my_hist["product_name"].astype(str).tolist()).lower()
        size_list = sdf["size_name"].tolist() if not sdf.empty else []
        colour_list = cdf["colour_name"].tolist() if not cdf.empty else []
        my_sizes_used = sum(1 for s in size_list if str(s).lower() and str(s).lower() in my_product_names)
        my_colours_used = sum(1 for c in colour_list if str(c).lower() and str(c).lower() in my_product_names)
        my_with_image = my_hist[my_hist["image_url"].astype(str).str.strip() != ""].copy()
        my_with_image = my_with_image[~my_with_image["image_url"].astype(str).str.strip().str.lower().isin(["no image","no image found","none","nan"])]
        my_with_image_count = len(my_with_image)
        my_total = len(my_hist)
        my_no_image = my_total - my_with_image_count
        m1, m2, m3, m4, m5, m6 = st.columns(6)
        m1.metric("My Brands Used", int(my_brands)); m2.metric("My Product Types Used", int(my_types)); m3.metric("My Sizes Used", int(my_sizes_used)); m4.metric("My Colours Used", int(my_colours_used)); m5.metric("My Products With Image", int(my_with_image_count)); m6.metric("My Products Generated", int(my_total))
        st.caption(f"My Products: Total {my_total} | With Image {my_with_image_count} | No Image {my_no_image} — For No Image, please contact admin for image mapping support.")
    render_footer()

elif menu == "Bulk Upload":
    st.subheader("Bulk Upload")
    st.caption("Image Matching: Brand + Item Type + Packing (Strict) → If Brand blank → Item Type + Packing")
    up = st.file_uploader("Choose File", type=["xlsx", "xls", "csv"])
    if up is not None:
        df = pd.read_csv(up, dtype=str) if up.name.endswith(".csv") else pd.read_excel(up, dtype=str)
        st.dataframe(df, use_container_width=True)
        chosen = st.multiselect("Choose columns in order", options=list(df.columns), default=list(df.columns), key="bulk_cols")
        if st.button("Generate Product Names"):
            if not chosen: st.warning("Please select at least one column.")
            else:
                result = generate_products(df, chosen)
                def _img(row):
                    b = _get_val(row, "Brand Name", "Brand")
                    it = _get_val(row, "Item Type", "Item", "Product Type")
                    pk = _get_val(row, "Packing Type", "Packing", "PackingType")
                    if "Image URL" in row and is_valid_image_url(row.get("Image URL","")): return row.get("Image URL")
                    url = get_image_url_by_brand_type_packing(b, it, pk)
                    return url if is_valid_image_url(url) else "No Image"
                result["Image URL"] = result.apply(_img, axis=1)
                save_history(result, user["user_id"])
                st.success(f"{len(result)} Products Generated Successfully")
                show_result_with_links(result); download_section(result)
    render_footer()

elif menu == "Manual Data Entry":
    st.subheader("Manual Data Entry")
    st.caption("Image Matching: Brand + Product Type + Packing (Strict) → If Brand blank → Type + Packing")
    bdf = get_brands(); idf = get_item_types()
    brand_options = bdf["brand_name"].tolist() if not bdf.empty else []
    item_options = idf["item_type"].tolist() if not idf.empty else []
    c1, c2 = st.columns(2)
    with c1:
        chosen_brands = st.multiselect("Select Brands", options=brand_options)
        extra_brand = st.text_input("Or Enter New Brand (comma for multiple)", placeholder="Example: Britannia, Parle")
    with c2:
        chosen_item = st.selectbox("Select Product Type", options=[""] + item_options)
        extra_item = st.text_input("Or Enter New Product Type", placeholder="Example: Biscuits")
        extra_img = st.text_input("Image URL for New Product Type (Optional)", placeholder="GitHub Raw URL - Must end with .jpg / .png")
    all_brands = chosen_brands.copy()
    if extra_brand.strip():
        for b in extra_brand.split(","):
            if clean_text(b): all_brands.append(clean_text(b))
    final_item = chosen_item if chosen_item else clean_text(extra_item)
    if extra_item.strip() and extra_img.strip(): get_or_create_item(extra_item, extra_img)
    sdf = get_sizes(); cdf = get_colours()
    size_options = sdf["size_name"].tolist() if not sdf.empty else []
    colour_options = cdf["colour_name"].tolist() if not cdf.empty else []
    c3, c4 = st.columns(2)
    with c3:
        selected_sizes = st.multiselect("Select Size", options=size_options, placeholder="Choose Size")
        custom_size = st.text_input("Add New Size (comma for multiple)", placeholder="Example: 75g, 250g", key="custom_size")
    with c4:
        selected_colours = st.multiselect("Select Colour", options=colour_options, placeholder="Choose Colour")
        custom_colour = st.text_input("Add New Colour (comma for multiple)", placeholder="Example: Light Blue", key="custom_colour")
    all_sizes = list(selected_sizes or [])
    if custom_size.strip():
        for s in custom_size.split(","):
            s = clean_text(s)
            if s: all_sizes.append(s); get_or_create_size(s)
    all_colours = list(selected_colours or [])
    if custom_colour.strip():
        for c in custom_colour.split(","):
            c = clean_text(c)
            if c: all_colours.append(c); get_or_create_colour(c)
    if all_sizes or all_colours: st.info(f"Selected Size: {', '.join(all_sizes) if all_sizes else 'None'} | Selected Colour: {', '.join(all_colours) if all_colours else 'None'}")
    all_possible = ["Brand Name", "Item Type", "Size", "Colour", "MRP Price", "Packing Type"]
    chosen_cols = st.multiselect("Choose columns in order", options=all_possible, default=["Brand Name", "Item Type", "Size", "Colour", "MRP Price", "Packing Type"], key="manual_cols")
    other_cols = [c for c in chosen_cols if c not in ["Brand Name", "Item Type", "Size", "Colour"]]
    st.caption("For multiple values in one box, use comma. Example Price: 5, 10")
    if st.button("Add Row"): st.session_state.num_rows += 1; st.rerun()
    all_rows = []
    for r in range(st.session_state.num_rows):
        st.markdown(f"**Row {r+1}**")
        cols = st.columns(len(other_cols) if other_cols else 1)
        rv = []
        for ci, col in enumerate(other_cols):
            key = f"cell_{r}_{ci}_{col}"
            if key not in st.session_state: st.session_state[key] = ""
            rv.append(cols[ci].text_input(col, key=key, placeholder=f"Enter {col}"))
        all_rows.append(rv)
    if st.button("Generate Product Names"):
        if not all_brands or not final_item: st.warning("Please select or enter at least 1 Brand and 1 Product Type.")
        else:
            other_vals = []
            for ci in range(len(other_cols)):
                vals = []
                for row in all_rows: vals.extend([v for v in [clean_text(x) for x in row[ci].split(",")] if v])
                other_vals.append(", ".join(vals))
            col_value_map = {"Brand Name": ", ".join(all_brands), "Item Type": final_item, "Size": ", ".join(all_sizes), "Colour": ", ".join(all_colours)}
            for col_name, val in zip(other_cols, other_vals): col_value_map[col_name] = val
            base_cols = ["Brand Name", "Item Type"] + [c for c in chosen_cols if c not in ["Brand Name", "Item Type"]]
            df_manual = pd.DataFrame([[col_value_map.get(c, "") for c in base_cols]], columns=base_cols)
            st.dataframe(df_manual, use_container_width=True)
            result = generate_products(df_manual, chosen_cols)
            def _img2(row):
                b = _get_val(row, "Brand Name", "Brand")
                it = _get_val(row, "Item Type", "Item", "Product Type")
                pk = _get_val(row, "Packing Type", "Packing", "PackingType")
                url = get_image_url_by_brand_type_packing(b, it, pk)
                return url if is_valid_image_url(url) else "No Image"
            result["Image URL"] = result.apply(_img2, axis=1)
            save_history(result, user["user_id"])
            st.success(f"{len(result)} Products Generated Successfully")
            if is_admin:
                st.info("If Image is No Image, these products will appear in Missing Images for review.")
            else:
                st.info("If Image is No Image, please contact admin for image mapping support.")
            show_result_with_links(result); download_section(result)
    render_footer()

elif menu == "Master Data Management":
    if not is_admin:
        st.error("Access Denied. Admin only. Please contact admin for image mapping support.")
        render_footer(); st.stop()
    st.subheader("Master Data Management")
    if os.path.exists("input"): st.write(f"Files found in input folder: {os.listdir('input')}")
    else: st.error("input folder NOT FOUND.")
    if is_admin:
        if st.button("Sync From Excel Files (input/ Folder)", type="primary"):
            logs = sync_from_excel()
            st.subheader("Sync Log")
            for l in logs:
                if "ERROR" in l or "NOT FOUND" in l: st.error(l)
                elif "skipped" in l: st.warning(l)
                else: st.write(l)
            st.success("Sync Completed"); st.rerun()
    else: st.caption("View Only — Only Admin can Sync.")
    t1, t2, t3, t4, t5, t6 = st.tabs(["Brands", "Product Types", "Product Images (Brand+Type+Packing)", "Sizes", "Colours", "Generated Products"])
    with t1: st.dataframe(get_brands(), use_container_width=True)
    with t2:
        idf = get_item_types(); idf_disp = idf.copy()
        if "image_url" in idf_disp.columns: idf_disp["image_url"] = idf_disp["image_url"].apply(clean_image_for_display)
        st.dataframe(idf_disp, use_container_width=True)
    with t3:
        st.caption("Image Master: Brand + Item Type + Packing → Image URL. If Brand blank → Used as Type+Packing fallback.")
        pim = get_product_images()
        st.dataframe(pim, use_container_width=True)
        st.subheader("Add New Product Image (Brand + Type + Packing)")
        if is_admin:
            nb = st.text_input("Brand Name (Leave blank for Type+Packing fallback)", key="pim_brand", placeholder="Dove or blank")
            ni = st.text_input("Item Type", key="pim_item", placeholder="Shampoo")
            npk = st.text_input("Packing Type", key="pim_pack", placeholder="Sachet / Bottle / Pack")
            nurl = st.text_input("Image URL", key="pim_url", placeholder="https://.../image.jpg")
            if st.button("Save Product Image"):
                if not ni or not nurl: st.warning("Item Type + Image URL required.")
                elif not is_valid_image_url(nurl): st.error("Invalid URL.")
                else: save_product_image(nb, ni, npk, nurl); st.success(f"Saved: {nb} | {ni} | {npk} + Auto-updated old History with No Image"); st.rerun()
        for _, r in pim.iterrows():
            u = str(r.get("image_url", "")).strip()
            if is_valid_image_url(u): st.markdown(f"- **{r.get('brand_name','(No Brand)')} | {r.get('item_type','')} | {r.get('packing_type','(No Packing)')}** → [Open Image]({u})")
    with t4: st.dataframe(get_sizes(), use_container_width=True)
    with t5: st.dataframe(get_colours(), use_container_width=True)
    with t6:
        st.subheader("Generated Products - History")
        conn = get_conn()
        try:
            hist_df = pd.read_sql('SELECT id as ID, product_name as "Product Name", brand_id, item_id, image_url as "Image URL", created_at as "Created At", user_id as "User ID" FROM history ORDER BY id DESC', conn)
            brands_df = pd.read_sql("SELECT brand_id, brand_name FROM brands", conn); items_df = pd.read_sql("SELECT item_id, item_type FROM item_types", conn)
        except Exception as e: hist_df = pd.DataFrame(); brands_df = pd.DataFrame(); items_df = pd.DataFrame(); st.error(f"Error: {e}")
        conn.close()
        if hist_df.empty: st.info("No Products Generated Yet.")
        else:
            brand_map = dict(zip(brands_df["brand_id"], brands_df["brand_name"])) if not brands_df.empty else {}
            item_map = dict(zip(items_df["item_id"], items_df["item_type"])) if not items_df.empty else {}
            hist_df["Brand Name"] = hist_df["brand_id"].map(brand_map); hist_df["Item Type"] = hist_df["item_id"].map(item_map)
            hist_df = hist_df.drop(columns=["brand_id","item_id"]); hist_df = hist_df[["ID","Product Name","Brand Name","Item Type","Image URL","Created At","User ID"]]
            hist_df["Image URL"] = hist_df["Image URL"].apply(clean_image_for_display)
            st.dataframe(hist_df, use_container_width=True)
            if is_admin and st.button("Clear Generated Products History"):
                conn2 = get_conn(); cur2 = conn2.cursor(); cur2.execute("DELETE FROM history"); conn2.commit(); conn2.close(); st.success("History Cleared"); st.rerun()
    st.markdown("**Excel Format:** 04_images.xlsx: Action | Item ID | Item Type | Image File Name | Image URL | Brand Name | Packing Type — Brand/Packing optional")
    render_footer()

elif menu == "User Management":
    st.subheader("User Management")
    if is_admin:
        st.markdown("### All Users")
        st.dataframe(get_all_users(), use_container_width=True)
        all_users_df = get_all_users()
        if not all_users_df.empty:
            user_list = all_users_df["user_id"].tolist()
            sel_uid = st.selectbox("Select User to View History", options=["-- All Users --"] + user_list, key="admin_hist_user")
            st.markdown("### Generated Products History")
            conn_h = get_conn()
            try:
                if sel_uid == "-- All Users --":
                    hist_u = pd.read_sql('SELECT id as ID, product_name as "Product Name", brand_id, item_id, image_url as "Image URL", created_at as "Created At", user_id as "User ID" FROM history ORDER BY id DESC', conn_h)
                else:
                    hist_u = pd.read_sql('SELECT id as ID, product_name as "Product Name", brand_id, item_id, image_url as "Image URL", created_at as "Created At", user_id as "User ID" FROM history WHERE user_id=? ORDER BY id DESC', conn_h, params=(sel_uid,))
                bdf_h = pd.read_sql("SELECT brand_id, brand_name FROM brands", conn_h)
                idf_h = pd.read_sql("SELECT item_id, item_type FROM item_types", conn_h)
            except: hist_u = pd.DataFrame(); bdf_h = pd.DataFrame(); idf_h = pd.DataFrame()
            conn_h.close()
            if hist_u.empty: st.info("No history for this user yet.")
            else:
                bmap = dict(zip(bdf_h["brand_id"], bdf_h["brand_name"])) if not bdf_h.empty else {}
                imap = dict(zip(idf_h["item_id"], idf_h["item_type"])) if not idf_h.empty else {}
                hist_u["Brand Name"] = hist_u["brand_id"].map(bmap); hist_u["Item Type"] = hist_u["item_id"].map(imap)
                hist_u = hist_u.drop(columns=["brand_id","item_id"])
                hist_u["Image URL"] = hist_u["Image URL"].apply(clean_image_for_display)
                st.dataframe(hist_u, use_container_width=True)
    else:
        st.markdown("### My Profile")
        st.dataframe(get_user_by_id(user["user_id"]), use_container_width=True)
        st.markdown("### My Generated Products History")
        conn_h = get_conn()
        try:
            hist_u = pd.read_sql('SELECT id as ID, product_name as "Product Name", brand_id, item_id, image_url as "Image URL", created_at as "Created At" FROM history WHERE user_id=? ORDER BY id DESC', conn_h, params=(user["user_id"],))
            bdf_h = pd.read_sql("SELECT brand_id, brand_name FROM brands", conn_h)
            idf_h = pd.read_sql("SELECT item_id, item_type FROM item_types", conn_h)
        except: hist_u = pd.DataFrame(); bdf_h = pd.DataFrame(); idf_h = pd.DataFrame()
        conn_h.close()
        if hist_u.empty:
            st.info("You have not generated any products yet. Go to Bulk Upload or Manual Data Entry to generate.")
        else:
            st.success(f"Total Products You Generated: {len(hist_u)}")
            bmap = dict(zip(bdf_h["brand_id"], bdf_h["brand_name"])) if not bdf_h.empty else {}
            imap = dict(zip(idf_h["item_id"], idf_h["item_type"])) if not idf_h.empty else {}
            hist_u["Brand Name"] = hist_u["brand_id"].map(bmap); hist_u["Item Type"] = hist_u["item_id"].map(imap)
            hist_u = hist_u.drop(columns=["brand_id","item_id"])
            hist_u["Image URL"] = hist_u["Image URL"].apply(clean_image_for_display)
            st.dataframe(hist_u, use_container_width=True)
            st.subheader("Open Images - Click Any Link")
            for _, rrow in hist_u.iterrows():
                img2 = str(rrow.get("Image URL","")).strip()
                if is_valid_image_url(img2): st.markdown(f"- **{rrow.get('Product Name','')}** → [Click to Open Image]({img2})")
                else: st.write(f"- **{rrow.get('Product Name','')}** → No Image")
            st.caption("If No Image, please contact admin for image mapping support.")
    render_footer()

elif menu == "About & How To Use":
    st.subheader("About & How To Use")
    st.write("Image Matching (Strict): Brand + Product Type + Packing → If Brand blank → Product Type + Packing → If both blank → Product Type Only")
    st.write("Example: Dove + Shampoo + Sachet = dove_shampoo_sachet.jpg. Clinic Plus + Shampoo + Sachet with no exact row = No Image (not generic).")
    st.write("If image is missing, please contact admin for image mapping support.")
    st.write("Add images in Master Data > Product Images tab OR input/04_images.xlsx with columns: Action | Item ID | Item Type | Image File Name | Image URL | Brand Name | Packing Type (Admin Only)")
    render_footer()

elif menu == "Missing Images - Admin Only":
    if not is_admin: st.error("Access Denied. Admin only.")
    else:
        st.subheader("Missing Images — Fix Generated Products With No Image")
        miss = get_missing_history()
        if miss.empty:
            st.success("No Missing Images! All Generated Products have images.")
        else:
            st.info(f"Missing Products (From History): {len(miss)}")
            disp = miss[["id","product_name","Brand Name","Item Type","created_at"]].copy(); disp.columns = ["History ID","Product Name","Brand Name","Item Type","Created At"]
            st.dataframe(disp, use_container_width=True)
            pim_all = get_product_images()
            existing_images = []; existing_map = {}
            for _, r in pim_all.iterrows():
                u = str(r.get("image_url", "")).strip()
                if is_valid_image_url(u):
                    label = f"{r.get('brand_name','(No Brand)')} | {r.get('item_type','')} | {r.get('packing_type','(No Packing)')} — {u[:60]}"
                    if label not in existing_map:
                        existing_images.append(label); existing_map[label] = u
            idf_all = get_item_types()
            for _, r in idf_all.iterrows():
                u = str(r.get("image_url", "")).strip()
                if is_valid_image_url(u):
                    label = f"(Old) {r.get('item_type','')} — {u[:60]}"
                    if label not in existing_map:
                        existing_images.append(label); existing_map[label] = u
            st.divider()
            st.markdown("### Bulk Fix — Multiple Products In Single Shot")
            bulk_options = []; bulk_map = {}
            for _, r in miss.iterrows():
                label = f"ID {r['id']} | {r['product_name']} | {r['Brand Name']} | {r['Item Type']}"
                bulk_options.append(label); bulk_map[label] = r
            select_all = st.checkbox("Select All Missing Products", key="bulk_select_all_hist")
            default_sel = bulk_options if select_all else []
            selected = st.multiselect("Choose Products To Fix (Multiple)", options=bulk_options, default=default_sel, key="bulk_selected_hist")
            st.write(f"Selected: **{len(selected)}**")
            if selected:
                st.text_input("Bulk: Packing Type (e.g. Sachet)", placeholder="Sachet / Bottle / Pack", key="bulk_packing_hist")
                st.selectbox("Bulk: Choose From Existing Images", options=["-- Select Existing Image --"] + existing_images, key="bulk_exist_hist")
                st.text_input("Bulk: OR Paste New Image URL", placeholder="https://.../image.jpg", key="bulk_new_hist")
                bulk_packing = st.session_state.get("bulk_packing_hist", "")
                bulk_existing = st.session_state.get("bulk_exist_hist", "-- Select Existing Image --")
                bulk_new = st.session_state.get("bulk_new_hist", "")
                bulk_final = bulk_new.strip() if bulk_new.strip() else existing_map.get(bulk_existing, "")
                if bulk_final and is_valid_image_url(bulk_final):
                    try: st.image(bulk_final, width=180, caption="Bulk Preview")
                    except: pass
                if st.button(f"Update All Selected ({len(selected)})", type="primary", key="bulk_upd_hist"):
                    if not bulk_final: st.warning("Choose Existing OR paste New URL.")
                    elif not is_valid_image_url(bulk_final): st.error(f"Invalid URL: {bulk_final}")
                    else:
                        to_fix = []
                        for lab in selected:
                            r = bulk_map[lab]; to_fix.append((int(r["id"]), str(r["Brand Name"]), str(r["Item Type"]), str(r["item_id"])))
                        conn2 = get_conn(); cur2 = conn2.cursor()
                        for hid, bname, itype, iid in to_fix:
                            cur2.execute("UPDATE history SET image_url=? WHERE id=?", (bulk_final, hid))
                            cur2.execute("UPDATE missing_images SET status='Fixed' WHERE item_id=?", (iid,))
                        conn2.commit(); conn2.close()
                        for hid, bname, itype, iid in to_fix:
                            save_product_image(bname, itype, bulk_packing, bulk_final)
                        st.success(f"Updated {len(to_fix)} products + Saved to Product Images. URL: {bulk_final}")
                        st.rerun()
            st.divider()
            st.subheader("Fix One By One")
            for _, row in miss.iterrows():
                hid = int(row["id"]); pname = str(row["product_name"]); brand = str(row["Brand Name"]); itype = str(row["Item Type"]); iid = str(row["item_id"])
                with st.expander(f"ID {hid} | {pname} | {brand} | {itype}", expanded=False):
                    st.write(f"**Product:** {pname} | **Brand:** {brand} | **Type:** {itype}")
                    st.text_input(f"Packing Type for {pname}", placeholder="Sachet / Bottle / Pack", key=f"pack_hist_{hid}")
                    st.selectbox(f"Choose Existing Image for {pname}", options=["-- Select Existing Image --"] + existing_images, key=f"exist_hist_{hid}")
                    st.text_input(f"OR Paste New Image URL for {pname}", placeholder="https://.../image.jpg", key=f"new_hist_{hid}")
                    packing_one = st.session_state.get(f"pack_hist_{hid}", "")
                    chosen_one = st.session_state.get(f"exist_hist_{hid}", "-- Select Existing Image --")
                    new_one = st.session_state.get(f"new_hist_{hid}", "")
                    prev = new_one.strip() if new_one.strip() else existing_map.get(chosen_one, "")
                    if prev and is_valid_image_url(prev):
                        try: st.image(prev, width=150, caption="Preview")
                        except: pass
                        st.caption(f"Selected URL: {prev}")
                    else:
                        st.caption(f"Current selection: Existing={chosen_one} | New={new_one} | Final={prev}")
                    b1, b2 = st.columns(2)
                    with b1:
                        if st.button("Update Image", key=f"upd_hist_{hid}"):
                            packing_one2 = st.session_state.get(f"pack_hist_{hid}", "")
                            chosen_one2 = st.session_state.get(f"exist_hist_{hid}", "-- Select Existing Image --")
                            new_one2 = st.session_state.get(f"new_hist_{hid}", "")
                            final = new_one2.strip() if new_one2.strip() else existing_map.get(chosen_one2, "")
                            if not final: st.warning(f"Choose Existing OR paste New URL. Got Existing={chosen_one2}, New={new_one2}")
                            elif not is_valid_image_url(final): st.error(f"Invalid URL: {final}")
                            else:
                                conn2 = get_conn(); cur2 = conn2.cursor()
                                cur2.execute("UPDATE history SET image_url=? WHERE id=?", (final, hid))
                                cur2.execute("UPDATE missing_images SET status='Fixed' WHERE item_id=?", (iid,))
                                conn2.commit(); conn2.close()
                                save_product_image(brand, itype, packing_one2, final)
                                st.success(f"Updated {pname} → {final}")
                                st.rerun()
                    with b2:
                        if st.button("Delete Product", key=f"del_hist_{hid}"):
                            conn2 = get_conn(); cur2 = conn2.cursor(); cur2.execute("DELETE FROM history WHERE id=?", (hid,)); conn2.commit(); conn2.close(); st.success(f"Deleted {pname}"); st.rerun()
    render_footer()
