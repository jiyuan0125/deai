#!/usr/bin/env python3
"""deai check — 扫描文本中的 AI 写作痕迹

用法:
  python3 check.py <file>
  python3 check.py <file> --format json
  cat text.md | python3 check.py -
"""

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path


# ===== 空泛词 =====
EMPTY_WORDS = [
    "没什么问题", "没什么大毛病", "还行", "不错", "可以了", "没什么缺口",
    "控制得不错", "做得够", "做得不错", "挺好的", "没什么好说的",
    "没什么好额外说的", "没什么大问题", "整体来说", "总体来说", "总的来说",
    "值得肯定", "值得一提", "没出什么状况",
]

# ===== AI 语气词 =====
AI_WORDS = [
    "接住", "守住", "兜住", "吃透", "到位", "站得住", "撑到",
    "无可挑剔", "严谨", "自洽", "精准", "干净利落", "职责分离",
    "针对性很强", "信息密度高", "表现很稳", "松懈", "扎实",
    "稳健", "干净", "稳妥", "此外", "至关重要", "深入探讨",
    "彰显", "奠定基础", "令人叹为观止", "充满活力",
]

# ===== 身份代称 =====
PRONOUNS = [
    "调用方", "观察者", "评测者", "接收方", "审查者",
]

# ===== 通用 AI 总结腔 =====
GENERIC_CONCLUSIONS = [
    "约束遵守这件事", "整体信息量", "不会引入不可控",
    "三个约束全部满足", "没有为了实现功能而越过",
    "能管住手不乱碰", "增量修改不是推翻重来",
    "这一块不够齐整",
]

# ===== AI 高频词（维基百科） =====
AI高频词 = [
    "此外", "与……保持一致", "至关重要", "强调", "持久的",
    "增强", "培养", "获得", "相互作用", "格局",
    "关键性的", "展示", "织锦", "证明", "宝贵的", "充满活力的",
    "赋能", "抓手", "深耕", "颗粒度", "底层逻辑", "重塑",
    "助力", "擘画", "绘就", "保驾护航", "行稳致远", "提质增效",
]

# ===== 段尾金句（弱信号，聚类才拦截） =====
GOLDEN_SUFFIX = [
    "这就是", "归根结底", "归根到底", "说到底",
]

# ===== 无人称对线（弱信号） =====
NO_OPONENT = [
    "不可否认", "诚然", "有人可能会说", "或许有人认为", "毋庸置疑",
]

# ===== 聊天残留 =====
CHAT_RESIDUE = [
    "好的，以下是", "以下是总结", "希望对您有帮助", "希望对你有帮助",
    "如果需要可以进一步", "我可以继续深入", "如果还有其他需要",
]

# ===== 悬空被动 =====
FLOATING_PASSIVE = [
    "对其进行了", "得到了提升", "得到了优化", "得到了改进",
    "实现了提升", "进行了重构", "进行了优化", "进行了调整",
]

# ===== 禁止标点 =====
FORBIDDEN_PUNCT = ["；", "、", "——", "（", "）", "："]

# ===== 代码标识符模式 =====
CODE_ID_PATTERNS = [
    (r'\w+\.go\b', 'Go文件名'),
    (r'\bgo\.(mod|sum)\b', 'Go配置文件'),
    (r'\bgo\s+(build|test|vet)\b', 'Go命令'),
    (r'\bprovider层\b|\bstore层\b', '架构专名'),
    (r'\bparser\b|\bprovider\b|\bquerier\b', '代码模块名'),
    (r'\b(NO TRANSACTION)\b', 'SQL标记'),
]

# ===== 过程描述 =====
PROCESS_PATTERNS = [
    "模型还自己", "模型还回头", "模型把改动撤",
    "模型过了格式检查", "模型读了", "模型看了",
    "模型跑了", "模型补了",
]


