
import vlrdevapi

EVENT_ID = 353

matches = vlrdevapi.event.matches(event_id=EVENT_ID)
match = matches.matches[0]

print("=" * 70)
print("INSPECTING EVENT MATCH")
print("=" * 70)

print("\nOBJECT TYPE:")
print(type(match))

print("\nAVAILABLE ATTRIBUTES:")
print(dir(match))

print("\nOBJECT CONTENT:")
print(vars(match))

print("\nSTRING REPRESENTATION:")
print(match)

