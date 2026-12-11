// Count focused study time locally. Report cumulative seconds so retries are safe.
class StudyActivity {
  constructor(request, currentCourse, currentVideo, activitySaved) {
    this.request = request;
    this.currentCourse = currentCourse;
    this.currentVideo = currentVideo;
    this.activitySaved = activitySaved;
    this.session = crypto.randomUUID().replaceAll('-', '');
    this.buckets = new Map();
    this.lastInput = this.lastSample = performance.now();
    this.nextUpload = this.lastSample + 15000;
    for (const event of ['pointerdown', 'keydown', 'wheel', 'touchstart', 'focus']) {
      window.addEventListener(event, () => this.interact(), {passive:true});
    }
    document.addEventListener('visibilitychange', () => {
      this.sample();
      if (document.hidden) this.upload();
      else this.interact();
    });
    window.addEventListener('blur', () => { this.sample(); this.upload(); });
    window.addEventListener('pagehide', () => { this.sample(); this.upload(); });
    this.sample();
    setInterval(() => {
      this.sample();
      if (performance.now() >= this.nextUpload) this.upload();
    }, 5000);
  }

  interact() {
    this.lastInput = performance.now();
    this.sample();
  }

  sample() {
    const now = performance.now();
    if (this.bucket) {
      const until = this.mode === 'reading' ? Math.min(now, this.readUntil) : now;
      this.bucket[this.mode] += Math.max(0, Math.min(until - this.lastSample, 6000));
    }
    this.lastSample = now;
    this.bucket = undefined;
    if (document.hidden || !document.hasFocus()) return;
    const video = this.currentVideo();
    const course = video || this.currentCourse();
    this.mode = video ? 'video' : 'reading';
    this.readUntil = this.lastInput + 120000;
    if (!course || (!video && now >= this.readUntil)) return;
    const local = new Date();
    const month = String(local.getMonth() + 1).padStart(2, '0');
    const day = local.getFullYear() + '-' + month + '-' + String(local.getDate()).padStart(2, '0');
    const key = day + '/' + course;
    if (!this.buckets.has(key)) this.buckets.set(key, {day, course, reading:0, video:0, sent:''});
    this.bucket = this.buckets.get(key);
  }

  async upload() {
    this.nextUpload = performance.now() + 15000;
    const results = await Promise.all([...this.buckets.values()].map(async entry => {
      const {day, course} = entry;
      const reading = Math.floor(entry.reading / 1000);
      const video = Math.floor(entry.video / 1000);
      const total = reading + '/' + video;
      if ((!reading && !video) || entry.sent === total) return false;
      const firstUpload = !entry.sent;
      entry.sent = total;
      try {
        await this.request('activity', {
          method:'POST', keepalive:true, headers:{'Content-Type':'application/json'},
          body:JSON.stringify({session:this.session, day, course, reading, video}),
        });
        return firstUpload;
      } catch {
        if (entry.sent === total) entry.sent = '';
        return false;
      }
    }));
    if (results.some(Boolean)) this.activitySaved?.();
  }
}
