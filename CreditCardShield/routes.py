from flask import render_template, request, redirect, url_for, flash, jsonify, session, send_file
from flask_login import login_user, logout_user, login_required, current_user
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import io
import os
import tempfile
import uuid
import logging

from app import app, db
from models import User, Transaction, FraudReport
from ml_model import predict_fraud
from preprocessing import preprocess_transaction
from analysis import analyze_dataset, generate_sample_csv, get_analysis_data

# Configure logging
logging.basicConfig(level=logging.DEBUG)

# Add context processor to make current year available in all templates
@app.context_processor
def inject_now():
    return {'now': datetime.utcnow()}

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        if not username or not email or not password:
            flash('All fields are required', 'danger')
            return render_template('register.html')
        
        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'danger')
            return render_template('register.html')
            
        if User.query.filter_by(email=email).first():
            flash('Email already registered', 'danger')
            return render_template('register.html')
        
        new_user = User(username=username, email=email)
        new_user.set_password(password)
        
        db.session.add(new_user)
        db.session.commit()
        
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page or url_for('dashboard'))
        else:
            flash('Invalid username or password', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    # Get counts for transactions
    total_transactions = Transaction.query.filter_by(user_id=current_user.id).count()
    flagged_transactions = Transaction.query.filter_by(user_id=current_user.id, flagged=True).count()
    
    # Get recent transactions
    recent_transactions = Transaction.query.filter_by(user_id=current_user.id)\
                                      .order_by(Transaction.time.desc())\
                                      .limit(5)\
                                      .all()
    
    # Get transaction statistics over time
    last_week = datetime.utcnow() - timedelta(days=7)
    daily_transactions = db.session.query(
        db.func.date(Transaction.time).label('date'),
        db.func.count(Transaction.id).label('count'),
        db.func.sum(Transaction.amount).label('amount')
    ).filter(
        Transaction.user_id == current_user.id,
        Transaction.time >= last_week
    ).group_by(
        db.func.date(Transaction.time)
    ).all()
    
    # Prepare data for charts
    dates = [t.date.strftime('%Y-%m-%d') for t in daily_transactions]
    counts = [t.count for t in daily_transactions]
    amounts = [float(t.amount) if t.amount else 0 for t in daily_transactions]
    
    # Get category distribution
    category_distribution = db.session.query(
        Transaction.category,
        db.func.count(Transaction.id).label('count')
    ).filter(
        Transaction.user_id == current_user.id
    ).group_by(
        Transaction.category
    ).all()
    
    category_names = [c.category for c in category_distribution]
    category_counts = [c.count for c in category_distribution]
    
    return render_template(
        'dashboard.html',
        total_transactions=total_transactions,
        flagged_transactions=flagged_transactions,
        recent_transactions=recent_transactions,
        dates=dates,
        counts=counts,
        amounts=amounts,
        category_names=category_names,
        category_counts=category_counts
    )

@app.route('/transactions')
@login_required
def transactions():
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    # Filter parameters
    filter_fraud = request.args.get('fraud')
    filter_flagged = request.args.get('flagged')
    filter_amount_min = request.args.get('amount_min', type=float)
    filter_amount_max = request.args.get('amount_max', type=float)
    filter_date_from = request.args.get('date_from')
    filter_date_to = request.args.get('date_to')
    
    # Build query
    query = Transaction.query.filter_by(user_id=current_user.id)
    
    if filter_fraud:
        query = query.filter_by(is_fraudulent=(filter_fraud == 'true'))
    
    if filter_flagged:
        query = query.filter_by(flagged=(filter_flagged == 'true'))
    
    if filter_amount_min is not None:
        query = query.filter(Transaction.amount >= filter_amount_min)
    
    if filter_amount_max is not None:
        query = query.filter(Transaction.amount <= filter_amount_max)
    
    if filter_date_from:
        date_from = datetime.strptime(filter_date_from, '%Y-%m-%d')
        query = query.filter(Transaction.time >= date_from)
    
    if filter_date_to:
        date_to = datetime.strptime(filter_date_to, '%Y-%m-%d') + timedelta(days=1)
        query = query.filter(Transaction.time <= date_to)
    
    # Get paginated results
    transactions = query.order_by(Transaction.time.desc()).paginate(page=page, per_page=per_page)
    
    return render_template('transactions.html', transactions=transactions)

@app.route('/transaction/<int:transaction_id>')
@login_required
def transaction_detail(transaction_id):
    transaction = Transaction.query.get_or_404(transaction_id)
    
    # Ensure the transaction belongs to the current user
    if transaction.user_id != current_user.id:
        flash('Unauthorized access to transaction', 'danger')
        return redirect(url_for('transactions'))
    
    # Get the fraud report if it exists
    report = FraudReport.query.filter_by(transaction_id=transaction_id).first()
    
    # Get additional analytics data
    # Average transaction amount for this user
    avg_amount = db.session.query(db.func.avg(Transaction.amount)).filter_by(user_id=current_user.id).scalar() or 0
    
    # Average transaction amount for this category
    category_avg = db.session.query(db.func.avg(Transaction.amount)).filter_by(
        user_id=current_user.id, 
        category=transaction.category
    ).scalar() or 0
    
    # Calculate amount percentile (simplified version)
    count_below = Transaction.query.filter(
        Transaction.user_id == current_user.id,
        Transaction.amount <= transaction.amount
    ).count()
    total_count = Transaction.query.filter_by(user_id=current_user.id).count()
    amount_percentile = round((count_below / total_count) * 100) if total_count > 0 else 50
    
    # Calculate merchant frequency
    three_months_ago = datetime.utcnow() - timedelta(days=90)
    merchant_visits = Transaction.query.filter(
        Transaction.user_id == current_user.id,
        Transaction.merchant == transaction.merchant,
        Transaction.time >= three_months_ago
    ).count()
    
    merchant_frequency = min(merchant_visits * 20, 100)  # Scale up to percentage (max 100%)
    
    # Calculate category frequency
    category_count = Transaction.query.filter(
        Transaction.user_id == current_user.id,
        Transaction.category == transaction.category,
        Transaction.time >= three_months_ago
    ).count()
    
    category_frequency = min(category_count * 10, 100)  # Scale up to percentage (max 100%)
    
    # Simplified location check (actual implementation would use geolocation)
    unusual_location = 'foreign' in transaction.location.lower() or 'overseas' in transaction.location.lower()
    distance_from_usual = 500 if unusual_location else 0
    
    # Velocity check - simplified
    last_24h = datetime.utcnow() - timedelta(hours=24)
    distinct_locations = db.session.query(Transaction.location).filter(
        Transaction.user_id == current_user.id,
        Transaction.time >= last_24h,
        Transaction.location != transaction.location
    ).distinct().count()
    
    velocity_alert = distinct_locations >= 3  # Alert if 3+ distinct locations in 24h
    
    # Behavioral analysis - simplified
    unusual_behavior = transaction.fraud_probability > 0.5
    pattern_match = transaction.fraud_probability < 0.4
    frequency_match = merchant_visits > 1
    
    return render_template(
        'transaction_detail_enhanced.html',
        transaction=transaction,
        report=report,
        avg_amount=avg_amount,
        category_avg=category_avg,
        amount_percentile=amount_percentile,
        merchant_visits=merchant_visits,
        merchant_frequency=merchant_frequency,
        category_frequency=category_frequency,
        unusual_location=unusual_location,
        distance_from_usual=distance_from_usual,
        velocity_alert=velocity_alert,
        unusual_behavior=unusual_behavior,
        pattern_match=pattern_match,
        frequency_match=frequency_match
    )

@app.route('/report_fraud/<int:transaction_id>', methods=['POST'])
@login_required
def report_fraud(transaction_id):
    transaction = Transaction.query.get_or_404(transaction_id)
    
    # Ensure the transaction belongs to the current user
    if transaction.user_id != current_user.id:
        flash('Unauthorized access to transaction', 'danger')
        return redirect(url_for('transactions'))
    
    description = request.form.get('description', '')
    
    # Create a new fraud report
    report = FraudReport(
        transaction_id=transaction.id,
        description=description,
        status='Under Review'
    )
    
    # Flag the transaction
    transaction.flagged = True
    
    db.session.add(report)
    db.session.commit()
    
    flash('Fraud report submitted successfully', 'success')
    return redirect(url_for('transaction_detail', transaction_id=transaction_id))

@app.route('/reports')
@login_required
def reports():
    # Get all reports for the user's transactions
    reports = FraudReport.query.join(Transaction)\
                        .filter(Transaction.user_id == current_user.id)\
                        .order_by(FraudReport.report_time.desc())\
                        .all()
    
    return render_template('reports.html', reports=reports)

@app.route('/add_transaction', methods=['GET', 'POST'])
@login_required
def add_transaction():
    if request.method == 'POST':
        try:
            # Get form data
            amount = float(request.form.get('amount'))
            merchant = request.form.get('merchant')
            category = request.form.get('category')
            location = request.form.get('location')
            
            # Preprocess transaction data for ML model
            transaction_data = {
                'amount': amount,
                'merchant': merchant,
                'category': category,
                'location': location,
                'time': datetime.utcnow()
            }
            
            # Preprocess and make prediction
            features = preprocess_transaction(transaction_data)
            fraud_probability = predict_fraud(features)
            is_fraudulent = fraud_probability > 0.7  # Threshold for fraud detection
            
            # Create new transaction
            transaction = Transaction(
                user_id=current_user.id,
                amount=amount,
                merchant=merchant,
                category=category,
                location=location,
                fraud_probability=float(fraud_probability),
                is_fraudulent=is_fraudulent,
                flagged=is_fraudulent  # Auto-flag if detected as fraudulent
            )
            
            db.session.add(transaction)
            db.session.commit()
            
            if is_fraudulent:
                flash('Transaction added but flagged as potentially fraudulent!', 'warning')
            else:
                flash('Transaction added successfully', 'success')
            
            return redirect(url_for('transactions'))
            
        except Exception as e:
            flash(f'Error adding transaction: {str(e)}', 'danger')
    
    # Get categories for dropdown
    categories = ['Groceries', 'Entertainment', 'Travel', 'Dining', 'Shopping', 'Utilities', 'Other']
    
    return render_template('add_transaction.html', categories=categories)

@app.route('/api/chart_data')
@login_required
def chart_data():
    # Get date range - default to last 30 days if not specified
    days = request.args.get('days', 30, type=int)
    start_date = datetime.utcnow() - timedelta(days=days)
    
    # Get transaction data
    transactions = Transaction.query.filter(
        Transaction.user_id == current_user.id,
        Transaction.time >= start_date
    ).order_by(Transaction.time).all()
    
    # Prepare data for line chart
    dates = {}
    fraud_count = {}
    
    for transaction in transactions:
        date_str = transaction.time.strftime('%Y-%m-%d')
        
        if date_str not in dates:
            dates[date_str] = 0
            fraud_count[date_str] = 0
            
        dates[date_str] += 1
        if transaction.is_fraudulent:
            fraud_count[date_str] += 1
    
    # Prepare category data for pie chart
    category_data = {}
    for transaction in transactions:
        if transaction.category not in category_data:
            category_data[transaction.category] = 0
        category_data[transaction.category] += 1
    
    # Prepare fraud probability distribution for histogram
    probabilities = [t.fraud_probability for t in transactions]
    
    return jsonify({
        'transaction_dates': list(dates.keys()),
        'transaction_counts': list(dates.values()),
        'fraud_counts': list(fraud_count.values()),
        'categories': list(category_data.keys()),
        'category_counts': list(category_data.values()),
        'probabilities': probabilities
    })

@app.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    if request.method == 'POST':
        # Update notification settings
        current_user.notify_on_flagged = 'notify_on_flagged' in request.form
        current_user.notify_threshold = float(request.form.get('notify_threshold', 0.7))
        current_user.notify_email = 'notify_email' in request.form
        current_user.notify_sms = 'notify_sms' in request.form
        current_user.phone_number = request.form.get('phone_number', '')
        
        db.session.commit()
        flash('Settings updated successfully', 'success')
        return redirect(url_for('settings'))
        
    return render_template('settings.html')

@app.route('/change_password', methods=['POST'])
@login_required
def change_password():
    current_password = request.form.get('current_password')
    new_password = request.form.get('new_password')
    confirm_password = request.form.get('confirm_password')
    
    # Validate current password
    if not current_user.check_password(current_password):
        flash('Current password is incorrect', 'danger')
        return redirect(url_for('settings'))
    
    # Validate new password
    if new_password != confirm_password:
        flash('New passwords do not match', 'danger')
        return redirect(url_for('settings'))
    
    if len(new_password) < 8:
        flash('Password must be at least 8 characters long', 'danger')
        return redirect(url_for('settings'))
    
    # Update password
    current_user.set_password(new_password)
    db.session.commit()
    
    flash('Password updated successfully', 'success')
    return redirect(url_for('settings'))

@app.route('/upload_dataset', methods=['GET', 'POST'])
@login_required
def upload_dataset():
    """Handle the upload and analysis of CSV transaction datasets."""
    if request.method == 'POST':
        try:
            # Check if the post request has the file part
            if 'dataset' not in request.files:
                flash('No file part', 'danger')
                return redirect(request.url)
            
            file = request.files['dataset']
            
            # If user does not select file, browser also
            # submit an empty part without filename
            if file.filename == '':
                flash('No selected file', 'danger')
                return redirect(request.url)
            
            if file and file.filename.endswith('.csv'):
                try:
                    # Save file to a temporary location instead of reading into memory
                    temp_dir = os.path.join(tempfile.gettempdir(), 'fraud_upload')
                    os.makedirs(temp_dir, exist_ok=True)
                    temp_path = os.path.join(temp_dir, f"upload_{uuid.uuid4()}.csv")
                    
                    # Save the uploaded file to the temporary location
                    file.save(temp_path)
                    
                    # Read the file from disk as bytes
                    with open(temp_path, 'rb') as f:
                        file_data = f.read()
                    
                    # Get threshold from form
                    threshold_str = request.form.get('threshold', '0.7')
                    threshold = float(threshold_str)
                    
                    # Process the dataset
                    results = analyze_dataset(file_data, threshold)
                    
                    # Store analysis options in the session
                    session['analysis_session_id'] = results['session_id']
                    session['import_transactions'] = 'import_transactions' in request.form
                    
                    # Clean up the temporary file
                    try:
                        os.remove(temp_path)
                    except:
                        pass  # Ignore cleanup errors
                    
                    # Redirect to analysis results page
                    return redirect(url_for('analysis_results', session_id=results['session_id']))
                except Exception as e:
                    logging.error(f"Error processing dataset: {str(e)}", exc_info=True)
                    flash(f'Error processing dataset: {str(e)}', 'danger')
                    return redirect(request.url)
            else:
                flash('Invalid file format. Please upload a CSV file.', 'danger')
                return redirect(request.url)
        except Exception as e:
            logging.error(f"Unexpected error in upload_dataset: {str(e)}", exc_info=True)
            flash(f'An unexpected error occurred: {str(e)}', 'danger')
            return redirect(request.url)
    
    return render_template('upload_dataset.html')

@app.route('/analysis_results')
@login_required
def analysis_results():
    """Display the results of dataset analysis."""
    session_id = request.args.get('session_id')
    if not session_id:
        flash('No analysis data found', 'danger')
        return redirect(url_for('upload_dataset'))
    
    # Load analysis data
    results = get_analysis_data(session_id)
    if results is None:
        flash('Analysis data not found or expired', 'danger')
        return redirect(url_for('upload_dataset'))
    
    # Check if we have a DataFrame (old version) or a dictionary (new JSON version)
    if hasattr(results, 'columns'):  # It's a DataFrame
        # This is the old format with DataFrame
        df = results  # Assign to df for consistency with old code
        
        # Calculate metrics for display
        total_transactions = len(df)
        threshold = 0.7  # Default threshold
        flagged_count = sum(df['fraud_probability'] >= threshold)
        high_risk_count = sum(df['fraud_probability'] >= 0.9)
        fraud_rate = round((flagged_count / total_transactions) * 100, 1) if total_transactions > 0 else 0
        
        # Risk distribution
        risk_distribution = []
        for i in range(10):
            lower = i / 10
            upper = (i + 1) / 10
            count = sum((df['fraud_probability'] >= lower) & (df['fraud_probability'] < upper))
            risk_distribution.append(count)
    else:  # It's a dictionary from our new JSON format
        # The metrics are already calculated and in the results dictionary
        return render_template('analysis_results.html', 
                              session_id=session_id,
                              results=results,
                              import_transactions=session.get('import_transactions', False))
    
    # Risk categories
    low_risk_count = sum(df['fraud_probability'] < 0.3)
    medium_risk_count = sum((df['fraud_probability'] >= 0.3) & (df['fraud_probability'] < 0.7))
    high_risk_count = sum(df['fraud_probability'] >= 0.7)
    
    low_risk_percentage = round((low_risk_count / total_transactions) * 100, 1) if total_transactions > 0 else 0
    medium_risk_percentage = round((medium_risk_count / total_transactions) * 100, 1) if total_transactions > 0 else 0
    high_risk_percentage = round((high_risk_count / total_transactions) * 100, 1) if total_transactions > 0 else 0
    
    # Temporal analysis
    df_with_time = df[pd.notna(df['time'])]
    if not df_with_time.empty:
        # Group by date
        df_with_time['date'] = df_with_time['time'].dt.date
        daily_counts = df_with_time.groupby('date').size()
        daily_flagged = df_with_time[df_with_time['fraud_probability'] >= threshold].groupby('date').size()
        
        # Fill in missing dates with zeros
        all_dates = pd.date_range(df_with_time['date'].min(), df_with_time['date'].max(), freq='D')
        daily_counts = daily_counts.reindex(all_dates, fill_value=0)
        daily_flagged = daily_flagged.reindex(all_dates, fill_value=0)
        
        temporal_data = {
            'dates': [d.strftime('%Y-%m-%d') for d in daily_counts.index],
            'counts': daily_counts.tolist(),
            'flagged': daily_flagged.tolist()
        }
        
        # Hourly distribution
        df_with_time['hour'] = df_with_time['time'].dt.hour
        hourly_counts = df_with_time.groupby('hour').size().to_dict()
        
        # Categorize hours into periods
        periods = {
            'Morning (6AM-12PM)': sum(hourly_counts.get(h, 0) for h in range(6, 12)),
            'Afternoon (12PM-6PM)': sum(hourly_counts.get(h, 0) for h in range(12, 18)),
            'Evening (6PM-12AM)': sum(hourly_counts.get(h, 0) for h in range(18, 24)),
            'Late Night (12AM-6AM)': sum(hourly_counts.get(h, 0) for h in range(0, 6))
        }
        
        # Identify peak times
        peak_hours = sorted(hourly_counts.items(), key=lambda x: x[1], reverse=True)[:3]
        peak_times = {f"{h}:00" if h < 12 else f"{h-12}:00 PM" if h > 12 else "12:00 PM": c 
                    for h, c in peak_hours}
        
        # Time analysis message
        unusual_hours_ratio = (periods['Late Night (12AM-6AM)'] + periods['Evening (6PM-12AM)']) / sum(periods.values()) if sum(periods.values()) > 0 else 0
        if unusual_hours_ratio > 0.4:
            time_analysis_message = "A significant number of transactions occur during evening and late night hours, which may indicate unusual activity patterns."
        elif unusual_hours_ratio > 0.2:
            time_analysis_message = "Some transactions occur during non-business hours, but the pattern generally follows normal activity."
        else:
            time_analysis_message = "Transaction times follow a normal distribution pattern, with most activity during business hours."
    else:
        # Default values if no time data
        temporal_data = {'dates': [], 'counts': [], 'flagged': []}
        periods = {
            'Morning (6AM-12PM)': 0,
            'Afternoon (12PM-6PM)': 0,
            'Evening (6PM-12AM)': 0,
            'Late Night (12AM-6AM)': 0
        }
        peak_times = {}
        time_analysis_message = "No time data available for analysis."
    
    # Category analysis
    category_data = df.groupby('category').size().reset_index()
    category_data.columns = ['category', 'count']
    category_data = category_data.sort_values('count', ascending=False)
    
    # Calculate category risks
    category_risks = []
    for category in category_data['category']:
        category_df = df[df['category'] == category]
        category_count = len(category_df)
        flagged_count = sum(category_df['fraud_probability'] >= threshold)
        flagged_percentage = round((flagged_count / category_count) * 100, 1) if category_count > 0 else 0
        avg_amount = category_df['amount'].mean()
        risk_score = category_df['fraud_probability'].mean()
        
        category_risks.append({
            'name': category,
            'count': category_count,
            'avg_amount': avg_amount,
            'flagged_count': flagged_count,
            'flagged_percentage': flagged_percentage,
            'risk': risk_score
        })
    
    # Get flagged transactions for display
    flagged_transactions = []
    for _, row in df[df['fraud_probability'] >= threshold].iterrows():
        flagged_transactions.append({
            'time': row['time'],
            'amount': row['amount'],
            'merchant': row['merchant'],
            'category': row['category'],
            'location': row['location'],
            'fraud_probability': row['fraud_probability']
        })
    
    # Generate recommendations
    prevention_measures = [
        {
            'title': 'Enable Real-time Transaction Alerts',
            'description': 'Set up notifications for all transactions above a certain amount to quickly detect unauthorized purchases.'
        },
        {
            'title': 'Review Account Statements Regularly',
            'description': 'Check your account statements at least once a week to catch suspicious transactions early.'
        },
        {
            'title': 'Set Lower Transaction Limits',
            'description': 'Consider setting lower transaction limits for your cards to prevent large unauthorized purchases.'
        },
        {
            'title': 'Enable Two-Factor Authentication',
            'description': 'Add an extra layer of security to your accounts by requiring a second form of authentication.'
        }
    ]
    
    followup_actions = [
        {
            'title': 'Review Flagged Transactions',
            'description': 'Carefully review all flagged transactions and report any unauthorized activity to your bank immediately.'
        },
        {
            'title': 'Contact Financial Institution',
            'description': 'Report any suspicious transactions to your bank\'s fraud department for investigation.'
        },
        {
            'title': 'Monitor Your Credit Report',
            'description': 'Check your credit report regularly for unauthorized accounts or inquiries.'
        },
        {
            'title': 'Update Security Settings',
            'description': 'Review and update security settings on all your financial accounts.'
        }
    ]
    
    # Generate overall assessment
    if high_risk_percentage < 5:
        overall_assessment = "Your transaction data shows minimal signs of fraudulent activity. Continue monitoring and maintain current security practices."
    elif high_risk_percentage < 15:
        overall_assessment = "Your transaction data shows some potentially suspicious activity. Review flagged transactions and consider implementing additional security measures."
    else:
        overall_assessment = "Your transaction data contains a significant number of likely fraudulent transactions. Immediate action is recommended to investigate high-risk transactions and strengthen security measures."
    
    # Check if import option should be shown
    import_option = session.get('import_transactions', False)
    
    return render_template(
        'analysis_results.html',
        session_id=session_id,
        total_transactions=total_transactions,
        flagged_count=flagged_count,
        high_risk_count=high_risk_count,
        fraud_rate=fraud_rate,
        low_risk_count=low_risk_count,
        medium_risk_count=medium_risk_count,
        low_risk_percentage=low_risk_percentage,
        medium_risk_percentage=medium_risk_percentage,
        high_risk_percentage=high_risk_percentage,
        risk_distribution=risk_distribution,
        temporal_data=temporal_data,
        hourly_distribution=periods,
        peak_times=peak_times,
        time_analysis_message=time_analysis_message,
        category_data={
            'labels': category_data['category'].tolist(),
            'values': category_data['count'].tolist()
        },
        category_risks=category_risks,
        prevention_measures=prevention_measures,
        followup_actions=followup_actions,
        overall_assessment=overall_assessment,
        flagged_transactions=flagged_transactions,
        import_option=import_option
    )

@app.route('/download_sample_csv')
def download_sample_csv():
    """Generate and download a sample CSV file."""
    csv_data = generate_sample_csv()
    
    buffer = io.BytesIO()
    buffer.write(csv_data.encode('utf-8'))
    buffer.seek(0)
    
    return send_file(
        buffer,
        mimetype='text/csv',
        as_attachment=True,
        download_name='sample_transactions.csv'
    )

@app.route('/import_flagged_transactions', methods=['POST'])
@login_required
def import_flagged_transactions():
    """Import flagged transactions from the analysis to the user's account."""
    session_id = request.form.get('session_id')
    if not session_id:
        flash('No analysis data found', 'danger')
        return redirect(url_for('dashboard'))
    
    # Load analysis data
    data = get_analysis_data(session_id)
    if data is None:
        flash('Analysis data not found or expired', 'danger')
        return redirect(url_for('dashboard'))
    
    # Handle both formats - DataFrame (old) or dictionary (new)
    count = 0
    
    if hasattr(data, 'columns'):  # DataFrame (old format)
        # Get flagged transactions
        flagged_df = data[data['fraud_probability'] >= 0.7]
        
        # Import each flagged transaction
        for _, row in flagged_df.iterrows():
            transaction = Transaction(
                user_id=current_user.id,
                amount=float(row['amount']),
                time=row['time'],
                merchant=str(row['merchant']),
                category=str(row['category']),
                location=str(row['location']),
                fraud_probability=float(row['fraud_probability']),
                is_fraudulent=row['fraud_probability'] >= 0.9,
                flagged=True
            )
            
            db.session.add(transaction)
            count += 1
    
    else:  # Dictionary (new format)
        # Get flagged transactions from the results
        flagged_transactions = data.get('flagged_transactions', [])
        
        # Import each flagged transaction
        for tx in flagged_transactions:
            # Convert time string to datetime object if needed
            tx_time = tx['time']
            if isinstance(tx_time, str):
                try:
                    tx_time = datetime.strptime(tx_time, '%Y-%m-%d %H:%M:%S')
                except:
                    tx_time = datetime.now()
            
            transaction = Transaction(
                user_id=current_user.id,
                amount=float(tx['amount']),
                time=tx_time,
                merchant=str(tx['merchant']),
                category=str(tx['category']),
                location=str(tx['location']),
                fraud_probability=float(tx['fraud_probability']),
                is_fraudulent=float(tx['fraud_probability']) >= 0.9,
                flagged=True
            )
            
            db.session.add(transaction)
            count += 1
    
    db.session.commit()
    
    flash(f'Successfully imported {count} flagged transactions', 'success')
    return redirect(url_for('transactions'))
