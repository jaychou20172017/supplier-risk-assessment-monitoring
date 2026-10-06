"""Build an offline candidate payload. No network or remote difference calculation."""
import argparse
import datetime as dt
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def timestamp(value):
    if not value or value == 'unknown':
        return None
    parsed = dt.datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone(dt.timedelta(hours=8)))
    return int(parsed.timestamp() * 1000)


def build(db, mapping):
    output = {key: [] for key in ('suppliers', 'checks', 'events')}
    suppliers = {r['id']: json.loads(r['data']) for r in db.execute('SELECT * FROM suppliers ORDER BY id')}
    for row in suppliers.values():
        config = mapping['tables']['suppliers']
        fields = {chinese: row.get(key, '') for key, chinese in config['fields'].items()}
        for flag in ('critical', 'enabled'):
            fields[config['fields'][flag]] = config['boolean_options'][row[flag]]
        output['suppliers'].append({'fields': fields})
    for row in db.execute('SELECT * FROM queue ORDER BY task_id,supplier_id'):
        snapshot = json.loads(row['snapshot'])
        result = json.loads(row['result']) if row['result'] else None
        fields = {'检查编号': f'{row["task_id"]}:{row["supplier_id"]}', '任务编号': str(row['task_id']),
                  '供应商编号': row['supplier_id'], '供应商名称': snapshot['name'],
                  '检查状态': '已完成' if result else '待检查', '供应商快照': dump(snapshot)}
        if result:
            fields['检查结果'] = dump(result)
            # A checked category alone does not prove complete source coverage.
            fields['覆盖情况'] = '部分' if any(c.get('status') == 'checked' for c in result['coverage'].values()) else '信息不足'
        if row['checked_at']:
            fields['检查时间'] = timestamp(row['checked_at'])
        output['checks'].append({'fields': fields})
    for row in db.execute('SELECT * FROM events ORDER BY supplier_id,event_key,version'):
        event = json.loads(row['data'])
        config = mapping['tables']['events']
        fields = {'事件编号': dump([row['supplier_id'], row['event_key'], row['version']]),
                  '供应商编号': row['supplier_id'], '供应商名称': suppliers.get(row['supplier_id'], {}).get('name', ''),
                  '事件唯一标识': row['event_key'], '版本': row['version'],
                  '风险类别': config['category_options'][event['category']],
                  '风险等级': config['level_options'][event['level']],
                  '核实状态': config['verification_options'].get(event.get('verification'), '信息不足'),
                  '事件标题': event['summary'], '事件摘要': dump(event),
                  '来源链接': {'text': event['source'], 'link': event['url']},
                  '发现时间': timestamp(row['found_at']), '是否未读': bool(row['unread'])}
        # event_date is not necessarily a publication date; preserve it in summary only.
        output['events'].append({'fields': fields})
    return {'mode': 'offline_preview', 'remote_compared': False, 'data_uploaded': False,
            'counts': {key: len(value) for key, value in output.items()},
            'notes': ['候选全量数据，不是远端差异；实际新增或更新待远端比对。',
                      '处理状态、处理备注不进入更新字段；新增时再设置待处理。',
                      '事件日期保留在摘要，不误填发布日期；下次应检查日期暂不推算。'],
            'tables': {key: {'table_id': mapping['tables'][key]['table_id'], 'records': value} for key, value in output.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--mapping', type=Path, default=ROOT / 'references/feishu-field-mapping.json')
    args = parser.parse_args()
    mapping = json.loads(args.mapping.read_text(encoding='utf-8'))
    path = (args.state / 'monitor.sqlite3').resolve()
    db = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    try:
        db.execute('BEGIN')
        preview = build(db, mapping)
    finally:
        db.close()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(preview, ensure_ascii=False, indent=2), encoding='utf-8')
    print(dump({'counts': preview['counts'], 'remote_compared': False, 'data_uploaded': False}))


if __name__ == '__main__':
    main()
