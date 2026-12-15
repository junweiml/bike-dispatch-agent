# 共享单车智能调度系统 · UML 建模说明

版本 v0.1 ｜ 2026-12-15 ｜ 对应里程碑：15 周 UML 与智能体方案评审

## 1 三张图的分工

课程要求用例图、类图、顺序图三者缺一不可。本系统把类图拆成两张，原因不是躲避工作量，而是一张图画二十多个类会失去可读性，评审时反而看不出结构。

| 图 | 回答什么问题 | 文件 |
|---|---|---|
| 用例图 | 谁在用系统、系统对外承诺什么 | `用例图.puml` |
| 类图（领域与业务） | 业务对象长什么样、彼此什么关系 | `类图-领域与业务.puml` |
| 类图（智能体） | 决策链路由哪些构件组成、如何替换算法 | `类图-智能体.puml` |
| 顺序图 | 一次调度在时间上如何发生 | `顺序图-调度闭环.puml` |

四张图共用一套中文命名，答辩时直接念图上的名字即可；代码用英文，靠第 9 节的对照表桥接。表名沿用数据库英文标识，不出现在图里，避免两套命名打架。

## 2 用例图

十一个用例、四个角色。调度员负责"看状态、出方案、下单、报修"这条操作链；数据分析师负责数据入口与效果回看；系统管理员负责车辆仓库与权限；调度智能体作为系统参与者挂在决策三个用例上。

三个 `«include»` 是这张图真正的信息量：生成调度方案必须包含预测净流入与求解车辆路径，下达调度单必须包含仿真回算。把包含关系画出来，等于把"智能体不是一个按钮，而是一条流水线"这件事说清楚了。

## 3 类图之一：领域与业务

九个类，围绕 Station 展开。Station 是聚合根，StationStatus 记录它逐小时的状态，RideOrder 记录以它为起点或终点的行程，FaultReport 记录它的故障，DispatchTask 记录它被装卸的任务。

三个关系值得在报告里点名：

**DispatchPlan 与 DispatchTask 是组合**，实心菱形，方案删了任务就没有意义，和数据库里 `ON DELETE CASCADE` 完全对应。

**Depot 与 Vehicle 是聚合**，空心菱形，车可以换仓库，生命周期不绑定。

**Station 与四张子表是一对多关联**，没有级联删除，因为站点是主数据，删站点必须先处理历史数据。

服务类只保留 DispatchService 一个，它是用例层的入口，负责触发窗口、执行方案、拉对比报表。仓储接口和导入服务在代码里存在，但画进来会让图变宽，放到数据库设计文档的"与代码层的映射"一节交代。

## 4 类图之二：智能体

这张图是全项目的技术核心，也是第 16 章的配图。

**DispatchAgent 是唯一的编排者**，它持有感知、预测、规划、执行、仿真五个协作者，自己不写算法。四个私有方法 `perceive / decide / act / evaluate` 与第 16.2 节的四段循环一一对应。

**Planner 是抽象类而不是接口**，因为遗传算法和贪心算法共享"初始化种群、评价个体"的骨架，只有搜索策略不同。抽象类让 GreedyPlanner 只覆写 `solve` 一行就能顶上，这正是 AR-06 退化策略的实现方式。

**DemandPredictor 是接口**，BaselinePredictor 与 GbdtPredictor 两个实现并存，预测模块可以整体替换而不动智能体。答辩被问"你的模型怎么换"，答"换实现类，不动调用方"。

**PathSolution 与 Stop 是组合**，一个方案由若干停靠点组成，停靠点带装卸方向与执行后的载量，这个 `loadAfter` 字段是可行性校验的关键，也是顺序图里逐站回写的依据。

## 5 顺序图

一条主链路，按四段分区，和图上的分割线一致。

**感知段**：智能体向感知器要快照，感知器查仓储拿小时状态，再向预测器要下一窗口的净流入，合成 PerceptionSnapshot 并落一条 PERCEIVE 记录。

**决策段**：把快照和车辆交给遗传算法，循环 200 代做选择、交叉、变异、解码、评价，返回路径方案。这里有一个 `alt` 分支，无可行解或超时就转向贪心算法，对应 AR-06。方案落库后记一条 DECIDE。

**执行段**：按方案逐站更新库存、标记任务完成，循环次数等于停靠点数。

**评估段**：先用方案跑一次仿真，再用基线跑一次，两份指标都落库，最后记一条 EVALUATE。

这张图同时满足两个用途：第 5 章的 UML 建模，和第 16.5 节"与 OO 系统的接口设计（序列图）"。画的时候特意把仓储调用画出来，就是为了证明智能体不是独立跑脚本，而是通过仓储接口与业务系统交互。

