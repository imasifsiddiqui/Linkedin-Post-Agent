import streamlit as st
from utils.config import AppConfig
from services.groq_service import GroqPostGenerator, AVAILABLE_MODELS
from services.linkedin_service import LinkedInClient

# ── Page Configuration ────────────────────────────────────────────────────────
st.set_page_config(
    page_title="LinkedIn Post Agent",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Session State Initialization ──────────────────────────────────────────────
config = AppConfig.from_env()

if "generated_post" not in st.session_state:
    st.session_state.generated_post = ""
if "post_history" not in st.session_state:
    st.session_state.post_history = []

# ── Sidebar: Credentials & Settings ───────────────────────────────────────────
with st.sidebar:
    st.title("⚙️ Configuration")
    st.caption("Values auto-load from `.env` if present.")

    groq_api_key = st.text_input(
        "Groq API Key",
        value=config.groq_api_key,
        type="password",
        help="Get your key at console.groq.com",
    )
    selected_model = st.selectbox("Groq Model", options=AVAILABLE_MODELS, index=0)

    st.divider()
    st.subheader("LinkedIn Credentials")
    linkedin_token = st.text_input(
        "Access Token (OAuth 2.0)",
        value=config.linkedin_access_token,
        type="password",
        help="Requires 'w_member_social' scope (and 'openid' + 'profile' for auto-URN lookup).",
    )
    linkedin_urn = st.text_input(
        "Author URN (optional)",
        value=config.linkedin_author_urn,
        placeholder="urn:li:person:XXXXXXXX",
        help="Leave blank to auto-detect from your Access Token.",
    )
    visibility = st.selectbox(
        "Post Visibility",
        options=["PUBLIC", "CONNECTIONS"],
        index=0,
    )

    if st.button("🔍 Verify LinkedIn Token", use_container_width=True):
        if not linkedin_token:
            st.error("Enter a LinkedIn Access Token first.")
        else:
            try:
                client = LinkedInClient(linkedin_token, config.linkedin_api_version)
                detected_urn = client.get_author_urn()
                st.success(f"Connected! URN: `{detected_urn}`")
            except Exception as exc:
                st.error(str(exc))

# ── Main UI ───────────────────────────────────────────────────────────────────
st.title("💼 LinkedIn Post Agent")
st.markdown("Generate high-engagement LinkedIn posts with **Groq** and publish them directly via the **LinkedIn REST API**.")

col_left, col_right = st.columns([1, 1], gap="large")

# ── Left Column: Post Briefing ────────────────────────────────────────────────
with col_left:
    st.subheader("1. Compose Brief")
    with st.form("generate_form"):
        topic = st.text_area(
            "What do you want to post about?",
            placeholder="e.g., 3 lessons learned from migrating a monolith to microservices in production...",
            height=110,
        )
        c1, c2 = st.columns(2)
        with c1:
            tone = st.selectbox(
                "Tone",
                ["Insightful & Professional", "Storytelling & Personal", "Bold & Contrarian", "Educational & Tactical", "Casual & Conversational"],
            )
            length = st.selectbox(
                "Length",
                ["Short (~100 words)", "Medium (~200 words)", "Long (~350 words)"],
                index=1,
            )
        with c2:
            audience = st.text_input(
                "Target Audience",
                value="Software Engineers, Tech Leads & Founders",
            )
            include_cta = st.checkbox("Include Call-to-Action (CTA)", value=True)
            include_hashtags = st.checkbox("Include 3–5 Hashtags", value=True)

        extra_context = st.text_area(
            "Extra Context / Key Points (optional)",
            placeholder="Paste bullet points, stats, or links you want woven in...",
            height=80,
        )

        generate_submitted = st.form_submit_button("✨ Generate Post", type="primary", use_container_width=True)

    if generate_submitted:
        if not groq_api_key:
            st.error("Please provide a Groq API Key in the sidebar.")
        elif not topic.strip():
            st.warning("Please enter a topic or core idea.")
        else:
            with st.spinner(f"Drafting with {selected_model}..."):
                try:
                    generator = GroqPostGenerator(groq_api_key)
                    draft = generator.generate_post(
                        topic=topic.strip(),
                        tone=tone,
                        audience=audience.strip(),
                        length=length,
                        include_hashtags=include_hashtags,
                        include_cta=include_cta,
                        model=selected_model,
                        extra_context=extra_context.strip() or None,
                    )
                    st.session_state.generated_post = draft
                    st.toast("Draft generated!", icon="✅")
                except Exception as exc:
                    st.error(str(exc))

# ── Right Column: Review, Edit & Publish ──────────────────────────────────────
with col_right:
    st.subheader("2. Review, Edit & Publish")
    edited_post = st.text_area(
        "Final Post Content (editable)",
        value=st.session_state.generated_post,
        height=320,
        placeholder="Your generated LinkedIn post will appear here...",
        key="post_editor",
    )
    st.session_state.generated_post = edited_post

    char_count = len(edited_post)
    if char_count > 3000:
        st.error(f"Character count: {char_count} / 3,000 (Exceeds LinkedIn limit!)")
    else:
        st.caption(f"Character count: **{char_count}** / 3,000")

    pub_col1, pub_col2 = st.columns([2, 1])
    with pub_col1:
        publish_clicked = st.button(
            "🚀 Publish to LinkedIn",
            type="primary",
            use_container_width=True,
            disabled=(char_count == 0 or char_count > 3000),
        )
    with pub_col2:
        if st.button("🗑️ Clear", use_container_width=True):
            st.session_state.generated_post = ""
            st.rerun()

    if publish_clicked:
        if not linkedin_token:
            st.error("Please provide a LinkedIn Access Token in the sidebar.")
        else:
            with st.spinner("Publishing to LinkedIn..."):
                try:
                    li_client = LinkedInClient(linkedin_token, config.linkedin_api_version)
                    author = linkedin_urn.strip() or li_client.get_author_urn()
                    success, post_id = li_client.publish_text_post(
                        text=edited_post,
                        author_urn=author,
                        visibility=visibility,
                    )
                    if success:
                        st.success(f"Published successfully! Post ID: `{post_id}`")
                        st.session_state.post_history.insert(
                            0,
                            {"id": post_id, "visibility": visibility, "text": edited_post[:180] + ("..." if len(edited_post) > 180 else "")},
                        )
                except Exception as exc:
                    st.error(str(exc))

# ── Published History ─────────────────────────────────────────────────────────
if st.session_state.post_history:
    st.divider()
    st.subheader("📜 Session Publish History")
    for item in st.session_state.post_history:
        with st.expander(f"Post `{item['id']}` ({item['visibility']})"):
            st.write(item["text"])
