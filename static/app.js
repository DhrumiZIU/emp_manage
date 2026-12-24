/* ZIU AI — app.js */
(function () {
  'use strict';

  /* ── Clock ── */
  var DAYS   = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
  var MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  function pad2(n) { return (n < 10 ? '0' : '') + n; }
  function tick() {
    var now = new Date();
    var h = now.getHours(), m = now.getMinutes(), s = now.getSeconds();
    var ampm = h >= 12 ? 'PM' : 'AM';
    var h12  = h % 12 || 12;
    var timeStr  = h12 + ':' + pad2(m) + ' ' + ampm;
    var shortDate = MONTHS[now.getMonth()] + ' ' + now.getDate() + ', ' + now.getFullYear();

    var el;
    el = document.getElementById('topbar-clock');   if (el) el.textContent = timeStr;
    el = document.getElementById('topbar-date-pill'); if (el) el.textContent = shortDate;
    el = document.getElementById('sidebar-clock');  if (el) el.textContent = timeStr;
    el = document.getElementById('sidebar-date');   if (el) el.textContent = shortDate;
    el = document.getElementById('footer-clock');
    if (el) el.textContent = h12 + ':' + pad2(m) + ':' + pad2(s) + ' ' + ampm;
    el = document.getElementById('footer-year');    if (el) el.textContent = now.getFullYear();
  }
  tick();
  setInterval(tick, 1000);

  /* ── Progress bar + page-out fade ── */
  var bar = document.getElementById('nprogress-bar');
  if (bar) {
    var timer;
    document.addEventListener('click', function (e) {
      var a = e.target.closest('a');
      // a.href is always absolute, so check the raw attribute for in-page "#" links;
      // also skip links whose own handler cancelled navigation (otherwise the page fades out and stays blank)
      var raw = a ? (a.getAttribute('href') || '') : '';
      if (!a || !a.href || a.target === '_blank' || e.defaultPrevented ||
          raw.charAt(0) === '#' || raw.toLowerCase().indexOf('javascript') === 0) return;
      if (a.href.indexOf(location.origin) === -1) return;
      clearTimeout(timer);
      bar.className = 'loading';
      var pb = document.querySelector('.page-body');
      if (pb) { pb.style.transition = 'opacity .15s'; pb.style.opacity = '0'; }
      timer = setTimeout(function () { bar.className = 'done'; }, 800);
    });
    window.addEventListener('pageshow', function () {
      bar.className = 'done';
      var pb = document.querySelector('.page-body');
      if (pb) { pb.style.opacity = ''; pb.style.transition = ''; }
    });
  }

  /* ── Mobile sidebar ── */
  var mobBtn  = document.getElementById('mob-menu-btn');
  var sidebar = document.querySelector('.sidebar');
  var overlay = document.getElementById('sidebar-overlay');
  if (mobBtn && sidebar && overlay) {
    mobBtn.addEventListener('click', function () {
      var open = sidebar.classList.toggle('sidebar-open');
      overlay.classList.toggle('open', open);
    });
    overlay.addEventListener('click', function () {
      sidebar.classList.remove('sidebar-open');
      overlay.classList.remove('open');
    });
  }

  /* ── Form loading states ── */
  document.addEventListener('submit', function (e) {
    var form = e.target;
    if (form.dataset.noLoading) return;
    var btn = form.querySelector('button[type="submit"]');
    if (!btn || btn.dataset.noLoading) return;
    var orig = btn.innerHTML;
    btn.disabled = true; btn.style.opacity = '.7';
    btn.innerHTML = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" class="spinner"><path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/></svg> Saving…';
    setTimeout(function () { btn.disabled = false; btn.style.opacity = ''; btn.innerHTML = orig; }, 6000);
  }, true);

  /* ── Modal helpers ── */
  window.openModal = function (id) {
    var m = document.getElementById(id);
    if (m) m.classList.add('open');
  };
  window.closeModal = function (id) {
    var m = document.getElementById(id);
    if (m) m.classList.remove('open');
  };
  document.addEventListener('click', function (e) {
    if (e.target.classList.contains('modal-backdrop')) {
      e.target.classList.remove('open');
    }
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      document.querySelectorAll('.modal-backdrop.open').forEach(function (m) {
        m.classList.remove('open');
      });
    }
  });

})();

