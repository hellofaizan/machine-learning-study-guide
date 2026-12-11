'use strict';

const byId = id => document.getElementById(id);
const nav = byId('weeks');
const content = byId('content');
const studyPane = content.closest('main');
const mobileView = matchMedia('(max-width: 650px)');
const search = byId('search');
const searchForm = byId('global-search');
const searchToggle = byId('search-toggle');
const themeToggle = byId('theme-toggle');
const systemDark = matchMedia('(prefers-color-scheme: dark)');
const searchCourse = byId('search-course');
const searchUnit = byId('search-unit');
const searchCompletion = byId('search-completion');
const searchKind = byId('search-kind');
const filters = [searchCourse, searchUnit, searchCompletion, searchKind];
const player = byId('player');
const playerFrame = byId('player-frame');
const previewDialog = byId('markdown-viewer');
const previewMarkdown = createMarkdownViewer(previewDialog, request);
const playerComplete = byId('player-complete');
const chooser = byId('app-chooser');
const kinds = {Video:['▶','Lecture'], Notebook:['◇','Lab'], Quiz:['?','Quiz'],
  Assignment:['✎','Assignment'], Reference:['≡','Reading'], Slides:['≡','Slides'],
  'Online lab':['↗','Online lab'], Project:['✎','Project']};
const programTitles = {ml:'Machine Learning Specialization', project:'Project checkpoint',
  dl:'Deep Learning Specialization', fast:'fast.ai', mit:'MIT 6.S191'};
const speeds = [0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3];
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const units = [];
const unitById = new Map();
const sections = new Map();
const courseBlocks = new Map();
const programBlocks = new Map();
const lastWeekByCourse = new Map();
const studySteps = new Map();
let storage = {};
let theme = 'system';
let activeWeek;
let activeItem;
let activeScroll;
let lastSavedPosition;
let resumePoint;
let positionTimer;
let studyView = false;
let hideCompleted = false;
let videoPositions = {};
let visitedFiles = new Set();
let watching;
let activity;
let exerciseIndex;
let completed = new Set();
let savedItems = new Set();
let canSave = false;
let serverStopped = false;
let viewGeneration = 0;
let noticeTimer;
let chooserRequest;
let searchTimer;
let celebrationTimer;
let audio;
let streakRequest = 0;
const savingCompletions = new Set();
const savingBookmarks = new Set();

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function anchor(label, href, local = true) {
  const link = el('a', label);
  link.href = href;
  if (local) link.dataset.route = '';
  else {
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
  }
  return link;
}

function weekLabel(week) {
  const match = /^(Week|Lecture|Lab|Lesson) (\d+) · (.+)$/.exec(week.title);
  return match ? {type: match[1], number:match[2], title:match[3]} : {title:week.title};
}

function button(label, action, className) {
  const node = el('button', label, className);
  node.type = 'button';
  node.addEventListener('click', action);
  return node;
}

function showSearch(open, focus = true) {
  searchForm.hidden = !open;
  searchToggle.setAttribute('aria-expanded', String(open));
  if (!open) byId('search-filters').open = false;
  if (focus) (open ? search : searchToggle).focus({preventScroll:true});
}

function applyTheme(preference = theme) {
  theme = preference;
  const dark = theme === 'dark' || (theme === 'system' && systemDark.matches);
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  themeToggle.setAttribute('aria-pressed', String(dark));
  themeToggle.querySelector('use').setAttribute('href', dark ? '#icon-sun' : '#icon-moon');
}

function note(message, error = false) {
  clearTimeout(noticeTimer);
  const status = byId('status');
  status.classList.toggle('error', error);
  status.textContent = message;
  noticeTimer = setTimeout(() => { status.textContent = ''; }, 5500);
}

async function request(path, options = {}) {
  if (serverStopped) throw new Error('The guide server is stopped. Open Machine Learning Study Guide from the app menu.');
  const response = await fetch(path, options);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.message || 'The local guide could not complete this request.');
  return payload;
}

async function openLocal(path) {
  try {
    const data = await request(path, {method:'POST'});
    note(data.message);
    return true;
  } catch (error) {
    note(error.message, true);
    return false;
  }
}

async function copyPath(file, terminal) {
  try {
    const data = await request('path/' + file);
    const text = terminal ? data.shell : data.path;
    try {
      await navigator.clipboard.writeText(text);
      note(terminal ? 'Terminal-ready path copied.' : 'File path copied.');
    } catch {
      window.prompt('Copy this file path', text);
    }
  } catch (error) {
    note(error.message, true);
  }
}

async function chooseApp(file, visitKey) {
  chooserRequest?.abort();
  const controller = new AbortController();
  chooserRequest = controller;
  const list = byId('chooser-apps');
  const error = byId('chooser-error');
  byId('chooser-file').textContent = '';
  error.textContent = '';
  list.textContent = 'Finding installed apps…';
  chooser.showModal();
  try {
    const data = await request('apps/' + file, {signal: controller.signal});
    if (controller.signal.aborted) return;
    byId('chooser-file').textContent = data.name;
    list.replaceChildren();
    const other = el('details', undefined, 'other-apps');
    other.append(el('summary', 'Other installed apps'));
    for (const app of data.apps) {
      const element = button(app.name, async () => {
        try {
          const result = await request('open/' + file + '/with/' + app.key, {method:'POST'});
          recordVisit(visitKey);
          if (controller.signal.aborted) return;
          chooser.close();
          note(result.message);
        } catch (failure) {
          if (!controller.signal.aborted) error.textContent = failure.message;
        }
      }, 'app-choice');
      if (app.detail) {
        element.append(el('span', app.detail));
        list.append(element);
      } else {
        other.append(element);
      }
    }
    if (other.children.length > 1) list.append(other);
    if (!data.apps.length) list.textContent = 'No file-opening apps were found.';
  } catch (failure) {
    if (!controller.signal.aborted) {
      list.replaceChildren();
      error.textContent = failure.message;
    }
  }
}

chooser.addEventListener('close', () => chooserRequest?.abort());

function saveVideo(session, force = false) {
  const {media, key} = session;
  if (!key || !session.restored || media.readyState === 0) return;
  const seconds = media.ended || media.duration - media.currentTime < 3 ? 0 : Math.floor(media.currentTime);
  if (seconds === session.saved || (!force && Math.abs(seconds - session.saved) < 8)) return;
  session.saved = seconds;
  videoPositions[key] = seconds;
  request('playback/' + key + '/' + seconds, {method:'POST', keepalive:true}).catch(() => {});
}

function sampleAmbient(media) {
  const canvas = el('canvas');
  canvas.width = 2;
  canvas.height = 2;
  const context = canvas.getContext('2d', {willReadFrequently:true});
  const paint = () => {
    if (reducedMotion.matches || !context || media.readyState < 2) return;
    try {
      context.drawImage(media, 0, 0, 2, 2);
      const pixels = context.getImageData(0, 0, 2, 2).data;
      const tone = column => {
        const base = column * 4;
        const shade = [0, 1, 2].map(i => Math.round((pixels[base + i] + pixels[base + 8 + i]) * .34));
        return 'rgb(' + shade.join(' ') + ' / .85)';
      };
      player.style.setProperty('--ambient-left', tone(0));
      player.style.setProperty('--ambient-right', tone(1));
    } catch {
      clearInterval(timer);
    }
  };
  const timer = setInterval(paint, 480);
  return () => {
    clearInterval(timer);
    player.style.removeProperty('--ambient-left');
    player.style.removeProperty('--ambient-right');
  };
}

function showPlaybackFeedback(session, label, side = 'center') {
  clearTimeout(session.feedbackTimer);
  session.hud.textContent = label;
  session.hud.dataset.side = side;
  session.hud.classList.add('visible');
  session.feedbackTimer = setTimeout(() => session.hud.classList.remove('visible'), 1250);
}

