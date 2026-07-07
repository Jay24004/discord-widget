import os
import uuid
import base64
import urllib.parse
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
import asyncpg
from aiohttp import web, ClientSession

# Load environment variables
load_dotenv()

# OAuth App Credentials
SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET")
SPOTIFY_REDIRECT_URI = os.getenv("SPOTIFY_REDIRECT_URI", "http://localhost:8080/callback")

DISCORD_ID = os.getenv("DISCORD_ID") or "1524093183640993922"
DISCORD_SECRET = os.getenv("DISCORD_SECRET") or os.getenv("DISCORD_TOKEN")
DISCORD_REDIRECT_URI = os.getenv("DISCORD_REDIRECT_URI") or "http://localhost:8080/callback"

PORT = int(os.getenv("PORT", 8080))

# PostgreSQL configuration variables (preserving exact user spelling from .env)
DB_HOST = os.getenv("POSTGRESS_HOST")
DB_PORT = os.getenv("POSTGRESS_PORT")
DB_DATABASE = os.getenv("POSTGRESS_DATEBASE")
DB_USER = os.getenv("POSTGRESS_USER")
DB_PASSWORD = os.getenv("POSTGRESS_PASSWORD")

# Scope setups
DISCORD_SCOPE = "identify sdk.social_layer_presence"
SPOTIFY_SCOPE = "user-read-private user-top-read user-read-recently-played user-read-currently-playing user-read-playback-state user-modify-playback-state"

# Premium CSS supporting both Discord Blurple and Spotify Green
CSS_STYLING = """
:root {
    --bg-dark: #0b0d17;
    --bg-card: rgba(22, 26, 46, 0.65);
    --bg-inner: #151829;
    --border-light: rgba(255, 255, 255, 0.05);
    --text-primary: #ffffff;
    --text-secondary: #9ca6b5;
    --text-muted: #626d7f;
    --discord-blurple: #5865f2;
    --discord-blurple-hover: #4752c4;
    --discord-glow: rgba(88, 101, 242, 0.25);
    --spotify-green: #1db954;
    --spotify-green-hover: #1ed760;
    --spotify-glow: rgba(29, 185, 84, 0.25);
    --danger-red: #ed4245;
    --danger-bg: rgba(237, 66, 69, 0.1);
    --success-green: #3ba55d;
}

* {
    box-sizing: border-box;
    margin: 0;
    padding: 0;
}

body {
    background: radial-gradient(circle at 50% 50%, #161b33 0%, #070913 100%);
    background-color: var(--bg-dark);
    font-family: 'Outfit', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    color: var(--text-primary);
    min-height: 100vh;
    display: flex;
    justify-content: center;
    align-items: center;
    overflow-x: hidden;
    padding: 2rem 1rem;
}

.background-glow {
    position: fixed;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    width: 700px;
    height: 700px;
    background: radial-gradient(circle, rgba(88, 101, 242, 0.05) 0%, rgba(29, 185, 84, 0.03) 50%, rgba(0, 0, 0, 0) 72%);
    z-index: -1;
    pointer-events: none;
}

.card {
    background: var(--bg-card);
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    border: 1px solid var(--border-light);
    border-radius: 20px;
    padding: 2.5rem;
    width: 100%;
    max-width: 850px;
    box-shadow: 0 20px 50px rgba(0, 0, 0, 0.45);
    animation: fadeIn 0.5s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}

.card.config-needed {
    max-width: 600px;
    border-color: rgba(237, 66, 69, 0.25);
    box-shadow: 0 20px 50px rgba(0, 0, 0, 0.4), 0 0 30px rgba(237, 66, 69, 0.1);
}

@keyframes fadeIn {
    from {
        opacity: 0;
        transform: translateY(15px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

.logo-container {
    display: flex;
    justify-content: center;
    gap: 1.5rem;
    margin-bottom: 2rem;
}

.brand-icon {
    width: 54px;
    height: 54px;
    transition: transform 0.3s ease;
}

.brand-icon.discord {
    fill: var(--discord-blurple);
    filter: drop-shadow(0 0 10px var(--discord-glow));
}

.brand-icon.spotify {
    fill: var(--spotify-green);
    filter: drop-shadow(0 0 10px var(--spotify-glow));
}

.brand-icon:hover {
    transform: scale(1.1) rotate(3deg);
}

h1 {
    font-size: 2rem;
    font-weight: 700;
    text-align: center;
    margin-bottom: 0.75rem;
    letter-spacing: -0.02em;
    background: linear-gradient(135deg, #ffffff 0%, #a5b4fc 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}

.subtitle {
    font-size: 1rem;
    color: var(--text-secondary);
    text-align: center;
    margin-bottom: 2.5rem;
    line-height: 1.5;
}

.btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    padding: 0.9rem 1.75rem;
    font-size: 1rem;
    font-weight: 600;
    border-radius: 8px;
    border: none;
    cursor: pointer;
    transition: all 0.2s;
    text-decoration: none;
    gap: 0.65rem;
}

.btn-discord {
    background-color: var(--discord-blurple);
    color: #ffffff;
    box-shadow: 0 4px 14px var(--discord-glow);
}

.btn-discord:hover {
    background-color: var(--discord-blurple-hover);
    transform: translateY(-1px);
}

.btn-spotify {
    background-color: var(--spotify-green);
    color: #000000;
    box-shadow: 0 4px 14px var(--spotify-glow);
}

.btn-spotify:hover {
    background-color: var(--spotify-green-hover);
    transform: translateY(-1px);
}

.btn-secondary {
    background-color: transparent;
    border: 1px solid var(--border-light);
    color: var(--text-primary);
}

.btn-secondary:hover {
    background-color: rgba(255, 255, 255, 0.03);
    border-color: var(--text-secondary);
}

.btn-danger {
    background-color: transparent;
    border: 1px solid rgba(237, 66, 69, 0.3);
    color: var(--danger-red);
}

.btn-danger:hover {
    background-color: var(--danger-bg);
    border-color: var(--danger-red);
}

/* Dashboard Columns Layout */
.dashboard-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 1.75rem;
    margin-bottom: 2rem;
}

@media (max-width: 768px) {
    .dashboard-grid {
        grid-template-columns: 1fr;
    }
}

.provider-card {
    background: var(--bg-inner);
    border: 1px solid var(--border-light);
    border-radius: 16px;
    padding: 1.75rem;
    display: flex;
    flex-direction: column;
    position: relative;
    overflow: hidden;
}

.provider-card.discord-card {
    box-shadow: inset 0 0 20px rgba(88, 101, 242, 0.03);
    border-color: rgba(88, 101, 242, 0.15);
}

.provider-card.spotify-card {
    box-shadow: inset 0 0 20px rgba(29, 185, 84, 0.03);
    border-color: rgba(29, 185, 84, 0.15);
}

.card-header-status {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 1.5rem;
}

.badge {
    padding: 0.25rem 0.6rem;
    font-size: 0.75rem;
    font-weight: 600;
    border-radius: 4px;
    text-transform: uppercase;
}

.badge-connected {
    background: rgba(59, 165, 93, 0.1);
    color: var(--success-green);
    border: 1px solid rgba(59, 165, 93, 0.2);
}

.badge-disconnected {
    background: rgba(98, 109, 127, 0.1);
    color: var(--text-muted);
    border: 1px solid rgba(98, 109, 127, 0.2);
}

/* Profile Details */
.profile-row {
    display: flex;
    align-items: center;
    gap: 1rem;
    margin-bottom: 1.5rem;
}

.profile-avatar {
    width: 54px;
    height: 54px;
    border-radius: 50%;
    object-fit: cover;
    border: 1px solid var(--border-light);
}

.profile-fallback {
    width: 54px;
    height: 54px;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.03);
    border: 1px solid var(--border-light);
    display: flex;
    align-items: center;
    justify-content: center;
}

.profile-details h3 {
    font-size: 1.15rem;
    font-weight: 600;
    margin-bottom: 0.15rem;
}

.profile-details p {
    font-size: 0.8rem;
    color: var(--text-muted);
    font-family: monospace;
}

/* Token Box Styles */
.token-item {
    margin-bottom: 1rem;
}

.token-label-bar {
    display: flex;
    justify-content: space-between;
    font-size: 0.75rem;
    color: var(--text-muted);
    margin-bottom: 0.35rem;
}

.token-box {
    background: rgba(0, 0, 0, 0.25);
    border: 1px solid rgba(255, 255, 255, 0.03);
    border-radius: 6px;
    padding: 0.75rem;
    font-family: Consolas, Monaco, monospace;
    font-size: 0.75rem;
    color: #e4e4e7;
    word-break: break-all;
    max-height: 80px;
    overflow-y: auto;
    text-align: left;
}

.token-box::-webkit-scrollbar {
    width: 4px;
}
.token-box::-webkit-scrollbar-thumb {
    background: rgba(255, 255, 255, 0.08);
    border-radius: 2px;
}

/* Setup steps list */
.steps-container {
    text-align: left;
    margin-bottom: 2rem;
}

.step-card {
    background: var(--bg-inner);
    border: 1px solid var(--border-light);
    border-radius: 8px;
    padding: 1.1rem;
    margin-bottom: 0.85rem;
    display: flex;
    gap: 0.85rem;
}

.step-num {
    background: rgba(88, 101, 242, 0.15);
    color: var(--discord-blurple);
    border-radius: 4px;
    width: 24px;
    height: 24px;
    font-weight: 700;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    font-size: 0.85rem;
}

.step-desc {
    color: var(--text-secondary);
    font-size: 0.9rem;
    line-height: 1.4;
}

.step-desc a {
    color: var(--discord-blurple);
    text-decoration: none;
    border-bottom: 1px dashed var(--discord-blurple);
}

.error-alert {
    background: var(--danger-bg);
    border: 1px solid rgba(237, 66, 69, 0.2);
    color: var(--danger-red);
    padding: 1.1rem;
    border-radius: 8px;
    margin-bottom: 1.75rem;
    text-align: left;
    font-size: 0.9rem;
    line-height: 1.45;
}

.toast {
    position: fixed;
    bottom: 24px;
    left: 50%;
    transform: translateX(-50%) translateY(100px);
    background: var(--success-green);
    color: #ffffff;
    padding: 0.65rem 1.25rem;
    border-radius: 4px;
    font-size: 0.85rem;
    font-weight: 500;
    box-shadow: 0 8px 20px rgba(0, 0, 0, 0.4);
    z-index: 1000;
    opacity: 0;
    transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1);
}

.toast.show {
    transform: translateX(-50%) translateY(0);
    opacity: 1;
}

/* Dotted Spotify linkage card */
.spotify-placeholder {
    border: 2px dashed rgba(29, 185, 84, 0.2);
    background: rgba(29, 185, 84, 0.01);
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    gap: 1.25rem;
    padding: 3rem 1.5rem;
    border-radius: 16px;
    height: 100%;
}

.placeholder-text {
    color: var(--text-muted);
    font-size: 0.9rem;
    text-align: center;
    max-width: 250px;
    line-height: 1.4;
}

/* Info header */
.header-bar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 1px solid var(--border-light);
    padding-bottom: 1.5rem;
    margin-bottom: 2rem;
}

.user-identity {
    display: flex;
    align-items: center;
    gap: 0.75rem;
}

/* Quick test sections */
.quickstart-section {
    border-top: 1px solid var(--border-light);
    margin-top: 2rem;
    padding-top: 1.5rem;
    text-align: left;
}

.section-title {
    font-size: 0.9rem;
    font-weight: 600;
    color: var(--text-primary);
    margin-bottom: 0.75rem;
    display: flex;
    align-items: center;
    gap: 0.4rem;
}

/* Playback Widget */
.playback-card {
    grid-column: span 2;
    background: linear-gradient(135deg, rgba(29, 185, 84, 0.1) 0%, rgba(21, 24, 41, 0.8) 100%);
    border: 1px solid rgba(29, 185, 84, 0.15);
    border-radius: 12px;
    padding: 1.25rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1.25rem;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.2);
    margin-bottom: 1.5rem;
}
.playback-info {
    display: flex;
    align-items: center;
    gap: 1rem;
    flex: 1;
}
.playback-cover {
    width: 48px;
    height: 48px;
    border-radius: 6px;
    box-shadow: 0 4px 8px rgba(0,0,0,0.4);
}
.playback-details h4 {
    font-size: 0.95rem;
    font-weight: 600;
    margin-bottom: 0.15rem;
    color: #ffffff;
}
.playback-details p {
    font-size: 0.8rem;
    color: var(--text-secondary);
}
.playback-progress-container {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    width: 100%;
    max-width: 320px;
}
.progress-bar-bg {
    height: 4px;
    background: rgba(255,255,255,0.08);
    border-radius: 2px;
    flex: 1;
    position: relative;
    overflow: hidden;
}
.progress-bar-fill {
    height: 100%;
    background: var(--spotify-green);
    border-radius: 2px;
}
.time-label {
    font-size: 0.7rem;
    font-family: monospace;
    color: var(--text-muted);
}
.playback-controls {
    display: flex;
    align-items: center;
}
.btn-control {
    background: rgba(255,255,255,0.04);
    border: 1px solid var(--border-light);
    color: #ffffff;
    border-radius: 50%;
    width: 36px;
    height: 36px;
    display: flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    transition: all 0.2s;
}
.btn-control:hover {
    background: var(--spotify-green);
    color: #000000;
    border-color: var(--spotify-green);
    transform: scale(1.05);
}
.stats-title {
    font-size: 1.15rem;
    font-weight: 700;
    margin: 2.25rem 0 1rem 0;
    color: #ffffff;
    border-bottom: 1px solid var(--border-light);
    padding-bottom: 0.5rem;
    text-align: left;
}
.stats-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 0.85rem;
    margin-bottom: 1.75rem;
}
@media (max-width: 768px) {
    .stats-grid {
        grid-template-columns: repeat(2, 1fr);
    }
}
@media (max-width: 480px) {
    .stats-grid {
        grid-template-columns: 1fr;
    }
}
.stat-box {
    background: var(--bg-inner);
    border: 1px solid var(--border-light);
    border-radius: 8px;
    padding: 1rem;
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
    text-align: left;
}
.stat-label {
    font-size: 0.7rem;
    color: var(--text-muted);
    text-transform: uppercase;
    font-weight: 600;
    letter-spacing: 0.05em;
}
.stat-value {
    font-size: 1.15rem;
    font-weight: 700;
    color: #ffffff;
}
.tracks-row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 1.25rem;
    margin-bottom: 1rem;
}
@media (max-width: 768px) {
    .tracks-row {
        grid-template-columns: 1fr;
    }
}
.tracks-column-card {
    background: var(--bg-inner);
    border: 1px solid var(--border-light);
    border-radius: 12px;
    padding: 1.25rem;
}
.track-item {
    display: flex;
    align-items: center;
    gap: 0.85rem;
    padding: 0.6rem 0;
    border-bottom: 1px solid rgba(255,255,255,0.03);
}
.track-item:last-child {
    border-bottom: none;
    padding-bottom: 0;
}
.track-rank {
    font-size: 0.9rem;
    font-weight: 700;
    color: var(--text-muted);
    width: 18px;
    text-align: center;
}
.track-img {
    width: 36px;
    height: 36px;
    border-radius: 4px;
    object-fit: cover;
}
.track-info {
    display: flex;
    flex-direction: column;
    gap: 0.1rem;
    flex: 1;
    overflow: hidden;
}
.track-name {
    font-size: 0.85rem;
    font-weight: 600;
    color: #ffffff;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.track-artists {
    font-size: 0.75rem;
    color: var(--text-secondary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.track-meta {
    font-size: 0.7rem;
    color: var(--text-muted);
    font-family: monospace;
}
"""

