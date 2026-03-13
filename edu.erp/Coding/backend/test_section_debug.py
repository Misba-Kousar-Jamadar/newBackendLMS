"""Test script to debug section list issue"""
from app.core.database import SessionLocal
from app.db.models import IEMSection

def test_sections():
    db = SessionLocal()
    try:
        # Check what sections exist
        sections = db.query(IEMSection).limit(10).all()
        print(f'Total sections in DB: {db.query(IEMSection).count()}')
        for s in sections:
            print(f'  ID: {s.id}, Section: {s.section}, Batch: {s.academic_batch_id}, Sem: {s.semester_id}, Status: {s.status}')
        
        # Now test the API function
        print("\n--- Testing API function ---")
        from app.api.v1.topic_management.topic_routes import get_section_list
        
        result = get_section_list(
            course_id=None,
            semester_id=1,
            academic_batch_id=1,
            db=db
        )
        print(f'API returned: {result}')
        
    except Exception as e:
        print(f'Error: {e}')
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    test_sections()

