import sqlite3
import logging

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash
)
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from database import get_db_connection, init_db
from config import SECRET_KEY


# --------------------------------------------------
# App configuration
# --------------------------------------------------

app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = True  # HTTPS required

csrf = CSRFProtect(app)

logging.basicConfig(level=logging.INFO)

init_db()


# --------------------------------------------------
# Constants
# --------------------------------------------------

MAX_USERNAME_LENGTH = 50
MAX_EMAIL_LENGTH = 254
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
MAX_TITLE_LENGTH = 100
MAX_CONTENT_LENGTH = 20000


# --------------------------------------------------
# Helper: Authentication
# --------------------------------------------------

def login_required():
    user_id = session.get("user_id")

    if user_id is None:
        flash("Please sign in first.", "warning")
        return None

    return user_id


# --------------------------------------------------
# Routes
# --------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/sign_in")
def sign_in():
    return render_template("sign_in.html")


@app.route("/sign_up")
def sign_up():
    return render_template("sign_up.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Successfully logged out.", "success")
    return redirect(url_for("sign_in"))


# --------------------------------------------------
# Sign up
# --------------------------------------------------

@app.route("/make_sign_up", methods=["POST"])
def make_sign_up():

    username = request.form.get("username_f", "").strip()
    password = request.form.get("password_f", "")
    email = request.form.get("email_f", "").strip().lower()

    if not username or not password or not email:
        flash("All fields are required.", "error")
        return redirect(url_for("sign_up"))

    if len(username) > MAX_USERNAME_LENGTH:
        flash("Username is too long.", "error")
        return redirect(url_for("sign_up"))

    if len(email) > MAX_EMAIL_LENGTH or "@" not in email:
        flash("Invalid email address.", "error")
        return redirect(url_for("sign_up"))

    if len(password) < MIN_PASSWORD_LENGTH:
        flash("Password must be at least 8 characters.", "error")
        return redirect(url_for("sign_up"))

    if len(password) > MAX_PASSWORD_LENGTH:
        flash("Password is too long.", "error")
        return redirect(url_for("sign_up"))

    password_hash = generate_password_hash(password)

    connection = get_db_connection()

    try:
        connection.execute(
            """
            INSERT INTO users (username, email, password_hash)
            VALUES (?, ?, ?)
            """,
            (username, email, password_hash)
        )

        connection.commit()

        flash("Registration successful. Please sign in.", "success")
        return redirect(url_for("sign_in"))

    except sqlite3.IntegrityError:
        connection.rollback()
        flash("Username or email is already registered.", "error")
        return redirect(url_for("sign_up"))

    except Exception:
        connection.rollback()
        app.logger.exception("Registration failed")
        flash("An internal error occurred.", "error")
        return redirect(url_for("sign_up"))

    finally:
        connection.close()


# --------------------------------------------------
# Sign in
# --------------------------------------------------

@app.route("/check_sign_in", methods=["POST"])
def check_sign_in():

    username = request.form.get("username_f", "").strip()
    password = request.form.get("password_f", "")

    if not username or not password:
        flash("Username and password are required.", "error")
        return redirect(url_for("sign_in"))

    if len(username) > MAX_USERNAME_LENGTH or len(password) > MAX_PASSWORD_LENGTH:
        flash("Invalid username or password.", "error")
        return redirect(url_for("sign_in"))

    return check_sign_in_db(username, password)


def check_sign_in_db(username, password):

    connection = get_db_connection()

    try:
        user = connection.execute(
            """
            SELECT id, username, password_hash
            FROM users
            WHERE username = ?
            """,
            (username,)
        ).fetchone()

        if user and check_password_hash(user["password_hash"], password):

            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]

            flash("Welcome back!", "success")
            return redirect(url_for("articles"))

        flash("Username or password incorrect.", "error")
        return redirect(url_for("sign_in"))

    finally:
        connection.close()


# --------------------------------------------------
# Create article page
# --------------------------------------------------

@app.route("/article_path")
def article_path():

    user_id = login_required()

    if user_id is None:
        return redirect(url_for("sign_in"))

    return render_template(
        "make_article.html",
        User=session.get("username")
    )


# --------------------------------------------------
# Create article
# --------------------------------------------------

