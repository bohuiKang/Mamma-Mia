# Track-level match score aggregation
MATCH_TOPK: int = 5
MATCH_THRESHOLD: float = 0.25

# Event temporal conditions (seconds)
MATCH_MIN_DURATION_SEC: float = 1.0
EVENT_COOLDOWN_SEC: float = 5.0

# Realtime preview response (B안: enter + current frame)
REALTIME_RETURN_ENTER_FRAME: bool = True
REALTIME_RETURN_CURRENT_FRAME: bool = True
