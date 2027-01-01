(() => {
 const button=document.getElementById('locateProviders'); if(!button) return;
 const status=document.getElementById('nearbyStatus'), results=document.getElementById('nearbyResults');
 const radius=document.getElementById('nearbyRadius'), query=document.getElementById('nearbyQuery');
 function show(items){ results.replaceChildren(); if(!items.length){status.textContent='No verified providers with saved coordinates were found in this radius.';return;}
  status.textContent=`Found ${items.length} provider(s), nearest first.`;
  items.forEach(p=>{const card=document.createElement('article');card.className='card pcard';const a=document.createElement('a');a.href=p.profile_url;a.textContent=p.full_name;const detail=document.createElement('p');detail.textContent=`${p.category} · ${p.location||'Location not specified'} · ${p.distance_km} km away`;card.append(a,detail);results.append(card);}); }
 async function search(lat,lon){status.textContent='Searching nearby providers…';try{const u=new URL('/providers/nearby',location.origin);u.search=new URLSearchParams({lat,lon,radius:radius.value,q:query.value});const r=await fetch(u);const data=await r.json();if(!r.ok) throw Error(data.error||'Search failed');show(data.providers);}catch(e){status.textContent=e.message;}}
 button.addEventListener('click',()=>{if(!navigator.geolocation){status.textContent='Geolocation is not supported. Browse by area instead.';return;}status.textContent='Waiting for location permission…';navigator.geolocation.getCurrentPosition(pos=>search(pos.coords.latitude,pos.coords.longitude),err=>{status.textContent=err.code===1?'Location permission denied. You can browse providers by area instead.':'Could not determine your location. Please try again or browse by area.';},{enableHighAccuracy:false,timeout:10000,maximumAge:60000});});
 radius.addEventListener('change',()=>{status.textContent='Please select “Use my current location” again to refresh the search.';});
})();
