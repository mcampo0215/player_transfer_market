import os
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv

def contains_pattern(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
def get_transfer_history(connection, player_id: int) -> list[dict]:
    query = """
        SELECT
            p.player_id,
            p.name AS player_name,
            origin.club_name AS from_club,
            destination.club_name AS to_club,
            t.transfer_date,
            t.transfer_fee,
            t.market_value_at_transfer
        FROM transfers AS t
        JOIN players AS p ON p.player_id = t.player_id
        LEFT JOIN clubs AS origin ON origin.club_id = t.from_club_id
        LEFT JOIN clubs AS destination ON destination.club_id = t.to_club_id
        WHERE t.player_id = %s
        ORDER BY t.transfer_date DESC, t.transfer_id DESC
    """

    with connection.cursor(dictionary=True) as cursor:
        cursor.execute(query, (player_id,))
        return cursor.fetchall()

def find_players_by_name(connection, name: str) -> list[dict]:
    """Find players whose name contains the search text, preferring exact matches."""
    name = name.strip()
    query = """
        SELECT
            p.player_id,
            p.name,
            p.nationality,
            c.club_name AS current_club
        FROM players AS p
        LEFT JOIN clubs AS c ON c.club_id = p.club_id
        WHERE p.name LIKE %s
        ORDER BY p.player_id
    """
    with connection.cursor(dictionary=True) as cursor:
        cursor.execute(query, (contains_pattern(name),))
        players = cursor.fetchall()

    exact = [p for p in players if p["name"].lower() == name.lower()]
    return exact or players

def get_club_transfers(connection, club_id: int) -> list[dict]:
    query = """
        SELECT
            p.name AS player_name,
            CASE WHEN t.to_club_id = %s THEN 'incoming' ELSE 'outgoing' END AS direction,
            origin.club_name AS from_club,
            destination.club_name AS to_club,
            t.transfer_date,
            t.transfer_fee
        FROM transfers AS t
        JOIN players AS p ON p.player_id = t.player_id
        LEFT JOIN clubs AS origin ON origin.club_id = t.from_club_id
        LEFT JOIN clubs AS destination ON destination.club_id = t.to_club_id
        WHERE t.to_club_id = %s OR t.from_club_id = %s
        ORDER BY t.transfer_date DESC, t.transfer_id DESC
    """

    with connection.cursor(dictionary=True) as cursor:
        cursor.execute(query, (club_id, club_id, club_id))
        return cursor.fetchall()

def find_clubs_by_name(connection, name: str) -> list[dict]:
    name = name.strip()
    query = """
        SELECT club_id, club_name, league, country
        FROM clubs
        WHERE club_name LIKE %s
        ORDER BY club_id
    """
    with connection.cursor(dictionary = True) as cursor:
        cursor.execute(query, (contains_pattern(name),))
        clubs = cursor.fetchall()
    
    exact = [c for c in clubs if c["club_name"].lower() == name.lower()]
    return exact or clubs

def get_top_transfers(connection, limit: int, league: str | None = None) -> list[dict]:
    query = """
        SELECT
            p.name AS player_name,
            origin.club_name AS from_club,
            destination.club_name AS to_club,
            destination.league AS to_league,
            t.transfer_date,
            t.transfer_fee
        FROM transfers AS t
        JOIN players AS p ON p.player_id = t.player_id
        LEFT JOIN clubs AS origin ON origin.club_id = t.from_club_id
        LEFT JOIN clubs AS destination ON destination.club_id = t.to_club_id
        WHERE t.transfer_fee IS NOT NULL
          AND (%s IS NULL OR destination.league = %s)
        ORDER BY t.transfer_fee DESC, t.transfer_date DESC, t.transfer_id DESC
        LIMIT %s
    """
    with connection.cursor(dictionary=True) as cursor:
        cursor.execute(query, (league, league, limit))
        return cursor.fetchall()

def get_leagues(connection) -> list[str]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT DISTINCT league FROM clubs WHERE league IS NOT NULL ORDER BY league")
        return [row[0] for row in cursor.fetchall()]
        
if __name__ == "__main__":
    load_dotenv(Path(__file__).with_name(".env"))

    with mysql.connector.connect(
        host=os.environ["db_host"],
        user=os.environ["db_user"],
        password=os.environ["db_password"],
        database=os.environ["db_name"],
        port=int(os.getenv("db_port", "3306")),
    ) as connection:
        name = input("Enter a player's full name: ").strip()
        players = find_players_by_name(connection, name)

        if not players:
            print(f"No player found for {name!r}.")
        elif len(players) > 1:
            print("Multiple players match that name.")
            for player in players:
                print(player)
        else:
            player_id = players[0]["player_id"]
            transfers = get_transfer_history(connection, player_id)

            if not transfers:
                print(f"No transfers recorded for {players[0]['name']}.")
            for transfer in transfers:
                print(transfer)