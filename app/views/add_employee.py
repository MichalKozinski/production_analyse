from flask import Blueprint, render_template, request, flash, redirect, url_for
from flask_login import login_required, current_user
from app.models import get_db_connection
from utils.encryption import encrypt_data, decrypt_data
from app import cipher
from datetime import datetime

add_employee = Blueprint('add_employee', __name__)

@add_employee.route('/add_employee', methods=['GET', 'POST'])
@login_required
def view_add_employee():
    """
    View for adding and managing employees.
    Fetches employees, system users, and available work types dynamically.
    """
    try:
        # Extract company domain from the user's email
        domain = current_user.username.split('@')[1]
    except IndexError:
        flash('Invalid email format. Please contact the administrator.', 'danger')
        return redirect(url_for('views.dashboard'))

    employees = []
    users = []
    work_types = []

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    try:
        # Get CompanyID
        cursor.execute("SELECT CompanyID FROM companies WHERE CompanyDomain = %s", (domain,))
        company = cursor.fetchone()
        if not company:
            flash('No company found for your domain. Please contact the administrator.', 'danger')
            return redirect(url_for('views.dashboard'))

        company_id = company['CompanyID']
        table_name = f"employees_{company_id}"

        # Fetch employees
        cursor.execute(f"SELECT * FROM {table_name}")
        employees = cursor.fetchall()
        for employee in employees:
            employee['Phone'] = decrypt_data(employee['Phone'], cipher)
            employee['Email'] = decrypt_data(employee['Email'], cipher)

        # Fetch system users for dropdown
        cursor.execute(
            "SELECT id, username FROM users WHERE username LIKE %s AND role != 'system_admin'", 
            (f"%@{domain}",)
        )
        users = cursor.fetchall()

        # Fetch available work types dynamically
        cursor.execute("SELECT ID, TypeName FROM work_types")
        work_types = cursor.fetchall()

    except Exception as e:
        flash(f'Error fetching data: {str(e)}', 'danger')
    finally:
        cursor.close()
        connection.close()

    if request.method == 'POST':
        # Retrieve form data
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        job_title = request.form.get('job_title')
        line = request.form.get('line')
        phone = encrypt_data(request.form.get('phone'), cipher)
        email = encrypt_data(request.form.get('email'), cipher)
        id_number = encrypt_data(request.form.get('id_number'), cipher)
        hire_date = request.form.get('hire_date')
        system_user_id = request.form.get('system_user_id')
        system_user_id = int(system_user_id) if system_user_id else None
        work_type = request.form.get('work_type')  # New WorkType field

        # Validate required fields
        if not all([first_name, last_name, job_title, phone, email, id_number, hire_date, work_type]):
            flash('All required fields must be filled.', 'danger')
            return redirect(url_for('add_employee.view_add_employee'))

        try:
            connection = get_db_connection()
            cursor = connection.cursor()
            query = f"""
                INSERT INTO {table_name} 
                (Status, First_name, Last_name, Job_title, Line, Phone, Email, IDnumber, Hire_date, System_user_id, WorkType) 
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            cursor.execute(query, (
                'Active', first_name, last_name, job_title, line, phone, email, id_number, hire_date, system_user_id, work_type
            ))
            connection.commit()
            flash('Employee added successfully.', 'success')
        except Exception as e:
            flash(f'Error adding employee: {str(e)}', 'danger')
        finally:
            cursor.close()
            connection.close()

        return redirect(url_for('add_employee.view_add_employee'))

    return render_template('add_employee.html', employees=employees, users=users, work_types=work_types)

@add_employee.route('/deactivate_employee/<int:employee_id>', methods=['GET'])
@login_required
def deactivate_employee(employee_id):
    try:
        domain = current_user.username.split('@')[1]
    except IndexError:
        flash('Invalid email format. Please contact the administrator.', 'danger')
        return redirect(url_for('add_employee.view_add_employee'))

    connection = get_db_connection()
    cursor = connection.cursor()
    try:
        query = "SELECT CompanyID FROM companies WHERE CompanyDomain = %s"
        cursor.execute(query, (domain,))
        company = cursor.fetchone()
        if not company:
            flash('No company found for your domain.', 'danger')
            return redirect(url_for('add_employee.view_add_employee'))

        company_id = company['CompanyID']
        table_name = f"employees_{company_id}"

        # Deactivate employee
        query = f"UPDATE {table_name} SET Status = 'Inactive' WHERE EmployeeID = %s"
        cursor.execute(query, (employee_id,))
        connection.commit()
        flash('Employee deactivated successfully.', 'success')
    except Exception as e:
        flash(f'Error deactivating employee: {str(e)}', 'danger')
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for('add_employee.view_add_employee'))

@add_employee.route('/activate_employee/<int:employee_id>', methods=['GET'])
@login_required
def activate_employee(employee_id):
    try:
        domain = current_user.username.split('@')[1]
    except IndexError:
        flash('Invalid email format. Please contact the administrator.', 'danger')
        return redirect(url_for('add_employee.view_add_employee'))

    connection = get_db_connection()
    cursor = connection.cursor()
    try:
        query = "SELECT CompanyID FROM companies WHERE CompanyDomain = %s"
        cursor.execute(query, (domain,))
        company = cursor.fetchone()
        if not company:
            flash('No company found for your domain.', 'danger')
            return redirect(url_for('add_employee.view_add_employee'))

        company_id = company['CompanyID']
        table_name = f"employees_{company_id}"

        # Activate employee
        query = f"UPDATE {table_name} SET Status = 'Active' WHERE EmployeeID = %s"
        cursor.execute(query, (employee_id,))
        connection.commit()
        flash('Employee activated successfully.', 'success')
    except Exception as e:
        flash(f'Error activating employee: {str(e)}', 'danger')
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for('add_employee.view_add_employee'))


@add_employee.route('/update_employee/<int:employee_id>', methods=['POST'])
@login_required
def update_employee(employee_id):
    try:
        domain = current_user.username.split('@')[1]
    except IndexError:
        flash('Invalid email format. Please contact the administrator.', 'danger')
        return redirect(url_for('add_employee.view_add_employee'))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    try:
        query = "SELECT CompanyID FROM companies WHERE CompanyDomain = %s"
        cursor.execute(query, (domain,))
        company = cursor.fetchone()
        if not company:
            flash('No company found for your domain.', 'danger')
            return redirect(url_for('add_employee.view_add_employee'))

        company_id = company['CompanyID']
        table_name = f"employees_{company_id}"

        # Downlada data from form
        job_title = request.form.get('job_title')
        line = request.form.get('line')
        phone = encrypt_data(request.form.get('phone'), cipher)
        email = encrypt_data(request.form.get('email'), cipher)
        system_user_id = request.form.get('system_user_id')

        # Update employee
        query = f"""
            UPDATE {table_name}
            SET Job_title = %s, Line = %s, Phone = %s, Email = %s, System_user_id = %s
            WHERE EmployeeID = %s
        """
        cursor.execute(query, (job_title, line, phone, email, system_user_id, employee_id))
        connection.commit()

        flash('Employee updated successfully.', 'success')
    except Exception as e:
        flash(f'Error updating employee: {str(e)}', 'danger')
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for('add_employee.view_add_employee'))
