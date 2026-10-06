"""Local task/ledger helper. Research is performed by the invoking Agent."""
import argparse
import calendar
import csv
import datetime as dt
import json
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlparse

CATEGORIES = ('news', 'litigation', 'environment', 'financial', 'sanctions', 'esg')
FIELDS = ('supplier_id', 'name', 'country', 'registration_id', 'aliases', 'category', 'owner', 'critical', 'enabled')
CHINESE_FIELDS = ('供应商编号', '供应商名称', '国家或地区代码', '统一社会信用代码或境外注册号', '别名或英文名', '采购品类', '内部负责人', '是否关键供应商', '是否启用监控')
HEADER_MAP = dict(zip(CHINESE_FIELDS, FIELDS))


def now():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).isoformat()


def add_months(date, months):
    year, month = divmod(date.year * 12 + date.month - 1 + months, 12)
    return date.replace(year=year, month=month + 1,
                        day=min(date.day, calendar.monthrange(year, month + 1)[1]))


def credit_valid(code):
    alphabet = '0123456789ABCDEFGHJKLMNPQRTUWXY'
    weights = (1, 3, 9, 27, 19, 26, 16, 17, 20, 29, 25, 13, 8, 24, 10, 30, 28)
    return (len(code) == 18 and all(c in alphabet for c in code)
            and alphabet[(31 - sum(alphabet.index(c) * w for c, w in zip(code[:17], weights)) % 31) % 31] == code[-1])


def connect(path):
    Path(path).mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(Path(path) / 'monitor.sqlite3'), timeout=30)
    db.row_factory = sqlite3.Row
    db.executescript('''
    CREATE TABLE IF NOT EXISTS config (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    INSERT OR IGNORE INTO config VALUES ('months','1');
    CREATE TABLE IF NOT EXISTS suppliers (id TEXT PRIMARY KEY, data TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY, started TEXT, completed TEXT);
    CREATE UNIQUE INDEX IF NOT EXISTS one_active ON tasks((1)) WHERE completed IS NULL;
    CREATE TABLE IF NOT EXISTS queue (task_id INTEGER, supplier_id TEXT, snapshot TEXT,
      result TEXT, checked_at TEXT, PRIMARY KEY(task_id,supplier_id));
    CREATE TABLE IF NOT EXISTS events (supplier_id TEXT, event_key TEXT, version INTEGER,
      data TEXT, found_at TEXT, unread INTEGER, PRIMARY KEY(supplier_id,event_key,version));
    ''')
    return db


def status(db):
    active = db.execute('SELECT * FROM tasks WHERE completed IS NULL').fetchone()
    last = db.execute('SELECT completed FROM tasks WHERE completed IS NOT NULL ORDER BY id DESC LIMIT 1').fetchone()
    months = int(db.execute("SELECT value FROM config WHERE key='months'").fetchone()[0])
    due = add_months(dt.datetime.fromisoformat(last[0]).date(), months) if last else None
    return {'active_task': dict(active) if active else None, 'months': months,
            'last_completed': last[0] if last else None, 'next_due': str(due) if due else None,
            'due': due is None or dt.datetime.fromisoformat(now()).date() >= due}


