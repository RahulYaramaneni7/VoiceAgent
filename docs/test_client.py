"""
Test client for Voice AI Agent.
Demonstrates WebSocket communication and full conversation flow.
"""

import asyncio
import json
import websockets
from datetime import datetime

# Sample audio bytes (use real audio in production)
SAMPLE_AUDIO = b'\x00' * 1600  # 100ms of silence at 16kHz


async def test_voice_agent():
    """Test the voice agent with sample conversation"""

    uri = "ws://localhost:8000/ws/call"

    try:
        async with websockets.connect(uri) as websocket:
            print(f"✓ Connected to {uri}")

            # Initialize session
            init_message = {
                "type": "init",
                "patient_id": "patient_12345",
                "call_type": "inbound",
            }

            await websocket.send(json.dumps(init_message))
            print(f"\n📤 Sent: {init_message}")

            # Receive session init
            response = await websocket.recv()
            session_data = json.loads(response)
            print(f"📥 Received: {session_data}\n")

            # Test conversation turns
            test_inputs = [
                {"type": "text", "text": "Hi, I want to book an appointment with a cardiologist", "language": "english"},
                {"type": "text", "text": "Tomorrow would be great", "language": "english"},
                {"type": "text", "text": "Anytime in the afternoon", "language": "english"},
            ]

            for i, test_input in enumerate(test_inputs, 1):
                print(f"\n{'='*60}")
                print(f"Turn {i}: {test_input['text']}")
                print('='*60)

                # Send user input
                await websocket.send(json.dumps(test_input))
                print(f"📤 Sent: {test_input['text']}")

                # Receive agent response
                response = await websocket.recv()
                response_data = json.loads(response)

                print(f"\n🤖 Agent Response:")
                print(f"   Text: {response_data.get('text', 'N/A')}")
                print(f"   Intent: {response_data.get('intent', 'N/A')}")
                print(f"   Language: {response_data.get('language', 'N/A')}")
                print(f"   Latency: {response_data.get('latency_ms', 'N/A')}ms")

                if response_data.get('thoughts'):
                    print(f"\n🧠 Agent Reasoning:")
                    for thought in response_data['thoughts']:
                        print(f"   Thinking: {thought.get('thinking', '')[:100]}...")
                        if thought.get('observation'):
                            print(f"   Observation: {thought.get('observation', '')[:100]}...")

                if response_data.get('tool_calls'):
                    print(f"\n🔧 Tool Calls:")
                    for tool_call in response_data['tool_calls']:
                        print(f"   - {tool_call['tool']}: {tool_call['parameters']}")

                await asyncio.sleep(1)

            print(f"\n{'='*60}")
            print("✓ Test completed successfully!")
            print('='*60)

    except Exception as e:
        print(f"❌ Error: {e}")
        raise


async def test_multilingual():
    """Test multilingual support"""

    uri = "ws://localhost:8000/ws/call"

    languages = [
        {"lang": "English", "text": "Book appointment with doctor tomorrow"},
        {"lang": "Hindi", "text": "मुझे कल डॉक्टर से मिलना है"},
        {"lang": "Tamil", "text": "நாளை மருத்துவரைப் பார்க்க வேண்டும்"},
    ]

    for lang_test in languages:
        print(f"\n🌍 Testing {lang_test['lang']}: {lang_test['text']}")

        try:
            async with websockets.connect(uri) as websocket:
                # Initialize
                await websocket.send(json.dumps({
                    "type": "init",
                    "patient_id": f"patient_{lang_test['lang']}",
                    "call_type": "inbound",
                }))

                response = await websocket.recv()
                session = json.loads(response)

                # Send input
                await websocket.send(json.dumps({
                    "type": "text",
                    "text": lang_test['text'],
                    "language": lang_test['lang'].lower(),
                }))

                response = await websocket.recv()
                response_data = json.loads(response)

                print(f"   ✓ Got response in {response_data.get('language', 'unknown')}")
                print(f"   Intent: {response_data.get('intent', 'N/A')}")
                print(f"   Latency: {response_data.get('latency_ms', 'N/A')}ms\n")

        except Exception as e:
            print(f"   ❌ Error: {e}\n")


async def test_stress():
    """Stress test with multiple concurrent calls"""

    uri = "ws://localhost:8000/ws/call"

    async def make_call(call_id):
        try:
            async with websockets.connect(uri) as websocket:
                # Initialize
                await websocket.send(json.dumps({
                    "type": "init",
                    "patient_id": f"patient_{call_id}",
                    "call_type": "inbound",
                }))

                response = await websocket.recv()

                # Send input
                await websocket.send(json.dumps({
                    "type": "text",
                    "text": "Book appointment with cardiologist",
                    "language": "english",
                }))

                response = await websocket.recv()
                data = json.loads(response)
                latency = data.get('latency_ms', 0)

                return call_id, latency, data.get('latency_ms', 0) <= 450

        except Exception as e:
            return call_id, None, False

    print("\n⚡ Stress Testing (10 concurrent calls)...")

    tasks = [make_call(i) for i in range(10)]
    results = await asyncio.gather(*tasks)

    successful = sum(1 for _, _, success in results if success)
    avg_latency = sum(l for _, l, _ in results if l) / sum(1 for _, l, _ in results if l)

    print(f"✓ Successful: {successful}/10")
    print(f"✓ Avg Latency: {avg_latency:.2f}ms")
    print(f"✓ Target Met: {successful/10 * 100:.0f}%")


if __name__ == "__main__":
    print("🎤 Voice AI Agent - Test Client")
    print("=" * 60)

    # Run tests
    asyncio.run(test_voice_agent())
    asyncio.run(test_multilingual())
    asyncio.run(test_stress())

    print("\n✓ All tests completed!")
