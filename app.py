from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from pathlib import Path
from datetime import datetime
import sqlite3, os

app = Flask(__name__)
app.secret_key = os.environ.get('HOSPITAL_SECRET_KEY', 'change-this-demo-secret-before-deployment')
DB_PATH = Path(__file__).with_name('hospital_pro.db')

SCHEMA = '''
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
 password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','patient')),
 patient_id INTEGER, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS patients (
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, age INTEGER NOT NULL,
 gender TEXT NOT NULL, phone TEXT, email TEXT, address TEXT, allergies TEXT,
 medical_history TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS doctors (
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, department TEXT NOT NULL,
 specialization TEXT, phone TEXT, email TEXT, availability TEXT DEFAULT 'Available', consultation_fee REAL DEFAULT 500
);
CREATE TABLE IF NOT EXISTS appointments (
 id INTEGER PRIMARY KEY AUTOINCREMENT, patient_id INTEGER NOT NULL, doctor_id INTEGER NOT NULL,
 appointment_date TEXT NOT NULL, appointment_time TEXT NOT NULL, reason TEXT,
 status TEXT NOT NULL DEFAULT 'Scheduled', token_number INTEGER,
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE,
 FOREIGN KEY(doctor_id) REFERENCES doctors(id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS medical_records (
 id INTEGER PRIMARY KEY AUTOINCREMENT, patient_id INTEGER NOT NULL, doctor_id INTEGER NOT NULL,
 symptoms TEXT, notes TEXT, diagnosis TEXT, prescription TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE,
 FOREIGN KEY(doctor_id) REFERENCES doctors(id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS lab_orders (
 id INTEGER PRIMARY KEY AUTOINCREMENT, patient_id INTEGER NOT NULL, doctor_id INTEGER NOT NULL,
 test_name TEXT NOT NULL, order_date TEXT NOT NULL, result TEXT, status TEXT DEFAULT 'Pending', cost REAL DEFAULT 0,
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE,
 FOREIGN KEY(doctor_id) REFERENCES doctors(id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS medicines (
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, category TEXT, stock INTEGER NOT NULL DEFAULT 0,
 unit_price REAL NOT NULL DEFAULT 0, reorder_level INTEGER NOT NULL DEFAULT 10, expiry_date TEXT
);
CREATE TABLE IF NOT EXISTS bills (
 id INTEGER PRIMARY KEY AUTOINCREMENT, patient_id INTEGER NOT NULL, consultation REAL DEFAULT 0,
 lab REAL DEFAULT 0, pharmacy REAL DEFAULT 0, other_charges REAL DEFAULT 0, total REAL DEFAULT 0,
 status TEXT DEFAULT 'Pending', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS audit_logs (
 id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, action TEXT NOT NULL, entity TEXT,
 entity_id INTEGER, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS patient_messages (
 id INTEGER PRIMARY KEY AUTOINCREMENT, patient_id INTEGER NOT NULL, subject TEXT NOT NULL,
 message TEXT NOT NULL, reply TEXT, status TEXT NOT NULL DEFAULT 'Open',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, replied_at TEXT,
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE
);
'''

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA foreign_keys = ON')
    return con

def log_action(action, entity=None, entity_id=None):
    con = db()
    con.execute('INSERT INTO audit_logs(username,action,entity,entity_id) VALUES(?,?,?,?)',
                (session.get('username', 'system'), action, entity, entity_id))
    con.commit(); con.close()

