import asyncio

from bridge.config import get_settings
from bridge.poll_loop import run_poll_loop


def main() -> None:
    settings = get_settings()
    print(f"German Anki Helper Bridge {settings.bridge_id} configured for {settings.backend_url}")
    asyncio.run(run_poll_loop())


if __name__ == "__main__":
    main()
