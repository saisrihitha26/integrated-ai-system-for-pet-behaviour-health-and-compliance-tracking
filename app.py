from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, send_file
from werkzeug.utils import secure_filename
import os
import json
from datetime import datetime, timedelta, date
import uuid
import cv2
import numpy as np
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from sqlalchemy import (create_engine, Column, String, Integer, Float, Boolean,
                        DateTime, Text, ForeignKey)
from sqlalchemy.orm import declarative_base, sessionmaker

app = Flask(__name__)
app.secret_key = "your_secret_key_change_in_production"
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['DATA_FOLDER'] = 'data'

# Create data directory if it doesn't exist
os.makedirs(app.config['DATA_FOLDER'], exist_ok=True)

# Data storage files
USERS_FILE = os.path.join(app.config['DATA_FOLDER'], 'users.json')
PETS_FILE = os.path.join(app.config['DATA_FOLDER'], 'pets.json')
REMINDERS_FILE = os.path.join(app.config['DATA_FOLDER'], 'reminders.json')
VACCINATIONS_FILE = os.path.join(app.config['DATA_FOLDER'], 'vaccinations.json')
WATER_FILE = os.path.join(app.config['DATA_FOLDER'], 'water.json')
SYMPTOMS_FILE = os.path.join(app.config['DATA_FOLDER'], 'symptoms.json')
BARK_LOGS_FILE = os.path.join(app.config['DATA_FOLDER'], 'bark_logs.json')
HEALTH_LOGS_FILE = os.path.join(app.config['DATA_FOLDER'], 'health_logs.json')
GALLERY_LOGS_FILE = os.path.join(app.config['DATA_FOLDER'], 'gallery_logs.json')

