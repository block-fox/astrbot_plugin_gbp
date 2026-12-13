import random
import sqlite3
import time
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path


INITIAL_MM = 100
COMBO_WINDOW = 30 * 60
SLIP_CHANCE = 0.05
EMERGENCY_SLIP_CHANCE = 0.12
CHINA_TIME = timezone(timedelta(hours=8))
SCISSORS = (
    ("普通剪刀", 5, 15),
    ("银剪刀", 15, 25),
    ("金剪刀暴击", 25, 40),
    ("钻石剪刀暴击", 40, 60),
)
CUT_INCIDENTS = (
    None,  # Normal operation.
    (
        "🪨 {target_name}的包皮垢太硬，剪刀当场卡住了！",
        "咔、咔……对不起喵，地质队说这层岩得先排号。♡",
    ),
    (
        "🍄 {target_name}的豹皮冒出一朵蘑菇，抢先替豹皮签了拒剪单！",
        "请叫我家属喵。这格尺子已经被我们菌落租到下个月了。",
    ),
    (
        "🪞 剪刀找错了床，把{target_name}在镜子里的倒影剪成了两截！",
        "♡ 镜子开了两张收据，一张给左半边，一张给右半边。",
    ),
    (
        "📠 挂号机吞了{target_name}的单子，吐出来一张八十年后的复诊票！",
        "嘘……机器刚才打了个嗝，屏幕上显示‘请携带孙子复诊’。♡",
    ),
)
CUT_INCIDENT_WEIGHTS = (90, 6, 2, 1, 1)
GROWTH_EVENTS = ("橡皮鸭热身", "弹簧暴击 ×2", "豹速暴击 ×3", "锦鲤暴击 ×5")
CUT_QUOTES = (
    "咔嚓……咦，托盘里只有一张写着‘豹皮到此一游’的小纸条喵。♡",
    "剪、剪完了喵……长度少了，门诊八卦倒是多了一厘米。♡",
    "嘘……豹皮正在跟尺子冷战，今天它俩谁都不肯先报数。",
    "呜……剪刀说它只是来上班的，怎么还被塞了一份豹皮离职证明喵。♡",
    "咔嚓一声，候诊区的橡皮鸭齐刷刷把报纸翻到了下一页。",
    "刚刚明明听见豹皮说‘等一下’，再仔细听，是护士在催下一个号喵。",
    "♡ 灯关一半，帘拉一半……剩下那一半留给豹皮自己脸红喵。",
    "豹皮在知情同意书背面写了句‘再近一点’，尺子装作没看见。♡",
)
CRITICAL_CUT_QUOTES = (
    "♡ 咔、咔嚓……剪刀亮得我以为天亮了，结果只是豹皮上了今日头条喵。",
    "呜哇……尺子把数字报了一遍，又用气声报了一遍。怎么还是这么多喵……♡",
    "这一刀还没落账，橡皮鸭已经把锦旗挂反了……快，假装没看见喵。♡",
    "剪刀太亮了……我只看见那截豹皮挥了挥手，然后坐电梯下楼了。♡",
    "仪表盘全亮了……护士看了三遍，还是把病历本倒过来签了字喵。",
    "♡ 嘘，帘子缝里只伸进来一把尺。它贴得这么近，怎么还说自己看不清喵？",
)
EMERGENCY_QUOTES = (
    "♡ 急诊加号受理～请把豹皮留在一号窗口，把面子寄存在二号窗口。",
    "急诊灯一亮，钻石剪刀自己签了到……它比今天的值班医生还准时喵。♡",
    "♡ 三号床请注意，您的豹皮已经排到了自己前面～",
    "呜……普通剪刀以为今天轮休，听见急诊铃以后自觉躲进了抽屉喵。♡",
    "♡ 急诊广播响了三遍。前两遍是挂号，第三遍是尺子在申请年假。",
    "♡ 急诊已加号。三号床请把那声‘还要’咽回去，麦克风还开着喵。",
)
SLIP_QUOTES = (
    "♡ 咔嚓……零刻度的背面亮起一盏小红灯，还挂着没取走的吊带喵。",
    "等、等一下……广播才念到‘女士’，抽屉里的豹皮就先应了一声。♡",
    "零号床的帘子在自己喘气。负责签字的橡皮鸭脸红到把章盖在了自己屁股上喵。",
    "♡ 它从尺子的背面钻出来，在病历上留了个唇印……备注只写了‘负数收容中’。",
    "托盘是空的，帘子底下却滑出来一张小纸条。‘豹皮在负一楼，过了十二点再来找我♡’",
)
COMBO_QUOTES = (
    "♡ 又、又连上了……剪刀已经跟着节拍自己数拍子了喵。",
    "橡皮鸭每刀鼓一次掌，鼓到这儿，它才想起自己没有手。",
    "前一张单还热着，后一张已经叠上去了……打印机也想加入连击喵。♡",
    "嘘……别停，柜台那只鸭子刚用两只翅膀数完，还在找第三只。",
)
GROWTH_QUOTES = (
    "♡ 慢、慢一点喵……尺子刚下班，现在在门口等公交呢。",
    "它好像又拉长了一点……也可能是尺子的第一格偷偷请假了。",
    "呜……豹皮悄悄往前蹭了一格，还以为没人注意到喵。♡",
    "橡皮鸭说要帮忙扶尺，结果先把自己量了三遍。",
    "豹皮把新长出来的那一段卷好，说是留给明天的自己当早餐。",
)
CRITICAL_GROWTH_QUOTES = (
    "♡ 呜哇……已经伸到尺子背面去了！这下该从哪头开始量喵……",
    "数字往上一跳，橡皮鸭当场把病历本折成了卷尺。♡",
    "等、等一下喵……我们只准备了一把尺，怎么豹皮自己带了续集……♡",
    "尺子用光了，护士从隔壁借来一根晾衣绳……呜，还是不太够喵。♡",
    "门诊里的尺子互相看了一眼，最后派最长的那把去跟豹皮谈判。",
    "♡ 尺子贴着床沿一路滑下去，护士小声问了一遍‘还没到底喵？’",
)
NEGATIVE_GROWTH_QUOTES = (
    "♡ 慢一点喵……豹皮还借住在尺子的背面，帘子一动它就知道是谁来了。",
    "负一楼请小声一点。豹皮刚用暧昧的语气跟尺子说完‘再往上挪一点’。♡",
    "床尾挂着号码牌，背后写着‘请悄悄把我拉回零以上，别让鸭子听见喵’。",
)
RECOVERY_QUOTES = (
    "♡ 回、回到地面了喵！豹皮从负一楼出来，居然还捏着小红灯的房卡。",
    "尺子翻回了正面，背后的唇印还没擦干净。橡皮鸭把病历合上，假装什么都没看到。♡",
)
ACHIEVEMENTS = (
    ("初次出诊", "successes", 1),
    ("橡皮鸭认证", "gold", 1),
    ("五连出诊", "best_streak", 5),
    ("门诊扛把子", "successes", 30),
)


