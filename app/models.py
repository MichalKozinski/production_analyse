import random
import string
import mysql.connector
from mysql.connector import Error
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from flask import flash
#from app import db

class User(UserMixin):
    def __init__(self, id, username, password, role, is_active=True):
        self.id = id
        self.username = username
        self.password = password
        self.role = role
        self._is_active = is_active

    @property
    def is_active(self):
        return self._is_active 


def get_db_connection():
    return mysql.connector.connect(
        host='localhost',
        user='flask_user',
        password='Knf_2291',
        database='mkoproject'
    )

def set_user_active_status(user_id, is_active):
    try:
        connection = get_db_connection()
        if connection is None:
            raise Exception("Failed to connect to the database.")

        cursor = connection.cursor()
        sql_update_query = """
        UPDATE users
        SET is_active = %s
        WHERE id = %s
        """
        cursor.execute(sql_update_query, (is_active, user_id))
        connection.commit()
        print(f"User ID {user_id} active status updated to {is_active}.")
    except Error as e:
        print(f"Error while updating user active status: {e}")
        if connection:
            connection.rollback()
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

def get_user_by_id(user_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()
    if user:
        return User(user['id'], user['username'], user['password'], user['role'])
    return None

def get_user_by_username(username):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()
    if user:
        print(f"Fetched user: {user}")
        return User(
            id=user['id'],
            username=user['username'],
            password=user['password'],
            role=user['role'],
            is_active=bool(user['is_active'])  
        )
    return None                                     

def add_user(username, password, role, is_active=True):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO users (username, password, role, is_active) VALUES (%s, %s, %s, %s)",
        (username, password, role, is_active)
    )
    conn.commit()
    cursor.close()
    conn.close()

def create_initial_admin():
    if not get_user_by_username('admin'):
        hashed_password = generate_password_hash('adminpassword', method='pbkdf2:sha256')
        add_user('admin', hashed_password, 'admin')

def generate_temporary_password(length=12):
    """Generate password """
    characters = string.ascii_letters + string.digits + string.punctuation
    return ''.join(random.choice(characters) for i in range(length))

