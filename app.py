import sqlite3
from flask import Flask, render_template, request, redirect, url_for, jsonify
#from application_routes import app as application_routes_app
from math import radians, cos, sin, sqrt, atan2
from geopy.geocoders import Nominatim # type: ignore
from geopy.distance import geodesic # type: ignore
import mysql.connector # type: ignore
from datetime import datetime
import folium
from markupsafe import Markup





app = Flask(__name__)



# Redirect root URL `/` to the home page
@app.route('/')
def root():
    return redirect(url_for('home_page'))

# Pages Routes
@app.route('/home-page')
def home_page():
    return render_template('home-page.html')

@app.route('/primary-schools')
def primary_schools():
    return render_template('primary-schools.html')

@app.route('/high-schools')
def high_schools():
    return render_template('high-schools.html')

@app.route('/academy-schools')
def academy_schools():
    return render_template('academy-schools.html')

@app.route('/contact-us', methods=['GET'])
def contact_us():
    return render_template('contact_us.html')

@app.route('/school_info')
def school_info():
    return render_template('school_info.html')
    
@app.route('/school_info2')
def school_info2():
    return render_template('school_info2.html')
    

@app.route('/register', methods=['GET'])
def register_page():
    return render_template('register.html')

@app.route('/admin-login')
def admin_login_page():
    return render_template('admin_login.html')

@app.route('/guardian-login')
def guardian_login_page():
    return render_template('guardian_login.html')  

# Render Login Page
@app.route('/login-page')
def login_page():
    return render_template('login.html')
    
@app.route('/logout')
def logout():
    return redirect(url_for('login'))

@app.route('/application-form', methods=['GET'])
def application_form_page():
    guardian_id = request.args.get('guardian_id')

    if not guardian_id:
        return redirect(url_for('guardian_login_page'))  # Redirect if not logged in

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # ✅ Fetch the first child of this guardian, including `child_id`
    cursor.execute("""
        SELECT c.child_id, c.firstname, c.lastname, g.email, g.password, c.birth_date 
        FROM children c
        JOIN guardians g ON c.guardian_id = g.guardian_id
        WHERE c.guardian_id = %s
        LIMIT 1
    """, (guardian_id,))

    child = cursor.fetchone()
    conn.close()

    if not child:
        return "No child found for this guardian.", 400  

    return render_template('application_form.html', child=child, guardian_id=guardian_id)  

    
# Database Connection Function
def get_db_connection():
    return mysql.connector.connect(host="localhost", user="root", password="", database="schoolsystem")

