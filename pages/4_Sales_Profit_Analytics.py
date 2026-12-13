"""Sales and Financial Analytics - record sales/expenses, profit and trends."""
from datetime import date, timedelta

import streamlit as st

import business_logic as bl
import config
import database as db
from components import charts, ui

ui.setup_page()
ui.page_header("Sales & Financial Analytics", "Record transactions and understand revenue, expenses and profit.", "📈")

sales_all, expenses_all, products, customers = bl.load_all(db)

# --------------------------------------------------------------- date filter
f1, f2 = st.columns([1, 2])
preset = f1.selectbox("Period", ["All time", "Last 30 days", "Last 90 days", "This month", "Custom range"])
today = date.today()
start = end = None
if preset == "Last 30 days":
    start = today - timedelta(days=29)
elif preset == "Last 90 days":
    start = today - timedelta(days=89)
elif preset == "This month":
    start = today.replace(day=1)
elif preset == "Custom range":
    rng = f2.date_input("Date range", value=(today - timedelta(days=30), today), max_value=today)
    if isinstance(rng, (tuple, list)) and len(rng) == 2:
        start, end = rng
    else:
        st.info("Select both a start and an end date.")
sales = bl.filter_by_date(sales_all, "sale_date", start, end)
expenses = bl.filter_by_date(expenses_all, "expense_date", start, end)

tab_over, tab_sale, tab_exp, tab_rec = st.tabs(["📊 Overview", "🧾 Record sale", "💸 Record expense", "🗂 Records"])

# ------------------------------------------------------------------ overview
with tab_over:
    k = bl.compute_kpis(sales, expenses, products, customers)
    ui.kpi_row([
        ("Total Revenue", ui.money(k["revenue"]), f"{k['transactions']} transactions", ""),
        ("Cost of Goods Sold", ui.money(k["cogs"]), "Cost price x units sold", ""),
        ("Gross Profit", ui.money(k["gross_profit"]), "Revenue - COGS", "good" if k["gross_profit"] >= 0 else "bad"),
        ("Total Expenses", ui.money(k["expenses"]), "Operating expenses", ""),
        ("Net Profit", ui.money(k["net_profit"]), "Revenue - Total Expenses", "good" if k["net_profit"] >= 0 else "bad"),
        ("Net Margin", f"{k['margin_pct']:.1f}%", f"Avg sale {ui.money(k['avg_sale'])}", ""),
    ])
    with st.expander("How profit is calculated (assumptions)"):
        st.markdown(
            "- **Revenue** = sum of (quantity x selling price) of all sales in the period.\n"
            "- **COGS** = quantity x the product's cost price recorded when the sale was made.\n"
            "- **Gross Profit** = Revenue - COGS.\n"
            "- **Net Profit** = Total Revenue - Total Expenses (project definition).\n"
            "- Stock purchases are covered by COGS, so do not also enter them as expenses (that would count them twice).")
    if sales.empty and expenses.empty:
        ui.empty_state("No records in this period. Record a sale or an expense, or change the period.")
    else:
        gran = st.radio("Group by", list(bl.PERIODS), index=1, horizontal=True)
        trend = bl.financial_trend(sales, expenses, bl.PERIODS[gran])
        c1, c2 = st.columns(2)
        c1.plotly_chart(charts.sales_trend(trend, f"{gran} Sales Trend"), use_container_width=True)
        c2.plotly_chart(charts.revenue_vs_expense(trend, f"{gran} Revenue vs Expenses"), use_container_width=True)
        c3, c4 = st.columns(2)
        c3.plotly_chart(charts.profit_trend(trend, f"{gran} Profit Trend"), use_container_width=True)
        eb = bl.expense_breakdown(expenses)
        if eb.empty:
            c4.info("No expenses in this period.")
        else:
            c4.plotly_chart(charts.expense_pie(eb), use_container_width=True)
        tp = bl.top_products(sales, 8)
        if not tp.empty:
            st.plotly_chart(charts.top_products_chart(tp), use_container_width=True)

