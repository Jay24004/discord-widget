from templates.styles import CSS_STYLING

def render_login_page():
    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Login - Unified Auth</title>
        {CSS_STYLING}
    </head>
    <body>
        <div class="container" style="display: flex; justify-content: center; align-items: center; min-height: 80vh;">
            <div class="card" style="max-width: 400px; width: 100%; text-align: center;">
                <h1 style="margin-bottom: 0.5rem;">Unified Auth Portal</h1>
                <p>Connect your Discord account to get started.</p>
                <div style="margin-top: 1.5rem;">
                    <a href="/login/discord" class="btn btn-discord" style="display: block; width: 100%;">Connect with Discord</a>
                </div>
            </div>
        </div>
    </body>
    </html>
    """

def render_error(error_message):
    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Error - Unified Auth</title>
        {CSS_STYLING}
    </head>
    <body>
        <div class="container" style="display: flex; justify-content: center; align-items: center; min-height: 80vh;">
            <div class="card" style="max-width: 500px; width: 100%; border-color: var(--error-color);">
                <h2 style="color: var(--error-color); margin-bottom: 0.5rem;">Authentication Error</h2>
                <p style="color: var(--text-primary); word-break: break-word;">{error_message}</p>
                <div style="margin-top: 1.5rem;">
                    <a href="/" class="btn btn-secondary">Return Home</a>
                </div>
            </div>
        </div>
    </body>
    </html>
    """

def render_config_needed(missing):
    missing_items = "".join([f"<li><code>{item}</code></li>" for item in missing])
    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Configuration Required</title>
        {CSS_STYLING}
    </head>
    <body>
        <div class="container" style="display: flex; justify-content: center; align-items: center; min-height: 80vh;">
            <div class="card" style="max-width: 500px; width: 100%; border-color: #f5a623;">
                <h2 style="color: #f5a623; margin-bottom: 0.5rem;">Configuration Required</h2>
                <p>The following environment variables are missing or incomplete in your <code>.env</code> file:</p>
                <ul style="margin: 1rem 0 1.5rem 1.5rem; color: var(--text-primary);">
                    {missing_items}
                </ul>
                <p style="font-size: 0.9rem;">Please update your <code>.env</code> file and restart the server.</p>
            </div>
        </div>
    </body>
    </html>
    """

def render_db_error(message):
    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Database Error</title>
        {CSS_STYLING}
    </head>
    <body>
        <div class="container" style="display: flex; justify-content: center; align-items: center; min-height: 80vh;">
            <div class="card" style="max-width: 500px; width: 100%; border-color: var(--error-color);">
                <h2 style="color: var(--error-color); margin-bottom: 0.5rem;">Database Connection Error</h2>
                <p style="color: var(--text-primary); word-break: break-word;">{message}</p>
                <p style="font-size: 0.9rem; margin-top: 1rem;">Please check your PostgreSQL settings in <code>.env</code> and verify the database is running.</p>
            </div>
        </div>
    </body>
    </html>
    """
