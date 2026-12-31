from flask import Flask, render_template, request, redirect, url_for, session, flash
from database import get_db_connection, init_db
from config import SECRET_KEY
import sqlite3
from werkzeug.security import (generate_password_hash, check_password_hash)


app = Flask(__name__)
init_db()
app.secret_key = SECRET_KEY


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



@app.route("/make_sign_up", methods = ["POST"])
def make_sign_up():
    username = request.form.get("username_f")
    password = request.form.get("password_f")
    email = request.form.get("email_f")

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

    connection = get_db_connection()

    try:
        user = connection.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return render_template("make_article.html", User = user["id"])
        flash("username or password incorrect.")
        return redirect(url_for("sign_in"))
    finally:
        connection.close()


@app.route("/make_article", methods = ["POST"])
def make_article():
    
    title = request.form.get("title_f")
    content = request.form.get("content_f")
    user_id = session.get("user_id")

    if session.get("user_id"):
        connection = get_db_connection()
        try:
            connection.execute("""INSERT INTO articles (title, content, user_id) VALUES
                               (?, ?, ?)""",
                               (title, content, user_id)
                               )
            connection.commit()
            return redirect(url_for("articles"))
        finally:
            connection.close()
    else:
        return redirect(url_for("sign_in"))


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
    articles = get_all_articles(user_id)
    return render_template("articls.html", articles = articles, user = user)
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
    finally:
        connection.close()


if __name__ == "__main__":
    app.run(debug = True)
