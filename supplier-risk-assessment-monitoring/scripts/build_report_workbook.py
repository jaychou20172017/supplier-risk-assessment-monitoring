"""Portable Excel report and summary preview, using openpyxl and Pillow."""
import argparse
import json
import os
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from PIL import Image, ImageDraw, ImageFont

LABELS = {'sanctions': '限制名单', 'litigation': '诉讼', 'news': '负面新闻', 'financial': '财务', 'environment': '环保', 'esg': 'ESG'}


def build(results, output, font_path=None):
    if not isinstance(results, list) or not results:
        raise ValueError('结果必须为非空供应商检查数组')
    if len({str(r['supplier_id']) for r in results}) != len(results):
        raise ValueError('重复供应商编号')
    candidates = [font_path, '/System/Library/Fonts/Supplemental/Songti.ttc', str(Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts/simsun.ttc'), '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc']
    chosen = next((p for p in candidates if p and Path(p).is_file()), None)
    if not chosen:
        raise ValueError('未找到中文字体，请用 --font-file 指定本机中文字体文件')
    font = ImageFont.truetype(chosen, 25)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    events = [e for r in results for e in r['events']]
    summary = [['指标', '数量', '说明'],
        ['本轮检查供应商', len(results), '全部记录见供应商结果及检查覆盖'],
        ['存在风险事件的供应商', sum(bool(r['events']) for r in results), '按供应商去重'],
        ['高优先级事件', sum(e['level'] == 'high' for e in events), '含待核实线索，需复核'],
        ['待核实事件', sum(e['verification'] == 'pending' for e in events), '不等同于已确认违法或制裁'],
        ['主体匹配待核实', sum(r['identity_status'] != 'confirmed' for r in results), '见主体核实依据'],
        ['有来源不可用或无公开数据的供应商', sum(any(c['status'] != 'checked' for c in r['coverage'].values()) for r in results), 'checked也仅表示已检查记录来源']]
    sheets = {'监控摘要': summary,
        '供应商结果': [['供应商编号', '供应商名称', '主体核实状态', '风险事件数', '高优先级事件数', '待核实事件数', '主体核实依据']],
        '预警明细': [['供应商编号', '供应商名称', '类别', '优先级', '核实状态', '事件日期', '事件摘要', '判断依据', '建议处置', '证据链接']],
        '检查覆盖': [['供应商编号', '供应商名称', '类别', '覆盖状态', '检查说明', '来源']]}
    for r in results:
        sid, name = str(r['supplier_id']), r.get('supplier_name') or '未提供名称'
        sheets['供应商结果'].append([sid, name, '已核实' if r['identity_status'] == 'confirmed' else '待核实', len(r['events']), sum(e['level'] == 'high' for e in r['events']), sum(e['verification'] == 'pending' for e in r['events']), r['identity_basis']])
        for e in r['events']:
            sheets['预警明细'].append([sid, name, LABELS[e['category']], {'high': '高', 'medium': '中', 'low': '低'}[e['level']], '待核实' if e['verification'] == 'pending' else '已核实', e['event_date'], e['summary'], e['reason'], e['recommendation'], e['url']])
        for category, c in r['coverage'].items():
            sheets['检查覆盖'].append([sid, name, LABELS[category], c['status'], c['note'], '\n'.join(c['sources'])])
    wb = Workbook()
    wb.remove(wb.active)
    for name, rows in sheets.items():
        ws = wb.create_sheet(name)
        for row in rows:
            ws.append(row)
        for row in ws:
            for cell in row:
                if isinstance(cell.value, str):
                    cell.data_type = 's'  # Source text must never become an Excel formula.
                cell.font = Font(name='宋体', size=11, bold=cell.row == 1, color='FFFFFF' if cell.row == 1 else '000000')
                cell.alignment = Alignment(vertical='top', wrap_text=True)
                if cell.row == 1:
                    cell.fill = PatternFill('solid', fgColor='243746')
            ws.row_dimensions[row[0].row].height = 32 if row[0].row == 1 else 75
        for col in range(1, ws.max_column + 1):
            ws.column_dimensions[get_column_letter(col)].width = 55 if col == ws.max_column or (name == '预警明细' and col >= 7) else 25
        ws.freeze_panes = 'A2'
        ws.auto_filter.ref = ws.dimensions
        ws.sheet_view.showGridLines = False
    wb.save(output / '监控摘要表格.xlsx')
    widths, height = [550, 120, 660], 90
    image = Image.new('RGB', (sum(widths), height * len(summary)), 'white')
    draw = ImageDraw.Draw(image)
    for y, row in enumerate(summary):
        x = 0
        for width, value in zip(widths, row):
            draw.rectangle((x, y * height, x + width, (y + 1) * height), fill='#243746' if y == 0 else ('#F0F4F7' if y % 2 else 'white'))
            lines, line = [], ''
            for ch in str(value):
                if draw.textlength(line + ch, font=font) > width - 30:
                    lines.append(line)
                    line = ch
                else:
                    line += ch
            lines.append(line)
            for n, line in enumerate(lines):
                draw.text((x + 15, y * height + 12 + n * 30), line, font=font, fill='white' if y == 0 else '#172B3A')
            x += width
    image.save(output / '监控摘要.png')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--font-file')
    args = parser.parse_args()
    build(json.loads(args.input.read_text(encoding='utf-8')), args.output, args.font_file)
    print(args.output / '监控摘要表格.xlsx')
