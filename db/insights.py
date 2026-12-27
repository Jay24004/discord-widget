"""Listening insights for the dashboard, computed from the user's own play history."""
from datetime import timedelta

CHART_DAYS = 14


async def get_listening_insights(pool, account_id, tz: str = "UTC") -> dict | None:
    """Returns daily and hourly listening, top artists and the numbers behind the facts."""
    try:
        totals = await pool.fetchrow(
            """
            SELECT COUNT(*) AS plays,
                   COUNT(*) FILTER (WHERE completed) AS finished,
                   COUNT(DISTINCT (played_at AT TIME ZONE $2)::date) AS active_days,
                   MIN(played_at AT TIME ZONE $2)::date AS since,
                   (NOW() AT TIME ZONE $2)::date AS today,
                   COALESCE(SUM(listened_seconds), 0) AS seconds
            FROM spotify_history WHERE account_id = $1;
            """,
            account_id, tz,
        )
        if not totals["plays"]:
            return None
        by_day = {
            r["day"]: r["seconds"]
            for r in await pool.fetch(
                """
                SELECT (played_at AT TIME ZONE $2)::date AS day, SUM(listened_seconds) AS seconds
                FROM spotify_history WHERE account_id = $1 GROUP BY day;
                """,
                account_id, tz,
            )
        }
        by_hour = {
            r["hour"]: r["seconds"]
            for r in await pool.fetch(
                """
                SELECT EXTRACT(HOUR FROM played_at AT TIME ZONE $2)::int AS hour, SUM(listened_seconds) AS seconds
                FROM spotify_history WHERE account_id = $1 GROUP BY hour;
                """,
                account_id, tz,
            )
        }
        artists = await pool.fetch(
            """
            SELECT a.name, a.image_url, COUNT(*) AS plays, SUM(h.listened_seconds) AS seconds,
                   (ARRAY_AGG(t.album_cover ORDER BY h.played_at DESC))[1] AS cover
            FROM spotify_history h
            JOIN spotify_tracks t ON t.spotify_id = h.track_id
            JOIN spotify_artists a ON a.spotify_id = t.artist_id
            WHERE h.account_id = $1
            GROUP BY a.spotify_id, a.name, a.image_url
            ORDER BY seconds DESC, plays DESC, a.name LIMIT 20;
            """,
            account_id,
        )
        artist_count = await pool.fetchval(
            """
            SELECT COUNT(DISTINCT t.artist_id) FROM spotify_history h
            JOIN spotify_tracks t ON t.spotify_id = h.track_id WHERE h.account_id = $1;
            """,
            account_id,
        )
        new_songs = await pool.fetchval(
            """
            SELECT COUNT(*) FROM (
                SELECT MIN(played_at) AS first_play FROM spotify_history
                WHERE account_id = $1 GROUP BY track_id
            ) f WHERE first_play > NOW() - INTERVAL '7 days';
            """,
            account_id,
        )
        repeat = await pool.fetchrow(
            """
            SELECT t.name, (h.played_at AT TIME ZONE $2)::date AS day, COUNT(*) AS plays
            FROM spotify_history h JOIN spotify_tracks t ON t.spotify_id = h.track_id
            WHERE h.account_id = $1
            GROUP BY t.spotify_id, t.name, day ORDER BY plays DESC, day DESC LIMIT 1;
            """,
            account_id, tz,
        )
    except Exception as e:
        print(f"Error computing listening insights: {e}")
        return None

    today = totals["today"]
    days = [today - timedelta(days=n) for n in range(CHART_DAYS - 1, -1, -1)]

    def week_total(weeks_ago: int) -> int:
        return sum(by_day.get(today - timedelta(days=weeks_ago * 7 + n), 0) for n in range(7))

    weekdays = [0] * 7
    for day, seconds in by_day.items():
        weekdays[day.weekday()] += seconds

    return {
        **dict(totals),
        "tz": tz,
        "daily": [(day, by_day.get(day, 0)) for day in days],
        "hourly": [by_hour.get(hour, 0) for hour in range(24)],
        "weekdays": weekdays,
        "this_week": week_total(0),
        "last_week": week_total(1),
        "best_day": max(by_day.items(), key=lambda d: d[1]),
        "artists": [dict(a) for a in artists],
        "artist_count": artist_count,
        "new_songs": new_songs,
        "repeat": dict(repeat),
    }
