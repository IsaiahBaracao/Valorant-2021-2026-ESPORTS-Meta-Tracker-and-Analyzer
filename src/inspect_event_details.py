
import vlrdevapi


def inspect_event_details():

    # Sample tournaments from your previous results
    event_ids = [2766, 2765, 2283]

    print("CHECKING DETAILED TOURNAMENT INFORMATION")
    print("=" * 70)

    for event_id in event_ids:

        try:
            event = vlrdevapi.event.info(event_id=event_id)

            print(f"\nEvent ID: {event.id}")
            print(f"Name: {event.name}")
            print(f"Start date: {event.start_date}")
            print(f"End date: {event.end_date}")

            if event.series:
                print(f"Series: {event.series.name}")

            if event.regions:
                regions = [
                    region.name for region in event.regions
                ]
                print(f"Regions: {', '.join(regions)}")

            print("-" * 70)

        except Exception as error:
            print(f"\nFailed to retrieve event {event_id}: {error}")


if __name__ == "__main__":
    inspect_event_details()
