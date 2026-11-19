(function(){
  'use strict';
  var toggle=document.querySelector('.menu-toggle');
  var nav=document.getElementById('main-navigation');
  if(toggle&&nav){
    toggle.addEventListener('click',function(){var opened=nav.classList.toggle('is-open');toggle.setAttribute('aria-expanded',opened?'true':'false');toggle.setAttribute('aria-label',opened?'Close navigation':'Open navigation');});
    nav.querySelectorAll('a').forEach(function(a){a.addEventListener('click',function(){nav.classList.remove('is-open');toggle.setAttribute('aria-expanded','false');});});
    document.addEventListener('keydown',function(e){if(e.key==='Escape'){nav.classList.remove('is-open');toggle.setAttribute('aria-expanded','false');}});
  }
  var head=document.getElementById('site-header');
  if(head&&'IntersectionObserver' in window){window.addEventListener('scroll',function(){head.classList.toggle('is-scrolled',window.scrollY>15);},{passive:true});}
})();
