# AI Sales Agent: online laptop store

## Run
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=...   # optional; without it the agent runs on rules (Windows: set)
    streamlit run app.py           # chat and dashboard (dashboard password: demo)
    uvicorn api:app                # optional REST API
    python evaluate.py             # scenario tests

## Deploy (Streamlit Community Cloud)
Push to GitHub, create an app pointing to app.py, and add ANTHROPIC_API_KEY and ADMIN_PASSWORD as secrets.
Commit after each change you make, so the history is meaningful and yours.

## Business understanding
- Customers: students, programmers, gamers. Catalogue: three synthetic models (db.py).
- Current journey (assumed): browse, compare, ask staff, delay, buy or drop.
- Pain points and objections: unsure which specs matter, price, competitor offers, indecision.
- Conversion: customer types "confirm order X" (demo order).
- AI value: instant qualification, consistent follow-up, objection data for managers.

## Architecture
Streamlit / FastAPI -> agent.py (business rules -> LLM -> price guard -> rule fallback) -> SQLite.
APScheduler runs follow-ups and the 20:00 daily report (saved to reports/, posted to REPORT_WEBHOOK if set).

## Model choice
| Option | Trade-off |
|---|---|
| Claude Haiku (default) | Chosen as the low-cost, low-latency tier for short sales chats |
| Claude Sonnet | Likely stronger reasoning, higher cost and latency |
| Rules only | Free and predictable, but weak at understanding free text |

Benchmark: NOT YET MEASURED. Set LLM_MODEL to each model, run the same chats, and record accuracy, latency and tokens.

## Evaluation
evaluate.py covers the mandatory scenarios offline. Also score 20 live LLM chats by hand for accuracy,
hallucination, qualification and tone. Flagged replies (metrics table) are reviewed and turned into new test cases.

## Unit economics (estimate method)
Cost per chat = turns x (input tokens x input price + output tokens x output price).
Set USD_PER_M_IN and USD_PER_M_OUT from the provider's current pricing page; the report then totals cost.
Cost per conversion = total LLM cost / conversions. Add hosting.

## Limitations and next steps
- Qualification, intent and objections use keyword rules, so they can misread negation or unusual phrasing.
- The LLM does not call tools itself; code performs actions. Native tool calling is the next step.
- Price guard checks rupee amounts written with the ₹ sign only, not specs or other formats.
- Follow-ups are in-app only. Customer ID has no authentication. SQLite on free hosting may reset.