/* ── Kanban board init — status columns ── */
window.initKanban = function (isManager, currentUser) {
  if (typeof Sortable === 'undefined') return;

  var lists = document.querySelectorAll('.task-list');
  lists.forEach(function (list) {
    Sortable.create(list, {
      group: 'tasks',
      animation: 150,
      ghostClass: 'sortable-ghost',
      chosenClass: 'sortable-chosen',
      draggable: '.task-card.draggable',
      onMove: function (evt) {
        document.querySelectorAll('.kanban-col.drop-target').forEach(function (c) { c.classList.remove('drop-target'); });
        var col = evt.to.closest('.kanban-col');
        if (col) col.classList.add('drop-target');
      },
      onEnd: function (evt) {
        document.querySelectorAll('.kanban-col.drop-target').forEach(function (c) { c.classList.remove('drop-target'); });
        var taskId     = evt.item.dataset.id;
        var taskMember = evt.item.dataset.member;
        var fromStatus = evt.from.dataset.status;
        var toStatus   = evt.to.dataset.status;
        // Allow if manager, or if member dragging their own task
        var canMove = isManager || (currentUser && taskMember === currentUser);
        if (!canMove) {
          // Revert the DOM move
          evt.from.insertBefore(evt.item, evt.from.children[evt.oldIndex] || null);
          updateColCount(evt.from);
          updateColCount(evt.to);
          showToast('You can only move your own tasks', 'error');
          return;
        }
        if (fromStatus === toStatus) return;
        updateColCount(evt.from);
        updateColCount(evt.to);
        // Drag between columns = update status
        fetch('/api/task/status-update', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ task_id: parseInt(taskId), status: toStatus })
        }).then(function (r) { return r.json(); }).then(function (d) {
          if (!d.ok) {
            showToast('Update failed: ' + (d.error || 'unknown'), 'error');
            location.reload();
          } else {
            evt.item.dataset.status = toStatus;
            showToast('Moved to ' + toStatus, 'success');
          }
        }).catch(function () { location.reload(); });
      }
    });
  });

  function updateColCount(list) {
    var col = list.closest('.kanban-col');
    if (!col) return;
    var cards = list.querySelectorAll('.task-card');
    var count = cards.length;

    // Update column header badge
    var badge = col.querySelector('.kanban-col-count');
    if (badge) badge.textContent = count;

    // Manage the "Drop tasks here" placeholder
    var placeholder = list.querySelector('.kanban-empty-col');
    if (count === 0) {
      if (!placeholder) {
        var li = document.createElement('li');
        li.className = 'kanban-empty-col';
        li.innerHTML = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" style="opacity:.35"><rect x="3" y="3" width="18" height="18" rx="3"/><path d="M9 12h6M12 9v6"/></svg> Drop tasks here';
        list.appendChild(li);
      }
    } else {
      if (placeholder) placeholder.remove();
    }

    // Update the top board-summary chip for this column's status
    var status = list.dataset.status;
    if (status) {
      var chip = document.querySelector('.board-summary-chip[data-status="' + status + '"] .board-summary-count');
      if (chip) chip.textContent = count;
    }
    // Update the Total chip
    var allCards = document.querySelectorAll('#kanban-board .task-card').length;
    var totalChip = document.querySelector('.board-summary-chip .board-summary-count[data-total]');
    if (totalChip) totalChip.textContent = allCards;
  }
};

/* Reassign popover handled by dashboard template inline script */

/* ── Status select change (kept for compatibility) ── */
window.changeTaskStatus = function (selectEl) {
  var taskId    = selectEl.dataset.taskId;
  var newStatus = selectEl.value;
  fetch('/api/task/status-update', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ task_id: parseInt(taskId), status: newStatus })
  }).then(function (r) { return r.json(); }).then(function (d) {
    if (!d.ok) {
      showToast(d.error || 'Update failed', 'error');
      location.reload();
    }
  }).catch(function () { location.reload(); });
};

/* ── Add task via modal ── */
window.submitAddTask = function (form) {
  var memberEl = form.querySelector('[name=member]');
  var projEl = form.querySelector('[name=project]') || document.getElementById('modal-project-member');
  var data = {
    member:      memberEl ? memberEl.value : '',
    task:        form.querySelector('[name=task]').value,
    description: (form.querySelector('[name=description]') || {}).value || '',
    priority:    form.querySelector('[name=priority]').value,
    project_id:  projEl ? projEl.value : ''
  };
  // For managers the member dropdown is required; members self-assign on the backend
  if (memberEl && !data.member) { showToast('Please select a member', 'error'); return; }
  if (!data.task) { showToast('Task title is required', 'error'); return; }
  if (!data.description.trim()) { showToast('Task description is required', 'error'); return; }
  fetch('/api/task/add', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data)
  }).then(function (r) { return r.json(); }).then(function (d) {
    if (d.ok) {
      closeModal('add-task-modal');
      showToast('Task added', 'success');
      location.reload();
    } else {
      showToast(d.error || 'Failed', 'error');
    }
  });
};

