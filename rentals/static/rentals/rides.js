/* Real vector basemap from OpenFreeMap; no synthetic places or drivers.
   Map coordinates are [lat,lng] in Django and [lng,lat] in MapLibre. */
(() => {
  'use strict';
  const el = id => id ? document.getElementById(id) : null;
  const root = el('ride-map');
  if (!root) return;
  const mode = root.dataset.mode;
  const note = el('map-note');
  const say = message => { if (note) note.textContent = message; };
  const M = window.maplibregl;
  const cities = {india:[22.5,79,4.5],pune:[18.5204,73.8567,13],latur:[18.4088,76.5604,13],nashik:[19.9975,73.7898,13],mumbai:[19.076,72.8777,12]};
  const pointFields = {pickup:['id_pickup_lat','id_pickup_lng','id_pickup'],destination:['id_destination_lat','id_destination_lng','id_destination'],driver:['id_latitude','id_longitude',null]};
  const valid = p => Array.isArray(p) && p.length === 2 && p.every(Number.isFinite) && Math.abs(p[0]) <= 90 && Math.abs(p[1]) <= 180;
  const lngLat = p => [p[1],p[0]];
  let map = null, ready = false, loadTimer = null, generation = 0, activePick = mode === 'driver' ? 'driver' : 'pickup';
  let route = [], routeSource = 'approx';
  const points = {}, markers = {};
  const pickButtons = [...document.querySelectorAll('[data-pick]')];
  const status = document.createElement('div');
  status.className = 'rw-map-status'; status.setAttribute('role','status');
  const statusText = document.createElement('span'); status.append(statusText);
  root.before(status);
  const fallback = document.createElement('div'); fallback.className = 'rw-map-fallback'; fallback.hidden = true;
  const fallbackTitle = document.createElement('strong');
  const fallbackText = document.createElement('p');
  const retry = document.createElement('button'); retry.type='button'; retry.className='btn secondary small'; retry.textContent='Retry map';
  fallback.append(fallbackTitle,fallbackText,retry); root.after(fallback);
  function setStatus(text,state) { statusText.textContent=text; status.dataset.state=state; }
  function mapControls() { pickButtons.forEach(button => {button.disabled=!ready;}); const city=el('ride-city'); if(city)city.disabled=!ready; }
  function read(which) {
    const [latId,lngId] = pointFields[which]; const lat=el(latId),lng=el(lngId);
    if(!lat || !lng || !lat.value.trim() || !lng.value.trim())return null;
    const p=[Number(lat.value),Number(lng.value)];return valid(p)?p:null;
  }
  function pin(which,point) {
    if(valid(point)) points[which]=point; else delete points[which];
    if (!ready || !map) return;
    if(!valid(point)){if(markers[which]){markers[which].remove();delete markers[which];}return;}
    if(markers[which]){markers[which].setLngLat(lngLat(point));return;}
    const marker=document.createElement('div'); marker.className='rw-map-pin '+(which==='destination'?'end':which==='driver'?'driver':'start');
    marker.textContent=which==='destination'?'D':which==='driver'?'V':'P';
    marker.title=which==='driver'?'Last shared driver position':which==='destination'?'Drop-off':'Pickup'; marker.setAttribute('aria-label',marker.title);
    markers[which]=new M.Marker({element:marker,anchor:'center'}).setLngLat(lngLat(point)).addTo(map);
  }
  function drawLine(geometry,source) {
    route=Array.isArray(geometry) && geometry.length>=2 && geometry.every(valid)?geometry:[]; routeSource=source;
    if(!ready || !map)return;
    const data={type:'FeatureCollection',features:route.length?[{type:'Feature',properties:{},geometry:{type:'LineString',coordinates:route.map(lngLat)}}]:[]};
    const existing=map.getSource('roadwise-route');
    if(existing)existing.setData(data);
    else {
      map.addSource('roadwise-route',{type:'geojson',data});
      map.addLayer({id:'roadwise-route-outline',type:'line',source:'roadwise-route',layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':'#fff','line-width':8}});
      map.addLayer({id:'roadwise-route-line',type:'line',source:'roadwise-route',layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':'#7951d6','line-width':5}});
    }
    map.setPaintProperty('roadwise-route-line','line-dasharray',source==='road'?null:[2,2]);
  }
  function fit(positions) {
    if(!map || !ready)return;
    const validPositions=positions.filter(valid); if(!validPositions.length)return;
    if(validPositions.length===1){map.jumpTo({center:lngLat(validPositions[0]),zoom:15});return;}
    const bounds=new M.LngLatBounds();validPositions.forEach(p=>bounds.extend(lngLat(p)));
    map.fitBounds(bounds,{padding:45,maxZoom:16,duration:0});
  }
  function refresh(shouldFit=false) {
    const names=mode==='driver'?['driver']:['pickup','destination'];
    names.forEach(which=>pin(which,read(which)));
    if(mode==='trip'){
      drawLine(names.map(read).filter(valid),'approx');
      names.forEach(which=>{const state=el(`${which}-state`),p=read(which);if(state){state.textContent=p?'Location selected':'Choose a location';state.classList.toggle('is-set',Boolean(p));}});
    }
    if(shouldFit)fit(names.map(read));
  }
  function choose(which){activePick=which;pickButtons.forEach(button=>{const selected=button.dataset.pick===which;button.classList.toggle('selected',selected);button.setAttribute('aria-pressed',String(selected));});}
  function write(which,p,label,shouldFit=true){
    if(!valid(p))return;
    const [latId,lngId,textId]=pointFields[which];el(latId).value=p[0].toFixed(6);el(lngId).value=p[1].toFixed(6);
    const text=el(textId);if(text)text.value=label||`Map pin ${p[0].toFixed(5)}, ${p[1].toFixed(5)}`;
    refresh(shouldFit);say(`${which==='driver'?'Driver position':which==='pickup'?'Pickup':'Drop-off'} selected.`);
  }
  function fail(message){
    generation++;clearTimeout(loadTimer);ready=false;
    for(const key of Object.keys(markers)){markers[key].remove();delete markers[key];}
    if(map){const old=map;map=null;old.remove();}
    root.hidden=true;fallback.hidden=false;fallbackTitle.textContent='Map unavailable';
    fallbackText.textContent=mode==='preview'?'Your trip details remain available. '+message:'Use GPS or enter coordinates to continue. '+message;
    retry.hidden=!M;setStatus('Map offline','offline');mapControls();say('Map connection unavailable.');
  }
  function startMap(){
    if(!M){fail('The map library could not load. Check your internet connection and reload the page.');return;}
    const attempt=++generation;ready=false;mapControls();root.hidden=false;fallback.hidden=true;setStatus('Connecting to map…','loading');
    const [lat,lng,zoom]=cities[el('ride-city')?.value]||cities.india;
    try {
      map=new M.Map({container:root,style:'https://tiles.openfreemap.org/styles/liberty',center:[lng,lat],zoom, maxZoom:19, scrollZoom:false, dragRotate:false, pitchWithRotate:false, attributionControl:true});
      map.addControl(new M.NavigationControl({showCompass:false}),'top-right');
      map.touchZoomRotate.disableRotation();
    }catch(_){fail('Your browser may not support WebGL or the map failed to initialize.');return;}
    let initialError=false;
    map.on('error',event=>{
      if(attempt!==generation)return;
      if(!ready)initialError=true;
      else setStatus('Map connection interrupted','offline');
    });
    map.on('idle',()=>{
      if(attempt!==generation||ready)return;
      if(initialError){fail('The map provider did not return all required map resources. Try again.');return;}
      clearTimeout(loadTimer);ready=true;setStatus('Interactive map','ready');mapControls();
      for(const [key,value] of Object.entries(points))pin(key,value);
      drawLine(route,routeSource);fit([...Object.values(points),...route]);
      say(mode==='preview'?(routeSource==='road'?'Road route estimate. No live traffic.':'Dashed line: straight-line estimate only.'):'Choose a point on the map.');
    });
    map.on('click',event=>{
      if(!ready||mode==='preview')return;
      const p=[event.lngLat.lat,event.lngLat.lng];
      // Use a rendered map feature's name only if it is under the clicked point.
      const typed=el(pointFields[activePick][2]);
      let label=!read(activePick) && typed ? typed.value.trim() : '';
      try{const hit=map.queryRenderedFeatures(event.point).find(f=>typeof f.properties?.name==='string' && f.properties.name.trim() && f.geometry?.type==='Point');if(hit&&!label)label=hit.properties.name.slice(0,180);}catch(_){}
      write(activePick,p,label,false);
      if(mode==='trip'&&activePick==='pickup'&&!read('destination'))choose('destination');
    });
    loadTimer=setTimeout(()=>{if(attempt===generation&&!ready)fail('The map took too long to load. Check your internet connection.');},18000);
  }
  retry.addEventListener('click',startMap);
  if(mode==='preview'){
    let data={};try{data=JSON.parse(el('ride-map-data').textContent);}catch(_){}
    pin('pickup',data.pickup);pin('destination',data.destination);drawLine(data.geometry,data.source);
    const locationNote=el('driver-location-note');
    function updateDriver(driver){pin('driver',driver?.point);if(locationNote)locationNote.textContent=driver&&valid(driver.point)?`Driver position last shared ${driver.updated}${driver.stale?' (older than two hours)':''}. Not continuous GPS tracking.`:'No driver position is currently shared.';}
    updateDriver(data.driver);startMap();
    if(root.dataset.statusUrl){let busy=false;const timer=setInterval(async()=>{if(busy||document.hidden)return;busy=true;try{const res=await fetch(root.dataset.statusUrl,{credentials:'same-origin',cache:'no-store',headers:{Accept:'application/json'}});if(!res.ok||res.redirected){clearInterval(timer);return;}const result=await res.json();if(result.status!==root.dataset.status){clearInterval(timer);window.location.reload();return;}updateDriver(result.driver);}catch(_){if(locationNote)locationNote.textContent='Status connection unavailable; retrying.';}finally{busy=false;}},10000);}
    return;
  }
  ['pickup','destination'].forEach(which=>{const text=el(pointFields[which][2]);if(!text)return;text.addEventListener('focus',()=>choose(which));text.addEventListener('input',()=>{const [lat,lng]=pointFields[which];el(lat).value='';el(lng).value='';refresh();});});
  pickButtons.forEach(button=>button.addEventListener('click',()=>{if(!ready)return;choose(button.dataset.pick);say(`Click the map to select ${activePick==='destination'?'drop-off':activePick}.`);if(window.matchMedia('(max-width: 800px)').matches)root.scrollIntoView({block:'center'});}));
  document.querySelectorAll('[data-gps]').forEach(button=>button.addEventListener('click',()=>{
    if(!navigator.geolocation){say('GPS is unavailable. Use coordinates or the map.');return;}
    button.disabled=true;say('Requesting your location…');
    navigator.geolocation.getCurrentPosition(position=>{write(button.dataset.gps,[position.coords.latitude,position.coords.longitude],button.dataset.gps==='pickup'?'My current location':null);button.disabled=false;if(mode==='trip'&&!read('destination'))choose('destination');},()=>{say('Location permission denied or unavailable. Use the map or coordinates.');button.disabled=false;},{enableHighAccuracy:true,timeout:12000,maximumAge:0});
  }));
  el('ride-city')?.addEventListener('change',event=>{const [lat,lng,zoom]=cities[event.target.value]||cities.india;if(ready)map.jumpTo({center:[lng,lat],zoom});});
  document.querySelector('[data-swap]')?.addEventListener('click',()=>{pointFields.pickup.forEach((id,i)=>{const a=el(id),b=el(pointFields.destination[i]);[a.value,b.value]=[b.value,a.value];});refresh(true);});
  Object.values(pointFields).forEach(fields=>fields.slice(0,2).forEach(id=>el(id)?.addEventListener('change',()=>refresh(true))));
  el('trip-form')?.addEventListener('invalid',event=>{const details=event.target.closest('details');if(details){details.open=true;say('Set both pickup and drop-off using the map, GPS or coordinates.');}},true);
  choose(activePick);refresh();startMap();
})();
