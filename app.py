from flask import Flask, render_template, request, redirect, url_for, flash, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from models import db, User, Student, Course, Subject, StudentMark
import io
import csv
from datetime import datetime

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///data.sqlite'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = 'your_secure_dev_secret'  # Change this in production!

# Init extensions
db.init_app(app)
login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def init_db():
    from sqlalchemy import inspect, text
    with app.app_context():
        db.create_all()
        # If `preferred_course` column missing on users table, add it (SQLite ALTER TABLE ADD COLUMN)
        inspector = inspect(db.engine)
        cols = [c['name'] for c in inspector.get_columns('users')]
        if 'preferred_course' not in cols:
            try:
                with db.engine.connect() as conn:
                    conn.execute(text("ALTER TABLE users ADD COLUMN preferred_course VARCHAR(120)"))
                    conn.commit()
            except Exception:
                # If alter fails, continue; user may need to recreate DB
                pass
        # Check and add new student columns if missing
        student_cols = [c['name'] for c in inspector.get_columns('students')]
        try:
            with db.engine.connect() as conn:
                if 'status' not in student_cols:
                    conn.execute(text("ALTER TABLE students ADD COLUMN status VARCHAR(50) DEFAULT 'active'"))
                if 'enrollment_date' not in student_cols:
                    conn.execute(text("ALTER TABLE students ADD COLUMN enrollment_date VARCHAR(20)"))
                if 'gpa' not in student_cols:
                    conn.execute(text("ALTER TABLE students ADD COLUMN gpa FLOAT DEFAULT 0.0"))
                if 'attendance' not in student_cols:
                    conn.execute(text("ALTER TABLE students ADD COLUMN attendance INTEGER DEFAULT 0"))
                conn.commit()
        except Exception:
            pass
        # Seed admin if missing
        if not User.query.filter_by(username='admin').first():
            admin = User(username='admin', password_hash=generate_password_hash('admin123'), role='admin')
            db.session.add(admin)
            db.session.commit()


def get_grade_and_points(marks):
    """Convert marks (0-100) to letter grade and grade points (4.0 scale)"""
    if marks >= 90:
        return 'A', 4.0
    elif marks >= 80:
        return 'A-', 3.7
    elif marks >= 70:
        return 'B', 3.0
    elif marks >= 60:
        return 'B-', 2.7
    elif marks >= 50:
        return 'C', 2.0
    elif marks >= 40:
        return 'D', 1.0
    else:
        return 'F', 0.0


def calculate_student_cgpa(student_id):
    """Calculate CGPA for a student based on all marks and credit hours"""
    student = Student.query.get(student_id)
    if not student:
        return 0.0
    
    marks = StudentMark.query.filter_by(student_id=student_id).all()
    if not marks:
        return 0.0
    
    total_credit_hours = 0.0
    total_weighted_points = 0.0
    
    for mark in marks:
        total_credit_hours += mark.subject.credit_hours
        total_weighted_points += mark.grade_point * mark.subject.credit_hours
    
    cgpa = total_weighted_points / total_credit_hours if total_credit_hours > 0 else 0.0
    cgpa = round(cgpa, 2)
    
    # Update student's GPA field
    student.gpa = cgpa
    db.session.commit()
    
    return cgpa

init_db()

