from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

db = SQLAlchemy()


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='teacher')  # admin, teacher, student
    preferred_course = db.Column(db.String(120), nullable=True)


class Course(db.Model):
    __tablename__ = 'courses'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    description = db.Column(db.Text)
    students = db.relationship('Student', backref='course', lazy=True)


class Student(db.Model):
    __tablename__ = 'students'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    dob = db.Column(db.String(20))
    gender = db.Column(db.String(20))
    contact = db.Column(db.String(50))
    address = db.Column(db.Text)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=True)
    status = db.Column(db.String(50), default='active')  # active, inactive, suspended, graduated
    enrollment_date = db.Column(db.String(20))
    gpa = db.Column(db.Float, default=0.0)  # Grade point average (CGPA)
    attendance = db.Column(db.Integer, default=0)  # Attendance percentage
    marks = db.relationship('StudentMark', backref='student', lazy=True, cascade='all, delete-orphan')


class Subject(db.Model):
    __tablename__ = 'subjects'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    code = db.Column(db.String(20), unique=True, nullable=False)
    credit_hours = db.Column(db.Float, default=3.0)  # Credit hours for CGPA calculation
    description = db.Column(db.Text)
    marks = db.relationship('StudentMark', backref='subject', lazy=True, cascade='all, delete-orphan')


class StudentMark(db.Model):
    __tablename__ = 'student_marks'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False)
    marks_obtained = db.Column(db.Float, nullable=False)  # Marks out of 100
    grade = db.Column(db.String(5), nullable=False)  # A, A-, B, B-, C, D, F
    grade_point = db.Column(db.Float, nullable=False)  # 4.0 scale (A=4, B=3, C=2, D=1, F=0)
    created_at = db.Column(db.String(20))  # Date when marks were entered