def init_db():
    con = db(); con.executescript(SCHEMA)
    # Demo admin: change password after first login; intended for local coursework only.
    if not con.execute("SELECT id FROM users WHERE username='admin'").fetchone():
        con.execute('INSERT INTO users(username,password_hash,role) VALUES(?,?,?)',
                    ('admin', generate_password_hash('Admin@123'), 'admin'))
    doctors = [
      ('Dr. Anil Kumar','Cardiology','Cardiologist','9000000001','anil@hospital.demo','Available',700),
      ('Dr. Priya Sharma','General Medicine','Physician','9000000002','priya@hospital.demo','Available',500),
      ('Dr. Rahul Verma','Orthopedics','Orthopedic Specialist','9000000003','rahul@hospital.demo','Available',650),
      ('Dr. Sneha Rao','Pediatrics','Pediatrician','9000000004','sneha@hospital.demo','Available',600),
      ('Dr. Farah Khan','Dermatology','Dermatologist','9000000005','farah@hospital.demo','Available',600),
      ('Dr. Kiran Reddy','Neurology','Neurologist','9000000006','kiran@hospital.demo','Available',900),
      ('Dr. Meera Iyer','Gynecology','Gynecologist','9000000007','meera@hospital.demo','Available',750),
      ('Dr. Arjun Rao','ENT','ENT Specialist','9000000008','arjun@hospital.demo','Available',550),
      ('Dr. Kavitha Das','Ophthalmology','Ophthalmologist','9000000009','kavitha@hospital.demo','Available',550),
      ('Dr. Vivek Shah','Psychiatry','Psychiatrist','9000000010','vivek@hospital.demo','Available',800),
      ('Dr. Nikhil Bose','Pulmonology','Pulmonologist','9000000011','nikhil@hospital.demo','Available',700),
      ('Dr. Latha Menon','Endocrinology','Endocrinologist','9000000012','latha@hospital.demo','Available',850),
    ]
    if con.execute('SELECT COUNT(*) FROM doctors').fetchone()[0] == 0:
        con.executemany('INSERT INTO doctors(name,department,specialization,phone,email,availability,consultation_fee) VALUES(?,?,?,?,?,?,?)', doctors)
    if con.execute('SELECT COUNT(*) FROM medicines').fetchone()[0] == 0:
        con.executemany('INSERT INTO medicines(name,category,stock,unit_price,reorder_level,expiry_date) VALUES(?,?,?,?,?,?)', [
          ('Paracetamol 500mg','Pain relief',120,2.5,20,'2027-12-31'),('Cetirizine 10mg','Allergy',80,3,15,'2027-08-31'),
          ('ORS Sachet','Hydration',60,18,10,'2027-06-30'),('Amoxicillin 500mg','Antibiotic',45,8,10,'2027-04-30'),
          ('Antacid Tablets','Digestive',90,4,15,'2027-11-30')])
    con.commit(); con.close()

init_db()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get('user_id'):
            flash('Please log in to continue.', 'warning'); return redirect(url_for('login'))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if session.get('role') != 'admin': abort(403)
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def inject_globals():
    return {'current_user': session, 'year': datetime.now().year, 'today': datetime.now().date().isoformat()}

