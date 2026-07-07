from templates.styles import CSS_STYLING
from templates.helpers import (
    render_playback_widget_html,
    render_db_stats_grid_html,
    render_recently_played_html,
    render_top_tracks_html
)

def render_dashboard(discord_account, spotify_account, db_stats=None, current_playback=None, top_tracks=None, recently_played=None):
    # Discord Profile Badge
    d_name = discord_account.get("display_name", "Discord User")
    d_avatar = discord_account.get("avatar_url") or "https://cdn.discordapp.com/embed/avatars/0.png"
    d_access = discord_account.get("access_token", "")
    d_refresh = discord_account.get("refresh_token") or "N/A"
    
    discord_badge = f"""
    <div class="card" style="margin-bottom: 1rem;">
        <div class="flex-row">
            <div style="display: flex; align-items: center; gap: 0.75rem;">
                <img src="{d_avatar}" class="avatar">
                <div>
                    <div style="font-weight: 600;">{d_name}</div>
                    <div style="font-size: 0.8rem; color: var(--accent-discord);">Discord Connected ✓</div>
                </div>
            </div>
            <a href="/logout" class="btn btn-secondary" style="padding: 0.4rem 0.8rem; font-size: 0.8rem;">Logout</a>
        </div>
        <details>
            <summary>Show Discord Tokens (Encrypted in DB)</summary>
            <div class="token-box">
                <div><strong>Access Token:</strong> {d_access}</div>
                <div style="margin-top: 0.25rem;"><strong>Refresh Token:</strong> {d_refresh}</div>
            </div>
        </details>
    </div>
    """
    
    # Spotify Profile Badge
    if spotify_account:
        s_name = spotify_account.get("display_name", "Spotify User")
        s_avatar = spotify_account.get("avatar_url") or "https://i.scdn.co/image/ab676161000051747806507024f2b9ff9ef233ec"
        s_access = spotify_account.get("access_token", "")
        s_refresh = spotify_account.get("refresh_token") or "N/A"
        
        spotify_badge = f"""
        <div class="card" style="margin-bottom: 1.5rem; border-color: #1a6d36;">
            <div class="flex-row">
                <div style="display: flex; align-items: center; gap: 0.75rem;">
                    <img src="{s_avatar}" class="avatar">
                    <div>
                        <div style="font-weight: 600;">{s_name}</div>
                        <div style="font-size: 0.8rem; color: var(--accent-spotify);">Spotify Connected ✓</div>
                    </div>
                </div>
                <button onclick="refreshProvider('spotify')" class="btn btn-secondary" style="padding: 0.4rem 0.8rem; font-size: 0.8rem;">Refresh Token</button>
            </div>
            <details>
                <summary>Show Spotify Tokens (Encrypted in DB)</summary>
                <div class="token-box">
                    <div><strong>Access Token:</strong> <span id="spotify-access">{s_access}</span></div>
                    <div style="margin-top: 0.25rem;"><strong>Refresh Token:</strong> {s_refresh}</div>
                </div>
            </details>
        </div>
        """
        
        # Render insights if connected
        playback_html = render_playback_widget_html(current_playback)
        stats_html = render_db_stats_grid_html(db_stats)
        recent_html = render_recently_played_html(recently_played)
        top_html = render_top_tracks_html(top_tracks)
        
        lists_section = f'<div style="display: flex; gap: 1rem; flex-wrap: wrap; margin-top: 1rem;">{top_html}{recent_html}</div>' if (top_html or recent_html) else ''
        
        content_section = f"{playback_html}{stats_html}{lists_section}"
    else:
        spotify_badge = """
        <div class="card" style="margin-bottom: 1.5rem; border-style: dashed; text-align: center; padding: 2rem;">
            <h3 style="margin-bottom: 0.5rem; color: var(--text-primary);">Link Your Spotify Account</h3>
            <p>Connect Spotify to view your live playback controls, listening statistics, and top tracks.</p>
            <a href="/login/spotify" class="btn btn-spotify" style="margin-top: 0.5rem;">Connect Spotify</a>
        </div>
        """
        content_section = ""

    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Dashboard - Unified Auth</title>
        {CSS_STYLING}
    </head>
    <body>
        <div class="container">
            <h1 style="margin-bottom: 1.5rem;">Overview</h1>
            {discord_badge}
            {spotify_badge}
            {content_section}
        </div>
        <script>
        async function refreshProvider(provider) {{
            try {{
                const res = await fetch(`/refresh/${{provider}}`);
                const data = await res.json();
                if (data.access_token) {{
                    const el = document.getElementById(`${{provider}}-access`);
                    if (el) el.innerText = data.access_token;
                    alert(`${{provider.toUpperCase()}} token refreshed successfully!`);
                }} else {{
                    alert(`Failed to refresh: ${{data.error || 'Unknown error'}}`);
                }}
            }} catch (err) {{
                alert('Error connecting to refresh endpoint');
            }}
        }}
        </script>
    </body>
    </html>
    """
