
import vlrdevapi

def inspect_historical_events():
    print("CHECKING VCT EVENT PAGINATION")
    print("=" * 75)

    for page in range(1, 6):
        try:
            results = vlrdevapi.event.list(
                tier="vct",
                status="completed",
                page=page,
                max_page=1
            )

            events = results.events

            print(f"\nPAGE {page}")
            print("Events retrieved:", len(events))
            print("More pages:", results.has_next_page)

            for event in events:
                print(f"{event.id} | {event.name} | {event.region}")

        except Exception as error:
            print(f"Page {page} error: {error}")

if __name__ == "__main__":
    inspect_historical_events()
