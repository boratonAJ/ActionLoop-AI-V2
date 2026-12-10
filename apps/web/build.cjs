const fs=require('fs'),path=require('path');
let ts;try{ts=require('typescript')}catch{console.error('Install the development compiler first: npm install');process.exit(1)}
const file=ts.readConfigFile('tsconfig.json',ts.sys.readFile);const cfg=ts.parseJsonConfigFileContent(file.config,ts.sys,'.');
const p=ts.createProgram(cfg.fileNames,{...cfg.options,noEmitOnError:true});
const formatHost={getCurrentDirectory:()=>process.cwd(),getCanonicalFileName:f=>f,getNewLine:()=>"\n"};
const diagnostics=[...(file.error?[file.error]:[]),...cfg.errors,...ts.getPreEmitDiagnostics(p)];
if(diagnostics.length){console.error(ts.formatDiagnosticsWithColorAndContext(diagnostics,formatHost));process.exit(1)}
const result=p.emit();
if(result.emitSkipped||result.diagnostics.length){console.error(ts.formatDiagnosticsWithColorAndContext(result.diagnostics,formatHost));process.exit(1)}
fs.mkdirSync('dist/assets',{recursive:true});for(const f of fs.readdirSync('public'))fs.copyFileSync(path.join('public',f),path.join('dist/assets',f));
fs.writeFileSync('dist/assets/styles.css',['styles.css','reporting.css','growth.css'].filter(f=>fs.existsSync('src/'+f)).map(f=>fs.readFileSync('src/'+f,'utf8')).join('\n'));fs.copyFileSync('index.html','dist/index.html');
console.log('Built ActionLoop AI React application. All browser runtime assets are local.');
