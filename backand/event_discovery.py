from datetime import date, timedelta

from flask import Blueprint, render_template, request
from backend.database import get_database_connection

event_routes = Blueprint("events", __name__)
CITIES = ("Rawalpindi", "Islamabad", "Lahore", "Karachi")


def _event_price_expression(cursor):
    """Return a safe SQL expression for the lowest ticket price if schema supports it."""
    try:
        cursor.execute("SHOW COLUMNS FROM ticket_types")
        rows = cursor.fetchall()
        columns = {
            row.get("Field") if isinstance(row, dict) else row[0]
            for row in rows
        }
        if {"event_id", "price"}.issubset(columns):
            return "(SELECT MIN(tt.price) FROM ticket_types tt WHERE tt.event_id = e.id) AS starting_price"
    except Exception:
        pass
    return "NULL AS starting_price"


def fetch_published_events(limit=12, filters=None):
    connection = get_database_connection()
    if connection is None:
        return [], "The event database is temporarily unavailable."
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        price_expression = _event_price_expression(cursor)
        popularity_join = ""
        popularity_order = "e.event_date ASC"
        try:
            cursor.execute("SHOW COLUMNS FROM bookings")
            booking_rows = cursor.fetchall()
            booking_columns = {
                row.get("Field") if isinstance(row, dict) else row[0]
                for row in booking_rows
            }
            if "event_id" in booking_columns:
                popularity_join = """
                    LEFT JOIN (
                        SELECT event_id, COUNT(*) AS booking_count
                        FROM bookings GROUP BY event_id
                    ) popularity ON popularity.event_id = e.id
                """
                if (filters or {}).get("collection") == "popular":
                    popularity_order = "COALESCE(popularity.booking_count, 0) DESC, e.event_date ASC"
        except Exception:
            pass
        conditions = ["e.status = 'published'", "e.event_date >= NOW()"]
        params = []
        filters = filters or {}
        search = (filters.get("search") or "").strip()
        city = (filters.get("city") or "").strip()
        category = (filters.get("category") or "").strip()
        chosen_date = (filters.get("date") or "").strip()
        collection = (filters.get("collection") or "").strip().lower()

        if search:
            conditions.append("(e.title LIKE %s OR e.description LIKE %s)")
            params.extend([f"%{search}%", f"%{search}%"])
        if city in CITIES:
            conditions.append("v.city = %s")
            params.append(city)
        if category.isdigit():
            conditions.append("e.category_id = %s")
            params.append(int(category))
        if chosen_date:
            try:
                parsed = date.fromisoformat(chosen_date)
                conditions.append("DATE(e.event_date) = %s")
                params.append(parsed)
            except ValueError:
                chosen_date = ""

        if filters.get("weekend") == "yes":
            today = date.today()
            saturday = today - timedelta(days=(today.weekday() - 5) % 7)
            monday = saturday + timedelta(days=2)
            conditions.append("e.event_date >= %s AND e.event_date < %s")
            params.extend([saturday, monday])

        if collection == "galas":
            conditions.append("(LOWER(c.name) LIKE '%gala%' OR LOWER(e.title) LIKE '%gala%')")
        elif collection == "special":
            conditions.append("(LOWER(e.title) LIKE '%special%' OR LOWER(c.name) LIKE '%festival%' OR LOWER(c.name) LIKE '%entertainment%')")
        elif collection == "music":
            conditions.append("(LOWER(c.name) LIKE '%music%' OR LOWER(e.title) LIKE '%concert%')")

        query = f"""
            SELECT e.id, e.title, e.description, e.event_date, e.end_date, e.image,
                   c.name AS category_name, v.name AS venue_name,
                   v.address AS venue_address, v.city AS city,
                   {price_expression}
            FROM events e
            LEFT JOIN categories c ON e.category_id = c.id
            LEFT JOIN venues v ON e.venue_id = v.id
            {popularity_join}
            WHERE {" AND ".join(conditions)}
            ORDER BY {popularity_order}
            LIMIT %s
        """
        params.append(max(1, min(int(limit), 100)))
        cursor.execute(query, params)
        events = cursor.fetchall()
        image_choices = {
            "music": "https://images.unsplash.com/photo-1501386761578-eac5c94b800a?auto=format&fit=crop&w=1000&q=80",
            "concert": "https://images.unsplash.com/photo-1506157786151-b8491531f063?auto=format&fit=crop&w=1000&q=80",
            "technology": "https://images.unsplash.com/photo-1540575467063-178a50c2df87?auto=format&fit=crop&w=1000&q=80",
            "business": "https://images.unsplash.com/photo-1511795409834-ef04bbd61622?auto=format&fit=crop&w=1000&q=80",
            "sports": "https://images.unsplash.com/photo-1461896836934-ffe607ba8211?auto=format&fit=crop&w=1000&q=80",
            "food": "https://images.unsplash.com/photo-1555939594-58d7cb561ad1?auto=format&fit=crop&w=1000&q=80",
            "festival": "https://images.unsplash.com/photo-1492684223066-81342ee5ff30?auto=format&fit=crop&w=1000&q=80",
            "gala": "https://images.unsplash.com/photo-1511795409834-ef04bbd61622?auto=format&fit=crop&w=1000&q=80",
        }
        default_image = "https://images.unsplash.com/photo-1492684223066-81342ee5ff30?auto=format&fit=crop&w=1000&q=80"
        for event in events:
            text = f"{event.get('category_name') or ''} {event.get('title') or ''}".lower()
            event["image_url"] = next(
                (url for keyword, url in image_choices.items() if keyword in text),
                default_image,
            )
        return events, None
    except Exception as exc:
        print("Event discovery error:", exc)
        return [], "Events could not be loaded. Please try again."
    finally:
        if cursor:
            cursor.close()
        connection.close()


@event_routes.route("/events")
def explore_events():
    connection = get_database_connection()
    categories = []
    if connection:
        cur = None
        try:
            cur = connection.cursor(dictionary=True)
            cur.execute("SELECT id, name FROM categories ORDER BY name")
            categories = cur.fetchall()
        except Exception as exc:
            print("Category loading error:", exc)
        finally:
            if cur:
                cur.close()
            connection.close()

    filters = {
        "search": request.args.get("search", ""),
        "city": request.args.get("city", ""),
        "category": request.args.get("category", ""),
        "date": request.args.get("date", ""),
        "weekend": request.args.get("weekend", ""),
        "collection": request.args.get("collection", ""),
    }
    events, error_message = fetch_published_events(limit=100, filters=filters)
    return render_template(
        "events.html", events=events, categories=categories,
        selected_city=filters["city"], selected_category=filters["category"],
        selected_date=filters["date"], search_query=filters["search"],
        weekend=filters["weekend"], collection=filters["collection"],
        error_message=error_message,
    )
