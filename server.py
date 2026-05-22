#!/usr/bin/env python3
"""
Remote Terminal Server - Web-based terminal emulator
Runs directly on VPS - no SSH needed
"""

import os, sys, logging, subprocess
from flask import Flask, render_template, jsonify
from flask_socketio import SocketIO, emit

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'remote-terminal-2024')
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

VPS_USER = os.environ.get('VPS_USER', 'ubuntu')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/health')
def health():
    return jsonify({'status': 'ok'})

@socketio.on('connect')
def handle_connect():
    emit('output', {'type': 'system', 'data': f'\r\n=== Remote Terminal ===\r\nRunning on {VPS_USER}@{os.uname().nodename}\r\n'})

@socketio.on('input')
def handle_input(data):
    cmd = data.get('command', '')
    if not cmd:
        emit('output', {'type': 'stdout', 'data': '\r\n'})
        return
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
        if result.stdout:
            emit('output', {'type': 'stdout', 'data': result.stdout})
        if result.stderr:
            emit('output', {'type': 'stderr', 'data': result.stderr})
        if result.returncode != 0 and not result.stdout and not result.stderr:
            emit('output', {'type': 'stderr', 'data': f'Exit code: {result.returncode}\r\n'})
    except subprocess.TimeoutExpired:
        emit('output', {'type': 'stderr', 'data': 'Command timed out\r\n'})
    except Exception as e:
        emit('output', {'type': 'stderr', 'data': f'Error: {str(e)}\r\n'})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8888))
    logger.info(f"Starting Remote Terminal on port {port}")
    socketio.run(app, host='0.0.0.0', port=port, debug=False, allow_unsafe_werkzeug=True)
