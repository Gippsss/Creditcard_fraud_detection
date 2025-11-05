from datetime import datetime
from app import db, login_manager
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    transactions = db.relationship('Transaction', backref='user', lazy='dynamic')
    
    # Notification settings
    notify_on_flagged = db.Column(db.Boolean, default=True)
    notify_threshold = db.Column(db.Float, default=0.7)  # Risk threshold to trigger alerts
    notify_email = db.Column(db.Boolean, default=True)
    notify_sms = db.Column(db.Boolean, default=False)
    phone_number = db.Column(db.String(20), nullable=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.username}>'

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    time = db.Column(db.DateTime, default=datetime.utcnow)
    merchant = db.Column(db.String(120))
    category = db.Column(db.String(64))
    location = db.Column(db.String(120))
    is_fraudulent = db.Column(db.Boolean, default=False)
    fraud_probability = db.Column(db.Float, default=0.0)
    flagged = db.Column(db.Boolean, default=False)
    
    def __repr__(self):
        return f'<Transaction {self.id} - ${self.amount:.2f}>'

class FraudReport(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(db.Integer, db.ForeignKey('transaction.id'), nullable=False)
    report_time = db.Column(db.DateTime, default=datetime.utcnow)
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default='Under Review')  # Under Review, Confirmed, Rejected
    transaction = db.relationship('Transaction', backref=db.backref('report', uselist=False))
    
    def __repr__(self):
        return f'<FraudReport {self.id} for Transaction {self.transaction_id}>'
