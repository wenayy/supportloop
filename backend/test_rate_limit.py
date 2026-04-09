import requests
import time

def test_rate_limit():
    url = "http://localhost:8000/"
    print(f"Testing rate limit on {url}...")
    
    success_count = 0
    blocked_count = 0
    
    for i in range(70):
        try:
            resp = requests.get(url)
            if resp.status_code == 200:
                success_count += 1
            elif resp.status_code == 429:
                blocked_count += 1
                print(f"Request {i+1}: Blocked (429 Too Many Requests)")
                break
        except Exception as e:
            print(f"Error: {e}")
            break
            
    print(f"\nFinal Results:")
    print(f"Successful requests: {success_count}")
    print(f"Blocked requests: {blocked_count}")
    
    if blocked_count > 0:
        print("✅ SUCCESS: Rate limiter is working!")
    else:
        print("❌ FAILURE: Rate limiter did not block requests.")

if __name__ == "__main__":
    # Wait a moment for server to reload
    time.sleep(2)
    test_rate_limit()
