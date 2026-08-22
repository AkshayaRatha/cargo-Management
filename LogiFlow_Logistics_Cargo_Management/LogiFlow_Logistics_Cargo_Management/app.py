from flask import Flask,render_template,request,redirect,url_for,session,flash
from werkzeug.security import generate_password_hash,check_password_hash
import sqlite3,random,string
app=Flask(__name__); app.secret_key="logiflow_secure_2026"; DB="logiflow.db"

def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c

def tracking():
    return "LF"+''.join(random.choices(string.ascii_uppercase+string.digits,k=8))

def init():
    c=db()
    c.execute("""CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT,email TEXT UNIQUE,password TEXT,role TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS vehicles(id INTEGER PRIMARY KEY AUTOINCREMENT,number TEXT UNIQUE,type TEXT,capacity TEXT,driver TEXT,status TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS shipments(id INTEGER PRIMARY KEY AUTOINCREMENT,tracking TEXT UNIQUE,sender TEXT,receiver TEXT,origin TEXT,destination TEXT,weight TEXT,service TEXT,status TEXT,progress INTEGER,vehicle_id INTEGER,driver_id INTEGER,created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("""CREATE TABLE IF NOT EXISTS routes(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT,origin TEXT,destination TEXT,distance TEXT,eta TEXT,status TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS invoices(id INTEGER PRIMARY KEY AUTOINCREMENT,shipment_id INTEGER,amount REAL,status TEXT DEFAULT 'Unpaid')""")
    admin=c.execute("SELECT id FROM users WHERE email='admin@logiflow.com'").fetchone()
    if not admin:
        c.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",("System Admin","admin@logiflow.com",generate_password_hash("admin123"),"admin"))
        c.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",("Arun Kumar","driver@logiflow.com",generate_password_hash("driver123"),"driver"))
    if c.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0]==0:
        c.executemany("INSERT INTO vehicles(number,type,capacity,driver,status) VALUES(?,?,?,?,?)",[
        ("TN-38-AF-1204","Container Truck","15 Tons","Arun Kumar","Available"),("KA-01-MK-8842","Cargo Van","3 Tons","Unassigned","On Route"),("MH-12-XP-3321","Refrigerated Truck","10 Tons","Unassigned","Maintenance")])
        c.executemany("INSERT INTO routes(name,origin,destination,distance,eta,status) VALUES(?,?,?,?,?,?)",[
        ("South Express","Chennai","Bangalore","346 km","6 hrs","Active"),("Western Link","Mumbai","Pune","148 km","3 hrs","Active"),("Tamil Route","Coimbatore","Chennai","510 km","9 hrs","Planned")])
        samples=[("LF8K2P9XQ","Raj Enterprises","BlueTech Pvt Ltd","Chennai","Bangalore","120 kg","Express","In Transit",62,2,2),
                 ("LFM4Z7N1B","Green Farms","FreshCart","Coimbatore","Mumbai","450 kg","Standard","Delivered",100,1,2),
                 ("LFA9R3T6C","Nova Electronics","Smart Hub","Hyderabad","Pune","80 kg","Priority","Picked Up",30,2,2)]
        c.executemany("""INSERT INTO shipments(
tracking,
sender,
receiver,
origin,
destination,
weight,
service,
status,
progress,
vehicle_id,
driver_id
)
VALUES(?,?,?,?,?,?,?,?,?,?,?)""", samples)
        for i in range(1,4): c.execute("INSERT INTO invoices(shipment_id,amount,status) VALUES(?,?,?)",(i,[2450,6800,1900][i-1],["Paid","Paid","Unpaid"][i-1]))
    c.commit(); c.close()

@app.route("/")
def home(): return redirect(url_for("dashboard")) if "uid" in session else render_template("index.html")

@app.route("/register",methods=["GET","POST"])
def register():
    if request.method=="POST":
        try:
            c=db(); c.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",(request.form["name"],request.form["email"],generate_password_hash(request.form["password"]),request.form["role"])); c.commit(); c.close()
            flash("Account created. Please login.","success"); return redirect(url_for("login"))
        except sqlite3.IntegrityError: flash("Email already exists.","error")
    return render_template("register.html")

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        c=db(); u=c.execute("SELECT * FROM users WHERE email=?",(request.form["email"],)).fetchone(); c.close()
        if u and check_password_hash(u["password"],request.form["password"]):
            session["uid"]=u["id"];session["name"]=u["name"];session["role"]=u["role"];return redirect(url_for("dashboard"))
        flash("Invalid email or password.","error")
    return render_template("login.html")

@app.route("/logout")
def logout(): session.clear(); return redirect(url_for("home"))

@app.route("/dashboard")
def dashboard():
    if "uid" not in session:return redirect(url_for("login"))
    c=db()
    if session["role"]=="customer":
        shipments=c.execute("SELECT * FROM shipments WHERE sender=? ORDER BY id DESC",(session["name"],)).fetchall()
        c.close(); return render_template("customer_dashboard.html",shipments=shipments)
    if session["role"]=="driver":
        shipments=c.execute("SELECT * FROM shipments WHERE driver_id=? ORDER BY id DESC",(session["uid"],)).fetchall()
        c.close(); return render_template("driver_dashboard.html",shipments=shipments)
    stats={"shipments":c.execute("SELECT COUNT(*) FROM shipments").fetchone()[0],"transit":c.execute("SELECT COUNT(*) FROM shipments WHERE status='In Transit'").fetchone()[0],"vehicles":c.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0],"revenue":c.execute("SELECT COALESCE(SUM(amount),0) FROM invoices WHERE status='Paid'").fetchone()[0]}
    recent=c.execute("SELECT * FROM shipments ORDER BY id DESC LIMIT 6").fetchall(); c.close()
    return render_template("admin_dashboard.html",stats=stats,recent=recent)

@app.route("/book",methods=["GET","POST"])
def book():
    if "uid" not in session:return redirect(url_for("login"))
    if request.method=="POST":
        t=tracking(); c=db()
        c.execute("""INSERT INTO shipments(tracking,sender,receiver,origin,destination,weight,service,status,progress)
        VALUES(?,?,?,?,?,?,?,?,?)""",(t,session["name"],request.form["receiver"],request.form["origin"],request.form["destination"],request.form["weight"],request.form["service"],"Booked",10))
        sid=c.execute("SELECT id FROM shipments WHERE tracking=?",(t,)).fetchone()["id"]
        amount=max(500,float(request.form["weight"].split()[0] if request.form["weight"].split()[0].replace('.','',1).isdigit() else 100)*18)
        c.execute("INSERT INTO invoices(shipment_id,amount) VALUES(?,?)",(sid,amount));c.commit();c.close()
        flash(f"Shipment booked successfully! Tracking ID: {t}","success");return redirect(url_for("my_shipments"))
    return render_template("book.html")

@app.route("/shipments")
def my_shipments():
    if "uid" not in session:return redirect(url_for("login"))
    c=db()
    rows=c.execute("SELECT * FROM shipments WHERE sender=? ORDER BY id DESC",(session["name"],)).fetchall() if session["role"]=="customer" else c.execute("SELECT * FROM shipments ORDER BY id DESC").fetchall()
    c.close();return render_template("shipments.html",shipments=rows)

@app.route("/track",methods=["GET","POST"])
def track():
    result=None
    q=request.values.get("tracking","").strip().upper()
    if q:
        c=db();result=c.execute("SELECT * FROM shipments WHERE tracking=?",(q,)).fetchone();c.close()
        if not result: flash("Tracking ID not found.","error")
    return render_template("track.html",shipment=result,tracking=q)

@app.route("/driver/update/<int:sid>",methods=["POST"])
def update_delivery(sid):
    if "uid" not in session or session["role"]!="driver":return redirect(url_for("login"))
    status=request.form["status"]; progress=int(request.form["progress"])
    c=db();c.execute("UPDATE shipments SET status=?,progress=? WHERE id=? AND driver_id=?",(status,progress,sid,session["uid"]));c.commit();c.close()
    flash("Delivery status updated.","success");return redirect(url_for("dashboard"))

@app.route("/vehicles")
def vehicles():
    if "uid" not in session:return redirect(url_for("login"))
    c=db(); rows=c.execute("SELECT * FROM vehicles").fetchall();c.close();return render_template("vehicles.html",vehicles=rows)

@app.route("/vehicles/add",methods=["POST"])
def add_vehicle():
    if session.get("role")!="admin":return redirect(url_for("dashboard"))
    c=db();c.execute("INSERT INTO vehicles(number,type,capacity,driver,status) VALUES(?,?,?,?,?)",(request.form["number"],request.form["type"],request.form["capacity"],request.form["driver"],request.form["status"]));c.commit();c.close();flash("Vehicle added successfully.","success");return redirect(url_for("vehicles"))

@app.route("/routes")
def routes():
    c=db(); rows=c.execute("SELECT * FROM routes").fetchall();c.close();return render_template("routes.html",routes=rows)

@app.route("/invoices")
def invoices():
    if "uid" not in session:return redirect(url_for("login"))
    c=db(); rows=c.execute("""SELECT invoices.*,shipments.tracking,shipments.receiver,shipments.destination FROM invoices JOIN shipments ON invoices.shipment_id=shipments.id ORDER BY invoices.id DESC""").fetchall();c.close()
    return render_template("invoices.html",invoices=rows)

@app.route("/pay/<int:iid>")
def pay(iid):
    c=db();c.execute("UPDATE invoices SET status='Paid' WHERE id=?",(iid,));c.commit();c.close();flash("Invoice payment recorded successfully.","success");return redirect(url_for("invoices"))

if __name__=="__main__": init();app.run(debug=True)
