(function () {
  'use strict'
  var params = new URLSearchParams(window.location.search)
  var host = params.get('host') === 'dsh' ? 'dsh' : 'kimi'
  document.querySelectorAll('[data-guide]').forEach(function (section) {
    section.hidden = section.getAttribute('data-guide') !== host
  })
  document.querySelectorAll('[data-host-link]').forEach(function (link) {
    var active = link.getAttribute('data-host-link') === host
    link.classList.toggle('is-active', active)
    if (active) link.setAttribute('aria-current', 'page')
    else link.removeAttribute('aria-current')
  })
  document.title = (host === 'dsh' ? 'DSH' : 'Kimi Code') + ' · 模型名称对照表'
  var back = document.querySelector('[data-back]')
  if (back) back.addEventListener('click', function () {
    if (window.history.length > 1) window.history.back()
    else window.close()
  })
})()
