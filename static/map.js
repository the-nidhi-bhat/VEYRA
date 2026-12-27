(() => {
 const reduced=matchMedia('(prefers-reduced-motion: reduce)');
 const polys=[
 [[-168,66],[-155,72],[-125,69],[-105,72],[-81,69],[-94,58],[-82,52],[-75,62],[-55,49],[-68,45],[-81,31],[-81,25],[-88,30],[-97,27],[-95,18],[-87,21],[-83,10],[-77,8],[-91,14],[-106,21],[-117,33],[-125,48],[-135,57],[-151,61],[-164,55],[-158,62]], [[-72,77],[-44,83],[-18,76],[-43,59],[-51,65]],
 [[-81,8],[-71,12],[-51,4],[-49,0],[-35,-6],[-40,-20],[-58,-38],[-66,-55],[-74,-49],[-71,-21],[-81,-5]],
 [[-11,36],[-8,44],[-1,49],[7,54],[16,58],[26,63],[39,68],[53,61],[66,59],[80,66],[96,72],[116,70],[136,61],[153,58],[164,49],[151,42],[140,37],[130,33],[123,25],[116,18],[108,10],[101,5],[104,1],[98,15],[90,22],[78,7],[69,23],[59,26],[48,14],[40,30],[30,36],[20,41],[15,38],[8,45],[0,43]], [[-8,50],[-5,59],[1,51]], [[96,5],[108,-6],[115,-8],[105,-7]], [[109,5],[118,6],[116,-4],[109,-3]],
 [[-17,35],[-7,37],[4,36],[15,33],[25,31],[34,27],[40,15],[49,5],[43,-11],[39,-18],[34,-25],[29,-34],[20,-35],[14,-30],[10,-18],[7,-5],[2,5],[-8,5],[-16,14]],
 [[112,-11],[120,-14],[130,-12],[137,-16],[145,-20],[151,-27],[148,-36],[140,-39],[131,-36],[122,-33],[115,-27]],
 [[47,-13],[50,-17],[49,-25],[46,-16]], [[130,32],[135,35],[140,40],[144,44],[141,36],[135,34]]
 ];
 const inside=(x,y)=>polys.some(poly=>{let v=false;for(let i=0,j=poly.length-1;i<poly.length;j=i++){const [a,b]=poly[i],[c,d]=poly[j];if((b>y)!==(d>y)&&x<(c-a)*(y-b)/(d-b)+a)v=!v;}return v;});
 function init(canvas) {
   const ctx = canvas?.getContext('2d');
   if (!ctx) return;
   const layer = document.createElement('canvas');
   const base = layer.getContext('2d');
   let visible = false, timer, points = [];
   function draw() {
     clearTimeout(timer);
     if (!visible || document.hidden || !points.length) return;
     ctx.clearRect(0,0,canvas.width,canvas.height);
     ctx.drawImage(layer,0,0);
     ctx.fillStyle = ctx.strokeStyle = getComputedStyle(canvas).color;
     points.forEach(([x,y],i) => {
       const phase = reduced.matches ? .35 : (performance.now()/3200+i*.23)%1;
       ctx.globalAlpha = 1;
       ctx.beginPath();
       ctx.arc(x,y,3,0,7);
       ctx.fill();
       ctx.globalAlpha = 1-phase;
       ctx.beginPath();
       ctx.arc(x,y,4+phase*12,0,7);
       ctx.stroke();
     });
     ctx.globalAlpha = 1;
     if (!reduced.matches) timer = setTimeout(draw,50);
   }
   function rebuild() {
     const w = canvas.width = layer.width = Math.min(1600,canvas.clientWidth*2);
     const h = canvas.height = layer.height = Math.min(1100,canvas.clientHeight*2);
     if (!w || !h) return;
     const scale = Math.min(w/360,h/156);
     const project = (x,y) => [w/2+x*scale,h/2+(12-y)*scale];
     const tint = base.createLinearGradient(0,0,w,h);
     tint.addColorStop(0,'#55545a');
     tint.addColorStop(.65,document.documentElement.dataset.theme==='light'?'#393939':'#eb783c');
     tint.addColorStop(1,'#646469');
     base.fillStyle = tint;
     base.beginPath();
     let count = 0;
     for(let y=-55;y<=82;y+=1.45) for(let x=-170;x<170;x+=1.45) {
       if (!inside(x,y)) continue;
       const [a,b] = project(x,y);
       base.moveTo(a+scale*.36,b);
       base.arc(a,b,scale*.36,0,Math.PI*2);
       count++;
     }
     base.fill();
     canvas.dataset.dotCount = String(count);
     points = [[-110,41],[-52,-13],[9,49],[80,22],[137,-26]].map(pair=>project(...pair));
     base.strokeStyle = getComputedStyle(canvas).color;
     base.lineWidth = 2;
     base.globalAlpha = .65;
     for(const [a,b] of [[0,2],[1,2],[2,3],[3,4]]) {
       const [x,y] = points[a], [u,v] = points[b];
       base.beginPath();
       base.moveTo(x,y);
       base.quadraticCurveTo((x+u)/2,Math.min(y,v)-scale*34,u,v);
       base.stroke();
     }
     draw();
   }
   new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;draw();}).observe(canvas);
   new ResizeObserver(rebuild).observe(canvas);
   window.addEventListener('veyra-theme',rebuild);
   document.addEventListener('visibilitychange',draw);
   reduced.addEventListener('change',draw);
 }
 document.querySelectorAll('.world-map,.workspace-map').forEach(init);
})();
