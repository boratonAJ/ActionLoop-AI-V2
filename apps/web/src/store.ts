import type {Context, View, AgentResponse, DashboardContext, GrowthContext, Proposal, Row} from './types.js';
export type OnboardingContext = {dataset_id:string|null;version:number|null};
export interface State {
 view:View; context:Context; beforeAgent:Context|null; result:AgentResponse|null;
 proposal:Proposal|null; selectedIntervention:string|null; selectedEvaluation:string|null; evidence:Row|null;
 selectedInsight:string|null; learningEvaluation:string|null;
 onboardingContext:OnboardingContext|null;
 questionRequest:({id:number;text:string;draft?:boolean}|{id:number;dashboard:DashboardContext}|{id:number;growth:GrowthContext;text:string}|{id:number;focus:true})|null; toast:string|null; refreshTick:number;
}
const initial:State={view:'overview',context:{period:'2026-Q3',team_ids:[],department_id:null,unit_id:null,intervention_id:null,revision:0},beforeAgent:null,result:null,proposal:null,selectedIntervention:null,selectedEvaluation:null,selectedInsight:null,learningEvaluation:null,evidence:null,onboardingContext:null,questionRequest:null,toast:null,refreshTick:0};
let state:State=structuredClone(initial);
let nextQuestionId=0;
const listeners=new Set<()=>void>();
export const getState=()=>state;
export function setState(patch:Partial<State>){state={...state,...patch};listeners.forEach(f=>f());}
export function useStore():State { return React.useSyncExternalStore(cb=>{listeners.add(cb);return()=>listeners.delete(cb)},getState); }
export function filters(patch:Partial<Context>){setState({context:{...state.context,...patch,revision:state.context.revision+1}});}
export function resetFilters(){filters({team_ids:[],department_id:null,unit_id:null,intervention_id:null});setState({beforeAgent:null,result:null});}
export function restoreFilters(){if(state.beforeAgent){setState({context:{...state.beforeAgent,revision:state.context.revision+1},beforeAgent:null,result:null});}}
export function applyAgent(result:AgentResponse){
 if(result.context.revision!==state.context.revision){setState({toast:'The answer is available, but your filters changed while it was running. No stale chart changes were applied.'});return false;}
 if(result.growth_context){setState({result,view:'growth'});return true;}
 if(result.dashboard_context||result.clarification||result.intent==='guidance'||result.intent==='onboarding'||result.intent==='abstain'){setState({result});return true;}
 setState({beforeAgent:state.beforeAgent??structuredClone(state.context),result,context:{...result.visualization_plan.filters,revision:state.context.revision+1}});
 if(result.intent==='attention'||result.intent==='recommendation')setState({view:'teams'});
 else if(result.intent==='association'||result.intent==='quadrant')setState({view:'analytics'});
 else if(result.intent==='feedback')setState({view:'feedback'});
 else if(result.intent==='evaluation')setState({view:'impact',selectedEvaluation:null,learningEvaluation:null});
 else if(result.intent==='learning')setState({view:'impact'});
 else if(result.intent==='accountability')setState({view:'reporting'});
 else if(result.intent==='growth')setState({view:'growth'});
 return true;
}
export function focusAssistant(){setState({questionRequest:{id:++nextQuestionId,focus:true}});}
export function askQuestion(text:string,draft=false){setState({questionRequest:{id:++nextQuestionId,text,draft}});}
export function askGrowth(text:string,scope:{measure_id:string;wave_ids:string[];team_ids?:string[]}){
 if(scope.team_ids)filters({team_ids:scope.team_ids});
 setState({questionRequest:{id:++nextQuestionId,text,growth:{measure_id:scope.measure_id,wave_ids:scope.wave_ids,filters:state.context}}});
}
export function askDashboard(item:Omit<DashboardContext,'filters'>){
 setState({questionRequest:{id:++nextQuestionId,dashboard:{...item,filters:state.context}}});
}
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
