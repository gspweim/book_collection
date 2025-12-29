from flask import Flask, render_template, request, abort, redirect, url_for, flash
from db import get_db_connection
from urllib.parse import quote, unquote

app = Flask(__name__)
# Must be set for sessions / flash to work. Use a secure secret in production.
app.secret_key = "bill_replace_this_with_a_secure_random_value"

# --- Home route ---
@app.route('/')
def home():
    # Home page just shows all books (same as search with no filter)
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT b.id, b.title, c.medium_url , c.large_url
        FROM books b
        LEFT JOIN covers c ON b.cover_id = c.id
    """)
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('results.html', books=results)

# --- Search route ---
@app.route('/search')
def search_books():
    search_term = request.args.get('q', '')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT b.id, b.title, c.medium_url, c.large_url
        FROM books b
        LEFT JOIN covers c ON b.cover_id = c.id
        WHERE b.title LIKE %s
    """, (f"%{search_term}%",))
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('results.html', books=results)

# --- Genres route ---
@app.route('/genres')
def genres():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT DISTINCT s.name, s.ranking FROM subjects s ORDER BY s.ranking")
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('genres.html', genres=results)

# --- Authors route ---
@app.route('/authors')
def authors():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT DISTINCT a.name FROM authors a ORDER BY 
        SUBSTRING_INDEX(a.name, ' ', -1),   -- last name
        SUBSTRING_INDEX(a.name, ' ', 1)    -- first name
        """)
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('authors.html', authors=results)

# --- Search by Genre ---
@app.route('/search/genre/<genre>')
def search_by_genre(genre):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    #in the future b.id may fail since their is b.book_key fuied
    cursor.execute("""
        SELECT b.id, b.title, c.medium_url, c.large_url
        FROM books b
        JOIN book_subjects bs ON b.id = bs.book_key
        JOIN subjects s ON s.id = bs.subject_id
        LEFT JOIN covers c ON b.cover_id = c.id
        WHERE s.name = %s
    """, (genre,))
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('results.html', books=results)

# --- Search by Author ---
@app.route('/search/author/<author>')
def search_by_author(author):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT b.id, b.title, c.medium_url, c.large_url
        FROM books b
        JOIN book_authors ba ON b.id = ba.book_key
        JOIN authors a ON a.id = ba.author_id
        LEFT JOIN covers c ON b.cover_id = c.id
        WHERE a.name = %s
    """, (author,))
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('results.html', books=results)

# --- do the set location stuff
@app.route('/set-location', methods=['GET', 'POST'])
def set_location():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        room = request.form.get('room')
        book_shelf = request.form.get('book_shelf')
        shelf = request.form.get('shelf')

        # Get all selected book IDs
        selected_books = request.form.getlist('set_books')

        if selected_books and book_shelf:  # require at least book_shelf
            format_strings = ','.join(['%s'] * len(selected_books))
            query = f"""
                UPDATE books
                SET room = %s, book_shelf = %s, shelf = %s
                WHERE id IN ({format_strings})
            """
            params = [room, book_shelf, shelf] + selected_books
            cursor.execute(query, params)
            conn.commit()

    # Now fetch all books with no book_shelf
    cursor.execute("""
        SELECT b.id, b.title, b.room, c.large_url,
               GROUP_CONCAT(DISTINCT a.name ORDER BY a.name SEPARATOR ', ') as authors,
               GROUP_CONCAT(DISTINCT s.name ORDER BY s.name SEPARATOR ', ') as subjects
        FROM books b
        LEFT JOIN covers c ON b.cover_id = c.id
        LEFT JOIN book_authors ba ON b.id = ba.book_key
        LEFT JOIN authors a ON ba.author_id = a.id
        LEFT JOIN book_subjects bs ON b.id = bs.book_key
        LEFT JOIN subjects s ON bs.subject_id = s.id
        WHERE b.book_shelf IS NULL OR b.book_shelf = ''
        GROUP BY b.id
        ORDER BY authors ASC, b.title ASC, MIN(s.name) ASC
    """)
    results = cursor.fetchall()

    cursor.close()
    conn.close()
    return render_template('set_location.html', books=results)

