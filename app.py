from flask_wtf.csrf import CSRFProtect
from flask import Flask, render_template, request, redirect, url_for, session, flash
from database import get_db_connection, init_db
from config import SECRET_KEY
import sqlite3
from werkzeug.security import (generate_password_hash, check_password_hash)

app = Flask(__name__)
init_db()
app.secret_key = SECRET_KEY
csrf = CSRFProtect(app)


"""

################################################################################################
#                                        routes                                                #
################################################################################################

"""

@app.route("/")
def index():
       return render_template("index.html")


@app.route("/sign_in")
def sign_in():
    return render_template("sign_in.html")

@app.route("/sign_up")
def sign_up():
    return render_template("sign_up.html")

@app.route("/logout", methods = ["POST"])
def logout():
    session.clear()
    flash("successfully quit!")
    return redirect(url_for("sign_in"))


@app.route("/make_sign_up", methods = ["POST"])
def make_sign_up():
    username = request.form.get("username_f")
    password = request.form.get("password_f")
    email = request.form.get("email_f")
    
    if not username or not password or not email:
        flash("All fields are required.")
        return redirect(url_for("sign_up"))
    if len(username) > 50:
        flash("username is too long.")
        return redirect(url_for("sign_up"))

    if len(email) > 254:
        flash("email is too long.")
        return redirect(url_for("sign_up"))

    if len(password) < 8:
        flash("password must be at least 8 chracters")
        return redirect(url_for("sign_up"))
    
    if len(password) > 128:
        flash("password is too long")
        return redirect(url_for("sign_up"))
    
    password_hash = generate_password_hash(password)

    connection = get_db_connection()

    try:
        connection.execute("INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)", (username, email, password_hash))
        connection.commit()
        return render_template("sign_in.html") 

    except sqlite3.IntegrityError:
        return "this email already registered."
    finally:
        connection.close()



@app.route("/check_sign_in", methods = ["POST"])
def check_sign_in():

    username = request.form.get("username_f")
    password = request.form.get("password_f")
    if not username or not password:
        flash("username and password are required.")
        return redirect(url_for("sign_in"))

    if len(username) > 50:
        flash("invalid username or password.")
        return redirect(url_for("sign_in"))

    if len(password) > 128:
        flash("invalid username or password.")
        return redirect(url_for("sign_in"))

    return check_sign_in_db(username, password)

@app.route("/article_path")
def article_path():
    user = session["user_id"]
    return render_template("make_article.html", User = user)

@app.route("/make_article", methods = ["POST"])
def make_article():
    
    title = request.form.get("title_f", "").strip()
    content = request.form.get("content_f", "").strip()
    user_id = session.get("user_id")

    if not title or not content:
        flash("عنوان و محتوای مقاله نباید خالی باشد.")
        return redirect(url_for("articles"))
    if len(title) > 100:
        flash("طول عنوان بهتره کمتر از ۱۰۰ کاراکتر باشه")
        return redirect(url_for("articles"))

        if len(content) > 20000:
            flash("طول عنوان مقاله نباید بیشتر از ۲۰۰۰۰ کاراکتر باشد.")
            return redirect(url_for("articles"))

    if user_id is not None:
        make_article_db(user_id, title, content)
        return redirect(url_for("articles"))



    

@app.route("/delete_article/<int:article_id>", methods = ["POST"])
def delete_article_route(article_id):
    user_id = session.get("user_id")
    if user_id is None:
        return redirect(url_for("sign_in"))
    delete = delete_article_db(article_id, user_id)
    if delete :
        flash("article deleted successfully.")
    else:
        flash("article not found or access denied.")
    return redirect(url_for("articles"))

@app.route("/edit_article/<int:article_id>", methods = ["GET"])
def edit_article_route(article_id):
    user_id = session.get("user_id")
    if user_id is None:
        return redirect(url_for("sign_in"))
    article = get_article(article_id, user_id)
    if article is None:
        return redirect(url_for("articles"))

    return render_template("edit_article.html", article = article)

@app.route("/update_article/<int:article_id>", methods = ["POST"])
def update_article_route(article_id):
    title = request.form.get("title")
    content = request.form.get("content")
    user_id = session.get("user_id")
    if user_id is None:
        return redirect(url_for("sign_in"))
    update = update_article_db(article_id, user_id, title, content)
    if update:
        flash("article updated successfully.")
    else:
        flash("article not found or access denied.")
    return redirect(url_for("articles"))

@app.route("/articles")
def articles():
    user_id = session.get("user_id")
    user = session.get("username")
    if user_id is None:
        return redirect(url_for("sign_in"))
    articles = get_all_articles(user_id)
    return render_template("articls.html", articles = articles, user = user)

@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404
@app.errorhandler(500)
def internall_server_error(error):
    return render_template("500.html"), 500
"""
#########################################################
#                    functions                          #
#########################################################
"""
def get_all_articles(user_id):
    """ This function gets users articles. """

    connection = get_db_connection()
    try:
        articles = connection.execute("""
        SELECT * FROM articles
        WHERE user_id = ?
        ORDER BY created_at DESC
                           """,
                                      (user_id,)
                                      ).fetchall()
        return articles
    finally:
        connection.close()

def get_article(article_id, user_id):
    connection = get_db_connection()
    try:
        article = connection.execute("""
        SELECT * FROM articles
        WHERE id = ? AND user_id = ?
                                    """,(article_id, user_id)
                                    ).fetchone()
        return article
    finally:
        connection.close()


def delete_article_db(article_id, user_id):
    connection = get_db_connection()
    try:
        cursor = connection.execute("""
        DELETE FROM articles
        WHERE id = ? AND user_id = ?
                                     """,
                                     (article_id, user_id)
                                     )
        connection.commit()
        return cursor.rowcount > 0
    finally:
        connection.close()

def update_article_db(article_id, user_id, title, content):
    connection = get_db_connection()
    try:
        cursor = connection.execute("""
        UPDATE articles
        set title = ?, content = ?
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

def make_article_db(user_id, title, content):
    connection = get_db_connection()
    try:
        connection.execute("""INSERT INTO articles (title, content, user_id) VALUES
                           (?, ?, ?)""",
                           (title, content, user_id)
                           )
        connection.commit()
    finally:
        connection.close()
def check_sign_in_db(username, password):
        connection = get_db_connection()

        try:
            user = connection.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

            if user and check_password_hash(user["password_hash"], password):
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                return redirect(url_for("articles"))
            flash("username or password incorrect.")
            return redirect(url_for("sign_in"))
        finally:
            connection.close()


if __name__ == "__main__":
    app.run(debug = True)
