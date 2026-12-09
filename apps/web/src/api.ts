import type {User} from './types.js';
let token='';let user:User|null=null;let renewing:Promise<boolean>|null=null;
export const principal=()=>user;
export function setSession(access:string,u:User){token=access;user=u;}
export function clearSession(){token='';user=null;cache.clear();}
export async function renew():Promise<boolean>{
 if(renewing)return renewing;
 renewing=(async()=>{try{const r=await fetch('/api/v1/auth/refresh',{method:'POST',credentials:'include',headers:{'X-Requested-With':'ActionLoop'}});if(!r.ok)return false;const p=await r.json();setSession(p.access_token,p.user);return true}catch{return false}finally{renewing=null}})();
 return renewing;
}
export class APIError extends Error{constructor(message:string,public status:number){super(message)}}
export async function api<T=any>(path:string, options:RequestInit={}, retried=false):Promise<T>{
 const headers:Record<string,string>={'X-Requested-With':'ActionLoop',...(options.headers as Record<string,string>??{})};
 if(token)headers.Authorization='Bearer '+token;
 if(options.body && !(options.body instanceof FormData))headers['Content-Type']='application/json';
 const r=await fetch('/api/v1'+path,{...options,headers,credentials:'include'});
 if(r.status===401 && !retried && (path==='/auth/logout'||!path.startsWith('/auth/')) && await renew())return api<T>(path,options,true);
 if(!r.ok){let detail:any;try{detail=(await r.json()).detail}catch{detail='Request failed.'}
  const message=typeof detail==='string'?detail:Array.isArray(detail)?detail.map((d:any)=>d.msg??String(d)).join('; '):JSON.stringify(detail);
  throw new APIError(message,r.status);
 }
 if(r.status===204)return undefined as T;
 return r.json() as Promise<T>;
}
export const post=<T=any>(path:string,body?:unknown)=>api<T>(path,{method:'POST',body:body===undefined?undefined:JSON.stringify(body)});
export async function download(path:string,name:string){
 const r=await fetch('/api/v1'+path,{headers:{Authorization:'Bearer '+token},credentials:'include'});
 if(!r.ok)throw new APIError('Export failed. Refresh your session and retry.',r.status);
 const url=URL.createObjectURL(await r.blob());const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
const cache=new Map<string,{data:unknown;time:number}>();
export function useQuery<T>(path:string|null,refreshTick=0,refreshInterval=0):{data:T|null;loading:boolean;error:string|null;reload:()=>void}{
 const [version,setVersion]=React.useState(0);
 const key=(user?.id??'public')+'|'+path;
 const [state,setState]=React.useState<{key:string;data:T|null;loading:boolean;error:string|null}>({key,data:null,loading:!!path,error:null});
 React.useEffect(()=>{
  if(!path){setState({key,data:null,loading:false,error:null});return;}
  const c=new AbortController();let live=true;let pending=false;const hit=cache.get(key);
  setState({key,data:hit?.data as T??null,loading:true,error:null});
  async function load(background=false){
   if(pending||!live)return;
   pending=true;
   try{
    const data=await api<T>(path!,{signal:c.signal,cache:refreshInterval?'no-store':undefined});
    if(live){cache.set(key,{data,time:Date.now()});setState({key,data,loading:false,error:null})}
   }catch(e:any){
    if(live&&e.name!=='AbortError'){
     const accessLost=e instanceof APIError&&[401,403,404].includes(e.status);
     if(accessLost)cache.delete(key);
     if(!background||accessLost)setState({key,data:null,loading:false,error:e.message});
    }
   }finally{pending=false}
  }
  void load();
  const updateVisible=()=>{if(!document.hidden)void load(true)};
  const timer=refreshInterval?window.setInterval(updateVisible,refreshInterval):null;
  if(refreshInterval)document.addEventListener('visibilitychange',updateVisible);
  return()=>{
   live=false;c.abort();
   if(timer!==null)window.clearInterval(timer);
   if(refreshInterval)document.removeEventListener('visibilitychange',updateVisible);
  };
 },[path,key,refreshTick,version,refreshInterval]);
 return {...(state.key===key?state:{data:null,loading:!!path,error:null}),reload:()=>setVersion(v=>v+1)};
}
