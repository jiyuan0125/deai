#!/usr/bin/env python3
"""判分器判分器 — 经 EdgeOne Makers 网关调用 zhuque-text

用法:
  python3 zhuque_score.py <file1> [file2 ...]   # 逐个文件判分
  cat file | python3 zhuque_score.py -          # 从 stdin 读单篇
  python3 zhuque_score.py <file> --json         # 原始 JSON

输出: 每篇的 AI 占比、疑似占比、整体置信度、额度扣减、逐段标注。
Key 从 ~/.config/zhuque/key 读取（600 权限），勿提交进仓库。
"""

import json
import os
import sys
import urllib.request

ENDPOINT = "https://ai-gateway.edgeone.link/v1/providers/zhuque-text/classify"
KEY_PATH = os.path.expanduser("~/.config/zhuque/key")
LABEL_NAME = {"0": "人工", "1": "AI", "2": "疑似AI"}


def score_text(text: str) -> dict:
    key = os.environ.get("ZHUQUE_KEY") or open(KEY_PATH, encoding="utf-8").read().strip()
    body = json.dumps({"text": text, "is_merge": False}).encode("utf-8")
    req = urllib.request.Request(
        ENDPOINT,
        data=body,
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def report(name: str, d: dict) -> str:
    ratio = d.get("labels_ratio", {})
    ai = ratio.get("1", 0)
    susp = ratio.get("2", 0)
    human = ratio.get("0", 0)
    conf = d.get("softmax_confidence")
    lines = [f"[{name}] AI {ai:.0%} / 疑似 {susp:.0%} / 人工 {human:.0%} | 置信度 {conf}"]
    quota = d.get("makers_models_usage", {}).get("total_tokens")
    if quota is not None:
        lines.append(f"    额度扣减 {quota} token")
    for seg in d.get("segment_labels", []):
        lab = LABEL_NAME.get(str(seg.get("label")), str(seg.get("label")))
        pos = seg.get("position", ["", ""])
        mark = " ◄" if str(seg.get("label")) != "0" else ""
        snippet = seg.get("text", "")[:24]
        lines.append(f"    段{seg.get('order')} [{lab}] conf={seg.get('conf')} @{pos[0]}-{pos[1]} 「{snippet}…」{mark}")
    return "\n".join(lines)


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv
    if not args:
        print(__doc__)
        sys.exit(1)
    for name in args:
        if name == "-":
            text = sys.stdin.read()
            label = "stdin"
        else:
            p = os.path.expanduser(name)
            text = open(p, encoding="utf-8").read()
            label = os.path.basename(p)
        d = score_text(text)
        if as_json:
            print(json.dumps({"file": label, "result": d}, ensure_ascii=False, indent=2))
        else:
            print(report(label, d))


if __name__ == "__main__":
    main()
