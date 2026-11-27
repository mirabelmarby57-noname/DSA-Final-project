
from functools import wraps
from pathlib import Path
import sqlite3

from flask import (
    Flask, flash, redirect, render_template,
    request, session, url_for
)

app = Flask(__name__)
app.secret_key = "change-this-secret-key-before-deployment"

DATABASE = Path(__file__).with_name("students.db")

# Admin credentials
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "password123"


# DATABASE CONNECTION
def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


# INITIALIZE DATABASE
def initialize_database():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS students (
                student_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                gpa REAL NOT NULL CHECK (gpa >= 0 AND gpa <= 4)
            )
        """)


# LOGIN REQUIRED
def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))

        return view(**kwargs)

    return wrapped_view


# GPA VALIDATION
def valid_gpa(value):
    try:
        number = float(value)
        return 0 <= number <= 4
    except (TypeError, ValueError):
        return False


# MAIN DASHBOARD
@app.route("/", methods=["GET", "POST"])
@login_required
def index():

    # ADD, UPDATE, AND REMOVE STUDENTS
    if request.method == "POST":

        action = request.form.get("action", "")

        # ADD STUDENT
        if action == "add":

            student_id = request.form.get("student_id", "").strip()
            name = request.form.get("name", "").strip()
            gpa = request.form.get("gpa", "").strip()

            if not student_id or not name or not gpa:
                flash("Error: All fields are required.", "error")

            elif not valid_gpa(gpa):
                flash(
                    "Error: Invalid GPA (must be between 0.00 and 4.00).",
                    "error"
                )

            else:
                try:
                    with get_db() as db:
                        db.execute(
                            """
                            INSERT INTO students
                            (student_id, name, gpa)
                            VALUES (?, ?, ?)
                            """,
                            (student_id, name, round(float(gpa), 2))
                        )

                    flash(
                        f"Success: Student '{name}' has been added.",
                        "success"
                    )

                except sqlite3.IntegrityError:
                    flash(
                        f"Error: Student ID '{student_id}' is already in use.",
                        "error"
                    )

        # UPDATE STUDENT
        elif action == "update":

            original_id = request.form.get("original_id", "").strip()
            new_id = request.form.get("student_id", "").strip()
            name = request.form.get("name", "").strip()
            gpa = request.form.get("gpa", "").strip()

            if not original_id or not new_id or not name or not gpa:
                flash("Error: All fields are required.", "error")

            elif not valid_gpa(gpa):
                flash(
                    "Error: Invalid GPA (must be between 0.00 and 4.00).",
                    "error"
                )

            else:
                try:
                    with get_db() as db:
                        cursor = db.execute(
                            """
                            UPDATE students
                            SET student_id = ?, name = ?, gpa = ?
                            WHERE student_id = ?
                            """,
                            (
                                new_id,
                                name,
                                round(float(gpa), 2),
                                original_id
                            )
                        )

                    if cursor.rowcount:
                        flash(
                            "Success: Record updated successfully.",
                            "success"
                        )
                    else:
                        flash(
                            "Error: Student record was not found.",
                            "error"
                        )

                except sqlite3.IntegrityError:
                    flash(
                        "Error: Student ID already exists.",
                        "error"
                    )

        # REMOVE STUDENT
        elif action == "remove":

            remove_id = request.form.get("remove_id", "").strip()

            with get_db() as db:
                cursor = db.execute(
                    "DELETE FROM students WHERE student_id = ?",
                    (remove_id,)
                )

            if cursor.rowcount:
                flash(
                    "Success: Student record removed.",
                    "success"
                )
            else:
                flash(
                    f"Not Found: Student ID '{remove_id}' does not exist.",
                    "error"
                )

        return redirect(
            url_for("index", sort=request.args.get("sort", "id"))
        )

    # SEARCH AND EDIT VARIABLES
    searched_student = None
    edit_student = None
    name_search_results = None

    action = request.args.get("action", "")

    # VIEW STUDENT BY ID
    if action == "view_id":

        search_id = request.args.get("search_id", "").strip()

        with get_db() as db:
            searched_student = db.execute(
                """
                SELECT student_id AS id, name, gpa
                FROM students
                WHERE student_id = ?
                """,
                (search_id,)
            ).fetchone()

        if searched_student is None:
            flash(
                f"Not Found: No record matches ID '{search_id}'.",
                "error"
            )

    # EDIT STUDENT
    elif action == "edit":

        edit_id = request.args.get("edit_id", "").strip()

        with get_db() as db:
            edit_student = db.execute(
                """
                SELECT student_id AS id, name, gpa
                FROM students
                WHERE student_id = ?
                """,
                (edit_id,)
            ).fetchone()

        if edit_student is None:
            flash(
                f"Not Found: ID '{edit_id}' does not exist.",
                "error"
            )

    # SEARCH USING ONE SEARCH BAR
    elif action == "search":

        search_query = request.args.get("search_query", "").strip()

        if search_query:

            with get_db() as db:

                # First, check for an exact Student ID match
                searched_student = db.execute(
                    """
                    SELECT student_id AS id, name, gpa
                    FROM students
                    WHERE student_id = ?
                    """,
                    (search_query,)
                ).fetchone()

                # If no ID matches, search by student name
                if searched_student is None:

                    name_search_results = db.execute(
                        """
                        SELECT student_id AS id, name, gpa
                        FROM students
                        WHERE name LIKE ? COLLATE NOCASE
                        ORDER BY name ASC
                        """,
                        (f"%{search_query}%",)
                    ).fetchall()

            if searched_student is not None:

                flash(
                    "Success: Student record found.",
                    "success"
                )

            elif name_search_results:

                flash(
                    f"Found {len(name_search_results)} matching record(s).",
                    "success"
                )

            else:

                name_search_results = None

                flash(
                    f"Not Found: No student matches '{search_query}'.",
                    "error"
                )

    # OLD NAME SEARCH SUPPORT
    elif action == "find_name":

        search_name = request.args.get("search_name", "").strip()

        with get_db() as db:
            name_search_results = db.execute(
                """
                SELECT student_id AS id, name, gpa
                FROM students
                WHERE name LIKE ? COLLATE NOCASE
                ORDER BY name ASC
                """,
                (f"%{search_name}%",)
            ).fetchall()

        if not name_search_results:
            flash(
                f"Not Found: No records match name '{search_name}'.",
                "error"
            )
            name_search_results = None

        else:
            flash(
                f"Found {len(name_search_results)} matching record(s).",
                "success"
            )

    # SORTING OPTIONS
    sort_by = request.args.get("sort", "id")

    sort_options = {
        "id": (
            "Student ID (Ascending)",
            "student_id ASC"
        ),

        "gpa": (
            "GPA (Highest to Lowest)",
            "gpa DESC, student_id ASC"
        ),

        "name": (
            "Name (Alphabetical A–Z)",
            "name COLLATE NOCASE ASC, student_id ASC"
        )
    }

    if sort_by not in sort_options:
        sort_by = "id"

    sort_label, order_clause = sort_options[sort_by]

    # DISPLAY STUDENT RECORDS
    with get_db() as db:
        display_list = db.execute(
            f"""
            SELECT student_id AS id, name, gpa
            FROM students
            ORDER BY {order_clause}
            """
        ).fetchall()

    # RENDER DASHBOARD
    return render_template(
        "index.html",
        username=session.get("username"),
        searched_student=searched_student,
        edit_student=edit_student,
        name_search_results=name_search_results,
        search_name=request.args.get(
            "search_query",
            request.args.get("search_name", "")
        ),
        display_list=display_list,
        sort_by=sort_by,
        sort_label=sort_label
    )


# LOGIN PAGE
@app.route("/login", methods=["GET", "POST"])
def login():

    if session.get("logged_in"):
        return redirect(url_for("index"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if (
            username == ADMIN_USERNAME
            and password == ADMIN_PASSWORD
        ):

            session.clear()
            session["logged_in"] = True
            session["username"] = username

            return redirect(url_for("index"))

        flash("Invalid username or password.", "error")

    return render_template("login.html")


# LOGOUT
@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# INITIALIZE DATABASE
initialize_database()


if __name__ == "__main__":
    app.run(debug=True)