## 6 追溯矩阵

评审最容易被问"你的需求和设计对得上吗"，这张表就是答案。

| 用例 | 需求编号 | 主要类 | 主要表 |
|---|---|---|---|
| 导入骑行流水 | FR-01 | ImportService | ride_order |
| 构建虚拟站点与容量估计 | FR-02 | Station | station |
| 查看站点库存状态 | FR-03 | StationService、StationRepository | station_status_hourly |
| 预测时段净流入 | FR-04、AR-01 | DemandPredictor | demand_forecast |
| 求解车辆路径 | FR-05、AR-02 | Planner、PathSolution | dispatch_plan |
| 生成调度方案 | FR-05、AR-03、AR-05 | DispatchAgent | dispatch_plan、dispatch_task、agent_run |
| 下达调度单 | FR-07 | Executor | dispatch_task |
| 仿真回算调度效果 | FR-08、AR-04 | DispatchSimulator | simulation_result |
| 查看性能对比报表 | FR-09 | DispatchService | simulation_result |
| 维护车辆与仓库 | FR-10 | Depot、Vehicle | depot、vehicle |
| 处理故障报修 | FR-12 | FaultReport | fault_report |
| 管理用户与权限 | FR-13 | AppUser | app_user |

## 7 建模取舍

**没有画状态图与活动图。** 课程只要求三张，多画不加分，反而分散篇幅。车辆状态机（空闲—运行—维护）用一段文字在报告里说明即可。

**没有画组件图与部署图。** 部署结构在 Docker Compose 那一节用一张目录树加两行命令说清，比画图省事。

**类图的属性写类型不写可见性细节。** 只有 `+` 与 `-` 两级，包级私有在这个规模没有必要。

## 8 生成方式

三份 `.puml` 源文件在 `docs/` 下，改动后用项目内的 PlantUML 重新导出：

```
java -jar tools\plantuml.jar -charset UTF-8 -tpng docs\*.puml -o img
python scripts\pad_images.py
```

导出会自动裁边，第二步补白边是为了放进 Word 时不被边框压住。

## 9 中英命名对照

图面全部使用中文，代码使用英文原名，两者靠这张表桥接。写报告时正文用中文名，贴代码时用英文名，评审追问时能一一对上。

| 图中类名 | 代码类名 | 职责 |
|---|---|---|
| 调度服务 | DispatchService | 用例层入口，触发窗口、执行方案、拉对比 |
| 站点 | Station | 虚拟站点与容量 |
| 站点小时状态 | StationStatus | 小时级到达、出发、库存估计 |
| 骑行订单 | RideOrder | 清洗后的行程 |
| 故障报修 | FaultReport | 车辆与站点故障 |
| 调度方案 | DispatchPlan | 一次调度的头信息 |
| 调度任务 | DispatchTask | 方案展开后的逐站装卸 |
| 仓库 | Depot | 调度车停放与备车 |
| 调度车辆 | Vehicle | 载重约束与当前载量 |
| 调度智能体 | DispatchAgent | 四段闭环的编排者 |
| 感知器 | Perception | 组装感知快照 |
| 感知快照 | PerceptionSnapshot | 一次感知的输入集合 |
| 规划器 | Planner | 抽象策略基类 |
| 遗传规划器 | GeneticPlanner | 正式求解 |
| 贪心规划器 | GreedyPlanner | 降级求解 |
| 需求预测器 | DemandPredictor | 预测接口 |
| 均值基线预测器 | BaselinePredictor | 同星期同时段均值 |
| 梯度提升预测器 | GbdtPredictor | 对照模型 |
| 路径方案 | PathSolution | 决策输出 |
| 停靠点 | Stop | 方案中的一次装卸 |
| 执行器 | Executor | 落库与库存回写 |
| 调度仿真器 | DispatchSimulator | 回算缺车与满站时长 |
| 指标集合 | MetricBundle | 三项指标与相对提升 |
| 智能体运行记录 | AgentRun | 四段闭环留痕 |
| 运行记录仓储 | AgentRunRepository | 追加式写入 |

类型标注同样做了汉化，对应关系是：文本对应 `str`、整数对应 `int`、浮点对应 `float`、布尔对应 `bool`、日期对应 `date`、日期时间对应 `datetime`、列表对应 `list`、映射对应 `dict`。

如果评审要求图与代码完全同名，把 `.puml` 里的中文引号对删掉即可，别名 `as Station` 已经保留，改动只影响显示名，不影响结构。