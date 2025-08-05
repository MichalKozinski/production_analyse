from flask import Blueprint, render_template, request, flash, redirect, url_for, jsonify
from flask_login import login_required, current_user
from .models import add_user, create_company, get_all_companies, delete_company, get_all_users, update_user_password, get_users_by_company, generate_temporary_password, set_user_active_status, get_db_connection, get_all_menu_items
from werkzeug.security import generate_password_hash, check_password_hash

views = Blueprint('views', __name__,)
admin = Blueprint('admin', __name__, url_prefix='/admin')
company = Blueprint('company', __name__, url_prefix='/company')
auth = Blueprint('auth', __name__, url_prefix='/auth')

@views.route('/')
def home():
    return render_template('home.html')

@views.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'system_admin':
        menu_items = [
            {'name': 'Manage Companies', 'endpoint': 'admin.manage_companies'},
            {'name': 'Manage Users', 'endpoint': 'admin.manage_users'}
        ]
    elif current_user.role == 'company_admin':
        menu_items = [
            {'name': 'Manage Company Data', 'endpoint': 'company.manage_data'},
            {'name': 'Manage Company Users', 'endpoint': 'company.manage_users'}
        ]
    else:
        # Download dynamic menu for user
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT mi.name, mi.endpoint
            FROM user_menu_items umi
            JOIN menu_items mi ON umi.menu_item_id = mi.id
            WHERE umi.user_id = %s
        """
        cursor.execute(query, (current_user.id,))
        menu_items = cursor.fetchall()

        cursor.close()
        connection.close()

    return render_template('dashboard.html', menu_items=menu_items)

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
        #flash('Company created successfully.')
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
                flash(f'User {username} added successfully. Temporary password: {temporary_password}. Please save it and provide it to the user.', 'success')
        
        elif action in ['activate', 'deactivate'] and user_id:
            is_active = True if action == 'activate' else False
            set_user_active_status(user_id, is_active)
            status = 'activated' if is_active else 'deactivated'
            flash(f'User ID {user_id} {status} successfully.', 'success')
        
        return redirect(url_for('admin.manage_users'))

    return render_template('admin/manage_users.html', users=users, companies=companies)

@company.route('/manage_data')
@login_required
def manage_data():
    if current_user.role != 'company_admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('views.dashboard'))
    return render_template('company/manage_data.html')

@company.route('/manage_users', methods=['GET', 'POST'])
@login_required
def manage_users():
    if current_user.role != 'company_admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('views.dashboard'))

    company_domain = current_user.username.split('@')[-1]
    users = get_users_by_company(company_domain)

    if request.method == 'POST':
        action = request.form.get('action')
        user_id = request.form.get('user_id')

        if action == 'add_user':
            username_prefix = request.form.get('username_prefix')
            role = request.form.get('role')

            if not username_prefix or not role:
                flash('Please provide all details.', 'danger')
            else:
                username = f"{username_prefix}@{company_domain}"
                temporary_password = generate_temporary_password()
                hashed_password = generate_password_hash(temporary_password)
                add_user(username, hashed_password, role, True)
                flash(f'User {username} added successfully. Temporary password: {temporary_password}. Please save it and provide it to the user.', 'success')
        
        elif action in ['activate', 'deactivate'] and user_id:
            is_active = True if action == 'activate' else False
            set_user_active_status(user_id, is_active)
            status = 'activated' if is_active else 'deactivated'
            flash(f'User ID {user_id} {status} successfully.', 'success')
        
        return redirect(url_for('company.manage_users'))

    return render_template('company/manage_users.html', users=users)

@company.route('/delete_user/<int:user_id>', methods=['POST'])
@login_required
def delete_user(user_id):
    if current_user.role != 'company_admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('views.dashboard'))
    
    delete_user_by_id(user_id)
    flash('User deleted successfully.', 'success')
    return redirect(url_for('company.manage_users'))

#@company.route('/change_password', methods=['GET', 'POST'])
#@login_required
#def change_password():
 #   if current_user.role != 'company_admin':
 #       flash('Access denied.', 'danger')
 #       return redirect(url_for('views.dashboard'))

  #  if request.method == 'POST':
  #     current_password = request.form.get('current_password')
   #     new_password = request.form.get('new_password')
  #      confirm_password = request.form.get('confirm_password')
#
  #      if new_password != confirm_password:
  #          flash('New passwords do not match.', 'danger')
  #          return redirect(url_for('company.change_password'))

  #      if not check_password_hash(current_user.password, current_password):
   #         flash('Current password is incorrect.', 'danger')
  #          return redirect(url_for('company.change_password'))

  #      hashed_password = generate_password_hash(new_password)
  #      update_user_password(current_user.id, hashed_password)
  #      flash('Password updated successfully.', 'success')
  #      return redirect(url_for('views.dashboard'))

  #  return render_template('company/change_password.html')
  
@company.route('/manage_user_menu', methods=['GET', 'POST'])
@login_required
def manage_user_menu():
    if current_user.role != 'company_admin':
        flash('No permission for this operation', 'danger')
        return redirect(url_for('views.dashboard'))

    # Taking domain from username
    try:
        domain = current_user.username.split('@')[1]
    except IndexError:
        flash('Wrong email format', 'danger')
        return redirect(url_for('views.dashboard'))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    # Taking ComapnyID from domain
    company_id_query = "SELECT CompanyID FROM companies WHERE CompanyDomain = %s"
    cursor.execute(company_id_query, (domain,))
    company_id_result = cursor.fetchone()

    if not company_id_result:
        flash('Could not found company for domain', 'danger')
        cursor.close()
        connection.close()
        return redirect(url_for('views.dashboard'))

    company_id = company_id_result['CompanyID']

    # Download user for company
    users_query = "SELECT id, username FROM users WHERE username LIKE %s AND role != 'company_admin'"
    cursor.execute(users_query, (f"%@{domain}",))
    users = cursor.fetchall()

    # Taking ID for user
    user_id = request.args.get('user_id', type=int)
    if not user_id and users:
        user_id = users[0]['id']  

    # Taking menu items for users
    assigned_menu_items_query = """
        SELECT mi.id AS menu_item_id, mi.name AS menu_item_name
        FROM menu_items mi
        JOIN user_menu_items umi ON mi.id = umi.menu_item_id
        WHERE umi.user_id = %s
    """
    cursor.execute(assigned_menu_items_query, (user_id,))
    assigned_menu_items = cursor.fetchall()

    # Taking menu item for company which are not assigned for user
    available_menu_items_query = """
        SELECT mi.id AS menu_item_id, mi.name AS menu_item_name
        FROM menu_items mi
        JOIN company_menu_items cmi ON mi.id = cmi.menu_item_id
        WHERE cmi.company_id = %s
        AND mi.id NOT IN (
            SELECT menu_item_id FROM user_menu_items WHERE user_id = %s
        )
    """
    cursor.execute(available_menu_items_query, (company_id, user_id))
    available_menu_items = cursor.fetchall()

    if request.method == 'POST':
        user_id = request.form.get('user_id')
        selected_menu_items = request.form.getlist('menu_items')

        if not user_id:
            flash('Choose user', 'danger')
            cursor.close()
            connection.close()
            return redirect(url_for('company.manage_user_menu'))

        # Delete assignments for elements which are not choose
        if selected_menu_items:
            current_menu_items_query = """
                SELECT menu_item_id FROM user_menu_items WHERE user_id = %s
            """
            cursor.execute(current_menu_items_query, (user_id,))
            current_menu_items = [item['menu_item_id'] for item in cursor.fetchall()]

            items_to_delete = set(current_menu_items) - set(map(int, selected_menu_items))
            items_to_add = set(map(int, selected_menu_items)) - set(current_menu_items)

            # Delete old assignments
            if items_to_delete:
                delete_query = "DELETE FROM user_menu_items WHERE user_id = %s AND menu_item_id = %s"
                for item_id in items_to_delete:
                    cursor.execute(delete_query, (user_id, item_id))

            # Add new assignments
            if items_to_add:
                insert_query = "INSERT INTO user_menu_items (user_id, menu_item_id) VALUES (%s, %s)"
                for item_id in items_to_add:
                    cursor.execute(insert_query, (user_id, item_id))

            connection.commit()
            flash('Menu updated successfully', 'success')
        else:
            flash('No marked functionalities. Nothing changed', 'info')

        return redirect(url_for('company.manage_user_menu', user_id=user_id))

    cursor.close()
    connection.close()
    return render_template(
        'company/manage_user_menu.html',
        users=users,
        assigned_menu_items=assigned_menu_items,
        available_menu_items=available_menu_items,
        selected_user_id=user_id
    )

@company.route('/get_user_menu/<int:user_id>')
@login_required
def get_user_menu(user_id):
    if current_user.role != 'company_admin':
        return jsonify({'error': 'Unauthorized'}), 403

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    # Taking company domain
    domain = current_user.username.split('@')[-1]
    company_id_query = "SELECT CompanyID FROM companies WHERE CompanyDomain = %s"
    cursor.execute(company_id_query, (domain,))
    company_id_result = cursor.fetchone()
    if not company_id_result:
        cursor.close()
        connection.close()
        return jsonify({'error': 'Company not found'}), 404

    company_id = company_id_result['CompanyID']

    # Download assigned menu elements
    assigned_menu_items_query = """
        SELECT mi.id AS menu_item_id, mi.name AS menu_item_name
        FROM menu_items mi
        JOIN user_menu_items umi ON mi.id = umi.menu_item_id
        WHERE umi.user_id = %s
    """
    cursor.execute(assigned_menu_items_query, (user_id,))
    assigned_menu_items = cursor.fetchall()

    # Download menu items for user
    available_menu_items_query = """
        SELECT mi.id AS menu_item_id, mi.name AS menu_item_name
        FROM menu_items mi
        JOIN company_menu_items cmi ON mi.id = cmi.menu_item_id
        WHERE cmi.company_id = %s
        AND mi.id NOT IN (
            SELECT menu_item_id FROM user_menu_items WHERE user_id = %s
        )
    """
    cursor.execute(available_menu_items_query, (company_id, user_id))
    available_menu_items = cursor.fetchall()

    cursor.close()
    connection.close()

    return jsonify({
        'assigned_menu_items': assigned_menu_items,
        'available_menu_items': available_menu_items
    })


@company.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    return redirect(url_for('auth.change_password'))

@admin.route('/manage_menu', methods=['GET', 'POST'])
@login_required
def manage_menu():
    if current_user.role != 'system_admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('views.dashboard'))

    menu_items = get_all_menu_items(current_user.role)
    companies = get_all_companies()

    if request.method == 'POST':
        company_id = request.form.get('company_id')
        selected_menu_items = request.form.getlist('menu_items')

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        delete_query = "DELETE FROM company_menu_items WHERE company_id = %s"
        cursor.execute(delete_query, (company_id,))

        insert_query = "INSERT INTO company_menu_items (company_id, menu_item_id) VALUES (%s, %s)"
        for item_id in selected_menu_items:
            cursor.execute(insert_query, (company_id, item_id))

        connection.commit()
        flash('Menu updated successfully', 'success')
        return redirect(url_for('admin.manage_menu'))

        cursor.close()
        connection.close()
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

        if not functionality_name or not view_function_name:
            flash('Please provide all required details.', 'danger')
        else:
            # Endpoint should match the blueprint name
            endpoint = view_function_name  # No 'views.' prefix
            insert_query = "INSERT INTO menu_items (name, endpoint) VALUES (%s, %s)"
            cursor.execute(insert_query, (functionality_name, endpoint))
            connection.commit()

            view_file_path = f"app/views/{view_function_name}.py"
            with open(view_file_path, 'w') as view_file:
                view_file.write(f"""
