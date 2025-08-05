from flask import Blueprint, render_template, flash, redirect, url_for, request, jsonify
from flask_login import login_required, current_user
from app.models import get_db_connection
from datetime import datetime, timedelta
import pandas as pd
import matplotlib.pyplot as plt
import io
import base64
from dateutil.easter import easter  # Library for calculating Easter date

employee_time_register = Blueprint('employee_time_register', __name__, url_prefix='/employee_time_register')

def initialize_time_register_tables(company_id):
    """
    Initializes time register tables for a specific company.
    Creates tables: employee_time_in_{company_id}, employee_time_out_{company_id},
    employee_time_errors_{company_id}, and employee_time_register_{company_id}.
    """
    connection = get_db_connection()
    cursor = connection.cursor()

    tables = {
        f"employee_time_register_{company_id}": """
            CREATE TABLE IF NOT EXISTS {table} (
                id INT AUTO_INCREMENT PRIMARY KEY,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                employee_id VARCHAR(50) NOT NULL,
                action_type ENUM('in', 'out') NOT NULL,
                timestamp DATETIME NOT NULL,
                source_table_id INT(11) NULL
            )
        """,
        f"employee_time_in_{company_id}": """
            CREATE TABLE IF NOT EXISTS {table} (
                id INT AUTO_INCREMENT PRIMARY KEY,
                employee_id VARCHAR(50) NOT NULL,
                timestamp DATETIME NOT NULL
            )
        """,
        f"employee_time_out_{company_id}": """
            CREATE TABLE IF NOT EXISTS {table} (
                id INT AUTO_INCREMENT PRIMARY KEY,
                employee_id VARCHAR(50) NOT NULL,
                timestamp DATETIME NOT NULL
            )
        """,
        f"employee_time_errors_{company_id}": """
            CREATE TABLE IF NOT EXISTS {table} (
                id INT AUTO_INCREMENT PRIMARY KEY,
                employee_id VARCHAR(50) NOT NULL,
                error_type ENUM('missing_out', 'duplicate', 'invalid_time') NOT NULL,
                timestamp DATETIME NOT NULL,
                details TEXT NULL,
                status ENUM('pending', 'resolved') DEFAULT 'pending'
            )
        """
    }

    for table, query in tables.items():
        cursor.execute(query.format(table=table))

    connection.commit()
    cursor.close()
    connection.close()

def fetch_alerts_for_company(company_id):
    """
    Fetch alerts for a specific company based on time register data.
    Includes alerts for no 'out' after 'in', long presence, and single-day absences.
    """
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    table_in_name = f"employee_time_in_{company_id}"
    table_out_name = f"employee_time_out_{company_id}"
    table_absence_name = f"employee_absence_{company_id}"
    alerts = []

    # Alert: No "out" after "in"
    no_out_alert_query = f"""
    SELECT i.employee_id, MAX(i.timestamp) AS last_in
    FROM {table_in_name} i
    LEFT JOIN {table_out_name} o
    ON i.employee_id = o.employee_id AND i.timestamp < o.timestamp
    WHERE o.timestamp IS NULL
    GROUP BY i.employee_id;
    """
    cursor.execute(no_out_alert_query)
    no_out_alerts = cursor.fetchall()
    for alert in no_out_alerts:
        alerts.append({
            "type": "No 'out' after 'in'",
            "employee_id": alert['employee_id'],
            "details": f"Last 'in' registered on {alert['last_in']}"
        })

    # Alert: Too long in the company
    long_presence_alert_query = f"""
    SELECT employee_id, MAX(timestamp) AS last_in
    FROM {table_in_name}
    GROUP BY employee_id
    HAVING TIMESTAMPDIFF(HOUR, MAX(timestamp), NOW()) > 12;
    """
    cursor.execute(long_presence_alert_query)
    long_presence_alerts = cursor.fetchall()
    for alert in long_presence_alerts:
        alerts.append({
            "type": "Long presence",
            "employee_id": alert['employee_id'],
            "details": f"Entered on {alert['last_in']} and has not left for over 12 hours."
        })

    # Alert: Single-day absences
    today = datetime.now().date()
    single_day_absence_query = f"""
    SELECT e.employee_id
    FROM employees_{company_id} e
    LEFT JOIN {table_in_name} i ON e.employee_id = i.employee_id AND DATE(i.timestamp) = %s
    LEFT JOIN {table_absence_name} a ON e.employee_id = a.employee_id AND a.absence_date = %s
    WHERE i.employee_id IS NULL AND a.employee_id IS NULL;
    """
    cursor.execute(single_day_absence_query, (today, today))
    single_day_absences = cursor.fetchall()
    for absence in single_day_absences:
        alerts.append({
            "type": "Single-day absence",
            "employee_id": absence['employee_id'],
            "details": f"No 'in' activity or recorded absence on {today}."
        })

    cursor.close()
    connection.close()
    return alerts


