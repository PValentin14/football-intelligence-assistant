"""Matchs, résolution et routage : uniquement des données fictives, sans réseau."""

import io
import json
import unittest
from contextlib import redirect_stderr
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import requests

from agent import FootballAssistant, TOOLS, execute_tool
from football_api import (FootballAPIError, FootballQuotaError,
                          get_team_matches, resolve_team_id)


def match(date="2026-10-20T18:00:00Z", home=2, away=1):
    return {"utcDate": date, "status": "FINISHED",
            "homeTeam": {"id": 101, "name": "FC Fictif"},
            "awayTeam": {"id": 102, "name": "FC Exemple"},
            "score": {"fullTime": {"home": home, "away": away}, "duration": "REGULAR"},
            "competition": {"name": "Ligue fictive"}}


def match_in(code, name, date):
    row = match(date)
    row["competition"] = {"code": code, "name": name}
    return row


def http_response(payload, status=200):
    response = requests.Response()
    response.status_code = status
    response._content = json.dumps(payload).encode()
    response._content_consumed = True
    return response


def tool_call(name, arguments, call_id="test_call"):
    return NS(type="function_call", name=name, arguments=json.dumps(arguments), call_id=call_id)


def llm_response(*calls, text="Réponse simulée"):
    return NS(output=list(calls), output_text=text, status="completed")


