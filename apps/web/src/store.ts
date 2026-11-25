import type {Context, View, AgentResponse, Proposal, Row} from './types.js';
export interface State {
 view:View; context:Context; beforeAgent:Context|null; result:AgentResponse|null;
 proposal:Proposal|null; selectedIntervention:string|null; evidence:Row|null;
 questionRequest:{id:number;text:string}|null; toast:string|null; refreshTick:number;
}
const initial:State={view:'overview',context:{period:'2026-Q3',team_ids:[],department_id:null,unit_id:null,intervention_id:null,revision:0},beforeAgent:null,result:null,proposal:null,selectedIntervention:null,evidence:null,questionRequest:null,toast:null,refreshTick:0};
let state:State=structuredClone(initial);
const listeners=new Set<()=>void>();
export const getState=()=>state;
export function setState(patch:Partial<State>){state={...state,...patch};listeners.forEach(f=>f());}
export function useStore():State { return React.useSyncExternalStore(cb=>{listeners.add(cb);return()=>listeners.delete(cb)},getState); }
export function filters(patch:Partial<Context>){setState({context:{...state.context,...patch,revision:state.context.revision+1}});}
export function resetFilters(){filters({team_ids:[],department_id:null,unit_id:null,intervention_id:null});setState({beforeAgent:null,result:null});}
export function restoreFilters(){if(state.beforeAgent){setState({context:{...state.beforeAgent,revision:state.context.revision+1},beforeAgent:null,result:null});}}
export function applyAgent(result:AgentResponse){
 if(result.context.revision!==state.context.revision){setState({toast:'The answer is available, but your filters changed while it was running. No stale chart changes were applied.'});return false;}
 if(result.clarification){setState({result});return true;}
 setState({beforeAgent:state.beforeAgent??structuredClone(state.context),result,context:{...result.visualization_plan.filters,revision:state.context.revision+1}});
 if(result.intent==='attention'||result.intent==='recommendation')setState({view:'teams'});
 else if(result.intent==='association'||result.intent==='quadrant')setState({view:'analytics'});
 else if(result.intent==='feedback')setState({view:'feedback'});
 else if(result.intent==='evaluation'||result.intent==='learning')setState({view:'impact'});
 return true;
}
export function askQuestion(text:string){setState({questionRequest:{id:Date.now(),text}});}
export function refresh(){setState({refreshTick:state.refreshTick+1});}
export function toast(message:string){setState({toast:message});}
export function clearStore(){state=structuredClone(initial);listeners.forEach(f=>f());}
export function query(context:Context):string {
 const q=new URLSearchParams({period:context.period});
 if(context.team_ids.length)q.set('team_ids',context.team_ids.join(','));
 if(context.department_id)q.set('department_id',context.department_id);
 if(context.unit_id)q.set('unit_id',context.unit_id);
 return q.toString();
}
