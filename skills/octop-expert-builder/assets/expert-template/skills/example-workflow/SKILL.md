---
name: example-workflow
description: Replace this with the concrete workflow this skill performs and the user requests that should trigger it.
---

# <工作流名称>

用这个技能完成 <具体工作流>。把 `<...>` 替换成真实步骤、命令和验收标准。

## 何时使用

- 用户要求 <触发场景一>。
- 用户要求 <触发场景二>。

## 输入

| 输入 | 是否必需 | 说明 |
|---|---|---|
| `<INPUT_ONE>` | 是 | <说明> |
| `<INPUT_TWO>` | 否 | <说明> |

## 步骤

1. **检查输入**：确认必需材料齐全；缺失时先询问。
2. **执行**：按顺序运行或完成：

   ```bash
   <COMMAND_PLACEHOLDER>
   ```

3. **验证**：确认 <可观察的成功标志>。
4. **交付**：按 <格式> 输出结果，并列出假设和待确认项。

## 失败处理

- 如果 <常见失败一>：检查 <检查命令>，然后 <修复方式>。
- 如果 <常见失败二>：停止并报告 <关键信息>，不要盲目重试。

## 参考资料

把长文档、模板和脚本放在本技能目录的 `references/` 和 `scripts/` 下，并在这里链接它们。
