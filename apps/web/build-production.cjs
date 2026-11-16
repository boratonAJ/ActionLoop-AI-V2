const {execFileSync}=require('node:child_process');
const fs=require('node:fs');
async function build(){
  execFileSync(process.execPath,['build.cjs'],{stdio:'inherit'});
  await require('esbuild').build({entryPoints:['runtime-entry.js'],bundle:true,minify:true,format:'iife',platform:'browser',
    define:{'process.env.NODE_ENV':'"production"'},outfile:'dist/assets/react-runtime.js',legalComments:'eof'});
  fs.writeFileSync('dist/assets/runtime-version.json',JSON.stringify({react:require('react/package.json').version,react_dom:require('react-dom/package.json').version,build:'npm production bundle'},null,2));
  fs.copyFileSync('node_modules/react/LICENSE','dist/assets/REACT_LICENSE.txt');
  fs.copyFileSync('node_modules/react-dom/LICENSE','dist/assets/REACT_DOM_LICENSE.txt');
  console.log('Production React bundle created with pinned npm dependencies.');
}
build().catch(e=>{console.error(e);process.exit(1)});
