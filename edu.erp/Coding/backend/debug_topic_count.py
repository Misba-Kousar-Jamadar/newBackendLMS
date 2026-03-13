"""
Debug script to check how many topics exist in database for each curriculum/semester/course
"""
import sys
sys.path.insert(0, r'd:\ionidea_lms\lms-backend\edu.erp\Coding\backend')

from sqlalchemy import create_engine, Column, inspect
from sqlalchemy.orm import sessionmaker
from app.db.models import CudosTopic, LMSMapInstructorTopic, IEMSAcademicBatch, IEMSemester, IEMSCourses
from app.core.database import DATABASE_URL

# Create database session
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
db = SessionLocal()

try:
    print("=" * 80)
    print("TOPIC COUNT DEBUG REPORT")
    print("=" * 80)
    
    # Get all curriculums
    curriculums = db.query(IEMSAcademicBatch).all()
    print(f"\n📚 Total Curriculums: {len(curriculums)}\n")
    
    for curriculum in curriculums:
        print(f"\n🎓 Curriculum: {curriculum.academic_batch_desc} (ID: {curriculum.academic_batch_id})")
        print("-" * 80)
        
        # Get semesters for this curriculum
        semesters = db.query(IEMSemester).all()
        
        for semester in semesters:
            # Get courses for this curriculum and semester
            courses = db.query(IEMSCourses).filter(
                IEMSCourses.academic_batch_id == curriculum.academic_batch_id,
                IEMSCourses.semester == semester.semester
            ).all()
            
            if not courses:
                continue
                
            print(f"\n  📖 Semester: {semester.semester_desc} (ID: {semester.semester_id})")
            
            for course in courses:
                # Count topics in cudos_topic
                topic_count = db.query(CudosTopic).filter(
                    CudosTopic.academic_batch_id == curriculum.academic_batch_id,
                    CudosTopic.semester_id == semester.semester_id,
                    CudosTopic.course_id == course.crs_id
                ).count()
                
                # Also try without academic_batch_id (in case it's not set)
                alt_topic_count = db.query(CudosTopic).filter(
                    CudosTopic.semester_id == semester.semester_id,
                    CudosTopic.course_id == course.crs_id
                ).count()
                
                # Count mapped topics
                mapped_count = db.query(LMSMapInstructorTopic).filter(
                    LMSMapInstructorTopic.crs_id == course.crs_id,
                    LMSMapInstructorTopic.semester_id == semester.semester_id
                ).count()
                
                print(f"    📝 Course: {course.crs_title or course.crs_code} (ID: {course.crs_id})")
                print(f"       - Topics in cudos_topic (with batch): {topic_count}")
                print(f"       - Topics in cudos_topic (without batch): {alt_topic_count}")
                print(f"       - Already mapped topics: {mapped_count}")
                
                if topic_count > 0 or alt_topic_count > 0:
                    # Show topic details
                    topics = db.query(CudosTopic).filter(
                        CudosTopic.semester_id == semester.semester_id,
                        CudosTopic.course_id == course.crs_id
                    ).all()
                    
                    for topic in topics:
                        print(f"         → {topic.topic_code} - {topic.topic_title}")
    
    print("\n" + "=" * 80)
    print("END OF REPORT")
    print("=" * 80)
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    db.close()