def render_config_needed(missing):
    missing_list = "".join(f"<li><span class='code-inline'>{item}</span></li>" for item in missing)
    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Setup Required - DB Auth Server</title>
        <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap" rel="stylesheet">
        <style>
            {CSS_STYLING}
        </style>
    </head>
    <body>
        <div class="background-glow"></div>
        <div class="card config-needed">
            <div class="logo-container">
                <svg class="brand-icon discord" viewBox="0 0 127.14 96.36">
                    <path d="M107.7,8.07A105.15,105.15,0,0,0,77.26,0a77.19,77.19,0,0,0-3.3,6.83A96.67,96.67,0,0,0,52.88,6.83,77.19,77.19,0,0,0,49.58,0,105.15,105.15,0,0,0,19.14,8.07C-3,42.21-8.58,75.39,1.1,107.53a107.24,107.24,0,0,0,32.44,16.59,77.7,77.7,0,0,0,6.83-11.11,68.8,68.8,0,0,1-10.85-5.25c.92-.68,1.81-1.4,2.67-2.15a76.49,76.49,0,0,0,52.82,0c.86.75,1.75,1.47,2.67,2.15a68.8,68.8,0,0,1-10.85,5.25,77.7,77.7,0,0,0,6.83,11.11,107.24,107.24,0,0,0,32.44-16.59C137.11,75.39,131.25,42.21,107.7,8.07ZM42.45,71.49c-6.39,0-11.65-5.88-11.65-13.11S36,45.27,42.45,45.27,54.1,51.15,54.1,58.38,48.84,71.49,42.45,71.49Zm42.24,0c-6.39,0-11.65-5.88-11.65-13.11S78.25,45.27,84.69,45.27,96.34,51.15,96.34,58.38,91.08,71.49,84.69,71.49Z"/>
                </svg>
            </div>
            <h1>Configuration Incomplete</h1>
            <p class="subtitle">Please define the following missing values in your <span class="code-inline">.env</span> file:</p>
            
            <div style="background: rgba(0,0,0,0.2); border: 1px solid var(--border-light); border-radius: 8px; padding: 1.5rem; margin-bottom: 2rem; text-align: left;">
                <ul style="padding-left: 1.25rem; line-height: 1.8;">
                    {missing_list}
                </ul>
            </div>

            <button class="btn btn-discord" style="width: 100%;" onclick="window.location.reload();">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-5.67"/></svg>
                Check configuration
            </button>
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
        <title>Database Offline - Auth Portal</title>
        <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap" rel="stylesheet">
        <style>
            {CSS_STYLING}
        </style>
    </head>
    <body>
        <div class="background-glow"></div>
        <div class="card config-needed" style="border-color: var(--danger-red);">
            <div class="logo-container">
                <svg class="brand-icon" style="fill: var(--danger-red);" viewBox="0 0 24 24" width="64" height="64">
                    <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-2h2v2zm0-4h-2V7h2v6z"/>
                </svg>
            </div>
            <h1>Database Connection Offline</h1>
            <p class="subtitle">Unable to connect to the PostgreSQL database with the credentials provided in <span class="code-inline">.env</span>.</p>
            
            <div class="error-alert">
                <strong>Exception details:</strong><br>
                <code>{message}</code>
            </div>

            <p style="font-size: 0.85rem; color: var(--text-muted); margin-bottom: 2rem; text-align: left; line-height: 1.45;">
                Make sure that:<br>
                1. Your PostgreSQL host <span class="code-inline">{DB_HOST}</span> is online and accepting connections on port <span class="code-inline">{DB_PORT}</span>.<br>
                2. The database name <span class="code-inline">{DB_DATABASE}</span> is correct.<br>
                3. The user <span class="code-inline">{DB_USER}</span> and password are valid.
            </p>

            <button class="btn btn-danger" style="width: 100%;" onclick="window.location.reload();">
                Try Reconnecting
            </button>
        </div>
    </body>
    </html>
    """

def render_login_page():
    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Developer Authentication Portal</title>
        <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap" rel="stylesheet">
        <style>
            {CSS_STYLING}
        </style>
    </head>
    <body>
        <div class="background-glow"></div>
        <div class="card" style="max-width: 580px;">
            <div class="logo-container">
                <svg class="brand-icon discord" viewBox="0 0 127.14 96.36">
                    <path d="M107.7,8.07A105.15,105.15,0,0,0,77.26,0a77.19,77.19,0,0,0-3.3,6.83A96.67,96.67,0,0,0,52.88,6.83,77.19,77.19,0,0,0,49.58,0,105.15,105.15,0,0,0,19.14,8.07C-3,42.21-8.58,75.39,1.1,107.53a107.24,107.24,0,0,0,32.44,16.59,77.7,77.7,0,0,0,6.83-11.11,68.8,68.8,0,0,1-10.85-5.25c.92-.68,1.81-1.4,2.67-2.15a76.49,76.49,0,0,0,52.82,0c.86.75,1.75,1.47,2.67,2.15a68.8,68.8,0,0,1-10.85,5.25,77.7,77.7,0,0,0,6.83,11.11,107.24,107.24,0,0,0,32.44-16.59C137.11,75.39,131.25,42.21,107.7,8.07ZM42.45,71.49c-6.39,0-11.65-5.88-11.65-13.11S36,45.27,42.45,45.27,54.1,51.15,54.1,58.38,48.84,71.49,42.45,71.49Zm42.24,0c-6.39,0-11.65-5.88-11.65-13.11S78.25,45.27,84.69,45.27,96.34,51.15,96.34,58.38,91.08,71.49,84.69,71.49Z"/>
                </svg>
                <svg class="brand-icon spotify" viewBox="0 0 24 24">
                    <path d="M12 2C6.477 2 2 6.477 2 12s4.477 10 10 10 10-4.477 10-10S17.523 2 12 2zm4.586 14.424c-.18.295-.565.387-.86.207-2.377-1.454-5.37-1.783-8.893-.982-.336.076-.67-.135-.746-.472-.076-.336.136-.67.472-.746 3.854-.88 7.15-.507 9.82 1.13.295.18.387.563.207.863zm1.224-2.723c-.226.367-.707.487-1.074.26-2.72-1.672-6.87-2.157-10.075-1.182-.413.125-.85-.107-.975-.52-.125-.413.107-.85.52-.975 3.66-1.11 8.224-.572 11.343 1.345.367.227.487.708.26 1.072zm.105-2.825C14.39 8.718 8.577 8.526 5.21 9.548c-.516.156-1.063-.135-1.22-.65-.156-.516.136-1.063.65-1.22 3.86-1.17 10.287-.953 14.34 1.455.464.276.613.876.337 1.34-.276.46-.875.61-1.34.334z"/>
                </svg>
            </div>
            <h1>Developer Auth Portal</h1>
            <p class="subtitle">Securely authenticate your Discord and Spotify accounts and register credentials in the centralized database pool.</p>

            <div style="background: rgba(255, 255, 255, 0.02); border: 1px solid var(--border-light); border-radius: 12px; padding: 1.5rem; margin-bottom: 2.25rem; text-align: left;">
                <h4 style="font-size: 0.95rem; margin-bottom: 0.5rem; color: #ffffff;">Unified Account Storage</h4>
                <p style="font-size: 0.85rem; color: var(--text-secondary); line-height: 1.4;">
                    Your account links are stored under a single, central user identity defined by your unique Discord Account ID. Log in with Discord first to initialize your dashboard.
                </p>
            </div>
            
            <a href="/login/discord" class="btn btn-discord" style="width: 100%;">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M15 3h6v6M10 14L21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/></svg>
                Step 1: Connect Discord
            </a>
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
        <title>OAuth Error</title>
        <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap" rel="stylesheet">
        <style>
            {CSS_STYLING}
        </style>
    </head>
    <body>
        <div class="background-glow"></div>
        <div class="card" style="max-width: 580px;">
            <div class="logo-container">
                <svg class="brand-icon" style="fill: var(--danger-red);" viewBox="0 0 24 24" width="64" height="64">
                    <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-2h2v2zm0-4h-2V7h2v6z"/>
                </svg>
            </div>
            <h1>Authentication Failed</h1>
            <p class="subtitle">An error was encountered during the OAuth authentication flow.</p>
            
            <div class="error-alert">
                <strong>Error details:</strong><br>
                {error_message}
            </div>
            
            <a href="/" class="btn btn-secondary" style="width: 100%;">
                Return to Home
            </a>
        </div>
    </body>
    </html>
    """

