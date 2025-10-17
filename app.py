from flask import Flask, render_template, request, jsonify, redirect, url_for # type: ignore
import requests
import mysql.connector
from datetime import datetime, timedelta
import json

app = Flask(__name__)

API_KEY = "cdcf219c9ccb4154a3e45759252305"

db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': 'deens',
    'database': 'weather_app'
}

def get_db_connection():
    return mysql.connector.connect(**db_config)

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE username=%s AND password=%s", (username, password))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        if user:
            return redirect(url_for('home'))  # <-- Redirect to home page after login
        else:
            error = "Invalid credentials"
            return render_template('login.html', error=error)
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if username and password:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE username=%s", (username,))
            if cursor.fetchone():
                cursor.close()
                conn.close()
                error = "Username already exists."
                return render_template('register.html', error=error)
            cursor.execute("INSERT INTO users (username, password) VALUES (%s, %s)", (username, password))
            conn.commit()
            cursor.close()
            conn.close()
            return render_template('login.html', message="Registration successful! Please log in.")
        else:
            error = "Please fill out all fields."
            return render_template('register.html', error=error)
    return render_template('register.html')

@app.route('/home')
def home():
    return render_template('home.html')

@app.route('/weather', methods=['GET', 'POST'])
def get_weather():
    weather = None
    error = None
    if request.method == 'POST':
        city = request.form.get('city')
        if not city:
            error = "No city provided"
        else:
            url = f"http://api.weatherapi.com/v1/current.json?key={API_KEY}&q={city}&aqi=no"
            try:
                response = requests.get(url, timeout=10)
                response.raise_for_status()
                data = response.json()
                if "error" in data:
                    error = data["error"].get("message", "Could not fetch weather")
                else:
                    weather = {
                        "city": data["location"]["name"],
                        "temp_c": data["current"]["temp_c"],
                        "condition": data["current"]["condition"]["text"],
                        "humidity": data["current"]["humidity"],
                        "wind_kph": data["current"]["wind_kph"],
                        "cloud": data["current"]["cloud"],
                        "localtime": data["location"]["localtime"]
                    }
            except Exception as e:
                error = f"Weather service unavailable: {e}"
    return render_template('weather.html', weather=weather, error=error)

@app.route('/historical', methods=['GET', 'POST'])
def historical_entry():
    # Accept form (POST) or query (GET) with a 'city' field and redirect to /historical/<city>
    city = None
    if request.method == 'POST':
        city = request.form.get('city')
    else:
        city = request.args.get('city')
    if not city:
        return redirect(url_for('home'))
    return redirect(url_for('historical', city=city))


@app.route('/historical/<city>', methods=['GET', 'POST'])
def historical(city):
    error = None
    historical_data = []
    # Default: last 7 days
    end_date = datetime.now()
    start_date = end_date - timedelta(days=6)
    if request.method == 'POST':
        start = request.form.get('start_date')
        end = request.form.get('end_date')
        try:
            start_date = datetime.strptime(start, '%Y-%m-%d')
            end_date = datetime.strptime(end, '%Y-%m-%d')
        except Exception:
            error = "Invalid date format. Showing last 7 days."
    # Fetch data for each day in range
    date_list = [(start_date + timedelta(days=i)).strftime('%Y-%m-%d') for i in range((end_date-start_date).days+1)]
    for date in date_list:
        url = f"http://api.weatherapi.com/v1/history.json?key={API_KEY}&q={city}&dt={date}"
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
            if "error" in data:
                error = data["error"].get("message", "Could not fetch historical data")
                break
            day_data = data["forecast"]["forecastday"][0]["day"]
            historical_data.append({
                "date": date,
                "avg_temp_c": day_data["avgtemp_c"],
                "max_temp_c": day_data["maxtemp_c"],
                "min_temp_c": day_data["mintemp_c"],
                "humidity": day_data["avghumidity"]
            })
        except Exception as e:
            error = f"Historical service unavailable: {e}"
            break
    return render_template('historical.html', city=city, historical_data=json.dumps(historical_data), error=error,
                           start_date=start_date.strftime('%Y-%m-%d'), end_date=end_date.strftime('%Y-%m-%d'))
if __name__ == "__main__":
    app.run(debug=True)
