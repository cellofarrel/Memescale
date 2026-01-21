import os
import io
import time
import requests
from flask import Flask, render_template, request, send_file, Response, jsonify # <--- Tambah jsonify
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from PIL import Image, ImageDraw, ImageFont
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

app = Flask(__name__)

# Konfigurasi Database
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///local.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class MemeLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(200))
    file_size = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

with app.app_context():
    db.create_all()

# Metrics
REQUEST_COUNT = Counter('http_requests_total', 'Total Requests', ['method', 'endpoint', 'status'])
REQUEST_LATENCY = Histogram('http_request_duration_seconds', 'Request latency', ['endpoint'])
DB_LATENCY = Histogram('db_query_duration_seconds', 'Database operation latency')

def get_meme_font():
    font_name = "impact.ttf"
    if os.path.exists(font_name): return font_name
    
    # Auto-download Anton font
    url = "https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf"
    try:
        r = requests.get(url, allow_redirects=True)
        with open(font_name, 'wb') as f: f.write(r.content)
        return font_name
    except: return None

@app.route('/')
def index():
    return render_template('index.html')

# --- ENDPOINT BARU UNTUK HISTORY ---
@app.route('/history')
def history():
    # Ambil 5 meme terakhir dari database
    logs = MemeLog.query.order_by(MemeLog.created_at.desc()).limit(5).all()
    
    output = []
    for log in logs:
        output.append({
            'text': log.text,
            'size': f"{log.file_size / 1024:.1f} KB",
            'date': log.created_at.strftime("%H:%M:%S")
        })
    return jsonify(output)

@app.route('/generate', methods=['POST'])
@REQUEST_LATENCY.labels(endpoint='/generate').time()
def generate_meme():
    try:
        text = request.form.get('text', 'BOTTOM TEXT').upper()
        image_file = request.files['image']
        
        # 1. Image Processing
        img = Image.open(image_file).convert("RGB")
        draw = ImageDraw.Draw(img)
        
        font_path = get_meme_font()
        font_size = int(img.height) 
        target_width = img.width * 0.95
        
        font = ImageFont.load_default()
        if font_path:
            while font_size > 20:
                font = ImageFont.truetype(font_path, font_size)
                bbox = draw.textbbox((0, 0), text, font=font)
                if (bbox[2] - bbox[0]) <= target_width: break
                font_size -= 5
        
        bbox = draw.textbbox((0, 0), text, font=font)
        x = (img.width - (bbox[2] - bbox[0])) / 2
        y = img.height - (bbox[3] - bbox[1]) - (img.height * 0.05)
        
        stroke_width = max(2, int(font_size / 25))
        draw.text((x, y), text, font=font, fill="white", stroke_width=stroke_width, stroke_fill="black")
        
        # CPU Load Simulation
        for _ in range(50000): _ = 2 * 2 

        # 2. Database Insert
        start_db = time.time()
        new_log = MemeLog(text=text, file_size=img.size[0]*img.size[1])
        db.session.add(new_log)
        db.session.commit()
        DB_LATENCY.observe(time.time() - start_db)

        img_io = io.BytesIO()
        img.save(img_io, 'JPEG', quality=85)
        img_io.seek(0)
        
        REQUEST_COUNT.labels(method='POST', endpoint='/generate', status='200').inc()
        return send_file(img_io, mimetype='image/jpeg')

    except Exception as e:
        print(e)
        REQUEST_COUNT.labels(method='POST', endpoint='/generate', status='500').inc()
        return str(e), 500

@app.route('/metrics')
def metrics():
    data = generate_latest()
    return Response(data, mimetype=CONTENT_TYPE_LATEST)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)