@app.route('/book/<int:book_id>')
def book_detail(book_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT b.id, b.title, b.book_key, b.publish_date, b.room, b.book_shelf, b.shelf,
               b.number_of_pages, b.record_url,
               c.large_url, c.medium_url,
               p.name AS publisher
        FROM books b
        LEFT JOIN covers c ON b.cover_id = c.id
        LEFT JOIN publishers p ON b.publisher_id = p.id
        WHERE b.id = %s
    """, (book_id,))
    book = cursor.fetchone()

    if not book:
        cursor.close()
        conn.close()
        abort(404)

    # get authors
    cursor.execute("""
        SELECT a.name
        FROM authors a
        JOIN book_authors ba ON a.id = ba.author_id
        WHERE ba.book_key = %s
        ORDER BY a.name
    """, (book_id,))
    authors = [r['name'] for r in cursor.fetchall()]

    # get subjects (genres)
    cursor.execute("""
        SELECT s.name
        FROM subjects s
        JOIN book_subjects bs ON s.id = bs.subject_id
        WHERE bs.book_key = %s
        ORDER BY s.ranking
    """, (book_id,))
    subjects = [r['name'] for r in cursor.fetchall()]

    cursor.close()
    conn.close()

    return render_template('book_detail.html',
                           book=book,
                           authors=authors,
                           subjects=subjects)

@app.route("/place-books", methods=["GET", "POST"])
def place_books():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        # Update a single book’s location
        book_id = request.form.get("book_id")
        room = request.form.get("room")
        book_shelf = request.form.get("book_shelf")
        shelf = request.form.get("shelf")

        update_query = """
            UPDATE books
            SET room = %s, book_shelf = %s, shelf = %s
            WHERE id = %s
        """
        cursor.execute(update_query, (room, book_shelf, shelf, book_id))
        conn.commit()

        flash(f"Saved book #{book_id}", "success")
        return redirect(url_for("place_books"))

    # Fetch all books, even those missing subjects/authors/covers
    query = """
    SELECT
        b.id,
        b.title,
        b.room,
        b.book_shelf,
        b.shelf,
        c.medium_url,
        c.large_url,
        cs.name AS curated_subject,
        a.name AS author
    FROM books b
    LEFT JOIN book_subjects bs ON b.id = bs.book_key
    LEFT JOIN subjects s ON s.id = bs.subject_id
    LEFT JOIN curated_subjects cs ON cs.id = s.curated_id
    LEFT JOIN book_authors ba ON b.id = ba.book_key
    LEFT JOIN authors a ON a.id = ba.author_id
    LEFT JOIN covers c ON b.cover_id = c.id
    WHERE b.book_shelf IS NULL OR b.book_shelf = ''
    GROUP BY
        b.id,
        b.title,
        b.room,
        b.book_shelf,
        b.shelf,
        c.medium_url,
        c.large_url,
        cs.name,
        a.name
    ORDER BY
        cs.name IS NULL,    -- puts NULL ("No Subject") at top
        cs.name,
        b.room,
        SUBSTRING_INDEX(a.name, ' ', -1),   -- last name
        SUBSTRING_INDEX(a.name, ' ', 1),    -- first name
        author,
        b.title;
    """

    cursor.execute(query)
    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    # Group books by curated subject (or fallback)
    subjects = {}
    
    for row in rows:
        subj = row["curated_subject"] or "No Subject"
    
        if subj not in subjects:
            subjects[subj] = []
    
        subjects[subj].append(row)
    
    # ---- REMOVE books from "No Subject" if they have ANY curated subject ----
    if "No Subject" in subjects:
        # Build a set of IDs that have curated subjects
        curated_book_ids = set()
        for sname, books in subjects.items():
            if sname != "No Subject":
                for b in books:
                    curated_book_ids.add(b["id"])
    
        # Filter No Subject list
        subjects["No Subject"] = [
            b for b in subjects["No Subject"]
            if b["id"] not in curated_book_ids
        ]
    
        # If empty, remove category entirely
        if not subjects["No Subject"]:
            del subjects["No Subject"]
    
    # ---- Sort subjects: No Subject LAST ----
    subjects = dict(
        sorted(
            subjects.items(),
            key=lambda x: (x[0] == "No Subject", x[0].lower())
        )
    )

    return render_template(
        "place_books.html",
        subjects=subjects
    )



if __name__ == '__main__':
    app.run(debug=True)

