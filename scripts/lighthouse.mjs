// Optional developer tool; it never changes server configuration or submits URLs.
import {resolve,dirname} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {mkdir,writeFile,access} from 'node:fs/promises';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const [url,id]=process.argv.slice(2);
if(!url||!id||! /^[a-zA-Z0-9_-]{1,100}$/.test(id))throw new Error('Usage: node scripts/lighthouse.mjs HTTPS_URL ARTICLE_ID');
const target=new URL(url);
if(target.protocol!=='https:'&&!(['localhost','127.0.0.1'].includes(target.hostname)&&target.protocol==='http:'))throw new Error('Use HTTPS or a local HTTP test server.');
let base=resolve(root,'scripts/lighthouse/node_modules');
try{await access(resolve(base,'lighthouse/core/index.js'));}catch{base=resolve(root,'.runtime/lighthouse/node_modules');}
try{await access(resolve(base,'lighthouse/core/index.js'));}catch{throw new Error('Install the optional tool first: npm ci --prefix scripts/lighthouse');}
const {default:lighthouse}=await import(pathToFileURL(resolve(base,'lighthouse/core/index.js')));
const launcher=await import(pathToFileURL(resolve(base,'chrome-launcher/dist/index.js')));
const chrome=await launcher.launch({chromeFlags:['--headless','--disable-gpu'],...(process.env.CHROME_PATH?{chromePath:process.env.CHROME_PATH}:{})});
try{
 const result=await lighthouse(url,{port:chrome.port,output:['html','json'],onlyCategories:['performance','accessibility','best-practices','seo'],logLevel:'error'});
 if(!result)throw new Error('Lighthouse did not return a report.');
 const directory=resolve(root,'reports',id);await mkdir(directory,{recursive:true});
 await writeFile(resolve(directory,'lighthouse-report.html'),result.report[0]);
 await writeFile(resolve(directory,'lighthouse-report.json'),result.report[1]);
 console.log(JSON.stringify({reports:directory,scores:Object.fromEntries(Object.entries(result.lhr.categories).map(([k,v])=>[k,v.score])),runtimeError:result.lhr.runtimeError||null}));
}finally{await chrome.kill();}
