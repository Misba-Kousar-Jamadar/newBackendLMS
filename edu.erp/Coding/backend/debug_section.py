from app.core.database import SessionLocal
from app.db.models import IEMSCourses
from app.api.v1.topic_management.topic_routes import get_section_list, SectionListRequest

db = SessionLocal()
try:
    course = db.query(IEMSCourses).first()
    print('sample course', course and course.crs_id, course and course.crs_title, course and course.crs_code)
    req = SectionListRequest(
        course_id=course.crs_id,
        semester_id=course.semester or 0,
        academic_batch_id=course.academic_batch_id or 0
    )
    sections = get_section_list(req, db)
    print('returned sections:', sections)
except Exception as e:
    import traceback; traceback.print_exc()
finally:
    db.close()
