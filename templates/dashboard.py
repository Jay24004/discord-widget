import html
from templates.styles import TOAST_SNIPPET, render_page
from templates.helpers import (
    render_playback_widget_html,
    render_recently_played_html,
    render_top_tracks_html
)
from templates.insights import render_listening_html, render_top_artists_html

DEFAULT_DISCORD_AVATAR = "https://cdn.discordapp.com/embed/avatars/0.png"


def render_room_management_html(spotify_account, active_room):
    join_link = '<a href="/join" class="btn">Join a room</a>'
    if not (spotify_account and spotify_account.get("is_premium")):
        return f"""
        <section class="card flex-row">
            <div>
                <h2>Join a music room</h2>
                <p>Add songs and vote with a room code and password.</p>
            </div>
            {join_link}
        </section>
        """

    if active_room:
        code = html.escape(active_room["code"])
        return f"""
        <section class="card flex-row">
            <div>
                <h2>{html.escape(active_room["name"])}</h2>
                <p>Your room is open. Code <span class="room-code">{code}</span></p>
            </div>
            <div class="cluster">
                <a href="/room/{code}" class="btn btn-spotify">Open room</a>
                {join_link}
                <form method="POST" action="/room/{code}/close" onsubmit="return confirm('Close this room for everyone?')">
                    <button type="submit" class="btn btn-danger">Close room</button>
                </form>
            </div>
        </section>
        """

    return f"""
    <section class="card stack">
        <div class="flex-row">
            <div>
                <h2>Start a music room</h2>
                <p>Share a queue. Guests can add songs without an account.</p>
            </div>
            {join_link}
        </div>
        <form method="POST" action="/room/create">
            <div class="form-grid">
                <div class="form-group">
                    <label class="form-label" for="room-name">Room name (optional)</label>
                    <input class="input" id="room-name" name="name" maxlength="60">
                </div>
                <div class="form-group">
                    <label class="form-label" for="room-pwd">Password for guests</label>
                    <input class="input" id="room-pwd" name="password" type="password" autocomplete="new-password" required>
                </div>
                <div class="form-group">
                    <label class="form-label" for="room-cd">Seconds between a guest's songs</label>
                    <input class="input" id="room-cd" name="cooldown_seconds" type="number" min="0" max="600" value="30">
                </div>
                <div class="form-group">
                    <label class="form-label" for="room-votes">Votes to skip or remove</label>
                    <input class="input" id="room-votes" name="vote_threshold" type="number" min="1" max="20" value="2">
                </div>
            </div>
            <button type="submit" class="btn btn-spotify">Start room</button>
        </form>
    </section>
    """


def _account(name, avatar, service: str) -> str:
    if avatar:
        picture = f'<img src="{html.escape(avatar)}" class="avatar" alt="">'
    else:
        picture = f'<div class="avatar avatar-initial" aria-hidden="true">{html.escape(name[:1].upper())}</div>'
    return f"""
    <div class="account">
        {picture}
        <div>
            <div class="track-title">{html.escape(name)}</div>
            <div class="muted">{service} connected</div>
        </div>
    </div>
    """


def render_dashboard(discord_account, spotify_account, db_stats=None, current_playback=None, top_tracks=None, recently_played=None, active_room=None, playback_notice=None, insights=None):
    accounts = _account(
        discord_account.get("display_name") or "Discord user",
        discord_account.get("avatar_url") or DEFAULT_DISCORD_AVATAR,
        "Discord",
    )

    if spotify_account:
        accounts += _account(
            spotify_account.get("display_name") or "Spotify user",
            spotify_account.get("avatar_url"),
            "Spotify",
        )
        refresh_button = '<button type="button" id="refresh-btn" class="btn" onclick="refreshSpotify()">Refresh Spotify connection</button>'
        lists = (
            render_top_artists_html(insights)
            + render_top_tracks_html(top_tracks)
            + render_recently_played_html(recently_played)
        )
        content = (
            render_playback_widget_html(current_playback, playback_notice)
            + render_room_management_html(spotify_account, active_room)
            + render_listening_html(db_stats, insights)
            + (f'<div class="two-up">{lists}</div>' if lists else "")
        )
    else:
        refresh_button = ""
        content = """
        <section class="card stack">
            <h2>Connect Spotify</h2>
            <p>See what's playing, control playback and track your listening stats.</p>
            <a href="/login/spotify" class="btn btn-spotify">Connect Spotify</a>
        </section>
        """

    return render_page("Dashboard - Unified Auth", f"""
    {TOAST_SNIPPET}
    <main class="container">
        <header class="page-header stack">
            <h1>Overview</h1>
            <div class="flex-row">
                <div class="cluster" style="gap: 1.75rem;">{accounts}</div>
                <div class="cluster">
                    {refresh_button}
                    <a href="/logout" class="btn">Log out</a>
                </div>
            </div>
        </header>
        {content}
    </main>
    <script>
    async function refreshSpotify() {{
        const btn = document.getElementById('refresh-btn');
        btn.disabled = true;
        try {{
            const data = await (await fetch('/refresh/spotify')).json();
            if (data.status === 'success') {{
                showToast('Spotify connection refreshed');
            }} else {{
                showToast('Spotify needs you to sign in again. Redirecting...');
                setTimeout(() => {{ window.location.href = '/login/spotify'; }}, 1500);
            }}
        }} catch (err) {{
            showToast('Could not reach the server. Check your connection.');
        }} finally {{
            btn.disabled = false;
        }}
    }}
    </script>
    """)
