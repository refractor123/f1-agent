tools = [
    {"name": "get_tyre_data",
     "description": "Get current tyre compound and age for any driver. Returns compound, tyre_age_laps, lap_time_sec.",
     "input_schema": {"type": "object", "properties": {
         "driver": {"type": "string", "description": "3-letter code e.g. VER, NOR, LEC"},
         "lap": {"type": "integer"}}, "required": ["driver", "lap"]}},

    {"name": "get_gap_to_rival",
     "description": "Get the actual on-track race gap in seconds to a rival. Returns gap_seconds, rival_ahead (bool), position_loss_risk (bool - true if rival is behind within pit stop window).",
     "input_schema": {"type": "object", "properties": {
         "driver": {"type": "string"}, "rival": {"type": "string"}, "lap": {"type": "integer"}},
         "required": ["driver", "rival", "lap"]}},

    {"name": "get_weather",
     "description": "Get track temperature and rain probability at this lap's actual session time. Call before recommending any compound change.",
     "input_schema": {"type": "object", "properties": {
         "lap": {"type": "integer"}}, "required": ["lap"]}},

    {"name": "get_undercut_window",
     "description": "Calculate undercut potential against a specific rival using the compound-specific deg rate from the tyre model. Returns undercut_possible, estimated_gain_sec, laps_until_too_late.",
     "input_schema": {"type": "object", "properties": {
         "driver": {"type": "string"}, "rival": {"type": "string"}, "lap": {"type": "integer"}},
         "required": ["driver", "rival", "lap"]}},

    {"name": "get_tyre_model",
     "description": "Get the FP-derived degradation model for a compound. Tyre model is already provided in each message - only call this if you need data for a compound not listed there.",
     "input_schema": {"type": "object", "properties": {
         "compound": {"type": "string", "description": "SOFT, MEDIUM, or HARD"}},
         "required": ["compound"]}},

    {"name": "get_safety_car_status",
     "description": "Check if a Safety Car or VSC is currently active. SC/VSC status is pre-loaded in each message - only call this to re-check for a specific lap.",
     "input_schema": {"type": "object", "properties": {
         "lap": {"type": "integer"}}, "required": ["lap"]}},

    {"name": "get_recent_pit_stops",
     "description": "Get drivers who pitted in the last N laps. Use to check if a rival has already pitted and is now on fresh rubber.",
     "input_schema": {"type": "object", "properties": {
         "lap": {"type": "integer"},
         "window": {"type": "integer", "description": "How many laps back to look. Default 2."}},
         "required": ["lap"]}}
]

if __name__ == "__main__":
    for t in tools: print(f"Tool: {t['name']}")