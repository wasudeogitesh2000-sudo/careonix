from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from flask_cors import CORS
from werkzeug.utils import secure_filename
import sqlite3
import json
import os
from datetime import datetime
from functools import wraps

app = Flask(__name__)
CORS(app)
app.config['SECRET_KEY'] = 'careonix-super-secret-key-change-in-production'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "careonix123"

# ---------- Ensure directories ----------
def ensure_dir(path):
    if os.path.exists(path):
        if not os.path.isdir(path):
            os.remove(path)
            os.makedirs(path)
    else:
        os.makedirs(path)

ensure_dir(app.config['UPLOAD_FOLDER'])
ensure_dir(os.path.join(app.config['UPLOAD_FOLDER'], 'logos'))
ensure_dir(os.path.join(app.config['UPLOAD_FOLDER'], 'slides'))
ensure_dir('templates')

# ---------- Database with source column (upgrade safe) ----------
def init_db():
    conn = sqlite3.connect('leads.db')
    c = conn.cursor()
    # Create table if not exists
    c.execute('''CREATE TABLE IF NOT EXISTS leads
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT NOT NULL,
                  phone TEXT NOT NULL,
                  requirement TEXT,
                  source TEXT DEFAULT 'Contact Form',
                  timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    # Check if source column exists, if not add it (for older databases)
    c.execute("PRAGMA table_info(leads)")
    columns = [col[1] for col in c.fetchall()]
    if 'source' not in columns:
        c.execute("ALTER TABLE leads ADD COLUMN source TEXT DEFAULT 'Contact Form'")
        conn.commit()
    conn.close()
init_db()

# ---------- Default Data ----------
DEFAULT_DATA = {
    "logo_url": "",
    "hero_image": "https://images.unsplash.com/photo-1576765608535-5f04d1e3f289?w=600&auto=format",
    "slides": [
        {"id": 1, "image_url": "https://images.unsplash.com/photo-1581578731548-c64695cc6952?w=1200&auto=format", "title": "Professional Home Nursing", "description": "24/7 skilled nurses at your doorstep", "button_text": "Book Now", "button_link": "#contact"},
        {"id": 2, "image_url": "https://images.unsplash.com/photo-1551836022-d5d88e9218df?w=1200&auto=format", "title": "Elderly Care with Love", "description": "Compassionate caregivers for your loved ones", "button_text": "Learn More", "button_link": "#services"}
    ],
    "services": [
        {"title": "Personal Care Assistance", "description": "Bathing, grooming, daily routines", "icon": "fa-hand-holding-heart", "image_url": ""},
        {"title": "Elderly Companion Care", "description": "Engaging activities & medication reminders", "icon": "fa-heart", "image_url": ""},
        {"title": "24/7 Critical Nursing", "description": "Post-surgery, ICU at home", "icon": "fa-procedures", "image_url": ""},
        {"title": "Physiotherapy at Home", "description": "Mobility & pain management", "icon": "fa-walking", "image_url": ""}
    ],
    "pricing": [
        {"category": "basic", "duration": "12 Hours", "price": 16000, "features": "Day shift"},
        {"category": "basic", "duration": "24 Hours", "price": 20000, "features": "Full day"},
        {"category": "advanced", "duration": "12 Hours", "price": 19000, "features": "Advanced care"},
        {"category": "advanced", "duration": "24 Hours", "price": 25000, "features": "Full day advanced"},
        {"category": "nursing", "duration": "Monthly", "price": 30000, "features": "Full month nursing care"}
    ],
    "testimonials": [
        {"name": "Dipak Kumar", "location": "Sadar, Nagpur", "message": "The nurse was very professional and caring. My father recovered faster because of the excellent home care service. Highly recommended!", "rating": 5},
        {"name": "Yash Thakre", "location": "Dharampeth, Nagpur", "message": "Careonix provided a skilled caregiver for my mother. Punctual, polite, and very knowledgeable. Will definitely use again.", "rating": 5},
        {"name": "Harsh Kamble", "location": "Manish Nagar", "message": "Great experience! The 24/7 nursing support was a lifesaver during my uncle's post-surgery recovery. Thank you Careonix team.", "rating": 5},
        {"name": "Suraj Kachate", "location": "Civil Lines, Nagpur", "message": "Affordable and reliable. The physiotherapy sessions at home made a huge difference. Very happy with the service.", "rating": 5}
    ]
}

def load_data():
    if not os.path.exists('data.json'):
        with open('data.json', 'w') as f:
            json.dump(DEFAULT_DATA, f, indent=2)
        return DEFAULT_DATA
    with open('data.json', 'r') as f:
        return json.load(f)

def save_data(data):
    with open('data.json', 'w') as f:
        json.dump(data, f, indent=2)

# ---------- Authentication ----------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            return redirect(url_for('admin_panel'))
        else:
            return render_template('admin_login.html', error="Invalid credentials")
    return render_template('admin_login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin_login'))

# ---------- API Routes ----------
@app.route('/api/dynamic-content')
def dynamic_content():
    data = load_data()
    return jsonify({
        "slides": data["slides"],
        "services": data["services"],
        "pricing": data["pricing"],
        "testimonials": data["testimonials"]
    })

# API endpoint for admin to fetch leads (AJAX live update)
@app.route('/api/leads')
@login_required
def api_leads():
    conn = sqlite3.connect('leads.db')
    c = conn.cursor()
    c.execute("SELECT id, name, phone, requirement, source, timestamp FROM leads ORDER BY timestamp DESC")
    leads = [{"id": row[0], "name": row[1], "phone": row[2], "requirement": row[3], "source": row[4], "timestamp": row[5]} for row in c.fetchall()]
    conn.close()
    return jsonify(leads)

@app.route('/submit-lead', methods=['POST'])
def submit_lead():
    try:
        lead_data = request.json
        name = lead_data.get('name', '').strip()
        phone = lead_data.get('phone', '').strip()
        requirement = lead_data.get('requirement', '').strip()
        source = lead_data.get('source', 'Contact Form')
        if not name or not phone:
            return jsonify({"status": "error", "message": "Name and phone required"}), 400
        conn = sqlite3.connect('leads.db')
        c = conn.cursor()
        c.execute("INSERT INTO leads (name, phone, requirement, source) VALUES (?, ?, ?, ?)", 
                  (name, phone, requirement, source))
        conn.commit()
        conn.close()
        return jsonify({"status": "success", "message": "Lead saved"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

# ---------- Protected Admin Routes ----------
@app.route('/admin')
@login_required
def admin_panel():
    data = load_data()
    return render_template('admin.html', data=data)

@app.route('/admin/update-logo', methods=['POST'])
@login_required
def update_logo():
    data = load_data()
    if 'logo_image' in request.files:
        file = request.files['logo_image']
        if file and file.filename:
            filename = secure_filename(f"logo_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], 'logos', filename))
            data['logo_url'] = url_for('static', filename=f'uploads/logos/{filename}')
    elif request.form.get('logo_url'):
        data['logo_url'] = request.form.get('logo_url')
    save_data(data)
    return redirect(url_for('admin_panel'))

@app.route('/admin/update-hero', methods=['POST'])
@login_required
def update_hero():
    data = load_data()
    if 'hero_image' in request.files:
        file = request.files['hero_image']
        if file and file.filename:
            filename = secure_filename(f"hero_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            data['hero_image'] = url_for('static', filename=f'uploads/{filename}')
    elif request.form.get('hero_url'):
        data['hero_image'] = request.form.get('hero_url')
    save_data(data)
    return redirect(url_for('admin_panel'))

@app.route('/admin/add-slide', methods=['POST'])
@login_required
def add_slide():
    data = load_data()
    new_slide = {
        "id": len(data['slides']) + 1,
        "image_url": "",
        "title": request.form.get('title', ''),
        "description": request.form.get('description', ''),
        "button_text": request.form.get('button_text', 'Learn More'),
        "button_link": request.form.get('button_link', '#')
    }
    if 'slide_image' in request.files:
        file = request.files['slide_image']
        if file and file.filename:
            filename = secure_filename(f"slide_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], 'slides', filename))
            new_slide['image_url'] = url_for('static', filename=f'uploads/slides/{filename}')
    data['slides'].append(new_slide)
    save_data(data)
    return redirect(url_for('admin_panel'))

@app.route('/admin/delete-slide/<int:slide_id>')
@login_required
def delete_slide(slide_id):
    data = load_data()
    data['slides'] = [s for s in data['slides'] if s['id'] != slide_id]
    for i, s in enumerate(data['slides']):
        s['id'] = i + 1
    save_data(data)
    return redirect(url_for('admin_panel'))

@app.route('/admin/add-service', methods=['POST'])
@login_required
def add_service():
    data = load_data()
    new_service = {
        "title": request.form.get('title'),
        "description": request.form.get('description'),
        "icon": request.form.get('icon', 'fa-hand-holding-heart'),
        "image_url": ""
    }
    if 'image' in request.files:
        file = request.files['image']
        if file and file.filename:
            filename = secure_filename(f"service_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            new_service['image_url'] = url_for('static', filename=f'uploads/{filename}')
    data['services'].append(new_service)
    save_data(data)
    return redirect(url_for('admin_panel'))

@app.route('/admin/delete-service/<int:index>')
@login_required
def delete_service(index):
    data = load_data()
    if 0 <= index < len(data['services']):
        data['services'].pop(index)
        save_data(data)
    return redirect(url_for('admin_panel'))

@app.route('/admin/add-pricing', methods=['POST'])
@login_required
def add_pricing():
    data = load_data()
    new_price = {
        "category": request.form.get('category'),
        "duration": request.form.get('duration'),
        "price": int(request.form.get('price')),
        "features": request.form.get('features', '')
    }
    data['pricing'].append(new_price)
    save_data(data)
    return redirect(url_for('admin_panel'))

@app.route('/admin/delete-pricing/<int:index>')
@login_required
def delete_pricing(index):
    data = load_data()
    if 0 <= index < len(data['pricing']):
        data['pricing'].pop(index)
        save_data(data)
    return redirect(url_for('admin_panel'))

@app.route('/admin/add-testimonial', methods=['POST'])
@login_required
def add_testimonial():
    data = load_data()
    new_test = {
        "name": request.form.get('name'),
        "location": request.form.get('location'),
        "message": request.form.get('message'),
        "rating": int(request.form.get('rating', 5))
    }
    data['testimonials'].append(new_test)
    save_data(data)
    return redirect(url_for('admin_panel'))

@app.route('/admin/delete-testimonial/<int:index>')
@login_required
def delete_testimonial(index):
    data = load_data()
    if 0 <= index < len(data['testimonials']):
        data['testimonials'].pop(index)
        save_data(data)
    return redirect(url_for('admin_panel'))

@app.route('/admin/leads')
@login_required
def view_leads():
    conn = sqlite3.connect('leads.db')
    c = conn.cursor()
    c.execute("SELECT * FROM leads ORDER BY timestamp DESC")
    leads = c.fetchall()
    conn.close()
    return render_template('leads.html', leads=leads)

@app.route('/')
def index():
    data = load_data()
    return render_template('index.html', hero_image=data.get('hero_image', ''), logo_url=data.get('logo_url', ''))

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)