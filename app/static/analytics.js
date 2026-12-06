(() => {
 const tag=document.currentScript;
 const id=tag?.dataset.measurementId||'';
 const host=location.hostname;
 if(!/^(?:GTM|G)-[A-Z0-9]{4,32}$/.test(id)||!/^https?:$/.test(location.protocol)||host==='localhost'||host.endsWith('.localhost')||host==='[::1]'||host.startsWith('127.'))return;
 if(tag.dataset.baseUrl){try{if(location.origin!==new URL(tag.dataset.baseUrl).origin)return;}catch{return;}}
 window.dataLayer=window.dataLayer||[];
 window.gtag=window.gtag||function(){window.dataLayer.push(arguments);};
 window.gtag('js',new Date());
 const isContainer=id.startsWith('GTM-');
 if(isContainer)window.dataLayer.push({'gtm.start':Date.now(),event:'gtm.js'});
 else window.gtag('config',id);
 const script=document.createElement('script');script.async=true;
 script.src='https://www.googletagmanager.com/'+(isContainer?'gtm.js':'gtag/js')+'?id='+encodeURIComponent(id);
 document.head.append(script);
})();
