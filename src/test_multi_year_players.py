
import vlrdevapi


TEST_MATCHES = {
    2022: 130617,
    2023: 247100
}


def test_multi_year_players():

    print("MULTI-YEAR HISTORICAL PLAYER VALIDATION")
    print("=" * 75)

    for year, match_id in TEST_MATCHES.items():

        print(f"\nCHAMPIONS {year}")
        print("-" * 75)

        try:
            series = vlrdevapi.series.info(
                series_id=match_id
            )

            print(f"Event: {series.event_name}")
            print(
                f"Match: {series.team1.name} "
                f"vs {series.team2.name}"
            )

            successful_maps = 0
            skipped_maps = 0
            total_players = 0

            for game in series.games:

                print(f"\nMap: {game.map_name}")
                print(f"Game ID: {game.game_id}")

                # Skip maps that were not actually played.
                if not game.played:
                    print("Status: NOT PLAYED - SKIPPED")
                    skipped_maps += 1
                    continue

                try:
                    players = vlrdevapi.series.players(
                        series_id=match_id,
                        game_id=game.game_id
                    )

                    team1_count = len(players.team1.players)
                    team2_count = len(players.team2.players)

                    # Require actual player records from both teams.
                    if team1_count == 0 or team2_count == 0:
                        print("Status: EMPTY PLAYER DATA")
                        skipped_maps += 1
                        continue

                    for team in [
                        players.team1,
                        players.team2
                    ]:

                        print(
                            f"\n{team.team_name}: "
                            f"{len(team.players)} players"
                        )

                        for player in team.players:

                            stats = player.stats.overall

                            print(
                                f"{player.name} | "
                                f"{player.agents} | "
                                f"ACS: {stats.acs} | "
                                f"K/D: {stats.kills}/{stats.deaths} | "
                                f"ADR: {stats.adr} | "
                                f"KAST: {stats.kast}"
                            )

                            total_players += 1

                    successful_maps += 1

                except Exception as error:
                    print(f"Map retrieval failed: {error}")
                    skipped_maps += 1

            print("\nYEAR SUMMARY")
            print(f"Maps with player data: {successful_maps}")
            print(f"Skipped maps: {skipped_maps}")
            print(f"Player records: {total_players}")

        except Exception as error:
            print(f"Match validation failed: {error}")


if __name__ == "__main__":
    test_multi_year_players()
