# AITS — AI Playwright Test Script Generator

A lightweight, zero-bloat web tool that ports the **3-Stage AI Pipeline** from **Nexus One** (NLP Engine → Live DOM Locator Engine → Code Refinement Engine) and outputs clean, production-ready **pytest + Python Playwright** test suites conforming to the **PyPlaywright Page Object Model** framework.

---

## Key Features

1. **Lightweight Web UI**
   - Single-page frontend with dark glassmorphic styling
   - Test intent prompt input with preloaded scenario templates
   - File/Module naming prefix field
   - One-click copy-to-clipboard for every generated file
   - One-click ZIP download with exact project directory paths (`src/locators/`, `src/pages/`, `src/tests/ui/`)

2. **3-Stage AI Pipeline**
   - **Stage 1 (NLP Parser)**: Deconstructs human natural language into a structured JSON test model.
   - **Stage 2 (DOM & Locator Engine)**: Uses headless Playwright browser to inspect live target web pages, extract DOM candidates, and synthesize reliable XPaths/CSS selectors.
   - **Stage 3 (PyPlaywright POM Generator)**: Synthesizes `Locators` classes, `BasePage` Page Objects with `@allure.step` actions, and pytest test suites with `@pytest.mark`.

3. **Multi-Provider LLM Support**
   - Google Gemini (Gemini 2.5 Flash / Pro)
   - OpenAI (GPT-4o, GPT-4o-mini)
   - Groq (Ultra-fast Llama 3.3 70B)
   - Ollama (Local offline models: `llama3`, `deepseek-r1`, `qwen2.5-coder`)
   - Custom OpenAI-compatible / LiteLLM proxy

---

## Quick Start

### 1. Prerequisites
- Python 3.10+
- Chrome/Chromium for Playwright (optional for live DOM extraction)

### 2. Install Dependencies
```bash
cd D:\Sakthi\AITS\backend
pip install -r requirements.txt
playwright install chromium
```

### 3. Configure API Key
Create `backend/.env` or configure directly inside the UI Settings modal:
```env
PORT=5005
AI_PROVIDER=GOOGLE
AI_MODEL=gemini-2.5-flash
GOOGLE_API_KEY=your_gemini_key_here
```

### 4. Run AITS Web App
```bash
# Using Python directly
cd D:\Sakthi\AITS\backend
python app.py

# Or double-click:
start_aits.bat
```
Open **http://127.0.0.1:5005** in your browser.

---

## Output Architecture (PyPlaywright Framework Format)

The tool generates files ready to be pasted or extracted directly into `D:\Sakthi\Playwright_Latest_Code\fss_iqa_pg_oab_playwright\PyPlaywright_Automation`:

```
PyPlaywright_Automation/
├── src/
│   ├── locators/
│   │   └── <module>_locators.py    # Class <Module>Locators
│   ├── pages/
│   │   └── <module>/
│   │       └── <module>_page.py    # Class <Module>Page(BasePage)
│   └── tests/
│       └── ui/
│           └── test_<module>.py    # Class Test<Module> with @pytest.mark
└── standalone_test_<module>.py     # Single-file runnable script
```

---

## Direct LLM Prompt
If you prefer generating scripts directly in ChatGPT, Claude, or Gemini without running the local server, see [PROMPT.md](PROMPT.md).
