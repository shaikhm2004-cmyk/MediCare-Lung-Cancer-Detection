"""MediCare FastAPI backend: auth, patients, appointments, ML inference and PDF reports."""
from datetime import date, datetime, timedelta
from io import BytesIO
import hashlib, hmac, secrets
from typing import Optional

import mysql.connector
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr, Field
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.config import settings
from database import get_db_connection
from app.services.lung_prediction_service import predict_bytes

app = FastAPI(title='MediCare API', version='2.0.0', description='Educational lung CT classification and clinic workflow API.')
app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_credentials=True, allow_methods=['*'], allow_headers=['*'])
serializer = URLSafeTimedSerializer(settings.SECRET_KEY, salt='medicare-session')

class DoctorSignup(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    dob: Optional[date] = None
    address: Optional[str] = None

class LoginData(BaseModel):
    email: EmailStr
    password: str

class PatientData(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    dob: Optional[date] = None
    email: EmailStr
    phone: Optional[str] = None
    address: Optional[str] = None
    gender: Optional[str] = None
    medical_conditions: Optional[str] = None

class HistoryData(BaseModel):
    category: str = Field(default='General', max_length=80)
    description: str = Field(min_length=2)
    notes: Optional[str] = None
    recorded_by: Optional[int] = None

class PublicBooking(BaseModel):
    email: EmailStr
    appointment_time: datetime
    reason: Optional[str] = None

class RescheduleData(BaseModel):
    appointment_time: datetime


def _password_hash(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 260_000).hex()
    return f'pbkdf2_sha256${salt}${digest}'

def _password_ok(password: str, stored: str) -> bool:
    try:
        scheme, salt, digest = stored.split('$', 2)
        return scheme == 'pbkdf2_sha256' and hmac.compare_digest(_password_hash(password, salt).split('$')[-1], digest)
    except ValueError:
        return False

def _token(user_id: int, name: str, role: str) -> str:
    return serializer.dumps({'user_id': user_id, 'name': name, 'role': role})

def _db():
    try:
        return get_db_connection()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f'Database unavailable. Check MySQL and .env settings. ({exc})')

def _dict_rows(cursor):
    return cursor.fetchall()

@app.get('/')
def health():
    return {'message': 'MediCare API is running', 'version': app.version, 'docs': '/docs'}

@app.get('/health/db')
def database_health():
    conn = _db()
    try:
        cur = conn.cursor(); cur.execute('SELECT 1'); cur.fetchone(); cur.close()
        return {'database': 'connected'}
    finally:
        conn.close()

@app.post('/signup')
def signup(user: DoctorSignup):
    conn = _db(); cur = conn.cursor()
    try:
        cur.execute('INSERT INTO users (full_name,email,password_hash,role,dob,address) VALUES (%s,%s,%s,%s,%s,%s)',
                    (user.full_name, user.email.lower(), _password_hash(user.password), 'Doctor', user.dob, user.address))
        conn.commit()
        return {'message': 'Doctor registered successfully'}
    except mysql.connector.IntegrityError:
        conn.rollback(); raise HTTPException(409, 'An account with this email already exists.')
    finally:
        cur.close(); conn.close()

@app.post('/login')
def login(data: LoginData):
    conn = _db(); cur = conn.cursor(dictionary=True)
    try:
        cur.execute('SELECT user_id,full_name,email,password_hash,role FROM users WHERE email=%s', (data.email.lower(),))
        user = cur.fetchone()
        if not user or not _password_ok(data.password, user['password_hash']):
            raise HTTPException(401, 'Invalid email or password.')
        return {'message': 'Login successful', 'name': user['full_name'], 'user_id': user['user_id'], 'role': user['role'], 'access_token': _token(user['user_id'], user['full_name'], user['role']), 'token_type': 'bearer'}
    finally:
        cur.close(); conn.close()

@app.post('/create-patient')
@app.post('/register-patient')
def create_patient(data: PatientData):
    conn = _db(); cur = conn.cursor()
    try:
        cur.execute('''INSERT INTO patients (first_name,last_name,dob,email,phone,address,gender,medical_conditions)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s)''',
                    (data.first_name, data.last_name, data.dob, data.email.lower(), data.phone, data.address, data.gender, data.medical_conditions))
        patient_id = cur.lastrowid
        if data.medical_conditions:
            cur.execute('INSERT INTO medical_history (patient_id,category,description) VALUES (%s,%s,%s)', (patient_id, 'Existing conditions', data.medical_conditions))
        conn.commit()
        return {'message': 'Patient created successfully', 'patient_id': patient_id}
    except mysql.connector.IntegrityError:
        conn.rollback(); raise HTTPException(409, 'A patient with this email already exists.')
    finally:
        cur.close(); conn.close()

@app.get('/patients')
def patients():
    conn = _db(); cur = conn.cursor(dictionary=True)
    try:
        cur.execute('SELECT patient_id,first_name,last_name,dob,email,phone,gender,address,medical_conditions,created_at FROM patients ORDER BY created_at DESC')
        return _dict_rows(cur)
    finally:
        cur.close(); conn.close()

@app.get('/patients/{patient_id}')
def patient_detail(patient_id: int):
    conn = _db(); cur = conn.cursor(dictionary=True)
    try:
        cur.execute('SELECT * FROM patients WHERE patient_id=%s', (patient_id,)); row = cur.fetchone()
        if not row: raise HTTPException(404, 'Patient not found')
        return row
    finally:
        cur.close(); conn.close()

@app.get('/patients/{patient_id}/history')
def get_medical_history(patient_id: int):
    conn = _db(); cur = conn.cursor(dictionary=True)
    try:
        cur.execute('SELECT patient_id FROM patients WHERE patient_id=%s', (patient_id,))
        if not cur.fetchone(): raise HTTPException(404, 'Patient not found')
        cur.execute('SELECT history_id,patient_id,recorded_by,record_date,category,description,notes FROM medical_history WHERE patient_id=%s ORDER BY record_date DESC', (patient_id,))
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@app.post('/patients/{patient_id}/history')
def add_medical_history(patient_id: int, data: HistoryData):
    conn = _db(); cur = conn.cursor()
    try:
        cur.execute('SELECT patient_id FROM patients WHERE patient_id=%s', (patient_id,))
        if not cur.fetchone(): raise HTTPException(404, 'Patient not found')
        cur.execute('INSERT INTO medical_history (patient_id,recorded_by,category,description,notes) VALUES (%s,%s,%s,%s,%s)',
                    (patient_id, data.recorded_by, data.category, data.description, data.notes))
        conn.commit(); return {'message': 'Medical history saved', 'history_id': cur.lastrowid}
    finally:
        cur.close(); conn.close()

@app.post('/public-book-appointment')
def public_book_appointment(data: PublicBooking):
    conn = _db(); cur = conn.cursor(dictionary=True)
    try:
        cur.execute('SELECT patient_id FROM patients WHERE email=%s', (data.email.lower(),)); patient = cur.fetchone()
        if not patient: raise HTTPException(404, 'Patient does not exist. Please register first.')
        cur.execute("SELECT user_id FROM users WHERE role='Doctor' ORDER BY user_id LIMIT 1"); doctor = cur.fetchone()
        if not doctor: raise HTTPException(409, 'No doctor account exists yet. Register a doctor first.')
        cur.execute('SELECT appointment_id FROM appointments WHERE doctor_id=%s AND appointment_time=%s AND status <> \'Cancelled\'', (doctor['user_id'], data.appointment_time))
        if cur.fetchone(): raise HTTPException(409, 'This appointment slot is already booked.')
        cur.execute('INSERT INTO appointments (patient_id,doctor_id,appointment_time,reason,status) VALUES (%s,%s,%s,%s,%s)', (patient['patient_id'], doctor['user_id'], data.appointment_time, data.reason, 'Pending'))
        conn.commit(); return {'message': 'Appointment booked successfully', 'appointment_id': cur.lastrowid}
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

@app.post('/add-appointment')
def add_appointment(patient_id: int = Form(...), doctor_id: int = Form(...), appt_date: date = Form(...), appt_time: str = Form(...), reason: str = Form('')):
    conn = _db(); cur = conn.cursor()
    try:
        cur.execute('SELECT user_id FROM users WHERE user_id=%s', (doctor_id,))
        if not cur.fetchone(): raise HTTPException(404, 'Doctor not found')
        when = datetime.combine(appt_date, datetime.strptime(appt_time, '%H:%M').time())
        cur.execute('SELECT appointment_id FROM appointments WHERE doctor_id=%s AND appointment_time=%s AND status <> \'Cancelled\'', (doctor_id, when))
        if cur.fetchone(): raise HTTPException(409, 'This appointment slot is already booked.')
        cur.execute('INSERT INTO appointments (patient_id,doctor_id,appointment_time,reason,status) VALUES (%s,%s,%s,%s,%s)', (patient_id, doctor_id, when, reason, 'Pending'))
        conn.commit(); return {'message': 'Appointment added', 'appointment_id': cur.lastrowid}
    except mysql.connector.IntegrityError:
        conn.rollback(); raise HTTPException(400, 'Invalid patient or doctor ID.')
    finally:
        cur.close(); conn.close()

@app.get('/get-appointments')
def get_appointments():
    conn = _db(); cur = conn.cursor(dictionary=True)
    try:
        cur.execute('''SELECT a.appointment_id,a.patient_id,a.doctor_id,a.appointment_time,a.reason,a.status,
                       p.first_name,p.last_name,p.email,p.phone
                       FROM appointments a JOIN patients p ON p.patient_id=a.patient_id
                       ORDER BY a.appointment_time DESC''')
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@app.get('/get-today-appointments')
def get_today_appointments():
    conn = _db(); cur = conn.cursor(dictionary=True)
    try:
        cur.execute('''SELECT a.appointment_id,TIME_FORMAT(a.appointment_time,'%H:%i') AS time,
                       a.reason,a.status,p.first_name,p.last_name,p.phone AS contact
                       FROM appointments a JOIN patients p ON p.patient_id=a.patient_id
                       WHERE DATE(a.appointment_time)=CURDATE() ORDER BY a.appointment_time''')
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@app.patch('/appointments/{appointment_id}/status')
def update_appointment_status(appointment_id: int, status: str = Form(...)):
    if status not in {'Pending','Confirmed','Completed','Cancelled'}: raise HTTPException(400, 'Invalid status')
    conn = _db(); cur = conn.cursor()
    try:
        cur.execute('UPDATE appointments SET status=%s WHERE appointment_id=%s', (status, appointment_id))
        if cur.rowcount == 0: raise HTTPException(404, 'Appointment not found')
        conn.commit(); return {'message': 'Appointment updated'}
    finally:
        cur.close(); conn.close()

@app.put('/appointments/{appointment_id}/reschedule')
def reschedule_appointment(appointment_id: int, data: RescheduleData):
    conn = _db(); cur = conn.cursor()
    try:
        cur.execute('SELECT doctor_id FROM appointments WHERE appointment_id=%s', (appointment_id,))
        row = cur.fetchone()
        if not row: raise HTTPException(404, 'Appointment not found')
        cur.execute("SELECT appointment_id FROM appointments WHERE doctor_id=%s AND appointment_time=%s AND status <> 'Cancelled' AND appointment_id<>%s", (row[0], data.appointment_time, appointment_id))
        if cur.fetchone(): raise HTTPException(409, 'The requested time slot is already booked.')
        cur.execute("UPDATE appointments SET appointment_time=%s,status='Pending' WHERE appointment_id=%s", (data.appointment_time, appointment_id))
        conn.commit(); return {'message': 'Appointment rescheduled'}
    finally:
        cur.close(); conn.close()

@app.post('/predict-lung-cancer')
async def predict_lung_cancer(file: UploadFile = File(...), patient_id: Optional[int] = Form(None)):
    if not file.content_type or not file.content_type.startswith('image/'): raise HTTPException(415, 'Upload a PNG or JPEG image.')
    content = await file.read()
    if len(content) > 10 * 1024 * 1024: raise HTTPException(413, 'Image must be 10 MB or smaller.')
    try:
        result = predict_bytes(content, explain=True)
    except FileNotFoundError as exc: raise HTTPException(503, str(exc))
    except Exception as exc: raise HTTPException(400, f'Unable to process image: {exc}')
    if patient_id is not None:
        conn = _db(); cur = conn.cursor()
        try:
            cur.execute('INSERT INTO scan_reports (patient_id,uploaded_filename,predicted_class,confidence) VALUES (%s,%s,%s,%s)', (patient_id, file.filename or 'scan', result['prediction'], result['confidence']))
            conn.commit(); result['report_id'] = cur.lastrowid
        finally: cur.close(); conn.close()
    return result

@app.post('/predict-lung-cancer/pdf')
async def prediction_pdf(file: UploadFile = File(...), patient_name: str = Form('Not provided'), patient_id: Optional[int] = Form(None)):
    content = await file.read()
    if len(content) > 10 * 1024 * 1024: raise HTTPException(413, 'Image must be 10 MB or smaller.')
    try: result = predict_bytes(content, explain=False)
    except Exception as exc: raise HTTPException(400, f'Unable to process image: {exc}')
    buffer = BytesIO(); pdf = canvas.Canvas(buffer, pagesize=A4); width, height = A4
    pdf.setTitle('MediCare AI Scan Report')
    pdf.setFont('Helvetica-Bold', 20); pdf.drawString(50, height-60, 'MediCare - AI Scan Report')
    pdf.setFont('Helvetica', 10); pdf.drawString(50, height-85, f'Generated: {datetime.now().strftime("%d %b %Y, %I:%M %p")}')
    pdf.line(50, height-100, width-50, height-100)
    y = height-140
    for label, value in [('Patient', patient_name), ('Image file', file.filename or 'Uploaded scan'), ('Model', result['model']), ('Predicted class', result['prediction'].replace('_',' ').title()), ('Model confidence', f"{result['confidence']:.2f}%")]:
        pdf.setFont('Helvetica-Bold', 11); pdf.drawString(55, y, label + ':')
        pdf.setFont('Helvetica', 11); pdf.drawString(190, y, str(value)[:75]); y -= 28
    y -= 10; pdf.setFont('Helvetica-Bold', 12); pdf.drawString(55, y, 'Class probabilities'); y -= 24
    for label, value in result['probabilities'].items():
        pdf.setFont('Helvetica', 10); pdf.drawString(70, y, f'{label.replace("_"," ").title()}: {value:.2f}%'); y -= 20
    y -= 20; pdf.setFont('Helvetica-Bold', 10); pdf.drawString(55, y, 'Important medical disclaimer')
    y -= 18; pdf.setFont('Helvetica', 9)
    for line in ['This report is generated by an educational machine-learning prototype.', 'It is not a medical diagnosis and must not be used to make treatment decisions.', 'All findings must be reviewed by a qualified healthcare professional.']:
        pdf.drawString(55, y, line); y -= 15
    pdf.save(); buffer.seek(0)
    return StreamingResponse(buffer, media_type='application/pdf', headers={'Content-Disposition': 'attachment; filename=medicare-scan-report.pdf'})

@app.get('/reports/{report_id}')
def report_record(report_id: int):
    conn = _db(); cur = conn.cursor(dictionary=True)
    try:
        cur.execute('SELECT * FROM scan_reports WHERE report_id=%s', (report_id,)); row = cur.fetchone()
        if not row: raise HTTPException(404, 'Report not found')
        return row
    finally: cur.close(); conn.close()
