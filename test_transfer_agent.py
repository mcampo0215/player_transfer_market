import unittest
from unittest.mock import ANY, MagicMock, patch
from datetime import date

import mysql.connector
from google.genai import errors, types

import transfer_agent
from transfer_history import find_clubs_by_name, find_players_by_name

FAKE_ENV = {"db_host": "test", "db_user": "test", "db_password": "test", "db_name": "test"}


class AgentToolTestCase(unittest.TestCase):
    """Base class: fake settings and a fake connection so tests never touch MySQL or .env."""

    def setUp(self):
        for patcher in (
            patch.dict("os.environ", FAKE_ENV),
            patch.object(transfer_agent.mysql.connector, "connect", return_value=MagicMock()),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)


class LookupTransferHistoryTests(AgentToolTestCase):
    def test_player_without_transfers(self):
        player = {"player_id": 99, "name": "Test Player", "nationality": "England", "current_club": None}
        with patch.object(transfer_agent, "find_players_by_name", return_value=[player]), \
             patch.object(transfer_agent, "get_transfer_history", return_value=[]):
            result = transfer_agent.lookup_transfer_history("Test Player")
        
        self.assertEqual(result, {"status": "no_transfers", "player": "Test Player", "transfers": []})
    
    def test_duplicate_names_ask_for_clarification(self):
        candidates = [
            {"player_id": 98, "name": "Test Player", "nationality": "England", "current_club": "Real Madrid"},
            {"player_id": 99, "name": "Test Player", "nationality": "Brazil", "current_club": None},
        ]
        with patch.object(transfer_agent, "find_players_by_name", return_value=candidates), \
            patch.object(transfer_agent, "get_transfer_history") as get_history:
            result = transfer_agent.lookup_transfer_history("Test Player")

        self.assertEqual(result, {"status": "ambiguous_name", "candidates": candidates})
        get_history.assert_not_called()

    def test_dates_become_strings_and_missing_values_stay_none(self):
        player = {"player_id": 99, "name": "Test Player", "nationality": "England", "current_club": None}
        transfers = [
            {"from_club": "Club A", "to_club": "Club B", "transfer_date": date(2023, 6, 14),
            "transfer_fee": 1000, "market_value_at_transfer": 2000},
            {"from_club": None, "to_club": "Club A", "transfer_date": None,
            "transfer_fee": None, "market_value_at_transfer": None},
        ]
        with patch.object(transfer_agent, "find_players_by_name", return_value=[player]), \
            patch.object(transfer_agent, "get_transfer_history", return_value=transfers):
            result = transfer_agent.lookup_transfer_history("Test Player")

        self.assertEqual(result["status"], "found")
        self.assertEqual(result["transfers"][0]["transfer_date"], "2023-06-14")
        self.assertIsNone(result["transfers"][1]["transfer_date"])
        self.assertIsNone(result["transfers"][1]["from_club"])

    def test_player_id_selects_one_candidate(self):
        candidates = [
            {"player_id": 98, "name": "Test Player", "nationality": "England", "current_club": "Real Madrid"},
            {"player_id": 99, "name": "Test Player", "nationality": "Brazil", "current_club": None},
        ]
        with patch.object(transfer_agent, "find_players_by_name", return_value=candidates), \
             patch.object(transfer_agent, "get_transfer_history", return_value=[]) as get_history:
            chosen = transfer_agent.lookup_transfer_history("Test Player", player_id=99)
            wrong_id = transfer_agent.lookup_transfer_history("Test Player", player_id=1)

        self.assertEqual(chosen["status"], "no_transfers")
        get_history.assert_called_once_with(ANY, 99)
        self.assertEqual(wrong_id, {"status": "player_not_found"})

    def test_short_name_skips_database(self):
        with patch.object(transfer_agent, "find_players_by_name") as find_players:
            result = transfer_agent.lookup_transfer_history(" Ma ")

        self.assertEqual(result, {"status": "name_too_short"})
        find_players.assert_not_called()
        transfer_agent.mysql.connector.connect.assert_not_called()


def fake_connection(rows):
    """Return a mock connection whose cursor returns the given rows."""
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = rows
    return connection, cursor