function seekVideo(seconds) {
  const session = watching;
  if (!session) return;
  const {media} = session;
  const side = seconds < 0 ? 'left' : 'right';
  if (media.error) return;
  if (!Number.isFinite(media.duration)) {
    session.pendingSeek += seconds;
    showPlaybackFeedback(session, session.pendingSeek ? 'Seek queued' : 'Seek canceled', side);
    return;
  }
  const before = media.currentTime;
  const target = Math.max(0, Math.min(before + seconds, media.duration));
  if (target === before) {
    showPlaybackFeedback(session, seconds < 0 ? 'Start of video' : 'End of video', side);
    return;
  }
  media.currentTime = target;
  const now = performance.now();
  const delta = target - before;
  session.seekTotal = now - session.lastSeek < 650 && Math.sign(session.seekTotal) === Math.sign(delta)
    ? session.seekTotal + delta : delta;
  session.lastSeek = now;
  const total = session.seekTotal;
  showPlaybackFeedback(session, (total < 0 ? '↶ −' : '↷ +') +
    Number(Math.abs(total).toFixed(1)) + 's', side);
}

function changePlaybackSpeed(direction) {
  const session = watching;
  if (!session) return;
  const current = session.media.playbackRate;
  const speed = direction > 0 ? speeds.find(n => n > current) : speeds.findLast(n => n < current);
  if (speed !== undefined) session.media.playbackRate = speed;
  showPlaybackFeedback(session, session.media.playbackRate + '× speed');
}

function updatePlayerCompletion() {
  const id = watching?.step?.id;
  playerComplete.hidden = !id || !canSave;
  playerComplete.disabled = !id || savingCompletions.has(id);
  playerComplete.textContent = completed.has(id) ? '✓ Completed' : 'Mark complete';
  playerComplete.setAttribute('aria-pressed', String(completed.has(id)));
}

function play(link, title, step) {
  if (watching) closePlayback();
  const media = el('video');
  media.id = 'video';
  media.controls = true;
  media.playsInline = true;
  media.preload = 'metadata';
  const abort = new AbortController();
  const options = {signal:abort.signal};
  const saved = videoPositions[link.resumeKey] || 0;
  const hud = el('div', '', 'playback-feedback');
  hud.setAttribute('role', 'status');
  const session = {media, hud, step, key:link.resumeKey, visitKey:link.visitKey, file:link.file,
                   course:link.course, saved, restored:false, pendingSeek:0, abort, controls:null,
                   stopAmbient:sampleAmbient(media)};
  watching = session;
  updatePlayerCompletion();
  byId('playback-rate').textContent = '1×';
  activity?.sample();

  const playerContext = byId('player-context');
  byId('playing').textContent = title;
  playerContext.hidden = true;
  if (link.captions !== undefined) {
    const track = el('track');
    track.kind = 'captions';
    track.src = 'captions/' + link.captions;
    track.srclang = 'en';
    track.label = 'English';
    media.append(track);
  }
  media.addEventListener('loadedmetadata', () => {
    if (saved > 0 && saved < media.duration - 3) {
      media.currentTime = saved;
      playerContext.textContent = 'Resumed at ' + new Date(saved * 1000).toISOString().slice(11, 19);
      playerContext.hidden = false;
    }
    session.restored = true;
    if (session.pendingSeek) seekVideo(session.pendingSeek);
    session.pendingSeek = 0;
  }, {...options, once:true});
  media.addEventListener('timeupdate', () => saveVideo(session), options);
  media.addEventListener('ratechange', () => {
    const rate = media.playbackRate + '×';
    byId('playback-rate').textContent = rate;
    showPlaybackFeedback(session, rate + ' speed');
  }, options);
  for (const event of ['pause', 'seeked', 'ended']) {
    media.addEventListener(event, () => saveVideo(session, true), options);
  }
  for (const event of ['playing', 'waiting', 'pause', 'ended', 'seeking', 'seeked']) {
    media.addEventListener(event, () => activity?.sample(), options);
  }
  media.addEventListener('error', () => {
    playerContext.textContent = 'This video could not play in the guide. Open it in VLC.';
    playerContext.hidden = false;
    session.hud.classList.remove('visible');
  }, options);
  playerFrame.replaceChildren(media);
  media.src = 'file/' + link.file;
  player.showModal();
  playerFrame.focus({preventScroll:true});
  if (window.Plyr) {
    try {
      session.controls = new window.Plyr(media, {
        title, iconUrl:'assets/plyr/plyr.svg', blankVideo:'assets/plyr/blank.mp4',
        controls:['play-large','play','progress','current-time','duration','mute','volume','captions','settings','pip','fullscreen'],
        settings:['captions','speed','loop'], speed:{selected:1, options:speeds},
        captions:{active:false, language:'en', update:true}, tooltips:{controls:true, seek:true},
        keyboard:{focused:false, global:false}, invertTime:false, storage:{enabled:false},
      });
    } catch {
      media.controls = true;
    }
  }
  (media.closest('.plyr') || playerFrame).append(hud);
  recordVisit(link.activityKey || link.visitKey);
  media.play().catch(() => {});
}

byId('seek-back').addEventListener('click', () => seekVideo(-10));
byId('seek-forward').addEventListener('click', () => seekVideo(10));
byId('speed-down').addEventListener('click', () => changePlaybackSpeed(-1));
byId('speed-up').addEventListener('click', () => changePlaybackSpeed(1));
playerComplete.addEventListener('click', () => {
  const id = watching?.step?.id;
  if (id) setCompletion(id, !completed.has(id));
});

byId('player-vlc').addEventListener('click', async () => {
  if (!watching) return;
  const session = watching;
  session.media.pause();
  if (await openLocal('open/' + session.file + '/vlc')) recordVisit(session.visitKey);
});

window.addEventListener('keydown', event => {
  const target = event.target;
  if (!watching || !player.open || event.altKey || event.ctrlKey || event.metaKey ||
      event.isComposing || target.closest?.('select, textarea, input:not([type="range"]), [contenteditable]')) return;
  const {media, controls} = watching;
  const key = event.key.toLowerCase();
  const inSettings = target.closest?.('.plyr__menu__container');
  if (inSettings && key.startsWith('arrow')) return;
  if (key === 'escape') {
    const settings = playerFrame.querySelector('button[data-plyr="settings"][aria-expanded="true"]');
    if (settings) {
      event.preventDefault();
      if (!inSettings) settings.click();
    }
    return;
  }
  if (target.matches?.('input[data-plyr="volume"]') && key.startsWith('arrow')) return;
  if (key === 'k' || (key === ' ' && !target.closest?.('button, a, input'))) {
    if (event.repeat) return event.preventDefault();
    if (media.paused) media.play().catch(() => {});
    else media.pause();
  } else if (key === 'j' || key === 'l' || key === 'arrowleft' || key === 'arrowright') {
    seekVideo(key === 'j' || key === 'arrowleft' ? -10 : 10);
  } else if (/^[0-9]$/.test(key) && Number.isFinite(media.duration)) {
    media.currentTime = media.duration * Number(key) / 10;
    showPlaybackFeedback(watching, Number(key) * 10 + '%');
  } else if (key === 'm') {
    media.muted = !media.muted;
    showPlaybackFeedback(watching, media.muted ? 'Muted' : 'Sound on');
  } else if (key === 'arrowup' || key === 'arrowdown') {
    media.volume = Math.max(0, Math.min(1, media.volume + (key === 'arrowup' ? .1 : -.1)));
    showPlaybackFeedback(watching, 'Volume ' + Math.round(media.volume * 100) + '%');
  } else if (key === 'c' && media.textTracks.length) {
    if (controls) controls.toggleCaptions();
    else {
      const track = media.textTracks[0];
      track.mode = track.mode === 'showing' ? 'hidden' : 'showing';
    }
  } else if (key === 'f') {
    if (controls) controls.fullscreen.toggle();
    else if (document.fullscreenElement) document.exitFullscreen()?.catch(() => {});
    else playerFrame.requestFullscreen?.().catch(() => {});
  } else if (key === '<' || key === '>' || (event.shiftKey && ['Comma', 'Period'].includes(event.code))) {
    changePlaybackSpeed(key === '>' || (key !== '<' && event.code === 'Period') ? 1 : -1);
  } else return;
  event.preventDefault();
  event.stopPropagation();
  activity?.interact();
}, {capture:true});

window.addEventListener('pagehide', () => {
  if (watching) saveVideo(watching, true);
});

