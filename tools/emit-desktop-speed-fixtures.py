"""Offline fixture exporter for the 2026-12-14 Strata Desktop benchmark.
Only synthetic inputs. No networking, model management, or prompt execution.
A continuation reference names the previous step; use your own generated answer.
"""
import argparse
import csv
import hashlib
import json
import random
from pathlib import Path

def speed():
    import random
    rng = random.Random(73109)
    sections = [('借阅', '预约书错放/还书排队/号码牌用尽/归还日期写错/代领手续不全', '查阅借阅卡/核对架号/按到站时间排序/复印预约清单'), ('修补', '书脊脱胶/封底受潮/缺页待补/儿童书附件缺失/护封破裂', '单独晾干/联系修补室/核对馆藏照片/登记破损页码'), ('转运', '车辆晚到/交接箱破损/封签脱落/临时改道/箱数不符', '复核出车记录/联系下一站/查看封箱记录/核对签收联'), ('人手', '新人未培训/临时请假/志愿者迟到/晚班无人接替/岗位说明不清', '询问带班员/重排轮班表/核对签到表/联系后备志愿者'), ('无障碍', '坡道被挡/大字标识缺失/语音提示中断/高柜够不到/入口指示不清', '请读者试走/查看服务记录/请物业现场确认/安排专人引导'), ('活动', '讲座满员/临时取消/教室漏雨/报名名单重复/亲子活动撞期', '核对报名表/通知带队人/协调邻室/逐个电话确认'), ('设备', '扫码器断连/自助机卡纸/终端时钟偏差/标签打印模糊/读卡器失灵', '切换人工登记/打印测试页/核对本地时间/更换备用机'), ('库存', '同名书混排/盘点漏记/临时架未编号/旧册误上新架/捐赠书未入库', '按ISBN核查/抽查相邻书架/复点临时架/核对捐赠单')]
    lines = []
    for i in range(770):
        topic, issues, steps = rng.choice(sections)
        issue = rng.choice(issues.split('/'))
        step = rng.choice(steps.split('/'))
        site = rng.choice('松桥 枫林 云山 西渡 港湾 沿江 上河 北路 平安 西湖 南园 兰溪'.split())
        actor = rng.choice('领班 志愿者 轮值员 管理员 前台 巡查员'.split())
        when = rng.choice('开门时 上午 午后 放学后 晚班 交班前'.split())
        end = rng.choice(['仍需回访', '当天解决', '等主管答复', '下周再查', '移交早班', '已发通知', '仍有争议', '现场恢复'])
        a, b = rng.sample(range(2, 40), 2)
        lines.append(rng.choice([f'{site}，{when}。{actor}记录{issue}，影响{a}人。先{step}，{b}分钟后反馈：{end}。', f'【{topic}】{site}有{a}人反映{issue}。{when}{actor}决定{step}。结果为{end}。', f'“{issue}怎么办？”{site}的{actor}{when}收到询问，花了{b}分钟{step}，{end}。', f'{when}走访{site}发现{issue}。{actor}建议{step}；排队一度达到{a}人，{end}。', f'{site} / {topic} / 等候{b}分钟 / {issue} / {actor}已安排{step} / {end}。', f'来自{site}的回电称，{issue}导致{a}人等待。{actor}用时{b}分钟{step}。后续情况：{end}。', f'{actor}在{site}值守，{when}遇到{issue}。为减少对{a}位读者的影响，决定{step}，{end}。']))
    lines[2] = '青浦站本周关闭修补台后，借还队伍缩短了十分钟，但积压了三箱破损书。'
    lines[385] = '白鹭站改为错峰修补，等候时间下降六分钟。志愿者指出最后一班已连续三天超时。'
    lines[-3] = '木棉站新增晚班后，积压修补书减至半箱，周末亲子活动却因缺人停办。'
    instruction = '用约四百个汉字写连贯的中文散文式说明，不列提纲，不复述题目。'
    short = '社区图书站合并了借还和修补窗口。放学后排队严重，只有两位志愿者，周末可以借用邻室。'
    tasks = [('cold', 'prose', short + '面向居民说明一个兼顾等待时间与修补质量的试点方案。' + instruction), ('hot1', 'prose', '沿用刚才的方案，从一位下班后带孩子来还书的家长视角，讲述试点第一周的经历。' + instruction), ('hot2', 'prose', '结合前两轮，给下一班志愿者写交接信，解释哪些观察值得记录以及何时调整试点。' + instruction), ('long', 'prose', '以下是合成的交接记录。给站长写一份风险复盘，结合青浦、白鹭、木棉三站的得失，解释问题之间的联系并提出改进。' + instruction + '\n' + '\n'.join(lines)), ('edit', 'predictable-edit', '逐字保留以下记录，只把所有中文逗号替换成中文分号。只返回修改后的原文。\n' + '\n'.join(lines[6:17]))]
    return [dict(task=k, kind=kind, prompt=p, history_from={'hot1': 'cold', 'hot2': 'hot1'}.get(k)) for k, kind, p in tasks]

