"""The "Your listening" part of the dashboard: headline numbers, charts and facts."""
import html

WEEKDAYS = ["Mondays", "Tuesdays", "Wednesdays", "Thursdays", "Fridays", "Saturdays", "Sundays"]


def duration(seconds) -> str:
    seconds = int(seconds or 0)
    if seconds < 60:
        return f"{seconds} sec"
    hours, minutes = divmod(seconds // 60, 60)
    return f"{hours}h {minutes}m" if hours else f"{minutes} min"


def count(n, noun: str) -> str:
    n = n or 0
    return f"{n:,} {noun}" if n == 1 else f"{n:,} {noun}s"


def _date(day) -> str:
    return f"{day.day} {day:%b}"


def build_facts(stats: dict, data: dict) -> list[str]:
    """Plain-language facts. Each needs enough history to mean something, or it is left out."""
    facts = []
    plays, active_days = data["plays"], data["active_days"]
    history_days = (data["today"] - data["since"]).days + 1

    if history_days >= 14 and data["last_week"]:
        change = round((data["this_week"] / data["last_week"] - 1) * 100)
        if change:
            facts.append(f"You listened {abs(change)}% {'more' if change > 0 else 'less'} in the last 7 days than in the 7 before.")
    if plays >= 20:
        hour = max(range(24), key=lambda h: data["hourly"][h])
        facts.append(f"Your peak listening hour is {hour:02d}:00 to {(hour + 1) % 24:02d}:00.")
        facts.append(f"You play {round(data['finished'] / plays * 100)}% of songs to the end.")
    if history_days >= 14 and active_days >= 7:
        facts.append(f"You listen most on {WEEKDAYS[data['weekdays'].index(max(data['weekdays']))]}.")
    if data["repeat"]["plays"] >= 3:
        facts.append(f"Your biggest repeat was {data['repeat']['name']}, played {data['repeat']['plays']} times on {_date(data['repeat']['day'])}.")
    if active_days >= 2:
        day, seconds = data["best_day"]
        facts.append(f"Your biggest day was {_date(day)}, with {duration(seconds)} of music.")
        facts.append(f"On days you listen, you average {duration(data['seconds'] / active_days)}.")
    if history_days > 7 and data["new_songs"]:
        facts.append(f"You played {count(data['new_songs'], 'song')} for the first time in the last 7 days.")
    if data["artist_count"] >= 3 and plays >= 20:
        top = data["artists"][0]
        facts.append(f"{top['name']} makes up {round(top['seconds'] / max(1, data['seconds']) * 100)}% of your listening time.")
    if stats.get("longest_session_seconds"):
        facts.append(f"Your longest session lasted {duration(stats['longest_session_seconds'])}.")
    facts.append(f"You've listened to {count(data['artist_count'], 'artist')} since {_date(data['since'])}.")
    return facts


def _bar_chart(title: str, bars: list[tuple[str, int]], ticks: list[str]) -> str:
    """Single-series bars. bars = [(label, seconds)]; every value is in the tooltip and for screen readers."""
    peak = max(1, *(seconds for _, seconds in bars))
    items = ""
    for i, (label, seconds) in enumerate(bars):
        edge = " bar-start" if i < len(bars) / 4 else " bar-end" if i >= len(bars) * 3 / 4 else ""
        tip = html.escape(f"{label}: {duration(seconds) if seconds else 'no music'}")
        height = max(3, seconds / peak * 100) if seconds else 0
        items += f'<li class="bar{edge}" data-tip="{tip}"><span class="bar-fill" style="height: {height:.1f}%"></span><span class="sr-only">{tip}</span></li>'
    return f"""
    <figure class="chart">
        <figcaption>{title}<span class="muted">Peak {duration(peak)}</span></figcaption>
        <ol class="bars">{items}</ol>
        <div class="chart-ticks" aria-hidden="true">{"".join(f"<span>{t}</span>" for t in ticks)}</div>
    </figure>"""


def render_top_artists_html(insights: dict | None) -> str:
    if not insights:
        return ""
    rows = ""
    for n, artist in enumerate(insights["artists"], 1):
        image = artist["image_url"] or artist["cover"]
        picture = f'<img src="{html.escape(image)}" class="track-cover" alt="" loading="lazy">' if image else '<div class="track-cover"></div>'
        rows += f"""
        <li class="track-item">
            <span class="track-number">{n}</span>{picture}
            <div class="track-info">
                <div class="track-title">{html.escape(artist["name"])}</div>
                <div class="track-artist">{count(artist["plays"], "play")}</div>
            </div>
            <span class="track-meta">{duration(artist["seconds"])}</span>
        </li>"""
    return f"""
    <section class="card">
        <h2>Your top artists</h2>
        <ul class="track-list scroll-list" tabindex="0" aria-label="Your top artists">{rows}</ul>
    </section>"""


def render_listening_html(stats: dict | None, insights: dict | None) -> str:
    if not stats or not insights:
        return """
        <section class="card">
            <h2>Your listening</h2>
            <p>Play something on Spotify and your stats will start building here.</p>
        </section>"""

    session = stats.get("current_session_seconds")
    genre = stats.get("favorite_genre")
    rows = [
        ("Total listening", duration(stats.get("total_listening_seconds"))),
        ("Last 7 days", duration(insights["this_week"])),
        ("This session", duration(session) if session else "Not listening"),
        ("Plays", f"{insights['plays']:,}"),
        ("Different songs", f"{stats.get('songs_explored') or 0:,}"),
        ("Current streak", count(stats.get("current_streak"), "day")),
        ("Best streak", count(stats.get("longest_streak"), "day")),
        ("Most played song", stats.get("track_name") if (stats.get("favorite_track_plays") or 0) > 1 else None),
        ("Top genre", genre.capitalize() if genre else None),
    ]
    cells = "".join(f"<div><dt>{label}</dt><dd>{html.escape(value)}</dd></div>" for label, value in rows if value)
    facts = "".join(f"<li>{html.escape(fact)}</li>" for fact in build_facts(stats, insights))
    more = '<p class="muted">More facts appear as you listen.</p>' if insights["plays"] < 20 else ""
    daily = _bar_chart(
        "Listening by day",
        [(_date(day), seconds) for day, seconds in insights["daily"]],
        [_date(insights["daily"][0][0]), "Today"],
    )
    hourly = _bar_chart(
        f"Listening by hour ({html.escape(insights['tz'])} time)",
        [(f"{h:02d}:00", seconds) for h, seconds in enumerate(insights["hourly"])],
        ["00:00", "12:00", "23:00"],
    )
    return f"""
    <section class="card">
        <h2>Your listening</h2>
        <dl class="stats">{cells}</dl>
        <div class="two-up charts">{daily}{hourly}</div>
    </section>
    <section class="card stack">
        <h2>Facts about your listening</h2>
        <ul class="facts">{facts}</ul>
        {more}
    </section>"""