function closePlayback() {
  if (!watching) return;
  const session = watching;
  watching = undefined;
  clearTimeout(session.feedbackTimer);
  byId('player-celebration').replaceChildren();
  activity?.sample();
  session.stopAmbient();
  saveVideo(session, true);
  session.abort.abort();
  session.media.pause();
  session.controls?.destroy();
  session.media.removeAttribute('src');
  session.media.load();
  playerFrame.replaceChildren();
}

player.addEventListener('close', () => {
  if (!player.open) closePlayback();
});

function applyVisited(row, key) {
  if (!key) return;
  row.dataset.visitKey = key;
  row.toggleAttribute('data-visited', visitedFiles.has(key));
}

function recordVisit(key) {
  if (!key || visitedFiles.has(key)) return;
  visitedFiles.add(key);
  const rows = document.querySelectorAll('.row[data-visit-key="' + key + '"]');
  rows.forEach(row => row.setAttribute('data-visited', ''));
  request('visited/' + key, {method:'POST', keepalive:true}).catch(() => {
    visitedFiles.delete(key);
    document.querySelectorAll('.row[data-visit-key="' + key + '"]')
      .forEach(row => row.removeAttribute('data-visited'));
  });
}

function action(link, title, primary = false, step) {
  if (link.action === 'browse') return anchor(link.label, '#exercise/' + link.file);
  if (link.action === 'external') return anchor(link.label, link.url, false);
  if (link.action === 'play') return button(link.label, () => play(link, title, step), primary ? 'primary' : '');
  if (link.markdown && link.action !== 'view') return button(link.label, () => {
    previewMarkdown(link.file, title);
    recordVisit(link.visitKey);
  }, primary ? 'primary' : '');
  if (link.action === 'vlc' || link.action === 'open') {
    const route = 'open/' + link.file + (link.action === 'vlc' ? '/vlc' : '');
    return button(link.label, async () => {
      if (await openLocal(route)) recordVisit(link.visitKey);
    }, primary ? 'primary' : '');
  }
  const fileLink = anchor(link.label, 'file/' + link.file, false);
  fileLink.addEventListener('click', () => recordVisit(link.visitKey));
  if (primary) fileLink.className = 'primary';
  return fileLink;
}

function actions(links, title, compact = false, step) {
  const wrapper = el('div', undefined, 'actions');
  if (!links.length) return wrapper;
  if (!compact) {
    wrapper.append(...links.map(link => action(link, title, false, step)));
    return wrapper;
  }
  const [first, ...remaining] = links;
  const main = action(first.file !== undefined && first.action !== 'browse' ? {...first, label:'Open'} : first,
                      title, true, step);
  main.title = first.action === 'play' ? 'Play in the guide' : first.label;
  wrapper.append(main);
  if (first.file === undefined || first.action === 'browse') return wrapper;
  wrapper.append(button('Open with', () => chooseApp(first.file, first.visitKey)));
  const more = el('details', undefined, 'file-actions');
  const summary = el('summary', '⋯');
  summary.setAttribute('aria-label', 'More file actions');
  summary.title = 'More file actions';
  const menu = el('div', undefined, 'file-menu');
  menu.append(
    button('Show in file manager', () => openLocal('open/' + first.file + '/folder')),
    button('Copy path for terminal', () => copyPath(first.file, true)),
    button('Copy raw path', () => copyPath(first.file, false)),
  );
  if (remaining.length) {
    menu.append(el('hr'), ...remaining.map(link =>
      action(link.action === 'play' ? {...link, activityKey:first.visitKey} : link, title, false, step)));
  }
  menu.addEventListener('click', event => {
    if (event.target.closest('button, a')) more.open = false;
  });
  more.append(summary, menu);
  wrapper.append(more);
  return wrapper;
}

function trackCount(list) {
  return list.filter(step => step.item.id && completed.has(step.item.id)).length;
}

function updateProgress() {
  byId('header-progress').hidden = !canSave;
  byId('header-completed').textContent = completed.size.toLocaleString() + (completed.size === 1 ? ' item completed' : ' items completed');
  for (const [id, block] of courseBlocks) {
    const section = sections.get(id);
    const done = trackCount(section.steps);
    block.progress.hidden = !canSave;
    block.progress.max = section.steps.length || 1;
    block.progress.value = done;
    block.count.textContent = canSave ? done + '/' + section.steps.length : 'Unavailable';
    block.trigger.style.setProperty('--completed-width', done / block.progress.max * 100 + '%');
  }
}

async function refreshHeaderStreak() {
  if (!canSave || serverStopped) return;
  const generation = ++streakRequest;
  try {
    const data = await request('activity');
    if (generation === streakRequest) {
      byId('header-streak').textContent = '✦ ' + data.currentStreak.toLocaleString() + '-day streak';
    }
  } catch {
    // Progress remains usable when study activity is temporarily unavailable.
  }
}

function unlockCompletionSound() {
  try {
    const Context = window.AudioContext || window.webkitAudioContext;
    if (!Context) return;
    audio ||= new Context();
    return audio.resume().catch(() => {});
  } catch {
    // The visual confirmation also works when audio is unavailable.
  }
}

function playCompletionSound(level) {
  if (audio?.state !== 'running') return;
  const notes = [
    [659.25, 880],
    [587.33, 739.99, 880],
    [523.25, 659.25, 783.99, 1046.5],
    [523.25, 659.25, 783.99, 987.77, 1046.5],
  ][level];
  const start = audio.currentTime;
  notes.forEach((pitch, index) => {
    const time = start + index * .075;
    const oscillator = audio.createOscillator();
    const gain = audio.createGain();
    oscillator.type = 'sine';
    oscillator.frequency.value = pitch;
    gain.gain.setValueAtTime(.0001, time);
    gain.gain.exponentialRampToValueAtTime(.095, time + .02);
    gain.gain.exponentialRampToValueAtTime(.0001, time + .28);
    oscillator.connect(gain).connect(audio.destination);
    oscillator.start(time);
    oscillator.stop(time + .29);
  });
}

function celebrateCompletion({item, week}, row, soundReady) {
  const {section} = week;
  const group = item.group || 'Study material';
  const weekSteps = section.steps.filter(step => step.week === week);
  const topicSteps = weekSteps.filter(step => (step.item.group || 'Study material') === group);
  const programSteps = [...sections.values()].filter(course => course.program === section.program)
    .flatMap(course => course.steps);
  const milestones = [];
  const done = list => list.length > 0 && trackCount(list) === list.length;
  if (done(topicSteps) && topicSteps.length < weekSteps.length) milestones.push(group + ' complete');
  if (done(weekSteps)) {
    const {type, number} = weekLabel(week);
    milestones.push(type ? type + ' ' + number + ' complete' : week.title + ' complete');
  }
  const courseDone = done(section.steps);
  const programDone = programSteps.length > section.steps.length && done(programSteps);
  if (courseDone) milestones.push(section.title + ' complete');
  if (programDone) {
    milestones.push(programTitles[section.program] + ' complete');
  }
  const level = programDone ? 3 : courseDone ? 2 : milestones.length ? 1 : 0;
  soundReady?.then(() => playCompletionSound(level));

  const notice = byId(player.open ? 'player-celebration' : 'celebration');
  clearTimeout(celebrationTimer);
  byId('celebration').replaceChildren();
  byId('player-celebration').replaceChildren();
  notice.dataset.level = level;
  const mark = el('span', level ? '✦' : '✓', 'celebration-mark');
  mark.setAttribute('aria-hidden', 'true');
  const text = el('div');
  text.append(el('strong', milestones.at(-1) || 'Item complete'));
  text.append(el('span', [item.title, ...milestones.slice(0, -1)].join(' · ')));
  notice.append(mark, text);
  celebrationTimer = setTimeout(() => notice.replaceChildren(), level ? 6500 : 3500);
  if (row && !reducedMotion.matches) {
    row.animate([{outline:'2px solid var(--teal)', outlineOffset:'-2px'},
                 {outline:'2px solid transparent', outlineOffset:'-2px'}], {duration:700});
  }
}

function syncCompletion(id) {
  const row = byId('step-' + id);
  const checkbox = row?.querySelector('.study-step input');
  if (checkbox) {
    checkbox.checked = completed.has(id);
    checkbox.disabled = !canSave || savingCompletions.has(id);
    row.classList.toggle('completed', checkbox.checked);
  }
  updatePlayerCompletion();
  return row;
}

