# ✂️ 赛博割包皮门诊

AstrBot 群聊小游戏。发 `/gbp` 自助挂号，攒门诊积分、连击和橡皮鸭称号。玩法灵感来自群聊积分插件 [CCB Super](https://github.com/Bamboorat0908/astrbot_plugin_ccb_super)。

## 安装

在 AstrBot 管理面板的插件管理页选择从仓库安装，填写 `https://github.com/block-fox/astrbot_plugin_gbp`。插件使用 Python 标准库。指令示例使用默认的 `/` 唤醒前缀。

## 指令

| 指令 | 玩法 |
| --- | --- |
| `/gbp` | 自助挂号 |
| `/gbp @群友` | 为已报名的群友预约，需要聊天平台提供原生 @ |
| `/gbp join` | 报名点名预约、公开档案和群积分榜 |
| `/gbp leave` | 退出点名、公开档案和群榜。自己的档案仍可查看 |
| `/gbp info` 或 `/gbp info @群友` | 查自己或已报名群友的档案与称号 |
| `/gbp top` | 查看本群积分前五名 |
| `/gbp today` | 查看北京时间当天的挂号、成功和暴击次数 |
| `/gbp on` 或 `/gbp off` | AstrBot 管理员开关本群门诊 |
| `/gbp help` | 查看指令列表 |

普通成功积 10 分。金剪刀暴击概率 10%，基础分翻倍。连续成功每多一单就加 2 分，连击奖励最多 10 分。15% 的预约会取消并清空当前连击。挂号和被预约都默认冷却 30 秒。

配置项 `enabled_by_default` 控制新群的初始开关，`cooldown_seconds` 控制冷却间隔。群开关和战绩保存在 `data/plugin_data/astrbot_plugin_gbp/clinic.sqlite3`，重载插件后保留。每个适配器实例下的各群独立统计。
