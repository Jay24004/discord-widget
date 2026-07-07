# Simplified, clean dark CSS styling
CSS_STYLING = """
<style>
    :root {
        --bg-main: #0f1117;
        --bg-card: #1e212b;
        --bg-card-hover: #262a36;
        --text-primary: #f0f2f5;
        --text-secondary: #a0a6b5;
        --accent-discord: #5865F2;
        --accent-spotify: #1DB954;
        --border-color: #2f3442;
        --error-color: #ff5252;
    }

    * {
        box-sizing: border-box;
        margin: 0;
        padding: 0;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    }

    body {
        background-color: var(--bg-main);
        color: var(--text-primary);
        line-height: 1.5;
        padding: 2rem 1rem;
    }

    .container {
        max-width: 900px;
        margin: 0 auto;
    }

    /* Cards */
    .card {
        background-color: var(--bg-card);
        border: 1px solid var(--border-color);
        border-radius: 8px;
        padding: 1.5rem;
        margin-bottom: 1.5rem;
    }

    /* Typography */
    h1, h2, h3 {
        margin-bottom: 0.75rem;
        font-weight: 600;
    }
    h1 { font-size: 1.75rem; }
    h2 { font-size: 1.25rem; }
    h3 { font-size: 1rem; color: var(--text-secondary); }
    
    p { margin-bottom: 1rem; color: var(--text-secondary); }
    
    /* Buttons */
    .btn {
        display: inline-block;
        padding: 0.6rem 1.2rem;
        border-radius: 6px;
        font-weight: 500;
        text-decoration: none;
        cursor: pointer;
        border: none;
        font-size: 0.9rem;
        transition: background-color 0.2s;
    }
    .btn-discord { background-color: var(--accent-discord); color: white; }
    .btn-discord:hover { background-color: #4752c4; }
    .btn-spotify { background-color: var(--accent-spotify); color: white; }
    .btn-spotify:hover { background-color: #1a9c47; }
    .btn-secondary { background-color: #363b4e; color: white; }
    .btn-secondary:hover { background-color: #434960; }

    /* Badges & Flex layouts */
    .flex-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 1rem;
        flex-wrap: wrap;
    }
    .badge {
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        padding: 0.5rem 1rem;
        border-radius: 6px;
        background: #252a38;
        border: 1px solid var(--border-color);
    }
    .avatar {
        width: 36px;
        height: 36px;
        border-radius: 50%;
        object-fit: cover;
    }

    /* Stats Grid */
    .stats-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
        gap: 1rem;
        margin-top: 1rem;
    }
    .stat-box {
        background: #171a22;
        padding: 1rem;
        border-radius: 6px;
        border: 1px solid var(--border-color);
        text-align: center;
    }
    .stat-value {
        font-size: 1.5rem;
        font-weight: 700;
        color: var(--text-primary);
        margin-top: 0.25rem;
    }
    .stat-label {
        font-size: 0.8rem;
        color: var(--text-secondary);
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }

    /* Lists (Top Tracks & Recently Played) */
    .track-list {
        list-style: none;
        margin-top: 0.5rem;
    }
    .track-item {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        padding: 0.5rem 0;
        border-bottom: 1px solid #2a2e3d;
    }
    .track-item:last-child { border-bottom: none; }
    .track-cover { width: 40px; height: 40px; border-radius: 4px; object-fit: cover; }
    .track-info { flex: 1; min-width: 0; }
    .track-title { font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .track-artist { font-size: 0.8rem; color: var(--text-secondary); }

    /* Progress bar */
    .progress-bar {
        height: 4px;
        background: #2f3442;
        border-radius: 2px;
        overflow: hidden;
        margin-top: 0.75rem;
    }
    .progress-fill {
        height: 100%;
        background: var(--accent-spotify);
    }

    /* Token details (hidden by default) */
    .token-box {
        background: #11131a;
        padding: 0.75rem;
        border-radius: 4px;
        font-family: monospace;
        font-size: 0.8rem;
        word-break: break-all;
        margin-top: 0.5rem;
        border: 1px solid #232733;
    }
    details { margin-top: 0.5rem; }
    summary { cursor: pointer; color: var(--text-secondary); font-size: 0.85rem; }
</style>
"""
