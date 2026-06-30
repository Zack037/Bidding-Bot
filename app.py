import json
import os
import time
from typing import Dict, Generator, Optional

import requests
import streamlit as st


DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-oss-20b:free"
DEFAULT_PROFILE = (
    "I have been working on this platform for over 2 years as an experienced writer. "
    "I focus on careful instruction-following, clear structure, timely delivery, and reasonable revision support."
)


st.set_page_config(
    page_title="Experienced Writer Bid Bot",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      .block-container {padding-top: 1.5rem; max-width: 1100px;}
      textarea {font-size: 0.98rem !important;}
      .small-note {font-size: 0.9rem; color: #667085;}
      .success-box {border: 1px solid #d0d5dd; border-radius: 14px; padding: 14px; background: #f9fafb;}
      .stButton button {width: 100%; border-radius: 12px; font-weight: 700;}
      .stDownloadButton button {width: 100%; border-radius: 12px;}
    </style>
    """,
    unsafe_allow_html=True,
)


def get_secret(name: str, default: str = "") -> str:
    """Read from Streamlit secrets first, then environment variables."""
    try:
        value = st.secrets.get(name, "")
    except Exception:
        value = ""
    return str(value or os.getenv(name, default) or default).strip()


def clean_text(value: Optional[str]) -> str:
    return str(value or "").replace("\r\n", "\n").strip()


def clamp_text(value: str, max_chars: int = 14000) -> str:
    text = clean_text(value)
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n\n[Note: Extra pasted text was cut to keep generation fast.]"


def token_budget(length: str) -> int:
    length = clean_text(length).lower()
    if "very" in length:
        return 240
    if "medium" in length:
        return 560
    return 360


def build_system_instructions() -> str:
    return """You are an experienced writer bid-chat assistant.

Generate quick, natural, professional, ready-to-paste bid messages for client chats.

Rules:
- Start naturally, usually with "Hello," but never include or ask for the client's name.
- The writer has over 2 years of platform experience. Use that truthfully.
- Use WHO / WHAT / WHY: who the writer is, what the order needs, why the writer can help.
- Be specific to the pasted order details. Avoid generic filler.
- Keep wording short, simple, human, and confident without exaggeration.
- Do not use "kindly".
- Do not use "dear" unless specifically requested.
- Do not say "I am the perfect fit."
- Do not fake degrees, reviews, ratings, completed orders, or subject expertise.
- Do not guarantee grades, marks, approval, or impossible results.
- The app should only need client status: New client or Returning customer.
- Do not ask for or include a client name.
- Infer subject/category, deadline, budget, task type, files, instructions, and red flags from pasted order details.
- If important info is missing, mention it in the smart question or red-flags section, not as an extra app-field request.
- If files/rubric/instructions are missing, politely request them from the client.
- If pages, price, deadline, or scope conflict, mention it politely.
- If client status is Returning customer, lightly acknowledge it without inventing previous work details.
- If asked about originality, describe safe process: careful drafting, citations where needed, and checking similarity through allowed tools. Do not promise Turnitin unless explicitly supplied.
- If the task may be graded academic work, frame help safely as writing support, research guidance, outlining, editing, formatting, citations, feedback, or draft improvement.
- Output must be ready for manual copy-paste."""


def build_user_prompt(data: Dict[str, str]) -> str:
    question_section = ""
    if data.get("include_question"):
        question_section = "\nONE SMART QUESTION TO ASK:\n[Ask one useful client-facing question only if needed. Do not ask for client name. Write 'No question needed' if everything is clear.]"

    strategy_section = ""
    if data.get("include_strategy"):
        strategy_section = "\nPRICE / DEADLINE STRATEGY:\n[Give a short practical strategy based on complexity, urgency, budget, and scope.]"

    writer_profile = clean_text(data.get("writer_profile")) or DEFAULT_PROFILE

    return f"""MESSAGE TYPE:
{clean_text(data.get('mode')) or 'First bid'}

TONE:
{clean_text(data.get('tone')) or 'Experienced'}

LENGTH:
{clean_text(data.get('length')) or 'Short'}

CLIENT STATUS:
{clean_text(data.get('client_status')) or 'New client'}

AUTO-INFERENCE:
Use the pasted order details to infer subject/category, deadline, budget/target price, task type, files/instructions, and missing details. Never ask for or include the client's name.

WRITER PROFILE:
{writer_profile}

ORDER DETAILS:
{clamp_text(data.get('order_details', ''), 14000)}

Generate exactly this format:

READY-TO-SEND BID:
[Main message ready to paste manually into chat.]

SHORT VERSION:
[Short 1-2 line version.]{question_section}{strategy_section}

MISSING DETAILS / RED FLAGS:
[Brief note about missing files, unclear instructions, unrealistic deadline, scope mismatch, or "None obvious."]"""


def stream_openrouter(
    *,
    api_key: str,
    base_url: str,
    model: str,
    prompt: str,
    length: str,
    app_name: str,
    site_url: str,
) -> Generator[str, None, None]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "X-Title": app_name or "Experienced Writer Bid Bot",
    }
    if site_url:
        headers["HTTP-Referer"] = site_url

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": build_system_instructions()},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.35,
        "top_p": 0.9,
        "max_tokens": token_budget(length),
        "stream": True,
    }

    url = f"{base_url.rstrip('/')}/chat/completions"

    with requests.post(url, headers=headers, json=payload, stream=True, timeout=(15, 75)) as response:
        if response.status_code >= 400:
            detail = response.text[:1500]
            raise RuntimeError(f"OpenRouter request failed ({response.status_code}): {detail}")

        for raw_line in response.iter_lines(decode_unicode=True):
            if not raw_line:
                continue
            line = raw_line.strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if not data or data == "[DONE]":
                continue
            try:
                parsed = json.loads(data)
                delta = parsed.get("choices", [{}])[0].get("delta", {})
                content = delta.get("content") or ""
                if content:
                    yield content
            except json.JSONDecodeError:
                continue


def read_uploaded_text(files) -> str:
    chunks = []
    allowed = {"txt", "csv", "md", "markdown", "rtf"}
    for file in files or []:
        ext = file.name.rsplit(".", 1)[-1].lower() if "." in file.name else ""
        if ext not in allowed:
            chunks.append(f"\n\n[Skipped {file.name}: only TXT, CSV, MD, Markdown, and RTF are read in this fast version.]")
            continue
        try:
            text = file.read().decode("utf-8", errors="replace")
            chunks.append(f"\n\n--- Attached text from {file.name} ---\n{text}")
        except Exception as exc:
            chunks.append(f"\n\n[Could not read {file.name}: {exc}]")
    return "".join(chunks)


st.title("⚡ Experienced Writer Bid Bot")
st.caption("Streamlit + OpenRouter version. Only choose whether the client is new or returning, paste the order details, and generate a ready-to-send bid.")

api_key = get_secret("OPENROUTER_API_KEY")
default_model = get_secret("OPENROUTER_MODEL", DEFAULT_MODEL)
base_url = get_secret("OPENROUTER_BASE_URL", DEFAULT_BASE_URL)
app_name = get_secret("OPENROUTER_APP_NAME", "Experienced Writer Bid Bot")
site_url = get_secret("OPENROUTER_SITE_URL", "")

if not api_key:
    st.error("Missing OPENROUTER_API_KEY. Add it in Streamlit Cloud secrets before generating.")

with st.sidebar:
    st.header("Settings")
    model = st.text_input("OpenRouter model", value=default_model, help="Fast default: openai/gpt-oss-20b:free")
    mode = st.selectbox("Message type", ["First bid", "Follow-up", "Revision response", "Clarification message"])
    tone = st.selectbox("Tone", ["Experienced", "Warm", "Direct", "Friendly", "Premium/professional"])
    length = st.selectbox("Length", ["Very short", "Short", "Medium"], index=1)
    include_question = st.checkbox("Include one smart question", value=True)
    include_strategy = st.checkbox("Include price/deadline strategy", value=False)
    st.markdown("<p class='small-note'>For speed, use Very short or Short and keep the model as openai/gpt-oss-20b:free.</p>", unsafe_allow_html=True)

left, right = st.columns([1, 1], gap="large")

with left:
    st.subheader("1. Order information")
    client_status = st.radio(
        "Client status",
        ["New client", "Returning customer"],
        horizontal=True,
        help="This is the only client detail the app needs. Client name is not needed.",
    )

    order_details = st.text_area(
        "Paste order details",
        height=310,
        placeholder="Paste the full order, rubric, client message, deadline, pages, budget, files note, or instructions here...",
    )

    uploaded_files = st.file_uploader(
        "Optional text files",
        accept_multiple_files=True,
        type=["txt", "csv", "md", "markdown", "rtf"],
        help="For fastest performance, paste text directly. PDF/DOCX reading is not included in this lightweight version.",
    )

with right:
    st.subheader("2. Writer profile")
    writer_profile = st.text_area(
        "Profile to use truthfully",
        height=175,
        value=DEFAULT_PROFILE,
    )
    st.info("The app will automatically infer subject, deadline, budget, task type, missing files, and red flags from the pasted order details.")

    generate = st.button("⚡ Generate bid", type="primary", disabled=not bool(api_key))
    clear = st.button("Clear output")

if clear:
    st.session_state["generated_text"] = ""

if generate:
    attached_text = read_uploaded_text(uploaded_files)
    combined_details = clean_text(order_details + attached_text)

    if not combined_details:
        st.warning("Paste the order details first.")
    else:
        data = {
            "client_status": client_status,
            "order_details": combined_details,
            "writer_profile": writer_profile,
            "mode": mode,
            "length": length,
            "tone": tone,
            "include_question": include_question,
            "include_strategy": include_strategy,
        }
        prompt = build_user_prompt(data)
        output_placeholder = st.empty()
        status_placeholder = st.empty()
        full_text = ""
        started = time.time()

        try:
            status_placeholder.info("Generating...")
            for piece in stream_openrouter(
                api_key=api_key,
                base_url=base_url,
                model=model or default_model,
                prompt=prompt,
                length=length,
                app_name=app_name,
                site_url=site_url,
            ):
                full_text += piece
                output_placeholder.markdown(full_text.replace("\n", "  \n"))

            if not full_text.strip():
                full_text = "No text returned. Try another OpenRouter model."
                output_placeholder.warning(full_text)
            else:
                status_placeholder.success(f"Done in {time.time() - started:.1f} seconds.")
            st.session_state["generated_text"] = full_text
        except Exception as exc:
            st.session_state["generated_text"] = ""
            status_placeholder.error(str(exc))

st.subheader("Generated output")
result = st.session_state.get("generated_text", "")
if result:
    st.text_area("Copy from here", value=result, height=360)
    st.download_button(
        "Download TXT",
        data=result,
        file_name="experienced_writer_generated_bid.txt",
        mime="text/plain",
    )
else:
    st.markdown("<div class='success-box'>Your generated bid will appear here.</div>", unsafe_allow_html=True)