def import_rows(db, file):
    if Path(file).suffix.lower() == '.xlsx':
        try:
            from openpyxl import load_workbook
        except ImportError as exc:
            raise ValueError('读取 Excel 需要 openpyxl；也可导出 UTF-8 CSV 后导入。') from exc
        wb = load_workbook(file, read_only=True, data_only=True)
        try:
            rows = list(wb['供应商输入'].values)
        finally:
            wb.close()
        headers = [str(x or '').strip() for x in rows[0]]
        data = [dict(zip(headers, r)) for r in rows[1:] if any(x is not None for x in r)]
    elif Path(file).suffix.lower() == '.csv':
        with open(file, encoding='utf-8-sig', newline='') as stream:
            reader = csv.DictReader(stream)
            headers = reader.fieldnames or []
            data = list(reader)
    else:
        raise ValueError('仅支持 .xlsx 或 .csv')
    normalized = [HEADER_MAP.get(h, h) for h in headers]
    if len(normalized) != len(set(normalized)):
        raise ValueError('存在重复或中英文重复映射字段')
    data = [{HEADER_MAP.get(k, k): v for k, v in row.items()} for row in data]
    headers = normalized
    if not set(FIELDS) <= set(headers):
        raise ValueError('模板字段缺失：' + ','.join(set(FIELDS) - set(headers)))
    validated = []
    ids = set()
    for row_num, raw in enumerate(data, 2):
        row = {k: str(raw.get(k) or '').strip() for k in FIELDS}
        if not any(row.values()):
            continue
        for key in ('supplier_id', 'name', 'country'):
            if not row[key]:
                raise ValueError(f'第 {row_num} 行缺少 {key}')
        country_aliases = {'中国': 'CN', '中国大陆': 'CN', '中华人民共和国': 'CN', 'CHINA': 'CN'}
        row['country'] = country_aliases.get(row['country'].upper(), row['country'].upper())
        if ':' in row['supplier_id']:
            raise ValueError('supplier_id 不可包含冒号')
        if not re.fullmatch('[A-Z]{2}', row['country']):
            raise ValueError(f'第 {row_num} 行 country 需为两位国家代码')
        row['registration_id'] = row['registration_id'].upper()
        if row['country'] == 'CN' and not credit_valid(row['registration_id']):
            raise ValueError(f'第 {row_num} 行统一社会信用代码校验失败')
        for flag, default in (('enabled', 'yes'), ('critical', 'no')):
            row[flag] = row[flag].lower() or default
            if row[flag] not in ('yes', 'no'):
                raise ValueError(f'第 {row_num} 行 {flag} 需为 yes/no')
        if row['supplier_id'] in ids:
            raise ValueError(f'重复 supplier_id：{row["supplier_id"]}')
        ids.add(row['supplier_id'])
        validated.append(row)
    db.execute('BEGIN IMMEDIATE')
    try:
        combined = {r['id']: json.loads(r['data']) for r in db.execute('SELECT * FROM suppliers')}
        combined.update({r['supplier_id']: r for r in validated})
        identities = {}
        for row in combined.values():
            if row['registration_id']:
                key = (row['country'], row['registration_id'])
                if key in identities:
                    raise ValueError(f'重复注册标识：{identities[key]} / {row["supplier_id"]}')
                identities[key] = row['supplier_id']
        for row in validated:
            db.execute('INSERT OR REPLACE INTO suppliers VALUES (?,?)',
                       (row['supplier_id'], json.dumps(row, ensure_ascii=False)))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {'imported': len(validated), 'total': len(combined)}


def start(db, force):
    db.execute('BEGIN IMMEDIATE')
    try:
        s = status(db)
        if s['active_task']:
            db.commit()
            return {'resumed': s['active_task']['id']}
        if not force and not s['due']:
            db.commit()
            return {'started': False, 'next_due': s['next_due']}
        suppliers = [r for r in db.execute('SELECT * FROM suppliers') if json.loads(r['data'])['enabled'] == 'yes']
        if not suppliers:
            raise ValueError('没有启用的供应商；先填写模板并导入。')
        task = db.execute('INSERT INTO tasks(started) VALUES (?)', (now(),)).lastrowid
        db.executemany('INSERT INTO queue(task_id,supplier_id,snapshot) VALUES (?,?,?)',
                       [(task, r['id'], r['data']) for r in suppliers])
        db.commit()
        return {'task_id': task, 'suppliers': len(suppliers), 'previous_completed': s['last_completed'],
                'gap_since_due': s['next_due'] if s['due'] else None}
    except Exception:
        db.rollback()
        raise


def url_valid(value):
    parsed = urlparse(value)
    return parsed.scheme in ('http', 'https') and bool(parsed.netloc)


