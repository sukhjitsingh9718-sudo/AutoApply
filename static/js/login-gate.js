/* ═══════════════════════════════════════════════════════════════
   LOGIN GATE MODAL — browser handoff for portal authentication
   Implements: FR-089 (browser handoff login gate)
   ═══════════════════════════════════════════════════════════════ */
import { t } from './i18n.js';
import { safeWebUrl } from './helpers.js';

export function showLoginGateModal(ctx) {
  const modal = document.getElementById('modal-login-gate');
  document.getElementById('login-gate-domain').textContent = ctx.domain || t('login_gate.unknown');
  document.getElementById('login-gate-type').textContent = ctx.portal_type || 'generic';
  const link = document.getElementById('login-gate-url');
  const url = safeWebUrl(ctx.url);
  if (url) link.href = url;
  else link.removeAttribute('href');
  link.textContent = url;
  link.parentElement.classList.toggle('hidden', !url);
  document.getElementById('login-gate-username').value = '';
  document.getElementById('login-gate-password').value = '';
  modal.classList.remove('hidden');
}

export function hideLoginGateModal() {
  const modal = document.getElementById('modal-login-gate');
  if (modal) modal.classList.add('hidden');
}

export async function loginGateDone() {
  const username = document.getElementById('login-gate-username').value.trim();
  const password = document.getElementById('login-gate-password').value;
  const body = { decision: 'done' };
  if (username && password) {
    body.username = username;
    body.password = password;
  }
  try {
    await fetch('/api/portal-auth/login-decision', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    hideLoginGateModal();
  } catch (e) {
    console.warn('Login gate done error:', e);
  }
}

export async function loginGateSkip() {
  try {
    await fetch('/api/portal-auth/login-decision', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ decision: 'skip' }),
    });
    hideLoginGateModal();
  } catch (e) {
    console.warn('Login gate skip error:', e);
  }
}
