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
CREATE TABLE user_menu_items (
    user_id INT NOT NULL,
    menu_item_id INT NOT NULL,
    PRIMARY KEY (user_id, menu_item_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (menu_item_id) REFERENCES menu_items(id) ON DELETE CASCADE
)
'''

cursor.execute(query)


