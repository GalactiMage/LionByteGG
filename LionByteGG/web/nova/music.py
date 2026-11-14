"""LionBeatsGG music bot dashboard and API proxy.

Part of Nova (see app.py). Moved here verbatim from the old single app.py."""

from datetime import datetime, timezone
from flask import jsonify, redirect, render_template, request
import os
import requests

from .core import (
    api_auth_required, api_perm_required, app, has_perm, log_activity, login_required,
    page_permission_required,
)


# ============ LIONBEATSGG MUSIC BOT ROUTES ============

MUSIC_BOT_API_URL = os.environ.get('MUSIC_BOT_API_URL', 'http://127.0.0.1:3847')
# One shared HTTP session for every call to the music bot: reuses the TCP
# connection (faster) and always sends the shared API key from .env.
_music_http = requests.Session()
if os.environ.get('MUSIC_BOT_API_KEY'):
    _music_http.headers['X-API-Key'] = os.environ['MUSIC_BOT_API_KEY']

@app.route('/music/dashboard')
@login_required
@page_permission_required('page.music_dashboard')
def music_dashboard():
    return render_template('music_dashboard.html')

@app.route('/music/nowplaying')
@login_required
@page_permission_required('page.music_dashboard')
def music_nowplaying():
    return render_template('music_dashboard.html')

@app.route('/music/settings')
@login_required
@page_permission_required('page.music_dashboard')
def music_settings():
    # Bot settings now live in the Settings hub.
    return redirect('/settings#lionbeats')

@app.route('/music/features')
@login_required
@page_permission_required('page.music_features')
def music_features():
    """Music bot features page with quiz, stats, history, panels, controls, settings, commands"""
    return render_template('music_features.html')

@app.route('/api/music/status')
@api_auth_required
def api_music_status():
    """Proxy endpoint to fetch music bot status"""
    try:
        response = _music_http.get(f"{MUSIC_BOT_API_URL}/api/status", timeout=5)
        data = response.json()
        
        # Enhance with additional stats
        data['tracksToday'] = data.get('tracksToday', 0)
        data['totalListeners'] = sum(p.get('listenerCount', 1) for p in data.get('players', []))
        
        return jsonify(data)
    except requests.exceptions.ConnectionError:
        return jsonify({"error": "Music bot is not running", "status": "offline"}), 200
    except requests.exceptions.Timeout:
        return jsonify({"error": "Music bot did not respond in time", "status": "offline"}), 200
    except Exception as e:
        return jsonify({"error": str(e), "status": "offline"}), 200

@app.route('/api/music/top-tracks')
@api_auth_required
def api_music_top_tracks():
    """Get top played tracks"""
    try:
        response = _music_http.get(f"{MUSIC_BOT_API_URL}/api/stats", timeout=5)
        data = response.json()
        
        # Get top tracks from stats
        top_tracks = data.get('topTracks', [])
        if not top_tracks:
            # Try to build from history
            history_response = _music_http.get(f"{MUSIC_BOT_API_URL}/api/history?limit=500", timeout=5)
            history = history_response.json().get('history', [])
            
            # Count track plays
            track_counts = {}
            for item in history:
                title = item.get('title', 'Unknown')
                if title not in track_counts:
                    track_counts[title] = {'title': title, 'artist': item.get('author', 'Unknown'), 'plays': 0}
                track_counts[title]['plays'] += 1
            
            top_tracks = sorted(track_counts.values(), key=lambda x: x['plays'], reverse=True)[:10]
        
        return jsonify({'tracks': top_tracks})
    except Exception as e:
        return jsonify({'tracks': [], 'error': str(e)})

@app.route('/api/music/recent-activity')
@api_auth_required
def api_music_recent_activity():
    """Get recent music activity"""
    try:
        response = _music_http.get(f"{MUSIC_BOT_API_URL}/api/history?limit=20", timeout=5)
        history = response.json().get('history', [])
        
        activities = []
        for item in history[:10]:
            activities.append({
                'type': 'play',
                'user': item.get('requester', {}).get('username', 'Unknown'),
                'action': f"played {item.get('title', 'a track')}",
                'time': format_relative_time(item.get('playedAt', ''))
            })
        
        return jsonify({'activities': activities})
    except Exception as e:
        return jsonify({'activities': [], 'error': str(e)})

