# /// script
# requires-python = ">=3.9"
# dependencies = ["lxml>=4.9"]
# ///
"""Fill the group's Word table from the agent's reviewed meeting data."""
import argparse
from copy import deepcopy
from datetime import date, datetime
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from lxml import etree as xml

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "meeting-summary-template.docx"
TEACHERS = "高利鹏NPU、蔡文静NPU、孙伟松NTU、吕培卓NTU"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def chinese_number(number):
    if type(number) is not int or number <= 0:
        raise ValueError("请提供本次会议的正整数序号")
    if number >= 10000:
        return str(number)
    digits = "零一二三四五六七八九"
    result = ""
    for power, digit in enumerate(reversed(str(number))):
        if digit != "0":
            result = digits[int(digit)] + ("", "十", "百", "千")[power] + result
        elif result and not result.startswith("零"):
            result = "零" + result
    return result[1:] if result.startswith("一十") else result


def meeting_time(day, clock):
    day = date.fromisoformat(day)
    weekday = "一二三四五六日"[day.weekday()]
    t = datetime.strptime(clock, "%H:%M")
    period = "上午" if t.hour < 12 else "下午"
    if t.hour == 12:
        period = "中午"
    minute = f"{t.minute:02d}分" if t.minute else ""
    return f"{day.year}年{day.month}月{day.day}日星期{weekday}{period}{t.hour % 12 or 12}点{minute}"


def required(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"请补充{label}")
    return value.strip()


def reporter_name(value):
    name = required(value, "姓名")
    if name in ("夏飞", "Muhammad SHAFI（夏飞）"):
        return "Muhammad SHAFI"
    return name


def sections(data):
    names, content, tasks = [], [], []
    for person in data["reporters"]:
        name = reporter_name(person["name"])
        if name in names:
            raise ValueError(f"重复的汇报人：{name}")
        names.append(name)
        progress = person["progress"]
        if isinstance(progress, str):
            progress = [progress]
        if not isinstance(progress, list):
            raise ValueError(f"请核对{name}的汇报内容")
        for point in progress:
            item = required(point, name + "的进展")
            for prefix in (f"{name}：", f"{name}:"):
                if item.startswith(prefix):
                    item = item[len(prefix):].lstrip()
            content.append(item)
        # An explicit null is reserved for a confirmed exception.
        if person["task"] is not None:
            action = required(person["task"], name + "的下周任务").rstrip("。")
            if "待确认" in action or "待补充" in action:
                raise ValueError(f"{name}的下周任务不得填写“待确认/待补充”，请直接结合汇报内容自行拟定具体任务")
            tasks.append(f"{action}。（{name}）")
    conclusions = data["conclusions"]
    if not isinstance(conclusions, list) or not conclusions:
        raise ValueError("请提供逐条整理的会议结论")
    if not names or not content:
        raise ValueError("请提供本次汇报学生及汇报内容")
    return names, content, [required(item, "会议结论") for item in conclusions], tasks


def paragraph_like(original, text):
    """Copy the paragraph and run formatting, including the native list ID."""
    paragraph = xml.Element(W + "p")
    paragraph.append(deepcopy(original.find(W + "pPr")))
    run = xml.SubElement(paragraph, W + "r")
    run.append(deepcopy(original.find(f"{W}r/{W}rPr")))
    xml.SubElement(run, W + "t").text = text
    return paragraph


def replace_cell(cell, items, intro=None):
    originals = cell.findall(W + "p")
    for paragraph in originals:
        cell.remove(paragraph)
    if intro is not None:
        cell.append(paragraph_like(originals[0], intro))
    pattern = originals[1] if intro is not None else originals[0]
    for item in items:
        cell.append(paragraph_like(pattern, item))
    if not items and intro is None:
        xml.SubElement(cell, W + "p")


def match_table_spacing(table):
    # Some converters round a single Word grid line up to two lines with CJK fonts.
    # The completed example uses one 15.6 pt baseline step throughout the table.
    for properties in table.iter(W + "pPr"):
        spacing = properties.find(W + "spacing")
        if spacing is None:
            spacing = xml.Element(W + "spacing")
            properties.insert(0, spacing)
        spacing.set(W + "line", "312")
        spacing.set(W + "lineRule", "exact")
    # Keep the four fixed notes with the final red announcement when possible.
    notes = table.findall(W + "tr")[-2]
    for properties in notes.iter(W + "pPr"):
        index = 1 if properties.find(W + "pStyle") is not None else 0
        properties.insert(index, xml.Element(W + "keepNext"))


def fill(document, data):
    body = document.find(W + "body")
    title = body.find(W + "p")
    title_text = title.findall(f"{W}r/{W}t")
    if len(title_text) != 5 or title_text[2].text != "十七":
        raise ValueError("请核对内置模板的标题结构")
    title_text[2].text = chinese_number(data["number"])
    table = body.find(W + "tbl")
    fields = {}
    for row in table.findall(W + "tr"):
        cells = row.findall(W + "tc")
        if len(cells) == 2:
            label = "".join(node.text or "" for node in cells[0].iter(W + "t"))
            fields[label] = cells[1]
    names, progress, conclusions, tasks = sections(data)
    replace_cell(fields["会议时间"], [meeting_time(data["date"], data.get("time", "16:00"))])
    if "meeting_id" in data:
        replace_cell(fields["腾讯会议"], [required(data["meeting_id"], "腾讯会议号")])
    replace_cell(fields["指导教师"], [TEACHERS])
    replace_cell(fields["汇报学生"], ["、".join(names)])
    replace_cell(fields["会议秘书"], [reporter_name(data["secretary"])])
    replace_cell(fields["会议内容"], progress, required(data["overview"], "概述"))
    replace_cell(fields["会议结论"], conclusions)
    replace_cell(fields["下周任务"], tasks)
    match_table_spacing(table)

    # The original carries empty paragraphs after the table, creating watermark-only pages.
    for paragraph in list(table.itersiblings(tag=W + "p")):
        if all(child.tag == W + "pPr" for child in paragraph):
            body.remove(paragraph)


def build(data, output):
    buffer = BytesIO()
    with ZipFile(TEMPLATE) as source, ZipFile(buffer, "w") as target:
        for entry in source.infolist():
            content = source.read(entry)
            if entry.filename == "word/document.xml":
                document = xml.fromstring(content)
                fill(document, data)
                content = xml.tostring(document, xml_declaration=True, encoding="UTF-8", standalone=True)
            target.writestr(entry, content)
    with output.open("xb") as stream:
        stream.write(buffer.getvalue())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="本次会议的 UTF-8 JSON")
    parser.add_argument("output", type=Path, help="新建的 DOCX 路径")
    args = parser.parse_args()
    try:
        data = json.loads(args.data.read_text(encoding="utf-8-sig"))
        build(data, args.output)
    except (KeyError, ValueError, TypeError, OSError) as error:
        parser.error(str(error))
    print(args.output)


if __name__ == "__main__":
    main()
