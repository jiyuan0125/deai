#!/usr/bin/env python3
"""deai check — 扫描文本中的 AI 写作痕迹

用法:
  python3 check.py <file>
  python3 check.py <file> --format json
  cat text.md | python3 check.py -

通用词表与标点镜像 SKILL.md。代码标识符和过程规则见
references/technical-writing.md，题面汉字年码见 references/task-construction.md。
本脚本固定扫描，不读取参考文件，不按文体切换规则。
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

# ===== 动词自然度提示（弱信号，命中人工复核） =====
# 审核单位是动词短语，机器只覆盖文言可能补语子类（V得动、V不住一类）；
# 紧缩式短语（全给出、全列出，单字副词压双字动词）机器查不了，靠出声读。
# 刻意不收 找、查、开、做、用、写、看、说 等常用动词，它们的可能补语是日常用法。
POTENTIAL_VERBS = [
    "翻", "兜", "扛", "顶", "撑", "啃", "拽", "撬", "盘", "掂",
    "抖", "晃", "闯", "游", "爬", "咬", "熬",
]
POTENTIAL_COMPLEMENTS = [
    "得动", "不动", "得出", "不出", "得来", "不来",
    "得起", "不起", "得住", "不住", "得了", "不了", "得上", "不上",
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

# ===== 宏大开场 =====
GRAND_OPENING = [
    "在当今", "众所周知", "自古以来", "科技日新月异", "信息爆炸的时代",
    "蓬勃发展的浪潮", "当我们谈论", "日新月异的今天", "自从人类文明诞生",
]

# ===== 强调虚壳 =====
EMPH_SHELL = [
    "值得注意的是", "不得不说", "毫无疑问", "不容忽视", "我们必须认识到",
    "需要明白的是", "需要指出的是", "必须承认", "客观来讲", "客观地说",
    "让我们正视", "坦白说", "毋庸置疑",
]

# ===== 互联网黑话（弱信号） =====
BUZZWORDS = [
    "打通", "跑通", "沉淀", "复盘", "拉齐", "拉通", "闭环", "引爆",
    "撬动", "加持", "加码", "心智", "链路", "漏斗", "增长飞轮",
    "第一性原理", "认知差", "生态位", "护城河", "破圈", "出圈",
    "入局", "破局", "躺平", "风口", "赛道", "痛点", "爽点", "痒点",
]

# ===== 鸡汤收尾 =====
CHICKEN_SOUP = [
    "未来可期", "道阻且长", "行而不辍", "不负韶华", "心之所向",
    "素履以往", "山高水长", "来日方长", "向阳而生", "奔赴山海",
    "共创美好", "携手前行", "你值得拥有", "永远在路上", "致敬每一位",
]

# ===== 假亲切称呼 =====
FAKE_FRIENDLY = [
    "家人们", "宝子们", "宝宝们", "各位看官", "各位老铁",
    "小伙伴们", "亲爱的读者", "亲爱的朋友", "你我皆是",
]

# ===== 高频 AI 成语 =====
AI_IDIOMS = [
    "博大精深", "源远流长", "生机勃勃", "欣欣向荣", "蓬勃发展",
    "日新月异", "与时俱进", "推陈出新", "独树一帜", "独具匠心",
    "砥砺前行", "攻坚克难", "风雨同舟", "笃行不怠", "勇立潮头",
]

# ===== 用烂的比喻 =====
DEAD_METAPHORS = [
    "双刃剑", "一座桥梁", "的桥梁", "的灯塔", "的基石", "的催化剂",
    "一面镜子", "不是百米冲刺", "的密码", "的钥匙", "的天花板",
]

# ===== 名词化动词搭子 =====
NOMINALIZATION = [
    "进行优化", "进行改进", "进行分析", "进行调整", "进行排查",
    "实现增长", "实现突破", "实现转型", "采取措施", "加以改进",
    "加以解决", "起到作用", "起到一定的推动", "发挥作用",
]

# ===== 八股连接词 =====
# "最后"带逗号入表：连接词用法自带逗号，裸"最后"会误杀"最后期限"
CONNECTIVES = [
    "综上所述", "总而言之", "由此可见", "不难看出", "显而易见",
    "与此同时", "不仅如此", "更重要的是", "在此基础上", "基于此",
    "概括而言", "首先", "其次", "再者", "最后，",
]

# ===== 元评论（自我指涉） =====
META_COMMENT = [
    "让我们来", "接下来我将", "接下来我们将", "在本文中", "本文将",
    "下面我们来看", "下面分几点", "言归正传", "我会先讲",
]

# ===== 价值判断饱和词 =====
VALUE_WORDS = [
    "不可或缺", "影响深远", "意义重大", "举足轻重", "画龙点睛",
    "锦上添花", "焕然一新", "无可挑剔", "质的飞跃", "翻天覆地",
    "显著提升", "显著提高", "显著下降", "大幅提升",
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

# 题面的汉字年码提示，平台禁用时须修，不按判分器读数豁免
CN_DIGITS = "零一二三四五六七八九"


def find_year_codes(text: str) -> list[str]:
    hits = []
    i = text.find("二〇")
    while i != -1:
        j = i + 2
        n = 0
        while j < len(text) and n < 2 and text[j] in CN_DIGITS:
            j += 1
            n += 1
        if n >= 1 and j < len(text) and text[j] == "年":
            hits.append(text[i:j + 1])
        i = text.find("二〇", j)
    return hits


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

    # 动词自然度（弱信号：物理化动词加可能补语，提示复核，不自动判红）
    verb_hits = []
    for v in POTENTIAL_VERBS:
        for c in POTENTIAL_COMPLEMENTS:
            w = v + c
            n = text.count(w)
            if n:
                verb_hits.append(w)
    if verb_hits:
        issues.append({"type": "动词自然度", "word": "、".join(verb_hits),
                       "count": len(verb_hits), "context": ""})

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

    # 汉字年码，独立于外部判分
    for yh in find_year_codes(text):
        idx = text.find(yh)
        issues.append({"type": "汉字年码", "word": yh, "count": 1, "context": text[max(0, idx-10):idx+15]})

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
    spaces = re.findall(r'[a-zA-Z0-9_)][ \t]+[\u4e00-\u9fff]|[\u4e00-\u9fff][ \t]+[a-zA-Z0-9_(]', text)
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

    # 宏大开场
    for w in GRAND_OPENING:
        if w in text[:200]:
            issues.append({"type": "宏大开场", "word": w, "count": 1, "context": text[max(0, text.find(w)-5):text.find(w)+20]})

    # 强调虚壳
    for w in EMPH_SHELL:
        if w in text:
            idx = text.find(w)
            issues.append({"type": "强调虚壳", "word": w, "count": 1, "context": text[max(0, idx-5):idx+18]})

    # 互联网黑话（弱信号）
    for w in BUZZWORDS:
        count = text.count(w)
        if count:
            idx = text.find(w)
            issues.append({"type": "互联网黑话", "word": w, "count": count, "context": text[max(0, idx-10):idx+12]})

    # 鸡汤收尾
    for w in CHICKEN_SOUP:
        if w in text:
            idx = text.find(w)
            issues.append({"type": "鸡汤收尾", "word": w, "count": 1, "context": text[max(0, idx-10):idx+12]})

    # 假亲切称呼
    for w in FAKE_FRIENDLY:
        if w in text:
            idx = text.find(w)
            issues.append({"type": "假亲切称呼", "word": w, "count": 1, "context": text[max(0, idx-5):idx+12]})

    # 高频 AI 成语
    idiom_hits = [w for w in AI_IDIOMS if w in text]
    if len(idiom_hits) >= 2:
        issues.append({"type": "成语堆砌", "word": " ".join(idiom_hits), "count": len(idiom_hits), "context": "同类成语>=2 才报"})

    # 用烂的比喻
    for w in DEAD_METAPHORS:
        if w in text:
            idx = text.find(w)
            issues.append({"type": "烂比喻", "word": w, "count": 1, "context": text[max(0, idx-12):idx+12]})

    # 名词化动词搭子
    for w in NOMINALIZATION:
        if w in text:
            idx = text.find(w)
            issues.append({"type": "名词化搭子", "word": w, "count": 1, "context": text[max(0, idx-8):idx+15]})

    # 八股连接词
    for w in CONNECTIVES:
        count = text.count(w)
        if count:
            idx = text.find(w)
            issues.append({"type": "八股连接词", "word": w, "count": count, "context": text[max(0, idx-8):idx+12]})

    # 元评论
    for w in META_COMMENT:
        if w in text:
            idx = text.find(w)
            issues.append({"type": "元评论", "word": w, "count": 1, "context": text[max(0, idx-5):idx+15]})

    # 价值判断饱和词
    for w in VALUE_WORDS:
        if w in text:
            idx = text.find(w)
            issues.append({"type": "价值饱和词", "word": w, "count": 1, "context": text[max(0, idx-10):idx+12]})

    # AI 高频词（弱信号）
    for w in AI高频词:
        count = text.count(w)
        if count:
            idx = text.find(w)
            issues.append({"type": "AI高频词", "word": w, "count": count, "context": text[max(0, idx-10):idx+12]})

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
