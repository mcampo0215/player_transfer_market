import functools
import os
import sys
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from transfer_history import (
    find_clubs_by_name,
    find_players_by_name,
    get_club_transfers,
    get_leagues,
    get_top_transfers,
    get_transfer_history,
)

MAX_TOP_TRANSFERS = 10
REQUIRED_SETTINGS = ("db_host", "db_user", "db_password", "db_name", "gemini_api_key")
TEMPORARY_API_CODES = {429, 500, 502, 503, 504}


def handle_database_errors(tool):
    """Return database_unavailable instead of raising when MySQL fails."""
    @functools.wraps(tool)
    def wrapper(*args, **kwargs):
        try:
            return tool(*args, **kwargs)
        except mysql.connector.Error as error:
            print(f"[Tool] Database error {error.errno}")
            return {"status": "database_unavailable"}
    return wrapper


def find_settings_problems() -> list[str]:
    """List missing or invalid .env settings by name, without their values."""
    problems = [f"{name} is missing" for name in REQUIRED_SETTINGS if os.getenv(name) is None]
    if not os.getenv("db_port", "3306").isdigit():
        problems.append("db_port must be a whole number")
    return problems


def describe_api_error(error: errors.APIError, model: str) -> tuple[str, bool]:
    """Return a message for a Gemini error and whether the session should end."""
    if error.code in TEMPORARY_API_CODES:
        return f"Gemini is temporarily unavailable ({error.code} {error.status}). Try again in a moment.", False
    if error.code == 404:
        return f"The model {model!r} is not available to this API key. Set gemini_model in .env to a supported model.", True
    if error.code in (401, 403) or "API key" in (error.message or ""):
        return f"Gemini rejected the API key ({error.code} {error.status}). Check gemini_api_key in .env.", True
    return f"Gemini could not process that request ({error.code} {error.status}). Try rephrasing the question.", False


@handle_database_errors
def lookup_transfer_history(player_name: str, player_id: int | None = None) -> dict:
    """Look up a soccer player's recorded transfers by full or partial name.

    Args:
        player_name: The player's full name or part of it, at least 3 characters, such as Jude Bellingham or Bellingham.
        player_id: Optional. The player_id of the candidate the user chose after an ambiguous_name result.
    """
    print(f"[Tool] Looking up {player_name}")

    if len(player_name.strip()) < 3:
        return {"status": "name_too_short"}
        
    with mysql.connector.connect(
        host=os.environ["db_host"],
        user=os.environ["db_user"],
        password=os.environ["db_password"],
        database=os.environ["db_name"],
        port=int(os.getenv("db_port", "3306")),
    ) as connection:
        players = find_players_by_name(connection, player_name)

        if player_id is not None:
            players = [p for p in players if p["player_id"] == player_id]

        if not players:
            return {"status": "player_not_found"}

        if len(players) > 1:
            return {"status": "ambiguous_name", "candidates": players}
        
        player = players[0]
        transfers = get_transfer_history(connection, player["player_id"])
    
    for transfer in transfers:
        transfer_date = transfer["transfer_date"]
        if transfer_date is not None:
            transfer["transfer_date"] = transfer_date.isoformat()

    return {
        "status": "found" if transfers else "no_transfers",
        "player": player["name"],
        "transfers": transfers,
    }