# --- Formatters and Helpers for Spotify Statistics ---
def format_seconds(secs):
    if not secs:
        return "0m"
    hours = secs // 3600
    minutes = (secs % 3600) // 60
    if hours > 0:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"

def format_ms(ms):
    if not ms:
        return "0:00"
    secs = ms // 1000
    minutes = secs // 60
    seconds = secs % 60
    return f"{minutes}:{seconds:02d}"

def format_played_at(iso_str):
    try:
        clean_str = iso_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(clean_str)
        now = datetime.now(timezone.utc)
        diff = now - dt
        diff_secs = int(diff.total_seconds())
        if diff_secs < 60:
            return "Just now"
        elif diff_secs < 3600:
            return f"{diff_secs // 60}m ago"
        elif diff_secs < 86400:
            return f"{diff_secs // 3600}h ago"
        else:
            return f"{diff.days}d ago"
    except Exception:
        return iso_str[:16].replace("T", " ")

async def get_valid_spotify_token(db_pool, user_uuid):
    row = await db_pool.fetchrow(
        """
        SELECT a.id, t.access_token, t.refresh_token, t.expires_at
        FROM oauth_accounts a
        JOIN oauth_tokens t ON a.id = t.account_id
        WHERE a.user_id = $1 AND a.provider = 'spotify';
        """,
        user_uuid
    )
    if not row:
        return None
    access_token = row['access_token']
    expires_at = row['expires_at']
    refresh_token = row['refresh_token']
    
    now = datetime.now(timezone.utc)
    if expires_at and now >= expires_at - timedelta(seconds=30):
        if refresh_token:
            print("Spotify token expired. Refreshing automatically...")
            token_url = "https://accounts.spotify.com/api/token"
            auth_bytes = f"{SPOTIFY_CLIENT_ID}:{SPOTIFY_CLIENT_SECRET}".encode("utf-8")
            auth_header = base64.b64encode(auth_bytes).decode("utf-8")
            headers = {
                "Authorization": f"Basic {auth_header}",
                "Content-Type": "application/x-www-form-urlencoded"
            }
            data = {
                "grant_type": "refresh_token",
                "refresh_token": refresh_token
            }
            async with ClientSession() as session:
                async with session.post(token_url, data=data, headers=headers) as resp:
                    if resp.status == 200:
                        res = await resp.json()
                        new_access = res.get("access_token")
                        new_refresh = res.get("refresh_token") or refresh_token
                        new_expires = datetime.now(timezone.utc) + timedelta(seconds=res.get("expires_in", 3600))
                        await db_pool.execute(
                            """
                            UPDATE oauth_tokens
                            SET access_token = $1, refresh_token = $2, expires_at = $3, updated_at = NOW()
                            WHERE account_id = $4;
                            """,
                            new_access,
                            new_refresh,
                            new_expires,
                            row['id']
                        )
                        return new_access
        return None
    return access_token

