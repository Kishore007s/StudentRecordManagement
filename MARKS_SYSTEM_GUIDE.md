# Subject and Marks Management System - User Guide

## Features Added

### 1. Subject Management (Admin Only)
- **View Subjects**: Navigate to "Subjects" page to see all subjects
- **Add Subject**: Click "+ Add Subject" to create new subjects with:
  - Subject Name (required)
  - Subject Code (required, unique)
  - Credit Hours (for CGPA calculation, default 3.0)
  - Description (optional)
- **Edit Subject**: Modify any subject's details
- **Delete Subject**: Remove subjects (if no marks are associated)

### 2. Marks Management (Teacher/Admin Only)

#### Add Marks
- Navigate to "Marks" → "+ Add Marks"
- Select Student and Subject
- Enter marks out of 100
- System automatically calculates:
  - **Grade**: A, A-, B, B-, C, D, F
  - **Grade Point**: 4.0 scale (A=4.0, B=3.0, C=2.0, D=1.0, F=0.0)
  - **CGPA**: Cumulative GPA for the student

#### Edit/Update Marks
- Teachers can edit existing marks
- CGPA automatically recalculates when marks are updated
- Grade and grade points update instantly

#### Delete Marks
- Teachers can delete marks entries
- CGPA recalculates accordingly

### 3. Student Marks View
- Click on any student's name in the marks list
- View complete marks breakdown with:
  - Subject name and code
  - Credit hours
  - Marks obtained
  - Grade
  - Grade point
  - Weighted points calculation
  - **CGPA calculation formula** displayed with final score

### 4. CGPA Calculation System

#### Formula Used
```
CGPA = Sum of (Grade Point × Credit Hours) / Total Credit Hours
```

#### Grading Scale
- 90-100: A (Grade Point: 4.0)
- 80-89: A- (Grade Point: 3.7)
- 70-79: B (Grade Point: 3.0)
- 60-69: B- (Grade Point: 2.7)
- 50-59: C (Grade Point: 2.0)
- 40-49: D (Grade Point: 1.0)
- Below 40: F (Grade Point: 0.0)

#### Example Calculation
```
Student: John Doe
Subject 1: Math - 85 marks (Grade: A- = 3.7) × 3 credits = 11.1
Subject 2: Physics - 78 marks (Grade: B = 3.0) × 4 credits = 12.0
Subject 3: Chemistry - 92 marks (Grade: A = 4.0) × 3 credits = 12.0

Total Weighted Points = 11.1 + 12.0 + 12.0 = 35.1
Total Credits = 3 + 4 + 3 = 10
CGPA = 35.1 / 10 = 3.51
```

## Role-Based Access

### Admin
- View/Add/Edit/Delete Subjects
- View/Add/Edit/Delete Marks for any student
- View all student marks and CGPA

### Teacher
- View Subjects
- Add/Edit/Delete Marks
- View student marks and CGPA

### Student
- View own marks (if enabled)
- View own CGPA

## Database Schema

### Subject Table
- `id`: Primary key
- `name`: Subject name (unique)
- `code`: Subject code (unique)
- `credit_hours`: Credit hours for CGPA (default: 3.0)
- `description`: Optional description

### StudentMark Table
- `id`: Primary key
- `student_id`: Foreign key to Student
- `subject_id`: Foreign key to Subject
- `marks_obtained`: Marks out of 100
- `grade`: Letter grade (A, A-, B, B-, C, D, F)
- `grade_point`: Grade point on 4.0 scale
- `created_at`: Date when marks were entered

### Student Table (Updated)
- `gpa`: Now stores the calculated CGPA

## Workflow Example

1. **Admin creates subjects**:
   - Math (Code: MAT, 3 credits)
   - Physics (Code: PHY, 4 credits)
   - Chemistry (Code: CHE, 3 credits)

2. **Teacher enters marks**:
   - John Doe: Math 85, Physics 78, Chemistry 92

3. **System calculates**:
   - Grades and grade points automatically
   - CGPA based on credit-weighted average

4. **View student profile**:
   - Click student name in marks list
   - See all subjects, marks, grades, and CGPA

## Navigation

Add these to your navigation:
- **Subjects** link: `/subjects` (Admins & Teachers)
- **Marks** link: `/marks` (Admins & Teachers only)
- Student marks: Click student name from marks page

## API Routes Reference

### Subject Routes
- `GET /subjects` - View all subjects
- `GET /subjects/add` - Add subject form
- `POST /subjects/add` - Save new subject
- `GET /subjects/<id>/edit` - Edit subject form
- `POST /subjects/<id>/edit` - Save edited subject
- `POST /subjects/<id>/delete` - Delete subject

### Marks Routes
- `GET /marks` - View all marks
- `GET /marks/add` - Add marks form
- `POST /marks/add` - Save new marks
- `GET /marks/<id>/edit` - Edit marks form
- `POST /marks/<id>/edit` - Save edited marks
- `POST /marks/<id>/delete` - Delete marks
- `GET /student/<student_id>/marks` - View student's all marks with CGPA

## Tips

1. **Credit Hours Matter**: Subjects with more credit hours have more impact on CGPA
2. **Recalculation**: CGPA is recalculated every time marks are added, edited, or deleted
3. **Unique Subjects**: Each subject is stored once; multiple students can have marks in same subject
4. **Data Integrity**: Only teachers/admins can manage marks; students can only view their own