@app.route('/api/music/command/<command>', methods=['POST'])
@api_auth_required
@api_perm_required('music.player_controls')
def api_music_command(command):
    """Send a command to the music bot - finds first active player"""
    try:
        valid_commands = ['pause', 'resume', 'skip', 'stop']
        if command not in valid_commands:
            return jsonify({'success': False, 'error': 'Invalid command'})
        
        # First get the status to find an active player
        status_response = _music_http.get(f"{MUSIC_BOT_API_URL}/api/status", timeout=5)
        status = status_response.json()
        
        players = status.get('players', [])
        if not players:
            return jsonify({'success': False, 'error': 'No active music players'})
        
        # Get the first active player's guild ID
        guild_id = players[0].get('guildId')
        if not guild_id:
            return jsonify({'success': False, 'error': 'Could not find active player'})
        
        # Send command to that player
        response = _music_http.post(f"{MUSIC_BOT_API_URL}/api/player/{guild_id}/{command}", timeout=5)
        return jsonify(response.json())
    except requests.exceptions.ConnectionError:
        return jsonify({'success': False, 'error': 'Music bot is not running'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

def format_relative_time(timestamp_str):
    """Format a timestamp as relative time (e.g., '5m ago')"""
    try:
        if not timestamp_str:
            return 'Just now'
        
        timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
        now = datetime.now(timezone.utc)
        diff = now - timestamp
        
        seconds = diff.total_seconds()
        if seconds < 60:
            return 'Just now'
        elif seconds < 3600:
            return f'{int(seconds // 60)}m ago'
        elif seconds < 86400:
            return f'{int(seconds // 3600)}h ago'
        else:
            return f'{int(seconds // 86400)}d ago'
    except:
        return 'Recently'

@app.route('/api/music/history')
@api_auth_required
def api_music_history():
    """Proxy endpoint to fetch play history"""
    try:
        limit = request.args.get('limit', 100)
        response = _music_http.get(f"{MUSIC_BOT_API_URL}/api/history?limit={limit}", timeout=5)
        return jsonify(response.json())
    except requests.exceptions.ConnectionError:
        return jsonify({"error": "Music bot is not running", "history": []}), 200
    except Exception as e:
        return jsonify({"error": str(e), "history": []}), 200

@app.route('/api/music/history/clear', methods=['POST'])
@api_auth_required
@api_perm_required('music.history')
def api_music_history_clear():
    """Proxy endpoint to clear play history"""
    try:
        response = _music_http.post(f"{MUSIC_BOT_API_URL}/api/history/clear", timeout=5)
        return jsonify(response.json())
    except requests.exceptions.ConnectionError:
        return jsonify({"error": "Music bot is not running", "success": False}), 200
    except Exception as e:
        return jsonify({"error": str(e), "success": False}), 200

@app.route('/api/music/stats')
@api_auth_required
def api_music_stats():
    """Proxy endpoint to fetch music statistics"""
    try:
        response = _music_http.get(f"{MUSIC_BOT_API_URL}/api/stats", timeout=5)
        return jsonify(response.json())
    except requests.exceptions.ConnectionError:
        return jsonify({"error": "Music bot is not running", "totalPlays": 0}), 200
    except Exception as e:
        return jsonify({"error": str(e), "totalPlays": 0}), 200

@app.route('/api/music/stats/clear', methods=['POST'])
@api_auth_required
@api_perm_required('music.stats')
def api_music_stats_clear():
    """Proxy endpoint to clear statistics"""
    try:
        response = _music_http.post(f"{MUSIC_BOT_API_URL}/api/stats/clear", timeout=5)
        return jsonify(response.json())
    except requests.exceptions.ConnectionError:
        return jsonify({"error": "Music bot is not running", "success": False}), 200
    except Exception as e:
        return jsonify({"error": str(e), "success": False}), 200

@app.route('/api/music/quiz/songs', methods=['GET', 'POST', 'DELETE'])
@api_auth_required
def api_music_quiz_songs():
    """Proxy endpoint for quiz songs management"""
    try:
        if request.method == 'GET':
            response = _music_http.get(f"{MUSIC_BOT_API_URL}/api/quiz/songs", timeout=5)
        elif request.method == 'POST':
            if not has_perm('music.quiz_manager'):
                return jsonify({"error": "Permission denied"}), 403
            response = _music_http.post(f"{MUSIC_BOT_API_URL}/api/quiz/songs", 
                                    json=request.json, timeout=5)
        elif request.method == 'DELETE':
            if not has_perm('music.quiz_manager'):
                return jsonify({"error": "Permission denied"}), 403
            response = _music_http.delete(f"{MUSIC_BOT_API_URL}/api/quiz/songs", 
                                      json=request.json, timeout=5)
        return jsonify(response.json())
    except requests.exceptions.ConnectionError:
        return jsonify({"error": "Music bot is not running", "genres": [], "allSongs": {}}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 200

@app.route('/api/music/panels')
@api_auth_required
def api_music_panels():
    """Proxy endpoint to fetch music panels"""
    try:
        response = _music_http.get(f"{MUSIC_BOT_API_URL}/api/panels", timeout=5)
        return jsonify(response.json())
    except requests.exceptions.ConnectionError:
        return jsonify({"error": "Music bot is not running", "panels": []}), 200
    except Exception as e:
        return jsonify({"error": str(e), "panels": []}), 200

@app.route('/api/music/panels/<guild_id>', methods=['DELETE'])
@api_auth_required
@api_perm_required('music.panels')
def api_music_panel_delete(guild_id):
    """Proxy endpoint to delete a music panel"""
    try:
        response = _music_http.delete(f"{MUSIC_BOT_API_URL}/api/panels/{guild_id}", timeout=5)
        return jsonify(response.json())
    except requests.exceptions.ConnectionError:
        return jsonify({"error": "Music bot is not running", "success": False}), 200
    except Exception as e:
        return jsonify({"error": str(e), "success": False}), 200

@app.route('/api/music/settings', methods=['GET', 'PUT'])
@api_auth_required
def api_music_settings():
    """Proxy endpoint for bot settings"""
    try:
        if request.method == 'GET':
            response = _music_http.get(f"{MUSIC_BOT_API_URL}/api/settings", timeout=5)
        elif request.method == 'PUT':
            if not has_perm('music.settings'):
                return jsonify({"error": "Permission denied"}), 403
            response = _music_http.put(f"{MUSIC_BOT_API_URL}/api/settings",
                                   json=request.get_json(silent=True) or {}, timeout=5)
            if response.ok:
                log_activity("music_settings_saved", "music", "Updated LionBeatsGG bot settings")
        if response.status_code == 401:
            return jsonify({"error": "Nova and the music bot have different MUSIC_BOT_API_KEY values in their .env files."}), 200
        return jsonify(response.json())
    except requests.exceptions.ConnectionError:
        return jsonify({"error": "The LionBeatsGG bot isn't running, so settings can't be loaded or saved. Start it from the Master Terminal."}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 200

@app.route('/api/music/player/<guild_id>/<action>', methods=['POST'])
@api_auth_required
@api_perm_required('music.player_controls')
def api_music_player_action(guild_id, action):
    """Proxy endpoint for player control actions"""
    try:
        data = request.json if request.json else {}
        response = _music_http.post(f"{MUSIC_BOT_API_URL}/api/player/{guild_id}/{action}", 
                                json=data, timeout=5)
        return jsonify(response.json())
    except requests.exceptions.ConnectionError:
        return jsonify({"error": "Music bot is not running", "success": False}), 200
    except Exception as e:
        return jsonify({"error": str(e), "success": False}), 200

@app.route('/api/music/commands')
@api_auth_required
def api_music_commands():
    """Proxy endpoint to fetch commands list"""
    try:
        response = _music_http.get(f"{MUSIC_BOT_API_URL}/api/commands", timeout=5)
        return jsonify(response.json())
    except requests.exceptions.ConnectionError:
        return jsonify({"error": "Music bot is not running", "slashCommands": [], "prefixCommands": [], "buttonControls": []}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 200