# Initialize data storage
def load_data(filename, default_data):
    try:
        with open(filename, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        save_data(filename, default_data)
        return default_data

def save_data(filename, data):
    with open(filename, 'w') as f:
        json.dump(data, f, indent=2)

# Load initial data
users = load_data(USERS_FILE, {"admin@petcare.com": {"password": "admin123", "pets": []}})
pets = load_data(PETS_FILE, {})
reminders = load_data(REMINDERS_FILE, {})
vaccinations = load_data(VACCINATIONS_FILE, {})
water_intakes = load_data(WATER_FILE, {})  # { user_email: { yyyy-mm-dd: [ {pet_id, amount, time} ] } }
symptoms = load_data(SYMPTOMS_FILE, {})    # { id: { pet_id, type, severity, notes, created_at } }
bark_logs = load_data(BARK_LOGS_FILE, [])  # [ { user, filename, size_kb, inferred_mood, created_at } ]
health_logs = load_data(HEALTH_LOGS_FILE, [])
gallery_logs = load_data(GALLERY_LOGS_FILE, [])

# SQLite setup (mirror data to a real DB)
DB_PATH = os.path.join(app.config['DATA_FOLDER'], 'app.db')
engine = create_engine(f'sqlite:///{DB_PATH}', future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()

class UserModel(Base):
    __tablename__ = 'users'
    email = Column(String, primary_key=True)
    password = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

class PetModel(Base):
    __tablename__ = 'pets'
    id = Column(String, primary_key=True)
    owner = Column(String, ForeignKey('users.email'))
    name = Column(String)
    type = Column(String)
    breed = Column(String)
    age = Column(String)
    weight = Column(String)
    created_at = Column(DateTime)

class ReminderModel(Base):
    __tablename__ = 'reminders'
    id = Column(String, primary_key=True)
    pet_id = Column(String)
    type = Column(String)
    title = Column(String)
    description = Column(Text)
    reminder_date = Column(String)
    created_at = Column(DateTime)
    completed = Column(Boolean)

class VaccinationModel(Base):
    __tablename__ = 'vaccinations'
    id = Column(String, primary_key=True)
    pet_id = Column(String)
    vaccine_name = Column(String)
    date_given = Column(String)
    next_due = Column(String)
    created_at = Column(DateTime)

class WaterIntakeModel(Base):
    __tablename__ = 'water_intakes'
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_email = Column(String)
    pet_id = Column(String)
    amount = Column(Integer)
    date = Column(String)
    time = Column(String)

class SymptomModel(Base):
    __tablename__ = 'symptoms'
    id = Column(String, primary_key=True)
    user_email = Column(String)
    pet_id = Column(String)
    type = Column(String)
    severity = Column(String)
    notes = Column(Text)
    created_at = Column(DateTime)

class BarkLogModel(Base):
    __tablename__ = 'bark_logs'
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_email = Column(String)
    filename = Column(String)
    size_kb = Column(Float)
    emotion = Column(String)
    bark_type = Column(String)
    mood_score = Column(Integer)
    created_at = Column(DateTime)

class HealthLogModel(Base):
    __tablename__ = 'health_logs'
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_email = Column(String)
    filename = Column(String)
    health_score = Column(Float)
    brightness = Column(Float)
    contrast = Column(Float)
    created_at = Column(DateTime)

class GalleryLogModel(Base):
    __tablename__ = 'gallery_logs'
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_email = Column(String)
    pet_id = Column(String)
    filename = Column(String)
    created_at = Column(DateTime)

Base.metadata.create_all(engine)

def migrate_json_to_sqlite():
    with SessionLocal() as db:
        # Migrate users
        existing_users = {u.email for u in db.query(UserModel).all()}
        for email, data in users.items():
            if email not in existing_users:
                db.add(UserModel(email=email, password=data.get('password','')))
        # Pets
        existing_pets = {p.id for p in db.query(PetModel).all()}
        for pid, p in pets.items():
            if pid not in existing_pets:
                db.add(PetModel(id=pid, owner=p.get('owner'), name=p.get('name'), type=p.get('type'),
                                breed=p.get('breed'), age=p.get('age'), weight=p.get('weight'),
                                created_at=datetime.fromisoformat(p.get('created_at')) if p.get('created_at') else None))
        # Reminders
        existing_rem = {r.id for r in db.query(ReminderModel).all()}
        for rid, r in reminders.items():
            if rid not in existing_rem:
                db.add(ReminderModel(id=rid, pet_id=r.get('pet_id'), type=r.get('type'), title=r.get('title'),
                                     description=r.get('description'), reminder_date=r.get('reminder_date'),
                                     created_at=datetime.fromisoformat(r.get('created_at')) if r.get('created_at') else None,
                                     completed=bool(r.get('completed'))))
        # Vaccinations
        existing_vax = {v.id for v in db.query(VaccinationModel).all()}
        for vid, v in vaccinations.items():
            if vid not in existing_vax:
                db.add(VaccinationModel(id=vid, pet_id=v.get('pet_id'), vaccine_name=v.get('vaccine_name'),
                                        date_given=v.get('date_given'), next_due=v.get('next_due'),
                                        created_at=datetime.fromisoformat(v.get('created_at')) if v.get('created_at') else None))
        # Water
        # We won't try to dedupe; just insert if table empty
        if db.query(WaterIntakeModel).count() == 0:
            for user_email, days in water_intakes.items():
                for d, items in days.items():
                    for it in items:
                        db.add(WaterIntakeModel(user_email=user_email, pet_id=it.get('pet_id'), amount=int(it.get('amount') or 0), date=d, time=it.get('time')))
        # Symptoms
        existing_sym = {s.id for s in db.query(SymptomModel).all()}
        for sid, s in symptoms.items():
            if sid not in existing_sym:
                db.add(SymptomModel(id=sid, user_email=s.get('user'), pet_id=s.get('pet_id'), type=s.get('type'), severity=s.get('severity'), notes=s.get('notes'), created_at=datetime.fromisoformat(s.get('created_at')) if s.get('created_at') else None))
        # Logs
        if db.query(BarkLogModel).count() == 0:
            for l in bark_logs:
                db.add(BarkLogModel(user_email=l.get('user'), filename=(l.get('result') or {}).get('filename'), size_kb=(l.get('result') or {}).get('size_kb'), emotion=(l.get('result') or {}).get('emotion'), bark_type=(l.get('result') or {}).get('bark_type'), mood_score=(l.get('result') or {}).get('mood_score'), created_at=datetime.fromisoformat(l.get('created_at')) if l.get('created_at') else None))
        if db.query(HealthLogModel).count() == 0:
            for l in health_logs:
                r = l.get('result') or {}
                db.add(HealthLogModel(user_email=l.get('user'), filename=r.get('filename'), health_score=r.get('health_score'), brightness=r.get('brightness'), contrast=r.get('contrast'), created_at=datetime.fromisoformat(l.get('created_at')) if l.get('created_at') else None))
        if db.query(GalleryLogModel).count() == 0:
            for l in gallery_logs:
                db.add(GalleryLogModel(user_email=l.get('user'), pet_id=l.get('pet_id'), filename=l.get('filename'), created_at=datetime.fromisoformat(l.get('created_at')) if l.get('created_at') else None))
        db.commit()

migrate_json_to_sqlite()

@app.before_request
def ensure_user_record():
    # If a session references a user not present in users store (e.g., after a server restart),
    # create a minimal user record to prevent KeyError in views that read user data.
    if 'user' in session:
        email = session['user']
        if email not in users:
            users[email] = {"password": "", "pets": []}
            save_data(USERS_FILE, users)

def _parse_weight_kg(weight_field: str) -> float | None:
    if not weight_field:
        return None
    s = str(weight_field).strip().lower()
    # Supports formats like "25kg" or "25 kg"
    try:
        if 'kg' in s:
            return float(s.replace('kg', '').strip())
        # If numeric only, assume kg
        return float(s)
    except Exception:
        return None

@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        if email in users and users[email]['password'] == password:
            session['user'] = email
            flash('Welcome back!', 'success')
            # Admin goes straight to the admin dashboard
            if email == 'admin@petcare.com':
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('dashboard'))
        flash('Invalid credentials', 'error')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        if email in users:
            flash('Email already registered', 'error')
        else:
            users[email] = {"password": password}
            save_data(USERS_FILE, users)
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
    
    user_email = session['user']
    # Ensure user exists in data store (guards against restarts during a session)
    if user_email not in users:
        users[user_email] = {"password": "", "pets": []}
        save_data(USERS_FILE, users)
    user_pets = [pets[pet_id] for pet_id in users[user_email].get('pets', []) if pet_id in pets]
    
    # Calculate dynamic stats for the user
    pet_ids = [pet_id for pet_id in users[user_email].get('pets', []) if pet_id in pets]
    
    # 1. Active Pets - count of user's pets
    active_pets = len(user_pets)
    
    # 2. Health Score - average health score of all pets (default to 85% if no data)
    health_scores = []
    for pet in user_pets:
        # Calculate health score based on various factors
        score = 85  # Base score
        
        # Add points for recent vaccinations
        pet_vaccinations = [v for v in vaccinations.values() if v.get('pet_id') == pet.get('id')]
        if pet_vaccinations:
            recent_vaccinations = [v for v in pet_vaccinations if v.get('next_due') and v.get('next_due') > datetime.now().strftime('%Y-%m-%d')]
            score += min(len(recent_vaccinations) * 5, 10)  # Up to 10 points for vaccinations
        
        # Add points for recent health records
        if 'health_records' in pet and pet['health_records']:
            recent_records = [r for r in pet['health_records'] if r.get('date') and r.get('date') > (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')]
            score += min(len(recent_records) * 3, 5)  # Up to 5 points for recent health records
        
        health_scores.append(min(score, 100))  # Cap at 100%
    
    health_score = int(sum(health_scores) / len(health_scores)) if health_scores else 85
    
    # 3. Reminders - count of active reminders for user's pets
    user_reminders = [r for r in reminders.values() if r.get('pet_id') in pet_ids and r.get('status') != 'completed']
    reminders_count = len(user_reminders)
    
    # 4. AI Analysis - count of AI analyses performed (gallery uploads)
    user_ai_analyses = [log for log in gallery_logs if log.get('user') == user_email]
    ai_analysis_count = len(user_ai_analyses)
    
    # Create stats dictionary
    dashboard_stats = {
        'active_pets': active_pets,
        'health_score': health_score,
        'reminders': reminders_count,
        'ai_analysis': ai_analysis_count
    }
    
    return render_template('user_dashboard.html', pets=user_pets, user_email=user_email, stats=dashboard_stats)

@app.route('/gallery', methods=['GET', 'POST'])
def gallery():
    if 'user' not in session:
        return redirect(url_for('login'))
    
    user_email = session['user']
    user_pets = []
    for pet_id in users[user_email].get('pets', []):
        if pet_id in pets:
            pet_obj = dict(pets[pet_id])
            pet_obj.setdefault('id', pet_id)
            user_pets.append(pet_obj)
    
    if request.method == 'POST':
        if 'file' in request.files:
            file = request.files['file']
            pet_id = request.form.get('pet_id')
            if file.filename != '' and pet_id:
                filename = f"{pet_id}_{secure_filename(file.filename)}"
                file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(file_path)
                
                # Add image to pet's gallery
                if pet_id in pets:
                    if 'images' not in pets[pet_id]:
                        pets[pet_id]['images'] = []
                    pets[pet_id]['images'].append(filename)
                    save_data(PETS_FILE, pets)
                    # Log gallery upload
                    gallery_logs.append({
                        'user': user_email,
                        'pet_id': pet_id,
                        'filename': filename,
                        'created_at': datetime.now().isoformat()
                    })
                    save_data(GALLERY_LOGS_FILE, gallery_logs)
                    
                flash('Image uploaded successfully!', 'success')
    
    # Get all images for user's pets
    user_images = []
    for pet in user_pets:
        for image in pet.get('images', []):
            user_images.append({'image': image, 'pet_name': pet['name']})
    
    return render_template('gallery.html', images=user_images, pets=user_pets)

@app.route('/bark_analyzer')
def bark_analyzer_page():
    if 'user' not in session:
        return redirect(url_for('login'))
    # Page-only route; actual analysis is done by /api/analyze_bark
    return render_template('bark_analyzer.html')

@app.route('/api/gallery/analysis')
def api_gallery_analysis():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    user_email = session['user']
    
    # Get user's analysis results from gallery logs
    user_analysis = [item for item in gallery_logs if item.get('user') == user_email]
    
    # Sort by upload date (newest first)
    user_analysis.sort(key=lambda x: x.get('upload_date', ''), reverse=True)
    
    return jsonify(user_analysis)

def perform_advanced_bark_analysis(data: bytes, size_kb: float, pet, pet_id: str, filename: str):
    # Lightweight, deterministic scoring based on payload size
    base = (len(data) % 100) if data else 57
    overall_score = int((base * 1.3) % 100)

    # Pick emotions heuristically
    emotions_catalog = ['Happy', 'Alert', 'Anxious', 'Playful', 'Curious', 'Calm']
    idx = base % len(emotions_catalog)
    top_emotion = emotions_catalog[idx]
    second_emotion = emotions_catalog[(idx + 2) % len(emotions_catalog)]
    conf_top = min(95, 60 + (base % 35))
    conf_second = max(25, 100 - conf_top - 10)

    # Emoji mapping
    emoji_map = {
        'Happy': '😊', 'Alert': '⚠️', 'Anxious': '😟', 'Playful': '🐶', 'Curious': '🤔', 'Calm': '😌'
    }

    # Build richer metrics and context-driven outputs
    emotions_lower = [top_emotion.lower(), second_emotion.lower()]
    # Derive simple but varied metrics from payload characteristics
    metrics = {
        'emotional_stability': max(30, min(95, 50 + (base % 45))),
        'behavioral_indicators': max(30, min(95, 48 + ((base * 2) % 47))),
        'communication_effectiveness': max(30, min(95, 52 + ((base * 3) % 43)))
    }

    # Trend from historical bark logs for this user/pet
    try:
        user_email = session.get('user') if 'user' in session else None
        trend = analyze_bark_trends(user_email, pet_id) if user_email else {'trend': 'Insufficient data', 'confidence': 0.0}
    except Exception:
        trend = {'trend': 'Insufficient data', 'confidence': 0.0}

    # Advanced predictions and tailored recommendations
    try:
        predictions = generate_bark_predictions(metrics, emotions_lower, trend, overall_score)
    except Exception:
        predictions = [
            f"{emoji_map.get(top_emotion, '🔮')} Likely {top_emotion} interaction soon",
            "🦴 Increased play behavior expected",
            "🏡 Watchfulness around home activities"
        ]

    try:
        recommendations = generate_bark_recommendations(metrics, emotions_lower, overall_score)
    except Exception:
        recommendations = [
            "Provide a brief play session",
            "Offer fresh water and a calm environment",
            "Positive reinforcement for desired behavior"
        ]

    try:
        potential_risks = generate_bark_risk_assessment(metrics, emotions_lower, overall_score)
    except Exception:
        potential_risks = []

    behavioral_insights = [
        f"Dominant emotion: {top_emotion} {emoji_map.get(top_emotion,'')}",
        f"Secondary emotion: {second_emotion} {emoji_map.get(second_emotion,'')}"
    ]

    trend_label = trend.get('trend') if isinstance(trend, dict) else ('Improving' if overall_score >= 60 else ('Stable' if overall_score >= 40 else 'Needs attention'))

    result = {
        'filename': filename,
        'size_kb': round(size_kb, 2),
        'overall_score': overall_score,
        'emotion': top_emotion,
        'bark_type': 'General bark',
        'mood_score': overall_score,
        'detected_emotions': [top_emotion, second_emotion],
        'confidence_scores': {top_emotion: conf_top, second_emotion: conf_second},
        'behavioral_insights': behavioral_insights,
        'recommendations': recommendations,
        'potential_risks': potential_risks,
        'predictions': predictions,
        'trend_analysis': {
            'trend': trend_label,
            'confidence': int(trend.get('confidence', round((conf_top / 1.0), 0))) if isinstance(trend, dict) else int(conf_top)
        }
    }

    # Enrich with pet info if available
    if pet:
        result['pet'] = {'id': pet_id, 'name': pet.get('name'), 'type': pet.get('type')}

    return result
@app.route('/vaccinations')
def vaccinations_page():
    if 'user' not in session:
        return redirect(url_for('login'))
    
    user_email = session['user']
    user_pets = []
    for pet_id in users[user_email].get('pets', []):
        if pet_id in pets:
            pet_obj = dict(pets[pet_id])
            pet_obj.setdefault('id', pet_id)
            user_pets.append(pet_obj)
    
    return render_template('vaccinations.html', pets=user_pets)

@app.route('/add_vaccination', methods=['POST'])
def add_vaccination():
    if 'user' not in session:
        return redirect(url_for('login'))
    
    pet_id = request.form.get('pet_id')
    vaccine_name = request.form.get('vaccine_name')
    date_given = request.form.get('date_given')
    next_due = request.form.get('next_due')
    
    vaccination_id = str(uuid.uuid4())
    vaccination_data = {
        'id': vaccination_id,
        'pet_id': pet_id,
        'vaccine_name': vaccine_name,
        'date_given': date_given,
        'next_due': next_due,
        'created_at': datetime.now().isoformat()
    }
    
    vaccinations[vaccination_id] = vaccination_data
    save_data(VACCINATIONS_FILE, vaccinations)

    # If a next due date is provided, auto-create a reminder entry so it shows up on the reminders page
    if next_due:
        try:
            reminder_id = str(uuid.uuid4())
            reminder_data = {
                'id': reminder_id,
                'pet_id': pet_id,
                'type': 'vaccination',
                'title': f'Vaccine: {vaccine_name}',
                'description': f'Next dose due for {vaccine_name}',
                'reminder_date': next_due,
                'created_at': datetime.now().isoformat(),
                'completed': False
            }
            reminders[reminder_id] = reminder_data
            save_data(REMINDERS_FILE, reminders)
        except Exception:
            # Fail-safe: continue without blocking user flow
            pass
    
    flash('Vaccination record added successfully!', 'success')
    return redirect(url_for('vaccinations_page'))

@app.route('/reminders', endpoint='reminders')
def reminders_page():
    if 'user' not in session:
        return redirect(url_for('login'))
    
    user_email = session['user']
    user_pets = []
    for pet_id in users[user_email].get('pets', []):
        if pet_id in pets:
            pet_obj = dict(pets[pet_id])
            pet_obj.setdefault('id', pet_id)
            user_pets.append(pet_obj)
    
    # Get user's reminders
    user_reminders = []
    for reminder_id, reminder in reminders.items():
        if reminder['pet_id'] in [pet['id'] for pet in user_pets]:
            user_reminders.append(reminder)
    
    # Calculate dynamic stats for reminders
    pet_ids = [pet['id'] for pet in user_pets]
    total_reminders = len([r for r in reminders.values() if r.get('pet_id') in pet_ids])
    
    # Count upcoming reminders (not completed and due in the future)
    today = datetime.now().date()
    upcoming = len([r for r in reminders.values() 
                   if r.get('pet_id') in pet_ids 
                   and not r.get('completed', False)
                   and r.get('reminder_date') 
                   and datetime.strptime(r.get('reminder_date'), '%Y-%m-%d').date() > today])
    
    # Count due today
    due_today = len([r for r in reminders.values() 
                    if r.get('pet_id') in pet_ids 
                    and not r.get('completed', False)
                    and r.get('reminder_date') 
                    and datetime.strptime(r.get('reminder_date'), '%Y-%m-%d').date() == today])
    
    # Count completed reminders
    completed = len([r for r in reminders.values() 
                    if r.get('pet_id') in pet_ids 
                    and r.get('completed', False)])
    
    stats = {
        'total_reminders': total_reminders,
        'upcoming': upcoming,
        'due_today': due_today,
        'completed': completed
    }
    
    return render_template('health_reminders.html', pets=user_pets, reminders=user_reminders, stats=stats)

@app.route('/water_intake')
def water_intake():
    if 'user' not in session:
        return redirect(url_for('login'))
    user_email = session['user']
    if user_email not in users:
        users[user_email] = {"password": "", "pets": []}
        save_data(USERS_FILE, users)
    user_pets = [pets[pet_id] for pet_id in users[user_email].get('pets', []) if pet_id in pets]
    return render_template('water_intake.html', pets=user_pets)

# Water intake APIs used by templates/water_intake.html
@app.route('/api/water/add', methods=['POST'])
def api_water_add():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    payload = request.get_json(silent=True) or {}
    pet_id = (payload.get('pet_id') or '').strip()
    try:
        amount = int(payload.get('amount') or 0)
    except (TypeError, ValueError):
        amount = 0

    if not pet_id or amount <= 0:
        return jsonify({'error': 'Invalid pet_id or amount'}), 400

    user_email = session['user']
    today = date.today().isoformat()
    now_time = datetime.now().strftime('%H:%M')

    # Persist to JSON store
    water_intakes.setdefault(user_email, {}).setdefault(today, []).append({
        'pet_id': pet_id,
        'amount': amount,
        'time': now_time
    })
    save_data(WATER_FILE, water_intakes)

    # Mirror to SQLite for durability/analytics
    try:
        with SessionLocal() as db:
            db.add(WaterIntakeModel(user_email=user_email, pet_id=pet_id, amount=amount, date=today, time=now_time))
            db.commit()
    except Exception:
        # Do not block on DB issues
        pass

    return jsonify({'status': 'ok', 'pet_id': pet_id, 'amount': amount, 'time': now_time})

@app.route('/api/water/today')
def api_water_today():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    user_email = session['user']
    today = date.today().isoformat()
    items = (water_intakes.get(user_email) or {}).get(today) or []
    # Keep the response shape simple for the frontend
    return jsonify({'date': today, 'items': items})

@app.route('/add_reminder', methods=['POST'])
def add_reminder():
    if 'user' not in session:
        return redirect(url_for('login'))
    
    pet_id = request.form.get('pet_id')
    reminder_type = request.form.get('reminder_type')
    title = request.form.get('title')
    description = request.form.get('description')
    reminder_date = request.form.get('reminder_date')
    
    reminder_id = str(uuid.uuid4())
    reminder_data = {
        'id': reminder_id,
        'pet_id': pet_id,
        'type': reminder_type,
        'title': title,
        'description': description,
        'reminder_date': reminder_date,
        'created_at': datetime.now().isoformat(),
        'completed': False
    }
    
    reminders[reminder_id] = reminder_data
    save_data(REMINDERS_FILE, reminders)
    
    flash('Reminder added successfully!', 'success')
    return redirect(url_for('reminders'))

@app.route('/logout')
def logout():
    session.pop('user', None)
    flash('Logged out successfully', 'success')
    return redirect(url_for('login'))

# Pet management routes
@app.route('/add_pet', methods=['POST'])
def add_pet():
    if 'user' not in session:
        return redirect(url_for('login'))
    
    user_email = session['user']
    pet_name = request.form.get('pet_name')
    pet_type = request.form.get('pet_type')
    breed = request.form.get('breed')
    age = request.form.get('age')
    weight = request.form.get('weight')
    
    pet_id = str(uuid.uuid4())
    pet_data = {
        'id': pet_id,
        'name': pet_name,
        'type': pet_type,
        'breed': breed,
        'age': age,
        'weight': weight,
        'owner': user_email,
        'created_at': datetime.now().isoformat(),
        'images': []
    }
    
    pets[pet_id] = pet_data
    
    # Add pet to user's pet list
    if 'pets' not in users[user_email]:
        users[user_email]['pets'] = []
    users[user_email]['pets'].append(pet_id)
    
    save_data(PETS_FILE, pets)
    save_data(USERS_FILE, users)
    
    flash(f'{pet_name} has been added successfully!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/edit_pet/<pet_id>', methods=['GET', 'POST'])
def edit_pet(pet_id):
    if 'user' not in session:
        return redirect(url_for('login'))
    
    if pet_id not in pets:
        flash('Pet not found!', 'error')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        pets[pet_id]['name'] = request.form.get('pet_name')
        pets[pet_id]['type'] = request.form.get('pet_type')
        pets[pet_id]['breed'] = request.form.get('breed')
        pets[pet_id]['age'] = request.form.get('age')
        pets[pet_id]['weight'] = request.form.get('weight')
        
        save_data(PETS_FILE, pets)
        flash('Pet information updated successfully!', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('edit_pet.html', pet=pets[pet_id])

@app.route('/delete_pet/<pet_id>', methods=['POST'])
def delete_pet(pet_id):
    if 'user' not in session:
        return redirect(url_for('login'))
    
    user_email = session['user']
    
    if pet_id in pets and pet_id in users[user_email].get('pets', []):
        # Remove pet from user's list
        users[user_email]['pets'].remove(pet_id)
        
        # Delete pet data
        del pets[pet_id]
        
        # Clean up related data
        reminders_to_delete = [r_id for r_id, r in reminders.items() if r['pet_id'] == pet_id]
        for r_id in reminders_to_delete:
            del reminders[r_id]
        
        vaccinations_to_delete = [v_id for v_id, v in vaccinations.items() if v['pet_id'] == pet_id]
        for v_id in vaccinations_to_delete:
            del vaccinations[v_id]
        
        save_data(PETS_FILE, pets)
        save_data(USERS_FILE, users)
        save_data(REMINDERS_FILE, reminders)
        save_data(VACCINATIONS_FILE, vaccinations)
        
        flash('Pet deleted successfully!', 'success')
    else:
        flash('Pet not found or you do not have permission to delete it!', 'error')
    
    return redirect(url_for('dashboard'))

# API endpoints for real-time updates
@app.route('/api/pets')
def api_pets():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    user_email = session['user']
    user_pets = []
    for pet_id in users[user_email].get('pets', []):
        if pet_id in pets:
            pet_obj = dict(pets[pet_id])
            pet_obj.setdefault('id', pet_id)
            user_pets.append(pet_obj)
    
    return jsonify(user_pets)

@app.route('/api/reminders')
def api_reminders():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    user_email = session['user']
    user_pets = [pets[pet_id] for pet_id in users[user_email].get('pets', []) if pet_id in pets]
    pet_ids = [pet['id'] for pet in user_pets]
    
    user_reminders = [r for r in reminders.values() if r['pet_id'] in pet_ids]
    
    return jsonify(user_reminders)

@app.route('/api/analyze_health', methods=['POST'])
def api_analyze_health():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401

    files = request.files.getlist('images') or ([] if 'image' not in request.files else [request.files['image']])
    if not files:
        return jsonify({'error': 'No images uploaded'}), 400

    results = []
    # Optional enrich using a pet_id
    pet_id = request.args.get('pet_id') or request.form.get('pet_id')
    pet = pets.get(pet_id) if pet_id in pets else None
    
    # Advanced health metrics
    overall_health_metrics = {
        'coat_condition': 0,
        'eye_health': 0,
        'skin_condition': 0,
        'body_condition': 0,
        'dental_health': 0,
        'hydration_status': 0,
        'energy_level': 0,
        'behavior_indicators': 0
    }
    
    detected_conditions = []
    confidence_scores = {}
    
    for uploaded_file in files:
        data = uploaded_file.read()
        if not data:
            continue
        try:
            np_buffer = np.frombuffer(data, dtype=np.uint8)
            image = cv2.imdecode(np_buffer, cv2.IMREAD_COLOR)
            if image is None:
                continue

            # Advanced image analysis
            analysis_result = perform_advanced_health_analysis(image, pet)
            
            result = {
                'filename': uploaded_file.filename,
                'health_score': analysis_result['overall_score'],
                'detailed_metrics': analysis_result['metrics'],
                'detected_conditions': analysis_result['conditions'],
                'confidence_scores': analysis_result['confidence'],
                'image_quality': analysis_result['image_quality'],
                'analysis_timestamp': datetime.now().isoformat()
            }
            
            results.append(result)
            
            # Aggregate metrics across all images
            for metric, value in analysis_result['metrics'].items():
                if metric in overall_health_metrics:
                    overall_health_metrics[metric] += value
            
            # Collect detected conditions
            detected_conditions.extend(analysis_result['conditions'])
            
            # Update confidence scores
            for condition, confidence in analysis_result['confidence'].items():
                if condition in confidence_scores:
                    confidence_scores[condition] = max(confidence_scores[condition], confidence)
                else:
                    confidence_scores[condition] = confidence
                    
            # Store image in gallery
            gallery_entry = {
                'id': str(uuid.uuid4()),
                'user': session['user'],
                'filename': uploaded_file.filename,
                'file_type': 'image',
                'analysis_type': 'health_analysis',
                'upload_date': datetime.now().isoformat(),
                'health_score': analysis_result['overall_score'],
                'detected_conditions': analysis_result['conditions'],
                'pet_id': pet_id
            }
            gallery_logs.append(gallery_entry)
            
            health_logs.append({
                'user': session['user'],
                'result': result,
                'created_at': datetime.now().isoformat()
            })
            
        except Exception as e:
            continue

    if not results:
        return jsonify({'error': 'Unable to analyze provided images'}), 400
    
    # Calculate average metrics
    num_images = len(results)
    for metric in overall_health_metrics:
        overall_health_metrics[metric] = round(overall_health_metrics[metric] / num_images, 1)
    
    # Calculate overall health score
    overall_score = calculate_comprehensive_health_score(overall_health_metrics, pet)
    
    # Remove duplicate conditions and sort by confidence
    unique_conditions = list(set(detected_conditions))
    unique_conditions.sort(key=lambda x: confidence_scores.get(x, 0), reverse=True)
    
    save_data(HEALTH_LOGS_FILE, health_logs)
    
    # Build comprehensive summary
    summary = {
        'health_score_avg': overall_score,
        'detailed_metrics': overall_health_metrics,
        'detected_conditions': unique_conditions[:10],  # Top 10 conditions
        'confidence_scores': {k: v for k, v in list(confidence_scores.items())[:10]},
        'analysis_quality': 'High' if num_images >= 3 else 'Medium' if num_images >= 2 else 'Low',
        'potential_risks': generate_risk_assessment(overall_health_metrics, unique_conditions, pet),
        'trend_analysis': analyze_health_trends(session['user'], pet_id)
    }
    
    # Build comprehensive health report
    report = build_comprehensive_health_report(pet, overall_health_metrics, unique_conditions, confidence_scores, overall_score)
    
    return jsonify({'results': results, 'summary': summary, 'report': report})

def perform_advanced_health_analysis(image, pet):
    """Perform comprehensive health analysis on a single image"""
    
    # Convert to different color spaces for analysis
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    
    # Initialize metrics
    metrics = {
        'coat_condition': 85.0,
        'eye_health': 85.0,
        'skin_condition': 85.0,
        'body_condition': 85.0,
        'dental_health': 85.0,
        'hydration_status': 85.0,
        'energy_level': 85.0,
        'behavior_indicators': 85.0
    }
    
    conditions = []
    confidence = {}
    image_quality = {'brightness': 0, 'contrast': 0, 'sharpness': 0, 'noise': 0}
    
    # Image quality assessment
    image_quality['brightness'] = float(np.mean(gray))
    image_quality['contrast'] = float(np.std(gray))
    image_quality['sharpness'] = calculate_sharpness(gray)
    image_quality['noise'] = calculate_noise_level(gray)
    
    # 1. Coat Condition Analysis
    coat_analysis = analyze_coat_condition(image, hsv)
    metrics['coat_condition'] = coat_analysis['score']
    if coat_analysis['conditions']:
        conditions.extend(coat_analysis['conditions'])
        confidence.update(coat_analysis['confidence'])
    
    # 2. Eye Health Analysis
    eye_analysis = analyze_eye_health(image, gray, hsv)
    metrics['eye_health'] = eye_analysis['score']
    if eye_analysis['conditions']:
        conditions.extend(eye_analysis['conditions'])
        confidence.update(eye_analysis['confidence'])
    
    # 3. Skin Condition Analysis
    skin_analysis = analyze_skin_condition(image, hsv, lab)
    metrics['skin_condition'] = skin_analysis['score']
    if skin_analysis['conditions']:
        conditions.extend(skin_analysis['conditions'])
        confidence.update(skin_analysis['confidence'])
    
    # 4. Body Condition Analysis
    body_analysis = analyze_body_condition(image, gray, pet)
    metrics['body_condition'] = body_analysis['score']
    if body_analysis['conditions']:
        conditions.extend(body_analysis['conditions'])
        confidence.update(body_analysis['confidence'])
    
    # 5. Dental Health Analysis
    dental_analysis = analyze_dental_health(image, gray, hsv)
    metrics['dental_health'] = dental_analysis['score']
    if dental_analysis['conditions']:
        conditions.extend(dental_analysis['conditions'])
        confidence.update(dental_analysis['confidence'])
    
    # 6. Hydration Status Analysis
    hydration_analysis = analyze_hydration_status(image, hsv, lab)
    metrics['hydration_status'] = hydration_analysis['score']
    if hydration_analysis['conditions']:
        conditions.extend(hydration_analysis['conditions'])
        confidence.update(hydration_analysis['confidence'])
    
    # 7. Energy Level Assessment
    energy_analysis = analyze_energy_level(image, gray)
    metrics['energy_level'] = energy_analysis['score']
    if energy_analysis['conditions']:
        conditions.extend(energy_analysis['conditions'])
        confidence.update(energy_analysis['confidence'])
    
    # 8. Behavior Indicators
    behavior_analysis = analyze_behavior_indicators(image, gray, hsv)
    metrics['behavior_indicators'] = behavior_analysis['score']
    if behavior_analysis['conditions']:
        conditions.extend(behavior_analysis['conditions'])
        confidence.update(behavior_analysis['confidence'])
    
    # Calculate overall score
    overall_score = sum(metrics.values()) / len(metrics)
    
    return {
        'overall_score': round(overall_score, 1),
        'metrics': metrics,
        'conditions': conditions,
        'confidence': confidence,
        'image_quality': image_quality
    }

def analyze_coat_condition(image, hsv):
    """Analyze pet coat condition using color and texture analysis"""
    score = 85.0
    conditions = []
    confidence = {}
    
    # Analyze coat texture and shine
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # Calculate texture variance (indicates coat health)
    kernel = np.ones((5,5), np.float32)/25
    smooth = cv2.filter2D(gray, -1, kernel)
    texture_variance = np.var(gray - smooth)
    
    # Analyze coat shine using brightness distribution
    brightness_hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
    shine_score = np.sum(brightness_hist[200:256]) / np.sum(brightness_hist)
    
    # Color analysis for coat health
    # Healthy coats typically have good color distribution
    color_variance = np.var(hsv[:,:,1])  # Saturation variance
    
    if texture_variance < 100:
        conditions.append('Dull coat texture detected')
        confidence['Dull coat texture'] = 0.75
        score -= 15
    elif texture_variance > 500:
        conditions.append('Rough or matted coat detected')
        confidence['Rough or matted coat'] = 0.70
        score -= 10
    
    if shine_score < 0.1:
        conditions.append('Low coat shine detected')
        confidence['Low coat shine'] = 0.65
        score -= 10
    elif shine_score > 0.3:
        conditions.append('Excellent coat shine detected')
        confidence['Excellent coat shine'] = 0.80
        score += 5
    
    if color_variance < 50:
        conditions.append('Poor coat color distribution')
        confidence['Poor coat color distribution'] = 0.60
        score -= 8
    
    return {'score': max(0, min(100, score)), 'conditions': conditions, 'confidence': confidence}

def analyze_eye_health(image, gray, hsv):
    """Analyze eye health using computer vision techniques"""
    score = 85.0
    conditions = []
    confidence = {}
    
    # Eye detection using Haar cascades (simplified approach)
    # In a real implementation, you'd use more sophisticated eye detection
    
    # Analyze eye region brightness and contrast
    # Simulate eye region analysis
    eye_region_brightness = np.mean(gray[gray.shape[0]//4:gray.shape[0]//2, gray.shape[1]//4:gray.shape[1]//2])
    eye_region_contrast = np.std(gray[gray.shape[0]//4:gray.shape[0]//2, gray.shape[1]//4:gray.shape[1]//2])
    
    # Redness detection in eye area
    red_mask1 = cv2.inRange(hsv, np.array([0, 70, 50]), np.array([10, 255, 255]))
    red_mask2 = cv2.inRange(hsv, np.array([170, 70, 50]), np.array([180, 255, 255]))
    red_ratio = (np.count_nonzero(red_mask1) + np.count_nonzero(red_mask2)) / (hsv.shape[0] * hsv.shape[1])
    
    if red_ratio > 0.05:
        conditions.append('Eye redness detected')
        confidence['Eye redness'] = 0.75
        score -= 20
    
    if eye_region_brightness < 50:
        conditions.append('Dull eyes detected')
        confidence['Dull eyes'] = 0.70
        score -= 15
    elif eye_region_brightness > 150:
        conditions.append('Bright, alert eyes detected')
        confidence['Bright, alert eyes'] = 0.85
        score += 10
    
    if eye_region_contrast < 20:
        conditions.append('Low eye definition')
        confidence['Low eye definition'] = 0.65
        score -= 8
    
    return {'score': max(0, min(100, score)), 'conditions': conditions, 'confidence': confidence}

def analyze_skin_condition(image, hsv, lab):
    """Analyze skin condition using color and texture analysis"""
    score = 85.0
    conditions = []
    confidence = {}
    
    # Analyze skin color distribution
    # Look for signs of irritation, dryness, or infection
    
    # Redness detection for skin irritation
    red_mask1 = cv2.inRange(hsv, np.array([0, 70, 50]), np.array([10, 255, 255]))
    red_mask2 = cv2.inRange(hsv, np.array([170, 70, 50]), np.array([180, 255, 255]))
    redness_ratio = (np.count_nonzero(red_mask1) + np.count_nonzero(red_mask2)) / (hsv.shape[0] * hsv.shape[1])
    
    # Analyze skin texture
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    skin_texture = np.std(gray)
    
    if redness_ratio > 0.1:
        conditions.append('Skin redness detected')
        confidence['Skin redness'] = 0.80
        score -= 25
    
    if skin_texture < 20:
        conditions.append('Dry skin texture detected')
        confidence['Dry skin texture'] = 0.70
        score -= 15
    
    # Check for unusual color patterns
    color_variance = np.var(hsv[:,:,1])
    if color_variance > 200:
        conditions.append('Irregular skin pigmentation')
        confidence['Irregular skin pigmentation'] = 0.65
        score -= 10
    
    return {'score': max(0, min(100, score)), 'conditions': conditions, 'confidence': confidence}

def analyze_body_condition(image, gray, pet):
    """Analyze body condition score using image analysis"""
    score = 85.0
    conditions = []
    confidence = {}
    
    # Analyze body proportions and shape
    # This is a simplified analysis - real implementation would use more sophisticated body detection
    
    # Analyze image brightness distribution to estimate body condition
    brightness_hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
    
    # Calculate body condition indicators
    if pet:
        weight_kg = _parse_weight_kg(pet.get('weight')) or 0
        age_years = _parse_age_years(pet.get('age')) or 1
        
        # Simple body condition estimation based on brightness patterns
        # In reality, this would use more sophisticated body shape analysis
        
        if weight_kg > 0 and age_years > 0:
            # Estimate body condition based on weight and age
            if weight_kg > 30 and age_years > 5:
                conditions.append('Potential weight management needed')
                confidence['Weight management needed'] = 0.70
                score -= 10
            elif weight_kg < 5 and age_years > 1:
                conditions.append('Underweight detected')
                confidence['Underweight'] = 0.75
                score -= 15
    
    # Analyze overall body shape from image
    # This is a placeholder for more sophisticated analysis
    body_contrast = np.std(gray)
    if body_contrast < 30:
        conditions.append('Poor body definition in image')
        confidence['Poor body definition'] = 0.60
        score -= 5
    
    return {'score': max(0, min(100, score)), 'conditions': conditions, 'confidence': confidence}

def analyze_dental_health(image, gray, hsv):
    """Analyze dental health using image analysis"""
    score = 85.0
    conditions = []
    confidence = {}
    
    # This is a simplified analysis - real dental analysis would require specific mouth images
    
    # Analyze brightness in potential mouth region
    # In a real implementation, you'd detect the mouth area specifically
    
    # Simulate dental analysis
    mouth_region_brightness = np.mean(gray[gray.shape[0]//2:, :])
    
    if mouth_region_brightness < 60:
        conditions.append('Poor dental visibility')
        confidence['Poor dental visibility'] = 0.65
        score -= 10
    elif mouth_region_brightness > 180:
        conditions.append('Good dental visibility')
        confidence['Good dental visibility'] = 0.75
        score += 5
    
    return {'score': max(0, min(100, score)), 'conditions': conditions, 'confidence': confidence}

def analyze_hydration_status(image, hsv, lab):
    """Analyze hydration status using color and texture analysis"""
    score = 85.0
    conditions = []
    confidence = {}
    
    # Analyze skin elasticity indicators through color analysis
    # Well-hydrated skin typically has better color distribution
    
    # Analyze color saturation (hydration indicator)
    saturation_mean = np.mean(hsv[:,:,1])
    saturation_std = np.std(hsv[:,:,1])
    
    if saturation_mean < 80:
        conditions.append('Potential dehydration indicators')
        confidence['Dehydration indicators'] = 0.70
        score -= 15
    elif saturation_mean > 150:
        conditions.append('Good hydration indicators')
        confidence['Good hydration'] = 0.80
        score += 5
    
    if saturation_std < 30:
        conditions.append('Poor skin color distribution')
        confidence['Poor skin color distribution'] = 0.65
        score -= 8
    
    return {'score': max(0, min(100, score)), 'conditions': conditions, 'confidence': confidence}

def analyze_energy_level(image, gray):
    """Analyze energy level indicators from image"""
    score = 85.0
    conditions = []
    confidence = {}
    
    # Analyze image characteristics that might indicate energy level
    # This is a simplified analysis - real implementation would analyze posture, movement, etc.
    
    # Analyze image sharpness (movement blur indicator)
    sharpness = calculate_sharpness(gray)
    
    if sharpness < 50:
        conditions.append('Low activity indicators')
        confidence['Low activity'] = 0.60
        score -= 10
    elif sharpness > 100:
        conditions.append('High activity indicators')
        confidence['High activity'] = 0.75
        score += 8
    
    # Analyze brightness distribution (energy indicator)
    brightness_variance = np.var(gray)
    if brightness_variance < 500:
        conditions.append('Low energy indicators')
        confidence['Low energy'] = 0.65
        score -= 8
    
    return {'score': max(0, min(100, score)), 'conditions': conditions, 'confidence': confidence}

def analyze_behavior_indicators(image, gray, hsv):
    """Analyze behavioral indicators from image"""
    score = 85.0
    conditions = []
    confidence = {}
    
    # Analyze image characteristics that might indicate behavior
    # This is a simplified analysis - real implementation would analyze posture, facial expressions, etc.
    
    # Analyze overall image composition and brightness
    overall_brightness = np.mean(gray)
    overall_contrast = np.std(gray)
    
    if overall_brightness < 60:
        conditions.append('Low mood indicators')
        confidence['Low mood'] = 0.60
        score -= 10
    elif overall_brightness > 140:
        conditions.append('Positive mood indicators')
        confidence['Positive mood'] = 0.70
        score += 5
    
    if overall_contrast < 30:
        conditions.append('Flat affect indicators')
        confidence['Flat affect'] = 0.65
        score -= 8
    
    return {'score': max(0, min(100, score)), 'conditions': conditions, 'confidence': confidence}

def calculate_sharpness(image):
    """Calculate image sharpness using Laplacian variance"""
    return cv2.Laplacian(image, cv2.CV_64F).var()

def calculate_noise_level(image):
    """Calculate image noise level"""
    # Simplified noise estimation
    kernel = np.ones((5,5), np.float32)/25
    smooth = cv2.filter2D(image, -1, kernel)
    return np.mean(np.abs(image.astype(float) - smooth.astype(float)))

def calculate_comprehensive_health_score(metrics, pet):
    """Calculate comprehensive health score based on all metrics"""
    base_score = sum(metrics.values()) / len(metrics)
    
    # Apply pet-specific adjustments
    if pet:
        weight_kg = _parse_weight_kg(pet.get('weight')) or 0
        age_years = _parse_age_years(pet.get('age')) or 1
        
        # Age-based adjustments
        if age_years > 10:
            base_score *= 0.95  # Slight reduction for senior pets
        elif age_years < 1:
            base_score *= 1.05  # Slight boost for young pets
        
        # Weight-based adjustments
        if weight_kg > 30:
            base_score *= 0.90  # Reduction for overweight pets
        elif weight_kg < 5 and age_years > 1:
            base_score *= 0.85  # Reduction for underweight pets
    
    return round(max(0, min(100, base_score)), 1)

def generate_risk_assessment(metrics, conditions, pet):
    """Generate comprehensive risk assessment"""
    risks = []
    
    # Analyze metrics for risks
    if metrics['coat_condition'] < 70:
        risks.append('Poor coat condition may indicate underlying health issues')
    
    if metrics['eye_health'] < 70:
        risks.append('Eye health concerns detected - recommend veterinary consultation')
    
    if metrics['skin_condition'] < 70:
        risks.append('Skin condition issues detected - may need veterinary attention')
    
    if metrics['hydration_status'] < 70:
        risks.append('Dehydration risk detected - ensure adequate water intake')
    
    if metrics['dental_health'] < 70:
        risks.append('Dental health concerns - recommend dental checkup')
    
    # Analyze conditions for specific risks
    for condition in conditions:
        if 'redness' in condition.lower():
            risks.append('Inflammation detected - monitor closely')
        elif 'dull' in condition.lower():
            risks.append('General health decline indicators detected')
        elif 'dry' in condition.lower():
            risks.append('Hydration or nutrition concerns detected')
    
    return risks

def analyze_health_trends(user_email, pet_id):
    """Analyze health trends over time"""
    # Get historical health data for this pet
    pet_health_history = [log for log in health_logs if log.get('user') == user_email]
    
    if len(pet_health_history) < 2:
        return {'trend': 'Insufficient data', 'confidence': 0.0}
    
    # Calculate trend
    recent_scores = [log.get('result', {}).get('health_score', 85) for log in pet_health_history[-5:]]
    if len(recent_scores) >= 2:
        trend_slope = (recent_scores[-1] - recent_scores[0]) / len(recent_scores)
        
        if trend_slope > 2:
            return {'trend': 'Improving', 'confidence': min(abs(trend_slope) * 10, 100)}
        elif trend_slope < -2:
            return {'trend': 'Declining', 'confidence': min(abs(trend_slope) * 10, 100)}
        else:
            return {'trend': 'Stable', 'confidence': 70}
    
    return {'trend': 'Insufficient data', 'confidence': 0.0}

def build_comprehensive_health_report(pet, metrics, conditions, confidence, overall_score):
    """Build comprehensive health report"""
    report = {
        'overview': {},
        'detailed_analysis': {},
        'symptoms': [],
        'predictions': [],
        'hydration_nutrition': {},
        'recommendations': [],
        'next_steps': [],
        'monitoring_plan': {}
    }
    
    # Overview from pet metadata
    if pet:
        report['overview'] = {
            'name': pet.get('name'),
            'species': pet.get('type'),
            'breed': pet.get('breed'),
            'age_years': pet.get('age'),
            'weight': pet.get('weight')
        }
    
    # Detailed analysis by category
    report['detailed_analysis'] = {
        'coat_health': {
            'score': metrics['coat_condition'],
            'status': get_health_status(metrics['coat_condition']),
            'details': get_coat_health_details(metrics['coat_condition'])
        },
        'eye_health': {
            'score': metrics['eye_health'],
            'status': get_health_status(metrics['eye_health']),
            'details': get_eye_health_details(metrics['eye_health'])
        },
        'skin_health': {
            'score': metrics['skin_condition'],
            'status': get_health_status(metrics['skin_condition']),
            'details': get_skin_health_details(metrics['skin_condition'])
        },
        'body_condition': {
            'score': metrics['body_condition'],
            'status': get_health_status(metrics['body_condition']),
            'details': get_body_condition_details(metrics['body_condition'])
        },
        'dental_health': {
            'score': metrics['dental_health'],
            'status': get_health_status(metrics['dental_health']),
            'details': get_dental_health_details(metrics['dental_health'])
        },
        'hydration_status': {
            'score': metrics['hydration_status'],
            'status': get_health_status(metrics['hydration_status']),
            'details': get_hydration_details(metrics['hydration_status'])
        },
        'energy_level': {
            'score': metrics['energy_level'],
            'status': get_health_status(metrics['energy_level']),
            'details': get_energy_details(metrics['energy_level'])
        },
        'behavior_indicators': {
            'score': metrics['behavior_indicators'],
            'status': get_health_status(metrics['behavior_indicators']),
            'details': get_behavior_details(metrics['behavior_indicators'])
        }
    }
    
    # Generate recommendations based on scores
    report['recommendations'] = generate_recommendations(metrics, conditions, overall_score)
    
    # Generate next steps
    report['next_steps'] = generate_next_steps(metrics, conditions, overall_score)
    
    # Generate monitoring plan
    report['monitoring_plan'] = generate_monitoring_plan(metrics, conditions, overall_score)
    
    return report

def get_health_status(score):
    """Get health status based on score"""
    if score >= 90:
        return 'Excellent'
    elif score >= 80:
        return 'Good'
    elif score >= 70:
        return 'Fair'
    elif score >= 60:
        return 'Poor'
    else:
        return 'Critical'

def get_coat_health_details(score):
    """Get detailed coat health information"""
    if score >= 90:
        return "Coat appears healthy with good shine and texture"
    elif score >= 80:
        return "Coat is generally healthy with minor improvements possible"
    elif score >= 70:
        return "Coat shows some signs of dullness or texture issues"
    else:
        return "Coat condition needs attention - consider dietary changes or veterinary consultation"

def get_eye_health_details(score):
    """Get detailed eye health information"""
    if score >= 90:
        return "Eyes appear bright, clear, and healthy"
    elif score >= 80:
        return "Eyes are generally healthy with minor concerns"
    elif score >= 70:
        return "Eyes show some signs of dullness or irritation"
    else:
        return "Eye health concerns detected - recommend veterinary consultation"

def get_skin_health_details(score):
    """Get detailed skin health information"""
    if score >= 90:
        return "Skin appears healthy with good color and texture"
    elif score >= 80:
        return "Skin is generally healthy with minor improvements possible"
    elif score >= 70:
        return "Skin shows some signs of dryness or irritation"
    else:
        return "Skin condition needs attention - may indicate underlying health issues"

def get_body_condition_details(score):
    """Get detailed body condition information"""
    if score >= 90:
        return "Body condition appears optimal"
    elif score >= 80:
        return "Body condition is generally good"
    elif score >= 70:
        return "Body condition may need attention"
    else:
        return "Body condition concerns detected - recommend veterinary assessment"

def get_dental_health_details(score):
    """Get detailed dental health information"""
    if score >= 90:
        return "Dental health appears good"
    elif score >= 80:
        return "Dental health is generally acceptable"
    elif score >= 70:
        return "Dental health may need attention"
    else:
        return "Dental health concerns detected - recommend dental checkup"

def get_hydration_details(score):
    """Get detailed hydration information"""
    if score >= 90:
        return "Hydration status appears excellent"
    elif score >= 80:
        return "Hydration status is generally good"
    elif score >= 70:
        return "Hydration status may need improvement"
    else:
        return "Dehydration indicators detected - ensure adequate water intake"

def get_energy_details(score):
    """Get detailed energy level information"""
    if score >= 90:
        return "Energy levels appear high and healthy"
    elif score >= 80:
        return "Energy levels are generally good"
    elif score >= 70:
        return "Energy levels may be lower than optimal"
    else:
        return "Low energy indicators detected - may need veterinary assessment"

def get_behavior_details(score):
    """Get detailed behavior information"""
    if score >= 90:
        return "Behavior indicators suggest positive mood and well-being"
    elif score >= 80:
        return "Behavior indicators are generally positive"
    elif score >= 70:
        return "Behavior indicators suggest some concerns"
    else:
        return "Behavior indicators suggest potential health or mood issues"

def generate_recommendations(metrics, conditions, overall_score):
    """Generate personalized recommendations"""
    recommendations = []
    
    # General recommendations based on overall score
    if overall_score >= 90:
        recommendations.append("Continue current care routine - pet appears to be in excellent health")
    elif overall_score >= 80:
        recommendations.append("Maintain current care routine with minor improvements")
    elif overall_score >= 70:
        recommendations.append("Consider veterinary consultation for comprehensive health assessment")
    else:
        recommendations.append("Immediate veterinary consultation recommended")
    
    # Specific recommendations based on metrics
    if metrics['coat_condition'] < 80:
        recommendations.append("Consider dietary supplements for coat health")
        recommendations.append("Ensure regular grooming and brushing")
    
    if metrics['eye_health'] < 80:
        recommendations.append("Monitor eyes for signs of irritation or infection")
        recommendations.append("Consider eye health supplements")
    
    if metrics['skin_condition'] < 80:
        recommendations.append("Check for allergies or skin conditions")
        recommendations.append("Consider hypoallergenic diet")
    
    if metrics['hydration_status'] < 80:
        recommendations.append("Ensure adequate water intake")
        recommendations.append("Consider wet food to increase hydration")
    
    if metrics['dental_health'] < 80:
        recommendations.append("Implement regular dental care routine")
        recommendations.append("Consider dental treats or toys")
    
    return recommendations

def generate_next_steps(metrics, conditions, overall_score):
    """Generate next steps for pet care"""
    next_steps = []
    
    if overall_score < 70:
        next_steps.append("Schedule veterinary appointment within 1 week")
        next_steps.append("Monitor pet closely for any changes in behavior")
    
    if any(score < 70 for score in metrics.values()):
        next_steps.append("Focus on improving specific health areas identified")
        next_steps.append("Implement recommended care changes")
    
    if conditions:
        next_steps.append("Address specific conditions detected in analysis")
        next_steps.append("Follow up with veterinary professional if conditions persist")
    
    next_steps.append("Schedule follow-up analysis in 2-4 weeks")
    next_steps.append("Continue regular health monitoring")
    
    return next_steps

def generate_monitoring_plan(metrics, conditions, overall_score):
    """Generate monitoring plan for ongoing health tracking"""
    monitoring_plan = {
        'frequency': 'Weekly' if overall_score < 80 else 'Bi-weekly',
        'focus_areas': [],
        'alert_thresholds': {},
        'follow_up_schedule': {}
    }
    
    # Identify areas needing monitoring
    for metric, score in metrics.items():
        if score < 80:
            monitoring_plan['focus_areas'].append(metric.replace('_', ' ').title())
            monitoring_plan['alert_thresholds'][metric] = score - 5
    
    # Set follow-up schedule
    if overall_score < 70:
        monitoring_plan['follow_up_schedule'] = {
            'veterinary_checkup': '1 week',
            're_analysis': '2 weeks',
            'progress_review': '1 month'
        }
    elif overall_score < 80:
        monitoring_plan['follow_up_schedule'] = {
            'veterinary_checkup': '2 weeks',
            're_analysis': '1 month',
            'progress_review': '2 months'
        }
    else:
        monitoring_plan['follow_up_schedule'] = {
            'veterinary_checkup': '3 months',
            're_analysis': '2 months',
            'progress_review': '3 months'
        }
    
    return monitoring_plan

def _parse_age_years(age_str):
    """Parse age string to years"""
    if not age_str:
        return None
    try:
        # Handle various age formats
        age_str = str(age_str).lower()
        if 'year' in age_str:
            return float(age_str.split()[0])
        elif 'month' in age_str:
            return float(age_str.split()[0]) / 12
        elif 'week' in age_str:
            return float(age_str.split()[0]) / 52
        else:
            return float(age_str)
    except:
        return None

    # Attach additionally to summary for backward compatibility
    if report.get('hydration_nutrition', {}).get('estimated_daily_water_ml'):
        summary['estimated_daily_water_ml'] = report['hydration_nutrition']['estimated_daily_water_ml']
    summary['recommendations'] = list(recs)

    return jsonify({'results': results, 'summary': summary, 'report': report})

@app.route('/api/analyze_health_video', methods=['POST'])
def api_analyze_health_video():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401

    video_file = request.files.get('video')
    if not video_file:
        return jsonify({'error': 'No video uploaded'}), 400

    # Optional enrich using a pet_id
    pet_id = request.args.get('pet_id') or request.form.get('pet_id')
    pet = pets.get(pet_id) if pet_id in pets else None

    try:
        # Save video temporarily
        video_filename = secure_filename(video_file.filename)
        video_path = os.path.join(app.config['UPLOAD_FOLDER'], f"temp_{video_filename}")
        video_file.save(video_path)

        # Extract frames from video for analysis
        cap = cv2.VideoCapture(video_path)
        frames = []
        frame_count = 0
        max_frames = 10  # Analyze max 10 frames

        while cap.isOpened() and frame_count < max_frames:
            ret, frame = cap.read()
            if not ret:
                break
            
            # Sample every 10th frame to get variety
            if frame_count % 10 == 0:
                frames.append(frame)
            frame_count += 1

        cap.release()

        # Clean up temporary file
        os.remove(video_path)

        if not frames:
            return jsonify({'error': 'Unable to extract frames from video'}), 400

        results = []
        total_health_score = 0

        for i, frame in enumerate(frames):
            try:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                brightness = float(np.mean(gray))
                contrast = float(np.std(gray))

                health_score = 85.0
                if brightness < 60 or brightness > 200:
                    health_score -= 10
                if contrast < 30:
                    health_score -= 10

                # Pet-specific adjustments
                if pet:
                    weight_kg = _parse_weight_kg(pet.get('weight')) or 0
                    if weight_kg >= 30:
                        health_score -= 5

                health_score = max(0.0, min(100.0, health_score))
                total_health_score += health_score

                result = {
                    'filename': f"frame_{i+1}",
                    'brightness': round(brightness, 1),
                    'contrast': round(contrast, 1),
                    'health_score': round(health_score, 1)
                }
                results.append(result)

            except Exception:
                continue

        if not results:
            return jsonify({'error': 'Unable to analyze video frames'}), 400

        # Calculate average health score
        avg_health_score = total_health_score / len(results)

        # Enhanced video analysis features
        video_analysis = {
            'frame_count': len(frames),
            'video_duration_estimated': frame_count / 30,  # Assuming 30 fps
            'motion_detected': len(frames) > 1,
            'activity_level': 'High' if len(frames) > 5 else 'Medium' if len(frames) > 2 else 'Low'
        }

        # Build summary
        summary = {
            'health_score_avg': round(avg_health_score, 1),
            'video_analysis': video_analysis,
            'potential_risks': [
                'Dehydration risk' if any(r['brightness'] > 200 for r in results) else None,
                'Low-contrast video; lighting could affect assessments' if any(r['contrast'] < 30 for r in results) else None,
                'Limited motion detected' if video_analysis['activity_level'] == 'Low' else None
            ]
        }
        summary['potential_risks'] = [s for s in summary['potential_risks'] if s]

        # Build health analysis report
        report = {
            'overview': {},
            'symptoms': [],
            'predictions': [],
            'hydration_nutrition': {},
            'recommendations': []
        }

        # Overview from pet metadata
        if pet:
            report['overview'] = {
                'name': pet.get('name'),
                'species': pet.get('type'),
                'breed': pet.get('breed'),
                'age_years': pet.get('age'),
                'weight': pet.get('weight')
            }

        # Video-specific analysis
        if video_analysis['activity_level'] == 'High':
            report['symptoms'].append('High activity level detected')
            report['predictions'].append('Good energy levels')
        elif video_analysis['activity_level'] == 'Low':
            report['symptoms'].append('Low activity level detected')
            report['predictions'].append('May need more exercise or stimulation')

        # Add video-specific recommendations
        if video_analysis['motion_detected']:
            report['recommendations'].append('Video shows good movement patterns')
        else:
            report['recommendations'].append('Consider recording during active periods')

        if avg_health_score < 70:
            report['recommendations'].append('Schedule a veterinary checkup')
        elif avg_health_score > 90:
            report['recommendations'].append('Pet appears to be in excellent health')

        # Log the analysis
        health_logs.append({
            'user': session['user'],
            'result': {
                'filename': video_filename,
                'health_score': round(avg_health_score, 1),
                'frame_count': len(frames),
                'video_analysis': video_analysis
            },
            'created_at': datetime.now().isoformat()
        })
        save_data(HEALTH_LOGS_FILE, health_logs)
        save_data(GALLERY_LOGS_FILE, gallery_logs)

        return jsonify({
            'results': results, 
            'summary': summary, 
            'report': report,
            'video_analysis': video_analysis
        })

    except Exception as e:
        return jsonify({'error': f'Video analysis failed: {str(e)}'}), 500

@app.route('/api/analyze_bark', methods=['POST'])
def api_analyze_bark():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401

    audio = request.files.get('audio')
    if audio is None:
        return jsonify({'error': 'No audio uploaded'}), 400

    # Optional enrich using a pet_id
    pet_id = request.args.get('pet_id') or request.form.get('pet_id')
    pet = pets.get(pet_id) if pet_id in pets else None

    data = audio.read() or b''
    size_kb = len(data) / 1024.0
    
    # Advanced bark analysis with detailed metrics
    bark_analysis = perform_advanced_bark_analysis(data, size_kb, pet, pet_id, audio.filename)
    
    # Store audio in gallery
    gallery_entry = {
        'id': str(uuid.uuid4()),
        'user': session['user'],
        'filename': audio.filename,
        'file_type': 'audio',
        'analysis_type': 'bark_analysis',
        'upload_date': datetime.now().isoformat(),
        'bark_score': bark_analysis['overall_score'],
        'detected_emotions': bark_analysis['detected_emotions'],
        'pet_id': pet_id
    }
    gallery_logs.append(gallery_entry)
    
    bark_logs.append({
        'user': session['user'],
        'result': bark_analysis,
        'created_at': datetime.now().isoformat()
    })
    
    save_data(BARK_LOGS_FILE, bark_logs)
    save_data(GALLERY_LOGS_FILE, gallery_logs)
    
    return jsonify(bark_analysis)

def perform_advanced_bark_analysis(audio_data, size_kb, pet, pet_id=None, filename='audio_file.wav'):
    """Perform comprehensive bark analysis

    Args:
        audio_data (bytes): raw audio bytes
        size_kb (float): size in KB for a heuristic analysis
        pet (dict|None): optional pet metadata
        pet_id (str|None): used for trend analysis
        filename (str): original filename for logging/reporting
    """
    
    # Initialize analysis metrics
    analysis_metrics = {
        'intensity': 0,
        'frequency': 0,
        'duration': 0,
        'pitch': 0,
        'clarity': 0,
        'emotional_stability': 0,
        'communication_effectiveness': 0,
        'behavioral_indicators': 0
    }
    
    detected_emotions = []
    confidence_scores = {}
    behavioral_insights = []
    
    # Analyze audio characteristics
    if size_kb < 15:
        # Very small file - likely whining or soft sounds
        analysis_metrics['intensity'] = 25
        analysis_metrics['frequency'] = 30
        analysis_metrics['duration'] = 20
        analysis_metrics['pitch'] = 85  # High pitch for whining
        analysis_metrics['clarity'] = 70
        analysis_metrics['emotional_stability'] = 60
        analysis_metrics['communication_effectiveness'] = 75
        analysis_metrics['behavioral_indicators'] = 65
        
        detected_emotions = ['hungry', 'sad', 'anxious']
        confidence_scores = {
            'hungry': 0.75,
            'sad': 0.65,
            'anxious': 0.55
        }
        behavioral_insights = ['Soft vocalization detected', 'Possible need for attention or food']
        
    elif size_kb < 50:
        # Medium file - normal barking or playful sounds
        analysis_metrics['intensity'] = 60
        analysis_metrics['frequency'] = 70
        analysis_metrics['duration'] = 65
        analysis_metrics['pitch'] = 60
        analysis_metrics['clarity'] = 80
        analysis_metrics['emotional_stability'] = 85
        analysis_metrics['communication_effectiveness'] = 90
        analysis_metrics['behavioral_indicators'] = 85
        
        detected_emotions = ['playful', 'happy', 'alert']
        confidence_scores = {
            'playful': 0.80,
            'happy': 0.70,
            'alert': 0.60
        }
        behavioral_insights = ['Normal communication patterns', 'Healthy social interaction']
        
    elif size_kb < 120:
        # Large file - alert or stressed barking
        analysis_metrics['intensity'] = 85
        analysis_metrics['frequency'] = 90
        analysis_metrics['duration'] = 80
        analysis_metrics['pitch'] = 75
        analysis_metrics['clarity'] = 85
        analysis_metrics['emotional_stability'] = 55
        analysis_metrics['communication_effectiveness'] = 70
        analysis_metrics['behavioral_indicators'] = 60
        
        detected_emotions = ['alert', 'anxious', 'stressed']
        confidence_scores = {
            'alert': 0.85,
            'anxious': 0.70,
            'stressed': 0.65
        }
        behavioral_insights = ['High alertness detected', 'Possible environmental stress']
        
    else:
        # Very large file - aggressive or distressed barking
        analysis_metrics['intensity'] = 95
        analysis_metrics['frequency'] = 95
        analysis_metrics['duration'] = 90
        analysis_metrics['pitch'] = 90
        analysis_metrics['clarity'] = 75
        analysis_metrics['emotional_stability'] = 30
        analysis_metrics['communication_effectiveness'] = 50
        analysis_metrics['behavioral_indicators'] = 40
        
        detected_emotions = ['stressed', 'in_pain', 'aggressive']
        confidence_scores = {
            'stressed': 0.90,
            'in_pain': 0.75,
            'aggressive': 0.80
        }
        behavioral_insights = ['High stress indicators', 'Immediate attention recommended']
    
    # Convert confidence scores to percentage for UI consistency
    confidence_scores_percent = {k: int(round(v * 100)) for k, v in confidence_scores.items()}

    # Calculate overall score
    overall_score = sum(analysis_metrics.values()) / len(analysis_metrics)
    
    # Generate comprehensive report
    report = build_comprehensive_bark_report(pet, analysis_metrics, detected_emotions, confidence_scores, overall_score)
    
    # Generate recommendations
    recommendations = generate_bark_recommendations(analysis_metrics, detected_emotions, overall_score)
    
    # Generate risk assessment
    risks = generate_bark_risk_assessment(analysis_metrics, detected_emotions, overall_score)

    # Advanced predictions with emojis (short-term outlook, likely causes, action hints)
    predictions = generate_bark_predictions(
        analysis_metrics,
        detected_emotions,
        analyze_bark_trends(session['user'], pet_id),
        overall_score
    )
    
    return {
        'filename': filename or 'audio_file.wav',
        'size_kb': round(size_kb, 1),
        'overall_score': round(overall_score, 1),
        'detailed_metrics': analysis_metrics,
        'detected_emotions': detected_emotions,
        'confidence_scores': confidence_scores_percent,
        'behavioral_insights': behavioral_insights,
        'primary_emotion': max(confidence_scores_percent, key=confidence_scores_percent.get) if confidence_scores_percent else 'unknown',
        'bark_type': get_bark_type(overall_score),
        'mood_score': get_mood_score(overall_score),
        'analysis_quality': 'High' if size_kb > 50 else 'Medium' if size_kb > 20 else 'Low',
        'report': report,
        'recommendations': recommendations,
        'potential_risks': risks,
        'predictions': predictions,
        'trend_analysis': analyze_bark_trends(session['user'], pet_id)
    }

def get_bark_type(score):
    """Get bark type based on overall score"""
    if score >= 80:
        return 'playful'
    elif score >= 60:
        return 'normal'
    elif score >= 40:
        return 'alert'
    else:
        return 'distressed'

def get_mood_score(score):
    """Get mood score based on overall score"""
    if score >= 80:
        return 85
    elif score >= 60:
        return 70
    elif score >= 40:
        return 55
    else:
        return 35

def build_comprehensive_bark_report(pet, metrics, emotions, confidence, overall_score):
    """Build comprehensive bark analysis report"""
    report = {
        'overview': {},
        'detailed_analysis': {},
        'behavioral_insights': [],
        'communication_patterns': {},
        'recommendations': [],
        'next_steps': [],
        'monitoring_plan': {}
    }
    
    # Overview from pet metadata
    if pet:
        report['overview'] = {
            'name': pet.get('name'),
            'species': pet.get('type'),
            'breed': pet.get('breed'),
            'age_years': pet.get('age'),
            'weight': pet.get('weight')
        }
    
    # Detailed analysis by category
    report['detailed_analysis'] = {
        'intensity': {
            'score': metrics['intensity'],
            'status': get_bark_status(metrics['intensity']),
            'details': get_intensity_details(metrics['intensity'])
        },
        'frequency': {
            'score': metrics['frequency'],
            'status': get_bark_status(metrics['frequency']),
            'details': get_frequency_details(metrics['frequency'])
        },
        'duration': {
            'score': metrics['duration'],
            'status': get_bark_status(metrics['duration']),
            'details': get_duration_details(metrics['duration'])
        },
        'pitch': {
            'score': metrics['pitch'],
            'status': get_bark_status(metrics['pitch']),
            'details': get_pitch_details(metrics['pitch'])
        },
        'clarity': {
            'score': metrics['clarity'],
            'status': get_bark_status(metrics['clarity']),
            'details': get_clarity_details(metrics['clarity'])
        },
        'emotional_stability': {
            'score': metrics['emotional_stability'],
            'status': get_bark_status(metrics['emotional_stability']),
            'details': get_emotional_stability_details(metrics['emotional_stability'])
        },
        'communication_effectiveness': {
            'score': metrics['communication_effectiveness'],
            'status': get_bark_status(metrics['communication_effectiveness']),
            'details': get_communication_details(metrics['communication_effectiveness'])
        },
        'behavioral_indicators': {
            'score': metrics['behavioral_indicators'],
            'status': get_bark_status(metrics['behavioral_indicators']),
            'details': get_behavioral_details(metrics['behavioral_indicators'])
        }
    }
    
    return report

def get_bark_status(score):
    """Get bark status based on score"""
    if score >= 80:
        return 'Excellent'
    elif score >= 60:
        return 'Good'
    elif score >= 40:
        return 'Fair'
    elif score >= 20:
        return 'Poor'
    else:
        return 'Critical'

def get_intensity_details(score):
    """Get intensity analysis details"""
    if score >= 80:
        return "High vocalization intensity - may indicate strong emotional state"
    elif score >= 60:
        return "Moderate vocalization intensity - normal communication levels"
    elif score >= 40:
        return "Low vocalization intensity - may indicate quiet or subdued state"
    else:
        return "Very low vocalization intensity - unusual for normal communication"

def get_frequency_details(score):
    """Get frequency analysis details"""
    if score >= 80:
        return "High vocalization frequency - active communication patterns"
    elif score >= 60:
        return "Moderate vocalization frequency - normal communication patterns"
    elif score >= 40:
        return "Low vocalization frequency - reduced communication"
    else:
        return "Very low vocalization frequency - minimal communication detected"

def get_duration_details(score):
    """Get duration analysis details"""
    if score >= 80:
        return "Long vocalization duration - sustained communication"
    elif score >= 60:
        return "Moderate vocalization duration - typical communication length"
    elif score >= 40:
        return "Short vocalization duration - brief communication"
    else:
        return "Very short vocalization duration - minimal vocalization"

def get_pitch_details(score):
    """Get pitch analysis details"""
    if score >= 80:
        return "High pitch vocalization - may indicate excitement or distress"
    elif score >= 60:
        return "Moderate pitch vocalization - normal pitch range"
    elif score >= 40:
        return "Low pitch vocalization - may indicate calm or serious state"
    else:
        return "Very low pitch vocalization - unusual pitch characteristics"

def get_clarity_details(score):
    """Get clarity analysis details"""
    if score >= 80:
        return "Clear vocalization - good communication clarity"
    elif score >= 60:
        return "Moderately clear vocalization - acceptable communication clarity"
    elif score >= 40:
        return "Unclear vocalization - communication clarity issues"
    else:
        return "Very unclear vocalization - poor communication clarity"

def get_emotional_stability_details(score):
    """Get emotional stability details"""
    if score >= 80:
        return "High emotional stability - consistent communication patterns"
    elif score >= 60:
        return "Moderate emotional stability - generally stable communication"
    elif score >= 40:
        return "Low emotional stability - variable communication patterns"
    else:
        return "Very low emotional stability - erratic communication patterns"

def get_communication_details(score):
    """Get communication effectiveness details"""
    if score >= 80:
        return "Highly effective communication - clear message delivery"
    elif score >= 60:
        return "Effective communication - good message delivery"
    elif score >= 40:
        return "Moderate communication effectiveness - some clarity issues"
    else:
        return "Poor communication effectiveness - unclear message delivery"

def get_behavioral_details(score):
    """Get behavioral indicators details"""
    if score >= 80:
        return "Positive behavioral indicators - healthy communication patterns"
    elif score >= 60:
        return "Good behavioral indicators - normal communication patterns"
    elif score >= 40:
        return "Concerning behavioral indicators - communication pattern changes"
    else:
        return "Problematic behavioral indicators - concerning communication patterns"

def generate_bark_recommendations(metrics, emotions, overall_score):
    """Generate personalized bark analysis recommendations"""
    recommendations = []
    
    # General recommendations based on overall score
    if overall_score >= 80:
        recommendations.append("Continue current care routine - communication patterns are healthy")
    elif overall_score >= 60:
        recommendations.append("Monitor communication patterns for any changes")
    elif overall_score >= 40:
        recommendations.append("Consider behavioral consultation for communication issues")
    else:
        recommendations.append("Immediate behavioral consultation recommended")
    
    # Specific recommendations based on metrics
    if metrics['emotional_stability'] < 60:
        recommendations.append("Implement calming techniques and routine")
        recommendations.append("Consider anxiety-reducing activities")
    
    if metrics['communication_effectiveness'] < 60:
        recommendations.append("Work on communication training")
        recommendations.append("Establish clear communication cues")
    
    if metrics['behavioral_indicators'] < 60:
        recommendations.append("Address behavioral concerns with professional")
        recommendations.append("Implement positive reinforcement training")
    
    # Emotion-specific recommendations
    if 'stressed' in emotions or 'anxious' in emotions:
        recommendations.append("Create safe, quiet environment")
        recommendations.append("Consider anxiety management techniques")
    
    if 'in_pain' in emotions:
        recommendations.append("Schedule veterinary checkup immediately")
        recommendations.append("Monitor for signs of pain or discomfort")
    
    return recommendations

def generate_bark_risk_assessment(metrics, emotions, overall_score):
    """Generate bark analysis risk assessment"""
    risks = []
    
    if overall_score < 40:
        risks.append("🚨 Significant behavioral concerns detected")
        risks.append("🆘 Immediate professional intervention recommended")
    
    if metrics['emotional_stability'] < 40:
        risks.append("⚠️ High emotional instability - may indicate underlying issues")
    
    if metrics['behavioral_indicators'] < 40:
        risks.append("❗ Concerning behavioral patterns detected")
    
    if 'in_pain' in emotions:
        risks.append("🩺 Pain indicators detected - veterinary attention needed")
    
    if 'aggressive' in emotions:
        risks.append("🚧 Aggressive behavior indicators - safety assessment needed")
    
    return risks

def generate_bark_predictions(metrics, emotions, trend, overall_score):
    """Generate advanced, emoji-rich bark predictions"""
    preds = []
    # Primary outlook
    if overall_score >= 80:
        preds.append("🌤️ Short-term outlook: Stable and positive communication expected")
    elif overall_score >= 60:
        preds.append("⛅ Outlook: Generally positive with minor fluctuations")
    elif overall_score >= 40:
        preds.append("🌧️ Outlook: Mixed signals; monitor for stress triggers")
    else:
        preds.append("⛈️ Outlook: Elevated stress likely; intervene promptly")

    # Emotion-driven predictions
    if 'playful' in emotions or 'happy' in emotions:
        preds.append("🎮 Likely cause: Play/engagement seeking; schedule activity time")
    if 'hungry' in emotions:
        preds.append("🍽️ Likely cause: Hunger; feeding or treat may resolve")
    if 'alert' in emotions:
        preds.append("🔔 Environment: External stimulus detected (door/noise/visitor)")
    if 'anxious' in emotions or 'stressed' in emotions:
        preds.append("🧘 Recommendation: Apply calming routine and reduce stimuli")
    if 'in_pain' in emotions:
        preds.append("🏥 Priority: Possible discomfort; consider vet consultation")

    # Trend-informed prediction
    if trend and trend.get('trend') in ('Improving', 'Declining', 'Stable'):
        emoji = {'Improving': '📈', 'Declining': '📉', 'Stable': '➖'}[trend['trend']]
        preds.append(f"{emoji} Communication trend: {trend['trend']} (confidence {int(trend.get('confidence') or 0)}%)")

    # Action urgency
    if overall_score < 40 or 'in_pain' in emotions or 'aggressive' in emotions:
        preds.append("⏱️ Urgency: High – take action within 24 hours")
    elif overall_score < 60 or 'stressed' in emotions:
        preds.append("🕒 Urgency: Medium – monitor and adjust routine this week")
    else:
        preds.append("✅ Urgency: Low – maintain current care plan")

    return preds

def analyze_bark_trends(user_email, pet_id):
    """Analyze bark trends over time"""
    # Get historical bark data for this pet
    pet_bark_history = [log for log in bark_logs if log.get('user') == user_email]
    
    if len(pet_bark_history) < 2:
        return {'trend': 'Insufficient data', 'confidence': 0.0}
    
    # Calculate trend
    recent_scores = [log.get('result', {}).get('overall_score', 70) for log in pet_bark_history[-5:]]
    if len(recent_scores) >= 2:
        trend_slope = (recent_scores[-1] - recent_scores[0]) / len(recent_scores)
        
        if trend_slope > 2:
            return {'trend': 'Improving', 'confidence': min(abs(trend_slope) * 10, 100)}
        elif trend_slope < -2:
            return {'trend': 'Declining', 'confidence': min(abs(trend_slope) * 10, 100)}
        else:
            return {'trend': 'Stable', 'confidence': 70}
    
    return {'trend': 'Insufficient data', 'confidence': 0.0}

def _pdf_header(c, title):
    c.setFont('Helvetica-Bold', 16)
    c.drawString(1*inch, 10.5*inch, title)
    c.setFont('Helvetica', 10)
    c.drawString(1*inch, 10.2*inch, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")

@app.route('/api/health/report.pdf')
def health_report_pdf():
    if 'user' not in session:
        return redirect(url_for('login'))
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    _pdf_header(c, 'AI Health Report')
    y = 9.8*inch
    c.setFont('Helvetica', 12)
    # Recent last 5 health logs
    recent = list(reversed(health_logs[-5:]))
    for item in recent:
        result = item.get('result', {})
        text = f"Score {result.get('health_score','-')} • Bright {result.get('brightness','-')} • Contrast {result.get('contrast','-')} • File {result.get('filename','-')}"
        c.drawString(1*inch, y, text)
        y -= 0.3*inch
        if y < 1*inch:
            c.showPage(); _pdf_header(c, 'AI Health Report'); y = 9.8*inch
    c.showPage(); c.save()
    buf.seek(0)
    return send_file(buf, mimetype='application/pdf', as_attachment=True, download_name='health_report.pdf')

@app.route('/api/bark/report.pdf')
def bark_report_pdf():
    if 'user' not in session:
        return redirect(url_for('login'))
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    _pdf_header(c, 'Bark Analysis Report')
    y = 9.8*inch
    c.setFont('Helvetica', 12)
    recent = list(reversed(bark_logs[-5:]))
    for item in recent:
        result = item.get('result', {})
        text = f"{result.get('filename','-')} • {result.get('emotion','-')} • type {result.get('bark_type','-')} • mood {result.get('mood_score','-')}"
        c.drawString(1*inch, y, text)
        y -= 0.3*inch
        if y < 1*inch:
            c.showPage(); _pdf_header(c, 'Bark Analysis Report'); y = 9.8*inch
    c.showPage(); c.save()
    buf.seek(0)
    return send_file(buf, mimetype='application/pdf', as_attachment=True, download_name='bark_report.pdf')

@app.route('/api/water/add', methods=['POST'])
def api_add_water():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    user = session['user']
    body = request.get_json(silent=True) or {}
    pet_id = body.get('pet_id')
    amount = int(body.get('amount') or 0)
    if amount <= 0:
        return jsonify({'error': 'Amount must be positive'}), 400
    today = date.today().isoformat()
    if user not in water_intakes:
        water_intakes[user] = {}
    if today not in water_intakes[user]:
        water_intakes[user][today] = []
    entry = {'pet_id': pet_id, 'amount': amount, 'time': datetime.now().strftime('%H:%M')}
    water_intakes[user][today].append(entry)
    save_data(WATER_FILE, water_intakes)
    return jsonify({'ok': True, 'entry': entry})

@app.route('/api/water/today', endpoint='api_water_today_v1')
def api_water_today_v1():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    user = session['user']
    today = date.today().isoformat()
    items = water_intakes.get(user, {}).get(today, [])
    total = sum(int(i.get('amount') or 0) for i in items)
    return jsonify({'date': today, 'total_ml': total, 'items': items})

@app.route('/api/symptoms', methods=['GET', 'POST'])
def api_symptoms():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    if request.method == 'POST':
        body = request.get_json(silent=True) or {}
        pet_id = body.get('pet_id')
        symptom_type = body.get('type')
        severity = body.get('severity')
        notes = body.get('notes')
        sid = str(uuid.uuid4())
        symptoms[sid] = {
            'id': sid,
            'pet_id': pet_id,
            'type': symptom_type,
            'severity': severity,
            'notes': notes,
            'user': session['user'],
            'created_at': datetime.now().isoformat()
        }
        save_data(SYMPTOMS_FILE, symptoms)
        return jsonify({'ok': True, 'id': sid})
    # GET
    user = session['user']
    user_pets_ids = users.get(user, {}).get('pets', [])
    data = [s for s in symptoms.values() if (not s.get('pet_id') or s.get('pet_id') in user_pets_ids)]
    return jsonify({'items': data})

@app.route('/admin')
def admin_dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
    # Only admin user may access admin dashboard
    if session.get('user') != 'admin@petcare.com':
        flash('Admin access required.', 'error')
        return redirect(url_for('dashboard'))
    # Overview metrics
    total_users = len(users)
    total_pets = len(pets)
    today = date.today().isoformat()
    upcoming_vax = [v for v in vaccinations.values() if v.get('next_due')]
    overdue_vax = [v for v in upcoming_vax if v['next_due'] < today]
    recent_barks = list(reversed(bark_logs[-5:]))
    recent_gallery = list(reversed(gallery_logs[-5:]))

    # --- AI Accuracy/Confidence Metrics ---
    # Health analysis confidence (proxy): average of confidence values per log
    def _to_pct(x):
        try:
            if x is None:
                return None
            # If value appears as 0..1, scale; if already 0..100 keep
            return float(x) * 100.0 if 0.0 <= float(x) <= 1.0 else float(x)
        except Exception:
            return None

    health_conf_values = []
    for item in health_logs[-50:]:
        res = item.get('result', {})
        conf = res.get('confidence_scores') or res.get('confidence') or {}
        if isinstance(conf, dict):
            for v in conf.values():
                pv = _to_pct(v)
                if pv is not None:
                    health_conf_values.append(max(0, min(100, pv)))
    health_avg_conf = round(sum(health_conf_values)/len(health_conf_values), 1) if health_conf_values else 75.0
    health_accuracy_pct = int(round(health_avg_conf))

    # Bark analyzer confidence (proxy): average top confidence per log
    bark_conf_values = []
    for item in bark_logs[-50:]:
        res = item.get('result', {})
        conf = res.get('confidence_scores') or {}
        if isinstance(conf, dict) and conf:
            top = max(conf.values())
            pv = _to_pct(top)
            if pv is not None:
                bark_conf_values.append(max(0, min(100, pv)))
    bark_avg_conf = round(sum(bark_conf_values)/len(bark_conf_values), 1) if bark_conf_values else 80.0
    bark_accuracy_pct = int(round(bark_avg_conf))
    return render_template('admin_dashboard.html',
                           total_users=total_users,
                           total_pets=total_pets,
                           overdue_vax=len(overdue_vax),
                           recent_barks=recent_barks,
                           recent_gallery=recent_gallery,
                           health_accuracy_pct=health_accuracy_pct,
                           bark_accuracy_pct=bark_accuracy_pct,
                           health_avg_conf=health_avg_conf,
                           bark_avg_conf=bark_avg_conf,
                           users=users,
                           pets=pets,
                           vaccinations=vaccinations,
                           reminders=reminders,
                           water_intakes=water_intakes,
                           health_logs=health_logs,
                           bark_logs=bark_logs,
                           gallery_logs=gallery_logs,
                           symptoms=symptoms)

# Legacy path support: ensure any old links go to the correct admin route
@app.route('/admin_dashboard')
def admin_dashboard_legacy():
    return redirect(url_for('admin_dashboard'))

if __name__ == '__main__':
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    app.run(debug=True, host='0.0.0.0', port=5000)