async function setCompletion(id, next) {
  const step = studySteps.get(id);
  if (!canSave || !step || savingCompletions.has(id)) return;
  rememberStep(step.week, step.item);
  const soundReady = next ? unlockCompletionSound() : undefined;
  savingCompletions.add(id);
  const check = byId('step-' + id)?.querySelector('input');
  if (check) check.disabled = true;
  updatePlayerCompletion();
  try {
    await request('progress/' + id + '/' + (next ? 'complete' : 'incomplete'), {method:'POST'});
    if (next) completed.add(id);
    else completed.delete(id);
    const row = syncCompletion(id);
    updateProgress();
    const tools = byId('week-progress');
    if (tools?.dataset.showItem === id) delete tools.dataset.showItem;
    updateWeekProgress();
    refreshHeaderStreak();
    if (next) celebrateCompletion(step, row, soundReady);
    if (searchCompletion.value || (!player.open && byId('saved-lessons'))) render();
  } catch (error) {
    if (player.open) {
      const context = byId('player-context');
      context.textContent = error.message;
      context.hidden = false;
    } else note(error.message, true);
  } finally {
    savingCompletions.delete(id);
    syncCompletion(id);
  }
}

function studyScroll() {
  return Math.max(0, Math.round(mobileView.matches ? -studyPane.getBoundingClientRect().top : studyPane.scrollTop));
}

function moveStudyPane(scroll) {
  if (mobileView.matches) {
    window.scrollTo(0, scroll > 0 ? studyPane.getBoundingClientRect().top + window.scrollY + scroll : 0);
  } else {
    studyPane.scrollTop = scroll;
  }
}

function saveStudyPosition(week = activeWeek, item = activeItem, scroll = studyScroll()) {
  if (!week || !canSave || serverStopped) return;
  if (studyView && week === activeWeek) activeScroll = scroll;
  const position = week.id + '/' + (item || '-') + '/' + (scroll ?? '-');
  if (position === lastSavedPosition) return;
  lastSavedPosition = position;
  const previous = resumePoint;
  resumePoint = {week, item};
  request('position/' + position, {method:'POST', keepalive:true}).catch(() => {
    if (lastSavedPosition === position) {
      lastSavedPosition = undefined;
      resumePoint = previous;
    }
  });
}

function rememberStep(week, item) {
  if (studyView && week === activeWeek) {
    activeItem = item.id;
    saveStudyPosition();
  } else {
    saveStudyPosition(week, item.id, null);
  }
}

function saveVisiblePosition() {
  if (studyView && !(mobileView.matches && nav.classList.contains('expanded'))) {
    saveStudyPosition();
  }
}

function schedulePositionSave() {
  clearTimeout(positionTimer);
  positionTimer = setTimeout(saveVisiblePosition, 200);
}

function syncBookmark(control) {
  const id = control.dataset.saveItem;
  const saved = savedItems.has(id);
  control.setAttribute('aria-pressed', String(saved));
  control.disabled = savingBookmarks.has(id);
  control.title = saved ? 'Remove bookmark' : 'Save for later';
}

function bookmark(item) {
  const control = button('', async () => {
    if (savingBookmarks.has(item.id)) return;
    const save = !savedItems.has(item.id);
    savingBookmarks.add(item.id);
    control.disabled = true;
    try {
      await request('saved/' + item.id + '/' + (save ? 'add' : 'remove'), {method:'POST'});
      if (save) savedItems.add(item.id);
      else savedItems.delete(item.id);
      const shelf = control.closest('.saved-shelf');
      refreshSavedShelf();
      if (shelf) shelf.querySelector('h2').focus({preventScroll:true});
      note(save ? 'Lesson saved for later.' : 'Bookmark removed.');
    } catch (error) {
      note(error.message, true);
    } finally {
      savingBookmarks.delete(item.id);
      document.querySelectorAll('[data-save-item="' + item.id + '"]').forEach(syncBookmark);
    }
  }, 'bookmark');
  control.dataset.saveItem = item.id;
  control.setAttribute('aria-label', 'Bookmark ' + item.title);
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  const use = document.createElementNS(svg.namespaceURI, 'use');
  svg.setAttribute('class', 'icon');
  svg.setAttribute('aria-hidden', 'true');
  use.setAttribute('href', '#icon-bookmark');
  svg.append(use);
  control.append(svg);
  syncBookmark(control);
  return control;
}

function studyRow(item, week) {
  const isAssignment = item.kind === 'Assignment' || item.kind === 'Project' ||
    (item.kind === 'Notebook' && !item.optional && week.section.tier === 'core');
  const row = el('div', undefined, 'row' + (isAssignment ? ' task' : '') +
    (item.kind === 'Reference' ? ' reading' : ''));
  const label = el(item.id ? 'label' : 'div', undefined, item.id ? 'study-step' : '');
  if (item.id) {
    row.id = 'step-' + item.id;
    const check = el('input');
    check.type = 'checkbox';
    check.checked = completed.has(item.id);
    check.disabled = !canSave || savingCompletions.has(item.id);
    check.setAttribute('aria-label', 'Mark complete: ' + item.title);
    row.classList.toggle('completed', check.checked);
    check.addEventListener('change', () => setCompletion(item.id, check.checked));
    label.append(check);
  }
  const title = el('span');
  const [icon, kind] = kinds[item.kind] || ['', item.kind];
  const badge = el('span', undefined, 'kind');
  const symbol = el('b', icon);
  symbol.setAttribute('aria-hidden', 'true');
  badge.append(symbol, ' ' + kind);
  title.append(badge, el('span', item.title, 'title'));
  if (item.optional || week.section.tier === 'optional') title.append(el('span', 'Optional', 'tag'));
  if (item.kind === 'Online lab') title.append(el('span', 'On Coursera', 'tag'));
  if (item.note) title.append(el('span', item.note, 'item-note'));
  const videoKey = item.links.find(link => link.action === 'play')?.resumeKey;
  if (videoPositions[videoKey]) {
    const time = new Date(videoPositions[videoKey] * 1000).toISOString().slice(11, 19);
    title.append(el('span', 'Resume at ' + time, 'tag'));
  }
  applyVisited(row, item.links[0]?.visitKey);
  row.addEventListener('click', event => {
    if (event.target.closest('.actions button:not(.bookmark), .actions a')) rememberStep(week, item);
  });
  label.append(title);
  const controls = actions(item.links, item.title, true, item);
  if (canSave && item.id) controls.prepend(bookmark(item));
  row.append(label, controls);
  return row;
}

function heading(label, title, text, links = []) {
  const node = el('div', undefined, 'weekhead');
  if (label) node.append(el('p', label, 'eyebrow'));
  node.append(el('h2', title));
  if (text) node.append(el('p', text, 'file-source'));
  if (links.length) {
    const tools = actions(links, title);
    tools.className = 'week-tools';
    node.append(tools);
  }
  return node;
}

function topic(label) {
  const node = el('section', undefined, 'topic');
  node.append(el('h3', label));
  return node;
}

function lessonPath({week, item}) {
  return '#' + week.id + (item?.id ? '/' + item.id : '');
}

function nextUnfinished(steps) {
  return steps.find(step => !step.item.optional && !completed.has(step.item.id)) ||
    steps.find(step => !completed.has(step.item.id));
}

function progressMeter(label, steps) {
  const progress = el('progress', undefined, 'course-completion');
  progress.max = steps.length || 1;
  progress.value = trackCount(steps);
  progress.setAttribute('aria-label', label);
  return progress;
}

function refreshSavedShelf(root = byId('saved-lessons')) {
  if (!root) return;
  root.replaceChildren();
  for (const step of studySteps.values()) {
    const {item, week} = step;
    if (!savedItems.has(item.id)) continue;
    const row = el('div', undefined, 'saved-lesson');
    const details = el('div');
    details.append(anchor(item.title, lessonPath(step)),
      el('small', [week.section.title, completed.has(item.id) ? 'Completed' : item.kind].join(' · ')));
    row.append(details, bookmark(item));
    root.append(row);
  }
  if (!root.childElementCount) root.append(el('p', 'Bookmark any lesson to find it here.', 'file-source'));
}

