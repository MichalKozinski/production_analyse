from flask import Blueprint, render_template, request, flash, redirect, url_for, jsonify
from flask_login import login_required, current_user
from app.models import (
    create_company, get_all_companies, delete_company,
    get_all_users, set_user_active_status, generate_temporary_password,
    add_user, get_all_menu_items, get_db_connection
)

admin = Blueprint('admin', __name__, url_prefix='/admin')

@admin.route('/register_company', methods=['GET', 'POST'])
@login_required
def register_company():
    if current_user.role != 'system_admin':
        flash('Only system admins can register new companies.')
        return redirect(url_for('views.dashboard'))

    if request.method == 'POST':
        company_name = request.form.get('company_name')
        company_domain = request.form.get('company_domain')

        if not company_name or not company_domain:
            flash('Please provide both company name and domain.')
            return redirect(url_for('admin.register_company'))

        create_company(company_name, company_domain)
        return redirect(url_for('admin.manage_companies'))

    return render_template('admin/register_company.html')

@admin.route('/manage_companies')
@login_required
def manage_companies():
    if current_user.role != 'system_admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('views.dashboard'))
    
    companies = get_all_companies()
    return render_template('admin/manage_companies.html', companies=companies)

@admin.route('/delete_company/<int:company_id>', methods=['POST'])
@login_required
def delete_company_route(company_id):
    if current_user.role != 'system_admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('views.dashboard'))
    
    delete_company(company_id)
    flash('Company and related tables deleted successfully.', 'success')
    return redirect(url_for('admin.manage_companies'))

@admin.route('/manage_users', methods=['GET', 'POST'])
@login_required
def manage_users():
    if current_user.role != 'system_admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('views.dashboard'))
    
    users = get_all_users()
    companies = get_all_companies()

    if request.method == 'POST':
        action = request.form.get('action')
        user_id = request.form.get('user_id')

        if action == 'add_user':
            username_prefix = request.form.get('username_prefix')
            company_domain = request.form.get('company_domain')
            role = request.form.get('role')

            if not username_prefix or not company_domain or not role:
                flash('Please provide all details.', 'danger')
            else:
                username = f"{username_prefix}@{company_domain}"
                temporary_password = generate_temporary_password()
                hashed_password = generate_password_hash(temporary_password)
                add_user(username, hashed_password, role)
                flash(f'User {username} added successfully. Temporary password: {temporary_password}.', 'success')
        
        elif action in ['activate', 'deactivate'] and user_id:
            is_active = True if action == 'activate' else False
            set_user_active_status(user_id, is_active)
            status = 'activated' if is_active else 'deactivated'
            flash(f'User ID {user_id} {status} successfully.', 'success')
        
        return redirect(url_for('admin.manage_users'))

    return render_template('admin/manage_users.html', users=users, companies=companies)

@admin.route('/manage_menu', methods=['GET', 'POST'])
@login_required
def manage_menu():
    # Ensure only system admins can access this view
    if current_user.role != 'system_admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('views.dashboard'))

    # Fetch available menu items and companies
    menu_items = get_all_menu_items(current_user.role)
    companies = get_all_companies()

    if request.method == 'POST':
        company_id = request.form.get('company_id')
        selected_menu_items = request.form.getlist('menu_items')

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        try:
            # Iterate over selected menu items and add them if they don't exist
            for item_id in selected_menu_items:
                cursor.execute(
                    "SELECT id FROM company_menu_items WHERE company_id = %s AND menu_item_id = %s",
                    (company_id, item_id)
                )
                existing_record = cursor.fetchone()

                # If the record does not exist, add it
                if not existing_record:
                    cursor.execute(
                        "SELECT MenuType, name FROM menu_items WHERE id = %s",
                        (item_id,)
                    )
                    menu_item = cursor.fetchone()

                    if menu_item['MenuType'] == 'additional':
                        # Create a new table for 'additional' menu types
                        table_name = f"{menu_item['name'].lower()}_{company_id}"
                        create_table_query = f"""
                        CREATE TABLE IF NOT EXISTS {table_name} (
                            id INT AUTO_INCREMENT PRIMARY KEY,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        )
                        """
                        cursor.execute(create_table_query)

                    # Insert the new menu item into the company_menu_items table
                    cursor.execute(
                        "INSERT INTO company_menu_items (company_id, menu_item_id) VALUES (%s, %s)",
                        (company_id, item_id)
                    )

            # Commit changes to the database
            connection.commit()
            flash('Menu updated successfully.', 'success')

        except Exception as e:
            # Rollback in case of an error
            connection.rollback()
            flash(f'Error updating menu: {str(e)}', 'danger')

        finally:
            # Close the cursor and connection
            cursor.close()
            connection.close()

        # Redirect back to the manage menu page
        return redirect(url_for('admin.manage_menu'))

    # Render the manage menu template
    return render_template('admin/manage_menu.html', companies=companies, menu_items=menu_items)


@admin.route('/manage_functionalities', methods=['GET', 'POST'])
@login_required
def manage_functionalities():
    if current_user.role != 'system_admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('views.dashboard'))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    if request.method == 'POST':
        functionality_name = request.form.get('functionality_name')
        view_function_name = request.form.get('view_function_name')
        menu_type = request.form.get('menu_type')  # Nowe pole: typ menu

        if not functionality_name or not view_function_name or not menu_type:
            flash('Please provide all required details.', 'danger')
        else:
            endpoint = f"{view_function_name}.view_{view_function_name}"
            insert_query = "INSERT INTO menu_items (name, endpoint, MenuType) VALUES (%s, %s, %s)"
            cursor.execute(insert_query, (functionality_name, endpoint, menu_type))
            connection.commit()

            # Tworzenie plików widoku i szablonu
            view_file_path = f"app/views/{view_function_name}.py"
            with open(view_file_path, 'w') as view_file:
                view_file.write(f"""
from flask import Blueprint, render_template
{view_function_name} = Blueprint('{view_function_name}', __name__)

@{view_function_name}.route('/{view_function_name}', methods=['GET', 'POST'])
def view_{view_function_name}():
    return render_template('{view_function_name}.html')
                """)

            template_file_path = f"app/templates/{view_function_name}.html"
            with open(template_file_path, 'w') as template_file:
                template_file.write(f"<h1>{functionality_name}</h1>\n<p>This is the {functionality_name} functionality.</p>")

            flash(f'Functionality "{functionality_name}" created successfully.', 'success')

        return redirect(url_for('admin.manage_functionalities'))

    cursor.execute("SELECT * FROM menu_items")
    functionalities = cursor.fetchall()
    
    cursor.close()
    connection.close()

    return render_template('admin/manage_functionalities.html', functionalities=functionalities)

@admin.route('/get_functionalities/<int:company_id>')
@login_required
def get_functionalities(company_id):
    if current_user.role != 'system_admin':
        return jsonify({'assigned': [], 'available': []})

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    assigned_query = """
        SELECT mi.id, mi.name
        FROM menu_items mi
        JOIN company_menu_items cmi ON mi.id = cmi.menu_item_id
        WHERE cmi.company_id = %s
    """
    cursor.execute(assigned_query, (company_id,))
    assigned_functionalities = cursor.fetchall()

    all_query = "SELECT id, name FROM menu_items"
    cursor.execute(all_query)
    all_functionalities = cursor.fetchall()

    cursor.close()
    connection.close()

    assigned_ids = {func['id'] for func in assigned_functionalities}
    available_functionalities = [
        func for func in all_functionalities if func['id'] not in assigned_ids
    ]

    return jsonify({
        'assigned': assigned_functionalities,
        'available': available_functionalities
    })
