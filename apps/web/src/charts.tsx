import type {Row} from './types.js';
export const palette=['#0c9c95','#6562d9','#e5aa2c','#3178bb','#cb6671','#77a64b','#9c68af','#49778e'];
export function fmt(value:any,digits=1):string{return typeof value==='number'&&Number.isFinite(value)?value.toLocaleString(undefined,{maximumFractionDigits:digits,minimumFractionDigits:digits}):'—'}
export function fieldLabel(key:unknown){return typeof key==='string'&&key?key.replaceAll('_',' ').replace(/^./,letter=>letter.toUpperCase()):'Unavailable';}
export function ReadableValue({value}:{value:unknown}){
 if(value==null)return <span>—</span>;
 if(Array.isArray(value))return value.length?<ul className="field-list">{value.map((item,i)=><li key={i}><ReadableValue value={item}/></li>)}</ul>:<span>None</span>;
 if(typeof value==='object'){
  const entries=Object.entries(value);
  return entries.length?<dl className="field-list">{entries.map(([key,item])=><div key={key}><dt>{fieldLabel(key)}</dt><dd><ReadableValue value={item}/></dd></div>)}</dl>:<span>No details</span>;
 }
 return <span>{typeof value==='boolean'?(value?'Yes':'No'):typeof value==='number'?value.toLocaleString(undefined,{maximumFractionDigits:4}):String(value)}</span>;
}
export function DataTable({rows,columns=Object.keys(rows[0]??{}).map(key=>({key,label:fieldLabel(key)})),summary='View accessible data table',expanded}:{rows:Row[];columns?:{key:string;label:string}[];summary?:string;expanded?:boolean}){
 return <details className="data-table" open={expanded}><summary>{summary}</summary><div className="table-scroll"><table><thead><tr>{columns.map(c=><th scope="col" key={c.key}>{c.label}</th>)}</tr></thead><tbody>{rows.map((r,i)=><tr key={i}>{columns.map(c=><td key={c.key}><ReadableValue value={r[c.key]}/></td>)}</tr>)}</tbody></table></div></details>
}
export function LineChart({data,series,x='period',title,scope,onPoint,sharedScale=false}:{data:Row[];series:{key:string;label:string;unit?:string}[];x?:string;title:string;scope?:string;onPoint?:(r:Row)=>void;sharedScale?:boolean}){
 const W=680,H=250,L=48,R=series.length>1&&!sharedScale?55:35,T=18,B=51;
 const caption=React.useId();
 if(!data.length)return <div className="empty-chart">No released observations for this view.</div>;
 const ranges=series.map(s=>{const v=data.map(r=>r[s.key]).filter(v=>typeof v==='number'&&Number.isFinite(v));let lo=Math.min(...v),hi=Math.max(...v);if(!v.length){lo=0;hi=1}const pad=Math.max(1,(hi-lo)*.18);return {lo:lo<0?lo-pad:Math.max(0,lo-pad),hi:hi+pad}});
 if(sharedScale){const lo=Math.min(...ranges.map(r=>r.lo)),hi=Math.max(...ranges.map(r=>r.hi));ranges.forEach(r=>{r.lo=lo;r.hi=hi})}
 const px=(i:number)=>L+i*(W-L-R)/Math.max(1,data.length-1);
 const py=(v:number,j:number)=>T+(H-T-B)*(1-(v-ranges[j].lo)/(ranges[j].hi-ranges[j].lo));
 const axis=x==='period'?'Reporting quarter':fieldLabel(x);
 const first=data[0][x],last=data[data.length-1][x];
 return <figure className="labeled-chart"><figcaption id={caption}><strong>{title}</strong>
  {scope&&<span>{scope} · {first===last?first:`${first} to ${last}`}</span>}
 </figcaption><svg className="line-chart" viewBox={`0 0 ${W} ${H}`} role={onPoint?'group':'img'} aria-labelledby={caption}>
  {[0,.25,.5,.75,1].map((p,i)=><g key={i}><line x1={L} x2={W-R} y1={T+p*(H-T-B)} y2={T+p*(H-T-B)} className="grid-line"/><text x={L-8} y={T+p*(H-T-B)+4} textAnchor="end">{fmt(ranges[0].hi-p*(ranges[0].hi-ranges[0].lo),0)}</text>{series.length>1&&!sharedScale&&<text x={W-R+8} y={T+p*(H-T-B)+4}>{fmt(ranges[1].hi-p*(ranges[1].hi-ranges[1].lo),0)}</text>}</g>)}
  {series.map((s,j)=>{let path='';let open=false;data.forEach((r,i)=>{if(typeof r[s.key]!=='number'){open=false;return}path+=`${open?'L':'M'}${px(i)},${py(r[s.key],j)} `;open=true});return <g key={s.key}><path d={path} fill="none" stroke={palette[j%palette.length]} strokeWidth="2.7"/>{data.map((r,i)=>typeof r[s.key]==='number'?<circle key={i} cx={px(i)} cy={py(r[s.key],j)} r={onPoint?4.2:3} fill={palette[j%palette.length]} tabIndex={onPoint?0:undefined} role={onPoint?'button':undefined} onClick={()=>onPoint?.(r)} onKeyDown={(e:KeyboardEvent)=>{if(onPoint&&(e.key==='Enter'||e.key===' ')){e.preventDefault();onPoint(r)}}}><title>{`${r[x]} · ${s.label}: ${fmt(r[s.key],2)} ${s.unit??''}`}</title></circle>:null)}</g>})}
  {data.map((r,i)=>{const stride=Math.max(1,Math.ceil(data.length/6));return i===0||i===data.length-1||(i%stride===0&&data.length-1-i>=stride)?<text key={i} x={px(i)} y={H-30} textAnchor="middle">{r[x]}</text>:null})}
  <text x={(W+L-R)/2} y={H-6} textAnchor="middle">{axis}</text>
 </svg><div className="chart-legend">{series.map((s,j)=><span key={s.key}><i style={{background:palette[j%palette.length]}}/>{s.label} {s.unit?`(${s.unit})`:''}{series.length>1?sharedScale?' · same scale':j===0?' · left axis':' · right axis':''}</span>)}</div>
 <DataTable rows={data} columns={[{key:x,label:axis},...series.map(s=>({key:s.key,label:s.unit?`${s.label} (${s.unit})`:s.label}))]}/></figure>
}
export function Bars({data,label='name',value='score',title,max,unit='',signed=false,showTable=true}:{data:Row[];label?:string;value?:string;title:string;max?:number;unit?:string;signed?:boolean;showTable?:boolean}){
 const bound=max??Math.max(1,...data.map(r=>Math.abs(Number(r[value])||0)));
 return <><div className="bars" role="img" aria-label={title}>{data.length?data.map((r,i)=>{
  const number=Number(r[value])||0;
  const width=Math.min(100,Math.abs(number)/bound*100)*(signed ? 0.5 : 1);
  return <div className="bar-row" key={String(r[label])+i}><span className="bar-label" title={r[label]}>{r[label]}</span>
   <div className={`bar-track${signed?' signed-track':''}`}><div className="bar-fill" style={{
    width:`${width}%`,background:signed?'#0b756d':palette[i%palette.length],
    insetInlineStart:signed?`${number<0?50-width:50}%`:undefined,
   }}/></div><strong>{fmt(r[value],signed?2:1)}{unit}</strong>
  </div>
 }):<p className="muted">No released cells.</p>}{signed&&data.length>0&&<div className="bar-row signed-axis" aria-hidden="true"><span/><div><span>−{bound}</span><span>0</span><span>+{bound}</span></div></div>}</div>
 {showTable&&data.length>0&&<DataTable rows={data} columns={[{key:label,label:'Category'},{key:value,label:title}]}/>}</>
}
export function Scatter({data,x='engagement',y='absence_rate',title,context,xLabel='Engagement index (points out of 100)',yLabel='Absenteeism (%)',onSelect}:{data:Row[];x?:string;y?:string;title:string;context?:string;xLabel?:string;yLabel?:string;onSelect?:(r:Row)=>void}){
 const rows=data.filter(r=>typeof r[x]==='number'&&typeof r[y]==='number');const W=640,H=260,L=60,R=30,T=20,B=48;
 const caption=React.useId();
 if(!rows.length)return <div className="empty-chart">No complete released pairs.</div>;
 let xmin=Math.min(0,...rows.map(r=>r[x])),xmax=Math.max(1,...rows.map(r=>r[x]));let ymin=Math.min(0,...rows.map(r=>r[y])),ymax=Math.max(1,...rows.map(r=>r[y]));
 if(x==='engagement'){xmin=Math.max(0,Math.min(...rows.map(r=>r[x]))-5);xmax=Math.min(100,xmax+5)}else{xmin-=1;xmax+=1}
 ymin-=.2;ymax+=.2;
 const px=(v:number)=>L+(v-xmin)/(xmax-xmin)*(W-L-R);const py=(v:number)=>H-B-(v-ymin)/(ymax-ymin)*(H-T-B);
 return <figure className="labeled-chart"><figcaption id={caption}><strong>{title}</strong>{context&&<span>{context}</span>}</figcaption>
  <svg className="scatter-chart" viewBox={`0 0 ${W} ${H}`} role={onSelect?'group':'img'} aria-labelledby={caption}>
 {[0,.25,.5,.75,1].map((v,i)=><g key={i}><line className="grid-line" x1={L} x2={W-R} y1={T+v*(H-T-B)} y2={T+v*(H-T-B)}/><text x={L-8} y={T+v*(H-T-B)+4} textAnchor="end">{fmt(ymax-v*(ymax-ymin),1)}</text><text x={L+v*(W-L-R)} y={H-B+20} textAnchor="middle">{fmt(xmin+v*(xmax-xmin),0)}</text></g>)}
 {xmin<0&&xmax>0&&<line x1={px(0)} x2={px(0)} y1={T} y2={H-B} stroke="#91a5b7" strokeDasharray="4 4"/>}{ymin<0&&ymax>0&&<line x1={L} x2={W-R} y1={py(0)} y2={py(0)} stroke="#91a5b7" strokeDasharray="4 4"/>}
 {rows.map((r,i)=><circle key={r.team_id??i} cx={px(r[x])} cy={py(r[y])} r={6} fill={(r.score??0)>=35?'#df9c23':'#159e99'} opacity=".75" tabIndex={onSelect?0:undefined} role={onSelect?'button':undefined} onClick={()=>onSelect?.(r)} onKeyDown={(e:KeyboardEvent)=>{if(onSelect&&(e.key==='Enter'||e.key===' ')){e.preventDefault();onSelect(r)}}}><title>{`${r.team??r.team_id}: ${xLabel} ${fmt(r[x],2)}; ${yLabel} ${fmt(r[y],2)}`}</title></circle>)}
 <text x={(W+L-R)/2} y={H-4} textAnchor="middle">{xLabel}</text><text transform={`translate(13 ${(H-B)/2}) rotate(-90)`} textAnchor="middle">{yLabel}</text></svg>
 <DataTable rows={rows} columns={[{key:'team',label:'Team'},{key:x,label:xLabel},{key:y,label:yLabel}]}/></figure>
}
export interface DistributionBin {low:number;high:number;count:number;}
const rangeNumber=new Intl.NumberFormat(undefined,{maximumFractionDigits:4});