def fixtures(batch):
    rows = []
    def activate(model):
        pass
    def missed(*args):
        raise RuntimeError("offline schedule unexpectedly lost its preceding turn")
    def run(key, model, prompt, history, depth=None, edit=None, minimum=128):
        rows.append(dict(batch=batch, case=key, model=model, message=prompt,
                         history_from=history, expected_edit=edit, input_band=depth,
                         planned_output_min=minimum, sha256=hashlib.sha256(prompt.encode("utf8")).hexdigest()))
        return key
    done_groups = set()
    layers = [('8k', 205, 6500, 9700), ('32k', 1005, 29500, 35000), ('64k', 2060, 59500, 68000), ('96k', 3150, 90000, 100500), ('near128k', 4020, 115000, 127500)]
    source = next((x for x in speed() if x['task'] == 'long'))['prompt'].splitlines()[1:]
    short = {x['task']: x['prompt'] for x in speed() if x['task'] in ('cold', 'hot1', 'hot2', 'edit')}
    short['long-output'] = '写一篇面向普通读者的说明，解释一座城市如何把旧铁路改成步行绿道，从勘察、安全处理到居民使用。按事件顺序用连贯段落写约一千二百个汉字，不要列提纲。'
    length_rule = '\n输出范围：260至360个汉字（不含标点），不得提前结束。至少四个自然段，每段至少两句完整的话。只写正文，不要标题、列表或解释。'
    short_prompts = {'cold': '某公共图书站合并了借还与修补窗口。开学季排队严重，平日只有两位志愿者，周末修补台常已满。写一份面向街坊的简短说明，交代为什么要分流、现场怎么做、遇到例外怎么办。', 'hot1': '沿用同一图书站和上轮设定，换成新来的志愿者视角：写一份交班说明，依次讲忙时分工、怎么通知等待的人、哪种情况要请同事接手。', 'hot2': '沿用同一图书站和前两轮说明，从站长视角写一份一周后的回顾，交代三种可以记录的指标、如何判断分流有效、下一步怎么调整。'}
    short_prompts = {k: v + length_rule for k, v in short_prompts.items()}
    depth_follow = ('基于同一批记录，换成站长视角，说明下一周怎样安排人员和窗口。', '继续沿用同一批记录，讨论如何判断上一轮安排是否有效。')
    old_follow = ('基于同一批记录，换成站长视角，写约两百个汉字，说明下一周怎样安排人员和窗口。只写正文。', '继续沿用同一批记录，写约两百个汉字，讨论如何判断上一轮安排是否有效。只写正文。')

    def edit_fixture(rep):
        lines = list(random.Random(987123 + rep).sample(source, 14))
        raw = '\n'.join((f'{i + 1:02d} [待核] {line}' for i, line in enumerate(lines)))
        example = '规则：只把下面正文中的每一个 [待核] 替换为 [已核]。保留其余字符、行号、顺序和换行。只输出替换后的正文，不输出代码围栏、说明、标题或示例。\n说明与正文分隔线不属于正文。\n====\n'
        expected = raw.replace('[待核]', '[已核]')
        assert raw.count('[待核]') == expected.count('[已核]') == 14 and expected.replace('[已核]', '[待核]') == raw
        return (example + raw, expected)

    def long_fixture(rep, name, count, original=False):
        rng = random.Random(f'128k-bench-v1:{rep}:{name}')
        material = []
        while len(material) < count:
            material.extend(rng.sample(source, len(source)))
        prefix = f'批次 {rep} / {name}。以下是虚构的图书站交接记录。根据记录，用约两百个汉字写连贯的运营分析，只写正文，说明常见问题、处置方法和改进优先级。'
        corpus = '\n'.join(material[:count])
        return prefix + '\n' + corpus if original else '以下是虚构的图书站交接记录。根据记录写连贯的运营分析，说明常见问题、处置方法和改进优先级。' + length_rule + f'\n批次编号：{rep}/{name}。\n' + corpus
    if batch == 'main':
        for rep, arms in enumerate([('IQ4', 'Q2'), ('Q2', 'IQ4')], 1):
            for p in arms:
                activate(p)
                for repeat in (1, 2):
                    if rep == 2 and repeat == 2:
                        continue
                    prefix = f'{p}.{rep}.short{repeat}'
                    h = run(prefix + '.cold', p, short['cold'], [])
                    for task in ('hot1', 'hot2'):
                        if h:
                            h = run(prefix + '.' + task, p, short[task], h)
                        else:
                            missed(prefix + '.' + task, p)
                    edit = short['edit'].split('\n', 1)[1].replace('。', '；')
                    run(prefix + '.edit', p, short['edit'], [], edit=edit)
                    run(prefix + '.long-output', p, short['long-output'], [], minimum=512)
                for name, count, lo, hi in layers if rep == 1 else layers[::-1]:
                    key = f'{p}.{rep}.{name}'
                    rng = random.Random(f'128k-bench-v1:{rep}:{name}')
                    material = []
                    while len(material) < count:
                        material.extend(rng.sample(source, len(source)))
                    prompt = f'批次 {rep} / {name}。以下是虚构的图书站交接记录。根据记录，用约两百个汉字写连贯的运营分析，只写正文，说明常见问题、处置方法和改进优先级。\n' + '\n'.join(material[:count])
                    h = run(key + '.cold', p, prompt, [], depth=(lo, hi))
                    for i, follow in enumerate(('基于同一批记录，换成站长视角，写约两百个汉字，说明下一周怎样安排人员和窗口。只写正文。', '继续沿用同一批记录，写约两百个汉字，讨论如何判断上一轮安排是否有效。只写正文。'), 1):
                        if h:
                            h = run(key + f'.hot{i}', p, follow, h, depth=(lo, hi + 1200))
                        else:
                            missed(key + f'.hot{i}', p)
    elif batch == 'supp':
        for rep, arms in enumerate([('IQ4', 'Q2'), ('Q2', 'IQ4')], 1):
            for p in arms:
                activate(p)
                prefix = f'{p}.{rep}.short'
                h = run(prefix + '.cold', p, short_prompts['cold'], [])
                for task in ('hot1', 'hot2'):
                    if h:
                        h = run(prefix + '.' + task, p, short_prompts[task], h)
                    else:
                        missed(prefix + '.' + task, p)
                for ix in [1, 2] if rep == 1 else [3]:
                    edit, expected = edit_fixture(ix)
                    run(f'{p}.{ix}.short.edit', p, edit, [], edit=expected)
                for name, count, lo, hi in layers[1:] if rep == 1 else layers[1:][::-1]:
                    key = f'{p}.{rep}.{name}'
                    h = run(key + '.cold', p, long_fixture(rep, name, count), [], depth=(lo, hi))
                    if name == '32k':
                        continue
                    for i, follow in enumerate(depth_follow, 1):
                        if h:
                            h = run(key + f'.hot{i}', p, follow + length_rule, h, depth=(lo, hi + 1200))
                        else:
                            missed(key + f'.hot{i}', p)
                if rep == 2:
                    key = f'{p}.1.near128k-original'
                    h = run(key + '.cold', p, long_fixture(1, 'near128k', 4020, True), [], depth=(115000, 127500))
                    for i, follow in enumerate(old_follow, 1):
                        if h:
                            h = run(key + f'.hot{i}', p, follow, h, depth=(115000, 128700))
                        else:
                            missed(key + f'.hot{i}', p)
    elif batch == 'retry':
        activate('Q2')
        for arm in (1, 2):
            for idx in (1, 2, 3):
                edit, expected = edit_fixture(idx)
                run(f'Q2.{arm}.edit{idx}.edit', 'Q2', edit, [], edit=expected)
        activate('IQ4')
        p = 'IQ4'
        prefix = 'IQ4.2.short'
        h = run(prefix + '.cold', p, short_prompts['cold'], [])
        for task in ('hot1', 'hot2'):
            if h:
                h = run(prefix + '.' + task, p, short_prompts[task], h)
            else:
                missed(prefix + '.' + task, p)
        key = 'IQ4.1.near128k-original'
        h = run(key + '.cold', p, long_fixture(1, 'near128k', 4020, True), [], depth=(115000, 127500))
        for i, follow in enumerate(old_follow, 1):
            if h:
                h = run(key + f'.hot{i}', p, follow, h, depth=(115000, 128700))
            else:
                missed(key + f'.hot{i}', p)
    elif batch == 'diag':
        for rep in (1, 2):
            key = f'IQ4.{rep}.short'
            h = run(key + '.cold', 'IQ4', short_prompts['cold'], [])
            for stage in ('hot1', 'hot2'):
                h = run(key + '.' + stage, 'IQ4', short_prompts[stage], h)
    elif batch == 'chain25':
        baseline = next((x for x in speed() if x['task'] == 'long'))['prompt']
        for rep, arms in enumerate([('IQ4', 'Q2'), ('Q2', 'IQ4')], 1):
            for p in arms:
                key = f'{p}.{rep}.25k'
                if key in done_groups:
                    continue
                activate(p)
                h = run(key + '.cold', p, baseline, [], depth=(24000, 26000))
                for i, follow in enumerate(depth_follow, 1):
                    if h:
                        h = run(key + f'.hot{i}', p, follow + length_rule, h, depth=(24000, 27000))
                    else:
                        missed(key + f'.hot{i}', p)
    else:
        raise ValueError(batch)
    return rows

