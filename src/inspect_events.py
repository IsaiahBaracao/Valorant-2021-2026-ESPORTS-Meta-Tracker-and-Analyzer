
import vlrdevapi


def inspect_events():

    print("Retrieving completed VCT tournaments...\n")

    try:
        results = vlrdevapi.event.list(
            tier="vct",
            status="completed",
            page=1,
            max_page=1
        )

        events = results.events

        print("CONNECTION SUCCESSFUL!")
        print("Events retrieved:", len(events))
        print("More pages available:", results.has_next_page)

        print("\nCOMPLETED VCT EVENTS")
        print("=" * 75)

        for event in events:

            start_date = event.start_date or "Unknown"
            end_date = event.end_date or "Unknown"

            print(f"Event: {event.name}")
            print(f"ID: {event.id}")
            print(f"Region: {event.region}")
            print(f"Dates: {start_date} - {end_date}")
            print("-" * 75)

    except Exception as error:
        print("ERROR:", error)


if __name__ == "__main__":
    inspect_events()
