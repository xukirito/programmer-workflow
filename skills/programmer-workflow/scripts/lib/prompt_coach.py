"""Deterministic long-prompt checks. No model call and no prompt persistence."""
from __future__ import annotations

import re
from typing import Any

SIGNALS = {
    "goal": ("目标", "修改", "实现", "修复", "优化", "分析", "设计", "生成", "增加", "删除", "解释", "goal", "implement", "fix", "change", "create", "explain"),
    "context": ("背景", "当前", "现有", "工程", "项目", "代码", "仓库", "附件", "context", "current", "existing", "repository"),
    "scope": ("范围", "只改", "仅", "不要", "不得", "非目标", "scope", "only", "out of scope", "must not"),
    "constraints": ("约束", "限制", "必须", "保持", "不能", "质量", "前提", "constraint", "must", "preserve", "avoid"),
    "acceptance": ("验收", "测试", "验证", "通过", "完成标准", "预期", "acceptance", "test", "verify", "done when"),
    "output": ("输出", "格式", "交付", "计划书", "回复", "output", "format", "deliver", "return"),
}
LABELS = {
    "goal": "用一句话说明要改变什么以及期望结果",
    "context": "补充相关工程/模块/文件和当前行为",
    "scope": "限定修改范围与非目标，避免无关改动",
    "constraints": "列出必须保持的兼容性、质量或安全约束",
    "acceptance": "给出可检查的验收条件或测试方式",
    "output": "说明期望交付物或输出格式",
}


def _has(text: str, tokens: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(token.lower() in lowered for token in tokens)


def _structured(text: str) -> bool:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    structured = sum(bool(re.match(r"(?:[-*+]|\d+[.)、]|#{1,6}\s|[^：:]{1,20}[：:])", line)) for line in lines)
    return len(lines) >= 3 and structured >= 2


def _mostly_code_or_log(text: str) -> bool:
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return False
    markers = sum(
        bool(re.match(r"(?:\s*[{}<>()\[\],;]|\s*(?:at |Traceback|Error[: ]|Exception|import |from |#include|function |const |let |var |def |class |public |private ))", line))
        for line in lines
    )
    return markers / len(lines) > 0.55


def inspect_prompt(text: Any, threshold: int = 1000) -> dict[str, Any]:
    prompt = str(text or "")
    stripped = prompt.strip()
    base = {"triggered": False, "suggestions": [], "signals": [], "prompt_stored": False}
    if not stripped or stripped.startswith("/") or "按原文继续" in stripped:
        return base
    if len(prompt) < threshold or _mostly_code_or_log(prompt):
        return base
    signals = [name for name, tokens in SIGNALS.items() if _has(prompt, tokens)]
    if "goal" in signals and len(signals) >= 4 and (_structured(prompt) or len(signals) >= 5):
        return {**base, "signals": signals}
    priority = ("goal", "context", "scope", "constraints", "acceptance", "output")
    missing = [name for name in priority if name not in signals]
    if not _structured(prompt) and "output" not in missing:
        missing.append("output")
    suggestions = [LABELS[name] for name in missing[:3]]
    if not suggestions:
        return {**base, "signals": signals}
    return {"triggered": True, "suggestions": suggestions, "signals": signals, "prompt_stored": False}


def additional_context(result: dict[str, Any]) -> str:
    if not result.get("triggered"):
        return ""
    suggestions = "\n".join(f"- {item}" for item in result["suggestions"])
    return (
        "PROGRAMMER WORKFLOW · PROMPT COACH\n"
        "The local deterministic checker found missing request elements. Do not execute the original task yet. "
        "In the user's language, briefly present only the suggestions below, then ask the user to revise the request or reply '按原文继续'. "
        "Do not rewrite the prompt yourself and do not claim the user's writing is bad merely because it is long.\n"
        f"{suggestions}"
    )
