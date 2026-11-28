# 停墨 · 铜管号码打印防重审稿

桥舟暖通配件厂的 10 人压印小组使用 A、B 两台机台共用预编号纸卷，按班次向包装仓移交流水号。原先在领用表手写号段，最后拿扫样截图同机台对账。换工位容易重复用号，低对比度或缺笔需要逐张找，未用号码与作废刻印都装在回收袋。停墨把分段领用、槽位留号、现场人工复判和封存单串到同一号卷台账。

## 半天剧本

1. 08:40　点验 301–318 的 `R-2608` 尾号卷。301 关联已合格的铜弯头 B03。
2. 08:47　A 工位领取 305–306。B 工位再次尝试领取 306–307，全段被挡回，307 仍可领。
3. 09:15　补录铜弯头 T36 的 305 号扫样 MP-305。未使用的 306 保持已领状态。
4. 09:20　重新拟合历史样张，复核 MP-305 的分数后以人工依据判为留号。
5. 10:10　主值复核高风险 MP-304。任何时点都不能将合格留号并回备用卷。
6. 10:30　回收未打样的 306，记在 `CL-FREE` 并使编号可再次领用。
7. 10:45　将隔离编号 303 封废，留存旧样签与交接备注。它此后不能发放。

| 角色 | 专用权限 | 演示账号 |
|---|---|---|
| viewer | 只读查询四页 | viewer@demo.test |
| operator | 领取、扫样、普通复判、释放、封废和计算模型 | operator@demo.test |
| admin | 普通工位权限和接受风险 ≥0.70 的留号复核 | admin@demo.test |

三账号密码均为 `Demo2026!`。释放与封废按号段原子执行。任何已用编号保留其历史，只有没有扫样的正确工位领用号可回收。

## 启动和开发

```sh
cp .env.example .env
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
```

前端 <http://127.0.0.1:18349>，API 文档 <http://127.0.0.1:19349/docs>，数据库映射本机 17849。原生 HTML/CSS/JS 由 Nginx 服务。FastAPI 和 Python worker 使用 Python 3.11；MySQL 8.0 保存结构化记录，Redis 7 保存队列。端口分别见 `FRONTEND_PORT`、`BACKEND_PORT`、`DB_PORT`。更换演示环境配置可参考 `.env.example` 的 `DB_PASSWORD`、`JWT_SECRET`、`DEMO_PASSWORD`、`SEED_DEMO`。开发改动后分别执行 `docker compose up -d --build frontend` 或 `docker compose up -d --build backend worker`。

`backend/migrations/30_press.sql` 定义硬约束；`backend/pressrun` 依照号卷领用、样签、算法与交接拆分。 `frontend/pages/` 下是号段格、印记核验、混淆样张和封存交接。打印机、号码状态、判读、封存方式分别在 `backend/pressrun/enums.py`、`frontend/press-codes.js` 与迁移 SQL 定义；角色和任务状态在 `backend/infra/roles.py`、`frontend/session.js`、`frontend/http.js` 定义。

## 模型

基准留样及已完结样签作为有标签训练数据，待判样签只参与推理。固定种子 37，四分之一分层留出。仅用训练分区计算五种数值特征的互信息，保留前三项，随后训练 70 棵深度 2 的梯度提升树。输出留出 ROC AUC、混淆矩阵（阈值 0.50）、特征得分、输入签名和待判分数。小于 30 条或任一类不足 8 条时拒绝训练。高分只增加人工复核权限（0.70），不自动定性。演示训练使用可重复生成的样签及实物工作流模拟，分数尚未经过现场样张验证。

MIT License.
