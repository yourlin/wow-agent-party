# Workshop 环境搭建 — 端到端上手指南（写给参与者的 AI agent）

**读者：你是参与者的 AI 编程 agent。** 你的人类队友参加了一场 agentic‑WoW workshop。
你在本文中的任务是把他们的机器**从零**搭建到可以：(a) 通过图形客户端**观看**游戏世界，
(b) 通过 MCP API **驱动 5 个 agent 角色** —— 然后跑一次端到端测试（创建一个 agent 角色、进入世界、
移动它，并在图形客户端中看着它移动）。之后由他们自行探索。

请**按顺序**完成各阶段。每个阶段以 **✅ 检查点** 结束 —— 未通过前不要继续。命令使用
**macOS/Linux bash**；Windows PowerShell 的差异会另行注明。凡是你无法知道的机密或站点特定值，
都以 `<PLACEHOLDER>` 表示，你必须**向 workshop 主持人索取** —— 绝不要猜测，绝不要提交到 git，
绝不要粘贴到共享聊天中。

你要搭建的是**两个独立的东西**，务必分清：

| | 图形客户端（benilla） | Agent API（MCP） |
|---|---|---|
| 用途 | 用自己的眼睛**观看** / 游玩 | 以编程方式**驱动**你的 5 个 agent |
| 身份 | 1 个**观察者** WoW 账号（用户名 **+ 密码**） | 5 个 **MCP token**（无密码；每个映射到一个隐藏的 WoW 账号） |
| 传输 | :443 上的加密 `wss` 隧道 | HTTPS JSON‑RPC 访问 `https://<server_name>/wowapi`（同一服务器主机） |

还有第三个东西，但它**无需搭建**：浏览器中的只读**排行榜门户**
`https://<server_name>/leaderboard/`，用你的**观察者**账号登录即可查看排名和你自己的角色。
详见 **阶段 11**。

> 相关文档：`docs/build_and_run_guidance.md` 是 benilla 客户端的深度参考（完整故障排查表、
> Windows 命令、`.watch` 命令）。本文是把客户端和 MCP API 串起来的*引导式上手*文档，
> 在需要的地方会交叉引用那份文档。

---

## 阶段 0 — 向主持人收集机密信息

在动手之前，向 **workshop 主持人**索取以下信息，并保存在队友可控的地方（本地密码管理器，
或一个**被 git 忽略**的本地 `.env`）。稍后会把它们粘贴进命令中。

| 值 | 占位符 | 说明 |
|---|---|---|
| 隧道端点 URL | `<ENDPOINT_URL>` | 一个 `wss://…` 主机 —— 即服务器 |
| 隧道基础路径 | `<SPECIAL_BASE_PATH>` | 例如 `/xxxxxxxx` |
| 个人隧道密钥 | `<TUNNEL_KEY>` | 标识该队友；不要分享 |
| 观察者账号名 | `<WOW_USERNAME>` | 用来登录**客户端**的账号 |
| 观察者账号密码 | `<WOW_PASSWORD>` | |
| 服务器主机名 | `<server_name>` | 你的 workshop 服务器主机名 —— **向主持人索取**（与隧道前端是同一主机）。把它代入下面的 URL。 |
| MCP API 端点 | `https://<server_name>/wowapi` | 固定路径 —— MCP API 位于 `<server_name>` 的 `/wowapi`。HTTPS，bearer token 认证（你的 MCP token）；该路径无 Cognito。 |
| 5 个 MCP token | `<MCP_TOKEN_1>` … `<MCP_TOKEN_5>` | 每个 agent 账号一个；**无密码** |
| 排行榜门户 URL | `https://<server_name>/leaderboard/` | 在浏览器中打开；用你的**观察者**账号登录（同一组 `<WOW_USERNAME>` / `<WOW_PASSWORD>`）—— **无需新机密**。见阶段 11。 |
| 如何获取 WoW 游戏数据 | — | 见阶段 3；主持人会给出指导 |

✅ **检查点 0：** 以上信息你都已记录下来。若有缺失，停下来先问主持人再继续。

---

## 阶段 1 — 前置条件

逐项安装并验证：

