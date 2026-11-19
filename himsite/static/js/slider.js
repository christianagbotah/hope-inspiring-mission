(function(){
  'use strict';
  var carousel=document.querySelector('[data-him-hero]');
  if(!carousel)return;
  var slides=Array.prototype.slice.call(carousel.querySelectorAll('.hero-slide'));
  if(slides.length<2)return;
  var dots=Array.prototype.slice.call(carousel.querySelectorAll('[data-him-dot]'));
  var prev=carousel.querySelector('[data-him-prev]');
  var next=carousel.querySelector('[data-him-next]');
  var toggle=carousel.querySelector('[data-him-toggle]');
  var count=carousel.querySelector('.hero-slide-count');
  var status=carousel.querySelector('[data-him-status]');
  var reduced=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)');
  var active=0,timer=null,paused=carousel.getAttribute('data-autoplay')==='false',hovered=false,focused=false,touchStart=null;
  var interval=Math.max(3000,Number(carousel.getAttribute('data-interval'))||6500);
  function clearTimer(){
    if(timer!==null){window.clearTimeout(timer);timer=null;}
  }
  function canPlay(){
    return !paused&&!hovered&&!focused&&!document.hidden&&!(reduced&&reduced.matches);
  }
  function schedule(){
    clearTimer();
    if(canPlay())timer=window.setTimeout(function(){show(active+1,false);},interval);
  }
  var transitionTicket=0;
  function ensurePhoto(index){
    var slide=slides[index];
    var source=slide.querySelector('.hero-photo source[data-srcset]');
    var img=slide.querySelector('.hero-photo img');
    if(source){
      source.setAttribute('srcset',source.getAttribute('data-srcset'));
      source.removeAttribute('data-srcset');
    }
    if(img && img.hasAttribute('data-src')){
      img.setAttribute('src',img.getAttribute('data-src'));
      img.removeAttribute('data-src');
    }
    if(img && typeof img.decode==='function' && !img.complete){
      return img.decode().catch(function(){});
    }
    return Promise.resolve();
  }
  function show(index,manual){
    var target=(index+slides.length)%slides.length;
    var ticket=++transitionTicket;
    clearTimer();
    ensurePhoto(target).then(function(){
      if(ticket!==transitionTicket)return;
    if(target!==active){
      slides[active].classList.remove('is-active');
      slides[active].setAttribute('aria-hidden','true');
      slides[active].setAttribute('inert','');
      slides[target].classList.add('is-active');
      slides[target].setAttribute('aria-hidden','false');
      slides[target].removeAttribute('inert');
      active=target;
      dots.forEach(function(dot,i){
        var chosen=i===active;
        dot.classList.toggle('is-current',chosen);
        dot.setAttribute('aria-current',chosen?'true':'false');
      });
      if(count)count.textContent=String(active+1).padStart(2,'0')+' / '+String(slides.length).padStart(2,'0');
      if(manual&&status)status.textContent='Slide '+(active+1)+' of '+slides.length;
    }
    schedule();
    });
  }
  prev&&prev.addEventListener('click',function(){show(active-1,true);});
  next&&next.addEventListener('click',function(){show(active+1,true);});
  dots.forEach(function(dot,i){dot.addEventListener('click',function(){show(i,true);});});
  if(toggle)toggle.addEventListener('click',function(){
    paused=!paused;
    toggle.setAttribute('aria-pressed',String(paused));
    toggle.setAttribute('aria-label',paused?'Play slideshow':'Pause slideshow');
    toggle.textContent=paused?'▶':'Ⅱ';
    if(status)status.textContent=paused?'Slideshow paused':'Slideshow playing';
    schedule();
  });
  carousel.addEventListener('mouseenter',function(){hovered=true;clearTimer();});
  carousel.addEventListener('mouseleave',function(){hovered=false;schedule();});
  carousel.addEventListener('focusin',function(){focused=true;clearTimer();});
  carousel.addEventListener('focusout',function(e){
    if(e.relatedTarget&&carousel.contains(e.relatedTarget))return;
    focused=false;schedule();
  });
  carousel.addEventListener('keydown',function(e){
    var tag=e.target.tagName;
    if(tag==='INPUT'||tag==='TEXTAREA'||tag==='SELECT')return;
    if(e.key==='ArrowRight'){e.preventDefault();show(active+1,true);}
    if(e.key==='ArrowLeft'){e.preventDefault();show(active-1,true);}
  });
  carousel.addEventListener('touchstart',function(e){
    if(e.touches.length!==1)return;
    touchStart={x:e.touches[0].clientX,y:e.touches[0].clientY};
    clearTimer();
  },{passive:true});
  carousel.addEventListener('touchend',function(e){
    if(!touchStart||!e.changedTouches.length){schedule();return;}
    var x=e.changedTouches[0].clientX-touchStart.x;
    var y=e.changedTouches[0].clientY-touchStart.y;
    touchStart=null;
    if(Math.abs(x)>50&&Math.abs(x)>Math.abs(y)*1.25)show(active+(x<0?1:-1),true);
    else schedule();
  },{passive:true});
  carousel.addEventListener('touchcancel',function(){touchStart=null;schedule();},{passive:true});
  document.addEventListener('visibilitychange',schedule);
  if(reduced){
    if(reduced.addEventListener)reduced.addEventListener('change',schedule);
    else if(reduced.addListener)reduced.addListener(schedule);
  }
  schedule();
})();