"""Test to verify the section_list_post endpoint returns correct format"""
import requests
import json

def test_section_list_endpoint():
    # Test the actual API endpoint
    base_url = "http://localhost:8000"  # Adjust if different
    
    # Try to call the endpoint
    try:
        response = requests.post(
            f"{base_url}/api/v1/topic/section_list_post",
            json={
                "semester_id": 41,  # Use a semester that exists in DB
                "academic_batch_id": 11  # Use a batch that exists in DB
            },
            timeout=5
        )
        print(f"Status: {response.status_code}")
        print(f"Response: {response.json()}")
    except requests.exceptions.ConnectionError:
        print("Backend server not running on localhost:8000")
        print("Trying to simulate the response format...")
        
        # Simulate what the frontend receives
        from app.core.database import SessionLocal
        from app.api.v1.topic_management.topic_routes import get_section_list
        
        db = SessionLocal()
        try:
            result = get_section_list(
                semester_id=41,
                academic_batch_id=11,
                course_id=None,
                db=db
            )
            print(f"\nDirect function call result: {result}")
            print(f"Type: {type(result)}")
            
            # Check what the frontend expects vs what we return
            # Frontend in topicService expects response.data.data
            # But our endpoint returns directly (not wrapped in success_response)
            print("\n--- Analysis ---")
            print("The API returns a raw array, not wrapped in {status, message, data}")
            print("Frontend's customApiCall extracts response.data.data")
            print("This means the frontend gets: undefined or empty")
            
        finally:
            db.close()

if __name__ == "__main__":
    test_section_list_endpoint()

