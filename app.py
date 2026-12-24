import streamlit as st
import pandas as pd
import os
from datetime import datetime

from generate_names import (
    init_db, get_conn, clean_text, generate_products, get_brands, get_item_types,
    get_sizes, get_colours, get_product_images, get_image_url_by_brand_type_packing,
    save_product_image, save_history, get_missing_history, sync_from_excel,
    add_user, check_login, get_all_users, get_user_by_id, generate_otp,
    send_otp_email, get_or_create_brand, get_or_create_item, get_or_create_size,
    get_or_create_colour, is_missing_image_value, ADMIN_PHONE
)

st.set_page_config(page_title="Product Name Generator", layout="wide")
init_db()

# ---------- SESSION ----------
if "user" not in st.session_state: st.session_state.user = None
if "otp" not in st.session_state: st.session_state.otp = ""
if "otp_email" not in st.session_state: st.session_state.otp_email = ""

# ---------- LOGIN / SIGNUP ----------
if st.session_state.user is None:
    st.title("🛍️ Product Name Generator")
    st.write("Login to continue")
    tab1, tab2 = st.tabs(["Sign In", "Create New Account"])
    with tab1:
        phone = st.text_input("Phone Number", key="login_phone")
        pwd = st.text_input("Password", type="password", key="login_pwd")
        if st.button("Sign In", type="primary"):
            row = check_login(phone, pwd)
            if row:
                st.session_state.user = {"user_id": row[0], "full_name": row[1], "phone": row[2], "email": row[3], "shop_name": row[4], "city": row[5], "role": row[6]}
                st.success(f"Welcome {row[1]}")
                st.rerun()
            else:
                st.error("Invalid phone or password. If you rebooted app, DB was wiped - please Create New Account again.")
    with tab2:
        full_name = st.text_input("Full Name")
        phone2 = st.text_input("Phone Number", key="reg_phone")
        email2 = st.text_input("Email")
        shop2 = st.text_input("Shop Name")
        city2 = st.text_input("City")
        pwd2 = st.text_input("Password", type="password", key="reg_pwd")
        if st.button("Send OTP"):
            otp = generate_otp()
            st.session_state.otp = otp
            st.session_state.otp_email = email2
            # Demo mode - show OTP on screen. For real email, configure sender in secrets
            try:
                sender = st.secrets.get("SENDER_EMAIL", "")
                app_pwd = st.secrets.get("SENDER_APP_PASSWORD", "")
                if sender and app_pwd:
                    ok, msg = send_otp_email(email2, otp, sender, app_pwd)
                    st.info(msg)
                else:
                    st.info(f"Demo OTP (no email configured): {otp}")
            except:
                st.info(f"Demo OTP: {otp}")
        otp_in = st.text_input("Enter OTP")
        if st.button("Verify OTP and Create Account", type="primary"):
            if otp_in == st.session_state.otp and st.session_state.otp != "":
                ok, msg = add_user(full_name, phone2, email2, shop2, city2, pwd2)
                if ok: st.success(msg + " - Now Sign In.")
                else: st.error(msg)
            else:
                st.error("Invalid OTP. Click Send OTP first.")
    st.stop()

# ---------- LOGGED IN ----------
user = st.session_state.user
is_admin = user["role"] == "admin"

st.sidebar.title(f"👋 {user['full_name']}")
st.sidebar.write(f"ID: {user['user_id']} | Role: {user['role']}")
st.sidebar.write(f"Shop: {user['shop_name']} | {user['city']}")
if st.sidebar.button("Logout"):
    st.session_state.user = None
    st.rerun()

menu = st.sidebar.radio("Menu", ["Dashboard", "Product Name Generation", "Master Data Management", "Product Images", "Missing Images", "History", "Users (Admin)"])

