import asyncio
import json
import re
import sqlite3
from collections.abc import Mapping

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.message_components import At, Image, Plain
from astrbot.api.star import Context, Star, StarTools, register

from .clinic import Clinic, Report


PLUGIN_NAME = "astrbot_plugin_gbp"
DESCRIPTION = "群聊赛博割包皮小游戏，支持急诊、手抖剪断、负数形态和双榜"
ONEBOT_NAMES = {"aiocqhttp", "onebot", "onebot_v11", "napcat", "llonebot", "lagrange"}
QQ_OFFICIAL_NAMES = {"qq_official", "qq_official_webhook"}
GROUP_MANAGER_ROLES = {"owner", "admin"}
GROUP_ROLES = GROUP_MANAGER_ROLES | {"member"}
HELP = """✂️ 赛博割包皮门诊
/gbp [@群友] 剪短豹皮，随机抽剪刀
/qzgbp [@群友] 急诊加号，用钻石剪刀，跳过被剪冷却和躲避
/bbp [@群友] 拔长豹皮，有概率触发暴击
-gbplen 查看长度榜 · -gbplen @群友 查一人长度
-gbptop 查看被剪次数榜
/gbp info [@群友] 查看个人档案 · /gbp today 查看日报
/gbp leave 退出点名和群榜 · /gbp join 重新加入
/gbp on · /gbp off 开关本群门诊（本群群主、群管或 AstrBot 管理员）
普通剪有概率被躲开，每满 3 连击最多额外剪 1.0 厘米。
普通和急诊出诊都有 10% 的概率遇到随机事故，手术失败时连击归零。
手抖剪断会把长度剪成负数，档案切换为女性形态。用 /bbp 拔回 0 厘米可恢复男性形态。"""


def clean_name(name: str | None) -> str:
    return " ".join((name or "").split())[:40]


def native_group_role(event: AstrMessageEvent, group_id: str, actor_id: str) -> str | None:
    platform = event.get_platform_name()
    raw = getattr(event.message_obj, "raw_message", None)
    if platform in ONEBOT_NAMES:
        group_field, sender_field, id_field, role_field = "group_id", "sender", "user_id", "role"
    elif platform in QQ_OFFICIAL_NAMES:
        raw = getattr(raw, "raw_data", raw)
        group_field, sender_field, id_field, role_field = (
            "group_openid", "author", "member_openid", "member_role",
        )
    else:
        return None

    if not isinstance(raw, Mapping) or str(raw.get(group_field)) != group_id:
        return None
    sender = raw.get(sender_field)
    if not isinstance(sender, Mapping) or str(sender.get(id_field)) != actor_id:
        return None
    role = sender.get(role_field)
    return role if isinstance(role, str) and role in GROUP_ROLES else None


def parse_command(event: AstrMessageEvent, command: str) -> tuple[str, list[tuple[str, str]]]:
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
                mentions.append((target, clean_name(part.name)))
            plain_parts.append(" ")

    # Some adapters add a printable form of @ to message_str.
    text = "".join(plain_parts) if has_text else event.get_message_str()
    match = re.search(rf"{command}(?=\s|$)", text)
    argument = text[match.end():].strip().lower() if match else ""
    return argument, mentions


def avatar_for(event: AstrMessageEvent, target_id: str) -> Image | None:
    platform = event.get_platform_name()
    if platform in ONEBOT_NAMES and re.fullmatch(r"[0-9]+", target_id):
        return Image.fromURL(f"https://q4.qlogo.cn/headimg_dl?dst_uin={target_id}&spec=100")
    if platform in QQ_OFFICIAL_NAMES and target_id == event.get_sender_id():
        url = event.get_extra("sender_avatar")
        if isinstance(url, str) and url.startswith("https://"):
            return Image.fromURL(url)
    return None


