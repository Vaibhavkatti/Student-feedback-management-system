from flask import Flask, render_template, redirect, url_for, request, flash, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import csv, io
from flask_migrate import Migrate
from sqlalchemy import func

# Import forms and models
from forms import RegisterForm, LoginForm, FeedbackForm
from models import db, User, Faculty, Subject, Feedback

# -------------------- APP CONFIG --------------------
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:Vaibhav%40217197@localhost/feedback_system'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
migrate = Migrate(app, db)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@app.context_processor
def inject_current_year():
    return {'current_year': datetime.utcnow().year}


# -------------------- HOME --------------------
@app.route('/')
def home():
    return render_template('home.html')


# -------------------- REGISTER --------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data).first():
            flash('Email already registered. Please login.', 'warning')
            return redirect(url_for('login'))
        hashed_pw = generate_password_hash(form.password.data)
        user = User(
            name=form.name.data,
            email=form.email.data,
            password=hashed_pw,
            role=form.role.data  # student or admin
        )
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)


# -------------------- ADMIN REGISTER --------------------
@app.route('/admin_register', methods=['GET', 'POST'])
def admin_register():
    form = RegisterForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data).first():
            flash('Email already registered. Please login.', 'warning')
            return redirect(url_for('login'))
        hashed_pw = generate_password_hash(form.password.data)
        admin = User(
            name=form.name.data,
            email=form.email.data,
            password=hashed_pw,
            role='admin'
        )
        db.session.add(admin)
        db.session.commit()
        flash('Admin registered successfully! Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)


# -------------------- LOGIN --------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data, role=form.role.data).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            if user.role == 'admin':
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('student_dashboard'))
        flash('Invalid credentials or role.', 'danger')
    return render_template('login.html', form=form)


# -------------------- LOGOUT --------------------
@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for('login'))


# -------------------- ADMIN DASHBOARD --------------------
@app.route('/admin_dashboard')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        flash("Unauthorized access!", "danger")
        return redirect(url_for('home'))

    q = request.args.get('q', type=str)
    fb_q = Feedback.query

    if q:
        like_q = f"%{q}%"
        fb_q = fb_q.join(User).filter(
            (User.name.ilike(like_q)) |
            (Feedback.faculty_name.ilike(like_q)) |
            (Feedback.subject.ilike(like_q)) |
            (Feedback.comment.ilike(like_q))
        )

    feedbacks = fb_q.order_by(Feedback.date_submitted.desc()).all()
    faculties = Faculty.query.order_by(Faculty.name).all()
    subjects = Subject.query.order_by(Subject.name).all()

    return render_template('admin_dashboard.html', feedbacks=feedbacks, faculties=faculties, subjects=subjects)


# -------------------- ADD FACULTY --------------------
@app.route('/add_faculty', methods=['POST'])
@login_required
def add_faculty():
    if current_user.role != 'admin':
        return redirect(url_for('home'))
    name = request.form.get('faculty_name')
    if name and not Faculty.query.filter_by(name=name).first():
        db.session.add(Faculty(name=name))
        db.session.commit()
        flash("Faculty added successfully!", "success")
    return redirect(url_for('admin_dashboard'))


# -------------------- ADD SUBJECT --------------------
@app.route('/add_subject', methods=['POST'])
@login_required
def add_subject():
    if current_user.role != 'admin':
        return redirect(url_for('home'))
    name = request.form.get('subject_name')
    faculty_id = request.form.get('faculty_id')
    if name and faculty_id:
        db.session.add(Subject(name=name, faculty_id=int(faculty_id)))
        db.session.commit()
        flash("Subject added successfully!", "success")
    return redirect(url_for('admin_dashboard'))

# ---------------- DELETE FACULTY ----------------
@app.route('/delete_faculty/<int:faculty_id>', methods=['POST'])
@login_required
def delete_faculty(faculty_id):
    if current_user.role != 'admin':
        flash("Unauthorized access!", "danger")
        return redirect(url_for('home'))

    faculty = Faculty.query.get_or_404(faculty_id)
    
    # delete related subjects if any
    Subject.query.filter_by(faculty_id=faculty.id).delete()
    
    db.session.delete(faculty)
    db.session.commit()
    flash("Faculty deleted successfully!", "success")
    return redirect(url_for('admin_dashboard'))


# ---------------- DELETE SUBJECT ----------------
@app.route('/delete_subject/<int:subject_id>', methods=['POST'])
@login_required
def delete_subject(subject_id):
    if current_user.role != 'admin':
        flash("Unauthorized access!", "danger")
        return redirect(url_for('home'))

    subject = Subject.query.get_or_404(subject_id)
    db.session.delete(subject)
    db.session.commit()
    flash("Subject deleted successfully!", "success")
    return redirect(url_for('admin_dashboard'))



# -------------------- STUDENT DASHBOARD --------------------
@app.route('/student_dashboard')
@login_required
def student_dashboard():
    if current_user.role != 'student':
        flash("Unauthorized access!", "danger")
        return redirect(url_for('home'))
    feedbacks = Feedback.query.filter_by(student_id=current_user.id).order_by(Feedback.date_submitted.desc()).all()
    return render_template('student_dashboard.html', feedbacks=feedbacks)


