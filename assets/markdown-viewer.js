'use strict';

function createMarkdownViewer(dialog, request) {
  const title = dialog.querySelector('h2');
  const body = dialog.querySelector('.markdown-body');
  const raw = dialog.querySelector('a');
  const back = dialog.querySelector('#markdown-back');
  let navigation = [];
  let loading;

  function localRoute(kind, file, path) {
    return kind + '/' + file + (path ? '?' + new URLSearchParams({path}) : '');
  }

  function slug(label) {
    return label.trim().toLowerCase().replace(/[^\p{L}\p{N}_\-\s]/gu, '').replace(/\s/g, '-');
  }

  function scrollToSection(hash) {
    let id;
    try {
      id = decodeURIComponent(hash.slice(1));
    } catch {
      return;
    }
    const section = body.querySelector('#' + CSS.escape('markdown-heading-' + id));
    if (section) section.scrollIntoView({block:'start'});
  }

  function prepare(fragment, entry, relative) {
    const used = new Set();
    for (const node of fragment.querySelectorAll('[id], a[name], h1, h2, h3, h4, h5, h6')) {
      const base = node.id || node.getAttribute('name') || slug(node.textContent) || 'section';
      let id = base;
      for (let n = 1; used.has(id); n++) id = base + '-' + n;
      used.add(id);
      node.id = 'markdown-heading-' + id;
      node.removeAttribute('name');
    }
    const virtualBase = new URL(relative.split('/').map(encodeURIComponent).join('/'), 'https://markdown.invalid/');
    for (const node of fragment.querySelectorAll('img[src], a[href]')) {
      const image = node.localName === 'img';
      const attr = image ? 'src' : 'href';
      const value = node.getAttribute(attr);
      if (image) node.decoding = 'async';
      let url;
      try {
        url = new URL(value, virtualBase);
      } catch {
        node.removeAttribute(attr);
        continue;
      }
      if (url.origin !== virtualBase.origin) {
        if (!image) {
          node.target = '_blank';
          node.rel = 'noopener noreferrer';
        }
        continue;
      }
      let path;
      try {
        path = decodeURIComponent(url.pathname.slice(1));
      } catch {
        node.removeAttribute(attr);
        continue;
      }
      if (image) {
        node.src = localRoute('markdown-file', entry.file, path);
      } else if (/\.(?:md|markdown)$/i.test(path)) {
        node.href = localRoute('markdown-file', entry.file, path) + url.hash;
        node.addEventListener('click', event => {
          if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
          event.preventDefault();
          if (path === relative) {
            if (url.hash) scrollToSection(url.hash);
            else body.scrollTop = 0;
          } else {
            navigation.push({...entry, path:relative, scroll:body.scrollTop});
            load({file:entry.file, path, hash:url.hash, name:path.split('/').at(-1)});
          }
        });
      } else {
        node.href = localRoute('markdown-file', entry.file, path) + url.hash;
        node.target = '_blank';
        node.rel = 'noopener noreferrer';
      }
    }
  }

  async function load(entry) {
    loading?.abort();
    const controller = new AbortController();
    loading = controller;
    back.hidden = !navigation.length;
    title.textContent = entry.name;
    body.textContent = 'Loading…';
    raw.href = localRoute('markdown-file', entry.file, entry.path);
    try {
      const [data, renderer] = await Promise.all([
        request(localRoute('markdown', entry.file, entry.path), {signal:controller.signal}),
        import('./markdown/renderer.js'),
      ]);
      if (controller.signal.aborted) return;
      const fragment = renderer.render(data.source);
      prepare(fragment, entry, data.relative);
      title.textContent = data.name;
      body.replaceChildren(fragment);
      body.scrollTop = entry.scroll ?? 0;
      if (entry.hash && entry.scroll === undefined) scrollToSection(entry.hash);
    } catch (error) {
      if (!controller.signal.aborted) body.textContent = error.message;
    }
  }

  back.addEventListener('click', () => {
    if (navigation.length) {
      load(navigation.pop());
      body.focus({preventScroll:true});
    }
  });
  dialog.addEventListener('close', () => {
    if (dialog.open) return;
    loading?.abort();
    body.replaceChildren();
  });
  return (file, name) => {
    navigation = [];
    if (!dialog.open) dialog.showModal();
    load({file, name});
  };
}