async def get_valid_discord_token(db_pool, user_uuid):
    row = await db_pool.fetchrow(
        """
        SELECT a.id, t.access_token, t.refresh_token, t.expires_at
        FROM oauth_accounts a
        JOIN oauth_tokens t ON a.id = t.account_id
        WHERE a.user_id = $1 AND a.provider = 'discord';
        """,
        user_uuid
    )
    if not row:
        return None
    access_token = row['access_token']
    expires_at = row['expires_at']
    refresh_token = row['refresh_token']
    
    now = datetime.now(timezone.utc)
    if expires_at and now >= expires_at - timedelta(seconds=30):
        if refresh_token:
            print("Discord token expired. Refreshing automatically...")
            token_url = "https://discord.com/api/v10/oauth2/token"
            data = {
                "client_id": DISCORD_ID,
                "client_secret": DISCORD_SECRET,
                "grant_type": "refresh_token",
                "refresh_token": refresh_token
            }
            headers = {"Content-Type": "application/x-www-form-urlencoded"}
            async with ClientSession() as session:
                async with session.post(token_url, data=data, headers=headers) as resp:
                    if resp.status == 200:
                        res = await resp.json()
                        new_access = res.get("access_token")
                        new_refresh = res.get("refresh_token") or refresh_token
                        new_expires = datetime.now(timezone.utc) + timedelta(seconds=res.get("expires_in", 3600))
                        await db_pool.execute(
                            """
                            UPDATE oauth_tokens
                            SET access_token = $1, refresh_token = $2, expires_at = $3, updated_at = NOW()
                            WHERE account_id = $4;
                            """,
                            new_access,
                            new_refresh,
                            new_expires,
                            row['id']
                        )
                        return new_access
        return None
    return access_token

async def fetch_spotify_live_data(access_token):
    headers = {"Authorization": f"Bearer {access_token}"}
    async with ClientSession() as session:
        currently_playing = None
        try:
            async with session.get("https://api.spotify.com/v1/me/player/currently-playing", headers=headers) as resp:
                if resp.status == 200:
                    currently_playing = await resp.json()
        except Exception as e:
            print(f"Error fetching currently playing: {e}")
            
        top_tracks = None
        try:
            async with session.get("https://api.spotify.com/v1/me/top/tracks?limit=5", headers=headers) as resp:
                if resp.status == 200:
                    top_tracks = await resp.json()
        except Exception as e:
            print(f"Error fetching top tracks: {e}")
            
        recently_played = None
        try:
            async with session.get("https://api.spotify.com/v1/me/player/recently-played?limit=5", headers=headers) as resp:
                if resp.status == 200:
                    recently_played = await resp.json()
        except Exception as e:
            print(f"Error fetching recently played: {e}")
            
        return currently_playing, top_tracks, recently_played

async def fetch_spotify_db_stats(db_pool, spotify_account_uuid):
    if not db_pool:
        return None
    try:
        stats = await db_pool.fetchrow(
            """
            SELECT s.*, 
                   t.name AS track_name, t.album_cover AS track_cover,
                   art.name AS artist_name
            FROM spotify_statistics s
            LEFT JOIN spotify_tracks t ON s.favorite_track_id = t.spotify_id
            LEFT JOIN spotify_artists art ON s.favorite_artist_id = art.spotify_id
            WHERE s.account_id = $1;
            """,
            spotify_account_uuid
        )
        return stats
    except Exception as e:
        print(f"Error fetching Spotify DB stats: {e}")
        return None

def render_playback_widget_html(playback):
    if not playback:
        return """
        <div class="playback-card" style="opacity: 0.7;">
            <div class="playback-info">
                <div class="profile-fallback" style="width: 36px; height: 36px; border-radius: 4px; display: flex; align-items: center; justify-content: center; background: rgba(255,255,255,0.03);">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="var(--text-muted)" stroke-width="2"><path d="M11 18l-8-6 8-6v12zM21 18l-8-6 8-6v12z"/></svg>
                </div>
                <div class="playback-details">
                    <h4 style="font-size: 0.85rem; color: var(--text-secondary);">Player Offline</h4>
                    <p style="font-size: 0.7rem; color: var(--text-muted);">No active Spotify playback detected.</p>
                </div>
            </div>
        </div>
        """
        
    item = playback.get("item")
    if not item:
        return """
        <div class="playback-card" style="opacity: 0.7;">
            <div class="playback-info">
                <div class="playback-details">
                    <h4 style="font-size: 0.85rem; color: var(--text-secondary);">Non-Track Playback</h4>
                    <p style="font-size: 0.7rem; color: var(--text-muted);">Podcast or advertisement playing.</p>
                </div>
            </div>
        </div>
        """
        
    track_name = item.get("name", "Unknown Track")
    artists = ", ".join([a.get("name", "Unknown Artist") for a in item.get("artists", [])])
    album = item.get("album", {})
    images = album.get("images", [])
    cover_url = images[-1].get("url") if images else "" 
    duration_ms = item.get("duration_ms", 0)
    progress_ms = playback.get("progress_ms", 0)
    is_playing = playback.get("is_playing", False)
    
    progress_pct = (progress_ms / duration_ms * 100) if duration_ms > 0 else 0
    
    play_icon_svg = """<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/></svg>""" if is_playing else """<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" style="margin-left: 2px;"><polygon points="5 3 19 12 5 21 5 3"/></svg>"""
    cover_html = f'<img class="playback-cover" style="width: 36px; height: 36px;" src="{cover_url}" alt="Cover">' if cover_url else '<div class="profile-fallback" style="width: 36px; height: 36px; border-radius: 4px;"></div>'
    
    return f"""
    <div class="playback-card">
        <div class="playback-info">
            {cover_html}
            <div class="playback-details" style="flex: 1; overflow: hidden; text-align: left;">
                <h4 style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 200px;">{track_name}</h4>
                <p style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 200px;">{artists}</p>
            </div>
            <div class="playback-progress-container" style="flex: 2; margin-left: 1rem;">
                <span class="time-label">{format_ms(progress_ms)}</span>
                <div class="progress-bar-bg">
                    <div class="progress-bar-fill" style="width: {progress_pct}%;"></div>
                </div>
                <span class="time-label">{format_ms(duration_ms)}</span>
            </div>
        </div>
        <div class="playback-controls">
            <button class="btn-control" id="play-toggle-btn" onclick="togglePlayback()">
                {play_icon_svg}
            </button>
        </div>
    </div>
    """

def render_db_stats_grid_html(stats):
    if not stats:
        stats = {}
        
    listening_time = format_seconds(stats.get("total_listening_seconds", 0))
    plays = stats.get("total_plays", 0)
    fav_artist = stats.get("artist_name", "N/A")
    fav_track = stats.get("track_name", "N/A")
    session = format_seconds(stats.get("longest_session_seconds", 0))
    c_streak = stats.get("current_streak", 0)
    l_streak = stats.get("longest_streak", 0)
    songs = stats.get("songs_explored", 0)
    genre = stats.get("favorite_genre", "N/A")
    
    return f"""
    <div class="stats-grid">
        <div class="stat-box">
            <span class="stat-label">Listening Time</span>
            <span class="stat-value">{listening_time}</span>
        </div>
        <div class="stat-box">
            <span class="stat-label">Total Plays</span>
            <span class="stat-value">{plays}</span>
        </div>
        <div class="stat-box">
            <span class="stat-label">Favorite Artist</span>
            <span class="stat-value" style="font-size: 0.9rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%;" title="{fav_artist}">{fav_artist}</span>
        </div>
        <div class="stat-box">
            <span class="stat-label">Favorite Track</span>
            <span class="stat-value" style="font-size: 0.9rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%;" title="{fav_track}">{fav_track}</span>
        </div>
        <div class="stat-box">
            <span class="stat-label">Longest Session</span>
            <span class="stat-value">{session}</span>
        </div>
        <div class="stat-box">
            <span class="stat-label">Streaks</span>
            <span class="stat-value">{c_streak} <span style="font-size: 0.75rem; color: var(--text-muted); font-weight: normal;">/ {l_streak}d</span></span>
        </div>
        <div class="stat-box">
            <span class="stat-label">Unique Songs</span>
            <span class="stat-value">{songs}</span>
        </div>
        <div class="stat-box">
            <span class="stat-label">Favorite Genre</span>
            <span class="stat-value" style="font-size: 0.9rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%;" title="{genre}">{genre}</span>
        </div>
    </div>
    """

