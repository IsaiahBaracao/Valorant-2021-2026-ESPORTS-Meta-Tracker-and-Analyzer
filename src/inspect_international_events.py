
import vlrdevapi
import json


EVENTS = {
    2021: [353, 466, 449],
    2022: [926, 1014, 1015],
    2023: [1188, 1494, 1657],
    2024: [1921, 1999, 2097],
    2025: [2281, 2282, 2283],
    2026: [2760, 2765, 2766]
}


def inspect_events():

    print("INTERNATIONAL TOURNAMENT INVENTORY")
    print("=" * 75)

    for year, event_ids in EVENTS.items():

        print(f"\nYEAR: {year}")
        print("-" * 75)

        for event_id in event_ids:

            try:
                event = vlrdevapi.event.info(
                    event_id=event_id
                )

                # Display the complete event metadata.
                data = event.model_dump()

                print(
                    json.dumps(
                        data,
                        indent=2,
                        default=str
                    )
                )

            except Exception as error:

                print(
                    f"Event ID {event_id} failed: {error}"
                )


if __name__ == "__main__":
    inspect_events()
