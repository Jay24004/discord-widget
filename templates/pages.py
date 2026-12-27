import html
from templates.styles import render_page


def _join_form(prefix: str, code: str = "", autofocus: bool = False) -> str:
    # Focus whichever field still needs filling in
    code_focus = " autofocus" if autofocus and not code else ""
    pwd_focus = " autofocus" if autofocus and code else ""
    return f"""
    <form method="POST" action="/room/join">
        <div class="form-group">
            <label class="form-label" for="{prefix}-code">Room code</label>
            <input class="input input-code" id="{prefix}-code" name="code" value="{html.escape(code)}" placeholder="For example, A7K9P2" maxlength="16" autocomplete="off" required{code_focus}>
        </div>
        <div class="form-group">
            <label class="form-label" for="{prefix}-pwd">Room password</label>
            <input class="input" id="{prefix}-pwd" name="password" type="password" autocomplete="off" required{pwd_focus}>
        </div>
        <div class="form-group">
            <label class="form-label" for="{prefix}-name">Nickname (optional)</label>
            <input class="input" id="{prefix}-name" name="nickname" placeholder="Guest" maxlength="30">
        </div>
        <button type="submit" class="btn btn-spotify btn-block">Join room</button>
    </form>
    """


def _message_page(title: str, body: str) -> str:
    return render_page(title, f'<main class="center-page"><div class="card stack">{body}</div></main>')


def render_login_page():
    return render_page("Sign in - Unified Auth", f"""
    <main class="container center-page">
        <div class="two-up" style="width: 100%; max-width: 860px;">
            <section class="card stack">
                <h1>Show what you're playing on Discord</h1>
                <p>Connect Discord, then Spotify, to keep your profile widget in sync and see your listening stats.</p>
                <a href="/login/discord" class="btn btn-discord btn-block">Connect Discord</a>
            </section>
            <section class="card stack">
                <div>
                    <h2>Join a music room</h2>
                    <p>No account needed. Add songs and vote with a room code.</p>
                </div>
                {_join_form("login-join")}
            </section>
        </div>
    </main>
    """)


def render_join_page(code: str = "", room_name: str | None = None, error: str | None = None):
    heading = f"Join {html.escape(room_name)}" if room_name else "Join a music room"
    err_html = f'<div class="alert-error" role="alert">{html.escape(error)}</div>' if error else ""
    return _message_page("Join room - Unified Auth", f"""
        <div>
            <h1>{heading}</h1>
            <p>No account needed. Ask the host for the password.</p>
        </div>
        {err_html}
        {_join_form("join", code or "", autofocus=True)}
        <a href="/" class="btn btn-block">Back to home</a>
    """)


def render_error(error_message):
    return _message_page("Error - Unified Auth", f"""
        <h1>That didn't work</h1>
        <p style="overflow-wrap: anywhere;">{html.escape(str(error_message))}</p>
        <a href="/" class="btn">Back to home</a>
    """)


def render_config_needed(missing):
    missing_items = "".join(f"<li><code>{html.escape(item)}</code></li>" for item in missing)
    return _message_page("Configuration needed", f"""
        <h1>Configuration needed</h1>
        <p>Add these variables to your <code>.env</code> file, then restart the server:</p>
        <ul style="padding-left: 1.25rem;">{missing_items}</ul>
    """)


def render_db_error(message):
    return _message_page("Database error", f"""
        <h1>Can't reach the database</h1>
        <p style="overflow-wrap: anywhere;">{html.escape(str(message))}</p>
        <p>Check the PostgreSQL settings in <code>.env</code> and make sure the database is running.</p>
    """)
