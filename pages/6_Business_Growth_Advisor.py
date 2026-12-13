"""AI Business Growth Advisor - calculated facts first, AI suggestions second."""
import streamlit as st

import ai_engine
import business_logic as bl
import database as db
from components import charts, ui

ui.setup_page()
ui.page_header("Business Growth Advisor", "A report built from your real numbers, with AI-written recommendations.", "🚀")

sales, expenses, products, customers = bl.load_all(db)
facts = bl.build_facts(sales, expenses, products, customers)

if not facts["has_data"]:
    ui.empty_state("There are no business records yet. Add products and record sales, then come back for your growth report.")
    st.stop()

k = facts["kpis"]
st.subheader("1. Calculated facts")
ui.section_label("fact")
ui.kpi_row([
    ("Revenue", ui.money(k["revenue"]), "All recorded sales", ""),
    ("Net Profit", ui.money(k["net_profit"]), f"{k['margin_pct']:.1f}% margin", "good" if k["net_profit"] >= 0 else "bad"),
    ("Low Stock", f"{k['low_stock']}", "Products at/below reorder level", "warn" if k["low_stock"] else "good"),
])
for line in bl.calculated_insights(facts):
    ui.fact_box(line)

c1, c2 = st.columns(2)
tp = bl.top_products(sales, 6)
if not tp.empty:
    c1.plotly_chart(charts.top_products_chart(tp), use_container_width=True)
seg_counts = bl.customer_segments(customers, sales)["segment"].value_counts().rename_axis("segment").reset_index(name="customers")
if not seg_counts.empty:
    c2.plotly_chart(charts.segment_chart(seg_counts), use_container_width=True)

st.subheader("2. AI-generated recommendations")
ui.section_label("ai")
st.caption("The AI receives only the calculated facts above. Treat its suggestions as ideas to evaluate, not as guaranteed outcomes.")


def generate_report():
    with st.spinner("Analysing your business..."):
        st.session_state.advisor_result = ai_engine.generate(
            ai_engine.advisor_prompt(bl.facts_to_text(facts)), lambda: ai_engine.demo_advisor(facts),
            system=ai_engine.ADVISOR_SYSTEM, temperature=0.5)


if st.button("✨ Generate growth report", type="primary"):
    generate_report()

result = st.session_state.get("advisor_result")
if result is None:
    ui.empty_state("Press the button to generate your report.")
else:
    ui.ai_label(result)
    sections = ai_engine.split_sections(result.text, [])
    for heading, body in sections.items():
        with st.expander(heading, expanded=True):
            st.markdown(body)
    st.download_button("⬇ Download report (.md)", data=result.text, file_name="growth_report.md", mime="text/markdown")
