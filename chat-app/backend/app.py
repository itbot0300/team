import os
import sqlite3
from flask import Flask, request, jsonify, session, send_from_directory
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
import json
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'chat-app-secret-key-2026'
CORS(app, supports_credentials=True)

DB_PATH = os.path.join(os.path.dirname(__file__), 'chat.db')

def init_db():
    """初始化数据库"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # 用户表
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            nickname TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 消息表
    c.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_id INTEGER NOT NULL,
            receiver_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (sender_id) REFERENCES users(id),
            FOREIGN KEY (receiver_id) REFERENCES users(id)
        )
    ''')
    
    conn.commit()
    conn.close()

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# 初始化数据库
init_db()

# ============ 用户接口 ============

@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')
    nickname = data.get('nickname', username)
    
    if not username or not password:
        return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400
    
    conn = get_db()
    try:
        # 检查用户名是否已存在
        c = conn.cursor()
        c.execute('SELECT id FROM users WHERE username = ?', (username,))
        if c.fetchone():
            return jsonify({'success': False, 'message': '用户名已存在'}), 400
        
        # 创建用户
        password_hash = generate_password_hash(password)
        c.execute('INSERT INTO users (username, password, nickname) VALUES (?, ?, ?)',
                  (username, password_hash, nickname))
        conn.commit()
        user_id = c.lastrowid
        
        return jsonify({
            'success': True,
            'message': '注册成功',
            'user': {'id': user_id, 'username': username, 'nickname': nickname}
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        conn.close()

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')
    
    if not username or not password:
        return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400
    
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT * FROM users WHERE username = ?', (username,))
    user = c.fetchone()
    conn.close()
    
    if not user:
        return jsonify({'success': False, 'message': '用户名或密码错误'}), 401
    
    if not check_password_hash(user['password'], password):
        return jsonify({'success': False, 'message': '用户名或密码错误'}), 401
    
    # 设置 session
    session['user_id'] = user['id']
    session['username'] = user['username']
    session['nickname'] = user['nickname']
    
    return jsonify({
        'success': True,
        'message': '登录成功',
        'user': {'id': user['id'], 'username': user['username'], 'nickname': user['nickname']}
    })

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True, 'message': '已退出登录'})

@app.route('/api/check-username', methods=['GET'])
def check_username():
    username = request.args.get('username', '').strip()
    if not username:
        return jsonify({'exists': False})
    
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT id FROM users WHERE username = ?', (username,))
    exists = c.fetchone() is not None
    conn.close()
    
    return jsonify({'exists': exists})

@app.route('/api/me', methods=['GET'])
def get_current_user():
    if 'user_id' not in session:
        return jsonify({'authenticated': False}), 401
    
    return jsonify({
        'authenticated': True,
        'user': {
            'id': session['user_id'],
            'username': session['username'],
            'nickname': session.get('nickname', session['username'])
        }
    })

@app.route('/api/users', methods=['GET'])
def list_users():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': '未登录'}), 401
    
    keyword = request.args.get('keyword', '').strip()
    
    conn = get_db()
    c = conn.cursor()
    if keyword:
        c.execute('SELECT id, username, nickname FROM users WHERE id != ? AND (username LIKE ? OR nickname LIKE ?)',
                  (session['user_id'], f'%{keyword}%', f'%{keyword}%'))
    else:
        c.execute('SELECT id, username, nickname FROM users WHERE id != ?', (session['user_id'],))
    
    users = [dict(row) for row in c.fetchall()]
    conn.close()
    
    return jsonify({'success': True, 'users': users})

# ============ 消息接口 ============

@app.route('/api/messages/<int:user_id>', methods=['GET'])
def get_messages(user_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': '未登录'}), 401
    
    current_user_id = session['user_id']
    conn = get_db()
    c = conn.cursor()
    
    # 获取两个用户之间的消息
    c.execute('''
        SELECT m.*, u.username as sender_username, u.nickname as sender_nickname
        FROM messages m
        JOIN users u ON m.sender_id = u.id
        WHERE (m.sender_id = ? AND m.receiver_id = ?) OR (m.sender_id = ? AND m.receiver_id = ?)
        ORDER BY m.created_at ASC
    ''', (current_user_id, user_id, user_id, current_user_id))
    
    messages = [dict(row) for row in c.fetchall()]
    conn.close()
    
    return jsonify({'success': True, 'messages': messages})

@app.route('/api/messages', methods=['POST'])
def send_message():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': '未登录'}), 401
    
    data = request.get_json()
    receiver_id = data.get('receiver_id')
    content = data.get('content', '').strip()
    
    if not receiver_id or not content:
        return jsonify({'success': False, 'message': '收件人和内容不能为空'}), 400
    
    conn = get_db()
    c = conn.cursor()
    c.execute('INSERT INTO messages (sender_id, receiver_id, content) VALUES (?, ?, ?)',
              (session['user_id'], receiver_id, content))
    conn.commit()
    message_id = c.lastrowid
    conn.close()
    
    return jsonify({
        'success': True,
        'message': {'id': message_id, 'sender_id': session['user_id'], 'receiver_id': receiver_id, 'content': content}
    })

# ============ 静态文件服务 ============

@app.route('/')
def index():
    return send_from_directory(os.path.join(os.path.dirname(__file__), '..'), 'frontend/index.html')

@app.route('/<path:filename>')
def static_files(filename):
    return send_from_directory(os.path.join(os.path.dirname(__file__), '..'), f'frontend/{filename}')

if __name__ == '__main__':
    print("🚀 聊天应用启动: http://localhost:5001")
    app.run(host='0.0.0.0', port=5001, debug=True)
