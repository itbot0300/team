#!/usr/bin/env python3
"""
智能网格交易策略 - 修复版
正确计算盈亏
"""

import sqlite3
import requests
from datetime import datetime

DB_PATH = "/root/.openclaw/workspace/quant-bot/trades.db"
SYMBOL = "SOL"

def get_current_price():
    try:
        r = requests.get("https://api.binance.com/api/v3/ticker/price?symbol=SOLUSDT", timeout=5)
        return float(r.json()['price'])
    except:
        return 87.0

def get_klines():
    r = requests.get("https://api.binance.com/api/v3/klines?symbol=SOLUSDT&interval=1h&limit=100", timeout=5)
    data = r.json()
    closes = [float(c[4]) for c in data]
    return closes

def calculate_rsi(prices, period=14):
    deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
    gains = [d if d > 0 else 0 for d in deltas]
    losses = [-d if d < 0 else 0 for d in deltas]
    avg_gain = sum(gains[-period:]) / period
    avg_loss = sum(losses[-period:]) / period
    if avg_loss == 0:
        return 100
    return 100 - (100 / (1 + avg_gain / avg_loss))

def calculate_ma(prices, period=20):
    return sum(prices[-period:]) / period

def get_position():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT amount, avg_price FROM positions WHERE symbol = ?', (SYMBOL,))
    result = c.fetchone()
    conn.close()
    return result if result else (0, 0)

def add_trade(side, price, amount):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # 获取当前持仓
    c.execute('SELECT amount, avg_price FROM positions WHERE symbol = ?', (SYMBOL,))
    pos = c.fetchone()
    
    pnl = 0
    if side == "buy":
        if not pos:
            c.execute('INSERT INTO positions VALUES (?, ?, ?, ?)', (SYMBOL, amount, price, "long"))
        else:
            current_amount, avg_price = pos
            new_amount = current_amount + amount
            new_price = (current_amount * avg_price + price * amount) / new_amount
            c.execute('UPDATE positions SET amount = ?, avg_price = ? WHERE symbol = ?', 
                     (new_amount, new_price, SYMBOL))
    else:  # sell
        if pos:
            current_amount, avg_price = pos
            pnl = (price - avg_price) * amount  # 正确计算盈亏
            new_amount = current_amount - amount
            if new_amount <= 0:
                c.execute('DELETE FROM positions WHERE symbol = ?', (SYMBOL,))
            else:
                c.execute('UPDATE positions SET amount = ? WHERE symbol = ?', (new_amount, SYMBOL))
    
    c.execute('''INSERT INTO trades (timestamp, symbol, side, price, amount, pnl, strategy, note)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
              (datetime.now().isoformat(), SYMBOL, side, price, amount, pnl, "smart_grid", ""))
    
    conn.commit()
    conn.close()
    return pnl

def run():
    print("=" * 50)
    print("🧠 智能网格策略 (修复版)")
    print("=" * 50)
    
    price = get_current_price()
    prices = get_klines()
    
    rsi = calculate_rsi(prices)
    ma20 = calculate_ma(prices, 20)
    trend = "bull" if price > ma20 else "bear"
    
    position, avg_price = get_position()
    
    print(f"\n📊 市场数据:")
    print(f"  价格: ${price:.2f}")
    print(f"  RSI: {rsi:.1f}")
    print(f"  MA20: ${ma20:.2f}")
    print(f"  趋势: {trend}")
    print(f"  持仓: {position} SOL @ ${avg_price:.2f}" if position > 0 else "  持仓: 空仓")
    
    # 统计
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT SUM(pnl) FROM trades")
    total_pnl = c.fetchone()[0] or 0
    c.execute("SELECT COUNT(*) FROM trades")
    total = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM trades WHERE side = 'buy'")
    buys = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM trades WHERE side = 'sell'")
    sells = c.fetchone()[0]
    conn.close()
    
    print(f"\n📈 统计:")
    print(f"  总交易: {total}")
    print(f"  买入: {buys}, 卖出: {sells}")
    print(f"  总盈亏: ${total_pnl:.2f}")
    print("=" * 50)

if __name__ == "__main__":
    run()
