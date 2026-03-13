#!/usr/bin/env python3
"""
Integration Test: Frontend to Backend API calls
Tests the dropdown endpoints that frontend depends on
"""

import sys
from app.core.database import SessionLocal
from app.db.models import Curriculum, IEMSemester, IEMSCourses, IEMSection

def test_curriculum_list():
    """Test: GET curriculum list"""
    db = SessionLocal()
    try:
        data = db.query(Curriculum).all()
        print(f"✅ Curriculum List: Found {len(data)} curriculums")
        for row in data[:2]:  # Show first 2
            print(f"   - {row.crclm_name} ({row.start_year}-{row.end_year})")
        return True
    except Exception as e:
        print(f"❌ Curriculum List Error: {e}")
        return False
    finally:
        db.close()

def test_semester_list():
    """Test: GET semester list"""
    db = SessionLocal()
    try:
        data = db.query(IEMSemester).all()
        print(f"✅ Semester List: Found {len(data)} semesters")
        for row in data[:2]:  # Show first 2
            print(f"   - Sem {row.semester}: {row.semester_desc}")
        return True
    except Exception as e:
        print(f"❌ Semester List Error: {e}")
        return False
    finally:
        db.close()

def test_course_list():
    """Test: GET courses by program and semester"""
    db = SessionLocal()
    try:
        # Get first program and semester from courses table
        course_sample = db.query(IEMSCourses).first()
        if not course_sample:
            print("⚠️  No courses in database")
            return True
            
        courses = db.query(IEMSCourses).filter(
            IEMSCourses.program_id == course_sample.program_id,
            IEMSCourses.semester == course_sample.semester
        ).all()
        
        print(f"✅ Course List: Found {len(courses)} courses for Program {course_sample.program_id}, Semester {course_sample.semester}")
        for c in courses[:2]:  # Show first 2
            print(f"   - {c.crs_title}")
        return True
    except Exception as e:
        print(f"❌ Course List Error: {e}")
        return False
    finally:
        db.close()

def test_section_list():
    """Test: GET sections by program and semester"""
    db = SessionLocal()
    try:
        sections = db.query(IEMSection).all()
        print(f"✅ Section List: Found {len(sections)} sections total")
        if sections:
            for s in sections[:2]:  # Show first 2
                print(f"   - Section {s.section} (Program {s.pgm_id}, Sem {s.semester_id})")
        return True
    except Exception as e:
        print(f"❌ Section List Error: {e}")
        return False
    finally:
        db.close()


def test_section_list_api():
    """Test the section_list_post logic with a real course sample."""
    from app.api.v1.topic_management.topic_routes import get_section_list, SectionListRequest
    db = SessionLocal()
    try:
        # pick a sample course
        course = db.query(IEMSCourses).first()
        if not course:
            print("⚠️  No courses available to test API")
            return True
        request = SectionListRequest(
            course_id=course.crs_id,
            semester_id=course.semester or 0,
            academic_batch_id=course.academic_batch_id or 0,
        )
        sections = get_section_list(request, db)
        print(f"🔁 API returned {len(sections)} section options for course {course.crs_title} ({course.crs_id})")
        return True
    except Exception as e:
        print(f"❌ section_list_post Error: {e}")
        return False
    finally:
        db.close()

if __name__ == "__main__":
    print("\n🔍 INTEGRATION TEST: Frontend-Backend Data Flow\n")
    
    tests = [
        ("Curriculum List", test_curriculum_list),
        ("Semester List", test_semester_list),
        ("Course List", test_course_list),
        ("Section List", test_section_list),
    ]
    
    results = []
    for name, test_func in tests:
        print(f"\n📋 Testing: {name}")
        results.append(test_func())
    
    print(f"\n{'='*60}")
    print(f"Summary: {sum(results)}/{len(results)} tests passed")
    print(f"{'='*60}\n")
    
    sys.exit(0 if all(results) else 1)
