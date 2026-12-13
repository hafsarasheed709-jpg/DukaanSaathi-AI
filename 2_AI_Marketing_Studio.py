"""AI Marketing Studio - captions, ads, campaigns and WhatsApp messages."""
import streamlit as st

import ai_engine
import config
from components import ui

ui.setup_page()
ui.page_header("AI Marketing Studio", "Create ready-to-post marketing content for any product.", "📣")

PLATFORMS = ["Instagram", "Facebook", "WhatsApp", "TikTok", "LinkedIn", "X (Twitter)"]
LANGUAGES = ["English", "Urdu", "Roman Urdu"]
TONES = ["Friendly", "Professional", "Persuasive", "Luxury", "Humorous", "Urgent / Sale"]


def run_generation():
    inputs = st.session_state.mk_inputs
    variation = st.session_state.mk_variation
    with st.spinner("Writing your marketing content..."):
        st.session_state.mk_result = ai_engine.generate(
            ai_engine.marketing_prompt(inputs, variation),
            lambda: ai_engine.demo_marketing(inputs, variation),
            system="You are an expert marketing copywriter for small businesses.", temperature=0.9)


with st.form("marketing_form"):
    c1, c2 = st.columns(2)
    product = c1.text_input("Product name *", placeholder="e.g. Premium Basmati Rice 5kg")
    price = c2.number_input(f"Price ({config.CURRENCY}) *", min_value=0.0, value=0.0, step=10.0)
    description = st.text_area("Product description *", placeholder="Key features, quality, size, benefits...", height=90)
    audience = st.text_input("Target audience *", placeholder="e.g. families, students, restaurant owners")
    c3, c4, c5 = st.columns(3)
    platform = c3.selectbox("Platform", PLATFORMS)
    language = c4.selectbox("Language", LANGUAGES)
    tone = c5.selectbox("Marketing tone", TONES)
    submitted = st.form_submit_button("✨ Generate marketing content", type="primary")

if submitted:
    errors = []
    if not product.strip():
        errors.append("Product name is required.")
    if price <= 0:
        errors.append("Price must be greater than zero.")
    if not description.strip():
        errors.append("Product description is required.")
    if not audience.strip():
        errors.append("Target audience is required.")
    if len(description) > 1000:
        errors.append("Description must be at most 1000 characters.")
    if errors:
        for e in errors:
            st.error(e)
    else:
        st.session_state.mk_inputs = dict(product=product.strip(), description=description.strip(), price=float(price),
                                          audience=audience.strip(), platform=platform, language=language, tone=tone)
        st.session_state.mk_variation = 0
        run_generation()

result = st.session_state.get("mk_result")
if result is None:
    ui.empty_state("Fill in the form above and press Generate. Your content will appear here.")
else:
    top = st.columns([3, 1])
    with top[0]:
        ui.ai_label(result)
    if top[1].button("🔄 Regenerate", use_container_width=True):
        st.session_state.mk_variation += 1
        run_generation()
        st.rerun()
    sections = ai_engine.split_sections(result.text, ai_engine.MARKETING_SECTIONS)
    for idx, (heading, body) in enumerate(sections.items()):
        with st.expander(heading, expanded=True):
            st.markdown(body)
            ui.copy_button(body, f"mk{idx}_{st.session_state.mk_variation}")
    st.download_button("⬇ Download everything (.txt)", data=result.text, file_name="marketing_content.txt", mime="text/plain")