@register(PLUGIN_NAME, "block-fox", DESCRIPTION, "1.4.0")
class GbpPlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        data_dir = StarTools.get_data_dir(PLUGIN_NAME)
        self.clinic = Clinic(
            data_dir / "clinic.sqlite3",
            enabled_by_default=bool(config.get("enabled_by_default", True)),
            cooldown=max(0, int(config.get("cooldown_seconds", 30))),
        )

    async def can_switch_group(self, event: AstrMessageEvent, group_id: str, actor_id: str) -> bool:
        if event.is_admin():
            return True
        if (role := native_group_role(event, group_id, actor_id)) is not None:
            return role in GROUP_MANAGER_ROLES

        try:
            group = await asyncio.wait_for(event.get_group(), timeout=4)
        except Exception:
            logger.debug("无法查询当前群的管理角色", exc_info=True)
            return False
        if group is None or str(group.group_id) != group_id:
            return False
        return str(group.group_owner) == actor_id or any(
            str(admin_id) == actor_id for admin_id in (group.group_admins or [])
        )

    @filter.command("gbp")
    async def gbp(self, event: AstrMessageEvent):
        """剪短豹皮。发送 /gbp help 查看玩法。"""
        yield await self.handle(event, "gbp")

    @filter.command("qzgbp")
    async def qzgbp(self, event: AstrMessageEvent):
        """急诊加号，用钻石剪刀，跳过被剪冷却和躲避。"""
        yield await self.handle(event, "qzgbp")

    @filter.command("bbp")
    async def bbp(self, event: AstrMessageEvent):
        """拔长自己或群友的豹皮，有概率暴击。"""
        yield await self.handle(event, "bbp")

    @filter.command("gbplen")
    async def gbplen(self, event: AstrMessageEvent):
        """查看本群长度榜，或 @ 一位群友查看长度。"""
        yield await self.handle(event, "gbplen")

    @filter.command("gbptop")
    async def gbptop(self, event: AstrMessageEvent):
        """查看本群被剪次数榜。"""
        yield await self.handle(event, "gbptop")

    @filter.regex(r"^[-/](gbplen|gbptop|qzgbp|gbp|bbp)(?:\s|$)")
    async def prefixed_command(self, event: AstrMessageEvent):
        # The normal command filters handle prefixes consumed by AstrBot.
        # This handles literal '-' and '/' when they were not consumed.
        command = event.get_message_str().strip()[1:].split(maxsplit=1)[0]
        yield await self.handle(event, command)

    async def handle(self, event: AstrMessageEvent, command: str):
        try:
            return await self.dispatch(event, command)
        except sqlite3.Error:
            logger.exception("赛博割包皮门诊数据库操作失败")
            return event.plain_result("门诊系统暂时忙不过来，稍后再试。")

    async def dispatch(self, event: AstrMessageEvent, command: str):
        argument, mentions = parse_command(event, command)
        if argument == "help" and not mentions:
            return event.plain_result(HELP)

        group_id = event.get_group_id()
        if not group_id:
            return event.plain_result("门诊只在群聊营业。发送 /gbp help 查看玩法。")
        actor_id = event.get_sender_id()
        if not actor_id:
            return event.plain_result("门诊没能识别你的账号。")
        if len(mentions) > 1 or any(target == "all" for target, _ in mentions):
            return event.plain_result("一次只能点名一位群友。")

        scope = json.dumps([event.get_platform_id(), group_id], ensure_ascii=False)
        actor_name = clean_name(event.get_sender_name())
        target_id, target_name = mentions[0] if mentions else (actor_id, actor_name)
        if target_id == str(event.get_self_id()):
            return event.plain_result("值班机器人今天只负责挂号。")

        query = (command, argument)
        if command in {"gbp", "qzgbp", "bbp"} and not argument:
            report = await asyncio.to_thread(
                self.clinic.play, scope, actor_id, actor_name, target_id, target_name,
                grow=command == "bbp", forced=command == "qzgbp",
            )
            if isinstance(report, Report):
                portrait = avatar_for(event, target_id)
                chain = [Plain(report.headline)]
                if portrait is not None:
                    chain.append(portrait)
                chain.append(Plain("\n" + report.detail))
                return event.chain_result(chain)
            return event.plain_result(report)

        if query == ("gbp", "info") or (query == ("gbplen", "") and mentions):
            reply = await asyncio.to_thread(self.clinic.profile, scope, actor_id, target_id, target_name)
            return event.plain_result(reply)
        if mentions:
            return event.plain_result("点名请用 /gbp、/qzgbp、/bbp 或 -gbplen 后面跟一位群友。")

        if query in {("gbptop", ""), ("gbp", "top"), ("gbplen", "")}:
            reply = await asyncio.to_thread(self.clinic.leaderboard, scope, by_length=command == "gbplen")
        elif query in {("gbp", "join"), ("gbp", "leave")}:
            reply = await asyncio.to_thread(self.clinic.signup, scope, actor_id, actor_name, argument == "join")
        elif query == ("gbp", "today"):
            reply = await asyncio.to_thread(self.clinic.today, scope)
        elif query in {("gbp", "on"), ("gbp", "off")}:
            if not await self.can_switch_group(event, group_id, actor_id):
                return event.plain_result("开关本群门诊需要群主、群管或 AstrBot 管理员权限。")
            reply = await asyncio.to_thread(self.clinic.switch, scope, argument == "on")
        else:
            reply = "没找到这项服务。发送 /gbp help 查看指令。"
        return event.plain_result(reply)
