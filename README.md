![Player Transfer Market Agent](docs/readme/hero.gif)

# Player Transfer Market Agent

A terminal chat app for asking questions about soccer transfers. It uses Gemini to understand your question, looks up records in MySQL, and explains the results in plain English.

**Built with:** Python · Gemini API · MySQL

## What you can ask

- “Where did Jude Bellingham move in 2023?”
- “How much did Chelsea spend and receive?”
- “What are the three most expensive Premier League signings?”

You can ask follow-up questions in the same conversation. If a name matches multiple players or clubs, the assistant is instructed to ask which one you mean.

## How it works

1. You type a question.
2. Gemini chooses a Python function to look up player transfers, club spending, or the biggest deals.
3. The function queries MySQL, and Gemini turns the results into an answer.

The included database is a small sample of **2023 transfers**, not a live transfer feed. The assistant is instructed to use those records and report missing information.

## Main files

- **`transfer_agent.py`** runs the chat, connects to Gemini, and provides the lookup functions the assistant uses to answer questions.
- **`transfer_history.py`** contains the MySQL queries for player histories, club transfers, and top fees. You can also run it directly for a player lookup without Gemini.
- **`database/setup.sql`** creates the database tables and loads the sample transfer records.

## Run locally

You need **Python 3.10+**, a running **MySQL server** with its command-line client, and a **Gemini API key**.

### 1. Download and install

```bash
git clone https://github.com/mcampo0215/player_transfer_market.git
cd player_transfer_market
python -m pip install -r requirements.txt
```

### 2. Load the database

From the project folder, open MySQL:

```bash
mysql -u YOUR_MYSQL_USER -p
```

At the MySQL prompt, run:

```sql
SOURCE database/setup.sql;
exit;
```

The script creates the database and sample records. Rerunning it replaces the app's existing tables.

### 3. Add your settings

Copy `.env.example` to a file named `.env` in the project folder. Fill in your MySQL credentials and Gemini API key:

```dotenv
db_host=localhost
db_port=3306
db_user=YOUR_MYSQL_USER
db_password=YOUR_MYSQL_PASSWORD
db_name=player_transfer_market
gemini_api_key=YOUR_GEMINI_API_KEY
gemini_model=YOUR_SUPPORTED_GEMINI_MODEL
```

Set `gemini_model` to a model available to your API key. Keep your `.env` file private.

### 4. Start the app

```bash
python transfer_agent.py
```

Type a question to begin. Use `quit`, `exit`, or **Ctrl+C** to stop.
