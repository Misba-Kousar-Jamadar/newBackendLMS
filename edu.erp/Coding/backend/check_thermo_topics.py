"""
Check how many topics exist in database for MECH Batch 2021, Semester 2, Thermodynamics
"""
import sys
sys.path.insert(0, r'd:\ionidea_lms\lms-backend\edu.erp\Coding\backend')

from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from app.core.database import DATABASE_URL
from app.db.models import CudosTopic, IEMSCourses, LMSMapInstructorTopic

engine = create_engine(DATABASE_URL)
Session = sessionmaker(bind=engine)
db = Session()

try:
    print("=" * 80)
    print("TOPIC COUNT FOR SELECTED COURSE")
    print("=" * 80)
    
    # First find the course ID for Thermodynamics
    courses = db.query(IEMSCourses).filter(
        IEMSCourses.crs_title.ilike('%thermodynamics%')
    ).all()
    
    if not courses:
        print("\n❌ Course 'Thermodynamics' not found in database")
        print("\nSearching for all courses with 'thermo' in name...")
        courses = db.query(IEMSCourses).filter(
            IEMSCourses.crs_title.ilike('%thermo%')
        ).all()
    
    if courses:
        for course in courses:
            print(f"\n📚 Found Course: {course.crs_title} (ID: {course.crs_id})")
            print(f"   Curriculum ID: {course.academic_batch_id}, Semester: {course.semester}")
            
            # Check for MECH Batch 2021 (ID: 14)
            if course.academic_batch_id == 14:  # MECH Batch 2021
                # Get all topics for Semester 2 or Semester 4
                print(f"\n   Checking topics for Semester filter...")
                
                for sem in [2, 4]:
                    topics = db.query(CudosTopic).filter(
                        CudosTopic.course_id == course.crs_id,
                        CudosTopic.semester_id == sem
                    ).all()
                    
                    if topics:
                        print(f"\n   📖 Semester {sem}:")
                        print(f"      Total topics: {len(topics)}")
                        for topic in topics:
                            print(f"        → {topic.topic_code} - {topic.topic_title}")
                        
                        # Check how many are already mapped
                        mapped = db.query(LMSMapInstructorTopic).filter(
                            LMSMapInstructorTopic.crs_id == course.crs_id,
                            LMSMapInstructorTopic.semester_id == sem
                        ).count()
                        print(f"      Already mapped: {mapped}")
    else:
        print("\n⚠️  No course with 'Thermodynamics' found")
        print("\nSearching for all MECH courses...")
        mech_courses = db.query(IEMSCourses).filter(
            IEMSCourses.academic_batch_id == 14  # MECH Batch 2021
        ).all()
        
        print(f"\nFound {len(mech_courses)} courses for MECH Batch 2021:")
        for course in mech_courses:
            print(f"  - {course.crs_title} (ID: {course.crs_id}, Sem: {course.semester})")
            
            topics = db.query(CudosTopic).filter(
                CudosTopic.course_id == course.crs_id,
                CudosTopic.semester_id == course.semester
            ).all()
            print(f"    Topics: {len(topics)}")
    
    print("\n" + "=" * 80)
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    db.close()
