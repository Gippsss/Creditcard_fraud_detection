"""
Analysis module for processing and analyzing transaction datasets.
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import uuid
from collections import defaultdict, Counter
import os
import io
import tempfile
import logging
import json

# Configure logging
logging.basicConfig(level=logging.DEBUG)

from ml_model import predict_fraud
from preprocessing import preprocess_transaction

def analyze_dataset(file_data, threshold=0.7):
    """
    Analyze a CSV dataset of transactions for fraud patterns.
    
    Args:
        file_data: The uploaded file data
        threshold: Fraud detection threshold (0.0 to 1.0)
        
    Returns:
        A dictionary containing analysis results and metrics
    """
    # Generate a unique session ID for this analysis
    session_id = str(uuid.uuid4())
    
    try:
        # Read the CSV file from the file_data bytes
        csv_string = file_data.decode('utf-8')
        
        # Use pandas to parse the CSV
        df = pd.read_csv(io.StringIO(csv_string))
        
        # Log the DataFrame info for debugging
        logging.debug(f"DataFrame info: {df.info()}")
        logging.debug(f"DataFrame head: {df.head()}")
        
        # Clean up the dataframe
        df = clean_dataframe(df)
        
        # Calculate fraud probabilities for each transaction
        processed_data = process_transactions(df)
        
        # Generate analysis results
        results = generate_analysis_results(processed_data, threshold)
        results['session_id'] = session_id
        
        # Save the processed data for later use (as JSON instead of pickle)
        temp_dir = os.path.join(tempfile.gettempdir(), 'fraud_analysis')
        os.makedirs(temp_dir, exist_ok=True)
        
        # Save results to file
        json_path = os.path.join(temp_dir, f"{session_id}.json")
        with open(json_path, 'w') as f:
            json.dump(results, f)
        
        return results
    except Exception as e:
        # Log the full exception for debugging
        logging.error(f"Error in analyze_dataset: {str(e)}", exc_info=True)
        # Make sure we return a proper exception
        raise Exception(f"Failed to analyze dataset: {str(e)}")

def clean_dataframe(df):
    """Clean and prepare the dataframe for analysis."""
    # Rename columns if needed (case insensitive matching)
    column_mapping = {
        'amount': ['amount', 'transaction_amount', 'amt', 'txn_amount'],
        'time': ['time', 'date', 'timestamp', 'transaction_date', 'txn_time', 'txn_date'],
        'merchant': ['merchant', 'merchant_name', 'vendor', 'store', 'merchant_id'],
        'category': ['category', 'transaction_type', 'type', 'txn_type', 'txn_category'],
        'location': ['location', 'place', 'merchant_location', 'txn_location']
    }
    
    # Convert column names to lowercase for easier matching
    df.columns = [col.lower() for col in df.columns]
    
    # Apply column mapping
    for standard_name, possible_names in column_mapping.items():
        for name in possible_names:
            if name in df.columns and name != standard_name:
                df[standard_name] = df[name]
                break
    
    # Ensure required columns exist
    required_columns = ['amount', 'time', 'merchant', 'category', 'location']
    for col in required_columns:
        if col not in df.columns:
            # Create default values for missing columns
            if col == 'amount':
                df[col] = 0.0
            elif col == 'time':
                df[col] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            elif col == 'merchant':
                df[col] = 'Unknown Merchant'
            elif col == 'category':
                df[col] = 'Other'
            elif col == 'location':
                df[col] = 'Unknown Location'
    
    # Convert time column to datetime
    if 'time' in df.columns:
        try:
            df['time'] = pd.to_datetime(df['time'])
        except:
            # If conversion fails, use current time
            df['time'] = datetime.now()
    
    # Sort by time
    if 'time' in df.columns:
        df = df.sort_values('time')
    
    # Fill missing values
    df['amount'] = df['amount'].fillna(0)
    df['merchant'] = df['merchant'].fillna('Unknown Merchant')
    df['category'] = df['category'].fillna('Other')
    df['location'] = df['location'].fillna('Unknown Location')
    
    return df

def process_transactions(df):
    """Process each transaction and calculate fraud probabilities."""
    # Add fraud probability column
    df['fraud_probability'] = 0.0
    
    # Process each transaction
    for idx, row in df.iterrows():
        transaction_data = {
            'amount': float(row['amount']),
            'merchant': str(row['merchant']),
            'category': str(row['category']),
            'location': str(row['location']),
            'time': row['time'] if isinstance(row['time'], datetime) else datetime.now()
        }
        
        # Preprocess and predict
        features = preprocess_transaction(transaction_data)
        probability = predict_fraud(features)
        
        df.at[idx, 'fraud_probability'] = float(probability)
    
    # Add flagged status based on fraud probability
    df['is_flagged'] = df['fraud_probability'] >= 0.7
    df['is_high_risk'] = df['fraud_probability'] >= 0.9
    
    return df

def generate_analysis_results(df, threshold):
    """Generate comprehensive analysis results from the processed data."""
    # Basic metrics
    total_transactions = len(df)
    flagged_count = sum(df['fraud_probability'] >= threshold)
    high_risk_count = sum(df['fraud_probability'] >= 0.9)
    fraud_rate = round((flagged_count / total_transactions) * 100, 1) if total_transactions > 0 else 0
    
    # Risk distribution
    low_risk_count = sum(df['fraud_probability'] < 0.3)
    medium_risk_count = sum((df['fraud_probability'] >= 0.3) & (df['fraud_probability'] < 0.7))
    high_risk_count = sum(df['fraud_probability'] >= 0.7)
    
    low_risk_percentage = round((low_risk_count / total_transactions) * 100, 1) if total_transactions > 0 else 0
    medium_risk_percentage = round((medium_risk_count / total_transactions) * 100, 1) if total_transactions > 0 else 0
    high_risk_percentage = round((high_risk_count / total_transactions) * 100, 1) if total_transactions > 0 else 0
    
    # Risk distribution histogram
    risk_distribution = []
    for i in range(10):
        lower = i / 10
        upper = (i + 1) / 10
        count = sum((df['fraud_probability'] >= lower) & (df['fraud_probability'] < upper))
        risk_distribution.append(count)
    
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
            'counts': [int(count) for count in daily_counts.tolist()],
            'flagged': [int(count) for count in daily_flagged.tolist()]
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
    
    # Generate recommendations
    prevention_measures = generate_prevention_measures(df, threshold)
    followup_actions = generate_followup_actions(df, threshold, high_risk_percentage)
    
    # Generate overall assessment
    if high_risk_percentage < 5:
        overall_assessment = "Your transaction data shows minimal signs of fraudulent activity. Continue monitoring and maintain current security practices."
    elif high_risk_percentage < 15:
        overall_assessment = "Your transaction data shows some potentially suspicious activity. Review flagged transactions and consider implementing additional security measures."
    else:
        overall_assessment = "Your transaction data contains a significant number of likely fraudulent transactions. Immediate action is recommended to investigate high-risk transactions and strengthen security measures."
    
    # Flagged transactions for display
    flagged_transactions = []
    for _, row in df[df['fraud_probability'] >= threshold].iterrows():
        # Convert datetime objects to strings for JSON serialization
        time_value = row['time']
        if pd.notna(time_value):
            if isinstance(time_value, pd.Timestamp) or isinstance(time_value, datetime):
                time_str = time_value.strftime('%Y-%m-%d %H:%M:%S')
            else:
                time_str = str(time_value)
        else:
            time_str = None
            
        flagged_transactions.append({
            'time': time_str,
            'amount': float(row['amount']),
            'merchant': str(row['merchant']),
            'category': str(row['category']),
            'location': str(row['location']),
            'fraud_probability': float(row['fraud_probability'])
        })
    
    # Compile results
    results = {
        'total_transactions': int(total_transactions),
        'flagged_count': int(flagged_count),
        'high_risk_count': int(high_risk_count),
        'fraud_rate': float(fraud_rate),
        'low_risk_count': int(low_risk_count),
        'medium_risk_count': int(medium_risk_count),
        'high_risk_count': int(high_risk_count),
        'low_risk_percentage': float(low_risk_percentage),
        'medium_risk_percentage': float(medium_risk_percentage),
        'high_risk_percentage': float(high_risk_percentage),
        'risk_distribution': [int(count) for count in risk_distribution],
        'temporal_data': temporal_data,
        'hourly_distribution': {k: int(v) for k, v in periods.items()},
        'peak_times': {k: int(v) for k, v in peak_times.items()},
        'time_analysis_message': time_analysis_message,
        'category_data': {
            'labels': [str(cat) for cat in category_data['category'].tolist()],
            'values': [int(count) for count in category_data['count'].tolist()]
        },
        'category_risks': [{
            'name': str(risk['name']),
            'count': int(risk['count']),
            'avg_amount': float(risk['avg_amount']),
            'flagged_count': int(risk['flagged_count']),
            'flagged_percentage': float(risk['flagged_percentage']),
            'risk': float(risk['risk'])
        } for risk in category_risks],
        'prevention_measures': prevention_measures,
        'followup_actions': followup_actions,
        'overall_assessment': overall_assessment,
        'flagged_transactions': flagged_transactions
    }
    
    return results

def generate_prevention_measures(df, threshold):
    """Generate fraud prevention recommendations based on analysis."""
    measures = []
    
    # Basic recommendations that are always included
    measures.append({
        'title': 'Enable Real-time Transaction Alerts',
        'description': 'Set up notifications for all transactions above a certain amount to quickly detect unauthorized purchases.'
    })
    
    measures.append({
        'title': 'Review Account Statements Regularly',
        'description': 'Check your account statements at least once a week to catch suspicious transactions early.'
    })
    
    # Add conditional recommendations based on analysis
    high_amount_fraud = sum((df['fraud_probability'] >= threshold) & (df['amount'] > df['amount'].median()))
    if high_amount_fraud > 0:
        measures.append({
            'title': 'Set Lower Transaction Limits',
            'description': 'Consider setting lower transaction limits for your cards to prevent large unauthorized purchases.'
        })
    
    unusual_location_count = sum((df['fraud_probability'] >= threshold) & 
                              (df['location'].str.contains('foreign|overseas|international', case=False, regex=True)))
    if unusual_location_count > 0:
        measures.append({
            'title': 'Enable Geographic Restrictions',
            'description': 'Contact your bank to enable geographic restrictions that block transactions from unusual locations.'
        })
    
    online_fraud_count = sum((df['fraud_probability'] >= threshold) & 
                          (df['merchant'].str.contains('online|web|internet|e-commerce', case=False, regex=True)))
    if online_fraud_count > 0:
        measures.append({
            'title': 'Use Virtual Card Numbers for Online Shopping',
            'description': 'Generate temporary virtual card numbers for online purchases to protect your main card details.'
        })
    
    return measures

def generate_followup_actions(df, threshold, high_risk_percentage):
    """Generate follow-up actions based on analysis."""
    actions = []
    
    # Basic recommendations that are always included
    actions.append({
        'title': 'Review Flagged Transactions',
        'description': 'Carefully review all flagged transactions and report any unauthorized activity to your bank immediately.'
    })
    
    # Add conditional recommendations based on analysis
    if high_risk_percentage >= 10:
        actions.append({
            'title': 'Contact Financial Institution',
            'description': 'Report the high number of suspicious transactions to your bank\'s fraud department for investigation.'
        })
    
    if sum(df['fraud_probability'] >= 0.9) > 0:
        actions.append({
            'title': 'Consider Card Replacement',
            'description': 'For high-risk transactions, consider requesting a new card with a different number to prevent future fraud.'
        })
    
    recurring_merchants = df[df['fraud_probability'] >= threshold]['merchant'].value_counts()
    if len(recurring_merchants) > 0 and recurring_merchants.iloc[0] > 1:
        actions.append({
            'title': 'Monitor Suspicious Merchants',
            'description': f'Pay special attention to transactions from {recurring_merchants.index[0]}, which appears multiple times in flagged transactions.'
        })
    
    return actions

def generate_sample_csv():
    """Generate a sample CSV file for users to download as a template."""
    # Create sample data as a plain string to avoid pandas dependency issues
    csv_content = """amount,time,merchant,category,location
