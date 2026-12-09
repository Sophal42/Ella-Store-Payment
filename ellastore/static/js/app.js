const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const money = value => '$' + Number(value).toFixed(2);

/** Status names come from the server so the wording follows the language. */
const STATUSES = (() => {
  try {
    return JSON.parse(document.body.dataset.statuses || '{}');
  } catch {
    return {};
  }
})();

const statusLabel = status => STATUSES[status] || status.replace(/_/g, ' ');

function toast(message, ms = 2800) {
  const el = $('#toast');
  if (!el) return;
  el.textContent = message;
  el.classList.add('show');
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => el.classList.remove('show'), ms);
}

async function api(path, body) {
  try {
    const res = await fetch(path, {
      method: body ? 'POST' : 'GET',
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = await res.json().catch(() => ({}));
    return res.ok ? data : { ok: false, error: data.error || 'Request failed' };
  } catch {
    return { ok: false, error: 'Network error, please try again' };
  }
}

/* ---------- newsletter ---------- */
$$('form[data-subscribe]').forEach(form => {
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const email = form.querySelector('input[name="email"]').value.trim();
    const res = await api('/api/subscribe', { email });
    if (res.ok) {
      toast('Subscribed. Thank you!');
      form.reset();
    } else {
      toast(res.error);
    }
  });
});

/* ---------- pay an order from its saved receipt ---------- */
function initOrderPay() {
  const root = $('[data-order-pay]');
  if (!root) return;

  const id = root.dataset.orderId;
  const panel = $('[data-order-pay-panel]', root);
  const startButton = $('[data-order-pay-start]', root);
  let payment = null;

  startButton.addEventListener('click', async () => {
    startButton.disabled = true;
    const res = await api(`/api/orders/${id}/payment`, {});
    startButton.disabled = false;

    if (!res.ok) {
      toast(res.error);
      return;
    }

    payment = res.payment;
    $('[data-qr]', root).src = payment.qr_svg;
    $('[data-qr-text]', root).textContent = payment.qr;
    $('[data-pay-amount]', root).textContent = money(payment.amount);
    panel.hidden = false;
    startButton.hidden = true;
    panel.scrollIntoView({ behavior: 'smooth', block: 'center' });
  });

  $('[data-simulate]', root)?.addEventListener('click', async event => {
    if (!payment) return;

    const button = event.currentTarget;
    button.disabled = true;
    const res = await api(`/api/payments/${payment.id}/demo-confirm`, {});
    button.disabled = false;

    if (!res.ok) {
      toast(res.error);
      return;
    }

    // The receipt already polls the order and reloads when the status moves.
    toast('Payment received. Updating your order...', 2500);
  });
}

initOrderPay();

/* ---------- order receipt: refresh when the payment lands ---------- */
function initOrderLive() {
  const root = $('[data-order-live]');
  if (!root || root.dataset.orderStatus !== 'pending_payment') return;

  const id = root.dataset.orderId;
  const timer = setInterval(async () => {
    const res = await api(`/api/orders/${id}`);
    if (!res.ok || !res.order) return;

    if (res.order.status !== 'pending_payment') {
      clearInterval(timer);
      window.location.reload();
    }
  }, 5000);
}

initOrderLive();

/* ---------- announcement bar ---------- */
const announce = $('[data-announce]');

if (announce) {
  const key = `ella:banner:${announce.dataset.version || '1'}`;

  try {
    if (localStorage.getItem(key) === '1') announce.hidden = true;
  } catch {
    /* storage disabled - the bar simply stays visible */
  }

  $('[data-announce-close]', announce)?.addEventListener('click', () => {
    announce.hidden = true;
    try {
      localStorage.setItem(key, '1');
    } catch {
      /* ignore */
    }
  });
}

