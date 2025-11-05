import os
import numpy as np
import pandas as pd
import pickle
import logging
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from sklearn.preprocessing import StandardScaler

# Global model variable to store the trained model
fraud_model = None
scaler = None

def load_data():
    """Load and return the credit card fraud dataset."""
    try:
        # Try to load from static/data directory
        data_path = os.path.join('static', 'data', 'credit_card_data.csv')
        if os.path.exists(data_path):
            df = pd.read_csv(data_path)
            logging.info(f"Successfully loaded data from {data_path}")
            return df
        
        # If file doesn't exist, create a synthetic dataset
        # Note: In production, this would be loaded from a secure source
        logging.warning("No data file found, creating a synthetic dataset for model training")
        np.random.seed(42)
        
        # Create synthetic data for demonstration purposes
        n_samples = 1000
        n_features = 6
        
        # Feature names
        feature_names = ['amount', 'time_since_first_transaction', 'time_of_day', 
                          'distance_from_home', 'frequency_last_24h', 'frequency_last_week']
        
        # Generate random features
        X = np.random.rand(n_samples, n_features)
        
        # Make amount more realistic (mostly small amounts with some large outliers)
        X[:, 0] = np.exp(np.random.normal(3, 1, n_samples))  # mostly $20-30 with outliers
        
        # Generate fraud labels (imbalanced - around 5% fraudulent)
        fraud_idx = np.random.choice(n_samples, size=int(0.05 * n_samples), replace=False)
        y = np.zeros(n_samples)
        y[fraud_idx] = 1
        
        # Make fraudulent transactions have slightly different distributions
        # Higher amounts
        X[fraud_idx, 0] *= 2.5
        # More unusual times
        X[fraud_idx, 2] = np.random.normal(0.8, 0.2, len(fraud_idx))
        # Greater distance from home
        X[fraud_idx, 3] = np.random.normal(0.8, 0.15, len(fraud_idx))
        
        # Create dataframe
        df = pd.DataFrame(X, columns=feature_names)
        df['is_fraud'] = y
        
        return df
        
    except Exception as e:
        logging.error(f"Error loading data: {str(e)}")
        raise

def preprocess_data(df):
    """Preprocess the data for model training."""
    X = df.drop('is_fraud', axis=1)
    y = df['is_fraud']
    
    # Train-test split
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    
    # Scale features
    global scaler
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    return X_train_scaled, X_test_scaled, y_train, y_test

def train_model(X_train, y_train):
    """Train a Random Forest classifier for fraud detection."""
    # For simplicity, we're using Random Forest with default parameters
    # In production, you'd want to tune hyperparameters
    model = RandomForestClassifier(n_estimators=100, random_state=42, class_weight='balanced')
    model.fit(X_train, y_train)
    return model

def evaluate_model(model, X_test, y_test):
    """Evaluate the model and print performance metrics."""
    y_pred = model.predict(X_test)
    
    accuracy = accuracy_score(y_test, y_pred)
    precision = precision_score(y_test, y_pred)
    recall = recall_score(y_test, y_pred)
    f1 = f1_score(y_test, y_pred)
    
    logging.info(f"Model Evaluation Metrics:")
    logging.info(f"Accuracy: {accuracy:.4f}")
    logging.info(f"Precision: {precision:.4f}")
    logging.info(f"Recall: {recall:.4f}")
    logging.info(f"F1 Score: {f1:.4f}")
    
    return accuracy, precision, recall, f1

def save_model(model, filepath='model.pkl'):
    """Save the trained model to a file."""
    with open(filepath, 'wb') as f:
        pickle.dump(model, f)
    logging.info(f"Model saved to {filepath}")

def load_model(filepath='model.pkl'):
    """Load a trained model from a file."""
    if os.path.exists(filepath):
        with open(filepath, 'rb') as f:
            model = pickle.load(f)
        logging.info(f"Model loaded from {filepath}")
        return model
    else:
        logging.warning(f"Model file {filepath} not found")
        return None

def initialize_model():
    """Initialize the fraud detection model."""
    global fraud_model, scaler
    
    try:
        # Try to load an existing model
        fraud_model = load_model()
        
        # If no saved model, train a new one
        if fraud_model is None:
            logging.info("No saved model found. Training a new model...")
            df = load_data()
            X_train, X_test, y_train, y_test = preprocess_data(df)
            fraud_model = train_model(X_train, y_train)
            evaluate_model(fraud_model, X_test, y_test)
            save_model(fraud_model)
    
    except Exception as e:
        logging.error(f"Error initializing model: {str(e)}")
        # In case of failure, initialize a basic model
        fraud_model = RandomForestClassifier()
        scaler = StandardScaler()

def predict_fraud(features):
    """Make a fraud prediction on a transaction."""
    global fraud_model, scaler
    
    if fraud_model is None or scaler is None:
        initialize_model()
    
    # Ensure features are in the right format and scaled
    if isinstance(features, pd.DataFrame):
        features_scaled = scaler.transform(features)
    else:
        features_scaled = scaler.transform([features])[0]
    
    # Get prediction probability
    try:
        # For a single prediction
        if features_scaled.ndim == 1:
            fraud_prob = fraud_model.predict_proba(features_scaled.reshape(1, -1))[0, 1]
        else:
            fraud_prob = fraud_model.predict_proba(features_scaled)[:, 1]
        
        return fraud_prob
    
    except Exception as e:
        logging.error(f"Error making prediction: {str(e)}")
        return 0.0  # Default to low probability in case of error
