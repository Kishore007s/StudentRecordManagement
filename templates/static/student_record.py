# student_records.py
class StudentRecords:
    def __init__(self):
        self.records = []

    def add_student(self, student):
        self.records.append(student)

    def get_all_students(self):
        return self.records

    def find_student_by_id(self, student_id):
        for student in self.records:
            if student['id'] == student_id:
                return student
        return None