function renderHome() {
  const section = resumePoint?.week.section || sections.values().next().value;
  const savedStep = studySteps.get(resumePoint?.item);
  const steps = section?.steps || [];
  const start = savedStep ? steps.indexOf(savedStep) + 1 : steps.findIndex(step => step.week === resumePoint?.week);
  const step = (savedStep && !completed.has(savedStep.item.id) ? savedStep :
    nextUnfinished(steps.slice(Math.max(0, start))) || nextUnfinished(steps)) ||
    savedStep || (resumePoint && {week:resumePoint.week});
  const top = el('div', undefined, 'study-home-top');
  const hero = el('section', undefined, 'study-resume');
  hero.append(el('p', resumePoint ? 'Continue studying' : 'Start studying', 'eyebrow'));
  if (step) {
    const {week, item} = step;
    hero.append(el('h2', item?.title || weekLabel(week).title),
      el('p', week.section.title + ' · ' + week.title, 'study-resume-context'));
    const controls = el('div', undefined, 'study-resume-actions');
    const video = item?.links.find(link => link.action === 'play');
    if (video) {
      const label = () => videoPositions[video.resumeKey] ?
        'Resume video at ' + duration(videoPositions[video.resumeKey]) : 'Play video';
      const playButton = button(label(), () => {
        const wasComplete = completed.has(item.id);
        rememberStep(week, item);
        play(video, item.title, item);
        player.addEventListener('close', () => {
          if (!playButton.isConnected) return;
          if (completed.has(item.id) === wasComplete) playButton.textContent = label();
          else render();
        }, {once:true});
      }, 'study-resume-primary');
      controls.append(playButton);
    }
    controls.append(anchor('Go to lesson', lessonPath(step)));
    hero.append(controls);
  } else {
    hero.append(el('h2', 'Choose a course'), el('p', 'Open a course below to see its study materials.'));
  }
  top.append(hero);
  if (canSave) {
    const shelf = el('section', undefined, 'saved-shelf');
    const heading = el('h2', 'Saved lessons');
    heading.tabIndex = -1;
    const list = el('div');
    list.id = 'saved-lessons';
    refreshSavedShelf(list);
    shelf.append(heading, list);
    top.append(shelf);
  }
  content.append(top);

  for (const program of programBlocks.keys()) {
    const group = el('section', undefined, 'study-program');
    const grid = el('div', undefined, 'study-course-grid');
    group.append(el('h2', programTitles[program]), grid);
    for (const course of sections.values()) {
      if (course.program !== program || !course.units.length) continue;
      const steps = course.steps;
      const next = nextUnfinished(steps);
      const card = anchor('', lessonPath(next || {week:lastWeekByCourse.get(course.id) || course.units[0]}));
      card.className = 'study-course-card';
      card.append(el('h3', course.title));
      if (canSave && steps.length) {
        card.append(el('span', trackCount(steps) + ' / ' + steps.length + ' complete', 'file-source'),
          progressMeter(course.title + ' progress', steps));
      }
      if (next) card.append(el('small', 'Next · ' + next.item.title));
      grid.append(card);
    }
    if (grid.childElementCount) content.append(group);
  }
}

function selectedPath(hash) {
  const [id, unit, item] = hash.split('/');
  const week = unitById.get(id + '/' + unit);
  if (week) return {week, item:studySteps.get(item)?.week === week ? item : undefined};
  if (studySteps.has(id)) return {week:studySteps.get(id).week, item:id};
  const section = sections.get(id);
  if (section) return {week:lastWeekByCourse.get(id) || section.units[0]};
  return {week:activeWeek || units[0]};
}

function updateWeekProgress() {
  const tools = byId('week-progress');
  if (!tools) return;
  const {steps} = activeWeek;
  const next = nextUnfinished(steps);
  const count = trackCount(steps);
  tools.querySelector('progress').value = count;
  tools.querySelector('.week-tally').textContent = count + ' of ' + steps.length + ' complete';
  const jump = tools.querySelector('a');
  jump.hidden = !next;
  if (next) jump.href = lessonPath(next);
  const toggle = tools.querySelector('button');
  toggle.setAttribute('aria-pressed', String(hideCompleted));
  const list = byId('week-lessons');
  for (const group of list.children) {
    let visible = false;
    for (const row of group.querySelectorAll('.row')) {
      const id = row.id.slice(5);
      const hide = hideCompleted && tools.dataset.showItem !== id && completed.has(id);
      if (hide && row.contains(document.activeElement)) (next ? jump : toggle).focus({preventScroll:true});
      row.hidden = hide;
      visible ||= !row.hidden;
    }
    group.hidden = !visible;
  }
  byId('week-all-done').hidden = !(hideCompleted && [...list.children].every(group => group.hidden));
}

function renderWeek(week, focusItem) {
  const {section} = week;
  const info = weekLabel(week);
  const courseNumber = /^(?:ml|dl)-(\d+)$/.exec(section.id)?.[1];
  const courseLabel = courseNumber && info.type === 'Week' ? 'Course ' + courseNumber : section.title;
  const period = info.type ? ' · ' + info.type + ' ' + info.number : '';
  const tier = section.tier === 'optional' ? ' · Optional' : '';
  const links = (week.links || []).map(link => link.action === 'browse' ? {...link, action:'open'} : link);
  if (!links.length) links.push(...section.links);
  if (section.source) links.push({label:'Official course ↗', action:'external', url:section.source});
  content.append(heading(courseLabel + period + tier, info.title, '', links));
  const list = el('div');
  list.id = 'week-lessons';
  if (canSave && week.steps.length) {
    const tools = el('div', undefined, 'week-progress');
    tools.id = 'week-progress';
    if (focusItem) tools.dataset.showItem = focusItem;
    const tally = el('span', undefined, 'week-tally');
    tally.setAttribute('role', 'status');
    const meter = el('div', undefined, 'week-meter');
    meter.append(tally, progressMeter('Week progress', week.steps));
    const toggle = button('Hide completed', () => {
      hideCompleted = !hideCompleted;
      delete tools.dataset.showItem;
      updateWeekProgress();
    });
    toggle.setAttribute('aria-controls', list.id);
    tools.append(meter, toggle, anchor('Next unfinished ↓', '#' + week.id));
    content.append(tools);
  }
  content.append(list);
  let currentGroup, previousGroup;
  const visible = week.items;
  for (const item of visible) {
    const group = item.group || 'Study material';
    if (group !== previousGroup) {
      currentGroup = topic(group);
      previousGroup = group;
      list.append(currentGroup);
    }
    currentGroup.append(studyRow(item, week));
  }
  const allDone = el('p', 'You’ve completed every item in this lesson list.', 'file-source');
  allDone.id = 'week-all-done';
  allDone.hidden = true;
  content.append(allDone);
  if (!visible.length) content.append(el('p', 'No study steps are listed here.', 'file-source'));
  updateWeekProgress();
  const exerciseFolder = (week.links || []).find(link => link.action === 'browse');
  if (exerciseFolder) content.append(supportingFiles(exerciseFolder));
  if (section.links.length && week.links?.length) {
    const files = el('details', undefined, 'assets');
    files.append(el('summary', 'Course files'), actions(section.links, section.title));
    content.append(files);
  }
  const index = units.indexOf(week);
  const navigation = el('div', undefined, 'navigation');
  const prev = el('span');
  const next = el('span');
  if (index > 0) prev.append(anchor('‹ ' + units[index - 1].title, '#' + units[index - 1].id));
  if (index + 1 < units.length) next.append(anchor('Next · ' + units[index + 1].title + ' ›', '#' + units[index + 1].id));
  navigation.append(prev, next);
  content.append(navigation);
  if (focusItem) byId('step-' + focusItem)?.classList.add('resume-target');
}

function fileRow(entry, showPath = false) {
  const row = el('div', undefined, 'row');
  const name = el('div');
  const label = entry.folder ? anchor(entry.name, '#exercise/' + entry.file) : el('span', entry.name, 'title');
  name.append(label);
  if (showPath) name.append(el('span', entry.program + ' / ' + entry.relative, 'asset-path'));
  const links = entry.folder ? [{label:'Browse folder', action:'browse', file:entry.file},
                                {label:'File manager', action:'open', file:entry.file}] :
    [{label:'Open', action:'open', file:entry.file, visitKey:entry.visitKey, markdown:entry.markdown},
     {label:'View or download', action:'view', file:entry.file, visitKey:entry.visitKey}];
  applyVisited(row, entry.visitKey);
  row.append(name, actions(links, entry.name, !entry.folder));
  return row;
}