@employee_time_register.route('/', methods=['GET'])
@login_required
def view_employee_time_register():
    """
    View for employee time register. Fetches employees and performs time analysis.
    """
    try:
        from flask import session

        domain = current_user.username.split('@')[1]
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Get company ID
        cursor.execute("SELECT CompanyID FROM companies WHERE CompanyDomain = %s", (domain,))
        company = cursor.fetchone()
        if not company:
            flash("No company associated with your account.", "danger")
            return redirect(url_for('views.dashboard'))

        company_id = company['CompanyID']

        # Fetch employees
        table_employees = f"employees_{company_id}"
        cursor.execute(f"SELECT ID, First_name, Last_name, WorkType FROM {table_employees}")
        employees = cursor.fetchall()

        # Get filter parameters, ensuring they always have a value
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        employee_id = request.args.get('employee_id')

        # Ensure employee_id is always initialized
        if not employee_id:
            employee_id = session.get('selected_employee', None)

        if employee_id:
            session['selected_employee'] = employee_id  # Store last selected employee in session
            
        # Set default date range if not provided
        if not start_date:
            start_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        if not end_date:
            end_date = datetime.now().strftime('%Y-%m-%d')

        # Ensure dates are valid and correctly formatted
        try:
            start_date = datetime.strptime(start_date, "%Y-%m-%d").strftime('%Y-%m-%d')
            end_date = datetime.strptime(end_date, "%Y-%m-%d").strftime('%Y-%m-%d')
        except ValueError:
            flash("Invalid date format. Please use YYYY-MM-DD.", "danger")
            return redirect(url_for('employee_time_register.view_employee_time_register'))

        # Debugging - Check fetched WorkType
        if employee_id:
            cursor.execute(f"SELECT WorkType FROM {table_employees} WHERE ID = %s", (employee_id,))
            employee_record = cursor.fetchone()
            work_type = employee_record['WorkType'] if employee_record else None
            print(f"DEBUG: Employee ID {employee_id} has WorkType: {work_type}")
        else:
            work_type = None

        # Perform time analysis for all employees (regardless of WorkType)
        analysis_results = analyze_time_register(company_id, start_date, end_date, employee_id)

    except Exception as e:
        flash(f"Error accessing employee time register: {str(e)}", "danger")
        employees = []
        analysis_results = []
        start_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        end_date = datetime.now().strftime('%Y-%m-%d')

    finally:
        cursor.close()
        connection.close()

    return render_template(
        'employee_time_register.html',
        employees=employees,
        analysis_results=analysis_results,
        start_date=start_date,
        end_date=end_date,
        selected_employee=str(employee_id) if employee_id else ""
    )


