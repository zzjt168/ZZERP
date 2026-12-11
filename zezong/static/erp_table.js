/**
 * 泽众智管 · 通用密度表
 * 普通 script 引入（非 ES module）。暴露 window.ErpTable。
 */
(function (global) {
  'use strict';

  function escapeHtml(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c];
    });
  }

  function fmtMoney(n) {
    var num = Number(n);
    if (!isFinite(num)) num = 0;
    return num.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  /**
   * 状态标签：已完成=绿、已过账=橙、草稿=灰、待审核=蓝
   * @param {string|object} status 状态文案或带 status/gjp_state 的行
   * @returns {string} HTML
   */
  function statusTag(status) {
    var raw = status;
    if (raw && typeof raw === 'object') {
      raw = raw.gjp_state || raw.status_label || raw.status || '';
    }
    var text = String(raw == null ? '' : raw).trim();
    var map = {
      draft: '草稿',
      confirmed: '已过账',
      posted: '已过账',
      partial: '部分调用',
      done: '已完成',
      completed: '已完成',
      void: '已红冲',
      rejected: '已拒绝',
      pending: '待审核',
      auditing: '待审核',
    };
    if (map[text]) text = map[text];
    var kind = 'muted';
    if (text === '已完成' || text === '全部调用' || text === '已结算') kind = 'success';
    else if (text === '已过账' || text === '部分调用') kind = 'warn';
    else if (text === '待审核' || text === '审核中') kind = 'info';
    else if (text === '草稿' || text === '未过账') kind = 'muted';
    else if (text === '已红冲' || text === '红冲单' || text === '已作废' || text === '已拒绝') kind = 'danger';
    return '<span class="erp-status-tag erp-status-' + kind + '">' + escapeHtml(text || '—') + '</span>';
  }

  function alignClass(align) {
    if (align === 'right' || align === 'num') return 'num';
    if (align === 'center') return 'erp-td-center';
    return '';
  }

  function cellHtml(col, row, rowIndex, data) {
    var raw;
    if (typeof col.render === 'function') {
      raw = col.render(row[col.key], row, rowIndex, data);
    } else if (col.key != null && Object.prototype.hasOwnProperty.call(row, col.key)) {
      raw = row[col.key];
    } else {
      raw = '';
    }
    if (raw == null) raw = '';
    // 默认转义；仅 col.html === true 时信任 render 返回的 HTML（调用方须自行 escape）
    if (col.html === true) return String(raw);
    return escapeHtml(raw);
  }

  /**
   * @param {string} containerId table 或容器 id
   * @param {Array<{key,title,width,align,fixed,render,html,rawHtml}>} columns
   * @param {Array<object>} data
   * @param {object} [opts]
   */
  function colWidthPx(col) {
    if (col == null || col.width == null || col.width === '') return 0;
    if (typeof col.width === 'number') return col.width;
    var n = parseInt(String(col.width), 10);
    return isFinite(n) ? n : 0;
  }

  /**
   * 左冻结最多 2 列：累计 left 偏移；最右一列打 edge 阴影类。
   * 右冻结列打 col-fixed-right（单列 right:0）。
   */
  function annotateFixedOffsets(columns) {
    var leftAcc = 0;
    var leftCount = 0;
    var lastLeftIdx = -1;
    var cols = (columns || []).map(function (col, idx) {
      var next = Object.assign({}, col);
      next._fixedSide = null;
      next._stickyLeft = null;
      next._stickyEdge = false;
      if (col.fixed === 'left' && leftCount < 2) {
        next._fixedSide = 'left';
        next._stickyLeft = leftAcc;
        leftAcc += colWidthPx(col);
        leftCount += 1;
        lastLeftIdx = idx;
      } else if (col.fixed === 'right') {
        next._fixedSide = 'right';
      }
      return next;
    });
    if (lastLeftIdx >= 0) cols[lastLeftIdx]._stickyEdge = true;
    return cols;
  }

  function fixedCellStyle(col) {
    var parts = [];
    if (col.width != null && col.width !== '') {
      var w = typeof col.width === 'number' ? (col.width + 'px') : String(col.width);
      parts.push('width:' + w, 'min-width:' + w, 'max-width:' + w);
    }
    if (col._fixedSide === 'left' && col._stickyLeft != null) {
      parts.push('left:' + col._stickyLeft + 'px');
    }
    return parts.length ? parts.join(';') : '';
  }

  function fixedCellClass(col, isHead) {
    var cls = isHead ? ['erp-th'] : [];
    if (col._fixedSide === 'left') {
      cls.push('col-fixed-left');
      if (col._stickyEdge) cls.push('col-fixed-left-edge');
    }
    if (col._fixedSide === 'right') cls.push('col-fixed-right');
    return cls;
  }

  function bindScrollHost(table) {
    var host = table.closest('.table-wrap, .ms-docs-table-wrap, .erp-table-scroll');
    if (!host) return;
    host.classList.add('erp-table-scroll');
    if (host.dataset.erpStickyBound === '1') return;
    host.dataset.erpStickyBound = '1';
    var sync = function () {
      var max = Math.max(0, host.scrollWidth - host.clientWidth);
      var sl = host.scrollLeft || 0;
      var canScroll = max > 2;
      var atEnd = !canScroll || sl >= max - 2;
      host.classList.toggle('is-scrollable-x', canScroll);
      host.classList.toggle('is-at-scroll-end', atEnd);
    };
    host.addEventListener('scroll', sync, { passive: true });
    if (typeof ResizeObserver !== 'undefined') {
      try {
        var ro = new ResizeObserver(sync);
        ro.observe(host);
        if (table) ro.observe(table);
      } catch (_e) { /* ignore */ }
    }
    setTimeout(sync, 0);
  }

  function renderTable(containerId, columns, data, opts) {
    opts = opts || {};
    var el = typeof containerId === 'string' ? document.getElementById(containerId) : containerId;
    if (!el) return null;
    var cols = annotateFixedOffsets(Array.isArray(columns) ? columns : []);
    var rows = Array.isArray(data) ? data : [];

    var table = el;
    if (String(el.tagName || '').toLowerCase() !== 'table') {
      table = el.querySelector('table.erp-table') || el.querySelector('table');
      if (!table) {
        table = document.createElement('table');
        table.className = 'erp-table';
        el.innerHTML = '';
        el.appendChild(table);
      }
    }
    table.classList.add('erp-table');

    var thead = table.tHead;
    if (!thead) {
      thead = document.createElement('thead');
      table.insertBefore(thead, table.firstChild);
    }
    var tbody = table.tBodies[0];
    if (!tbody) {
      tbody = document.createElement('tbody');
      table.appendChild(tbody);
    }

    var headId = opts.headRowId || '';
    var headHtml = cols.map(function (col) {
      var cls = fixedCellClass(col, true);
      var ac = alignClass(col.align);
      if (ac) cls.push(ac);
      if (col.sortKey && col.headHtml == null) cls.push('erp-th-sortable');
      var style = fixedCellStyle(col);
      var title = col.title == null ? '' : String(col.title);
      var sortAttr = col.sortKey ? (' data-sort="' + escapeHtml(col.sortKey) + '"') : '';
      var colLabel = col.colLabel != null ? String(col.colLabel) : title;
      var labelAttr = colLabel ? (' data-col-label="' + escapeHtml(colLabel) + '"') : '';
      var inner;
      if (col.headHtml != null) {
        inner = col.headHtml;
      } else if (col.sortKey) {
        var sortType = col.sortType || '';
        if (!sortType) {
          if (col.align === 'right' || col.align === 'num') sortType = 'number';
          else if (/日期|时间|date|time/i.test(title) || /_?date|_at$/i.test(String(col.sortKey))) sortType = 'date';
          else sortType = 'text';
        }
        inner = '<button type="button" class="docs-sort-btn erp-sort-btn" data-key="' +
          escapeHtml(col.sortKey) + '" data-type="' + escapeHtml(sortType) +
          '" data-label="' + escapeHtml(title) + '">' +
          '<span class="erp-sort-label">' + escapeHtml(title) + '</span>' +
          '<span class="docs-sort-arrows erp-sort-arrows" aria-hidden="true"><i class="up">↑</i><i class="down">↓</i></span>' +
          '</button>';
      } else {
        inner = escapeHtml(title);
      }
      return '<th class="' + cls.join(' ') + '"' + (style ? ' style="' + style + '"' : '') + sortAttr + labelAttr + '>' +
        inner +
        '</th>';
    }).join('');
    thead.innerHTML = '<tr' + (headId ? ' id="' + escapeHtml(headId) + '"' : '') + '>' + headHtml + '</tr>';

    if (!rows.length) {
      var empty = opts.emptyHtml || ('<div class="empty">' + escapeHtml(opts.emptyText || '暂无数据') + '</div>');
      tbody.innerHTML = '<tr><td colspan="' + cols.length + '">' + empty + '</td></tr>';
      bindScrollHost(table);
      return table;
    }

    var body = rows.map(function (row, i) {
      var rowAttrs = '';
      if (typeof opts.rowAttrs === 'function') {
        var ra = opts.rowAttrs(row, i) || {};
        Object.keys(ra).forEach(function (k) {
          rowAttrs += ' ' + k + '="' + escapeHtml(ra[k]) + '"';
        });
      }
      var tds = cols.map(function (col) {
        var cls = fixedCellClass(col, false);
        var ac = alignClass(col.align);
        if (ac) cls.push(ac);
        if (col.ellipsis) cls.push('cell-ellipsis');
        if (col.tdClass) cls.push(String(col.tdClass));
        var style = fixedCellStyle(col);
        var titleAttr = '';
        if (col.ellipsis) {
          var tip = typeof col.titleValue === 'function' ? col.titleValue(row) : (row[col.key] != null ? row[col.key] : '');
          if (tip) titleAttr = ' title="' + escapeHtml(tip) + '"';
        }
        return '<td class="' + cls.join(' ') + '"' + (style ? ' style="' + style + '"' : '') + titleAttr + '>' +
          cellHtml(col, row, i, rows) +
          '</td>';
      }).join('');
      return '<tr' + rowAttrs + '>' + tds + '</tr>';
    }).join('');
    tbody.innerHTML = body;
    bindScrollHost(table);
    return table;
  }

  /** 底部 ActionSheet 单例根节点 */
  var _actionSheetRoot = null;
  var _actionSheetClosing = false;

  function closeActionSheet() {
    if (!_actionSheetRoot || _actionSheetClosing) return;
    var root = _actionSheetRoot;
    _actionSheetClosing = true;
    root.classList.remove('is-open');
    var done = function () {
      if (root.parentNode) root.parentNode.removeChild(root);
      if (_actionSheetRoot === root) _actionSheetRoot = null;
      _actionSheetClosing = false;
    };
    var sheet = root.querySelector('.erp-actionsheet');
    var finished = false;
    var finishOnce = function () {
      if (finished) return;
      finished = true;
      done();
    };
    if (sheet) {
      sheet.addEventListener('transitionend', finishOnce, { once: true });
    }
    setTimeout(finishOnce, 280);
  }

  /**
   * 底部滑出 ActionSheet（无第三方库）。
   * @param {{items:Array<{label:string,danger?:boolean,disabled?:boolean,value?:*}>,onSelect?:Function,cancelText?:string,title?:string}} opts
   */
  function showActionSheet(opts) {
    opts = opts || {};
    if (_actionSheetRoot) {
      if (_actionSheetRoot.parentNode) _actionSheetRoot.parentNode.removeChild(_actionSheetRoot);
      _actionSheetRoot = null;
      _actionSheetClosing = false;
    }
    var items = Array.isArray(opts.items) ? opts.items : [];
    var root = document.createElement('div');
    root.className = 'erp-actionsheet-root';
    root.setAttribute('role', 'dialog');
    root.setAttribute('aria-modal', 'true');
    if (opts.title) root.setAttribute('aria-label', String(opts.title));

    var mask = document.createElement('button');
    mask.type = 'button';
    mask.className = 'erp-actionsheet-mask';
    mask.setAttribute('aria-label', '关闭');
    mask.addEventListener('click', function () { closeActionSheet(); });

    var sheet = document.createElement('div');
    sheet.className = 'erp-actionsheet';

    if (opts.title) {
      var titleEl = document.createElement('div');
      titleEl.className = 'erp-actionsheet-title';
      titleEl.textContent = String(opts.title);
      sheet.appendChild(titleEl);
    }

    var list = document.createElement('div');
    list.className = 'erp-actionsheet-list';
    items.forEach(function (item, i) {
      item = item || {};
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'erp-actionsheet-item'
        + (item.danger ? ' is-danger' : '')
        + (item.disabled ? ' is-disabled' : '');
      btn.textContent = item.label != null ? String(item.label) : '';
      if (item.disabled) btn.disabled = true;
      btn.addEventListener('click', function () {
        closeActionSheet();
        if (typeof opts.onSelect === 'function') opts.onSelect(item, i);
      });
      list.appendChild(btn);
    });
    sheet.appendChild(list);

    var cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.className = 'erp-actionsheet-cancel';
    cancel.textContent = opts.cancelText || '取消';
    cancel.addEventListener('click', function () { closeActionSheet(); });
    sheet.appendChild(cancel);

    root.appendChild(mask);
    root.appendChild(sheet);
    document.body.appendChild(root);
    _actionSheetRoot = root;
    // 下一帧再加 is-open，触发自底向上滑入
    requestAnimationFrame(function () {
      requestAnimationFrame(function () {
        if (_actionSheetRoot === root) root.classList.add('is-open');
      });
    });
    return root;
  }

  function isActionSheetOpen() {
    return !!(!_actionSheetClosing && _actionSheetRoot && _actionSheetRoot.classList.contains('is-open'));
  }

  global.ErpTable = {
    escapeHtml: escapeHtml,
    fmtMoney: fmtMoney,
    statusTag: statusTag,
    renderTable: renderTable,
    showActionSheet: showActionSheet,
    closeActionSheet: closeActionSheet,
    isActionSheetOpen: isActionSheetOpen,
  };
})(typeof window !== 'undefined' ? window : globalThis);