function supportingFiles(folder) {
  const details = el('details', undefined, 'assets');
  const body = el('div', undefined, 'asset-list');
  details.append(el('summary', 'Supporting exercise files'), body);
  details.addEventListener('toggle', async () => {
    if (!details.open || body.childNodes.length) return;
    try {
      const data = await request('exercises/' + folder.file);
      body.append(...data.entries.map(entry => fileRow(entry)));
    } catch (error) {
      note(error.message, true);
    }
  });
  return details;
}

async function renderExercises(id, generation) {
  if (!id) {
    content.append(heading('', 'Exercise library', 'Browse the local notebooks, quizzes, lab code, model files, and datasets for each program.'));
    const group = topic('Exercise folders');
    const exerciseRoots = await request('exercises');
    if (generation !== viewGeneration) return;
    for (const program of exerciseRoots) {
      const row = el('div', undefined, 'row');
      const label = el('div');
      label.append(el('span', program.name, 'title'), el('span', program.count.toLocaleString() + ' files', 'asset-path'));
      row.append(label, actions([{label:'Browse exercises', action:'browse', file:program.file},
                                  {label:'File manager', action:'open', file:program.file}], program.name));
      group.append(row);
    }
    content.append(group);
    return;
  }
  const data = await request('exercises/' + id);
  if (generation !== viewGeneration) return;
  content.append(heading('Exercise library', data.title, '', [{label:'File manager', action:'open', file:Number(id)}]));
  const crumbs = el('p', undefined, 'file-source');
  crumbs.append(anchor('All exercises', '#exercises'));
  for (const crumb of data.crumbs) if (crumb.file !== Number(id)) {
    crumbs.append(' / ', anchor(crumb.name, '#exercise/' + crumb.file));
  }
  content.append(crumbs);
  const group = topic('Files in this folder');
  if (!data.entries.length) group.append(el('div', 'This folder is empty.', 'row'));
  else group.append(...data.entries.map(entry => fileRow(entry)));
  content.append(group);
}

function duration(seconds) {
  if (!seconds) return '0 min';
  if (seconds < 60) return '<1 min';
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor(seconds / 60) % 60;
  return hours ? hours + 'h ' + minutes + 'm' : minutes + ' min';
}

function dayCount(days) {
  return days + (days === 1 ? ' day' : ' days');
}

function activityChart(days, metric, monthly) {
  const chart = el('ol', undefined, 'activity-chart');
  const highest = Math.max(metric === 'seconds' ? 60 : 1, ...days.map(day => day[metric]));
  const dateFormat = new Intl.DateTimeFormat(undefined, monthly ?
    {month:'short', year:'2-digit'} : {month:'short', day:'numeric'});
  days.forEach((day, index) => {
    const label = dateFormat.format(new Date(day.day + 'T12:00:00'));
    const point = el('li');
    const column = el('span', undefined, 'activity-column');
    const bar = el('span', undefined, 'activity-bar');
    const caption = el('span', label, 'activity-date');
    point.title = label + ' · ' + duration(day.seconds) + ' · ' + day.completed + ' completed' +
      (metric === 'cumulative' ? ' · ' + day.cumulative + ' total' : '');
    point.setAttribute('aria-label', point.title);
    bar.style.setProperty('--value', day[metric] / highest * 100 + '%');
    bar.toggleAttribute('data-empty', !day[metric]);
    column.append(bar);
    if (days.length > 7 && index % Math.ceil(days.length / 7) !== 0 && index !== days.length - 1) {
      caption.classList.add('sr-only');
    }
    point.append(column, caption);
    chart.append(point);
  });
  return chart;
}

function progressSeries(stats) {
  const data = [...stats.history, ...stats.days];
  const dated = data.reduce((sum, day) => sum + day.completed, 0);
  let cumulative = Math.max(0, completed.size - dated);
  return data.map(day => ({...day, cumulative:cumulative += day.completed}));
}

function monthlyActivity(days) {
  const months = new Map();
  for (const day of days) {
    const key = day.day.slice(0, 7) + '-01';
    const month = months.get(key) || {day:key, seconds:0, completed:0, cumulative:0};
    month.seconds += day.seconds;
    month.completed += day.completed;
    month.cumulative = day.cumulative;
    months.set(key, month);
  }
  return [...months.values()];
}

async function renderProgress(generation) {
  content.append(heading('', 'Progress', 'Study time is recorded while the guide is in focus.'));
  activity?.sample();
  await activity?.upload();
  const stats = await request('activity');
  if (generation !== viewGeneration) return;
  const cards = el('div', undefined, 'stat-grid');
  const total = stats.reading + stats.video;
  const recent = stats.days.slice(-7);
  const weekTotal = recent.reduce((sum, day) => sum + day.seconds, 0);
  const checked = recent.reduce((sum, day) => sum + day.completed, 0);
  for (const [label, value, detail] of [
    ['Active study time', duration(total), duration(stats.video) + ' video · ' + duration(stats.reading) + ' in lessons'],
    ['Last 7 days', duration(weekTotal), checked + ' activities marked complete'],
    ['Current streak', dayCount(stats.currentStreak), 'Longest · ' + dayCount(stats.longestStreak)],
    ['Active days', stats.activeDays.toLocaleString(), 'Days studied or checked off work'],
  ]) {
    const card = el('div', undefined, 'stat-card');
    card.append(el('p', label), el('strong', value), el('small', detail));
    cards.append(card);
  }
  content.append(cards);
  const timeline = topic('Daily activity');
  const chartBody = el('div', undefined, 'chart-body');
  const controls = el('div', undefined, 'chart-controls');
  const range = el('select');
  range.setAttribute('aria-label', 'Activity chart date range');
  range.append(new Option('Last 7 days', '7'), new Option('Last 30 days', '30'), new Option('All time', 'all'));
  const metric = el('select');
  metric.setAttribute('aria-label', 'Activity chart metric');
  metric.append(new Option('Study time', 'seconds'), new Option('Activities completed', 'completed'),
    new Option('All progress', 'cumulative'));
  const plot = el('div');
  const series = progressSeries(stats);
  const renderChart = () => {
    const all = range.value === 'all';
    const monthly = all && stats.history.length > 0;
    const days = monthly ? monthlyActivity(series) : all ? series : series.slice(-Number(range.value));
    plot.replaceChildren(activityChart(days, metric.value, monthly));
  };
  range.addEventListener('change', renderChart);
  metric.addEventListener('change', renderChart);
  renderChart();
  controls.append(metric, range);
  chartBody.append(controls, plot);
  timeline.append(chartBody);
  content.append(timeline);
  const group = topic('Courses');
  for (const section of sections.values()) {
    const steps = section.steps;
    const week = lastWeekByCourse.get(section.id) || section.units[0];
    const row = week ? anchor('', '#' + week.id) : el('div');
    row.className = 'row progress-course-link';
    const count = trackCount(steps);
    const completion = progressMeter(section.title + ' progress', steps);
    const lead = el('div', undefined, 'course-stat');
    const title = el('span', section.title, 'title');
    if (section.tier === 'optional') title.append(el('span', 'Optional', 'tag'));
    lead.append(title, completion);
    row.append(lead, el('span', count + '/' + steps.length + ' complete · ' + duration(stats.byCourse[section.id] || 0), 'file-source'));
    group.append(row);
  }
  content.append(group);
}