# ---------- DASHBOARD ----------
if menu == "Dashboard":
    st.title("📊 Dashboard")
    brands = get_brands(); items = get_item_types(); sizes = get_sizes(); colours = get_colours(); imgs = get_product_images()
    conn = get_conn()
    try:
        hist_count = pd.read_sql("SELECT COUNT(*) as c FROM history", conn).iloc[0]["c"]
    except: hist_count = 0
    conn.close()
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Total Brands", len(brands))
    c2.metric("Total Product Types", len(items))
    c3.metric("Total Sizes", len(sizes))
    c4.metric("Total Colours", len(colours))
    c5.metric("Product Images", len(imgs))
    c6.metric("Total Products Generated", hist_count)
    st.info("💡 Tip: If you Reboot Streamlit, DB wipes. Recreate Admin + Sync From Excel again. Do NOT Reboot after Sync - just Refresh (F5).")
    st.subheader("Recent Generated Products")
    conn = get_conn()
    try:
        df = pd.read_sql("SELECT product_name, image_url, created_at FROM history ORDER BY id DESC LIMIT 20", conn)
        st.dataframe(df, use_container_width=True)
    except Exception as e:
        st.write("No history yet.")
    conn.close()

# ---------- PRODUCT NAME GENERATION ----------
elif menu == "Product Name Generation":
    st.title("✨ Product Name Generation")
    brands = get_brands(); items = get_item_types(); sizes = get_sizes(); colours = get_colours()
    brand_list = [""] + brands["brand_name"].tolist() if not brands.empty else [""]
    item_list = [""] + items["item_type"].tolist() if not items.empty else [""]
    size_list = [""] + sizes["size_name"].tolist() if not sizes.empty else [""]
    colour_list = [""] + colours["colour_name"].tolist() if not colours.empty else [""]

    col1, col2 = st.columns(2)
    with col1:
        sel_brand = st.selectbox("Brand", brand_list)
        sel_item = st.selectbox("Product Type / Item Type", item_list)
        sel_packing = st.selectbox("Packing Type", ["Sachet", "Bottle", "Box", "Pouch", "Jar", "Packet", "Tin", "Bag"] + [s for s in size_list if s not in ["Sachet","Bottle","Box","Pouch","Jar","Packet","Tin","Bag"]])
        sel_size = st.selectbox("Size (Optional)", size_list)
    with col2:
        sel_colour = st.selectbox("Colour", colour_list)
        sel_price = st.text_input("Price / MRP (Optional)", "")
        extra = st.text_input("Extra Word (Optional)", "")

    if st.button("Generate Names", type="primary"):
        # Build combinations: Brand x Item x Packing/Size x Colour
        # For single generation, use selected values
        packing_val = sel_packing if sel_packing else sel_size
        # If user selected both packing and size, combine
        if sel_packing and sel_size and sel_size != sel_packing:
            packing_val = f"{sel_packing} {sel_size}"
        data = pd.DataFrame([{
            "Brand Name": sel_brand,
            "Item Type": sel_item,
            "Packing Type": packing_val,
            "Colour": sel_colour,
            "Size": sel_size,
            "Price": sel_price,
            "Extra": extra,
        }])
        # Generate product name: Brand + Item + Packing + Colour + Extra
        parts = [sel_brand, sel_item, packing_val, sel_colour, extra]
        if sel_price: parts.append(sel_price)
        pname = " ".join([p for p in parts if p and p.strip() != ""]).strip()
        # Strict image lookup with Colour
        img = get_image_url_by_brand_type_packing(sel_brand, sel_item, packing_val, sel_colour)
        st.subheader("Result")
        st.write(f"**Product Name:** {pname}")
        if img:
            st.success(f"✅ Image Found: {img}")
            st.image(img, width=250)
        else:
            if sel_colour:
                st.error(f"❌ No Image Found for Colour '{sel_colour}' - Wrong colour image NOT shown (Strict Rule). Add image for this Colour in Product Images.")
            else:
                st.warning("⚠️ No Image Found. Add image in Product Images.")
        # Save to history
        if pname:
            out = pd.DataFrame([{"Product Name": pname, "Brand Name": sel_brand, "Item Type": sel_item, "Packing Type": packing_val, "Colour": sel_colour, "Image URL": img}])
            save_history(out, user["user_id"])
            st.info("Saved to History.")

    st.divider()
    st.subheader("Bulk Generate (From Input Format Excel)")
    st.write("Upload Excel with columns: Brand, Item Type, Packing, Colour. Or use 05_input_format.xlsx from input folder.")
    up = st.file_uploader("Upload Input Excel", type=["xlsx", "xls"])
    if up is not None:
        df_in = pd.read_excel(up, dtype=str).fillna("")
        df_in.columns = [c.strip() for c in df_in.columns]
        st.dataframe(df_in.head(20))
        if st.button("Generate Bulk Names"):
            # Normalize columns
            col_map = {}
            for c in df_in.columns:
                cl = c.lower()
                if "brand" in cl: col_map[c] = "Brand Name"
                elif "item" in cl or "product" in cl: col_map[c] = "Item Type"
                elif "packing" in cl: col_map[c] = "Packing Type"
                elif "colour" in cl or "color" in cl: col_map[c] = "Colour"
                elif "size" in cl: col_map[c] = "Size"
            df2 = df_in.rename(columns=col_map)
            if "Packing Type" not in df2.columns and "Size" in df2.columns:
                df2["Packing Type"] = df2["Size"]
            rows = []
            for _, r in df2.iterrows():
                b = clean_text(r.get("Brand Name", "")); it = clean_text(r.get("Item Type", "")); pk = clean_text(r.get("Packing Type", "")); cl = clean_text(r.get("Colour", ""))
                pname = " ".join([x for x in [b, it, pk, cl] if x]).strip()
                img = get_image_url_by_brand_type_packing(b, it, pk, cl)
                rows.append({"Product Name": pname, "Brand Name": b, "Item Type": it, "Packing Type": pk, "Colour": cl, "Image URL": img, "Image Status": "Image Found" if img else (f"No Image for Colour '{cl}'" if cl else "No Image")})
            out = pd.DataFrame(rows)
            st.dataframe(out, use_container_width=True)
            save_history(out, user["user_id"])
            st.success(f"Generated {len(out)} names and saved to History.")
            st.download_button("Download Result Excel", out.to_csv(index=False).encode(), "generated_names.csv")

