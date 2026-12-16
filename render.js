// usage: node render.js index.html mode outdir [timesFile]
// mode=intervals -> prints JSON of tween intervals; mode=shots -> screenshots at times
const puppeteer=require(process.env.PUPPETEER_CORE||'/home/user/workspace/hf-runtime/cli/node_modules/puppeteer-core');
const fs=require('fs');
const EXE=process.env.CHROME_EXE||'/home/user/.cache/hyperframes/chrome/chrome-headless-shell/linux-152.0.7977.30/chrome-headless-shell-linux64/chrome-headless-shell';
(async()=>{
 const [,,html,mode,outdir,timesFile]=process.argv;
 const b=await puppeteer.launch({protocolTimeout:600000,executablePath:EXE,args:['--no-sandbox','--disable-gpu','--font-render-hinting=none','--force-color-profile=srgb']});
 const p=await b.newPage(); await p.setViewport({width:1920,height:1080,deviceScaleFactor:1});
 await p.goto('file://'+html,{waitUntil:'load'}); await p.evaluate(()=>document.fonts.ready);
 if(mode==='intervals'){
   const iv=await p.evaluate(()=>{const tl=window.__timelines.main;return tl.getChildren(true,true,false).map(t=>[t.startTime(),t.startTime()+t.duration()]);});
   fs.writeFileSync(outdir,JSON.stringify(iv));
 } else {
   const lines=fs.readFileSync(timesFile,'utf8').trim().split('\n');
   const t0=Date.now();
   for(const ln of lines){
     const [name,t]=ln.split(' ');
     await p.evaluate(t=>{window.__timelines.main.seek(t,false);},Number(t));
     await p.screenshot({path:`${outdir}/${name}.png`,omitBackground:true,optimizeForSpeed:true});
   }
   console.log('shots',lines.length,'ms',Date.now()-t0);
 }
 await b.close();
})();
