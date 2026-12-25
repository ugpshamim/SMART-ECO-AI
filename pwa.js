// SMART ECO AI PWA install support and offline app-shell cache.
let installPromptEvent = null;
const installButton = document.getElementById('installAppBtn');
window.addEventListener('beforeinstallprompt', (event) => {
  event.preventDefault();
  installPromptEvent = event;
  if (installButton) installButton.hidden = false;
});
if (installButton) {
  installButton.addEventListener('click', async () => {
    if (!installPromptEvent) {
      alert('Install option may be in your browser menu: Chrome ⋮ > Install SMART ECO AI or Add to Home screen.');
      return;
    }
    installPromptEvent.prompt();
    await installPromptEvent.userChoice;
    installPromptEvent = null;
    installButton.hidden = true;
  });
}
window.addEventListener('appinstalled', () => {
  if (installButton) installButton.hidden = true;
});
if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost')) {
  window.addEventListener('load', () => navigator.serviceWorker.register('./sw.js').catch(console.warn));
}
