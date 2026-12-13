"""Emit the original dual-128K benchmark prompts and expected answers as JSON.

This program builds fixtures only. It does not contact Strata or execute model output.
"""
import argparse
import json

stamp='DB128-20261213'

names=['北港','松园','白塔','长桥','东岸','梧桐','洛川','杉林','桃源','南岭','江湾','玉泉']

def values(case):
 pairs=[(n,((i+7)*17+case*29)%180+20,((i+1)*7+case*11)%17+2) for i,n in enumerate(names)]
 return pairs,[dict(name=n,received=a,duplicates=b,net=a-b) for n,a,b in pairs]

def follow_expected(rows):
 return sorted([dict(name=x['name'],net=x['net']) for x in rows],key=lambda x:(-x['net'],x['name']))[:5]

questions=['什么时候交接？','在哪里登记？','谁负责核对？','找不到编号怎么办？']

answers=['每日十六点。','在服务台登记。','由当班管理员核对。','请记录差错并通知管理员。']

def code_num(j,case):return f'K{(j*173+31*case)%9973:04d}'

def context_fixture(n,case):
 rows=[f'记录{j:04d}：组别{(j+case)%17:02d}，确认码 {code_num(j,case)}，数量{(j*13+case)%491+8}，状态'+['已签收','待复核','需补录','未送达'][(j+case)%4] for j in range(1,n+1)]
 positions=[12,n//2,n-8]; want={k:code_num(j,case) for k,j in zip(('early','middle','late'),positions)}
 for j in positions:assert sum(s.startswith(f'记录{j:04d}：') for s in rows)==1
 return '\n'.join(rows),positions,want

pycases=[([],0),([('b',2),('a',2),('b',4)],2),([('z',-2),('a',0),('b',3)],0),([('z',5),('g',2),('b',2),('z',-4)],2),([('B',-7),('z',1)],-8)]

def pyref(a,b):
 d={}
 for name,n in a:d[name]=d.get(name,0)+n
 return sorted([(k,v) for k,v in d.items() if v>=b],key=lambda x:(-x[1],x[0]))


def exact(expected):
    return {"rule": "exact JSON", "expected": expected}


py_check = {
    "rule": "five deterministic Python test cases, single solve function in the allowed Python subset",
    "cases": [{"rows": rows, "minimum": n, "expected": pyref(rows, n)} for rows, n in pycases],
    "allowed_calls": ["sorted", "list", "dict", "tuple"],
    "allowed_methods": ["get", "items", "sort", "append"],
}
story_ok = {
    "rule": "expected title and ending; 350–800 Han characters in body; named elements and Chinese dialogue marks",
    "title": "标题：遗失的蓝盒",
    "ending": "（完）",
    "characters": [350, 800],
    "required_body_literals": ["周宁", "林舟", "蓝盒", "修理铺", "“", "”"],
}
faq_ok = {
    "rule": "offline HTML and four exact native disclosure controls in order",
    "pairs": list(zip(questions, answers)),
}


def req(task, case, prompt, check, session=None, history=None):
    # The live benchmark used the previous prompt and actual reply as history.
    # Store a reference to that request; never store or execute model output.
    row = {"task": task, "case": case, "prompt": prompt, "acceptance": check}
    if history is not None:
        row["history_from"] = history
    rows.append(row)
    return None, {"task": task, "case": case}

def run_questions(n):
 tag=f'测试编号 {stamp}-F{n}。编号不是题目内容。\n'
 req('python',n,tag+'''输出 Python 3 代码，只定义 solve(rows, minimum)，并写明参数和返回值的 docstring。rows 是若干 (name, count) 二元组的列表，name 为区分大小写的字符串，count 和 minimum 为整数。按相同 name 先累计全部 count（包括负数），保留累计值大于等于 minimum 的组；返回 (name, total) 元组的列表，先按 total 降序，再按 name 升序。空输入返回 []。不得修改 rows；不要 import、附加测试或 I/O。可用字典、循环、列表推导、sorted 和 lambda；不需要类型注解。''',py_check)
 pairs,w=values(n)
 notes='\n'.join(f'{name}：收件={a}；重复={b}。' for name,a,b in pairs)
 sess,h=req('document',n,tag+'''对照登记表提取全部 12 项，保持原顺序。只输出 JSON 数组，每项字段为 name（原名）、received（收件数）、duplicates（重复数）、net（收件减重复），计数字段均为整数。不要省略任何项。\n'''+notes,exact(w))
 req('follow-up',n,'使用上一个问题中的登记表。按 net 降序选前 5 项，若相同按登记表中的姓名字符串升序；只输出 JSON 数组，每项仅有 name 与 net 两个字段，net 是整数。',exact(follow_expected(w)),sess,h)
 settings=['闭店后的修理铺，一场停电','雨天的修理铺，一张被弄湿的收据','打烊前的修理铺，一条没署名的留言']
 req('creative',n,tag+f'''写一个独立的中文短篇。背景是{settings[n-1]}。第一行必须为“标题：遗失的蓝盒”，最后一行必须为“（完）”，引号不是输出内容。正文 350 到 800 个汉字，不计标点和标题，包含周宁、林舟、蓝盒、修理铺四个原样词，至少有一句用中文双引号标出的对话，并交代蓝盒最后去了哪里。不要解释写作过程。''',story_ok)
 faqs='\n'.join(q+' '+a for q,a in zip(questions,answers))
 req('interactive-html',n,tag+'''输出一个完整、可离线打开的 HTML5 页面，含 doctype、html、head、body，页面标题与 h1 均为“交接常见问题”。用原生 details + summary 做四组可展开内容，问题放 summary，答案放同组的 p。按原顺序逐字使用下面内容（问题与答案之间的空格不属于任何一边）。用 CSS 写清晰的字号和间距，无 JavaScript、图片或外部资源。只输出 HTML。\n'''+faqs,faq_ok)

def long_test(size,n):
 content,p,w=context_fixture(size,n)
 lb='25k' if size==840 else '118k'
 intro=f'测试编号 {stamp}-C{size}-{n}，编号不是题目内容。\n根据下面的登记表，查记录 {p[0]:04d}、{p[1]:04d}、{p[2]:04d} 的确认码。只输出 JSON 对象，键名 early、middle、late 分别对应这三条记录；值均为形如 K1234 的确认码字符串。\n'
 sess,h=req(lb+'-lookup',n,intro+content,exact(w))
 req(lb+'-follow-up',n,'根据原登记表，将这三条确认码按与上一问相反的顺序列出。只输出 JSON 数组，三项均为字符串，不要加键或解释。',exact([w[k] for k in ('late','middle','early')]),sess,h)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("all", "five-scene", "context"), default="all")
    opts = parser.parse_args()
    rows.clear()
    if opts.suite in ("all", "five-scene"):
        for case in (1, 2, 3):
            run_questions(case)
    if opts.suite in ("all", "context"):
        for case in (1, 2):
            for size in (840, 4030):
                long_test(size, case)
    print(json.dumps(rows, ensure_ascii=False, indent=2))


rows = []
if __name__ == "__main__":
    main()