@handle_database_errors
def lookup_club_transfers(club_name: str) -> dict:
    """Look up a club's recorded incoming and outgoing transfers with fee totals.

    Args:
        club_name: The club's full name or part of it, at least 3 characters,
            such as Chelsea or Bayern.
    """

    print(f"[Tool] Looking up club {club_name}")

    if len(club_name.strip()) < 3:
        return {"status": "name_too_short"}
    
    with mysql.connector.connect(
        host=os.environ["db_host"],
        user=os.environ["db_user"],
        password=os.environ["db_password"],
        database=os.environ["db_name"],
        port=int(os.getenv("db_port", "3306")),
    ) as connection:
        clubs = find_clubs_by_name(connection, club_name)

        if not clubs:
            return {"status": "club_not_found"}
    
        if len(clubs) > 1:
            return {"status": "ambiguous_club", "candidates": clubs}
    
        club = clubs[0]
        transfers = get_club_transfers(connection, club["club_id"])

    spent = received = missing_fees = 0
    for transfer in transfers:
        transfer_date = transfer["transfer_date"]
        if transfer_date is not None:
            transfer["transfer_date"] = transfer_date.isoformat()
    
        fee = transfer["transfer_fee"]
        if fee is None:
            missing_fees += 1
        elif transfer["direction"] == "incoming":
            spent += fee
        else:
            received += fee

    return {
        "status": "found" if transfers else "no_transfers",
        "club": club["club_name"],
        "transfers": transfers,
        "total_spent": spent,
        "total_received": received,
        "net": received - spent,
        "transfers_missing_fee": missing_fees,
    }

@handle_database_errors
def lookup_top_transfers(limit: int = 5, league: str | None = None) -> dict:
    """Look up the highest recorded transfer fees, optionally only signings by clubs in one league.

    Args:
        limit: How many transfers to return, from 1 to 10. Defaults to 5.
        league: Optional league name, such as Premier League. Filters by the
            league of the club the player joined.
    """
    print(f"[Tool] Looking up top {limit} transfers (league={league!r})")

    limit = max(1, min(limit, MAX_TOP_TRANSFERS))

    with mysql.connector.connect(
        host=os.environ["db_host"],
        user=os.environ["db_user"],
        password=os.environ["db_password"],
        database=os.environ["db_name"],
        port=int(os.getenv("db_port", "3306")),
    ) as connection:
        if league is not None:
            leagues = get_leagues(connection)
            matches = [name for name in leagues if name.lower() == league.strip().lower()]
            if not matches:
                return {"status": "league_not_found", "available_leagues": leagues}
            league = matches[0]

        transfers = get_top_transfers(connection, limit, league)

    for transfer in transfers:
        transfer_date = transfer["transfer_date"]
        if transfer_date is not None:
            transfer["transfer_date"] = transfer_date.isoformat()

    return {
        "status": "found" if transfers else "no_transfers",
        "league": league,
        "limit": limit,
        "transfers": transfers,
    }

if __name__ == "__main__":
    load_dotenv(Path(__file__).with_name(".env"))
    problems = find_settings_problems()
    if problems:
        print("Check .env: " + "; ".join(problems) + ".")
        sys.exit(1)

    model = os.getenv("gemini_model", "gemini-3.5-flash")
    with genai.Client(api_key=os.environ["gemini_api_key"]) as client:
        chat = client.chats.create(
            model=model,
            config=types.GenerateContentConfig(
                tools=[lookup_transfer_history, lookup_club_transfers, lookup_top_transfers],
                system_instruction=(
                    "Answer questions about recorded soccer transfers. "
                    "Use lookup_transfer_history for questions about a "
                    "player's transfers, lookup_club_transfers for "
                    "questions about a club's signings, sales, or spending, "
                    "and lookup_top_transfers for the highest recorded "
                    "transfer fees. "
                    "If a player or club is ambiguous, show the candidates "
                    "and ask which one they mean. "
                    "If a tool returns database_unavailable, say the transfer "
                    "database is unavailable and do not answer from general knowledge. "
                    "Report missing data plainly. Do not invent transfers, "
                    "fees, or currencies. Distinguish the transfer fee "
                    "from the market value at the time of transfer."
                    ),
                ),
            )
            
        print("Ask about a player's or club's transfers. Type 'quit' to exit.")
        while True:
            try:
                question = input("\nYou: ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break

            if question.lower() in ("quit", "exit"):
                break
            if not question:
                print("No question entered. Ask about a player or club, or type 'quit' to exit.")
                continue
            try:
                response = chat.send_message(question)
            except KeyboardInterrupt:
                print()
                break
            except errors.APIError as error:
                message, should_exit = describe_api_error(error, model)
                print(message)
                if should_exit:
                    sys.exit(1)
                continue
            print(response.text or "Gemini returned no text.")