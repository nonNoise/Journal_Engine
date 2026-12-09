import {build} from 'esbuild';
import {mkdir,cp,readFile,writeFile,readdir} from 'node:fs/promises';
const dest='app/static/vendor';await mkdir(dest,{recursive:true});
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

await writeFile(dest+'/build-info.json',JSON.stringify({built_at:new Date().toISOString()}));