def create_company(company_name, domain):

    if domain.startswith('@'):
        flash('Domain should not start with "@". Please enter the domain in the format "domena.com".', 'error')
        return
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM companies WHERE CompanyDomain = %s", (domain,))
    existing_company = cursor.fetchone()
    
    if existing_company:
        flash(f"Found existing company: {existing_company[1]} with domain {existing_company[2]}")
        flash('Company with this domain already exists.')
        return
        
    
    cursor.execute("INSERT INTO companies (CompanyName, CompanyDomain) VALUES (%s, %s)", (company_name, domain))
    conn.commit()
    

    company_id = cursor.lastrowid
    
    cursor.execute(f"""
        CREATE TABLE activities_{company_id} (
            ActivityID INT AUTO_INCREMENT PRIMARY KEY,
            WorkplaceNumber INT,
            OrderName VARCHAR(255),
            PositionName VARCHAR(255),
            ElementNumber INT,
            Timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    cursor.execute(f"""
        CREATE TABLE employees_{company_id} (
            ID INT AUTO_INCREMENT PRIMARY KEY,
            Status VARCHAR(255),
            First_name VARCHAR(255),
            Last_name VARCHAR(255),
            Job_title VARCHAR(255),
            Line INT,
            WorkType INT UNSIGNED DEFAULT NULL,  -- Added column for work type
            Phone VARCHAR(512),
            Email VARCHAR(512),
            IDnumber VARCHAR(512),
            Hire_date DATE,
            System_user_id INT DEFAULT NULL,
            FOREIGN KEY (System_user_id) REFERENCES users(ID) ON DELETE SET NULL,
            FOREIGN KEY (WorkType) REFERENCES work_types(ID) ON DELETE SET NULL ON UPDATE CASCADE
        )
    """)


    
    cursor.execute(f"""
        CREATE TABLE lines_tables_{company_id} (
            LineID INT AUTO_INCREMENT PRIMARY KEY,
            Week INT,
            AvailableManHoursWeek1 FLOAT,
            AvailableManHoursWeek2 FLOAT,
            AvailableManHoursWeek3 FLOAT,
            AvailableManHoursWeek4 FLOAT,
            AvailableManHoursWeek5 FLOAT,
            AvailableManHoursWeek6 FLOAT,
            AvailableManHoursWeek7 FLOAT,
            AvailableManHoursWeek8 FLOAT,
            AvailableManHoursWeek9 FLOAT,
            AvailableManHoursWeek10 FLOAT,
            AvailableManHoursWeek11 FLOAT,
            AvailableManHoursWeek12 FLOAT,
            AvailableManHoursWeek13 FLOAT,
            AvailableManHoursWeek14 FLOAT,
            AvailableManHoursWeek15 FLOAT,
            AvailableManHoursWeek16 FLOAT,
            AvailableManHoursWeek17 FLOAT,
            AvailableManHoursWeek18 FLOAT,
            AvailableManHoursWeek19 FLOAT,
            AvailableManHoursWeek20 FLOAT,
            AvailableManHoursWeek21 FLOAT,
            AvailableManHoursWeek22 FLOAT,
            AvailableManHoursWeek23 FLOAT,
            AvailableManHoursWeek24 FLOAT,
            AvailableManHoursWeek25 FLOAT,
            AvailableManHoursWeek26 FLOAT,
            AvailableManHoursWeek27 FLOAT,
            AvailableManHoursWeek28 FLOAT,
            AvailableManHoursWeek29 FLOAT,
            AvailableManHoursWeek30 FLOAT,
            AvailableManHoursWeek31 FLOAT,
            AvailableManHoursWeek32 FLOAT,
            AvailableManHoursWeek33 FLOAT,
            AvailableManHoursWeek34 FLOAT,
            AvailableManHoursWeek35 FLOAT,
            AvailableManHoursWeek36 FLOAT,
            AvailableManHoursWeek37 FLOAT,
            AvailableManHoursWeek38 FLOAT,
            AvailableManHoursWeek39 FLOAT,
            AvailableManHoursWeek40 FLOAT,
            AvailableManHoursWeek41 FLOAT,
            AvailableManHoursWeek42 FLOAT,
            AvailableManHoursWeek43 FLOAT,
            AvailableManHoursWeek44 FLOAT,
            AvailableManHoursWeek45 FLOAT,
            AvailableManHoursWeek46 FLOAT,
            AvailableManHoursWeek47 FLOAT,
            AvailableManHoursWeek48 FLOAT,
            AvailableManHoursWeek49 FLOAT,
            AvailableManHoursWeek50 FLOAT,
            AvailableManHoursWeek51 FLOAT,
            AvailableManHoursWeek52 FLOAT
        )
    """)

    cursor.execute(f"""
        CREATE TABLE workplaces_{company_id} (
            WorkplaceID INT AUTO_INCREMENT PRIMARY KEY,
            LineID INT,
            CONSTRAINT fk_LineID_{company_id}
                FOREIGN KEY (LineID) REFERENCES lines_tables_{company_id}(LineID)
                ON DELETE CASCADE
                ON UPDATE CASCADE,
            CurrentScanerUser1 INT,
            CurrentScanerUser2 INT,
            CurrentScanerUser3 INT,
            CurrentScanerUser4 INT,
            CurrentScanerUser5 INT
        )
    """)

    cursor.execute(f"""
        CREATE TABLE production_plan_{company_id} (
            ID INT AUTO_INCREMENT PRIMARY KEY,
            OrderName TEXT,
            State TEXT,
            Offer TEXT,
            Client TEXT,
            Quantity INT,
            Manhours_offer FLOAT,
            Production_line INT,
            Start_production DATE,
            Completion_date DATE,
            Technolog TEXT,
            Comments TEXT,
            Order_date DATE,
            Material DATE,
            Additions DATE,
            Docu DATE,
            Warehouse DATE,
            Saw DATE,
            CNC DATE,
            Clamping DATE,
            Assembling DATE,
            Quality_control DATE,
            Packing DATE
        )
    """)

    conn.commit()
    cursor.close()
    conn.close()

    temporary_password = generate_temporary_password()

    hashed_password = generate_password_hash(temporary_password, method='pbkdf2:sha256')

    admin_username = f"admin@{domain}"

    add_user(admin_username, hashed_password, 'company_admin')

    flash(f"User {admin_username} has been created with a temporary password: {temporary_password}. Please change the password upon first login.", 'info')

    flash('Company and related tables created successfully.', 'success')

def get_all_companies():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    query = "SELECT * FROM companies"
    cursor.execute(query)
    companies = cursor.fetchall()
    cursor.close()
    conn.close()
    return companies

def delete_company(company_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT CompanyDomain FROM companies WHERE CompanyID = %s", (company_id,))
        result = cursor.fetchone()
        if result is None:
            flash(f"Company with ID {company_id} does not exist.", 'error')
            return
        company_domain = result[0]
        cursor.execute("DELETE FROM users WHERE username LIKE %s", (f"%@{company_domain}",))
        tables_to_drop = [
            f"activities_{company_id}",
            f"employees_{company_id}",
            f"workplaces_{company_id}",
            f"lines_tables_{company_id}",
            f"production_plan_{company_id}"
        ]
        for table in tables_to_drop:
            cursor.execute(f"DROP TABLE IF EXISTS {table}")
        cursor.execute("DELETE FROM companies WHERE CompanyID = %s", (company_id,))
        conn.commit()
        flash(f"Company with ID {company_id} and all related data have been deleted successfully.", 'success')

    except Exception as e:
        conn.rollback()
        flash(f"An error occurred while deleting the company: {str(e)}", 'error')

    finally:
        cursor.close()
        conn.close()


def get_users_by_company(domain):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    query = "SELECT * FROM users WHERE username LIKE %s"
    cursor.execute(query, (f"%@{domain}",))
    users = cursor.fetchall()
    cursor.close()
    conn.close()
    return users

def get_all_users():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users")
    users = cursor.fetchall()
    cursor.close()
    conn.close()
    return users

def delete_user_by_id(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    query = "DELETE FROM users WHERE id = %s"
    cursor.execute(query, (user_id,))
    conn.commit()
    cursor.close()
    conn.close()

def update_user_password(user_id, new_hashed_password):
    conn = get_db_connection()
    cursor = conn.cursor()
    query = "UPDATE users SET password = %s WHERE id = %s"
    cursor.execute(query, (new_hashed_password, user_id))
    conn.commit()
    cursor.close()
    conn.close()

def get_all_menu_items(role):
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    if role == 'system_admin':
        # only functions for admin
        query = "SELECT id, name, endpoint FROM menu_items WHERE endpoint LIKE 'admin.%'"
    else:
        # all functions
        query = "SELECT id, name, endpoint FROM menu_items"
    cursor.execute(query)
    menu_items = cursor.fetchall()
    cursor.close()
    connection.close()
    return menu_items