# -------------------- SUBMIT FEEDBACK --------------------
@app.route('/submit_feedback', methods=['GET', 'POST'])
@login_required
def submit_feedback():
    if current_user.role != 'student':
        return redirect(url_for('home'))

    form = FeedbackForm()
    faculties = Faculty.query.all()
    subjects = Subject.query.all()

    # Populate dropdowns
    form.faculty_name.choices = [(f.id, f.name) for f in faculties]
    form.subject.choices = [(s.id, s.name) for s in subjects]

    if form.validate_on_submit():
        faculty = Faculty.query.get(form.faculty_name.data)
        subject = Subject.query.get(form.subject.data)

        if not faculty or not subject:
            flash("Please select valid Faculty and Subject.", "warning")
            return redirect(url_for('submit_feedback'))

        new_feedback = Feedback(
            student_id=current_user.id,
            faculty_name=faculty.name,
            subject=subject.name,
            rating=form.rating.data,
            comment=form.comment.data,
            date_submitted=datetime.utcnow()
        )

        db.session.add(new_feedback)
        db.session.commit()

        flash("Feedback submitted successfully!", "success")
        return redirect(url_for('student_dashboard'))

    subjects_data = [
        {"id": s.id, "name": s.name, "faculty_id": s.faculty_id}
        for s in subjects
    ]

    return render_template(
        'feedback_form.html',
        form=form,
        faculties=faculties,
        subjects=subjects_data
    )



@app.route('/get_subjects/<int:faculty_id>')
@login_required
def get_subjects(faculty_id):
    subjects = Subject.query.filter_by(faculty_id=faculty_id).all()
    subject_list = [{'id': s.id, 'name': s.name} for s in subjects]
    return jsonify(subject_list)



# -------------------- EXPORT CSV --------------------
@app.route('/export_csv')
@login_required
def export_csv():
    if current_user.role != 'admin':
        flash("Unauthorized access!", "danger")
        return redirect(url_for('home'))

    feedbacks = Feedback.query.order_by(Feedback.date_submitted.desc()).all()
    if not feedbacks:
        flash("No feedbacks found.", "warning")
        return redirect(url_for('admin_dashboard'))

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'Student', 'Faculty', 'Subject', 'Rating', 'Comment', 'Response', 'Date', 'Status'])
    for fb in feedbacks:
        writer.writerow([
            fb.id,
            fb.student.name if fb.student else 'N/A',
            fb.faculty_name,
            fb.subject,
            fb.rating,
            fb.comment,
            fb.admin_response or '',
            fb.date_submitted.strftime("%Y-%m-%d %H:%M:%S"),
            fb.status
        ])
    output.seek(0)
    return send_file(io.BytesIO(output.getvalue().encode('utf-8')),
                     mimetype='text/csv',
                     as_attachment=True,
                     download_name='feedback_export.csv')


# -------------------- ANALYTICS --------------------
@app.route('/analytics')
@login_required
def analytics():
    # --- 1️⃣ Rating Distribution ---
    ratings = [1, 2, 3, 4, 5]
    rating_counts = [Feedback.query.filter_by(rating=r).count() for r in ratings]

    # --- 2️⃣ Average Rating per Faculty ---
    faculties = Faculty.query.all()
    faculty_names = [f.name for f in faculties]
    avg_ratings = []
    for f in faculties:
        feedbacks = Feedback.query.filter_by(faculty_name=f.name).all()
        if feedbacks:
            avg = round(sum(f.rating for f in feedbacks) / len(feedbacks), 2)
        else:
            avg = 0
        avg_ratings.append(avg)

    # --- 3️⃣ Feedback Count per Subject ---
    subjects = Subject.query.all()
    subject_names = [s.name for s in subjects]
    subject_feedback_counts = [
        Feedback.query.filter_by(subject=s.name).count() for s in subjects
    ]

    # --- 4️⃣ Resolved vs Pending ---
    resolved_count = Feedback.query.filter_by(status='Resolved').count()
    pending_count = Feedback.query.filter_by(status='Pending').count()

    # --- Debug Print (optional) ---
    print("Analytics Data →")
    print("Ratings:", ratings)
    print("Rating Counts:", rating_counts)
    print("Faculties:", faculty_names)
    print("Avg Ratings:", avg_ratings)
    print("Subjects:", subject_names)
    print("Subject Feedback Counts:", subject_feedback_counts)
    print("Resolved:", resolved_count, "Pending:", pending_count)

    # --- Render Template ---
    return render_template(
        'analytics.html',
        ratings=ratings,
        rating_counts=rating_counts,
        faculty_names=faculty_names,
        avg_ratings=avg_ratings,
        subject_names=subject_names,
        subject_feedback_counts=subject_feedback_counts,
        resolved_count=resolved_count,
        pending_count=pending_count
    )

# -------------------- UPDATE FEEDBACK STATUS --------------------
@app.route('/update_status/<int:feedback_id>/<string:new_status>', methods=['POST'])
@login_required
def update_status(feedback_id, new_status):
    if current_user.role != 'admin':
        flash("Unauthorized access!", "danger")
        return redirect(url_for('home'))

    feedback = Feedback.query.get_or_404(feedback_id)
    feedback.status = new_status
    db.session.commit()
    flash(f"Feedback marked as {new_status}.", "success")
    return redirect(url_for('admin_dashboard'))

# -------------------- ADMIN RESPONSE TO FEEDBACK --------------------
# -------------------- ADMIN RESPOND TO FEEDBACK --------------------
@app.route('/respond/<int:feedback_id>', methods=['POST'])
@login_required
def respond(feedback_id):
    if current_user.role != 'admin':
        flash("Unauthorized access!", "danger")
        return redirect(url_for('home'))

    feedback = Feedback.query.get_or_404(feedback_id)
    response_text = request.form.get('response_text')  # matches the textarea name

    if not response_text:
        flash("Response cannot be empty!", "warning")
        return redirect(url_for('admin_dashboard'))

    feedback.admin_response = response_text
    feedback.status = "Resolved"
    db.session.commit()

    flash("Response saved successfully.", "success")
    return redirect(url_for('admin_dashboard'))



# -------------------- INIT DB --------------------
with app.app_context():
    db.create_all()


if __name__ == '__main__':
    app.run(debug=True)
