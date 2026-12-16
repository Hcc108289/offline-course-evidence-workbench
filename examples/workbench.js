(() => {
  'use strict';
  const pairs = ['ready','blocked'];
  function show(branch) {
    for (const id of pairs) {
      const pane = document.getElementById('run-' + id);
      if (pane) pane.hidden = id !== branch;
    }
    const readout = document.getElementById('branch-readout');
    if (readout) readout.textContent = branch === 'ready' ? '正回看：已复核并本地另存。' : '正回看：评测缺项，停止导出。';
  }
  for (const id of pairs) {
    const button = document.getElementById('select-' + id);
    if (!button) continue;
    button.disabled = false;
    button.addEventListener('change', () => { if (button.checked) show(id); });
  }
  show('ready');
})();