@employee_time_register.route('/handle_absence', methods=['POST'])
@login_required
def handle_absence():
    try:
        domain = current_user.username.split('@')[1]
        connection = get_db_connection()
        cursor = connection.cursor()

        # Get Company ID
        cursor.execute("SELECT CompanyID FROM companies WHERE CompanyDomain = %s", (domain,))
        company = cursor.fetchone()
        if not company:
            flash("No company associated with your account.", "danger")
            return redirect(url_for('employee_time_register.view_employee_time_register'))

        company_id = company['CompanyID']
        employee_id = request.form.get('employee_id')
        absence_date = request.form.get('absence_date')
        absence_type = request.form.get('absence_type')

        # Insert into absence table
        cursor.execute(f"""
            INSERT INTO employee_absence_{company_id} (employee_id, absence_date, absence_type)
            VALUES (%s, %s, %s)
        """, (employee_id, absence_date, absence_type))
        connection.commit()
        flash("Absence recorded successfully.", "success")

    except Exception as e:
        connection.rollback()
        flash(f"Error recording absence: {str(e)}", "danger")
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for('employee_time_register.view_employee_time_register'))


def is_employee_in_company(company_id, employee_id):
    """
    Check if a given employee_id exists in the employees_{companyID} table.
    
    :param company_id: ID of the company
    :param employee_id: ID of the employee to check
    :return: True if the employee exists, False otherwise
    """
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        # Generate dynamic table name
        table_name = f"employees_{company_id}"

        # Check if employee exists
        query = f"SELECT COUNT(*) FROM {table_name} WHERE ID = %s"
        cursor.execute(query, (employee_id,))
        result = cursor.fetchone()

        return result[0] > 0

    except Exception as e:
        print(f"Error checking employee existence: {e}")
        return False

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()

