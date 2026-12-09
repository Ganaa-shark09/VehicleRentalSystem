'use strict';
const navButton=document.querySelector('.nav-toggle');
if(navButton) navButton.addEventListener('click',()=>{const links=document.getElementById('nav-links');const open=links.classList.toggle('open');navButton.setAttribute('aria-expanded',String(open));});
for(const form of document.querySelectorAll('form[data-confirm]'))form.addEventListener('submit',e=>{if(!window.confirm(form.dataset.confirm))e.preventDefault();});
for(const form of document.querySelectorAll('form')){
 const start=form.querySelector('[name=start_date]'),end=form.querySelector('[name=end_date]'),estimate=form.querySelector('.estimate');if(!start||!end)continue;
 const baseMin=end.min;
 function update(){end.min=start.value&&start.value>baseMin?start.value:baseMin;
 if(!estimate)return;
 const a=Date.parse(start.value),b=Date.parse(end.value),rate=Number(form.dataset.rate);
 if(!Number.isFinite(a)||!Number.isFinite(b)||b<a){estimate.textContent='Select valid pickup and return dates for an estimate.';return;}
 const days=Math.round((b-a)/86400000)+1;
 if(days>90){estimate.textContent='Maximum rental duration is 90 days.';return;}
 const total=new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR'}).format(rate*days);
 estimate.replaceChildren();const detail=document.createElement('span');detail.textContent=days+' day'+(days===1?'':'s')+' · estimated rental total';const amount=document.createElement('strong');amount.textContent=total;estimate.append(detail,amount);
 }
 start.addEventListener('change',update);end.addEventListener('change',update);update();
}