BATCHES = {"main": 90, "supp": 64, "retry": 12, "diag": 6, "chain25": 12}
EXCLUDED = {"IQ4.2.short.cold", "IQ4.2.short.hot1", "IQ4.2.short.hot2", "IQ4.1.near128k-original.cold"}

def manifest():
    for batch, expected in BATCHES.items():
        rows = fixtures(batch)
        if len(rows) != expected or len({r["case"] for r in rows}) != expected:
            raise ValueError(f"unexpected fixture count: {batch}")
        for i, row in enumerate(rows, 1):
            if row["history_from"] and row["history_from"] not in {x["case"] for x in rows[:i-1]}:
                raise ValueError("continuation has no prior step")
            row["history_from"] = row["history_from"] or None
            row["run"] = str(i)
            row["included"] = batch != "retry" or row["case"] not in EXCLUDED
            yield row

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", choices=BATCHES)
    parser.add_argument("--case", help="exact case identifier; use with --batch for repeated identifiers")
    parser.add_argument("--output", type=Path, help="write UTF-8 JSONL instead of stdout")
    args = parser.parse_args()
    rows = [r for r in manifest() if (not args.batch or r["batch"] == args.batch) and
            (not args.case or r["case"] == args.case)]
    if not rows:
        parser.error("no matching case")
    out = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    if args.output:
        args.output.write_text(out, encoding="utf8")
    else:
        print(out, end="")

if __name__ == "__main__":
    main()
