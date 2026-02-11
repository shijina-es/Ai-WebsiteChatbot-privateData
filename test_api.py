import requests
import time
import sys

BASE_URL = "http://localhost:3000"

def wait_for_server():
    for _ in range(30):
        try:
            requests.get(BASE_URL)
            return True
        except:
            time.sleep(1)
    return False

def test_chat_greeting():
    print("Testing Greeting...")
    res = requests.post(f"{BASE_URL}/api/chat", json={"message": "Hello"})
    data = res.json()
    # print(f"Response: {repr(data)}")
    assert data["type"] == "greeting"
    print("Greeting passed")

def test_chat_rag():
    print("Testing RAG...")
    # This depends on DB content, but we expect a response type 'knowledge' or 'low_confidence' depending on coverage
    # We'll just check structure
    res = requests.post(f"{BASE_URL}/api/chat", json={"message": "What services do you offer?"})
    data = res.json()
    print(f"Response Type: {data.get('type')}")
    assert "answer" in data
    print("RAG structure passed")

if __name__ == "__main__":
    if not wait_for_server():
        print("Server not ready")
        sys.exit(1)
        
    try:
        test_chat_greeting()
        test_chat_rag()
        print("\nAll Verification Tests Passed!")
    except Exception as e:
        print(f"\nTest Failed: {e}")
        sys.exit(1)
