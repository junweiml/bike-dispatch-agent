# Docker Compose 实测记录

- 实测日期：2026-12-15
- 宿主机：Windows 11 家庭中文版 23H2，Intel i7-13700H
- Docker Desktop：4.102.0
- Docker Engine：29.10.1（linux/amd64）
- Docker Compose：v5.8.1
- 项目目录：`D:\软件工程大作业-共享单车调度`

## 构建与启动

执行命令：

```powershell
docker compose -p bike-dispatch -f docker-compose.yml up --build -d
```

结果：

- 镜像 `bike-dispatch-bike-api:latest` 构建成功
- 容器 `bike-dispatch` 启动成功
- 端口映射 `0.0.0.0:8000->8000/tcp`
- 容器状态 `Up (healthy)`

## 健康检查

访问 `http://127.0.0.1:8000/api/health` 返回：

```json
{"status":"ok","service":"共享单车智能调度系统"}
```

## 业务闭环验证

1. 载入 `2016-08-17` 晚高峰快照：20 个站点、8 个缺车、3 个满站、111 辆车、273 个桩位。
2. 调用智能体调度：方案 #36，GA，停靠 11 站，搬运 28 台，出库装载 16 台，失衡 11→0，改善率 100%，生成 11 条任务。
3. 调度后状态：0 缺车、0 满站、125 辆车。

## 容器内测试

执行：

```powershell
docker exec bike-dispatch pytest -q
```

结果：`7 passed in 0.43s`。

## 结论

可执行文件项已从“配置已提供、未实测”升级为“Docker Compose 实际构建并运行通过”。答辩时可展示 Docker Desktop 的 `bike-dispatch` 容器状态，或本记录与健康检查截图。