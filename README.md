# Experienced Writer Bid Bot — Streamlit + OpenRouter

This is the Streamlit deployment version of the bid bot. It uses OpenRouter instead of OpenAI billing and is optimized to be lighter than the original Streamlit app.

## What this version does

- Only asks whether the client is a **New client** or **Returning customer**.
- Does not ask for the client name.
- Does not ask separate subject, category, deadline, or budget fields.
- Infers subject, task type, deadline, budget, missing files, and red flags from the pasted order details.
- Streams the answer while it generates.
- Uses a smaller default model for faster output: `openai/gpt-oss-20b:free`.
- Keeps your OpenRouter API key in Streamlit secrets, not in code.

## Files

```text
experienced_writer_bid_bot_streamlit/
├── app.py
├── requirements.txt
├── sample_order.txt
├── README.md
├── .gitignore
└── .streamlit/
    └── secrets.example.toml
```

## Streamlit Cloud secrets

Paste this into **Streamlit Cloud > App settings > Secrets**:

```toml
OPENROUTER_API_KEY = "your_openrouter_key_here"
OPENROUTER_MODEL = "openai/gpt-oss-20b:free"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_APP_NAME = "Experienced Writer Bid Bot"
OPENROUTER_SITE_URL = ""
```

Do not upload `.streamlit/secrets.toml` with a real key to GitHub.

## Deploy to Streamlit Community Cloud

1. Unzip this folder.
2. Create a GitHub repository, preferably private.
3. Upload all files in this folder to GitHub.
4. Go to Streamlit Community Cloud.
5. Click **New app** or **Create app**.
6. Select your GitHub repository.
7. Set the main file path to:

```text
app.py
```

8. Open **Advanced settings**.
9. Paste the secrets TOML block above into the Secrets box.
10. Click **Deploy**.

## Local testing

Create `.streamlit/secrets.toml` locally:

```toml
OPENROUTER_API_KEY = "your_openrouter_key_here"
OPENROUTER_MODEL = "openai/gpt-oss-20b:free"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_APP_NAME = "Experienced Writer Bid Bot"
OPENROUTER_SITE_URL = ""
```

Install and run:

```bash
pip install -r requirements.txt
streamlit run app.py
```

If `streamlit` is not recognized:

```bash
python -m streamlit run app.py
```

## Speed tips

- Keep the model as `openai/gpt-oss-20b:free`.
- Use **Very short** or **Short** output.
- Paste only the useful order details, not long unrelated chat history.
- Turn off **Include price/deadline strategy** unless needed.

## Security

Never paste your real API key into code, GitHub, screenshots, or public messages.