def check_text(text: str) -> list[dict]:
    """扫描文本，返回问题列表"""
    issues = []

    # 空泛词
    for w in EMPTY_WORDS:
        count = text.count(w)
        if count:
            idx = text.find(w)
            context = text[max(0, idx-10):idx+len(w)+10]
            issues.append({"type": "空泛词", "word": w, "count": count, "context": context})

    # AI 语气词
    for w in AI_WORDS:
        count = text.count(w)
        if count:
            idx = text.find(w)
            context = text[max(0, idx-10):idx+len(w)+10]
            issues.append({"type": "AI语气", "word": w, "count": count, "context": context})

    # 身份代称
    for w in PRONOUNS:
        if w in text:
            idx = text.find(w)
            context = text[max(0, idx-10):idx+len(w)+10]
            issues.append({"type": "身份代称", "word": w, "count": 1, "context": context})

    # 通用总结腔
    for w in GENERIC_CONCLUSIONS:
        if w in text:
            idx = text.find(w)
            context = text[max(0, idx-10):idx+len(w)+10]
            issues.append({"type": "通用总结腔", "word": w, "count": 1, "context": context})

    # 禁止标点
    for p in FORBIDDEN_PUNCT:
        count = text.count(p)
        if count:
            idx = text.find(p)
            context = text[max(0, idx-10):idx+10]
            issues.append({"type": "禁止标点", "word": p, "count": count, "context": context})

    # 代码标识符
    for pattern, name in CODE_ID_PATTERNS:
        matches = re.findall(pattern, text)
        if matches:
            issues.append({"type": "代码标识符", "word": f"{name}: {matches[:3]}", "count": len(matches), "context": ""})

    # 过程描述
    for w in PROCESS_PATTERNS:
        if w in text:
            idx = text.find(w)
            context = text[max(0, idx-10):idx+len(w)+10]
            issues.append({"type": "过程描述", "word": w, "count": 1, "context": context})

    # 重复句
    sents = [s.strip() for s in text.replace("，", "。").split("。") if len(s.strip()) > 8]
    dups = [k for k, v in Counter(sents).items() if v > 1]
    for d in dups:
        issues.append({"type": "重复句", "word": d[:30], "count": 2, "context": d})

    # 给分表述
    score_patterns = re.findall(r'[给算停在]\s*\d\s*分', text)
    if score_patterns:
        issues.append({"type": "给分表述", "word": str(score_patterns), "count": len(score_patterns), "context": ""})

    # 满分结尾
    if "满分" in text[-15:]:
        issues.append({"type": "满分结尾", "word": "满分", "count": 1, "context": text[-20:]})

    # 中英文间距
    spaces = re.findall(r'[a-zA-Z0-9_)]\s+[\u4e00-\u9fff]|[\u4e00-\u9fff]\s+[a-zA-Z0-9_(]', text)
    if spaces:
        issues.append({"type": "中英文间距", "word": "", "count": len(spaces), "context": ""})

    # 段尾金句（弱信号）
    for w in GOLDEN_SUFFIX:
        if w in text:
            idx = text.find(w)
            issues.append({"type": "段尾金句", "word": w, "count": 1, "context": text[max(0, idx-10):idx+15]})

    # 无人称对线（弱信号）
    for w in NO_OPONENT:
        if w in text:
            idx = text.find(w)
            issues.append({"type": "无人称对线", "word": w, "count": 1, "context": text[max(0, idx-10):idx+15]})

    # 聊天残留
    for w in CHAT_RESIDUE:
        if w in text:
            idx = text.find(w)
            issues.append({"type": "聊天残留", "word": w, "count": 1, "context": text[max(0, idx-5):idx+18]})

    # 悬空被动
    for w in FLOATING_PASSIVE:
        if w in text:
            idx = text.find(w)
            issues.append({"type": "悬空被动", "word": w, "count": 1, "context": text[max(0, idx-10):idx+15]})

    return issues


def format_report(issues: list[dict], source: str = "") -> str:
    """格式化报告"""
    if not issues:
        return f"✓ {source or '文本'} 未检测到 AI 痕迹" if source else "✓ 未检测到 AI 痕迹"

    lines = [f"⚠️ 检测到 {len(issues)} 类 AI 痕迹:\n"]
    by_type = {}
    for iss in issues:
        t = iss["type"]
        if t not in by_type:
            by_type[t] = []
        by_type[t].append(iss)

    for t, items in by_type.items():
        lines.append(f"  [{t}]")
        for item in items:
            ctx = f" ← …{item['context']}…" if item.get("context") else ""
            lines.append(f"    {item['word']} ({item['count']}处){ctx}")
        lines.append("")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="deai check — 扫描 AI 写作痕迹")
    parser.add_argument("file", help="要检查的文件路径（- 表示 stdin）")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="输出格式")
    args = parser.parse_args()

    if args.file == "-":
        text = sys.stdin.read()
        source = "stdin"
    else:
        path = Path(args.file)
        if not path.exists():
            print(f"文件不存在: {path}", file=sys.stderr)
            sys.exit(1)
        text = path.read_text(encoding="utf-8")
        source = str(path)

    issues = check_text(text)

    if args.format == "json":
        print(json.dumps({"source": source, "issues": issues, "total": len(issues)}, ensure_ascii=False, indent=2))
    else:
        print(format_report(issues, source))


if __name__ == "__main__":
    main()