def cm(length_mm):
    whole, fraction = divmod(abs(length_mm), 10)
    sign = "-" if length_mm < 0 else ""
    return f"{sign}{whole}.{fraction}"


def game_form(length_mm):
    return "♀ 女性形态" if length_mm < 0 else "♂ 男性形态"


def day_at(timestamp):
    return datetime.fromtimestamp(timestamp, CHINA_TIME).date().isoformat()


@dataclass(frozen=True)
class Report:
    headline: str
    detail: str


class Clinic:
    def __init__(self, path: Path, enabled_by_default: bool, cooldown: int):
        self.path = path
        self.enabled_by_default = enabled_by_default
        self.cooldown = cooldown
        with self.connect(write=True) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS clinics (
                scope TEXT PRIMARY KEY, enabled INTEGER NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS players (
                scope TEXT NOT NULL,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL,
                successes INTEGER NOT NULL DEFAULT 0,
                gold INTEGER NOT NULL DEFAULT 0,
                received INTEGER NOT NULL DEFAULT 0,
                streak INTEGER NOT NULL DEFAULT 0,
                best_streak INTEGER NOT NULL DEFAULT 0,
                last_attempt INTEGER,
                last_received INTEGER,
                PRIMARY KEY (scope, user_id)
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS daily (
                scope TEXT NOT NULL,
                day TEXT NOT NULL,
                attempts INTEGER NOT NULL,
                successes INTEGER NOT NULL,
                gold INTEGER NOT NULL,
                PRIMARY KEY (scope, day)
            )""")
            if db.execute("PRAGMA user_version").fetchone()[0] == 0:
                self.add_length_stats(db)

    @staticmethod
    def add_length_stats(db):
        columns = {row["name"] for row in db.execute("PRAGMA table_info(players)")}
        db.execute(f"ALTER TABLE players ADD COLUMN length_mm INTEGER NOT NULL DEFAULT {INITIAL_MM}")
        db.execute("ALTER TABLE players ADD COLUMN opted_out INTEGER NOT NULL DEFAULT 0")
        db.execute("ALTER TABLE players ADD COLUMN last_growth INTEGER")
        db.execute("ALTER TABLE players ADD COLUMN last_grown INTEGER")
        db.execute("ALTER TABLE daily ADD COLUMN cut_mm INTEGER NOT NULL DEFAULT 0")
        db.execute("ALTER TABLE daily ADD COLUMN growths INTEGER NOT NULL DEFAULT 0")
        db.execute("ALTER TABLE daily ADD COLUMN grown_mm INTEGER NOT NULL DEFAULT 0")
        if "joined" in columns:
            # v1 stored the same value for never joining and explicitly leaving.
            db.execute("UPDATE players SET opted_out = 1 WHERE joined = 0")
        db.execute("PRAGMA user_version = 1")

    @contextmanager
    def connect(self, write=False):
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
            "ON CONFLICT(scope, user_id) DO UPDATE SET name = COALESCE(NULLIF(?, ''), name)",
            (scope, user_id, name or "群友", name),
        )

    def signup(self, scope, user_id, name, joined):
        with self.connect(write=True) as db:
            self.remember_player(db, scope, user_id, name)
            db.execute(
                "UPDATE players SET opted_out = ? WHERE scope = ? AND user_id = ?",
                (not joined, scope, user_id),
            )
        if joined:
            return "已加入排行榜，群友可以对你使用 /gbp 和 /bbp。"
        return "已退出点名和群榜。你仍可以自助操作和查看自己的档案。"

    def remaining(self, last_action, now):
        return max(0, self.cooldown - max(0, now - last_action)) if last_action is not None else 0

    def play(self, scope, actor_id, actor_name, target_id, target_name, *, grow=False, forced=False):
        with self.connect(write=True) as db:
            if not self.enabled(db, scope):
                return "本群门诊今天打烊了。"
            now = int(time.time())
            actor = self.player(db, scope, actor_id)
            self_action = actor_id == target_id
            target = actor if self_action else self.player(db, scope, target_id)
            if not self_action and target and target["opted_out"]:
                return "这位群友已退出点名玩法。"
            attempt_field, received_field = (
                ("last_growth", "last_grown") if grow else ("last_attempt", "last_received")
            )
            if actor and (wait := self.remaining(actor[attempt_field], now)):
                return f"这项操作还在冷却，{wait} 秒后再来。"
            if not self_action and not forced and target and (
                wait := self.remaining(target[received_field], now)
            ):
                hint = "" if grow else " 也可以用 -qzgbp 走急诊。"
                return f"这位群友正在休息，{wait} 秒后可以再试。{hint}"

            current_mm = target["length_mm"] if target else INITIAL_MM
            if not grow and current_mm <= 0:
                return f"豹皮当前 {cm(current_mm)} 厘米 · {game_form(current_mm)}，先用 /bbp 长一点再来！"

            actor_name = actor_name or (actor["name"] if actor else "群友")
            self.remember_player(db, scope, actor_id, actor_name)
            if self_action:
                target_name = actor_name
            else:
                self.remember_player(db, scope, target_id, target_name)
                target_name = target_name or (target["name"] if target else "群友")

            if grow:
                return self.grow(db, scope, actor_id, actor_name, target_id, target_name, current_mm, now)
            if not forced and not self_action and random.random() < 0.10:
                return self.dodge(db, scope, actor_id, actor_name, target_name, now)
            incident = random.choices(CUT_INCIDENTS, weights=CUT_INCIDENT_WEIGHTS)[0]
            if incident is not None:
                self.record_failed_cut(db, scope, actor_id, now)
                headline, quote = incident
                detail = [
                    "🚨 急诊手术失败" if forced else "✂️ 手术失败",
                    f"当前长度 {cm(current_mm)} 厘米 · {actor_name}的连击归零。",
                    f"「{quote}」",
                ]
                return Report(headline.format(target_name=target_name), "\n".join(detail))
            return self.cut(
                db, scope, actor_id, actor_name, target_id, target_name, current_mm, actor, target, now,
                forced=forced,
            )

    @staticmethod
    def record_failed_cut(db, scope, actor_id, now):
        db.execute(
            "UPDATE players SET streak = 0, last_attempt = ? WHERE scope = ? AND user_id = ?",
            (now, scope, actor_id),
        )
        db.execute(
            """INSERT INTO daily (scope, day, attempts, successes, gold) VALUES (?, ?, 1, 0, 0)
               ON CONFLICT(scope, day) DO UPDATE SET attempts = attempts + 1""",
            (scope, day_at(now)),
        )

    def dodge(self, db, scope, actor_id, actor_name, target_name, now):
        self.record_failed_cut(db, scope, actor_id, now)
        events = (
            f"🦆 橡皮鸭替{target_name}挡了一刀！\n「帘、帘子别拉那么快喵……我手里只有一张鸭子的请假条！♡」",
            f"💨 {target_name}坐着带轮子的诊疗椅溜出了门诊！\n「♡ 别追喵……我的挂号单只买了去程。」",
            f"🪧 {target_name}挂出「外出吃饭」的牌子，成功躲过一刀！\n「豹皮今天跟我一起放饭，谁都不接诊喵。」",
            f"🚪 {target_name}推开了写着「暂停营业」的门，钻了进去！\n「嘘……刚刚路过的是一条披着豹皮的过道。♡」",
        )
        return f"{random.choice(events)}\n{actor_name}的连击归零。"

    def cut(self, db, scope, actor_id, actor_name, target_id, target_name, current_mm, actor, target, now, *, forced):
        index = (
            len(SCISSORS) - 1
            if forced else random.choices(range(len(SCISSORS)), weights=(60, 25, 12, 3))[0]
        )
        scissors, minimum, maximum = SCISSORS[index]
        last_attempt = actor["last_attempt"] if actor else None
        streak = 1
        if last_attempt is not None and 0 <= now - last_attempt <= COMBO_WINDOW:
            streak += actor["streak"]
        bonus = 10 if streak % 3 == 0 else 0
        slip_chance = EMERGENCY_SLIP_CHANCE if forced else SLIP_CHANCE
        slipped = random.random() < slip_chance
        if slipped:
            remaining_mm = -random.randint(5, 30)
            applied_bonus = 0
        else:
            base_cut = random.randint(minimum, maximum)
            remaining_mm = max(0, current_mm - base_cut - bonus)
            applied_bonus = max(0, current_mm - remaining_mm - base_cut)
        removed = current_mm - remaining_mm
        gold = index >= 2
        count = (target["received"] if target else 0) + 1
        db.execute(
            """UPDATE players SET successes = successes + 1, gold = gold + ?,
               streak = ?, best_streak = max(best_streak, ?), last_attempt = ?
               WHERE scope = ? AND user_id = ?""",
            (gold, streak, streak, now, scope, actor_id),
        )
        db.execute(
            """UPDATE players SET length_mm = length_mm - ?, received = received + 1,
               last_received = CASE WHEN ? THEN ? ELSE last_received END
               WHERE scope = ? AND user_id = ?""",
            (removed, actor_id != target_id, now, scope, target_id),
        )
        db.execute(
            """INSERT INTO daily (scope, day, attempts, successes, gold, cut_mm) VALUES (?, ?, 1, 1, ?, ?)
               ON CONFLICT(scope, day) DO UPDATE SET attempts = attempts + 1, successes = successes + 1,
               gold = gold + excluded.gold, cut_mm = cut_mm + excluded.cut_mm""",
            (scope, day_at(now), gold, removed),
        )
        label = "初次" if count == 1 else f"第 {count} 次"
        target_label = "自己" if actor_id == target_id else target_name
        outcome = f"🚨 急诊加号 · {scissors}" if forced else scissors
        detail = [f"这是 {target_name} 的{label}手术，欢迎下次再来！",
                  f"{outcome} · 剩余 {cm(remaining_mm)} 厘米"]
        quotes = CRITICAL_CUT_QUOTES if gold else CUT_QUOTES
        if slipped:
            detail.append(f"📋 门诊档案已切换为 {game_form(remaining_mm)}")
            quotes = SLIP_QUOTES
        detail.append(f"「{random.choice(quotes)}」")
        if applied_bonus:
            detail.append(f"🔥 {streak} 连击 · 额外剪掉 {cm(applied_bonus)} 厘米！")
            detail.append(f"「{random.choice(COMBO_QUOTES)}」")
        updated = self.player(db, scope, actor_id)
        awards = [
            title for title, stat, threshold in ACHIEVEMENTS
            if (actor[stat] if actor else 0) < threshold <= updated[stat]
        ]
        if awards:
            detail.append("解锁称号 · " + "、".join(awards))
        headline = f"✂️ {actor_name} 剪掉了{target_label}的豹皮 {cm(removed)} 厘米！"
        if slipped:
            headline = f"✂️ {actor_name}手抖剪断了{target_label}的豹皮！长度减少 {cm(removed)} 厘米。"
        if forced:
            headline = f"「{random.choice(EMERGENCY_QUOTES)}」\n{headline}"
        return Report(headline, "\n".join(detail))

    def grow(self, db, scope, actor_id, actor_name, target_id, target_name, current_mm, now):
        index = random.choices(range(len(GROWTH_EVENTS)), weights=(65, 25, 8, 2))[0]
        gained = random.randint(8, 25) * (1, 2, 3, 5)[index]
        db.execute(
            "UPDATE players SET last_growth = ? WHERE scope = ? AND user_id = ?",
            (now, scope, actor_id),
        )
        db.execute(
            """UPDATE players SET length_mm = length_mm + ?,
               last_grown = CASE WHEN ? THEN ? ELSE last_grown END
               WHERE scope = ? AND user_id = ?""",
            (gained, actor_id != target_id, now, scope, target_id),
        )
        db.execute(
            """INSERT INTO daily (scope, day, attempts, successes, gold, growths, grown_mm)
               VALUES (?, ?, 0, 0, 0, 1, ?) ON CONFLICT(scope, day) DO UPDATE SET
               growths = growths + 1, grown_mm = grown_mm + excluded.grown_mm""",
            (scope, day_at(now), gained),
        )
        target_label = "自己" if actor_id == target_id else target_name
        new_length_mm = current_mm + gained
        quotes = CRITICAL_GROWTH_QUOTES if index else GROWTH_QUOTES
        details = [f"{GROWTH_EVENTS[index]} · 当前长度 {cm(new_length_mm)} 厘米"]
        if current_mm < 0 <= new_length_mm:
            details.append(f"📋 门诊档案已恢复为 {game_form(new_length_mm)}")
            quotes = RECOVERY_QUOTES
        elif new_length_mm < 0:
            details.append(f"📋 角色形态 · {game_form(new_length_mm)}")
            quotes = NEGATIVE_GROWTH_QUOTES
        details.append(f"「{random.choice(quotes)}」")
        return Report(
            f"📏 {actor_name} 帮{target_label}的豹皮拔长了 {cm(gained)} 厘米！",
            "\n".join(details),
        )

    def profile(self, scope, actor_id, target_id, target_name):
        with self.connect() as db:
            row = self.player(db, scope, target_id)
        if row and row["opted_out"] and actor_id != target_id:
            return "这位群友已退出公开档案。"
        if row is None:
            return (f"📏 {target_name or '群友'}的豹皮长 {cm(INITIAL_MM)} 厘米 · 被剪 0 次\n"
                    f"角色形态 · {game_form(INITIAL_MM)}")
        awards = [title for title, stat, threshold in ACHIEVEMENTS if row[stat] >= threshold]
        titles = "、".join(awards) or "暂无"
        return (
            f"📏 {target_name or row['name']}的豹皮长 {cm(row['length_mm'])} 厘米 · 被剪 {row['received']} 次\n"
            f"角色形态 · {game_form(row['length_mm'])}\n"
            f"出诊 {row['successes']} 次 · 金剪刀以上暴击 {row['gold']} 次 · 称号 {titles}"
        )

    def leaderboard(self, scope, *, by_length=False):
        order = "length_mm DESC, received DESC" if by_length else "received DESC, length_mm DESC"
        eligible = "" if by_length else "AND received > 0"
        with self.connect() as db:
            rows = db.execute(
                f"""SELECT name, length_mm, received FROM players
                    WHERE scope = ? AND opted_out = 0 {eligible}
                    ORDER BY {order}, user_id LIMIT 10""",
                (scope,),
            ).fetchall()
        title = "本群豹皮长度榜" if by_length else "本群被剪次数榜"
        if not rows:
            return f"🏆 {title} · 暂无记录"
        entries = [
            f"{rank}. {row['name']} · {cm(row['length_mm'])} 厘米 · 被剪 {row['received']} 次 · {game_form(row['length_mm'])}"
            for rank, row in enumerate(rows, start=1)
        ]
        return "\n".join([f"🏆 {title}", *entries])

    def today(self, scope):
        day = day_at(time.time())
        with self.connect() as db:
            row = db.execute("SELECT * FROM daily WHERE scope = ? AND day = ?", (scope, day)).fetchone()
        if row is None:
            return f"📋 {day} 门诊日报 · 今天暂无记录。"
        return (
            f"📋 {day} 门诊日报（北京时间）\n"
            f"剪了 {row['successes']} 次 · 共剪 {cm(row['cut_mm'])} 厘米\n"
            f"拔了 {row['growths']} 次 · 共长 {cm(row['grown_mm'])} 厘米"
        )
