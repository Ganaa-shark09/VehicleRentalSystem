(() => {
  const root=document.getElementById('driver-poll'); if(!root)return;
  let busy=false;
  setInterval(async()=>{
    if(busy||document.hidden)return;busy=true;
    try{const r=await fetch(root.dataset.url,{cache:'no-store',credentials:'same-origin'});if(!r.ok||r.redirected)return;const d=await r.json();if(d.active!==root.dataset.active)window.location.reload();}catch(_){}finally{busy=false;}
  },10000);
})();
