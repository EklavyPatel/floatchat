const banner = document.getElementById('startup');
banner.querySelector('button').onclick = () => location.reload();
function report(message) {
  banner.querySelector('span').textContent = message;
  banner.hidden = false;
}
const timer = setTimeout(() => report('Loading is taking longer than usual. Check that FloatChat is still running.'), 15000);
try {
  await import('./app.js?v=9');
  banner.hidden = true;
} catch (error) {
  console.error('FloatChat startup failed', error);
  document.getElementById('coverage').textContent = 'Workspace failed to load';
  document.getElementById('result-summary').textContent = 'Initial analysis unavailable';
  if (document.getElementById('freshness').textContent.startsWith('Loading')) {
    document.getElementById('freshness').textContent = 'Coverage unavailable';
    document.getElementById('provider').textContent = 'Connection unavailable';
  }
  report(error.message || 'Check the local server and reload.');
} finally {
  clearTimeout(timer);
}
