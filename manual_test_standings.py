"""Test manuel : cinq équipes au maximum, sans afficher la clé."""

import os
from pathlib import Path

from dotenv import load_dotenv

from football_api import FootballAPIError, get_league_standings


def main() -> None:
    load_dotenv(Path(__file__).with_name(".env"), override=False)
    if not os.getenv("FOOTBALL_DATA_API_KEY", "").strip():
        print("Test non exécuté : renseignez FOOTBALL_DATA_API_KEY dans .env, puis relancez ce script.")
        return
    try:
        result = get_league_standings()
    except FootballAPIError as error:
        print(f"Échec du test : {error}")
        raise SystemExit(1) from None
    remaining = 5
    for standing in result["standings"]:
        for team in standing["teams"][:remaining]:
            print(f"{team['position']}. {team['name']} : {team['points']} points")
            remaining -= 1
        if remaining == 0:
            break


if __name__ == "__main__":
    main()
