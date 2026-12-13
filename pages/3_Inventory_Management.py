"""Smart Inventory Management - full CRUD, low-stock alerts, valuation and CSV export."""
import streamlit as st

import business_logic as bl
import config
import database as db
from components import charts, ui

ui.setup_page()
ui.page_header("Inventory Management", "Track products, stock levels and inventory value.", "📦")

products = db.list_products()
tab_list, tab_add, tab_edit = st.tabs(["📋 Inventory", "➕ Add product", "✏️ Edit / Delete"])

# ------------------------------------------------------------------ list tab
with tab_list:
    k = bl.compute_kpis(db.list_sales().head(0), db.list_expenses().head(0), products, db.list_customers())
    ui.kpi_row([
        ("Products", f"{k['products']}", f"{int(products['quantity'].sum()) if not products.empty else 0} units in stock", ""),
        ("Valuation (selling price)", ui.money(k["inventory_value_retail"]), "Stock x unit price", ""),
        ("Valuation (cost)", ui.money(k["inventory_value_cost"]), "Stock x cost price", ""),
    ])
    low = bl.low_stock(products)
    if not low.empty:
        st.warning(f"⚠️ Low-stock alert: {len(low)} product(s) need restocking - "
                   + ", ".join(f"{r.name} ({r.quantity}/{r.reorder_level})" for r in low.itertuples()))

    if products.empty:
        ui.empty_state("Your inventory is empty. Use the 'Add product' tab to create your first product.")
    else:
        f1, f2, f3 = st.columns([3, 2, 1])
        search = f1.text_input("Search products", placeholder="Type a product name...")
        cats = f2.multiselect("Category", sorted(products["category"].unique()))
        only_low = f3.checkbox("Low stock only")
        view = products.copy()
        if search.strip():
            view = view[view["name"].str.contains(search.strip(), case=False, regex=False)]
        if cats:
            view = view[view["category"].isin(cats)]
        if only_low:
            view = view[view["quantity"] <= view["reorder_level"]]
        view = view.assign(
            status=["Low stock" if q <= r else "OK" for q, r in zip(view["quantity"], view["reorder_level"])],
            stock_value=view["quantity"] * view["unit_price"])
        if view.empty:
            ui.empty_state("No products match your filters.")
        else:
            shown = view.rename(columns={"name": "Product", "category": "Category", "quantity": "Stock", "unit_price": "Unit price",
                                         "cost_price": "Cost price", "reorder_level": "Reorder level", "status": "Status",
                                         "stock_value": "Stock value"}).drop(columns="id")
            st.dataframe(shown, hide_index=True, use_container_width=True)
            st.download_button("⬇ Export CSV", data=shown.to_csv(index=False).encode("utf-8"),
                               file_name="inventory.csv", mime="text/csv")
            st.plotly_chart(charts.stock_levels(view), use_container_width=True)

# -------------------------------------------------------------------- add tab
with tab_add:
    with st.form("add_product", clear_on_submit=True):
        c1, c2 = st.columns(2)
        name = c1.text_input("Product name *")
        category = c2.selectbox("Category *", config.PRODUCT_CATEGORIES)
        c3, c4, c5, c6 = st.columns(4)
        qty = c3.number_input("Stock quantity *", min_value=0, step=1, value=0)
        price = c4.number_input(f"Unit price ({config.CURRENCY}) *", min_value=0.0, step=1.0, value=0.0)
        cost = c5.number_input(f"Cost price ({config.CURRENCY})", min_value=0.0, step=1.0, value=0.0)
        reorder = c6.number_input("Reorder level", min_value=0, step=1, value=5)
        if st.form_submit_button("Add product", type="primary"):
            try:
                db.add_product(name, category, qty, price, cost, reorder)
                st.success(f"'{name.strip()}' added.")
                st.rerun()
            except db.ValidationError as e:
                st.error(str(e))

# ------------------------------------------------------------------ edit tab
with tab_edit:
    if products.empty:
        ui.empty_state("There are no products to edit yet.")
    else:
        names = dict(zip(products["id"], products["name"]))
        pid = st.selectbox("Select product", list(names), format_func=lambda i: names[i], key="edit_pid")
        p = db.get_product(pid)
        cat_options = config.PRODUCT_CATEGORIES if p["category"] in config.PRODUCT_CATEGORIES else config.PRODUCT_CATEGORIES + [p["category"]]
        with st.form(f"edit_form_{pid}"):
            c1, c2 = st.columns(2)
            name = c1.text_input("Product name *", value=p["name"])
            category = c2.selectbox("Category *", cat_options, index=cat_options.index(p["category"]))
            c3, c4, c5, c6 = st.columns(4)
            qty = c3.number_input("Stock quantity *", min_value=0, step=1, value=int(p["quantity"]))
            price = c4.number_input("Unit price *", min_value=0.0, step=1.0, value=float(p["unit_price"]))
            cost = c5.number_input("Cost price", min_value=0.0, step=1.0, value=float(p["cost_price"]))
            reorder = c6.number_input("Reorder level", min_value=0, step=1, value=int(p["reorder_level"]))
            if st.form_submit_button("Save changes", type="primary"):
                try:
                    db.update_product(pid, name, category, qty, price, cost, reorder)
                    st.success("Product updated.")
                    st.rerun()
                except db.ValidationError as e:
                    st.error(str(e))
        st.markdown("**Danger zone**")
        confirm = st.checkbox(f"Yes, permanently delete '{p['name']}' (past sales records are kept)", key=f"del_confirm_{pid}")
        if st.button("🗑 Delete product", disabled=not confirm):
            try:
                db.delete_product(pid)
                st.success("Product deleted.")
                st.rerun()
            except db.ValidationError as e:
                st.error(str(e))
