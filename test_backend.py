
import httpx
import time
import sys

def test_backend():
    base_url = "http://127.0.0.1:8000"
    print(f"Testing backend at {base_url}...")
    
    # Wait for server to start
    max_retries = 10
    for i in range(max_retries):
        try:
            response = httpx.get(f"{base_url}/health")
            if response.status_code == 200:
                print("Backend is up and running!")
                break
        except httpx.ConnectError:
            print(f"Waiting for backend... ({i+1}/{max_retries})")
            time.sleep(2)
    else:
        print("Backend failed to start.")
        sys.exit(1)

    # Test /
    try:
        response = httpx.get(f"{base_url}/")
        print(f"GET /: {response.status_code}")
        if response.status_code == 200:
            print(response.json())
        else:
            print("Failed GET /")
    except Exception as e:
        print(f"Error GET /: {e}")

    # Test /stats
    try:
        response = httpx.get(f"{base_url}/stats")
        print(f"GET /stats: {response.status_code}")
        if response.status_code == 200:
            print(response.json())
        else:
            print("Failed GET /stats")
    except Exception as e:
        print(f"Error GET /stats: {e}")

    # Test /blood-compatibility
    try:
        response = httpx.get(f"{base_url}/blood-compatibility")
        print(f"GET /blood-compatibility: {response.status_code}")
        if response.status_code == 200:
            print("Blood compatibility endpoint works.")
        else:
            print("Failed GET /blood-compatibility")
    except Exception as e:
        print(f"Error GET /blood-compatibility: {e}")

    # Test /donors (might fail if DB not connected or empty, but should return 200 with empty list or sample data)
    try:
        response = httpx.get(f"{base_url}/donors")
        print(f"GET /donors: {response.status_code}")
        if response.status_code == 200:
            print(f"Found {len(response.json())} donors.")
        else:
            print("Failed GET /donors")
    except Exception as e:
        print(f"Error GET /donors: {e}")

    print("Backend tests completed.")

if __name__ == "__main__":
    test_backend()
