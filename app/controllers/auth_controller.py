from flask import Blueprint, render_template, abort, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from app.extensions import db
from app.models.user import User
from app.utils import (
    validate_email, 
    validate_password, 
    validate_phone, 
    validate_username,
    send_welcome_email,
)

auth = Blueprint('auth', __name__, url_prefix='/auth')

# ============== REGISTRATION ==============

@auth.route('/register', methods=['GET', 'POST'])
def register():
    try:
        # If user is already logged in, redirect to home
        if current_user.is_authenticated:
            flash('You are already logged in.', 'info')
            return redirect(url_for('main.home'))
        
        if request.method == 'POST':
            # Get form data
            first_name = request.form.get('first_name', '').strip()
            last_name = request.form.get('last_name', '').strip()
            username = request.form.get('username', '').strip()
            email = request.form.get('email', '').strip().lower()
            phone = request.form.get('phone', '').strip()
            password = request.form.get('password', '').strip()
            confirm_password = request.form.get('confirm_password', '').strip()
            
            # Validation
            errors = []
            
            # First name validation
            if not first_name:
                errors.append('First name is required')
            elif len(first_name) < 2:
                errors.append('First name must be at least 2 characters')
            
            # Username validation
            is_valid, msg = validate_username(username)
            if not is_valid:
                errors.append(msg)
            
            # Email validation
            is_valid, msg = validate_email(email)
            if not is_valid:
                errors.append(msg)
            
            # Phone validation (optional)
            is_valid, msg = validate_phone(phone)
            if not is_valid:
                errors.append(msg)
            
            # Password validation
            is_valid, msg = validate_password(password)
            if not is_valid:
                errors.append(msg)
            
            # Confirm password
            if password != confirm_password:
                errors.append('Passwords do not match')
            
            # Check if username already exists
            if User.query.filter_by(username=username).first():
                errors.append('Username already exists')
            
            # Check if email already exists
            if User.query.filter_by(email=email).first():
                errors.append('Email already registered')
            
            # If there are errors, flash them and return
            if errors:
                for error in errors:
                    flash(error, 'danger')
                return render_template('auth/register.html')
            
            # Create new user
            try:
                new_user = User(
                    first_name=first_name,
                    last_name=last_name if last_name else None,
                    username=username,
                    email=email,
                    phone=phone if phone else None,
                    role='user'
                )
                new_user.set_password(password)
                
                # Save to database
                db.session.add(new_user)
                db.session.commit()
                
                # Send welcome email (optional - won't block registration if it fails)
                send_welcome_email(email, username)
                
                flash('Registration successful! Please log in.', 'success')
                return redirect(url_for('auth.login'))
                
            except Exception as e:
                db.session.rollback()
                flash('An error occurred during registration. Please try again.', 'danger')
                print(f"Registration error: {str(e)}")
                return render_template('auth/register.html')
        
        # GET request - show registration form
        return render_template('auth/register.html')
    
    except Exception as e:
        print(f"Error in register route: {str(e)}")
        abort(500)

# ============== LOGIN ==============

@auth.route('/login', methods=['GET', 'POST'])
def login():
    try:
        if current_user.is_authenticated:
            flash('You are already logged in.', 'info')
            return redirect(url_for('main.home'))
        
        if request.method == 'POST':
            username_or_email = request.form.get('email', '').strip()
            password = request.form.get('password', '').strip()
            remember_me = request.form.get('remember') == 'on'
            errors = []
            
            if not username_or_email:
                errors.append('Username or email is required')
            
            if not password:
                errors.append('Password is required')
            
            # If there are errors, flash them and return
            if errors:
                for error in errors:
                    flash(error, 'danger')
                return render_template('auth/login.html')
            
            user = User.query.filter(
                (User.username == username_or_email) | 
                (User.email == username_or_email.lower())
            ).first()
            
            if not user or not user.check_password(password):
                flash('Invalid username/email or password', 'danger')
                return render_template('auth/login.html')
            
            # Check if user account is active
            if user.is_blocked():
                flash('Your account has been deactivated. Please contact support.', 'danger')
                return render_template('auth/login.html')
            
            login_user(user, remember=remember_me)
            
            flash(f'Welcome back, {user.get_full_name()}!', 'success')
            
            next_page = request.args.get('next')
            if next_page and next_page.startswith('/') and not next_page.startswith('//') and '\\' not in next_page:
                return redirect(next_page)
            else:
                return redirect(url_for('main.home'))
        
        # GET request - show login form
        return render_template('auth/login.html')
    
    except Exception as e:
        print(f"Error in login route: {str(e)}")
        flash('Something went wrong. Please try again.', 'danger')
        return render_template('auth/login.html')
    
# ============== LOGOUT ==============

@auth.route('/logout')
@login_required
def logout():
    try:
        logout_user()
        flash('You have been logged out.', 'info')
        return redirect(url_for('main.home'))
    except Exception as e:
        abort(500)
