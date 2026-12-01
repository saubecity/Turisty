import sqlite3
from fastapi import APIRouter, Depends, HTTPException, Query

from database.connection import get_db, get_db_dep

router = APIRouter(prefix="/attractions", tags=["attractions"])


@router.get("")
def list_attractions(
    type_attraction: str | None = None,
    status: str | None = Query(default="active"),
    max_price: float | None = Query(default=None, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    conn: sqlite3.Connection = Depends(get_db_dep),
):
    conn.row_factory = sqlite3.Row

    clauses = []
    params: list[object] = []

    if type_attraction is not None:
        clauses.append("TypeAttraction = ?")
        params.append(type_attraction)

    if status is not None:
        clauses.append("status = ?")
        params.append(status)

    if max_price is not None:
        clauses.append("PrixAttraction <= ?")
        params.append(max_price)

    sql = """
        SELECT
            IdAttraction,
            NameAttraction,
            AdresseAttraction,
            Description,
            date_debut,
            date_fin,
            TypeAttraction,
            PrixAttraction,
            MinAge,
            MaxAge,
            Latitude,
            Longitude,
            status,
            dataset_id
        FROM Attraction
    """

    if clauses:
        sql += " WHERE " + " AND ".join(clauses)

    sql += " ORDER BY IdAttraction ASC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    rows = conn.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


@router.get("/{attraction_id}")
def get_attraction(
    attraction_id: int,
    conn: sqlite3.Connection = Depends(get_db_dep),
):
    conn.row_factory = sqlite3.Row

    row = conn.execute(
        """
        SELECT
            IdAttraction,
            NameAttraction,
            AdresseAttraction,
            Description,
            date_debut,
            date_fin,
            TypeAttraction,
            PrixAttraction,
            MinAge,
            MaxAge,
            Latitude,
            Longitude,
            status,
            dataset_id
        FROM Attraction
        WHERE IdAttraction = ?
        """,
        (attraction_id,),
    ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Attraction not found")

    return dict(row)
