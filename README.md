# Deep Research & Academic Synthesis Web Application

A production-grade, highly resilient Deep Research Agentic Web Application. It performs automated web research, executes 360-degree search planning, crawls scholarly databases, parses and deduplicates indexed documents, checks for knowledge gaps via reflective audits, and compiles findings into a formatted, publication-grade **5-page PDF report**.

The project is styled using a modern, interactive **Gemini-styled Dark Mode Interface**, equipped with user authentication, session-persistence (refresh protection), and dynamic generation cancels.

---

## Key Features

* **SQLite3 User Authentication**: Secure login, registration, and logout pathways. Restricts document downloads and research access behind active user sessions.
* **Gemini-Styled Chat Interface**: Minimalist dark-mode landing screen featuring suggestion cards, a capsule input bar, and clean assistant chat bubbles.
* **Live Generation Cancellation**: Circular stop button replaces the send icon during execution, letting users stop active background thread tasks instantly.
* **Refresh Protection & State Persistence**: Decouples active research tasks into background python worker threads. Refreshing the browser, closing the tab, or reconnecting replays logs from `index 0` and maintains status seamlessly.
* **Collapsible Logs Expander**: Hides complex terminal output, crawling steps, and Jina proxy retries inside an interactive details disclosure accordion featuring a log line counter.
* **Dynamic Markdown Preview**: Reads and renders the output Markdown report directly inside the chat interface using a client-side Markdown-to-HTML parser upon synthesis completion.
* **Upward Depth Selector Popover**: A custom popover menu showing looping depths (2 Loops/3 Loops/4 Loops) with priority badges and description cards.
* **Rate-Limit Shield**: Intercepts LLM `429 TPM/RPM` errors, performing an automatic 4.5s backoff delay and retrying requests seamlessly.

---

## Project Architecture

```
                  [Flask Web App (app.py)] ◄───► [SQLite3 (users.db)]
                             │
                             ▼
                 [Supervisor Agent Thread] (Decoupled execution)
                             │
            ┌────────────────┼────────────────┐
            ▼                ▼                ▼
        [Phase 1]        [Phase 2]        [Phase 3]
        Planning      Search & Scrape     Synthesis
                             │                │
                             ▼                ▼
                     [Chroma DB Index]   [ReportLab PDF]
```

* **`app.py`**: Flask server exposing HTTP routes, session controls, SSE log emitters, and cancellation routes.
* **`static/css/style.css`**: Stylesheet holding scrollbar configurations, popovers, landing interfaces, and login layouts.
* **`static/js/main.js`**: Replays session history, establishes EventSource hooks, clears prompts, and renders previews.
* **`agents/supervisor.py`**: Orchestrates planning, search execution, scraper retries, audits, and synthesis.
* **`agents/analyzer.py`**: Compiles chapters based on evidence with automatic TPM protection.
* **`tools/knowledge_builder.py`**: Deduplicates chunks and indexes documents.
* **`tools/pdf_generator.py`**: Converts synthesized markdown into a professional 5-page PDF.

---

## Setup Instructions

1. **Prerequisites**: Python 3.10 or higher.
2. **Install Dependencies**:
   ```bash
   pip install flask langchain-core langchain-groq reportlab chromadb requests beautifulsoup4 gunicorn
   ```
3. **Environment Setup**:
   Create a `.env` file in the root directory:
   ```env
   GROQ_API_KEY=your_groq_api_key_here
   ```

---

## How to Run

### Local Deployment
Start the Flask web app server:
```bash
python app.py
```
Open your browser and navigate to:
```text
http://localhost:5000
```
1. Click **Create account** to register.
2. Log in to access the dashboard.
3. Toggle the **Depth** settings pill to customize iterations and launch your research!

### Production Deployment
Deploy online using the production WSGI server:
```bash
gunicorn app:app
```
*(Refer to `deployment_guide.md` for Render and Hugging Face Spaces setups).*

---

## Output Files
* **`output.txt`**: The complete synthesized Markdown research report.
* **`output.pdf`**: The publication-grade, professionally styled 5-page PDF document.
