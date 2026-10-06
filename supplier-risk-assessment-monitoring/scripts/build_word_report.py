"""Build Word summary with an embedded OOXML Excel package and table preview."""
from pathlib import Path
import argparse
import json
import zipfile
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.part import Part
from docx.opc.packuri import PackURI

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--folder', required=True, help='检查结果和生成的Excel/预览所在目录')
parser.add_argument('--results', default='检查结果.json')
parser.add_argument('--date')
parser.add_argument('--next-due')
parser.add_argument('--font', default='Songti SC', help='Windows可指定宋体，须安装该字体')
args = parser.parse_args()
OUT = Path(args.folder).resolve()
config_path = OUT / '报告配置.json'
config = json.loads(config_path.read_text(encoding='utf-8')) if config_path.exists() else {}
args.date = args.date or config.get('report_date')
args.next_due = args.next_due or config.get('next_due', '待检查任务状态')
if not args.date:
    parser.error('需提供 --date 或 report-input 生成的报告配置.json')
results = json.loads((OUT / args.results).read_text(encoding='utf-8'))
if config and config.get('checked_suppliers') != len(results):
    parser.error('报告配置与检查结果数量不一致')
events = [dict(e, supplier_id=result['supplier_id']) for result in results for e in result['events']]
pending = sum(e['verification'] == 'pending' for e in events)
high = sum(e['level'] == 'high' for e in events)
doc = Document()
sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21)
sec.top_margin = sec.bottom_margin = Cm(1.8)
sec.left_margin = sec.right_margin = Cm(1.8)
for name in ('Normal', 'Title', 'Heading 1'):
    style = doc.styles[name]
    style.font.name = args.font
    style.font.color.rgb = RGBColor(0, 0, 0)
    fonts = OxmlElement('w:rFonts')
    fonts.set(qn('w:eastAsia'), args.font)
    style.element.get_or_add_rPr().append(fonts)
    for border in list(style.element.xpath('./w:pPr/w:pBdr')):
        border.getparent().remove(border)
doc.styles['Normal'].font.size = Pt(10.5)
doc.styles['Normal'].paragraph_format.space_after = Pt(4)
doc.styles['Normal'].paragraph_format.line_spacing = 1.15
doc.styles['Title'].font.size = Pt(20)
doc.styles['Title'].paragraph_format.space_after = Pt(8)
doc.styles['Heading 1'].font.size = Pt(13)
doc.styles['Heading 1'].paragraph_format.space_before = Pt(10)
doc.styles['Heading 1'].paragraph_format.space_after = Pt(4)
doc.add_paragraph('供应商风险监控摘要', 'Title')
doc.add_paragraph(f'检查日期 {args.date}    下次到期 {args.next_due}')
doc.add_paragraph(f'本轮检查 {len(results)} 家供应商。供应商编号：' + '、'.join(str(r['supplier_id']) for r in results[:20]) + ('等，完整名单见嵌入工作簿。' if len(results) > 20 else '。'))
doc.add_paragraph(f'本轮记录 {len(events)} 条风险事件，其中 {high} 条高优先级，{pending} 条待核实。建议优先复核高优先级事件及主体匹配证据。风险线索不自动等同于违法或全面交易禁止。')
doc.add_paragraph('检查结果', 'Heading 1')
doc.add_paragraph('下方为汇总表预览，完整 Excel 工作簿嵌入于预览下方，包含监控摘要、供应商结果、预警明细和检查覆盖四个工作表。')
doc.add_picture(str(OUT / '监控摘要.png'), width=Cm(17.2))

image_rid, image = doc.part.get_or_add_image(str(OUT / '监控摘要.png'))
xlsx_part = Part(PackURI('/word/embeddings/monitor-summary.xlsx'),
                 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                 (OUT / '监控摘要表格.xlsx').read_bytes(), doc.part.package)
rid = doc.part.relate_to(xlsx_part, RT.PACKAGE)
p = doc.add_paragraph()
r = p.add_run()
obj = parse_xml(f'''<w:object xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
 xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" w:dxaOrig="9700" w:dyaOrig="3000">
 <v:shape id="_x0000_i1025" type="#_x0000_t75" style="width:50pt;height:20pt" o:ole="">
 <v:imagedata r:id="{image_rid}" o:title="供应商监控摘要Excel工作簿"/>
 </v:shape><o:OLEObject Type="Embed" ProgID="Excel.Sheet.12" ShapeID="_x0000_i1025" DrawAspect="Content" ObjectID="_179000001" r:id="{rid}"/>
 </w:object>''')
r._r.append(obj)
p.add_run('  内嵌 Excel 工作簿（桌面 Word 中双击左侧对象打开）')
doc.add_paragraph('覆盖范围与后续处理', 'Heading 1')
doc.add_paragraph('主体核实依据、各类检查范围及失败原因详见嵌入工作簿。checked 表示检查了记录的来源，不代表全量覆盖；信息不足或来源不可访问不能解释为无风险。')
priority = {'high': 0, 'medium': 1, 'low': 2}
for event in sorted(events, key=lambda e: priority[e['level']])[:5]:
    doc.add_paragraph(f'供应商 {event["supplier_id"]}：{event["summary"]} 建议：{event["recommendation"]}')
if len(events) > 5:
    doc.add_paragraph('正文列出优先级最高的5条事件，全部事件保留于嵌入Excel。')
doc.add_paragraph('完整证据链接及来源说明保留在嵌入Excel的预警明细和检查覆盖工作表中。')
target=OUT/'监控摘要.docx'
doc.save(target)
with zipfile.ZipFile(target) as z:
    assert z.read('word/embeddings/monitor-summary.xlsx') == (OUT/'监控摘要表格.xlsx').read_bytes()
    assert b'Excel.Sheet.12' in z.read('word/document.xml')
print(target)