async function renderServer(generation) {
  content.append(heading('', 'Data and server',
    'Closing the browser tab leaves the local server running. Stop it here when you are done.'));
  const controls = topic('Local server');
  const row = el('div', undefined, 'row');
  const status = el('p', serverStopped ? 'Server stopped. Reopen the guide from your app menu to start it again.' :
    'Server running on this computer.', 'file-source');
  const stop = button('Stop server', async () => {
    stop.disabled = true;
    try {
      await request('shutdown', {method:'POST'});
      serverStopped = true;
      status.textContent = 'Server stopped. Reopen the guide from your app menu to start it again.';
      for (const open of locations.querySelectorAll('button')) open.disabled = true;
      note('Guide server stopped.');
    } catch (error) {
      note(error.message, true);
      stop.disabled = false;
    }
  });
  stop.disabled = serverStopped;
  row.append(status, stop);
  controls.append(row);
  content.append(controls);
  const locations = topic('Stored on this computer');
  for (const [key, label] of [['progress','Progress, bookmarks, and study history'], ['courses','Course folders'],
    ['launcher','App-menu entry'], ['runtime','Temporary server files']]) {
    if (!storage[key]) continue;
    const line = el('div', undefined, 'row');
    const value = el('div');
    value.append(el('span', label, 'title'), el('code', storage[key], 'asset-path'));
    const open = button('Open folder', () => openLocal('storage/' + key + '/open'));
    open.setAttribute('aria-label', 'Open folder for ' + label);
    open.disabled = serverStopped;
    line.append(value, open);
    locations.append(line);
  }
  if (serverStopped) {
    content.append(locations);
    return;
  }
  const downloads = topic('Offline course library');
  const loading = el('p', 'Checking course coverage…', 'row file-source');
  downloads.append(loading);
  content.append(downloads, locations);
  try {
    const coverage = await request('coverage');
    if (generation !== viewGeneration || serverStopped) return;
    for (const course of coverage) {
      const row = el('div', undefined, 'row coverage-row');
      const details = el('div');
      details.append(el('span', programTitles[course.key], 'title'),
        el('small', course.videos + '/' + course.videoTarget + ' lectures · ' +
           course.notebooks + '/' + course.notebookTarget + ' notebooks'));
      row.append(details, el('span', course.ready ? 'Ready offline' : 'Materials missing',
                            'coverage-status ' + (course.ready ? 'ready' : 'partial')));
      downloads.append(row);
    }
    loading.remove();
    if (coverage.some(course => !course.ready)) {
      downloads.append(el('p', 'Reopen the guide after importing course materials to refresh its lecture catalog.', 'row file-source'));
    }
  } catch (error) {
    loading.textContent = 'Course coverage unavailable. ' + error.message;
  }
}

function updateSubsections() {
  const units = sections.get(searchCourse.value)?.units || [];
  searchUnit.replaceChildren(new Option('All subsections', ''),
    ...units.map(unit => new Option(unit.title, unit.id)));
  searchUnit.disabled = !units.length;
}

function clearSearch() {
  clearTimeout(searchTimer);
  search.value = '';
  for (const filter of filters) filter.value = '';
  updateSubsections();
}

function refreshSearch() {
  const hash = location.hash;
  const backToLesson = !search.value.trim() && filters.every(filter => !filter.value) && activeWeek &&
    hash && !['#map', '#progress', '#server', '#exercises'].includes(hash) &&
    !hash.startsWith('#exercise/') && selectedPath(hash.slice(1)).week === activeWeek;
  const resume = backToLesson ? {item:activeItem, scroll:activeScroll} : undefined;
  render({move:true, resume});
}

function matchesStatus(item) {
  return !searchCompletion.value || (item.id && completed.has(item.id) === (searchCompletion.value === 'done'));
}

function fileScopes(course, unit) {
  if (!course) return null;
  const folders = links => links.filter(link => link.action === 'browse').map(link => link.file);
  if (unit) return folders(unit.links || []);
  const byUnit = course.units.flatMap(week => folders(week.links || []));
  return byUnit.length ? byUnit : folders(course.links);
}

async function renderSearch(term, generation) {
  content.append(heading('', 'Search results'));
  const words = term ? term.toLowerCase().split(/\s+/) : [];
  const matches = value => words.every(word => value.toLowerCase().includes(word));
  const course = sections.get(searchCourse.value);
  const unit = unitById.get(searchUnit.value);
  const type = searchKind.value;
  let studyHits = 0;
  const candidates = unit ? [unit] : course?.units || units;
  if (type !== 'file') for (const week of candidates) {
    const found = week.items.filter(item => (!type || item.kind === type) && matchesStatus(item) &&
      matches([week.section.title, week.title, item.kind, item.title, item.group, item.note].join(' ')));
    if (!found.length) continue;
    const group = topic('');
    group.firstElementChild.append(anchor(week.section.title + ' · ' + week.title, '#' + week.id));
    group.append(...found.map(item => studyRow(item, week)));
    content.append(group);
    studyHits += found.length;
  }
  if (!searchCompletion.value && (type === 'file' || (!type && term))) {
    exerciseIndex ||= request('exercises/index').catch(error => { exerciseIndex = undefined; throw error; });
    const index = await exerciseIndex;
    if (generation !== viewGeneration) return;
    const folders = fileScopes(course, unit);
    const indexedSteps = new Set(candidates.flatMap(week => week.items.flatMap(item =>
      item.links.map(link => link.file))));
    const files = index.filter(entry => (!folders || entry.ancestors.some(id => folders.includes(id)) ||
      indexedSteps.has(entry.file)) && matches(entry.program + ' ' + entry.relative));
    if (files.length) {
      const group = topic('Exercise files · ' + files.length.toLocaleString());
      group.append(...files.slice(0, 120).map(entry => fileRow(entry, true)));
      if (files.length > 120) group.append(el('div', 'Showing the first 120 matches. Add a course, week, or filename to narrow the results.', 'row'));
      content.append(group);
      return;
    }
  }
  if (!studyHits) content.append(el('p', 'No matching material found.', 'file-source'));
}