# ---------- MASTER DATA ----------
elif menu == "Master Data Management":
    st.title("📁 Master Data Management")
    if is_admin:
        if st.button("Sync From Excel Files", type="primary"):
            logs = sync_from_excel()
            for l in logs: st.write(l)
            st.success("Sync Completed - Refresh page to see updated counts.")
    else:
        st.info("Only Admin can Sync. Contact Admin.")
    st.subheader("Files in input folder")
    if os.path.exists("input"):
        st.write(os.listdir("input"))
    else:
        st.error("input folder not found. Create folder named 'input' in GitHub repo.")
    # Show counts
    brands = get_brands(); items = get_item_types(); sizes = get_sizes(); colours = get_colours()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Brands", len(brands)); c2.metric("Item Types", len(items)); c3.metric("Sizes", len(sizes)); c4.metric("Colours", len(colours))
    t1, t2, t3, t4 = st.tabs(["Brands", "Item Types", "Sizes", "Colours"])
    with t1: st.dataframe(brands, use_container_width=True)
    with t2: st.dataframe(items, use_container_width=True)
    with t3: st.dataframe(sizes, use_container_width=True)
    with t4: st.dataframe(colours, use_container_width=True)
    st.divider()
    st.subheader("📥 Download Full Backup (Excel)")
    if st.button("Download Backup"):
        with pd.ExcelWriter("backup.xlsx", engine="openpyxl") as w:
            brands.to_excel(w, sheet_name="Brands", index=False)
            items.to_excel(w, sheet_name="ItemTypes", index=False)
            sizes.to_excel(w, sheet_name="Sizes", index=False)
            colours.to_excel(w, sheet_name="Colours", index=False)
            get_product_images().to_excel(w, sheet_name="ProductImages", index=False)
        with open("backup.xlsx", "rb") as f:
            st.download_button("Click to Download backup.xlsx", f, file_name="backup.xlsx")

