// Service worker: shows web push notifications and opens the right page when one is tapped.
self.addEventListener('push', function (e) {
  var d = {};
  try { d = e.data.json(); } catch (x) { d = {body: e.data ? e.data.text() : ''}; }
  e.waitUntil(self.registration.showNotification(d.title || 'Sync', {
    body: d.body || '', icon: '/img/logo.png', badge: '/img/logo.png', data: {url: d.url || '/notifications'}
  }));
});
self.addEventListener('notificationclick', function (e) {
  e.notification.close();
  var url = new URL(e.notification.data.url, self.location.origin).href;
  e.waitUntil(clients.matchAll({type: 'window', includeUncontrolled: true}).then(function (list) {
    for (var c of list) if (c.url === url && 'focus' in c) return c.focus();
    return clients.openWindow(url);
  }));
});
