(function(){
  'use strict';
  var toggle=document.querySelector('.menu-toggle');
  var nav=document.getElementById('main-navigation');
  if(toggle&&nav){
    var dropdowns=Array.prototype.slice.call(nav.querySelectorAll('details.nav-dropdown'));
    function closeDropdowns(except){
      dropdowns.forEach(function(dropdown){
        if(dropdown!==except){dropdown.open=false;}
      });
    }
    function closeMobileMenu(){
      nav.classList.remove('is-open');
      toggle.setAttribute('aria-expanded','false');
      toggle.setAttribute('aria-label','Open navigation');
    }
    toggle.addEventListener('click',function(){
      var opened=nav.classList.toggle('is-open');
      toggle.setAttribute('aria-expanded',opened?'true':'false');
      toggle.setAttribute('aria-label',opened?'Close navigation':'Open navigation');
      if(!opened){closeDropdowns();}
    });
    // Native <details> works even without JavaScript. Keep only one group
    // expanded to reduce mobile scroll and avoid overlapping popovers.
    dropdowns.forEach(function(dropdown){
      dropdown.addEventListener('toggle',function(){
        if(dropdown.open){closeDropdowns(dropdown);}
      });
    });
    nav.querySelectorAll('a').forEach(function(a){
      a.addEventListener('click',function(){
        closeDropdowns();
        closeMobileMenu();
      });
    });
    document.addEventListener('keydown',function(e){
      if(e.key!=='Escape'){return;}
      var opened=dropdowns.find(function(item){return item.open;});
      if(opened){
        opened.open=false;
        opened.querySelector('summary').focus();
      } else if(nav.classList.contains('is-open')){
        closeMobileMenu();
        toggle.focus();
      }
    });
    document.addEventListener('click',function(e){
      if(!nav.contains(e.target)&&!toggle.contains(e.target)){
        closeDropdowns();
        closeMobileMenu();
      }
    });
  }
  var head=document.getElementById('site-header');
  if(head&&'IntersectionObserver' in window){
    window.addEventListener('scroll',function(){
      head.classList.toggle('is-scrolled',window.scrollY>15);
    },{passive:true});
  }
})();
