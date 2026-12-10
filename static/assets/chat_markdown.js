/* 聊天回答的轻量 Markdown 渲染器：离线、无第三方依赖。
 * 支持标题、加粗/斜体/删除线、行内代码、代码块、列表、表格、引用、分隔线与安全链接。
 * 安全策略：先转义 HTML，再解析 Markdown；链接只允许 http(s)，避免 raw HTML / javascript: 注入。
 */
(function (global) {
  'use strict';

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function inline(text) {
    var slots = [];

    function slot(html) {
      var key = '\u0000' + slots.length + '\u0000';
      slots.push(html);
      return key;
    }

    var out = text;

    // 行内代码优先占位，避免其中的 * / [ ] 被后续规则误解析
    out = out.replace(/`([^`\n]+)`/g, function (_, code) {
      return slot('<code>' + code + '</code>');
    });

    // 链接：只允许 http(s)；其他协议保留为纯文本
    out = out.replace(/\[([^\]\n]+)\]\(([^)\s]+)\)/g, function (_, label, url) {
      if (!/^https?:\/\//i.test(url)) {
        return slot(label + ' (' + url + ')');
      }
      return slot(
        '<a href="' + url + '" target="_blank" rel="noopener noreferrer">' + label + '</a>'
      );
    });

    out = out.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');
    out = out.replace(/__([^_\n]+)__/g, '<strong>$1</strong>');
    out = out.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, '$1<em>$2</em>');
    out = out.replace(/~~([^~\n]+)~~/g, '<del>$1</del>');

    return out.replace(/\u0000(\d+)\u0000/g, function (_, index) {
      return slots[Number(index)];
    });
  }

  function isTableSeparator(line) {
    return /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(line);
  }

  function splitRow(line) {
    var row = line.trim();
    if (row.charAt(0) === '|') row = row.slice(1);
    if (row.charAt(row.length - 1) === '|') row = row.slice(0, -1);
    return row.split('|').map(function (cell) { return cell.trim(); });
  }

  function isBlockStart(line, next) {
    if (line === undefined) return false;
    if (/^\s*```/.test(line)) return true;
    if (/^\s*#{1,6}\s+/.test(line)) return true;
    if (/^\s*(?:---+|\*\*\*+)\s*$/.test(line)) return true;
    if (/^\s*>\s?/.test(line)) return true;
    if (/^\s*[-*+]\s+/.test(line)) return true;
    if (/^\s*\d+\.\s+/.test(line)) return true;
    if (line.indexOf('|') !== -1 && next !== undefined && isTableSeparator(next)) return true;
    return false;
  }

  function renderMarkdown(value) {
    var source = String(value == null ? '' : value).replace(/\r\n?/g, '\n');
    var lines = source.split('\n');
    var out = [];
    var i = 0;

    while (i < lines.length) {
      var line = lines[i];

      if (!line.trim()) {
        i += 1;
        continue;
      }

      // 代码块
      var fence = line.match(/^\s*```(.*)$/);
      if (fence) {
        var lang = fence[1].trim();
        i += 1;
        var codeLines = [];
        while (i < lines.length && !/^\s*```\s*$/.test(lines[i])) {
          codeLines.push(lines[i]);
          i += 1;
        }
        if (i < lines.length) i += 1;
        var code = escapeHtml(codeLines.join('\n'));
        out.push(
          '<pre><code' +
            (lang ? ' class="language-' + escapeHtml(lang) + '"' : '') +
            '>' +
            code +
            '</code></pre>'
        );
        continue;
      }

      // 标题
      var heading = line.match(/^\s*(#{1,6})\s+(.*)$/);
      if (heading) {
        var level = heading[1].length;
        out.push('<' + 'h' + level + '>' + inline(escapeHtml(heading[2].trim())) + '</h' + level + '>');
        i += 1;
        continue;
      }

      // 分隔线
      if (/^\s*(?:---+|\*\*\*+)\s*$/.test(line)) {
        out.push('<hr>');
        i += 1;
        continue;
      }

      // 引用
      if (/^\s*>\s?/.test(line)) {
        var quote = [];
        while (i < lines.length && /^\s*>\s?/.test(lines[i])) {
          quote.push(lines[i].replace(/^\s*>\s?/, ''));
          i += 1;
        }
        out.push(
          '<blockquote>' +
            quote.map(function (text) { return inline(escapeHtml(text)); }).join('<br>') +
            '</blockquote>'
        );
        continue;
      }

      // 表格
      if (line.indexOf('|') !== -1 && i + 1 < lines.length && isTableSeparator(lines[i + 1])) {
        var headers = splitRow(line);
        i += 2;
        var rows = [];
        while (i < lines.length && lines[i].indexOf('|') !== -1 && lines[i].trim()) {
          rows.push(splitRow(lines[i]));
          i += 1;
        }
        var head = headers
          .map(function (cell) { return '<th>' + inline(escapeHtml(cell)) + '</th>'; })
          .join('');
        var body = rows
          .map(function (row) {
            return '<tr>' + row.map(function (cell) { return '<td>' + inline(escapeHtml(cell)) + '</td>'; }).join('') + '</tr>';
          })
          .join('');
        out.push(
          '<div class="table-wrap"><table><thead><tr>' +
            head +
            '</tr></thead><tbody>' +
            body +
            '</tbody></table></div>'
        );
        continue;
      }

      // 无序列表
      if (/^\s*[-*+]\s+/.test(line)) {
        var items = [];
        while (i < lines.length && /^\s*[-*+]\s+/.test(lines[i])) {
          items.push(lines[i].replace(/^\s*[-*+]\s+/, ''));
          i += 1;
        }
        out.push('<ul>' + items.map(function (item) { return '<li>' + inline(escapeHtml(item)) + '</li>'; }).join('') + '</ul>');
        continue;
      }

      // 有序列表
      if (/^\s*\d+\.\s+/.test(line)) {
        var ordered = [];
        while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
          ordered.push(lines[i].replace(/^\s*\d+\.\s+/, ''));
          i += 1;
        }
        out.push('<ol>' + ordered.map(function (item) { return '<li>' + inline(escapeHtml(item)) + '</li>'; }).join('') + '</ol>');
        continue;
      }

      // 段落：直到空行或下一个块级结构
      var paragraph = [];
      while (
        i < lines.length &&
        lines[i].trim() &&
        !isBlockStart(lines[i], lines[i + 1])
      ) {
        paragraph.push(lines[i]);
        i += 1;
      }
      out.push(
        '<p>' +
          paragraph.map(function (text) { return inline(escapeHtml(text)); }).join('<br>') +
          '</p>'
      );
    }

    return out.join('\n');
  }

  global.renderChatMarkdown = renderMarkdown;
})(typeof window !== 'undefined' ? window : globalThis);
