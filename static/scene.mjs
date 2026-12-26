import { Vector3 } from "three/src/math/Vector3.js";

const scene = document.querySelector("#scene svg");
const trace = document.querySelector("#trace");
const samples = matchMedia("(max-width: 650px)").matches ? 22 : 44;

function point(x, y, z) {
  const v = new Vector3(x,y,z)
    .applyAxisAngle(new Vector3(0,1,0), -.56)
    .applyAxisAngle(new Vector3(1,0,0), .38);
  const scale = 720 / (820 - v.z);
  return [280 + v.x * scale, 195 + v.y * scale];
}

function draw(tag, attrs) {
  const node = document.createElementNS(scene.namespaceURI, tag);
  for (const [name,value] of Object.entries(attrs)) node.setAttribute(name,value);
  scene.append(node);
  return node;
}

scene.replaceChildren();
for (let lane=-4;lane<=4;lane++) {
  draw("polyline",{points:[-265,0,225].map(x=>point(x,16*lane,0)).join(" "),stroke:"currentColor",opacity:.35,fill:"none"});
}
for (const x of [-95,0,95]) {
  for (let i=0;i<samples;i++) {
    const radius=165-i*100/samples;
    const points=[];
    for(let j=0;j<=64;j++) {
      const angle=j*Math.PI/32;
      points.push(point(x,radius*Math.cos(angle),radius*Math.sin(angle)));
    }
    draw("polyline",{points:points.join(" "),stroke:x===0?"currentColor":"var(--ink)",opacity:i%6===0?.85:.24,fill:"none"});
  }
}
const packet=draw("circle",{r:9,fill:"var(--ink)",stroke:"currentColor","stroke-width":4});
function move() {
  const [x,y]=point(-265+4.9*trace.value,0,0);
  packet.setAttribute("cx",x);
  packet.setAttribute("cy",y);
  trace.setAttribute("aria-valuetext",trace.value<35?"Incoming request":trace.value<75?"Measuring response":"Recording observation");
}
trace.addEventListener("input",move);
move();
