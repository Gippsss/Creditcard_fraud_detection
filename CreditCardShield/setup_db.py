"""
Database setup script to initialize the database with required tables and a default user.
"""
from app import db, app
from models import User, Transaction, FraudReport
from datetime import datetime, timedelta
import random

# Sample data for generating transactions
merchants = [
    "Amazon", "Walmart", "Target", "Best Buy", "Apple Store", 
    "Starbucks", "Uber", "Netflix", "Home Depot", "Gas Station"
]
categories = [
    "Shopping", "Groceries", "Entertainment", "Travel", "Dining", 
    "Electronics", "Utilities", "Transportation", "Subscription", "Other"
]
locations = [
    "New York, NY", "San Francisco, CA", "Chicago, IL", "Austin, TX", 
    "Seattle, WA", "Los Angeles, CA", "Boston, MA", "Miami, FL"
]

def setup_database(drop_tables=False):
    """Set up the database with tables and a default user.
    
    Args:
        drop_tables: If True, will drop all existing tables. Use with caution!
    """
    with app.app_context():
        if drop_tables:
            print("Warning: Dropping all tables...")
            db.drop_all()
        
        print("Creating all tables...")
        db.create_all()
        
        # Get or create default user
        default_user = User.query.filter_by(username="demo").first()
        if default_user:
            print("Default user already exists.")
        else:
            print("Creating default user...")
            # Create a default user
            default_user = User(
                username="demo",
                email="demo@example.com",
                created_at=datetime.utcnow(),
                notify_on_flagged=True,
                notify_threshold=0.7,
                notify_email=True,
                notify_sms=False,
                phone_number=""
            )
            default_user.set_password("password")
            db.session.add(default_user)
            db.session.commit()
        
        print("Creating sample transactions...")
        # Create some sample transactions
        create_sample_transactions(default_user.id)
        
        print("Database setup complete!")

def create_sample_transactions(user_id, num_transactions=20):
    """Create sample transactions for testing."""
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=30)
    
    for i in range(num_transactions):
        # Generate random transaction data
        transaction_time = start_date + (end_date - start_date) * random.random()
        amount = round(random.uniform(5, 500), 2)
        merchant = random.choice(merchants)
        category = random.choice(categories)
        location = random.choice(locations)
        
        # Generate fraud probability - make a few transactions suspicious
        is_high_risk = random.random() < 0.15  # 15% chance for high risk
        if is_high_risk:
            fraud_probability = round(random.uniform(0.7, 0.95), 2)
            is_fraudulent = random.random() < 0.6  # 60% of high risk are fraudulent
            flagged = True
        else:
            fraud_probability = round(random.uniform(0.01, 0.3), 2)
            is_fraudulent = False
            flagged = False
        
        # Create transaction
        transaction = Transaction(
            user_id=user_id,
            amount=amount,
            time=transaction_time,
            merchant=merchant,
            category=category,
            location=location,
            fraud_probability=fraud_probability,
            is_fraudulent=is_fraudulent,
            flagged=flagged
        )
        
        db.session.add(transaction)
    
    # Create one special high-risk transaction
    special_transaction = Transaction(
        user_id=user_id,
        amount=999.99,
        time=datetime.utcnow() - timedelta(hours=3),
        merchant="Unknown Vendor",
        category="Electronics",
        location="Foreign Country",
        fraud_probability=0.92,
        is_fraudulent=True,
        flagged=True
    )
    db.session.add(special_transaction)
    
    # Add a fraud report for one of the transactions
    if num_transactions > 0:
        # Get the last transaction
        db.session.commit()  # Commit to get transaction IDs
        transaction = Transaction.query.filter_by(user_id=user_id).order_by(Transaction.time.desc()).first()
        
        fraud_report = FraudReport(
            transaction_id=transaction.id,
            report_time=datetime.utcnow(),
            description="I did not make this purchase. My card was stolen.",
            status="Under Review"
        )
        db.session.add(fraud_report)
    
    db.session.commit()

if __name__ == "__main__":
    import sys
    
    # Check for command line flags
    drop_tables = "--drop-tables" in sys.argv
    if drop_tables:
        user_input = input("WARNING: This will delete all data in the database. Type 'confirm' to proceed: ")
        if user_input.lower() != "confirm":
            print("Operation cancelled.")
            sys.exit(0)
    
    setup_database(drop_tables=drop_tables)