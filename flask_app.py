from flask import Flask, request, redirect, url_for, session, render_template_string, send_file, jsonify
from functools import wraps
import mysql.connector
from datetime import datetime, timedelta, date
import calendar
import bcrypt
import io
import csv
import sys
import traceback
import json
import random
import math
from decimal import Decimal
import os
from dotenv import load_dotenv

# ------------------ Load Environment Variables ---------------------
load_dotenv()

# ------------------ Flask App ---------------------
app = Flask(__name__)
# IMPORTANT: For production, use a strong, randomly generated secret key from environment variables
app.secret_key = os.environ.get('SECRET_KEY', "a_very_secret_and_random_key_for_dev_only")

# ------------------ MySQL Config ------------------
DB_CONFIG = {
    "host": "FlowNote.mysql.pythonanywhere-services.com",
    "user": "FlowNote",
    "password": os.environ.get('DB_PASSWORD', "Admin@123"),
    "database": os.environ.get('DB_NAME', "FlowNote$default"),
    "port": int(os.environ.get('DB_PORT', 3306)),
    "raise_on_warnings": True
}

# ------------------ Database Initialization ------------------
def test_database_connection():
    """Test database connection, create DB and tables if they don't exist."""
    print("--- Attempting to connect to database ---")
    try:
        conn = mysql.connector.connect(
            host=DB_CONFIG["host"],
            user=DB_CONFIG["user"],
            password=DB_CONFIG["password"],
            port=DB_CONFIG["port"]
        )
        print(f"Host: {DB_CONFIG['host']}")
        print(f"User: {DB_CONFIG['user']}")
        print(f"Database: {DB_CONFIG['database']}")
        
        cursor = conn.cursor()
        
        # Create database if not exists
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{DB_CONFIG['database']}`")
        cursor.execute(f"USE `{DB_CONFIG['database']}`")
        print("✅ Successfully connected to MySQL server.")
        
        # Create tables if not exists
        tables_to_create = {
            "users": """
                CREATE TABLE IF NOT EXISTS `users` (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    email VARCHAR(100),
                    password VARCHAR(255) NOT NULL,
                    phone VARCHAR(20),
                    currency VARCHAR(10) DEFAULT 'INR',
                    timezone VARCHAR(50) DEFAULT 'UTC',
                    avatar_url VARCHAR(255),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                )
            """,
            "accounts": """
                CREATE TABLE IF NOT EXISTS `accounts` (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT,
                    name VARCHAR(100) NOT NULL,
                    type ENUM('checking', 'savings', 'credit_card', 'loan', 'investment', 'other') NOT NULL,
                    balance DECIMAL(15, 2) DEFAULT 0,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES `users`(id) ON DELETE CASCADE
                )
            """,
            "transactions": """
                CREATE TABLE IF NOT EXISTS `transactions` (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT,
                    type ENUM('income', 'expense', 'transfer') NOT NULL,
                    amount DECIMAL(15, 2) NOT NULL,
                    category VARCHAR(100) NOT NULL,
                    subcategory VARCHAR(100),
                    description TEXT,
                    tags VARCHAR(255),
                    receipt_url VARCHAR(255),
                    date DATE NOT NULL,
                    location VARCHAR(255),
                    account_name VARCHAR(100),
                    is_recurring BOOLEAN DEFAULT FALSE,
                    recurrence_pattern ENUM('none', 'daily', 'weekly', 'monthly', 'yearly') DEFAULT 'none',
                    recurrence_end_date DATE NULL,
                    parent_transaction_id INT,
                    goal_id INT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES `users`(id) ON DELETE CASCADE,
                    FOREIGN KEY (parent_transaction_id) REFERENCES `transactions`(id) ON DELETE SET NULL,
                    FOREIGN KEY (goal_id) REFERENCES `goals`(id) ON DELETE SET NULL
                )
            """,
            "goals": """
                CREATE TABLE IF NOT EXISTS `goals` (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT,
                    name VARCHAR(200) NOT NULL,
                    description TEXT,
                    target_amount DECIMAL(15, 2) NOT NULL,
                    current_amount DECIMAL(15, 2) DEFAULT 0,
                    target_date DATE NOT NULL,
                    priority ENUM('low', 'medium', 'high') DEFAULT 'medium',
                    category VARCHAR(100),
                    is_completed BOOLEAN DEFAULT FALSE,
                    completion_date DATE NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES `users`(id) ON DELETE CASCADE
                )
            """,
            "budgets": """
                CREATE TABLE IF NOT EXISTS `budgets` (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT,
                    category VARCHAR(100) NOT NULL,
                    amount DECIMAL(15, 2) NOT NULL,
                    month INT NOT NULL,
                    year INT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES `users`(id) ON DELETE CASCADE,
                    UNIQUE KEY (user_id, category, month, year)
                )
            """,
            "bills": """
                CREATE TABLE IF NOT EXISTS `bills` (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT,
                    name VARCHAR(200) NOT NULL,
                    amount DECIMAL(15, 2) NOT NULL,
                    due_date DATE NOT NULL,
                    is_paid BOOLEAN DEFAULT FALSE,
                    paid_date DATE NULL,
                    category VARCHAR(100),
                    description TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES `users`(id) ON DELETE CASCADE
                )
            """,
            "investments": """
                CREATE TABLE IF NOT EXISTS `investments` (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT,
                    name VARCHAR(200) NOT NULL,
                    type VARCHAR(100),
                    quantity DECIMAL(15, 4) NOT NULL,
                    purchase_price DECIMAL(15, 2) NOT NULL,
                    current_price DECIMAL(15, 2) NOT NULL,
                    purchase_date DATE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES `users`(id) ON DELETE CASCADE
                )
            """
        }
        
        # Create tables
        for table_name, sql in tables_to_create.items():
            try:
                cursor.execute(sql)
                print(f"✅ Table '{table_name}' created or already exists.")
            except mysql.connector.Error as err:
                print(f"❌ Error creating table {table_name}: {err}")
        
        cursor.close()
        conn.close()
        return True
    except mysql.connector.Error as err:
        print(f"❌ Database connection error: {err}")
        return False

# Initialize database on startup
test_database_connection()

# ------------------ Utility Functions ------------------
def connect_db():
    """Connect to database with error handling."""
    try:
        return mysql.connector.connect(**DB_CONFIG)
    except mysql.connector.Error as err:
        print(f"Database connection error: {err}")
        return None

def hash_password(password):
    """Hash a password using bcrypt."""
    pword_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pword_bytes, salt).decode('utf-8')

def check_password(hashed_password, user_password):
    """Check if a password matches its hash."""
    pword_bytes = user_password.encode('utf-8')
    hashed_bytes = hashed_password.encode('utf-8')
    return bcrypt.checkpw(pword_bytes, hashed_bytes)

def get_user_id():
    """Get current user ID from session."""
    return session.get('user_id')

def generate_recurring_transactions(user_id):
    """Generate future instances of recurring transactions."""
    conn = connect_db()
    if not conn:
        return
    cursor = conn.cursor(dictionary=True)
    
    # Find recurring transactions that need to be generated
    cursor.execute("""
        SELECT * FROM transactions 
        WHERE user_id = %s AND recurrence_pattern != 'none' 
        AND (recurrence_end_date IS NULL OR recurrence_end_date > CURDATE())
        AND date < CURDATE()
        ORDER BY date DESC
    """, (user_id,))
    
    recurring_trans = cursor.fetchall()
    
    for trans in recurring_trans:
        last_date = trans['date']
        next_date = last_date
        
        while next_date < date.today():
            if trans['recurrence_pattern'] == 'daily':
                next_date += timedelta(days=1)
            elif trans['recurrence_pattern'] == 'weekly':
                next_date += timedelta(weeks=1)
            elif trans['recurrence_pattern'] == 'monthly':
                # Calculate next month and year
                year = next_date.year
                month = next_date.month + 1
                if month > 12:
                    month = 1
                    year += 1

                # Handle end of month (e.g. Jan 31 -> Feb 28)
                _, days_in_month = calendar.monthrange(year, month)
                day = min(next_date.day, days_in_month)

                next_date = next_date.replace(year=year, month=month, day=day)
            elif trans['recurrence_pattern'] == 'yearly':
                try:
                    next_date = next_date.replace(year=next_date.year + 1)
                except ValueError:
                    next_date = next_date.replace(year=next_date.year + 1, day=28)
            
            if next_date > date.today():
                break
            
            # Check if this instance already exists
            cursor.execute("""
                SELECT id FROM transactions 
                WHERE user_id = %s AND description = %s AND date = %s
            """, (user_id, f"[Recurring] {trans['description']}", next_date))
            if cursor.fetchone():
                continue

            # Insert new transaction instance
            cursor.execute("""
                INSERT INTO transactions 
                (user_id, type, amount, category, description, date, account_name, is_recurring, recurrence_pattern, goal_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (user_id, trans['type'], trans['amount'], trans['category'], 
                   f"[Recurring] {trans['description']}", next_date, trans['account_name'], 
                   True, trans['recurrence_pattern'], trans['goal_id'])
            )
            
            # Update the original transaction's date to be the last generated date
            cursor.execute("UPDATE transactions SET date = %s WHERE id = %s", (next_date, trans['id']))
    
    conn.commit()
    cursor.close()
    conn.close()

# ------------------ Validation Functions ------------------
def validate_transaction_data(data):
    """Validate transaction data."""
    required_fields = ['type', 'amount', 'category', 'description', 'date']
    
    for field in required_fields:
        if field not in data or not data[field]:
            return False, f"{field} is required"
    
    if data['type'] not in ['income', 'expense', 'transfer']:
        return False, "Invalid transaction type"
    
    try:
        amount = float(data['amount'])
        if amount <= 0:
            return False, "Amount must be positive"
    except ValueError:
        return False, "Invalid amount format"
    
    try:
        # Validate date format
        datetime.strptime(data['date'], '%Y-%m-%d')
    except ValueError:
        return False, "Invalid date format. Use YYYY-MM-DD"
    
    return True, "Valid data"

def validate_goal_data(data):
    """Validate goal data."""
    required_fields = ['name', 'target_amount', 'target_date']
    
    for field in required_fields:
        if field not in data or not data[field]:
            return False, f"{field} is required"
    
    try:
        amount = float(data['target_amount'])
        if amount <= 0:
            return False, "Target amount must be positive"
    except ValueError:
        return False, "Invalid target amount format"
    
    try:
        # Validate date format
        target_date = datetime.strptime(data['target_date'], '%Y-%m-%d').date()
        if target_date <= date.today():
            return False, "Target date must be in the future"
    except ValueError:
        return False, "Invalid date format. Use YYYY-MM-DD"
    
    if data.get('priority') and data['priority'] not in ['low', 'medium', 'high']:
        return False, "Invalid priority value"
    
    return True, "Valid data"

def validate_budget_data(data):
    """Validate budget data."""
    required_fields = ['category', 'amount', 'month', 'year']
    
    for field in required_fields:
        if field not in data or not data[field]:
            return False, f"{field} is required"
    
    try:
        amount = float(data['amount'])
        if amount <= 0:
            return False, "Amount must be positive"
    except ValueError:
        return False, "Invalid amount format"
    
    try:
        month = int(data['month'])
        year = int(data['year'])
        if month < 1 or month > 12:
            return False, "Month must be between 1 and 12"
        if year < 2000 or year > 2100:
            return False, "Year must be between 2000 and 2100"
    except ValueError:
        return False, "Invalid month or year format"
    
    return True, "Valid data"

def validate_bill_data(data):
    """Validate bill data."""
    required_fields = ['name', 'amount', 'due_date']
    
    for field in required_fields:
        if field not in data or not data[field]:
            return False, f"{field} is required"
    
    try:
        amount = float(data['amount'])
        if amount <= 0:
            return False, "Amount must be positive"
    except ValueError:
        return False, "Invalid amount format"
    
    try:
        # Validate date format
        datetime.strptime(data['due_date'], '%Y-%m-%d')
    except ValueError:
        return False, "Invalid date format. Use YYYY-MM-DD"
    
    return True, "Valid data"

def validate_investment_data(data):
    """Validate investment data."""
    required_fields = ['name', 'quantity', 'purchase_price', 'current_price', 'purchase_date']
    
    for field in required_fields:
        if field not in data or not data[field]:
            return False, f"{field} is required"
    
    try:
        quantity = float(data['quantity'])
        purchase_price = float(data['purchase_price'])
        current_price = float(data['current_price'])
        
        if quantity <= 0:
            return False, "Quantity must be positive"
        if purchase_price <= 0:
            return False, "Purchase price must be positive"
        if current_price <= 0:
            return False, "Current price must be positive"
    except ValueError:
        return False, "Invalid numeric format"
    
    try:
        # Validate date format
        datetime.strptime(data['purchase_date'], '%Y-%m-%d')
    except ValueError:
        return False, "Invalid date format. Use YYYY-MM-DD"
    
    return True, "Valid data"

# ------------------ Authentication Decorator ------------------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return jsonify({"error": "Unauthorized"}), 401
        return f(*args, **kwargs)
    return decorated_function

# ------------------ Error Handlers ------------------
@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Resource not found"}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({"error": "Internal server error"}), 500

# ------------------ HTML Template ------------------
HTML_TEMPLATE = """
        <!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Finance Tracker</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css">
    <style>
        body {
            background-color: #f8f9fa;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        }
        .sidebar {
            min-height: 100vh;
            background-color: #343a40;
            color: white;
        }
        .sidebar .nav-link {
            color: rgba(255, 255, 255, 0.8);
            padding: 1rem;
            border-radius: 0.25rem;
            margin-bottom: 0.5rem;
        }
        .sidebar .nav-link:hover, .sidebar .nav-link.active {
            color: white;
            background-color: #495057;
        }
        .main-content {
            padding: 2rem;
        }
        .card {
            border: none;
            border-radius: 0.5rem;
            box-shadow: 0 0.125rem 0.25rem rgba(0, 0, 0, 0.075);
            margin-bottom: 1.5rem;
        }
        .card-header {
            background-color: #fff;
            border-bottom: 1px solid rgba(0, 0, 0, 0.125);
            font-weight: 600;
        }
        .stat-card {
            border-left: 4px solid;
        }
        .stat-card.income {
            border-left-color: #28a745;
        }
        .stat-card.expense {
            border-left-color: #dc3545;
        }
        .stat-card.balance {
            border-left-color: #007bff;
        }
        .stat-card.net-worth {
            border-left-color: #6f42c1;
        }
        .table th {
            border-top: none;
            font-weight: 600;
            color: #495057;
        }
        .btn-primary {
            background-color: #007bff;
            border-color: #007bff;
        }
        .btn-primary:hover {
            background-color: #0069d9;
            border-color: #0069d9;
        }
        .login-container {
            max-width: 400px;
            margin: 5rem auto;
        }
        .login-card {
            border: none;
            border-radius: 0.5rem;
            box-shadow: 0 0.5rem 1rem rgba(0, 0, 0, 0.15);
        }
        .form-control:focus {
            border-color: #80bdff;
            box-shadow: 0 0 0 0.2rem rgba(0, 123, 255, 0.25);
        }
        .transaction-form {
            display: none;
        }
        .modal-content {
            border: none;
            border-radius: 0.5rem;
        }
        .modal-header {
            border-bottom: 1px solid #dee2e6;
        }
        .modal-footer {
            border-top: 1px solid #dee2e6;
        }
        .goal-progress {
            height: 10px;
        }
        .budget-progress {
            height: 8px;
        }
        .activity-item {
            padding: 0.75rem 0;
            border-bottom: 1px solid #eee;
        }
        .activity-item:last-child {
            border-bottom: none;
        }
        .activity-icon {
            width: 40px;
            height: 40px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            margin-right: 1rem;
            color: white;
        }
        .nav-tabs .nav-link {
            border: none;
            border-bottom: 2px solid transparent;
            color: #6c757d;
        }
        .nav-tabs .nav-link.active {
            color: #007bff;
            border-bottom-color: #007bff;
            background-color: transparent;
        }
        .nav-tabs .nav-link:hover {
            border-bottom-color: #dee2e6;
            color: #495057;
        }
        .currency-symbol {
            font-family: 'Arial', sans-serif;
            font-weight: normal;
        }
    </style>
</head>
<body>
    <div id="app">
        <!-- Login Page -->
        <div id="loginPage" class="container">
            <div class="login-container">
                <div class="card login-card">
                    <div class="card-header text-center py-3">
                        <h4><i class="fas fa-wallet me-2"></i>Finance Tracker</h4>
                    </div>
                    <div class="card-body p-4">
                        <ul class="nav nav-tabs mb-3" id="authTab" role="tablist">
                            <li class="nav-item" role="presentation">
                                <button class="nav-link active" id="login-tab" data-bs-toggle="tab" data-bs-target="#login" type="button" role="tab">Login</button>
                            </li>
                            <li class="nav-item" role="presentation">
                                <button class="nav-link" id="register-tab" data-bs-toggle="tab" data-bs-target="#register" type="button" role="tab">Register</button>
                            </li>
                        </ul>
                        <div class="tab-content" id="authTabContent">
                            <div class="tab-pane fade show active" id="login" role="tabpanel">
                                <form id="loginForm">
                                    <div class="mb-3">
                                        <label for="loginUsername" class="form-label">Username</label>
                                        <input type="text" class="form-control" id="loginUsername" required>
                                    </div>
                                    <div class="mb-3">
                                        <label for="loginPassword" class="form-label">Password</label>
                                        <input type="password" class="form-control" id="loginPassword" required>
                                    </div>
                                    <div class="d-grid">
                                        <button type="submit" class="btn btn-primary">Login</button>
                                    </div>
                                </form>
                            </div>
                            <div class="tab-pane fade" id="register" role="tabpanel">
                                <form id="registerForm">
                                    <div class="mb-3">
                                        <label for="registerUsername" class="form-label">Username</label>
                                        <input type="text" class="form-control" id="registerUsername" required>
                                    </div>
                                    <div class="mb-3">
                                        <label for="registerEmail" class="form-label">Email</label>
                                        <input type="email" class="form-control" id="registerEmail">
                                    </div>
                                    <div class="mb-3">
                                        <label for="registerPassword" class="form-label">Password</label>
                                        <input type="password" class="form-control" id="registerPassword" required>
                                    </div>
                                    <div class="d-grid">
                                        <button type="submit" class="btn btn-primary">Register</button>
                                    </div>
                                </form>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Main App -->
        <div id="mainApp" class="d-none">
            <div class="container-fluid">
                <div class="row">
                    <!-- Sidebar -->
                    <nav class="col-md-3 col-lg-2 d-md-block sidebar collapse">
                        <div class="position-sticky pt-3">
                            <div class="text-center mb-4">
                                <h4><i class="fas fa-wallet me-2"></i>Finance Tracker</h4>
                                <p class="mb-0">Welcome, <span id="username"></span></p>
                            </div>
                            <ul class="nav flex-column">
                                <li class="nav-item">
                                    <a class="nav-link active" href="#" data-page="dashboard">
                                        <i class="fas fa-tachometer-alt me-2"></i>Dashboard
                                    </a>
                                </li>
                                <li class="nav-item">
                                    <a class="nav-link" href="#" data-page="transactions">
                                        <i class="fas fa-exchange-alt me-2"></i>Transactions
                                    </a>
                                </li>
                                <li class="nav-item">
                                    <a class="nav-link" href="#" data-page="accounts">
                                        <i class="fas fa-university me-2"></i>Accounts
                                    </a>
                                </li>
                                <li class="nav-item">
                                    <a class="nav-link" href="#" data-page="goals">
                                        <i class="fas fa-flag me-2"></i>Goals
                                    </a>
                                </li>
                                <li class="nav-item">
                                    <a class="nav-link" href="#" data-page="budgets">
                                        <i class="fas fa-chart-pie me-2"></i>Budgets
                                    </a>
                                </li>
                                <li class="nav-item">
                                    <a class="nav-link" href="#" data-page="bills">
                                        <i class="fas fa-file-invoice-dollar me-2"></i>Bills
                                    </a>
                                </li>
                                <li class="nav-item">
                                    <a class="nav-link" href="#" data-page="investments">
                                        <i class="fas fa-chart-line me-2"></i>Investments
                                    </a>
                                </li>
                                <li class="nav-item mt-4">
                                    <a class="nav-link" href="#" id="logoutBtn">
                                        <i class="fas fa-sign-out-alt me-2"></i>Logout
                                    </a>
                                </li>
                            </ul>
                        </div>
                    </nav>

                    <!-- Main Content -->
                    <main class="col-md-9 ms-sm-auto col-lg-10 px-md-4 main-content">
                        <!-- Dashboard Page -->
                        <div id="dashboardPage" class="page-content">
                            <h2 class="mb-4">Dashboard</h2>
                            
                            <!-- Stats Cards -->
                            <div class="row mb-4">
                                <div class="col-md-3 mb-3">
                                    <div class="card stat-card net-worth">
                                        <div class="card-body">
                                            <h6 class="card-subtitle mb-2 text-muted">Net Worth</h6>
                                            <h3 class="card-title" id="netWorth"><span class="currency-symbol">&#8377;</span>0.00</h3>
                                        </div>
                                    </div>
                                </div>
                                <div class="col-md-3 mb-3">
                                    <div class="card stat-card income">
                                        <div class="card-body">
                                            <h6 class="card-subtitle mb-2 text-muted">Monthly Income</h6>
                                            <h3 class="card-title" id="monthlyIncome"><span class="currency-symbol">&#8377;</span>0.00</h3>
                                        </div>
                                    </div>
                                </div>
                                <div class="col-md-3 mb-3">
                                    <div class="card stat-card expense">
                                        <div class="card-body">
                                            <h6 class="card-subtitle mb-2 text-muted">Monthly Expense</h6>
                                            <h3 class="card-title" id="monthlyExpense"><span class="currency-symbol">&#8377;</span>0.00</h3>
                                        </div>
                                    </div>
                                </div>
                                <div class="col-md-3 mb-3">
                                    <div class="card stat-card balance">
                                        <div class="card-body">
                                            <h6 class="card-subtitle mb-2 text-muted">Monthly Balance</h6>
                                            <h3 class="card-title" id="monthlyBalance"><span class="currency-symbol">&#8377;</span>0.00</h3>
                                        </div>
                                    </div>
                                </div>
                            </div>

                            <!-- Recent Activity -->
                            <div class="card">
                                <div class="card-header">
                                    <h5 class="mb-0">Recent Activity</h5>
                                </div>
                                <div class="card-body">
                                    <div id="recentActivity">
                                        <p class="text-muted">Loading recent activity...</p>
                                    </div>
                                </div>
                            </div>
                        </div>

                        <!-- Transactions Page -->
                        <div id="transactionsPage" class="page-content d-none">
                            <div class="d-flex justify-content-between align-items-center mb-4">
                                <h2>Transactions</h2>
                                <button class="btn btn-primary" data-bs-toggle="modal" data-bs-target="#transactionModal">
                                    <i class="fas fa-plus me-2"></i>Add Transaction
                                </button>
                            </div>

                            <!-- Filters -->
                            <div class="card mb-4">
                                <div class="card-body">
                                    <div class="row">
                                        <div class="col-md-3 mb-3">
                                            <input type="text" class="form-control" id="searchFilter" placeholder="Search...">
                                        </div>
                                        <div class="col-md-3 mb-3">
                                            <input type="date" class="form-control" id="startDateFilter">
                                        </div>
                                        <div class="col-md-3 mb-3">
                                            <input type="date" class="form-control" id="endDateFilter">
                                        </div>
                                        <div class="col-md-3 mb-3">
                                            <select class="form-select" id="typeFilter">
                                                <option value="">All Types</option>
                                                <option value="income">Income</option>
                                                <option value="expense">Expense</option>
                                                <option value="transfer">Transfer</option>
                                            </select>
                                        </div>
                                    </div>
                                </div>
                            </div>

                            <!-- Transactions Table -->
                            <div class="card">
                                <div class="card-body">
                                    <div class="table-responsive">
                                        <table class="table table-hover">
                                            <thead>
                                                <tr>
                                                    <th>Date</th>
                                                    <th>Description</th>
                                                    <th>Category</th>
                                                    <th>Account</th>
                                                    <th>Type</th>
                                                    <th>Amount</th>
                                                    <th>Actions</th>
                                                </tr>
                                            </thead>
                                            <tbody id="transactionsTable">
                                                <tr>
                                                    <td colspan="7" class="text-center">Loading transactions...</td>
                                                </tr>
                                            </tbody>
                                        </table>
                                    </div>
                                </div>
                            </div>
                        </div>

                        <!-- Accounts Page -->
                        <div id="accountsPage" class="page-content d-none">
                            <div class="d-flex justify-content-between align-items-center mb-4">
                                <h2>Accounts</h2>
                                <button class="btn btn-primary" data-bs-toggle="modal" data-bs-target="#accountModal">
                                    <i class="fas fa-plus me-2"></i>Add Account
                                </button>
                            </div>

                            <div class="row" id="accountsList">
                                <div class="col-12 text-center">
                                    <p class="text-muted">Loading accounts...</p>
                                </div>
                            </div>
                        </div>

                        <!-- Goals Page -->
                        <div id="goalsPage" class="page-content d-none">
                            <div class="d-flex justify-content-between align-items-center mb-4">
                                <h2>Financial Goals</h2>
                                <button class="btn btn-primary" data-bs-toggle="modal" data-bs-target="#goalModal">
                                    <i class="fas fa-plus me-2"></i>Add Goal
                                </button>
                            </div>

                            <div class="row" id="goalsList">
                                <div class="col-12 text-center">
                                    <p class="text-muted">Loading goals...</p>
                                </div>
                            </div>
                        </div>

                        <!-- Budgets Page -->
                        <div id="budgetsPage" class="page-content d-none">
                            <div class="d-flex justify-content-between align-items-center mb-4">
                                <h2>Budgets</h2>
                                <button class="btn btn-primary" data-bs-toggle="modal" data-bs-target="#budgetModal">
                                    <i class="fas fa-plus me-2"></i>Add Budget
                                </button>
                            </div>

                            <div class="row" id="budgetsList">
                                <div class="col-12 text-center">
                                    <p class="text-muted">Loading budgets...</p>
                                </div>
                            </div>
                        </div>

                        <!-- Bills Page -->
                        <div id="billsPage" class="page-content d-none">
                            <div class="d-flex justify-content-between align-items-center mb-4">
                                <h2>Bills</h2>
                                <button class="btn btn-primary" data-bs-toggle="modal" data-bs-target="#billModal">
                                    <i class="fas fa-plus me-2"></i>Add Bill
                                </button>
                            </div>

                            <div class="row" id="billsList">
                                <div class="col-12 text-center">
                                    <p class="text-muted">Loading bills...</p>
                                </div>
                            </div>
                        </div>

                        <!-- Investments Page -->
                        <div id="investmentsPage" class="page-content d-none">
                            <div class="d-flex justify-content-between align-items-center mb-4">
                                <h2>Investments</h2>
                                <button class="btn btn-primary" data-bs-toggle="modal" data-bs-target="#investmentModal">
                                    <i class="fas fa-plus me-2"></i>Add Investment
                                </button>
                            </div>

                            <div class="row" id="investmentsList">
                                <div class="col-12 text-center">
                                    <p class="text-muted">Loading investments...</p>
                                </div>
                            </div>
                        </div>
                    </main>
                </div>
            </div>
        </div>

        <!-- Transaction Modal -->
        <div class="modal fade" id="transactionModal" tabindex="-1">
            <div class="modal-dialog">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">Add Transaction</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body">
                        <form id="transactionForm">
                            <div class="mb-3">
                                <label for="transactionType" class="form-label">Type</label>
                                <select class="form-select" id="transactionType" required>
                                    <option value="income">Income</option>
                                    <option value="expense">Expense</option>
                                    <option value="transfer">Transfer</option>
                                </select>
                            </div>
                            <div class="mb-3">
                                <label for="transactionAmount" class="form-label">Amount (&#8377;)</label>
                                <input type="number" step="0.01" class="form-control" id="transactionAmount" required>
                            </div>
                            <div class="mb-3">
                                <label for="transactionCategory" class="form-label">Category</label>
                                <input type="text" class="form-control" id="transactionCategory" required>
                            </div>
                            <div class="mb-3">
                                <label for="transactionDescription" class="form-label">Description</label>
                                <input type="text" class="form-control" id="transactionDescription" required>
                            </div>
                            <div class="mb-3">
                                <label for="transactionDate" class="form-label">Date</label>
                                <input type="date" class="form-control" id="transactionDate" required>
                            </div>
                            <div class="mb-3">
                                <label for="transactionAccount" class="form-label">Account</label>
                                <input type="text" class="form-control" id="transactionAccount" required>
                            </div>
                        </form>
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cancel</button>
                        <button type="button" class="btn btn-primary" id="saveTransaction">Save</button>
                    </div>
                </div>
            </div>
        </div>

        <!-- Account Modal -->
        <div class="modal fade" id="accountModal" tabindex="-1">
            <div class="modal-dialog">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">Add Account</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body">
                        <form id="accountForm">
                            <div class="mb-3">
                                <label for="accountName" class="form-label">Account Name</label>
                                <input type="text" class="form-control" id="accountName" required>
                            </div>
                            <div class="mb-3">
                                <label for="accountType" class="form-label">Account Type</label>
                                <select class="form-select" id="accountType" required>
                                    <option value="checking">Checking</option>
                                    <option value="savings">Savings</option>
                                    <option value="credit_card">Credit Card</option>
                                    <option value="loan">Loan</option>
                                    <option value="investment">Investment</option>
                                    <option value="other">Other</option>
                                </select>
                            </div>
                            <div class="mb-3">
                                <label for="accountBalance" class="form-label">Balance (&#8377;)</label>
                                <input type="number" step="0.01" class="form-control" id="accountBalance" required>
                            </div>
                        </form>
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cancel</button>
                        <button type="button" class="btn btn-primary" id="saveAccount">Save</button>
                    </div>
                </div>
            </div>
        </div>

        <!-- Goal Modal -->
        <div class="modal fade" id="goalModal" tabindex="-1">
            <div class="modal-dialog">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">Add Goal</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body">
                        <form id="goalForm">
                            <div class="mb-3">
                                <label for="goalName" class="form-label">Goal Name</label>
                                <input type="text" class="form-control" id="goalName" required>
                            </div>
                            <div class="mb-3">
                                <label for="goalDescription" class="form-label">Description</label>
                                <textarea class="form-control" id="goalDescription" rows="3"></textarea>
                            </div>
                            <div class="mb-3">
                                <label for="goalTargetAmount" class="form-label">Target Amount (&#8377;)</label>
                                <input type="number" step="0.01" class="form-control" id="goalTargetAmount" required>
                            </div>
                            <div class="mb-3">
                                <label for="goalTargetDate" class="form-label">Target Date</label>
                                <input type="date" class="form-control" id="goalTargetDate" required>
                            </div>
                            <div class="mb-3">
                                <label for="goalPriority" class="form-label">Priority</label>
                                <select class="form-select" id="goalPriority">
                                    <option value="low">Low</option>
                                    <option value="medium" selected>Medium</option>
                                    <option value="high">High</option>
                                </select>
                            </div>
                            <div class="mb-3">
                                <label for="goalCategory" class="form-label">Category</label>
                                <input type="text" class="form-control" id="goalCategory">
                            </div>
                        </form>
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cancel</button>
                        <button type="button" class="btn btn-primary" id="saveGoal">Save</button>
                    </div>
                </div>
            </div>
        </div>

        <!-- Budget Modal -->
        <div class="modal fade" id="budgetModal" tabindex="-1">
            <div class="modal-dialog">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">Add Budget</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body">
                        <form id="budgetForm">
                            <div class="mb-3">
                                <label for="budgetCategory" class="form-label">Category</label>
                                <input type="text" class="form-control" id="budgetCategory" required>
                            </div>
                            <div class="mb-3">
                                <label for="budgetAmount" class="form-label">Budget Amount (&#8377;)</label>
                                <input type="number" step="0.01" class="form-control" id="budgetAmount" required>
                            </div>
                            <div class="mb-3">
                                <label for="budgetMonth" class="form-label">Month</label>
                                <select class="form-select" id="budgetMonth" required>
                                    <option value="1">January</option>
                                    <option value="2">February</option>
                                    <option value="3">March</option>
                                    <option value="4">April</option>
                                    <option value="5">May</option>
                                    <option value="6">June</option>
                                    <option value="7">July</option>
                                    <option value="8">August</option>
                                    <option value="9">September</option>
                                    <option value="10">October</option>
                                    <option value="11">November</option>
                                    <option value="12">December</option>
                                </select>
                            </div>
                            <div class="mb-3">
                                <label for="budgetYear" class="form-label">Year</label>
                                <input type="number" class="form-control" id="budgetYear" min="2000" max="2100" required>
                            </div>
                        </form>
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cancel</button>
                        <button type="button" class="btn btn-primary" id="saveBudget">Save</button>
                    </div>
                </div>
            </div>
        </div>

        <!-- Bill Modal -->
        <div class="modal fade" id="billModal" tabindex="-1">
            <div class="modal-dialog">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">Add Bill</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body">
                        <form id="billForm">
                            <div class="mb-3">
                                <label for="billName" class="form-label">Bill Name</label>
                                <input type="text" class="form-control" id="billName" required>
                            </div>
                            <div class="mb-3">
                                <label for="billAmount" class="form-label">Amount (&#8377;)</label>
                                <input type="number" step="0.01" class="form-control" id="billAmount" required>
                            </div>
                            <div class="mb-3">
                                <label for="billDueDate" class="form-label">Due Date</label>
                                <input type="date" class="form-control" id="billDueDate" required>
                            </div>
                            <div class="mb-3">
                                <label for="billCategory" class="form-label">Category</label>
                                <input type="text" class="form-control" id="billCategory">
                            </div>
                            <div class="mb-3">
                                <label for="billDescription" class="form-label">Description</label>
                                <textarea class="form-control" id="billDescription" rows="3"></textarea>
                            </div>
                        </form>
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cancel</button>
                        <button type="button" class="btn btn-primary" id="saveBill">Save</button>
                    </div>
                </div>
            </div>
        </div>

        <!-- Investment Modal -->
        <div class="modal fade" id="investmentModal" tabindex="-1">
            <div class="modal-dialog">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">Add Investment</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body">
                        <form id="investmentForm">
                            <div class="mb-3">
                                <label for="investmentName" class="form-label">Investment Name</label>
                                <input type="text" class="form-control" id="investmentName" required>
                            </div>
                            <div class="mb-3">
                                <label for="investmentType" class="form-label">Type</label>
                                <input type="text" class="form-control" id="investmentType">
                            </div>
                            <div class="mb-3">
                                <label for="investmentQuantity" class="form-label">Quantity</label>
                                <input type="number" step="0.0001" class="form-control" id="investmentQuantity" required>
                            </div>
                            <div class="mb-3">
                                <label for="investmentPurchasePrice" class="form-label">Purchase Price (&#8377;)</label>
                                <input type="number" step="0.01" class="form-control" id="investmentPurchasePrice" required>
                            </div>
                            <div class="mb-3">
                                <label for="investmentCurrentPrice" class="form-label">Current Price (&#8377;)</label>
                                <input type="number" step="0.01" class="form-control" id="investmentCurrentPrice" required>
                            </div>
                            <div class="mb-3">
                                <label for="investmentPurchaseDate" class="form-label">Purchase Date</label>
                                <input type="date" class="form-control" id="investmentPurchaseDate" required>
                            </div>
                        </form>
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cancel</button>
                        <button type="button" class="btn btn-primary" id="saveInvestment">Save</button>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <!-- Bootstrap JS -->
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        // Global variables
        let currentPage = 'dashboard';
        let authToken = null;
        let currencySymbol = '&#8377;'; // Using HTML entity for rupee symbol

        // Currency formatting function
        function formatCurrency(amount) {
            return `${currencySymbol}${parseFloat(amount).toFixed(2)}`;
        }

        // DOM elements
        const loginPage = document.getElementById('loginPage');
        const mainApp = document.getElementById('mainApp');
        const loginForm = document.getElementById('loginForm');
        const registerForm = document.getElementById('registerForm');
        const logoutBtn = document.getElementById('logoutBtn');
        const usernameSpan = document.getElementById('username');

        // Page elements
        const pages = {
            dashboard: document.getElementById('dashboardPage'),
            transactions: document.getElementById('transactionsPage'),
            accounts: document.getElementById('accountsPage'),
            goals: document.getElementById('goalsPage'),
            budgets: document.getElementById('budgetsPage'),
            bills: document.getElementById('billsPage'),
            investments: document.getElementById('investmentsPage')
        };

        // Navigation links
        const navLinks = document.querySelectorAll('.sidebar .nav-link[data-page]');

        // Initialize app
        document.addEventListener('DOMContentLoaded', function() {
            // Check if user is logged in
            if (sessionStorage.getItem('username')) {
                showMainApp();
            }

            // Set today's date as default for date inputs
            const today = new Date().toISOString().split('T')[0];
            document.getElementById('transactionDate').value = today;
            document.getElementById('billDueDate').value = today;
            document.getElementById('investmentPurchaseDate').value = today;
            document.getElementById('goalTargetDate').min = today;
            
            // Set current month and year for budget
            const currentMonth = new Date().getMonth() + 1;
            const currentYear = new Date().getFullYear();
            document.getElementById('budgetMonth').value = currentMonth;
            document.getElementById('budgetYear').value = currentYear;

            // Event listeners
            loginForm.addEventListener('submit', handleLogin);
            registerForm.addEventListener('submit', handleRegister);
            logoutBtn.addEventListener('click', handleLogout);

            // Navigation
            navLinks.forEach(link => {
                link.addEventListener('click', function(e) {
                    e.preventDefault();
                    const page = this.getAttribute('data-page');
                    navigateToPage(page);
                });
            });

            // Form submissions
            document.getElementById('saveTransaction').addEventListener('click', saveTransaction);
            document.getElementById('saveAccount').addEventListener('click', saveAccount);
            document.getElementById('saveGoal').addEventListener('click', saveGoal);
            document.getElementById('saveBudget').addEventListener('click', saveBudget);
            document.getElementById('saveBill').addEventListener('click', saveBill);
            document.getElementById('saveInvestment').addEventListener('click', saveInvestment);

            // Transaction filters
            document.getElementById('searchFilter').addEventListener('input', loadTransactions);
            document.getElementById('startDateFilter').addEventListener('change', loadTransactions);
            document.getElementById('endDateFilter').addEventListener('change', loadTransactions);
            document.getElementById('typeFilter').addEventListener('change', loadTransactions);
        });

        // Authentication functions
        function handleLogin(e) {
            e.preventDefault();
            const username = document.getElementById('loginUsername').value;
            const password = document.getElementById('loginPassword').value;

            fetch('/api/login', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ username, password })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    sessionStorage.setItem('username', username);
                    showMainApp();
                } else {
                    alert(data.message || 'Login failed');
                }
            })
            .catch(error => {
                console.error('Login error:', error);
                alert('An error occurred during login');
            });
        }

        function handleRegister(e) {
            e.preventDefault();
            const username = document.getElementById('registerUsername').value;
            const email = document.getElementById('registerEmail').value;
            const password = document.getElementById('registerPassword').value;

            fetch('/api/register', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ username, email, password })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    alert('Registration successful! Please login.');
                    document.getElementById('login-tab').click();
                } else {
                    alert(data.message || 'Registration failed');
                }
            })
            .catch(error => {
                console.error('Registration error:', error);
                alert('An error occurred during registration');
            });
        }

        function handleLogout() {
            fetch('/api/logout', {
                method: 'POST'
            })
            .then(response => response.json())
            .then(data => {
                sessionStorage.removeItem('username');
                showLoginPage();
            })
            .catch(error => {
                console.error('Logout error:', error);
                sessionStorage.removeItem('username');
                showLoginPage();
            });
        }

        function showMainApp() {
            const username = sessionStorage.getItem('username');
            usernameSpan.textContent = username;
            loginPage.classList.add('d-none');
            mainApp.classList.remove('d-none');
            loadDashboardData();
        }

        function showLoginPage() {
            loginPage.classList.remove('d-none');
            mainApp.classList.add('d-none');
        }

        // Navigation
        function navigateToPage(page) {
            // Update active nav link
            navLinks.forEach(link => {
                link.classList.remove('active');
                if (link.getAttribute('data-page') === page) {
                    link.classList.add('active');
                }
            });

            // Hide all pages
            Object.values(pages).forEach(page => {
                page.classList.add('d-none');
            });

            // Show selected page
            if (pages[page]) {
                pages[page].classList.remove('d-none');
                currentPage = page;

                // Load page-specific data
                switch (page) {
                    case 'dashboard':
                        loadDashboardData();
                        break;
                    case 'transactions':
                        loadTransactions();
                        break;
                    case 'accounts':
                        loadAccounts();
                        break;
                    case 'goals':
                        loadGoals();
                        break;
                    case 'budgets':
                        loadBudgets();
                        break;
                    case 'bills':
                        loadBills();
                        break;
                    case 'investments':
                        loadInvestments();
                        break;
                }
            }
        }

        // Data loading functions
        function loadDashboardData() {
            fetch('/api/dashboard-data')
                .then(response => response.json())
                .then(data => {
                    document.getElementById('netWorth').innerHTML = formatCurrency(data.net_worth);
                    document.getElementById('monthlyIncome').innerHTML = formatCurrency(data.monthly_income);
                    document.getElementById('monthlyExpense').innerHTML = formatCurrency(data.monthly_expense);
                    document.getElementById('monthlyBalance').innerHTML = formatCurrency(data.monthly_balance);
                })
                .catch(error => {
                    console.error('Dashboard data error:', error);
                });

            fetch('/api/recent-activity')
                .then(response => response.json())
                .then(data => {
                    const activityHtml = data.map(item => `
                        <div class="activity-item d-flex align-items-center">
                            <div class="activity-icon" style="background-color: ${item.color};">
                                <i class="${item.icon}"></i>
                            </div>
                            <div class="flex-grow-1">
                                <div class="fw-bold">${item.description}</div>
                                <small class="text-muted">${new Date(item.created_at).toLocaleDateString()}</small>
                            </div>
                            <div class="text-end">
                                ${item.amount ? `<div class="fw-bold">${formatCurrency(item.amount)}</div>` : ''}
                            </div>
                        </div>
                    `).join('');
                    document.getElementById('recentActivity').innerHTML = activityHtml || '<p class="text-muted">No recent activity</p>';
                })
                .catch(error => {
                    console.error('Recent activity error:', error);
                });
        }

        function loadTransactions() {
            const search = document.getElementById('searchFilter').value;
            const startDate = document.getElementById('startDateFilter').value;
            const endDate = document.getElementById('endDateFilter').value;
            const type = document.getElementById('typeFilter').value;

            let url = '/api/transactions?';
            const params = new URLSearchParams();
            if (search) params.append('search', search);
            if (startDate) params.append('start_date', startDate);
            if (endDate) params.append('end_date', endDate);
            if (type) params.append('type', type);
            url += params.toString();

            fetch(url)
                .then(response => response.json())
                .then(data => {
                    const transactionsHtml = data.map(transaction => `
                        <tr>
                            <td>${transaction.date}</td>
                            <td>${transaction.description}</td>
                            <td>${transaction.category}</td>
                            <td>${transaction.account_name}</td>
                            <td><span class="badge bg-${transaction.type === 'income' ? 'success' : transaction.type === 'expense' ? 'danger' : 'primary'}">${transaction.type}</span></td>
                            <td class="fw-bold ${transaction.type === 'income' ? 'text-success' : 'text-danger'}">
                                ${transaction.type === 'income' ? '+' : '-'}${formatCurrency(transaction.amount)}
                            </td>
                            <td>
                                <button class="btn btn-sm btn-outline-primary me-1" onclick="editTransaction(${transaction.id})">
                                    <i class="fas fa-edit"></i>
                                </button>
                                <button class="btn btn-sm btn-outline-danger" onclick="deleteTransaction(${transaction.id})">
                                    <i class="fas fa-trash"></i>
                                </button>
                            </td>
                        </tr>
                    `).join('');
                    document.getElementById('transactionsTable').innerHTML = transactionsHtml || '<tr><td colspan="7" class="text-center">No transactions found</td></tr>';
                })
                .catch(error => {
                    console.error('Transactions error:', error);
                    document.getElementById('transactionsTable').innerHTML = '<tr><td colspan="7" class="text-center text-danger">Error loading transactions</td></tr>';
                });
        }

        function loadAccounts() {
            fetch('/api/accounts')
                .then(response => response.json())
                .then(data => {
                    const accountsHtml = data.map(account => `
                        <div class="col-md-4 mb-3">
                            <div class="card">
                                <div class="card-body">
                                    <h5 class="card-title">${account.name}</h5>
                                    <p class="card-text">
                                        <span class="badge bg-secondary">${account.type}</span><br>
                                        Balance: <span class="fw-bold">${formatCurrency(account.balance)}</span>
                                    </p>
                                    <div class="d-flex justify-content-between">
                                        <button class="btn btn-sm btn-outline-primary" onclick="editAccount(${account.id})">
                                            <i class="fas fa-edit"></i>
                                        </button>
                                        <button class="btn btn-sm btn-outline-danger" onclick="deleteAccount(${account.id})">
                                            <i class="fas fa-trash"></i>
                                        </button>
                                    </div>
                                </div>
                            </div>
                        </div>
                    `).join('');
                    document.getElementById('accountsList').innerHTML = accountsHtml || '<div class="col-12 text-center"><p class="text-muted">No accounts found</p></div>';
                })
                .catch(error => {
                    console.error('Accounts error:', error);
                    document.getElementById('accountsList').innerHTML = '<div class="col-12 text-center text-danger">Error loading accounts</div>';
                });
        }

        function loadGoals() {
            fetch('/api/goals')
                .then(response => response.json())
                .then(data => {
                    const goalsHtml = data.map(goal => `
                        <div class="col-md-4 mb-3">
                            <div class="card">
                                <div class="card-body">
                                    <h5 class="card-title">${goal.name}</h5>
                                    <p class="card-text">${goal.description || ''}</p>
                                    <div class="mb-2">
                                        <div class="d-flex justify-content-between">
                                            <small>Progress</small>
                                            <small>${goal.progress_percentage.toFixed(1)}%</small>
                                        </div>
                                        <div class="progress goal-progress">
                                            <div class="progress-bar" role="progressbar" style="width: ${goal.progress_percentage}%"></div>
                                        </div>
                                    </div>
                                    <p class="card-text">
                                        <small>Target: ${formatCurrency(goal.target_amount)}</small><br>
                                        <small>Current: ${formatCurrency(goal.current_amount)}</small><br>
                                        <small>Due: ${goal.target_date}</small>
                                    </p>
                                    <div class="d-flex justify-content-between">
                                        <button class="btn btn-sm btn-outline-success" onclick="contributeToGoal(${goal.id})">
                                            <i class="fas fa-plus"></i> Contribute
                                        </button>
                                        <div>
                                            <button class="btn btn-sm btn-outline-primary me-1" onclick="editGoal(${goal.id})">
                                                <i class="fas fa-edit"></i>
                                            </button>
                                            <button class="btn btn-sm btn-outline-danger" onclick="deleteGoal(${goal.id})">
                                                <i class="fas fa-trash"></i>
                                            </button>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    `).join('');
                    document.getElementById('goalsList').innerHTML = goalsHtml || '<div class="col-12 text-center"><p class="text-muted">No goals found</p></div>';
                })
                .catch(error => {
                    console.error('Goals error:', error);
                    document.getElementById('goalsList').innerHTML = '<div class="col-12 text-center text-danger">Error loading goals</div>';
                });
        }

        function loadBudgets() {
            fetch('/api/budgets')
                .then(response => response.json())
                .then(data => {
                    const budgetsHtml = data.map(budget => `
                        <div class="col-md-4 mb-3">
                            <div class="card">
                                <div class="card-body">
                                    <h5 class="card-title">${budget.category}</h5>
                                    <p class="card-text">
                                        Budget: <span class="fw-bold">${formatCurrency(budget.amount)}</span><br>
                                        Spent: <span class="fw-bold text-danger">${formatCurrency(budget.spent)}</span><br>
                                        Remaining: <span class="fw-bold text-success">${formatCurrency(budget.remaining)}</span>
                                    </p>
                                    <div class="mb-2">
                                        <div class="d-flex justify-content-between">
                                            <small>Used</small>
                                            <small>${budget.percentage_spent.toFixed(1)}%</small>
                                        </div>
                                        <div class="progress budget-progress">
                                            <div class="progress-bar bg-${budget.status === 'good' ? 'success' : budget.status === 'warning' ? 'warning' : 'danger'}" role="progressbar" style="width: ${budget.percentage_spent}%"></div>
                                        </div>
                                    </div>
                                    <div class="d-flex justify-content-between">
                                        <button class="btn btn-sm btn-outline-primary me-1" onclick="editBudget(${budget.id})">
                                            <i class="fas fa-edit"></i>
                                        </button>
                                        <button class="btn btn-sm btn-outline-danger" onclick="deleteBudget(${budget.id})">
                                            <i class="fas fa-trash"></i>
                                        </button>
                                    </div>
                                </div>
                            </div>
                        </div>
                    `).join('');
                    document.getElementById('budgetsList').innerHTML = budgetsHtml || '<div class="col-12 text-center"><p class="text-muted">No budgets found</p></div>';
                })
                .catch(error => {
                    console.error('Budgets error:', error);
                    document.getElementById('budgetsList').innerHTML = '<div class="col-12 text-center text-danger">Error loading budgets</div>';
                });
        }

        function loadBills() {
            fetch('/api/bills')
                .then(response => response.json())
                .then(data => {
                    const billsHtml = data.map(bill => `
                        <div class="col-md-4 mb-3">
                            <div class="card">
                                <div class="card-body">
                                    <h5 class="card-title">${bill.name}</h5>
                                    <p class="card-text">
                                        <span class="badge bg-${bill.is_paid ? 'success' : 'warning'}">${bill.is_paid ? 'Paid' : 'Unpaid'}</span><br>
                                        Amount: <span class="fw-bold">${formatCurrency(bill.amount)}</span><br>
                                        Due: <span class="fw-bold">${bill.due_date}</span>
                                    </p>
                                    <div class="d-flex justify-content-between">
                                        <button class="btn btn-sm btn-outline-success" onclick="markBillPaid(${bill.id})" ${bill.is_paid ? 'disabled' : ''}>
                                            <i class="fas fa-check"></i> Mark Paid
                                        </button>
                                        <div>
                                            <button class="btn btn-sm btn-outline-primary me-1" onclick="editBill(${bill.id})">
                                                <i class="fas fa-edit"></i>
                                            </button>
                                            <button class="btn btn-sm btn-outline-danger" onclick="deleteBill(${bill.id})">
                                                <i class="fas fa-trash"></i>
                                            </button>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    `).join('');
                    document.getElementById('billsList').innerHTML = billsHtml || '<div class="col-12 text-center"><p class="text-muted">No bills found</p></div>';
                })
                .catch(error => {
                    console.error('Bills error:', error);
                    document.getElementById('billsList').innerHTML = '<div class="col-12 text-center text-danger">Error loading bills</div>';
                });
        }

        function loadInvestments() {
            fetch('/api/investments')
                .then(response => response.json())
                .then(data => {
                    const investmentsHtml = data.map(investment => {
                        const totalValue = investment.quantity * investment.current_price;
                        const totalCost = investment.quantity * investment.purchase_price;
                        const profit = totalValue - totalCost;
                        const profitPercentage = (profit / totalCost) * 100;
                        
                        return `
                        <div class="col-md-4 mb-3">
                            <div class="card">
                                <div class="card-body">
                                    <h5 class="card-title">${investment.name}</h5>
                                    <p class="card-text">
                                        <span class="badge bg-secondary">${investment.type}</span><br>
                                        Quantity: <span class="fw-bold">${investment.quantity}</span><br>
                                        Purchase Price: <span class="fw-bold">${formatCurrency(investment.purchase_price)}</span><br>
                                        Current Price: <span class="fw-bold">${formatCurrency(investment.current_price)}</span><br>
                                        Total Value: <span class="fw-bold">${formatCurrency(totalValue)}</span><br>
                                        Profit/Loss: <span class="fw-bold ${profit >= 0 ? 'text-success' : 'text-danger'}">${formatCurrency(profit)} (${profitPercentage.toFixed(2)}%)</span>
                                    </p>
                                    <div class="d-flex justify-content-between">
                                        <button class="btn btn-sm btn-outline-primary me-1" onclick="editInvestment(${investment.id})">
                                            <i class="fas fa-edit"></i>
                                        </button>
                                        <button class="btn btn-sm btn-outline-danger" onclick="deleteInvestment(${investment.id})">
                                            <i class="fas fa-trash"></i>
                                        </button>
                                    </div>
                                </div>
                            </div>
                        </div>
                    `}).join('');
                    document.getElementById('investmentsList').innerHTML = investmentsHtml || '<div class="col-12 text-center"><p class="text-muted">No investments found</p></div>';
                })
                .catch(error => {
                    console.error('Investments error:', error);
                    document.getElementById('investmentsList').innerHTML = '<div class="col-12 text-center text-danger">Error loading investments</div>';
                });
        }

        // Save functions
        function saveTransaction() {
            const data = {
                type: document.getElementById('transactionType').value,
                amount: document.getElementById('transactionAmount').value,
                category: document.getElementById('transactionCategory').value,
                description: document.getElementById('transactionDescription').value,
                date: document.getElementById('transactionDate').value,
                account_name: document.getElementById('transactionAccount').value
            };

            fetch('/api/add-transaction', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(data)
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    bootstrap.Modal.getInstance(document.getElementById('transactionModal')).hide();
                    document.getElementById('transactionForm').reset();
                    if (currentPage === 'transactions') {
                        loadTransactions();
                    } else if (currentPage === 'dashboard') {
                        loadDashboardData();
                    }
                    alert('Transaction added successfully!');
                } else {
                    alert(data.message || 'Failed to add transaction');
                }
            })
            .catch(error => {
                console.error('Save transaction error:', error);
                alert('An error occurred while saving transaction');
            });
        }

        function saveAccount() {
            const data = {
                name: document.getElementById('accountName').value,
                type: document.getElementById('accountType').value,
                balance: document.getElementById('accountBalance').value
            };

            fetch('/api/add-account', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(data)
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    bootstrap.Modal.getInstance(document.getElementById('accountModal')).hide();
                    document.getElementById('accountForm').reset();
                    if (currentPage === 'accounts') {
                        loadAccounts();
                    }
                    alert('Account added successfully!');
                } else {
                    alert(data.message || 'Failed to add account');
                }
            })
            .catch(error => {
                console.error('Save account error:', error);
                alert('An error occurred while saving account');
            });
        }

        function saveGoal() {
            const data = {
                name: document.getElementById('goalName').value,
                description: document.getElementById('goalDescription').value,
                target_amount: document.getElementById('goalTargetAmount').value,
                target_date: document.getElementById('goalTargetDate').value,
                priority: document.getElementById('goalPriority').value,
                category: document.getElementById('goalCategory').value
            };

            fetch('/api/add-goal', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(data)
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    bootstrap.Modal.getInstance(document.getElementById('goalModal')).hide();
                    document.getElementById('goalForm').reset();
                    if (currentPage === 'goals') {
                        loadGoals();
                    }
                    alert('Goal added successfully!');
                } else {
                    alert(data.message || 'Failed to add goal');
                }
            })
            .catch(error => {
                console.error('Save goal error:', error);
                alert('An error occurred while saving goal');
            });
        }

        function saveBudget() {
            const data = {
                category: document.getElementById('budgetCategory').value,
                amount: document.getElementById('budgetAmount').value,
                month: document.getElementById('budgetMonth').value,
                year: document.getElementById('budgetYear').value
            };

            fetch('/api/add-budget', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(data)
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    bootstrap.Modal.getInstance(document.getElementById('budgetModal')).hide();
                    document.getElementById('budgetForm').reset();
                    if (currentPage === 'budgets') {
                        loadBudgets();
                    }
                    alert(data.message);
                } else {
                    alert(data.message || 'Failed to add budget');
                }
            })
            .catch(error => {
                console.error('Save budget error:', error);
                alert('An error occurred while saving budget');
            });
        }

        function saveBill() {
            const data = {
                name: document.getElementById('billName').value,
                amount: document.getElementById('billAmount').value,
                due_date: document.getElementById('billDueDate').value,
                category: document.getElementById('billCategory').value,
                description: document.getElementById('billDescription').value
            };

            fetch('/api/add-bill', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(data)
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    bootstrap.Modal.getInstance(document.getElementById('billModal')).hide();
                    document.getElementById('billForm').reset();
                    if (currentPage === 'bills') {
                        loadBills();
                    }
                    alert('Bill added successfully!');
                } else {
                    alert(data.message || 'Failed to add bill');
                }
            })
            .catch(error => {
                console.error('Save bill error:', error);
                alert('An error occurred while saving bill');
            });
        }

        function saveInvestment() {
            const data = {
                name: document.getElementById('investmentName').value,
                type: document.getElementById('investmentType').value,
                quantity: document.getElementById('investmentQuantity').value,
                purchase_price: document.getElementById('investmentPurchasePrice').value,
                current_price: document.getElementById('investmentCurrentPrice').value,
                purchase_date: document.getElementById('investmentPurchaseDate').value
            };

            fetch('/api/add-investment', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(data)
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    bootstrap.Modal.getInstance(document.getElementById('investmentModal')).hide();
                    document.getElementById('investmentForm').reset();
                    if (currentPage === 'investments') {
                        loadInvestments();
                    }
                    alert('Investment added successfully!');
                } else {
                    alert(data.message || 'Failed to add investment');
                }
            })
            .catch(error => {
                console.error('Save investment error:', error);
                alert('An error occurred while saving investment');
            });
        }

        // Delete functions (placeholder implementations)
        function deleteTransaction(id) {
            if (confirm('Are you sure you want to delete this transaction?')) {
                fetch(`/api/delete-transaction/${id}`, {
                    method: 'DELETE'
                })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        loadTransactions();
                        alert('Transaction deleted successfully!');
                    } else {
                        alert('Failed to delete transaction');
                    }
                })
                .catch(error => {
                    console.error('Delete transaction error:', error);
                    alert('An error occurred while deleting transaction');
                });
            }
        }

        function deleteAccount(id) {
            if (confirm('Are you sure you want to delete this account?')) {
                fetch(`/api/delete-account/${id}`, {
                    method: 'DELETE'
                })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        loadAccounts();
                        alert('Account deleted successfully!');
                    } else {
                        alert('Failed to delete account');
                    }
                })
                .catch(error => {
                    console.error('Delete account error:', error);
                    alert('An error occurred while deleting account');
                });
            }
        }

        function deleteGoal(id) {
            if (confirm('Are you sure you want to delete this goal?')) {
                fetch(`/api/delete-goal/${id}`, {
                    method: 'DELETE'
                })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        loadGoals();
                        alert('Goal deleted successfully!');
                    } else {
                        alert('Failed to delete goal');
                    }
                })
                .catch(error => {
                    console.error('Delete goal error:', error);
                    alert('An error occurred while deleting goal');
                });
            }
        }

        function deleteBudget(id) {
            if (confirm('Are you sure you want to delete this budget?')) {
                fetch(`/api/delete-budget/${id}`, {
                    method: 'DELETE'
                })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        loadBudgets();
                        alert('Budget deleted successfully!');
                    } else {
                        alert('Failed to delete budget');
                    }
                })
                .catch(error => {
                    console.error('Delete budget error:', error);
                    alert('An error occurred while deleting budget');
                });
            }
        }

        function deleteBill(id) {
            if (confirm('Are you sure you want to delete this bill?')) {
                fetch(`/api/delete-bill/${id}`, {
                    method: 'DELETE'
                })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        loadBills();
                        alert('Bill deleted successfully!');
                    } else {
                        alert('Failed to delete bill');
                    }
                })
                .catch(error => {
                    console.error('Delete bill error:', error);
                    alert('An error occurred while deleting bill');
                });
            }
        }

        function deleteInvestment(id) {
            if (confirm('Are you sure you want to delete this investment?')) {
                fetch(`/api/delete-investment/${id}`, {
                    method: 'DELETE'
                })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        loadInvestments();
                        alert('Investment deleted successfully!');
                    } else {
                        alert('Failed to delete investment');
                    }
                })
                .catch(error => {
                    console.error('Delete investment error:', error);
                    alert('An error occurred while deleting investment');
                });
            }
        }

        // Placeholder functions for edit operations
        function editTransaction(id) {
            alert('Edit transaction functionality would be implemented here');
        }

        function editAccount(id) {
            alert('Edit account functionality would be implemented here');
        }

        function editGoal(id) {
            alert('Edit goal functionality would be implemented here');
        }

        function editBudget(id) {
            alert('Edit budget functionality would be implemented here');
        }

        function editBill(id) {
            alert('Edit bill functionality would be implemented here');
        }

        function editInvestment(id) {
            alert('Edit investment functionality would be implemented here');
        }

        function contributeToGoal(id) {
            const amount = prompt('Enter contribution amount:');
            if (amount && !isNaN(amount) && parseFloat(amount) > 0) {
                const accountName = prompt('Enter account name:');
                if (accountName) {
                    fetch(`/api/contribute-to-goal/${id}`, {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json'
                        },
                        body: JSON.stringify({ amount, account_name: accountName })
                    })
                    .then(response => response.json())
                    .then(data => {
                        if (data.success) {
                            loadGoals();
                            alert('Contribution added successfully!');
                        } else {
                            alert(data.message || 'Failed to add contribution');
                        }
                    })
                    .catch(error => {
                        console.error('Contribute to goal error:', error);
                        alert('An error occurred while adding the contribution');
                    });
                }
            }
        }

        function markBillPaid(id) {
            fetch(`/api/mark-bill-paid/${id}`, {
                method: 'POST'
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    loadBills();
                    alert('Bill marked as paid!');
                } else {
                    alert('Failed to mark bill as paid');
                }
            })
            .catch(error => {
                console.error('Mark bill paid error:', error);
                alert('An error occurred while marking the bill as paid');
            });
        }
    </script>
</body>
</html>
"""

# ------------------ Route Handlers ------------------
@app.route('/')
def index():
    """Main entry point - serves the SPA shell."""
    return render_template_string(HTML_TEMPLATE)

# ------------------ Authentication Routes ------------------
@app.route('/api/login', methods=['POST'])
def login():
    """Handle login via API endpoint."""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({"success": False, "message": "Username and password are required"}), 400
    
    conn = connect_db()
    if not conn:
        return jsonify({"success": False, "message": "Database connection failed"}), 500
        
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if user and check_password(user['password'], password):
        session['user_id'] = user['id']
        session['username'] = user['username']
        return jsonify({"success": True, "message": "Login successful"})
    else:
        return jsonify({"success": False, "message": "Invalid username or password"}), 401

@app.route('/api/register', methods=['POST'])
def register():
    """Handle registration via API endpoint."""
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({"success": False, "message": "Username and password are required"}), 400
    
    if len(password) < 6:
        return jsonify({"success": False, "message": "Password must be at least 6 characters"}), 400
    
    conn = connect_db()
    if not conn:
        return jsonify({"success": False, "message": "Database connection failed"}), 500
        
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id FROM users WHERE username = %s", (username,))
    if cursor.fetchone():
        cursor.close()
        conn.close()
        return jsonify({"success": False, "message": "Username already exists"}), 409
    
    hashed_password = hash_password(password)
    cursor.execute(
        "INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
        (username, email, hashed_password)
    )
    user_id = cursor.lastrowid
    
    # Create default accounts for new user
    cursor.execute("INSERT INTO accounts (user_id, name, type) VALUES (%s, %s, %s)", (user_id, "Cash", "other"))
    cursor.execute("INSERT INTO accounts (user_id, name, type) VALUES (%s, %s, %s)", (user_id, "Bank Account", "checking"))
    
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({"success": True, "message": "Registration successful! Please login."})

@app.route('/api/logout', methods=['POST'])
def logout():
    """Handle logout via API endpoint."""
    session.clear()
    return jsonify({"success": True, "message": "Logout successful"})

# ------------------ Dashboard Routes ------------------
@app.route('/api/dashboard-data')
@login_required
def dashboard_data():
    """Provide data for the dashboard."""
    user_id = get_user_id()
    generate_recurring_transactions(user_id)

    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    cursor = conn.cursor(dictionary=True)
    
    # --- Net Worth Calculation ---
    cursor.execute("SELECT SUM(balance) as total FROM accounts WHERE user_id = %s AND is_active = TRUE", (user_id,))
    accounts_total = cursor.fetchone()['total'] or 0
    cursor.execute("SELECT SUM(quantity * current_price) as total FROM investments WHERE user_id = %s", (user_id,))
    investments_total = cursor.fetchone()['total'] or 0
    total_assets = accounts_total + investments_total
    cursor.execute("SELECT SUM(balance) as total FROM accounts WHERE user_id = %s AND is_active = TRUE AND type IN ('credit_card', 'loan')", (user_id,))
    total_liabilities = cursor.fetchone()['total'] or 0
    net_worth = total_assets - total_liabilities
    
    # --- Goals Progress ---
    cursor.execute("SELECT SUM(current_amount) / SUM(target_amount) * 100 as progress FROM goals WHERE user_id = %s AND is_completed = FALSE", (user_id,))
    goals_data = cursor.fetchone()
    goals_progress = goals_data['progress'] if goals_data['progress'] else 0
    
    # --- Monthly Income/Expense ---
    current_month = datetime.now().month
    current_year = datetime.now().year
    
    cursor.execute("""
        SELECT type, SUM(amount) as total 
        FROM transactions 
        WHERE user_id = %s AND MONTH(date) = %s AND YEAR(date) = %s
        GROUP BY type
    """, (user_id, current_month, current_year))
    
    monthly_data = cursor.fetchall()
    monthly_income = 0
    monthly_expense = 0
    
    for item in monthly_data:
        if item['type'] == 'income':
            monthly_income = float(item['total'])
        elif item['type'] == 'expense':
            monthly_expense = float(item['total'])
    
    # --- Upcoming Bills ---
    cursor.execute("""
        SELECT COUNT(*) as count 
        FROM bills 
        WHERE user_id = %s AND is_paid = FALSE AND due_date <= DATE_ADD(CURDATE(), INTERVAL 7 DAY)
    """, (user_id,))
    upcoming_bills = cursor.fetchone()['count'] or 0

    cursor.close()
    conn.close()
    
    return jsonify({
        "net_worth": f"{net_worth:.2f}",
        "total_assets": f"{total_assets:.2f}",
        "total_liabilities": f"{total_liabilities:.2f}",
        "goals_progress": f"{goals_progress:.1f}",
        "monthly_income": f"{monthly_income:.2f}",
        "monthly_expense": f"{monthly_expense:.2f}",
        "monthly_balance": f"{monthly_income - monthly_expense:.2f}",
        "upcoming_bills": upcoming_bills,
        "username": session['username']
    })

@app.route('/api/recent-activity')
@login_required
def recent_activity():
    """Provide a combined feed of recent activity for dashboard."""
    user_id = get_user_id()
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor(dictionary=True)
    
    activity = []

    # Recent Transactions
    cursor.execute("""
        SELECT 'transaction' as type, description, amount, date, created_at 
        FROM transactions 
        WHERE user_id = %s 
        ORDER BY created_at DESC 
        LIMIT 5
    """, (user_id,))
    for item in cursor.fetchall():
        activity.append({**item, "icon": "fas fa-exchange-alt", "color": "#3498db"})
    
    # Recent Goals
    cursor.execute("""
        SELECT 'goal' as type, name as description, target_amount as amount, created_at 
        FROM goals 
        WHERE user_id = %s 
        ORDER BY created_at DESC 
        LIMIT 5
    """, (user_id,))
    for item in cursor.fetchall():
        activity.append({**item, "icon": "fas fa-flag", "color": "#28A745"})
    
    # Recent Bills
    cursor.execute("""
        SELECT 'bill' as type, name as description, amount, paid_date as date, created_at 
        FROM bills 
        WHERE user_id = %s 
        ORDER BY created_at DESC 
        LIMIT 5
    """, (user_id,))
    for item in cursor.fetchall():
        activity.append({**item, "icon": "fas fa-file-invoice-dollar", "color": "#F1C40F"})
    
    activity.sort(key=lambda x: x['created_at'], reverse=True)
    
    cursor.close()
    conn.close()
    
    return jsonify(activity[:10])

# ------------------ Transaction Routes ------------------
@app.route('/api/transactions')
@login_required
def api_transactions():
    """API endpoint to get transactions with filtering."""
    user_id = get_user_id()
    
    search = request.args.get('search', '')
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    trans_type = request.args.get('type', '')
    category = request.args.get('category', '')
    account = request.args.get('account', '')
    
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor(dictionary=True)
    
    query = "SELECT t.*, g.name as goal_name FROM transactions t LEFT JOIN goals g ON t.goal_id = g.id WHERE t.user_id = %s"
    params = [user_id]
    
    if search:
        query += " AND (t.description LIKE %s OR t.category LIKE %s OR t.subcategory LIKE %s)"
        params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])
    
    if start_date:
        query += " AND t.date >= %s"
        params.append(start_date)
    
    if end_date:
        query += " AND t.date <= %s"
        params.append(end_date)
    
    if trans_type:
        query += " AND t.type = %s"
        params.append(trans_type)
    
    if category:
        query += " AND t.category = %s"
        params.append(category)
    
    if account:
        query += " AND t.account_name = %s"
        params.append(account)
    
    query += " ORDER BY t.date DESC, t.created_at DESC"
    
    cursor.execute(query, params)
    transactions = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return jsonify(transactions)

@app.route('/api/add-transaction', methods=['POST'])
@login_required
def add_transaction():
    """Add a new transaction."""
    user_id = get_user_id()
    data = request.get_json()
    
    # Validate input data
    is_valid, message = validate_transaction_data(data)
    if not is_valid:
        return jsonify({"success": False, "message": message}), 400
    
    try:
        conn = connect_db()
        if not conn:
            return jsonify({"error": "Database connection failed"}), 500
        
        cursor = conn.cursor()
        
        goal_id = data.get('goal_id') if data.get('goal_id') != 'none' else None
        
        cursor.execute(
            """INSERT INTO transactions 
            (user_id, type, amount, category, description, date, account_name, is_recurring, recurrence_pattern, goal_id) 
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, 
        (user_id, data.get('type'), data.get('amount'), data.get('category'), 
         data.get('description'), data.get('date'), data.get('account_name'), 
         data.get('is_recurring', False), data.get('recurrence_pattern', 'none'), goal_id)
        )

        # Update account balance
        account_name = data.get('account_name')
        if account_name:
            amount = float(data.get('amount'))
            if data.get('type') == 'expense':
                cursor.execute(
                    "UPDATE accounts SET balance = balance - %s WHERE user_id = %s AND name = %s",
                    (amount, user_id, account_name)
                )
            elif data.get('type') == 'income':
                cursor.execute(
                    "UPDATE accounts SET balance = balance + %s WHERE user_id = %s AND name = %s",
                    (amount, user_id, account_name)
                )

        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True, "message": "Transaction added successfully!"})
    except Exception as e:
        print(f"Add transaction error: {e}")
        return jsonify({"error": "An error occurred"}), 500

@app.route('/api/update-transaction/<int:transaction_id>', methods=['POST'])
@login_required
def update_transaction(transaction_id):
    """Update an existing transaction."""
    user_id = get_user_id()
    data = request.get_json()
    
    # Validate input data
    is_valid, message = validate_transaction_data(data)
    if not is_valid:
        return jsonify({"success": False, "message": message}), 400
    
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    
    try:
        goal_id = data.get('goal_id') if data.get('goal_id') != 'none' else None
        
        cursor.execute(
            """UPDATE transactions 
            SET type = %s, amount = %s, category = %s, subcategory = %s, description = %s, 
            date = %s, account_name = %s, location = %s, tags = %s, is_recurring = %s, 
            recurrence_pattern = %s, recurrence_end_date = %s, goal_id = %s
            WHERE id = %s AND user_id = %s
        """, 
        (data.get('type'), data.get('amount'), data.get('category'), data.get('subcategory'), 
         data.get('description'), data.get('date'), data.get('account_name'), data.get('location'), 
         data.get('tags'), data.get('is_recurring', False), data.get('recurrence_pattern', 'none'), 
         data.get('recurrence_end_date'), goal_id, transaction_id, user_id)
        )
        
        conn.commit()
        return jsonify({"success": True, "message": "Transaction updated!"})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": f"Error updating transaction: {e}"})
    finally:
        cursor.close()
        conn.close()

@app.route('/api/delete-transaction/<int:transaction_id>', methods=['DELETE'])
@login_required
def delete_transaction(transaction_id):
    """Delete a transaction."""
    user_id = get_user_id()
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor(dictionary=True)

    # Get transaction details before deleting
    cursor.execute("SELECT * FROM transactions WHERE id = %s AND user_id = %s", (transaction_id, user_id))
    transaction = cursor.fetchone()

    if transaction:
        # Revert account balance
        account_name = transaction['account_name']
        amount = float(transaction['amount'])
        if account_name:
            if transaction['type'] == 'expense':
                cursor.execute(
                    "UPDATE accounts SET balance = balance + %s WHERE user_id = %s AND name = %s",
                    (amount, user_id, account_name)
                )
            elif transaction['type'] == 'income':
                cursor.execute(
                    "UPDATE accounts SET balance = balance - %s WHERE user_id = %s AND name = %s",
                    (amount, user_id, account_name)
                )

    cursor.execute("DELETE FROM transactions WHERE id = %s AND user_id = %s", (transaction_id, user_id))
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({"success": True, "message": "Transaction deleted."})

@app.route('/api/transaction-categories')
@login_required
def get_transaction_categories():
    """Get all transaction categories for the current user."""
    user_id = get_user_id()
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT DISTINCT category FROM transactions WHERE user_id = %s ORDER BY category", (user_id,))
    categories = [row['category'] for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    
    return jsonify(categories)

@app.route('/api/transaction-accounts')
@login_required
def get_transaction_accounts():
    """Get all account names for the current user."""
    user_id = get_user_id()
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT DISTINCT account_name FROM transactions WHERE user_id = %s AND account_name IS NOT NULL ORDER BY account_name", (user_id,))
    accounts = [row['account_name'] for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    
    return jsonify(accounts)

# ------------------ Account Routes ------------------
@app.route('/api/accounts')
@login_required
def api_accounts():
    """Get all user accounts."""
    user_id = get_user_id()
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM accounts WHERE user_id = %s ORDER BY name", (user_id,))
    accounts = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(accounts)

@app.route('/api/add-account', methods=['POST'])
@login_required
def add_account():
    """Add a new account."""
    user_id = get_user_id()
    data = request.get_json()
    
    if not data.get('name') or not data.get('type'):
        return jsonify({"success": False, "message": "Account name and type are required"}), 400
    
    if data.get('type') not in ['checking', 'savings', 'credit_card', 'loan', 'investment', 'other']:
        return jsonify({"success": False, "message": "Invalid account type"}), 400
    
    try:
        balance = float(data.get('balance', 0))
    except ValueError:
        return jsonify({"success": False, "message": "Invalid balance format"}), 400
    
    conn = connect_db()
    if not conn:
        return jsonify({"success": False, "message": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO accounts (user_id, name, type, balance) VALUES (%s, %s, %s, %s)",
            (user_id, data.get('name'), data.get('type'), balance)
        )
        conn.commit()
        return jsonify({"success": True, "message": "Account added successfully!"})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": f"Error adding account: {e}"})
    finally:
        cursor.close()
        conn.close()

@app.route('/api/update-account/<int:account_id>', methods=['POST'])
@login_required
def update_account(account_id):
    """Update an existing account."""
    user_id = get_user_id()
    data = request.get_json()
    
    if not data.get('name') or not data.get('type'):
        return jsonify({"success": False, "message": "Account name and type are required"}), 400
    
    if data.get('type') not in ['checking', 'savings', 'credit_card', 'loan', 'investment', 'other']:
        return jsonify({"success": False, "message": "Invalid account type"}), 400
    
    try:
        balance = float(data.get('balance', 0))
    except ValueError:
        return jsonify({"success": False, "message": "Invalid balance format"}), 400
    
    conn = connect_db()
    if not conn:
        return jsonify({"success": False, "message": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE accounts SET name = %s, type = %s, balance = %s, is_active = %s WHERE id = %s AND user_id = %s",
            (data.get('name'), data.get('type'), balance, data.get('is_active', True), account_id, user_id)
        )
        conn.commit()
        return jsonify({"success": True, "message": "Account updated!"})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": f"Error updating account: {e}"})
    finally:
        cursor.close()
        conn.close()

@app.route('/api/delete-account/<int:account_id>', methods=['DELETE'])
@login_required
def delete_account(account_id):
    """Delete an account."""
    user_id = get_user_id()
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    cursor.execute("DELETE FROM accounts WHERE id = %s AND user_id = %s", (account_id, user_id))
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({"success": True, "message": "Account deleted."})

@app.route('/api/transfer', methods=['POST'])
@login_required
def transfer():
    """Handle money transfers between accounts."""
    user_id = get_user_id()
    data = request.get_json()
    
    from_account_id = data.get('from_account_id')
    to_account_id = data.get('to_account_id')
    amount = data.get('amount')
    
    if not all([from_account_id, to_account_id, amount]):
        return jsonify({"success": False, "message": "All fields are required."}), 400
    
    try:
        amount = float(amount)
        if amount <= 0:
            return jsonify({"success": False, "message": "Amount must be positive"}), 400
    except ValueError:
        return jsonify({"success": False, "message": "Invalid amount format"}), 400
    
    conn = connect_db()
    if not conn:
        return jsonify({"success": False, "message": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    
    try:
        # Check if both accounts belong to the user
        cursor.execute("SELECT id FROM accounts WHERE id = %s AND user_id = %s", (from_account_id, user_id))
        if not cursor.fetchone():
            return jsonify({"success": False, "message": "Source account not found"}), 404
        
        cursor.execute("SELECT id FROM accounts WHERE id = %s AND user_id = %s", (to_account_id, user_id))
        if not cursor.fetchone():
            return jsonify({"success": False, "message": "Destination account not found"}), 404
        
        # Check if source account has sufficient balance
        cursor.execute("SELECT balance FROM accounts WHERE id = %s AND user_id = %s", (from_account_id, user_id))
        from_balance = cursor.fetchone()[0]
        
        if from_balance < amount:
            return jsonify({"success": False, "message": "Insufficient balance in source account"}), 400
        
        # Debit from account
        cursor.execute("UPDATE accounts SET balance = balance - %s WHERE id = %s AND user_id = %s", (amount, from_account_id, user_id))
        
        # Credit to account
        cursor.execute("UPDATE accounts SET balance = balance + %s WHERE id = %s AND user_id = %s", (amount, to_account_id, user_id))
        
        # Get account names for description
        cursor.execute("SELECT name FROM accounts WHERE id = %s AND user_id = %s", (from_account_id, user_id))
        from_account = cursor.fetchone()
        cursor.execute("SELECT name FROM accounts WHERE id = %s AND user_id = %s", (to_account_id, user_id))
        to_account = cursor.fetchone()
        
        # Record the transfer as a transaction
        cursor.execute("""
            INSERT INTO transactions (user_id, type, amount, category, description, date, account_name, is_recurring, recurrence_pattern, goal_id)
            VALUES (%s, 'transfer', %s, 'Transfer', %s, %s, %s, %s, %s, %s)
        """, (user_id, amount, f"Transfer from {from_account[0]} to {to_account[0]}", date.today(), f"Transfer from {from_account[0]} to {to_account[0]}", False, 'none', None)
        )
        
        conn.commit()
        return jsonify({"success": True, "message": "Transfer successful!"})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": f"Transfer failed: {e}"})
    finally:
        if 'conn' in locals() and conn.is_connected():
            cursor.close()
            conn.close()

# ------------------ Goal Routes ------------------
@app.route('/api/goals')
@login_required
def api_goals():
    """Get all user goals."""
    user_id = get_user_id()
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM goals WHERE user_id = %s ORDER BY target_date ASC", (user_id,))
    goals = cursor.fetchall()
    
    # Calculate progress for each goal
    for goal in goals:
        target_amount = float(goal['target_amount'])
        current_amount = float(goal['current_amount'])
        goal['progress_percentage'] = (current_amount / target_amount) * 100 if target_amount > 0 else 0
        goal['remaining_amount'] = target_amount - current_amount
        
        # Calculate days remaining
        target_date = goal['target_date']
        today = date.today()
        days_remaining = (target_date - today).days
        goal['days_remaining'] = days_remaining if days_remaining > 0 else 0
        
        # Calculate recommended monthly contribution
        if days_remaining > 0:
            goal['monthly_contribution'] = goal['remaining_amount'] / (days_remaining / 30)
        else:
            goal['monthly_contribution'] = 0
    
    cursor.close()
    conn.close()
    return jsonify(goals)

@app.route('/api/add-goal', methods=['POST'])
@login_required
def add_goal():
    """Add a new financial goal."""
    user_id = get_user_id()
    data = request.get_json()
    
    # Validate input data
    is_valid, message = validate_goal_data(data)
    if not is_valid:
        return jsonify({"success": False, "message": message}), 400
    
    conn = connect_db()
    if not conn:
        return jsonify({"success": False, "message": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    try:
        cursor.execute(
            """INSERT INTO goals (user_id, name, description, target_amount, target_date, priority, category) 
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, 
        (user_id, data.get('name'), data.get('description'), data.get('target_amount'), 
         data.get('target_date'), data.get('priority', 'medium'), data.get('category'))
        )
        conn.commit()
        return jsonify({"success": True, "message": "Goal added successfully!"})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": f"Error adding goal: {e}"})
    finally:
        cursor.close()
        conn.close()

@app.route('/api/update-goal/<int:goal_id>', methods=['POST'])
@login_required
def update_goal(goal_id):
    """Update an existing goal."""
    user_id = get_user_id()
    data = request.get_json()
    
    # Validate input data
    is_valid, message = validate_goal_data(data)
    if not is_valid:
        return jsonify({"success": False, "message": message}), 400
    
    conn = connect_db()
    if not conn:
        return jsonify({"success": False, "message": "Database connection failed"}), 500
    
    cursor = conn.cursor(dictionary=True)
    
    try:
        is_completed = data.get('is_completed', False)
        completion_date = date.today() if is_completed else None
        
        cursor.execute(
            """UPDATE goals SET name = %s, description = %s, target_amount = %s, target_date = %s, 
            priority = %s, category = %s, is_completed = %s, completion_date = %s
            WHERE id = %s AND user_id = %s
        """, 
        (data.get('name'), data.get('description'), data.get('target_amount'), data.get('target_date'), 
         data.get('priority'), data.get('category'), is_completed, completion_date, goal_id, user_id)
        )
        
        conn.commit()
        return jsonify({"success": True, "message": "Goal updated!"})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": f"Error updating goal: {e}"})
    finally:
        cursor.close()
        conn.close()

@app.route('/api/delete-goal/<int:goal_id>', methods=['DELETE'])
@login_required
def delete_goal(goal_id):
    """Delete a financial goal."""
    user_id = get_user_id()
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor(dictionary=True)
    cursor.execute("DELETE FROM goals WHERE id = %s AND user_id = %s", (goal_id, user_id))
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({"success": True, "message": "Goal deleted."})

@app.route('/api/contribute-to-goal/<int:goal_id>', methods=['POST'])
@login_required
def contribute_to_goal(goal_id):
    """Contribute to a goal and record as transaction."""
    user_id = get_user_id()
    data = request.get_json()
    amount = data.get('amount')
    account_name = data.get('account_name')
    
    if not amount or not account_name:
        return jsonify({"success": False, "message": "Amount and account are required"}), 400
    
    try:
        amount = float(amount)
        if amount <= 0:
            return jsonify({"success": False, "message": "Amount must be positive"}), 400
    except ValueError:
        return jsonify({"success": False, "message": "Invalid amount format"}), 400
    
    conn = connect_db()
    if not conn:
        return jsonify({"success": False, "message": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    
    try:
        # Get goal details
        cursor.execute("SELECT name, current_amount, target_amount FROM goals WHERE id = %s AND user_id = %s", (goal_id, user_id))
        goal = cursor.fetchone()
        
        if not goal:
            return jsonify({"success": False, "message": "Goal not found"}), 404
        
        # Update goal amount
        new_amount = float(goal[1]) + amount
        cursor.execute("UPDATE goals SET current_amount = %s WHERE id = %s AND user_id = %s", (new_amount, goal_id, user_id))
        
        # Record as transaction
        cursor.execute("""
            INSERT INTO transactions (user_id, type, amount, category, description, date, account_name, goal_id)
            VALUES (%s, 'expense', %s, 'Goal Contribution', %s, %s, %s, %s)
        """, (user_id, amount, f"Contribution to {goal[0]}", date.today(), account_name, goal_id))
        
        # Check if goal is completed
        if new_amount >= float(goal[2]):
            cursor.execute("UPDATE goals SET is_completed = TRUE, completion_date = %s WHERE id = %s AND user_id = %s", (date.today(), goal_id, user_id))
        
        conn.commit()
        return jsonify({"success": True, "message": "Contribution added successfully!"})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": f"Error adding contribution: {e}"})
    finally:
        cursor.close()
        conn.close()

# ------------------ Budget Routes ------------------
@app.route('/api/budgets')
@login_required
def api_budgets():
    """Get all user budgets for current month."""
    user_id = get_user_id()
    current_month = datetime.now().month
    current_year = datetime.now().year
    
    # Allow month/year override from query params
    month = request.args.get('month', current_month, type=int)
    year = request.args.get('year', current_year, type=int)
    
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor(dictionary=True)
    
    # Get budgets for specified month
    cursor.execute("""
        SELECT b.*, 
               (SELECT SUM(t.amount) FROM transactions t 
                WHERE t.user_id = %s AND t.type = 'expense' 
                AND t.category = b.category 
                AND MONTH(t.date) = %s AND YEAR(t.date) = %s) as spent
        FROM budgets b 
        WHERE b.user_id = %s AND b.month = %s AND b.year = %s
    """, (user_id, month, year, user_id, month, year))
    
    budgets = cursor.fetchall()
    
    # Calculate remaining amount and percentage spent
    for budget in budgets:
        spent = budget['spent'] or 0
        budget['spent'] = float(spent)
        budget['remaining'] = float(budget['amount']) - spent
        budget['percentage_spent'] = (spent / float(budget['amount'])) * 100 if budget['amount'] > 0 else 0
        budget['status'] = 'good' if budget['percentage_spent'] < 80 else 'warning' if budget['percentage_spent'] < 100 else 'danger'
    
    cursor.close()
    conn.close()
    
    return jsonify(budgets)

@app.route('/api/add-budget', methods=['POST'])
@login_required
def add_budget():
    """Add a new budget for a category."""
    user_id = get_user_id()
    data = request.get_json()
    
    # Validate input data
    is_valid, message = validate_budget_data(data)
    if not is_valid:
        return jsonify({"success": False, "message": message}), 400
    
    conn = connect_db()
    if not conn:
        return jsonify({"success": False, "message": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    
    try:
        # Check if budget already exists for this category and month
        cursor.execute("""
            SELECT id FROM budgets 
            WHERE user_id = %s AND category = %s AND month = %s AND year = %s
        """, (user_id, data.get('category'), data.get('month'), data.get('year')))
        
        if cursor.fetchone():
            # Update existing budget
            cursor.execute("""
                UPDATE budgets SET amount = %s 
                WHERE user_id = %s AND category = %s AND month = %s AND year = %s
            """, (data.get('amount'), user_id, data.get('category'), data.get('month'), data.get('year')))
            message = "Budget updated successfully!"
        else:
            # Insert new budget
            cursor.execute("""
                INSERT INTO budgets (user_id, category, amount, month, year) 
                VALUES (%s, %s, %s, %s, %s)
            """, (user_id, data.get('category'), data.get('amount'), data.get('month'), data.get('year')))
            message = "Budget added successfully!"
        
        conn.commit()
        return jsonify({"success": True, "message": message})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": f"Error saving budget: {e}"})
    finally:
        cursor.close()
        conn.close()

@app.route('/api/delete-budget/<int:budget_id>', methods=['DELETE'])
@login_required
def delete_budget(budget_id):
    """Delete a budget."""
    user_id = get_user_id()
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    cursor.execute("DELETE FROM budgets WHERE id = %s AND user_id = %s", (budget_id, user_id))
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({"success": True, "message": "Budget deleted."})

@app.route('/api/budget-categories')
@login_required
def get_budget_categories():
    """Get all expense categories for budgeting."""
    user_id = get_user_id()
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT DISTINCT category FROM transactions WHERE user_id = %s AND type = 'expense' ORDER BY category", (user_id,))
    categories = [row['category'] for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    
    return jsonify(categories)

# ------------------ Bill Routes ------------------
@app.route('/api/bills')
@login_required
def api_bills():
    """Get all user bills."""
    user_id = get_user_id()
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM bills WHERE user_id = %s ORDER BY due_date ASC", (user_id,))
    bills = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(bills)

@app.route('/api/add-bill', methods=['POST'])
@login_required
def add_bill():
    """Add a new bill."""
    user_id = get_user_id()
    data = request.get_json()
    
    # Validate input data
    is_valid, message = validate_bill_data(data)
    if not is_valid:
        return jsonify({"success": False, "message": message}), 400
    
    conn = connect_db()
    if not conn:
        return jsonify({"success": False, "message": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    try:
        cursor.execute(
            """INSERT INTO bills (user_id, name, amount, due_date, category, description) 
            VALUES (%s, %s, %s, %s, %s, %s)
        """, 
        (user_id, data.get('name'), data.get('amount'), data.get('due_date'), 
         data.get('category'), data.get('description'))
        )
        conn.commit()
        return jsonify({"success": True, "message": "Bill added successfully!"})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": f"Error adding bill: {e}"})
    finally:
        cursor.close()
        conn.close()

@app.route('/api/update-bill/<int:bill_id>', methods=['POST'])
@login_required
def update_bill(bill_id):
    """Update an existing bill."""
    user_id = get_user_id()
    data = request.get_json()
    
    # Validate input data
    is_valid, message = validate_bill_data(data)
    if not is_valid:
        return jsonify({"success": False, "message": message}), 400
    
    conn = connect_db()
    if not conn:
        return jsonify({"success": False, "message": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    try:
        cursor.execute(
            """UPDATE bills SET name = %s, amount = %s, due_date = %s, category = %s, 
            description = %s, is_paid = %s, paid_date = %s
            WHERE id = %s AND user_id = %s
        """, 
        (data.get('name'), data.get('amount'), data.get('due_date'), data.get('category'), 
         data.get('description'), data.get('is_paid', False), data.get('paid_date'), bill_id, user_id)
        )
        
        conn.commit()
        return jsonify({"success": True, "message": "Bill updated!"})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": f"Error updating bill: {e}"})
    finally:
        cursor.close()
        conn.close()

@app.route('/api/delete-bill/<int:bill_id>', methods=['DELETE'])
@login_required
def delete_bill(bill_id):
    """Delete a bill."""
    user_id = get_user_id()
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    cursor.execute("DELETE FROM bills WHERE id = %s AND user_id = %s", (bill_id, user_id))
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({"success": True, "message": "Bill deleted."})

@app.route('/api/mark-bill-paid/<int:bill_id>', methods=['POST'])
@login_required
def mark_bill_paid(bill_id):
    """Mark a bill as paid."""
    user_id = get_user_id()
    conn = connect_db()
    if not conn:
        return jsonify({"success": False, "message": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE bills SET is_paid = TRUE, paid_date = %s WHERE id = %s AND user_id = %s",
            (date.today(), bill_id, user_id)
        )
        conn.commit()
        return jsonify({"success": True, "message": "Bill marked as paid!"})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": f"Error marking bill as paid: {e}"})
    finally:
        cursor.close()
        conn.close()

# ------------------ Investment Routes ------------------
@app.route('/api/investments')
@login_required
def api_investments():
    """Get all user investments."""
    user_id = get_user_id()
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM investments WHERE user_id = %s ORDER BY name", (user_id,))
    investments = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(investments)

@app.route('/api/add-investment', methods=['POST'])
@login_required
def add_investment():
    """Add a new investment."""
    user_id = get_user_id()
    data = request.get_json()
    
    # Validate input data
    is_valid, message = validate_investment_data(data)
    if not is_valid:
        return jsonify({"success": False, "message": message}), 400
    
    conn = connect_db()
    if not conn:
        return jsonify({"success": False, "message": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    try:
        cursor.execute(
            """INSERT INTO investments (user_id, name, type, quantity, purchase_price, current_price, purchase_date) 
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, 
        (user_id, data.get('name'), data.get('type'), data.get('quantity'), 
         data.get('purchase_price'), data.get('current_price'), data.get('purchase_date'))
        )
        conn.commit()
        return jsonify({"success": True, "message": "Investment added successfully!"})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": f"Error adding investment: {e}"})
    finally:
        cursor.close()
        conn.close()

@app.route('/api/update-investment/<int:investment_id>', methods=['POST'])
@login_required
def update_investment(investment_id):
    """Update an existing investment."""
    user_id = get_user_id()
    data = request.get_json()
    
    # Validate input data
    is_valid, message = validate_investment_data(data)
    if not is_valid:
        return jsonify({"success": False, "message": message}), 400
    
    conn = connect_db()
    if not conn:
        return jsonify({"success": False, "message": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    try:
        cursor.execute(
            """UPDATE investments SET name = %s, type = %s, quantity = %s, purchase_price = %s, 
            current_price = %s, purchase_date = %s
            WHERE id = %s AND user_id = %s
        """, 
        (data.get('name'), data.get('type'), data.get('quantity'), data.get('purchase_price'), 
         data.get('current_price'), data.get('purchase_date'), investment_id, user_id)
        )
        
        conn.commit()
        return jsonify({"success": True, "message": "Investment updated!"})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": f"Error updating investment: {e}"})
    finally:
        cursor.close()
        conn.close()

@app.route('/api/delete-investment/<int:investment_id>', methods=['DELETE'])
@login_required
def delete_investment(investment_id):
    """Delete an investment."""
    user_id = get_user_id()
    conn = connect_db()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor()
    cursor.execute("DELETE FROM investments WHERE id = %s AND user_id = %s", (investment_id, user_id))
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({"success": True, "message": "Investment deleted."})

# ------------------ Run App ---------------------
if __name__ == '__main__':
    app.run(debug=True)