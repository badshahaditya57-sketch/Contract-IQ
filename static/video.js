/* ContractIQ homepage video controller. No visual redesign. */
(() => {
  const video = document.getElementById('heroVideo');
  const toggle = document.getElementById('videoToggle');
  const message = document.getElementById('videoStatus');
  const overview = document.getElementById('overview');
  const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  if (!video || !toggle || !message || !overview) return;

  let manuallyPaused = false;
  let attempting = false;
  const onOverview = () => overview.classList.contains('visible');
  const motionDisabled = () =>
    Boolean(document.getElementById('motionMode')?.checked);
  const autoAllowed = () =>
    !prefersReduced.matches && !motionDisabled() && !document.hidden && onOverview();

  function updateUI(text = '') {
    toggle.textContent = video.paused ? 'Play background video' : 'Pause background video';
    toggle.setAttribute('aria-pressed', String(!video.paused));
    message.textContent = text;
  }

  async function start({ userInitiated = false } = {}) {
    if (userInitiated) manuallyPaused = false;
    if (!onOverview() || document.hidden || motionDisabled()) {
      updateUI(motionDisabled() ? 'Background motion disabled in Settings.' : '');
      return;
    }
    if (attempting || !video.paused) { updateUI(); return; }
    attempting = true;
    video.muted = true;
    video.defaultMuted = true;
    video.loop = true;
    video.playsInline = true;
    try {
      await video.play();
      updateUI();
    } catch (error) {
      updateUI('Autoplay was blocked or the video could not load. Click Play to retry.');
    } finally {
      attempting = false;
    }
  }

  function pause({ manual = false } = {}) {
    if (manual) manuallyPaused = true;
    video.pause();
    updateUI();
  }

  toggle.addEventListener('click', () => {
    if (!video.paused) pause({ manual: true });
    else start({ userInitiated: true });
  });

  document.querySelectorAll('.nav').forEach(button => {
    button.addEventListener('click', () => {
      if (!onOverview()) pause();
      else if (autoAllowed() && !manuallyPaused) start();
    });
  });

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) pause();
    else if (autoAllowed() && !manuallyPaused) start();
  });

  window.addEventListener('contractiq:motion-setting', () => {
    if (motionDisabled()) {
      pause();
      updateUI('Background motion disabled in Settings.');
    } else if (autoAllowed() && !manuallyPaused) start();
  });

  video.addEventListener('playing', () => updateUI());
  video.addEventListener('pause', () => updateUI());
  video.addEventListener('error', () =>
    updateUI('Video unavailable. The homepage remains fully usable.'));
  video.addEventListener('stalled', () => {
    if (!video.paused) message.textContent = 'Video buffering…';
  });

  const changed = () => {
    if (prefersReduced.matches) {
      pause();
      updateUI('Reduced motion enabled. Play manually if preferred.');
    } else if (autoAllowed() && !manuallyPaused) start();
  };
  if (prefersReduced.addEventListener) prefersReduced.addEventListener('change', changed);
  else if (prefersReduced.addListener) prefersReduced.addListener(changed);

  updateUI();
  if (autoAllowed()) start();
  else if (prefersReduced.matches) updateUI('Reduced motion enabled. Play manually if preferred.');
})();
