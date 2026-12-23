import json
from datetime import UTC, datetime

from app.simulation.runner import HEARTBEAT


def main() -> None:
    try:
        heartbeat = json.loads(HEARTBEAT.read_text())
        age = (datetime.now(UTC) - datetime.fromisoformat(heartbeat["at"])).total_seconds()
        if not 0 <= age <= max(30, heartbeat["interval"] * 3):
            raise ValueError("Stale heartbeat")
    except (OSError, ValueError, KeyError):
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
