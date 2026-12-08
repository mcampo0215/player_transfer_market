import os
import unittest
from pathlib import Path

from dotenv import load_dotenv

import transfer_agent


@unittest.skipUnless(os.getenv("RUN_LIVE_TESTS") == "1", "set RUN_LIVE_TESTS=1 to query the local MySQL database")
class LiveDatabaseSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        load_dotenv(Path(__file__).with_name(".env"))

    def test_known_player_transfer(self):
        result = transfer_agent.lookup_transfer_history("Jude Bellingham")

        self.assertEqual(result["status"], "found")
        self.assertEqual(result["transfers"], [{
            "player_id": 1,
            "player_name": "Jude Bellingham",
            "from_club": "Borussia Dortmund",
            "to_club": "Real Madrid",
            "transfer_date": "2023-06-14",
            "transfer_fee": 103000000,
            "market_value_at_transfer": 120000000,
        }])

    def test_unknown_player(self):
        self.assertEqual(transfer_agent.lookup_transfer_history("Lionel Messi"), {"status": "player_not_found"})

    def test_known_club_totals(self):
        result = transfer_agent.lookup_club_transfers("Chelsea")

        self.assertEqual(
            (result["total_spent"], result["total_received"], result["net"], result["transfers_missing_fee"]),
            (163000000, 139000000, -24000000, 0),
        )

    def test_known_top_transfers(self):
        result = transfer_agent.lookup_top_transfers(limit=3, league="premier league")

        self.assertEqual(result["league"], "Premier League")
        self.assertEqual(
            [t["player_name"] for t in result["transfers"]],
            ["Declan Rice", "Moises Caicedo", "Josko Gvardiol"],
        )

    def test_unknown_league(self):
        self.assertEqual(transfer_agent.lookup_top_transfers(league="MLS")["status"], "league_not_found")


if __name__ == "__main__":
    unittest.main()
