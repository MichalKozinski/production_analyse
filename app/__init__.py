import os
import importlib
from flask import Flask
from flask_login import LoginManager, current_user
from .models import get_user_by_id, create_initial_admin
from app.auth import auth
from cryptography.fernet import Fernet
from dotenv import load_dotenv

load_dotenv()
encryption_key = os.getenv("SECRET_KEY").encode()
cipher = Fernet(encryption_key)

login_manager = LoginManager()

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = b'\x8b\x9b\xa8_l\x08\xb0\x84\x0e\x8e\x01\xc0z/\x89\xce\x1dC\xcd\x06\xdd\xdd{\xf3'

    # Inject permissions into templates
    @app.context_processor
    def inject_permissions():
        is_admin = False
        if current_user.is_authenticated:
            is_admin = current_user.role == 'admin'
        return dict(is_admin=is_admin)

    login_manager.init_app(app)

    def register_blueprints(app):
        views_dir = os.path.join(os.path.dirname(__file__), 'views')

        # Dynamically register blueprints from the views directory
        for module_name in os.listdir(views_dir):
            if module_name == 'views.py':  # Pomijamy blueprint `views`
                continue   
            module_path = os.path.join(views_dir, module_name)

            if module_name.endswith('.py') and module_name != '__init__.py':
                module_name = module_name[:-3]
            elif os.path.isdir(module_path) and os.path.exists(os.path.join(module_path, '__init__.py')):
                pass
            else:
                continue

            try:
                print(f"Attempting to import module: app.views.{module_name}")
                module = importlib.import_module(f'app.views.{module_name}')
                print(f"Imported module: {module_name}")
                if hasattr(module, module_name):
                    blueprint = getattr(module, module_name)
                    print(f"Registering blueprint: {module_name}")
                    app.register_blueprint(blueprint, url_prefix=f"/{module_name}")
                    print(f"Blueprint '{module_name}' registered successfully with prefix '/{module_name}'.")
                else:
                    print(f"No blueprint found in module: {module_name}")

            except ImportError as e:
                print(f"Failed to import module '{module_name}': {e}")
            except Exception as e:
                print(f"Failed to register blueprint '{module_name}': {e}")

        # Dynamically add routes from the menu_items table
        with app.app_context():
            from app.models import get_db_connection
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            cursor.execute("SELECT id, name, endpoint FROM menu_items")
            menu_items = cursor.fetchall()

            for item in menu_items:
                try:
                    print(f"Attempting to register route for endpoint: {item['endpoint']}")
                    endpoint_parts = item['endpoint'].split('.')
                    if len(endpoint_parts) == 2:
                        blueprint_name, view_name = endpoint_parts
                        module = importlib.import_module(f"app.views.{blueprint_name}")
                        if hasattr(module, blueprint_name):
                            blueprint = getattr(module, blueprint_name)
                            if blueprint not in app.blueprints.values():
                                app.register_blueprint(blueprint, url_prefix=f"/{blueprint_name}")
                            print(f"Route '{item['endpoint']}' registered successfully.")
                    else:
                        print(f"Invalid endpoint format: {item['endpoint']}")
                except Exception as e:
                    print(f"Failed to register route for {item['endpoint']}: {e}")

            cursor.close()
            connection.close()

    from app.views.views import views
    app.register_blueprint(views, url_prefix='/')

    register_blueprints(app)

    # Register static blueprints
    #from app.views import views
    #from app.auth import auth
    from app.api import api

    #app.register_blueprint(views, url_prefix='/')
    app.register_blueprint(api, url_prefix='/api')
    #app.register_blueprint(admin)
    #app.register_blueprint(company)
    app.register_blueprint(auth)

    @login_manager.user_loader
    def load_user(user_id):
        return get_user_by_id(user_id)

    # Create the initial admin user
    with app.app_context():
        create_initial_admin()

    return app