from flask import Blueprint, render_template, request, flash, redirect, url_for
from flask_login import login_required, current_user
from app.models import get_db_connection

views = Blueprint('views', __name__)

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
        # Dynamic menu for regular users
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
