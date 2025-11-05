import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging

def preprocess_transaction(transaction_data):
    """
    Preprocess a single transaction for the ML model.
    
    Args:
        transaction_data: Dictionary containing transaction information
            - amount: float, transaction amount
            - merchant: string, merchant name
            - category: string, transaction category
            - location: string, transaction location
            - time: datetime object, transaction timestamp
    
    Returns:
        list: Features vector for the ML model
    """
    try:
        # Extract basic features
        amount = transaction_data.get('amount', 0)
        time = transaction_data.get('time', datetime.utcnow())
        merchant = transaction_data.get('merchant', '')
        category = transaction_data.get('category', '')
        location = transaction_data.get('location', '')
        
        # Feature 1: Normalized amount (log scale to handle skewed distribution)
        # Most amounts are small, but fraud can happen with larger amounts
        amount_feature = np.log1p(amount)  # log(1+x) to handle 0 amounts
        
        # Feature 2: Time of day (normalized to 0-1 range)
        # Fraudulent transactions often happen during unusual hours
        hour = time.hour + time.minute/60
        time_of_day = hour / 24.0
        
        # Feature 3: Distance from home (mocked)
        # In production, you'd calculate actual distance based on user's home location
        # For now, we'll randomly assign a value but make certain locations "farther"
        if 'foreign' in location.lower() or 'overseas' in location.lower():
            distance = 0.9  # High value
        elif 'online' in location.lower():
            distance = 0.5  # Medium value
        else:
            distance = 0.2  # Assume most transactions are local
            
        # Feature 4: Frequency analysis (mocked)
        # In production, you'd query recent transactions
        # For now, we'll use random values
        frequency_24h = 0.3  # Normalized frequency of transactions in last 24h
        frequency_week = 0.4  # Normalized frequency of transactions in last week
        
        # Feature 5: Merchant risk score (mocked)
        # In production, this would come from historical data
        if any(term in merchant.lower() for term in ['casino', 'gaming', 'betting']):
            merchant_risk = 0.8
        elif any(term in merchant.lower() for term in ['foreign', 'unknown']):
            merchant_risk = 0.6
        else:
            merchant_risk = 0.2
            
        # Feature 6: Category risk (mocked)
        # Some categories have higher fraud rates
        high_risk_categories = ['electronics', 'jewelry', 'cryptocurrency', 'gift card']
        medium_risk_categories = ['travel', 'entertainment', 'online services']
        
        if any(term in category.lower() for term in high_risk_categories):
            category_risk = 0.8
        elif any(term in category.lower() for term in medium_risk_categories):
            category_risk = 0.5
        else:
            category_risk = 0.2
        
        # Combine all features
        features = [
            amount_feature,
            time_of_day,
            distance,
            frequency_24h,
            frequency_week,
            merchant_risk,
            category_risk
        ]
        
        return features
        
    except Exception as e:
        logging.error(f"Error preprocessing transaction: {str(e)}")
        # Return default features in case of error
        return [0.0, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5]

def preprocess_batch(transactions_df):
    """
    Preprocess a batch of transactions for the ML model.
    
    Args:
        transactions_df: Pandas DataFrame containing multiple transactions
    
    Returns:
        DataFrame: Processed features for the ML model
    """
    try:
        # Create a copy to avoid modifying the original
        df = transactions_df.copy()
        
        # Extract features for each transaction
        processed_data = []
        for _, row in df.iterrows():
            transaction_data = {
                'amount': row.get('amount', 0),
                'merchant': row.get('merchant', ''),
                'category': row.get('category', ''),
                'location': row.get('location', ''),
                'time': row.get('time', datetime.utcnow())
            }
            features = preprocess_transaction(transaction_data)
            processed_data.append(features)
            
        # Convert to DataFrame with appropriate column names
        feature_names = [
            'amount_log', 
            'time_of_day', 
            'distance_from_home',
            'frequency_24h', 
            'frequency_week', 
            'merchant_risk',
            'category_risk'
        ]
        
        return pd.DataFrame(processed_data, columns=feature_names)
        
    except Exception as e:
        logging.error(f"Error preprocessing batch: {str(e)}")
        return pd.DataFrame()  # Return empty DataFrame in case of error
