import test from 'node:test';
import assert from 'node:assert/strict';
import { probeBackend, waitForBackend } from '../src/api/backendHealth.js';

test('requires HTTP success and JSON status ok', async () => {
  const url = 'https://example.com/health';
  const fetcher = async (requested, options) => {
    assert.equal(requested, url);
    assert.equal(options.method, 'GET');
    assert.equal(options.cache, 'no-store');
    return {ok: true, json: async () => ({scope:'http_only', status:'ok'})};
  };
  assert.equal(await probeBackend(url, {fetcher}), true);
  assert.equal(await probeBackend(url, {fetcher:async()=>({ok:false})}), false);
  assert.equal(await probeBackend(url, {fetcher:async()=>({ok:true,json:async()=>({status:'starting'})})}), false);
  assert.equal(await probeBackend(url, {fetcher:async()=>({ok:true,json:async()=>{throw new SyntaxError('HTML');}})}), false);
  assert.equal(await probeBackend(url, {fetcher:async()=>{throw new TypeError('network');}}), false);
});

test('aborts a slow health request', async () => {
  const fetcher = async (_, {signal}) => new Promise((_, reject) => signal.addEventListener('abort', ()=>reject(new Error('timeout')), {once:true}));
  assert.equal(await probeBackend('https://example.com/health', {fetcher,timeoutMs:5}), false);
});

test('cold start retries sequentially and stops when ready', async () => {
  let t=0, calls=0, waiting=0;
  const status=await waitForBackend('health',{now:()=>t,pause:async ms=>{t+=ms;},probe:async()=>++calls===3,onWaiting:()=>{waiting++;}});
  assert.equal(status,'ready');
  assert.equal(calls,3);
  assert.equal(waiting,2);
});

test('polling stops after the deadline', async () => {
  let t=0;
  const status=await waitForBackend('health',{now:()=>t,maxWaitMs:10,intervalMs:3,pause:async ms=>{t+=ms;},probe:async()=>false});
  assert.equal(status,'unavailable');
  assert.equal(t,10);
});

test('cancellation prevents additional polling', async () => {
  const controller=new AbortController();
  let calls=0;
  const status=await waitForBackend('health',{signal:controller.signal,probe:async()=>{calls++;controller.abort();return false;}});
  assert.equal(status,'cancelled');
  assert.equal(calls,1);
});
