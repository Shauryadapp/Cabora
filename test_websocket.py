
import asyncio
import json
import websockets


async def test_websocket():
    ride_id = input("Enter ride ID: ").strip()
    token = input("Enter access token: ").strip()

    url = f"ws://127.0.0.1:8000/ws/rides/{ride_id}?token={token}"

    try:
        async with websockets.connect(url) as websocket:
            print("\nConnected successfully!")

            response = await websocket.recv()
            print("\nInitial response:")
            print(json.dumps(json.loads(response), indent=4))

            await websocket.send("ping")

            response = await websocket.recv()
            print("\nPing response:")
            print(json.dumps(json.loads(response), indent=4))

    except Exception as error:
        print("\nWebSocket connection failed:")
        print(error)


if __name__ == "__main__":
    asyncio.run(test_websocket())