@app.route('/')
def home():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        role = request.form.get('role', '').strip()
        username = request.form.get('username')
        password = request.form.get('password')
        
        if not role:
            return render_template('login.html', error='Please select a login role')
        if not username or not password:
            return render_template('login.html', error='Please enter username and password')
        
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            # Validate user role matches selected role
            if role == 'admin':
                if user.role != 'admin':
                    return render_template('login.html', error='Admin access denied for this account')
            elif role == 'staff':
                if user.role not in ('staff', 'admin'):
                    return render_template('login.html', error='Staff access denied for this account')
            elif role == 'student':
                if user.role not in ('teacher', 'staff', 'admin'):
                    return render_template('login.html', error='Student access denied for this account')
            
            # Update preferred course on login if provided
            course = request.form.get('course')
            if course and course.strip():
                user.preferred_course = course.strip()
                db.session.commit()
            
            login_user(user)
            
            # Route based on role
            if role == 'admin':
                return redirect(url_for('dashboard'))  # admin dashboard
            elif role == 'staff':
                return redirect(url_for('staff_dashboard'))  # staff dashboard
            else:  # student
                return redirect(url_for('dashboard'))  # student dashboard (same as admin for now)
        else:
            return render_template('login.html', error='Invalid credentials')
    return render_template('login.html')


@app.route('/staff')
@login_required
def staff_dashboard():
    # Staff can only see students (read-only view)
    if current_user.role not in ('staff', 'admin'):
        flash('Access denied', 'error')
        return redirect(url_for('login'))
    students = Student.query.all()
    return render_template('staff_dashboard.html', students=students)


@app.route('/admin/users')
@login_required
def admin_users():
    if current_user.role != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('dashboard'))
    users = User.query.order_by(User.username).all()
    return render_template('admin_users.html', users=users)


@app.route('/admin/users/<int:id>/promote', methods=['POST'])
@login_required
def promote_user(id):
    if current_user.role != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('dashboard'))
    u = User.query.get_or_404(id)
    if u.role == 'admin':
        flash('Cannot change admin role', 'error')
        return redirect(url_for('admin_users'))
    u.role = 'staff'
    db.session.commit()
    flash(f'User {u.username} promoted to staff', 'success')
    return redirect(url_for('admin_users'))