@employee_time_register.route('/scan', methods=['GET'])
def handle_scan():
    """
    Handle QR code scan for time registration.
    Expects `code` (format: companyID:employeeID) and `type` (in/out) as GET parameters.
    """
    code = request.args.get('code')
    scan_type = request.args.get('type')

    if not code or not scan_type:
        return jsonify({"error": "Missing required parameters: 'code' and 'type'"}), 400

    connection = None
    cursor = None

    try:
        company_id, employee_id = code.split(':')

        if not is_employee_in_company(company_id, employee_id):
            return jsonify({"error": "Employee not found in the company"}), 400

        if scan_type not in ['in', 'out']:
            return jsonify({"error": "Invalid 'type'. Must be 'in' or 'out'"}), 400

        initialize_time_register_tables(company_id)

        connection = get_db_connection()
        cursor = connection.cursor()

        table_in_name = f"employee_time_in_{company_id}"
        table_out_name = f"employee_time_out_{company_id}"
        table_register_name = f"employee_time_register_{company_id}"

        # Insert into the appropriate table
        if scan_type == 'in':
            cursor.execute(f"INSERT INTO {table_in_name} (employee_id, timestamp) VALUES (%s, NOW())", (employee_id,))
            source_table_id = cursor.lastrowid
            cursor.execute(f"""
                INSERT INTO {table_register_name} (employee_id, action_type, timestamp, source_table_id)
                VALUES (%s, %s, NOW(), %s)
            """, (employee_id, 'in', source_table_id))
        elif scan_type == 'out':
            cursor.execute(f"INSERT INTO {table_out_name} (employee_id, timestamp) VALUES (%s, NOW())", (employee_id,))
            source_table_id = cursor.lastrowid
            cursor.execute(f"""
                INSERT INTO {table_register_name} (employee_id, action_type, timestamp, source_table_id)
                VALUES (%s, %s, NOW(), %s)
            """, (employee_id, 'out', source_table_id))

        connection.commit()

        analyze_scan_errors(company_id)

        return jsonify({"message": f"Scan recorded successfully for type '{scan_type}'"}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


def get_polish_holidays(year):
    """
    Returns a list of public holidays in Poland for a given year.

    :param year: The year for which holidays are calculated.
    :return: List of holiday dates as strings in "YYYY-MM-DD" format.
    """
    # Fixed holidays (same every year)
    fixed_holidays = [
        f"{year}-01-01",  # New Year's Day
        f"{year}-01-06",  # Epiphany (Three Kings' Day)
        f"{year}-05-01",  # Labor Day
        f"{year}-05-03",  # Constitution Day
        f"{year}-08-15",  # Assumption of Mary
        f"{year}-11-01",  # All Saints' Day
        f"{year}-11-11",  # Independence Day
        f"{year}-12-25",  # Christmas Day
        f"{year}-12-26"   # Second Day of Christmas
    ]

    # Calculate Easter-related holidays
    easter_sunday = easter(year)  # Easter Sunday
    easter_monday = easter_sunday + timedelta(days=1)  # Easter Monday
    corpus_christi = easter_sunday + timedelta(days=60)  # Corpus Christi (60 days after Easter)

    # Add movable holidays
    moving_holidays = [easter_monday.strftime("%Y-%m-%d"), corpus_christi.strftime("%Y-%m-%d")]

    return fixed_holidays + moving_holidays

def analyze_time_register(company_id, start_date, end_date, employee_id=None):
    """
    Analyzes employee time register data, calculates total work hours, and detects missing workdays.

    :param company_id: ID of the company.
    :param start_date: Start date of analysis.
    :param end_date: End date of analysis.
    :param employee_id: (Optional) Employee ID to filter.
    :return: List of employee work records including total hours and missing days.
    """
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    results = []
    try:
        table_register = f"employee_time_register_{company_id}"
        table_employees = f"employees_{company_id}"

        # Fetch employees
        employee_query = f"SELECT ID, First_name, Last_name FROM {table_employees}"
        if employee_id:
            employee_query += " WHERE ID = %s"
            cursor.execute(employee_query, (employee_id,))
        else:
            cursor.execute(employee_query)
        employees = cursor.fetchall()

        # Get the range of dates for analysis
        date_range = pd.date_range(start=start_date, end=end_date)

        # Get holidays for the analyzed period
        analyzed_years = set(date_range.year)  # Get unique years in the range
        holidays = set()
        for year in analyzed_years:
            holidays.update(datetime.strptime(date, "%Y-%m-%d").date() for date in get_polish_holidays(year))  # Fetch holidays for each year

        for employee in employees:
            emp_id = employee["ID"]
            emp_name = f"{employee['First_name']} {employee['Last_name']}"
            total_hours = 0
            missing_days = []

            # Fetch all records from the time register
            register_query = f"""
                SELECT action_type, timestamp FROM {table_register}
                WHERE employee_id = %s AND DATE(timestamp) BETWEEN %s AND %s
                ORDER BY timestamp
            """
            cursor.execute(register_query, (emp_id, start_date, end_date))
            records = cursor.fetchall()

            # Debugging: show retrieved records
            print(f"DEBUG: {emp_name} - All records: {records}")

            # Separate IN and OUT timestamps while removing duplicates
            ins = sorted(set(row["timestamp"] for row in records if row["action_type"] == "in"))
            outs = sorted(set(row["timestamp"] for row in records if row["action_type"] == "out"))

            print(f"DEBUG: {emp_name} - INs: {ins}, OUTs: {outs}")

            # Get only workdays (Monday-Friday) that are not holidays
            expected_work_days = {dt.date() for dt in date_range if dt.weekday() < 5 and dt.date() not in holidays}

            # Get recorded workdays
            recorded_work_days = {dt.date() for dt in ins + outs}

            # Find missing workdays
            missing_days = sorted(expected_work_days - recorded_work_days)

            print(f"DEBUG: {emp_name} - Expected workdays: {expected_work_days}")
            print(f"DEBUG: {emp_name} - Recorded workdays: {recorded_work_days}")
            print(f"DEBUG: {emp_name} - Missing workdays: {missing_days}")

            # Pair IN-OUT timestamps correctly
            for i in range(min(len(ins), len(outs))):
                in_time = ins[i]
                out_time = outs[i]

                # Ensure OUT is after IN
                if out_time < in_time:
                    print(f"WARNING: {emp_name} - Out before In! Adjusting...")
                    out_time += timedelta(days=1)

                work_duration = (out_time - in_time).total_seconds() / 3600
                total_hours += work_duration
                print(f"DEBUG: {emp_name} - Work duration: {work_duration} hours")

            # Append results
            results.append({
                "employee_id": emp_id,
                "employee_name": emp_name,
                "total_hours": total_hours,
                "missing_days": missing_days if missing_days else None
            })

    except Exception as e:
        print(f"Error analyzing time register: {e}")
    finally:
        cursor.close()
        connection.close()

    return results



def fetch_employee_work_data(company_id, employee_id, start_date, end_date):
    """
    Fetches employee work data for a given date range.
    """
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    
    table_register = f"employee_time_register_{company_id}"
    query = f'''
        SELECT timestamp, action_type FROM {table_register}
        WHERE employee_id = %s AND DATE(timestamp) BETWEEN %s AND %s
        ORDER BY timestamp
    '''
    cursor.execute(query, (employee_id, start_date, end_date))
    records = cursor.fetchall()
    cursor.close()
    connection.close()
    return records

@employee_time_register.route('/work_analysis', methods=['GET'])
@login_required
def view_employee_work_analysis():
    """
    View function to analyze employee work time visually.
    """
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Get company ID from logged-in user
        domain = current_user.username.split('@')[1]
        cursor.execute("SELECT CompanyID FROM companies WHERE CompanyDomain = %s", (domain,))
        company = cursor.fetchone()
        if not company:
            flash("No company associated with your account.", "danger")
            return redirect(url_for('views.dashboard'))

        company_id = company["CompanyID"]

        # Get request parameters
        employee_id = request.args.get('employee_id', None)
        start_date = request.args.get('start_date', (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d'))
        end_date = request.args.get('end_date', datetime.now().strftime('%Y-%m-%d'))

        # Fetch list of employees for this company
        table_employees = f"employees_{company_id}"
        cursor.execute(f"SELECT ID, First_name, Last_name FROM {table_employees}")
        employees = cursor.fetchall()

        if not employees:
            flash("No employees found for this company.", "danger")
            return redirect(url_for('views.dashboard'))

        # Find selected employee
        selected_employee = next((emp for emp in employees if str(emp["ID"]) == employee_id), None)

        if not selected_employee:
            flash("Employee not found.", "danger")
            return redirect(url_for('employee_time_register.view_employee_time_register'))

        # Fetch work records
        records = fetch_employee_work_data(company_id, employee_id, start_date, end_date)

        # Convert data into DataFrame
        df = pd.DataFrame(records)
        if df.empty:
            df["timestamp"] = []
            df["action_type"] = []
        else:
            df["date"] = df["timestamp"].apply(lambda x: x.date())
            df["hour"] = df["timestamp"].apply(lambda x: x.hour + x.minute / 60)

        # Calculate total work hours per day
        work_hours = {}
        for date in df["date"].unique():
            in_times = df[(df["date"] == date) & (df["action_type"] == "in")]["hour"].values
            out_times = df[(df["date"] == date) & (df["action_type"] == "out")]["hour"].values

            if len(in_times) > 0 and len(out_times) > 0:
                work_hours[date] = max(out_times) - min(in_times)

        # Prepare data for plotting
        dates = list(work_hours.keys())
        hours = list(work_hours.values())
        avg_hours = sum(hours) / len(hours) if hours else 0

        # Create the plot
        plt.figure(figsize=(10, 5))
        plt.scatter(dates, hours, color='blue', label='Daily Work Hours')
        plt.axhline(y=avg_hours, color='red', linestyle='--', label=f'Average: {avg_hours:.2f} h')
        plt.xlabel('Date')
        plt.ylabel('Work Hours')
        plt.title(f'Work Analysis: {selected_employee["First_name"]} {selected_employee["Last_name"]}')
        plt.legend()

        # Convert plot to base64 image
        img = io.BytesIO()
        plt.savefig(img, format='png')
        img.seek(0)
        plot_url = base64.b64encode(img.getvalue()).decode()
        plt.close()

        return render_template(
            'employee_work_analysis.html',
            plot_url=plot_url,
            start_date=start_date,
            end_date=end_date,
            employees=employees,
            selected_employee=selected_employee,
            employee_id=employee_id
        )

    except Exception as e:
        flash(f"Error fetching work analysis: {str(e)}", "danger")
        return redirect(url_for('views.dashboard'))

    finally:
        cursor.close()
        connection.close()


def analyze_scan_errors(company_id):
    """
    Analyzes employee scan data to detect errors such as:
    - Missing 'out' scans
    - Duplicate 'in' scans
    - Duplicate 'out' scans
    - 'Out' without preceding 'in'
    
    Errors are logged in the employee_time_errors_{company_id} table.
    """
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    table_register = f"employee_time_register_{company_id}"
    table_errors = f"employee_time_errors_{company_id}"

    try:
        # Get all employees who have scan records
        cursor.execute(f"SELECT DISTINCT employee_id FROM {table_register}")
        employees = cursor.fetchall()

        for emp in employees:
            employee_id = emp["employee_id"]

            # Fetch all scan records for this employee ordered by timestamp
            cursor.execute(f"""
                SELECT id, action_type, timestamp FROM {table_register}
                WHERE employee_id = %s ORDER BY timestamp
            """, (employee_id,))
            records = cursor.fetchall()

            last_action = None
            last_timestamp = None
            open_sessions = 0  # Track if there are unmatched 'in' scans

            for record in records:
                action_type = record["action_type"]
                timestamp = record["timestamp"]

                # Detect duplicate 'in' scans (multiple consecutive 'in' without 'out')
                if last_action == "in" and action_type == "in":
                    error_details = f"Duplicate 'in' scan detected at {timestamp}."
                    cursor.execute(f"""
                        INSERT INTO {table_errors} (employee_id, error_type, timestamp, details)
                        VALUES (%s, 'duplicate_in', %s, %s)
                    """, (employee_id, timestamp, error_details))

                # Detect duplicate 'out' scans (multiple consecutive 'out' without 'in')
                if last_action == "out" and action_type == "out":
                    error_details = f"Duplicate 'out' scan detected at {timestamp}."
                    cursor.execute(f"""
                        INSERT INTO {table_errors} (employee_id, error_type, timestamp, details)
                        VALUES (%s, 'duplicate_out', %s, %s)
                    """, (employee_id, timestamp, error_details))

                # Detect 'out' without a preceding 'in'
                if last_action is None and action_type == "out":
                    error_details = f"'Out' scan without preceding 'in' at {timestamp}."
                    cursor.execute(f"""
                        INSERT INTO {table_errors} (employee_id, error_type, timestamp, details)
                        VALUES (%s, 'out_without_in', %s, %s)
                    """, (employee_id, timestamp, error_details))

                # Detect missing 'out' scans (if new 'in' appears without previous 'out')
                if last_action == "in" and action_type == "in":
                    error_details = f"Missing 'out' scan before new 'in' at {timestamp}."
                    cursor.execute(f"""
                        INSERT INTO {table_errors} (employee_id, error_type, timestamp, details)
                        VALUES (%s, 'missing_out', %s, %s)
                    """, (employee_id, last_timestamp, error_details))

                # Update last action
                last_action = action_type
                last_timestamp = timestamp

        connection.commit()
        print("Scan error analysis completed.")

    except Exception as e:
        print(f"Error analyzing scan errors: {e}")
        connection.rollback()

    finally:
        cursor.close()
        connection.close()


