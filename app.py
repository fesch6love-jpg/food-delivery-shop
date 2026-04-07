from flask import Flask, render_template, request, redirect, session, url_for, Response
from functools import wraps
import sqlite3

app = Flask(__name__)
app.secret_key = 'super-secret-key'

# Настройки админа (ИЗМЕНИТЕ ПАРОЛЬ НА СВОЙ)
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "your_password_here"  # ← ИЗМЕНИТЕ ЭТОТ ПАРОЛЬ

# Функция для проверки логина и пароля
def check_auth(username, password):
    return username == ADMIN_USERNAME and password == ADMIN_PASSWORD

def authenticate():
    return Response(
        'Требуется авторизация', 401,
        {'WWW-Authenticate': 'Basic realm="Login Required"'}
    )

def requires_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.authorization
        if not auth or not check_auth(auth.username, auth.password):
            return authenticate()
        return f(*args, **kwargs)
    return decorated

# Подключение к БД
def get_db_connection():
    conn = sqlite3.connect('food_delivery.db')
    conn.row_factory = sqlite3.Row
    return conn

# Инициализация БД (с добавленным полем comment)
def init_db():
    conn = get_db_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            customer_phone TEXT NOT NULL,
            customer_address TEXT NOT NULL,
            order_items TEXT NOT NULL,
            total_price INTEGER NOT NULL,
            status TEXT DEFAULT 'Новый',
            order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            comment TEXT
        )
    ''')
    conn.commit()
    conn.close()

# ========== МЕНЮ (МИНИМУМ 5 ПОЗИЦИЙ, ИЗМЕНИТЕ НА СВОИ) ==========
menu = [
    {"id": 1, "name": "Бургер Классический", "price": 350, "category": "Бургеры", "image": "burger.jpg"},
    {"id": 2, "name": "Бургер Двойной", "price": 520, "category": "Бургеры", "image": "double_burger.jpg"},
    {"id": 3, "name": "Картошка фри", "price": 120, "category": "Закуски", "image": "fries.jpg"},
    {"id": 4, "name": "Наггетсы 6 шт", "price": 180, "category": "Закуски", "image": "nuggets.jpg"},
    {"id": 5, "name": "Морс клюквенный", "price": 150, "category": "Напитки", "image": "mors.jpg"},
    {"id": 6, "name": "Чизкейк", "price": 250, "category": "Десерты", "image": "cheesecake.jpg"},
    {"id": 7, "name": "Кола 0.5", "price": 100, "category": "Напитки", "image": "cola.jpg"},
    {"id": 8, "name": "Салат Цезарь", "price": 320, "category": "Салаты", "image": "caesar.jpg"}
]

# ========== МАРШРУТЫ ==========

@app.route('/')
def index():
    return render_template('index.html', menu=menu)

@app.route('/add_to_cart/<int:item_id>')
def add_to_cart(item_id):
    if 'cart' not in session:
        session['cart'] = []
    session['cart'].append(item_id)
    return redirect('/')

@app.route('/remove_from_cart/<int:item_id>')
def remove_from_cart(item_id):
    if 'cart' in session and item_id in session['cart']:
        session['cart'].remove(item_id)
    return redirect('/cart')

@app.route('/cart')
def cart():
    cart_items = []
    total = 0
    if 'cart' in session:
        for item_id in session['cart']:
            item = next((x for x in menu if x['id'] == item_id), None)
            if item:
                cart_items.append(item)
                total += item['price']
    return render_template('cart.html', items=cart_items, total=total)

@app.route('/order')
def order():
    return render_template('order.html')

@app.route('/place_order', methods=['POST'])
def place_order():
    name = request.form['name']
    phone = request.form['phone']
    address = request.form['address']
    comment = request.form.get('comment', '')  # ДОБАВЛЕНО ПОЛЕ КОММЕНТАРИЙ
    
    cart_items = []
    total = 0
    
    if 'cart' in session:
        for item_id in session['cart']:
            item = next((x for x in menu if x['id'] == item_id), None)
            if item:
                cart_items.append(item['name'])
                total += item['price']
    
    conn = get_db_connection()
    conn.execute('''INSERT INTO orders 
                   (customer_name, customer_phone, customer_address, order_items, total_price, comment) 
                   VALUES (?, ?, ?, ?, ?, ?)''',
                   (name, phone, address, ', '.join(cart_items), total, comment))
    conn.commit()
    conn.close()
    
    session.pop('cart', None)
    
    # Возвращаем страницу с подтверждением
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Заказ оформлен</title>
        <style>
            body {
                font-family: Arial, sans-serif;
                display: flex;
                justify-content: center;
                align-items: center;
                height: 100vh;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                margin: 0;
            }
            .success-card {
                background: white;
                padding: 40px;
                border-radius: 20px;
                text-align: center;
                box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            }
            h1 { color: #48bb78; }
            a {
                display: inline-block;
                margin-top: 20px;
                padding: 10px 20px;
                background: #667eea;
                color: white;
                text-decoration: none;
                border-radius: 8px;
            }
            a:hover { background: #5a67d8; }
        </style>
    </head>
    <body>
        <div class="success-card">
            <h1>✅ Заказ успешно оформлен!</h1>
            <p>Спасибо за ваш заказ! Мы свяжемся с вами в ближайшее время.</p>
            <a href="/">Вернуться в меню</a>
        </div>
    </body>
    </html>
    '''

@app.route('/admin')
@requires_auth
def admin():
    conn = get_db_connection()
    orders = conn.execute('SELECT * FROM orders ORDER BY order_date DESC').fetchall()
    conn.close()
    return render_template('admin.html', orders=orders)

@app.route('/update_status/<int:order_id>/<status>')
@requires_auth
def update_status(order_id, status):
    conn = get_db_connection()
    conn.execute('UPDATE orders SET status = ? WHERE id = ?', (status, order_id))
    conn.commit()
    conn.close()
    return redirect('/admin')

@app.route('/logout')
def logout():
    return Response(
        '''
        <!DOCTYPE html>
        <html>
        <head>
            <title>Выход</title>
            <style>
                body {
                    font-family: Arial, sans-serif;
                    display: flex;
                    justify-content: center;
                    align-items: center;
                    height: 100vh;
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    margin: 0;
                }
                .logout-card {
                    background: white;
                    padding: 40px;
                    border-radius: 20px;
                    text-align: center;
                    box-shadow: 0 10px 30px rgba(0,0,0,0.2);
                }
                a {
                    display: inline-block;
                    margin-top: 20px;
                    padding: 10px 20px;
                    background: #667eea;
                    color: white;
                    text-decoration: none;
                    border-radius: 8px;
                }
                a:hover { background: #5a67d8; }
            </style>
        </head>
        <body>
            <div class="logout-card">
                <h1>👋 Вы вышли из системы</h1>
                <a href="/admin">Войти снова</a>
            </div>
        </body>
        </html>
        ''', 401,
        {'WWW-Authenticate': 'Basic realm="Login Required"'}
    )

if __name__ == '__main__':
    init_db()
    app.run(debug=True)