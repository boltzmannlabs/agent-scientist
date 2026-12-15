import {groupViews, groupKey, groupChoices, groupBreadcrumbs, groupDestination, submenuPosition} from "./view-group-model.mjs";

export function createViewGroups({container, menu, select, onError}) {
  let catalogue, tree, renderedPath, opener, hoverOpened=false, activePath=[];
  const panels=[menu];
  const remembered=new Map();
  function element(tag, klass, text) {
    const el=document.createElement(tag);el.className=klass;if(text!==undefined)el.textContent=text;return el;
  }
  function trim(level) {
    while(panels.length>level) {
      const panel=panels.pop();panel.parentRow.setAttribute('aria-expanded','false');
      if(panel.matches(':popover-open'))panel.hidePopover();panel.remove();
    }
  }
  function withinMenu(target) {
    return panels.some(panel => panel.contains(target));
  }
  function withinNavigation(target) {
    return opener?.contains(target) || withinMenu(target);
  }
  function close() {
    const restoreFocus = withinMenu(document.activeElement);
    trim(1);
    if (menu.matches(':popover-open')) menu.hidePopover();
    opener?.setAttribute('aria-expanded', 'false');
    hoverOpened = false;
    if (restoreFocus) opener?.focus({preventScroll:true});
  }
  // Adjacent panels need no dismissal timer; moving within the menu stays open.
  function leave(event) {
    if(event.pointerType==='mouse' && !withinNavigation(event.relatedTarget))close();
  }
  function focusOut(event) {
    // Tab may move anywhere in the host page. Close without stealing that focus.
    if(event.relatedTarget && !withinNavigation(event.relatedTarget))close();
  }
  function position() {
    const r=opener.getBoundingClientRect();
    menu.style.left=Math.max(7,Math.min(r.left,window.innerWidth-menu.offsetWidth-7))+'px';
    menu.style.top=r.bottom+'px';
    menu.style.maxHeight=Math.max(80,Math.min(320,window.innerHeight-r.bottom-20))+'px';
  }
  async function choose(choice, depth) {
    const view=groupDestination(choice.node,remembered.get(choice.node.key),catalogue,choice.direct);
    close();
    if(view) {
      await select(view.id);
      const buttons=container.querySelectorAll('button');
      buttons[Math.min(depth,buttons.length-1)]?.focus({preventScroll:true});
    }
  }
  function showBranch(row, choice, level, depth, focus=false) {
    if(panels[level+1]?.parentRow===row) {
      if(focus)panels[level+1].querySelector('button')?.focus();return;
    }
    trim(level+1);
    const panel=element('nav','view-group-menu');
    panel.id=menu.id+'-'+(level+1);
    panel.setAttribute('popover','manual');panel.setAttribute('aria-label',choice.label);
    row.setAttribute('aria-controls',panel.id);
    panel.parentRow=row;panels[level].append(panel);panels.push(panel);
    bindPanel(panel,level+1);renderChoices(panel,choice.node,level+1,depth);
    panel.showPopover();row.setAttribute('aria-expanded','true');
    panel.style.maxHeight=Math.min(320,window.innerHeight-14)+'px';
    let parent=panels[level].getBoundingClientRect();
    const width=panel.offsetWidth;
    // On narrow panels, shift the first menu enough to expose both columns.
    if(level===0 && parent.right+width>window.innerWidth-7 && parent.left-width<7) {
      menu.style.left=Math.max(7,window.innerWidth-parent.width-width-18)+'px';
      parent=menu.getBoundingClientRect();
    }
    const p=submenuPosition(parent,row.getBoundingClientRect(),width,panel.offsetHeight,{width:window.innerWidth,height:window.innerHeight});
    panel.style.left=p.left+'px';panel.style.top=p.top+'px';
    if(focus)panel.querySelector('button')?.focus({preventScroll:true});
  }
  function renderChoices(panel,node,level,depth) {
    const selected=groupKey(activePath.slice(0,node.path.length+1));
    for(const choice of groupChoices(node)) {
      const row=element('button','group-menu-choice');row.type='button';
      row.append(element('span','',choice.label));
      if(choice.node.key===selected)row.setAttribute('aria-current','true');
      const branch=!choice.direct && choice.node.children.size>0;
      if(branch) {
        row.append(element('span','group-menu-chevron','›'));row.setAttribute('aria-expanded','false');
        row.onkeydown=event=>{if(event.key==='ArrowRight'){event.preventDefault();event.stopPropagation();showBranch(row,choice,level,depth,true);}};
      }
      row.onpointerenter=event=>{if(event.pointerType==='mouse'){if(branch)showBranch(row,choice,level,depth);else trim(level+1);}};
      row.onclick=()=>choose(choice,depth).catch(onError);panel.append(row);
    }
  }
  function open(button, crumb, depth, hover=false) {
    const wasOpen=menu.matches(':popover-open') && opener===button;
    if(wasOpen && hover)return;
    if(wasOpen && hoverOpened) {
      hoverOpened=false;(menu.querySelector('[aria-current]') || menu.querySelector('button'))?.focus({preventScroll:true});return;
    }
    close();if(wasOpen)return;
    hoverOpened=hover;
    opener=button;menu.replaceChildren();
    renderChoices(menu,crumb.node,0,depth);
    menu.showPopover();position();button.setAttribute('aria-expanded','true');
    const selected=menu.querySelector('[aria-current]') || menu.querySelector('button');
    if(!hover)selected?.focus({preventScroll:true});
    menu.scrollTop=selected ? Math.max(0,selected.offsetTop-menu.clientHeight/2+selected.offsetHeight/2) : 0;
  }
  function bindPanel(panel,level) {
    panel.addEventListener('keydown',event=>{
      event.stopPropagation();
      if(event.key==='Escape'){event.preventDefault();close();opener?.focus();}
      if(event.key==='ArrowLeft' && level>0){event.preventDefault();const row=panel.parentRow;trim(level);row.focus();}
      if(['ArrowDown','ArrowUp','Home','End'].includes(event.key)) {
        event.preventDefault();trim(level+1);
        const rows=[...panel.children].filter(el=>el.tagName==='BUTTON'),at=rows.indexOf(document.activeElement);
        const index=event.key==='Home'?0:event.key==='End'?rows.length-1:(at+(event.key==='ArrowDown'?1:-1)+rows.length)%rows.length;
        rows[index]?.focus();
      }
    });
    panel.addEventListener('pointerleave',leave);
    panel.addEventListener('focusout',focusOut);
    panel.addEventListener('scroll',()=>trim(level+1));
  }
  bindPanel(menu,0);
  menu.addEventListener('toggle',()=>{if(!menu.matches(':popover-open')){trim(1);opener?.setAttribute('aria-expanded','false');}});
  window.addEventListener('resize',()=>{if(menu.matches(':popover-open')){trim(1);position();}});
  container.parentElement.addEventListener('scroll',close);
  return {
    update(views,view) {
      if(catalogue!==views) {catalogue=views;tree=groupViews(views);renderedPath=undefined;close();}
      // Every view selects its own location, including ungrouped views at the root.
      const path=view?.group_path || [];
      const key=groupKey(path);
      activePath=path;
      if(view)for(let i=0;i<=path.length;i++)remembered.set(groupKey(path.slice(0,i)),view.id);
      container.hidden=!tree.root.children.size;
      if(renderedPath!==key) {
        renderedPath=key;close();container.replaceChildren();
        groupBreadcrumbs(tree,path).forEach((crumb,depth)=>{
          const button=element('button','spectrum-button view-group-button');button.type='button';
          button.append(element('span','spectrum-label',crumb.label),element('span','group-menu-chevron','▾'));
          button.title=[...crumb.node.path,crumb.label].join(' / ');
          button.setAttribute('aria-controls',menu.id);button.setAttribute('aria-expanded','false');
          button.onclick=()=>open(button,crumb,depth);
          button.onpointerenter=event=>{if(event.pointerType==='mouse')open(button,crumb,depth,true);};
          button.onpointerleave=leave;
          button.onfocusout=focusOut;
          button.onkeydown=event=>{
            if(event.key==='Escape'){event.preventDefault();close();}
            if(event.key==='ArrowDown') {
              event.preventDefault();
              if(menu.matches(':popover-open') && opener===button)menu.querySelector('button')?.focus();
              else open(button,crumb,depth);
            }
          };
          container.append(button);
        });
      }
      return views.filter(v=>groupKey(v.group_path)===key);
    },
    reset() {catalogue=undefined;renderedPath=undefined;activePath=[];remembered.clear();close();},
  };
}