from flask import Blueprint, render_template, request, flash, redirect, url_for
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

    # Get assigned functionalities
    assigned_query = """
        SELECT mi.id, mi.name
        FROM menu_items mi
        JOIN company_menu_items cmi ON mi.id = cmi.menu_item_id
        WHERE cmi.company_id = %s
    """
    cursor.execute(assigned_query, (company_id,))
    assigned_functionalities = cursor.fetchall()

    # Get all functionalities
    all_query = "SELECT id, name FROM menu_items"
    cursor.execute(all_query)
    all_functionalities = cursor.fetchall()

    cursor.close()
    connection.close()

    # Show assigend fuctionalities
    assigned_ids = {func['id'] for func in assigned_functionalities}
    available_functionalities = [
        func for func in all_functionalities if func['id'] not in assigned_ids
    ]

    return jsonify({
        'assigned': assigned_functionalities,
        'available': available_functionalities
    })

@company.route('/remove_user_menu_item/<int:user_id>/<int:menu_item_id>', methods=['POST'])
@login_required
def remove_user_menu_item(user_id, menu_item_id):
    if current_user.role != 'company_admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        delete_query = "DELETE FROM user_menu_items WHERE user_id = %s AND menu_item_id = %s"
        cursor.execute(delete_query, (user_id, menu_item_id))
        connection.commit()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
    finally:
        cursor.close()
        connection.close()
