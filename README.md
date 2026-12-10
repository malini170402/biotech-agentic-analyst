# Biotech Agentic Analyst

An agentic workflow for analyzing scientific papers: extract figures from PDFs using Mistral OCR 4, then run CrewAI agentic flow to generate structured intelligence — key findings, biological significance, quantitative highlights, and knowledge-base tags — for each figure.

We use:

- [CrewAI](https://docs.crewai.com/) for multi-agent orchestration (Flow + Crew)
- [Mistral OCR 4](https://docs.mistral.ai/models/model-cards/ocr-4-0) for PDF conversion and figure extraction
- [Mistral](https://mistral.ai/) as the LLM provider
- [Streamlit](https://streamlit.io/) for an interactive UI

## How It Works

1. Upload a scientific PDF
2. Mistral OCR 4 runs with Document AI structured output to identify and extract all figures, axis labels, and captions in one pass
3. A CrewAI Flow with Analyst agent produces structured intelligence for each figure:
   - Chart type and key finding
   - Variables and conditions compared
   - Quantitative highlights
   - Biological significance
   - Knowledge-base tags
4. Results are displayed in the Streamlit UI with figure thumbnails

## What's new

The UI now uses one shared design system (`theme.py` plus `.streamlit/config.toml`) across the sidebar, header, empty state, progress, results and chat, and the two core features are extended:

**Extended figure extraction: Extraction gallery**
- Shows every figure Mistral OCR 4 found, not only the ones that passed the checks
- Each figure is marked Kept, Not a data chart, Failed sanity check or Not analyzed, with the agent's rejection reason
- Filter by status and page; inspect captions, OCR data summaries and conditions

**Extended figure intelligence: search, insights, Q&A and export**
- Search and filter findings by text, chart type and keyword
- Cross-figure insights: chart-type mix, most common keywords, keywords shared between figures, and a table of key numbers
- Ask the paper: grounded Q&A that answers only from the figure intelligence and cites figures like (Fig. 2)
- Export a Markdown report, a CSV table or JSON data

Optional: set `MISTRAL_CHAT_MODEL` in `.env` to choose the model used for Q&A (default `mistral-small-latest`).

## Set Up

### Create .env File

Create a `.env` file in the root directory with the following content:

```env
MISTRAL_API_KEY=<your_mistral_api_key>
```

### Install Dependencies

```bash
uv sync
source .venv/bin/activate
```

On Windows (PowerShell):

```powershell
uv sync
.venv\Scripts\activate.ps1
```

## Run the Streamlit App

```bash
streamlit run app.py
```

Open the URL shown in the terminal (e.g. `http://localhost:8501`). Upload a scientific PDF in the sidebar and click **Run Analysis** to trigger the full workflow.

## 📬 Stay Updated with Our Newsletter!

**Get a FREE Data Science eBook** 📖 with 150+ essential lessons in Data Science when you subscribe to our newsletter! Stay in the loop with the latest tutorials, insights, and exclusive resources. [Subscribe now!](https://join.dailydoseofds.com)

[![Daily Dose of Data Science Newsletter](https://github.com/patchy631/ai-engineering/blob/main/resources/join_ddods.png)](https://join.dailydoseofds.com)

## Contribution

Contributions are welcome! Feel free to fork this repository and submit pull requests with your improvements.