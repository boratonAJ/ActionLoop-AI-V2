const fs=require('fs'),path=require('path');
let ts;try{ts=require('typescript')}catch{console.error('Install the development compiler first: npm install');process.exit(1)}
const file=ts.readConfigFile('tsconfig.json',ts.sys.readFile);const cfg=ts.parseJsonConfigFileContent(file.config,ts.sys,'.');
const p=ts.createProgram(cfg.fileNames,cfg.options);const result=p.emit();const diagnostics=ts.getPreEmitDiagnostics(p).concat(result.diagnostics);
if(diagnostics.length){console.error(ts.formatDiagnosticsWithColorAndContext(diagnostics,{getCurrentDirectory:()=>process.cwd(),getCanonicalFileName:f=>f,getNewLine:()=>"\n"}));process.exit(1)}
fs.mkdirSync('dist/assets',{recursive:true});for(const f of fs.readdirSync('public'))fs.copyFileSync(path.join('public',f),path.join('dist/assets',f));
fs.copyFileSync('src/styles.css','dist/assets/styles.css');fs.copyFileSync('index.html','dist/index.html');
console.log('Built ActionLoop AI React application. All browser runtime assets are local.');
