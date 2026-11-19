(() => {
  const menu=document.querySelector('.menu-button'), nav=document.querySelector('#site-nav');
  if(menu && nav) menu.addEventListener('click',()=>{const open=nav.classList.toggle('open');menu.setAttribute('aria-expanded',String(open));});
  const slides=[...document.querySelectorAll('.hero-slide')],prev=document.querySelector('.slide-prev'),next=document.querySelector('.slide-next'),toggle=document.querySelector('.slide-toggle'),counter=document.querySelector('.slide-count');
  if(slides.length<2)return;
  let index=0,paused=matchMedia('(prefers-reduced-motion: reduce)').matches, timer;
  const show=n=>{slides[index].classList.remove('active');slides[index].setAttribute('aria-hidden','true');index=(n+slides.length)%slides.length;slides[index].classList.add('active');slides[index].setAttribute('aria-hidden','false');if(counter)counter.textContent=String(index+1).padStart(2,'0')+' / '+String(slides.length).padStart(2,'0');};
  const schedule=()=>{clearInterval(timer);if(!paused&&!document.hidden)timer=setInterval(()=>show(index+1),6500);};
  prev?.addEventListener('click',()=>{show(index-1);schedule();});
  next?.addEventListener('click',()=>{show(index+1);schedule();});
  toggle?.addEventListener('click',()=>{paused=!paused;toggle.textContent=paused?'▶':'Ⅱ';toggle.setAttribute('aria-label',paused?'Play slideshow':'Pause slideshow');schedule();});
  document.addEventListener('visibilitychange',schedule);schedule();
})();
