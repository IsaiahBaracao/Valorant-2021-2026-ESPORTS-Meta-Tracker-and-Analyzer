
import vlrdevapi


def test_historical_players():

    match_id = 51296

    print("HISTORICAL PLAYER DATA VALIDATION")
    print("=" * 75)

    try:
        series = vlrdevapi.series.info(series_id=match_id)

        print(f"Event: {series.event_name}")
        print(f"Match: {series.team1.name} vs {series.team2.name}")

        total_maps = 0
        successful_maps = 0
        total_players = 0

        for game in series.games:

            total_maps += 1

            print("\n" + "-" * 75)
            print(f"MAP {total_maps}: {game.map_name}")
            print(f"Game ID: {game.game_id}")

            try:
                players = vlrdevapi.series.players(
                    series_id=match_id,
                    game_id=game.game_id
                )

                for team in [players.team1, players.team2]:

                    print(f"\nTeam: {team.team_name}")

                    for player in team.players:

                        stats = player.stats.overall

                        print(
                            f"{player.name:12} | "
                            f"{str(player.agents):20} | "
                            f"ACS: {stats.acs} | "
                            f"K/D: {stats.kills}/{stats.deaths} | "
                            f"ADR: {stats.adr} | "
                            f"KAST: {stats.kast}"
                        )

                        total_players += 1

                successful_maps += 1

            except Exception as error:
                print(f"Map retrieval failed: {error}")

        print("\n" + "=" * 75)
        print("VALIDATION SUMMARY")
        print("=" * 75)

        print(f"Total maps: {total_maps}")
        print(f"Successfully retrieved maps: {successful_maps}")
        print(f"Total player records: {total_players}")

    except Exception as error:
        print(f"Test failed: {error}")


if __name__ == "__main__":
    test_historical_players()
