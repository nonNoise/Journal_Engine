import mermaid from 'mermaid';
import katex from 'katex';
mermaid.initialize({startOnLoad:false,securityLevel:'strict',theme:'default',fontFamily:'Noto Sans JP, sans-serif'});
window.renderArticle = async (root=document) => {
  for(const el of root.querySelectorAll('embed-katex')) {
    const content=el.textContent;
    const target=document.createElement('span');
    katex.render(content,target,{displayMode:el.getAttribute('display-mode')==='1',throwOnError:false,trust:false});
    el.replaceWith(target);
  }
  const nodes=[...root.querySelectorAll('pre.mermaid:not([data-processed])')];
  if(nodes.length) await mermaid.run({nodes,suppressErrors:false});
};
window.articleReady=window.renderArticle().then(()=>document.fonts.ready);