def render_recently_played_html(recently_played):
    if not recently_played or not recently_played.get("items"):
        return """
        <div style="padding: 1.5rem; text-align: center; color: var(--text-muted); font-size: 0.85rem;">
            No recently played tracks found.
        </div>
        """
    html = ""
    for item in recently_played.get("items", [])[:5]:
        track = item.get("track", {})
        track_name = track.get("name", "Unknown Track")
        artists = ", ".join([a.get("name", "Unknown Artist") for a in track.get("artists", [])])
        album = track.get("album", {})
        images = album.get("images", [])
        cover_url = images[-1].get("url") if images else "" 
        played_at_str = format_played_at(item.get("played_at", ""))
        
        cover_html = f'<img class="track-img" src="{cover_url}" alt="Cover">' if cover_url else '<div class="profile-fallback" style="width: 36px; height: 36px; border-radius: 4px;"></div>'
        html += f"""
        <div class="track-item">
            {cover_html}
            <div class="track-info" style="text-align: left;">
                <span class="track-name">{track_name}</span>
                <span class="track-artists">{artists}</span>
            </div>
            <span class="track-meta">{played_at_str}</span>
        </div>
        """
    return html

def render_top_tracks_html(top_tracks):
    if not top_tracks or not top_tracks.get("items"):
        return """
        <div style="padding: 1.5rem; text-align: center; color: var(--text-muted); font-size: 0.85rem;">
            No top tracks available.
        </div>
        """
    html = ""
    for idx, track in enumerate(top_tracks.get("items", [])[:5]):
        track_name = track.get("name", "Unknown Track")
        artists = ", ".join([a.get("name", "Unknown Artist") for a in track.get("artists", [])])
        album = track.get("album", {})
        images = album.get("images", [])
        cover_url = images[-1].get("url") if images else ""
        duration_ms = track.get("duration_ms", 0)
        
        cover_html = f'<img class="track-img" src="{cover_url}" alt="Cover">' if cover_url else '<div class="profile-fallback" style="width: 36px; height: 36px; border-radius: 4px;"></div>'
        html += f"""
        <div class="track-item">
            <span class="track-rank">#{idx+1}</span>
            {cover_html}
            <div class="track-info" style="text-align: left;">
                <span class="track-name">{track_name}</span>
                <span class="track-artists">{artists}</span>
            </div>
            <span class="track-meta">{format_ms(duration_ms)}</span>
        </div>
        """
    return html