export function Histogram({data,title,unit}:{data:DistributionBin[];title:string;unit:string}){
 if(!data.length)return <p className="empty-chart">No released team values are available for this metric.</p>;
 const count=data.reduce((sum,range)=>sum+range.count,0);
 const max=Math.max(...data.map(range=>range.count));
 const suffix=unit==='%'?'%':unit==='count'?'':unit==='index'?' index points':` ${unit}`;
 const value=(number:number)=>rangeNumber.format(number)+suffix;
 const ranges=data.map(({low,high,count},i)=>({count,label:low===high?value(low):`${value(low)} to ${unit==='count'||i===data.length-1?'':'under '}${value(high)}`}));
 const mostCommon=ranges.filter(range=>range.count===max);
 const mostCommonLabel=mostCommon.length===1?mostCommon[0].label:null;
 const identical=data.length===1&&data[0].low===data[0].high;
 return <div className="distribution-chart">
  <div className="distribution-highlight">
   <div><strong>{rangeNumber.format(count)}</strong>{' '}<span>{count===1?'team included':'teams included'}</span></div>
   <div><strong>{mostCommonLabel??`${rangeNumber.format(max)} ${max===1?'team':'teams'}`}</strong>{' '}<span>{mostCommonLabel?(identical?'Recorded value':'Most common range'):'Highest count across tied ranges'}</span></div>
  </div>
  <table className="distribution-table">
   <caption className="sr-only">{title} by team in the selected quarter</caption>
   <thead><tr><th scope="col">{unit==='count'?'Incidents per team':'Team value'}</th><th scope="col">Number of teams</th></tr></thead>
   <tbody>{ranges.map(range=><tr key={range.label} data-peak={range.count===max}>
    <th scope="row">{range.label}</th>
    <td><div className="distribution-count"><span className="distribution-track" aria-hidden="true"><span style={{width:`${range.count/count*100}%`}}/></span><strong>{rangeNumber.format(range.count)}</strong></div></td>
   </tr>)}</tbody>
  </table>
 </div>;
}
export function Heatmap({rows,dimensions,onSelect}:{rows:Row[];dimensions:string[];onSelect:(id:string)=>void}){
 return <div className="heatmap-scroll"><table className="heatmap"><thead><tr><th>Team / dimension</th>{dimensions.map(d=><th key={d} title={d}>{d.replace(' and ',' & ')}</th>)}</tr></thead><tbody>{rows.map(r=><tr key={r.team_id}><th><button className="link" onClick={()=>onSelect(r.team_id)}>{r.team}</button></th>{dimensions.map(d=>{const v=r.scores[d];return <td key={d} style={{background:typeof v==='number'?`hsl(${v>=65?178:38} 53% ${96-Math.min(100,v)*.3}%)`:'#eef1f5'}} title={`${d}: ${fmt(v)}`}>{fmt(v,0)}</td>})}</tr>)}</tbody></table></div>
}
