import assert from 'node:assert/strict';
import test from 'node:test';
import { readFile } from 'node:fs/promises';

const helperSource = await readFile(new URL('../static/js/helpers.js', import.meta.url), 'utf8');
const { escAttr, safeWebUrl } = await import('data:text/javascript,' + encodeURIComponent(helperSource));

test('accepts absolute HTTP and HTTPS employer listings', () => {
  assert.equal(safeWebUrl('https://employer.example/jobs?id=9&copy;=yes'),
    'https://employer.example/jobs?id=9&copy;=yes');
  assert.equal(safeWebUrl('http://employer.example/jobs'), 'http://employer.example/jobs');
});

test('rejects non-web, relative and credential-bearing destinations', () => {
  for (const url of [
    'data:text/plain,example', 'mailto:jobs@example.test',
    '/jobs', '//employer.example/jobs', 'https://name@employer.example/jobs', null,
  ]) {
    assert.equal(safeWebUrl(url), '');
  }
});

test('preserves ampersand-delimited URL parameters in HTML attributes', () => {
  assert.equal(escAttr('https://employer.example/jobs?id=9&copy;=yes'),
    'https://employer.example/jobs?id=9&amp;copy;=yes');
});
