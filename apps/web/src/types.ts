export type Row = Record<string, any>;
export type View = 'overview'|'teams'|'feedback'|'interventions'|'impact'|'analytics'|'governance';
export interface User { id:string; name:string; email:string; role:string; org_id:string; team_ids:string[]; }
export interface Context { period:string; team_ids:string[]; department_id:string|null; unit_id:string|null; intervention_id:string|null; revision:number; }
export interface Team extends Row { team_id:string; team:string; engagement:number|null; delta:number|null; score:number|null; absence_rate:number; productivity:number|null; }
export interface Dashboard extends Row { empty:boolean; period:string; kpis:Row[]; teams:Team[]; trend:Row[]; departments:Row[]; dimensions:Row[]; feedback:Row[]; heatmap:Row[]; quality:Row; }
export interface Bootstrap extends Row { user:User; organization:Row; teams:Row[]; departments:Row[]; units:Row[]; periods:Row[]; default_period:string; live_ai_enabled:boolean; }
export interface AgentResponse extends Row { local_answer?:AgentResponse["answer"]|null; live_status?:Row|null; learning_support?:Row|null; intent:string; context:Context; interpreted_question?:string|null; scope_label?:string; correction?:Row|null; clarification?:Row|null; answer:{summary:string; observations:string[]; possible_explanations:string[]; uncertainties:string[]; recommended_next_steps:string[]}; visualization_plan:{filters:Context; charts:Row[]; highlighted_team_ids:string[]; open_evidence:boolean}; evidence_ids:string[]; citations:Row[]; proposal:Row|null; mode:string; data:Row; }
export interface Proposal { team_id:string; title:string; problem:string; mechanism:string; owner:string; start_date:string; end_date:string; costs:Record<string,number>; evidence_ids:string[]; evaluation_plan:Row; risks:string; }