@app.route('/register', methods=['POST'])
def register():
    data = request.form  # Fetch form data

    guardian_fname = data.get('guardian_firstname')
    guardian_lname = data.get('guardian_lastname')
    email = data.get('email')
    password = data.get('password')
    phone = data.get('phone')
    address = data.get('address')

    child_firstnames = data.getlist('child_firstname[]')  # Get list of all child first names
    child_lastnames = data.getlist('child_lastname[]')
    birth_dates = data.getlist('birth_date[]')

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # Insert Guardian Data
        cursor.execute("""
            INSERT INTO guardians (firstname, lastname, email, password, phone, address)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (guardian_fname, guardian_lname, email, password, phone, address))
        
        guardian_id = cursor.lastrowid  # Get the new guardian's ID

        # Insert Child Data (Only if valid)
        for i in range(len(child_firstnames)):
            if child_firstnames[i] and child_lastnames[i] and birth_dates[i]:  # Ensure no null fields
                cursor.execute("""
                    INSERT INTO children (guardian_id, firstname, lastname, birth_date)
                    VALUES (%s, %s, %s, %s)
                """, (guardian_id, child_firstnames[i], child_lastnames[i], birth_dates[i]))

        conn.commit()
        return render_template("registration_success.html", guardian_name=guardian_fname)

    except mysql.connector.Error as err:
        conn.rollback()
        return jsonify({"status": "error", "message": f"Database error: {err}"})

    finally:
        conn.close()



@app.route('/guardian-login', methods=['POST'])
def guardian_login():
    data = request.form
    email = data.get('email')
    password = data.get('password')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM guardians WHERE email = %s AND password = %s", (email, password))
    guardian = cursor.fetchone()
    
    if guardian:
        guardian_id = guardian['guardian_id']  #  Get guardian_id

        print(f"Guardian ID found: {guardian_id}")  # Debugging output
        
        conn.close()
        
        # Redirect with guardian_id in URL
        return redirect(url_for('guardian_dashboard', guardian_id=guardian_id))  

    else:
        conn.close()
        return jsonify({"status": "error", "message": "Invalid login credentials."})

    
@app.route('/guardian-dashboard')
def guardian_dashboard():
    guardian_id = request.args.get("guardian_id")  # ✅ Get guardian_id from URL

    if not guardian_id:
        return "Error: Guardian ID is missing.", 400  # ✅ Error handling

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # ✅ Fetch the latest application details for this guardian
    cursor.execute("""
    SELECT 
        applications.id AS application_id, 
        applications.firstname, 
        applications.lastname, 
        applications.queue_number,
        applications.year,
        schools.name AS applied_school_name,
        COALESCE(feedback.feedback_text, 'No feedback available') AS feedback_text
    FROM applications
    LEFT JOIN schools ON applications.school_id = schools.id
    LEFT JOIN feedback ON applications.id = feedback.application_id
    WHERE applications.guardian_id = %s
    ORDER BY applications.id DESC
    LIMIT 1
""", (guardian_id,))


    application = cursor.fetchone()
    conn.close()

    return render_template("guardian_dashboard.html", application=application, guardian_id=guardian_id)



@app.route('/login', methods=['GET', 'POST'])  
def login():
    if request.method == 'GET':  # Handle GET request to show the login page
        return render_template("login.html")

    #  Check content type
    if request.content_type == 'application/json':  
        data = request.get_json()  # Handle JSON requests
    else:
        data = request.form  # Handle form-data requests

    email = data.get("email")
    password = data.get("password")

    #  Establish DB connection
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    #  Verify if the user exists
    cursor.execute("""
    SELECT users.id, applications.firstname, applications.lastname, users.password 
    FROM users 
    LEFT JOIN applications ON users.id = applications.id
    WHERE users.email = %s
""", (email,))

    user = cursor.fetchone()


    if user:
        print(f"User Found: {user}")  # Debugging Output

        # ✅ Compare passwords
        if user["password"] == password:
            user_id = user["id"]

            # ✅ Check if user has an application
            cursor.execute("SELECT * FROM applications WHERE id = %s", (user_id,))
            application = cursor.fetchone()

            conn.close()

            if application:
                return jsonify({
                    "status": "success",
                    "message": "Login successful!",
                    "user_id": user_id,
                    "name": f"{user['firstname']} {user['lastname']}", 
                    "application_id": application["id"],
                    "queue_number": application["queue_number"],
                    "feedback": application.get("feedback_text", "No feedback available")
                })
            else:
                return jsonify({"status": "error", "message": "No application found for this user."})
        else:
            return jsonify({"status": "error", "message": "Invalid password."})
    else:
        conn.close()
        return jsonify({"status": "error", "message": "Email not found."})


       
@app.route('/dashboard')
def dashboard():
    user_id = request.args.get("user_id")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Fetch the user's application details along with feedback
    cursor.execute("""
        SELECT applications.id AS application_id, applications.firstname, applications.lastname, 
               applications.queue_number, 
               COALESCE(feedback.feedback_text, 'No feedback available') AS feedback_text
        FROM applications
        LEFT JOIN feedback ON applications.id = feedback.application_id
        WHERE applications.id = %s
    """, (user_id,))


    application = cursor.fetchone()
    conn.close()

    return render_template("dashboard.html", application=application)



@app.route('/delete-application', methods=['POST'])
def delete_application():
    application_id = request.form.get("application_id")

    if not application_id:
        return jsonify({"status": "error", "message": "Application ID is required"}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # ✅ Step 1: Get guardian_id, child_id, and approval info
        cursor.execute("""
            SELECT a.guardian_id, a.child_id, a.school_id, a.year, 
                   f.approved_place
            FROM applications a
            LEFT JOIN feedback f ON a.id = f.application_id
            WHERE a.id = %s
        """, (application_id,))
        result = cursor.fetchone()

        if not result:
            return "Application not found", 404

        guardian_id = result['guardian_id']
        child_id = result['child_id']
        school_id = result['school_id']
        year = result['year'].strip().lower()
        approved = result['approved_place']

        # ✅ Step 2: If approved, restore the seat
        if approved == 'yes':
            table = determine_table_by_school(school_id)
            col = "reception_places" if year == "reception" else f"year_{year.split()[-1]}_places"
            cursor.execute(f"UPDATE {table} SET {col} = {col} + 1 WHERE school_id = %s", (school_id,))

        # ✅ Step 3: Delete the application (feedback is auto-deleted via trigger)
        cursor.execute("DELETE FROM applications WHERE id = %s", (application_id,))

        # ✅ Step 4: Delete the child
        cursor.execute("DELETE FROM children WHERE child_id = %s", (child_id,))

        # ✅ Step 5: If no other children or apps exist for this guardian, delete guardian too
        cursor.execute("SELECT COUNT(*) AS count FROM children WHERE guardian_id = %s", (guardian_id,))
        has_children = cursor.fetchone()['count'] > 0

        cursor.execute("SELECT COUNT(*) AS count FROM applications WHERE guardian_id = %s", (guardian_id,))
        has_apps = cursor.fetchone()['count'] > 0

        if not has_children and not has_apps:
            cursor.execute("DELETE FROM guardians WHERE guardian_id = %s", (guardian_id,))

        conn.commit()
        conn.close()

        return redirect(url_for('login_page'))

    except mysql.connector.Error as err:
        return jsonify({"status": "error", "message": f"Database error: {err}"}), 500





# Utility function to fetch school data
def fetch_school_data(query, params=None):
    try:
        conn = mysql.connector.connect(host="localhost", user="root", password="", database="schoolsystem")
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query, params)

        # ✅ Ensure all results are fetched
        result = cursor.fetchall()  # Fetch everything before returning

        return result if params is None else result[0] if result else None  # Ensure valid return format
    except mysql.connector.Error as err:
        print(f"Database error: {err}")
        return None
    finally:
        if conn.is_connected():
            cursor.close()  # ✅ Explicitly close cursor
            conn.close()


# Route to fetch all schools data for map display
@app.route('/schools-data')
def schools_data():
    query = "SELECT id, name, latitude, longitude, phone, borough, rating FROM schools"
    schools = fetch_school_data(query)
    return {"schools": schools}

# Route to render schools on the map
@app.route('/schools-map')
def schools_map():

    start_time = datetime.now()
    print("⏱ Schools Map - Start:", start_time)

    school_map = folium.Map(location=[51.5074, -0.1278], zoom_start=12)
    query = "SELECT id, name, latitude, longitude, phone, borough, rating FROM schools"
    schools = fetch_school_data(query)

    for school in schools:
        popup_content = f'''
            <b>{school["name"]}</b><br>
            <b>Phone:</b> {school["phone"]}<br>
            <b>Borough:</b> {school["borough"]}<br>
            <b>Rating:</b> {school["rating"]}/5<br>
            <a href="#" onclick="fetchVacancies({school['id']})">Check Vacancies</a>
        '''
        folium.Marker(
            location=[school["latitude"], school["longitude"]],
            popup=folium.Popup(popup_content, max_width=300, sticky=True)
        ).add_to(school_map)

    end_time = datetime.now()
    print("⏱ Schools Map - End:", end_time)
    print("⏱ Total Duration:", end_time - start_time)

    return render_template('map.html', map_html=Markup(school_map._repr_html_()))


@app.route('/fetch-vacancies/<int:school_id>', methods=['GET'])
def fetch_vacancies(school_id):
    # Debugging print
    print(f"Fetching vacancies for school_id: {school_id}")

    # Determine the school type
    query_type = """
        SELECT 'primary' AS type FROM primary_schools WHERE school_id = %s
        UNION
        SELECT 'high' AS type FROM high_schools WHERE school_id = %s
        UNION
        SELECT 'academy' AS type FROM academy_schools WHERE school_id = %s
    """
    school_type = fetch_school_data(query_type, (school_id, school_id, school_id))

    if not school_type:
        print("Error: School not found in any category")
        return jsonify({"error": "School not found in any category"}), 404

    school_type = school_type["type"]
    print(f"Detected school type: {school_type}")  # Debugging output

    # Queries for vacancies based on school type
    queries = {
        "primary": """
            SELECT s.name AS school_name, ps.reception_places, ps.year_1_places,
                   ps.year_2_places, ps.year_3_places, ps.year_4_places, 
                   ps.year_5_places, ps.year_6_places
            FROM primary_schools ps
            INNER JOIN schools s ON ps.school_id = s.id
            WHERE ps.school_id = %s
        """,
        "high": """
            SELECT s.name AS school_name, hs.year_7_places, hs.year_8_places, 
                   hs.year_9_places, hs.year_10_places, hs.year_11_places, 
                   hs.year_12_places, hs.year_13_places
            FROM high_schools hs
            INNER JOIN schools s ON hs.school_id = s.id
            WHERE hs.school_id = %s
        """,
        "academy": """
            SELECT s.name AS school_name, ac.year_1_places, ac.year_2_places, ac.year_3_places,
                   ac.year_4_places, ac.year_5_places, ac.year_6_places, ac.year_7_places, 
                   ac.year_8_places, ac.year_9_places, ac.year_10_places, ac.year_11_places, 
                   ac.year_12_places, ac.year_13_places
            FROM academy_schools ac
            INNER JOIN schools s ON ac.school_id = s.id
            WHERE ac.school_id = %s
        """
    }

    result = fetch_school_data(queries[school_type], (school_id,))
    
    # Debugging output to check API response
    print(f"Database Query Result: {result}")

    if not result:
        print("Error: Vacancy data not found")
        return jsonify({"error": "Vacancy data not found"}), 404
        
            # Convert numeric data (str -> int)
    for key in result.keys():
        if key != "school_name":
            result[key] = int(result[key])

    return jsonify(result)



@app.route('/amenities-data', methods=['GET'])
def amenities_data():
    query = "SELECT school_id, amenity_name, amenity_type, latitude, longitude FROM amenities"
    amenities = fetch_school_data(query)
    return jsonify(amenities)
    
    
@app.route('/get-schools', methods=['GET'])
def get_schools():
    query = "SELECT id, name FROM schools"
    schools = fetch_school_data(query)
    return jsonify(schools)


@app.route('/get-years/<int:school_id>', methods=['GET'])
def get_years_for_school(school_id):
    conn = mysql.connector.connect(host="localhost", user="root", password="", database="schoolsystem")
    cursor = conn.cursor(dictionary=True)
    
    # Determine the school type
    cursor.execute("""
        SELECT CASE 
            WHEN EXISTS (SELECT 1 FROM primary_schools WHERE school_id = %s) THEN 'primary'
            WHEN EXISTS (SELECT 1 FROM high_schools WHERE school_id = %s) THEN 'high'
            ELSE 'academy'
        END AS school_type
    """, (school_id, school_id))
    school_type = cursor.fetchone()['school_type']

    # Define years based on the school type
    years = []
    if school_type == 'primary':
        years = ['Reception'] + [f'Year {i}' for i in range(1, 7)]
    elif school_type == 'high':
        years = [f'Year {i}' for i in range(7, 14)]
    elif school_type == 'academy':
        years = [f'Year {i}' for i in range(1, 14)]

    conn.close()
    return jsonify({'years': years, 'school_type': school_type})



@app.route('/check-availability/<int:school_id>/<string:year>', methods=['GET'])
def check_year_availability(school_id, year):
    column_name = 'reception_places' if year.lower() == 'reception' else f'year_{year.split()[-1]}_places'.lower()
    
    table_name = determine_table_by_school(school_id)

    conn = mysql.connector.connect(host="localhost", user="root", password="", database="schoolsystem")
    cursor = conn.cursor(dictionary=True)

    try:
        query = f"SELECT {column_name} FROM {table_name} WHERE school_id = %s"
        cursor.execute(query, (school_id,))
        result = cursor.fetchone()
        
        if result and ('full' in str(result[column_name]).lower() or int(result[column_name]) == 0):
            response = {'full': True, 'remaining_places': 0}
        else:
            # Extract numeric places (e.g., "3 places") and convert to integer
            remaining_places = int(result[column_name].split()[0]) if result else 0
            response = {'full': False, 'remaining_places': remaining_places}
    except Exception as e:
        response = {'error': str(e)}
    finally:
        conn.close()
    
    return jsonify(response)


@app.route('/admin-login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM admins WHERE email = %s AND password = %s", (email, password))
        admin = cursor.fetchone()
        conn.close()

        if admin:
            # Redirect to feedback page with credentials in URL
            return redirect(url_for('all_feedback', email=email, password=password))
        else:
            return "Invalid admin credentials", 403
    return render_template('admin_login.html')



@app.route('/all-feedback')
def all_feedback():
    email = request.args.get('email')
    password = request.args.get('password')
    application_id = request.args.get('application_id')

    if not email or not password:
        return "Access denied: Missing credentials", 403

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Authenticate admin
    cursor.execute("SELECT * FROM admins WHERE email = %s AND password = %s", (email, password))
    admin = cursor.fetchone()

    if not admin:
        conn.close()
        return "Access denied: Invalid admin credentials", 403

    # Search logic (if application_id provided)
    if application_id:
        cursor.execute("""
            SELECT application_id, feedback_text, response_date 
            FROM feedback 
            WHERE application_id = %s
        """, (application_id,))
    else:
        cursor.execute("SELECT application_id, feedback_text, response_date FROM feedback")

    feedback_list = cursor.fetchall()
    conn.close()

    return render_template(
        "all_feedback.html",
        feedback_list=feedback_list,
        application_id=application_id,
        email=email,
        password=password
    )







@app.route('/filter-schools-by-year/<year>')
def filter_schools_by_year(year):
    conn = sqlite3.connect('your_database.db')  # Connect to database
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM schools")  # Fetch all schools
    school_records = cursor.fetchall()

    all_schools = []  # Store all schools before filtering
    for row in school_records:
        school = {
            "id": row[0],
            "name": row[1],
            "reception_places": row[2],
            "year_1_places": row[3],
            "year_2_places": row[4],
            "year_3_places": row[5],
            "year_4_places": row[6],
            "year_5_places": row[7],
            "year_6_places": row[8],
            "year_7_places": row[9],
            "year_8_places": row[10],
            "year_9_places": row[11],
            "year_10_places": row[12],
            "year_11_places": row[13],
            "year_12_places": row[14],
            "year_13_places": row[15],
            "latitude": row[16],
            "longitude": row[17]
        }
        all_schools.append(school)  # Store each school in the list

    conn.close()  # Close connection

    # **Filter only schools with available places in the selected year**
    filtered_schools = [school for school in all_schools if school.get(f"year_{year}_places", 0) > 0]

    return jsonify({"schools": filtered_schools})



# Submit application
@app.route('/submit-application', methods=['POST'])
def submit_application():

    start_time = datetime.now()  # ⏱ Start timer
    print("⏱ Submit Application - Start:", start_time)

    # ✅ Gather form data and strip spaces
    firstname = request.form.get('firstname', '').strip()
    lastname = request.form.get('lastname', '').strip()
    email = request.form.get('email', '').strip()
    psw = request.form.get('psw', '').strip()
    birth_day = request.form.get('birth_day', '').strip()
    country = request.form.get('country', '').strip()
    city = request.form.get('city', '').strip()
    school_id = request.form.get('school', '').strip()
    year = request.form.get('year', '').strip()
    brent_borough = request.form.get('brent_borough', 'no').strip()
    sibling_attendance = request.form.get('sibling_attendance', 'no').strip()
    sibling_name = request.form.get('sibling_name', None)
    current_enrollment = request.form.get('current_enrollment', 'no').strip()
    current_school_name = request.form.get('current_school_name', None)
    parents_work = request.form.get('parents_work', '').strip()
    student_disability = request.form.get('student_disability', '').strip()
    comments = request.form.get('comments', '').strip()

    # ✅ Get `guardian_id` directly from the form instead of session
    guardian_id = request.form.get("guardian_id")
    child_id = request.form.get("child_id")  # Ensure `child_id` is fetched if provided

    # ✅ Debugging: Print received values
    print(f"Received form data: Firstname={firstname}, Lastname={lastname}")
    print(f"Received guardian_id: {guardian_id}, child_id: {child_id}")

    if not guardian_id:
        return "Error: Guardian ID is missing from the form.", 400  # ❌ Return error if missing

    try:
        # ✅ Connect to the database
        conn = mysql.connector.connect(host="localhost", user="root", password="", database="schoolsystem")
        cursor = conn.cursor(dictionary=True)

            # 🔍 Lookup the school name from the schools table
        cursor.execute("SELECT name FROM schools WHERE id = %s", (school_id,))
        school_name_row = cursor.fetchone()
        school_name = school_name_row['name'] if school_name_row else None

        # ✅ If `child_id` is missing, find it in the database
        if not child_id:
            cursor.execute("""
                SELECT child_id FROM children 
                WHERE guardian_id = %s 
                AND TRIM(LOWER(firstname)) = TRIM(LOWER(%s)) 
                AND TRIM(LOWER(lastname)) = TRIM(LOWER(%s))
            """, (guardian_id, firstname, lastname))
            
            child = cursor.fetchone()
            print(f"Query Result: {child}")  # Debugging output

            if not child:
                conn.close()
                return "Error: No matching child found in the database.", 400  

            child_id = child['child_id']  # ✅ Fetch the child's ID
            print(f"Child ID Found: {child_id}")  

        # ✅ Get queue number for this school and year
        cursor.execute("SELECT COUNT(*) AS queue_count FROM applications WHERE school_id = %s AND year = %s", (school_id, year))
        queue_number = cursor.fetchone()['queue_count'] + 1

                    # 🔍 Get sibling_id if name is provided
        sibling_id = None
        if sibling_attendance == 'yes' and sibling_name:
           cursor.execute("SELECT id FROM siblings WHERE name = %s", (sibling_name.strip(),))
           sibling = cursor.fetchone()
           sibling_id = sibling['id'] if sibling else None

        # 🔍 Get current_school_id if name is provided
        current_school_id = None
        if current_enrollment == 'yes' and current_school_name:
           cursor.execute("SELECT id FROM current_schools WHERE name = %s", (current_school_name.strip(),))
           school = cursor.fetchone()
           current_school_id = school['id'] if school else None


        # ✅ Insert application data into the database
        query = """
            INSERT INTO applications (
                child_id, guardian_id, firstname, lastname, email, psw, birth_day, 
                country, city, school_id, school_name, queue_number, year, brent_borough,
                sibling_attendance, sibling_name, current_enrollment, current_school_name, 
                sibling_id, current_school_id, 
                parents_work, student_disability, comments
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(query, (
            child_id, guardian_id, firstname, lastname, email, psw, birth_day, country, city, school_id,
            school_name,queue_number, year, brent_borough, sibling_attendance, sibling_name, 
            current_enrollment, current_school_name, sibling_id, current_school_id,parents_work, student_disability, comments
        ))

        application_id = cursor.lastrowid
        conn.commit()

        # ✅ Generate feedback
        feedback_text = generate_feedback(
            brent_borough, sibling_attendance, sibling_name, current_enrollment, current_school_name,
            parents_work, student_disability, firstname, cursor
        )

        # ✅ Save feedback in the database
        save_feedback(application_id, feedback_text)

    except mysql.connector.Error as err:
        return f"Database error: {err}", 500

    finally:
        conn.close()

    end_time = datetime.now()  # ⏱ End timer
    print("⏱ Submit Application - End:", end_time)
    print("⏱ Total Duration:", end_time - start_time)

    return render_template('application_processing.html', message=feedback_text, application_id=application_id, queue_number=queue_number, guardian_id=guardian_id)


def generate_feedback(brent_borough, sibling_attendance, sibling_name, current_enrollment, current_school_name,
                      parents_work, student_disability, firstname, cursor):
    sibling_verified = False
    if sibling_attendance == 'yes' and sibling_name:
        cursor.execute("SELECT 1 FROM siblings WHERE name = %s", (sibling_name,))
        sibling_verified = cursor.fetchone() is not None

    enrollment_verified = False
    if current_enrollment == 'yes' and current_school_name:
        cursor.execute("SELECT 1 FROM current_schools WHERE name = %s", (current_school_name,))
        enrollment_verified = cursor.fetchone() is not None

    yes_count = sum([
        brent_borough == 'yes',
        sibling_attendance == 'yes' and sibling_verified,
        current_enrollment == 'yes' and enrollment_verified,
        parents_work == 'both',
        student_disability == 'yes',
    ])

    if yes_count >= 3 and sibling_verified and enrollment_verified:
        return f"Thank you for applying to our school. We are glad to inform you that {firstname} has been offered a place."
    else:
        reasons = []
        if sibling_attendance == 'yes' and not sibling_verified:
            reasons.append(f"The sibling name '{sibling_name}' could not be verified.")
        if current_enrollment == 'yes' and not enrollment_verified:
            reasons.append(f"The current school name '{current_school_name}' could not be verified.")
        if yes_count < 3:
            reasons.append("You did not meet the minimum required conditions.")

        return f"Thank you for applying to our school. Unfortunately, your application was not successful due to the following reasons:\n" + "\n".join(reasons)




def determine_table_by_school(school_id):
    conn = mysql.connector.connect(host="localhost", user="root", password="", database="schoolsystem")
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT 
            CASE 
                WHEN EXISTS (SELECT 1 FROM primary_schools WHERE school_id = %s) THEN 'primary_schools'
                WHEN EXISTS (SELECT 1 FROM high_schools WHERE school_id = %s) THEN 'high_schools'
                WHEN EXISTS (SELECT 1 FROM academy_schools WHERE school_id = %s) THEN 'academy_schools'
                ELSE NULL 
            END AS table_name
    """, (school_id, school_id, school_id))
    
    result = cursor.fetchone()
    conn.close()
    
    if result and result[0]:
        return result[0]
    else:
        raise ValueError(f"No matching school found for school_id {school_id}")


def update_places_if_approved(application_id, approved):
    if approved != 'yes':
        return

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # 1. Get school_id and year from applications
    cursor.execute("SELECT school_id, year FROM applications WHERE id = %s", (application_id,))
    app_data = cursor.fetchone()

    if not app_data:
        conn.close()
        return

    school_id = app_data['school_id']
    year = app_data['year'].strip().lower()

    # 2. Determine table name by school_id
    table = determine_table_by_school(school_id)
    if not table:
        conn.close()
        return

    # 3. Determine column name (e.g., year_1_places)
    col = "reception_places" if year == "reception" else f"year_{year.split()[-1]}_places"

    # 4. Reduce available places by 1
    try:
        query = f"UPDATE {table} SET {col} = {col} - 1 WHERE school_id = %s AND {col} > 0"
        cursor.execute(query, (school_id,))
        conn.commit()
    except Exception as e:
        print(f"Error updating places: {e}")
    finally:
        conn.close()



def save_feedback(application_id, feedback_text):
    try:
        conn = mysql.connector.connect(host="localhost", user="root", password="", database="schoolsystem")
        cursor = conn.cursor()
        query = "INSERT INTO feedback (application_id, feedback_text, response_date) VALUES (%s, %s, %s)"
        cursor.execute(query, (application_id, feedback_text, datetime.now()))
        conn.commit()

        # ✅ After inserting, check if it's an approval
        if "glad" in feedback_text.lower():
            update_places_if_approved(application_id, approved="yes")

    except mysql.connector.Error as err:
        print(f"Error saving feedback: {err}")
    finally:
        conn.close()


if __name__ == '__main__':
    app.run(debug=True)