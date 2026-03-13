"""Test the topic_list API after import"""
from app.core.database import SessionLocal
from app.db.models import IEMSCourses, LMSMapInstructorTopic
from app.api.v1.topic_management.topic_routes import topic_list, TopicListRequest

db = SessionLocal()
try:
    # Get a sample course with imported topics
    course = db.query(IEMSCourses).first()
    if not course:
        print("❌ No courses in database")
    else:
        print(f"Sample course: {course.crs_id} - {course.crs_title}")
        
        # Check if this course has imported topics
        mappings = db.query(LMSMapInstructorTopic).filter(
            LMSMapInstructorTopic.crs_id == course.crs_id
        ).all()
        print(f"Found {len(mappings)} imported topics for this course")
        
        if mappings:
            # Test the API with this course
            req = TopicListRequest(
                course_id=course.crs_id,
                semester_id=course.semester or mappings[0].semester_id,
            )
            topics = topic_list(req, db)
            print(f"✅ topic_list API returned {len(topics)} topics")
            if topics:
                print(f"   First topic: {topics[0].get('topic_title', 'N/A')}")
        else:
            print("⚠️  No imported topics found for this course")
            
except Exception as e:
    import traceback
    print(f"❌ Error: {e}")
    traceback.print_exc()
finally:
    db.close()
