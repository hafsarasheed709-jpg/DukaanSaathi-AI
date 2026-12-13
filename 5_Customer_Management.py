"""Customer Management - CRUD, purchase history and segmentation from real purchases."""
from datetime import date

import pandas as pd
import streamlit as st

import business_logic as bl
import config
import database as db
from components import charts, ui

ui.setup_page()
ui.page_header("Customer Management", "Know your customers, their purchases and who needs attention.", "👥")

customers = db.list_customers()
sales = db.list_sales()
products = db.list_products()
seg = bl.customer_segments(customers, sales)
today = date.today()

tab_dir, tab_add, tab_edit, tab_hist, tab_seg = st.tabs(
    ["📇 Directory", "➕ Add customer", "✏️ Edit / Delete", "🧾 Purchase history", "🎯 Segments"])

with tab_dir:
    if customers.empty:
        ui.empty_state("No customers yet. Use the 'Add customer' tab.")
    else:
        c1, c2, c3 = st.columns([3, 2, 2])
        search = c1.text_input("Search by name, phone, email or city")
        cat = c2.multiselect("Category", sorted(seg["category"].unique()))
        sg = c3.multiselect("Segment", sorted(seg["segment"].unique()))
        view = seg.copy()
        if search.strip():
            s = search.strip()
            mask = False
            for col in ("name", "phone", "email", "city"):
                mask = mask | view[col].fillna("").str.contains(s, case=False, regex=False)
            view = view[mask]
        if cat:
            view = view[view["category"].isin(cat)]
        if sg:
            view = view[view["segment"].isin(sg)]
        if view.empty:
            ui.empty_state("No customers match your search.")
        else:
            show = view[["name", "phone", "email", "category", "city", "visits", "total_spent", "last_purchase", "segment"]].copy()
            show["last_purchase"] = pd.to_datetime(show["last_purchase"]).dt.strftime("%Y-%m-%d").fillna("-")
            show.columns = ["Name", "Phone", "Email", "Category", "City", "Purchase days", f"Total spent ({config.CURRENCY})", "Last purchase", "Segment"]
            st.dataframe(show, hide_index=True, use_container_width=True)
            st.download_button("⬇ Export CSV", show.to_csv(index=False).encode("utf-8"), "customers.csv", "text/csv")

with tab_add:
    st.caption("Use fictional or consented data only. Do not store sensitive personal information.")
    with st.form("add_customer", clear_on_submit=True):
        c1, c2 = st.columns(2)
        name = c1.text_input("Name *")
        category = c2.selectbox("Category *", config.CUSTOMER_CATEGORIES)
        c3, c4, c5 = st.columns(3)
        phone = c3.text_input("Phone")
        email = c4.text_input("Email")
        city = c5.text_input("City")
        if st.form_submit_button("Add customer", type="primary"):
            try:
                db.add_customer(name, phone, email, category, city)
                st.success(f"Customer '{name.strip()}' added.")
                st.rerun()
            except db.ValidationError as e:
                st.error(str(e))

with tab_edit:
    if customers.empty:
        ui.empty_state("There are no customers to edit yet.")
    else:
        names = dict(zip(customers["id"], customers["name"]))
        cid = st.selectbox("Select customer", list(names), format_func=lambda i: names[i], key="edit_cid")
        c = db.get_customer(cid)
        options = config.CUSTOMER_CATEGORIES if c["category"] in config.CUSTOMER_CATEGORIES else config.CUSTOMER_CATEGORIES + [c["category"]]
        with st.form(f"edit_customer_{cid}"):
            c1, c2 = st.columns(2)
            name = c1.text_input("Name *", value=c["name"])
            category = c2.selectbox("Category *", options, index=options.index(c["category"]))
            c3, c4, c5 = st.columns(3)
            phone = c3.text_input("Phone", value=c["phone"] or "")
            email = c4.text_input("Email", value=c["email"] or "")
            city = c5.text_input("City", value=c["city"] or "")
            if st.form_submit_button("Save changes", type="primary"):
                try:
                    db.update_customer(cid, name, phone, email, category, city)
                    st.success("Customer updated.")
                    st.rerun()
                except db.ValidationError as e:
                    st.error(str(e))
        confirm = st.checkbox(f"Yes, delete '{c['name']}' (their past sales stay in the books as 'Walk-in / Unknown')", key=f"del_c_{cid}")
        if st.button("🗑 Delete customer", disabled=not confirm):
            try:
                db.delete_customer(cid)
                st.success("Customer deleted.")
                st.rerun()
            except db.ValidationError as e:
                st.error(str(e))

