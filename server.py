#!/usr/bin/env python3
"""
Remote Terminal Server
Web-based terminal emulator with WebSocket support.
Access: http://your-vps:8080
"""

import os
import sys
import asyncio
import logging
from threading import Thread
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize Flask + SocketIO
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'remote-terminal-secret-2024')
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Store terminal sessions
terminal_sessions = {}

# VPS connection info
VPS_HOST = os.environ.get('VPS_HOST', '43.161.254.31')
VPS_USER = os.environ.get('VPS_USER', 'ubuntu')
VPS_PASS = os.environ.get('VPS_PASSWORD', 'Opgzs123!')

# Path to upload scripts
UPLOAD_PATH = '/home/ubuntu/remote_terminal/scripts'
VPS_SCRIPT_DIR = '/home/ubuntu/remote_terminal/scripts'


def get_bash_command(cmd):
    """Wrap command for SSH execution on VPS."""
    # Escape special characters for shell
    escaped_cmd = cmd.replace("'", "'\\''")
    return f"sshpass -p '{VPS_PASS}' ssh -o StrictHostKeyChecking=no -o ConnectTimeout=10 {VPS_USER}@{VPS_HOST} '{escaped_cmd}'"


@app.route('/')
def index():
    """Main terminal page."""
    return render_template('index.html')


@app.route('/health')
def health():
    """Health check endpoint."""
    return jsonify({'status': 'ok', 'vps': VPS_HOST})


@socketio.on('connect')
def handle_connect():
    """Handle new terminal connection."""
    session_id = request.sid
    logger.info(f"Terminal connected: {session_id}")
    emit('output', {'type': 'system', 'data': f"\r\n\x1b[1;36m=== Remote Terminal ===\x1b[0m\r\n"})
    emit('output', {'type': 'system', 'data': f"Connecting to {VPS_USER}@{VPS_HOST}...\r\n"})


@socketio.on('input')
def handle_input(data):
    """Handle terminal input."""
    session_id = request.sid
    command = data.get('command', '')
    
    if not command:
        return
    
    # Log command
    logger.info(f"Command from {session_id}: {command[:100]}")
    
    try:
        import subprocess
        
        # Build SSH command
        if command.strip():
            ssh_cmd = get_bash_command(command)
        else:
            ssh_cmd = None
        
        if ssh_cmd:
            # Execute via SSH
            result = subprocess.run(
                ssh_cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            output = result.stdout if result.stdout else ''
            error = result.stderr if result.stderr else ''
            
            # Send output
            if output:
                emit('output', {'type': 'stdout', 'data': output})
            if error:
                emit('output', {'type': 'stderr', 'data': f"\x1b[31m{error}\x1b[0m"})
            if result.returncode != 0 and not output and not error:
                emit('output', {'type': 'stderr', 'data': f"\x1b[31mCommand exited with code {result.returncode}\x1b[0m"})
        else:
            emit('output', {'type': 'stdout', 'data': ''})
            
    except subprocess.TimeoutExpired:
        emit('output', {'type': 'stderr', 'data': '\x1b[31mCommand timed out\x1b[0m\r\n'})
    except Exception as e:
        logger.error(f"Error executing command: {e}")
        emit('output', {'type': 'stderr', 'data': f'\x1b[31mError: {str(e)}\x1b[0m\r\n'})


@socketio.on('resize')
def handle_resize(data):
    """Handle terminal resize."""
    # Could implement for actual terminal resize
    pass


@socketio.on('disconnect')
def handle_disconnect():
    """Handle terminal disconnect."""
    logger.info(f"Terminal disconnected: {request.sid}")


def ensure_vps_directory():
    """Ensure the remote directory exists on VPS."""
    import subprocess
    try:
        cmd = f"sshpass -p '{VPS_PASS}' ssh -o StrictHostKeyChecking=no {VPS_USER}@{VPS_HOST} 'mkdir -p {VPS_SCRIPT_DIR}'"
        subprocess.run(cmd, shell=True, capture_output=True, timeout=10)
        logger.info(f"VPS directory ensured: {VPS_SCRIPT_DIR}")
    except Exception as e:
        logger.warning(f"Could not ensure VPS directory: {e}")


if __name__ == '__main__':
    # Ensure VPS directory exists
    ensure_vps_directory()
    
    port = int(os.environ.get('PORT', 8080))
    logger.info(f"Starting Remote Terminal on port {port}")
    logger.info(f"VPS: {VPS_USER}@{VPS_HOST}")
    
    socketio.run(
        app,
        host='0.0.0.0',
        port=port,
        debug=False,
        allow_unsafe_werkzeug=True
    )