/* ── Delete task ── */
window.deleteTask = function (taskId) {
  if (!confirm('Delete this task?')) return;
  fetch('/api/task/delete-id', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ task_id: taskId })
  }).then(function (r) { return r.json(); }).then(function (d) {
    if (d.ok) {
      var card = document.querySelector('.task-card[data-id="' + taskId + '"]');
      if (card) card.remove();
      showToast('Task deleted', 'success');
    } else { showToast('Delete failed', 'error'); }
  });
};

/* ── Projects page ── */
window.initProjects = function () {
  // Task reorder within each project
  document.querySelectorAll('.project-task-list').forEach(function (ul) {
    if (typeof Sortable === 'undefined') return;
    Sortable.create(ul, {
      animation: 120,
      ghostClass: 'sortable-ghost',
      draggable: '.project-task-item',
      onEnd: function (evt) {
        var tid   = evt.item.dataset.tid;
        var order = evt.newIndex + 1;
        fetch('/api/project/task/' + tid + '/reorder', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ sort_order: order })
        });
      }
    });
  });
};

window.addProjectMember = function (pid, selectEl) {
  var member = selectEl.value;
  if (!member) return;
  fetch('/api/project/' + pid + '/member/add', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ member: member })
  }).then(function (r) { return r.json(); }).then(function (d) {
    if (d.ok) { showToast('Member added', 'success'); location.reload(); }
    else showToast(d.error || 'Failed', 'error');
  });
};

window.removeProjectMember = function (pid, member) {
  fetch('/api/project/' + pid + '/member/remove', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ member: member })
  }).then(function (r) { return r.json(); }).then(function (d) {
    if (d.ok) { showToast('Member removed', 'success'); location.reload(); }
    else showToast(d.error || 'Failed', 'error');
  });
};

window.addProjectTask = function (pid, btn) {
  var wrap  = btn.closest('.project-add-task');
  var input = wrap.querySelector('input[name=ptask-title]');
  var title = input ? input.value.trim() : '';
  if (!title) return;
  fetch('/api/project/' + pid + '/task/add', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title: title, assignee: '' })
  }).then(function (r) { return r.json(); }).then(function (d) {
    if (d.ok) { showToast('Task added', 'success'); location.reload(); }
    else showToast(d.error || 'Failed', 'error');
  });
};

window.deleteProjectTask = function (tid) {
  fetch('/api/project/task/' + tid + '/delete', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' }
  }).then(function (r) { return r.json(); }).then(function (d) {
    if (d.ok) {
      var el = document.querySelector('.project-task-item[data-tid="' + tid + '"]');
      if (el) el.remove();
      showToast('Task removed', 'success');
    } else showToast('Failed', 'error');
  });
};

window.toggleProjectExpand = function (btn) {
  var card  = btn.closest('.project-card');
  var body  = card.querySelector('.project-tasks-body');
  if (!body) return;
  var open = body.style.display !== 'none';
  body.style.display = open ? 'none' : '';
  btn.querySelector('.expand-label').textContent = open ? 'Show tasks' : 'Hide tasks';
};

/* ── Toast notifications ── */
function showToast(msg, type) {
  var t = document.createElement('div');
  t.className = 'flash flash-' + (type || 'success');
  t.style.cssText = 'position:fixed;bottom:20px;right:20px;z-index:9999;min-width:200px;animation:toast-in .2s ease';
  t.textContent = msg;
  document.body.appendChild(t);
  setTimeout(function () { t.style.opacity = '0'; t.style.transition = 'opacity .3s'; setTimeout(function () { t.remove(); }, 300); }, 2800);
}

/* ── Socket.IO real-time ── */
window.initSocket = function () {
  if (typeof io === 'undefined') return;
  var socket = io({ transports: ['websocket', 'polling'] });
  socket.on('connect', function () { socket.emit('join', {}); });
  socket.on('task_moved',   function () { location.reload(); });
  socket.on('task_status',  function (d) {
    var sel = document.querySelector('[data-task-id="' + d.task_id + '"]');
    if (sel) sel.value = d.status;
  });
  socket.on('board_refresh',   function () { location.reload(); });
  socket.on('project_updated', function () {
    if (document.querySelector('.projects-grid')) location.reload();
  });
  window._socket = socket;
};
