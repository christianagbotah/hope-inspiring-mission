(function(){
  'use strict';
  var toggle=document.querySelector('.menu-toggle');
  var nav=document.getElementById('main-navigation');
  if(toggle&&nav){
    var dropdowns=Array.prototype.slice.call(nav.querySelectorAll('details.nav-dropdown'));
    // Only a true desktop mouse/trackpad opens menus by hover. Touch and
    // coarse-pointer devices keep their native tap-to-expand <details>.
    var desktopHover=window.matchMedia
      ? window.matchMedia('(min-width: 981px) and (hover: hover) and (pointer: fine)')
      : null;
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
      if(desktopHover){
        // A disclosure's submenu lives inside the <details>, so moving
        // from the parent label into its links will not close the menu.
        dropdown.addEventListener('pointerenter',function(event){
          if(!desktopHover.matches || event.pointerType!=='mouse'){return;}
          closeDropdowns(dropdown);
          dropdown.open=true;
        });
        dropdown.addEventListener('pointerleave',function(event){
          if(!desktopHover.matches || event.pointerType!=='mouse'){return;}
          dropdown.open=false;
        });
        // Hover already opened the menu; a mouse click on the summary must
        // not toggle it closed. Keyboard Enter/Space still uses native details.
        var clickedByMouse=false;
        var summary=dropdown.querySelector('summary');
        if(summary){
          summary.addEventListener('pointerdown',function(event){
            clickedByMouse=desktopHover.matches && event.pointerType==='mouse';
          });
          summary.addEventListener('click',function(event){
            if(clickedByMouse && desktopHover.matches){
              event.preventDefault();
              dropdown.open=true;
            }
            clickedByMouse=false;
          });
        }
      }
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