with tab_hist:
    if customers.empty:
        ui.empty_state("Add a customer to see purchase history.")
    else:
        names = dict(zip(customers["id"], customers["name"]))
        cid = st.selectbox("Customer", list(names), format_func=lambda i: names[i], key="hist_cid")
        mine = sales[sales["customer_id"] == cid]
        row = seg[seg["id"] == cid].iloc[0]
        ui.kpi_row([
            ("Segment", row["segment"], bl.SEGMENT_RULES.get(row["segment"], ""), ""),
            ("Total spent", ui.money(row["total_spent"]), f"{int(row['visits'])} purchase day(s)", ""),
            ("Last purchase", "-" if pd.isna(row["last_purchase"]) else row["last_purchase"].strftime("%Y-%m-%d"),
             "" if pd.isna(row["days_since_last"]) else f"{int(row['days_since_last'])} days ago", ""),
        ])
        if mine.empty:
            ui.empty_state("This customer has no purchases yet.")
        else:
            show = mine[["id", "sale_date", "product_name", "quantity", "unit_price", "total"]].copy()
            show["sale_date"] = show["sale_date"].dt.strftime("%Y-%m-%d")
            st.dataframe(show, hide_index=True, use_container_width=True)
        st.markdown("**Record a purchase for this customer**")
        in_stock = products[products["quantity"] > 0] if not products.empty else products
        if in_stock.empty:
            ui.empty_state("No products are in stock.")
        else:
            labels = {r.id: f"{r.name} (stock: {r.quantity})" for r in in_stock.itertuples()}
            pid = st.selectbox("Product", list(labels), format_func=lambda i: labels[i], key="cust_pid")
            prod = db.get_product(pid)
            with st.form(f"cust_sale_{cid}_{pid}"):
                c1, c2, c3 = st.columns(3)
                qty = c1.number_input("Quantity", min_value=1, max_value=int(prod["quantity"]), step=1, value=1)
                price = c2.number_input("Unit price", min_value=0.0, step=1.0, value=float(prod["unit_price"]))
                sdate = c3.date_input("Date", value=today, max_value=today)
                if st.form_submit_button("Record purchase", type="primary"):
                    try:
                        db.add_sale(pid, qty, price, sdate, cid, "")
                        st.success("Purchase recorded and stock updated.")
                        st.rerun()
                    except db.ValidationError as e:
                        st.error(str(e))

with tab_seg:
    if seg.empty:
        ui.empty_state("No customers to segment yet.")
    else:
        counts = seg["segment"].value_counts().rename_axis("segment").reset_index(name="customers")
        c1, c2 = st.columns([1, 1])
        c1.plotly_chart(charts.segment_chart(counts), use_container_width=True)
        with c2:
            st.markdown("**How segments are decided (from actual purchases)**")
            for name, rule in bl.SEGMENT_RULES.items():
                st.markdown(f"- **{name}**: {rule}")
        for name in counts["segment"]:
            with st.expander(f"{name} ({int(counts.set_index('segment').loc[name, 'customers'])})"):
                st.dataframe(seg[seg["segment"] == name][["name", "category", "visits", "total_spent", "days_since_last"]],
                             hide_index=True, use_container_width=True)
