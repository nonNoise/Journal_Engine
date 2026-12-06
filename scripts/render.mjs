import {render} from './custom-markdown.mjs';
let input='';for await(const chunk of process.stdin) input+=chunk;
try {const req=JSON.parse(input);process.stdout.write(JSON.stringify(await render(req.markdown,req)));}
catch(e){process.stderr.write(String(e.stack));process.exitCode=1;}
