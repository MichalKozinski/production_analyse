from flask import Blueprint, render_template, request, flash, redirect, url_for, jsonify
from flask_login import login_required, current_user
from app.models import (
    get_users_by_company, generate_temporary_password, add_user,
    set_user_active_status, delete_user_by_id, get_db_connection
)

company = Blueprint('company', __name__, url_prefix='/company')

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
                flash(f'User {username} added successfully. Temporary password: {temporary_password}.', 'success')
        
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

@company.route('/manage_user_menu', methods=['GET', 'POST'])
@login_required
def manage_user_menu():
    if current_user.role != 'company_admin':
        flash('No permission for this operation', 'danger')
        return redirect(url_for('views.dashboard'))

    try:
        domain = current_user.username.split('@')[1]
    except IndexError:
        flash('Wrong email format', 'danger')
        return redirect(url_for('views.dashboard'))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    # Get company ID
    company_id_query = "SELECT CompanyID FROM companies WHERE CompanyDomain = %s"
    cursor.execute(company_id_query, (domain,))
    company_id_result = cursor.fetchone()

    if not company_id_result:
        flash('Could not find company for domain', 'danger')
        cursor.close()
        connection.close()
        return redirect(url_for('views.dashboard'))

    company_id = company_id_result['CompanyID']

    # Get all users for the company
    users_query = "SELECT id, username FROM users WHERE username LIKE %s AND role != 'company_admin'"
    cursor.execute(users_query, (f"%@{domain}",))
    users = cursor.fetchall()

    # Get selected user
    user_id = request.args.get('user_id', type=int)
    if not user_id and users:
        user_id = users[0]['id']

    # Get assigned menu items for the selected user
    assigned_menu_items_query = """
        SELECT mi.id AS menu_item_id, mi.name AS menu_item_name
        FROM menu_items mi
        JOIN user_menu_items umi ON mi.id = umi.menu_item_id
        WHERE umi.user_id = %s
    """
    cursor.execute(assigned_menu_items_query, (user_id,))
    assigned_menu_items = cursor.fetchall()

    # Get available menu items for the selected user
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
        selected_menu_items_to_add = request.form.getlist('menu_items')  # New items to add

        if not user_id:
            flash('Choose user', 'danger')
            cursor.close()
            connection.close()
            return redirect(url_for('company.manage_user_menu'))

        # Add new items
        if selected_menu_items_to_add:
            insert_query = "INSERT INTO user_menu_items (user_id, menu_item_id) VALUES (%s, %s)"
            for item_id in map(int, selected_menu_items_to_add):
                cursor.execute(insert_query, (user_id, item_id))
            connection.commit()
            flash('Menu updated successfully', 'success')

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

    domain = current_user.username.split('@')[-1]
    company_id_query = "SELECT CompanyID FROM companies WHERE CompanyDomain = %s"
    cursor.execute(company_id_query, (domain,))
    company_id_result = cursor.fetchone()
    if not company_id_result:
        cursor.close()
        connection.close()
        return jsonify({'error': 'Company not found'}), 404

    company_id = company_id_result['CompanyID']

    assigned_menu_items_query = """
        SELECT mi.id AS menu_item_id, mi.name AS menu_item_name
        FROM menu_items mi
        JOIN user_menu_items umi ON mi.id = umi.menu_item_id
        WHERE umi.user_id = %s
    """
    cursor.execute(assigned_menu_items_query, (user_id,))
    assigned_menu_items = cursor.fetchall()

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

@company.route('/remove_user_menu_item/<int:user_id>/<int:menu_item_id>', methods=['POST'])
@login_required
def remove_user_menu_item(user_id, menu_item_id):
    if current_user.role != 'company_admin':
        return jsonify({'error': 'Unauthorized'}), 403

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        delete_query = "DELETE FROM user_menu_items WHERE user_id = %s AND menu_item_id = %s"
        cursor.execute(delete_query, (user_id, menu_item_id))
        connection.commit()
        return jsonify({'success': True})
    except Exception as e:
        connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        connection.close()
