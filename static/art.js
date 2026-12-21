function art(title){
 const colors=['#d4d8b8','#d9b99b','#e6c774','#aac5b6','#e8bca5'],seed=[...title].reduce((a,c)=>a+c.charCodeAt(0),0)
 const egg='<path d="M-48 9Q-60-31-27-41T26-36Q71-26 49 15T-16 41Q-45 41-48 9" fill="#fffbed"/><circle r="26" fill="#ee9619"/><circle cy="-4" r="22" fill="#ffb822"/><ellipse cx="-10" cy="-15" rx="8" ry="4" fill="#ffde83"/>'
 const leaf='<path d="M0 0Q-54-19-14-72Q28-43 0 0" fill="#477549"/><path d="M0 0L-13-63M-6-27L-22-39M-6-27L3-44" stroke="#b0c264" stroke-width="2" fill="none"/>'
 const tom='<circle r="37" fill="#bc3a1c"/><circle cy="-4" r="34" fill="#e65328"/><path d="M-28-5Q-22-29-5-30M7-28Q27-22 27-4M24 8Q5 35-14 18" fill="none" stroke="#ff9763" stroke-width="6"/><path d="M0 0L-3-26M0 0L22 11M0 0L-24 12" stroke="#ffad60" stroke-width="7"/>'
 const meat='<rect x="-43" y="-21" width="86" height="47" rx="15" fill="#844024"/><rect x="-43" y="-27" width="86" height="43" rx="14" fill="#c86935"/><path d="M-28-17L-20 6M-9-17L-1 6M10-17L18 6" stroke="#f1ab64" stroke-width="6"/>'
 const shrimp='<path d="M23 18C-22 52-54-15-13-32Q25-47 31-6" fill="none" stroke="#ea7243" stroke-width="33" stroke-linecap="round"/><path d="M23 18C-22 52-54-15-13-32Q25-47 31-6" stroke="#ffd4aa" stroke-width="27" fill="none" stroke-dasharray="14 5"/><path d="M33 0L57-4L51 9L60 23L30 12" fill="#d44f2d"/>'
 const bowl=/湯|羹|蒸水蛋/.test(title),green=/菜|瓜|菠菜|筍/.test(title),sweet=/糕|茶|餅乾|司康|奶凍|燕麥/.test(title)
 let main=/蝦|蟹|魚|鱔/.test(title)?shrimp:/蛋/.test(title)?egg:green?leaf:sweet?egg:meat
 function shape(a,x,y,r,s=1){return '<g transform="translate('+x+' '+y+') rotate('+r+') scale('+s+')">'+a+'</g>'}
 let content=''
 for(let i=0;i<11;i++){let a=i*2.4+seed,b=35*Math.sqrt(i);content+=shape(i%3===0&&!sweet?leaf:i%4===1&&/番茄|紅/.test(title)?tom:main,336+Math.cos(a)*b,213+Math.sin(a)*b,i*38,main===egg?.81:1)}
 for(let i=0;i<48;i++)content+=shape('<ellipse rx="5" ry="2" fill="'+(i%4===1&&!sweet?'#54873f':'#fff3bf')+'"/>',332+Math.sin(i*6.9)*i*2.7,210+Math.cos(i*6.9)*i*2.7,i*49)
 return '<svg viewBox="0 0 660 422" preserveAspectRatio="xMidYMid slice" role="img" aria-label="食材風格插畫，非成品照片"><rect width="660" height="422" fill="'+colors[seed%5]+'"/><g transform="rotate(24 230 210)"><rect x="65" y="-200" width="210" height="900" fill="#f6ead0"/><path d="M80-200V700M89-200V700M251-200V700" stroke="#c16547" stroke-width="4"/></g><circle cx="343" cy="227" r="189" fill="#56301f" opacity=".21"/><circle cx="333" cy="210" r="189" fill="#fcf8e9"/><circle cx="333" cy="210" r="179" fill="none" stroke="#436158" stroke-width="3"/><circle cx="333" cy="210" r="148" fill="'+(bowl?'#efbe66':'#e5daca')+'"/>'+content+shape(tom,49,343,40,1.2)+shape(leaf,68,302,25)+shape(leaf,64,305,-27)+shape(leaf,599,63,87)+shape(leaf,603,64,152)+'<path d="M602 170L514 446M621 175L541 446" stroke="#653b25" stroke-width="11" stroke-linecap="round"/></svg>'
}
