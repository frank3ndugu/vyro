from flask import Flask, request, redirect, session, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from datetime import datetime, timedelta
from functools import wraps
import html

app = Flask(__name__)
app.secret_key = "replace-this-with-a-long-random-secret"
DB = "vyro.db"
TRIAL_DAYS = 30


def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    return db


def setup():
    db = connect()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        bio TEXT DEFAULT '',
        trial_started TEXT
    );
    CREATE TABLE IF NOT EXISTS posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        content TEXT NOT NULL,
        created TEXT
    );
    CREATE TABLE IF NOT EXISTS likes (
        user_id INTEGER,
        post_id INTEGER,
        UNIQUE(user_id, post_id)
    );
    CREATE TABLE IF NOT EXISTS comments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        post_id INTEGER,
        user_id INTEGER,
        content TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        content TEXT NOT NULL,
        created TEXT
    );
    CREATE TABLE IF NOT EXISTS progress (
        user_id INTEGER,
        lesson TEXT,
        UNIQUE(user_id, lesson)
    );
    """)
    columns = [row["name"] for row in db.execute(
        "PRAGMA table_info(users)"
    ).fetchall()]

    if "trial_started" not in columns:
        db.execute("ALTER TABLE users ADD COLUMN trial_started TEXT")

    db.commit()
    db.close()


setup()


def esc(value):
    return html.escape(str(value if value is not None else ""))


# ---------------- COURSES ----------------

courses = [
    {
        "category": "Technology",
        "name": "Cybersecurity Foundations",
        "description": "Learn how to protect devices, accounts and information.",
        "lessons": [
            ("What is cybersecurity?",
             "Cybersecurity protects devices, networks and information. Ethical security work always requires permission."),
            ("Passwords and account safety",
             "Use long, unique passwords and multi-factor authentication."),
            ("Phishing and scams",
             "Check senders, links and unexpected requests carefully."),
            ("Safe network basics",
             "Learn about routers, firewalls and encryption. Only test networks you own or have permission to assess.")
        ]
    },
    {
        "category": "Technology",
        "name": "Python Programming",
        "description": "Start coding and build useful programs with Python.",
        "lessons": [
            ("Meet Python", "Python is used to build websites, automation and applications."),
            ("Variables and data types", "Variables store strings, numbers and other values."),
            ("Conditions and loops", "Conditions make decisions. Loops repeat instructions."),
            ("Functions", "Functions are reusable blocks of code."),
            ("Lists and dictionaries", "Lists store ordered items. Dictionaries store key-value pairs.")
        ]
    },
    {
        "category": "Technology",
        "name": "Web Development",
        "description": "Build websites with HTML, CSS and JavaScript.",
        "lessons": [
            ("How the web works", "Browsers request information from servers."),
            ("HTML structure", "HTML gives web pages their structure."),
            ("CSS styling", "CSS controls colours, spacing and layout."),
            ("JavaScript basics", "JavaScript adds interactive behaviour to websites.")
        ]
    },
    {
        "category": "Technology",
        "name": "Networking Essentials",
        "description": "Understand how devices communicate.",
        "lessons": [
            ("What is a network?", "Networks connect devices so they can communicate."),
            ("IP addresses", "IP addresses help identify devices on networks."),
            ("Routers and switches", "Routers connect networks. Switches connect devices locally."),
            ("DNS explained", "DNS helps translate website names into IP addresses.")
        ]
    },
    {
        "category": "Technology",
        "name": "Artificial Intelligence",
        "description": "Explore AI, machine learning and responsible use.",
        "lessons": [
            ("What is AI?", "AI systems perform tasks involving reasoning and pattern recognition."),
            ("Machine learning", "Machine learning finds patterns from examples."),
            ("Data and bias", "Unbalanced data can produce unfair results."),
            ("Responsible AI", "Check important outputs and protect private information.")
        ]
    },
    {
        "category": "Technology",
        "name": "App Development",
        "description": "Plan and prototype useful applications.",
        "lessons": [
            ("Plan an app idea", "Describe the problem and the people your app will help."),
            ("User interface basics", "Good interfaces use clear text and predictable navigation."),
            ("App logic", "Break features into small steps."),
            ("Testing", "Test your app and improve it based on feedback.")
        ]
    },
    {
        "category": "Creative",
        "name": "Graphic Design",
        "description": "Learn visual communication and design principles.",
        "lessons": [
            ("Design fundamentals", "Contrast, alignment and repetition improve designs."),
            ("Colour theory", "Choose colours that support readability."),
            ("Typography", "Use consistent fonts and heading styles."),
            ("Create a poster", "Choose one message and make it the visual focus.")
        ]
    },
    {
        "category": "Creative",
        "name": "UI/UX Design",
        "description": "Design digital products that are easy to use.",
        "lessons": [
            ("UI versus UX", "UI is the interface. UX is the overall experience."),
            ("Understand users", "Find out what users need."),
            ("Wireframes", "Wireframes plan a page before visual styling."),
            ("Prototype and test", "Create a model and test whether people can use it.")
        ]
    },
    {
        "category": "Creative",
        "name": "Video Editing",
        "description": "Learn the foundations of video production.",
        "lessons": [
            ("Plan a video", "Start with a purpose and simple outline."),
            ("Timeline basics", "A timeline arranges video and audio."),
            ("Sound and captions", "Clear sound and captions improve accessibility."),
            ("Exporting", "Choose an export format for your audience.")
        ]
    },
    {
        "category": "Creative",
        "name": "Animation",
        "description": "Explore motion and animation principles.",
        "lessons": [
            ("What is animation?", "Animation creates the impression of movement."),
            ("Timing and spacing", "Timing controls duration and spacing controls movement."),
            ("Keyframes", "Keyframes mark important moments in an animation."),
            ("Plan an animation", "Use a storyboard to plan the sequence.")
        ]
    },
    {
        "category": "Business",
        "name": "Entrepreneurship",
        "description": "Turn useful ideas into business plans.",
        "lessons": [
            ("Find a problem", "Good ideas often begin with a problem people need solved."),
            ("Know your audience", "Understand who might use your product."),
            ("Build a simple plan", "Record your solution, resources and next steps."),
            ("Improve with feedback", "Use feedback to improve your idea.")
        ]
    },
    {
        "category": "Business",
        "name": "Digital Marketing",
        "description": "Understand audiences and online promotion.",
        "lessons": [
            ("Marketing basics", "Marketing helps people discover products and services."),
            ("Know your audience", "Create content that fits your audience."),
            ("Content planning", "Plan useful posts and updates."),
            ("Measure results", "Use appropriate metrics to improve your work.")
        ]
    },
    {
        "category": "Business",
        "name": "Financial Literacy",
        "description": "Learn budgeting, saving and money decisions.",
        "lessons": [
            ("Needs and wants", "Needs are essentials. Wants are optional purchases."),
            ("Make a budget", "A budget records income and planned spending."),
            ("Saving goals", "Clear goals make saving easier to track."),
            ("Understand risk", "Be careful with pressure and guaranteed-return claims.")
        ]
    },
    {
        "category": "Science & Skills",
        "name": "Robotics",
        "description": "Discover sensors, control systems and robotics.",
        "lessons": [
            ("What is a robot?", "Robots sense information and perform actions."),
            ("Sensors and actuators", "Sensors collect information. Actuators create movement."),
            ("Control systems", "Controllers use inputs to decide what a robot should do."),
            ("Plan a robot", "Define the task and sketch a safe design.")
        ]
    },
    {
        "category": "Science & Skills",
        "name": "Electronics",
        "description": "Understand circuits and electrical components.",
        "lessons": [
            ("What is a circuit?", "A circuit is a path for electrical current."),
            ("Common components", "Resistors, LEDs and switches have different jobs."),
            ("Reading diagrams", "Circuit diagrams use symbols to show connections."),
            ("Electrical safety", "Use low-voltage learning kits with adult supervision. Never experiment with mains electricity.")
        ]
    },
    {
        "category": "Science & Skills",
        "name": "Communication Skills",
        "description": "Build confidence in writing and presenting.",
        "lessons": [
            ("Communicate clearly", "Organise ideas in a logical order."),
            ("Active listening", "Listen carefully and ask respectful questions."),
            ("Present an idea", "Use a clear beginning, key points and conclusion."),
            ("Give feedback", "Be specific, respectful and helpful.")
        ]
    },
    {
        "category": "Science & Skills",
        "name": "Study & Problem Solving",
        "description": "Develop useful learning and problem-solving habits.",
        "lessons": [
            ("Set a learning goal", "Choose a specific goal and break it into tasks."),
            ("Active recall", "Try remembering ideas without looking at your notes."),
            ("Spaced practice", "Review information over several sessions."),
            ("Solve problems", "Define the problem, try a strategy and review the result.")
        ]
    }
]


# ---------------- FREE TRIAL ----------------

def get_trial(user_id):
    db = connect()

    user = db.execute(
        "SELECT trial_started FROM users WHERE id=?",
        (user_id,)
    ).fetchone()

    if not user:
        db.close()
        return False, 0

    if not user["trial_started"]:
        start = datetime.now()
        db.execute(
            "UPDATE users SET trial_started=? WHERE id=?",
            (start.isoformat(timespec="seconds"), user_id)
        )
        db.commit()
    else:
        start = datetime.fromisoformat(user["trial_started"])

    db.close()

    end = start + timedelta(days=TRIAL_DAYS)
    active = datetime.now() < end

    remaining = max(
        0,
        (end - datetime.now()).days +
        (1 if active else 0)
    )

    return active, remaining


def trial_banner(user_id):
    active, days = get_trial(user_id)

    if active:
        return f"""
        <div class="trial">
            <b>Free access:</b> {days} days remaining.
            All courses are unlocked.
        </div>
        """

    return """
    <div class="trial">
        Your free trial has ended.
        Visit Membership to see the next steps.
    </div>
    """


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect("/login")
        return fn(*args, **kwargs)
    return wrapper


def course_access_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        active, _ = get_trial(session["user_id"])

        if not active:
            return redirect("/membership")

        return fn(*args, **kwargs)
    return wrapper


# ---------------- DESIGN ----------------

PAGE = """
<!DOCTYPE html>
<html>
<head>
<meta name="google-site-verification" content="Otf99wKmERj0doKOaal4tBe9ATEyI4bGGTmjv3qznfY" />
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>VYRO | Learn. Build. Stay Secure.</title>