def render_dashboard(discord_account, spotify_account, db_stats=None, current_playback=None, top_tracks=None, recently_played=None):
    # Discord Profile Data
    discord_name = discord_account.get("display_name", "Discord User")
    discord_avatar = discord_account.get("avatar_url")
    discord_uid = discord_account.get("provider_user_id", "Unknown")
    discord_access = discord_account.get("access_token", "")
    discord_refresh = discord_account.get("refresh_token", "")
    
    discord_avatar_html = ""
    if discord_avatar:
        discord_avatar_html = f'<img class="profile-avatar" src="{discord_avatar}" alt="Avatar">'
    else:
        discord_avatar_html = f"""
        <div class="profile-fallback">
            <span style="font-size: 1.5rem; font-weight: 700; color: var(--discord-blurple);">{discord_name[0].upper()}</span>
        </div>
        """
        
    # Spotify Profile Data
    spotify_connected = spotify_account is not None
    spotify_name = spotify_account.get("display_name", "") if spotify_connected else ""
    spotify_avatar = spotify_account.get("avatar_url", "") if spotify_connected else ""
    spotify_uid = spotify_account.get("provider_user_id", "") if spotify_connected else ""
    spotify_access = spotify_account.get("access_token", "") if spotify_connected else ""
    spotify_refresh = spotify_account.get("refresh_token", "") if spotify_connected else ""
    
    spotify_avatar_html = ""
    if spotify_connected:
        if spotify_avatar:
            spotify_avatar_html = f'<img class="profile-avatar" src="{spotify_avatar}" alt="Avatar">'
        else:
            spotify_avatar_html = f"""
            <div class="profile-fallback">
                <span style="font-size: 1.5rem; font-weight: 700; color: var(--spotify-green);">{spotify_name[0].upper()}</span>
            </div>
            """
            
    spotify_curl = f'curl -X GET "https://api.spotify.com/v1/me" \\\\\n  -H "Authorization: Bearer {spotify_access}"'
    discord_curl = f'curl -X GET "https://discord.com/api/v10/users/@me" \\\\\n  -H "Authorization: Bearer {discord_access}"'
    
    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Database Auth Dashboard</title>
        <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap" rel="stylesheet">
        <style>
            {CSS_STYLING}
        </style>
    </head>
    <body>
        <div class="background-glow"></div>
        <div class="card">
            <div class="header-bar">
                <div class="user-identity">
                    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" style="color: var(--discord-blurple);"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
                    <span style="font-weight: 600; font-size: 1.15rem;">Central User Portal</span>
                </div>
                <a href="/logout" class="btn btn-danger" style="padding: 0.5rem 1.2rem; font-size: 0.85rem; border-radius: 6px;">
                    Disconnect Session
                </a>
            </div>
            
            <h1 style="text-align: left; margin-bottom: 0.5rem; font-size: 1.75rem;">Account Connections</h1>
            <p class="subtitle" style="text-align: left; margin-bottom: 2rem;">Manage linked OAuth records persistent inside your PostgreSQL instance.</p>
            
            <div class="dashboard-grid">
                <!-- Discord Account Card -->
                <div class="provider-card discord-card">
                    <div class="card-header-status">
                        <span style="font-weight: 700; color: #ffffff; display: flex; align-items: center; gap: 0.4rem;">
                            <svg width="20" height="20" fill="var(--discord-blurple)" viewBox="0 0 127.14 96.36" style="margin-right: 2px;">
                                <path d="M107.7,8.07A105.15,105.15,0,0,0,77.26,0a77.19,77.19,0,0,0-3.3,6.83A96.67,96.67,0,0,0,52.88,6.83,77.19,77.19,0,0,0,49.58,0,105.15,105.15,0,0,0,19.14,8.07C-3,42.21-8.58,75.39,1.1,107.53a107.24,107.24,0,0,0,32.44,16.59,77.7,77.7,0,0,0,6.83-11.11,68.8,68.8,0,0,1-10.85-5.25c.92-.68,1.81-1.4,2.67-2.15a76.49,76.49,0,0,0,52.82,0c.86.75,1.75,1.47,2.67,2.15a68.8,68.8,0,0,1-10.85,5.25,77.7,77.7,0,0,0,6.83,11.11,107.24,107.24,0,0,0,32.44-16.59C137.11,75.39,131.25,42.21,107.7,8.07ZM42.45,71.49c-6.39,0-11.65-5.88-11.65-13.11S36,45.27,42.45,45.27,54.1,51.15,54.1,58.38,48.84,71.49,42.45,71.49Zm42.24,0c-6.39,0-11.65-5.88-11.65-13.11S78.25,45.27,84.69,45.27,96.34,51.15,96.34,58.38,91.08,71.49,84.69,71.49Z"/>
                            </svg>
                            Discord
                        </span>
                        <span class="badge badge-connected">Connected</span>
                    </div>
                    
                    <div class="profile-row">
                        {discord_avatar_html}
                        <div class="profile-details">
                            <h3>{discord_name}</h3>
                            <p>UID: {discord_uid}</p>
                        </div>
                    </div>
                    
                    <div class="token-item">
                        <div class="token-label-bar">
                            <span>ACCESS TOKEN</span>
                            <button class="copy-btn" onclick="copyToken('discord-access')">Copy</button>
                        </div>
                        <div class="token-box" id="discord-access">{discord_access}</div>
                    </div>
                    
                    <div class="token-item">
                        <div class="token-label-bar">
                            <span>REFRESH TOKEN</span>
                            <button class="copy-btn" onclick="copyToken('discord-refresh')">Copy</button>
                        </div>
                        <div class="token-box" id="discord-refresh">{discord_refresh}</div>
                    </div>
                    
                    <button class="btn btn-secondary" id="refresh-discord-btn" style="margin-top: auto; padding: 0.65rem; font-size: 0.85rem;" onclick="refreshTokens('discord')">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-5.67"/></svg>
                        Refresh Discord Token
                    </button>
                </div>
                
                <!-- Spotify Account Card -->
                <div class="provider-card spotify-card">
                    {f"""
                    <div class="card-header-status">
                        <span style="font-weight: 700; color: #ffffff; display: flex; align-items: center; gap: 0.4rem;">
                            <svg width="20" height="20" fill="var(--spotify-green)" viewBox="0 0 24 24">
                                <path d="M12 2C6.477 2 2 6.477 2 12s4.477 10 10 10 10-4.477 10-10S17.523 2 12 2zm4.586 14.424c-.18.295-.565.387-.86.207-2.377-1.454-5.37-1.783-8.893-.982-.336.076-.67-.135-.746-.472-.076-.336.136-.67.472-.746 3.854-.88 7.15-.507 9.82 1.13.295.18.387.563.207.863zm1.224-2.723c-.226.367-.707.487-1.074.26-2.72-1.672-6.87-2.157-10.075-1.182-.413.125-.85-.107-.975-.52-.125-.413.107-.85.52-.975 3.66-1.11 8.224-.572 11.343 1.345.367.227.487.708.26 1.072zm.105-2.825C14.39 8.718 8.577 8.526 5.21 9.548c-.516.156-1.063-.135-1.22-.65-.156-.516.136-1.063.65-1.22 3.86-1.17 10.287-.953 14.34 1.455.464.276.613.876.337 1.34-.276.46-.875.61-1.34.334z"/>
                            </svg>
                            Spotify
                        </span>
                        <span class="badge badge-connected">Linked</span>
                    </div>
                    
                    <div class="profile-row">
                        {spotify_avatar_html}
                        <div class="profile-details">
                            <h3>{spotify_name}</h3>
                            <p>UID: {spotify_uid}</p>
                        </div>
                    </div>
                    
                    <div class="token-item">
                        <div class="token-label-bar">
                            <span>ACCESS TOKEN</span>
                            <button class="copy-btn" onclick="copyToken('spotify-access')">Copy</button>
                        </div>
                        <div class="token-box" id="spotify-access">{spotify_access}</div>
                    </div>
                    
                    <div class="token-item">
                        <div class="token-label-bar">
                            <span>REFRESH TOKEN</span>
                            <button class="copy-btn" onclick="copyToken('spotify-refresh')">Copy</button>
                        </div>
                        <div class="token-box" id="spotify-refresh">{spotify_refresh}</div>
                    </div>
                    
                    <button class="btn btn-secondary" id="refresh-spotify-btn" style="margin-top: auto; padding: 0.65rem; font-size: 0.85rem;" onclick="refreshTokens('spotify')">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-5.67"/></svg>
                        Refresh Spotify Token
                    </button>
                    """ if spotify_connected else f"""
                    <div class="spotify-placeholder">
                        <svg width="40" height="40" fill="rgba(29, 185, 84, 0.45)" viewBox="0 0 24 24">
                            <path d="M12 2C6.477 2 2 6.477 2 12s4.477 10 10 10 10-4.477 10-10S17.523 2 12 2zm4.586 14.424c-.18.295-.565.387-.86.207-2.377-1.454-5.37-1.783-8.893-.982-.336.076-.67-.135-.746-.472-.076-.336.136-.67.472-.746 3.854-.88 7.15-.507 9.82 1.13.295.18.387.563.207.863zm1.224-2.723c-.226.367-.707.487-1.074.26-2.72-1.672-6.87-2.157-10.075-1.182-.413.125-.85-.107-.975-.52-.125-.413.107-.85.52-.975 3.66-1.11 8.224-.572 11.343 1.345.367.227.487.708.26 1.072zm.105-2.825C14.39 8.718 8.577 8.526 5.21 9.548c-.516.156-1.063-.135-1.22-.65-.156-.516.136-1.063.65-1.22 3.86-1.17 10.287-.953 14.34 1.455.464.276.613.876.337 1.34-.276.46-.875.61-1.34.334z"/>
                        </svg>
                        <p class="placeholder-text">Link your Spotify developer credentials to this database identity record.</p>
                        <a href="/login/spotify" class="btn btn-spotify" style="width: auto; padding: 0.65rem 1.5rem; font-size: 0.85rem;">
                            Link Spotify Account
                        </a>
                    </div>
                    """}
                </div>
            </div>
            
            <div class="quickstart-section">
                <div class="section-title">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="color: var(--discord-blurple);"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>
                    Test Active Token Integrations
                </div>
                <div class="token-container" style="margin-bottom: 1rem;">
                    <div class="token-header">
                        <span class="token-label" style="font-size: 0.8rem;">Query Discord developer API with token:</span>
                        <button class="copy-btn" onclick="copyToken('discord-curl')">Copy Command</button>
                    </div>
                    <div class="token-box" id="discord-curl" style="max-height: 80px; font-size: 0.8rem; background: rgba(0, 0, 0, 0.45);">{discord_curl}</div>
                </div>
                
                {f"""
                <div class="token-container" style="margin-bottom: 0;">
                    <div class="token-header">
                        <span class="token-label" style="font-size: 0.8rem;">Query Spotify developer API with token:</span>
                        <button class="copy-btn" onclick="copyToken('spotify-curl')">Copy Command</button>
                    </div>
                    <div class="token-box" id="spotify-curl" style="max-height: 80px; font-size: 0.8rem; background: rgba(0, 0, 0, 0.45);">{spotify_curl}</div>
                </div>
                """ if spotify_connected else ""}
            </div>

            {f"""
            <!-- Spotify Statistics Section -->
            <div class="stats-title">Spotify Listening Insights</div>
            
            <!-- Playback Widget -->
            {render_playback_widget_html(current_playback)}
            
            <!-- Database Stats Grid -->
            {render_db_stats_grid_html(db_stats)}
            
            <!-- Lists (Recent & Top) -->
            <div class="tracks-row">
                <div class="tracks-column-card">
                    <div class="section-title" style="color: var(--spotify-green);">Recently Played</div>
                    {render_recently_played_html(recently_played)}
                </div>
                <div class="tracks-column-card">
                    <div class="section-title" style="color: var(--spotify-green);">Top Tracks (All Time)</div>
                    {render_top_tracks_html(top_tracks)}
                </div>
            </div>
            """ if spotify_connected else ""}
        </div>
        
        <div class="toast" id="toast">Copied to clipboard!</div>
        
        <script>
            function togglePlayback() {{
                const btn = document.getElementById('play-toggle-btn');
                if (!btn) return;
                btn.disabled = true;
                btn.style.opacity = '0.5';
                
                fetch('/player/toggle', {{ method: 'POST' }})
                    .then(response => {{
                        if (!response.ok) {{
                            throw new Error('Toggle request failed');
                        }}
                        return response.json();
                    }})
                    .then(data => {{
                        if (data.success) {{
                            showToast('Playback: ' + data.action);
                            setTimeout(() => window.location.reload(), 1000);
                        }} else {{
                            showToast('Failed to toggle playback');
                        }}
                    }})
                    .catch(err => {{
                        console.error(err);
                        showToast('Error toggling playback');
                    }})
                    .finally(() => {{
                        btn.disabled = false;
                        btn.style.opacity = '1';
                    }});
            }}

            function copyToken(elementId) {{
                const tokenBox = document.getElementById(elementId);
                if (!tokenBox) return;
                const tokenText = tokenBox.innerText;
                navigator.clipboard.writeText(tokenText).then(() => {{
                    showToast('Copied to clipboard!');
                }}).catch(err => {{
                    console.error('Failed to copy: ', err);
                }});
            }}
            
            function showToast(message) {{
                const toast = document.getElementById('toast');
                toast.innerText = message;
                toast.classList.add('show');
                setTimeout(() => {{
                    toast.classList.remove('show');
                }}, 2500);
            }}
            
            function refreshTokens(provider) {{
                const refreshBtn = document.getElementById('refresh-' + provider + '-btn');
                refreshBtn.disabled = true;
                refreshBtn.style.opacity = '0.7';
                refreshBtn.innerText = 'Refreshing...';
                
                fetch('/refresh/' + provider)
                    .then(response => {{
                        if (!response.ok) {{
                            throw new Error('Refresh request failed');
                        }}
                        return response.json();
                    }})
                    .then(data => {{
                        if (data.access_token) {{
                            document.getElementById(provider + '-access').innerText = data.access_token;
                            if (data.refresh_token) {{
                                document.getElementById(provider + '-refresh').innerText = data.refresh_token;
                            }}
                            
                            // Update curl visualizer
                            const url = provider === 'discord' ? 'https://discord.com/api/v10/users/@me' : 'https://api.spotify.com/v1/me';
                            const newCurl = 'curl -X GET "' + url + '" \\\\\\\\n  -H "Authorization: Bearer ' + data.access_token + '"';
                            document.getElementById(provider + '-curl').innerText = newCurl;
                            
                            showToast(provider.charAt(0).toUpperCase() + provider.slice(1) + ' token refreshed in DB!');
                        }} else {{
                            showToast('Token refresh returned empty result');
                        }}
                    }})
                    .catch(err => {{
                        console.error(err);
                        showToast('Error refreshing ' + provider + ' token');
                    }})
                    .finally(() => {{
                        refreshBtn.disabled = false;
                        refreshBtn.style.opacity = '1';
                        refreshBtn.innerHTML = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-5.67"/></svg> Refresh ' + provider.charAt(0).toUpperCase() + provider.slice(1) + ' Token';
                    }});
            }}
        </script>
    </body>
    </html>
    """

# Database Initialization
async def init_db(app):
    if not all([DB_HOST, DB_PORT, DB_DATABASE, DB_USER]):
        print("Database details are incomplete, skipping pool creation.")
        app['db_pool'] = None
        return
        
    try:
        app['db_pool'] = await asyncpg.create_pool(
            host=DB_HOST,
            port=int(DB_PORT),
            database=DB_DATABASE,
            user=DB_USER,
            password=DB_PASSWORD or "",
            min_size=1,
            max_size=10
        )
        print("PostgreSQL connection pool established successfully.")
    except Exception as e:
        print(f"Error establishing PostgreSQL connection pool: {e}")
        app['db_pool'] = e # Store the error message to display in UI

async def close_db(app):
    if 'db_pool' in app and isinstance(app['db_pool'], asyncpg.Pool):
        await app['db_pool'].close()
        print("PostgreSQL connection pool closed.")

# HTTP Handlers
async def index_handler(request):
    # 0. Check if this is an OAuth callback landing on root '/'
    if "code" in request.query and "state" in request.query:
        return await callback_handler(request)
        
    # 1. Config Check
    missing = []
    if not SPOTIFY_CLIENT_ID or not SPOTIFY_CLIENT_SECRET:
        missing.append("Spotify Client ID/Secret")
    if not DISCORD_ID or not DISCORD_SECRET:
        missing.append("Discord ID/Secret")
    if not all([DB_HOST, DB_PORT, DB_DATABASE, DB_USER]):
        missing.append("PostgreSQL Credentials (POSTGRESS_HOST, etc.)")
        
    if missing:
        return web.Response(text=render_config_needed(missing), content_type="text/html")
        
    db_pool = request.app.get('db_pool')
    if not db_pool:
        return web.Response(text=render_db_error("Connection pool is not initialized."), content_type="text/html")
    if isinstance(db_pool, Exception):
        return web.Response(text=render_db_error(str(db_pool)), content_type="text/html")
        
    # 2. Session Check
    user_session_id = request.cookies.get('user_session_id')
    if not user_session_id:
        return web.Response(text=render_login_page(), content_type="text/html")
        
    try:
        user_uuid = uuid.UUID(user_session_id)
    except ValueError:
        response = web.Response(text=render_login_page(), content_type="text/html")
        response.del_cookie('user_session_id')
        return response
        
    # 3. Fetch Linked Accounts from DB
    try:
        # Verify Discord and trigger auto refresh if needed
        discord_access = await get_valid_discord_token(db_pool, user_uuid)
        
        discord_row = await db_pool.fetchrow(
            """
            SELECT a.provider_user_id, a.display_name, a.avatar_url, t.access_token, t.refresh_token, t.expires_at
            FROM oauth_accounts a
            LEFT JOIN oauth_tokens t ON a.id = t.account_id
            WHERE a.user_id = $1 AND a.provider = 'discord';
            """,
            user_uuid
        )
        
        # If Discord row not found, database might have been cleared; force re-login
        if not discord_row:
            response = web.Response(text=render_login_page(), content_type="text/html")
            response.del_cookie('user_session_id')
            return response
            
        # Verify Spotify and trigger auto refresh if needed
        spotify_access = await get_valid_spotify_token(db_pool, user_uuid)
        
        spotify_row = await db_pool.fetchrow(
            """
            SELECT a.id, a.provider_user_id, a.display_name, a.avatar_url, t.access_token, t.refresh_token, t.expires_at
            FROM oauth_accounts a
            LEFT JOIN oauth_tokens t ON a.id = t.account_id
            WHERE a.user_id = $1 AND a.provider = 'spotify';
            """,
            user_uuid
        )
        
        db_stats = None
        current_playback = None
        top_tracks = None
        recently_played = None
        
        if spotify_row and spotify_access:
            db_stats = await fetch_spotify_db_stats(db_pool, spotify_row['id'])
            current_playback, top_tracks, recently_played = await fetch_spotify_live_data(spotify_access)
            
    except Exception as e:
        return web.Response(text=render_db_error(f"Query error: {e}"), content_type="text/html")
        
    return web.Response(
        text=render_dashboard(
            discord_row, 
            spotify_row, 
            db_stats=db_stats, 
            current_playback=current_playback, 
            top_tracks=top_tracks, 
            recently_played=recently_played
        ), 
        content_type="text/html"
    )

async def login_discord_handler(request):
    discord_auth_url = "https://discord.com/oauth2/authorize?" + urllib.parse.urlencode({
        "client_id": DISCORD_ID,
        "redirect_uri": DISCORD_REDIRECT_URI,
        "response_type": "code",
        "scope": DISCORD_SCOPE,
        "state": "discord"
    })
    return web.HTTPFound(discord_auth_url)

async def login_spotify_handler(request):
    user_session_id = request.cookies.get('user_session_id')
    if not user_session_id:
        return web.HTTPFound('/')
        
    spotify_auth_url = "https://accounts.spotify.com/authorize?" + urllib.parse.urlencode({
        "client_id": SPOTIFY_CLIENT_ID,
        "redirect_uri": SPOTIFY_REDIRECT_URI,
        "response_type": "code",
        "scope": SPOTIFY_SCOPE,
        "state": "spotify"
    })
    return web.HTTPFound(spotify_auth_url)

async def callback_handler(request):
    code = request.query.get("code")
    error = request.query.get("error")
    state = request.query.get("state", "")
    
    if error:
        return web.Response(text=render_error(f"OAuth returned error: {error}"), content_type="text/html")
    if not code:
        return web.Response(text=render_error("Authorization code was not returned."), content_type="text/html")
        
    db_pool = request.app.get('db_pool')
    if not db_pool or isinstance(db_pool, Exception):
        return web.Response(text=render_db_error("Database is offline. Unable to store credentials."), content_type="text/html")
        
    # --- Discord Callback Flow ---
    if "discord" in state:
        token_url = "https://discord.com/api/v10/oauth2/token"
        data = {
            "client_id": DISCORD_ID,
            "client_secret": DISCORD_SECRET,
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": DISCORD_REDIRECT_URI
        }
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        
        async with ClientSession() as session:
            async with session.post(token_url, data=data, headers=headers) as resp:
                if resp.status != 200:
                    resp_text = await resp.text()
                    return web.Response(text=render_error(f"Failed to fetch Discord access token. Details: {resp_text}"), content_type="text/html")
                tokens = await resp.json()
                
            # Fetch Discord profile details
            profile_url = "https://discord.com/api/v10/users/@me"
            profile_headers = {"Authorization": f"Bearer {tokens.get('access_token')}"}
            async with session.get(profile_url, headers=profile_headers) as profile_resp:
                if profile_resp.status != 200:
                    resp_text = await profile_resp.text()
                    return web.Response(text=render_error(f"Failed to fetch Discord profile details. Details: {resp_text}"), content_type="text/html")
                discord_profile = await profile_resp.json()
                
        # Parse Profile Info
        discord_uid = discord_profile.get("id")
        discord_name = discord_profile.get("username")
        avatar_hash = discord_profile.get("avatar")
        discord_avatar_url = f"https://cdn.discordapp.com/avatars/{discord_uid}/{avatar_hash}.png" if avatar_hash else ""
        
        try:
            # Transactionally store in database
            async with db_pool.acquire() as conn:
                async with conn.transaction():
                    # 1. Insert user
                    user_uuid = await conn.fetchval(
                        """
                        INSERT INTO users (discord_user_id)
                        VALUES ($1)
                        ON CONFLICT (discord_user_id)
                        DO UPDATE SET updated_at = NOW()
                        RETURNING id;
                        """,
                        int(discord_uid)
                    )
                    
                    # 2. Insert oauth account
                    account_uuid = await conn.fetchval(
                        """
                        INSERT INTO oauth_accounts (user_id, provider, provider_user_id, display_name, avatar_url)
                        VALUES ($1, 'discord', $2, $3, $4)
                        ON CONFLICT (provider, provider_user_id)
                        DO UPDATE SET display_name = EXCLUDED.display_name, avatar_url = EXCLUDED.avatar_url, updated_at = NOW()
                        RETURNING id;
                        """,
                        user_uuid,
                        discord_uid,
                        discord_name,
                        discord_avatar_url
                    )
                    
                    # 3. Insert oauth token
                    expires_at = datetime.now(timezone.utc) + timedelta(seconds=tokens.get("expires_in", 3600))
                    await conn.execute(
                        """
                        INSERT INTO oauth_tokens (account_id, access_token, refresh_token, expires_at)
                        VALUES ($1, $2, $3, $4)
                        ON CONFLICT (account_id)
                        DO UPDATE SET access_token = EXCLUDED.access_token, refresh_token = EXCLUDED.refresh_token, expires_at = EXCLUDED.expires_at, updated_at = NOW();
                        """,
                        account_uuid,
                        tokens.get("access_token"),
                        tokens.get("refresh_token"),
                        expires_at
                    )
        except Exception as e:
            return web.Response(text=render_error(f"Database insertion error: {e}"), content_type="text/html")
            
        # Set session cookie and redirect to dashboard
        response = web.HTTPFound('/')
        response.set_cookie('user_session_id', str(user_uuid), httponly=True, max_age=31536000) # 1 year cookie
        return response
        
    # --- Spotify Callback Flow ---
    elif "spotify" in state:
        user_session_id = request.cookies.get('user_session_id')
        if not user_session_id:
            return web.Response(text=render_error("Session missing. Please log in with Discord first."), content_type="text/html")
            
        try:
            user_uuid = uuid.UUID(user_session_id)
        except ValueError:
            return web.Response(text=render_error("Session is corrupt. Please reconnect Discord."), content_type="text/html")
            
        # Token Request
        token_url = "https://accounts.spotify.com/api/token"
        auth_bytes = f"{SPOTIFY_CLIENT_ID}:{SPOTIFY_CLIENT_SECRET}".encode("utf-8")
        auth_header = base64.b64encode(auth_bytes).decode("utf-8")
        
        headers = {
            "Authorization": f"Basic {auth_header}",
            "Content-Type": "application/x-www-form-urlencoded"
        }
        
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": SPOTIFY_REDIRECT_URI
        }
        
        async with ClientSession() as session:
            async with session.post(token_url, data=data, headers=headers) as resp:
                if resp.status != 200:
                    resp_text = await resp.text()
                    return web.Response(text=render_error(f"Failed to fetch Spotify access token. Details: {resp_text}"), content_type="text/html")
                tokens = await resp.json()
                
            # Fetch Spotify profile details
            profile_url = "https://api.spotify.com/v1/me"
            profile_headers = {"Authorization": f"Bearer {tokens.get('access_token')}"}
            async with session.get(profile_url, headers=profile_headers) as profile_resp:
                if profile_resp.status != 200:
                    resp_text = await profile_resp.text()
                    return web.Response(text=render_error(f"Failed to fetch Spotify profile details. Details: {resp_text}"), content_type="text/html")
                spotify_profile = await profile_resp.json()
                
        # Parse Profile Info
        spotify_uid = spotify_profile.get("id")
        spotify_name = spotify_profile.get("display_name")
        spotify_images = spotify_profile.get("images", [])
        spotify_avatar_url = spotify_images[0].get("url") if spotify_images and len(spotify_images) > 0 else ""
        
        try:
            # Transactionally store in database
            async with db_pool.acquire() as conn:
                async with conn.transaction():
                    # 1. Insert Spotify oauth account linked to user UUID
                    account_uuid = await conn.fetchval(
                        """
                        INSERT INTO oauth_accounts (user_id, provider, provider_user_id, display_name, avatar_url)
                        VALUES ($1, 'spotify', $2, $3, $4)
                        ON CONFLICT (provider, provider_user_id)
                        DO UPDATE SET display_name = EXCLUDED.display_name, avatar_url = EXCLUDED.avatar_url, updated_at = NOW()
                        RETURNING id;
                        """,
                        user_uuid,
                        spotify_uid,
                        spotify_name,
                        spotify_avatar_url
                    )
                    
                    # 2. Insert oauth token
                    expires_at = datetime.now(timezone.utc) + timedelta(seconds=tokens.get("expires_in", 3600))
                    await conn.execute(
                        """
                        INSERT INTO oauth_tokens (account_id, access_token, refresh_token, expires_at)
                        VALUES ($1, $2, $3, $4)
                        ON CONFLICT (account_id)
                        DO UPDATE SET access_token = EXCLUDED.access_token, refresh_token = EXCLUDED.refresh_token, expires_at = EXCLUDED.expires_at, updated_at = NOW();
                        """,
                        account_uuid,
                        tokens.get("access_token"),
                        tokens.get("refresh_token"),
                        expires_at
                    )
        except Exception as e:
            return web.Response(text=render_error(f"Database insertion error: {e}"), content_type="text/html")
            
        return web.HTTPFound('/')
        
    return web.Response(text=render_error("Invalid state multiplex routing."), content_type="text/html")

async def refresh_handler(request):
    provider = request.match_info.get('provider')
    if provider not in ['discord', 'spotify']:
        return web.json_response({"error": "Invalid provider"}, status=400)
        
    user_session_id = request.cookies.get('user_session_id')
    if not user_session_id:
        return web.json_response({"error": "Unauthorized session"}, status=401)
        
    try:
        user_uuid = uuid.UUID(user_session_id)
    except ValueError:
        return web.json_response({"error": "Invalid session uuid"}, status=400)
        
    db_pool = request.app.get('db_pool')
    if not db_pool or isinstance(db_pool, Exception):
        return web.json_response({"error": "Database is offline"}, status=500)
        
    # Get refresh token from database
    try:
        row = await db_pool.fetchrow(
            """
            SELECT a.id, t.refresh_token
            FROM oauth_accounts a
            JOIN oauth_tokens t ON a.id = t.account_id
            WHERE a.user_id = $1 AND a.provider = $2;
            """,
            user_uuid,
            provider
        )
    except Exception as e:
        return web.json_response({"error": f"Database query error: {e}"}, status=500)
        
    if not row or not row['refresh_token']:
        return web.json_response({"error": "No refresh token available in database"}, status=400)
        
    refresh_token = row['refresh_token']
    
    # Perform standard refresh
    new_tokens = {}
    if provider == 'discord':
        token_url = "https://discord.com/api/v10/oauth2/token"
        data = {
            "client_id": DISCORD_ID,
            "client_secret": DISCORD_SECRET,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token
        }
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        
        async with ClientSession() as session:
            async with session.post(token_url, data=data, headers=headers) as resp:
                if resp.status != 200:
                    resp_text = await resp.text()
                    return web.json_response({"error": f"Discord refresh request failed ({resp.status})", "details": resp_text}, status=resp.status)
                new_tokens = await resp.json()
                
    elif provider == 'spotify':
        token_url = "https://accounts.spotify.com/api/token"
        auth_bytes = f"{SPOTIFY_CLIENT_ID}:{SPOTIFY_CLIENT_SECRET}".encode("utf-8")
        auth_header = base64.b64encode(auth_bytes).decode("utf-8")
        
        headers = {
            "Authorization": f"Basic {auth_header}",
            "Content-Type": "application/x-www-form-urlencoded"
        }
        
        data = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token
        }
        
        async with ClientSession() as session:
            async with session.post(token_url, data=data, headers=headers) as resp:
                if resp.status != 200:
                    resp_text = await resp.text()
                    return web.json_response({"error": f"Spotify refresh request failed ({resp.status})", "details": resp_text}, status=resp.status)
                new_tokens = await resp.json()
                
    # Save new tokens in DB
    try:
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=new_tokens.get("expires_in", 3600))
        await db_pool.execute(
            """
            UPDATE oauth_tokens
            SET access_token = $1, refresh_token = COALESCE($2, refresh_token), expires_at = $3, updated_at = NOW()
            WHERE account_id = $4;
            """,
            new_tokens.get("access_token"),
            new_tokens.get("refresh_token"),
            expires_at,
            row['id']
        )
    except Exception as e:
        return web.json_response({"error": f"Database token update failed: {e}"}, status=500)
        
    return web.json_response({
        "access_token": new_tokens.get("access_token"),
        "refresh_token": new_tokens.get("refresh_token") or refresh_token
    })

async def logout_handler(request):
    response = web.HTTPFound('/')
    response.del_cookie('user_session_id')
    return response

async def player_toggle_handler(request):
    user_session_id = request.cookies.get('user_session_id')
    if not user_session_id:
        return web.json_response({"error": "Unauthorized"}, status=401)
    try:
        user_uuid = uuid.UUID(user_session_id)
    except ValueError:
        return web.json_response({"error": "Invalid session"}, status=400)
        
    db_pool = request.app.get('db_pool')
    if not db_pool or isinstance(db_pool, Exception):
        return web.json_response({"error": "Database is offline"}, status=500)
        
    token = await get_valid_spotify_token(db_pool, user_uuid)
    if not token:
        return web.json_response({"error": "Spotify not connected"}, status=400)
        
    headers = {"Authorization": f"Bearer {token}"}
    async with ClientSession() as session:
        is_playing = False
        try:
            async with session.get("https://api.spotify.com/v1/me/player/currently-playing", headers=headers) as cp_resp:
                if cp_resp.status == 200:
                    cp_state = await cp_resp.json()
                    is_playing = cp_state.get("is_playing", False)
        except Exception:
            pass
            
        if is_playing:
            try:
                async with session.put("https://api.spotify.com/v1/me/player/pause", headers=headers) as pause_resp:
                    status = pause_resp.status
            except Exception:
                status = 500
            action = "paused"
        else:
            try:
                async with session.put("https://api.spotify.com/v1/me/player/play", headers=headers) as play_resp:
                    status = play_resp.status
            except Exception:
                status = 500
            action = "playing"
            
    return web.json_response({"success": True, "action": action, "status": status})

# Main entrypoint
def main():
    app = web.Application()
    
    # Add database lifecycle hooks
    app.on_startup.append(init_db)
    app.on_cleanup.append(close_db)
    
    # Setup routing
    app.router.add_get('/', index_handler)
    app.router.add_get('/login/discord', login_discord_handler)
    app.router.add_get('/login/spotify', login_spotify_handler)
    app.router.add_get('/callback', callback_handler)
    app.router.add_get('/refresh/{provider}', refresh_handler)
    app.router.add_get('/logout', logout_handler)
    app.router.add_post('/player/toggle', player_toggle_handler)
    
    print(f"Starting Unified Auth Server on http://localhost:{PORT}")
    print(f"PostgreSQL target host: {DB_HOST}:{DB_PORT}")
    print(f"Discord Application ID: {DISCORD_ID}")
    print(f"Spotify Client ID: {SPOTIFY_CLIENT_ID}")
    
    web.run_app(app, host='0.0.0.0', port=PORT)

if __name__ == '__main__':
    main()