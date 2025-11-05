🛡️ CreditCardShield

A Machine Learning–Powered Credit Card Fraud Detection Web Application

🚀 Overview

CreditCardShield is a data-driven web application that leverages machine learning algorithms to detect fraudulent credit card transactions in real time. It allows financial institutions, analysts, and users to upload transaction data, visualize analytics, and identify potentially fraudulent patterns through an intuitive dashboard.

🎯 Key Features

✅ Fraud Detection Models: Implements multiple ML models such as

Logistic Regression

Random Forest Classifier

Support Vector Machine (SVM)

Gradient Boosting

✅ Interactive Dashboard:

View key fraud detection statistics

Track transaction patterns and risk scores

Visualize results using graphs and charts

✅ Data Upload System:

Upload new transaction datasets (CSV) for prediction

Automatic preprocessing and cleaning

✅ Model Evaluation:

Accuracy, Precision, Recall, F1-score metrics

Compare model performances

✅ Database Integration (PostgreSQL):

Securely stores transaction and model results

Persistent storage for uploaded data

✅ User-Friendly Web Interface:
Built using Streamlit, with real-time interaction and seamless navigation.

🧠 Tech Stack
Layer	Technologies Used
Frontend	Streamlit (Python UI framework)
Backend	Flask / Streamlit
Machine Learning	Scikit-learn, Pandas, NumPy
Database	PostgreSQL (SQLAlchemy ORM)
Visualization	Matplotlib, Seaborn, Plotly
Deployment	Streamlit Cloud / Replit / AWS
⚙️ Installation & Setup
1️⃣ Clone the Repository
git clone https://github.com/YOUR_USERNAME/CreditCardShield.git
cd CreditCardShield

2️⃣ Create a Virtual Environment
python -m venv venv
source venv/bin/activate    # (Mac/Linux)
venv\Scripts\activate       # (Windows)

3️⃣ Install Dependencies
pip install -r requirements.txt

4️⃣ Set Up Environment Variables

Create a .env file in your root directory with your database credentials:

DATABASE_URL=postgresql+psycopg2://USERNAME:PASSWORD@HOST:PORT/DATABASE_NAME?sslmode=require

5️⃣ Run the App
streamlit run app.py


Then open the provided local URL (usually http://localhost:8501) in your browser.

🧩 Project Architecture
CreditCardShield/
│
├── app.py                     # Streamlit main app
├── utils/
│   ├── database.py             # Database initialization & queries
│   ├── preprocessing.py        # Data cleaning & transformation
│   └── model_training.py       # ML training & prediction logic
│
├── models/                     # Stored trained models
├── data/                       # Sample datasets
├── templates/                  # (if Flask used) HTML files
├── requirements.txt
└── README.md

📈 Future Enhancements

🔐 Integration with real-time transaction APIs

🤖 Deep Learning model implementation (LSTM for anomaly detection)

🧾 Role-based authentication system

☁️ Deployment on AWS with CI/CD pipeline

👩‍💻 Author
Guru Preethika Sayala


📜 License

This project is licensed under the MIT License — feel free to use and modify with proper attribution.
