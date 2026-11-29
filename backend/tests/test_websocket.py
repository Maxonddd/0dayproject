import asyncio
import websockets
import json


async def listen():

    uri = "ws://127.0.0.1:8000/ws"

    async with websockets.connect(uri) as websocket:

        print("Connected to SentinelFlow WebSocket")
        print("Waiting for security events...\n")

        while True:
            message = await websocket.recv()

            event = json.loads(message)

            print(json.dumps(event, indent=4))
            print("-" * 50)


if __name__ == "__main__":
    asyncio.run(listen())