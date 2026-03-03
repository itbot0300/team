#!/usr/bin/env python3
"""
网格交易策略 - 完整版
低价买入，高价卖出
"""

import sys
import sqlite3
from datetime import datetime
import requests

DB_PATH = "/root/.openclaw/workspace/quant-bot/trades.db"
SYMBOL = "SOL"
GRID_LOW = 70
GRID_HIGH = 95
GRID_COUNT = 20
GRID_SIZE = (GRID_HIGH - GRID_LOW) / GRID_COUNT

def get_current_price():
    try:
        r = requests.get("https://api.binance.com/api/v3/ticker/price?symbol=SOLUSDT", timeout=5)
        return float(r.json()['price'])
    except:
        return 84.0

def get_grid_index(price):
    """价格对应的网格索引"""
    return int((price - GRID_LOW) / GRID_SIZE)

def get_position():
    """获取当前持仓"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT amount, avg_price FROM positions WHERE symbol = ?', (SYMBOL,))
    result = c.fetchone()
    conn.close()
    return result if result else (0, 0)

def add_trade(side, price, amount, note=""):
    """记录交易"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''INSERT INTO trades (timestamp, symbol, side, price, amount, pnl, strategy, note)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
              (datetime.now().isoformat(), SYMBOL, side, price, amount, 0, "grid", note))
    conn.commit()
    
    # 更新持仓
    c.execute('SELECT amount FROM positions WHERE symbol = ?', (SYMBOL,))
    pos = c.fetchone()
    
    if not pos:
        if side == "buy":
            c.execute('INSERT INTO positions VALUES (?, ?, ?, ?)', (SYMBOL, amount, price, "long"))
    else:
        current = pos[0]
        if side == "buy":
            new_amount = current + amount
            c.execute('UPDATE positions SET amount = ? WHERE symbol = ?', (new_amount, SYMBOL))
        elif side == "sell":
            new_amount = current - amount
            if new_amount <= 0:
                c.execute('DELETE FROM positions WHERE symbol = ?', (SYMBOL,))
            else:
                c.execute('UPDATE positions SET amount = ? WHERE symbol = ?', (new_amount, SYMBOL))
    
    conn.commit()
    conn.close()

def run():
    price = get_current_price()
    grid_idx = get_grid_index(price)
    amount = 0.1  # 模拟数量
    
    position, avg_price = get_position()
    
    print(f"当前价格: ${price:.2f}")
    print(f"网格索引: {grid_idx} (${GRID_LOW + grid_idx*GRID_SIZE:.2f} - ${GRID_LOW + (grid_idx+1)*GRID_SIZE:.2f})")
    print(f"持仓: {position} SOL @ ${avg_price:.2f}" if position > 0 else "持仓: 空仓")
    
    # 简单网格逻辑
    if grid_idx < 15 and position == 0:
        # 价格低，买入
        add_trade("buy", price, amount, f"网格{grid_idx}")
        print(f"🟢 买入 @ ${price:.2f}")
    elif grid_idx > 5 and position > 0:
        # 价格高，卖出
        pnl = (price - avg_price) * amount
        add_trade("sell", price, amount, f"网格{grid_idx}")
        print(f"🔴 卖出 @ ${price:.2f}, 盈亏: ${pnl:.2f}")
    else:
        print("⏸️ 持仓观望")
    
    # 统计
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*), SUM(CASE WHEN pnl > 0 THEN 1 ELSE 0 END), SUM(pnl) FROM trades")
    total, wins, pnl = c.fetchone()
    c.execute("SELECT COUNT(*) FROM trades WHERE side = 'buy'")
    buys = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM trades WHERE side = 'sell'")
    sells = c.fetchone()[0]
    conn.close()
    
    print(f"\n📊 统计:")
    print(f"  总交易: {total}")
    print(f"  买入: {buys}, 卖出: {sells}")
    print(f"  持仓: {position} SOL")

if __name__ == "__main__":
    run()
