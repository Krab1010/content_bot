import aiosqlite
import logging
from datetime import datetime, timedelta
from typing import Optional
import secrets

logger = logging.getLogger(__name__)

DB_PATH = "data/bot.db"


class Database:
    def __init__(self):
        self.db_path = DB_PATH

    async def init(self):
        import os
        os.makedirs("data", exist_ok=True)
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id         INTEGER PRIMARY KEY,
                    username        TEXT,
                    full_name       TEXT,
                    joined_at       TEXT DEFAULT (datetime('now')),
                    plan            TEXT DEFAULT 'free',
                    plan_until      TEXT,
                    plans_used      INTEGER DEFAULT 0,
                    total_plans     INTEGER DEFAULT 0,
                    is_blocked      INTEGER DEFAULT 0,
                    ref_code        TEXT UNIQUE,
                    referred_by     INTEGER,
                    balance_rub     INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS plans (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id     INTEGER,
                    niche       TEXT,
                    platform    TEXT,
                    tone        TEXT,
                    plan_text   TEXT,
                    created_at  TEXT DEFAULT (datetime('now')),
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                );

                CREATE TABLE IF NOT EXISTS payments (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id         INTEGER,
                    method          TEXT,
                    amount          TEXT,
                    amount_rub      INTEGER DEFAULT 0,
                    plan_type       TEXT,
                    status          TEXT DEFAULT 'pending',
                    invoice_id      TEXT,
                    created_at      TEXT DEFAULT (datetime('now')),
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                );

                CREATE TABLE IF NOT EXISTS referral_rewards (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    referrer_id     INTEGER,
                    referred_id     INTEGER,
                    payment_id      INTEGER,
                    amount_rub      INTEGER,
                    status          TEXT DEFAULT 'pending',
                    created_at      TEXT DEFAULT (datetime('now'))
                );

                CREATE TABLE IF NOT EXISTS withdrawals (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id     INTEGER,
                    amount_rub  INTEGER,
                    details     TEXT,
                    status      TEXT DEFAULT 'pending',
                    created_at  TEXT DEFAULT (datetime('now'))
                );

                CREATE TABLE IF NOT EXISTS broadcasts (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    admin_id    INTEGER,
                    text        TEXT,
                    target      TEXT,
                    sent_count  INTEGER DEFAULT 0,
                    fail_count  INTEGER DEFAULT 0,
                    created_at  TEXT DEFAULT (datetime('now'))
                );
            """)
            await conn.commit()
        logger.info("✅ База данных инициализирована")

    # ── USER ──────────────────────────────────────────────────────────────────

    async def get_or_create_user(self, user_id: int, username: str = None,
                                  full_name: str = None, ref_code: str = None) -> dict:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            cursor = await conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            row = await cursor.fetchone()
            if row:
                await conn.execute(
                    "UPDATE users SET username=?, full_name=? WHERE user_id=?",
                    (username, full_name, user_id)
                )
                await conn.commit()
                cursor = await conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
                row = await cursor.fetchone()
                return dict(row)
            else:
                # Генерируем уникальный реф-код
                new_ref = secrets.token_urlsafe(6)
                # Кто пригласил
                referred_by = None
                if ref_code:
                    cur2 = await conn.execute(
                        "SELECT user_id FROM users WHERE ref_code = ?", (ref_code,)
                    )
                    r = await cur2.fetchone()
                    if r and r[0] != user_id:
                        referred_by = r[0]

                await conn.execute(
                    """INSERT INTO users
                       (user_id, username, full_name, ref_code, referred_by)
                       VALUES (?, ?, ?, ?, ?)""",
                    (user_id, username, full_name, new_ref, referred_by)
                )
                await conn.commit()
                cursor = await conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
                row = await cursor.fetchone()
                return dict(row)

    async def get_user(self, user_id: int) -> Optional[dict]:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            cursor = await conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def get_all_user_ids(self, target: str = "all") -> list[int]:
        async with aiosqlite.connect(self.db_path) as conn:
            if target == "premium":
                cursor = await conn.execute(
                    "SELECT user_id FROM users WHERE plan != 'free' AND is_blocked = 0"
                )
            elif target == "free":
                cursor = await conn.execute(
                    "SELECT user_id FROM users WHERE plan = 'free' AND is_blocked = 0"
                )
            else:
                cursor = await conn.execute(
                    "SELECT user_id FROM users WHERE is_blocked = 0"
                )
            rows = await cursor.fetchall()
            return [r[0] for r in rows]

    async def is_premium(self, user_id: int) -> bool:
        user = await self.get_user(user_id)
        if not user:
            return False
        if user["plan"] in ("basic", "pro"):
            if user["plan_until"]:
                until = datetime.fromisoformat(user["plan_until"])
                if until > datetime.now():
                    return True
            else:
                return True
        return False

    async def is_pro(self, user_id: int) -> bool:
        user = await self.get_user(user_id)
        if not user:
            return False
        if user["plan"] == "pro":
            if user["plan_until"]:
                until = datetime.fromisoformat(user["plan_until"])
                return until > datetime.now()
        return False

    async def can_generate(self, user_id: int) -> tuple[bool, str]:
        user = await self.get_user(user_id)
        if not user:
            return False, "Пользователь не найден"
        if await self.is_premium(user_id):
            return True, "ok"
        if user["plans_used"] >= 1:
            return False, "limit"
        return True, "free"

    async def increment_plans_used(self, user_id: int):
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.execute(
                "UPDATE users SET plans_used = plans_used + 1, total_plans = total_plans + 1 WHERE user_id = ?",
                (user_id,)
            )
            await conn.commit()

    async def activate_subscription(self, user_id: int, plan_type: str, days: int = 30):
        until = (datetime.now() + timedelta(days=days)).isoformat()
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.execute(
                "UPDATE users SET plan=?, plan_until=? WHERE user_id=?",
                (plan_type, until, user_id)
            )
            await conn.commit()

    # ── PLANS ─────────────────────────────────────────────────────────────────

    async def save_plan(self, user_id: int, niche: str, platform: str, tone: str, plan_text: str):
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.execute(
                "INSERT INTO plans (user_id, niche, platform, tone, plan_text) VALUES (?, ?, ?, ?, ?)",
                (user_id, niche, platform, tone, plan_text)
            )
            await conn.commit()

    async def get_user_plans(self, user_id: int, limit: int = 5) -> list:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            cursor = await conn.execute(
                "SELECT * FROM plans WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
                (user_id, limit)
            )
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    # ── PAYMENTS ──────────────────────────────────────────────────────────────

    async def save_payment(self, user_id: int, method: str, amount: str,
                            plan_type: str, invoice_id: str, amount_rub: int = 0) -> int:
        async with aiosqlite.connect(self.db_path) as conn:
            cursor = await conn.execute(
                """INSERT INTO payments (user_id, method, amount, amount_rub, plan_type, invoice_id)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (user_id, method, amount, amount_rub, plan_type, invoice_id)
            )
            await conn.commit()
            return cursor.lastrowid

    async def confirm_payment(self, invoice_id: str) -> Optional[dict]:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            cursor = await conn.execute(
                "SELECT * FROM payments WHERE invoice_id = ? AND status = 'pending'",
                (invoice_id,)
            )
            row = await cursor.fetchone()
            if row:
                await conn.execute(
                    "UPDATE payments SET status = 'paid' WHERE invoice_id = ?",
                    (invoice_id,)
                )
                await conn.commit()
                return dict(row)
            return None

    # ── REFERRAL ──────────────────────────────────────────────────────────────

    async def process_referral_reward(self, buyer_id: int, amount_rub: int, payment_id: int):
        """Начислить реферальное вознаграждение пригласившему."""
        from config import config
        user = await self.get_user(buyer_id)
        if not user or not user.get("referred_by"):
            return None
        referrer_id = user["referred_by"]
        reward = int(amount_rub * config.REFERRAL_PERCENT / 100)
        if reward <= 0:
            return None
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.execute(
                """INSERT INTO referral_rewards (referrer_id, referred_id, payment_id, amount_rub)
                   VALUES (?, ?, ?, ?)""",
                (referrer_id, buyer_id, payment_id, reward)
            )
            await conn.execute(
                "UPDATE users SET balance_rub = balance_rub + ? WHERE user_id = ?",
                (reward, referrer_id)
            )
            await conn.commit()
        return {"referrer_id": referrer_id, "reward": reward}

    async def get_referral_stats(self, user_id: int) -> dict:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            # Кол-во приглашённых
            cur = await conn.execute(
                "SELECT COUNT(*) as cnt FROM users WHERE referred_by = ?", (user_id,)
            )
            invited = (await cur.fetchone())["cnt"]
            # Кол-во оплативших из приглашённых
            cur2 = await conn.execute(
                """SELECT COUNT(DISTINCT referred_id) as cnt
                   FROM referral_rewards WHERE referrer_id = ?""", (user_id,)
            )
            paid_refs = (await cur2.fetchone())["cnt"]
            # Заработано всего
            cur3 = await conn.execute(
                "SELECT COALESCE(SUM(amount_rub),0) as total FROM referral_rewards WHERE referrer_id = ?",
                (user_id,)
            )
            earned = (await cur3.fetchone())["total"]
            # Баланс
            cur4 = await conn.execute(
                "SELECT balance_rub FROM users WHERE user_id = ?", (user_id,)
            )
            balance = (await cur4.fetchone())["balance_rub"] or 0
            return {
                "invited": invited,
                "paid_refs": paid_refs,
                "earned_total": earned,
                "balance": balance,
            }

    async def get_top_referrers(self, limit: int = 10) -> list:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            cursor = await conn.execute(
                """SELECT u.user_id, u.username, u.full_name,
                          COUNT(r.id) as refs_count,
                          COALESCE(SUM(r.amount_rub),0) as earned
                   FROM users u
                   LEFT JOIN referral_rewards r ON r.referrer_id = u.user_id
                   GROUP BY u.user_id
                   HAVING refs_count > 0
                   ORDER BY earned DESC
                   LIMIT ?""",
                (limit,)
            )
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def request_withdrawal(self, user_id: int, amount_rub: int, details: str) -> bool:
        from config import config
        user = await self.get_user(user_id)
        if not user or user["balance_rub"] < amount_rub:
            return False
        if amount_rub < config.REFERRAL_MIN_WITHDRAW:
            return False
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.execute(
                "UPDATE users SET balance_rub = balance_rub - ? WHERE user_id = ?",
                (amount_rub, user_id)
            )
            await conn.execute(
                "INSERT INTO withdrawals (user_id, amount_rub, details) VALUES (?, ?, ?)",
                (user_id, amount_rub, details)
            )
            await conn.commit()
        return True

    async def get_pending_withdrawals(self) -> list:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            cursor = await conn.execute(
                """SELECT w.*, u.username, u.full_name
                   FROM withdrawals w JOIN users u ON u.user_id = w.user_id
                   WHERE w.status = 'pending' ORDER BY w.created_at"""
            )
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    async def approve_withdrawal(self, withdrawal_id: int):
        async with aiosqlite.connect(self.db_path) as conn:
            await conn.execute(
                "UPDATE withdrawals SET status = 'paid' WHERE id = ?", (withdrawal_id,)
            )
            await conn.commit()

    # ── STATS ─────────────────────────────────────────────────────────────────

    async def get_stats(self) -> dict:
        async with aiosqlite.connect(self.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            total = (await (await conn.execute("SELECT COUNT(*) as c FROM users")).fetchone())["c"]
            premium = (await (await conn.execute(
                "SELECT COUNT(*) as c FROM users WHERE plan != 'free'"
            )).fetchone())["c"]
            plans = (await (await conn.execute("SELECT COUNT(*) as c FROM plans")).fetchone())["c"]
            paid = (await (await conn.execute(
                "SELECT COUNT(*) as c FROM payments WHERE status='paid'"
            )).fetchone())["c"]
            revenue = (await (await conn.execute(
                "SELECT COALESCE(SUM(amount_rub),0) as s FROM payments WHERE status='paid'"
            )).fetchone())["s"]
            ref_paid = (await (await conn.execute(
                "SELECT COALESCE(SUM(amount_rub),0) as s FROM referral_rewards"
            )).fetchone())["s"]
            today_users = (await (await conn.execute(
                "SELECT COUNT(*) as c FROM users WHERE date(joined_at) = date('now')"
            )).fetchone())["c"]
            return {
                "total_users": total,
                "today_users": today_users,
                "premium_users": premium,
                "total_plans": plans,
                "paid_orders": paid,
                "revenue_rub": revenue,
                "referral_paid": ref_paid,
            }

    async def save_broadcast(self, admin_id: int, text: str, target: str,
                              sent: int, fail: int) -> int:
        async with aiosqlite.connect(self.db_path) as conn:
            cursor = await conn.execute(
                """INSERT INTO broadcasts (admin_id, text, target, sent_count, fail_count)
                   VALUES (?, ?, ?, ?, ?)""",
                (admin_id, text, target, sent, fail)
            )
            await conn.commit()
            return cursor.lastrowid


db = Database()

