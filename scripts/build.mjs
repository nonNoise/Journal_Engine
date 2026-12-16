import {createHash} from 'node:crypto';
import {build} from 'esbuild';
import {mkdir,cp,readFile,writeFile,readdir} from 'node:fs/promises';
const dest='app/static/vendor';await mkdir(dest,{recursive:true});
const sources=['scripts/build.mjs','package.json','package-lock.json',
 ...(await readdir('frontend')).filter(name=>name.endsWith('.js')).sort().map(name=>'frontend/'+name)];
const outputs=['editor.js','article.js'].map(name=>dest+'/'+name);
async function fingerprint(paths){
 const hash=createHash('sha256');
 for(const path of paths) hash.update(path).update(await readFile(path));
 return hash.digest('hex');
}
const sourceHash=await fingerprint(sources);
if(process.argv.includes('--if-needed')){
 let current=false;
 try{
  const info=JSON.parse(await readFile(dest+'/build-info.json','utf8'));
  current=info.sourceHash===sourceHash && info.bundleHash===await fingerprint(outputs);
 }catch(error){
  if(error.code!=='ENOENT' && !(error instanceof SyntaxError)) throw error;
 }
 if(current) process.exit(0);
 console.log('Refreshing Journal frontend...');
}
await build({entryPoints:['frontend/editor.js','frontend/article.js'],bundle:true,outdir:dest,format:'iife',target:'es2022',minify:true,legalComments:'linked'});
await cp('node_modules/zenn-content-css/lib/index.css',dest+'/zenn.css');
await cp('node_modules/katex/dist/katex.min.css',dest+'/katex.css');
await cp('node_modules/katex/dist/fonts',dest+'/fonts',{recursive:true});
await mkdir(dest+'/files',{recursive:true});
for(const file of await readdir('node_modules/@fontsource/noto-sans-jp/files')) {
 if(file.endsWith('-400-normal.woff2')) await cp('node_modules/@fontsource/noto-sans-jp/files/'+file,dest+'/files/'+file);
}
await cp('node_modules/@fontsource/noto-sans-jp/400.css',dest+'/font.css');
const lock=JSON.parse(await readFile('package-lock.json','utf8'));
let report='# Third-party dependencies\n\nVersions are locked by package-lock.json and requirements.lock.txt.\n\n| Package | Version | License |\n|---|---|---|\n';
await mkdir(dest+'/licenses',{recursive:true});
for(const [path,pkg] of Object.entries(lock.packages)) {
 if(!path)continue;
 report+=`| ${path.replace(/^node_modules\//,'')} | ${pkg.version} | ${pkg.license||'See distributed license'} |\n`;
 for(const file of await readdir(path).catch(()=>[])) if(/^(license|copying|ofl)(\.|$)/i.test(file)) await cp(path+'/'+file,dest+'/licenses/'+path.replaceAll('/','_')+'_'+file).catch(()=>{});
}
await mkdir('docs/licenses',{recursive:true});
await writeFile('docs/licenses/THIRD_PARTY_LICENSES.md',report);

await writeFile(dest+'/build-info.json',JSON.stringify({built_at:new Date().toISOString(),sourceHash,bundleHash:await fingerprint(outputs)}));
