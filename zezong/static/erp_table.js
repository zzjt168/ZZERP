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
  function renderTable(containerId, columns, data, opts) {
    opts = opts || {};
    var el = typeof containerId === 'string' ? document.getElementById(containerId) : containerId;
    if (!el) return null;
    var cols = Array.isArray(columns) ? columns : [];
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
      var cls = ['erp-th'];
      if (col.fixed === 'right') cls.push('col-fixed-right');
      if (col.fixed === 'left') cls.push('col-fixed-left');
      var ac = alignClass(col.align);
      if (ac) cls.push(ac);
      var style = '';
      if (col.width != null && col.width !== '') {
        var w = typeof col.width === 'number' ? (col.width + 'px') : String(col.width);
        style = 'width:' + w + ';min-width:' + w + ';max-width:' + w;
      }
      var title = col.title == null ? '' : String(col.title);
      var sortAttr = col.sortKey ? (' data-sort="' + escapeHtml(col.sortKey) + '"') : '';
      return '<th class="' + cls.join(' ') + '"' + (style ? ' style="' + style + '"' : '') + sortAttr + '>' +
        (col.headHtml != null ? col.headHtml : escapeHtml(title)) +
        '</th>';
    }).join('');
    thead.innerHTML = '<tr' + (headId ? ' id="' + escapeHtml(headId) + '"' : '') + '>' + headHtml + '</tr>';

    if (!rows.length) {
      var empty = opts.emptyHtml || ('<div class="empty">' + escapeHtml(opts.emptyText || '暂无数据') + '</div>');
      tbody.innerHTML = '<tr><td colspan="' + cols.length + '">' + empty + '</td></tr>';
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
        var cls = [];
        if (col.fixed === 'right') cls.push('col-fixed-right');
        if (col.fixed === 'left') cls.push('col-fixed-left');
        var ac = alignClass(col.align);
        if (ac) cls.push(ac);
        if (col.ellipsis) cls.push('cell-ellipsis');
        if (col.tdClass) cls.push(String(col.tdClass));
        var style = '';
        if (col.width != null && col.width !== '') {
          var w2 = typeof col.width === 'number' ? (col.width + 'px') : String(col.width);
          style = 'width:' + w2 + ';min-width:' + w2 + ';max-width:' + w2;
        }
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
    return table;
  }

  global.ErpTable = {
    escapeHtml: escapeHtml,
    fmtMoney: fmtMoney,
    statusTag: statusTag,
    renderTable: renderTable,
  };
})(typeof window !== 'undefined' ? window : globalThis);
