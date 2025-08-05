import mysql.connector

db_config = {
    'host' : 'localhost',
    'user' : 'flask_user',
    'password' : 'Knf_2291',
    'database' : 'mkoproject'
}

connection = mysql.connector.connect(**db_config)

cursor = connection.cursor()
query = '''
CREATE TABLE menu_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    endpoint VARCHAR(100) NOT NULL
)
'''

cursor.execute(query)

cursor = connection.cursor()
query = '''
CREATE TABLE company_menu_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    company_id INT NOT NULL,
    menu_item_id INT NOT NULL,
    FOREIGN KEY (menu_item_id) REFERENCES menu_items(id)
)
'''

cursor.execute(query)

