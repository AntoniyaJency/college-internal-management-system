from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import os

app = Flask(__name__)

# Database Configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://username:password@localhost/college_management'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JWT_SECRET_KEY'] = 'your-secret-key-change-in-production'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=24)

db = SQLAlchemy(app)
jwt = JWTManager(app)

# Database Models
class College(db.Model):
    __tablename__ = 'colleges'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    code = db.Column(db.String(50), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    users = db.relationship('User', backref='college', lazy=True)
    rules = db.relationship('CollegeRule', backref='college', lazy=True)
    subjects = db.relationship('Subject', backref='college', lazy=True)

class CollegeRule(db.Model):
    __tablename__ = 'college_rules'
    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)
    num_internal_exams = db.Column(db.Integer, nullable=False, default=2)
    max_marks_per_internal = db.Column(db.Integer, nullable=False, default=50)
    attendance_eligibility_percentage = db.Column(db.Numeric(5,2), nullable=False, default=75.00)
    calculation_method = db.Column(db.String(20), nullable=False, default='average')  # 'average' or 'best_of'
    academic_year = db.Column(db.String(20), nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'super_admin', 'college_admin', 'staff', 'student'
    name = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    student = db.relationship('Student', backref='user', uselist=False)

class Student(db.Model):
    __tablename__ = 'students'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    roll_number = db.Column(db.String(50), nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    department = db.Column(db.String(100), nullable=False)
    
    internal_marks = db.relationship('InternalMark', backref='student', lazy=True)
    attendance_records = db.relationship('Attendance', backref='student', lazy=True)
    eligibility_results = db.relationship('EligibilityResult', backref='student', lazy=True)

class Subject(db.Model):
    __tablename__ = 'subjects'
    id = db.Column(db.Integer, primary_key=True)
    college_id = db.Column(db.Integer, db.ForeignKey('colleges.id'), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    code = db.Column(db.String(50), nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    department = db.Column(db.String(100), nullable=False)
    
    internal_marks = db.relationship('InternalMark', backref='subject', lazy=True)
    attendance_records = db.relationship('Attendance', backref='subject', lazy=True)
    eligibility_results = db.relationship('EligibilityResult', backref='subject', lazy=True)

class InternalMark(db.Model):
    __tablename__ = 'internal_marks'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False)
    exam_number = db.Column(db.Integer, nullable=False)  # 1, 2, or 3
    marks_obtained = db.Column(db.Integer, nullable=False)
    max_marks = db.Column(db.Integer, nullable=False)
    entered_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    entered_at = db.Column(db.DateTime, default=datetime.utcnow)

class Attendance(db.Model):
    __tablename__ = 'attendance'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False)
    attendance_percentage = db.Column(db.Numeric(5,2), nullable=False)
    total_classes = db.Column(db.Integer, nullable=False)
    classes_attended = db.Column(db.Integer, nullable=False)
    entered_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    entered_at = db.Column(db.DateTime, default=datetime.utcnow)

class EligibilityResult(db.Model):
    __tablename__ = 'eligibility_results'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False)
    total_internal_marks = db.Column(db.Integer, nullable=False)
    attendance_percentage = db.Column(db.Numeric(5,2), nullable=False)
    is_eligible = db.Column(db.Boolean, nullable=False)
    calculation_method = db.Column(db.String(20), nullable=False)
    calculated_at = db.Column(db.DateTime, default=datetime.utcnow)

# Authentication Routes
@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')
    
    user = User.query.filter_by(email=email, is_active=True).first()
    
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({'error': 'Invalid credentials'}), 401
    
    access_token = create_access_token(identity=user.id)
    return jsonify({
        'access_token': access_token,
        'user': {
            'id': user.id,
            'name': user.name,
            'email': user.email,
            'role': user.role,
            'college_id': user.college_id
        }
    })

# Rule Configuration Routes
@app.route('/api/college-rules', methods=['GET'])
@jwt_required()
def get_college_rules():
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    if user.role not in ['college_admin', 'super_admin']:
        return jsonify({'error': 'Unauthorized'}), 403
    
    rules = CollegeRule.query.filter_by(college_id=user.college_id).all()
    return jsonify([{
        'id': rule.id,
        'num_internal_exams': rule.num_internal_exams,
        'max_marks_per_internal': rule.max_marks_per_internal,
        'attendance_eligibility_percentage': float(rule.attendance_eligibility_percentage),
        'calculation_method': rule.calculation_method,
        'academic_year': rule.academic_year,
        'updated_at': rule.updated_at.isoformat()
    } for rule in rules])

@app.route('/api/college-rules', methods=['POST'])
@jwt_required()
def create_or_update_college_rules():
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    if user.role not in ['college_admin', 'super_admin']:
        return jsonify({'error': 'Unauthorized'}), 403
    
    data = request.get_json()
    academic_year = data.get('academic_year')
    
    # Check if rules already exist for this academic year
    existing_rule = CollegeRule.query.filter_by(
        college_id=user.college_id, 
        academic_year=academic_year
    ).first()
    
    if existing_rule:
        # Update existing rule
        existing_rule.num_internal_exams = data.get('num_internal_exams', 2)
        existing_rule.max_marks_per_internal = data.get('max_marks_per_internal', 50)
        existing_rule.attendance_eligibility_percentage = data.get('attendance_eligibility_percentage', 75.00)
        existing_rule.calculation_method = data.get('calculation_method', 'average')
        existing_rule.updated_at = datetime.utcnow()
        db.session.commit()
        rule = existing_rule
    else:
        # Create new rule
        rule = CollegeRule(
            college_id=user.college_id,
            num_internal_exams=data.get('num_internal_exams', 2),
            max_marks_per_internal=data.get('max_marks_per_internal', 50),
            attendance_eligibility_percentage=data.get('attendance_eligibility_percentage', 75.00),
            calculation_method=data.get('calculation_method', 'average'),
            academic_year=academic_year
        )
        db.session.add(rule)
        db.session.commit()
    
    return jsonify({
        'id': rule.id,
        'message': 'Rules saved successfully',
        'rules': {
            'num_internal_exams': rule.num_internal_exams,
            'max_marks_per_internal': rule.max_marks_per_internal,
            'attendance_eligibility_percentage': float(rule.attendance_eligibility_percentage),
            'calculation_method': rule.calculation_method,
            'academic_year': rule.academic_year
        }
    })

# Marks Entry Routes
@app.route('/api/marks', methods=['POST'])
@jwt_required()
def enter_marks():
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    if user.role not in ['staff', 'college_admin']:
        return jsonify({'error': 'Unauthorized'}), 403
    
    data = request.get_json()
    student_roll = data.get('roll_number')
    subject_code = data.get('subject_code')
    exam_number = data.get('exam_number')
    marks_obtained = data.get('marks_obtained')
    
    # Find student and subject
    student = Student.query.join(User).filter(
        Student.roll_number == student_roll,
        User.college_id == user.college_id
    ).first()
    
    subject = Subject.query.filter_by(
        code=subject_code,
        college_id=user.college_id
    ).first()
    
    if not student or not subject:
        return jsonify({'error': 'Student or subject not found'}), 404
    
    # Check if marks already exist
    existing_marks = InternalMark.query.filter_by(
        student_id=student.id,
        subject_id=subject.id,
        exam_number=exam_number
    ).first()
    
    if existing_marks:
        existing_marks.marks_obtained = marks_obtained
        existing_marks.entered_by = current_user_id
        existing_marks.entered_at = datetime.utcnow()
        db.session.commit()
        return jsonify({'message': 'Marks updated successfully'})
    else:
        new_marks = InternalMark(
            student_id=student.id,
            subject_id=subject.id,
            exam_number=exam_number,
            marks_obtained=marks_obtained,
            max_marks=50,  # This should come from college rules
            entered_by=current_user_id
        )
        db.session.add(new_marks)
        db.session.commit()
        return jsonify({'message': 'Marks entered successfully'})

@app.route('/api/attendance', methods=['POST'])
@jwt_required()
def enter_attendance():
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    if user.role not in ['staff', 'college_admin']:
        return jsonify({'error': 'Unauthorized'}), 403
    
    data = request.get_json()
    student_roll = data.get('roll_number')
    subject_code = data.get('subject_code')
    attendance_percentage = data.get('attendance_percentage')
    total_classes = data.get('total_classes')
    classes_attended = data.get('classes_attended')
    
    # Find student and subject
    student = Student.query.join(User).filter(
        Student.roll_number == student_roll,
        User.college_id == user.college_id
    ).first()
    
    subject = Subject.query.filter_by(
        code=subject_code,
        college_id=user.college_id
    ).first()
    
    if not student or not subject:
        return jsonify({'error': 'Student or subject not found'}), 404
    
    # Check if attendance already exists
    existing_attendance = Attendance.query.filter_by(
        student_id=student.id,
        subject_id=subject.id
    ).first()
    
    if existing_attendance:
        existing_attendance.attendance_percentage = attendance_percentage
        existing_attendance.total_classes = total_classes
        existing_attendance.classes_attended = classes_attended
        existing_attendance.entered_by = current_user_id
        existing_attendance.entered_at = datetime.utcnow()
        db.session.commit()
        return jsonify({'message': 'Attendance updated successfully'})
    else:
        new_attendance = Attendance(
            student_id=student.id,
            subject_id=subject.id,
            attendance_percentage=attendance_percentage,
            total_classes=total_classes,
            classes_attended=classes_attended,
            entered_by=current_user_id
        )
        db.session.add(new_attendance)
        db.session.commit()
        return jsonify({'message': 'Attendance entered successfully'})

# Eligibility Calculation Routes
@app.route('/api/eligibility/calculate/<student_roll>/<subject_code>', methods=['POST'])
@jwt_required()
def calculate_eligibility(student_roll, subject_code):
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    if user.role not in ['staff', 'college_admin', 'student']:
        return jsonify({'error': 'Unauthorized'}), 403
    
    # Find student and subject
    student = Student.query.join(User).filter(
        Student.roll_number == student_roll,
        User.college_id == user.college_id
    ).first()
    
    subject = Subject.query.filter_by(
        code=subject_code,
        college_id=user.college_id
    ).first()
    
    if not student or not subject:
        return jsonify({'error': 'Student or subject not found'}), 404
    
    # Get college rules
    rules = CollegeRule.query.filter_by(college_id=user.college_id).order_by(CollegeRule.updated_at.desc()).first()
    if not rules:
        return jsonify({'error': 'College rules not configured'}), 400
    
    # Get internal marks
    marks = InternalMark.query.filter_by(
        student_id=student.id,
        subject_id=subject.id
    ).all()
    
    # Get attendance
    attendance = Attendance.query.filter_by(
        student_id=student.id,
        subject_id=subject.id
    ).first()
    
    if not marks or not attendance:
        return jsonify({'error': 'Marks or attendance data missing'}), 400
    
    # Calculate total internal marks based on method
    if rules.calculation_method == 'average':
        total_marks = sum(m.marks_obtained for m in marks) // len(marks)
    elif rules.calculation_method == 'best_of':
        # Get best N marks where N = num_internal_exams
        sorted_marks = sorted([m.marks_obtained for m in marks], reverse=True)
        total_marks = sum(sorted_marks[:rules.num_internal_exams]) // rules.num_internal_exams
    else:
        total_marks = sum(m.marks_obtained for m in marks) // len(marks)
    
    # Check eligibility
    attendance_eligible = attendance.attendance_percentage >= rules.attendance_eligibility_percentage
    is_eligible = attendance_eligible  # Simple logic for now
    
    # Save or update eligibility result
    existing_result = EligibilityResult.query.filter_by(
        student_id=student.id,
        subject_id=subject.id
    ).first()
    
    if existing_result:
        existing_result.total_internal_marks = total_marks
        existing_result.attendance_percentage = attendance.attendance_percentage
        existing_result.is_eligible = is_eligible
        existing_result.calculation_method = rules.calculation_method
        existing_result.calculated_at = datetime.utcnow()
        db.session.commit()
        result = existing_result
    else:
        result = EligibilityResult(
            student_id=student.id,
            subject_id=subject.id,
            total_internal_marks=total_marks,
            attendance_percentage=attendance.attendance_percentage,
            is_eligible=is_eligible,
            calculation_method=rules.calculation_method
        )
        db.session.add(result)
        db.session.commit()
    
    return jsonify({
        'student_roll': student_roll,
        'subject_code': subject_code,
        'total_internal_marks': total_marks,
        'attendance_percentage': float(attendance.attendance_percentage),
        'is_eligible': is_eligible,
        'calculation_method': rules.calculation_method,
        'college_rules': {
            'attendance_required': float(rules.attendance_eligibility_percentage),
            'num_internal_exams': rules.num_internal_exams
        }
    })

@app.route('/api/student/marks', methods=['GET'])
@jwt_required()
def get_student_marks():
    current_user_id = get_jwt_identity()
    user = User.query.get(current_user_id)
    
    if user.role != 'student':
        return jsonify({'error': 'Unauthorized'}), 403
    
    student = Student.query.filter_by(user_id=current_user_id).first()
    if not student:
        return jsonify({'error': 'Student profile not found'}), 404
    
    # Get all marks for the student
    marks = InternalMark.query.filter_by(student_id=student.id).all()
    attendance = Attendance.query.filter_by(student_id=student.id).all()
    eligibility = EligibilityResult.query.filter_by(student_id=student.id).all()
    
    return jsonify({
        'student_info': {
            'roll_number': student.roll_number,
            'semester': student.semester,
            'department': student.department
        },
        'marks': [{
            'subject_code': mark.subject.code,
            'subject_name': mark.subject.name,
            'exam_number': mark.exam_number,
            'marks_obtained': mark.marks_obtained,
            'max_marks': mark.max_marks,
            'entered_at': mark.entered_at.isoformat()
        } for mark in marks],
        'attendance': [{
            'subject_code': att.subject.code,
            'subject_name': att.subject.name,
            'attendance_percentage': float(att.attendance_percentage),
            'total_classes': att.total_classes,
            'classes_attended': att.classes_attended
        } for att in attendance],
        'eligibility': [{
            'subject_code': elig.subject.code,
            'subject_name': elig.subject.name,
            'total_internal_marks': elig.total_internal_marks,
            'attendance_percentage': float(elig.attendance_percentage),
            'is_eligible': elig.is_eligible,
            'calculated_at': elig.calculated_at.isoformat()
        } for elig in eligibility]
    })

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
