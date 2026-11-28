export const sessionKeys={assessment:"legacylift-assessment-v1",entry:"legacylift-demo-entry",sidebar:"legacylift-sidebar"};
export type Assessment={company:string;industry:string;project:string;legacy:string;age:string;architecture:string;stack:string;target:string;repository:string;docs:string[];completed:boolean};
export const initialAssessment:Assessment={company:"",industry:"",project:"",legacy:"",age:"",architecture:"",stack:"",target:"",repository:"",docs:[],completed:false};
export function readAssessment():Assessment|null{try{const raw=sessionStorage.getItem(sessionKeys.assessment);if(!raw)return null;const a=JSON.parse(raw);return {...initialAssessment,...a,docs:Array.isArray(a.docs)?a.docs:[]}}catch{return null}}
export function saveAssessment(a:Assessment){sessionStorage.setItem(sessionKeys.assessment,JSON.stringify(a))}
