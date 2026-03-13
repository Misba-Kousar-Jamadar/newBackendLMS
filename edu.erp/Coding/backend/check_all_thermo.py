"""
Check all topics for Thermodynamics course (ID: 31) regardless of semester
"""
import sys
sys.path.insert(0, r'd:\ionidea_lms\lms-backend\edu.erp\Coding\backend')

from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from app.core.database import DATABASE_URL
from app.db.models import CudosTopic

engine = create_engine(DATABASE_URL)
Session = sessionmaker(bind=engine)
db = Session()

try:
    print("=" * 80)
    print("ALL TOPICS FOR THERMODYNAMICS (Course ID: 31)")
    print("=" * 80)
    
    # Get ALL topics for course 31
    all_topics = db.query(CudosTopic).filter(
        CudosTopic.course_id == 31
    ).all()
    
    print(f"\nTotal topics found: {len(all_topics)}\n")
    
    if all_topics:
        for topic in all_topics:
            print(f"Topic ID: {topic.topic_id}")
            print(f"  Code: {topic.topic_code}")
            print(f"  Title: {topic.topic_title}")
            print(f"  Semester ID: {topic.semester_id}")
            print(f"  Academic Batch ID: {topic.academic_batch_id}")
            print(f"  Hours: {topic.topic_hrs}, Sessions: {topic.num_of_sessions}")
            print()
    else:
        print("❌ No topics found for course 31")
    
    print("=" * 80)
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    db.close()