/* ---------- track an order from its number ---------- */
$$('form[data-track-order]').forEach(form => {
  form.addEventListener('submit', event => {
    event.preventDefault();
    const input = form.querySelector('input[name="order"]');
    const id = input.value.trim().replace(/^#/, '').toUpperCase();

    if (!/^[0-9A-F]{8,32}$/.test(id)) {
      toast('Order numbers are 8-32 letters and digits, like 4F2A9C7B1D3E', 3200);
      input.focus();
      return;
    }
    window.location.href = `/order/${id}`;
  });
});

/* ---------- favourites (stored in the browser) ---------- */
const FAV_KEY = 'ella:favorites';

function readFavorites() {
  try {
    const saved = JSON.parse(localStorage.getItem(FAV_KEY) || '[]');
    return new Set(Array.isArray(saved) ? saved : []);
  } catch {
    return new Set();
  }
}

function initFavorites() {
  const buttons = $$('[data-fav]');
  if (!buttons.length) return;

  const saved = readFavorites();
  const write = () => {
    try {
      localStorage.setItem(FAV_KEY, JSON.stringify([...saved]));
    } catch {
      /* storage disabled - favourites stay for this visit only */
    }
  };

  buttons.forEach(button => {
    const id = button.dataset.fav;
    button.setAttribute('aria-pressed', String(saved.has(id)));

    button.addEventListener('click', () => {
      if (saved.has(id)) saved.delete(id);
      else saved.add(id);

      button.setAttribute('aria-pressed', String(saved.has(id)));
      write();
      toast(saved.has(id) ? 'Added to favourites' : 'Removed from favourites', 1600);
    });
  });
}

initFavorites();

/* ---------- mobile game menu ---------- */
const menuToggle = $('[data-menu-toggle]');
const gameMenu = $('#gameMenu');

if (menuToggle && gameMenu) {
  const setMenu = open => {
    menuToggle.setAttribute('aria-expanded', String(open));
    gameMenu.classList.toggle('is-open', open);
  };

  menuToggle.addEventListener('click', () => {
    setMenu(menuToggle.getAttribute('aria-expanded') !== 'true');
  });

  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && gameMenu.classList.contains('is-open')) {
      setMenu(false);
      menuToggle.focus();
    }
  });
}

/* ---------- promo carousel ---------- */
function initCarousel(root) {
  const track = $('[data-track]', root);
  if (!track) return;

  const slides = [...track.children];
  const dots = $$('[data-dot]', root);
  let index = 0;

  function paint(i) {
    dots.forEach((dot, j) => dot.setAttribute('aria-current', String(j === i)));
  }

  function go(next) {
    index = Math.max(0, Math.min(slides.length - 1, next));
    slides[index].scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'start' });
    paint(index);
  }

  $('[data-prev]', root)?.addEventListener('click', () => go(index - 1));
  $('[data-next]', root)?.addEventListener('click', () => go(index + 1));
  dots.forEach((dot, i) => dot.addEventListener('click', () => go(i)));

  // Keep the dots honest when the strip is swiped instead of clicked.
  track.addEventListener('scroll', () => {
    if (!track.clientWidth) return;
    const current = Math.round(track.scrollLeft / track.clientWidth);
    if (current !== index) {
      index = current;
      paint(index);
    }
  }, { passive: true });
}

$$('[data-carousel]').forEach(initCarousel);

