import MarkdownIt from 'markdown-it';
import footnote from 'markdown-it-footnote';
import deflist from 'markdown-it-deflist';
import taskLists from 'markdown-it-task-lists';
import texmath from 'markdown-it-texmath';
import katex from 'katex';
import DOMPurify from 'dompurify';

const markdown = new MarkdownIt({html:true, linkify:true})
  .use(footnote)
  .use(deflist)
  .use(taskLists)
  .use(texmath, {engine:katex, delimiters:['dollars', 'brackets', 'gitlab'],
    katexOptions:{output:'mathml', maxExpand:100, maxSize:20, strict:'ignore'}});

export function render(source) {
  return DOMPurify.sanitize(markdown.render(source), {
    USE_PROFILES:{html:true, mathMl:true},
    RETURN_DOM_FRAGMENT:true,
    ALLOW_DATA_ATTR:false,
    FORBID_TAGS:['audio', 'video', 'form', 'button'],
    FORBID_ATTR:['style', 'ping', 'srcset', 'autofocus'],
  });
}
