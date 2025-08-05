from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from .models import get_user_by_username, add_user, update_user_password

auth = Blueprint('auth', __name__)

@auth.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = get_user_by_username(username)
        if user and check_password_hash(user.password, password):
            print(f"User active status: {user.is_active}")
            if user.is_active:
                login_user(user)
                flash('Logged in successfully.', 'success')
                return redirect(url_for('views.dashboard'))
            else:
                flash('Account is inactive. Please contact the administrator.', 'danger')
        else:
            flash('Invalid username or password.', 'danger')
    return render_template('login.html')

@auth.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))

@auth.route('/register', methods=['GET', 'POST'])
@login_required
def register():
    if current_user.role != 'admin':
        flash('Only administrators can register new users.')
        return redirect(url_for('views.home'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        role = request.form.get('role')

        if get_user_by_username(username):
            flash('Username already exists.')
            return redirect(url_for('auth.register'))
        
        hashed_password = generate_password_hash(password, method='sha256')
        add_user(username, hashed_password, role)
        flash('User registered successfully.')
        return redirect(url_for('auth.login'))
    return render_template('register.html')

@auth.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')

        if new_password != confirm_password:
            flash('New passwords do not match.', 'danger')
            return redirect(url_for('auth.change_password'))

        if not check_password_hash(current_user.password, current_password):
            flash('Current password is incorrect.', 'danger')
            return redirect(url_for('auth.change_password'))

        hashed_password = generate_password_hash(new_password)
        update_user_password(current_user.id, hashed_password)
        flash('Password updated successfully.', 'success')
        return redirect(url_for('views.dashboard'))

    return render_template('auth/change_password.html')