"""DukaanSaathi AI - entry point and Dashboard.  Run with:  streamlit run app.py"""
import streamlit as st
from PIL import Image

import ai_engine
import business_logic as bl
import config
import database as db
from components import charts, ui

st.set_page_config(page_title=config.APP_NAME, page_icon=Image.open(config.LOGO_PATH), layout="wide",
                   initial_sidebar_state="expanded")

PAGES = {
    "assistant": st.Page("pages/1_AI_Business_Assistant.py", title="AI Business Assistant", icon="💬", url_path="assistant"),
    "marketing": st.Page("pages/2_AI_Marketing_Studio.py", title="AI Marketing Studio", icon="📣", url_path="marketing"),
    "inventory": st.Page("pages/3_Inventory_Management.py", title="Inventory Management", icon="📦", url_path="inventory"),
    "analytics": st.Page("pages/4_Sales_Analytics.py", title="Sales Analytics", icon="📈", url_path="analytics"),
    "customers": st.Page("pages/5_Customer_Management.py", title="Customer Management", icon="👥", url_path="customers"),
    "advisor": st.Page("pages/6_Business_Growth_Advisor.py", title="Business Growth Advisor", icon="🚀", url_path="advisor"),
}
SHORTCUTS = [
    ("assistant", "Ask questions about sales, stock and expenses in plain language."),
    ("marketing", "Generate captions, ads and WhatsApp messages in seconds."),
    ("inventory", "Add, edit and track products with low-stock alerts."),
    ("analytics", "Record sales and expenses and see profit trends."),
    ("customers", "Manage customers, purchase history and segments."),
    ("advisor", "Get a growth report based on your real numbers."),
]


def dashboard():
    ui.setup_page()
    st.markdown(
        f"""<div class="ds-hero"><h1>Welcome to {config.APP_NAME}</h1>
        <div class="tag">{config.APP_TAGLINE}</div>
        <p>{config.APP_NAME} is an AI-powered business automation and growth platform for shopkeepers, retailers and
        local entrepreneurs. Manage stock, sales and customers in one place and use Generative AI to market,
        plan and grow your business.</p></div>""",
        unsafe_allow_html=True,
    )
    if db.data_mode() == "demo":
        st.info("This workspace was loaded with **fictional demo data**. Open **Data Management** at the bottom of this page "
                "to clear it and start with your own records.")

    sales, expenses, products, customers = bl.load_all(db)
    k = bl.compute_kpis(sales, expenses, products, customers)

    st.subheader("Business performance overview")
    ui.kpi_row([
        ("Total Revenue", ui.money(k["revenue"]), f"{k['transactions']} sales recorded", ""),
        ("Total Expenses", ui.money(k["expenses"]), "Operating expenses", ""),
        ("Net Profit", ui.money(k["net_profit"]), f"{k['margin_pct']:.1f}% margin (Revenue - Expenses)",
         "good" if k["net_profit"] >= 0 else "bad"),
        ("Total Products", f"{k['products']}", f"Stock value {ui.money(k['inventory_value_retail'])}", ""),
        ("Low Stock Products", f"{k['low_stock']}", "At or below reorder level", "warn" if k["low_stock"] else "good"),
        ("Total Customers", f"{k['customers']}", "Registered customers", ""),
    ])

    st.subheader("Quick access")
    cols = st.columns(3)
    for i, (key, desc) in enumerate(SHORTCUTS):
        with cols[i % 3]:
            st.page_link(PAGES[key], label=PAGES[key].title, icon=PAGES[key].icon, use_container_width=True)
            st.caption(desc)

    st.subheader("Trends")
    c1, c2 = st.columns(2)
    with c1:
        daily = bl.financial_trend(sales, expenses, "W")
        if daily.empty:
            ui.empty_state("No sales yet. Record a sale to see the trend.")
        else:
            st.plotly_chart(charts.sales_trend(daily, "Weekly Sales Trend"), use_container_width=True)
    with c2:
        monthly = bl.financial_trend(sales, expenses, "M")
        if monthly.empty:
            ui.empty_state("No financial records yet.")
        else:
            st.plotly_chart(charts.revenue_vs_expense(monthly, "Monthly Revenue vs Expenses"), use_container_width=True)

    c3, c4 = st.columns(2)
    with c3:
        inv = bl.inventory_by_category(products)
        if inv.empty:
            ui.empty_state("No products yet. Add products in Inventory Management.")
        else:
            st.plotly_chart(charts.inventory_overview(inv), use_container_width=True)
    with c4:
        st.markdown("**Recent transactions**")
        if sales.empty:
            ui.empty_state("No transactions yet.")
        else:
            recent = sales.head(8)[["sale_date", "product_name", "customer_name", "quantity", "total"]].copy()
            recent["sale_date"] = recent["sale_date"].dt.strftime("%Y-%m-%d")
            recent.columns = ["Date", "Product", "Customer", "Qty", f"Total ({config.CURRENCY})"]
            st.dataframe(recent, hide_index=True, use_container_width=True)

    st.subheader("Business insights")
    facts = bl.build_facts(sales, expenses, products, customers)
    ui.section_label("fact")
    for line in bl.calculated_insights(facts)[:5]:
        ui.fact_box(line)
    if st.button("✨ Generate AI insights", key="dash_ai"):
        with st.spinner("Thinking..."):
            facts_text = bl.facts_to_text(facts)
            res = ai_engine.generate(ai_engine.dashboard_prompt(facts_text), lambda: ai_engine.demo_dashboard(facts),
                                     system=ai_engine.ASSISTANT_SYSTEM)
        ui.section_label("ai")
        ui.ai_label(res)
        st.markdown(res.text)

    with st.expander("Data Management (demo data and reset)"):
        st.write("**Reset to demo data** replaces every record with fictional sample data. "
                 "**Clear all data** deletes everything so you can start with your own business. Both actions cannot be undone.")
        confirm = st.checkbox("I understand that this will delete my current records", key="confirm_data")
        d1, d2 = st.columns(2)
        if d1.button("Reset to demo data", disabled=not confirm):
            db.reset_demo()
            st.success("Demo data restored.")
            st.rerun()
        if d2.button("Clear all data", disabled=not confirm):
            db.clear_all()
            st.success("All data cleared.")
            st.rerun()


navigation = st.navigation(
    [st.Page(dashboard, title="Dashboard", icon="🏠", url_path="dashboard", default=True)] + list(PAGES.values())
)
navigation.run()