@app.route('/')
def index():
    if not session.get('user_id'): return redirect(url_for('login'))
    if session.get('role') == 'patient': return redirect(url_for('patient_portal'))
    return redirect(url_for('dashboard'))

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username','').strip()
        password = request.form.get('password','')
        con = db(); user = con.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone(); con.close()
        if user and check_password_hash(user['password_hash'], password):
            session.clear(); session.update(user_id=user['id'], username=user['username'], role=user['role'], patient_id=user['patient_id'])
            log_action('login')
            return redirect(url_for('dashboard' if user['role']=='admin' else 'patient_portal'))
        flash('Incorrect username or password.', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        name=request.form.get('name','').strip(); username=request.form.get('username','').strip()
        password=request.form.get('password',''); age=request.form.get('age',''); gender=request.form.get('gender','')
        if not all([name,username,password,age,gender]):
            flash('Please fill in all required fields.', 'danger'); return redirect(url_for('register'))
        if len(password) < 8:
            flash('Password must be at least 8 characters.', 'danger'); return redirect(url_for('register'))
        con=db()
        try:
            cur=con.execute('INSERT INTO patients(name,age,gender,phone,email,address,allergies,medical_history) VALUES(?,?,?,?,?,?,?,?)',
              (name,int(age),gender,request.form.get('phone','').strip(),request.form.get('email','').strip(),request.form.get('address','').strip(),'',''))
            pid=cur.lastrowid
            con.execute('INSERT INTO users(username,password_hash,role,patient_id) VALUES(?,?,?,?)', (username,generate_password_hash(password),'patient',pid))
            con.commit()
            flash('Patient account created. You can now log in.', 'success'); return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            con.rollback(); flash('That username is already taken.', 'danger')
        finally: con.close()
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    log_action('logout'); session.clear(); flash('You have been logged out.', 'success'); return redirect(url_for('login'))

@app.route('/dashboard')
@admin_required
def dashboard():
    con=db()
    stats={
      'patients':con.execute('SELECT COUNT(*) FROM patients').fetchone()[0],
      'doctors':con.execute('SELECT COUNT(*) FROM doctors').fetchone()[0],
      'appointments':con.execute("SELECT COUNT(*) FROM appointments WHERE appointment_date=date('now','localtime')").fetchone()[0],
      'pending_labs':con.execute("SELECT COUNT(*) FROM lab_orders WHERE status='Pending'").fetchone()[0],
      'revenue':con.execute("SELECT COALESCE(SUM(total),0) FROM bills WHERE status='Paid'").fetchone()[0],
      'low_stock':con.execute('SELECT COUNT(*) FROM medicines WHERE stock <= reorder_level').fetchone()[0]
    }
    recent=con.execute('''SELECT a.*,p.name patient_name,d.name doctor_name FROM appointments a JOIN patients p ON p.id=a.patient_id JOIN doctors d ON d.id=a.doctor_id ORDER BY a.id DESC LIMIT 7''').fetchall()
    con.close(); return render_template('dashboard.html',stats=stats,recent=recent)

@app.route('/patient-portal')
@login_required
def patient_portal():
    if session.get('role')!='patient': return redirect(url_for('dashboard'))
    con=db(); pid=session['patient_id']
    patient=con.execute('SELECT * FROM patients WHERE id=?',(pid,)).fetchone()
    appointments=con.execute('SELECT a.*,d.name doctor_name,d.department FROM appointments a JOIN doctors d ON d.id=a.doctor_id WHERE a.patient_id=? ORDER BY a.appointment_date DESC,a.appointment_time DESC',(pid,)).fetchall()
    records=con.execute('SELECT r.*,d.name doctor_name FROM medical_records r JOIN doctors d ON d.id=r.doctor_id WHERE r.patient_id=? ORDER BY r.id DESC',(pid,)).fetchall()
    bills=con.execute('SELECT * FROM bills WHERE patient_id=? ORDER BY id DESC',(pid,)).fetchall()
    labs=con.execute('SELECT l.*,d.name doctor_name FROM lab_orders l JOIN doctors d ON d.id=l.doctor_id WHERE l.patient_id=? ORDER BY l.id DESC',(pid,)).fetchall()
    messages=con.execute('SELECT * FROM patient_messages WHERE patient_id=? ORDER BY id DESC',(pid,)).fetchall()
    doctors=con.execute("SELECT * FROM doctors WHERE availability='Available' ORDER BY department,name").fetchall()
    notifications=[]
    upcoming=con.execute("SELECT appointment_date,appointment_time, status FROM appointments WHERE patient_id=? AND appointment_date>=date('now','localtime') AND status!='Cancelled' ORDER BY appointment_date,appointment_time LIMIT 3",(pid,)).fetchall()
    for a in upcoming: notifications.append({'title':'Upcoming appointment','detail':f"{a['appointment_date']} at {a['appointment_time']} · {a['status']}",'kind':'appointment'})
    for l in labs:
        if l['status']=='Completed': notifications.append({'title':'Lab result available','detail':f"{l['test_name']} · {l['order_date']}",'kind':'lab'})
    for m in messages:
        if m['reply']: notifications.append({'title':'Care team replied','detail':m['subject'],'kind':'message'})
    con.close(); return render_template('patient_portal.html',patient=patient,appointments=appointments,records=records,bills=bills,doctors=doctors,labs=labs,messages=messages,notifications=notifications[:5])

@app.route('/patient/book', methods=['POST'])
@login_required
def patient_book():
    if session.get('role')!='patient': abort(403)
    pid=session['patient_id']; did=request.form.get('doctor_id'); date=request.form.get('appointment_date'); time=request.form.get('appointment_time')
    if not all([did,date,time]): flash('Choose a doctor, date and time.', 'danger'); return redirect(url_for('patient_portal'))
    try:
        if datetime.strptime(date, '%Y-%m-%d').date() < datetime.now().date():
            flash('Choose today or a future date for your appointment.', 'danger'); return redirect(url_for('patient_portal'))
    except ValueError:
        flash('Please choose a valid appointment date.', 'danger'); return redirect(url_for('patient_portal'))
    con=db()
    conflict=con.execute("SELECT id FROM appointments WHERE doctor_id=? AND appointment_date=? AND appointment_time=? AND status='Scheduled'",(did,date,time)).fetchone()
    if conflict: con.close(); flash('That doctor already has a booking at this time.', 'danger'); return redirect(url_for('patient_portal'))
    token=con.execute('SELECT COALESCE(MAX(token_number),0)+1 FROM appointments WHERE appointment_date=?',(date,)).fetchone()[0]
    con.execute('INSERT INTO appointments(patient_id,doctor_id,appointment_date,appointment_time,reason,token_number) VALUES(?,?,?,?,?,?)',
      (pid,did,date,time,request.form.get('reason','').strip(),token)); con.commit(); con.close()
    log_action('patient booked appointment','appointments'); flash(f'Appointment booked. Your token number is {token}.','success')
    return redirect(url_for('patient_portal'))


@app.route('/patient/messages', methods=['POST'])
@login_required
def patient_message():
    if session.get('role') != 'patient': abort(403)
    subject=request.form.get('subject','').strip()
    message=request.form.get('message','').strip()
    if not subject or not message:
        flash('Add a subject and message before sending.', 'danger')
        return redirect(url_for('patient_portal') + '#messages')
    if len(subject)>120 or len(message)>2000:
        flash('Subject must be under 120 characters and message under 2,000 characters.', 'danger')
        return redirect(url_for('patient_portal') + '#messages')
    con=db(); cur=con.execute('INSERT INTO patient_messages(patient_id,subject,message) VALUES(?,?,?)',(session['patient_id'],subject,message)); con.commit(); con.close()
    log_action('patient sent message','patient_messages',cur.lastrowid)
    flash('Message sent to the care team.', 'success')
    return redirect(url_for('patient_portal') + '#messages')

@app.route('/care-team/messages', methods=['GET','POST'])
@admin_required
def care_team_messages():
    con=db()
    if request.method=='POST':
        message_id=request.form.get('message_id','')
        reply=request.form.get('reply','').strip()
        if not reply:
            flash('Write a reply before sending.', 'danger')
        else:
            con.execute("UPDATE patient_messages SET reply=?,status='Replied',replied_at=CURRENT_TIMESTAMP WHERE id=?",(reply,message_id))
            con.commit(); log_action('replied to patient message','patient_messages',int(message_id)); flash('Reply sent to the patient portal.', 'success')
        con.close(); return redirect(url_for('care_team_messages'))
    messages=con.execute("SELECT m.*,p.name patient_name,p.id patient_number FROM patient_messages m JOIN patients p ON p.id=m.patient_id ORDER BY CASE WHEN m.status='Open' THEN 0 ELSE 1 END,m.id DESC").fetchall()
    con.close(); return render_template('care_team_messages.html',messages=messages)

# Generic CRUD configuration for admin-maintained tabs. Every list supports create, edit and delete.
MODULES = {
 'patients': {'title':'Patients','table':'patients','fields':[
  ('name','Full name','text',True),('age','Age','number',True),('gender','Gender','select:Male|Female|Other',True),('phone','Phone','text',False),('email','Email','email',False),('address','Address','textarea',False),('allergies','Allergies','textarea',False),('medical_history','Medical history','textarea',False)], 'columns':['id','name','age','gender','phone','email']},
 'doctors': {'title':'Doctors','table':'doctors','fields':[
  ('name','Doctor name','text',True),('department','Department','text',True),('specialization','Specialization','text',False),('phone','Phone','text',False),('email','Email','email',False),('availability','Availability','select:Available|Unavailable|On Leave',True),('consultation_fee','Consultation fee (₹)','number',True)], 'columns':['id','name','department','specialization','phone','availability','consultation_fee']},
 'appointments': {'title':'Appointments','table':'appointments','fields':[
  ('patient_id','Patient','ref:patients',True),('doctor_id','Doctor','ref:doctors',True),('appointment_date','Date','date',True),('appointment_time','Time','time',True),('reason','Reason','textarea',False),('status','Status','select:Scheduled|Checked-in|Completed|Cancelled',True),('token_number','Token number','number',False)], 'columns':['id','patient_id','doctor_id','appointment_date','appointment_time','reason','status','token_number']},
 'records': {'title':'Medical Records','table':'medical_records','fields':[
  ('patient_id','Patient','ref:patients',True),('doctor_id','Doctor','ref:doctors',True),('symptoms','Symptoms','textarea',False),('notes','Consultation notes','textarea',False),('diagnosis','Diagnosis','textarea',False),('prescription','Prescription','textarea',False)], 'columns':['id','patient_id','doctor_id','symptoms','diagnosis','prescription','created_at']},
 'labs': {'title':'Lab Orders','table':'lab_orders','fields':[
  ('patient_id','Patient','ref:patients',True),('doctor_id','Ordering doctor','ref:doctors',True),('test_name','Test name','text',True),('order_date','Order date','date',True),('result','Result / notes','textarea',False),('status','Status','select:Pending|Sample Collected|Processing|Completed|Cancelled',True),('cost','Cost (₹)','number',True)], 'columns':['id','patient_id','doctor_id','test_name','order_date','result','status','cost']},
 'pharmacy': {'title':'Pharmacy Inventory','table':'medicines','fields':[
  ('name','Medicine name','text',True),('category','Category','text',False),('stock','Stock quantity','number',True),('unit_price','Unit price (₹)','number',True),('reorder_level','Reorder level','number',True),('expiry_date','Expiry date','date',False)], 'columns':['id','name','category','stock','unit_price','reorder_level','expiry_date']},
 'billing': {'title':'Billing','table':'bills','fields':[
  ('patient_id','Patient','ref:patients',True),('consultation','Consultation (₹)','number',True),('lab','Lab charges (₹)','number',True),('pharmacy','Pharmacy charges (₹)','number',True),('other_charges','Other charges (₹)','number',True),('status','Payment status','select:Pending|Paid|Insurance',True)], 'columns':['id','patient_id','consultation','lab','pharmacy','other_charges','total','status','created_at']}
}

DISPLAY_NAMES={'patient_id':'Patient','doctor_id':'Doctor','created_at':'Created at','appointment_date':'Date','appointment_time':'Time','unit_price':'Unit price','reorder_level':'Reorder level','other_charges':'Other charges','token_number':'Token'}

def enrich_rows(con, module, rows):
    result=[]
    for row in rows:
        item=dict(row)
        if module in ('appointments','records','labs'):
            p=con.execute('SELECT name FROM patients WHERE id=?',(item.get('patient_id'),)).fetchone(); item['patient_id']=f"{item.get('patient_id')} — {p['name'] if p else 'Unknown'}"
            d=con.execute('SELECT name FROM doctors WHERE id=?',(item.get('doctor_id'),)).fetchone(); item['doctor_id']=f"{item.get('doctor_id')} — {d['name'] if d else 'Unknown'}"
        elif module=='billing':
            p=con.execute('SELECT name FROM patients WHERE id=?',(item.get('patient_id'),)).fetchone(); item['patient_id']=f"{item.get('patient_id')} — {p['name'] if p else 'Unknown'}"
        result.append(item)
    return result

@app.route('/manage/<module>')
@admin_required
def manage_list(module):
    if module not in MODULES: abort(404)
    cfg=MODULES[module]; con=db(); rows=con.execute(f"SELECT * FROM {cfg['table']} ORDER BY id DESC").fetchall()
    rows=enrich_rows(con,module,rows); con.close()
    return render_template('module_list.html',module=module,cfg=cfg,rows=rows,display_names=DISPLAY_NAMES)

@app.route('/manage/<module>/new', methods=['GET','POST'])
@app.route('/manage/<module>/<int:item_id>/edit', methods=['GET','POST'])
@admin_required
def manage_form(module,item_id=None):
    if module not in MODULES: abort(404)
    cfg=MODULES[module]; con=db(); existing=con.execute(f"SELECT * FROM {cfg['table']} WHERE id=?",(item_id,)).fetchone() if item_id else None
    if item_id and not existing: con.close(); abort(404)
    if request.method=='POST':
        vals=[]; names=[]
        for key,label,typ,required in cfg['fields']:
            val=request.form.get(key,'').strip()
            if required and not val:
                flash(f'{label} is required.','danger'); con.close(); return redirect(request.url)
            if typ=='number' and val:
                try: val=float(val) if key in ('consultation_fee','unit_price','cost','consultation','lab','pharmacy','other_charges') else int(val)
                except ValueError: flash(f'{label} must be numeric.','danger'); con.close(); return redirect(request.url)
            if typ.startswith('ref:') and val:
                ref_table=typ.split(':',1)[1]
                if not con.execute(f'SELECT id FROM {ref_table} WHERE id=?',(val,)).fetchone(): flash(f'Invalid {label}.','danger'); con.close(); return redirect(request.url)
            names.append(key); vals.append(val or None)
        if module=='appointments':
            conflict=con.execute("SELECT id FROM appointments WHERE doctor_id=? AND appointment_date=? AND appointment_time=? AND status='Scheduled' AND id!=COALESCE(?,0)",(request.form.get('doctor_id'),request.form.get('appointment_date'),request.form.get('appointment_time'),item_id)).fetchone()
            if conflict: con.close(); flash('Doctor already has a scheduled appointment at that date and time.','danger'); return redirect(request.url)
        if item_id:
            assignments=','.join(f'{n}=?' for n in names)
            con.execute(f"UPDATE {cfg['table']} SET {assignments} WHERE id=?",(*vals,item_id)); action='updated'
        else:
            if module=='patients': names.append('created_at'); vals.append(datetime.now().isoformat(timespec='seconds'))
            if module=='records': names.append('created_at'); vals.append(datetime.now().isoformat(timespec='seconds'))
            if module=='billing':
                vals.append(sum(float(request.form.get(k) or 0) for k in ('consultation','lab','pharmacy','other_charges'))); names.append('total')
                names.append('created_at'); vals.append(datetime.now().isoformat(timespec='seconds'))
            if module=='appointments' and not request.form.get('token_number'):
                names.append('token_number'); vals.append(con.execute('SELECT COALESCE(MAX(token_number),0)+1 FROM appointments WHERE appointment_date=?',(request.form.get('appointment_date'),)).fetchone()[0])
            if module=='labs' and not request.form.get('order_date'): names.append('order_date'); vals.append(datetime.now().date().isoformat())
            if module=='billing':
                # total was added after all line items
                pass
            placeholders=','.join('?' for _ in names)
            cur=con.execute(f"INSERT INTO {cfg['table']} ({','.join(names)}) VALUES ({placeholders})",vals); item_id=cur.lastrowid; action='created'
        if module=='billing' and action=='updated':
            con.execute('UPDATE bills SET total=consultation+lab+pharmacy+other_charges WHERE id=?',(item_id,))
        con.commit(); con.close(); log_action(action,module,item_id); flash(f"{cfg['title']} entry {action} successfully.",'success')
        return redirect(url_for('manage_list',module=module))
    choices={}
    for key,label,typ,required in cfg['fields']:
        if typ.startswith('ref:'):
            table=typ.split(':',1)[1]; choices[key]=con.execute(f'SELECT id,name FROM {table} ORDER BY name').fetchall()
    con.close(); return render_template('module_form.html',module=module,cfg=cfg,existing=existing,choices=choices)

@app.route('/manage/<module>/<int:item_id>/delete',methods=['POST'])
@admin_required
def manage_delete(module,item_id):
    if module not in MODULES: abort(404)
    cfg=MODULES[module]; con=db()
    try:
        con.execute(f"DELETE FROM {cfg['table']} WHERE id=?",(item_id,)); con.commit(); log_action('deleted',module,item_id); flash(f"{cfg['title']} entry deleted.",'success')
    except sqlite3.IntegrityError:
        con.rollback(); flash('This entry is linked to other records and cannot be deleted. Cancel or remove linked records first.','danger')
    finally: con.close()
    return redirect(url_for('manage_list',module=module))

@app.route('/ai-assistant', methods=['GET','POST'])
@login_required
def ai_assistant():
    result=None; symptoms=request.form.get('symptoms','') if request.method=='POST' else ''
    if request.method=='POST':
        s=symptoms.lower(); flags=[]; department='General Medicine'
        if any(x in s for x in ['chest pain','difficulty breathing','shortness of breath','unconscious','severe bleeding','stroke']):
            flags.append('Potential emergency warning: seek urgent emergency medical care now or contact local emergency services. Do not rely on this demo tool.'); department='Emergency'
        else:
            if any(x in s for x in ['fever','cough','sore throat','cold']): department='General Medicine'; flags.append('A general medicine clinician may be an appropriate starting point.')
            if any(x in s for x in ['joint pain','bone pain','back pain','knee']): department='Orthopedics'; flags.append('Consider discussing musculoskeletal symptoms with a clinician.')
            if any(x in s for x in ['rash','itching','acne']): department='Dermatology'; flags.append('A dermatology consultation may be useful.')
            if any(x in s for x in ['headache','migraine','numbness']): department='Neurology'; flags.append('Discuss these symptoms with a qualified clinician; urgent or sudden symptoms need emergency care.')
            if not flags: flags.append('No simple demo rule matched. A qualified clinician should assess your symptoms.')
        con=db(); doctors=con.execute('SELECT name,department FROM doctors WHERE department=? AND availability=\'Available\' ORDER BY name',(department,)).fetchall(); con.close()
        result={'flags':flags,'department':department,'doctors':doctors}
        log_action('used symptom assistant','ai_assistant')
    return render_template('ai_assistant.html',result=result,symptoms=symptoms)

@app.route('/reports')
@admin_required
def reports():
    con=db(); logs=con.execute('SELECT * FROM audit_logs ORDER BY id DESC LIMIT 100').fetchall()
    departments=con.execute('SELECT department,COUNT(*) total FROM doctors GROUP BY department ORDER BY total DESC').fetchall()
    con.close(); return render_template('reports.html',logs=logs,departments=departments)

@app.errorhandler(403)
def forbidden(_): return render_template('error.html',code=403,message='You do not have permission to access this page.'),403
@app.errorhandler(404)
def not_found(_): return render_template('error.html',code=404,message='The page or record was not found.'),404

if __name__=='__main__':
    import threading, webbrowser
    threading.Timer(1.0, lambda: webbrowser.open('http://127.0.0.1:5000')).start()
    app.run(host='127.0.0.1',port=5000,debug=False)
