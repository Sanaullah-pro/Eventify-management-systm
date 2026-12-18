
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, session
)

from werkzeug.security import generate_password_hash, check_password_hash
from mysql.connector import IntegrityError

from backend.database import get_database_connection

auth_routes = Blueprint("auth", __name__)


# -------------------------------
# USER REGISTRATION
# -------------------------------

@auth_routes.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # Validate required fields
        if not name or not email or not password:
            flash("Please complete all required fields.", "error")
            return render_template("register.html")

        if len(name) > 100 or len(email) > 150 or len(phone) > 20:
            flash("One or more fields are too long.", "error")
            return render_template("register.html")

        if "@" not in email or "." not in email:
            flash("Please enter a valid email address.", "error")
            return render_template("register.html")

        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("register.html")

        # Hash password before storing it
        hashed_password = generate_password_hash(password)

        connection = get_database_connection()

        if connection is None:
            flash("Database connection failed. Please try again.", "error")
            return render_template("register.html")

        cursor = None

        try:
            cursor = connection.cursor()

            query = """
                INSERT INTO users (name, email, password, phone, role)
                VALUES (%s, %s, %s, %s, %s)
            """

            cursor.execute(
                query,
                (name, email, hashed_password, phone, "attendee")
            )

            connection.commit()

            flash("Account created successfully! Please log in.", "success")
            return redirect(url_for("auth.login"))

        except IntegrityError:
            connection.rollback()
            flash("This email address is already registered.", "error")

        except Exception:
            connection.rollback()
            flash("Registration failed. Please try again.", "error")

        finally:
            if cursor:
                cursor.close()
            connection.close()

    return render_template("register.html")


# -------------------------------
# USER LOGIN
# -------------------------------

@auth_routes.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter your email and password.", "error")
            return render_template("login.html")

        connection = get_database_connection()

        if connection is None:
            flash("Database connection failed. Please try again.", "error")
            return render_template("login.html")

        cursor = None

        try:
            cursor = connection.cursor(dictionary=True)

            query = """
                SELECT id, name, email, password, role, status
                FROM users
                WHERE email = %s
                LIMIT 1
            """

            cursor.execute(query, (email,))
            user = cursor.fetchone()

            if user is None or not check_password_hash(
                user["password"], password
            ):
                flash("Incorrect email or password.", "error")
                return render_template("login.html")

            if user["status"] != "active":
                flash("Your account is blocked. Contact support.", "error")
                return render_template("login.html")

            # Start a fresh session after successful authentication
            session.clear()

            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            session["user_role"] = user["role"]

            return redirect(url_for("auth.dashboard"))

        except Exception:
            flash("Login failed. Please try again.", "error")
            return render_template("login.html")

        finally:
            if cursor:
                cursor.close()
            connection.close()

    return render_template("login.html")


# -------------------------------
# USER DASHBOARD
# -------------------------------

@auth_routes.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        flash("Please log in to access your dashboard.", "error")
        return redirect(url_for("auth.login"))

    return render_template(
        "dashboard.html",
        user_name=session.get("user_name"),
        user_role=session.get("user_role"),
        user_email=session.get("user_email")
    )


# -------------------------------
# USER LOGOUT
# -------------------------------

@auth_routes.route("/logout")
def logout():

    session.clear()

    flash("You have been logged out successfully.", "success")

    return redirect(url_for("homepage"))
