# Ask the Work-Order Data: a Claude API SQL Chatbot

**LLM tool use (Claude API) · text-to-SQL · DuckDB · Streamlit · pytest · evaluation harness**

Ask plain-English questions about **583,011 District of Columbia DOT work orders** and get answers backed by SQL. Claude reads the database schema and business rules, writes a read-only query, runs it through a tool, checks the result and answers. Every query it ran is shown next to the answer, so the numbers can be checked.

It builds on my [Cityworks work-order analytics](https://github.com/miraquddus/cityworks-work-order-analytics) project, which cleaned the data, defined the data-quality rules and built the Power BI model. This project adds a natural-language front end for people who don't write SQL.

> **Example.** *"What is the median days to close for pothole repairs?"*
> The bot runs `SELECT median(cycle_days) FROM workorders WHERE lifecycle = 'Closed' AND work_type = 'POTHOLE STREET REPAIR'` and answers about 2.2 days. It counts only formally closed orders, because the source system's own days-to-close field is unreliable for anything else.

## How it works

```mermaid
flowchart LR
    U[User question] --> A[Claude<br/>system prompt = schema + business rules]
    A -- run_sql tool call --> G[SQL guard<br/>single SELECT, allowed tables, row limit]
    G --> D[(DuckDB<br/>read-only, no file access)]
    D -- rows or error --> A
    A -- final answer + queries --> U
```

1. **Schema prompt (`schema.py`).** Built from the live database: tables, column types, the exact values of low-cardinality columns, and ranges of numeric and date columns. It also holds the business rules an analyst would know, for example: use `cycle_days` only for closed orders, "Completed" means never formally closed, and raw ward comparisons are confounded by work mix. The prompt is marked for **prompt caching**, so repeat calls cost less.
2. **Tool-use loop (`agent.py`).** Claude calls `run_sql` as many times as it needs (up to 8 steps). Errors and rejected queries go back to the model as tool results, so it can fix its SQL and retry.
3. **Safety in layers.**
   - `guard.py` parses every query with `sqlglot`. It allows only a single `SELECT` over the three known tables and blocks file-reading functions such as `read_csv`, writes, `COPY`, `ATTACH` and multiple statements. It adds a 200-row limit when the query has none.
   - The database is opened **read-only** with `enable_external_access = false`. Even a query that got past the guard couldn't change data or read files.
   - The system prompt tells the model to treat text inside data values as data, not instructions.
4. **Follow-up questions.** The last four turns are passed as history, so "and in Ward 3?" works.

## Evaluation

`eval/questions.json` has **20 questions with hand-written gold SQL**: counts, medians, percentages, joins to the date table, rankings and data-quality questions.

`eval/run_eval.py` asks the bot each question and reports two scores. **Strict execution accuracy** checks whether the bot's final query returns exactly the gold rows. **Answer contained** checks whether the gold answer appears in any of the bot's query results, which allows for extra context such as runners-up. The comparison works column by column, ignores row order and column names, allows extra columns and rounds to one decimal. It also records failed queries, model calls and tokens per question.

**Results (`claude-sonnet-5-5`, Dec 2026):** the gold answer appeared in the bot's query results for **18 of 20 questions (90%)**. Strict execution accuracy was **11 of 20**, because the bot often returns useful context the gold query doesn't have, such as the runners-up in a "which ward has the most" question. I reviewed the two misses by hand. In one, the bot excluded canceled orders from a backlog count, following the business rule in its prompt (11,061 against the gold 11,063). In the other, it computed the right percentage (99.1%) in its written answer instead of in SQL. Each question used 2.1 model calls and about 1,200 tokens on average. Full table: [`eval/RESULTS.md`](eval/RESULTS.md).

```bash
python eval/run_eval.py          # writes eval/results.json and eval/RESULTS.md
```

Or run it on GitHub: **Actions → eval → Run workflow** (needs the `ANTHROPIC_API_KEY` repository secret). The results are committed back to `eval/`.

## Tests

There are 61 `pytest` tests, and they run in CI on every push without an API key. A fake Anthropic client replays scripted responses against a small synthetic database. The tests cover:

- the SQL guard: allowed queries, 15 kinds of unsafe or invalid SQL, and row limits
- the read-only connection and blocked file access
- the tool-use loop: tool results returned to the model, error recovery, the step limit, conversation history and prompt caching
- the evaluation comparison logic, plus a check that every gold query passes the guard

```bash
pip install -e ".[dev]"
pytest
```

## Run it

```bash
git clone https://github.com/miraquddus/cityworks-sql-chatbot.git
cd cityworks-sql-chatbot
pip install -e ".[app]"

python -m sqlbot.db                       # downloads the data and builds data/cityworks.duckdb

export ANTHROPIC_API_KEY=sk-ant-...       # Windows PowerShell: $env:ANTHROPIC_API_KEY="sk-ant-..."
streamlit run app.py                      # web chat
python -m sqlbot.cli --show-sql           # or chat in the terminal
```

The model defaults to `claude-sonnet-5-5`. Set `CLAUDE_MODEL` to use another one.

## Repository layout

```
src/sqlbot/
  db.py        download source files, build DuckDB, open it read-only
  schema.py    schema + business-rule prompt generated from the database
  guard.py     sqlglot-based SQL validation and row limits
  tools.py     run_sql tool definition and executor (JSON-safe results)
  agent.py     Claude tool-use loop, prompt caching, token accounting
  cli.py       terminal chat
app.py         Streamlit chat with SQL and result tables under each answer
eval/          gold questions, execution-accuracy scorer, results
tests/         pytest suite with a fake Anthropic client
```

## Limitations

- Answers are only as good as the data. About half of orders have no priority, and 35% are "completed" without ever being closed. The bot is told to raise these caveats, but it can't fix the source data.
- Text-to-SQL can return a query that runs but answers a slightly different question. That's why every answer shows its SQL and why the project has an evaluation set.
- The evaluation covers 20 questions, which is too few to measure small differences between models.

## Data and license

District of Columbia Department of Transportation, [Cityworks Workorders](https://opendata.dc.gov/datasets/DCGIS::cityworks-workorders), via DC Open Data, licensed **CC BY 4.0**, as cleaned in my [analytics project](https://github.com/miraquddus/cityworks-work-order-analytics). Code is MIT licensed. This is an independent project, not affiliated with DDOT, Trimble or Anthropic.
