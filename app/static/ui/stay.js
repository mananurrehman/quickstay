const one = s => document.querySelector(s);
const all = s => document.querySelectorAll(s);
lucide.createIcons();
one('#theme').onclick = () => {
  const dark = document.documentElement.classList.toggle('dark');
  localStorage.setItem('theme', dark ? 'dark' : 'light');
};
const menu = one('#menu');
function toggleMenu(open) {
  one('#links').classList.toggle('open', open);
  menu.setAttribute('aria-expanded', String(open));
}
menu.onclick = () => toggleMenu(menu.getAttribute('aria-expanded') !== 'true');
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') {
    toggleMenu(false);
    one('#account')?.removeAttribute('open');
  }
});
document.addEventListener('click', e => {
  if (!e.target.closest('#account')) one('#account')?.removeAttribute('open');
});
all('.notice.success,.notice.info').forEach(el => setTimeout(() => el.remove(), 6500));
all('form[data-dates],#stay').forEach(form => {
  const {check_in:start,check_out:end} = form.elements;
  const min = end.min;
  function sync() {
    end.min = start.value ? new Date(start.valueAsNumber + 86400000).toISOString().slice(0,10) : min;
    if (end.value && end.value < end.min) end.value = '';
    end.required = !!start.value;
    start.required = !!end.value;
    if (form.id === 'stay') start.required = end.required = true;
  }
  for(const dateField of [start,end]){
    dateField.addEventListener('click', () => {
      if (dateField.showPicker && navigator.userActivation?.isActive) dateField.showPicker();
    });
  }
  start.onchange = sync;
  end.onchange = sync;
  sync();
});
const box = one('#confirmBox');
document.addEventListener('submit', e => {
  if(e.defaultPrevented || e.target.method === 'dialog') return;
  const btn = e.submitter;
  if (btn?.dataset.confirm && !btn.confirmed) {
    e.preventDefault();
    box.querySelector('p').textContent = btn.dataset.confirm;
    box.returnValue = '';
    box.onclose = () => {
      if (box.returnValue === 'yes') {
        btn.confirmed=true;
        e.target.requestSubmit(btn);
        btn.confirmed=false;
      }
    };
    box.showModal();
    return;
  }
  document.body.classList.add('busy');
  setTimeout(() => document.body.classList.remove('busy'), 6000);
});
window.addEventListener('pageshow', () => document.body.classList.remove('busy'));