@app.route("/make_article", methods=["POST"])
def make_article():

    user_id = login_required()

    if user_id is None:
        return redirect(url_for("sign_in"))

    title = request.form.get("title_f", "").strip()
    content = request.form.get("content_f", "").strip()

    if not title or not content:
        flash("Title and content cannot be empty.", "error")
        return redirect(url_for("article_path"))

    if len(title) > MAX_TITLE_LENGTH:
        flash("Title is too long.", "error")
        return redirect(url_for("article_path"))

    if len(content) > MAX_CONTENT_LENGTH:
        flash("Content is too long.", "error")
        return redirect(url_for("article_path"))

    try:
        make_article_db(user_id, title, content)
        flash("Article created successfully.", "success")

    except Exception:
        app.logger.exception("Article creation failed")
        flash("Could not create article.", "error")

    return redirect(url_for("articles"))


# --------------------------------------------------
# Delete article
# --------------------------------------------------

@app.route("/delete_article/<int:article_id>", methods=["POST"])
def delete_article_route(article_id):

    user_id = login_required()

    if user_id is None:
        return redirect(url_for("sign_in"))

    try:
        deleted = delete_article_db(article_id, user_id)

        if deleted:
            flash("Article deleted successfully.", "success")
        else:
            flash("Article not found or access denied.", "error")

    except Exception:
        app.logger.exception("Article deletion failed")
        flash("Could not delete article.", "error")

    return redirect(url_for("articles"))


# --------------------------------------------------
# Edit article page
# --------------------------------------------------

@app.route("/edit_article/<int:article_id>")
def edit_article_route(article_id):

    user_id = login_required()

    if user_id is None:
        return redirect(url_for("sign_in"))

    article = get_article(article_id, user_id)

    if article is None:
        flash("Article not found or access denied.", "error")
        return redirect(url_for("articles"))

    return render_template("edit_article.html", article=article)


# --------------------------------------------------
# Update article
# --------------------------------------------------

@app.route("/update_article/<int:article_id>", methods=["POST"])
def update_article_route(article_id):

    user_id = login_required()

    if user_id is None:
        return redirect(url_for("sign_in"))

    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()

    if not title or not content:
        flash("Title and content cannot be empty.", "error")
        return redirect(url_for("edit_article_route", article_id=article_id))

    if len(title) > MAX_TITLE_LENGTH:
        flash("Title is too long.", "error")
        return redirect(url_for("edit_article_route", article_id=article_id))

    if len(content) > MAX_CONTENT_LENGTH:
        flash("Content is too long.", "error")
        return redirect(url_for("edit_article_route", article_id=article_id))

    try:
        updated = update_article_db(
            article_id, user_id, title, content
        )

        if updated:
            flash("Article updated successfully.", "success")
        else:
            flash("Article not found or access denied.", "error")

    except Exception:
        app.logger.exception("Article update failed")
        flash("Could not update article.", "error")

    return redirect(url_for("articles"))


# --------------------------------------------------
# Articles
# --------------------------------------------------

@app.route("/articles")
def articles():

    user_id = login_required()

    if user_id is None:
        return redirect(url_for("sign_in"))

    user = session.get("username")
    all_articles = get_all_articles(user_id)

    return render_template(
        "articls.html",
        articles=all_articles,
        user=user
    )


# --------------------------------------------------
# Database functions
# --------------------------------------------------

def get_all_articles(user_id):

    connection = get_db_connection()

    try:
        return connection.execute(
            """
            SELECT * FROM articles
            WHERE user_id = ?
            ORDER BY created_at DESC
            """,
            (user_id,)
        ).fetchall()

    finally:
        connection.close()


def get_article(article_id, user_id):

    connection = get_db_connection()

    try:
        return connection.execute(
            """
            SELECT * FROM articles
            WHERE id = ? AND user_id = ?
            """,
            (article_id, user_id)
        ).fetchone()

    finally:
        connection.close()


def make_article_db(user_id, title, content):

    connection = get_db_connection()

    try:
        connection.execute(
            """
            INSERT INTO articles (title, content, user_id)
            VALUES (?, ?, ?)
            """,
            (title, content, user_id)
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def delete_article_db(article_id, user_id):

    connection = get_db_connection()

    try:
        cursor = connection.execute(
            """
            DELETE FROM articles
            WHERE id = ? AND user_id = ?
            """,
            (article_id, user_id)
        )

        connection.commit()
        return cursor.rowcount > 0

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def update_article_db(article_id, user_id, title, content):

    connection = get_db_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE articles
            SET title = ?, content = ?
            WHERE id = ? AND user_id = ?
            """,
            (title, content, article_id, user_id)
        )

        connection.commit()
        return cursor.rowcount > 0

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# --------------------------------------------------
# Error handlers
# --------------------------------------------------

@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404


@app.errorhandler(500)
def internal_server_error(error):
    app.logger.exception("Internal server error")
    return render_template("500.html"), 500


# --------------------------------------------------
# Run
# --------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True)