12.99,{date9},Coffee Shop,Dining,New York NY
85.43,{date8},Grocery Store,Groceries,New York NY
5.20,{date7},Fast Food,Dining,Boston MA
750.00,{date6},Electronics Store,Electronics,Online
25.64,{date5},Gas Station,Transportation,Chicago IL
142.85,{date4},Department Store,Shopping,San Francisco CA
9.99,{date3},Streaming Service,Entertainment,Online
50.00,{date2},Restaurant,Dining,Seattle WA
32.50,{date1},Drugstore,Health,New York NY
250.00,{date0},Online Retailer,Shopping,Foreign Country""".format(
        date9=(datetime.now() - timedelta(days=9)).strftime('%Y-%m-%d %H:%M:%S'),
        date8=(datetime.now() - timedelta(days=8)).strftime('%Y-%m-%d %H:%M:%S'),
        date7=(datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d %H:%M:%S'),
        date6=(datetime.now() - timedelta(days=6)).strftime('%Y-%m-%d %H:%M:%S'),
        date5=(datetime.now() - timedelta(days=5)).strftime('%Y-%m-%d %H:%M:%S'),
        date4=(datetime.now() - timedelta(days=4)).strftime('%Y-%m-%d %H:%M:%S'),
        date3=(datetime.now() - timedelta(days=3)).strftime('%Y-%m-%d %H:%M:%S'),
        date2=(datetime.now() - timedelta(days=2)).strftime('%Y-%m-%d %H:%M:%S'),
        date1=(datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d %H:%M:%S'),
        date0=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    )
    
    return csv_content

def get_analysis_data(session_id):
    """Retrieve previously processed data by session ID."""
    temp_dir = os.path.join(tempfile.gettempdir(), 'fraud_analysis')
    
    # Check for JSON file first (new format)
    json_path = os.path.join(temp_dir, f"{session_id}.json")
    logging.debug(f"Looking for analysis data at: {json_path}")
    
    if os.path.exists(json_path):
        try:
            with open(json_path, 'r') as f:
                data = json.load(f)
            return data
        except Exception as e:
            logging.error(f"Error loading JSON data: {str(e)}")
            return None
    
    # Fallback to pickle file (old format)
    pkl_path = os.path.join(temp_dir, f"{session_id}.pkl")
    logging.debug(f"Looking for analysis data at: {pkl_path}")
    
    if os.path.exists(pkl_path):
        try:
            data = pd.read_pickle(pkl_path)
            return data
        except Exception as e:
            logging.error(f"Error loading pickle data: {str(e)}")
            return None
    
    logging.warning(f"No analysis data found for session_id: {session_id}")
    return None