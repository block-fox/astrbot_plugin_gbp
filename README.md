# ✂️ 赛博割包皮门诊

AstrBot 群聊小游戏。每位群友初始有 10.0 厘米豹皮。剪短和拔长会改变长度，每次成功剪短还会给被剪者记一次手术。玩法参考 [CCB Super](https://github.com/Bamboorat0908/astrbot_plugin_ccb_super)。

## 安装

在 AstrBot 管理面板的插件管理页选择从仓库安装，填写 `https://github.com/block-fox/astrbot_plugin_gbp`。插件使用 Python 标准库。

## 指令

| 指令 | 玩法 |
| --- | --- |
| `/gbp [@群友]` | 剪短自己或一位群友的豹皮，随机抽剪刀 |
| `/bbp [@群友]` | 拔长自己或一位群友的豹皮，随机触发 2、3 或 5 倍暴击 |
| `-gbplen [@群友]` | 按剩余长度看本群前十，或 @ 一位群友查看长度 |
| `-gbptop` | 按被剪次数看本群前十，次数相同时按剩余长度排列 |
| `/gbp info [@群友]` | 查看个人长度、被剪次数和称号 |
| `/gbp today` | 查看本群北京时间当天的剪、拔次数及总厘米数 |
| `/gbp leave` 或 `/gbp join` | 退出或重新加入点名和群榜 |
| `/gbp on` 或 `/gbp off` | AstrBot 管理员开关本群门诊 |
| `/gbp help` | 查看玩法 |

`gbp`、`bbp`、`gbplen` 和 `gbptop` 都接受 `/` 与 `-` 前缀。点名需要平台提供原生 @。战报在 OneBot 上显示被操作群友的头像。QQ 官方机器人能提供发送者头像时，自助战报也可显示头像。

普通、银、金、钻石剪刀按顺序剪得更多。每刀最多剪掉当前剩余长度，剪到零后可以用 `/bbp` 长回来。剪和拔各自默认冷却 30 秒，面板的 `cooldown_seconds` 设为 `0` 可关闭冷却。

群开关、长度与战绩保存在 `data/plugin_data/astrbot_plugin_gbp/clinic.sqlite3`。从 v1.0.0 升级会保留已有群设置和统计。旧版有记录的玩家从 10.0 厘米起步，过去成功接受群友预约的次数计入被剪次数。旧版未报名的玩家可用 `/gbp join` 加入点名和群榜。
