#!/usr/bin/env python3
"""deai 必读件路由器（B 形态：只输出必读清单，不替模型猜域、不复制规则正文）。

用法：
  python3 route.py --use 交办
  python3 route.py --use 附件 --note "返修28题某题"
  python3 route.py --list

规则正文只改原技能文件；路由映射只维护 route.json 一份。每次调用追加一条装载记录
（用途、命中路由、源文件及内容哈希），区分「计划读什么」和实际执行时装了什么由执行者
在交付物中自行声明，本脚本只保证计划侧留痕。
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import sys

BASE = pathlib.Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--use', help='交付用途：交办/附件/评分标准/查值件/按序操作件/评审件/语域参照')
    ap.add_argument('--note', default='', help='本轮备注（题号或任务名）')
    ap.add_argument('--list', action='store_true', help='列全部路由')
    args = ap.parse_args()

    table = json.loads((BASE / 'route.json').read_text(encoding='utf-8'))
    routes = table['routes']

    if args.list:
        for name, r in routes.items():
            print(f"{name}：{r['适用']} → {'、'.join(r['files'])}")
        return

    if not args.use:
        print(table['通用兜底']['提示'])
        print('可选用途：' + '、'.join(routes))
        sys.exit(2)

    if args.use not in routes:
        print(f'未知用途「{args.use}」。{table["通用兜底"]["提示"]}')
        print('可选用途：' + '、'.join(routes))
        sys.exit(2)

    r = routes[args.use]
    if r.get('前置'):
        print(f'前置核对：{r["前置"]}')

    print(f'交付用途：{args.use}（{r["适用"]}）')
    print('必读件（按序）：')
    entries = []
    for rel in r['files']:
        p = BASE / rel
        digest = hashlib.sha256(p.read_bytes()).hexdigest()[:12] if p.exists() else '缺失'
        print(f'  {rel}  {digest}')
        entries.append({'file': rel, 'sha256_12': digest})

    ledger = BASE / table['装载记录']
    ledger.parent.mkdir(exist_ok=True)
    rec = {
        'at': datetime.datetime.now().isoformat(timespec='seconds'),
        'use': args.use,
        'note': args.note,
        'route_files': entries,
    }
    with ledger.open('a', encoding='utf-8') as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + '\n')


if __name__ == '__main__':
    main()
