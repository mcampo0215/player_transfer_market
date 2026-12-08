<div align="center">

![Player Transfer Market Agent — ask a question, query MySQL, explore recorded transfers](docs/readme/hero.gif)

# Player Transfer Market Agent

**Ask about the transfer market. Get answers grounded in your database.**

A terminal chat assistant that connects everyday soccer questions to structured MySQL data through Gemini function calling.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-Function_Calling-8E75B2?style=flat-square&logo=googlegemini&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-Relational_Data-4479A1?style=flat-square&logo=mysql&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-unittest-34D399?style=flat-square)

[Try it locally](#quick-start) · [How it works](#how-it-works) · [Technical details](#technical-details) · [Testing](#testing)

</div>

## The idea

Transfer questions often involve more than one table: a player, an origin club, a destination club, a fee, and a date. This project makes that information accessible through a conversation, without requiring the person asking to write SQL.

Ask where a player moved, compare a club's recorded spending and sales, or rank the biggest fees in a league. Gemini selects a Python lookup tool, MySQL supplies the records, and the assistant is instructed to explain those results in plain English. Follow-up questions stay in the same in-memory chat session.

Built as a hands-on exploration of **SQL joins, Python, LLM tool calling, debugging, and automated testing**.

> **Dataset scope:** The included seed contains **20 clubs, 12 players, and 12 transfers from 2023**. Answers reflect those records, rather than a complete career history or a live transfer feed. Fees and market values have no currency field, so the assistant is instructed not to add a currency.

## What you can ask

| Explore | Example question | What the tool returns |
| --- | --- | --- |
| Player history | “Where has Jude Bellingham played, and how much did his move cost?” | Recorded moves, clubs, dates, fees, and market value at transfer |
| Club activity | “How much did Chelsea spend and receive in transfers?” | Incoming/outgoing moves, spending, receipts, and net balance |
| Biggest deals | “What are the 3 most expensive signings in the Premier League?” | Highest recorded fees, filtered by the buying club's league |

Partial names are supported. Exact matches take priority; multiple matches produce candidate lists for clarification. Missing records and database failures have explicit tool statuses instead of fabricated results.

<details>
<summary><strong>A concrete example from the seed data</strong></summary>

For Chelsea, the database records incoming fees of `116000000` and `47000000`, and outgoing fees of `75000000` and `64000000`:

| Measure | Recorded value |
| --- | ---: |
| Total spent | 163000000 |
| Total received | 139000000 |
| Net balance (`received - spent`) | -24000000 |

These are totals for the included sample, with no implied currency. Missing fees are excluded from totals and counted separately.

</details>

## How it works

```mermaid
flowchart LR
    U[Terminal question] --> G[Gemini chat]
    G -->|Function call| T[Python lookup tool]
    T -->|Parameterized SQL| D[(MySQL)]
    D -->|Rows| T
    T -->|Structured result| G
    G --> A[Plain-language answer]
```

The model chooses among three predefined tools. SQL is written in Python functions; the model does not generate arbitrary SQL. Each tool opens its own database connection, returns a dictionary with a `status`, and converts dates to ISO strings before returning data to Gemini.

## Quick start

### 1. Install dependencies

You need **Python 3.10+**, a running **MySQL server** with the `mysql` client, and a **Gemini API key** with access to the model you configure.

```bash
git clone https://github.com/mcampo0215/player_transfer_market.git
cd player_transfer_market
python -m venv .venv
```

Activate the virtual environment:

| Shell | Command |
| --- | --- |
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| macOS / Linux | `source .venv/bin/activate` |

```bash
python -m pip install -r requirements.txt
```

### 2. Load the sample database

The setup script creates `player_transfer_market` and recreates its `clubs`, `players`, and `transfers` tables. **Use a development database: rerunning it replaces the contents of those tables.** Your import account needs permission to create the database and tables.

Open the MySQL client:

```bash
mysql -u YOUR_MYSQL_USER -p
```

From the MySQL prompt, with your shell started in the repository root:

```sql
SOURCE database/setup.sql;
```

Alternatively, in Bash or Command Prompt:

```bash
mysql -u YOUR_MYSQL_USER -p < database/setup.sql
```

### 3. Configure the app

Copy `.env.example` to `.env`:

```powershell
# Windows PowerShell
Copy-Item .env.example .env
```

```bash
# macOS / Linux
cp .env.example .env
```

Fill in the values in `.env`:

```dotenv
db_host=localhost
db_port=3306
db_user=YOUR_MYSQL_USER
db_password=YOUR_MYSQL_PASSWORD
db_name=player_transfer_market
gemini_api_key=YOUR_GEMINI_API_KEY
gemini_model=YOUR_SUPPORTED_GEMINI_MODEL
```

| Setting | Required | Purpose |
| --- | --- | --- |
| `db_host` | Yes | MySQL host |
| `db_user` | Yes | MySQL username |
| `db_password` | Yes | MySQL password |
| `db_name` | Yes | Database name; use `player_transfer_market` for the seed |
| `gemini_api_key` | Yes | Gemini API credential |
| `db_port` | No | Defaults to `3306`; must contain only digits |
| `gemini_model` | No | Model available to your API key |

**Model configuration:** The current code falls back to `gemini-3.5-flash` when `gemini_model` is absent, while `.env.example` sets `gemini-3.5-flash-lite`. Set this value explicitly to a model your API key supports. An unavailable model produces a configuration message and ends the session.

The app loads `.env` next to the script. Its startup check reports missing variable names and invalid port syntax without printing their values. Fill all placeholders; the presence check does not reject empty credential strings. `.env` is excluded by `.gitignore`.

### 4. Start asking questions

```bash
python transfer_agent.py
```

```text
Ask about a player's or club's transfers. Type 'quit' to exit.

You: Where did Jude Bellingham move in 2023?
You: How much did Chelsea spend and receive?
You: What are the top 3 Premier League transfers?
```

The questions above are example inputs; answer wording depends on the model. Type `quit` or `exit`, send EOF, or press **Ctrl+C** to finish. Empty input shows a hint.

For a direct player lookup **without calling Gemini**:

```bash
python transfer_history.py
```

This command still needs MySQL settings and prints matching records directly.

## Technical details

### Tool interface

Gemini receives the functions' type hints and docstrings through the `google-genai` SDK and uses automatic function calling to invoke them.

| Tool | Behavior |
| --- | --- |
| `lookup_transfer_history(player_name, player_id=None)` | Resolves a name and returns recorded moves. An optional ID selects a candidate after clarification. |
| `lookup_club_transfers(club_name)` | Returns incoming/outgoing moves, `total_spent`, `total_received`, `net`, and `transfers_missing_fee`. |
| `lookup_top_transfers(limit=5, league=None)` | Clamps the limit to 1–10, excludes unknown fees, and optionally filters by the destination club's league. |

Player/club queries require at least three characters after trimming. League matching is case-insensitive; an unknown league returns the available names. Results distinguish `found`, `no_transfers`, missing entities, ambiguous matches, and `database_unavailable`.

### Database design

| Table | Key fields and relationships |
| --- | --- |
| `clubs` | `club_id` primary key; club name, league, country |
| `players` | `player_id` primary key; `club_id` foreign key; name, age, nationality, market value |
| `transfers` | `transfer_id` primary key; player and origin/destination club foreign keys; fee, market value at transfer, date |

Queries use parameter binding and explicit joins, including separate aliases for origin and destination clubs. Search input escapes `%`, `_`, and `\` so those characters are treated literally in `LIKE` patterns. Transfer history is ordered newest first; fee rankings use date and transfer ID to break ties.

The transfer fee and the market value at transfer are separate fields. Club `net` means **receipts minus spending**, so a negative number represents net spending.

### Reliability and boundaries

- A shared `@handle_database_errors` decorator converts MySQL exceptions into `database_unavailable`; programming errors are not masked as database failures.
- Gemini instructions require database lookups, clarification of ambiguous names, explicit missing-data responses, and separation of fees from market values. These are model instructions, not a guarantee that generated text is always correct.
- Rate limits (`429`) and selected server errors (`500`, `502`, `503`, `504`) display a temporary-unavailability message and keep the chat open. Authentication errors and unavailable models end the session with setting-specific guidance.
- This is a terminal learning project with session-local conversation history. It does not scrape transfer news, refresh the seed automatically, or persist chat history. Questions and tool results are sent to the configured Gemini service.

## Testing

Run the mocked unit suite without a live database or Gemini API calls:

```bash
python -m unittest test_transfer_agent
```

The suite covers ambiguity, candidate selection, date conversion, literal wildcard handling, missing fees, club totals, ranking bounds, league matching, database errors, preserved tool signatures, API error messages, and configuration checks. Dependencies must still be installed.

The separate live smoke suite queries MySQL directly using the supplied seed; it does **not** call Gemini:

```powershell
# Windows PowerShell
$env:RUN_LIVE_TESTS="1"
python -m unittest test_live_smoke
Remove-Item Env:RUN_LIVE_TESTS
```

```bash
# macOS / Linux
RUN_LIVE_TESTS=1 python -m unittest test_live_smoke
```

It checks Bellingham's recorded move, an absent player, Chelsea's totals, the top three Premier League fees, and an unknown league. Load the unmodified seed first; these assertions expect its exact records. Live tests are skipped unless `RUN_LIVE_TESTS=1`.

## Project map

```text
player_transfer_market/
├── transfer_agent.py       # Chat loop, Gemini tools, configuration/error handling
├── transfer_history.py     # Parameterized SQL helpers and direct lookup CLI
├── database/setup.sql      # Schema and 2023 sample records
├── test_transfer_agent.py  # Mocked unittest suite
├── test_live_smoke.py      # Opt-in MySQL smoke tests
├── requirements.txt        # Pinned Python dependencies
├── .env.example            # Configuration template
└── docs/readme/hero.gif    # Animated project banner
```

Built by [Matthew Campoverde](https://github.com/mcampo0215).
