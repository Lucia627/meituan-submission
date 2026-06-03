# 提交说明

## 推荐演示入口

```bash
python auto_demo.py
```

该脚本无需人工输入，会自动演示：
- 家庭场景：孩子 5 岁、健康饮食、A/B/C 规划、选择方案、预订、发送给家人。
- 朋友场景：4 人聚会、距离约束、完整「玩 -> 吃 -> 后续」闭环。
- 异常场景：用户指定满座餐厅后，Agent 自动 fallback 到可预订备选。

## 交互式 Demo

```bash
python demo.py
```

支持自然语言输入、多方案选择、确认执行、调整反馈和发送联系人。

## 设计文档

设计文档位于：

```text
docs/design_doc.md
```

## 验证方式

项目使用 Python 标准库，无需安装第三方依赖。可运行：

```bash
# 快速冒烟测试
python test_run.py

# 回归测试（阻塞性问题）
python tests/test_blocker_regressions.py

# 去重测试
python tests/test_dedup.py

# 路线优化测试
python tests/test_route_optimization.py

# 可行性自动修复测试
python tests/test_feasibility_autofix.py

# 多轮记忆测试
python tests/test_multiturn_memory.py

# 人数解析测试
python tests/test_people_count.py
python tests/test_people_count_massive.py

# 其他测试
python tests/test_clarification.py
python tests/test_stage_titles.py
```
