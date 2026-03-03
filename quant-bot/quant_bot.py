#!/usr/bin/env python3
"""
量化交易模拟盘系统
自动获取价格，执行策略，记录交易，总结复盘
"""

import sqlite3
import time
import json
from datetime import datetime
from collections import defaultdict

DB_PATH = "/root/.openclaw/workspace/quant-bot/trades.db"

def init_db():
    """初始化数据库"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # 交易记录
    c.execute('''CREATE TABLE IF NOT EXISTS trades (
        id INTEGER PRIMARY KEY,
        timestamp TEXT,
        symbol TEXT,
        side TEXT,
        price REAL,
        amount REAL,
        pnl REAL,
        strategy TEXT,
        note TEXT
    )''')
    
    # 策略配置
    c.execute('''CREATE TABLE IF NOT EXISTS strategies (
        id INTEGER PRIMARY KEY,
        name TEXT,
        config TEXT,
        enabled INTEGER
    )''')
    
    # 每日总结
    c.execute('''CREATE TABLE IF NOT EXISTS daily_summary (
        date TEXT PRIMARY KEY,
        total_trades INTEGER,
        win_trades INTEGER,
        total_pnl REAL,
        notes TEXT
    )''')
    
    # 模拟持仓
    c.execute('''CREATE TABLE IF NOT EXISTS positions (
        symbol TEXT PRIMARY KEY,
        amount REAL,
        avg_price REAL,
        side TEXT
    )''')
    
    conn.commit()
    conn.close()

def add_trade(symbol, side, price, amount, pnl=0, strategy="grid", note=""):
    """记录交易"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''INSERT INTO trades (timestamp, symbol, side, price, amount, pnl, strategy, note)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
              (datetime.now().isoformat(), symbol, side, price, amount, pnl, strategy, note))
    conn.commit()
    conn.close()

def get_positions():
    """获取持仓"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT * FROM positions')
    result = c.fetchall()
    conn.close()
    return result

def update_position(symbol, side, price, amount):
    """更新持仓"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # 获取当前持仓
    c.execute('SELECT * FROM positions WHERE symbol = ?', (symbol,))
    pos = c.fetchone()
    
    if not pos:
        # 新建持仓
        c.execute('INSERT INTO positions VALUES (?, ?, ?, ?)', 
                 (symbol, amount if side == "buy" else -amount, price, side))
    else:
        current_amount = pos[1]
        current_price = pos[2]
        
        if side == "buy":
            new_amount = current_amount + amount
            new_price = (current_price * current_amount + price * amount) / new_amount
        else:
            new_amount = current_amount - amount
            new_price = current_price
            
        if new_amount == 0:
            c.execute('DELETE FROM positions WHERE symbol = ?', (symbol,))
        else:
            c.execute('UPDATE positions SET amount = ?, avg_price = ? WHERE symbol = ?',
                     (new_amount, new_price, symbol))
    
    conn.commit()
    conn.close()

def get_stats(days=7):
    """获取统计"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # 最近N天统计
    c.execute(f'''SELECT 
        COUNT(*) as total,
        SUM(CASE WHEN pnl > 0 THEN 1 ELSE 0 END) as wins,
        SUM(pnl) as total_pnl
    FROM trades 
    WHERE timestamp >= datetime('now', '-{days} days')''')
    
    result = c.fetchone()
    conn.close()
    
    return {
        "total_trades": result[0] or 0,
        "win_trades": result[1] or 0,
        "total_pnl": result[2] or 0,
        "win_rate": (result[1] / result[0] * 100) if result[0] else 0
    }

def daily_summary():
    """生成每日总结"""
    stats = get_stats(1)
    return f"""📊 每日量化复盘

交易次数: {stats['total_trades']}
盈利次数: {stats['win_trades']}
总盈亏: {stats['total_pnl']:.2f}
胜率: {stats['win_rate']:.1f}%

{get_positions_summary()}"""

def get_positions_summary():
    """持仓汇总"""
    positions = get_positions()
    if not positions:
        return "持仓: 空仓"
    
    lines = ["持仓:"]
    for p in positions:
        lines.append(f"  {p[0]}: {p[1]:.4f} @ ${p[2]:.2f}")
    return "\n".join(lines)

# 初始化
init_db()
