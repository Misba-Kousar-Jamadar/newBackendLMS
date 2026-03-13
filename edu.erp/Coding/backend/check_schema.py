"""Check actual database schema"""
from sqlalchemy import create_engine, inspect
from app.core.database import DATABASE_URL

engine = create_engine(DATABASE_URL)
inspector = inspect(engine)

print("\n" + "=" * 80)
print("📋 LMS_MAP_PORTION_LS TABLE SCHEMA")
print("=" * 80)

columns = inspector.get_columns('lms_map_portion_ls')
print(f"\nActual columns in database:")
for col in columns:
    nullable = "NULL" if col["nullable"] else "NOT NULL"
    print(f"  ✓ {col['name']:20} ({str(col['type']):20}) {nullable}")

print(f"\nTotal: {len(columns)} columns")

print("\n" + "=" * 80)
print("MODEL DEFINITION vs DATABASE")
print("=" * 80)

model_columns = {
    'portion_id': 'Integer, primary_key',
    'topic_id': 'Integer, nullable=False',
    'marks_expt': 'Float, nullable=True',
    'created_by': 'Integer, nullable=True',
    'modified_by': 'Integer, nullable=True',
    'created_date': 'DateTime, nullable=True',
    'modified_date': 'DateTime, nullable=True',
}

actual_cols_set = {col['name'] for col in columns}
model_cols_set = set(model_columns.keys())

print(f"\nMissing in database (defined in model but not in DB):")
missing = model_cols_set - actual_cols_set
if missing:
    for col in missing:
        print(f"  ❌ {col}")
else:
    print("  ✅ None - all columns exist")

print(f"\nExtra in database (in DB but not in model):")
extra = actual_cols_set - model_cols_set
if extra:
    for col in extra:
        print(f"  ⚠️  {col}")
else:
    print("  ✅ None - no extra columns")
