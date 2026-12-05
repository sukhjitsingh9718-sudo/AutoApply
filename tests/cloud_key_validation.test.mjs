import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import vm from 'node:vm';

const source = readFileSync(new URL('../static/js/settings.js', import.meta.url), 'utf8')
  .replace(/^import .*;$/gm, '')
  .replace(/^export /gm, '');

test('validating a cloud key reports success without persisting it', async () => {
  const elements = {
    'set-llm-provider': { value: 'openai' },
    'set-llm-api-key': { value: 'synthetic-key' },
    'set-llm-model': { value: 'synthetic-model' },
    'llm-key-status': { style: {} },
    'btn-validate-key': {},
  };
  const requests = [];
  const context = vm.createContext({
    document: { getElementById: id => elements[id] },
    fetch: async (...request) => {
      requests.push(request);
      return { json: async () => ({ valid: true }) };
    },
    state: {},
    updateAIIndicators() {},
    t: key => key,
  });
  await vm.runInContext(source + '\nvalidateLLMKey()', context);
  assert.deepEqual(requests.map(([url]) => url), ['/api/ai/validate']);
  assert.equal(elements['llm-key-status'].textContent, 'settings.key_valid');
  assert.equal(elements['btn-validate-key'].disabled, false);
});

test('changing cloud provider clears the previous key, model, and consent', () => {
  const elements = {
    'set-llm-provider': { value: 'deepseek' },
    'set-llm-api-key': { value: 'previous-key' },
    'set-llm-model': { value: 'previous-model' },
    'set-llm-consent': { checked: true },
    'llm-key-status': { textContent: 'old status' },
  };
  const context = vm.createContext({ document: { getElementById: id => elements[id] } });
  vm.runInContext(source + '\nonLLMProviderChange()', context);
  assert.equal(elements['set-llm-api-key'].value, '');
  assert.equal(elements['set-llm-model'].value, '');
  assert.equal(elements['set-llm-consent'].checked, false);
});
