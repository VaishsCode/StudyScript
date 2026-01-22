from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = "study_script_secret_key" # Needed for flashing messages

# Database configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///study_script.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- DATABASE MODELS ---
class Assignment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    subject = db.Column(db.String(50))
    due_date = db.Column(db.DateTime, nullable=False)
    completed = db.Column(db.Boolean, default=False)

class Exam(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    subject = db.Column(db.String(50), nullable=False)
    exam_date = db.Column(db.DateTime, nullable=False)

class DailyTask(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    task_name = db.Column(db.String(100), nullable=False)
    is_done = db.Column(db.Boolean, default=False)

# Initialize database
with app.app_context():
    db.create_all()

# --- ROUTES ---

@app.route('/')
def dashboard():
    assignments = Assignment.query.order_by(Assignment.due_date.asc()).all()
    exams = Exam.query.order_by(Exam.exam_date.asc()).all()
    daily_tasks = DailyTask.query.all()
    
    # Bulletproof Progress Calculation (Fixes ZeroDivisionError)
    total = len(daily_tasks)
    done = len([t for t in daily_tasks if t.is_done])
    progress = 0
    if total > 0:
        progress = (done / total) * 100
    
    return render_template('dashboard.html', 
                           assignments=assignments, 
                           exams=exams, 
                           daily_tasks=daily_tasks, 
                           progress=progress,
                           now=datetime.now())

@app.route('/add_assignment', methods=['POST'])
def add_assignment():
    try:
        title = request.form.get('title')
        subject = request.form.get('subject')
        date_str = request.form.get('due_date')
        
        if not title or not date_str:
            return redirect(url_for('dashboard'))

        due_date = datetime.strptime(date_str, '%Y-%m-%dT%H:%M')
        new_asn = Assignment(title=title, subject=subject, due_date=due_date)
        db.session.add(new_asn)
        db.session.commit()
    except Exception as e:
        print(f"Error adding assignment: {e}")
        
    return redirect(url_for('dashboard'))

@app.route('/add_exam', methods=['POST'])
def add_exam():
    try:
        subject = request.form.get('subject')
        date_str = request.form.get('exam_date')
        
        if not subject or not date_str:
            return redirect(url_for('dashboard'))

        exam_date = datetime.strptime(date_str, '%Y-%m-%dT%H:%M')
        new_exam = Exam(subject=subject, exam_date=exam_date)
        db.session.add(new_exam)
        db.session.commit()
    except Exception as e:
        print(f"Error adding exam: {e}")
        
    return redirect(url_for('dashboard'))

@app.route('/add_task', methods=['POST'])
def add_task():
    task_name = request.form.get('task_name')
    if task_name:
        new_task = DailyTask(task_name=task_name)
        db.session.add(new_task)
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/toggle_task/<int:id>')
def toggle_task(id):
    task = DailyTask.query.get(id)
    if task:
        task.is_done = not task.is_done
        db.session.commit()
    return redirect(url_for('dashboard'))

# --- DELETE ROUTES (New Features) ---

@app.route('/delete_assignment/<int:id>')
def delete_assignment(id):
    item = Assignment.query.get(id)
    if item:
        db.session.delete(item)
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/delete_exam/<int:id>')
def delete_exam(id):
    item = Exam.query.get(id)
    if item:
        db.session.delete(item)
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/delete_task/<int:id>')
def delete_task(id):
    item = DailyTask.query.get(id)
    if item:
        db.session.delete(item)
        db.session.commit()
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    app.run(debug=True)