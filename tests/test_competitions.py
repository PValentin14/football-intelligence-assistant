"""Normalisation et frontières d'exécution, sans connexion réseau."""

import json
import unittest
from unittest.mock import Mock, patch

import requests

from agent import execute_tool
from competitions import COMPETITIONS, normalize_competition_code
from football_api import FootballAPIError, get_league_standings, resolve_team_id


def response(payload):
    result = requests.Response()
    result.status_code = 200
    result._content = json.dumps(payload).encode()
    result._content_consumed = True
    return result


class CompetitionTests(unittest.TestCase):
    def setUp(self):
        block = patch("socket.socket.connect", side_effect=AssertionError("Réseau interdit"))
        block.start()
        self.addCleanup(block.stop)

    def test_ten_official_codes(self):
        codes = ("PL", "FL1", "PD", "BL1", "SA", "DED", "PPL", "BSA", "ELC", "CL")
        self.assertEqual(set(COMPETITIONS), set(codes))
        for code in codes:
            with self.subTest(code=code):
                self.assertEqual(normalize_competition_code(code), code)
                self.assertEqual(normalize_competition_code(f"  {code.lower()}  "), code)

    def test_all_declared_names_and_aliases(self):
        for code, aliases in COMPETITIONS.items():
            for alias in aliases:
                with self.subTest(alias=alias):
                    self.assertEqual(normalize_competition_code(alias), code)
                    self.assertEqual(normalize_competition_code(alias.upper()), code)

    def test_accents_case_spaces_and_french_english_names(self):
        cases = {"  LIGUE   1 ": "FL1", "BRASILEIRAO SERIE A": "BSA",
                 "championnat NEERLANDAIS": "DED", "Primera División": "PD",
                 "Ligue des champions de l’UEFA": "CL", "english premier league": "PL",
                 "SÉRIE A ITALIENNE": "SA", "French Ligue 1": "FL1"}
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(normalize_competition_code(value), expected)

    def test_l1_explicit_correction(self):
        self.assertEqual(normalize_competition_code("L1"), "FL1")
        self.assertEqual(normalize_competition_code("l1"), "FL1")

    def test_unknown_or_ambiguous_values_rejected(self):
        for value in ("", " ", "L2", "XYZ", "Premier", "Liga", "Serie B", "../PL", "PL?", None, 1, True, []):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_competition_code(value)

    def test_agent_normalizes_both_competition_tools(self):
        for value in ("L1", "Ligue 1", "fl1"):
            for name in ("get_league_standings", "resolve_team_id"):
                with self.subTest(value=value, tool=name):
                    data = ({"standings": [{"teams": [{"name": "FC Fictif"}]}]}
                            if name == "get_league_standings" else
                            {"status": "resolved", "team_id": 101})
                    tool = Mock(return_value=data)
                    args = {"competition_code": value}
                    if name == "resolve_team_id":
                        args["team_name"] = "FC Fictif"
                    result = execute_tool(name, json.dumps(args), {name: tool})
                    self.assertTrue(result["ok"])
                    self.assertEqual(tool.call_args.kwargs["competition_code"], "FL1")

    def test_agent_rejects_unknown_before_execution(self):
        for name in ("get_league_standings", "resolve_team_id"):
            tool = Mock()
            args = {"competition_code": "unknown-secret"}
            if name == "resolve_team_id":
                args["team_name"] = "Club"
            result = execute_tool(name, json.dumps(args), {name: tool})
            self.assertFalse(result["ok"])
            self.assertNotIn("unknown-secret", result["error"])
            tool.assert_not_called()

    @patch("football_api.load_dotenv")
    @patch.dict("os.environ", {"FOOTBALL_DATA_API_KEY": "fake-test-key"})
    def test_direct_api_calls_use_official_code(self, _load):
        standings = {"standings": [{"type": "TOTAL", "table": [
            {"team": {"name": "FC Fictif"}, "position": 1, "points": 12}]}]}
        with patch("football_api.requests.get", return_value=response(standings)) as get:
            self.assertEqual(get_league_standings("Ligue 1")["competition"], "FL1")
            self.assertTrue(get.call_args.args[0].endswith("/FL1/standings"))
        with patch("football_api.requests.get", return_value=response({"teams": [{"id": 101, "name": "FC Fictif"}]})) as get:
            self.assertEqual(resolve_team_id("FC Fictif", "L1")["competition"], "FL1")
            self.assertTrue(get.call_args.args[0].endswith("/FL1/teams"))

    def test_direct_unknown_competition_does_not_call_network(self):
        with patch("football_api.requests.get") as get:
            with self.assertRaises(ValueError):
                get_league_standings("unknown")
            with self.assertRaises(ValueError):
                resolve_team_id("Club", "unknown")
            get.assert_not_called()

    @patch("football_api.load_dotenv")
    @patch.dict("os.environ", {"FOOTBALL_DATA_API_KEY": "fake-test-key"})
    def test_cl_unavailable_is_not_invented(self, _load):
        for payload in ({"standings": []}, {"standings": [{"type": "TOTAL", "table": []}]},
                        {"standings": [{"type": "HOME", "table": []}]}):
            with self.subTest(payload=payload), patch("football_api.requests.get", return_value=response(payload)):
                with self.assertRaises(FootballAPIError):
                    get_league_standings("Champions League")

    @patch("football_api.load_dotenv")
    @patch.dict("os.environ", {"FOOTBALL_DATA_API_KEY": "fake-test-key"})
    def test_cl_preserves_returned_group_and_stage(self, _load):
        payload = {"standings": [{"type": "TOTAL", "group": "GROUP_A", "stage": "GROUP_STAGE",
            "table": [{"team": {"name": "FC Fictif"}, "position": 1, "points": 12}]}]}
        with patch("football_api.requests.get", return_value=response(payload)):
            result = get_league_standings("CL")
        self.assertEqual(result["standings"][0]["group"], "GROUP_A")
        self.assertEqual(result["standings"][0]["stage"], "GROUP_STAGE")


if __name__ == "__main__":
    unittest.main()