<style>
*{box-sizing:border-box}

body{
    margin:0;
    font-family:Arial,sans-serif;
    background:#f4f7fb;
    color:#19283d;
}

header{
    height:70px;
    background:white;
    border-bottom:1px solid #e5ebf2;
    display:flex;
    align-items:center;
    justify-content:space-between;
    padding:0 5%;
    position:sticky;
    top:0;
    z-index:5;
}

.logo{
    font-size:27px;
    font-weight:900;
    letter-spacing:-1px;
    color:#172b46;
}

.logo span{color:#19b88a}

header nav{
    display:flex;
    gap:20px;
    align-items:center;
}

a{
    color:#168d70;
    text-decoration:none;
    font-weight:650;
}

header nav a,.side a{
    color:#64748b;
    font-size:14px;
}

.layout{
    display:grid;
    grid-template-columns:210px minmax(0,1fr) 230px;
    gap:22px;
    max-width:1450px;
    margin:auto;
    padding:28px 24px;
}

.side,.panel,.post,.course,.hero,.lesson{
    background:white;
    border:1px solid #e5ebf2;
    border-radius:15px;
}

.side{
    padding:20px;
    height:max-content;
    position:sticky;
    top:92px;
}

.side h4{
    font-size:10px;
    letter-spacing:1.4px;
    color:#9aa7b8;
    margin:18px 0 10px;
}

.side a{
    display:block;
    padding:11px 9px;
    border-radius:9px;
    margin:3px 0;
}

.side a:hover{
    background:#eaf8f3;
    color:#138e6d;
}

main{min-width:0}

.hero{
    padding:30px;
    background:linear-gradient(120deg,#eaf2ff,#e6faf2);
    margin-bottom:20px;
}

.hero h1{
    font-size:30px;
    letter-spacing:-1px;
    margin:0 0 10px;
}

.hero p,.muted{
    color:#718096;
    line-height:1.65;
}

.panel{
    padding:22px;
    margin-bottom:18px;
}

.course-grid{
    display:grid;
    grid-template-columns:repeat(auto-fit,minmax(215px,1fr));
    gap:15px;
}

.course{padding:21px}

.course h3{margin:8px 0}

.course p{
    font-size:14px;
    line-height:1.6;
    color:#718096;
}

.category{
    font-size:11px;
    font-weight:800;
    letter-spacing:1px;
    text-transform:uppercase;
    color:#169c79;
}

input,textarea{
    width:100%;
    padding:13px;
    border:1px solid #dce5ef;
    border-radius:9px;
    font:inherit;
    margin:7px 0;
}

textarea{
    min-height:95px;
    resize:vertical;
}

button,.btn{
    background:#17b88a;
    color:white;
    border:0;
    border-radius:9px;
    padding:12px 17px;
    display:inline-block;
    font-weight:750;
    cursor:pointer;
    font:inherit;
    text-decoration:none;
}

button:hover,.btn:hover{
    background:#109b75;
    color:white;
}

.post{
    padding:20px;
    margin-bottom:14px;
}

.post p{
    white-space:pre-wrap;
    line-height:1.65;
}

.lesson{
    padding:18px;
    margin:12px 0;
}

.lesson p{
    line-height:1.7;
    color:#64748b;
}

.trial{
    background:#eef5ff;
    color:#315a91;
    padding:12px;
    border-radius:10px;
    font-size:13px;
    margin-bottom:16px;
}

.notice{
    background:#e8f8f1;
    color:#117b60;
    padding:13px;
    border-radius:9px;
    margin:12px 0;
}

.auth{
    max-width:430px;
    margin:75px auto;
    background:white;
    padding:32px;
    border:1px solid #e5ebf2;
    border-radius:16px;
}

footer{
    text-align:center;
    color:#9aa6b6;
    padding:28px;
    font-size:13px;
}

@media(max-width:1000px){
    .layout{grid-template-columns:185px minmax(0,1fr)}
    .right{display:none}
}

@media(max-width:650px){
    header{padding:0 14px}
    header nav{gap:9px}
    header nav a{font-size:11px}
    .layout{display:block;padding:14px}
    .side{position:static;margin-bottom:15px}
    .side a{display:inline-block;padding:8px}
}
</style>
</head>

<body>

<header>
    <div class="logo">VYRO<span>.</span></div>
    <nav>
        <a href="/">Home</a>
        <a href="/academy">Academy</a>
        <a href="/community">Community</a>

        {% if user %}
            <a href="/profile">{{ user }}</a>
            <a href="/logout">Log out</a>
        {% else %}
            <a href="/login">Sign in</a>
        {% endif %}
    </nav>
</header>

{% if page == "auth" %}

<div class="auth">
    <div class="logo" style="text-align:center">
        VYRO<span>.</span>
    </div>

    <h2 style="text-align:center">{{ heading }}</h2>

    {% if message %}
        <div class="notice">{{ message }}</div>
    {% endif %}

    <form method="POST">
        <input name="username" placeholder="Username"
               required maxlength="30">

        <input name="password" type="password"
               placeholder="Password (at least 8 characters)"
               required minlength="8">

        <button style="width:100%">{{ heading }}</button>
    </form>

    <p class="muted" style="text-align:center">
        {{ extra|safe }}
    </p>
</div>

{% else %}

<div class="layout">

<aside class="side">
    <h4>WORKSPACE</h4>
    <a href="/">⌂ &nbsp; Dashboard</a>
    <a href="/academy">▤ &nbsp; Academy</a>
    <a href="/community">◉ &nbsp; Community</a>
    <a href="/chat">✉ &nbsp; Chat</a>
    <a href="/ai">✦ &nbsp; VYRO AI</a>

    <h4>YOUR ACCOUNT</h4>
    <a href="/membership">◇ &nbsp; Membership</a>
    <a href="/profile">◎ &nbsp; My profile</a>
    <a href="/search">⌕ &nbsp; Search</a>
    <a href="/logout">↗ &nbsp; Log out</a>
</aside>

<main>
    {% if message %}
        <div class="notice">{{ message }}</div>
    {% endif %}

    {{ content|safe }}
</main>

<aside class="right">
    <div class="panel">
        <h3>VYRO Academy</h3>
        <p class="muted">
            Learn practical skills, one lesson at a time.
        </p>
        <a class="btn" href="/academy">Explore courses</a>
    </div>

    <div class="panel">
        <h3>Our mission</h3>
        <p class="muted">Learn. Build. Stay Secure.</p>
    </div>
</aside>

</div>
{% endif %}

<footer>VYRO © 2026 · Learn · Build · Stay Secure</footer>

</body>
</html>
"""


def render_page(content, message=""):
    return render_template_string(
        PAGE,
        content=content,
        page="app",
        user=session.get("username"),
        message=message
    )


# ---------------- PUBLIC LANDING PAGE ----------------

# ---------------- PUBLIC LANDING PAGE ----------------

@app.route("/")
def landing():




    return render_template_string("""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <meta name="description" content="VYRO is a technology learning platform. Learn programming, cybersecurity, AI, design and more.">
        <title>VYRO | Learn. Build. Stay Secure.</title>
        <style>
            * { box-sizing: border-box; }
            body {
                margin: 0;
                font-family: Arial, sans-serif;
                background: #080f12;
                color: #f1f7f5;
            }
            header {
                padding: 22px 7%;
                display: flex;
                justify-content: space-between;
                align-items: center;
                border-bottom: 1px solid #1b302e;
            }
            .logo {
                font-size: 29px;
                font-weight: 900;
                color: white;
            }
            .logo span { color: #19d6a0; }
            a { text-decoration: none; color: #19d6a0; }
            nav { display: flex; gap: 20px; align-items: center; }
            .hero {
                text-align: center;
                padding: 110px 20px 90px;
                background: radial-gradient(ellipse at top, #123a32, #080f12 70%);
            }
            .tag {
                color: #19d6a0;
                letter-spacing: 3px;
                font-size: 12px;
                font-weight: bold;
            }
            h1 {
                font-size: clamp(42px, 8vw, 76px);
                margin: 22px 0;
                letter-spacing: -3px;
            }
            .hero p {
                color: #a7bcb6;
                max-width: 600px;
                margin: 0 auto 30px;
                line-height: 1.8;
                font-size: 18px;
            }
            .btn {
                display: inline-block;
                padding: 15px 24px;
                border-radius: 8px;
                background: #19d6a0;
                color: #06120e;
                font-weight: bold;
                margin: 6px;
            }
            .secondary {
                background: transparent;
                color: #19d6a0;
                border: 1px solid #19d6a0;
            }
            section {
                max-width: 1100px;
                margin: auto;
                padding: 65px 22px;
            }
            .section-title {
                text-align: center;
                font-size: 32px;
            }
            .cards {
                display: grid;
                grid-template-columns: repeat(auto-fit,minmax(220px,1fr));
                gap: 18px;
                margin-top: 35px;
            }
            .card {
                padding: 25px;
                background: #101e20;
                border: 1px solid #203b36;
                border-radius: 13px;
            }
            .card h3 { color: #19d6a0; }
            .card p {
                color: #a7bcb6;
                line-height: 1.7;
            }
            .about {
                text-align: center;
                color: #a7bcb6;
                line-height: 1.8;
            }
            footer {
                text-align: center;
                padding: 30px;
                border-top: 1px solid #1b302e;
                color: #82948f;
            }
            @media(max-width:600px) {
                header { padding: 18px; }
                nav { gap: 10px; }
                nav a { font-size: 12px; }
                h1 { letter-spacing: -1px; }
            }
        </style>
    </head>
    <body>
        <header>
            <div class="logo">VYRO<span>.</span></div>
            <nav>
                <a href="/">Home</a>
                <a href="#courses">Courses</a>
                <a href="/login">Login</a>
                <a href="/register">Join VYRO</a>
            </nav>
        </header>

        <div class="hero">
            <div class="tag">THE FUTURE STARTS HERE</div>
            <h1>Learn. Build.<br>Stay Secure.</h1>
            <p>
                A place to explore technology, develop practical skills,
                create projects and connect with a community of learners.
            </p>
            <a class="btn" href="/register">Get Started</a>
            <a class="btn secondary" href="#courses">Explore Courses</a>
        </div>

        <section id="courses">
            <h2 class="section-title">Explore What You Can Learn</h2>
            <div class="cards">
                <div class="card">
                    <h3>Cybersecurity</h3>
                    <p>Understand digital security, online safety and ethical security practices.</p>
                </div>
                <div class="card">
                    <h3>Programming</h3>
                    <p>Learn Python and develop the skills to build useful applications.</p>
                </div>
                <div class="card">
                    <h3>Artificial Intelligence</h3>
                    <p>Explore AI, machine learning and responsible technology.</p>
                </div>
                <div class="card">
                    <h3>Creative Design</h3>
                    <p>Discover graphic design, animation and user experience.</p>
                </div>
            </div>
            <p style="text-align:center;margin-top:35px">
                <a class="btn" href="/register">Start Learning</a>
            </p>
        </section>

        <section>
            <h2 class="section-title">More Than Just Learning</h2>
            <p class="about">
                VYRO brings learning, creativity and community together.
                Build your knowledge, track your progress and turn ideas
                into projects.
            </p>
        </section>

        <footer>
            VYRO © 2026 · Learn · Build · Stay Secure
        </footer>
    </body>
    </html>
    """)


@app.route("/")
def landing():
    return "<h1>Welcome to VYRO</h1><p>Learn. Build. Stay Secure.</p><a href='/login'>Login</a> | <a href='/register'>Join VYRO</a>"
# ---------------- HOME ----------------

pp.route("/home")
@login_required
def home():
    db = connect()

    posts_count = db.execute(
        "SELECT COUNT(*) FROM posts"
    ).fetchone()[0]

    completed = db.execute(
        "SELECT COUNT(*) FROM progress WHERE user_id=?",
        (session["user_id"],)
    ).fetchone()[0]

    db.close()

    active, days = get_trial(session["user_id"])

    status = f"{days} free-trial days left" if active else "Free trial ended"

    content = f"""
    <section class="hero">
        <h1>Welcome back, {esc(session['username'])}.</h1>
        <p>Your place to learn new skills, build projects and connect.</p>
        <a class="btn" href="/academy">Explore the Academy →</a>
    </section>

    {trial_banner(session['user_id'])}

    <div class="course-grid">
        <div class="panel">
            <h3>Community posts</h3>
            <h2>{posts_count}</h2>
            <p class="muted">Conversations started</p>
        </div>

        <div class="panel">
            <h3>Lessons completed</h3>
            <h2>{completed}</h2>
            <p class="muted">Your learning progress</p>
        </div>

        <div class="panel">
            <h3>Membership</h3>
            <h2 style="font-size:19px">{esc(status)}</h2>
            <p><a href="/membership">View membership →</a></p>
        </div>
    </div>

    <div class="panel">
        <h2>Start exploring</h2>
        <p><a href="/academy">Browse all courses →</a></p>
        <p><a href="/community">Join the community →</a></p>
        <p><a href="/ai">Ask VYRO AI →</a></p>
    </div>
    """

    return render_page(content)


# ---------------- REGISTER ----------------

@app.route("/register", methods=["GET", "POST"])
def register():
    message = ""

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or len(username) > 30:
            message = "Choose a username with 1–30 characters."

        elif len(password) < 8:
            message = "Password must have at least 8 characters."

        else:
            db = connect()

            try:
                started = datetime.now().isoformat(timespec="seconds")

                db.execute(
                    "INSERT INTO users(username,password,trial_started) VALUES(?,?,?)",
                    (username, generate_password_hash(password), started)
                )

                db.commit()

                account = db.execute(
                    "SELECT id FROM users WHERE username=?",
                    (username,)
                ).fetchone()

                session.clear()
                session["user_id"] = account["id"]
                session["username"] = username

                db.close()
                return redirect("/home")
            except sqlite3.IntegrityError:
                message = "That username is already taken."

            db.close()

    return render_template_string(
        PAGE,
        page="auth",
        user=None,
        heading="Create your account",
        message=message,
        extra='Already registered? <a href="/login">Sign in</a>'
    )


# ---------------- LOGIN ----------------

@app.route("/login", methods=["GET", "POST"])
def login():
    message = ""

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        db = connect()

        account = db.execute(
            "SELECT * FROM users WHERE username=?",
            (username,)
        ).fetchone()

        db.close()

        if account and check_password_hash(account["password"], password):
            session.clear()
            session["user_id"] = account["id"]
            session["username"] = account["username"]

            get_trial(account["id"])

            return redirect("/")

        message = "Username or password is incorrect."

    return render_template_string(
        PAGE,
        page="auth",
        user=None,
        heading="Welcome back",
        message=message,
        extra='New to VYRO? <a href="/register">Create an account</a>'
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ---------------- MEMBERSHIP ----------------

@app.route("/membership")
@login_required
def membership():
    active, days = get_trial(session["user_id"])

    if active:
        detail = f"""
        <div class="notice">
            Your free trial is active.
            You have <b>{days} days</b> remaining.
            All courses are unlocked.
        </div>
        """
    else:
        detail = """
        <div class="notice">
            Your 30-day free trial has ended.
            Course access is now locked until a paid membership is available.
        </div>
        """

    content = f"""
    <div class="hero">
        <h1>VYRO Membership</h1>
        <p>Start with 30 days of free access to every course.</p>
    </div>

    <div class="panel">
        <h2>30-day free trial</h2>

        {detail}

        <ul>
            <li>Access to all courses during the trial</li>
            <li>Track completed lessons</li>
            <li>Keep your community account and profile</li>
        </ul>

        <h2>After your free month</h2>

        <p class="muted">
            Premium course membership and payment options
            will be announced here.
        </p>

        <p><b>No payment is taken by this demo.</b></p>
        <p>This version does not collect payment details or mobile-money PINs.</p>
    </div>
    """

    return render_page(content)


# ---------------- ACADEMY ----------------

@app.route("/academy")
@login_required
def academy():
    active, days = get_trial(session["user_id"])

    content = f"""
    <div class="hero">
        <h1>VYRO Academy</h1>
        <p>Explore courses across technology, creativity, business and life skills.</p>
    </div>

    {trial_banner(session['user_id'])}

    <div class="course-grid">
    """

    for i, item in enumerate(courses):
        lock = "" if active else " · Locked"

        if active:
            button = f'<a class="btn" href="/course/{i}">Start learning →</a>'
        else:
            button = '<a class="btn" href="/membership">Unlock membership →</a>'

        content += f"""
        <div class="course">
            <div class="category">{esc(item['category'])}</div>
            <h3>{esc(item['name'])}</h3>
            <p>{esc(item['description'])}</p>
            <p class="muted">{len(item['lessons'])} lessons{lock}</p>
            {button}
        </div>
        """

    content += "</div>"

    return render_page(content)


@app.route("/course/<int:course_id>")
@login_required
@course_access_required
def course(course_id):
    if course_id < 0 or course_id >= len(courses):
        return redirect("/academy")

    selected = courses[course_id]

    db = connect()

    done_rows = db.execute(
        "SELECT lesson FROM progress WHERE user_id=?",
        (session["user_id"],)
    ).fetchall()

    done = {row["lesson"] for row in done_rows}

    db.close()

    content = f"""
    <div class="hero">
        <div class="category">{esc(selected['category'])}</div>
        <h1>{esc(selected['name'])}</h1>
        <p>{esc(selected['description'])}</p>
    </div>

    {trial_banner(session['user_id'])}
    """

    for lesson_id, (title, body) in enumerate(selected["lessons"]):
        is_done = title in done

        if is_done:
            action = '<div class="notice">Completed ✓</div>'
        else:
            action = f"""
            <form method="POST" action="/complete/{course_id}/{lesson_id}">
                <button>Mark lesson complete</button>
            </form>
            """

        content += f"""
        <div class="lesson">
            <h3>{esc(title)}</h3>
            <p>{esc(body)}</p>
            {action}
        </div>
        """

    content += '<p><a href="/academy">← All courses</a></p>'

    return render_page(content)


@app.route("/complete/<int:course_id>/<int:lesson_id>", methods=["POST"])
@login_required
@course_access_required
def complete(course_id, lesson_id):
    if 0 <= course_id < len(courses) and 0 <= lesson_id < len(courses[course_id]["lessons"]):
        lesson = courses[course_id]["lessons"][lesson_id][0]

        db = connect()

        db.execute(
            "INSERT OR IGNORE INTO progress(user_id,lesson) VALUES(?,?)",
            (session["user_id"], lesson)
        )

        db.commit()
        db.close()

    return redirect(f"/course/{course_id}")


# ---------------- COMMUNITY ----------------

@app.route("/community", methods=["GET", "POST"])
@login_required
def community():
    db = connect()

    if request.method == "POST":
        post_text = request.form.get("content", "").strip()

        if post_text and len(post_text) <= 2000:
            db.execute(
                "INSERT INTO posts(user_id,content,created) VALUES(?,?,?)",
                (session["user_id"], post_text,
                 datetime.now().strftime("%Y-%m-%d %H:%M"))
            )
            db.commit()

    posts = db.execute("""
        SELECT posts.*, users.username,
        (SELECT COUNT(*) FROM likes WHERE likes.post_id=posts.id) AS likes,
        (SELECT COUNT(*) FROM comments WHERE comments.post_id=posts.id) AS comments,
        (SELECT COUNT(*) FROM likes WHERE likes.post_id=posts.id AND likes.user_id=?) AS liked
        FROM posts JOIN users ON users.id=posts.user_id
        ORDER BY posts.id DESC
    """, (session["user_id"],)).fetchall()

    db.close()

    content = """
    <div class="hero">
        <h1>Community</h1>
        <p>Share ideas, ask questions and learn together.</p>
    </div>

    <div class="panel">
        <h2>Create a post</h2>
        <form method="POST">
            <textarea name="content"
                      placeholder="Share something with the community..."
                      maxlength="2000" required></textarea>
            <button>Publish post</button>
        </form>
    </div>
    """

    for post in posts:
        content += f"""
        <div class="post">
            <b>{esc(post['username'])}</b>
            <small class="muted"> · {esc(post['created'])}</small>
            <p>{esc(post['content'])}</p>

            <div>
                <form style="display:inline" method="POST"
                      action="/like/{post['id']}">
                    <button>{'♥' if post['liked'] else '♡'} {post['likes']}</button>
                </form>

                &nbsp;
                <a href="/comments/{post['id']}">
                    Comments ({post['comments']})
                </a>
            </div>
        </div>
        """

    return render_page(content)


@app.route("/like/<int:post_id>", methods=["POST"])
@login_required
def like(post_id):
    db = connect()

    try:
        db.execute(
            "INSERT INTO likes(user_id,post_id) VALUES(?,?)",
            (session["user_id"], post_id)
        )
    except sqlite3.IntegrityError:
        db.execute(
            "DELETE FROM likes WHERE user_id=? AND post_id=?",
            (session["user_id"], post_id)
        )

    db.commit()
    db.close()

    return redirect("/community")


# ---------------- COMMENTS ----------------

@app.route("/comments/<int:post_id>", methods=["GET", "POST"])
@login_required
def comments(post_id):
    db = connect()

    if request.method == "POST":
        comment = request.form.get("comment", "").strip()

        if comment and len(comment) <= 1000:
            db.execute(
                "INSERT INTO comments(post_id,user_id,content) VALUES(?,?,?)",
                (post_id, session["user_id"], comment)
            )
            db.commit()

    post = db.execute(
        """SELECT posts.*,users.username FROM posts
        JOIN users ON users.id=posts.user_id WHERE posts.id=?""",
        (post_id,)
    ).fetchone()

    if not post:
        db.close()
        return redirect("/community")

    replies = db.execute(
        """SELECT comments.*,users.username FROM comments
        JOIN users ON users.id=comments.user_id
        WHERE post_id=? ORDER BY comments.id""",
        (post_id,)
    ).fetchall()

    db.close()

    content = f"""
    <div class="panel">
        <h2>Discussion</h2>
        <b>{esc(post['username'])}</b>
        <p>{esc(post['content'])}</p>

        <form method="POST">
            <textarea name="comment"
                      placeholder="Write a comment..."
                      maxlength="1000" required></textarea>
            <button>Comment</button>
        </form>
    </div>
    """

    for reply in replies:
        content += f"""
        <div class="post">
            <b>{esc(reply['username'])}</b>
            <p>{esc(reply['content'])}</p>
        </div>
        """

    content += '<a href="/community">← Back to community</a>'

    return render_page(content)


# ---------------- CHAT ----------------

@app.route("/chat", methods=["GET", "POST"])
@login_required
def chat():
    db = connect()

    if request.method == "POST":
        message = request.form.get("content", "").strip()

        if message and len(message) <= 1000:
            db.execute(
                "INSERT INTO messages(user_id,content,created) VALUES(?,?,?)",
                (session["user_id"], message,
                 datetime.now().strftime("%Y-%m-%d %H:%M"))
            )
            db.commit()

    messages = db.execute("""
        SELECT messages.*,users.username
        FROM messages JOIN users ON users.id=messages.user_id
        ORDER BY messages.id DESC LIMIT 50
    """).fetchall()

    db.close()

    content = """
    <div class="hero">
        <h1>VYRO Chat</h1>
        <p>Community conversation space. Keep personal information private.</p>
    </div>

    <div class="panel">
        <form method="POST">
            <textarea name="content"
                      placeholder="Write a message..."
                      maxlength="1000" required></textarea>
            <button>Send message</button>
        </form>
    </div>
    """

    for item in reversed(messages):
        content += f"""
        <div class="post">
            <b>{esc(item['username'])}</b>
            <small class="muted"> · {esc(item['created'])}</small>
            <p>{esc(item['content'])}</p>
        </div>
        """

    return render_page(content)


# ---------------- AI HELP CENTER ----------------

@app.route("/ai", methods=["GET", "POST"])
@login_required
def ai():
    answer = ""

    if request.method == "POST":
        question = request.form.get("question", "").strip()
        q = question.lower()

        if any(w in q for w in ["python", "flask", "code", "programming"]):
            answer = "Python is a programming language. Break problems into small steps, check indentation and read error messages carefully."

        elif any(w in q for w in ["password", "security", "cyber"]):
            answer = "Cybersecurity protects systems and information. Use unique passwords, multi-factor authentication and only test systems you own or have permission to use."

        elif any(w in q for w in ["network", "router", "ip", "dns"]):
            answer = "Networking connects devices. Useful concepts include IP addresses, routers, DNS and firewalls."

        elif question:
            answer = "This starter helper uses simple built-in responses and is not connected to ChatGPT or a live AI service yet."

    content = """
    <div class="hero">
        <h1>VYRO AI</h1>
        <p>Your technology learning companion.</p>
    </div>

    <div class="panel">
        <h2>Ask a question</h2>
        <p class="muted">Ask about Python, web development, networking or cybersecurity.</p>

        <form method="POST">
            <textarea name="question"
                      placeholder="How can I learn Python functions?"
                      required></textarea>
            <button>Ask VYRO AI</button>
        </form>
    """

    if answer:
        content += f"""
        <div class="notice">
            <b>VYRO AI</b>
            <p>{esc(answer)}</p>
        </div>
        """

    content += "</div>"

    return render_page(content)


# ---------------- SEARCH ----------------

@app.route("/search")
@login_required
def search():
    term = request.args.get("q", "").strip()

    db = connect()
    results = []

    if term:
        results = db.execute(
            """SELECT posts.*,users.username FROM posts
            JOIN users ON users.id=posts.user_id
            WHERE posts.content LIKE ? ORDER BY posts.id DESC""",
            ("%" + term + "%",)
        ).fetchall()

    db.close()

    content = """
    <div class="hero">
        <h1>Search VYRO</h1>
        <p>Discover community discussions.</p>
    </div>

    <div class="panel">
        <form method="GET">
            <input name="q" placeholder="Search posts..." required>
            <button>Search</button>
        </form>
    </div>
    """

    for result in results:
        content += f"""
        <div class="post">
            <b>{esc(result['username'])}</b>
            <p>{esc(result['content'])}</p>
        </div>
        """

    return render_page(content)


# ---------------- PROFILE ----------------

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    db = connect()

    if request.method == "POST":
        bio = request.form.get("bio", "").strip()[:250]

        db.execute(
            "UPDATE users SET bio=? WHERE id=?",
            (bio, session["user_id"])
        )

        db.commit()

    user = db.execute(
        "SELECT * FROM users WHERE id=?",
        (session["user_id"],)
    ).fetchone()

    count = db.execute(
        "SELECT COUNT(*) FROM posts WHERE user_id=?",
        (session["user_id"],)
    ).fetchone()[0]

    db.close()

    content = f"""
    <div class="hero">
        <h1>{esc(user['username'])}</h1>
        <p>VYRO member · {count} community posts</p>
    </div>

    <div class="panel">
        <h2>Your profile</h2>

        <form method="POST">
            <textarea name="bio"
                      maxlength="250"
                      placeholder="Tell the community about yourself">{esc(user['bio'])}</textarea>

            <button>Save profile</button>
        </form>
    </div>
    """

    return render_page(content)

@app.route("/robots.txt")
def robots():
    return "User-agent: *\nAllow: /\n", 200, {"Content-Type": "text/plain"}


@app.route("/sitemap.xml")
def sitemap():
    return """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    <url>
        <loc>https://vyro-nssv.onrender.com/</loc>
    </url>
</urlset>""", 200, {"Content-Type": "application/xml"}
# ---------------- RUN SERVER ----------------

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5001,
        debug=False,
        use_reloader=False
    )