def validate_result(result):
    if not isinstance(result, dict):
        raise ValueError('结果需为对象')
    if result.get('identity_status') not in ('confirmed', 'uncertain') or not result.get('identity_basis'):
        raise ValueError('缺少主体核实状态或依据')
    coverage = result.get('coverage')
    if not isinstance(coverage, dict) or set(coverage) != set(CATEGORIES):
        raise ValueError('coverage 必须恰好包含六个风险类别')
    for c in coverage.values():
        if not isinstance(c, dict) or c.get('status') not in ('checked', 'unavailable', 'no_public_data') or not c.get('note'):
            raise ValueError('覆盖状态或说明无效')
        urls = c.get('sources')
        if not isinstance(urls, list) or any(not isinstance(u, str) or not url_valid(u) for u in urls):
            raise ValueError('sources 必须是 HTTP(S) URL 数组')
        if c['status'] == 'checked' and not urls:
            raise ValueError('checked 必须附检索来源')
    if not isinstance(result.get('events'), list):
        raise ValueError('events 必须是数组')
    keys = set()
    for e in result['events']:
        required = ('event_key', 'category', 'summary', 'level', 'verification', 'event_date', 'source', 'url', 'reason', 'recommendation')
        if not isinstance(e, dict) or any(not isinstance(e.get(k), str) or not e[k].strip() for k in required):
            raise ValueError('事件字段缺失或类型错误')
        if e['category'] not in CATEGORIES or e['level'] not in ('high', 'medium', 'low') or e['verification'] not in ('confirmed', 'pending'):
            raise ValueError('事件类别、等级或核实状态无效')
        if result['identity_status'] == 'uncertain' and e['verification'] == 'confirmed':
            raise ValueError('主体不确定时不能保存已确认事件')
        if not url_valid(e['url']):
            raise ValueError('事件缺少有效来源 URL')
        if e['event_date'] != 'unknown':
            dt.date.fromisoformat(e['event_date'])
        if e['event_key'] in keys:
            raise ValueError('本次结果存在重复事件键')
        keys.add(e['event_key'])


def record(db, file):
    results = json.loads(Path(file).read_text(encoding='utf-8'))
    if not isinstance(results, list) or not results:
        raise ValueError('结果必须为非空数组')
    for r in results:
        validate_result(r)
    db.execute('BEGIN IMMEDIATE')
    try:
        alerts = 0
        touched = set()
        for r in results:
            task, sid = r.get('task_id'), r.get('supplier_id')
            latest = db.execute('SELECT MAX(id) FROM tasks').fetchone()[0]
            if task != latest:
                raise ValueError('仅允许更新最新任务；历史任务不可覆盖当前事件状态')
            if not db.execute('SELECT 1 FROM queue WHERE task_id=? AND supplier_id=?', (task, sid)).fetchone():
                raise ValueError('task_id/supplier_id 不属于已创建任务')
            db.execute('UPDATE queue SET result=?,checked_at=? WHERE task_id=? AND supplier_id=?',
                       (json.dumps(r, ensure_ascii=False), now(), task, sid))
            touched.add(task)
            for e in r['events']:
                previous = db.execute('SELECT * FROM events WHERE supplier_id=? AND event_key=? ORDER BY version DESC LIMIT 1', (sid, e['event_key'])).fetchone()
                content = json.dumps(e, ensure_ascii=False, sort_keys=True)
                if previous and previous['data'] == content:
                    continue
                version = previous['version'] + 1 if previous else 1
                db.execute('INSERT INTO events VALUES (?,?,?,?,?,1)', (sid, e['event_key'], version, content, now()))
                alerts += 1
        for task in touched:
            pending = db.execute('SELECT COUNT(*) FROM queue WHERE task_id=? AND result IS NULL', (task,)).fetchone()[0]
            if not pending:
                db.execute('UPDATE tasks SET completed=COALESCE(completed,?) WHERE id=?', (now(), task))
        db.commit()
        return {'recorded': len(results), 'new_alerts': alerts}
    except Exception:
        db.rollback()
        raise


def safe_csv(value):
    text = str(value) if value is not None else ''
    return "'" + text if text.lstrip().startswith(('=', '+', '-', '@')) else text


