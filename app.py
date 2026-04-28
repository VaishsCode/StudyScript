from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = "study_script_secure_key_123" # Required for sessions

# Database configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///study_script.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- LOGIN MANAGER SETUP ---
login_manager = LoginManager()
login_manager.login_view = 'login' # Redirects to /login if user isn't logged in
login_manager.init_app(app)

# --- DATABASE MODELS ---

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    # --- ADD THIS NEW LINE ---
    is_admin = db.Column(db.Boolean, default=False)
    # Relationship: One user has many assignments, exams, and tasks
    assignments = db.relationship('Assignment', backref='owner', lazy=True, cascade="all, delete-orphan")
    exams = db.relationship('Exam', backref='owner', lazy=True, cascade="all, delete-orphan")
    tasks = db.relationship('DailyTask', backref='owner', lazy=True, cascade="all, delete-orphan")

class Assignment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    subject = db.Column(db.String(50))
    due_date = db.Column(db.DateTime, nullable=False)
    completed = db.Column(db.Boolean, default=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

class Exam(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    subject = db.Column(db.String(50), nullable=False)
    exam_date = db.Column(db.DateTime, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

class DailyTask(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    task_name = db.Column(db.String(100), nullable=False)
    is_done = db.Column(db.Boolean, default=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Initialize database
with app.app_context():
    db.create_all()

# --- AUTH ROUTES ---
from functools import wraps
from flask import abort

# --- ADMIN DECORATOR ---
# This ensures only admins can access these specific routes
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_admin:
            flash('Access Denied: Admin privileges required.', 'danger')
            return redirect(url_for('dashboard')) # Redirects normal students back home
        return f(*args, **kwargs)
    return decorated_function


# --- ADMIN DASHBOARD ROUTE ---
@app.route('/admin')
@login_required
@admin_required
def admin_dashboard():
    # Fetch all users for the management table
    users = User.query.all()
    total_users = len(users)
    
    # Calculate total assignments across the whole platform for stats
    total_assignments = Assignment.query.count()
    
    return render_template('admin_dashboard.html', 
                           users=users, 
                           total_users=total_users, 
                           total_assignments=total_assignments)


# --- DELETE USER ROUTE ---
@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def delete_user(user_id):
    # Prevent admins from accidentally deleting themselves
    if user_id == current_user.id:
        flash("You cannot delete your own admin account!", "danger")
        return redirect(url_for('admin_dashboard'))

    user_to_delete = User.query.get_or_404(user_id)
    
    # Manually delete their assignments and exams to prevent database errors
    Assignment.query.filter_by(user_id=user_id).delete()
    Exam.query.filter_by(user_id=user_id).delete()
    
    # Finally, delete the user
    db.session.delete(user_to_delete)
    db.session.commit()
    
    flash(f"User {user_to_delete.username} has been permanently deleted.", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user_exists = User.query.filter_by(username=username).first()
        if user_exists:
            flash('Username already exists!', 'error')
            return redirect(url_for('signup'))
        
        # Hash the password for security
        hashed_pw = generate_password_hash(password, method='pbkdf2:sha256')
        new_user = User(username=username, password=hashed_pw)
        db.session.add(new_user)
        db.session.commit()
        
        flash('Account created! Please log in.', 'success')
        return redirect(url_for('login'))
        
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid login details', 'error')
            
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# --- PROTECTED ROUTES ---

@app.route('/')
@login_required
def dashboard():
    # Only fetch items belonging to the current user
    assignments = Assignment.query.filter_by(user_id=current_user.id).order_by(Assignment.due_date.asc()).all()
    exams = Exam.query.filter_by(user_id=current_user.id).order_by(Exam.exam_date.asc()).all()
    daily_tasks = DailyTask.query.filter_by(user_id=current_user.id).all()
    
    total = len(daily_tasks)
    done = len([t for t in daily_tasks if t.is_done])
    progress = (done / total * 100) if total > 0 else 0
    
    return render_template('dashboard.html', 
                           assignments=assignments, 
                           exams=exams, 
                           daily_tasks=daily_tasks, 
                           progress=progress,
                           now=datetime.now())

@app.route('/add_assignment', methods=['POST'])
@login_required
def add_assignment():
    title = request.form.get('title')
    subject = request.form.get('subject')
    date_str = request.form.get('due_date')
    if title and date_str:
        due_date = datetime.strptime(date_str, '%Y-%m-%dT%H:%M')
        new_asn = Assignment(title=title, subject=subject, due_date=due_date, user_id=current_user.id)
        db.session.add(new_asn)
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/add_exam', methods=['POST'])
@login_required
def add_exam():
    subject = request.form.get('subject')
    date_str = request.form.get('exam_date')
    if subject and date_str:
        exam_date = datetime.strptime(date_str, '%Y-%m-%dT%H:%M')
        new_exam = Exam(subject=subject, exam_date=exam_date, user_id=current_user.id)
        db.session.add(new_exam)
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/add_task', methods=['POST'])
@login_required
def add_task():
    task_name = request.form.get('task_name')
    if task_name:
        new_task = DailyTask(task_name=task_name, user_id=current_user.id)
        db.session.add(new_task)
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/toggle_task/<int:id>')
@login_required
def toggle_task(id):
    task = DailyTask.query.get(id)
    # Ensure the task belongs to the user
    if task and task.user_id == current_user.id:
        task.is_done = not task.is_done
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/delete_assignment/<int:id>')
@login_required
def delete_assignment(id):
    item = Assignment.query.get(id)
    if item and item.user_id == current_user.id:
        db.session.delete(item)
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/delete_exam/<int:id>')
@login_required
def delete_exam(id):
    item = Exam.query.get(id)
    if item and item.user_id == current_user.id:
        db.session.delete(item)
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/delete_task/<int:id>')
@login_required
def delete_task(id):
    item = DailyTask.query.get(id)
    if item and item.user_id == current_user.id:
        db.session.delete(item)
        db.session.commit()
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    app.run(debug=True)