@app.route('/admin/users/<int:id>/demote', methods=['POST'])
@login_required
def demote_user(id):
    if current_user.role != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('dashboard'))
    u = User.query.get_or_404(id)
    if u.role == 'admin':
        flash('Cannot change admin role', 'error')
        return redirect(url_for('admin_users'))
    u.role = 'teacher'
    db.session.commit()
    flash(f'User {u.username} demoted to teacher', 'success')
    return redirect(url_for('admin_users'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        confirm = request.form.get('confirm')
        role = request.form.get('role', 'teacher').strip()
        
        if not username or not password or not confirm:
            return render_template('register.html', error='Please fill all fields')
        if not role:
            return render_template('register.html', error='Please select a role')
        if password != confirm:
            return render_template('register.html', error='Passwords do not match')
        if len(password) < 6:
            return render_template('register.html', error='Password must be at least 6 characters')
        if User.query.filter_by(username=username).first():
            return render_template('register.html', error='User already exists')
        
        # Validate role (prevent users from registering as admin)
        if role not in ('student', 'teacher', 'admin'):
            return render_template('register.html', error='Invalid role selected')
        
        # Only allow registration as admin if secret admin code is provided (security measure)
        if role == 'admin':
            admin_code = request.form.get('admin_code', '')
            if admin_code != 'ADMIN2024':  # Change this to a secure code
                return render_template('register.html', error='Invalid admin code')
        
        course = request.form.get('course')
        user = User(username=username, password_hash=generate_password_hash(password), role=role)
        if course and course.strip():
            user.preferred_course = course.strip()
        db.session.add(user)
        db.session.commit()
        # Auto-login after register
        login_user(user)
        return redirect(url_for('dashboard'))
    return render_template('register.html')


@app.route('/dashboard')
@login_required
def dashboard():
    # Basic stats
    total_students = Student.query.count()
    total_courses = Course.query.count()
    return render_template('dashboard.html', username=current_user.username, total_students=total_students, total_courses=total_courses)


@app.route('/students')
@login_required
def students():
    q = request.args.get('q', '').strip()
    course_name = request.args.get('course_name', '').strip()
    query = Student.query
    if q:
        query = query.filter((Student.name.ilike(f'%{q}%')) | (Student.student_id.ilike(f'%{q}%')))
    if course_name:
        # Find course by name (case-insensitive) and filter students by that course
        course = Course.query.filter(Course.name.ilike(course_name)).first()
        if course:
            query = query.filter_by(course_id=course.id)
    students = query.all()
    courses = Course.query.all()
    return render_template('students.html', students=students, courses=courses, q=q, course_name=course_name)


@app.route('/students/add', methods=['GET', 'POST'])
@login_required
def add_student():
    # Only admin can add students
    if current_user.role != 'admin':
        flash('Only admins can add students', 'error')
        return redirect(url_for('students'))
    courses = Course.query.all()
    if request.method == 'POST':
        student_id = request.form.get('student_id')
        name = request.form.get('name')
        # Validate required fields to avoid DB integrity errors
        if not student_id or not name:
            flash('Student ID and Name are required', 'error')
            return redirect(url_for('add_student'))
        dob = request.form.get('dob')
        gender = request.form.get('gender')
        contact = request.form.get('contact')
        address = request.form.get('address')
        # Accept either a select `course_id` or a typed `course_name` (create course if necessary)
        course_id = request.form.get('course_id') or None
        course_name = request.form.get('course_name')
        if (not course_id or course_id == '') and course_name and course_name.strip():
            # find or create course by name (case-insensitive)
            existing = Course.query.filter(Course.name.ilike(course_name.strip())).first()
            if existing:
                course_id = existing.id
            else:
                newc = Course(name=course_name.strip())
                db.session.add(newc)
                db.session.commit()
                course_id = newc.id
        if Student.query.filter_by(student_id=student_id).first():
            flash('Student ID already exists', 'error')
            return redirect(url_for('add_student'))
        
        # Get new fields
        status = request.form.get('status', 'active')
        enrollment_date = request.form.get('enrollment_date')
        gpa = float(request.form.get('gpa', 0)) if request.form.get('gpa') else 0.0
        attendance = int(request.form.get('attendance', 0)) if request.form.get('attendance') else 0
        
        s = Student(student_id=student_id, name=name, dob=dob, gender=gender, contact=contact, address=address, course_id=course_id, status=status, enrollment_date=enrollment_date, gpa=gpa, attendance=attendance)
        db.session.add(s)
        db.session.commit()
        return redirect(url_for('students'))
    return render_template('student_form.html', courses=courses)


@app.route('/students/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_student(id):
    # Only admin can edit students
    if current_user.role != 'admin':
        flash('Only admins can edit students', 'error')
        return redirect(url_for('students'))
    s = Student.query.get_or_404(id)
    courses = Course.query.all()
    if request.method == 'POST':
        s.student_id = request.form.get('student_id')
        s.name = request.form.get('name')
        s.dob = request.form.get('dob')
        s.gender = request.form.get('gender')
        s.contact = request.form.get('contact')
        s.address = request.form.get('address')
        s.status = request.form.get('status', 'active')
        s.enrollment_date = request.form.get('enrollment_date')
        s.gpa = float(request.form.get('gpa', 0)) if request.form.get('gpa') else 0.0
        s.attendance = int(request.form.get('attendance', 0)) if request.form.get('attendance') else 0
        # Accept either select or typed course name
        sel_course_id = request.form.get('course_id') or None
        course_name = request.form.get('course_name')
        if (not sel_course_id or sel_course_id == '') and course_name and course_name.strip():
            # case-insensitive lookup
            existing = Course.query.filter(Course.name.ilike(course_name.strip())).first()
            if existing:
                s.course_id = existing.id
            else:
                newc = Course(name=course_name.strip())
                db.session.add(newc)
                db.session.commit()
                s.course_id = newc.id
        else:
            s.course_id = sel_course_id
        db.session.commit()
        return redirect(url_for('students'))
    return render_template('student_form.html', student=s, courses=courses)


@app.route('/students/<int:id>/delete', methods=['POST'])
@login_required
def delete_student(id):
    # Only admin can delete students
    if current_user.role != 'admin':
        flash('Only admins can delete students', 'error')
        return redirect(url_for('students'))
    s = Student.query.get_or_404(id)
    db.session.delete(s)
    db.session.commit()
    return redirect(url_for('students'))


@app.route('/courses')
@login_required
def courses():
    cs = Course.query.all()
    return render_template('courses.html', courses=cs)


@app.route('/courses/add', methods=['GET', 'POST'])
@login_required
def add_course():
    # Only admin can add courses
    if current_user.role != 'admin':
        flash('Only admins can add courses', 'error')
        return redirect(url_for('courses'))
    if request.method == 'POST':
        name = request.form.get('name')
        if not name or not name.strip():
            flash('Course name is required', 'error')
            return redirect(url_for('add_course'))
        if Course.query.filter_by(name=name).first():
            flash('Course already exists', 'error')
            return redirect(url_for('add_course'))
        c = Course(name=name)
        db.session.add(c)
        db.session.commit()
        return redirect(url_for('courses'))
    return render_template('course_form.html')


@app.route('/courses/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_course(id):
    # Only admin can edit courses
    if current_user.role != 'admin':
        flash('Only admins can edit courses', 'error')
        return redirect(url_for('courses'))
    c = Course.query.get_or_404(id)
    if request.method == 'POST':
        new_name = request.form.get('name')
        if not new_name or not new_name.strip():
            flash('Course name is required', 'error')
            return redirect(url_for('edit_course', id=id))
        c.name = new_name
        db.session.commit()
        return redirect(url_for('courses'))
    return render_template('course_form.html', course=c)


@app.route('/courses/<int:id>/delete', methods=['POST'])
@login_required
def delete_course(id):
    # Only admin can delete courses
    if current_user.role != 'admin':
        flash('Only admins can delete courses', 'error')
        return redirect(url_for('courses'))
    c = Course.query.get_or_404(id)
    db.session.delete(c)
    db.session.commit()
    return redirect(url_for('courses'))


@app.route('/students/export')
@login_required
def export_students():
    q = request.args.get('q', '').strip()
    course_name = request.args.get('course_name', '').strip()
    query = Student.query
    if q:
        query = query.filter((Student.name.ilike(f'%{q}%')) | (Student.student_id.ilike(f'%{q}%')))
    if course_name:
        # Find course by name (case-insensitive) and filter students by that course
        course = Course.query.filter(Course.name.ilike(course_name)).first()
        if course:
            query = query.filter_by(course_id=course.id)
    students = query.all()
    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(['StudentID', 'Name', 'DOB', 'Gender', 'Contact', 'Address', 'Course', 'Status', 'Enrollment Date', 'GPA', 'Attendance %'])
    for s in students:
        cw.writerow([s.student_id, s.name, s.dob, s.gender, s.contact, s.address, s.course.name if s.course else '', s.status, s.enrollment_date, s.gpa, s.attendance])
    output = io.BytesIO(si.getvalue().encode('utf-8'))
    return send_file(output, mimetype='text/csv', as_attachment=True, download_name='students.csv')


@app.route('/students/import', methods=['GET', 'POST'])
@login_required
def import_students():
    # Only admin can bulk import
    if current_user.role != 'admin':
        flash('Only admins can import students', 'error')
        return redirect(url_for('students'))
    
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('No file uploaded', 'error')
            return redirect(url_for('import_students'))
        
        file = request.files['file']
        if file.filename == '':
            flash('No file selected', 'error')
            return redirect(url_for('import_students'))
        
        if not file.filename.endswith('.csv'):
            flash('Please upload a CSV file', 'error')
            return redirect(url_for('import_students'))
        
        try:
            stream = io.TextIOWrapper(file.stream, encoding='utf-8')
            reader = csv.DictReader(stream)
            imported = 0
            skipped = 0
            
            for row in reader:
                if not row.get('StudentID') or not row.get('Name'):
                    skipped += 1
                    continue
                
                # Check if student already exists
                if Student.query.filter_by(student_id=row['StudentID']).first():
                    skipped += 1
                    continue
                
                # Find or create course
                course_id = None
                if row.get('Course'):
                    course = Course.query.filter(Course.name.ilike(row['Course'])).first()
                    if course:
                        course_id = course.id
                
                # Create student with new fields
                student = Student(
                    student_id=row['StudentID'],
                    name=row['Name'],
                    dob=row.get('DOB', ''),
                    gender=row.get('Gender', ''),
                    contact=row.get('Contact', ''),
                    address=row.get('Address', ''),
                    course_id=course_id,
                    status=row.get('Status', 'active'),
                    enrollment_date=row.get('Enrollment Date', ''),
                    gpa=float(row.get('GPA', 0)) if row.get('GPA') else 0.0,
                    attendance=int(row.get('Attendance %', 0)) if row.get('Attendance %') else 0
                )
                db.session.add(student)
                imported += 1
            
            db.session.commit()
            flash(f'Imported {imported} students (skipped {skipped})', 'success')
            return redirect(url_for('students'))
        except Exception as e:
            flash(f'Import error: {str(e)}', 'error')
            return redirect(url_for('import_students'))
    
    return render_template('import_students.html')


@app.route('/analytics')
@login_required
def analytics():
    # Admin only analytics dashboard
    if current_user.role != 'admin':
        flash('Access denied', 'error')
        return redirect(url_for('dashboard'))
    
    total_students = Student.query.count()
    total_courses = Course.query.count()
    active_students = Student.query.filter_by(status='active').count()
    avg_gpa = db.session.query(db.func.avg(Student.gpa)).scalar() or 0
    avg_attendance = db.session.query(db.func.avg(Student.attendance)).scalar() or 0
    
    # Students by course
    students_by_course = db.session.query(Course.name, db.func.count(Student.id)).join(Student).group_by(Course.id).all()
    
    # Top students by GPA
    top_students = Student.query.order_by(Student.gpa.desc()).limit(5).all()
    
    return render_template('analytics.html', 
                         total_students=total_students,
                         total_courses=total_courses,
                         active_students=active_students,
                         avg_gpa=round(avg_gpa, 2),
                         avg_attendance=round(avg_attendance, 1),
                         students_by_course=students_by_course,
                         top_students=top_students)


@app.route('/subjects')
@login_required
def subjects():
    # Admin and teachers can view subjects
    if current_user.role not in ('admin', 'teacher'):
        flash('Access denied', 'error')
        return redirect(url_for('dashboard'))
    
    subjects = Subject.query.all()
    return render_template('subjects.html', subjects=subjects)


@app.route('/subjects/add', methods=['GET', 'POST'])
@login_required
def add_subject():
    # Only admin can add subjects
    if current_user.role != 'admin':
        flash('Only admins can add subjects', 'error')
        return redirect(url_for('subjects'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        code = request.form.get('code')
        credit_hours = request.form.get('credit_hours')
        description = request.form.get('description')
        
        if not name or not code:
            flash('Subject name and code are required', 'error')
            return redirect(url_for('add_subject'))
        
        if Subject.query.filter_by(name=name).first():
            flash('Subject already exists', 'error')
            return redirect(url_for('add_subject'))
        
        if Subject.query.filter_by(code=code).first():
            flash('Subject code already exists', 'error')
            return redirect(url_for('add_subject'))
        
        try:
            credit_hours = float(credit_hours) if credit_hours else 3.0
        except ValueError:
            credit_hours = 3.0
        
        subject = Subject(name=name, code=code, credit_hours=credit_hours, description=description)
        db.session.add(subject)
        db.session.commit()
        flash(f'Subject {name} added successfully', 'success')
        return redirect(url_for('subjects'))
    
    return render_template('subject_form.html')


@app.route('/subjects/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_subject(id):
    # Only admin can edit subjects
    if current_user.role != 'admin':
        flash('Only admins can edit subjects', 'error')
        return redirect(url_for('subjects'))
    
    subject = Subject.query.get_or_404(id)
    
    if request.method == 'POST':
        subject.name = request.form.get('name')
        subject.code = request.form.get('code')
        try:
            subject.credit_hours = float(request.form.get('credit_hours', 3.0))
        except ValueError:
            subject.credit_hours = 3.0
        subject.description = request.form.get('description')
        db.session.commit()
        flash(f'Subject {subject.name} updated successfully', 'success')
        return redirect(url_for('subjects'))
    
    return render_template('subject_form.html', subject=subject)


@app.route('/subjects/<int:id>/delete', methods=['POST'])
@login_required
def delete_subject(id):
    # Only admin can delete subjects
    if current_user.role != 'admin':
        flash('Only admins can delete subjects', 'error')
        return redirect(url_for('subjects'))
    
    subject = Subject.query.get_or_404(id)
    db.session.delete(subject)
    db.session.commit()
    flash(f'Subject {subject.name} deleted', 'success')
    return redirect(url_for('subjects'))


@app.route('/marks')
@login_required
def marks():
    # Teachers and staff/admin can view marks (staff read-only)
    if current_user.role not in ('teacher', 'admin', 'staff'):
        flash('Access denied', 'error')
        return redirect(url_for('dashboard'))
    
    subjects = Subject.query.all()
    students = Student.query.all()
    marks = StudentMark.query.all()
    
    return render_template('marks.html', subjects=subjects, students=students, marks=marks)


@app.route('/marks/add', methods=['GET', 'POST'])
@login_required
def add_marks():
    # Only teachers can enter marks
    if current_user.role not in ('teacher', 'admin'):
        flash('Only teachers can enter marks', 'error')
        return redirect(url_for('marks'))
    
    if request.method == 'POST':
        student_id = request.form.get('student_id')
        subject_id = request.form.get('subject_id')
        marks_obtained = request.form.get('marks_obtained')
        
        if not student_id or not subject_id or not marks_obtained:
            flash('All fields are required', 'error')
            return redirect(url_for('add_marks'))
        
        try:
            marks_obtained = float(marks_obtained)
        except ValueError:
            flash('Marks must be a valid number', 'error')
            return redirect(url_for('add_marks'))
        
        if marks_obtained < 0 or marks_obtained > 100:
            flash('Marks must be between 0 and 100', 'error')
            return redirect(url_for('add_marks'))
        
        student = Student.query.get(student_id)
        subject = Subject.query.get(subject_id)
        
        if not student or not subject:
            flash('Invalid student or subject', 'error')
            return redirect(url_for('add_marks'))
        
        # Check if marks already exist for this student-subject combination
        existing = StudentMark.query.filter_by(student_id=student_id, subject_id=subject_id).first()
        if existing:
            flash('Marks already exist for this student-subject combination. Please edit instead.', 'error')
            return redirect(url_for('add_marks'))
        
        # Calculate grade and grade points
        grade, grade_point = get_grade_and_points(marks_obtained)
        
        mark = StudentMark(
            student_id=student_id,
            subject_id=subject_id,
            marks_obtained=marks_obtained,
            grade=grade,
            grade_point=grade_point,
            created_at=datetime.now().strftime('%Y-%m-%d')
        )
        db.session.add(mark)
        db.session.commit()
        
        # Recalculate CGPA
        calculate_student_cgpa(student_id)
        
        flash(f'Marks added: {student.name} - {subject.name}: {marks_obtained}/100 ({grade})', 'success')
        return redirect(url_for('marks'))
    
    subjects = Subject.query.all()
    students = Student.query.all()
    return render_template('add_marks.html', subjects=subjects, students=students)


@app.route('/marks/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_marks(id):
    # Only teachers can edit marks
    if current_user.role not in ('teacher', 'admin'):
        flash('Only teachers can edit marks', 'error')
        return redirect(url_for('marks'))
    
    mark = StudentMark.query.get_or_404(id)
    
    if request.method == 'POST':
        marks_obtained = request.form.get('marks_obtained')
        
        try:
            marks_obtained = float(marks_obtained)
        except ValueError:
            flash('Marks must be a valid number', 'error')
            return redirect(url_for('edit_marks', id=id))
        
        if marks_obtained < 0 or marks_obtained > 100:
            flash('Marks must be between 0 and 100', 'error')
            return redirect(url_for('edit_marks', id=id))
        
        # Update marks and recalculate grade
        mark.marks_obtained = marks_obtained
        grade, grade_point = get_grade_and_points(marks_obtained)
        mark.grade = grade
        mark.grade_point = grade_point
        db.session.commit()
        
        # Recalculate CGPA
        calculate_student_cgpa(mark.student_id)
        
        flash(f'Marks updated: {mark.student.name} - {mark.subject.name}: {marks_obtained}/100 ({grade})', 'success')
        return redirect(url_for('marks'))
    
    return render_template('edit_marks.html', mark=mark)


@app.route('/marks/<int:id>/delete', methods=['POST'])
@login_required
def delete_marks(id):
    # Only teachers can delete marks
    if current_user.role not in ('teacher', 'admin'):
        flash('Only teachers can delete marks', 'error')
        return redirect(url_for('marks'))
    
    mark = StudentMark.query.get_or_404(id)
    student_id = mark.student_id
    student_name = mark.student.name
    subject_name = mark.subject.name
    
    db.session.delete(mark)
    db.session.commit()
    
    # Recalculate CGPA
    calculate_student_cgpa(student_id)
    
    flash(f'Marks deleted: {student_name} - {subject_name}', 'success')
    return redirect(url_for('marks'))


@app.route('/student/<int:student_id>/marks')
@login_required
def student_marks(student_id):
    # Teachers and students can view student marks
    if current_user.role not in ('teacher', 'admin'):
        flash('Access denied', 'error')
        return redirect(url_for('dashboard'))
    
    student = Student.query.get_or_404(student_id)
    marks = StudentMark.query.filter_by(student_id=student_id).all()
    
    return render_template('student_marks.html', student=student, marks=marks)


@app.route('/marks/export')
@login_required
def export_marks():
    # Only teachers and admins can export marks
    if current_user.role not in ('teacher', 'admin'):
        flash('Access denied', 'error')
        return redirect(url_for('dashboard'))

    student_id = request.args.get('student_id')

    # Prepare CSV
    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(['StudentID', 'StudentName', 'Course', 'SubjectCode', 'SubjectName', 'CreditHours', 'Marks', 'Grade', 'GradePoint', 'Date', 'StudentCGPA'])

    if student_id:
        marks = StudentMark.query.filter_by(student_id=student_id).all()
    else:
        marks = StudentMark.query.order_by(StudentMark.id).all()

    for m in marks:
        s = m.student
        subj = m.subject
        cw.writerow([
            s.student_id,
            s.name,
            s.course.name if s.course else '',
            subj.code if subj else '',
            subj.name if subj else '',
            subj.credit_hours if subj else '',
            m.marks_obtained,
            m.grade,
            m.grade_point,
            m.created_at or '',
            s.gpa
        ])

    output = io.BytesIO(si.getvalue().encode('utf-8'))
    filename = 'marks.csv'
    if student_id:
        student = Student.query.get(student_id)
        if student:
            filename = f"{student.student_id}_marks.csv"

    return send_file(output, mimetype='text/csv', as_attachment=True, download_name=filename)


@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))


if __name__ == '__main__':
    app.run(debug=True)