def export(db, folder):
    Path(folder).mkdir(parents=True, exist_ok=True)
    datasets = {
        'suppliers': [json.loads(r['data']) for r in db.execute('SELECT * FROM suppliers')],
        'checks': [dict(r) for r in db.execute('SELECT * FROM queue')],
        'events': [dict(r) for r in db.execute('SELECT * FROM events')],
    }
    headers = {'suppliers': FIELDS, 'checks': ('task_id', 'supplier_id', 'snapshot', 'result', 'checked_at'),
               'events': ('supplier_id', 'event_key', 'version', 'data', 'found_at', 'unread')}
    for name, rows in datasets.items():
        with open(Path(folder) / (name + '.csv'), 'w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=headers[name])
            writer.writeheader()
            writer.writerows({k: safe_csv(v) for k, v in r.items()} for r in rows)
    return {'exported': {k: len(v) for k, v in datasets.items()}}


def report_input(db, folder, task_id=None):
    """Export one completed task; reject incomplete tasks rather than omit suppliers."""
    db.execute('BEGIN')
    try:
        task = db.execute('SELECT * FROM tasks WHERE id=?', (task_id,)).fetchone() if task_id is not None else db.execute('SELECT * FROM tasks ORDER BY id DESC LIMIT 1').fetchone()
        if task is None:
            raise ValueError('没有可导出的监控任务')
        rows = list(db.execute('SELECT * FROM queue WHERE task_id=? ORDER BY supplier_id', (task['id'],)))
        pending = sum(r['result'] is None for r in rows)
        if not task['completed'] or pending:
            raise ValueError(f'任务未完成，仍有 {pending} 家待检查；继续监控后再导出汇总报告')
        results = []
        for row in rows:
            result = json.loads(row['result'])
            snapshot = json.loads(row['snapshot'])
            result.update(supplier_name=snapshot['name'], checked_at=row['checked_at'])
            results.append(result)
        months = int(db.execute("SELECT value FROM config WHERE key='months'").fetchone()[0])
        completed = dt.datetime.fromisoformat(task['completed']).date()
        metadata = {'task_id': task['id'], 'planned_suppliers': len(rows), 'checked_suppliers': len(results),
                    'pending_suppliers': pending, 'started': task['started'], 'completed': task['completed'],
                    'report_date': str(completed), 'next_due': str(add_months(completed, months)),
                    'frequency_months_at_export': months}
        db.commit()
    except Exception:
        db.rollback()
        raise
    path = Path(folder)
    path.mkdir(parents=True, exist_ok=True)
    (path / '检查结果.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    (path / '报告配置.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', required=True)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('status')
    sub.add_parser('import').add_argument('file')
    sub.add_parser('start').add_argument('--force', action='store_true')
    sub.add_parser('next').add_argument('--limit', type=int, default=10)
    sub.add_parser('record').add_argument('file')
    sub.add_parser('frequency').add_argument('--months', type=int, choices=(1, 3, 12), required=True)
    sub.add_parser('alerts')
    sub.add_parser('ack').add_argument('event_id', help='supplier_id:event_key:version')
    sub.add_parser('export').add_argument('folder')
    report_parser = sub.add_parser('report-input')
    report_parser.add_argument('folder')
    report_parser.add_argument('--task-id', type=int)
    args = parser.parse_args()
    db = connect(args.state)
    try:
        if args.command == 'status':
            output = status(db)
            output['pending'] = db.execute('SELECT COUNT(*) FROM queue WHERE result IS NULL').fetchone()[0]
        elif args.command == 'import':
            output = import_rows(db, args.file)
        elif args.command == 'start':
            output = start(db, args.force)
        elif args.command == 'next':
            if not 1 <= args.limit <= 100:
                raise ValueError('批次大小为 1 至 100')
            output = [{'task_id': r['task_id'], **json.loads(r['snapshot'])} for r in db.execute('SELECT * FROM queue WHERE result IS NULL ORDER BY task_id,supplier_id LIMIT ?', (args.limit,))]
        elif args.command == 'record':
            output = record(db, args.file)
        elif args.command == 'frequency':
            with db:
                db.execute("UPDATE config SET value=? WHERE key='months'", (str(args.months),))
            output = status(db)
        elif args.command == 'alerts':
            output = [{'event_id': f'{r["supplier_id"]}:{r["event_key"]}:{r["version"]}', **dict(r), 'data': json.loads(r['data'])} for r in db.execute('SELECT * FROM events WHERE unread=1 ORDER BY found_at DESC')]
        elif args.command == 'ack':
            sid, key, version = args.event_id.split(':', 1)[0], args.event_id.split(':', 1)[1].rsplit(':', 1)[0], args.event_id.rsplit(':', 1)[1]
            with db:
                changed = db.execute('UPDATE events SET unread=0 WHERE supplier_id=? AND event_key=? AND version=?', (sid, key, int(version))).rowcount
            output = {'acknowledged': changed}
        elif args.command == 'report-input':
            output = report_input(db, args.folder, args.task_id)
        else:
            output = export(db, args.folder)
        print(json.dumps(output, ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f'错误：{exc}\n')
    finally:
        db.close()


if __name__ == '__main__':
    main()
