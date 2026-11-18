"""Print combat statistics per character from metrics.db (estimates — see bot/stats.py)."""
import sqlite3, os
db = sqlite3.connect(os.path.join(os.path.dirname(__file__), "metrics.db"))
print(f"{'角色':<14}{'战斗':>5}{'击杀':>5}{'估算伤害':>9}{'DPS':>7}{'承伤':>7}{'治疗':>7}{'有效':>7}{'溢出':>6}")
for (name,) in db.execute("SELECT DISTINCT name FROM fights UNION SELECT DISTINCT name FROM heals"):
    f = db.execute("SELECT COUNT(*), SUM(killed), SUM(dmg_est), SUM(dur), SUM(dmg_taken) FROM fights WHERE name=?", (name,)).fetchone()
    h = db.execute("SELECT SUM(heal), SUM(effective), SUM(overheal) FROM heals WHERE name=?", (name,)).fetchone()
    dps = (f[2] or 0) / (f[3] or 1)
    print(f"{name:<14}{f[0] or 0:>5}{f[1] or 0:>5}{round(f[2] or 0):>9}{dps:>7.1f}{f[4] or 0:>7}{h[0] or 0:>7}{h[1] or 0:>7}{h[2] or 0:>6}")