class FindPlayersByNameTests(unittest.TestCase):
    def test_wildcards_in_input_are_escaped(self):
        connection, cursor = fake_connection([])
        find_players_by_name(connection, " 50%_off ")

        # The input is trimmed, its % and _ are escaped, and it is wrapped for a contains match.
        self.assertEqual(cursor.execute.call_args.args[1], ("%50\\%\\_off%",))

    def test_exact_name_wins_over_partial_matches(self):
        rows = [{"player_id": 4, "name": "Harry Kane"}, {"player_id": 13, "name": "Harry Kaneson"}]
        connection, _ = fake_connection(rows)

        self.assertEqual(find_players_by_name(connection, "harry kane"), [rows[0]])

    def test_partial_name_returns_every_match(self):
        rows = [{"player_id": 8, "name": "Mason Mount"}, {"player_id": 12, "name": "Alexis Mac Allister"}]
        connection, _ = fake_connection(rows)

        self.assertEqual(find_players_by_name(connection, "Ma"), rows)


class FindClubsByNameTests(unittest.TestCase):
    def test_exact_club_wins_and_partial_returns_all(self):
        rows = [{"club_id": 12, "club_name": "Manchester United"}, {"club_id": 15, "club_name": "Manchester City"}]
        connection, _ = fake_connection(rows)
        self.assertEqual(find_clubs_by_name(connection, "manchester city"), [rows[1]])

        connection, _ = fake_connection(rows)
        self.assertEqual(find_clubs_by_name(connection, "Manchester"), rows)

class LookupClubTransfersTests(AgentToolTestCase):
    def test_totals_skip_missing_fees_and_count_them(self):
        club = {"club_id": 5, "club_name": "Test FC", "league": "Test League", "country": "England"}
        transfers = [
            {"player_name": "A", "direction": "incoming", "from_club": "X", "to_club": "Test FC",
             "transfer_date": date(2023, 7, 1), "transfer_fee": 100},
            {"player_name": "B", "direction": "incoming", "from_club": "Y", "to_club": "Test FC",
             "transfer_date": None, "transfer_fee": None},
            {"player_name": "C", "direction": "outgoing", "from_club": "Test FC", "to_club": "Z",
             "transfer_date": date(2023, 8, 1), "transfer_fee": 30},
        ]
        with patch.object(transfer_agent, "find_clubs_by_name", return_value=[club]), \
             patch.object(transfer_agent, "get_club_transfers", return_value=transfers):
            result = transfer_agent.lookup_club_transfers("Test FC")

        self.assertEqual(result["status"], "found")
        self.assertEqual(result["club"], "Test FC")
        # The missing fee is counted, not added as 0 to the spending total.
        self.assertEqual(
            (result["total_spent"], result["total_received"], result["net"], result["transfers_missing_fee"]),
            (100, 30, -70, 1),
        )
        self.assertEqual(result["transfers"][0]["transfer_date"], "2023-07-01")

    def test_ambiguous_club_returns_candidates_without_transfers(self):
        clubs = [{"club_id": 12, "club_name": "Manchester United"}, {"club_id": 15, "club_name": "Manchester City"}]
        with patch.object(transfer_agent, "find_clubs_by_name", return_value=clubs), \
             patch.object(transfer_agent, "get_club_transfers") as get_transfers:
            result = transfer_agent.lookup_club_transfers("Manchester")

        self.assertEqual(result, {"status": "ambiguous_club", "candidates": clubs})
        get_transfers.assert_not_called()


class LookupTopTransfersTests(AgentToolTestCase):
    def test_limit_is_kept_between_1_and_max(self):
        with patch.object(transfer_agent, "get_top_transfers", return_value=[]) as get_top:
            transfer_agent.lookup_top_transfers(limit=50)
            transfer_agent.lookup_top_transfers(limit=0)

        self.assertEqual(
            [c.args[1] for c in get_top.call_args_list],
            [transfer_agent.MAX_TOP_TRANSFERS, 1],
        )

    def test_unknown_league_lists_available_leagues(self):
        leagues = ["La Liga", "Premier League"]
        with patch.object(transfer_agent, "get_leagues", return_value=leagues), \
             patch.object(transfer_agent, "get_top_transfers") as get_top:
            result = transfer_agent.lookup_top_transfers(league="MLS")

        self.assertEqual(result, {"status": "league_not_found", "available_leagues": leagues})
        get_top.assert_not_called()

    def test_league_uses_database_spelling_and_converts_dates(self):
        row = {"player_name": "A", "from_club": "X", "to_club": "Y", "to_league": "Premier League",
               "transfer_date": date(2023, 7, 15), "transfer_fee": 100}
        with patch.object(transfer_agent, "get_leagues", return_value=["Premier League"]), \
             patch.object(transfer_agent, "get_top_transfers", return_value=[row]) as get_top:
            result = transfer_agent.lookup_top_transfers(limit=3, league=" premier league ")

        get_top.assert_called_once_with(ANY, 3, "Premier League")
        self.assertEqual(result["league"], "Premier League")
        self.assertEqual(result["transfers"][0]["transfer_date"], "2023-07-15")


