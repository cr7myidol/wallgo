# 브라우저 함수

페이지에 javascript_tool 로 한 번 넣는다(새로고침하면 다시).

## wallgo.app (방 만들기 → 120초 · AI와 두기 · 난이도 → 만들기, 나는 빨강)

```js
window.__sleep=ms=>new Promise(r=>setTimeout(r,ms));
window.__cell=(x,y)=>document.querySelectorAll('.board .row')[y].children[x];
window.__read=()=>{const rows=[...document.querySelectorAll('.board .row')];const pcs=[],other=[];rows.forEach((row,y)=>[...row.children].forEach((cell,x)=>{const ci=cell.querySelector('svg.piece circle');if(ci){const f=ci.getAttribute('fill')||'';pcs.push({x,y,c:/red/i.test(f)?'r':'b'});}[...cell.children].filter(e=>!e.classList.contains('piece')).forEach(e=>other.push({x,y,cls:String(e.className.baseVal??e.className)}));}));return{pcs,other};};
window.__state=()=>{const r=__read();const D={top:0,bottom:1,left:2,right:3};const walls=r.other.filter(o=>o.cls.includes('wall-')&&!o.cls.includes('cand')).map(o=>[o.x,o.y,D[o.cls.match(/wall-(top|bottom|left|right)/)[1]]]);const t=document.querySelector('main').innerText;return JSON.stringify({pieces:r.pcs,walls,placing:[],turn:/당신의 턴/.test(t)?'r':'b',me:'r',time:25,over:/게임 종료|승리|패배/.test(t)});};
window.__wall=(x,y,d)=>{const e=__cell(x,y).querySelector('.wall-'+['top','bottom','left','right'][d]+'-cand');if(e)e.click();return !!e;};
window.__play=async(fx,fy,tx,ty,d)=>{__cell(fx,fy).click();await __sleep(400);if(fx!==tx||fy!==ty||!__cell(tx,ty).querySelector('.wall-cand')){__cell(tx,ty).click();await __sleep(500);}if(!__wall(tx,ty,d))return 'NO WALL CAND';await __sleep(1500);for(let i=0;i<60;i++){const t=document.querySelector('main').innerText;if(/당신의 턴|게임 종료/.test(t))break;await __sleep(1000);}return __state();};
```

- 배치 단계: `__cell(x,y).click()`. advise.py 에 `"placing":["r","b","b","r"]`(남은 순서)를 넣는다.
- 제자리 이동: 같은 칸을 한 번 더 눌러야 벽 후보가 뜬다(`__play` 가 처리).

## byeok.web.app (나는 선, 빨강 #d9482b)

```js
window.__sleep=ms=>new Promise(r=>setTimeout(r,ms));
window.__clk=el=>{const r=el.getBoundingClientRect();const o={bubbles:true,clientX:r.x+r.width/2,clientY:r.y+r.height/2};['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t=>el.dispatchEvent(new (t.startsWith('pointer')?PointerEvent:MouseEvent)(t,o)));};
window.__pos=g=>{const sh=g.firstElementChild;const cx=sh.tagName==='rect'?+sh.getAttribute('x')+20:+sh.getAttribute('cx');const cy=sh.tagName==='rect'?+sh.getAttribute('y')+20:+sh.getAttribute('cy');return[Math.round((cy-66)/72),Math.round((cx-66)/72),sh];};
window.__bk=()=>{const P=[];document.querySelectorAll('g.piece').forEach(g=>{const[r,c,sh]=__pos(g);P.push({r,c,k:sh.tagName==='rect'?'s':'o',o:sh.getAttribute('fill')==='#d9482b'?0:1});});const W=[];document.querySelectorAll('.wall').forEach(w=>{const x=+w.getAttribute('x'),y=+w.getAttribute('y'),wd=+w.getAttribute('width'),h=+w.getAttribute('height');const cx=x+wd/2,cy=y+h/2;if(wd>h)W.push(['h',Math.round((cy-102)/72),Math.round((cx-66)/72)]);else W.push(['v',Math.round((cy-66)/72),Math.round((cx-102)/72)]);});return JSON.stringify({P,W,me:0,turn:0,time:40});};
window.__pieceAt=(r,c)=>[...document.querySelectorAll('g.piece')].find(g=>{const p=__pos(g);return p[0]===r&&p[1]===c;});
window.__cellAt=(r,c)=>document.querySelector(`[data-act=cell][data-r="${r}"][data-c="${c}"]`);
window.__waitMine=async()=>{for(let i=0;i<90;i++){const t=document.querySelector('main').innerText;if(/내 차례[\s\S]*움직일 말|게임 종료/.test(t))break;await __sleep(1000);}return __bk();};
window.__play2=async(fr,fc,tr,tc,d)=>{__clk(__pieceAt(fr,fc));await __sleep(400);const dests=[...document.querySelectorAll('circle.dest,circle.stay')].map(c=>[Math.round((+c.getAttribute('cy')-66)/72),Math.round((+c.getAttribute('cx')-66)/72)]);__clk(__cellAt(tr,tc));await __sleep(500);const w=document.querySelector(`[data-act=wall][data-d=${d}]`);if(!w)return JSON.stringify({err:'no wall opt',dests});__clk(w);await __sleep(1500);return JSON.stringify({dests,st:JSON.parse(await __waitMine())});};
```

- 배치 단계(사각말): `__clk(__cellAt(r,c))`.
- 좌표: 행 r(A=0, 위) · 열 c(1=0). 벽 W: `h r,c` = r·r+1 행 사이, `v r,c` = c·c+1 열 사이.
