# Namigator 本地寻路（WoW 1.12.1 / build 5875）

基于开源 [namreeb/namigator](https://github.com/namreeb/namigator)（Recast/Detour 导航网格），
在本机 macOS 26 / Apple Silicon (arm64) 上编译，并用本地客户端 MPQ 生成了导航网格，
供 bot 本地规划完整路线（包括进建筑、上楼梯、进山洞）。

## 目录

| 路径 | 内容 |
|---|---|
| `src/` | 上游源码（`git clone --depth 1 --recursive`，master @ 54eae69，2024-07-25），含少量本地补丁 |
| `patches/` | 本地补丁的 diff（`namigator-local.diff`、`recastnavigation-local.diff`） |
| `build/` | Release 构建（Python 3.12 绑定 + `MapBuilder` 可执行文件） |
| `build-py315/` | 仅 `pathfind` 模块的 Python 3.15 绑定 |
| `navdata/` | 生成的导航数据：`BVH/`（143 MB）、`Nav/Azeroth/`（2.8 GB）、`Nav/Kalimdor/` |
| `logs/` | 网格构建日志 |
| `navigate.py` | 轻量线程安全封装 + 自检 |

## 使用的 Python 解释器

`pathfind` 是 C++ 扩展，只能被对应版本的 CPython 导入：

- `/opt/homebrew/bin/python3.12` → `build/pathfind/pathfind.cpython-312-darwin.so`（以及 `build/MapBuilder/mapbuild.cpython-312-darwin.so`）
- `/opt/homebrew/bin/python3.15` → `build-py315/pathfind/pathfind.cpython-315-darwin.so`

`navigate.py` 会根据当前解释器版本自动选择对应目录。其它版本（3.13/3.14）需要另外编译。

## 调用方式

```python
import sys
sys.path.insert(0, "/Users/linyesh/playground/wow/namigator")
import navigate

# map_id: 0 = Azeroth（东部王国），1 = Kalimdor
path = navigate.find_path(0, (-8949.95, -132.49, 83.53), (-8902.1, -181.6, 113.2))
# -> [(x, y, z), ...]（首点为起点，末点为终点或离终点最近的可走点），不可达返回 None

navigate.find_heights(0, x, y)            # (x, y) 处所有可走层的 z（多层建筑会有多个）
navigate.find_height(0, x, y, near_z=z)   # 取最接近 near_z 的那层；不给 near_z 取最高
navigate.query_z(0, (x, y, z), x2, y2)    # 从起点沿网格走到 (x2, y2) 时的 z
navigate.line_of_sight(0, a_xyz, b_xyz)   # 视线检测
navigate.load_all(0)                      # 可选：一次性加载整张地图（约 100 秒，内存数 GB）
```

坐标就是服务端/游戏内世界坐标 (x, y, z)。

- 懒加载：首次调用时创建 `pathfind.Map`；按起终点的包围盒（外扩 1 个 ADT，1 ADT = 533.33 码）
  加载 ADT 并缓存，之后同区域查询约 1–30 ms。首次加载一片区域约 1.5–4 秒，单区域常驻内存约 1.4 GB。
- 找不到路径时会把包围盒外扩到 3 个 ADT 再试一次。
- 所有调用持同一把 `threading.RLock`，线程安全（上游 README 说明 pathfind 本身不保证线程安全）。

自检：

```bash
/opt/homebrew/bin/python3.12 /Users/linyesh/playground/wow/namigator/navigate.py
```

当前结果：

| 测试 | 结果 |
|---|---|
| 北郡山谷地面 → Brother Neals（修道院二楼） | 49 点，195.9 码，终点 z=113.2（顺楼梯逐级爬升） |
| (-9758.2, 189.2, 51.7) → Brother Neals | 81 点，1123.3 码，完整路径到达终点 |
| 寒脊山谷巨魔洞 (-6331, 502, 386) → (-6512, 399, 385) | 32 点，305.6 码，经洞口进洞，终点 (-6511.0, 395.8, 387.8)，洞内地面（头顶岩层 z≈478），不走山顶 |

注：洞内目标点 (-6512, 399) 正下方没有可走地面（岩石/摆件），Detour 吸附到 4.4 码外最近的洞内地面。

## 构建过程

```bash
cd /Users/linyesh/playground/wow/namigator
git clone --depth 1 --recursive https://github.com/namreeb/namigator.git src
mkdir build && cd build
cmake ../src -DCMAKE_BUILD_TYPE=Release \
  -DPYTHON_EXECUTABLE=/opt/homebrew/bin/python3.12 \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5      # CMake 4.x 需要，stormlib 等子项目声明的最低版本太老
make -j11                                 # 约 30 秒

# Python 3.15 绑定（只编 pathfind）
mkdir ../build-py315 && cd ../build-py315
cmake ../src -DCMAKE_BUILD_TYPE=Release -DPYTHON_EXECUTABLE=/opt/homebrew/bin/python3.15 \
  -DNAMIGATOR_INSTALL_TESTS=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.5
make -j4 pathfind

# 生成导航数据
D=/Users/linyesh/playground/wow/wow_data/wow_data_121/Data
cd /Users/linyesh/playground/wow/namigator
./build/MapBuilder/MapBuilder -d $D -o navdata -b -t 11                  # BVH（游戏对象），约 7 秒
./build/MapBuilder/MapBuilder -d $D -o navdata -m Azeroth  -t 10 -l 1    # 约 12.6 分钟
./build/MapBuilder/MapBuilder -d $D -o navdata -m Kalimdor -t 10 -l 1
```

用时：Azeroth 全图 758 秒（12.6 分钟，10 线程，nice 10）。Kalimdor 全图 984 秒（16.4 分钟）。
构建日志里大量 `rcBuildContours` / `delaunayHull` / `Bad triangulation` 警告是 Recast 的常见警告，可忽略。

## 本地补丁（详见 `patches/`）

macOS/arm64 编译本身无需改代码，只需 `-DCMAKE_POLICY_VERSION_MINIMUM=3.5`。以下是正确性补丁：

1. **MPQ 优先级**（`parser/MpqManager.*`）：上游用 `unordered_map` 存 MPQ 句柄，查文件时顺序随机，
   `patch.MPQ` / `patch-2.MPQ` 中的新版 ADT/WMO/DBC 不一定生效。改为按插入顺序的 `vector`，
   且 `patch-N.MPQ`、`patch.MPQ` 排在最前（最高优先级），重复路径去重。
2. **长路径**（`pathfind/Map.*` + `recastnavigation/Detour/Source/DetourNavMeshQuery.cpp`）：
   约 1000 码以上的路线，普通 A*（启发系数 0.999）会耗尽 Detour 的 65535 节点池，
   返回 `DT_PARTIAL_RESULT|DT_OUT_OF_NODES`，上游直接判失败。改为：节点耗尽时依次用加权 A*
   （启发系数 1.5 / 3 / 8）重试；路径缓冲 `MaxPathHops` 从 4096 提到 65535 并改为堆分配。
   加权 A* 的路线可能比最短路略长，但仍沿网格。设置环境变量 `NAMIGATOR_DEBUG=1` 会把每次 findPath 的状态打到 stderr。

## 覆盖范围

- Azeroth（map 0）：全图所有 ADT（687 个 tile 文件），包括艾尔文、北郡、暴风城、西部荒野、丹莫罗、铁炉堡、洛克莫丹等。
- Kalimdor（map 1）：全图已构建（4.1 GB，984 秒 / 16.4 分钟），已验证 Razor Hill (340,-4686) → 奥格瑞玛附近 (1373,-4372)：37 点，1191.6 码。
- 未构建：副本/战场等其它地图（需要时用 `MapBuilder -m <Map.dbc 中的目录名>` 生成，`navigate.MAP_NAMES` 里加映射即可）。

## 已知限制

- **门 / 动态对象**：网格基于静态地形 + WMO + 摆件生成，不含运行时游戏对象（门、栅栏、可开启的闸门等）。
  关着的门在网格里是通的。namigator 有临时障碍（TemporaryObstacle）接口但 Python 未暴露，也未接入。
- **交通工具**：船、齐柏林飞艇、电梯（如雷霆崖电梯）、矿道列车、飞行点都不处理；跨大陆或需要电梯的路线不可达或会给出错误路线。
- **水**：Recast 按地面网格寻路，深水游泳路线支持有限；路线可能避开或错误处理水域。
- **非 bot 设计**：上游声明不考虑客户端移动限制（如跳跃、掉落伤害、陡坡），路径只保证在导航网格上连通。
- 起点/终点要在可走面附近（水平/垂直 5 码内），否则返回 None；终点在不可走处时末点是最近的可走点，调用方应检查末点与目标的距离。
- 首次在新区域查询会因加载 ADT 慢 1–4 秒；内存随加载的 ADT 增加（全图加载需数 GB）。
