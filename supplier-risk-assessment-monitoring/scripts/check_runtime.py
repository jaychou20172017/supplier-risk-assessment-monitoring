"""Offline runtime readiness check. Does not install packages or read business data."""
import importlib.util
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    python_ready = sys.version_info >= (3, 10)
    modules = {name: importlib.util.find_spec(name) is not None for name in ('openpyxl', 'docx', 'PIL')}
    result = {
        'platform': platform.system(),
        'python_version': platform.python_version(),
        'python_310_or_newer': python_ready,
        'excel_import_ready': python_ready and modules['openpyxl'],
        'local_monitor_and_feishu_scripts_ready': python_ready,
        'word_report_generation_ready': python_ready and modules['docx'] and modules['openpyxl'] and modules['PIL'],
        'dependencies': {'openpyxl': modules['openpyxl'], 'python-docx': modules['docx'], 'Pillow': modules['PIL']},
        'not_checked': ['Agent联网检索能力', '飞书凭据和权限', '中文字体和Word渲染', 'Word内嵌Excel实际打开'],
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if python_ready else 1


if __name__ == '__main__':
    raise SystemExit(main())
