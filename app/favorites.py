import sqlite3
from fastapi import APIRouter, HTTPException, Request
from app.users import db, require_user

BOOKS_DB = "data/books.db"
router = APIRouter()
rec = None          # este setat din main.py


def _books(ids):
    if not ids:
        return []
    con = sqlite3.connect(BOOKS_DB)
    con.row_factory = sqlite3.Row
    try:
        marks = ",".join("?" * len(ids))
        rows = con.execute(
            f"""SELECT rowid AS id, title, author, avg_rating, num_pages, language, genres_clean
                FROM books WHERE rowid IN ({marks})""", ids).fetchall()
    finally:
        con.close()
    return [dict(r) for r in rows]


def _favorite_ids(user_id):
    with db() as con:
        rows = con.execute(
            "SELECT book_id FROM favorites WHERE user_id = ? ORDER BY created_at DESC, rowid DESC",
            (user_id,)).fetchall()
    return [r["book_id"] for r in rows]


@router.get("/api/favorites/ids")
def favorite_ids(request: Request):
    user = require_user(request)
    return {"ids": _favorite_ids(user["id"])}


@router.get("/api/favorites")
def list_favorites(request: Request):
    user = require_user(request)
    ids = _favorite_ids(user["id"])
    by_id = {b["id"]: b for b in _books(ids)}
    return {"ids": ids, "items": [by_id[i] for i in ids if i in by_id]}


@router.get("/api/favorites/recommend")
def recommend_from_favorites(request: Request, n: int = 10):
    user = require_user(request)
    idxs = [i - 1 for i in _favorite_ids(user["id"]) if 0 <= i - 1 < len(rec.df)]
    if not idxs:
        return []
    return rec.by_books(idxs, max(1, min(n, 30)))


@router.post("/api/favorites/{book_id}")
def add_favorite(book_id: int, request: Request):
    user = require_user(request)
    if not _books([book_id]):
        raise HTTPException(404, "Carte inexistentă")
    with db() as con:
        con.execute("INSERT OR IGNORE INTO favorites (user_id, book_id) VALUES (?, ?)",
                    (user["id"], book_id))
    return {"ok": True}


@router.delete("/api/favorites/{book_id}")
def remove_favorite(book_id: int, request: Request):
    user = require_user(request)
    with db() as con:
        con.execute("DELETE FROM favorites WHERE user_id = ? AND book_id = ?",
                    (user["id"], book_id))
    return {"ok": True}