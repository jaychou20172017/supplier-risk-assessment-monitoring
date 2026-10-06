"""Package portable resources while keeping local business records out."""
import argparse
import os
import json
from pathlib import Path
import zipfile
from io import BytesIO
from xml.etree import ElementTree as ET

PREFIX = 'supplier-risk-assessment-monitoring/'
TEMPLATE = 'assets/供应商输入模板.xlsx'


def validate_blank(data):
    ns = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(BytesIO(data)) as workbook:
        sheet = ET.fromstring(workbook.read('xl/worksheets/sheet1.xml'))
        for row in sheet.findall('.//s:sheetData/s:row', ns):
            if int(row.get('r', '0')) <= 1:
                continue
            for cell in row.findall('s:c', ns):
                if cell.find('s:v', ns) is not None or cell.find('s:f', ns) is not None or cell.find('s:is', ns) is not None:
                    raise ValueError('模板含输入数据，拒绝加入迁移包；请提供独立空白模板。')


def package(root, output, template=None):
    root, output = Path(root).resolve(), Path(output).resolve()
    if template:
        blank = Path(template).read_bytes()
    elif output.exists():
        with zipfile.ZipFile(output) as previous:
            blank = previous.read(PREFIX + TEMPLATE)
    else:
        blank = (root / TEMPLATE).read_bytes()
    validate_blank(blank)
    files = [root / name for name in ('SKILL.md', 'README.md', 'requirements.md', '.gitignore')]
    for folder in ('scripts', 'references'):
        files.extend(p for p in (root / folder).rglob('*')
                     if p.is_file() and not p.is_symlink() and p.suffix in ('.py', '.mjs', '.md')
                     and '__pycache__' not in p.parts and 'node_modules' not in p.parts)
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = output.with_suffix('.tmp.zip')
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(PREFIX + TEMPLATE, blank)
        mapping = json.loads((root / 'references/feishu-field-mapping.json').read_text(encoding='utf-8'))
        mapping['base_url'] = ''
        mapping['sync_enabled'] = False
        for table in mapping['tables'].values():
            table['table_id'] = ''
        archive.writestr(PREFIX + 'references/feishu-field-mapping.json', json.dumps(mapping, ensure_ascii=False, indent=2))
        for file in files:
            archive.write(file, PREFIX + file.relative_to(root).as_posix())
    os.replace(tmp, output)
    return len(files) + 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument('--output')
    parser.add_argument('--blank-template')
    args = parser.parse_args()
    output = args.output or str(Path(args.root) / 'supplier-risk-assessment-monitoring.zip')
    print(f'迁移包已生成，包含 {package(args.root, output, args.blank_template)} 个文件；不包含开发状态、运行数据或报告。')
