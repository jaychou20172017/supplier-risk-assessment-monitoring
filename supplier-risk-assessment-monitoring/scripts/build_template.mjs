import fs from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool';

const out = new URL('../assets/', import.meta.url);
await fs.mkdir(out, { recursive: true });
const wb = Workbook.create();
const sheet = wb.worksheets.add('供应商输入');
const headers = ['供应商编号','供应商名称','国家或地区代码','统一社会信用代码或境外注册号','别名或英文名','采购品类','内部负责人','是否关键供应商','是否启用监控'];
sheet.getRange('A1:I1').values = [headers];
sheet.getRange('A1:I1001').format.font = {name:'Arial',size:11};
sheet.getRange('A1:I1').format = {fill:'#243746',font:{name:'Arial',size:11,bold:true,color:'#FFFFFF'},rowHeight:28};
sheet.getRange('A2:I1001').setNumberFormat('@');
sheet.getRange('A2:I1001').format.rowHeight = 22;
sheet.getRange('A1:I1001').format.columnWidth = 22;
sheet.getRange('B1:B1001').format.columnWidth = 38;
sheet.getRange('D1:E1001').format.columnWidth = 30;
sheet.getRange('H2:I1001').dataValidation = {rule:{type:'list',values:['yes','no']}};
sheet.tables.add('A1:I1001',true,'Suppliers');
sheet.freezePanes.freezeRows(1);
sheet.freezePanes.freezeColumns(2);
sheet.showGridLines = false;
const guide = wb.worksheets.add('填写说明');
const rows = [
 ['字段','填写规则'],
 ['供应商编号','必填。内部唯一编号，例如 SUP-0001；更新时保持不变。'],
 ['供应商名称','必填。供应商法定全称。'],
 ['国家或地区代码','必填。两位国家代码，如 CN、US、DE、JP。'],
 ['统一社会信用代码或境外注册号','中国企业必填统一社会信用代码；海外填写当地注册号，未知可留空。'],
 ['别名或英文名','可选。英文名、曾用名或其他别名，以分号分隔。'],
 ['采购品类','可选。采购品类。'],
 ['内部负责人','可选。内部采购负责人。'],
 ['是否关键供应商','yes/no，空白默认 no。'],
 ['是否启用监控','yes/no，空白默认 yes；停用填写 no。'],
 ['使用方式','在供应商输入页第 2 行开始填写；不要改动字段名。模板支持 1000 行，可继续扩展。'],
 ['标识格式','编号与注册号以文本填写，保留前导零。模板无真实供应商或虚构风险数据。']
];
guide.getRange('A1:B12').values=rows;
guide.getRange('A1:B12').format.font={name:'Arial',size:11};
guide.getRange('A1:A12').format.columnWidth=24;
guide.getRange('B1:B12').format.columnWidth=88;
guide.getRange('A1:B12').format.rowHeight=32;
guide.getRange('B2:B12').format.wrapText=true;
guide.getRange('A1:B1').format={fill:'#243746',font:{bold:true,color:'#FFFFFF'}};
guide.showGridLines=false;
wb.recalculate();
console.log((await wb.inspect({kind:'table',range:'供应商输入!A1:I3',tableMaxRows:3,tableMaxCols:9,maxChars:1500})).ndjson);
for (const name of ['供应商输入','填写说明']) {
 const png=await wb.render({sheetName:name,range:name==='供应商输入'?'A1:I8':'A1:B12',scale:1,format:'png'});
 await fs.writeFile(new URL(`${name}.png`,out),new Uint8Array(await png.arrayBuffer()));
}
await (await SpreadsheetFile.exportXlsx(wb)).save(fileURLToPath(new URL('供应商输入模板.xlsx',out)));
