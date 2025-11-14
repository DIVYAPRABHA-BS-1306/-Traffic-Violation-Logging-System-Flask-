from flask import Flask, render_template, request, redirect, url_for, flash, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from datetime import datetime
import qrcode
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'  # Change in production
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///violations.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# User model for admin (simple hardcoded user)
class User(UserMixin):
    def __init__(self, id):
        self.id = id

@login_manager.user_loader
def load_user(user_id):
    return User(user_id) if user_id == 'admin' else None

# Violation model
class Violation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    vehicle_number = db.Column(db.String(20), nullable=False)
    violation_type = db.Column(db.String(50), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    date = db.Column(db.Date, nullable=False)
    fine_amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(10), default='Unpaid')  # Unpaid or Paid

    def __repr__(self):
        return f'<Violation {self.id}>'

# Create DB tables
with app.app_context():
    db.create_all()

# Routes
@app.route('/')
def index():
    return render_template('base.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if username == 'admin' and password == 'password':  # Hardcoded for demo
            login_user(User('admin'))
            return redirect(url_for('add_violation'))
        flash('Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/add_violation', methods=['GET', 'POST'])
@login_required
def add_violation():
    if request.method == 'POST':
        vehicle_number = request.form['vehicle_number']
        violation_type = request.form['violation_type']
        location = request.form['location']
        date = datetime.strptime(request.form['date'], '%Y-%m-%d').date()
        fine_amount = float(request.form['fine_amount'])
        
        violation = Violation(vehicle_number=vehicle_number, violation_type=violation_type,
                              location=location, date=date, fine_amount=fine_amount)
        db.session.add(violation)
        db.session.commit()
        
        # Generate QR code
        qr_url = url_for('status', violation_id=violation.id, _external=True)
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(qr_url)
        qr.make(fit=True)
        img = qr.make_image(fill='black', back_color='white')
        qr_path = os.path.join('static', 'qr_codes', f'qr_{violation.id}.png')
        os.makedirs(os.path.dirname(qr_path), exist_ok=True)
        img.save(qr_path)
        
        flash('Violation added successfully! QR code generated.')
        return redirect(url_for('view_history'))
    return render_template('add_violation.html')

@app.route('/view_history', methods=['GET', 'POST'])
@login_required
def view_history():
    query = Violation.query
    if request.method == 'POST':
        vehicle_number = request.form.get('vehicle_number')
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')
        status = request.form.get('status')
        violation_type = request.form.get('violation_type')
        
        if vehicle_number:
            query = query.filter_by(vehicle_number=vehicle_number)
        if start_date:
            query = query.filter(Violation.date >= datetime.strptime(start_date, '%Y-%m-%d').date())
        if end_date:
            query = query.filter(Violation.date <= datetime.strptime(end_date, '%Y-%m-%d').date())
        if status:
            query = query.filter_by(status=status)
        if violation_type:
            query = query.filter_by(violation_type=violation_type)
    
    violations = query.all()
    return render_template('view_history.html', violations=violations)

@app.route('/update_status/<int:violation_id>', methods=['POST'])
@login_required
def update_status(violation_id):
    violation = Violation.query.get_or_404(violation_id)
    violation.status = 'Paid'
    db.session.commit()
    flash('Status updated to Paid.')
    return redirect(url_for('view_history'))

@app.route('/status/<int:violation_id>')
def status(violation_id):
    violation = Violation.query.get_or_404(violation_id)
    qr_path = f'/static/qr_codes/qr_{violation.id}.png'
    return render_template('status.html', violation=violation, qr_path=qr_path)

if __name__ == '__main__':
    app.run(debug=True)