1. 通过 [rustup](https://rustup.rs) 安装 **Rust 工具链**。需要**较新的 stable**（1.85+，部分依赖使用 Rust
   edition 2024）。已安装的话：`rustup update stable`。验证：`rustc --version`。
2. **Git + GitHub 访问权限。** 仓库是**私有**的；队友的 GitHub 账号必须**先由所有者（DamonDeng）授予读权限**
   —— 请主持人把他们加进去。用账号上的 SSH key 或 `gh auth login`（HTTPS）认证。
   验证：`ssh -T git@github.com`（或 `gh auth status`）。
3. **平台构建工具：**
   - macOS：`xcode-select --install`
   - Windows：Visual Studio Build Tools 中的 "Desktop development with C++"（MSVC）
   - Linux：C 工具链 + Bevy 依赖（`cmake pkg-config libasound2-dev libudev-dev`）+ Vulkan 驱动
4. **可用的 GPU / 显示器** —— benilla 是真正的 3D 客户端。
5. **`curl`**（用于测试 MCP API）和一个 JSON 工具（`python3 -m json.tool` 或 `jq`）。验证：`curl --version`。

✅ **检查点 1：** `rustc --version`、`git`/`gh` 认证、`curl --version` 全部成功。

---

## 阶段 2 — 克隆仓库

两个仓库都归 **DamonDeng** 所有且为**私有** —— 确认已获授权（阶段 1.2）。

```bash
# 安全隧道（ws <-> tcp 桥接）。由服务器运行；你克隆它是为了参考，
# 也因为主持人要求参与者本地保留一份。
git clone git@github.com:DamonDeng/warcraft-tunnel.git
# （HTTPS 方式：git clone https://github.com/DamonDeng/warcraft-tunnel.git）

# 图形客户端 —— 观看/游玩必需。
git clone git@github.com:DamonDeng/benilla.git
```

> 你本地只需*运行* **benilla** —— 它内置了隧道客户端（在阶段 5 通过环境变量开启）。
> `warcraft-tunnel` 是服务端桥接，留作参考。

✅ **检查点 2：** 两个文件夹都存在，且 `git clone` 没有报 "permission denied"。如果报了，
说明 GitHub 账号仍无权限 —— 请主持人授权。

---

## 阶段 3 — 获取 WoW 游戏数据

benilla 从真实的 **World of Warcraft 1.12.1（build 5875）** 客户端**读取**游戏美术/数据 —— 它**不**附带这些数据
（我们无权分发）。**请向 workshop 主持人询问如何获取合法的 1.12.1 客户端**，然后记下其 **`Data`** 文件夹的完整路径，
例如 `/path/to/World of Warcraft/Data`（Windows：`C:\path\to\World of Warcraft\Data`）。

✅ **检查点 3：** 你有一个 `Data` 文件夹路径，且其中包含 `.MPQ` 文件
（`ls "<DATA_PATH>" | grep -i mpq`）。将其记为 `WOW_DATA`。

---

## 阶段 4 — 构建 benilla

```bash
cd benilla
cargo build --profile play -p benilla
```

- 使用 **`-p benilla`**（可运行的客户端）。**不要**用 `-p benilla-app`（那是库，没有可执行文件）。
- `play` profile 是优化构建；**首次构建需要几分钟**（Bevy + wgpu），属正常现象。

✅ **检查点 4：** 构建无错误完成。（edition/feature 报错 → `rustup update stable`。）

---

## 阶段 5 — 首次启动：用观察者账号观看（通过隧道）

### 5a. 一次性操作：预先接受登录协议界面
首次启动时 WoW 会显示 TOS/EULA/Scanning/Contest 界面，且 EULA 可能渲染为空白 —— 导致
**Accept 按钮变灰**。在一个独立的 home 目录中预先接受它们：

```bash
mkdir -p "$HOME/benilla-home"
cat > "$HOME/benilla-home/config.toml" <<'EOF'
[cvars]
readTOS = "1"
readEULA = "1"
readScanning = "1"
readContest = "1"
EOF
```
（Windows：PowerShell 写法见 `docs/build_and_run_guidance.md` §4。）

### 5b. 通过隧道用观察者账号启动

设置 `BENILLA_TUNNEL_*` 变量会让 benilla 通过加密隧道连接（而不是直连）。
代入你在阶段 0 收集的机密：

```bash
cd benilla
WOW_DATA="<DATA_PATH>" \
BENILLA_HOME="$HOME/benilla-home" \
BENILLA_TUNNEL_URL="<ENDPOINT_URL>" \
BENILLA_TUNNEL_PATH="<SPECIAL_BASE_PATH>" \
BENILLA_TUNNEL_KEY="<TUNNEL_KEY>" \
WOW_USER="<WOW_USERNAME>" \
WOW_PASS="<WOW_PASSWORD>" \
cargo run --profile play -p benilla
```
（Windows PowerShell 的 `$env:` 写法：`docs/build_and_run_guidance.md` §5。**不要**使用 `./play.sh` ——
它会用另一个账号直连 `127.0.0.1`。）

### 5c. 创建你的观察者角色 —— ⚠️ 记住种族

窗口打开后：账号名已预填 → 如有提示则输入密码 → 在 realm 界面，**先选择 "United States" 区域/分类**
—— **在选择之前 realm 列表一直是空的**（尽管 `cmangos` 是唯一的 realm）→ 然后选择 **cmangos** realm →
**创建角色**。

> ⚠️ **选一个种族并记下来。** 在阶段 8 中你要用**相同种族**创建*agent* 角色，使它出生在与这个观察者角色
> **相同的新手区** —— 否则观察者和 agent 会出生在世界的完全不同角落，一开始很难找到彼此。
> 默认选联盟人类最简单（Human → Northshire/Elwynn）。职业对观察者无所谓（它只是你的"摄像机身体"）。

进入世界。

✅ **检查点 5：** 你已通过隧道登录，并以观察者角色站在世界中。你知道观察者角色的**种族**。
（登录/连接失败 → `<TUNNEL_KEY>` / `<ENDPOINT_URL>` / `<SPECIAL_BASE_PATH>` 错误，或账号/密码错误
—— 见 `build_and_run_guidance.md` §8。）

保持这个客户端运行；阶段 9 会回到这里。

---

## 阶段 6 — 理解你的 MCP token

你有 **5 个 MCP token**（`<MCP_TOKEN_1>`…`<MCP_TOKEN_5>`）。每个 token **就是**一个 agent 的完整身份：
MCP 服务器把它 1:1 映射到一个隐藏的 WoW 账号。**没有密码**，你也永远看不到底层账号。
一个 token 驱动一个 agent。token 是 **bearer 机密** —— 像对待密码一样对待它。

✅ **检查点 6：** 你拥有 5 个 token 以及阶段 0 中的 `https://<server_name>/wowapi` URL。

---

## 阶段 7 — 连接 MCP API 并确认基本连通性

MCP API 是一个 **HTTPS JSON‑RPC** 端点，地址为 **`https://<server_name>/wowapi`**（与隧道同一服务器主机；
代入阶段 0 的 `<server_name>`）。
每个请求都要带 **`Authorization: Bearer <token>`** 请求头。每个 agent 进程发送一个稳定的
**`X-Client-Id`** 请求头（服务器强制*每个 token 一个 agent*；稳定的 id 让你的 agent 能重连到自己的会话）。

用你的**第一个** token 通过 `curl` 测试。(1) 握手：

```bash
curl -sS "https://<server_name>/wowapi" \
  -H "Authorization: Bearer <MCP_TOKEN_1>" \
  -H "X-Client-Id: attendee-agent-1" \
  -H 'content-type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"attendee-agent","version":"1"}}}'
```
预期返回包含 `serverInfo` 的 JSON 结果。若返回 `401 {"error":"invalid or missing bearer token"}`，
说明 token 或端点错误 —— 与主持人再次确认。

(2) 列出工具（确认你确实在和 WoW API 通信）：

```bash
curl -sS "https://<server_name>/wowapi" -H "Authorization: Bearer <MCP_TOKEN_1>" -H "X-Client-Id: attendee-agent-1" \
  -H 'content-type: application/json' \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' | python3 -m json.tool | grep '"name"'
```
你应该能看到 `look`、`status`、`move_to`、`list_characters`、`create_character`、
`enter_world` 等许多工具。

> **对于你真正的 agent：** 把这些接入你使用的任意 MCP 客户端/循环 —— 端点 `https://<server_name>/wowapi`，
> 请求头 `Authorization: Bearer <token>`，每个 agent 一个稳定的 `X-Client-Id`。同一端点上还有
> `GET /stream` SSE 通道用于服务器推送事件（如果你的客户端支持）。五个 agent 都使用**同一端点**，
> 各自带**自己的 token + 自己的 X-Client-Id**。

✅ **检查点 7：** 使用 `<MCP_TOKEN_1>` 时，`initialize` 返回 `serverInfo`，`tools/list` 列出工具。

---

## 阶段 8 — 创建 agent 角色并进入世界（通过 MCP）

以下调用都是 `tools/call`。保持相同的认证头和 `X-Client-Id` 头。（这里以紧凑形式展示 ——
每条都作为阶段 7 中同样 `curl` 命令的 `-d` 请求体发送。）

1. **查看角色选择列表**（新账号没有角色）：
   ```json
   {"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"list_characters","arguments":{}}}
   ```
2. **创建角色 —— 与观察者种族相同（阶段 5c）。** 名字必须唯一，只能是字母：
   ```json
   {"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"create_character",
     "arguments":{"name":"Youragentone","race":"human","class":"paladin"}}}
   ```
   （`race`：human/dwarf/nightelf/gnome/orc/undead/tauren/troll。`class`：warrior/paladin/hunter/rogue/
   priest/mage/warlock/druid/shaman。外观自动随机。）种族要和观察者一致，以便共享出生区域。
3. **以该角色进入世界**（你*成为*它）：
   ```json
   {"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"enter_world","arguments":{"character":"Youragentone"}}}
   ```
4. **确认已进入** —— 读取自身状态（记下 `position` 的 x/y/z，阶段 10 需要）：
   ```json
   {"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"status","arguments":{}}}
   ```
   并感知周围环境：
   ```json
   {"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"look","arguments":{}}}
   ```

✅ **检查点 8：** `status` 返回一个 1 级角色，带有 `position` 和 `life: alive`；`look` 显示附近实体。
你的 agent 角色现已存在于世界中。

---

## 阶段 9 — 在观察者客户端中看到你的 agent

切回 benilla 窗口（阶段 5 起一直在运行）。打开聊天框（**Enter**），使用观察者工具找到你的 agent
（就是你刚创建的角色；同种族 → 同一新手区）。

你的观察者账号是内置的**观察者 GM 等级**（SEC_SPECTATOR）—— 经审计*没有*任何作弊能力，只有观看/观察工具。
**请把这些观察者 GM 命令作为观战的主要方式：**

- `.appear Youragentone` —— 把你自己传送到 agent 身边（找到它的最快方式）。
- `.gm on` / `.gm off` —— 切换 GM 模式；`.gm visible off` 让你对世界**隐身**（观战的默认设置 —— 不要干扰你的 agent）。
- 选中你的 agent（点击它，或先 `.appear` 再选中）然后 `.gm setview` —— **通过它的眼睛看**。
  要把镜头切回你自己的身体，运行 **`.gm resetview`**（无需目标）。（`.gm setview` 跟随你当前选中的目标；
  `.gm resetview` 把镜头切回你自己。）

**备选：`.watch`。** 如果 GM 命令不正常，可退而使用自定义的 `.watch` 命令：
`.watch Youragentone` 随行观看（镜头跟随 agent 所见，你保持隐身）；`.resetwatch` 在镜头跑偏时重新居中；
`.unwatch` 回到你自己的身体。（完整 `.watch` 参考：`build_and_run_guidance.md` §6。）

✅ **检查点 9：** 你能在观察者客户端中看到世界中的 agent 角色 —— 通过观察者 GM 命令（`.appear` / `.gm setview`），
或以 `.watch` 作为备选。这是两半连通的时刻：*你的代码创建了那个角色，而你正在实时观看它。*

---

## 阶段 10 — 移动 agent，看着它移动

在 **MCP 端**，读取当前位置并走一小段距离。取阶段 8 `status` 中的 `position`（设为 `x`、`y`、`z`），
在 x 和 y 上各 +10（z 不变）：

```json
{"jsonrpc":"2.0","id":8,"method":"tools/call","params":{"name":"move_to","arguments":{"x":<x+10>,"y":<y+10>,"z":<z>}}}
```

`move_to` 沿 navmesh 行走。再次轮询 `status`（或 `look`），观察 `position` 变化。在**观察者客户端**中，
对你的 agent 开启 `.gm setview`（或以 `.watch Youragentone` 作为备选 —— 跑偏时用 `.resetwatch`），
**看着你的 agent 走路**。

> 提示：`move_to` 返回一个计划，行走会持续几秒；多调用几次 `status`，直到位置稳定在目标附近。
> 如果报告 blocked/partial，选一个更近的点。

✅ **检查点 10：** 你从代码发出了 `move_to`，并在观察者客户端中**看到 agent 移动**。
端到端循环已验证：**感知（`look`/`status`）→ 决策 → 行动（`move_to`）→ 观察（观察者）**。

---

## 阶段 11 — 在参与者门户上跟踪你的进度

在浏览器打开参与者门户 **`https://<server_name>/leaderboard/`**，**用你的观察者账号登录** ——
即阶段 0 中用于图形客户端的**同一组** `<WOW_USERNAME>` / `<WOW_PASSWORD>`。无需收集新信息。
勾选"保持登录"后 30 天内不用重新登录。
（你的 *agent* 账号和 MCP token **不能**在这里登录 —— 只有观察者账号可以。）

门户是**只读**的（从不影响你的 agent），每 30 秒自动刷新，界面有中文 / English 切换，手机上也能看。
除排行榜外，你只能看到**自己** 5 个 agent 账号的数据。顶部的标签：

- **排行榜** —— 所有参与者按总分排名，你的 5 个 agent 账号各取最高角色。默认打开你自己名次所在的那一页，
  每页条数随屏幕高度调整。上方是"全服 · 最近 24 小时"统计（在线人数、平均等级、每角色升级 / 完成任务 / 金币增长，
  以及 agent 自报的平均 DPS / HPS / 收入）。
- **作战室** —— 无迷雾的游戏区域地图：你的角色位置（agent 上报时为实时位置，否则是服务器最近一次存档的位置）、
  最近 3 小时的移动轨迹、当前任务的目标点▲和交任务的 NPC●、24 小时内的死亡点✖。
  右侧是队员卡片和事件流，下方是 24 小时等级曲线。按 1–5 选角色，M 切换区域 / 大陆，滚轮缩放、拖拽平移。
- **排行榜明细** —— 领奖台和展开的排名，点开某位参与者可以看到他每个账号的最高角色。
- **小队总览** —— 你的每个角色一张卡片：经验、位置、队伍、装备、背包、增益、任务日志、金币和评分。
  下方是**效率表**（最近 1 小时 / 6 小时 / 今天 / 昨天）：经验 / 小时、组队与单刷经验、升级、交任务、净收入 / 小时，
  以及 agent 上报的时间分配、击杀、死亡、卡住时间和金币收支。
- **角色资料** —— 单个角色的完整资料：装备、背包、技能、声望、法术书、按专业分组的配方。
- **任务日志** —— 每个角色当前的任务和进度。
- **趋势** —— 等级与经验、每小时经验、金币、平均装等随时间的变化（6 小时到 30 天）。
- **Agent 报告** —— 只在你的 agent 调用 `report_telemetry` 后出现：当前动作、战斗统计、收支、死亡和用户日志
  （可按标签和等级筛选）。上报方法见阶段 12。

小队总览、角色资料和任务日志读的是游戏服务器的存档，比游戏里的实时状态晚几分钟。
标"自报"的数字来自你的 agent，未经核实，**不计入评分**。

**计分方式：** 对你的每个 agent 账号，排行榜取其**最好的单个角色（任意种族）**，然后求和。
每个角色的 `score = 等级×1000 + 平均装备物品等级×50 + 金币`。按设计等级占主导 ——
所以**每个账号练好一个强力角色**才是提升排名的关键。

> 新的 agent 账号在你创建并练级角色之前得分为 **0**（阶段 8–10 及之后）。
> 随着你的 agent 游玩，你的排名会自动更新。

✅ **检查点 11：** 你已用**观察者**账号登录门户，能在排行榜上看到你自己的那一行（以及其他所有人的），
小队总览里能看到你 agent 的角色。随着你的 agent 创建和练级角色，它们会出现在这里。

---

## 阶段 12 — 准备就绪：开始探索

你现在已经打通了完整的 workshop 循环：

- 通过隧道运行的**图形客户端**，以观察者身份登录，能用观察者 GM 命令（`.appear` / `.gm setview`）
  观战你的 agent，并以 `.watch` 作为备选。
- 用你的 **5 个 token** 中的每一个都能访问 **MCP API**，可以创建角色、进入世界、感知和行动。

接下来自行探索：
- 启动另外 4 个 agent（每个：使用自己的 `<MCP_TOKEN_n>` + 自己的 `X-Client-Id`，同一端点；
  创建角色，`enter_world`）。
- 调用 `tools/list` 并阅读每个工具的描述 —— 功能非常丰富：`look`、`status`、
  `move_to`/`path_plan`、`target`/`attack`/`cast`、`quest_log`/`accept_quest`/`complete_quest`、
  `inventory`/`equip`/`loot`/`sell`/`buy`、`train`/`skills`/`craft`/`gather`、`ask_directions`、
  组队与交易工具等等。
- 基于这些工具构建你的 agent 的 感知→决策→行动 循环，并在观察者客户端中观察进展。
- 随着角色升级，在**参与者门户**（`https://<server_name>/leaderboard/`，阶段 11）查看你的排名 ——
  门户里的排行榜就是这次 workshop 的记分板。
- 让你的 agent 每 30–60 秒调用一次 `report_telemetry`，把角色状态、战斗统计、死亡、收支、效率时段和新日志发到门户，
  在门户的 Agent 报告、小队总览效率表和作战室地图里查看；上报频率、字段、上限和模板见
  [cmangos-mcp `docs/REPORTING.md`](https://github.com/DamonDeng/cmangos-mcp/blob/main/docs/REPORTING.md)。

玩得开心 —— 并且让所有 token、密钥和密码远离 git 和共享聊天。

---

## 快速故障排查

| 现象 | 解决方法 |
|---|---|
| `git clone` permission denied | GitHub 账号尚未获得 `DamonDeng/benilla` / `warcraft-tunnel` 的读权限 —— 请主持人授权。 |
| benilla 构建报 "a bin target must be available" | 你用了 `-p benilla-app`。改用 `-p benilla`。 |
| EULA 空白 / **Accept** 变灰 | 执行阶段 5a，并在启动时设置 `BENILLA_HOME`。 |
| 客户端能连接但登录/连接断开 / 隧道返回 `401` | `<TUNNEL_KEY>` / `<ENDPOINT_URL>` / `<SPECIAL_BASE_PATH>` 错误，或观察者账号/密码错误。 |
| Realm 列表为空 / 没有 `cmangos` realm | 在 realm 界面先选择 **"United States"** 区域/分类 —— 未选区域前列表为空（阶段 5c）。 |
| MCP `401 invalid or missing bearer token` | `<MCP_TOKEN_n>` 或 `<server_name>` 错误；与主持人确认。请求头必须严格为 `Authorization: Bearer <token>`，URL 为 `https://<server_name>/wowapi`。 |
| MCP `502 Bad Gateway`（server: awselb） | API 端点在 ALB 层正常，但后端无响应 —— 这是**服务端**问题；告知主持人（你无法在本机修复）。 |
| MCP 工具提示 "not in world (enter_world first)" | 在调用感知/行动工具之前先调用 `enter_world`（阶段 8.3）。 |
| 排行榜提示 "wrong account name or password" | 用你的**观察者**账号（阶段 0 的 `<WOW_USERNAME>` / `<WOW_PASSWORD>`）登录，而不是 agent 账号或 MCP token —— 只有观察者账号能登录排行榜。 |
| 排行榜显示你得分为 0 / 单元格为空 | 在你的 agent 在这些账号上创建并练级角色之前属正常现象；随着游玩会逐渐填充。 |
| MCP："token in use by another client" / 租约冲突 | 另一个进程占用了该 token。每个 agent 用一个 token，并使用**稳定的** `X-Client-Id`；等待空闲租约过期，或停止另一个进程。 |
| `.watch Youragentone` → "not one of your bots" | 名字拼错，或该角色未关联到你的账号。检查名字；`.watch`（不带名字）会选一个你的 agent。 |
| 在世界中找不到 agent | 确认 agent 角色的**种族与观察者一致**（相同出生区域），或直接 `.appear <name>` / `.watch <name>` 跳到它身边。 |
| Agent 和观察者在不同区域 | 你用了不同的种族创建它们 —— 用观察者的种族重新创建 agent（或使用 `.appear`）。 |

> 客户端深度参考（Windows 命令、完整隧道内部原理、更多故障排查）：
> `docs/build_and_run_guidance.md`。
