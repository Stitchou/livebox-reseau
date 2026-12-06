/* Simule deux documents neufs et un changement de JS sur disque sans recharger le backend. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const vm = require('node:vm');
const frontend = path.join(__dirname, '../custom_components/livebox_reseau/frontend');
const source = fs.readFileSync(path.join(frontend, 'livebox-topologie-loader.js'), 'utf8');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'livebox-reload-'));
const cardFile = path.join(tmp, 'card.js');
const hits = [];
async function loadDocument(now) {
  const context = vm.createContext({ URL, Date: { now: () => now } });
  const loader = new vm.SourceTextModule(source, {
    context,
    initializeImportMeta(meta) { meta.url = 'https://ha.example/livebox-reseau/livebox-topologie-loader.js'; },
    async importModuleDynamically(specifier) {
      hits.push(specifier);
      const module = new vm.SourceTextModule(fs.readFileSync(cardFile, 'utf8'), { context });
      await module.link(() => { throw new Error('unexpected dependency'); });
      await module.evaluate();
      return module;
    }
  });
  await loader.link(() => { throw new Error('unexpected static import'); });
  await loader.evaluate();
  return context.build;
}
(async () => {
  try {
    fs.writeFileSync(cardFile, 'globalThis.build = 1;');
    assert.equal(await loadDocument(1000), 1);
    fs.writeFileSync(cardFile, 'globalThis.build = 2;');
    assert.equal(await loadDocument(2000), 2);
    assert.equal(hits.length, 2);
    assert.notEqual(hits[0], hits[1]);
    for (const hit of hits) {
      const url = new URL(hit);
      assert.equal(url.origin, 'https://ha.example');
      assert.equal(url.pathname, '/livebox-reseau/livebox-topologie-card.js');
      assert.ok(url.searchParams.get('refresh'));
    }
    console.log('FRONTEND_RELOAD_OK: build 1 → 2, URL anti-cache différente, même chargeur.');
  } finally { fs.rmSync(tmp, {recursive:true, force:true}); }
})().catch(err => { console.error(err); process.exitCode = 1; });
