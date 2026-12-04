/* 원주 의료기관 지도 – 기능: ① 데이터 표시(지도·목록) ② 종별 필터 ③ 진료과목 필터 (+ 기관명 검색) */
(function () {
  'use strict';

  var D = window.WONJU_DATA;
  if (!D || !D.items) { document.body.textContent = '데이터(data/data.js)를 불러오지 못했습니다.'; return; }

  // 종별코드 → 화면 그룹 (색상은 css 변수와 맞춤)
  var GROUPS = [
    { id: 'hosp',   name: '병원급',   color: '#c0392b', codes: ['01', '11', '21', '28', '29'] },
    { id: 'clinic', name: '의원',     color: '#1f5fbf', codes: ['31'] },
    { id: 'dental', name: '치과',     color: '#138a7e', codes: ['41', '51'] },
    { id: 'korean', name: '한방',     color: '#8a5a14', codes: ['92', '93'] },
    { id: 'public', name: '보건기관', color: '#6b3fa0', codes: ['71', '72', '73'] }
  ];
  var groupOf = {};
  GROUPS.forEach(function (g) { g.codes.forEach(function (c) { groupOf[c] = g; }); });

  // 진료과목 코드 → 분류(의과/치과/한방). 치과 50~61, 한방 80~88
  function subjectGroup(code) {
    var n = parseInt(code, 10);
    if (n >= 80) return '한방';
    if (n >= 50) return '치과';
    return '의과';
  }

  // ---------- 데이터 정리 ----------
  var items = D.items.map(function (a, i) {
    var addr = a[2].charAt(0) === '!' ? a[2].slice(1) : D.addrPrefix + a[2];
    return {
      id: i, name: a[0], clCd: a[1], kind: D.kinds[a[1]] || a[1], addr: addr, tel: a[3],
      dr: a[4], lng: a[5], lat: a[6], subjects: a[7] ? a[7].split(' ') : []
    };
  });

  var baseDate = D.base.replace(/(\d{4})(\d{2})(\d{2})/, '$1. $2. $3.');
  document.getElementById('base-date').textContent = baseDate;
  document.getElementById('total').textContent = items.length.toLocaleString('ko-KR');

  // ---------- 지도 ----------
  var map = L.map('map', { zoomControl: true, preferCanvas: false, maxZoom: 19 }).setView([37.342, 127.93], 12);  // maxZoom은 타일 레이어가 없을 때도 군집(markercluster)에 필요

  // 배경 지도(OpenStreetMap 타일)
  // OSM은 Referer(요청 출처) 헤더가 없는 타일 요청을 차단한다(osm.wiki/Blocked).
  // index.html을 파일로 직접 열면(file://) 브라우저가 Referer를 보내지 않으므로
  // 이때는 타일을 요청하지 않고 실행 방법을 안내한다. 웹 주소(http/https)로 열면 정상 표시.
  var TILE_URL = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';   // 타일 주소는 여기 한 곳에서만 관리
  var IS_FILE = location.protocol === 'file:';
  var notice = document.getElementById('map-notice');
  function showNotice(kind) {
    document.getElementById('notice-file').hidden = kind !== 'file';
    document.getElementById('notice-error').hidden = kind !== 'error';
    notice.hidden = false;
  }
  document.getElementById('notice-close').addEventListener('click', function () { notice.hidden = true; });

  if (IS_FILE) {
    showNotice('file');
    map.attributionControl.addAttribution('배경 지도 꺼짐(파일로 열림) | 자료: 건강보험심사평가원');
  } else {
    var tiles = L.tileLayer(TILE_URL, {
      maxZoom: 19,
      referrerPolicy: 'strict-origin-when-cross-origin',
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors | 자료: 건강보험심사평가원'
    }).addTo(map);
    var tileOk = 0, tileErr = 0;
    tiles.on('tileload', function () { tileOk++; });
    tiles.on('tileerror', function () {
      tileErr++;
      if (tileErr >= 4 && tileOk === 0) showNotice('error');
    });
  }

  var cluster = L.markerClusterGroup({ showCoverageOnHover: false, maxClusterRadius: 45, spiderfyOnMaxZoom: true });
  map.addLayer(cluster);

  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; });
  }

  function popupHtml(it) {
    var subs = it.subjects.map(function (c) { return D.subjects[c] || c; });
    var telHref = it.tel ? 'tel:' + it.tel.replace(/[^0-9]/g, '') : '';
    return '<div class="popup">' +
      '<h3>' + esc(it.name) + '</h3>' +
      '<div class="k">' + esc(it.kind) + (it.dr ? ' · 의사 ' + it.dr + '명' : '') + '</div>' +
      '<dl>' +
      '<dt>주소</dt><dd>' + esc(it.addr) + '</dd>' +
      '<dt>전화</dt><dd>' + (it.tel ? '<a href="' + telHref + '">' + esc(it.tel) + '</a>' : '-') + '</dd>' +
      '<dt>진료과목</dt><dd>' + (subs.length ? esc(subs.join(', ')) : '정보 없음') + '</dd>' +
      '</dl>' +
      '<div class="warn">신고 기준 정보입니다. 방문 전 전화로 확인하세요.</div>' +
      '</div>';
  }

  items.forEach(function (it) {
    var g = groupOf[it.clCd] || GROUPS[1];
    it.color = g.color;
    it.marker = L.marker([it.lat, it.lng], {
      title: it.name,
      icon: L.divIcon({ className: '', html: '<div class="pin" style="background:' + g.color + '"></div>', iconSize: [14, 14], iconAnchor: [7, 7] })
    }).bindPopup(function () { return popupHtml(it); }, { maxWidth: 280 });
  });

  // 범례
  document.getElementById('legend').innerHTML = GROUPS.map(function (g) {
    return '<span><i style="background:' + g.color + '"></i>' + g.name + '</span>';
  }).join('');

  // ---------- 필터 UI ----------
  var kindCount = {};
  items.forEach(function (it) { kindCount[it.clCd] = (kindCount[it.clCd] || 0) + 1; });

  var kindBox = document.getElementById('kind-groups');
  kindBox.innerHTML = GROUPS.map(function (g) {
    var chips = g.codes.filter(function (c) { return kindCount[c]; }).map(function (c) {
      return '<label class="chip" style="color:' + g.color + '"><input type="checkbox" value="' + c + '" checked>' +
        '<span class="dot" style="background:' + g.color + '"></span><span style="color:var(--ink)">' + esc(D.kinds[c]) + '</span><span class="n">' + kindCount[c] + '</span></label>';
    }).join('');
    return '<div class="kind-group"><span class="kind-group-name">' + g.name + '</span>' + chips + '</div>';
  }).join('');
  var kindInputs = Array.prototype.slice.call(kindBox.querySelectorAll('input'));

  var subjCount = {};
  items.forEach(function (it) { it.subjects.forEach(function (c) { subjCount[c] = (subjCount[c] || 0) + 1; }); });
  var subjSel = document.getElementById('subject');
  var groupsOrder = ['의과', '치과', '한방'];
  var html = '<option value="">전체 진료과목</option>';
  groupsOrder.forEach(function (gName) {
    var codes = Object.keys(subjCount).filter(function (c) { return subjectGroup(c) === gName; }).sort();
    if (!codes.length) return;
    html += '<optgroup label="' + gName + '">' + codes.map(function (c) {
      return '<option value="' + c + '">' + esc(D.subjects[c]) + ' (' + subjCount[c] + ')</option>';
    }).join('') + '</optgroup>';
  });
  subjSel.innerHTML = html;

  var qInput = document.getElementById('q');
  var listEl = document.getElementById('list');
  var countEl = document.getElementById('count');

  function currentFilter() {
    var kinds = {};
    kindInputs.forEach(function (inp) { if (inp.checked) kinds[inp.value] = true; });
    return { kinds: kinds, subject: subjSel.value, q: qInput.value.trim().replace(/\s+/g, '').toLowerCase() };
  }

  function matches(it, f) {
    if (!f.kinds[it.clCd]) return false;
    if (f.subject && it.subjects.indexOf(f.subject) < 0) return false;
    if (f.q && it.name.replace(/\s+/g, '').toLowerCase().indexOf(f.q) < 0) return false;
    return true;
  }

  function render() {
    var f = currentFilter();
    var shown = items.filter(function (it) { return matches(it, f); });
    cluster.clearLayers();
    cluster.addLayers(shown.map(function (it) { return it.marker; }));
    countEl.textContent = shown.length.toLocaleString('ko-KR');

    if (!shown.length) {
      listEl.innerHTML = '<li class="empty">조건에 맞는 의료기관이 없습니다. 필터를 바꿔 보세요.</li>';
      return;
    }
    listEl.innerHTML = shown.map(function (it) {
      return '<li><button type="button" data-id="' + it.id + '">' +
        '<span class="name"><span class="badge" style="background:' + it.color + '">' + esc(it.kind) + '</span>' + esc(it.name) + '</span>' +
        '<span class="sub">' + esc(it.addr) + '</span>' +
        '<span class="sub">' + esc(it.tel || '전화번호 없음') + '</span>' +
        '</button></li>';
    }).join('');
  }

  listEl.addEventListener('click', function (e) {
    var btn = e.target.closest('button[data-id]');
    if (!btn) return;
    var it = items[+btn.getAttribute('data-id')];
    if (window.matchMedia('(max-width: 760px)').matches) setSheet(false);
    cluster.zoomToShowLayer(it.marker, function () { it.marker.openPopup(); });
  });

  kindBox.addEventListener('change', render);
  subjSel.addEventListener('change', render);
  var t;
  qInput.addEventListener('input', function () { clearTimeout(t); t = setTimeout(render, 150); });
  document.getElementById('kind-all').addEventListener('click', function () { kindInputs.forEach(function (i) { i.checked = true; }); render(); });
  document.getElementById('kind-none').addEventListener('click', function () { kindInputs.forEach(function (i) { i.checked = false; }); render(); });
  document.getElementById('reset').addEventListener('click', function () {
    kindInputs.forEach(function (i) { i.checked = true; });
    subjSel.value = ''; qInput.value = '';
    render();
    map.setView([37.342, 127.93], 12);
  });

  // 모바일 하단 시트
  var panel = document.getElementById('panel');
  var toggle = document.getElementById('sheet-toggle');
  function setSheet(open) {
    panel.classList.toggle('open', open);
    toggle.setAttribute('aria-expanded', String(open));
    toggle.textContent = open ? '지도 보기' : '목록·필터';
  }
  toggle.addEventListener('click', function () { setSheet(!panel.classList.contains('open')); });

  render();

  // 테스트·디버그용 (사용성 평가 시 콘솔에서 확인 가능)
  window.__wonjuMap = { items: items, render: render, currentFilter: currentFilter, matches: matches, isFile: IS_FILE };
})();
