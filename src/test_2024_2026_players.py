
import vlrdevapi


TEST_MATCHES = {
    2024: 378662,
    2025: 542195,
    2026: 753455
}


def test_recent_players():

    print("CHAMPIONS 2024-2026 PLAYER VALIDATION")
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

                if not game.played:
                    print("NOT PLAYED - SKIPPED")
                    skipped_maps += 1
                    continue

                try:
                    players = vlrdevapi.series.players(
                        series_id=match_id,
                        game_id=game.game_id
                    )

                    team1_count = len(players.team1.players)
                    team2_count = len(players.team2.players)

                    if team1_count == 0 or team2_count == 0:
                        print("EMPTY PLAYER DATA")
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
    test_recent_players()
