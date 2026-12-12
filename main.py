import asyncio
import json
import re
import sqlite3

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.message_components import At, Plain
from astrbot.api.star import Context, Star, StarTools, register

from .clinic import Clinic


PLUGIN_NAME = "astrbot_plugin_gbp"
HELP = """✂️ 赛博割包皮门诊
/gbp 自助挂号
/gbp @群友 给已报名的群友预约
/gbp join · /gbp leave 报名或退出点名和群榜
/gbp info [@群友] 查看档案与称号
/gbp top 查看群积分榜
/gbp today 查看门诊日报
/gbp on · /gbp off 开关本群门诊（AstrBot 管理员）"""


def parse_command(event: AstrMessageEvent) -> tuple[str, list[str]]:
    plain_parts = []
    mentions = []
    has_text = False
    bot_id = str(event.get_self_id())
    for part in event.get_messages():
        if isinstance(part, Plain):
            plain_parts.append(part.text)
            has_text = has_text or bool(part.text.strip())
        elif isinstance(part, At):
            target = str(part.qq)
            if target != bot_id or has_text:
                mentions.append(target)
            plain_parts.append(" ")

    # Some adapters add a printable form of @ to message_str. Read the original
    # text components instead, with the already-matched command as the delimiter.
    text = "".join(plain_parts) if has_text else event.get_message_str()
    command = re.search(r"gbp(?=\s|$)", text)
    argument = text[command.end():].strip().lower() if command else ""
    return argument, mentions


@register(PLUGIN_NAME, "block-fox", "群聊赛博割包皮门诊小游戏", "1.0.0")
class GbpPlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        data_dir = StarTools.get_data_dir(PLUGIN_NAME)
        self.clinic = Clinic(
            data_dir / "clinic.sqlite3",
            enabled_by_default=bool(config.get("enabled_by_default", True)),
            cooldown=max(0, int(config.get("cooldown_seconds", 30))),
        )

    @filter.command("gbp")
    async def gbp(self, event: AstrMessageEvent):
        """赛博割包皮门诊。发送 /gbp help 查看玩法。"""
        try:
            reply = await self.dispatch(event)
        except sqlite3.Error:
            logger.exception("赛博割包皮门诊数据库操作失败")
            reply = "门诊的挂号系统暂时忙不过来，稍后再试。"
        yield event.plain_result(reply)

    async def dispatch(self, event: AstrMessageEvent) -> str:
        argument, mentions = parse_command(event)
        if argument == "help" and not mentions:
            return HELP

        group_id = event.get_group_id()
        if not group_id:
            return "门诊只在群聊营业。发送 /gbp help 查看玩法。"
        scope = json.dumps([event.get_platform_id(), group_id], ensure_ascii=False)
        actor_id = event.get_sender_id()
        if not actor_id:
            return "门诊没能识别你的账号。"
        actor_name = " ".join((event.get_sender_name() or "").split())[:40] or "群友"

        if len(mentions) > 1 or "all" in mentions:
            return "一次只能预约或查看一位群友。"
        if mentions and argument not in {"", "info"}:
            return "点名请用 /gbp @群友 或 /gbp info @群友。"
        target_id = mentions[0] if mentions else actor_id
        if target_id == str(event.get_self_id()):
            return "值班机器人今天只负责挂号。"

        if not argument:
            return await asyncio.to_thread(self.clinic.play, scope, actor_id, actor_name, target_id)
        if argument == "info":
            return await asyncio.to_thread(self.clinic.profile, scope, actor_id, target_id)
        if argument in {"join", "leave"}:
            return await asyncio.to_thread(self.clinic.signup, scope, actor_id, actor_name, argument == "join")
        if argument == "top":
            return await asyncio.to_thread(self.clinic.leaderboard, scope)
        if argument == "today":
            return await asyncio.to_thread(self.clinic.today, scope)
        if argument in {"on", "off"}:
            if not event.is_admin():
                return "只有 AstrBot 管理员可以开关门诊。"
            return await asyncio.to_thread(self.clinic.switch, scope, argument == "on")
        return "没找到这项服务。发送 /gbp help 查看指令。"
