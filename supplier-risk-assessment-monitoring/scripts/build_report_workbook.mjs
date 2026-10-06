import fs from 'node:fs/promises';
import {fileURLToPath,pathToFileURL} from 'node:url';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const [input,output]=process.argv.slice(2);
if(!input||!output) throw new Error('用法：node build_report_workbook.mjs <结果JSON> <输出目录>');
const out=pathToFileURL(path.resolve(output)+path.sep);
await fs.mkdir(out,{recursive:true});
const results=JSON.parse(await fs.readFile(input,'utf8'));
if(!Array.isArray(results)||!results.length) throw new Error('结果必须为非空供应商检查数组');
if(new Set(results.map(r=>r.supplier_id)).size!==results.length) throw new Error('重复供应商编号，汇总前需去重');
const wb=Workbook.create();
const labels={sanctions:'限制名单',litigation:'诉讼',news:'负面新闻',financial:'财务',environment:'环保',esg:'ESG'};
const overview=wb.worksheets.add('监控摘要');
const rows=[['指标','数量','说明'],
 ['本轮检查供应商',results.length,'全部记录见供应商结果及检查覆盖'],
 ['存在风险事件的供应商',results.filter(r=>r.events.length).length,'按供应商去重'],
 ['高优先级事件',results.flatMap(r=>r.events).filter(e=>e.level==='high').length,'含待核实线索，需复核'],
 ['待核实事件',results.flatMap(r=>r.events).filter(e=>e.verification==='pending').length,'不等同于已确认违法或制裁'],
 ['主体匹配待核实',results.filter(r=>r.identity_status!=='confirmed').length,'见主体核实依据'],
 ['有来源不可用或无公开数据的供应商',results.filter(r=>Object.values(r.coverage).some(c=>c.status!=='checked')).length,'checked也仅表示已检查记录来源']];
overview.getRange('A1:C7').values=rows;
overview.getRange('A1:A7').format.columnWidth=42;
overview.getRange('B1:B7').format.columnWidth=12;
overview.getRange('C1:C7').format.columnWidth=52;
overview.getRange('A1:C7').format.rowHeight=38;
const suppliers=wb.worksheets.add('供应商结果');
suppliers.getRange('A1').write([['供应商编号','供应商名称','主体核实状态','风险事件数','高优先级事件数','待核实事件数','主体核实依据'],...results.map(r=>[String(r.supplier_id),r.supplier_name||'未提供名称',r.identity_status==='confirmed'?'已核实':'待核实',r.events.length,r.events.filter(e=>e.level==='high').length,r.events.filter(e=>e.verification==='pending').length,r.identity_basis])]);
const events=wb.worksheets.add('预警明细');
events.getRange('A1').write([['供应商编号','供应商名称','类别','优先级','核实状态','事件日期','事件摘要','判断依据','建议处置','证据链接'],...results.flatMap(r=>r.events.map(e=>[String(r.supplier_id),r.supplier_name||'未提供名称',labels[e.category],({high:'高',medium:'中',low:'低'})[e.level],e.verification==='pending'?'待核实':'已核实',e.event_date,e.summary,e.reason,e.recommendation,e.url]))]);
events.getRange('A1:F1').format.columnWidth=18;
events.getRange('G1:J1').format.columnWidth=55;
events.getUsedRange().format.wrapText=true;
events.getUsedRange().format.rowHeight=110;
const coverage=wb.worksheets.add('检查覆盖');
coverage.getRange('A1').write([['供应商编号','供应商名称','类别','覆盖状态','检查说明','来源'],...results.flatMap(r=>Object.entries(r.coverage).map(([k,v])=>[String(r.supplier_id),r.supplier_name||'未提供名称',labels[k],v.status,v.note,v.sources.join('\n')]))]);
coverage.getUsedRange().format.wrapText=true;
coverage.getUsedRange().format.rowHeight=110;
coverage.getRange('A1:D1').format.columnWidth=20;
coverage.getRange('E1:F1').format.columnWidth=70;
suppliers.getUsedRange().format.wrapText=true;
suppliers.getUsedRange().format.columnWidth=25;
suppliers.getUsedRange().format.rowHeight=70;
suppliers.getRange('G1').format.columnWidth=60;
for(const s of [overview,suppliers,events,coverage]){
 const r=s.getUsedRange();r.format.font={name:'Arial',size:11};
 s.getRangeByIndexes(0,0,1,s===events?10:s===coverage?6:s===suppliers?7:3).format={fill:'#243746',font:{bold:true,color:'#FFFFFF'},rowHeight:32};
 s.showGridLines=false;s.freezePanes.freezeRows(1);
}
wb.recalculate();
console.log((await wb.inspect({kind:'table',range:'监控摘要!A1:C7',tableMaxRows:7,tableMaxCols:3,maxChars:1800})).ndjson);
for(const [name,range] of [['监控摘要','A1:C7'],['供应商结果',`A1:G${Math.min(results.length+1,5)}`],['预警明细',`A1:J${Math.min(results.flatMap(r=>r.events).length+1,5)}`],['检查覆盖',`A1:F${Math.min(results.length*6+1,7)}`]]){
 const png=await wb.render({sheetName:name,range,scale:1,format:'png'});
 await fs.writeFile(new URL(`${name}.png`,out),new Uint8Array(await png.arrayBuffer()));
}
await (await SpreadsheetFile.exportXlsx(wb)).save(fileURLToPath(new URL('监控摘要表格.xlsx',out)));
