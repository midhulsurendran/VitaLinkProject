from flask import Flask, render_template, request, redirect, session, url_for
import sqlite3
import os
import qrcode
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.urandom(24)

# --- CONFIGURATION ---
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
QR_FOLDER = os.path.join(BASE_DIR, 'static', 'qrcodes')
app.config['QR_FOLDER'] = QR_FOLDER

if not os.path.exists(QR_FOLDER):
    os.makedirs(QR_FOLDER)

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect('vitallink.db')
    cursor = conn.cursor()
    
    # Users Table
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE, 
        email TEXT UNIQUE, 
        password TEXT,
        phone TEXT,
        district TEXT,
        village TEXT,
        landmark TEXT,
        police_station TEXT)''')
    
    # Medical Information Table
    cursor.execute('''CREATE TABLE IF NOT EXISTS medical_info (
        user_id INTEGER PRIMARY KEY, 
        blood_group TEXT, 
        allergies TEXT, 
        conditions TEXT, 
        medications TEXT,
        FOREIGN KEY (user_id) REFERENCES users(id))''')
    
    # Emergency Contact Table
    cursor.execute('''CREATE TABLE IF NOT EXISTS contacts (
        user_id INTEGER PRIMARY KEY, 
        name TEXT, 
        phone TEXT, 
        relation TEXT,
        FOREIGN KEY (user_id) REFERENCES users(id))''')
    
    conn.commit()
    conn.close()

# --- QR CODE GENERATOR LOGIC ---
def generate_user_qr(username):
    # This URL is the one scanned by rescuers
    # Note: In a real environment, replace 127.0.0.1 with your actual hosted URL
    emergency_url = f"http://127.0.0.1:5000/emergency/{username}"
    
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(emergency_url)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    file_name = f"{username}_qr.png"
    file_path = os.path.join(app.config['QR_FOLDER'], file_name)
    img.save(file_path)
    return file_name

# --- MAIN ROUTES ---

@app.route('/')
def index():
    return render_template('landing.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('vitallink.db')
    cursor = conn.cursor()
    
    # Fetch existing medical data
    cursor.execute('SELECT * FROM medical_info WHERE user_id = ?', (session['user_id'],))
    med = cursor.fetchone()
    
    # Fetch existing contact data
    cursor.execute('SELECT * FROM contacts WHERE user_id = ?', (session['user_id'],))
    contact = cursor.fetchone()
    conn.close()
    
    # Generate/Refresh QR Image
    qr_img = generate_user_qr(session['username'])
    
    return render_template('dashboard.html', med=med, contact=contact, qr_img=qr_img)

@app.route('/update_info', methods=['POST'])
def update_info():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    uid = session['user_id']
    bg = request.form['blood_group']
    alg = request.form['allergies']
    cond = request.form['conditions']
    meds = request.form['medications']
    
    c_name = request.form['contact_name']
    phone = request.form['phone']
    rel = request.form['relation']
    
    conn = sqlite3.connect('vitallink.db')
    cursor = conn.cursor()
    
    # Using REPLACE to update or insert if doesn't exist
    cursor.execute('''INSERT OR REPLACE INTO medical_info (user_id, blood_group, allergies, conditions, medications) 
                      VALUES (?, ?, ?, ?, ?)''', (uid, bg, alg, cond, meds))
    
    cursor.execute('''INSERT OR REPLACE INTO contacts (user_id, name, phone, relation) 
                      VALUES (?, ?, ?, ?)''', (uid, c_name, phone, rel))
    
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard'))

# --- PUBLIC EMERGENCY ACCESS ---

@app.route('/emergency/<username>')
def emergency_profile(username):
    conn = sqlite3.connect('vitallink.db')
    cursor = conn.cursor()
    
    # 1. Fetch user ID and location details from users table
    cursor.execute('''SELECT id, village, district, landmark, police_station 
                      FROM users WHERE username = ?''', (username,))
    user_base = cursor.fetchone()
    
    if user_base:
        uid = user_base[0]
        # 2. JOIN medical and contact info
        cursor.execute('''
            SELECT m.blood_group, m.allergies, m.conditions, m.medications,
                   c.name, c.phone, c.relation
            FROM medical_info m
            LEFT JOIN contacts c ON m.user_id = c.user_id
            WHERE m.user_id = ?''', (uid,))
        med_contact = cursor.fetchone()
        conn.close()

        # 3. Combine both results into one list for the template
        # Final order: [0]blood, [1]allergies, [2]cond, [3]meds, [4]c_name, [5]phone, [6]rel, [7]village, [8]dist, [9]landmark, [10]police
        if med_contact:
            data = list(med_contact) + list(user_base[1:])
        else:
            # If they have no medical data yet, just send location data
            data = [None]*7 + list(user_base[1:])
            
        return render_template('emergency.html', data=data, username=username)
    
    conn.close()
    return "Profile Not Found", 404

# --- AUTHENTICATION ROUTES ---

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        data = (
            request.form['username'].lower(),
            request.form['email'],
            request.form['password'],
            request.form['phone'],
            request.form['district'],
            request.form['village'],
            request.form['landmark'],
            request.form['police_station']
        )
        conn = sqlite3.connect('vitallink.db')
        cursor = conn.cursor()
        try:
            cursor.execute('''INSERT INTO users 
                (username, email, password, phone, district, village, landmark, police_station) 
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', data)
            conn.commit()
            return redirect(url_for('login'))
        except:
            return "Registration Error. <a href='/signup'>Try again</a>"
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = request.form['username'].strip().lower()
        pw = request.form['password']
        
        conn = sqlite3.connect('vitallink.db')
        cursor = conn.cursor()
        cursor.execute('SELECT id, username FROM users WHERE username = ? AND password = ?', (user, pw))
        record = cursor.fetchone()
        conn.close()
        
        if record:
            session['user_id'] = record[0]
            session['username'] = record[1]
            return redirect(url_for('dashboard'))
        return "Invalid login. <a href='/login'>Try again</a>"
    return render_template('login.html')

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form['email'].strip()
        phone = request.form['phone'].strip()
        new_pw = request.form['new_password']
        
        conn = sqlite3.connect('vitallink.db')
        cursor = conn.cursor()
        
        # FIX: Check the 'users' table directly using email and phone
        cursor.execute('''
            SELECT id FROM users 
            WHERE email = ? AND phone = ?''', (email, phone))
        user = cursor.fetchone()
        
        if user:
            cursor.execute('UPDATE users SET password = ? WHERE id = ?', (new_pw, user[0]))
            conn.commit()
            conn.close()
            return "Password Updated successfully! <a href='/login'>Login now</a>"
        
        conn.close()
        return "Identity verification failed. Please check your Email and Phone number. <a href='/forgot-password'>Try again</a>"
    
    return render_template('forgot_password.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True)