import random
import sqlite3
import time
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path


CHINA_TIME = timezone(timedelta(hours=8))
SUCCESS_LINES = (
    "赛博手术完成，盖了一枚橡皮鸭印章。",
    "赛博手术完成，术后赠送一张免排队券。",
    "赛博手术完成，电子锦旗已经挂上墙。",
)
CANCEL_LINES = (
    "机器正在更新固件，本次预约取消，连击归零。",
    "主治橡皮鸭临时请假，本次预约取消，连击归零。",
)
ACHIEVEMENTS = (
    ("初次出诊", "successes", 1),
    ("橡皮鸭认证", "gold", 1),
    ("五连出诊", "best_streak", 5),
    ("门诊扛把子", "successes", 30),
)


def day_at(timestamp):
    return datetime.fromtimestamp(timestamp, CHINA_TIME).date().isoformat()


class Clinic:
    def __init__(self, path: Path, enabled_by_default: bool, cooldown: int):
        self.path = path
        self.enabled_by_default = enabled_by_default
        self.cooldown = cooldown
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS clinics (
                    scope TEXT PRIMARY KEY,
                    enabled INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS players (
                    scope TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    joined INTEGER NOT NULL DEFAULT 0,
                    xp INTEGER NOT NULL DEFAULT 0,
                    successes INTEGER NOT NULL DEFAULT 0,
                    gold INTEGER NOT NULL DEFAULT 0,
                    received INTEGER NOT NULL DEFAULT 0,
                    streak INTEGER NOT NULL DEFAULT 0,
                    best_streak INTEGER NOT NULL DEFAULT 0,
                    last_attempt INTEGER,
                    last_received INTEGER,
                    PRIMARY KEY (scope, user_id)
                );
                CREATE TABLE IF NOT EXISTS daily (
                    scope TEXT NOT NULL,
                    day TEXT NOT NULL,
                    attempts INTEGER NOT NULL,
                    successes INTEGER NOT NULL,
                    gold INTEGER NOT NULL,
                    PRIMARY KEY (scope, day)
                );
                """)

    @contextmanager
    def connect(self, write=False):
        # Each command owns its connection. BEGIN IMMEDIATE serializes checks and updates.
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.row_factory = sqlite3.Row
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db

    def enabled(self, db, scope):
        row = db.execute("SELECT enabled FROM clinics WHERE scope = ?", (scope,)).fetchone()
        return bool(row["enabled"]) if row else self.enabled_by_default

    def switch(self, scope, enabled):
        with self.connect(write=True) as db:
            db.execute(
                "INSERT INTO clinics VALUES (?, ?) ON CONFLICT(scope) DO UPDATE "
                "SET enabled = excluded.enabled",
                (scope, enabled),
            )
        return "本群门诊开张了。" if enabled else "本群门诊已经打烊。"

    @staticmethod
    def player(db, scope, user_id):
        return db.execute(
            "SELECT * FROM players WHERE scope = ? AND user_id = ?", (scope, user_id)
        ).fetchone()

    @staticmethod
    def remember_player(db, scope, user_id, name):
        db.execute(
            "INSERT INTO players (scope, user_id, name) VALUES (?, ?, ?) "
            "ON CONFLICT(scope, user_id) DO UPDATE SET name = excluded.name",
            (scope, user_id, name),
        )

    def signup(self, scope, user_id, name, joined):
        with self.connect(write=True) as db:
            if joined and not self.enabled(db, scope):
                return "本群门诊今天打烊了。"
            if joined:
                self.remember_player(db, scope, user_id, name)
            db.execute(
                "UPDATE players SET joined = ? WHERE scope = ? AND user_id = ?",
                (joined, scope, user_id),
            )
        if joined:
            return "报名完成。群友可以点名预约你，你的积分也会进群榜。"
        return "已退出点名和群榜。你的个人档案仍可用 /gbp info 查看。"

    def play(self, scope, actor_id, actor_name, target_id):
        with self.connect(write=True) as db:
            if not self.enabled(db, scope):
                return "本群门诊今天打烊了。"
            now = int(time.time())
            actor = self.player(db, scope, actor_id)
            target = None
            if target_id != actor_id:
                target = self.player(db, scope, target_id)
                if target is None or not target["joined"]:
                    return "对方还没报名。请等对方自己发送 /gbp join。"

            if actor is not None and actor["last_attempt"] is not None:
                wait = self.cooldown - (now - actor["last_attempt"])
                if wait > 0:
                    return f"你的挂号还在冷却，{wait} 秒后再来。"
            if target is not None and target["last_received"] is not None:
                wait = self.cooldown - (now - target["last_received"])
                if wait > 0:
                    return f"这位群友正在休息，{wait} 秒后可再次预约。"

            roll = random.random()
            success = roll >= 0.15
            gold = roll >= 0.90
            previous_streak = actor["streak"] if actor else 0
            streak = previous_streak + 1 if success else 0
            xp = (20 if gold else 10) + min(streak - 1, 5) * 2 if success else 0

            self.remember_player(db, scope, actor_id, actor_name)
            db.execute(
                """UPDATE players SET xp = xp + ?, successes = successes + ?, gold = gold + ?,
                   streak = ?, best_streak = max(best_streak, ?), last_attempt = ?
                   WHERE scope = ? AND user_id = ?""",
                (xp, success, gold, streak, streak, now, scope, actor_id),
            )
            if target is not None:
                db.execute(
                    "UPDATE players SET received = received + ?, last_received = ? "
                    "WHERE scope = ? AND user_id = ?",
                    (success, now, scope, target_id),
                )
            db.execute(
                """INSERT INTO daily VALUES (?, ?, 1, ?, ?)
                   ON CONFLICT(scope, day) DO UPDATE SET attempts = attempts + 1,
                   successes = successes + excluded.successes, gold = gold + excluded.gold""",
                (scope, day_at(now), success, gold),
            )
            updated = self.player(db, scope, actor_id)

        headline = f"✂️ {actor_name} 自助挂号"
        if target is not None:
            headline = f"✂️ {actor_name} 为 {target['name']} 预约了赛博割包皮"
        if not success:
            return f"{headline}\n{random.choice(CANCEL_LINES)}"

        outcome = "金剪刀暴击！橡皮鸭颁发了金色锦旗。" if gold else random.choice(SUCCESS_LINES)
        result = [headline, outcome, f"+{xp} 积分 · {streak} 连击 · 共 {updated['xp']} 分"]
        awards = [
            title for title, stat, threshold in ACHIEVEMENTS
            if (actor[stat] if actor else 0) < threshold <= updated[stat]
        ]
        if awards:
            result.append("解锁称号 · " + "、".join(awards))
        return "\n".join(result)

    def profile(self, scope, actor_id, target_id):
        with self.connect() as db:
            row = self.player(db, scope, target_id)
        if actor_id != target_id and (row is None or not row["joined"]):
            return "对方还没公开报名。"
        if row is None:
            return "你还没有门诊档案。发送 /gbp 就能自助挂号。"
        awards = [title for title, stat, threshold in ACHIEVEMENTS if row[stat] >= threshold]
        titles = "、".join(awards) or "暂无"
        signup = "已报名" if row["joined"] else "未报名"
        return (
            f"📁 {row['name']} 的门诊档案 · {signup}\n"
            f"积分 {row['xp']} · 成功 {row['successes']} 次 · 金剪刀 {row['gold']} 次\n"
            f"连击 {row['streak']} · 最高 {row['best_streak']} · 接受预约 {row['received']} 次\n"
            f"称号 · {titles}"
        )

    def leaderboard(self, scope):
        with self.connect() as db:
            rows = db.execute(
                """SELECT name, xp, successes FROM players
                   WHERE scope = ? AND joined = 1 AND xp > 0
                   ORDER BY xp DESC, successes DESC, user_id LIMIT 5""",
                (scope,),
            ).fetchall()
        if not rows:
            return "群榜还空着。发送 /gbp join 报名，出诊成功就能上榜。"
        entries = [
            f"{rank}. {row['name']} · {row['xp']} 分 · {row['successes']} 次成功"
            for rank, row in enumerate(rows, start=1)
        ]
        return "\n".join(["🏆 本群门诊积分榜", *entries])

    def today(self, scope):
        day = day_at(time.time())
        with self.connect() as db:
            row = db.execute(
                "SELECT attempts, successes, gold FROM daily WHERE scope = ? AND day = ?",
                (scope, day),
            ).fetchone()
        if row is None:
            return f"📋 {day} 门诊日报 · 今日暂无挂号。"
        return (
            f"📋 {day} 门诊日报（北京时间）\n"
            f"挂号 {row['attempts']} 次 · 成功 {row['successes']} 次 · 金剪刀 {row['gold']} 次"
        )
