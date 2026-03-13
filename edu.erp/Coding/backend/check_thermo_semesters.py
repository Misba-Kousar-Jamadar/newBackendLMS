"""
Check if Thermodynamics course has topics in different semesters
"""
import sys
sys.path.insert(0, r'd:\ionidea_lms\lms-backend\edu.erp\Coding\backend')

from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from app.core.database import DATABASE_URL
from app.db.models import CudosTopic, IEMSemester

engine = create_engine(DATABASE_URL)
Session = sessionmaker(bind=engine)
db = Session()

try:
    print("=" * 80)
    print("THERMODYNAMICS TOPICS BY SEMESTER")
    print("=" * 80)
    
    # Get all semesters
    semesters = db.query(IEMSemester).all()
    semester_map = {sem.semester_id: sem.semester_desc for sem in semesters}
    
    # Check topics for course 31 in ALL semesters
    for sem_id in range(41, 49):  # Semester IDs 41-48
        topics = db.query(CudosTopic).filter(
            CudosTopic.course_id == 31,
            CudosTopic.semester_id == sem_id
        ).all()
        
        if topics:
            sem_name = semester_map.get(sem_id, f"Semester {sem_id}")
            print(f"\n📖 {sem_name} (ID: {sem_id}): {len(topics)} topics")
            for topic in topics:
                print(f"   → {topic.topic_code} - {topic.topic_title}")
    
    # Check if there are topics with NULL semester_id
    null_sem_topics = db.query(CudosTopic).filter(
        CudosTopic.course_id == 31,
        CudosTopic.semester_id.is_(None)
    ).all()
    
    if null_sem_topics:
        print(f"\n⚠️  Topics with NULL semester_id: {len(null_sem_topics)}")
        for topic in null_sem_topics:
            print(f"   → {topic.topic_code} - {topic.topic_title}")
    
    print("\n" + "=" * 80)
    print("SUMMARY:")
    print("- If you selected Semester 2 but topics are in Semester 4, that's why only 1 shows")
    print("- The import API only imports topics for the selected semester")
    print("- You need to select the correct semester where the topics exist")
    print("=" * 80)
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    db.close()
