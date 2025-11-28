from flask import Flask, render_template, request, redirect, session, url_for
from user_auth import UserAuth
from student_records import StudentRecords

app = Flask(__name__)
app.secret_key = 'your_secret_key'  # Change this in production!

auth = UserAuth()
records = StudentRecords()

@app.route('/')
def home():
    if 'username' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if not username or not password:
            return render_template('login.html', error='Please enter username and password')
        if auth.login(username, password):
            session['username'] = username
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error='Invalid credentials')
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))
    students = records.get_all_students()
    return render_template('dashboard.html', username=session['username'], students=students)

@app.route('/add_student', methods=['POST'])
def add_student():
    if 'username' not in session:
        return redirect(url_for('login'))
    student_id = request.form.get('id')
    name = request.form.get('name')
    age = request.form.get('age')
    grade = request.form.get('grade')
    if not student_id or not name or not age or not grade:
        return redirect(url_for('dashboard'))  # Or show an error
    # Optional: Convert age and grade to int if needed
    try:
        age = int(age)
        grade = int(grade)
    except ValueError:
        return redirect(url_for('dashboard'))  # Or show an error
    # Optional: Check for duplicate student IDs
    if records.get_student_by_id(student_id):
        return redirect(url_for('dashboard'))  # Or show an error
    student = {
        'id': student_id,
        'name': name,
        'age': age,
        'grade': grade
    }
    records.add_student(student)
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)