TOOLS = (
    (transfer_agent.lookup_transfer_history, {"player_name": "Test Player"}),
    (transfer_agent.lookup_club_transfers, {"club_name": "Test FC"}),
    (transfer_agent.lookup_top_transfers, {"league": "Premier League"}),
)


class DatabaseErrorTests(AgentToolTestCase):
    def test_every_tool_reports_database_unavailable(self):
        transfer_agent.mysql.connector.connect.side_effect = mysql.connector.Error(errno=2003)
        for tool, kwargs in TOOLS:
            with self.subTest(tool=tool.__name__):
                self.assertEqual(tool(**kwargs), {"status": "database_unavailable"})

    def test_code_errors_are_not_reported_as_database_errors(self):
        with patch.object(transfer_agent, "find_players_by_name", side_effect=NameError("typo")):
            with self.assertRaises(NameError):
                transfer_agent.lookup_transfer_history("Test Player")

    def test_gemini_still_sees_each_tool_name_and_parameters(self):
        for tool, kwargs in TOOLS:
            with self.subTest(tool=tool.__name__), self.assertNoLogs("google_genai.types", level="ERROR"):
                declaration = types.FunctionDeclaration.from_callable_with_api_option(callable=tool)
                self.assertTrue(declaration.name.startswith("lookup_"))
                self.assertTrue(declaration.description)
                self.assertLessEqual(set(kwargs), set(declaration.parameters.properties))


def api_error(error_class, code, status, message="error"):
    return error_class(code, {"error": {"code": code, "status": status, "message": message}})


class DescribeApiErrorTests(unittest.TestCase):
    def test_temporary_errors_keep_the_session(self):
        for error in (api_error(errors.ServerError, 503, "UNAVAILABLE"),
                      api_error(errors.ClientError, 429, "RESOURCE_EXHAUSTED")):
            with self.subTest(code=error.code):
                message, should_exit = transfer_agent.describe_api_error(error, "test-model")
                self.assertIn("temporarily unavailable", message)
                self.assertFalse(should_exit)

    def test_unavailable_model_ends_the_session_and_names_the_setting(self):
        message, should_exit = transfer_agent.describe_api_error(
            api_error(errors.ClientError, 404, "NOT_FOUND"), "old-model")
        self.assertIn("'old-model'", message)
        self.assertIn("gemini_model", message)
        self.assertTrue(should_exit)

    def test_invalid_api_key_ends_the_session(self):
        error = api_error(errors.ClientError, 400, "INVALID_ARGUMENT", "API key not valid. Please pass a valid API key.")
        message, should_exit = transfer_agent.describe_api_error(error, "test-model")
        self.assertIn("gemini_api_key", message)
        self.assertTrue(should_exit)

    def test_other_bad_requests_keep_the_session(self):
        message, should_exit = transfer_agent.describe_api_error(
            api_error(errors.ClientError, 400, "INVALID_ARGUMENT", "Request contains an invalid argument."), "test-model")
        self.assertIn("rephrasing", message)
        self.assertFalse(should_exit)


class FindSettingsProblemsTests(unittest.TestCase):
    def test_all_settings_present(self):
        with patch.dict("os.environ", {**FAKE_ENV, "gemini_api_key": "test"}, clear=True):
            self.assertEqual(transfer_agent.find_settings_problems(), [])

    def test_reports_missing_names_and_bad_port_without_values(self):
        with patch.dict("os.environ", {"db_host": "test", "db_port": "abc"}, clear=True):
            problems = transfer_agent.find_settings_problems()

        self.assertIn("db_password is missing", problems)
        self.assertIn("gemini_api_key is missing", problems)
        self.assertIn("db_port must be a whole number", problems)
        self.assertNotIn("db_host is missing", problems)


if __name__ == "__main__":
    unittest.main()