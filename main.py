from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import csv
from flask import Response

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///school.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'schoolprofiling2024'

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

@app.route('/export-csv')
@login_required
def export_csv():
    if not isinstance(current_user, Admin):
        return redirect(url_for('employee_self'))

    employees = Employee.query.all()

    def generate():
        yield "Employee ID,Name,Position,Department,Status\n"

        for e in employees:
            yield f"{e.employee_id},{e.first_name} {e.last_name},{e.position},{e.department},{e.employment_status}\n"

    return Response(generate(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment;filename=employees.csv"})

# =========================
# MODELS
# =========================
class Admin(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(200))
    role = db.Column(db.String(10), default='admin')

    def get_id(self):
        return f'admin_{self.id}'


class Employee(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)

    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    middle_name = db.Column(db.String(100))

    birthdate = db.Column(db.String(20))
    gender = db.Column(db.String(10))
    contact_number = db.Column(db.String(20))
    email = db.Column(db.String(100))
    address = db.Column(db.String(200))

    employee_id = db.Column(db.String(50), unique=True)

    position = db.Column(db.String(100))
    department = db.Column(db.String(100))
    employment_status = db.Column(db.String(50))
    date_hired = db.Column(db.String(20))

    highest_education = db.Column(db.String(50))
    degree = db.Column(db.String(100))
    major = db.Column(db.String(100))
    school = db.Column(db.String(150))
    year_graduated = db.Column(db.String(10))

    non_ed_units_date = db.Column(db.String(100))
    non_ed_units_count = db.Column(db.String(100))

    certifications = db.Column(db.String(300))
    trainings = db.Column(db.String(300))
    eligibility = db.Column(db.String(200))

    password = db.Column(db.String(200))
    must_change_password = db.Column(db.Boolean, default=True)

    def get_id(self):
        return f'employee_{self.id}'

class ActivityLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_type = db.Column(db.String(20))
    user_id = db.Column(db.String(50))
    action = db.Column(db.String(200))
    timestamp = db.Column(db.DateTime, default=db.func.current_timestamp())
# =========================
# LOGIN MANAGER
# =========================
@login_manager.user_loader
def load_user(user_id):
    if user_id.startswith('admin_'):
        return Admin.query.get(int(user_id.split('_')[1]))

    if user_id.startswith('employee_'):
        return Employee.query.get(int(user_id.split('_')[1]))

    return None
def log_action(user_type, user_id, action):
    log = ActivityLog(
        user_type=user_type,
        user_id=user_id,
        action=action
    )
    db.session.add(log)
    db.session.commit()
# =========================
# AUTH ROUTES
# =========================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        role = request.form.get('role')

        if role == 'admin':
            admin = Admin.query.filter_by(username=username).first()

            if admin and check_password_hash(admin.password, password):
                login_user(admin)
                return redirect(url_for('dashboard'))

            flash('Invalid admin credentials.')

        elif role == 'employee':
            emp = Employee.query.filter_by(employee_id=username).first()

            if emp and check_password_hash(emp.password, password):
                login_user(emp)

                if emp.must_change_password:
                    return redirect(url_for('change_password'))

                return redirect(url_for('employee_self'))

            flash('Invalid Employee ID or password.')

    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


# =========================
# EMPLOYEE SELF VIEW
# =========================
@app.route('/my-profile')
@login_required
def employee_self():
    if isinstance(current_user, Admin):
        return redirect(url_for('dashboard'))

    return render_template(
        'view_employee.html',
        emp=current_user,
        is_self=True
    )


# =========================
# ADMIN DASHBOARD
# =========================
@app.route('/')
@login_required
def dashboard():
    if not isinstance(current_user, Admin):
        return redirect(url_for('employee_self'))

    position = request.args.get('position', '')
    department = request.args.get('department', '')
    status = request.args.get('status', '')
    education = request.args.get('education', '')

    query = Employee.query

    if position:
        query = query.filter_by(position=position)

    if department:
        query = query.filter(Employee.department.contains(department))

    if status:
        query = query.filter_by(employment_status=status)

    if education:
        query = query.filter_by(highest_education=education)

    filtered = query.all()

    total = Employee.query.count()
    teachers = Employee.query.filter_by(position='Teacher').count()
    with_masters = Employee.query.filter_by(highest_education="Master's Degree").count()
    with_doctorate = Employee.query.filter_by(highest_education='Doctorate').count()
    with_bachelor = Employee.query.filter_by(highest_education="Bachelor's Degree").count()

    positions = db.session.query(Employee.position).distinct().all()
    departments = db.session.query(Employee.department).distinct().all()

    return render_template(
        'dashboard.html',
        total=total,
        teachers=teachers,
        with_masters=with_masters,
        with_doctorate=with_doctorate,
        with_bachelor=with_bachelor,
        filtered=filtered,
        positions=[p[0] for p in positions if p[0]],
        departments=[d[0] for d in departments if d[0]],
        selected_position=position,
        selected_department=department,
        selected_status=status,
        selected_education=education
    )


# =========================
# EMPLOYEE LIST
# =========================
@app.route('/employees')
@login_required
def employees():
    if not isinstance(current_user, Admin):
        return redirect(url_for('employee_self'))

    search = request.args.get('search', '')

    if search:
        results = Employee.query.filter(
            (Employee.first_name.contains(search)) |
            (Employee.last_name.contains(search)) |
            (Employee.position.contains(search)) |
            (Employee.department.contains(search))
        ).all()
    else:
        results = Employee.query.all()

    return render_template(
        'employees.html',
        employees=results,
        search=search
    )


# =========================
# ADD EMPLOYEE
# =========================
@app.route('/add', methods=['GET', 'POST'])
@login_required
def add_employee():
    if not isinstance(current_user, Admin):
        return redirect(url_for('employee_self'))

    if request.method == 'POST':
        default_password = '1234567890'

        emp = Employee(
            first_name=request.form.get('first_name', ''),
            last_name=request.form.get('last_name', ''),
            middle_name=request.form.get('middle_name', ''),
            birthdate=request.form.get('birthdate', ''),
            gender=request.form.get('gender', ''),
            contact_number=request.form.get('contact_number', ''),
            email=request.form.get('email', ''),
            address=request.form.get('address', ''),
            employee_id=request.form.get('employee_id', ''),
            position=request.form.get('position', ''),
            department=request.form.get('department', ''),
            employment_status=request.form.get('employment_status', ''),
            date_hired=request.form.get('date_hired', ''),
            highest_education=request.form.get('highest_education', ''),
            degree=request.form.get('degree', ''),
            major=request.form.get('major', ''),
            school=request.form.get('school', ''),
            year_graduated=request.form.get('year_graduated', ''),
            non_ed_units_date=request.form.get('non_ed_units_date', ''),
            non_ed_units_count=request.form.get('non_ed_units_count', ''),
            certifications=request.form.get('certifications', ''),
            trainings=request.form.get('trainings', ''),
            eligibility=request.form.get('eligibility', ''),
            password=generate_password_hash(default_password),
            must_change_password=True
        )

        db.session.add(emp)
        db.session.commit()


        return redirect(url_for('employees'))

    return render_template('add_employee.html')


# =========================
# RESET PASSWORD (SELECTED EMPLOYEE ONLY - ADMIN)
# =========================
@app.route('/reset-employee-password/<int:id>')
@login_required
def reset_employee_password(id):
    if not isinstance(current_user, Admin):
        return redirect(url_for('employee_self'))

    emp = Employee.query.get_or_404(id)
    emp.password = generate_password_hash('1234567890')
    emp.must_change_password = True

    db.session.commit()
    flash('Employee password reset to default (1234567890).')

    return redirect(url_for('employees'))


# =========================
# VIEW EMPLOYEE
# =========================
@app.route('/employee/<int:id>')
@login_required
def view_employee(id):
    if not isinstance(current_user, Admin):
        return redirect(url_for('employee_self'))

    emp = Employee.query.get_or_404(id)

    return render_template(
        'view_employee.html',
        emp=emp,
        is_self=False
    )


# =========================
# EDIT EMPLOYEE
# =========================
@app.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_employee(id):
    emp = Employee.query.get_or_404(id)

    if not isinstance(current_user, Admin) and current_user.id != emp.id:
        return redirect(url_for('employee_self'))

    if request.method == 'POST':

        if not isinstance(current_user, Admin):
            attempted_employee_id = request.form.get('employee_id')
            if attempted_employee_id != emp.employee_id:
                flash('You cannot change your Employee ID.')
                return redirect(url_for('edit_employee', id=emp.id))

        emp.first_name = request.form.get('first_name', '')
        emp.last_name = request.form.get('last_name', '')
        emp.middle_name = request.form.get('middle_name', '')
        emp.birthdate = request.form.get('birthdate', '')
        emp.gender = request.form.get('gender', '')
        emp.contact_number = request.form.get('contact_number', '')
        emp.email = request.form.get('email', '')
        emp.address = request.form.get('address', '')

        if isinstance(current_user, Admin):
            emp.employee_id = request.form.get('employee_id', '')

        emp.position = request.form.get('position', '')
        emp.department = request.form.get('department', '')
        emp.employment_status = request.form.get('employment_status', '')
        emp.date_hired = request.form.get('date_hired', '')
        emp.highest_education = request.form.get('highest_education', '')
        emp.degree = request.form.get('degree', '')
        emp.major = request.form.get('major', '')
        emp.school = request.form.get('school', '')
        emp.year_graduated = request.form.get('year_graduated', '')
        emp.non_ed_units_date = request.form.get('non_ed_units_date', '')
        emp.non_ed_units_count = request.form.get('non_ed_units_count', '')
        emp.certifications = request.form.get('certifications', '')
        emp.trainings = request.form.get('trainings', '')
        emp.eligibility = request.form.get('eligibility', '')

        new_password = request.form.get('new_password')
        if new_password:
            emp.password = generate_password_hash(new_password)

        db.session.commit()

        if isinstance(current_user, Admin):
            return redirect(url_for('view_employee', id=emp.id))

        return redirect(url_for('employee_self'))

    return render_template('edit_employee.html', emp=emp)


# =========================
# DELETE EMPLOYEE
# =========================
@app.route('/delete/<int:id>')
@login_required
def delete_employee(id):
    if not isinstance(current_user, Admin):
        return redirect(url_for('employee_self'))

    emp = Employee.query.get_or_404(id)

    db.session.delete(emp)
    db.session.commit()

    return redirect(url_for('employees'))


# =========================
# EMPLOYEE CHANGE PASSWORD
# =========================
@app.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    if isinstance(current_user, Admin):
        return redirect(url_for('admin_change_password'))

    if request.method == 'POST':
        new_password = request.form.get('new_password')
        current_user.password = generate_password_hash(new_password)
        current_user.must_change_password = False

        db.session.commit()
        flash('Password updated successfully.')

        return redirect(url_for('employee_self'))

    return render_template('change_password.html')


# =========================
# ADMIN CHANGE PASSWORD
# =========================
@app.route('/admin/change-password', methods=['GET', 'POST'])
@login_required
def admin_change_password():
    if not isinstance(current_user, Admin):
        return redirect(url_for('employee_self'))

    if request.method == 'POST':
        new_password = request.form.get('new_password')
        current_user.password = generate_password_hash(new_password)

        db.session.commit()
        flash('Admin password updated successfully.')

        return redirect(url_for('dashboard'))

    return render_template('admin_change_password.html')


# =========================
# APP START
# =========================
if __name__ == '__main__':
    with app.app_context():
        db.create_all()

        if not Admin.query.filter_by(username='admin').first():
            admin = Admin(
                username='admin',
                password=generate_password_hash('admin123'),
                role='admin'
            )
            db.session.add(admin)
            db.session.commit()

    app.run(debug=True)