# ---------- PRODUCT IMAGES ----------
elif menu == "Product Images":
    st.title("🖼️ Product Images")
    st.write("Image Master: Brand + Item Type + Packing + Colour -> Image URL. If Colour given, only exact Colour image will show. Wrong colour NEVER shown.")
    df_img = get_product_images()
    if "colour_name" in df_img.columns:
        st.dataframe(df_img[["brand_name", "item_type", "packing_type", "colour_name", "image_url"]], use_container_width=True)
    else:
        st.dataframe(df_img, use_container_width=True)
    st.divider()
    st.subheader("Add New Product Image (Brand + Type + Packing + Colour)")
    brands = get_brands(); items = get_item_types(); colours = get_colours()
    brand_list = [""] + brands["brand_name"].tolist() if not brands.empty else [""]
    item_list = [""] + items["item_type"].tolist() if not items.empty else [""]
    colour_list = [""] + colours["colour_name"].tolist() if not colours.empty else [""]
    new_brand = st.selectbox("Brand (Leave blank for Generic)", brand_list, key="img_brand")
    new_item = st.selectbox("Item Type", item_list, key="img_item")
    new_packing = st.selectbox("Packing Type", ["", "Sachet", "Bottle", "Box", "Pouch", "Jar", "Packet", "Tin", "Bag"], key="img_packing")
    new_colour = st.selectbox("Colour (Leave blank for Generic)", colour_list, key="img_colour")
    new_url = st.text_input("Image URL", key="img_url")
    if st.button("Save Image", type="primary"):
        if not new_item or not new_url:
            st.error("Item Type and Image URL are required.")
        else:
            save_product_image(new_brand, new_item, new_packing, new_url, new_colour)
            st.success(f"Saved: Brand={new_brand or '(Any)'} | Type={new_item} | Packing={new_packing or '(Any)'} | Colour={new_colour or '(Any)'}")
            st.rerun()
    st.divider()
    st.subheader("Test Image Matching (Strict Colour)")
    tb = st.selectbox("Test Brand", brand_list, key="test_brand")
    ti = st.selectbox("Test Item Type", item_list, key="test_item")
    tp = st.text_input("Test Packing", key="test_packing")
    tc = st.selectbox("Test Colour", colour_list, key="test_colour")
    if st.button("Test Match"):
        img = get_image_url_by_brand_type_packing(tb, ti, tp, tc)
        if img:
            st.success(f"✅ Found: {img}")
            st.image(img, width=250)
        else:
            if tc:
                st.error(f"❌ No Image for Colour '{tc}' - Wrong colour NOT shown.")
            else:
                st.warning("No Image Found.")

# ---------- MISSING IMAGES ----------
elif menu == "Missing Images":
    st.title("⚠️ Missing Images")
    df = get_missing_history()
    if df.empty:
        st.success("No missing images! All products have images.")
    else:
        st.dataframe(df, use_container_width=True)

# ---------- HISTORY ----------
elif menu == "History":
    st.title("📜 History")
    conn = get_conn()
    df = pd.read_sql("SELECT h.product_name, b.brand_name, it.item_type, h.image_url, h.created_at FROM history h LEFT JOIN brands b ON h.brand_id=b.brand_id LEFT JOIN item_types it ON h.item_id=it.item_id ORDER BY h.id DESC LIMIT 500", conn)
    conn.close()
    st.dataframe(df, use_container_width=True)
    st.download_button("Download History CSV", df.to_csv(index=False).encode(), "history.csv")

# ---------- USERS ----------
elif menu == "Users (Admin)":
    if not is_admin:
        st.error("Only Admin can view Users.")
    else:
        st.title("👥 Users")
        st.dataframe(get_all_users(), use_container_width=True)