function markNavigation(week, page) {
  if (week) {
    activeWeek = week;
    lastWeekByCourse.set(week.section.id, week);
    for (const [id, block] of courseBlocks) block.trigger.toggleAttribute('data-active', id === week.section.id);
    for (const [id, block] of programBlocks) block.trigger.toggleAttribute('data-active', id === week.section.program);
  }
  for (const link of document.querySelectorAll('.guide-nav a, #weeks a')) {
    const current = link.closest('.guide-nav') ? link.hash === '#' + page : week && link.hash === '#' + week.id;
    if (current) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
}

async function render({move = false, preserveMobile = false, resume} = {}) {
  const generation = ++viewGeneration;
  const hash = location.hash.slice(1);
  const exercise = hash.match(/^exercise\/(\d+)$/);
  const exercisePage = Boolean(exercise || hash === 'exercises');
  const page = serverStopped ? 'server' : exercisePage ? 'exercises' :
    ['progress','server'].includes(hash) ? hash : 'map';
  const home = page === 'map' && (!hash || hash === 'map');
  const term = search.value.trim();
  const filterCount = filters.filter(filter => filter.value).length;
  const count = byId('filter-count');
  count.textContent = filterCount;
  count.hidden = !filterCount;
  const searching = (term || filterCount) && !serverStopped;
  const {week, item} = selectedPath(hash);
  let target = item;
  studyView = page === 'map' && !home && !searching && Boolean(week);
  if (studyView) {
    if (move || week !== activeWeek || item) activeItem = item;
    if (resume) activeItem = resume.item;
    if (move && !preserveMobile) openBranch(week.section);
    target = activeItem;
  }
  content.replaceChildren();
  markNavigation(studyView ? week : null, page);
  activity?.sample();
  try {
    if (searching) await renderSearch(term, generation);
    else if (page === 'server') await renderServer(generation);
    else if (exercisePage) await renderExercises(exercise?.[1], generation);
    else if (page === 'progress') await renderProgress(generation);
    else if (home) renderHome();
    else if (week) renderWeek(week, target);
  } catch (error) {
    if (generation === viewGeneration) content.append(el('p', error.message, 'file-source'));
  }
  if (generation !== viewGeneration) return;
  if (studyView && resume?.scroll != null) moveStudyPane(resume.scroll);
  else if ((resume || move) && target && studyView) {
    const row = byId('step-' + target);
    if (row) {
      row.scrollIntoView({block:'center'});
      if (move && document.activeElement === document.body) {
        row.tabIndex = -1;
        row.focus({preventScroll:true});
      }
    }
  }
  else if (move && !(mobileView.matches && preserveMobile)) moveStudyPane(0);
  if (move && studyView) {
    if (mobileView.matches && preserveMobile) saveStudyPosition(week, activeItem, 0);
    else saveVisiblePosition();
  }
}

function accordion(id, label, extra, className, toggle) {
  const node = el('section', undefined, className);
  const trigger = button('', toggle, 'nav-node');
  const arrow = el('span', undefined, 'nav-arrow');
  arrow.setAttribute('aria-hidden', 'true');
  trigger.append(arrow, el('span', label, 'nav-label'));
  if (extra) trigger.append(el('span', extra, 'nav-optional'));
  trigger.setAttribute('aria-expanded', 'false');
  trigger.setAttribute('aria-controls', 'panel-' + id);
  const panel = el('div', undefined, 'nav-panel');
  panel.id = 'panel-' + id;
  panel.inert = true;
  const body = el('div');
  panel.append(body);
  node.append(trigger, panel);
  return {node, trigger, panel, body};
}

function openBranch(section) {
  for (const [id, block] of programBlocks) expand(block, id === section.program);
  for (const [id, block] of courseBlocks) expand(block, id === section.id);
}

function expand(block, opened) {
  block.trigger.setAttribute('aria-expanded', String(opened));
  block.panel.toggleAttribute('data-open', opened);
  block.panel.inert = !opened;
}

function toggleProgram(id) {
  const opened = programBlocks.get(id).panel.inert;
  for (const [key, block] of programBlocks) expand(block, opened && id === key);
  for (const block of courseBlocks.values()) expand(block, false);
}

function toggleCourse(section) {
  const opened = courseBlocks.get(section.id).panel.inert;
  for (const [id, block] of courseBlocks) expand(block, opened && id === section.id);
  if (!opened) return;
  const week = lastWeekByCourse.get(section.id) || section.units[0];
  if (week && (week !== activeWeek || !studyView)) navigate('#' + week.id, {preserveMobile:true});
}

function buildNav(data) {
  for (const section of data.sections) {
    const program = section.id.split('-')[0];
    section.program = program;
    if (!programBlocks.has(program)) {
      const block = accordion(program, programTitles[program], program === 'mit' ? 'Optional' : '',
                              'nav-program', () => toggleProgram(program));
      nav.append(block.node);
      programBlocks.set(program, block);
    }
    const number = /^(?:ml|dl)-(\d+)$/.exec(section.id)?.[1];
    const label = program === 'fast' ? 'Part ' + section.id.at(-1) + section.title.slice('fast.ai'.length) :
      program === 'mit' ? 'Introduction to Deep Learning' : (number ? number + '. ' : '') + section.title;
    const block = accordion(section.id + '-course', label, section.tier === 'optional' && program !== 'mit' ? 'Optional' : '',
                            'nav-course', () => toggleCourse(section));
    const caption = el('span', undefined, 'nav-course-caption');
    const name = block.trigger.querySelector('.nav-label');
    name.replaceWith(caption);
    const stats = el('span', undefined, 'nav-course-progress');
    block.progress = el('progress', undefined, 'sr-only');
    block.progress.setAttribute('aria-label', label + ' progress');
    block.count = el('span');
    stats.append(block.progress, block.count);
    caption.append(name, stats);
    courseBlocks.set(section.id, block);
    programBlocks.get(program).body.append(block.node);
    section.steps = [];
    section.units.forEach((week, index) => {
      week.id = section.id + '/w' + (index + 1);
      week.section = section;
      week.steps = [];
      units.push(week);
      unitById.set(week.id, week);
      for (const item of week.items) if (item.id) {
        const step = {week, item};
        studySteps.set(item.id, step);
        section.steps.push(step);
        week.steps.push(step);
      }
      const info = weekLabel(week);
      const caption = info.type === 'Week' ? 'W' + info.number + ' · ' + info.title : week.title;
      block.body.append(anchor(caption, '#' + week.id));
    });
    sections.set(section.id, section);
  }
}

function navigate(hash, {preserveMobile = false} = {}) {
  saveVisiblePosition();
  clearSearch();
  showSearch(false, false);
  if (hash !== location.hash) history.pushState(null, '', hash);
  return render({move:true, preserveMobile});
}

document.addEventListener('click', event => {
  if (!searchForm.hidden && !event.target.closest('#global-search, #search-toggle')) showSearch(false, false);
  const link = event.target.closest('a[data-route]');
  if (!link || event.button || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
  event.preventDefault();
  nav.classList.remove('expanded');
  byId('toggle').setAttribute('aria-expanded', 'false');
  navigate(link.hash);
});
searchToggle.addEventListener('click', () => showSearch(searchForm.hidden));
themeToggle.addEventListener('click', () => {
  const preference = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  applyTheme(preference);
  if (canSave) request('theme/' + preference, {method:'POST', keepalive:true}).catch(error => note(error.message, true));
});
systemDark.addEventListener('change', () => applyTheme());
applyTheme();
byId('toggle').addEventListener('click', () => {
  byId('toggle').setAttribute('aria-expanded', nav.classList.toggle('expanded'));
});
search.addEventListener('input', () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(refreshSearch, 130);
});
byId('global-search').addEventListener('submit', event => {
  event.preventDefault();
  clearTimeout(searchTimer);
  byId('search-filters').open = false;
  refreshSearch();
});
for (const filter of filters) filter.addEventListener('change', () => {
  if (filter === searchCourse) updateSubsections();
  refreshSearch();
});
byId('clear-filters').addEventListener('click', () => {
  for (const filter of filters) filter.value = '';
  updateSubsections();
  refreshSearch();
});
document.addEventListener('keydown', event => {
  if (player.open || chooser.open || previewDialog.open) return;
  if (event.key === 'Escape' && !searchForm.hidden) {
    if (byId('search-filters').open) byId('search-filters').open = false;
    else showSearch(false);
  }
  if (event.key === '/' &&
      !event.target.closest('input, select, textarea, [contenteditable]') && !event.ctrlKey && !event.metaKey) {
    event.preventDefault();
    showSearch(true);
  }
});
studyPane.addEventListener('scroll', schedulePositionSave, {passive:true});
window.addEventListener('scroll', schedulePositionSave, {passive:true});
window.addEventListener('pagehide', saveVisiblePosition);
document.addEventListener('visibilitychange', () => {
  if (document.hidden) saveVisiblePosition();
});
history.scrollRestoration = 'manual';
window.addEventListener('hashchange', () => {
  clearSearch();
  render({move:true});
});

if (location.protocol === 'file:') {
  content.replaceChildren(heading('', 'Open from the app menu',
    'Launch Machine Learning Study Guide from your app menu to load your courses and saved progress.'));
  search.closest('.searchbar').hidden = true;
  document.querySelector('.guide-nav').hidden = true;
  document.querySelector('.layout').classList.add('static-file');
  nav.hidden = true;
} else request('library').then(async data => {
  storage = data.storage;
  canSave = Array.isArray(data.completed);
  completed = new Set(data.completed || []);
  applyTheme(data.resume.theme);
  buildNav(data);
  for (const section of sections.values()) searchCourse.append(new Option(section.title, section.id));
  for (const [kind, [, label]] of Object.entries(kinds)) searchKind.append(new Option(label, kind));
  searchKind.append(new Option('Supporting file', 'file'));
  videoPositions = data.resume.videos;
  visitedFiles = new Set(data.resume.visited);
  savedItems = new Set(data.resume.saved || []);
  activeWeek = unitById.get(data.resume.week);
  if (activeWeek) {
    lastWeekByCourse.set(activeWeek.section.id, activeWeek);
    resumePoint = {week:activeWeek, item:data.resume.item};
    activeScroll = data.resume.scroll;
    lastSavedPosition = [activeWeek.id, data.resume.item || '-', data.resume.scroll ?? '-'].join('/');
  }
  updateProgress();
  await render({move:Boolean(location.hash)});
  window.focus();
  if (document.activeElement === document.body) content.focus({preventScroll:true});
  if (canSave) activity = new StudyActivity(request,
    () => studyView && !watching && !chooser.open && !serverStopped ? activeWeek?.section.id : null,
    () => {
      const media = watching?.media;
      return media && !media.paused && !media.ended && !media.seeking && media.readyState >= 3 ? watching.course : null;
    }, refreshHeaderStreak);
  if (canSave) refreshHeaderStreak();
  window.addEventListener('focus', refreshHeaderStreak);
}).catch(error => {
  content.textContent = error.message;
});