class TeamMatchesTests(unittest.TestCase):
    def setUp(self):
        patches = [
            patch("socket.socket.connect", side_effect=AssertionError("Réseau interdit")),
            patch("football_api.load_dotenv"),
            patch.dict("os.environ", {"FOOTBALL_DATA_API_KEY": "fake-never-log"}),
        ]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)

    def test_endpoint_filters_sort_before_limit(self):
        rows = [match("2026-10-01T18:00:00Z"), match("2026-10-25T18:00:00Z", 0, 0),
                match("2026-10-10T18:00:00Z")]
        scheduled = {"status": "SCHEDULED"}
        with patch("football_api.requests.get", return_value=http_response({"matches": rows + [scheduled]})) as get:
            result = get_team_matches(101, 2)
        self.assertEqual([row["date"] for row in result["matches"]], [rows[1]["utcDate"], rows[2]["utcDate"]])
        self.assertEqual(result["matches"][0]["goals"], {"home": 0, "away": 0})
        self.assertEqual(get.call_args.args[0], "https://api.football-data.org/v4/teams/101/matches")
        self.assertEqual(get.call_args.kwargs["params"], {"status": "FINISHED"})
        self.assertEqual(get.call_args.kwargs["timeout"], (5, 20))
        self.assertNotIn("limit", get.call_args.kwargs["params"])

    def test_competition_filter_sent_and_other_competitions_rejected(self):
        rows = [match_in("CL", "Champions League", "2026-10-25T18:00:00Z"),
                match_in("FL1", "Ligue 1", "2026-10-20T18:00:00Z"),
                match_in("FL1", "Ligue 1", "2026-10-10T18:00:00Z")]
        with patch("football_api.requests.get", return_value=http_response({"matches": rows})) as get:
            result = get_team_matches(101, 1, "L1")  # Alias normalisé vers FL1.
        self.assertEqual(get.call_args.kwargs["params"], {"status": "FINISHED", "competitions": "FL1"})
        # Le match CL, plus récent, ne prend pas l'unique place de limit=1.
        self.assertEqual([(row["date"], row["competition"]) for row in result["matches"]],
                         [("2026-10-20T18:00:00Z", "Ligue 1")])

    def test_competition_filter_rejects_match_without_code(self):
        rows = [match(), match_in("CL", "Champions League", "2026-10-25T18:00:00Z")]
        with patch("football_api.requests.get", return_value=http_response({"matches": rows})), \
             self.assertRaises(FootballAPIError):
            get_team_matches(101, 5, "FL1")

    def test_null_competition_keeps_all_competitions(self):
        rows = [match_in("CL", "Champions League", "2026-10-25T18:00:00Z"),
                match_in("FL1", "Ligue 1", "2026-10-20T18:00:00Z")]
        with patch("football_api.requests.get", return_value=http_response({"matches": rows})) as get:
            result = get_team_matches(101, 5, None)
        self.assertEqual(get.call_args.kwargs["params"], {"status": "FINISHED"})
        self.assertEqual([row["competition"] for row in result["matches"]], ["Champions League", "Ligue 1"])

    def test_invalid_competition_does_not_call_api(self):
        with patch("football_api.requests.get") as get:
            for code in ("../FL1", "XX", "", 3, True, ["FL1"]):
                with self.subTest(code=code), self.assertRaises(ValueError):
                    get_team_matches(101, 5, code)
            get.assert_not_called()

    def test_matches_schema_strict_with_nullable_competition(self):
        schema = next(tool for tool in TOOLS if tool["name"] == "get_team_matches")
        self.assertTrue(schema["strict"])
        self.assertEqual(schema["parameters"]["properties"]["competition_code"], {"type": ["string", "null"]})
        self.assertEqual(schema["parameters"]["required"], ["team_id", "limit", "competition_code"])
        self.assertFalse(schema["parameters"]["additionalProperties"])

    def test_execute_tool_competition_normalized_null_or_refused(self):
        assistant, _, _, matches, _ = self.make_assistant()
        self.assertTrue(execute_tool("get_team_matches", json.dumps(
            {"team_id": 101, "limit": 3, "competition_code": "ligue 1"}), assistant.allowed_tools)["ok"])
        matches.assert_called_with(team_id=101, limit=3, competition_code="FL1")
        self.assertTrue(execute_tool("get_team_matches", json.dumps(
            {"team_id": 101, "limit": 3, "competition_code": None}), assistant.allowed_tools)["ok"])
        matches.assert_called_with(team_id=101, limit=3, competition_code=None)
        matches.reset_mock()
        for code in ("XX", "../FL1", 3, "", ["FL1"]):
            with self.subTest(code=code):
                result = execute_tool("get_team_matches", json.dumps(
                    {"team_id": 101, "limit": 3, "competition_code": code}), assistant.allowed_tools)
                self.assertFalse(result["ok"])
                self.assertIn("Compétition", result["error"])
        matches.assert_not_called()

    def test_debug_shows_competition_filter(self):
        assistant, client, _, _, _ = self.make_assistant()
        assistant.debug = True
        client.responses.create.side_effect = [llm_response(tool_call(
            "get_team_matches", {"team_id": 101, "limit": 3, "competition_code": "L1"})), llm_response()]
        trace = io.StringIO()
        with redirect_stderr(trace):
            assistant.ask("Matchs de team_id=101")
        self.assertIn('"competition_code": "FL1"', trace.getvalue())

    def test_invalid_inputs_do_not_call_api(self):
        with patch("football_api.requests.get") as get:
            for team_id in (True, 0, -1, "101", None, 1.5):
                with self.subTest(team_id=team_id), self.assertRaises(ValueError):
                    get_team_matches(team_id)
            for limit in (False, 0, -1, 21, "5", 1.5):
                with self.subTest(limit=limit), self.assertRaises(ValueError):
                    get_team_matches(101, limit)
            get.assert_not_called()

    def test_incomplete_data_never_invents_goals(self):
        missing_score = match()
        missing_score["score"]["fullTime"]["home"] = None
        bad_date = match("not-a-date")
        wrong_team = match()
        wrong_team["homeTeam"]["id"] = 999
        for payload in ({}, {"matches": None}, {"matches": []},
                        {"matches": [missing_score]}, {"matches": [bad_date]},
                        {"matches": [wrong_team]}, {"matches": [None]}):
            with self.subTest(payload=payload), patch("football_api.requests.get", return_value=http_response(payload)):
                with self.assertRaises(FootballAPIError):
                    get_team_matches(101)

    def test_http_errors_quota_network_and_missing_key(self):
        for status in (401, 403, 404, 429, 500, 302):
            with self.subTest(status=status), patch("football_api.requests.get", return_value=http_response({"secret": "hidden"}, status)):
                with self.assertRaises(FootballQuotaError if status == 429 else FootballAPIError) as error:
                    get_team_matches(101)
                self.assertNotIn("hidden", str(error.exception))
        for failure in (requests.Timeout(), requests.ConnectionError()):
            with patch("football_api.requests.get", side_effect=failure), self.assertRaises(FootballAPIError):
                get_team_matches(101)
        with patch.dict("os.environ", {"FOOTBALL_DATA_API_KEY": ""}), patch("football_api.requests.get") as get:
            with self.assertRaises(FootballAPIError):
                get_team_matches(101)
            get.assert_not_called()

    def test_invalid_json(self):
        response = http_response({})
        response._content = b'not-json'
        with patch("football_api.requests.get", return_value=response), self.assertRaises(FootballAPIError):
            get_team_matches(101)

    def test_resolution_exact_alias_accent_ambiguous_not_found(self):
        teams = [{"id": 101, "name": "FC Étoile Nord", "shortName": "Étoile Nord", "tla": "FEN"},
                 {"id": 102, "name": "FC Étoile Sud", "shortName": "Étoile Sud"}]
        for query, expected in (("etoile nord", "resolved"), ("FEN", "resolved"),
                                ("etoile", "ambiguous"), ("club absent", "not_found")):
            with self.subTest(query=query), patch("football_api.requests.get", return_value=http_response({"teams": teams})) as get:
                result = resolve_team_id(query, "pl")
                self.assertEqual(result["status"], expected)
                self.assertEqual(get.call_args.args[0], "https://api.football-data.org/v4/competitions/PL/teams")
                if expected == "resolved":
                    self.assertEqual(result["team_id"], 101)
                else:
                    self.assertNotIn("team_id", result)

    def test_resolution_missing_data_and_quota(self):
        for payload in ({}, {"teams": []}, {"teams": [{"id": True, "name": "Club"}]}):
            with patch("football_api.requests.get", return_value=http_response(payload)), self.assertRaises(FootballAPIError):
                resolve_team_id("Club")
        with patch("football_api.requests.get", return_value=http_response({}, 429)), self.assertRaises(FootballQuotaError):
            resolve_team_id("Club")

    def test_resolution_input_validation_before_network(self):
        with patch("football_api.requests.get") as get:
            for name, code in (("", "PL"), ("!!!", "PL"), (None, "PL"), ("Club", "../PL"), ("Club", None)):
                with self.subTest(name=name, code=code), self.assertRaises(ValueError):
                    resolve_team_id(name, code)
            get.assert_not_called()

    def test_standings_quota_also_stops_resolution(self):
        assistant, client, standings, _, resolver = self.make_assistant()
        standings.side_effect = FootballQuotaError("quota")
        client.responses.create.side_effect = [llm_response(
            tool_call("get_league_standings", {"competition_code": "PL"}),
            tool_call("resolve_team_id", {"team_name": "Club", "competition_code": "PL"}, "resolve")), llm_response()]
        assistant.ask("Classement et matchs du Club")
        resolver.assert_not_called()

    def make_assistant(self):
        client = Mock()
        assistant = FootballAssistant(client)
        standings = Mock(return_value={"standings": [{"teams": [{"name": "FC Fictif", "position": 1, "points": 12}]}]})
        matches = Mock(return_value={"team_id": 101, "matches": [{"date": "fictive", "goals": {"home": 2, "away": 1}}]})
        resolver = Mock(return_value={"status": "resolved", "team_id": 101, "name": "FC Fictif"})
        assistant.allowed_tools = {"get_league_standings": standings,
                                   "get_team_matches": matches, "resolve_team_id": resolver}
        return assistant, client, standings, matches, resolver

    def test_matches_only_explicit_id(self):
        assistant, client, standings, matches, _ = self.make_assistant()
        client.responses.create.side_effect = [llm_response(tool_call("get_team_matches", {"team_id": 101})), llm_response()]
        assistant.ask("Derniers matchs de team_id=101")
        matches.assert_called_once_with(team_id=101, limit=5)
        standings.assert_not_called()

    def test_name_resolution_then_matches(self):
        assistant, client, standings, matches, resolver = self.make_assistant()
        client.responses.create.side_effect = [
            llm_response(tool_call("resolve_team_id", {"team_name": "FC Fictif", "competition_code": "PL"})),
            llm_response(tool_call("get_team_matches", {"team_id": 101, "limit": 3})), llm_response()]
        assistant.ask("Trois derniers matchs du FC Fictif")
        resolver.assert_called_once()
        matches.assert_called_once_with(team_id=101, limit=3)
        standings.assert_not_called()

    def test_composed_question_standings_resolution_matches(self):
        assistant, client, standings, matches, resolver = self.make_assistant()
        client.responses.create.side_effect = [llm_response(
            tool_call("get_league_standings", {"competition_code": "PL"}, "standings"),
            tool_call("resolve_team_id", {"team_name": "FC Fictif", "competition_code": "PL"}, "resolve")),
            llm_response(tool_call("get_team_matches", {"team_id": 101, "limit": 5}, "matches")), llm_response()]
        assistant.ask("Classement PL et derniers matchs du FC Fictif")
        for tool in (standings, matches, resolver):
            tool.assert_called_once()
        self.assertEqual(client.responses.create.call_count, 3)

    def test_guessed_id_blocked_and_ambiguity_not_authorized(self):
        for resolution in (None, {"status": "ambiguous", "candidates": [{"team_id": 101}]},
                           {"status": "not_found", "candidates": []}):
            assistant, client, _, matches, resolver = self.make_assistant()
            responses = []
            if resolution:
                resolver.return_value = resolution
                responses.append(llm_response(tool_call("resolve_team_id", {"team_name": "FC", "competition_code": "PL"})))
            responses += [llm_response(tool_call("get_team_matches", {"team_id": 101, "limit": 5})), llm_response()]
            client.responses.create.side_effect = responses
            assistant.ask("Matchs du FC ?")
            matches.assert_not_called()

    def test_local_validation_specific_to_matches(self):
        assistant, _, _, matches, _ = self.make_assistant()
        for args in ({"team_id": True}, {"team_id": 0}, {"team_id": "101"},
                     {"team_id": 101, "limit": 21}, {"team_id": 101, "token": "secret"}):
            self.assertFalse(execute_tool("get_team_matches", json.dumps(args), assistant.allowed_tools)["ok"])
        matches.assert_not_called()

    def test_quota_stops_remaining_calls_and_debug_no_raw_data(self):
        assistant, client, standings, matches, resolver = self.make_assistant()
        assistant.debug = True
        resolver.side_effect = FootballQuotaError("fake-never-log")
        client.responses.create.side_effect = [llm_response(
            tool_call("resolve_team_id", {"team_name": "fake-never-log", "competition_code": "PL"}),
            tool_call("get_league_standings", {"competition_code": "PL"}, "second")), llm_response()]
        trace = io.StringIO()
        with redirect_stderr(trace):
            assistant.ask("Matchs et classement")
        standings.assert_not_called()
        self.assertIn("resolve_team_id", trace.getvalue())
        self.assertNotIn("fake-never-log", trace.getvalue())
        self.assertNotIn("fullTime", trace.getvalue())


if __name__ == "__main__":
    unittest.main()