/* ---------- top-up page ---------- */
function initTopup(root) {
  if (!root) return;

  const gameId = root.dataset.gameId;
  const serverType = root.dataset.serverType;

  const uid = $('#uid', root);
  const sid = $('#sid', root);
  const srv = $('#srv', root);
  const status = $('[data-player-status]', root);
  const couponInput = $('#coupon', root);
  const couponMsg = $('[data-coupon-msg]', root);
  const payButton = $('[data-pay]', root);
  const payLabel = payButton.textContent;
  const grid = $('.topup-grid', root);
  const receipt = $('[data-receipt]', root);
  const payPanel = receipt ? $('[data-pay-panel]', receipt) : null;
  const paidNote = receipt ? $('[data-paid]', receipt) : null;

  let verified = false;
  let discount = 0;
  let coupon = '';
  let payment = null;

  const PAYMENT_TTL_MS = 10 * 60 * 1000;
  let countdownId = null;
  let pollId = null;

  const selectedProduct = () => $('input[name="product"]:checked', root);

  const server = () => {
    if (serverType === 'text') return sid ? sid.value.trim() : '';
    if (serverType === 'select') return srv ? srv.value : '';
    return '';
  };

  const subtotal = () => {
    const product = selectedProduct();
    return product ? Number(product.dataset.price) : 0;
  };

  function setStatus(text, state = '') {
    status.textContent = text;
    status.dataset.state = state;
  }

  function renderTotals() {
    const base = subtotal();
    const off = base * discount;
    $('[data-subtotal]', root).textContent = money(base);
    $('[data-discount]', root).textContent = '-' + money(off);
    $('[data-total]', root).textContent = money(base - off);
  }

  function invalidatePlayer() {
    verified = false;
    setStatus('Not checked yet.');
  }

  /** Pay button label + state while the order request is in flight. */
  function setPayBusy(busy) {
    payButton.disabled = busy;
    payButton.textContent = busy ? 'Processing...' : payLabel;
    if (busy) payButton.setAttribute('aria-busy', 'true');
    else payButton.removeAttribute('aria-busy');
  }

  /** Swap the form for the receipt panel. Returns false if the page has no panel. */
  function showReceipt(order) {
    if (!receipt) return false;

    const idLink = $('[data-receipt-id]', receipt);
    idLink.textContent = '#' + order.id;
    idLink.href = `/order/${order.id}`;
    $('[data-receipt-item]', receipt).textContent = order.item;
    $('[data-receipt-total]', receipt).textContent = money(order.total);
    setReceiptStatus(order.status);

    if (grid) grid.hidden = true;
    receipt.hidden = false;
    receipt.scrollIntoView({ behavior: 'smooth', block: 'start' });
    $('.receipt-title', receipt)?.focus();
    return true;
  }

  function setReceiptStatus(status) {
    $('[data-receipt-status]', receipt).textContent = statusLabel(status);
  }

  function stopTimers() {
    clearInterval(countdownId);
    clearInterval(pollId);
    countdownId = null;
    pollId = null;
  }

  /** Ten-minute window for the QR code; after that the panel locks. */
  function startCountdown(createdAt) {
    const timer = $('[data-timer]', payPanel);
    if (!timer) return;

    const deadline = new Date(createdAt || Date.now()).getTime() + PAYMENT_TTL_MS;

    const tick = () => {
      const left = deadline - Date.now();
      if (left <= 0) {
        timer.textContent = 'Code expired - start a new order.';
        payPanel.classList.add('is-expired');
        $('[data-simulate]', payPanel)?.setAttribute('disabled', '');
        clearInterval(countdownId);
        countdownId = null;
        return;
      }
      const minutes = Math.floor(left / 60000);
      const seconds = Math.floor((left % 60000) / 1000);
      timer.textContent = `Expires in ${minutes}:${String(seconds).padStart(2, '0')}`;
    };

    tick();
    countdownId = setInterval(tick, 1000);
  }

  /** Watch the order until the provider settles it. */
  function startPolling(orderId) {
    pollId = setInterval(async () => {
      const res = await api(`/api/orders/${orderId}`);
      if (!res.ok || !res.order) return;
      if (res.order.status === 'pending_payment') return;

      stopTimers();
      payment = null;
      payPanel.hidden = true;
      setReceiptStatus(res.order.status);
      if (paidNote) paidNote.hidden = false;
      toast(`Payment received. Your top-up is ${statusLabel(res.order.status)}.`, 4000);
    }, 5000);
  }

  /** Ask the server for a payment intent and show the QR it hands back. */
  async function startPayment(order) {
    if (!payPanel) return;

    stopTimers();
    payment = null;
    payPanel.hidden = true;
    payPanel.classList.remove('is-expired');
    if (paidNote) paidNote.hidden = true;

    const res = await api(`/api/orders/${order.id}/payment`, {});
    if (!res.ok) {
      toast(res.error);
      return;
    }

    payment = res.payment;
    const qrImage = $('[data-qr]', payPanel);
    const qrText = $('[data-qr-text]', payPanel);
    if (qrImage && payment.qr_svg) qrImage.src = payment.qr_svg;
    if (qrText) qrText.textContent = payment.qr;
    $('[data-pay-amount]', payPanel).textContent = money(payment.amount);
    $('[data-simulate]', payPanel)?.removeAttribute('disabled');
    payPanel.hidden = false;

    startCountdown(payment.created_at);
    startPolling(order.id);
  }

  /** Bring the empty form back for a second order on the same game. */
  function resetForm() {
    if (grid) grid.hidden = false;
    receipt.hidden = true;
    setPayBusy(false);

    payment = null;
    stopTimers();
    if (payPanel) payPanel.hidden = true;
    if (paidNote) paidNote.hidden = true;

    $$('input[name="product"]', root).forEach(input => { input.checked = false; });
    coupon = '';
    discount = 0;
    couponInput.value = '';
    couponMsg.textContent = '';
    couponMsg.dataset.state = '';

    uid.value = '';
    if (sid) sid.value = '';

    invalidatePlayer();
    renderTotals();
    uid.focus();
  }

  [uid, sid].filter(Boolean).forEach(input => {
    input.addEventListener('input', () => {
      input.value = input.value.replace(/\D/g, '');
      invalidatePlayer();
    });
  });

  if (srv) srv.addEventListener('change', invalidatePlayer);

  $$('input[name="product"]', root).forEach(input => input.addEventListener('change', renderTotals));

  $('[data-check]', root).addEventListener('click', async () => {
    if (!uid.value.trim()) {
      toast('Enter your Game ID first');
      uid.focus();
      return;
    }
    setStatus('Checking...', 'loading');
    const res = await api('/api/player/check', {
      game_id: gameId,
      uid: uid.value.trim(),
      server: server(),
    });
    if (res.ok) {
      verified = true;
      setStatus('Player: ' + res.name, 'ok');
    } else {
      verified = false;
      setStatus(res.error, 'error');
    }
  });

  $('[data-apply]', root).addEventListener('click', async () => {
    const code = couponInput.value.trim();
    if (!code) {
      // Empty box + a coupon already applied = remove it.
      if (!coupon) {
        toast('Enter a coupon code');
        return;
      }
      coupon = '';
      discount = 0;
      couponMsg.textContent = 'Coupon removed';
      couponMsg.dataset.state = '';
      renderTotals();
      return;
    }
    const res = await api('/api/coupon', { code });
    if (res.ok) {
      coupon = res.code;
      discount = res.discount;
      couponMsg.textContent = `Coupon ${res.code}: ${Math.round(res.discount * 100)}% off`;
      couponMsg.dataset.state = 'ok';
    } else {
      coupon = '';
      discount = 0;
      couponMsg.textContent = res.error;
      couponMsg.dataset.state = 'error';
    }
    renderTotals();
  });

  payButton.addEventListener('click', async () => {
    const product = selectedProduct();

    if (!uid.value.trim()) {
      toast('Enter your Game ID first');
      uid.focus();
      return;
    }
    if (!verified) {
      toast('Check your player ID first');
      return;
    }
    if (!product) {
      toast('Choose a product');
      return;
    }

    setPayBusy(true);
    const res = await api('/api/orders', {
      game_id: gameId,
      uid: uid.value.trim(),
      server: server(),
      item: Number(product.value),
      pay: ($('input[name="pay"]:checked', root) || {}).value || 'khqr',
      coupon: coupon || null,
    });

    if (res.ok) {
      // The button stays disabled behind the receipt, so the same order cannot be sent twice.
      if (!showReceipt(res.order)) {
        setPayBusy(false);
        toast(`Order #${res.order.id} created - ${money(res.order.total)}`, 5000);
        return;
      }
      startPayment(res.order);
      return;
    }

    setPayBusy(false);
    toast(res.error);
  });

  // Demo only: stands in for the bank calling our webhook back.
  $('[data-simulate]', root)?.addEventListener('click', async event => {
    if (!payment) return;

    const button = event.currentTarget;
    button.disabled = true;
    const res = await api(`/api/payments/${payment.id}/demo-confirm`, {});
    button.disabled = false;

    if (!res.ok) {
      toast(res.error);
      return;
    }

    payment = null;
    stopTimers();
    payPanel.hidden = true;
    setReceiptStatus(res.order.status);
    if (paidNote) paidNote.hidden = false;
    toast('Payment received. Your top-up is on the way.', 4000);
  });

  if (receipt) {
    $('[data-new-order]', receipt)?.addEventListener('click', resetForm);
  }

  renderTotals();
}

initTopup($('[data-topup]'));