# --------------------------------------------------------------- record sale
with tab_sale:
    in_stock = products[products["quantity"] > 0] if not products.empty else products
    if in_stock.empty:
        ui.empty_state("No products in stock. Add products or restock in Inventory Management first.")
    else:
        labels = {r.id: f"{r.name} (stock: {r.quantity})" for r in in_stock.itertuples()}
        pid = st.selectbox("Product *", list(labels), format_func=lambda i: labels[i], key="sale_pid")
        prod = db.get_product(pid)
        cust_labels = {0: "Walk-in / Unknown"} | dict(zip(customers["id"], customers["name"]))
        with st.form(f"sale_form_{pid}", clear_on_submit=False):
            c1, c2, c3 = st.columns(3)
            qty = c1.number_input("Quantity *", min_value=1, max_value=int(prod["quantity"]), step=1, value=1)
            price = c2.number_input(f"Unit price ({config.CURRENCY}) *", min_value=0.0, step=1.0, value=float(prod["unit_price"]))
            sdate = c3.date_input("Date", value=today, max_value=today)
            c4, c5 = st.columns(2)
            cust = c4.selectbox("Customer", list(cust_labels), format_func=lambda i: cust_labels[i])
            note = c5.text_input("Note (optional)")
            if st.form_submit_button("Record sale", type="primary"):
                try:
                    db.add_sale(pid, qty, price, sdate, cust or None, note)
                    st.success(f"Sale recorded: {qty} x {prod['name']} = {ui.money(qty * price)}. Stock updated.")
                    st.rerun()
                except db.ValidationError as e:
                    st.error(str(e))

# ------------------------------------------------------------ record expense
with tab_exp:
    with st.form("expense_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        edate = c1.date_input("Date", value=today, max_value=today)
        ecat = c2.selectbox("Category", config.EXPENSE_CATEGORIES)
        amount = c3.number_input(f"Amount ({config.CURRENCY}) *", min_value=0.0, step=100.0, value=0.0)
        desc = st.text_input("Description (optional)")
        if st.form_submit_button("Record expense", type="primary"):
            try:
                db.add_expense(edate, ecat, amount, desc)
                st.success("Expense recorded.")
                st.rerun()
            except db.ValidationError as e:
                st.error(str(e))

# ------------------------------------------------------------------- records
with tab_rec:
    r1, r2 = st.tabs(["Sales", "Expenses"])
    with r1:
        if sales.empty:
            ui.empty_state("No sales in this period.")
        else:
            show = sales[["id", "sale_date", "product_name", "customer_name", "quantity", "unit_price", "total"]].copy()
            show["sale_date"] = show["sale_date"].dt.strftime("%Y-%m-%d")
            st.dataframe(show, hide_index=True, use_container_width=True)
            st.download_button("⬇ Export sales CSV", show.to_csv(index=False).encode("utf-8"), "sales.csv", "text/csv")
            sid = st.selectbox("Delete a sale (by ID)", show["id"].head(200).tolist(), key="del_sale")
            restore = st.checkbox("Return the units to stock", value=True)
            if st.button("🗑 Delete selected sale"):
                try:
                    db.delete_sale(sid, restore)
                    st.success("Sale deleted.")
                    st.rerun()
                except db.ValidationError as e:
                    st.error(str(e))
    with r2:
        if expenses.empty:
            ui.empty_state("No expenses in this period.")
        else:
            show = expenses.copy()
            show["expense_date"] = show["expense_date"].dt.strftime("%Y-%m-%d")
            st.dataframe(show, hide_index=True, use_container_width=True)
            st.download_button("⬇ Export expenses CSV", show.to_csv(index=False).encode("utf-8"), "expenses.csv", "text/csv")
            eid = st.selectbox("Delete an expense (by ID)", show["id"].tolist(), key="del_exp")
            if st.button("🗑 Delete selected expense"):
                try:
                    db.delete_expense(eid)
                    st.success("Expense deleted.")
                    st.rerun()
                except db.ValidationError as e:
                    st.error(str(e))
