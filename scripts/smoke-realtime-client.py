import asyncio
import json
import sys
from pathlib import Path

from websockets.asyncio.client import connect


async def main() -> None:
    websocket_url = sys.argv[1]
    output_path = Path(sys.argv[2])
    async with connect(websocket_url, origin="http://localhost") as websocket:
        connected = json.loads(await websocket.recv())
        event = json.loads(await asyncio.wait_for(websocket.recv(), timeout=15))
        output_path.write_text(
            json.dumps({"connected": connected, "event": event}),
            encoding="utf-8",
        )


if __name__ == "__main__":
    asyncio.run(main())
